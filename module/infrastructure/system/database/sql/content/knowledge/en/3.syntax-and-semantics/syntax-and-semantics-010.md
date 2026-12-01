# Distinguishing Syntax Errors, Type Errors, Constraint Violations, and Logical Errors

An SQL statement can fail immediately when parsed, be rejected during data-type checking, be blocked when writing to a table, or **execute successfully while returning the wrong result for the requirement**. These four phenomena must be distinguished because their fixes are completely different.

For example: a misspelled keyword requires fixing SQL structure; adding a monetary amount to a customer name requires fixing types/operators; inserting an existing primary key requires handling data and constraints; whereas counting orders while labeling the column "customer count" requires revisiting the query's business semantics.

This lesson belongs to **Syntax and Semantics** in Database SQL. The goal is to read an SQL statement, understand which rule it violates, identify where to look for the root cause, and choose the appropriate fix.

## 1. Map of the Four Error Categories

| Category | Nature | When Usually Detected? | Typical Symptoms | Resolution |
| --- | --- | --- | --- | --- |
| **Syntax error** | The SQL statement violates the DBMS grammar | During statement parsing | Misspelled keyword, missing comma, unclosed parenthesis | Fix how the SQL statement is written |
| **Type error** | Values, expressions, or operators have incompatible types; or converting a value to the target type is invalid | During type analysis or value evaluation/conversion | Adding a number to text, casting non-numeric text to an integer | Use compatible types, operators, values, and conversions |
| **Constraint violation** | Data to be written violates rules declared in the schema | Typically during `INSERT`, `UPDATE`, `DELETE`, or transaction commit | Duplicate key, missing required value, nonexistent foreign key, `CHECK` violation | Inspect schema rules and related data |
| **Logical error** | SQL is valid and executes, yet does not match intended semantics | Often no error message at all; usually caught only when comparing results against requirements | Counting the wrong entity, filtering wrong rows, misjoining tables, updating too many rows | Fix conditions and query model; verify with test data |

A simple mental picture:

~~~text
Write SQL statement
     |
     v
Syntax analysis --------- invalid grammar ----------> SYNTAX ERROR
     |
     v
Name & type resolution -- invalid type/operator ----> TYPE ERROR
     |
     v
Execution, read/write --- violates schema rules ----> CONSTRAINT VIOLATION
     |
     v
Result or data change
     |
     v
Compare vs. requirement - differs from expected ----> LOGICAL ERROR
~~~

This diagram illustrates a **way of thinking**, not a claim that every DBMS always detects errors in that exact order. Some type errors surface only during runtime data conversion; constraints can be checked at transaction end if the database supports deferred checking; and a logical error can sometimes trigger a constraint violation downstream.

**Scope note:** many other error types exist, such as nonexistent tables/columns, insufficient permissions, lost connections, deadlocks, out-of-space errors, division by zero, or resource limits. Do not force all of those into the four categories studied here.

## 2. Preparing Sample Data for Reference

The primary examples use **PostgreSQL** to explain error messages and `SQLSTATE` codes consistently. Many SQL statements below are also close to standard SQL and run on other engines, though type coercion, constraint handling, and error messages can differ among PostgreSQL, MySQL, SQL Server, and SQLite.

Use a **dedicated practice database**, with tables that do not yet exist, to run the following initialization once:

~~~sql
CREATE TABLE customers (
    customer_id INTEGER PRIMARY KEY,
    full_name VARCHAR(80) NOT NULL,
    email VARCHAR(120) NOT NULL UNIQUE,
    age INTEGER NOT NULL CHECK (age >= 0)
);

CREATE TABLE orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
    amount NUMERIC(10, 2) NOT NULL CHECK (amount > 0)
);

INSERT INTO customers (customer_id, full_name, email, age)
VALUES
    (1, 'An',   'an@example.test',   22),
    (2, 'Binh', 'binh@example.test', 26),
    (3, 'Chi',  'chi@example.test',  19);

