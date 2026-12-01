# SELECT, FROM Structure and the Result Set

## 1. How Does an SQL Query Produce a Result Set?

When reading data from a relational database, the most common statement is `SELECT`. At a basic level, a query answers two questions:

- **`FROM`:** Which table, view, or relational source does the input data come from?
- **`SELECT`:** Which columns or expressions should each output row contain?

Example:

~~~sql
SELECT product_id, product_name, unit_price
FROM products;
~~~

This statement requests three columns from the `products` table. The returned output is called a **result set**: a tabular result made up of rows and columns. Although it is often called a "set", a standard SQL result can contain **duplicate rows**. Furthermore, without `ORDER BY`, **row order is not guaranteed**.

Basic model:

~~~text
              Data source
            products (6 rows)
                   │
                   ▼
        FROM identifies the rows
                   │
                   ▼
     SELECT picks/computes columns
                   │
                   ▼
              RESULT SET
        ┌────────────┬────────────┐
        │ product_id │ ...        │
        ├────────────┼────────────┤
        │ 1          │ ...        │
        │ 2          │ ...        │
        │ ...        │ ...        │
        └────────────┴────────────┘
~~~

The diagram helps explain the **logical meaning** of a query; it does not mean the DBMS is forced to read every row and then pick each column in that exact physical order. The DBMS optimizer may use indexes, change the read plan, or execute multiple operations concurrently while still preserving the result according to SQL semantics.

### Fundamental Syntax

~~~sql
SELECT [DISTINCT] <column_or_expression_list>
FROM <data_source>;
~~~

The brackets `[ ]` in the syntax description indicate that `DISTINCT` is **optional**, not literal characters typed into SQL. The angle brackets `<...>` are placeholder notation for positions that must be replaced with real column or table names.

In practice, a query may also include `WHERE`, `GROUP BY`, `HAVING`, `ORDER BY`, and row limits. However, understanding `SELECT`, `FROM`, and the shape of the result set is the foundation for reading more complex constructs.

## 2. Creating Practice Data

This lesson uses two small tables: `categories` and `products`. The examples can be used across many DBMSs with near-standard SQL syntax; any differences between systems will be noted explicitly.

~~~sql
CREATE TABLE categories (
    category_id   INTEGER PRIMARY KEY,
    category_name VARCHAR(80) NOT NULL
);

CREATE TABLE products (
    product_id        INTEGER PRIMARY KEY,
    product_name      VARCHAR(100) NOT NULL,
    category_id       INTEGER NOT NULL,
    unit_price        DECIMAL(12, 2) NOT NULL,
    quantity_in_stock INTEGER NOT NULL,
    origin_country    VARCHAR(30),
    FOREIGN KEY (category_id)
        REFERENCES categories(category_id)
);

INSERT INTO categories (category_id, category_name) VALUES
    (10, 'Van phong pham'),
    (20, 'Thiet bi'),
    (30, 'Dich vu');

INSERT INTO products (
    product_id, product_name, category_id,
    unit_price, quantity_in_stock, origin_country
) VALUES
    (1, 'So tay',  10,  45000.00, 12, 'VN'),
    (2, 'But bi',  10,  12000.00, 50, 'VN'),
    (3, 'Ban phim',20, 750000.00,  4, 'CN'),
    (4, 'Chuot',   20, 250000.00,  0, NULL),
    (5, 'Cap USB', 20,  12000.00, 20, 'CN'),
    (6, 'Gia do',  20, 350000.00,  6, 'VN');
~~~

The `categories` table has three rows; the `Dich vu` category has no products yet. The `products` table has six rows; `But bi` and `Cap USB` share the same price `12000`, while `Chuot` has no `origin_country` information yet (`NULL` value).

To view the data in a predictable order:

~~~sql
SELECT
    product_id,
    product_name,
    category_id,
    unit_price,
    quantity_in_stock,
    origin_country
FROM products
ORDER BY product_id;
~~~

Result:

| product_id | product_name | category_id | unit_price | quantity_in_stock | origin_country |
| ---: | --- | ---: | ---: | ---: | --- |
| 1 | So tay | 10 | 45000.00 | 12 | VN |
| 2 | But bi | 10 | 12000.00 | 50 | VN |
| 3 | Ban phim | 20 | 750000.00 | 4 | CN |
| 4 | Chuot | 20 | 250000.00 | 0 | NULL |
| 5 | Cap USB | 20 | 12000.00 | 20 | CN |
| 6 | Gia do | 20 | 350000.00 | 6 | VN |

