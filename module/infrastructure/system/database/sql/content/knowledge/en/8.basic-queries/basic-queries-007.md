# Referencing Tables via Schema Names and Aliases

When working with SQL, the same table name can appear in multiple **schemas**. For example, a `customers` table for current sales data may be distinct from a `customers` table in an archive area. Writing `schema_name.table_name` specifies exactly which table is used. When queries grow long or combine multiple tables, **table aliases** like `c` and `o` keep column references concise, readable, and unambiguous.

These two mechanisms serve different roles:

- A **schema name** identifies the **namespace of the table object** in the database.
- An **alias** assigns a **temporary reference name to a table within the query**, without renaming the table in the database.

This lesson belongs to **Database SQL → Basic Queries** and explains how to use schema names and aliases, how they work together in `SELECT` and `JOIN`, and common mistakes when table or column names are confused. Practice examples use **PostgreSQL**; the end of the lesson compares syntax across DBMSs.

## 1. How Are Databases, Schemas, and Tables Related?

In PostgreSQL, a connection operates against a specific **database**. Inside a database there can be multiple **schemas**, and each schema holds objects such as tables, views, functions, or sequences.

~~~text
Database: practice_db
|
|-- Schema: lesson109_sales
|    |-- customers
|    +-- orders
|
|-- Schema: lesson109_archive
|    +-- customers
|
|-- Schema: public
     +-- ... (other objects if any)
~~~

The name `customers` can exist simultaneously in both schemas because the qualified names of the two tables differ:

~~~sql
lesson109_sales.customers
lesson109_archive.customers
~~~

This is the notation for **object names** in `schema.table` form, not two complete SQL statements.

In a `SELECT` statement, write:

~~~sql
SELECT *
FROM lesson109_sales.customers;
~~~

This means "read the `customers` table in the `lesson109_sales` schema". `lesson109_sales` is the schema name; `customers` is the table name. The dot `.` separates identifier components.

### Why Separate Schemas?

Schemas help group objects by function or administrative boundary, such as `sales`, `hr`, or `reporting`. They also support managing privileges per namespace. However, **qualifying a schema name alone does not grant access**: the account must still hold the appropriate privileges on both schema and table.

In PostgreSQL, `public` is commonly a pre-existing schema, though privilege settings and the default schema should never be guessed from the database name. Use the inspection queries in section 7/10 to verify the exact environment you are working in.

## 2. Preparing Practice Data Across Two Schemas

The following examples use two schemas, `lesson109_sales` and `lesson109_archive`, in a **dedicated practice PostgreSQL database**. You need an account with privileges to create schemas and tables. Run the initialization block **once** in a database that does not already have objects with these names:

~~~sql
CREATE SCHEMA lesson109_sales;
CREATE SCHEMA lesson109_archive;

CREATE TABLE lesson109_sales.customers (
    customer_id INTEGER PRIMARY KEY,
    customer_name VARCHAR(80) NOT NULL,
    city VARCHAR(60) NOT NULL
);

CREATE TABLE lesson109_archive.customers (
    customer_id INTEGER PRIMARY KEY,
    customer_name VARCHAR(80) NOT NULL,
    city VARCHAR(60) NOT NULL
);

CREATE TABLE lesson109_sales.orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL
        REFERENCES lesson109_sales.customers(customer_id),
    total_amount NUMERIC(12, 2) NOT NULL
        CHECK (total_amount >= 0)
);

INSERT INTO lesson109_sales.customers
    (customer_id, customer_name, city)
VALUES
    (1, 'An',   'Ho Chi Minh'),
    (2, 'Binh', 'Da Nang'),
    (3, 'Chi',  'Ha Noi');

INSERT INTO lesson109_archive.customers
    (customer_id, customer_name, city)
VALUES
    (1, 'An cu', 'Hue'),
    (4, 'Dung',  'Can Tho');

INSERT INTO lesson109_sales.orders
    (order_id, customer_id, total_amount)
VALUES
    (1001, 1, 120.00),
    (1002, 1,  80.00),
    (1003, 2, 250.00);
~~~

After initialization:

| Table | Contents |
| --- | --- |
| `lesson109_sales.customers` | Three current customers: An (ID 1), Binh (ID 2), Chi (ID 3) |
| `lesson109_archive.customers` | Two archived customers: An cu (ID 1), Dung (ID 4) |
| `lesson109_sales.orders` | Three orders; An has two orders, Binh has one order, Chi has none |

