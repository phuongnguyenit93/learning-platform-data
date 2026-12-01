# Keywords, Identifiers, Literals, and Expressions in SQL

## 1. Four Components That Form an SQL Statement

An SQL statement is not merely a sequence of words read from left to right. The database management system (DBMS) parses the statement into **tokens**, checks syntax, resolves table and column names, determines the data types of expressions, and only then builds an execution plan. To read and write SQL clearly, it is first necessary to distinguish these four components:

| Component | Role | Example |
| --- | --- | --- |
| **Keyword** | Carries grammatical meaning or controls statement structure | `SELECT`, `FROM`, `WHERE`, `AND`, `AS` |
| **Identifier** | Names an object or temporary alias for reference | `products`, `unit_price`, `p`, `inventory_value` |
| **Literal** | Represents a value written directly in the statement | `25`, `100.50`, `'SQL'`, `TRUE`, `DATE '2026-11-14'` |
| **Expression** | Combines values, column references, operators, functions, etc. to produce a value or conditional result | `unit_price * stock_quantity`, `is_active = TRUE` |

Examine the statement:

~~~sql
SELECT
    product_name,
    unit_price * stock_quantity AS inventory_value
FROM products
WHERE is_active = TRUE
  AND stock_quantity > 0
ORDER BY inventory_value DESC;
~~~

Here:

- `SELECT`, `AS`, `FROM`, `WHERE`, `AND`, `ORDER BY`, and `DESC` are keywords.
- `product_name`, `unit_price`, `stock_quantity`, `inventory_value`, and `products` are identifiers.
- `TRUE` and `0` are literals / directly represented values.
- `unit_price * stock_quantity`, `is_active = TRUE`, and `stock_quantity > 0` are expressions.
- `*`, `=`, and `>` are operators; commas, periods, and parentheses serve as syntactic separators or grouping delimiters.

**A token does not always have a fixed role across every SQL system.** Some keywords can be used as names in permitted contexts; some keywords are reserved, while others are non-reserved. Exact rules depend on the DBMS and version. Distinguishing the context accurately is more important than memorizing a fixed list of keywords.

## 2. Sample Data for the Examples

This lesson uses syntax compatible with PostgreSQL and most standard SQL. Common differences with MySQL, SQL Server, and SQLite are noted where relevant. Create the following table and data in a practice database:

~~~sql
CREATE TABLE products (
    product_id       INTEGER PRIMARY KEY,
    product_name     VARCHAR(120) NOT NULL,
    unit_price       DECIMAL(12, 2) NOT NULL,
    stock_quantity   INTEGER NOT NULL,
    is_active        BOOLEAN NOT NULL,
    category         VARCHAR(50),
    created_on       DATE NOT NULL
);

INSERT INTO products (
    product_id, product_name, unit_price,
    stock_quantity, is_active, category, created_on
)
VALUES
    (1, 'O''Reilly SQL Guide', 450000.00, 4, TRUE, 'Sach',      DATE '2026-10-01'),
    (2, 'Ban phim',           900000.00, 0, TRUE, 'Phu kien', DATE '2026-10-15'),
    (3, 'Chuot',              350000.00, 8, FALSE, NULL,      DATE '2026-09-30'),
    (4, 'Man hinh',          3200000.00, 2, TRUE, 'Phu kien', DATE '2026-11-01');
~~~

The examples use unaccented names so readers can easily copy them across environments while preserving accented text data when the DBMS, connection, and data types support Unicode. The table contains four products: three active products, of which the keyboard (`Ban phim`) is out of stock; the mouse (`Chuot`) is discontinued and has a `NULL` `category`.

## 3. Keywords: Words Carrying Meaning in SQL Grammar

### 3.1. Keywords and Syntax

SQL uses keywords to indicate the type of operation and the position of components within a statement. For example:

~~~sql
SELECT product_id, product_name
FROM products
WHERE stock_quantity > 0
ORDER BY product_id;
~~~

`SELECT` starts a query; `FROM` specifies the data source; `WHERE` restricts rows; `ORDER BY` requests sorting. You can add line breaks, indentation, or whitespace between tokens in valid positions without changing the meaning:

~~~sql
select product_id, product_name from products
where stock_quantity > 0 order by product_id;
~~~

**SQL keywords are generally case-insensitive**, and writing keywords in uppercase is a convention to highlight structure rather than a strict requirement. You cannot insert whitespace between characters of a keyword to turn `SELECT` into `SE LECT`.