The table above represents `NULL` as text for ease of observation; how an SQL tool displays `NULL` may differ. The ordering here is caused by `ORDER BY product_id`, not because rows are always stored in primary-key order.

## 3. SELECT Determines What Appears in the Output

### 3.1. Selecting Columns: Projection

A **projection** selects the attributes that the query needs to return. In SQL:

~~~sql
SELECT product_id, product_name
FROM products
ORDER BY product_id;
~~~

| product_id | product_name |
| ---: | --- |
| 1 | So tay |
| 2 | But bi |
| 3 | Ban phim |
| 4 | Chuot |
| 5 | Cap USB |
| 6 | Gia do |

The source table has six columns, yet the result only has **two columns**, as determined by the `SELECT` list. Selecting fewer columns can reduce data transfer volume and avoid sending unnecessary data to the application. The DBMS may also leverage an appropriate index to avoid reading all columns from the table; actual gains depend on the query plan.

The column order of the result is determined by the order of expressions in the `SELECT` list:

~~~sql
SELECT product_name, product_id
FROM products
ORDER BY product_id;
~~~

Now the `product_name` column comes before `product_id`. **Column order** and **row order** are two different concepts: the `SELECT` list sets column order, whereas `ORDER BY` controls row order.

### 3.2. SELECT * and SELECT table.*

The `*` symbol in the `SELECT` list means retrieving the columns of the data source according to the DBMS's column-expansion rules:

~~~sql
SELECT *
FROM products;
~~~

This statement retrieves all existing columns of `products`. It can be useful when learning or exploring a table, but in stable applications you should consider explicitly listing the required columns:

~~~sql
SELECT product_id, product_name, unit_price
FROM products;
~~~

Reasons to be cautious with `SELECT *`:

- When columns are added to or removed from a table, the result shape changes; APIs, mappers, or data exports may be affected.
- Transferring large or sensitive columns that the consumer does not need increases cost or data exposure scope.
- When joining multiple tables, column names such as `category_id` may collide and become hard to access by name.
- The optimizer may have fewer opportunities to use a covering index if it has to fetch every column.

In a query with multiple sources, the `p.*` syntax retrieves all columns **belonging to the source aliased as `p`**:

~~~sql
SELECT p.*, c.category_name
FROM products AS p
JOIN categories AS c
    ON c.category_id = p.category_id
ORDER BY p.product_id;
~~~

The result has all columns of `products` followed by `category_name`. `p.*` is different from the multiplication operator `*` in an arithmetic expression.

### 3.3. Expressions in the SELECT List

`SELECT` can compute a new value for each input row. For example, inventory value equals unit price multiplied by quantity:

~~~sql
SELECT
    product_id,
    product_name,
    unit_price * quantity_in_stock AS inventory_value
FROM products
ORDER BY product_id;
~~~

| product_id | product_name | inventory_value |
| ---: | --- | ---: |
| 1 | So tay | 540000.00 |
| 2 | But bi | 600000.00 |
| 3 | Ban phim | 3000000.00 |
| 4 | Chuot | 0.00 |
| 5 | Cap USB | 240000.00 |
| 6 | Gia do | 2100000.00 |

`inventory_value` is a column **computed in the query result**, and does not need to be a stored column in the table. The data type and number of decimal digits displayed depend on the DBMS/client, though the numeric values here are as shown in the table above.

The `SELECT` list can also contain literals and function calls:

~~~sql
SELECT
    product_id,
    product_name,
    'Product' AS record_type,
    unit_price * 0.90 AS discounted_price
FROM products
ORDER BY product_id;
~~~

The value `'Product'` is repeated for each output row. `discounted_price` is computed per product. If special rounding rules must be applied for currency, the data type and appropriate rounding function usage must be explicitly defined.

### 3.4. Column Aliases with AS

`AS` assigns an **alias** to a column in the result:

~~~sql
SELECT
    product_name AS name,
    unit_price AS price,
    quantity_in_stock AS stock
FROM products
ORDER BY product_id;
~~~

| name | price | stock |
| --- | ---: | ---: |
| So tay | 45000.00 | 12 |
| But bi | 12000.00 | 50 |
| Ban phim | 750000.00 | 4 |
| Chuot | 250000.00 | 0 |
| Cap USB | 12000.00 | 20 |
| Gia do | 350000.00 | 6 |