In the orders table, the foreign key specifies `REFERENCES lesson109_sales.customers(customer_id)` to identify the referenced customer table unambiguously. The `customers` tables in the two schemas are **two independent objects**; sharing `customer_id = 1` does not make them the same row.

## 3. Referencing Tables Using Schema Names

### 3.1. Querying the Table in the Lesson's Current Schema

~~~sql
SELECT customer_id, customer_name, city
FROM lesson109_sales.customers
ORDER BY customer_id;
~~~

Expected result:

| customer_id | customer_name | city |
| ---: | --- | --- |
| 1 | An | Ho Chi Minh |
| 2 | Binh | Da Nang |
| 3 | Chi | Ha Noi |

### 3.2. Querying a Table with the Same Name in Another Schema

~~~sql
SELECT customer_id, customer_name, city
FROM lesson109_archive.customers
ORDER BY customer_id;
~~~

Result:

| customer_id | customer_name | city |
| ---: | --- | --- |
| 1 | An cu | Hue |
| 4 | Dung | Can Tho |

Both queries read from `customers`, but **different schemas mean different tables**. This is the biggest advantage of fully qualifying `schema.table`: the query does not depend on which schema the SQL Editor currently prioritizes.

### 3.3. Schema-Qualified Table Syntax in Other Clauses

Schema names are also used in other object reference positions, not just `FROM`:

~~~sql
-- Schema names in JOIN.
SELECT s.customer_name, a.customer_name
FROM lesson109_sales.customers AS s
JOIN lesson109_archive.customers AS a
    ON s.customer_id = a.customer_id;
~~~

Or in data-modifying statements (read for syntax illustration only; do not run against data you want to keep):

~~~sql
UPDATE lesson109_sales.customers
SET city = 'Da Nang'
WHERE customer_id = 2;
~~~

That `UPDATE` modifies **the table in `lesson109_sales`**, without touching `lesson109_archive.customers`. Because it mutates real data, confirm the target and `WHERE` condition before running.

## 4. When Omitting the Schema: PostgreSQL Uses search_path

A short query like:

~~~sql
SELECT customer_id, customer_name
FROM customers;
~~~

omits the schema name. In PostgreSQL, the DBMS searches for `customers` according to the session's **`search_path`** and related name-resolution rules. If multiple schemas contain a table with that name, the table in the schema found **first** is referenced.

Check configuration and context:

~~~sql
SHOW search_path;
SELECT current_schema();
SELECT current_schemas(true);
~~~

- `SHOW search_path` displays the search path setting.
- `current_schema()` returns the current schema per PostgreSQL's default schema selection rules.
- `current_schemas(true)` lists the effective schemas in the search path, including implicitly searched system schemas.

Do not assume the default is always `public`: settings can vary by role, database, session, or `SET` statements.

### 4.1. Demonstrating Table Resolution via search_path

To avoid permanently changing your practice session configuration, this example uses `SET LOCAL` inside a PostgreSQL transaction:

~~~sql
BEGIN;

SET LOCAL search_path TO lesson109_sales, public;

SELECT customer_id, customer_name
FROM customers
ORDER BY customer_id;

ROLLBACK;
~~~

The result contains **An, Binh, Chi**: PostgreSQL finds `customers` in `lesson109_sales`. After `ROLLBACK`, the `SET LOCAL` setting expires when the transaction ends.

Switch the leading schema:

~~~sql
BEGIN;

SET LOCAL search_path TO lesson109_archive, public;

SELECT customer_id, customer_name
FROM customers
ORDER BY customer_id;

ROLLBACK;
~~~

This time `FROM customers` reads **An cu, Dung** because the table in `lesson109_archive` is found first.

**Key point:** simply changing `search_path` can make **the exact same unqualified SQL return data from a different table**. For SQL that must clearly distinguish live tables from archive tables, writing `schema.table` explicitly is much safer.

### 4.2. Does an Explicit Schema Name Depend on search_path?

~~~sql
SELECT customer_id, customer_name
FROM lesson109_sales.customers
ORDER BY customer_id;
~~~

Because the schema name is explicitly specified, changing the schema search order **does not redirect this reference** to `lesson109_archive.customers`.

Still, a qualified identifier must satisfy these requirements: the schema and table must actually exist in the connected database, their names must be spelled accurately, and the account must have privileges to access them.

### 4.3. search_path Also Affects Object Creation

In PostgreSQL, writing `CREATE TABLE unqualified_name (...)` without a schema typically creates the table in the first suitable schema on `search_path`, depending on privileges and settings. Therefore, when creating practice tables or migrations, specify the target schema explicitly:

~~~sql
CREATE TABLE lesson109_sales.demo_notes (
    note_id INTEGER PRIMARY KEY,
    note_text TEXT
);
~~~

This is a standalone DDL example: it creates a real table if executed. Its purpose is to show how to specify a new table's location; you do not need to run it for the exercises below.

In systems with multiple schemas and accounts, configure `search_path` intentionally. Never casually place schemas where untrusted accounts can create objects onto a critical application's search path.

## 5. What Is a Table Alias?

An alias is a short name assigned to an object in the `FROM` or `JOIN` clause of the **current query**.

~~~sql
SELECT c.customer_id, c.customer_name
FROM lesson109_sales.customers AS c
WHERE c.city = 'Da Nang';
~~~

In this statement:

- `lesson109_sales`: the table's schema.
- `customers`: the table name.
- `c`: **table alias** created by `AS c`.
- `c.customer_id` and `c.city`: column references qualified via the alias.

The result is one customer: **Binh** (ID 2).

`AS` can usually **be omitted** when defining a table alias in PostgreSQL:

~~~sql
SELECT c.customer_id, c.customer_name
FROM lesson109_sales.customers c
WHERE c.city = 'Da Nang';
~~~

`FROM lesson109_sales.customers AS c` and `FROM lesson109_sales.customers c` mean the same thing here. Writing `AS` explicitly helps beginners spot where the alias is declared.

### An Alias Is Neither a Schema Name Nor a Table Rename

After running `SELECT ... FROM lesson109_sales.customers AS c`, the actual table **remains** `lesson109_sales.customers`. A subsequent query does not know what `c` is:

~~~sql
-- WRONG if run alone: c is not a real table/schema.
SELECT * FROM c;
~~~

To reuse an alias, declare it again in the new query. An alias is scoped to the query expression, not a `RENAME TABLE` command or view definition.

## 6. Why Do JOINs Usually Need Aliases?

When joining customers with orders, both tables have a `customer_id` column. If you only write `customer_id`, the DBMS cannot tell which table's column you mean.

Example that fails in PostgreSQL:

~~~sql
-- WRONG: customer_id exists in both c and o.
SELECT customer_id, customer_name, order_id
FROM lesson109_sales.customers AS c
JOIN lesson109_sales.orders AS o
    ON c.customer_id = o.customer_id;
~~~

This raises an error like `column reference "customer_id" is ambiguous`. Fix it by qualifying the column with an alias:

~~~sql
SELECT
    c.customer_id,
    c.customer_name,
    o.order_id,
    o.total_amount
FROM lesson109_sales.customers AS c
JOIN lesson109_sales.orders AS o
    ON o.customer_id = c.customer_id
ORDER BY c.customer_id, o.order_id;
~~~

Result:

| customer_id | customer_name | order_id | total_amount |
| ---: | --- | ---: | ---: |
| 1 | An | 1001 | 120.00 |
| 1 | An | 1002 | 80.00 |
| 2 | Binh | 1003 | 250.00 |

Chi has no orders, so Chi does not appear in this `INNER JOIN`.

**Schema names and aliases work together as follows:**

~~~text
FROM lesson109_sales.customers AS c
     |--------------|         |-|
      full table name        alias

JOIN lesson109_sales.orders AS o
     |-----------|          |-|
    full table name        alias

ON c.customer_id = o.customer_id
   |                |
   column from c    column from o
~~~

The schema specifies **which table**, while the alias specifies **how to refer to that table inside the query**.

### 6.1. Joining Tables with the Same Name Across Two Schemas

When comparing live and archived records:

~~~sql
SELECT
    cur.customer_id,
    cur.customer_name AS current_name,
    arc.customer_name AS archived_name
FROM lesson109_sales.customers AS cur
JOIN lesson109_archive.customers AS arc
    ON cur.customer_id = arc.customer_id
ORDER BY cur.customer_id;
~~~

Result:

| customer_id | current_name | archived_name |
| ---: | --- | --- |
| 1 | An | An cu |

This is a classic case requiring **both** schema qualification **and** aliases: the base table name on both sides is `customers`, yet each side has a distinct schema and alias.

### 6.2. The Same Table Appearing Twice

Even with **a single table**, you can assign two aliases to compare different rows within the same table (*self join*):

~~~sql
SELECT
    a.customer_name AS name_a,
    b.customer_name AS name_b
FROM lesson109_sales.customers AS a
JOIN lesson109_sales.customers AS b
    ON a.customer_id < b.customer_id
