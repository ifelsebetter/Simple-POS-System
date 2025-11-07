# Import all necessary libraries
from tkinter import *
from tkinter import messagebox
import sqlite3, os, qrcode
from PIL import Image, ImageTk
from tkinter import Canvas

class DatabaseManager(object):
    def __init__(self, db_name="stock.db"):
        self.db_name = db_name
        # connect application and storage file
        self.conn = sqlite3.connect(db_name)
        self.conn.row_factory = sqlite3.Row 
        self.cursor = self.conn.cursor()
        self.setup()

    # run the sql and check the connection
    def run_sql(self, sql, params=()):
        try:
            self.cursor.execute(sql, params)
            self.conn.commit()
            print("SQL Status: Good")
        except Exception as e:
            print("SQL ERROR:", e)
            messagebox.showerror("DB Error", str(e))

    # get item
    def get_all(self, sql, params=()):
        self.cursor.execute(sql, params)
        rows = self.cursor.fetchall()

        for row in rows:
            print(dict(row))
        # convert to dictionary
        return [dict(row) for row in rows]

    # setup
    def setup(self):
        # create an items table
        self.run_sql("""CREATE TABLE IF NOT EXISTS items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            price REAL NOT NULL,
            quantity INTEGER NOT NULL,
            image_path TEXT
        )""")

        # check if the item is already created
        self.cursor.execute("SELECT COUNT(*) FROM items")
        count = self.cursor.fetchone()[0]

        if count == 0:
            print("no item in storage")
            os.makedirs("images", exist_ok=True)
            
            # initial items
            initial_items = [
                ("Coffee", 2.50, 100, "images/coffee.jpg"),
                ("Tea", 1.75, 75, "images/tea.jpg"),
                ("Cake", 4.5, 20, "images/cake.jpg"),
                ("Sandwich", 1.50, 100, "images/sandwich.jpg"),
                ("Water", 1.00, 100, "images/water.jpg"),
            ]
            
            # insert item inside initial_items into the storage
            self.cursor.executemany(
                "INSERT INTO items (name, price, quantity, image_path) VALUES (?, ?, ?, ?)",
                initial_items
            )
            self.conn.commit()
            print("Added default items! ")

    # get all items
    def get_items(self):
        return self.get_all("SELECT * FROM items ORDER BY name")

    # add new item
    def add_item(self, name, price, quantity, image_path):
        try:
            self.run_sql(
                "INSERT INTO items (name, price, quantity, image_path) VALUES (?, ?, ?, ?)",
                (name, price, quantity, image_path)
            )
            return True
        except sqlite3.IntegrityError:
            messagebox.showerror("Oops", f"Item '{name}' already exists!")
            return False
        except Exception as e:
            messagebox.showerror("Error", f"Can't add item: {e}")
            return False

    # Update price or quantity
    def update_item(self, item_id, price, quantity):
        self.run_sql(
            "UPDATE items SET price = ?, quantity = ? WHERE id = ?",
            (price, quantity, item_id)
        )
        return True

    # when user purchase record the transaction
    def record_sale(self, items):
        try:
            for item in items:
                # reduce stock
                self.run_sql(
                    "UPDATE items SET quantity = quantity - ? WHERE id = ?",
                    (item["quantity"], item["id"])
                )
            print("record successfully")
            return True
        except Exception as e:
            messagebox.showerror("sale failed", str(e))
            return False

    # close storage
    def close(self):
        print("close storage")
        self.conn.close()