INSERT INTO orders (order_id, customer_id, amount)
VALUES
    (101, 1, 120.00),
    (102, 1,  80.00),
    (103, 2,  50.00);
~~~

From this setup, `customers` has **three customers**, and `orders` has **three orders**: An has two orders, Binh has one order, and Chi has no orders yet. The two tables join via `orders.customer_id = customers.customer_id`.

Run the following to inspect the data relationship:

~~~sql
SELECT
    c.customer_id,
    c.full_name,
    o.order_id,
    o.amount
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
ORDER BY c.customer_id, o.order_id;
~~~

| customer_id | full_name | order_id | amount |
| ---: | --- | ---: | ---: |
| 1 | An | 101 | 120.00 |
| 1 | An | 102 | 80.00 |
| 2 | Binh | 103 | 50.00 |
| 3 | Chi | `NULL` | `NULL` |

Statements marked **wrong** in the sections below are examples to observe errors. Run them one at a time in a test database. Statements expected to fail should not be combined into a continuous script with the setup statements.

## 3. Syntax Errors: SQL Does Not Form a Valid Statement

An SQL DBMS parses statements using keywords, expressions, delimiters, and grammar rules. When a character sequence cannot be parsed into a valid statement, the parser rejects it.

### Example A — Misspelled Keyword

~~~sql
-- WRONG: SELECT is missing the letter T.
SELEC customer_id, full_name
FROM customers;
~~~

In PostgreSQL, the error may look like `syntax error at or near "SELEC"`. The key sign is that the parser does not recognize the opening keyword.

Fix:

~~~sql
SELECT customer_id, full_name
FROM customers;
~~~

### Example B — Missing Expression After WHERE

~~~sql
-- WRONG: WHERE requires a valid condition.
SELECT customer_id
FROM customers
WHERE ;
~~~

The `WHERE` keyword must be followed by a conditional expression, such as:

~~~sql
SELECT customer_id
FROM customers
WHERE age >= 20;
~~~

Other syntax errors include missing commas between columns, unbalanced parentheses, misplaced keywords, and syntax supported only by another DBMS. When using parameters, variables, or tool-specific syntax, verify that the statement is being sent to the right client and SQL dialect.

**How to diagnose:** read the position reported by the error message, and also inspect a few characters **before** that position. Where the DBMS "trips" is usually close to the cause, though not necessarily on the exact mistyped character. Splitting a long statement into smaller parts helps spot missing commas, parentheses, or keywords.

Do not check only for `;`: in script runners it terminates statements, yet a syntactically valid statement can still fail if tables do not exist or data is invalid.

## 4. Type Errors: Expressions or Values Do Not Match Data Types

SQL has types such as `INTEGER`, `NUMERIC`, `VARCHAR`, `DATE`, and `BOOLEAN`. The DBMS must know which operators apply to which types, and whether a value can be converted to the target column's type.

### Example A — Using an Operator That Does Not Support Both Types

~~~sql
-- WRONG on PostgreSQL: adding a NUMERIC amount to a VARCHAR name.
SELECT o.amount + c.full_name AS gia_tri
FROM orders AS o
JOIN customers AS c
    ON c.customer_id = o.customer_id;
~~~

`o.amount` is a number, and `c.full_name` is text. In PostgreSQL, the `+` operator is not defined for `numeric` and `character varying`, producing an error such as `operator does not exist`.

Do not "fix" this by casting the customer's name to a number: the issue is choosing the **wrong operation for the goal**. To display both values side by side, write:

~~~sql
SELECT o.amount, c.full_name
FROM orders AS o
JOIN customers AS c
    ON c.customer_id = o.customer_id;
~~~

### Example B — Converting an Invalid Text Value to a Number

~~~sql
-- WRONG: 'hai_muoi' is not a valid integer representation.
INSERT INTO customers (customer_id, full_name, email, age)
VALUES (4, 'Dung', 'dung@example.test', 'hai_muoi');
~~~

Because `age` is `INTEGER`, PostgreSQL attempts to convert the text to an integer and fails. This is a value conversion error, commonly displayed as `invalid input syntax for type integer`.