ORDER BY a.customer_id, b.customer_id;
~~~

The result yields three pairs: An–Binh, An–Chi, Binh–Chi. `a` and `b` point to the same source table object yet represent **two roles** in the join. If both roles shared the same alias, column references would be indistinguishable.

## 7. Distinguishing Table Aliases from Column Aliases

SQL uses `AS` for both, but their placement and purpose differ:

~~~sql
SELECT
    c.customer_id,
    c.customer_name AS display_name
FROM lesson109_sales.customers AS c
WHERE c.city = 'Ho Chi Minh'
ORDER BY display_name;
~~~

| Part | Name Kind | Meaning |
| --- | --- | --- |
| `AS c` after `FROM lesson109_sales.customers` | **Table** alias | Refer to the table as `c` in the query |
| `c.customer_name` | **Column** reference | Read column `customer_name` from table role `c` |
| `AS display_name` in the `SELECT` list | **Result column** alias | Assign a display name to the output column |
| `ORDER BY display_name` | Using a column alias in `ORDER BY` | Sort by the named output expression |

The query above returns An, with an output column named `display_name`.

In PostgreSQL, you cannot assume a `SELECT` column alias is available in `WHERE` at the **same query level**. The following example is invalid if relying on `display_name`:

~~~sql
-- WRONG in PostgreSQL: a SELECT alias cannot be used directly in same-level WHERE.
SELECT c.customer_name AS display_name
FROM lesson109_sales.customers AS c
WHERE display_name = 'An';
~~~

Write it using the source column:

~~~sql
SELECT c.customer_name AS display_name
FROM lesson109_sales.customers AS c
WHERE c.customer_name = 'An';
~~~

The table alias `c` is declared in `FROM` and can be used to qualify columns in `WHERE`, `JOIN ON`, `SELECT`, or `ORDER BY`. The column alias `display_name` names a **result expression**, and where it can be referenced depends on the clause and SQL dialect.

## 8. Scoping Rule: Once Aliased, Use the Alias

In PostgreSQL, once a table item in `FROM` is given an alias, **the alias replaces the table name within that query scope**.

~~~sql
-- WRONG: customers is aliased as c, so do not reuse the original name here.
SELECT lesson109_sales.customers.customer_name
FROM lesson109_sales.customers AS c;
~~~

This typically throws an error like `invalid reference to FROM-clause entry`. Fix:

~~~sql
SELECT c.customer_name
FROM lesson109_sales.customers AS c;
~~~

Prefixing every column with `c.` is not mandatory when there is only one table and no ambiguity:

~~~sql
SELECT customer_id, customer_name
FROM lesson109_sales.customers AS c;
~~~

This query is still valid. Still, writing `c.customer_id` helps if the SQL may later grow to include `JOIN`s or when multiple tables share column names.

### 8.1. Aliases in Subqueries

An outer query's alias can be used inside an appropriate **correlated subquery**:

~~~sql
SELECT c.customer_id, c.customer_name
FROM lesson109_sales.customers AS c
WHERE EXISTS (
    SELECT 1
    FROM lesson109_sales.orders AS o
    WHERE o.customer_id = c.customer_id
)
ORDER BY c.customer_id;
~~~

The result includes **An and Binh**, since only those two customers have at least one order. Inside the subquery, `o` aliases `orders` while `c` comes from the outer query.

Conversely, an alias declared **only inside a subquery** does not automatically leak to the outer query level. To reference the result of a subquery placed in `FROM`, assign an alias to the derived table itself:

~~~sql
SELECT q.customer_name
FROM (
    SELECT customer_name
    FROM lesson109_sales.customers
    WHERE city = 'Da Nang'
) AS q;
~~~

The result is Binh. `q` represents **the result set of the subquery in `FROM`**, without renaming `lesson109_sales.customers`.

## 9. Common Errors and How to Fix Them

