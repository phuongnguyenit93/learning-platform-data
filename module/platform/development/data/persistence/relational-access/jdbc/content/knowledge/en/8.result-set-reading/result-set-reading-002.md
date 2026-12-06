# Iterating Rows with next() and Handling Empty Result Sets in JDBC

In **JDBC (Java Database Connectivity)**, Java applications querying relational databases typically receive data through a **ResultSet**. Unlike a Java list where the first element can be accessed immediately, ResultSet uses a **cursor** to locate the current data row. Before reading values from a row, the program usually must call **next()**.

Understanding **ResultSet.next()** properly solves two very common scenarios: **iterating over multiple records** and **handling queries that return no records**. If written incorrectly, an application may skip the first row, read data when the cursor is not valid, or confuse "no data found" with "query failed".

## 1. What Is ResultSet and Where Does It Fit in the JDBC Flow?

For a SELECT query, the typical workflow is:

~~~mermaid
flowchart LR
    A[Connection] --> B[PreparedStatement]
    B --> C[executeQuery]
    C --> D[ResultSet]
    D --> E[next]
    E --> F{Is there a next row?}
    F -- Yes --> G[Read columns using getXxx]
    G --> E
    F -- No --> H[Finish and close resources]
~~~

Example query:

~~~sql
SELECT id, name, price
FROM products
WHERE active = ?
ORDER BY id
~~~

In Java:

~~~java
String sql = "SELECT id, name, price " +
             "FROM products WHERE active = ? ORDER BY id";

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setBoolean(1, true);

    try (ResultSet resultSet = statement.executeQuery()) {
        while (resultSet.next()) {
            long id = resultSet.getLong("id");
            String name = resultSet.getString("name");
            java.math.BigDecimal price = resultSet.getBigDecimal("price");
            System.out.println(id + " - " + name + " - " + price);
        }
    }
}
~~~

The example assumes the **connection** variable is an open Connection and the **products** table has the columns used in the query. Here, the **PreparedStatement** and **ResultSet** created by the code are closed automatically via **try-with-resources**. Ownership of closing the Connection depends on where it is managed; if the Connection is passed in from outside, the code does not close the Connection itself.

The **executeQuery()** method executes the query and returns a ResultSet to read. The result set may have **0, 1, or many rows**. When SELECT matches 0 rows, the method normally still returns a valid ResultSet, but the first call to **next()** returns **false**.

## 2. Cursor Position Before and After Each Call to next()

With the commonly used forward-only ResultSet (**TYPE_FORWARD_ONLY**), the cursor starts at the position **before the first row**. Each time **next()** is called, JDBC attempts to move the cursor to the next row.

Suppose the query returns three rows ordered by id = 10, 20, 30:

~~~text
Right when ResultSet is obtained:
  [cursor before first row]  [id=10]  [id=20]  [id=30]

1st next() call -> true:   [id=10]  <-- cursor
2nd next() call -> true:   [id=20]  <-- cursor
3rd next() call -> true:   [id=30]  <-- cursor
4th next() call -> false:  [after last row]
~~~

Meaning of the return value:

| Value from next() | Cursor state | Can columns be read with getXxx()? |
| --- | --- | --- |
| **true** | Positioned on a valid data row | **Yes**. |
| **false** on the very first call | No rows in the result | **No**. |
| **false** after reading all rows | No next row remains | **No**. |

The **next()** method can throw **SQLException** when JDBC encounters an error. This exception is a **query/data-reading error**, completely different from returning **false** because no rows remain.

Right after receiving a ResultSet, there is no "current row" to read yet. The following example is wrong:

~~~java
try (ResultSet resultSet = statement.executeQuery()) {
    // WRONG: the cursor has not been moved onto a row by next().
    String name = resultSet.getString("name");
}
~~~

The right way:

~~~java
try (ResultSet resultSet = statement.executeQuery()) {
    if (resultSet.next()) {
        String name = resultSet.getString("name");
        System.out.println(name);
    }
}
~~~