Some common groups of keywords:

| Group | Examples | Purpose |
| --- | --- | --- |
| Querying | `SELECT`, `FROM`, `WHERE`, `JOIN`, `ON` | Retrieve and combine data |
| Filtering/Logic | `AND`, `OR`, `NOT`, `IN`, `BETWEEN`, `LIKE`, `IS NULL` | Construct conditions |
| Grouping/Sorting | `GROUP BY`, `HAVING`, `ORDER BY`, `ASC`, `DESC` | Group and sort rows |
| Data Manipulation | `INSERT`, `UPDATE`, `DELETE`, `VALUES`, `SET` | Modify data |
| Object Definition | `CREATE`, `TABLE`, `ALTER`, `DROP`, `PRIMARY KEY` | Create and modify structures |
| Expression Control | `CASE`, `WHEN`, `THEN`, `ELSE`, `END`, `CAST` | Express calculations or branching |

`ORDER BY`, `GROUP BY`, and `IS NULL` are **syntactic clauses/phrases** composed of multiple tokens, not a single token.

### 3.2. Reserved Keywords and Object Names

A **reserved** keyword cannot be arbitrarily used as an unquoted table or column name; many SQL systems also have non-reserved keywords that are permitted as names in certain positions. Example to avoid:

~~~sql
-- May cause a syntax error or depend on the SQL dialect:
CREATE TABLE order (
    select INTEGER
);
~~~

Replace with clearer, less conflict-prone names:

~~~sql
CREATE TABLE sales_orders (
    sales_order_id INTEGER PRIMARY KEY,
    selected_count INTEGER NOT NULL
);
~~~

If you must keep a name matching a keyword for compatibility with an existing schema, you can wrap the identifier in appropriate quotes, such as `"order"` in standard SQL/PostgreSQL. However, this forces you to remain consistent with spelling and sometimes with casing as well.

### 3.3. Whitespace, Comments, and Statement Terminators

SQL generally ignores extra whitespace between tokens and supports two common comment styles:

~~~sql
-- Retrieve active products that are in stock
SELECT product_name, unit_price
FROM products /* product catalog table */
WHERE is_active = TRUE
  AND stock_quantity > 0;
~~~

`--` comments from that position to the end of the line; `/* ... */` creates a block comment. Support for nested block comments varies across DBMSs. A semicolon `;` typically separates or terminates statements in scripts and SQL clients; whether it is required on the final statement depends on the tool and execution interface.

## 4. Identifiers: Table, Column, Schema Names, and Aliases

### 4.1. Unquoted and Quoted Identifiers

Identifiers are commonly used for table, column, schema, view, and index names, result column names, and aliases (`alias`). For high portability across SQL systems, use unaccented names consisting of Latin letters, digits, and underscores, starting with a letter, such as:

~~~text
products
product_id
unit_price
created_on
~~~

Example using meaningful names:

~~~sql
SELECT p.product_name AS name, p.unit_price AS price
FROM products AS p;
~~~

In this statement, `products` is the table name, `p` is the table alias, `p.product_name` is a table/alias-qualified reference, and `name` and `price` are result column aliases. `AS` indicates an alias assignment; some systems or syntactic positions allow omitting `AS`.

Standard SQL uses double quotes to enclose identifiers that need to preserve special characters or casing:

~~~sql
SELECT product_name AS "Product Name"
FROM products
ORDER BY "Product Name";
~~~

`"Product Name"` is an **identifier containing a space**, not a character string. In PostgreSQL, **unquoted** identifiers are folded to lowercase during parsing, whereas quoted identifiers preserve their exact casing. In other DBMSs, case handling may differ depending on the engine, collation, or configuration.

| DBMS | Common Identifier Quoting Style |
| --- | --- |
| Standard SQL / PostgreSQL | `"Product Name"` |
| MySQL | Backticks (e.g., `` `Product Name` ``); double quotes may be used when the corresponding mode is enabled |
| SQL Server | `[Product Name]`; double quotes depend on the `QUOTED_IDENTIFIER` setting |
| SQLite | Supports double quotes; several other compatibility forms are also accepted |

Avoid overusing identifiers with spaces or keyword collisions, as constant quoting makes SQL harder to maintain. Maximum identifier length and allowed character sets also vary by DBMS.

### 4.2. Qualified Names and Ambiguous Column Names

When querying multiple tables, column names such as `id`, `name`, or `created_on` may appear on both sides of a `JOIN`. You need to qualify them with the table name or alias:

~~~sql
SELECT p.product_id, p.product_name
FROM products AS p
WHERE p.product_id = 1;
~~~

In databases with multiple schemas, a qualified name can take the form `schema_name.table_name` or `schema_name.table_name.column_name` depending on context; some DBMSs also support prefixing the database/catalog name. Here, the period `.` resolves the components of the name rather than acting as part of a string.

In SQL, a column alias computed in the `SELECT` list **generally cannot be referenced directly in the `WHERE` clause at the same query level**:

~~~sql
-- Not portable; many systems will reject it because the alias is not yet available in WHERE:
SELECT unit_price * stock_quantity AS inventory_value
FROM products
WHERE inventory_value > 1000000;
~~~

Write the expression directly in the condition instead:

~~~sql
SELECT unit_price * stock_quantity AS inventory_value
FROM products
WHERE unit_price * stock_quantity > 1000000
ORDER BY inventory_value DESC;
~~~

Alternatively, move the calculation into a subquery or CTE so the outer query can filter on it. Using aliases in `ORDER BY` is widely supported; alias scope in `GROUP BY`/`HAVING` varies by DBMS, so do not assume it behaves the same as `ORDER BY`.

## 5. Literals: Writing a Value Directly in SQL

A literal is data content written directly inside an SQL statement, as opposed to an **identifier** (a name pointing to a column or object) and a **query parameter** (a value bound at execution time).

### 5.1. Character Strings

In standard SQL, strings are enclosed in **single quotes**:

~~~sql
SELECT product_id, product_name
FROM products
WHERE category = 'Phu kien';
~~~

Two consecutive single quotes inside a string literal represent **one single quote** in the data:

~~~sql
SELECT product_id
FROM products
WHERE product_name = 'O''Reilly SQL Guide';
~~~

The string `'O''Reilly SQL Guide'` has the actual value `O'Reilly SQL Guide`. Using a backslash to escape strings depends on the DBMS and configuration; for portable SQL, prefer doubling single quotes, or better yet, use parameters when values come from an application. In normal contexts, `"Phu kien"` is a **quoted identifier**, not a string literal.

### 5.2. Integers, Decimals, and Scientific Notation

~~~sql
SELECT
    42 AS integer_value,
    19.95 AS decimal_value,
    1.25e3 AS scientific_notation,
    -7 AS negative_number;
~~~

For `-7`, the minus sign is typically parsed as a unary operator applied to the number `7`. The inferred type of a numeric literal and exact arithmetic rules can vary across DBMSs; for example, in integer division, some engines keep an integer result while others promote the type. For monetary values, prefer appropriate `DECIMAL(p, s)`/`NUMERIC(p, s)` columns instead of relying on `FLOAT`/floating-point arithmetic, which can introduce binary rounding issues.

### 5.3. Booleans, NULL, and Date/Time Values

~~~sql
SELECT product_name
FROM products
WHERE is_active = TRUE
  AND created_on >= DATE '2026-10-01';
~~~

- `TRUE` and `FALSE` are boolean literals when the DBMS supports the boolean type and corresponding syntax.
- `NULL` represents **no known value**, not the number `0`, an empty string `''`, or the text `'NULL'`.
- `DATE '2026-10-01'` is a standard SQL typed literal; other examples include `TIME '09:30:00'` and `TIMESTAMP '2026-10-01 09:30:00'`. Support for typed literals and time zone interpretation varies by DBMS.

In PostgreSQL, `TRUE` and the `BOOLEAN` type work directly as shown above; traditional SQL Server often uses a `BIT` column with `1`/`0` values instead of boolean literals. For applications targeting multiple DBMSs, check the dialect or let the driver/framework generate the appropriate syntax.

To convert types explicitly, use `CAST`:

~~~sql
SELECT
    CAST('125.50' AS DECIMAL(10, 2)) AS amount,
    CAST('2026-11-14' AS DATE) AS selected_date;
~~~

The result of `CAST` depends on data validity and type conversion rules; a date string literal written in an unambiguous format is much less sensitive to locale settings than forms like `'14/11/26'`. Some DBMSs also support binary, hexadecimal, interval, or proprietary literals; do not assume they are portable.

### 5.4. Literals and Parameters Are Not the Same

The following SQL statement contains a hardcoded literal:

~~~sql
SELECT product_id, product_name
FROM products
WHERE product_id = 1;
~~~

