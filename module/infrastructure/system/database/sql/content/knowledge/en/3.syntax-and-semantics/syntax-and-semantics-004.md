# Comments, Statement Terminators, and SQL Formatting

An SQL query does not consist solely of keywords like `SELECT`, `FROM`, or `WHERE`. When writing and reading SQL, you also need to understand **comments**, **semicolon statement terminators**, and **line breaks, indentation, and query alignment**. These elements help the SQL parser recognize statement boundaries while helping humans interpret the logic accurately, especially when a file contains multiple queries.

This lesson focuses on general SQL syntax and semantics, contrasting differences across PostgreSQL, MySQL, SQL Server, and various SQL execution tools. Basic SQL examples can be read standalone; examples using tables like `employees` and `orders` assume those tables already exist in the database.

## 1. First: SQL Distinguishes Meaningful Content from Presentation

When receiving SQL text, a database management system (DBMS) must identify **keywords**, **table/column names**, **operators**, **values**, **comments**, and **statement boundaries**. In most cases, extra spaces and blank lines *between syntactic elements* serve purely for readability.

These two forms express the exact same query:

```sql
SELECT id, full_name FROM employees WHERE is_active = TRUE;
```

```sql
SELECT
    id,
    full_name
FROM employees
WHERE is_active = TRUE;
```

However, **not every whitespace character or punctuation mark can be added, removed, or moved arbitrarily**:

- Keywords and names must be separated: `SELECT id` differs from the token `SELECTid`.
- Whitespace **inside a string** is data: `'Nguyen Van A'` differs from `'NguyenVanA'`.
- Commas separate expressions/columns; parentheses group expressions or denote parameters; semicolons separate or terminate statements depending on context.
- Comments prevent a span of text from **being parsed as executable SQL**; thus, where a comment opens or closes can alter what SQL actually executes.
- Case sensitivity of *object names* depends on the DBMS and quoted-identifier rules; never assume changing the case of every table or column name is harmless.

To read a query accurately, separate three layers: **executable SQL code**, **explanatory comments**, and **formatting conventions for readability**.

## 2. Writing Comments in SQL

Comments help readers understand why a query was written a certain way, explaining data assumptions, business rules, or design decisions. Normal comments do not produce query output.

### 2.1. Single-Line Comments with `--`

The standard, widely supported SQL syntax begins with **two hyphens** and extends to the end of the line:

```sql
-- Retrieve employees who are currently active.
SELECT id, full_name
FROM employees
WHERE is_active = TRUE;
```

They can also follow part of an SQL statement on the same line:

```sql
SELECT
    id,         -- Employee identifier key.
    full_name   -- Full name for display.
FROM employees;
```

In the examples above, each `--` turns the remainder of **that same line** into a comment. On the next line, SQL parsing resumes normally.

**Compatibility note:** MySQL requires `--` comments to have a whitespace or control character immediately following the second hyphen. Always write `-- note` (with a space) to avoid differences across DBMSs. Do not confuse SQL's `--` with `//` in Java/JavaScript: `//` is not universal SQL single-line comment syntax.

### 2.2. Block Comments with `/* ... */`

The `/*` and `*/` pair encloses a comment block, spanning part of a line or multiple lines:

```sql
/*
  This report only includes orders that have been paid.
  The total_amount column holds the amount for each order.
*/
SELECT order_id, total_amount
FROM orders
WHERE payment_status = 'PAID';
```

Block comments can also appear **between components of a statement**:

```sql
SELECT order_id, /* reconciliation ID */ total_amount
FROM orders;
```

The example above still retrieves both `order_id` and `total_amount`.

**Do not nest block comments if cross-DBMS compatibility is needed.** PostgreSQL permits nested `/* ... */` comments, but this behavior is not consistent across all DBMSs. The safe, readable approach is to use separate comment blocks or rephrase without nesting.

### 2.3. Comments Near String Data