An alias **does not rename the physical column** in the table. It only names the output expression within the scope of the query. Many systems allow omitting `AS` when defining an alias, though writing it explicitly improves readability.

Some systems support column names with spaces when quoting identifiers:

~~~sql
SELECT product_name AS "Product Name"
FROM products;
~~~

Double quotes quote **identifiers** in standard SQL; single quotes are used for **string literals**. Identifier-quoting syntax varies across PostgreSQL, MySQL, SQL Server, and other systems.

## 4. FROM Identifies the Row Source

### 4.1. A Table as the Basic Data Source

`FROM products` specifies `products` as the row source. If a statement selects columns directly from a single table without filtering, grouping, `DISTINCT`, or joins, the result row count typically equals the source row count:

~~~sql
SELECT product_name
FROM products;
~~~

With the sample data: **six output rows**, one row per product. Even when only one column is selected, each source record still contributes one output row.

You can select from another table:

~~~sql
SELECT category_id, category_name
FROM categories
ORDER BY category_id;
~~~

| category_id | category_name |
| ---: | --- |
| 10 | Van phong pham |
| 20 | Thiet bi |
| 30 | Dich vu |

The `FROM` keyword does not dictate a "row reading order"; the DBMS chooses the appropriate execution strategy.

### 4.2. Qualified Names and Table Aliases

In a DBMS with schemas, a table can be referenced by its qualified name such as `shop.products` instead of `products`. Name resolution depends on the DBMS and schema/search-path configuration.

Assigning an alias to a table makes the query concise, especially with multiple sources:

~~~sql
SELECT
    p.product_id,
    p.product_name,
    p.unit_price
FROM products AS p
ORDER BY p.product_id;
~~~

Here `p` is an alias for the `products` table **within the scope of the query**. `p.product_name` means the `product_name` column belonging to source `p`. It does not rename the actual table.

When multiple tables contain a `category_id` column, using an alias prefix avoids ambiguity:

~~~sql
SELECT
    p.product_name,
    c.category_name
FROM products AS p
JOIN categories AS c
    ON c.category_id = p.category_id
ORDER BY p.product_id;
~~~

Result:

| product_name | category_name |
| --- | --- |
| So tay | Van phong pham |
| But bi | Van phong pham |
| Ban phim | Thiet bi |
| Chuot | Thiet bi |
| Cap USB | Thiet bi |
| Gia do | Thiet bi |

`JOIN` combines rows based on the condition in `ON`. Here each product has exactly one valid category per the foreign key, so there are still six rows. When joining one-to-many relationships, the row count can increase because one row on the left matches multiple rows on the right.

### 4.3. FROM Can Contain Multiple Sources

`FROM` is not always a physical table. A source can be:

- A regular table or a view.
- The result of a subquery enclosed in parentheses, called a **derived table**.
- Tables combined using `JOIN`.
- Data sources provided by DBMS-specific constructs or functions.

Example using a subquery as a source:

~~~sql
SELECT
    x.product_name,
    x.inventory_value
FROM (
    SELECT
        product_name,
        unit_price * quantity_in_stock AS inventory_value
    FROM products
) AS x
WHERE x.inventory_value >= 500000
ORDER BY x.inventory_value DESC, x.product_name;
~~~

| product_name | inventory_value |
| --- | ---: |
| Ban phim | 3000000.00 |
| Gia do | 2100000.00 |
| But bi | 600000.00 |
| So tay | 540000.00 |

The inner query creates a two-column source with `product_name` and `inventory_value`. The outer query reads that source via alias `x` and then filters/sorts it. Most DBMSs require an alias for a derived table; syntax and rules may vary across systems.

### 4.4. CROSS JOIN Produces a Cartesian Product

When combining two tables **without a join condition**, every pair of rows can be produced:

~~~sql
SELECT
    p.product_name,
    c.category_name
FROM products AS p
CROSS JOIN categories AS c
ORDER BY p.product_id, c.category_id;
~~~

The `products` table has 6 rows and `categories` has 3 rows. `CROSS JOIN` yields **6 × 3 = 18 rows**, even though a product belongs to only one actual category. This operation is valid when you want to generate all combinations, but it is usually wrong if the goal is to match by `category_id`.