Fix the input value:

~~~sql
INSERT INTO customers (customer_id, full_name, email, age)
VALUES (4, 'Dung', 'dung@example.test', 20);
~~~

Run the valid statement only if you intend to add test data: it **actually inserts a row**. Subsequent examples assume the table still contains only the initial three customers; if you inserted this row, watch out for ID/email collisions and changed row counts.

### Does Explicit Casting Solve Everything?

No. Casting works only when the input data has a valid representation:

~~~sql
SELECT CAST('25' AS INTEGER) AS tuoi;
~~~

Casting a non-numeric string still fails:

~~~sql
-- WRONG: value cannot be converted to INTEGER on PostgreSQL.
SELECT CAST('hai_muoi' AS INTEGER);
~~~

Conversely, DBMSs differ in their degree of **implicit casting**. One engine might silently convert digit strings, while another rejects them; some even emit warnings or convert values using engine-specific rules. Never treat one DBMS's permissiveness as a guarantee that the SQL will work elsewhere.

**How do type errors differ from constraint violations?** If `'hai_muoi'` cannot become an `INTEGER`, the data fails the column's type check. If `-5` is already a valid integer yet violates `CHECK (age >= 0)`, the issue is a **constraint violation**, not a type error.

Certain value errors such as numeric overflow, string truncation, or invalid dates are often classified by DBMSs as *data exceptions* with distinct codes; read the specific error message rather than calling every case "wrong type."

## 5. Constraint Violations: Valid Type, Yet Violates Table Rules

A **constraint** is a rule the database is responsible for enforcing whenever data is inserted or modified. A value can have a completely valid type and still be rejected.

In the sample schema:

| Constraint | Where Declared? | Meaning |
| --- | --- | --- |
| `PRIMARY KEY` | `customers.customer_id` and `orders.order_id` | Every record has a unique, non-`NULL` identifier |
| `UNIQUE` | `customers.email` | Two customers cannot share the same email |
| `NOT NULL` | `full_name`, `email`, `age`, `customer_id`, `amount` | Column requires a non-`NULL` value |
| `FOREIGN KEY` | `orders.customer_id` references `customers.customer_id` | Every order must belong to an existing customer |
| `CHECK` | `age >= 0`; `amount > 0` | Value must satisfy the declared condition |

The examples below are intentionally invalid and evaluated **independently** against the sample data.

### Example A — Duplicate Primary Key

~~~sql
-- WRONG: customer_id = 1 already belongs to An.
INSERT INTO customers (customer_id, full_name, email, age)
VALUES (1, 'Nguoi khac', 'khac@example.test', 25);
~~~

The DBMS rejects this because the primary key `customer_id` must be unique. Changing the name or email does not fix an ID collision; pick an unused ID, or check whether the real goal was to **update** customer ID 1 rather than insert a new customer.

### Example B — Duplicate UNIQUE Value

~~~sql
-- WRONG: An's email already exists.
INSERT INTO customers (customer_id, full_name, email, age)
VALUES (4, 'Dung', 'an@example.test', 20);
~~~

ID 4 is unused, yet the email is already taken. If business rules allow two users to share an email, revisit the schema design and requirements—never drop `UNIQUE` just to make one insert succeed.

### Example C — Missing NOT NULL Value

~~~sql
-- WRONG: full_name does not allow NULL.
INSERT INTO customers (customer_id, full_name, email, age)
VALUES (4, NULL, 'dung@example.test', 20);
~~~

An empty string `''` and `NULL` are two different concepts: `NOT NULL` blocks `NULL`, but does not automatically block empty strings. If a non-empty name is required, add application validation or an appropriate constraint.

### Example D — Nonexistent Foreign Key

~~~sql
-- WRONG: customer_id = 999 does not exist.
INSERT INTO orders (order_id, customer_id, amount)
VALUES (104, 999, 25.00);
~~~