In an application, when a value comes from input or varies at runtime, pass a **bound parameter** instead of concatenating directly into the SQL string:

~~~java
// JDBC PreparedStatement: ? is a placeholder for a value.
String sql = "SELECT product_id, product_name FROM products WHERE product_id = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setInt(1, requestedProductId);
    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            System.out.println(rs.getString("product_name"));
        }
    }
}
~~~

Prepared statements separate SQL **syntax** from **input data**, assist with type handling, and prevent SQL injection when values are bound properly. Placeholders are typically used for **values**, and cannot directly substitute table/column names, keywords, or `ASC`/`DESC` directions. If an application must vary a column or table name dynamically, select it from a controlled allowlist of valid names and quote the identifier via the DBMS API rather than concatenating raw user input into the SQL statement.

## 6. Expressions: From Input Values to Result Values

An **expression** can be as simple as a literal (`100`) or a column reference (`unit_price`), or as complex as a multiplication, function call, or `CASE` construct. Depending on data types and context, an expression evaluates to a number, string, date/time, boolean, or `NULL`. A condition in `WHERE` is an expression evaluated under SQL logic.

### 6.1. Arithmetic Expressions

~~~sql
SELECT
    product_id,
    product_name,
    unit_price,
    stock_quantity,
    unit_price * stock_quantity AS inventory_value,
    unit_price * 0.90 AS discounted_price
FROM products
WHERE is_active = TRUE
ORDER BY product_id;
~~~

Common arithmetic operators include `+`, `-`, `*`, and `/` (the modulo operator `%` does not have uniform syntax across all engines). Multiplication and division normally have higher precedence than addition and subtraction; parentheses define evaluation order when needed:

~~~sql
SELECT
    10 + 2 * 3 AS a,
    (10 + 2) * 3 AS b;
-- a = 16, b = 36
~~~

Pay attention to numeric types and rounding in calculations: `1 / 2` can yield different results across DBMSs if both operands are integers; in PostgreSQL, use `1.0 / 2` or cast to a numeric type to express intent for a decimal result. Division by `0` normally raises an error, so handle it according to business rules—for instance, using `NULLIF(denominator, 0)` when a zero divisor should produce `NULL`.

### 6.2. Comparison, Set Membership, and String Pattern Expressions

| Operator / Syntax | Meaning | Example |
| --- | --- | --- |
| `=`, `<>` | Equal, not equal | `category <> 'Sach'` |
| `>`, `>=`, `<`, `<=` | Ordering comparison | `unit_price >= 500000` |
| `BETWEEN ... AND ...` | Closed range, inclusive of both endpoints | `unit_price BETWEEN 100000 AND 1000000` |
| `IN (...)` | Matches one of the listed values | `category IN ('Sach', 'Phu kien')` |
| `LIKE` | Matches a text pattern | `product_name LIKE 'Ban%'` |
| `IS NULL`, `IS NOT NULL` | Checks for missing values | `category IS NULL` |

Example:

~~~sql
SELECT product_id, product_name
FROM products
WHERE unit_price BETWEEN 400000 AND 1000000
  AND product_name LIKE 'B%';
~~~

In `LIKE`, `%` matches any sequence of characters (including an empty string), and `_` matches exactly one character according to the DBMS's character-handling rules. Case sensitivity and diacritic matching depend on each system's collation or operator. For instance, `LIKE 'B%'` on the sample data selects `Ban phim`.

### 6.3. Three-Valued Logic: TRUE, FALSE, UNKNOWN

SQL differs from two-valued boolean logic in many programming languages: comparing against `NULL` normally yields **UNKNOWN** rather than `TRUE` or `FALSE`. Specifically:

~~~sql
-- Do not use = to find NULL:
SELECT product_id
FROM products
WHERE category = NULL;  -- Selects no rows in standard SQL

-- Use IS NULL:
SELECT product_id, product_name
FROM products
WHERE category IS NULL; -- product_id = 3
~~~

Summary truth table illustrating three-valued logic:

| A | B | `A AND B` | `A OR B` |
| --- | --- | --- | --- |
| TRUE | UNKNOWN | UNKNOWN | TRUE |
| FALSE | UNKNOWN | FALSE | UNKNOWN |
| UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |

`NOT UNKNOWN` remains `UNKNOWN`. `WHERE` retains only rows where the conditional expression evaluates to **TRUE**; rows evaluating to FALSE or UNKNOWN are filtered out. Therefore:

~~~sql
SELECT product_id, product_name
FROM products
WHERE category <> 'Phu kien';
~~~