Compare this with `JOIN ... ON p.category_id = c.category_id` in the previous section, which returns only 6 rows. Accidentally omitting a join condition (in implicit join syntax or misusing `CROSS JOIN`) can cause row counts to blow up and produce incorrect data. To express relationships, prefer explicit `JOIN ... ON`.

## 5. What Exactly Does a "Result Set" Consist Of?

A result set is more than just the displayed data cells. It can be viewed through these properties:

| Property | Meaning |
| --- | --- |
| **Column count** | Depends on the items in the `SELECT` list after expanding `*` |
| **Column names** | From original column names, aliases, or DBMS-generated names for expressions |
| **Column types** | From original column types and expression type-inference rules |
| **Row count** | Depends on source row count and filtering, joining, grouping, deduplication, or aggregation |
| **Cell values** | Can be original data, computed results, or `NULL` |
| **Column order** | Follows the order of expressions in `SELECT` |
| **Row order** | Guaranteed only when an appropriate `ORDER BY` is present on the outer query |
| **Duplicate rows** | Allowed by default; `DISTINCT` removes duplicate rows from the output |

### 5.1. SELECT Does Not Automatically Remove Duplicate Rows

One difference from mathematical sets: SQL uses **bag/multiset** semantics by default in many operations, meaning results can repeat.

~~~sql
SELECT unit_price
FROM products
ORDER BY unit_price;
~~~

| unit_price |
| ---: |
| 12000.00 |
| 12000.00 |
| 45000.00 |
| 250000.00 |
| 350000.00 |
| 750000.00 |

The two rows of `12000.00` come from `But bi` and `Cap USB`. Because the query only selects `unit_price`, you can no longer see which product produced each row, yet both rows remain.

Use `DISTINCT` if you want each value to appear only once:

~~~sql
SELECT DISTINCT unit_price
FROM products
ORDER BY unit_price;
~~~

| unit_price |
| ---: |
| 12000.00 |
| 45000.00 |
| 250000.00 |
| 350000.00 |
| 750000.00 |

`DISTINCT` evaluates **all expressions in the `SELECT` list**: if two columns are selected, only rows sharing the same pair of values are treated as duplicates. `NULL` has specific SQL rules in deduplication: rows with corresponding `NULL` values can be collapsed into one row under `DISTINCT` semantics, even though the expression `NULL = NULL` does not evaluate to `TRUE`.

`DISTINCT` may require sorting or hashing to remove duplicates; do not use it by default to mask a `JOIN` bug that duplicates rows.

### 5.2. Rows Have No Default Order

This statement:

~~~sql
SELECT product_id, product_name
FROM products;
~~~

does not guarantee that product 1 comes before product 2. Although an SQL client might display rows in insertion order, primary-key order, or index order, the DBMS is free to choose a different read plan and return rows in a different order.

For deterministic ordering:

~~~sql
SELECT product_id, product_name, unit_price
FROM products
ORDER BY unit_price ASC, product_id ASC;
~~~

The order will be `But bi` (ID 2), `Cap USB` (ID 5), `So tay` (ID 1), `Chuot` (ID 4), `Gia do` (ID 6), `Ban phim` (ID 3). The two products with price `12000.00` are further ordered by `product_id`.

An `ORDER BY` on the price column alone can allow equal-priced rows to appear in any order. For pagination or stable snapshot checks, a deterministic tie-breaker—typically the primary key—is needed.

Ordering inside a subquery or view also **does not replace** `ORDER BY` on the outer query when guaranteeing final result order. SQL engines have specific rules regarding `ORDER BY` placement inside subqueries.

### 5.3. A Result Set Can Be Empty

~~~sql
SELECT product_id, product_name
FROM products
WHERE unit_price > 10000000;
~~~

With the sample data, this query returns **0 rows** yet still has two columns, `product_id` and `product_name`, in the result metadata. "No matching rows" is not the same as "syntax error".

Conversely, a query using an aggregate function **without `GROUP BY`** can return **one row** even when the input dataset is empty:

~~~sql
SELECT COUNT(*) AS matching_products
FROM products
WHERE unit_price > 10000000;
-- One row, matching_products = 0.
~~~

The row count of a result set must be understood from the entire query structure, not just the source table's row count.

### 5.4. NULL Values in the Result Set

~~~sql
SELECT product_id, product_name, origin_country
FROM products
ORDER BY product_id;
~~~

