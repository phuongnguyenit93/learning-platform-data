# Creating, Loading, and Resetting Reproducible Sample Data

When learning SQL, you often create a few tables, insert data, and try `SELECT`, `JOIN`, `UPDATE`, or `DELETE` statements. After several experiments, the state of the tables has changed: some rows were deleted, a value was modified, or an order was added. The next time you run the same query, the result may differ even though the SQL is not wrong.

To learn and test effectively, you need **reproducible seed data**: starting from a defined practice environment, every initialization or reset produces **the same table structure, the same records, and the same expected results**. As a result, learners and instructors share a common starting point for doing exercises, comparing outputs, and reproducing errors.

This lesson builds a complete practice workflow on **PostgreSQL**, using the **`psql`** command-line tool. The concept applies to other RDBMSs as well, though transaction syntax, file loading commands, and data deletion methods may differ.

## 1. Understanding Reproducible Sample Data

A stable practice dataset requires four components:

| Component | Role | Example in this lesson |
|---|---|---|
| **Schema** | Defines tables, columns, keys, and constraints | `customers`, `products`, `orders`, `order_items` |
| **Seed data** | Specifies the records loaded initially | Customer 1 is An; order 1002 has status `NEW` |
| **Reset** | Restores the environment after data has been modified | Drop the exact practice tables, then recreate and reload them |
| **Verification** | Detects when the actual state differs from expectations | 3 customers, 3 orders, paid order total 450,000 |

**Reproducibility** here means reproducing the *logical state* of the data, not requiring the database's physical files to match byte-for-byte. Given the same set of scripts, users must get the same values, keys, relationships, and results for defined queries.

Distinguish three easily confused operations:

- **Initial seed:** inserts data into empty tables.
- **Idempotent re-seed without errors:** may use techniques such as `INSERT ... ON CONFLICT DO NOTHING` to avoid key collisions; however, this neither fixes values that were modified nor removes extra rows.
- **Reset to baseline:** clears the old state within the practice scope, recreates the schema, and reloads all sample data to return to a known starting point.

For example, if someone changes a product price from 150,000 to 1, rerunning `INSERT ... ON CONFLICT DO NOTHING` will still leave the wrong price in place. For exercises requiring standard baseline data, an explicit reset with a verification step is more reliable.

## 2. Choosing a Data Model for Practice

We use a small store consisting of four tables:

```text
customers                            products
  customer_id PK                        product_id PK
       |                                     |
       | 1                                   | 1
       |                                     |
       | N                                   | N
   orders 1 --- N order_items (line items)
     order_id PK               PK: (order_id, product_id)
     customer_id FK            order_id FK, product_id FK
```

One customer can have multiple orders. Each order has multiple line items; each line item specifies one product with a quantity and the **unit price at the time of purchase**. We need the following fixed data:

| Table | Initial rows | Main contents |
|---|---:|---|
| `customers` | 3 | An, Binh, Chi |
| `products` | 3 | SQL Book, Keyboard, Notebook |
| `orders` | 3 | Two `PAID` orders, one `NEW` order |
| `order_items` | 5 | Products purchased in each order |

Choose **fixed IDs**, **fixed dates**, **exact amounts**, and meaningful test cases for practicing queries. Avoid `NOW()`, `CURRENT_DATE`, `RANDOM()`, or data fetched from external services because they can cause results to vary across time or environments.

## 3. Preparing PostgreSQL and File Structure

You need a running PostgreSQL instance and the `psql` command-line program. The user must have permission to create a database or be given a dedicated practice database. This example uses the name **`sql_practice`** to avoid confusion with work data. **All table-dropping commands in this lesson must only be run on a dedicated practice database.**

If you have database creation privileges and PostgreSQL tools are in `PATH`, run **once**:

```bash
createdb sql_practice
```

If a specific account or host is needed, for example:

```bash
createdb -h localhost -U postgres sql_practice
```

Account, password, and connection details depend on your installation; do not rerun `createdb` once the database already exists. Test the connection:

```bash
psql -X -d sql_practice -c "SELECT current_database(), current_user;"
```

Create the learning project directory structure as follows:

```text
sql-lab/
└── sql/
    ├── schema.sql    # Create tables and constraints
    ├── seed.sql      # Load fixed sample data
    ├── verify.sql    # Verify baseline data
    └── reset.sql     # Orchestrate the reset workflow
```

The four script blocks below are the **complete contents** of each file. Save the files as UTF-8 with the exact filenames. Commands executing `-f sql/reset.sql` are run with `sql-lab/` as the working directory.