After **next()** returns **false**, you must also not continue calling **getString()**, **getLong()**, or other column getters on a "current row" that is no longer valid.

## 3. Iterating All Rows with while (resultSet.next())

If a query can return multiple records, the standard pattern is:

~~~java
try (ResultSet resultSet = statement.executeQuery()) {
    while (resultSet.next()) {
        // Each iteration is positioned on a valid row.
        long id = resultSet.getLong("id");
        String name = resultSet.getString("name");
        // Process the current row.
    }
}
~~~

Why use **while**:

1. **next()** both checks whether a next row exists and **moves** the cursor.
2. If a row exists, the loop body processes that exact row.
3. When rows are exhausted, next() returns false and the loop stops.
4. If the result is empty, the loop body **runs zero times**, causing no row-access errors.

For large datasets, rows can be processed one by one during iteration instead of loading everything into a List. However, actual streaming capability, data prefetching, and fetch size depend on the JDBC driver, SQL statement, and connection configuration.

### Example: Fetching a Product List into a List

In an application with a product listing page, it is often necessary to map a ResultSet to Java objects to return to the business layer:

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;

public final class ProductReader {
    public static final class Product {
        public final long id;
        public final String name;
        public final BigDecimal price;

        public Product(long id, String name, BigDecimal price) {
            this.id = id;
            this.name = name;
            this.price = price;
        }
    }

    public List<Product> findActiveProducts(Connection connection)
            throws SQLException {
        String sql = "SELECT id, name, price FROM products " +
                     "WHERE active = ? ORDER BY id";
        List<Product> products = new ArrayList<>();

        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setBoolean(1, true);

            try (ResultSet resultSet = statement.executeQuery()) {
                while (resultSet.next()) {
                    Product product = new Product(
                            resultSet.getLong("id"),
                            resultSet.getString("name"),
                            resultSet.getBigDecimal("price"));
                    products.add(product);
                }
            }
        }
        return products;
    }
}
~~~

If there are no active products, the method returns an **empty List**, not null. The caller can check **products.isEmpty()**. If there are multiple rows, each row is converted into a Product. Closing the ResultSet does not affect the Product objects already created.

If the data volume is huge, returning the entire List can consume a lot of memory; in that case consider **pagination**, **row limiting**, or row-by-row processing via a callback while the ResultSet remains open.

## 4. Handling Empty Results with the First Call to next()

An empty result means **the SELECT statement executed but found no rows matching the condition**. This is usually a normal business scenario, such as:

- Looking up a product by a non-existent ID.
- Filtering orders for a customer who has never placed an order.
- Searching for records in a time range with no data.
- Looking up an unregistered email address.

Example:

~~~sql
SELECT id, email
FROM customers
WHERE id = 999999
~~~

If no customer matches, conceptual representation:

~~~text
ResultSet with row count = 0
    |
    +-- resultSet.next() -> false
    |
    +-- Do not call getLong("id") or getString("email")
~~~

Pattern for checking an empty result:

~~~java
try (ResultSet resultSet = statement.executeQuery()) {
    if (!resultSet.next()) {
        System.out.println("No records found.");
    } else {
        System.out.println("First record: " +
                           resultSet.getString("email"));
    }
}
~~~

In the **else** branch, the cursor is already on the first row, so columns can be read immediately. If the query has multiple rows, this example reads only the **first row**, since next() has not been called again.

### When Looking Up by Unique Key, Optional Is a Good Choice

If querying by primary key and expecting at most one row, you can return an **Optional**:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;

public Optional<String> findEmailById(Connection connection, long id)
        throws SQLException {
    String sql = "SELECT email FROM customers WHERE id = ?";

    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setLong(1, id);
        try (ResultSet resultSet = statement.executeQuery()) {
            if (!resultSet.next()) {
                return Optional.empty();
            }
            return Optional.ofNullable(resultSet.getString("email"));
        }
    }
}
~~~