Sequences that look like comment markers **inside a properly opened string literal** are simply data:

```sql
SELECT
    'A -- B' AS text_with_dashes,
    '/* example */' AS text_with_slashes,
    'Item 1; Item 2' AS text_with_semicolon;
```

In this query, `--`, `/* ... */`, and `;` sit inside string literals, so they do not start a comment or terminate the statement early. Likewise, when a single quote belongs to the string content itself, standard SQL syntax writes two consecutive single quotes to represent that character, such as `'O''Brien'`.

Determining what constitutes a string, comment, or quoted identifier belongs to the **DBMS parser**. Therefore, scanning for `--` or `;` via naive text splitting is insufficient for general SQL parsing.

### 2.4. Useful, Well-Placed Comments

An effective comment explains **why**, **business meaning**, **limitations**, or **special conditions**:

```sql
-- Exclude cancelled orders because revenue has not been recognized.
SELECT order_id, total_amount
FROM orders
WHERE order_status = 'COMPLETED';
```

Compare that with a comment that merely repeats syntax:

```sql
-- Select order_id and total_amount from the orders table.
SELECT order_id, total_amount
FROM orders;
```

The second comment adds virtually no information beyond the SQL itself.

When writing multi-step queries, you can use comments to separate logical stages:

```sql
-- Step 1: Select valid transactions.
WITH valid_orders AS (
    SELECT customer_id, total_amount
    FROM orders
    WHERE order_status = 'COMPLETED'
)
-- Step 2: Calculate revenue per customer.
SELECT
    customer_id,
    SUM(total_amount) AS revenue
FROM valid_orders
GROUP BY customer_id;
```

Never put passwords, tokens, or sensitive information inside comments, as they may be saved in SQL files, command history, or query logs. Also avoid leaving large blocks of commented-out SQL behind: they clutter queries and create confusion about which logic is active.

### 2.5. DBMS-Specific Exceptions

Beyond the two standard styles above, some DBMSs have proprietary syntax:

| DBMS | Single-Line Comment | Block Comment | Notes |
|---|---|---|---|
| PostgreSQL | `-- note` | `/* note */` | Supports nested block comments |
| MySQL | `-- note` or `# note` | `/* note */` | `--` requires whitespace/control character immediately after; `#` is a proprietary extension |
| SQL Server | `-- note` | `/* note */` | Supports nested block comment syntax in T-SQL |
| SQLite | `-- note` | `/* note */` | Do not rely on nested block comment behavior |
| Oracle Database | `-- note` | `/* note */` | Special comment-like forms are used to pass optimizer hints |

In some DBMSs, **comment-like syntax** carries special meaning: for example, Oracle uses `/*+ ... */` for optimizer hints, and MySQL uses version-conditional comments `/*! ... */` whose contents may be executed. Do not assume everything between `/*` and `*/` is inert text in every SQL dialect.

## 3. Semicolon `;` and Statement Boundaries

In SQL scripts, `;` normally marks the **end of a statement**, helping the DBMS or SQL runner recognize where the next statement begins:

```sql
SELECT 1 AS first_value;
SELECT 2 AS second_value;
```

These are two separate statements: the first returns `1`, and the second returns `2`. Writing them on the same line can still work if the tool supports executing multiple statements:

```sql
SELECT 1 AS first_value; SELECT 2 AS second_value;
```

However, placing each statement on its own line or block is easier to read, inspect, and debug.

### 3.1. When Must You Write a Semicolon?

Easy practical guidelines:

- **In multi-statement script files:** end every statement with `;` unless a tool or procedural language requires otherwise.
- **In interactive terminals:** many clients, such as `psql`, wait until they see a terminator before sending the complete SQL statement. Some clients also have dedicated execution commands.
- **In GUI tools:** when highlighting and running a single statement, some tools execute it even without a `;`. That is **client/editor behavior**, not a reason to omit terminators in scripts.
- **In applications:** an API or driver may allow only one statement per call and impose its own rule on `;`. For instance, when using a prepared statement, pass a single SQL statement as required by the driver without chaining multiple statements into one string.