## 4. Creating `schema.sql`: Defining Tables and Constraints

Save the following contents to `sql/schema.sql`:

```sql
CREATE TABLE customers (
    customer_id INTEGER PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    email VARCHAR(150) NOT NULL UNIQUE
);

CREATE TABLE products (
    product_id INTEGER PRIMARY KEY,
    sku VARCHAR(30) NOT NULL UNIQUE,
    product_name VARCHAR(100) NOT NULL,
    price NUMERIC(12, 2) NOT NULL CHECK (price >= 0),
    stock_qty INTEGER NOT NULL CHECK (stock_qty >= 0)
);

CREATE TABLE orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
    ordered_at DATE NOT NULL,
    status VARCHAR(20) NOT NULL
        CHECK (status IN ('NEW', 'PAID', 'CANCELLED'))
);

CREATE TABLE order_items (
    order_id INTEGER NOT NULL REFERENCES orders(order_id),
    product_id INTEGER NOT NULL REFERENCES products(product_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, product_id)
);
```

Explanation:

- `PRIMARY KEY` uniquely identifies each row. The `order_items` table uses a composite primary key (`order_id`, `product_id`), meaning in this model a product appears in at most one row per order.
- `REFERENCES` declares foreign keys: orders must reference an existing customer, and order items must reference an existing order and product.
- `NOT NULL`, `UNIQUE`, and `CHECK` reject invalid data right at write time.
- `NUMERIC(12, 2)` is suitable for exact decimal currency representation; `DATE` represents a calendar date without time or time zone.
- **Parent tables are created before child tables**: `customers` and `products`, then `orders`, and finally `order_items`.

The IDs in the example are explicitly specified so they remain stable across resets. Real applications may use auto-generated identity/sequence values, in which case you must manage resetting sequences if tests depend on specific IDs.

## 5. Creating `seed.sql`: Loading Fixed Data

Save to `sql/seed.sql`:

```sql
INSERT INTO customers (customer_id, full_name, email)
VALUES
    (1, 'An', 'an@example.com'),
    (2, 'Binh', 'binh@example.com'),
    (3, 'Chi', 'chi@example.com');

INSERT INTO products (product_id, sku, product_name, price, stock_qty)
VALUES
    (101, 'BOOK-SQL', 'SQL Book', 150000.00, 20),
    (102, 'KEYBOARD', 'Keyboard', 400000.00, 10),
    (103, 'NOTEBOOK', 'Notebook', 30000.00, 50);

INSERT INTO orders (order_id, customer_id, ordered_at, status)
VALUES
    (1001, 1, DATE '2025-01-15', 'PAID'),
    (1002, 2, DATE '2025-01-16', 'NEW'),
    (1003, 1, DATE '2025-01-17', 'PAID');

INSERT INTO order_items (order_id, product_id, quantity, unit_price)
VALUES
    (1001, 101, 1, 150000.00),
    (1001, 103, 2, 30000.00),
    (1002, 102, 1, 400000.00),
    (1003, 103, 3, 30000.00),
    (1003, 101, 1, 150000.00);
```

**Loading order depends on foreign key relationships:** customers and products must exist before adding orders, and orders must exist before adding line items. Inserting `order_items` for a nonexistent order ID will fail.

Dates in the script are written as `DATE '2025-01-15'` instead of the current date; prices and statuses are also fixed values. There is no random generation or manual user input, so the same script produces the exact same state across machines.

From the seed above, the total for each order is calculated as follows:

| Order ID | Line items | Total amount | Status |
|---:|---|---:|---|
| 1001 | 1 × 150,000 + 2 × 30,000 | 210,000 | `PAID` |
| 1002 | 1 × 400,000 | 400,000 | `NEW` |
| 1003 | 3 × 30,000 + 1 × 150,000 | 240,000 | `PAID` |

**The initial total for paid orders is 450,000**; the total across all three orders is 850,000. These numbers become expected assertions in the verification step.

## 6. Creating `verify.sql`: Verifying the Initial State

Do not rely solely on an "`INSERT 0 3`" message from a single statement: that message does not prove all tables were loaded completely and accurately. A verification file helps catch unexpected changes or loading errors.

Save to `sql/verify.sql`:

```sql
DO $verify$
BEGIN
    IF (SELECT COUNT(*) FROM customers) <> 3
       OR (SELECT COUNT(*) FROM products) <> 3
       OR (SELECT COUNT(*) FROM orders) <> 3
       OR (SELECT COUNT(*) FROM order_items) <> 5 THEN
        RAISE EXCEPTION 'Unexpected sample row counts';
    END IF;

    IF (SELECT price FROM products WHERE product_id = 101)
       IS DISTINCT FROM 150000.00 THEN
        RAISE EXCEPTION 'Product 101 must cost 150000';
    END IF;

    IF (SELECT status FROM orders WHERE order_id = 1002)
       IS DISTINCT FROM 'NEW' THEN
        RAISE EXCEPTION 'Order 1002 must have status NEW';
    END IF;

    IF (
        SELECT COALESCE(SUM(i.quantity * i.unit_price), 0)
        FROM orders AS o
        JOIN order_items AS i ON i.order_id = o.order_id
        WHERE o.status = 'PAID'
    ) <> 450000.00 THEN
        RAISE EXCEPTION 'Paid order total must be 450000';
    END IF;
END;
$verify$;

SELECT 'customers' AS table_name, COUNT(*) AS row_count FROM customers
UNION ALL
SELECT 'products', COUNT(*) FROM products
UNION ALL
SELECT 'orders', COUNT(*) FROM orders
UNION ALL
SELECT 'order_items', COUNT(*) FROM order_items
ORDER BY table_name;

SELECT
    o.order_id,
    o.status,
    SUM(i.quantity * i.unit_price) AS order_total
FROM orders AS o
JOIN order_items AS i ON i.order_id = o.order_id
GROUP BY o.order_id, o.status
ORDER BY o.order_id;
```

In PostgreSQL, a `DO ... RAISE EXCEPTION` block actively raises an error if an invariant fails. When run via `psql -v ON_ERROR_STOP=1`, the error stops the tool and returns a non-zero exit code to the shell or CI. The `SELECT` queries below provide output for visual confirmation:

```text
 table_name  | row_count
-------------+----------
 customers   |        3
 order_items |        5
 orders      |        3
 products    |        3

 order_id | status | order_total
----------+--------+------------
 1001     | PAID   | 210000.00
 1002     | NEW    | 400000.00
 1003     | PAID   | 240000.00
```

Here we verify **row counts, product price, order status, and total amount**, because having the right row counts does not guarantee the contents are right. If a lesson requires verifying every cell, you can add a full comparison against the expected dataset. This sample file focuses on a few clear invariants so beginners can see how to turn expectations into automated checks.

## 7. Creating `reset.sql`: Resetting Within a Single Transaction

Save to `sql/reset.sql`:

```sql
\set ON_ERROR_STOP on

BEGIN;

DO $guard$
BEGIN
    IF current_database() <> 'sql_practice' THEN
        RAISE EXCEPTION
            'Reset is allowed only in sql_practice, current database: %',
            current_database();
    END IF;
END;
$guard$;

SET LOCAL search_path TO public;

DROP TABLE IF EXISTS order_items;
DROP TABLE IF EXISTS orders;
DROP TABLE IF EXISTS products;
DROP TABLE IF EXISTS customers;

\ir schema.sql
\ir seed.sql
\ir verify.sql

COMMIT;
```

Execution flow:

```text
BEGIN
  └── Verify target database is sql_practice
        └── Drop child tables first, parent tables after
              └── Run schema.sql: create tables and constraints
                    └── Run seed.sql: load sample data
                          └── Run verify.sql: verify invariants
                                ├── Valid → COMMIT
                                └── Error → stop, rollback
```

Each part has a specific purpose:

1. **`BEGIN` and `COMMIT`:** PostgreSQL supports `DROP TABLE`, `CREATE TABLE`, and `INSERT` inside transactions. If an error occurs before `COMMIT`, `psql` stops because of `ON_ERROR_STOP`; when the connection closes, the uncommitted transaction rolls back. This reduces the risk of leaving a half-applied state.
2. **Checking `current_database()`:** restricts resets to the database named `sql_practice`. This is an extra safeguard, **not something that makes drop statements safe for real data** inside that database.
3. **`SET LOCAL search_path TO public`:** pins the schema used for unqualified table names for the duration of the transaction. The practice account needs permissions to create and drop the corresponding tables in `public`.
4. **Dropping child tables before parent tables:** avoids violating foreign key dependencies. Do not use `CASCADE`; if another object depends on these tables, the operation should raise an error rather than silently dropping extra objects.
5. **`\ir`:** a `psql`-specific meta-command that reads a file relative to the directory containing `reset.sql`. It is **not standard SQL**, so you cannot paste this whole file into any SQL editor and expect it to run automatically.
6. **Verifying before `COMMIT`:** if row counts, prices, or paid totals are wrong, the reset's changes are not committed.