| Symptom or Broken SQL | Cause | Fix |
| --- | --- | --- |
| `FROM customers` reads the archive table by mistake | `search_path` prioritizes the schema containing that table | Write `FROM lesson109_sales.customers` explicitly or check `search_path` |
| `relation "customers" does not exist` | Unqualified table not found in search path, or misspelled name | Verify database/schema/table and try the qualified name |
| `schema "..." does not exist` | Misspelled schema name or schema not created yet | Confirm schema exists and you are connected to the right database |
| `permission denied` | Account lacks required privileges | Check schema/table permissions; renaming does not bypass permissions |
| `column reference "customer_id" is ambiguous` | Multiple tables in the query share the column name | Use `c.customer_id` or `o.customer_id` as intended |
| `FROM lesson109_sales.customers AS c` yet using `customers.customer_name` | The table name is shadowed by the alias in this query level | Use `c.customer_name` |
| `FROM lesson109_sales.c` intending `c` as an alias | The DBMS looks for a **table** named `c` in `lesson109_sales` | Write `FROM lesson109_sales.customers AS c` |
| Using `display_name` in `WHERE` when only aliased in `SELECT` | **Column** aliases do not share **table** alias scope in PostgreSQL | Use the expression or source column in `WHERE` |
| Two tables both aliased `AS c` in one `JOIN` | Duplicate reference alias | Use distinct aliases like `current_c` and `archive_c` |

### Mixed-Case Names and Double Quotes

PostgreSQL folds **unquoted** identifiers to lowercase during resolution. If a schema or table was created using double-quoted mixed case—such as `"SalesData"."Customers"`—subsequent queries must match the exact spelling and casing with double quotes.

Therefore, prefer lowercase names without spaces and with underscores like `lesson109_sales.customers` to minimize confusion. Single quotes `'...'` are for **string values**, not for quoting PostgreSQL identifiers in place of double quotes.

## 10. Inspecting Schemas, Tables, and Permissions in Your Practice Environment

To see where the two `customers` tables live, query metadata:

~~~sql
SELECT
    table_schema,
    table_name,
    table_type
FROM information_schema.tables
WHERE table_schema IN ('lesson109_sales', 'lesson109_archive')
ORDER BY table_schema, table_name;
~~~

With the tables created earlier, the output shows `customers` in both schemas and `orders` in `lesson109_sales`. Visibility of objects in `information_schema` depends on account privileges and object types.

Check current database and active schema in PostgreSQL:

~~~sql
SELECT current_database() AS database_name;
SELECT current_schema() AS current_schema_name;
SHOW search_path;
~~~

If an unqualified query works in one tool yet fails in another, check the **connection**, **database**, **user/role**, **search_path**, and **privileges** of each session. Not every SQL Editor shares the same connection session or settings when opening a new tab.

When using `psql`, `\dt lesson109_sales.*` lists tables in that schema. That is a **`psql` meta-command**, not standard SQL accepted by every SQL Editor. The `information_schema` queries above execute as normal SQL.

## 11. Differences Between PostgreSQL and Other SQL Dialects

Do not assume object naming hierarchies or schema resolution work identically across all DBMSs.

| DBMS | Typical Reference Syntax | Notes |
| --- | --- | --- |
| **PostgreSQL** | `schema_name.table_name` | Database is chosen at connection time; `database.schema.table` does not cross-query another database with ordinary table syntax; unqualified tables resolve via `search_path` |
| **MySQL** | `database_name.table_name` | In MySQL, `SCHEMA` and `DATABASE` are used almost synonymously; `USE database_name` sets the default database; aliases work similarly via `FROM db.table AS t` |
| **SQL Server** | `schema_name.table_name` or `database_name.schema_name.table_name` | Has separate database and schema concepts; an account's default schema affects unqualified names |
| **SQLite** | `main.table_name`, `temp.table_name`, or `attached_name.table_name` | SQLite does not organize schemas like PostgreSQL; `main` and names attached via `ATTACH` act as namespaces in the connection |
| **Oracle Database** | `schema_name.table_name` | Schemas correspond to object owners; synonyms and name-resolution rules can affect references |

Example syntax in MySQL:

~~~sql
SELECT c.customer_id, c.customer_name
FROM sales_db.customers AS c;
~~~

In our PostgreSQL practice examples, the part before the dot is a **schema**, whereas `sales_db` in the MySQL example is typically a **database**. Never look at a tool's UI label "schema" and assume every DBMS shares the same data hierarchy.

Despite dialect differences, the core habit carries over everywhere: **qualify the data source whenever needed to avoid ambiguity, and assign a distinct alias to each table role in the query**.

## 12. Practice Exercises

These exercises use the exact three tables and sample data from section 2. The data is not modified during the exercises unless you actively mutate it in your test database.

### Exercise 1 — Query the Right Schema

**Requirement:** retrieve `customer_id` and `customer_name` of customers in the archive schema, sorted by ID. Do not rely on `search_path`.

**Reference answer:**

~~~sql
SELECT customer_id, customer_name
FROM lesson109_archive.customers
ORDER BY customer_id;
~~~

The result has two rows: `(1, An cu)` and `(4, Dung)`.