Adding `;` at the end of standalone SQL statements is a helpful habit when learning SQL; when working with stored procedures, batch scripts, or specialized tools, check your runtime environment's rules.

### 3.2. Placing the Terminator in the Right Position

Never place `;` between clauses of the **same statement**:

```sql
-- Wrong: SELECT was terminated before the WHERE clause.
SELECT id, full_name
FROM employees;
WHERE is_active = TRUE;
```

```sql
-- Correct: WHERE still belongs to the same SELECT statement.
SELECT id, full_name
FROM employees
WHERE is_active = TRUE;
```

The terminator must also sit **outside string literals and comments** if you want it to separate statements:

```sql
SELECT 'The ; here is just data' AS description;
-- The ; here is inside a comment and does not start a new statement.
SELECT 3 AS count_value;
```

Do not confuse `;` with `,`: commas separate columns or expressions in a list, while semicolons terminate the entire statement.

### 3.3. Single-Line Comments and `;`

Comment placement can accidentally prevent a semicolon from **being recognized**:

```sql
-- Error-prone in scripts/terminals: the ; is commented out with the rest of the line.
SELECT id FROM employees -- get employee IDs;
```

In the example above, `-- get employee IDs;` is a comment; the `;` at the end of the line belongs to the comment as well. A terminal waiting for a semicolon will keep waiting for more input.

Fix:

```sql
-- Place the terminator before the end-of-line comment.
SELECT id FROM employees; -- Get employee IDs.
```

Or keep `;` at the end of the executable SQL:

```sql
SELECT id
FROM employees -- Retrieve ID list only.
;
```

The second form works but looks unnatural; prefer placing the semicolon immediately after the final SQL token.

### 3.4. `;` Is Not `COMMIT`

A `;` only **terminates a statement**. It does not automatically mean **committing a transaction**:

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 100
WHERE account_id = 1;

UPDATE accounts
SET balance = balance + 100
WHERE account_id = 2;

COMMIT;
```

This example illustrates a transaction in an environment with matching syntax such as PostgreSQL; it assumes the `accounts` table already exists. Both `UPDATE` statements end with `;`, yet the changes in the transaction are finalized by `COMMIT`. Auto-commit mode, transaction-start syntax, and specific commit behavior depend on the DBMS and client. Do not run balance-modifying examples against production data without a test environment.

## 4. Distinguishing SQL Statements from Client Control Commands

Some tokens look like SQL terminators but are actually interpreted by the **client**. This is a common pitfall when moving scripts between terminals, GUIs, and application drivers.

| Tool / Context | Example | Role |
|---|---|---|
| Standard SQL | `SELECT 1;` | `;` separates/terminates statements |
| SQL Server Management Studio or `sqlcmd` | `GO` on its own line | **Client batch separator**, not a T-SQL statement sent directly to the engine |
| MySQL command-line client | `DELIMITER //` | Changes the **client-side terminator** when entering blocks containing `;` |
| Oracle SQL*Plus / SQLcl | `/` on its own line | Tells the client to execute the SQL/PL/SQL buffer per tool rules |
| PostgreSQL `psql` | `\g` | Sends the current query buffer to the server; a `psql` **meta-command** |

### 4.1. Why Does SQL Server Often Use `GO`?

Example in SSMS or `sqlcmd`:

```sql
SELECT 1 AS first_value;
GO

SELECT 2 AS second_value;
GO
```

`GO` is interpreted by the client tool as a batch boundary, causing it to send each batch to SQL Server separately. `GO` is **not a standard SQL statement** and cannot normally be sent verbatim through JDBC/ODBC as a query. If moving a script to another tool, adapt it to how that tool handles batches.

### 4.2. Why Does MySQL Have `DELIMITER`?