This assumes the **id** column is a unique key and **email** can be NULL. Note that **Optional.empty()** in this example can carry **two meanings**: either the customer does not exist, or the customer exists but email is SQL NULL. If the application must distinguish between these two cases, return **Optional<Customer>** (an object representing the whole record) rather than an Optional of a nullable column.

When uniqueness is guaranteed and the selected column has a **NOT NULL** constraint, an Optional of the column value can be clear enough.

## 5. Want to Check for Empty and Still Iterate All Rows?

A common mistake is calling **next()** to "check if rows exist" and then running a **while (next())** loop:

~~~java
try (ResultSet resultSet = statement.executeQuery()) {
    if (resultSet.next()) {
        // WRONG: the next() in if already moved the cursor to the first row.
        // The while loop below starts from the SECOND row.
        while (resultSet.next()) {
            System.out.println(resultSet.getLong("id"));
        }
    }
}
~~~

For a single-row result, this snippet **prints no rows**. For three rows, it prints only the second and third rows.

There are two ways to fix this:

**Approach A — Let the while loop handle empty results itself, using a flag variable:**

~~~java
boolean found = false;

try (ResultSet resultSet = statement.executeQuery()) {
    while (resultSet.next()) {
        found = true;
        System.out.println(resultSet.getLong("id"));
    }
}

if (!found) {
    System.out.println("No matching records.");
}
~~~

**Approach B — Use if to check the first row, then do-while so the first row is not skipped:**

~~~java
try (ResultSet resultSet = statement.executeQuery()) {
    if (!resultSet.next()) {
        System.out.println("Empty result.");
    } else {
        do {
            System.out.println(resultSet.getLong("id"));
        } while (resultSet.next());
    }
}
~~~

In **Approach B**, upon entering the else branch, the cursor is on the first row. **do-while** processes this row first, and only then calls next() to move to the next row. Both approaches work for 0, 1, and multiple rows.

In most cases where you simply need to read all rows, **while (resultSet.next())** is the most concise and readable option. Only add a **found** variable or an empty-check branch when business logic needs a separate notification.

## 6. Do Not Confuse an Empty Result Set with a Column Having SQL NULL

These two situations are very different:

1. **No rows:** the first next() returns false.
2. **Row exists, but a column has SQL NULL:** next() returns true, while the corresponding column getter returns null or the primitive type's default value.

Example query:

~~~sql
SELECT id, phone
FROM customers
WHERE id = ?
~~~

Suppose there is a customer with id = 7, but **phone IS NULL**. Then:

~~~java
try (ResultSet resultSet = statement.executeQuery()) {
    if (resultSet.next()) {
        // Row exists, even though phone may be NULL.
        long id = resultSet.getLong("id");
        String phone = resultSet.getString("phone");

        if (phone == null) {
            System.out.println("Customer " + id +
                               " has not provided a phone number.");
        }
    } else {
        System.out.println("Customer does not exist.");
    }
}
~~~

If a column has an integer SQL type and the application reads it with **getInt()** or **getLong()**, JDBC returns **0** when the column value is NULL; you need to call **wasNull()** immediately after the getter to distinguish SQL NULL from an actual 0:

~~~java
int rewardPoints = resultSet.getInt("reward_points");
boolean missingPoints = resultSet.wasNull();

if (missingPoints) {
    System.out.println("Points have no data yet (SQL NULL).");
} else {
    System.out.println("Points: " + rewardPoints);
}
~~~

**wasNull()** indicates whether *the value of the column just read* was SQL NULL; if another column is read between getInt() and wasNull(), the check may no longer reflect the original column.

The **getString()** method returns **null** for SQL NULL, so it can be checked directly. With some drivers supporting appropriate type mapping, **getObject()** can return a nullable Java object; you must check the SQL type, requested Java type, and driver capabilities.

## 7. An Empty Result Does Not Mean the SQL Statement Failed

These are three outcome categories to separate in the data access layer:

| Situation | Sign | How should the application handle it? |
| --- | --- | --- |
| Matching rows exist | next() returns **true** | Read data and convert into business results. |
| No matching rows | First next() returns **false** | Return **Optional.empty()**, an empty List, or a not-found message depending on the API. |
| SQL/connection/driver error | executeQuery(), next(), or getter throws **SQLException** | Log/propagate the error appropriately, possibly rolling back the transaction. |

Do not catch every SQLException and return an empty List:

~~~java
// DO NOT DO THIS: hides failures as if the database had no data.
try {
    return loadProducts(connection);
} catch (SQLException error) {
    return java.util.Collections.emptyList();
}
~~~

If the database connection drops or a column name in SQL is wrong, **returning an empty List** misleads the caller into thinking the query succeeded and there are no products.

Instead, let **SQLException** propagate to the layer responsible for handling it, or map it to a semantically clear application exception while preserving the cause.

### Note on COUNT(*)

A **SELECT COUNT(*)** without GROUP BY usually returns **one row** containing the total count, even when no records match the condition:

~~~sql
SELECT COUNT(*) AS total
FROM products
WHERE active = ?
~~~

When there are no active products:

~~~text
resultSet.next() -> true
resultSet.getLong("total") -> 0
~~~

Therefore, **a count of 0** is not always an **empty ResultSet**. With a GROUP BY query, the result set can be empty when no groups match. You need to understand **the shape of the SQL result** before deciding how to handle it.

## 8. Reading One Row vs. Multiple Rows: Choosing the Right Pattern

| Query need | Iteration pattern | Suggested return value |
| --- | --- | --- |
| Look up one record by primary key | **if (rs.next())** | **Optional<Entity>** |
| Fetch all products matching a condition | **while (rs.next())** | **List<Entity>**, possibly empty |
| Iterate and stream-process row by row | **while (rs.next())** | Invoke callback/consumer while resources are open |
| Detect empty and iterate all rows | **while** + found variable; or **if** + **do-while** | Return results and whether data existed |
| Read an aggregate count from COUNT(*) | Check **rs.next()**, read total column | Integer, possibly 0 |

### What If Exactly One Row Is Expected?

If business logic requires **at most one record** and the SQL is not guaranteed by a unique key, you can check for a second row to detect an unexpected result:

~~~java
try (ResultSet resultSet = statement.executeQuery()) {
    if (!resultSet.next()) {
        return java.util.Optional.empty();
    }

    String email = resultSet.getString("email");

    if (resultSet.next()) {
        throw new SQLException("Multiple records found, but only one was expected.");
    }

    return java.util.Optional.ofNullable(email);
}
~~~

This pattern is suitable when uniqueness needs to be verified and **email** has a NOT NULL constraint, or when turning a null value into Optional.empty() is acceptable. If you want to fully distinguish a row with a null column from no row, return an object that includes the identifier field.

**ORDER BY** is necessary if the application cares about record order. Without ORDER BY, the order of rows returned by SQL is generally not guaranteed; "taking the first row" cannot be treated as taking the newest or smallest row.

## 9. Resource Lifecycle While Iterating a ResultSet

A ResultSet typically depends on the **Statement** that created it and the corresponding **Connection**. When a Statement is closed, the current ResultSet associated with that Statement is also closed. Therefore, never return a ResultSet from a method after closing the Statement:

~~~java
// WRONG: statement is closed before the caller reads the ResultSet.
public ResultSet findAll(Connection connection) throws SQLException {
    try (PreparedStatement statement = connection.prepareStatement(
            "SELECT id, name FROM products")) {
        return statement.executeQuery();
    }
}
~~~

Instead, **read and map the data while the ResultSet is still open**:

~~~java
public java.util.List<String> findNames(Connection connection)
        throws SQLException {
    java.util.List<String> names = new java.util.ArrayList<>();

    try (PreparedStatement statement = connection.prepareStatement(
            "SELECT name FROM products ORDER BY name");
         ResultSet resultSet = statement.executeQuery()) {

        while (resultSet.next()) {
            names.add(resultSet.getString("name"));
        }
    }
    return names;
}
~~~