# inventory editor
class EditInventory(Toplevel):
    def __init__(self, parent, db):
        super().__init__(parent)
        self.title("Edit Inventory")
        self.geometry("350x280")
        self.transient(parent)
        self.grab_set()
        self.db = db

        # top buttons
        top_btns = Frame(self)
        top_btns.pack(fill=X, padx=10, pady=10)
        
        Button(top_btns, text="Add New Item", command=self.add_item).pack(side=LEFT, padx=5)
        Button(top_btns, text="Save Changes", command=self.save).pack(side=LEFT, padx=5)

        # item selection and editing area
        frame = Frame(self)
        frame.pack(pady=10, padx=10, fill=X)
        Label(frame, text="Select Item:").grid(row=0, column=0, sticky=W, padx=5, pady=5)
        self.var = StringVar() # Holds the name of the selected item
        self.menu = OptionMenu(frame, self.var, "", command=self.select)
        self.menu.grid(row=0, column=1, sticky=EW, padx=5, pady=5)
        
        self.price = Entry(frame)
        self.qty = Entry(frame)
        for i, txt in enumerate(["Price:", "Quantity:"]):
            Label(frame, text=txt).grid(row=i+1, column=0, sticky=W, padx=5, pady=5)
            if i == 0:
                self.price.grid(row=i+1, column=1, sticky=EW, padx=5, pady=5)
            else:
                self.qty.grid(row=i+1, column=1, sticky=EW, padx=5, pady=5)

        frame.grid_columnconfigure(1, weight=1)
        # load items into the dropdown
        self.refresh_list()

    # refresh the grid
    def refresh_list(self):
        items = self.db.get_items()
        # create a map to quickly find an item's data by its name
        self.item_map = {i["name"]: i for i in items}
        menu = self.menu["menu"]
        menu.delete(0, END)
        
        names = list(self.item_map.keys()) or ["No items"]
        for n in names:
            # add item name to the dropdown
            menu.add_command(label=n, command=lambda v=n:
                self.var.set(v))

        # select the first item by default
        self.var.set(names[0] if items else "No items")
        self.menu.config(state=NORMAL if items else DISABLED)
        if items:
            # load the first item's data
            self.select(self.var.get())

    # call AddItem class to add item
    def add_item(self):
        AddItem(self, self.db)

    def select(self, name):
        item = self.item_map.get(name)
        if item:
            # fills the price and quantity boxes with that item's current info
            self.price.delete(0, END)
            self.price.insert(0, str(item["price"]))
            self.qty.delete(0, END)
            self.qty.insert(0, str(item["quantity"]))
            print(f"added {item}")

    # save the modification
    def save(self):
        name = self.var.get()
        if name not in self.item_map:
            return messagebox.showwarning("Error", "Select valid item")
        try:
            # check if price and quantity is valid
            p = float(self.price.get())
            q = int(self.qty.get())
            if p < 0 or q < 0:
                raise ValueError
        except ValueError as e:
            return messagebox.showerror("Error", e)
        
        # call storage to update
        if self.db.update_item(self.item_map[name]["id"], p, q):
            messagebox.showinfo("Success", "Updated!")
            # Refresh the item grid
            self.master.refresh_item()

class AddItem(Toplevel):
    def __init__(self, parent, db):
        super().__init__(parent)
        self.title("Add New Item")
        self.geometry("350x300")
        self.transient(parent)
        self.grab_set()
        self.db = db

        frame = Frame(self)
        frame.pack(pady=10, padx=10, fill=X)

        labels = ["Item Name:", "Price:", "Quantity:", "Image Path:"]
        self.entries = []

        for i, text in enumerate(labels):
            Label(frame, text=text).grid(row=i, column=0, sticky=W, padx=5, pady=5)
            entry = Entry(frame)
            entry.grid(row=i, column=1, sticky=EW, padx=5, pady=5)
            self.entries.append(entry)

        # expand the entry box
        frame.grid_columnconfigure(1, weight=1)
        Button(self, text="Save Item", command=self.save).pack(pady=10)

        # focus on the first entry box
        self.entries[0].focus()
    
    # save item
    def save(self):
        name = self.entries[0].get().strip()
        if not name:
            return messagebox.showwarning("Error", "Name required")

        # check if the price and quantity is float
        try:
            price = float(self.entries[1].get())
            qty = int(self.entries[2].get())

            if price < 0 or qty < 0:
                raise ValueError("Price and Quantity must be positive integer")

        except ValueError as e:
            return messagebox.showerror("Error", f"Invalid input: {e}")

        # default image path
        path = self.entries[3].get().strip() or f"images/{name.lower().replace(' ', '_')}.jpg"

        # add item to storage
        if self.db.add_item(name, price, qty, path):
            messagebox.showinfo("Success", "Item added!")

            # refresh the application
            self.master.master.refresh_item()
            self.master.refresh_list()

             # close the pop-up
            self.destroy()