Some procedure definitions contain multiple SQL statements inside them. If the MySQL CLI treated the first `;` as the end of input, it would submit an incomplete procedure definition. Therefore, you temporarily change the **client** delimiter:

```sql
DELIMITER //

CREATE PROCEDURE show_message()
BEGIN
    SELECT 'Hello SQL' AS message;
END//

DELIMITER ;

CALL show_message();
```

Here, `;` inside the procedure is part of the statements in the procedure body; `//` temporarily terminates the entire `CREATE PROCEDURE` command in the MySQL CLI. `DELIMITER` is not an SQL statement sent directly to the MySQL server. GUIs or migration tools may handle procedural scripts differently.

### 4.3. The `/` Slash in Oracle Tools

In SQL*Plus/SQLcl, a PL/SQL block can be executed with `/` on its own line:

```sql
BEGIN
    NULL;
END;
/
```

The `;` terminates statements inside the PL/SQL block; `/` is the client command to execute the buffered block. Do not blindly copy `/` into PostgreSQL/MySQL or direct SQL APIs.

**Principle:** always identify whether what you are writing is **SQL sent to the DBMS**, a **procedural language block**, or a **client-specific script**. Never assume terminators have the same meaning across all environments.

## 5. Formatting SQL for Readability and Fewer Mistakes

Clean formatting is especially valuable when queries involve multiple tables, complex predicates, aggregations, and nested subqueries. Normal formatting does not change SQL results, yet makes logic much easier to verify.

### 5.1. Highlight Keywords, Keep Object Names Consistent

You can write SQL keywords in uppercase to distinguish them from table and column names:

```sql
SELECT employee_id, full_name
FROM employees
WHERE department_id = 10
ORDER BY full_name;
```

Writing `SELECT`, `FROM`, `WHERE`, and `ORDER BY` in uppercase is a **formatting convention**, not a requirement of most DBMSs. Table and column names can follow `snake_case` like `employee_id`, or your project's convention. Stay consistent within a codebase; avoid casually changing the casing of quoted identifiers, as some DBMSs handle them differently from unquoted identifiers.

### 5.2. One Major Clause per Line; Scannable Column Lists

A single-line query is hard to inspect:

```sql
select e.employee_id,e.full_name,d.department_name from employees e left join departments d on e.department_id=d.department_id where e.is_active=true order by e.full_name;
```

The same logic, formatted:

```sql
SELECT
    e.employee_id,
    e.full_name,
    d.department_name
FROM employees AS e
LEFT JOIN departments AS d
    ON e.department_id = d.department_id
WHERE e.is_active = TRUE
ORDER BY e.full_name;
```

This layout makes it easy to locate:

- **`SELECT`**: the columns returned;
- **`FROM`** and **`JOIN ... ON`**: data sources and join conditions;
- **`WHERE`**: row filtering criteria;
- **`ORDER BY`**: result presentation order.

Either 2-space or 4-space indentation works; what matters is **consistency across the project**. When multiple tables share column names, assign table aliases (`e`, `d`) and qualify columns clearly.

### 5.3. Break Long Conditions and Clarify Operator Precedence

Complex conditions should be split onto separate lines by logical clause:

```sql
SELECT
    employee_id,
    full_name
FROM employees
WHERE is_active = TRUE
  AND department_id IN (10, 20)
  AND hired_at >= '2026-01-01';
```

With `AND` and `OR`, parentheses can determine **logical meaning**:

```sql
SELECT employee_id, full_name
FROM employees
WHERE is_active = TRUE
  AND (
      department_id = 10
      OR department_id = 20
  );
```

This query selects only active employees in department 10 **or** 20. If you omit the parentheses:

```sql
WHERE is_active = TRUE
  AND department_id = 10
   OR department_id = 20
```

...then under standard precedence (`AND` binds tighter than `OR`), the query can also return **inactive** employees in department 20. **Indentation does not replace parentheses**; always use parentheses to make condition grouping explicit.