`customer_id = 999` is a valid integer yet points to no customer, violating the foreign key. Fix it by referencing an existing customer or creating a valid customer first if required.

### Example E — CHECK Violation

~~~sql
-- WRONG: amount must be greater than 0.
INSERT INTO orders (order_id, customer_id, amount)
VALUES (104, 1, -10.00);
~~~

`-10.00` is a valid `NUMERIC` and customer ID 1 exists, yet the value fails `CHECK (amount > 0)`.

Similarly, `age = -1` is a valid `INTEGER` yet violates `CHECK (age >= 0)`.

An important semantic point: in SQL, `CHECK` conditions generally accept **TRUE** or **UNKNOWN**; thus `CHECK (age >= 0)` **alone** does not prevent `age` from being `NULL`. The sample schema pairs it with `age INTEGER NOT NULL` to enforce both rules.

### Constraint Violations When Deleting/Updating Data

Constraints do not apply only to `INSERT`. Example:

~~~sql
-- WRONG: deleting customer 1 while orders still reference them.
DELETE FROM customers
WHERE customer_id = 1;
~~~

In the sample PostgreSQL schema, the foreign key on `orders` does not specify `ON DELETE CASCADE`. Because customer 1 has orders, deletion is blocked to preserve referential integrity. Never switch blindly to cascading deletes without confirming whether order history must be retained.

**Takeaway:** constraint error messages usually name the constraint type and the involved table/constraint. To fix them properly, understand why the rule exists rather than merely trying to make the SQL "run without error."

## 6. Logical Errors: DBMS Executes Correctly, Yet SQL Expresses the Wrong Intent

This is the easiest category to miss because many cases produce **no exception, no red error line, and no `SQLSTATE`**. The database executed exactly what you wrote; the problem is that what you wrote does not match what you meant.

### Example A — Counting Orders While Thinking You Counted Customers

Requirement: "How many **customers have ever placed an order**?"

Semantically wrong query:

~~~sql
SELECT COUNT(*) AS so_khach_co_don
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.customer_id;
~~~

The result is **3**, because the `JOIN` output has three rows: An appears twice and Binh once. `COUNT(*)` counts **rows after the `JOIN`**, not unique customers. The statement is completely valid, yet the column name `so_khach_co_don` attaches the wrong meaning to that number.

Fix matching the requirement:

~~~sql
SELECT COUNT(DISTINCT c.customer_id) AS so_khach_co_don
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.customer_id;
~~~

The expected result is **2**: An and Binh. If the question changed to "How many **orders** exist?", the original `COUNT(*)` would be right. Therefore, diagnosing a logical error requires knowing the exact business question.

### Example B — WHERE Condition Dropping LEFT JOIN Rows

Requirement: "Show **all customers**, along with order IDs for orders over 100; customers without such orders must still appear."

A query that looks plausible yet drops customers who fail the condition:

~~~sql
SELECT c.customer_id, c.full_name, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
WHERE o.amount > 100
ORDER BY c.customer_id;
~~~

The `WHERE o.amount > 100` filter removes rows where `o.amount` is `NULL` or not greater than 100. On the sample data, only An and order 101 remain; Binh and Chi vanish from the output.

To keep **all customers** and match only orders above 100, place the right-table condition inside `ON`:

~~~sql
SELECT c.customer_id, c.full_name, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
   AND o.amount > 100
ORDER BY c.customer_id;
~~~

Result:

| customer_id | full_name | order_id |
| ---: | --- | ---: |
| 1 | An | 101 |
| 2 | Binh | `NULL` |
| 3 | Chi | `NULL` |

Remember that filtering **before/during a join** and filtering **after a join** are not always equivalent, especially with `LEFT JOIN`.

### Example C — Valid Syntax Update, Wrong Scope

If the requirement is "Increment customer ID 1's age by 1", the statement below is a dangerous logical error:

~~~sql
-- WRONG FOR REQUIREMENT: increments ALL customers' ages.
UPDATE customers
SET age = age + 1;
~~~