Dropping and recreating the tables is intentional: even if a learner added rows, edited values, or altered table structure, the reset recreates the exact standard tables and constraints. Never run this script in a production database or anywhere others need to preserve data.

## 8. First Run and Proving Reproducibility

From the `sql-lab/` directory, run:

```bash
psql -X -v ON_ERROR_STOP=1 -d sql_practice -f sql/reset.sql
```

Here `-X` ignores local `psqlrc` startup settings, `-v ON_ERROR_STOP=1` stops on error and returns an error exit code, `-d` specifies the database, and `-f` specifies the file to execute. When your connection requires specifying a host, port, or user, add `-h`, `-p`, or `-U` accordingly.

After completion, you can run the verification file independently:

```bash
psql -X -v ON_ERROR_STOP=1 -d sql_practice -f sql/verify.sql
```

**Experiment step 1 — Mutate the data.** In the practice database, change order 1002 from `NEW` to `PAID`:

```bash
psql -X -v ON_ERROR_STOP=1 -d sql_practice -c "UPDATE orders SET status = 'PAID' WHERE order_id = 1002;"
```

The paid order total is now **850,000**. Rerunning `verify.sql` will fail because order 1002 is no longer `NEW` and the paid total differs from 450,000. This is exactly what we want: verification must detect when data deviates from the baseline state.

**Experiment step 2 — Restore.** Run:

```bash
psql -X -v ON_ERROR_STOP=1 -d sql_practice -f sql/reset.sql
```

Now order 1002 returns to `NEW`, the `PAID` order total is **450,000**, and row counts match the initial state. Run **the exact same reset command one more time**: the output remains unchanged. That is the reproducibility needed before each study session or test run.

If an `INSERT` row references a nonexistent foreign key, PostgreSQL raises an error. `psql` with `ON_ERROR_STOP` stops; because the script opened a transaction without `COMMIT`, closing the connection rolls back the failed reset. Fix the source data and **rerun the reset from the start** rather than trying to ignore errors midway through the script.

## 9. Practicing Queries on the Sample Dataset

**Example 1 — Which customers have paid orders?**

```sql
SELECT c.full_name, o.order_id, o.ordered_at
FROM customers AS c
JOIN orders AS o ON o.customer_id = c.customer_id
WHERE o.status = 'PAID'
ORDER BY o.order_id;
```

The result is **An**'s two orders: 1001 and 1003.

**Example 2 — Total amount for each order:**

```sql
SELECT
    o.order_id,
    o.status,
    SUM(i.quantity * i.unit_price) AS total_amount
FROM orders AS o
JOIN order_items AS i ON i.order_id = o.order_id
GROUP BY o.order_id, o.status
ORDER BY o.order_id;
```

Orders 1001, 1002, and 1003 have totals of **210,000**, **400,000**, and **240,000**, respectively.

**Example 3 — How much has each customer paid?**

```sql
SELECT
    c.customer_id,
    c.full_name,
    SUM(i.quantity * i.unit_price) AS paid_amount
FROM customers AS c
JOIN orders AS o ON o.customer_id = c.customer_id
JOIN order_items AS i ON i.order_id = o.order_id
WHERE o.status = 'PAID'
GROUP BY c.customer_id, c.full_name
ORDER BY c.customer_id;
```

With the initial seed, customer **An** has a paid total of **450,000**; customers without `PAID` orders do not appear in this query result. To include unpaid customers with a value of 0, you would need a `LEFT JOIN` combined with `NULL` handling.

After testing your own update, delete, or insert statements, rerun `reset.sql` to return to the exact same starting point.

## 10. Key Principles When Expanding Sample Datasets

### 10.1. Store Scripts with Source Code and Version Control

Commit `schema.sql`, `seed.sql`, `verify.sql`, and `reset.sql` to Git. Everyone using the same version of these files gets the exact same model and data. When editing the seed, update the corresponding verification assertions and example queries. Do not rely on manual steps individual learners performed in an admin UI.

In real projects, **migrations** such as Flyway or Liquibase manage **schema upgrades where existing data must be preserved**. This lesson's `reset.sql` is meant for a learning database where dropping all sample tables is acceptable; never put it into production deployment or migration pipelines.

### 10.2. Eliminating Sources of Nondeterminism