### 5.4. Structuring Aggregate Queries

For reporting queries, place `GROUP BY`, `HAVING`, and `ORDER BY` on clear, separate lines:

```sql
SELECT
    customer_id,
    COUNT(*) AS order_count,
    SUM(total_amount) AS revenue
FROM orders
WHERE order_status = 'COMPLETED'
GROUP BY customer_id
HAVING SUM(total_amount) >= 1000000
ORDER BY revenue DESC;
```

`WHERE` filters rows before grouping, whereas `HAVING` filters groups after they are formed. Formatting makes this logical order visible, though it **cannot fix using the wrong clause**.

### 5.5. Clarifying Subqueries and CTE Structure

A **common table expression (CTE)** can break a large query into named, readable steps:

```sql
WITH completed_orders AS (
    SELECT
        customer_id,
        total_amount
    FROM orders
    WHERE order_status = 'COMPLETED'
),
customer_revenue AS (
    SELECT
        customer_id,
        SUM(total_amount) AS revenue
    FROM completed_orders
    GROUP BY customer_id
)
SELECT
    customer_id,
    revenue
FROM customer_revenue
WHERE revenue >= 1000000
ORDER BY revenue DESC;
```

CTE names describe each step's purpose; commas separate CTEs, and `;` appears only at the end of the **entire statement**. Do not mistake the comma between two CTEs for a statement terminator.

### 5.6. Do Not Let Formatting Mask Query Behavior

Several habits make SQL easier to review:

- **Select only needed columns** whenever possible instead of `SELECT *` in long-lived application queries.
- **Use meaningful aliases** for computed columns, such as `SUM(total_amount) AS revenue`.
- **Apply a consistent style for commas and parentheses**; keep short column lists on one line, and wrap longer ones.
- **Leave a blank line between independent SQL statements** in scripts, especially between table creation, data inserts, and queries.
- **Keep `;` at the end of statements** and place comments close to the logic they explain.
- **Do not confuse formatting with optimization**: neatly formatted SQL is not automatically faster. Performance still depends on table design, indexes, data volume, statistics, and the execution plan.

## 6. Common Mistakes Combining Comments and Formatting

### Mistake 1: `;` Turns Into Part of a Comment

```sql
-- Avoid
SELECT full_name FROM employees -- employee list;
```

```sql
-- Prefer
SELECT full_name
FROM employees; -- Employee list.
```

### Mistake 2: Commenting Out a Column Leaves a Trailing Comma

```sql
-- Wrong: full_name is commented out, leaving a trailing comma after id.
SELECT
    id,
    -- full_name
FROM employees;
```

```sql
-- Correct when selecting only id.
SELECT
    id
FROM employees;
```

When temporarily commenting out a column or condition, re-check remaining commas, `AND`/`OR` operators, and parentheses.

### Mistake 3: Premature `;` Causes Incorrect Execution

```sql
-- Wrong: WHERE no longer belongs to SELECT.
SELECT *
FROM employees;
WHERE department_id = 10;
```

```sql
-- Correct.
SELECT *
FROM employees
WHERE department_id = 10;
```

### Mistake 4: Assuming a Newline Terminates an SQL Statement

```sql
SELECT 1 AS first_value
SELECT 2 AS second_value;
```

A line break **does not automatically** act as a statement terminator. Two separate `SELECT` statements must be separated properly:

```sql
SELECT 1 AS first_value;
SELECT 2 AS second_value;
```

### Mistake 5: Copying Client Commands to Another DBMS

Commands like `GO` in SSMS or `DELIMITER` in the MySQL CLI are not universal SQL across all tools. Scripts executed in a GUI, migration tool, or Java program may need adjustments to how statements are split and dispatched.

### Mistake 6: Building SQL by String Concatenation and Naively Detecting `;`/Comments