It is syntactically valid, type-valid, and passes `CHECK`, yet lacks a `WHERE` clause and updates the entire table. The correct statement for the requirement is:

~~~sql
UPDATE customers
SET age = age + 1
WHERE customer_id = 1;
~~~

Here, you do not need to run both queries to "test the bug." Read the condition and run a `SELECT` with the same `WHERE` clause to preview which rows will be affected before modifying data.

### Example D — Misunderstanding NULL Semantics

`NULL` represents an unknown or missing value, unequal to an empty string, 0, or any ordinary value. In SQL's three-valued logic, `NULL = NULL` evaluates to **UNKNOWN** (often displayed as `NULL`), not `TRUE`.

~~~sql
-- Does not work for finding NULL values.
SELECT customer_id
FROM customers
WHERE full_name = NULL;
~~~

The proper check for `NULL` is:

~~~sql
SELECT customer_id
FROM customers
WHERE full_name IS NULL;
~~~

In the sample schema, `full_name` is `NOT NULL` so the corrected query also returns zero rows; the lesson here is **the predicate operator**. On a table with nullable columns, writing `= NULL` silently misses rows you meant to find.

### Logical Errors and Missing Constraints Are Related, Not Identical

The schema currently enforces only `age >= 0`. Inserting a customer with `age = 200` passes that constraint if other fields are valid. If business rules forbid ages over 120, add the rule at the appropriate enforcement layer (such as an approved `CHECK` constraint or input validation). There is **no constraint violation** when the database was never asked to enforce that rule.

## 7. Reading Error Messages Without Misclassifying Them

In PostgreSQL, **`SQLSTATE`** codes help identify many errors more precisely than natural-language messages. Typical examples:

| SQLSTATE | Common Descriptive Name | Category in This Lesson |
| --- | --- | --- |
| `42601` | Syntax error | Syntax |
| `42883` | Undefined function/operator (e.g., no operator for those two types) | Usually a type/operator issue |
| `42804` | Datatype mismatch | Type |
| `22P02` | Invalid text representation (e.g., casting `'abc'` to integer) | Value/type conversion |
| `23505` | Unique violation (including duplicate primary key) | Constraint |
| `23502` | Not-null violation | Constraint |
| `23503` | Foreign-key violation | Constraint |
| `23514` | Check violation | Constraint |

These codes are illustrative of PostgreSQL and related `SQLSTATE` classes, **not a universal code table across all tools**. Ordinary logical errors have no error code because the SQL engine cannot know what question you intended to ask.

When investigating an error, gather: the SQL sent, the line/position reported by the tool, table/column/constraint names, data types, involved values, and transaction state. If a duplicate-key error appears after you tried fixing a type error, you might be re-running an `INSERT` that had already succeeded earlier; inspect existing table rows before jumping to conclusions.

### Cases That Do Not Fall Directly into the Four Categories

~~~sql
-- Table does not exist: object name-resolution error.
SELECT * FROM customers_typo;
~~~

A missing table or column error occurs during object name resolution; textbooks may call it an SQL semantic error, yet it does not strictly match syntax, type, constraint, or logical errors as narrowly defined in this lesson.

Likewise, `permission denied` is an authorization issue; `connection refused` is a connectivity issue; and a deadlock is a concurrency issue. Their fixes differ from fixing a comma or casting a type.

## 8. Practical Diagnostic Workflow

When an SQL statement fails to behave as expected, proceed step by step:

1. **Define the expected outcome.** Know which objects should be read or modified, how many rows, and what effect is expected. This is the baseline for spotting logical errors.
2. **Read the first database error**, not just a generic application wrapper message. Syntax errors lead to fixing SQL structure; type errors lead to inspecting expressions and conversions; constraint violations lead to checking table rules and referenced data.
3. **Verify schema and context.** Confirm the connected database/schema, columns and data types, and `PRIMARY KEY`/`FOREIGN KEY`/`CHECK` definitions. Never guess column types from names alone.
4. **Minimize the failing case.** Run the isolated `SELECT`, `CAST`, or `WHERE` condition to expose the cause while keeping useful reproduction data intact.
5. **Validate against test cases.** Include one customer with multiple orders, a customer with zero orders, boundary values, and `NULL`s. Check every row and count against expected output, especially when SQL raises no error.
6. **Verify affected row counts and transactions.** For data-modifying statements, inspect the affected row count; before running `COMMIT`, ensure `WHERE` filters and business rules are accurate.