| Source of variation | How to fix |
|---|---|
| `NOW()` or `CURRENT_DATE` | Use fixed timestamps/dates in the seed |
| `RANDOM()`, random IDs | Declare explicit IDs or control the generator seed |
| Identity/sequence changing after each load | Reset sequences deterministically if exercises depend on IDs |
| Loading from external APIs or changing files | Store fixed fixtures inside the repository |
| Queries without `ORDER BY` | Sort explicitly whenever row order is part of expectations |
| Differences in DBMS version, time zone, or collation | Document version/settings whenever they affect syntax or output |
| Manual data entry | Put all initialization steps into scripts so they can be rerun |

In particular, `SELECT * FROM orders` **does not guarantee row order** without `ORDER BY`, even when data was loaded in a fixed order.

### 10.3. Choosing an Appropriate Reset Strategy

| Reset strategy | Best suited when | Notes |
|---|---|---|
| **`DROP TABLE` → `CREATE TABLE` → `INSERT`** | Need to restore both structure and contents of a lab | Destructive; use only in an isolated environment |
| **`DELETE` from child to parent tables, then `INSERT`** | Want to keep the schema intact and replace only data | Must account for foreign keys, sequences, and triggers |
| **`TRUNCATE` then reload** | Need fast deletion of many rows on a supporting DBMS | Check foreign key semantics, transactions, and `RESTART IDENTITY`; be cautious with `CASCADE` |
| **`INSERT ... ON CONFLICT` / upsert** | Sync a subset of data without wiping other data | Does not remove extra rows or restore the full state |
| **Fresh database/container per test** | Integration tests require strong isolation | Must provision and tear down the environment per run |

No single approach fits every system. For this small lab, the workflow of **dropping the exact four tables, recreating them, and loading the seed inside a transaction** is transparent and easy to verify.

### 10.4. Isolating Learners and Tests

Two people should not share one database that either can reset while working: one person's reset will wipe the other person's data. Each learner should have a separate database, or the test harness should provision an isolated environment per run. Test accounts should have only the permissions needed in the isolated environment and never connect to production.

## 11. Common Errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| `createdb` / `psql` not found | PostgreSQL CLI not installed or missing from `PATH` | Install the client and check environment variables |
| `connection refused` | Server not running, wrong host/port | Check service status and `-h`/`-p` options |
| `password authentication failed` or `permission denied` | Wrong username/password or insufficient privileges | Use an account authorized for the practice database |
| `database "sql_practice" does not exist` | Database not created or connected to the wrong server | Create the database and check `current_database()` |
| `duplicate key value violates unique constraint` | Ran seed directly multiple times | Run `reset.sql` to refresh tables before seeding |
| `violates foreign key constraint` | Referenced ID does not exist or loaded out of order | Check parent tables and foreign key data |
| `\ir: ... No such file or directory` | Wrong filename or file location | Place all four files inside `sql/` matching the example layout |
| `Unexpected sample row counts` / `Paid order total...` | Data was modified or seed is incorrect | Compare against the source scripts, run reset, then re-verify |
| `Reset is allowed only in sql_practice` | Connected to a different database | Check `-d` parameter; do not remove the guard without verifying the target |

For any error, find the **first SQL statement that failed**, read the table, key, or constraint name in the error message, fix the root cause in the script, and rerun the reset from the beginning.

## 12. Hands-On Exercises

1. Create the four files as instructed. Run the reset twice in a row; verify row counts, statuses, and totals after each run.
2. Use `INSERT` to add customer 4 and a new order. Run `verify.sql` to see the counts differ from expectations; run reset and confirm the new rows disappear.
3. Change product 101's price to `100.00`; confirm `verify.sql` reports the wrong price; reset to restore it to `150000.00`.
4. Try inserting an `order_items` row with a nonexistent `product_id`. Read the error and identify the `FOREIGN KEY` constraint that rejected the invalid data.
5. Send another peer only the four SQL files and the run command. Can they reproduce the exact same results without any manual input from you?

After exercises that modify data, run reset before moving to the next lesson so the whole group always returns to the same baseline state.

## Conclusion

A reliable SQL practice environment requires **reproducible baseline data**, a **clear reset workflow**, and an **independent verification step**. With PostgreSQL, the four files `schema.sql`, `seed.sql`, `verify.sql`, and `reset.sql` are enough to create tables, load data, detect deviations, and recover after each experiment.

When every query starts from the exact same state, learners understand results more easily, teams catch bugs faster, and tests have predictable inputs. This forms the foundation for managing migrations, integration test fixtures, and operating multi-user database environments.