This query only selects products whose `category` is known and not `'Phu kien'` (product 1 in the sample data); it **does not** select product 3 where `category = NULL`. To include uncategorized products as well, write explicitly:

~~~sql
WHERE category <> 'Phu kien' OR category IS NULL
~~~

Be cautious with `NOT IN` when the list or subquery may contain `NULL`: the result can become UNKNOWN for rows that otherwise appear to qualify. For anti-existence checks, `NOT EXISTS` with an explicit correlated condition is usually easier to reason about.

### 6.4. Operator Precedence and Parentheses

In standard logical expressions, the typical precedence order is `NOT` → `AND` → `OR`; comparison operators form conditions before logical operators combine them. However, different operators—especially DBMS-specific ones—have their own precedence rules. **Add parentheses whenever ambiguity is possible**:

~~~sql
-- Select active products that are (in the Sach category or priced >= 2 million):
SELECT product_id, product_name
FROM products
WHERE is_active = TRUE
  AND (category = 'Sach' OR unit_price >= 2000000);
~~~

If you omit the parentheses and write `is_active = TRUE AND category = 'Sach' OR unit_price >= 2000000`, an inactive product with a high price can still be selected because `OR` sits outside the `is_active` condition. Parentheses both prevent logic bugs and make business intent explicit.

### 6.5. Functions, CASE, COALESCE, and String Concatenation

SQL functions are components of expressions: they take arguments and compute a result according to their return type and semantics.

~~~sql
SELECT
    product_name,
    UPPER(product_name) AS uppercase_name,
    COALESCE(category, 'Uncategorized') AS category_display,
    CASE
        WHEN is_active = FALSE THEN 'Discontinued'
        WHEN stock_quantity = 0 THEN 'Out of stock'
        ELSE 'In stock'
    END AS sale_status
FROM products
ORDER BY product_id;
~~~

- `UPPER(expression)` converts letters to uppercase according to the DBMS's character handling and collation.
- `COALESCE(a, b, ...)` returns the first **non-NULL** value, allowing `NULL` to be replaced with a display label.
- `CASE WHEN ... THEN ... ELSE ... END` forms a conditional expression; the first branch whose condition is TRUE is chosen, and `ELSE` applies when no branch matches. Without `ELSE`, the result when no branch matches is `NULL`.
- Standard SQL string concatenation uses `||`, such as `'ID ' || CAST(product_id AS VARCHAR(20))`; SQL Server typically uses `+`, while MySQL provides `CONCAT()` and may interpret `||` as logical OR depending on mode. This is a classic example of dialect differences.

Aggregate functions like `COUNT(*)`, `SUM(unit_price)`, or `AVG(unit_price)` are used in appropriate grouping/query contexts; window functions like `ROW_NUMBER() OVER (...)` have specific positional rules. Not every expression is valid in every position of an SQL statement.

## 7. Data Types and Context Determine How Expressions Are Interpreted

The same symbol can carry different meanings depending on data types and dialect:

~~~sql
SELECT
    5 + 2 AS arithmetic_sum,
    '5' || '2' AS text_concatenation;
~~~

On systems supporting the standard `||` operator, the first expression returns the number `7`, and the second returns the string `'52'`. Do not confuse SQL operators with string concatenation syntax in other languages.

Some implicit conversions between strings and numbers may be accepted by a DBMS, or they may be rejected or depend on configuration. Instead of writing `'10' + 5` and relying on the engine to guess your intent, use `CAST('10' AS INTEGER) + 5` when arithmetic is desired.

When an expression involves `NULL`, arithmetic operations usually return `NULL`: for example, `unit_price * NULL` does not yield `0`. If input data can be `NULL`, clarify the business meaning before using `COALESCE(..., 0)`, because "unknown" and "actually zero" are not equivalent.

Also remember that a query logically progresses through stages such as determining the data source (`FROM`), filtering rows (`WHERE`), grouping (`GROUP BY`), filtering groups (`HAVING`), projecting results (`SELECT`), and sorting (`ORDER BY`). This is a conceptual model for reasoning about column and expression validity, **not** a physical execution sequence that the SQL optimizer must follow verbatim.

## 8. Common Mistakes When Combining the Four Components