class BasePayment(Toplevel):
    def __init__(self, parent, app, total):
        super().__init__(parent)
        self.transient(parent)
        self.grab_set()
        self.app = app
        self.total = total

    # a helper function for when a payment is finished.
    def success(self):
        # tell the main app the sale is done
        self.app.finish_sale()
        # close this payment window
        self.destroy()
        if self.master.winfo_exists():
            # close the payment window
            self.master.destroy()


# handling cash payments
class Cash(BasePayment):
    def __init__(self, parent, app, total):
        super().__init__(parent, app, total)
        self.title("Cash Payment")
        self.geometry("300x300")
        
        frame = Frame(self, padx=20, pady=20)
        frame.pack(fill=BOTH, expand=True)
        Label(frame, text=f"Total: ${total:.2f}", font=("", 14, "bold")).pack(pady=10)
        Label(frame, text="Cash Received:").pack()
        self.entry = Entry(frame, font=("", 12), justify="center")
        self.entry.pack(pady=5)
        self.entry.focus()
        
        self.change = Label(frame, text="", fg="blue", font=("", 12, "bold"))
        self.change.pack(pady=10)
        
        Button(frame, text="Calculate", command=self.calc).pack(fill=X, pady=5)
        self.confirm = Button(frame, text="Confirm Sale", state=DISABLED, command=self.success)
        self.confirm.pack(fill=X, pady=5)
        
        # let the user press enter instead of clicking calculate
        self.entry.bind("<Return>", self.calc)

    # calculate change
    def calc(self):
        try:
            cash = float(self.entry.get())
            if cash < self.total:
                messagebox.showwarning("Error", "Not enough cash")
                self.confirm.config(state=DISABLED)
            else:
                # if cash is enough, show the change and enable the confirm button
                self.change.config(text=f"Change: ${cash - self.total:.2f}")
                self.confirm.config(state=NORMAL)
        except:
            messagebox.showerror("Error", "Invalid amount")


# qr code payment
class QrCode(BasePayment):
    def __init__(self, parent, app, total):
        super().__init__(parent, app, total)
        self.title("QR Payment")
        self.geometry("300x450")

        frame = Frame(self, padx=20, pady=20)
        frame.pack(fill=BOTH, expand=True)
        Label(frame, text="Scan to Pay", font=("", 14, "bold")).pack(pady=10)
        Label(frame, text=f"${total:.2f}", font=("", 16, "bold")).pack(pady=10)

        # generate qrcode using total price
        qr = qrcode.make(f"payment_total:{total:.2f}")
        img = ImageTk.PhotoImage(qr.resize((200, 200)))
        
        # display the image on the screen
        qr_label = Label(frame, image=img)
        qr_label.image = img
        qr_label.pack(pady=10)
        
        # confirm button after paid
        Button(frame, text="Confirm", command=self.success).pack(fill=X, pady=20)