In applications, never split SQL statements with naive operations like `split(";")` or strip lines starting with `--`: those sequences can appear inside string literals, block comments, and procedural blocks. For user input, always prefer **parameterized queries** (prepared statements) via the appropriate API instead of concatenating data directly into SQL; this is a correctness and security requirement beyond formatting.

## 7. Practice: Reading, Commenting, and Formatting an SQL Snippet

### Exercise 1: Distinguish Data Characters from Control Tokens

Read and run this in an environment supporting `SELECT` without `FROM`, such as PostgreSQL, MySQL, or SQLite:

```sql
-- Check comment markers and terminators.
SELECT
    'Floor 2; Room A -- internal' AS location,
    '/* not a comment */' AS note,
    7 AS seat_count; -- Statement ends at the ; before this note.
```

Answer for yourself:

1. How many columns does the result have?
2. Does the `;` inside `location` terminate the SQL statement?
3. Why does `-- internal` inside the string still appear in the output?

**Answer:** there are 3 columns; `;` and `--` inside single quotes are string content; the `;` that actually terminates the statement is after `7 AS seat_count`.

### Exercise 2: Fix a Misplaced Terminator

The snippet below has a statement-boundary error:

```sql
SELECT id, full_name;
FROM employees
WHERE department_id = 10;
```

Rewrite it as a single statement, preserving the filter condition with the terminator in the right place:

```sql
SELECT
    id,
    full_name
FROM employees
WHERE department_id = 10;
```

### Exercise 3: Format an Aggregate Query

Read the compact version below and break it into clear blocks:

```sql
select c.customer_id,c.customer_name,sum(o.total_amount) as revenue from customers c join orders o on o.customer_id=c.customer_id where o.order_status='COMPLETED' group by c.customer_id,c.customer_name having sum(o.total_amount)>=1000000 order by revenue desc;
```

One clean formatting:

```sql
-- Find customers whose total revenue from completed orders meets the threshold.
SELECT
    c.customer_id,
    c.customer_name,
    SUM(o.total_amount) AS revenue
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.customer_id
WHERE o.order_status = 'COMPLETED'
GROUP BY
    c.customer_id,
    c.customer_name
HAVING SUM(o.total_amount) >= 1000000
ORDER BY revenue DESC;
```

The table and column names in Exercises 2 and 3 are illustrative; create the matching schema or rename accordingly if practicing on another database. When formatting, compare **join conditions**, **filter conditions**, and **aggregate expressions** to be sure you only changed layout, not query semantics.

### Exercise 4: Choose a Helpful Comment

Given the query:

```sql
SELECT order_id
FROM orders
WHERE order_status = 'COMPLETED';
```

Between these two comments, which provides better context?

- A: `-- SELECT from the orders table.`
- B: `-- Reconcile completed orders only; cancelled orders generate no recognized revenue.`

**Answer:** B, because it states the business reason behind the filter condition. When documenting assumptions that could change, verify them against actual business rules.

## 8. Key Takeaways When Reading and Writing SQL Scripts

| Element | Primary Purpose | Key Point to Remember |
|---|---|---|
| `-- comment` | Explain through end of line | Do not place a required `;` after `--` |
| `/* comment */` | Comment a span or multiple lines | Avoid nesting blocks if cross-DBMS SQL is required |
| `;` | Separate/terminate SQL statements | Never put it between `SELECT` and its clauses |
| Line breaks, indentation | Help readers see structure | Usually do not terminate SQL statements; do not replace logic parentheses |
| Parentheses `( )` | Group expressions, arguments, subqueries | Can alter meaning when combining `AND` and `OR` |
| `GO`, `DELIMITER`, `/` | Client-specific script execution control | Do not treat as universal SQL statements |

Maintainable SQL requires **clear statement boundaries**, **purposeful comments**, and **consistent formatting**. When switching from one DBMS or execution tool to another, verify terminator rules and client-specific directives before running an entire script.
