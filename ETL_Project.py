import pandas as pd
import mysql.connector
import numpy as np 

#create connection to database
conn = mysql.connector.connect(
    host = 'localhost',
    user = 'root',
    password = 'system',
    database = 'ecomm'
)

#create dataframes for CSV files
products_df = pd.read_csv("D:\\Projects\\ETL project\\products_data.csv")
#print(products_df.info())
users_df = pd.read_csv("D:\\Projects\\ETL project\\users_data.csv")
#print(users_df.info())
orders_df = pd.read_csv("D:\\Projects\\ETL project\\orders_data.csv")
#print(orders_df.info())

# create dataframes from excel files 
payments_df = pd.read_excel("D:\\Projects\\ETL project\\payments_data.xlsx", engine = 'openpyxl')
#engine - a driver which helps to connect with Excel
reviews_df = pd.read_excel("D:\\Projects\\ETL project\\reviews_data.xlsx", engine = 'openpyxl')
print("Success")

# transform - cleaning of data - change datatypes, removes duplicates, fill null values
# in each case original data frames is modified 
# fill tha null values with proper values
# ----Product Table----
products_df = products_df.fillna(
    {
        'Description':'No Description',
        'category':'Miscellaneous'
    }
)
# dictionary passed to fillna key - column name, value, - value to be filled where it is null
products_df['Price'] = pd.to_numeric(products_df['Price'],errors = 'coerce').fillna(0.0).round(2)
#to_numeric - convert the data to numeric datatype 
# error = coerce - where ever data cannot be converted to given datatype show as error. will convert it to NULL value
# round(2) - will get value till 2 decimal places
products_df['StockQuantity'] = pd.to_numeric(products_df['StockQuantity'],errors = 'coerce').fillna(0).astype(int)
#astype() - checks that the value added is fo given datatype
print(products_df)

# ----User Table----
# invalid email id's in User table
#function to generate random emailid
def generate_unique_email(index):
    return f'unknown{index}@example.com'

#index - row number in dataframe
#apply() - a higher order function allows to apply another function across in a df
#axis = 1 - will twll the function works for rows
# row.name - will return index number of row 
users_df['Email'] = users_df.apply(
    lambda row : row['Email'] if '@' in row['Email'] and '.' in row['Email'] else generate_unique_email(row.name+1),axis = 1)

print(users_df)

# ----ORDERS TABLE----
orders_df = orders_df.fillna(
    {
        'TotalAmount':0.0,
    }
)

orders_df['OrderDate'] = orders_df['OrderDate'].str.strip()
#strip() will remove extra white speaces
orders_df['OrderDate'] = pd.to_datetime(orders_df['OrderDate'], errors = 'coerce')
# the string replaced with null value NaT
orders_df['OrderDate'] = orders_df['OrderDate'].fillna(pd.Timestamp('1970-01-01'))
#timestamp - datatype of SQL null values replaced with given date
orders_df['OrderDate'] = orders_df['OrderDate'].dt.strftime('%Y-%m-%d')
#strftime - will convert dates to yyyy-mm-dd

#create original dates id for mapping - a new column 
orders_df["OldOrderID"] = range(1001,1001+len(orders_df))
print(orders_df)

# PAYMENT TABLE

payments_df = payments_df.fillna(
    {
        'Amount':0.0,
    }
)
payments_df['PaymentDate'] = pd.to_datetime(payments_df['PaymentDate'], errors = 'coerce',format = '%Y-%m-%d').fillna(pd.Timestamp('1970-01-01'))
payments_df['PaymentDate'] = payments_df['PaymentDate'].dt.strftime('%Y-%m-%d')
payments_df['PaymentMethod'] = payments_df['PaymentMethod'].replace('InvalidMethod','Unknown')

print(payments_df)

#reviews table

reviews_df = reviews_df.fillna(
    {
        'ReviewText':'No Review Available'
    }
)

reviews_df['Rating'] = reviews_df['Rating'].replace('InvalidRating',0)
reviews_df['Rating'] = pd.to_numeric(reviews_df['Rating'])
print(reviews_df)
print("Transformed Successfully")

# load
cursor = conn.cursor()
# delete previous record - to avoid duplication 
tables_to_clear = ['reviews','payments','orders','users','products']
for table in tables_to_clear:
    cursor.execute(f'delete from {table}')
conn.commit()
print("successful")

products_df.head()

product_id_mapping = {} #empty dictionary to stores products ids
# stores new products_id assigning by system 
for index,row in products_df.iterrows():
    #index - holds index number or each row
    #iterrow - will loop through each row
    cursor.execute(''' insert into products (product_name,description,price, stock_qyt, category)
    values (%s,%s,%s,%s,%s)''',(row['ProductName'],row['Description'],row['Price'],row['StockQuantity'],row['Category']))
    product_id_mapping[index +1]= cursor.lastrowid
conn.commit()
print(product_id_mapping)

user_id_mapping = {}
for index,row in users_df.iterrows():
    cursor.execute(''' insert into users (username, email, address, password)values (%s,%s,%s,%s)''',
                   (row['UserName'],row['Email'],row['Address'],row['Password']))
    user_id_mapping[index +1]= cursor.lastrowid
conn.commit()
print(user_id_mapping)

order_id_mapping = {}

for index,row in orders_df.iterrows():
    cursor.execute('''insert into orders(user_id, order_date,total_amt,email) values (%s,%s,%s,%s)''',(int(row['UserID']),row["OrderDate"],row['TotalAmount'],row["Email"]))
    order_id_mapping[row['OldOrderID']] = cursor.lastrowid
conn.commit()
print(order_id_mapping)

payments_df['OrderID'] = payments_df['OrderID'].map(order_id_mapping)
payments_df = payments_df.dropna(subset=["OrderID"])

for index,row in payments_df.iterrows():
    cursor.execute('''insert into payments (order_id, payment_method, pay_date, amount) values (%s,%s,%s,%s)''',
                  (int(row['OrderID']), row['PaymentMethod'],row['PaymentDate'],row['Amount']))
conn.commit()
print("Added successfully")

reviews_df['UserID'] = reviews_df['UserID'].map(user_id_mapping)
print(reviews_df['UserID'])
reviews_df['ProductID'] = reviews_df['ProductID'].map(product_id_mapping)
print(reviews_df['ProductID'])
reviews_df = reviews_df.dropna(subset=["ProductID", "UserID"])
print(reviews_df)
for index, row in reviews_df.iterrows():
    product_id = product_id_mapping.get(index)
    user_id = user_id_mapping.get(index)
    cursor.execute('''insert into reviews (product_id, user_id, rating, review_text) values (%s,%s,%s,%s)''',
                  (int(row['ProductID']), int(row['UserID']),int(row['Rating']), row['ReviewText']))

conn.commit()

#verify that correct number records are added to database
cursor = conn.cursor()
def verify_record_count(table_name,expected_count):
    try:
        cursor.execute(f'select count(*) from {table_name}') #returns a tuple with single value
        count = cursor.fetchone()[0]
        if count == expected_count :
            print(f'{table_name} verification passed: {count} records')
        else :
            print(f'{table_name} verification failed: {count} records')
    except Exception as e:
        print(f"Error verifying {table_name}: {e}")

verify_record_count('products',len(products_df))
verify_record_count('users',len(users_df))
verify_record_count('orders',len(orders_df))
verify_record_count('payments',len(payments_df))
verify_record_count('reviews',len(reviews_df))

cursor.close()
conn.close()

print("ETL Process Completed Successfully!")