| Error-Prone Pattern | Issue | Appropriate Pattern |
| --- | --- | --- |
| `WHERE category = "Sach"` | Double quotes typically indicate an identifier, not a literal | `WHERE category = 'Sach'` |
| `WHERE category = NULL` | Comparing with NULL never evaluates to TRUE | `WHERE category IS NULL` |
| `WHERE category = 'NULL'` | Compares against a 4-character string, not NULL | `IS NULL` when checking for missing values |
| `SELECT unit_price stock_quantity` | `stock_quantity` may be parsed as an alias instead of a calculation | `SELECT unit_price * stock_quantity` |
| `WHERE is_active = TRUE AND category = 'Sach' OR stock_quantity > 0` | `OR` can broaden the result set unexpectedly | Wrap the intended condition group in parentheses |
| `WHERE inventory_value > 0` when the alias is defined in `SELECT` | The alias is not available in the same-level `WHERE` in standard SQL | Repeat the expression or place it in a subquery/CTE |
| Concatenating user input strings to build SQL | Risk of SQL injection and type/escaping errors | Use parameter binding |
| Using an unquoted column name `order` | Easily collides with a reserved keyword | Choose another name or quote properly per dialect |

**Rule for reading a statement:** identify keywords to see the structure; identify identifiers to see which objects are referenced; read literals to find fixed values; and finally analyze data types and operator precedence to understand expressions.

## 9. Self-Check Practice

Use the `products` table from Section 2 without modifying the data.

### Exercise 1 — Identify Components

In the SQL statement below, identify at least four keywords, four identifiers, two literals, and two expressions:

~~~sql
SELECT product_name, unit_price * 2 AS doubled_price
FROM products
WHERE category = 'Phu kien' AND is_active = TRUE;
~~~

**Suggested answer:** keywords include `SELECT`, `AS`, `FROM`, `WHERE`, `AND`; identifiers include `product_name`, `unit_price`, `doubled_price`, `products`, `category`, `is_active`; literals include `2`, `'Phu kien'`, `TRUE`; expressions include `unit_price * 2` and `category = 'Phu kien'`.

### Exercise 2 — Write an Aliased Expression

Retrieve the product name, original price, and 10%-discounted price for active products that are in stock. Sort by discounted price descending, and by `product_id` ascending on ties.

~~~sql
SELECT
    product_name,
    unit_price,
    unit_price * 0.90 AS sale_price
FROM products
WHERE is_active = TRUE
  AND stock_quantity > 0
ORDER BY sale_price DESC, product_id ASC;
~~~

With the sample data, the results in order are `Man hinh` (2,880,000) followed by `O'Reilly SQL Guide` (405,000). The query uses keywords to define clauses, identifiers to reference columns, literals for the discount factor, and an expression to compute `sale_price`.

### Exercise 3 — Distinguish Strings from Identifiers

Why are `WHERE product_name = 'Ban phim'` and `WHERE product_name = "Ban phim"` not equivalent in standard SQL? Answer: single quotes enclose string data; double quotes quote **column/object names**. Unless there is a column named `Ban phim`, the second form will typically raise a name-resolution error.

### Exercise 4 — Explain NULL and Logical Precedence

Predict whether the following query retrieves the product `Chuot`:

~~~sql
SELECT product_id
FROM products
WHERE category <> 'Sach' OR is_active = FALSE;
~~~

**Answer:** yes. For `Chuot`, `category <> 'Sach'` evaluates to UNKNOWN, while `is_active = FALSE` evaluates to TRUE; `UNKNOWN OR TRUE` is TRUE. If you remove `OR is_active = FALSE`, `Chuot` will not be selected because `WHERE` filters out UNKNOWN.

### Exercise 5 — Parameters and Dynamic Identifiers

An application receives a product ID entered by a user. State how to look up that ID without directly concatenating input into SQL, and explain why `?` cannot be used to substitute a table name in `FROM ?`.

**Hint:** write `WHERE product_id = ?` and bind the ID with a prepared statement (choosing the setter API matching the column type). A placeholder represents a **data value** inside an expression; query structure and identifiers must be parsed before binding, so dynamic table/column names must be chosen by the application from an allowlist.

## 10. Key Takeaways

An SQL statement becomes easy to understand when you clearly distinguish **keywords** (statement structure), **identifiers** (object/column names), **literals** (directly written data), and **expressions** (calculation or filtering rules). Single quotes are for strings, standard double quotes are for identifiers, and `NULL` must be handled under three-valued logic. For application queries, bind values with parameters and restrict dynamic identifiers to validated allowlists. Finally, always examine data types, parentheses, and DBMS dialect before concluding what an expression means.