# card payment
class Card(BasePayment):
    def __init__(self, parent, app, total):
        super().__init__(parent, app, total)
        self.title("Card Payment")
        self.geometry("300x370")

        frame = Frame(self, padx=20, pady=20)
        frame.pack(fill=BOTH, expand=True)
        Label(frame, text=f"Total: ${total:.2f}", font=("", 16, "bold")).pack(pady=10)
        
        # simulate card reader
        Label(frame, text="Waiting...\n\nTap, Insert, or Swipe", bg="darkgrey", fg="white", height=8, width=30).pack(pady=15)
        self.status = Label(frame, text="Waiting...", font=("", 10))
        self.status.pack(pady=5)
        Button(frame, text="Process", command=self.process).pack(fill=X, pady=10)

    # simulate process screen
    def process(self):
        self.status.config(text="Processing...", fg="blue")
        # wait 1 seconds, then call the  approve function
        self.after(1000, self.approve) 

    # simulate approve card
    def approve(self):
        self.status.config(text="Approved!", fg="green")
        messagebox.showinfo("Success", "Card payment approved!")
        self.success()


# payment class
class Payment(Toplevel):
    def __init__(self, parent, total):
        super().__init__(parent)
        self.title("Payment Method")
        self.geometry("300x250")
        self.transient(parent)
        self.grab_set()
        self.parent = parent
        self.total = total
        
        frame = Frame(self, padx=20, pady=20)
        frame.pack()
        Label(frame, text=f"Total: ${total:.2f}", font=("", 14, "bold")).pack(pady=15)
        
        for text, cmd in [("Cash", self.cash), ("QR Code", self.qr), ("Card", self.card)]:
            Button(frame, text=text, command=cmd).pack(fill=X, pady=5)

    # multiple payment method
    def cash(self):
        Cash(self, self.parent, self.total)
    def qr(self):
        QrCode(self, self.parent, self.total)
    def card(self):
        Card(self, self.parent, self.total)