### Exercise 2 — Alias and Filter Data

**Requirement:** alias the live customers table as `c`, and retrieve only the name and city of people living in `Da Nang`.

**Reference answer:**

~~~sql
SELECT c.customer_name, c.city
FROM lesson109_sales.customers AS c
WHERE c.city = 'Da Nang';
~~~

The result is Binh in Da Nang. `c` is a query reference name for the table, not a new schema.

### Exercise 3 — Fix an Ambiguous Column Error

The following query has a bug:

~~~sql
SELECT customer_id, order_id
FROM lesson109_sales.customers AS c
JOIN lesson109_sales.orders AS o
    ON c.customer_id = o.customer_id;
~~~

**Requirement:** fix the column list so it unambiguously specifies the customer ID and order ID.

**Reference answer:**

~~~sql
SELECT c.customer_id, o.order_id
FROM lesson109_sales.customers AS c
JOIN lesson109_sales.orders AS o
    ON c.customer_id = o.customer_id
ORDER BY c.customer_id, o.order_id;
~~~

Result: `(1,1001)`, `(1,1002)`, `(2,1003)`.

### Exercise 4 — Compare Two Tables with the Same Name

**Requirement:** find customers sharing the same `customer_id` across the live and archive tables; display ID, live name, and archived name.

**Reference answer:**

~~~sql
SELECT
    s.customer_id,
    s.customer_name AS current_name,
    a.customer_name AS archive_name
FROM lesson109_sales.customers AS s
JOIN lesson109_archive.customers AS a
    ON s.customer_id = a.customer_id
ORDER BY s.customer_id;
~~~

Only ID 1 matches, with names `An` and `An cu`. The two aliases `s` and `a` clarify each table's role within the same query.

### Exercise 5 — Predict Results When Changing search_path

Consider two independent queries in PostgreSQL:

~~~sql
BEGIN;
SET LOCAL search_path TO lesson109_sales, public;
SELECT COUNT(*) AS so_khach FROM customers;
ROLLBACK;
~~~

~~~sql
BEGIN;
SET LOCAL search_path TO lesson109_archive, public;
SELECT COUNT(*) AS so_khach FROM customers;
ROLLBACK;
~~~

**Question:** why do two `SELECT` statements with identical text return two different numbers?

**Answer:** the first query reads `lesson109_sales.customers`, returning **3**; the second reads `lesson109_archive.customers`, returning **2**. Unqualified table names are resolved according to the active `search_path` in each transaction.

### Exercise 6 — Fix Reference After Aliasing

~~~sql
-- WRONG in PostgreSQL after AS c has been declared.
SELECT lesson109_sales.customers.customer_name
FROM lesson109_sales.customers AS c;
~~~

**Requirement:** fix it while keeping the alias `c`.

**Answer:**

~~~sql
SELECT c.customer_name
FROM lesson109_sales.customers AS c
ORDER BY c.customer_id;
~~~

The result in order is An, Binh, Chi. Once `AS c` is declared, use `c` to reference the table inside the query.

### Exercise 7 — Distinguish Two Uses of AS

~~~sql
SELECT c.customer_name AS label
FROM lesson109_sales.customers AS c
ORDER BY label;
~~~

**Question:** do both `AS` clauses play the same role?

**Answer:** no. `AS c` declares a **table alias**, used to qualify `c.customer_name`. `AS label` declares a **result column alias**, which can be used in `ORDER BY` in PostgreSQL. Aliasing a column does not rename `customer_name` in the schema.

## 13. Key Takeaways

| Need | Syntax | Meaning |
| --- | --- | --- |
| Specify table in a schema | `FROM lesson109_sales.customers` | Selects the exact table object |
| Assign short alias | `FROM lesson109_sales.customers AS c` | Refers to the table as `c` inside the query |
| Qualify column via alias | `SELECT c.customer_name` | Column `customer_name` of table role `c` |
| Combine multiple tables | `JOIN lesson109_sales.orders AS o` | Gives each table its own reference name |
| Avoid column ambiguity | `c.customer_id = o.customer_id` | Distinguishes columns from each side of the join |
| Check unqualified table resolution | `SHOW search_path;` | Displays PostgreSQL's schema search path |

Schema names and aliases often appear together, yet they solve **two separate problems**: `schema.table` selects the right **data object**, while `AS alias` **names and distinguishes table roles inside the SQL statement**. When writing multi-table queries, confirm the right database/schema first, assign clear aliases to each table, and qualify potentially ambiguous columns through their corresponding aliases.