`Chuot` has `origin_country = NULL`: this represents an **unknown or missing value**, not the empty string `''` or the text `'NULL'`.

Applications reading the result set need to handle `NULL` according to data types. For instance, in JDBC, `ResultSet.getString(...)` can return `null` for an SQL `NULL` column; methods returning primitive types may need to check `wasNull()` when distinguishing between `NULL` and `0` matters.

### 5.5. An Aliased Column Does Not Mean the Table Column Changed

~~~sql
SELECT
    product_name AS display_name
FROM products;
~~~

The query produces a result column named `display_name`, but does not create a `products.display_name` column in the database. Changing the schema requires appropriate DDL such as `ALTER TABLE`, which is a separate task from `SELECT`.

## 6. Distinguishing the Logical Steps of a Query

The syntax usually puts `SELECT` before `FROM`, but to **reason about the result**, imagine `FROM` providing the row set first, then `WHERE` filtering rows, and then `SELECT` determining the values/columns of the remaining rows.

Example:

~~~sql
SELECT
    product_name,
    unit_price * quantity_in_stock AS inventory_value
FROM products
WHERE category_id = 20
  AND quantity_in_stock > 0
ORDER BY inventory_value DESC, product_name;
~~~

Interpretation:

1. `FROM products`: consider the product rows.
2. `WHERE category_id = 20 AND quantity_in_stock > 0`: keep products in category 20 that are in stock.
3. `SELECT ...`: return the name along with the computed inventory value for each remaining row.
4. `ORDER BY ...`: sort by inventory value descending.

Result:

| product_name | inventory_value |
| --- | ---: |
| Ban phim | 3000000.00 |
| Gia do | 2100000.00 |
| Cap USB | 240000.00 |

`Chuot` belongs to category 20 but has zero stock, so it does not appear.

If `GROUP BY`, `HAVING`, and aggregate functions are present, the output row count can change: a group of input rows becomes a single output row. This is a **logical processing model**, not a mandatory physical execution order enforced on the DBMS.

### 6.1. A SELECT Alias Usually Cannot Be Used in the Same-Level WHERE

The following snippet is invalid in many DBMSs because `inventory_value` is an alias declared in the same-level `SELECT` list:

~~~sql
-- Error-prone / non-portable:
SELECT unit_price * quantity_in_stock AS inventory_value
FROM products
WHERE inventory_value > 500000;
~~~

Rewrite it using the expression itself:

~~~sql
SELECT
    product_name,
    unit_price * quantity_in_stock AS inventory_value
FROM products
WHERE unit_price * quantity_in_stock > 500000
ORDER BY inventory_value DESC;
~~~

Or place the computed `SELECT` inside a subquery as in section 4.3 and filter in the outer query. Using an alias in `ORDER BY` is widely supported; do not assume that because `ORDER BY` accepts it, `WHERE` also accepts it.

### 6.2. How FROM Affects Row Count with JOIN and GROUP BY

When `FROM` contains a `JOIN`, each row on the left can match zero, one, or many rows on the right. When `GROUP BY` is used, rows in the same group are combined to compute aggregates. For example, counting products per category, including empty categories:

~~~sql
SELECT
    c.category_id,
    c.category_name,
    COUNT(p.product_id) AS product_count
FROM categories AS c
LEFT JOIN products AS p
    ON p.category_id = c.category_id
GROUP BY c.category_id, c.category_name
ORDER BY c.category_id;
~~~

| category_id | category_name | product_count |
| ---: | --- | ---: |
| 10 | Van phong pham | 2 |
| 20 | Thiet bi | 4 |
| 30 | Dich vu | 0 |

`LEFT JOIN` preserves categories that have no products yet. For the `Dich vu` group, `p.product_id` is `NULL`, so `COUNT(p.product_id)` returns 0. If `COUNT(*)` were used, the null-extended row produced by `LEFT JOIN` would still be counted and the empty category would yield 1. Therefore, you must choose the right expression in the `SELECT` list for the metric you want to compute.

## 7. SELECT Without FROM: Is It Possible?

Sometimes you want to evaluate an expression without reading data from a table:

~~~sql
SELECT 2 + 3 AS total;
~~~

PostgreSQL, MySQL, SQLite, and SQL Server support constant queries without `FROM`. In terms of output, the statement returns one column named `total` and one row with value `5`.

However, **whether `FROM` can be omitted depends on the DBMS and version**. In traditional Oracle versions, you typically write:

~~~sql
SELECT 2 + 3 AS total
FROM DUAL;
~~~

`DUAL` is a special table used to select expressions per Oracle convention. Newer Oracle versions may support syntax without `FROM` in certain contexts. You should not treat omitting `FROM` as an unconditionally portable rule.

Once `FROM products` is written, a literal in `SELECT` is repeated for **each row of the source**:

~~~sql
SELECT
    product_id,
    'OK' AS status_label
FROM products
ORDER BY product_id;
~~~

This query returns **six rows** all having `status_label` equal to `OK`, not a single row. Thus, the presence of a data source determines how many rows are processed before other operations take effect.

## 8. Application Integration and Result Set Metadata

An SQL client typically renders a result set as a grid. Applications can read the same result via a driver. JDBC example:

~~~java
String sql = """
    SELECT product_id, product_name, unit_price
    FROM products
    ORDER BY product_id
    """;

try (PreparedStatement statement = connection.prepareStatement(sql);
     ResultSet resultSet = statement.executeQuery()) {

    while (resultSet.next()) {
        int id = resultSet.getInt("product_id");
        String name = resultSet.getString("product_name");
        java.math.BigDecimal price = resultSet.getBigDecimal("unit_price");

        System.out.println(id + " - " + name + " - " + price);
    }
}
~~~

JDBC's `ResultSet` lets the application **iterate over the received rows**. Calling `next()` sequentially in the application does not mean SQL must execute inside the DBMS via a loop in that exact order; it is simply how the driver delivers results to the program.

In addition to values, the driver also exposes **metadata** such as column count, column labels, and data types. In JDBC, `ResultSetMetaData` provides this information; `getColumnLabel` generally reflects the alias in the `SELECT` list, while `getColumnName` and original-name mapping behavior can depend on the driver.

This is why applications should maintain a clear **result contract**:

- List the needed columns; control the aliases expected by mappers or APIs.
- Enforce row ordering with `ORDER BY` if the application relies on it.
- Handle the 0-row case and `NULL` values.
- Do not rely on positional column indexes from `SELECT *` when schemas may still evolve.
- When user input is involved, use parameterization (`PreparedStatement`), never concatenate data strings into SQL syntax.

### When to Use a Simple SELECT?

A `SELECT ... FROM ...` query is suitable for retrieving data from a single table or view when complex filtering or joining is not needed. Add `WHERE` when you only want a subset of rows, `JOIN` when combining relationships, `GROUP BY` when grouped results are needed, and `ORDER BY` when deterministic ordering is required. These clauses complement the basic structure rather than replacing the roles of `SELECT` and `FROM`.

## 9. Common Mistakes and Misconceptions

| Thought or Pattern | Problem | How to Handle |
| --- | --- | --- |
| "`SELECT` reads in table column order" | The `SELECT` list decides output columns and their order | List columns as needed |
| "`FROM products` always returns rows by `product_id`" | There is no default row order | Add `ORDER BY product_id` |
| "Selecting one column never produces duplicates" | SQL allows duplicate rows by default | Use `DISTINCT` when unique values are truly needed |
| "`SELECT *` is always safe for APIs" | Output columns change when the schema changes | Select explicit columns and aliases |
| "A `SELECT` alias can be used anywhere" | A same-level `WHERE` usually cannot reference `SELECT` list aliases | Repeat the expression or use a subquery |
| "Every JOIN only adds columns" | JOIN can increase, decrease, or preserve row count | Check join conditions and one-to-many relationships |
| "An empty result set is an SQL error" | A valid query can return 0 rows | Have the application handle an empty list |
| "`NULL` data is the same as an empty string" | `NULL` has its own logic and meaning | Use `IS NULL`, avoid `= NULL` comparisons |
| "`SELECT DISTINCT` fixes any duplicate" | It can hide JOIN bugs and add overhead | Find the true cause of duplicates and confirm requirements |
| "`ORDER BY` in a view guarantees outer query order" | Final output order is not guaranteed that way | Sort in the final outer query |
| "Use single quotes for aliases with spaces" | Single quotes usually represent string literals | Use your DBMS's identifier-quoting syntax |

Keep this checklist in mind before every query: **How many rows does the source have? What columns does the `SELECT` list create? Does any operation change the row count or order?**

## 10. Practice Exercises