# main application
class POSSystem(Tk):
    def __init__(self, db):
        super().__init__()
        self.db = db
        self.title("POS System")
        self.geometry("980x600")
        # a dictionary to hold items in the cart
        self.cart = {}
        self.tax_rate = 0.07
        
        self.main_ui()
        self.refresh_item()

    # draw all the main parts: product grid, cart list, and buttons
    def main_ui(self):
        main = Frame(self)
        main.pack(fill=BOTH, expand=True, padx=10, pady=10)

        # Left grid
        left = Frame(main)
        left.pack(side=LEFT, fill=BOTH, expand=True)
        # display left grid as canvas
        canvas = Canvas(left)

        # item frame
        self.grid_frame = Frame(canvas)
        canvas.create_window((0, 0), window=self.grid_frame, anchor="nw")
        canvas.pack(side=LEFT, fill=BOTH, expand=True)
        
        # cart & payment
        right = Frame(main, width=350)
        right.pack(side=RIGHT, fill=Y, padx=(10,0))
        # prevents the frame from shrinking
        right.pack_propagate(False)
        
        # cart grid
        cart_box = Label(right, text="Cart")
        cart_box.pack(fill=BOTH, expand=True)
        self.listbox = Listbox(cart_box, font=("Courier", 10))
        self.listbox.pack(fill=BOTH, expand=True, padx=5, pady=5)
        Button(cart_box, text="Clear Cart", command=self.clear_cart).pack(fill=X, padx=5, pady=5)
        
        # summary grid
        summary = Frame(right)
        summary.pack(fill=X, pady=10)
        self.sub, self.tax, self.total = [StringVar() for _ in range(3)]
        self.sub.set("Subtotal: $0.00")
        self.tax.set("Tax: $0.00")
        self.total.set("Total: $0.00")
        for var in (self.sub, self.tax):
            Label(summary, textvariable=var).pack(anchor=W)
        Label(summary, textvariable=self.total, font=("Arial", 12, "bold")).pack(pady=5, anchor=W)
        
        # payment & edit inventory button
        etc_btn = Frame(right)
        etc_btn.pack(fill=X, side=BOTTOM, pady=10)
        for text, cmd in [("Payment", self.pay), ("Edit Inventory", self.inventory)]:
            Button(etc_btn, text=text, command=cmd).pack(fill=X, pady=3)

    # display item on the grid
    def refresh_item(self):
        for cell in self.grid_frame.winfo_children():
            cell.destroy()
            
        items = self.db.get_items()

        for i, item in enumerate(items):
            # label item name
            frame = Frame(self.grid_frame, relief="solid", bd=1)

            # each row contain 5 items max
            frame.grid(row=i//5, column=i%5, padx=5, pady=5, sticky="nsew")

            # load item's image
            try:
                img = Image.open(item["image_path"]).resize((100,100))
                photo = ImageTk.PhotoImage(img)
                img_label = Label(frame, image=photo)
                img_label.image = photo
            except:
                # display 'No Image' when failed to load
                img_label = Label(frame, text="No Image", bg="grey", width=14, height=6)
            img_label.pack()
            
            Label(frame, text=item["name"], font=("", 10, "bold")).pack()
            Label(frame, text=f"${item['price']:.2f}").pack(pady=5)
            
            # if item is availabel
            if item["quantity"] > 0:
                # click to add item to cart
                for cell in (frame, img_label):
                    cell.bind("<Button-1>", lambda e, p=item:
                        self.add_to_cart(p))
                # display a hand cursor on hover
                frame.config(cursor="hand2")
            else:
                # display red text out of stock
                Label(frame, text="OUT OF STOCK", fg="red", font=("Arial", 9, "bold")).pack(side=BOTTOM, fill=X)
        
        for j in range(5):
            self.grid_frame.grid_columnconfigure(j, weight=1)

    # add item to cart when user click
    def add_to_cart(self, item):
        pid = item["id"]
        # check if item is enough ins stock
        if pid in self.cart and self.cart[pid]["quantity"] >= item["quantity"]:
            return messagebox.showwarning("Out of Stock", f"No more {item['name']} available")
        
        # add item to cart by 1 everytime user click
        self.cart.setdefault(pid, {"name": item["name"], "price": item["price"], "quantity": 0, "id": pid})
        self.cart[pid]["quantity"] += 1
        
        # update the cart display
        self.update_cart()

    # update cart function
    def update_cart(self):
        self.listbox.delete(0, END)
        sub = 0
        for item in self.cart.values():
            total = item["price"] * item["quantity"]
            sub += total

            col1 = f"{item['quantity']} x {item['name'] }"
            col2 = f"${item['price']:.2f} "
            col3 = f"= ${total:.2f}"

            final_string = f"{col1:<15} {col2:<10} {col3:<10}"
                
            self.listbox.insert(END, final_string)
                    
        tax = sub * self.tax_rate
        total_with_tax = sub + tax
        
        # Update the 'Total' labels
        self.sub.set(f"Subtotal: ${sub:.2f}")
        self.tax.set(f"Tax ({self.tax_rate*100:.0f}%): ${tax:.2f}")
        self.total.set(f"Total: ${total_with_tax:.2f}")

    # empty the cart
    def clear_cart(self):
        self.cart.clear()
        self.update_cart()

    # call payment class
    def pay(self):
        sub = sum(i["price"] * i["quantity"] for i in self.cart.values())
        if sub == 0:
            return messagebox.showwarning("Empty", "Cart is empty")
        
        total_with_tax = sub * (1 + self.tax_rate)
        # open payment window
        Payment(self, total_with_tax)

    # after successfully paid, call this function to clear the cart and refresh the item grid
    def finish_sale(self):
        if self.db.record_sale(list(self.cart.values())):
            messagebox.showinfo("Success", "Sale completed!")
            self.clear_cart()
            self.refresh_item()

    # opens the EditInventory window
    def inventory(self):
        EditInventory(self, self.db)
        
    def close_app(self):
        self.db.close()
        self.destroy()


try:
    db_manager = DatabaseManager()
    window = POSSystem(db_manager)
    # keep the app running until user quti the program
    window.mainloop()
except Exception as e:
    messagebox.showerror("Fatal Error", f"The application has crashed: {e}")