In PostgreSQL, you can test a change in a practice database and roll it back:

~~~sql
BEGIN;

UPDATE customers
SET age = age + 1
WHERE customer_id = 1;

SELECT customer_id, full_name, age
FROM customers
ORDER BY customer_id;

ROLLBACK;
~~~

`ROLLBACK` undoes uncommitted changes in that transaction. In PostgreSQL, if a statement errors inside a transaction, the transaction enters an aborted state and requires `ROLLBACK` before continuing. DDL/transaction and autocommit behavior differ across other DBMSs; never assume every command in every database can be rolled back.

Never disable foreign keys, drop `NOT NULL`, remove `CHECK`, or mass-edit data just to silence an error. Determine the business-correct condition first.

## 9. Error Classification Exercises

Assume only the initial three customers and three orders from Section 2 exist. Identify the primary error category before checking the answers.

**Scenario 1**

~~~sql
SELET full_name FROM customers;
~~~

**Scenario 2**

~~~sql
SELECT amount + full_name
FROM orders
JOIN customers
    ON customers.customer_id = orders.customer_id;
~~~

**Scenario 3**

~~~sql
INSERT INTO orders (order_id, customer_id, amount)
VALUES (105, 999, 20.00);
~~~

**Scenario 4**

Requirement: "Count customers who have orders"; the author writes:

~~~sql
SELECT COUNT(*) AS so_khach
FROM customers
JOIN orders
    ON orders.customer_id = customers.customer_id;
~~~

**Scenario 5**

~~~sql
INSERT INTO customers (customer_id, full_name, email, age)
VALUES (5, 'Ha', 'ha@example.test', 'khong_ro');
~~~

**Scenario 6**

Requirement: "Show all customers including those who have not placed any orders"; the author writes:

~~~sql
SELECT c.full_name, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
    ON c.customer_id = o.customer_id
WHERE o.order_id IS NOT NULL;
~~~

### Answers and Explanations

| Scenario | Classification | Why? |
| --- | --- | --- |
| 1 | **Syntax** | `SELET` is not the `SELECT` keyword. |
| 2 | **Type** | Adding `NUMERIC + VARCHAR` is invalid on PostgreSQL. |
| 3 | **Constraint** | The order references nonexistent customer 999, violating the foreign key. |
| 4 | **Logic** | `COUNT(*)` counts 3 rows after `JOIN`; the requirement asks for 2 distinct customers. |
| 5 | **Type / Data conversion** | The text `'khong_ro'` cannot be converted to `INTEGER` for column `age`. |
| 6 | **Logic** | `WHERE o.order_id IS NOT NULL` drops customers without orders, contradicting the requirement. |

Extend this practice by writing correct `SELECT` queries for Scenarios 4 and 6 yourself, then verify against the sample data. Errors like 1–3 and 5 are mostly flagged by the database itself; errors 4 and 6 require the author to verify result semantics independently.

## 10. Takeaways When Writing and Debugging SQL

- **Syntax error:** the engine cannot parse the SQL statement; fix grammar and delimiters.
- **Type error:** expressions or values do not match types/operators; fix operations, types, and conversions.
- **Constraint violation:** data violates rules enforced by the schema; understand why the rule exists and fix the data or operation properly.
- **Logical error:** SQL runs yet misrepresents the requirement; check row counts, join keys, filters, grouping, `NULL`s, and business expectations.

Two questions are always helpful: **"What did the database reject, if anything?"** and **"If the database accepted it, does the result match what I actually asked for?"** Answering both prevents you from mistaking error-free SQL for correct SQL.