The exercises below use the sample data from section 2. When ordered output is requested, use `ORDER BY` so verification does not depend on the execution plan.

### Exercise 1 — Select Exactly Three Columns

Write a query displaying `product_id`, `product_name`, and `quantity_in_stock` in ascending ID order.

~~~sql
SELECT
    product_id,
    product_name,
    quantity_in_stock
FROM products
ORDER BY product_id;
~~~

The result has **6 rows and 3 columns**. The stock quantities in ID order are `12, 50, 4, 0, 20, 6`.

### Exercise 2 — Create a Computed Column and Alias

Return product name and inventory value (unit price × quantity), named `inventory_value`; sort descending by inventory value, breaking ties by ID ascending.

~~~sql
SELECT
    product_name,
    unit_price * quantity_in_stock AS inventory_value
FROM products
ORDER BY inventory_value DESC, product_id ASC;
~~~

With the sample data, the order of names is `Ban phim`, `Gia do`, `But bi`, `So tay`, `Cap USB`, `Chuot`.

### Exercise 3 — Distinguish SELECT from SELECT DISTINCT

Do the two queries return the same number of rows?

~~~sql
SELECT unit_price
FROM products;

SELECT DISTINCT unit_price
FROM products;
~~~

**Answer:** No. The first query returns **6 rows**; the `DISTINCT` query returns **5 rows** because two products have the price `12000.00`. Neither query guarantees row order due to the lack of `ORDER BY`.

### Exercise 4 — Filter the Source Before Shaping the Output

Retrieve the name and price of products in category 20 that are in stock, sorted by `product_id` ascending.

~~~sql
SELECT product_name, unit_price
FROM products
WHERE category_id = 20
  AND quantity_in_stock > 0
ORDER BY product_id;
~~~

The result has **3 rows**: `Ban phim`, `Cap USB`, `Gia do`. `Chuot` is excluded because `quantity_in_stock = 0`.

### Exercise 5 — JOIN Returns Additional Information from Another Source

Return `product_id`, product name, and category name for all products in ascending ID order.

~~~sql
SELECT
    p.product_id,
    p.product_name,
    c.category_name
FROM products AS p
JOIN categories AS c
    ON c.category_id = p.category_id
ORDER BY p.product_id;
~~~

The result has **6 rows and 3 columns**. Explain why adding the `categories` table does not produce 18 rows: the `ON` condition only keeps row pairs with matching category IDs, unlike `CROSS JOIN`.

### Exercise 6 — Predict Row Counts

From the sample data, predict the row count for each statement:

~~~sql
-- A
SELECT product_name FROM products;

-- B
SELECT DISTINCT category_id FROM products;

-- C
SELECT p.product_id, c.category_id
FROM products AS p CROSS JOIN categories AS c;

-- D
SELECT product_id FROM products WHERE unit_price > 10000000;

-- E
SELECT COUNT(*) AS n FROM products WHERE unit_price > 10000000;
~~~

**Answer:** A = 6, B = 2, C = 18, D = 0, E = 1 row containing `n = 0`. B has two category IDs appearing in `products`, namely `10` and `20`; `30` is in `categories` but does not appear in the products table.

### Exercise 7 — Find the Bug in the Query

What is wrong with the following snippet?

~~~sql
SELECT
    product_name,
    unit_price * quantity_in_stock AS inventory_value
FROM products
WHERE inventory_value > 1000000;
~~~

**Hint:** the `inventory_value` alias is generally not available in a same-level `WHERE` clause. Rewrite:

~~~sql
SELECT
    product_name,
    unit_price * quantity_in_stock AS inventory_value
FROM products
WHERE unit_price * quantity_in_stock > 1000000
ORDER BY product_id;
~~~

Result: `Ban phim` and `Gia do`.

## 11. Conclusion

`FROM` identifies **the source of rows** that the query operates on; `SELECT` defines **the columns and expressions** exposed in each result row. A result set has a well-defined column structure, can contain `NULL` and duplicate rows, and has no guaranteed row order without `ORDER BY`. Operations such as `WHERE`, `JOIN`, `DISTINCT`, `GROUP BY`, or aggregates can alter the output row count relative to the source.

When writing your first queries, select **explicit columns**, use meaningful aliases, specify the right `FROM` source, verify the expected row count, and add `ORDER BY` if the output needs deterministic ordering. Mastering these points makes it easier to read complex SQL accurately and design reliable data contracts with applications.