In **try-with-resources**, resources are closed in the reverse order of declaration: ResultSet, then PreparedStatement. If the method acquires the Connection itself via **DataSource.getConnection()**, it must close the Connection after finishing with the Statement and ResultSet; if the Connection is passed in by the caller, the method only borrows the Connection and does not close it.

When processing very large datasets, keeping a ResultSet open for a long time can increase the duration for which connections/cursors or DB resources are held. Consider **pagination**, **fetch size** (a hint to the driver, not a guarantee of processing in exact row batches), and closing resources as soon as work is done.

## 10. Common Mistakes When Calling next()

| Mistake | Why it happens | Fix |
| --- | --- | --- |
| Reading getString() right after executeQuery() | Cursor is before the first row. | Call next() and read only when true. |
| Using if (rs.next()) followed by while (rs.next()) | The first row has already been skipped. | Use **while** directly, or **if + do-while**. |
| Expecting next() to return row count | next() returns **boolean**, not a count. | Use COUNT(*) if counting in DB, or count during iteration. |
| Treating false from next() as an SQL error | False only means end of rows or empty set. | Handle false as a normal case, SQLException as an error. |
| Calling getters after next() returns false | No valid current row exists. | Only read when next() is true. |
| Returning null instead of an empty List without a contract | Forces caller null checks and risks NullPointerException. | For list-returning APIs, prefer an empty List. |
| Confusing SQL NULL with no record | next() true can still have NULL columns. | Check getter values and wasNull() where appropriate. |
| Closing ResultSet or Statement before finishing iteration | Cursor/resources are no longer valid. | Iterate within a try-with-resources block. |
| Reusing the same ResultSet after iterating to the end | TYPE_FORWARD_ONLY usually cannot rewind. | Re-execute the query or use a scrollable cursor if supported by driver/DB and truly needed. |
| Relying on "the first row" without ORDER BY | DB does not guarantee result order. | Specify ORDER BY according to business requirements. |

## 11. Testing with 0, 1, and Multiple Rows

When designing a method that reads data through a ResultSet, consider the following three cases:

| Rows returned by query | while (rs.next()) | if (rs.next()) | Expected behavior |
| --- | --- | --- | --- |
| **0** | Runs **0** times | **false** | Return empty or not found; do not call getters. |
| **1** | Runs **1** time | **true** once | Read the single row accurately. |
| **3** | Runs **3** times | **true** first time | while reads all 3; a single if processes only the first row. |

A very useful additional test is a **row with a NULL column**: the ResultSet may have a row, yet a reference getter returns null, or a primitive getter requires checking wasNull().

When iterating records, avoid calling next() "speculatively" from multiple different helpers. Each call to next() changes the cursor position; if one helper silently moves the cursor, the next helper may skip data. Let **a single loop or coordinator function** be responsible for advancing the cursor, while row-mapping functions only call getters on the current row.

## 12. Self-Check Questions

1. Right after executeQuery(), where is the ResultSet cursor positioned, and why can't getString() be called yet?
2. If the query returns **0 rows**, what does the first call to next() return? Does it throw an error?
3. Why can **if (rs.next())** followed by **while (rs.next())** skip the first row?
4. If looking up one customer by ID, should you use **if (rs.next())** or **while (rs.next())**? When should you check whether a second row exists?
5. Is the result of **SELECT COUNT(*)** for 0 records an empty ResultSet?
6. Does a numeric column returning **0** from getInt() guarantee that the value in the DB is 0?
7. Why should you not return a ResultSet outside the try-with-resources block that closes the Statement?
8. With a 10,000-row result, is returning a List of 10,000 elements always the best option?

**Key takeaway:** In JDBC, **next()** is the operation that both **moves the cursor** and **confirms there is a row to read**. Use **while (resultSet.next())** when you want to process every record, and **if (resultSet.next())** when you need to check existence or read a single row. **False** on the first next() means an empty result set, which is different from **SQLException** and different from a row with an SQL NULL column. Always read data while the ResultSet is still open, handle the 0-row case explicitly, and avoid extra next() calls that skip records.
