# SQL Standard, Dialects, and Statement Portability

> **Context:** SQL is the standard language for working with relational databases, yet a statement that runs properly on PostgreSQL will not necessarily run unchanged on MySQL, SQL Server, Oracle Database, or SQLite. This lesson explains why differences exist, which parts of SQL are standardized, how to read and write statements that transfer easily across management systems, and how to handle cases where a system-specific feature is required.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish the **SQL standard** from **SQL dialects** and understand why "supports SQL" does not mean identical syntax across all systems.
- Identify common barriers when porting statements between database management systems (DBMSs): data types, pagination, functions, identifiers, auto-generated keys, NULL handling, concurrent insert/update operations, and transactions.
- Write queries using the common core of SQL features, while recognizing cases where DBMS-specific code must be separated.
- Distinguish **syntactically runnable** from **correct in semantics, results, and performance**.
- Establish a portability testing approach on the exact database versions and configurations used by the application.

## 2. What Is the SQL Standard?

### 2.1. SQL Is a Declarative Language

SQL (Structured Query Language) is used to define, query, and manipulate data in relational databases. For query statements, developers describe **what data they want to retrieve**, while the DBMS chooses the concrete execution plan.

For example, the requirement "retrieve the ID and name of active customers, sorted by ID" can be written:

~~~sql
SELECT ma_khach_hang, ten_khach_hang
FROM khach_hang
WHERE trang_thai = 'ACTIVE'
ORDER BY ma_khach_hang;
~~~

This query does not dictate whether the DBMS must read the table using a full scan or an index. Two DBMSs may return the exact same result while implementing and optimizing it differently.

Common command groups include:

| Group | Purpose | Examples |
|---|---|---|
| Data Definition (DDL) | Create and modify structures | CREATE TABLE, ALTER TABLE, DROP TABLE |
| Querying and Data Manipulation | Read, insert, update, delete records | SELECT, INSERT, UPDATE, DELETE |
| Transaction Control | Confirm or roll back changes | COMMIT, ROLLBACK |
| Access Control | Grant and revoke privileges | GRANT, REVOKE |

**DQL, DML, DDL, DCL, TCL** is a classification commonly used in training materials; the boundaries and group names should not be mistaken for mandatory "modes" that exist identically in every DBMS.

### 2.2. Who Defines the Standard?

SQL is standardized in the **ISO/IEC 9075** series of standards. Many editions have been published over time, such as SQL-92, SQL:1999, SQL:2003, SQL:2016, and SQL:2023. Subsequent editions added or expanded expressions, querying, structured data, and new language features.

The standard describes the grammar and expected behavior of many SQL features. However:

1. The standard has many parts and features; a product may implement only a subset.
2. DBMSs frequently add **extensions** to solve specific needs or optimize for their architecture.
3. A feature with the same name can still differ in data types, limits, error handling, or edge cases.
4. The DBMS version and server configuration can change which syntax is accepted and how statements are interpreted.

Therefore, the practical question is **"does this feature behave correctly on the application's target DBMSs and versions?"**, rather than merely asking "is this statement SQL?".

### 2.3. Standard, Implementation, and Dialect

- **Standard SQL:** the language specified by the ISO/IEC 9075 standard.
- **SQL implementation:** the set of features and behaviors a DBMS actually provides.
- **SQL dialect:** the syntax, functions, data types, and SQL usage patterns characteristic of a given DBMS.

Popular management systems include **PostgreSQL**, **MySQL**, **Microsoft SQL Server** (often associated with **T-SQL**), **Oracle Database**, and **SQLite**. Do not refer to all of SQL as "MySQL" or "SQL Server": those are product names or ecosystems that implement SQL.

For example, a requirement to retrieve the first 10 rows after sorting can be expressed differently:

~~~sql
-- PostgreSQL, MySQL, SQLite
SELECT ma_khach_hang
FROM khach_hang
ORDER BY ma_khach_hang
LIMIT 10;
~~~

~~~sql
-- SQL Server
SELECT TOP (10) ma_khach_hang
FROM khach_hang
ORDER BY ma_khach_hang;
~~~

~~~sql
-- Oracle Database (12c and later)
SELECT ma_khach_hang
FROM khach_hang
ORDER BY ma_khach_hang
FETCH FIRST 10 ROWS ONLY;
~~~

All three statements serve the same business requirement, yet **LIMIT**, **TOP**, and **FETCH FIRST** are not drop-in replacements across every product.

## 3. What Levels Does SQL Portability Consist Of?

**Portability** is the ability to move statements, schemas, or data-access logic to another DBMS environment without extensive rewrites while still meeting requirements.

At least four levels should be distinguished:

| Level | Verification Question | Example |
|---|---|---|
| **Syntax** | Can another DBMS parse and execute the statement? | SQL Server does not use LIMIT the way PostgreSQL does. |
| **Semantics** | Does the statement interpret and process data the same way? | String comparison depends on collation; temporal operations depend on data types and time zones. |
| **Results and constraints** | Are returned rows, order, errors, atomicity, and correctness as expected? | Foreign key enforcement, UPSERT, and DDL inside transactions can differ. |
| **Performance** | Does the statement still meet requirements as data grows? | The same JOIN query can use a different execution plan on each DBMS. |

**A statement can be syntactically portable while still not being behaviorally portable.** For instance, a query without ORDER BY does not guarantee row ordering, even if the output looks "stable" when tested on one machine.

Portability always has a **scope**. A statement may port cleanly between PostgreSQL 16 and PostgreSQL 17, yet hit issues when moving from PostgreSQL to SQL Server. Even two versions of the same product can have feature differences.

## 4. Common SQL Core to Prefer When Writing Queries

Suppose a retail system has the following tables:

| Table | Illustrative Columns | Meaning |
|---|---|---|
| khach_hang | ma_khach_hang, ten_khach_hang, trang_thai | Customer catalog |
| don_hang | ma_don_hang, ma_khach_hang, tong_tien, trang_thai, ngay_dat | Customer orders |
| san_pham | ma_san_pham, ten_san_pham, gia_ban | Product catalog |

Columns are assumed to have appropriate types. This is an **illustrative model**, not a ready-to-run DDL script usable verbatim across all DBMSs.

### 4.1. SELECT, WHERE, JOIN, GROUP BY, and ORDER BY

A query using familiar and widely supported constructs:

~~~sql
SELECT
    k.ma_khach_hang,
    k.ten_khach_hang,
    COUNT(d.ma_don_hang) AS so_don_da_thanh_toan,
    COALESCE(SUM(d.tong_tien), 0) AS tong_da_mua
FROM khach_hang k
LEFT JOIN don_hang d
    ON d.ma_khach_hang = k.ma_khach_hang
   AND d.trang_thai = 'PAID'
WHERE k.trang_thai = 'ACTIVE'
GROUP BY k.ma_khach_hang, k.ten_khach_hang
ORDER BY tong_da_mua DESC, k.ma_khach_hang ASC;
~~~

Meaning:

- **LEFT JOIN** retains active customers even if they have no paid orders yet.
- The order status condition lives in **ON**. If moved down to WHERE, customers without matching orders would be dropped from the result.
- **COUNT(d.ma_don_hang)** returns 0 when there are no matching orders, because COUNT on a column ignores NULL values.
- **SUM** can return NULL when there are no matching value rows; **COALESCE** replaces NULL with 0.
- **GROUP BY** explicitly lists all selected non-aggregate columns, avoiding reliance on DBMS-specific grouping modes.
- **ORDER BY** explicitly specifies sort precedence. Customer ID acts as a tie-breaker when two customers have the same total amount.

When you need to fetch only a specific number of rows, add pagination according to the target DBMS rather than assuming row-limiting syntax is identical.

### 4.2. CASE, COALESCE, NULLIF, EXISTS

Many business tasks can be expressed using shared constructs:

~~~sql
SELECT
    ma_san_pham,
    gia_ban,
    CASE
        WHEN gia_ban >= 1000000 THEN 'CAO'
        WHEN gia_ban >= 200000 THEN 'TRUNG_BINH'
        ELSE 'THAP'
    END AS nhom_gia
FROM san_pham;
~~~

~~~sql
-- Retrieve only customers who have at least one paid order.
SELECT k.ma_khach_hang, k.ten_khach_hang
FROM khach_hang k
WHERE EXISTS (
    SELECT 1
    FROM don_hang d
    WHERE d.ma_khach_hang = k.ma_khach_hang
      AND d.trang_thai = 'PAID'
);
~~~

**EXISTS** checks for the presence of matching rows, avoiding creating multiple duplicate customer rows as a direct JOIN would when a customer has multiple orders. **CASE**, **COALESCE**, and **NULLIF** are widely supported, though the resulting type after implicit type conversion still needs verification against actual data.

### 4.3. Principles for Making Statements Less Dialect-Dependent

- Write explicit **JOIN ... ON** instead of comma-separated table joins with join conditions mixed into WHERE.
- Qualify column names clearly, especially when multiple tables share column names.
- Use **CASE**, **COALESCE**, **CAST**, **EXISTS**, **IN**, and common aggregates before reaching for DBMS-specific functions.
- Use ORDER BY only when ordering is required; never rely on physical storage order or order after GROUP BY.
- Avoid naming tables or columns after SQL keywords; use readable, consistent names that do not depend on case sensitivity.
- Pass parameters via your data-access driver's or library's **prepared statement / parameter binding** instead of concatenating strings to build SQL.
- Always check the documentation for the **specific DBMS version** before claiming a feature "runs everywhere".

## 5. Common Dialect Differences

The following table is an illustrative guide, not a guarantee that every version supports every syntax shown.

| Need | PostgreSQL | MySQL | SQL Server | Oracle Database | SQLite |
|---|---|---|---|---|---|
| Common row limiting | LIMIT | LIMIT | TOP or OFFSET ... FETCH | FETCH FIRST (12c+) | LIMIT |
| Common string concatenation | \|\| operator | CONCAT() | CONCAT() or + | \|\| operator | \|\| operator |
| Auto-generated key | GENERATED ... AS IDENTITY / serial | AUTO_INCREMENT | IDENTITY | GENERATED ... AS IDENTITY | INTEGER PRIMARY KEY tied to rowid* |
| Insert if missing, update on conflict | INSERT ... ON CONFLICT | INSERT ... ON DUPLICATE KEY UPDATE | Usually custom transaction logic or MERGE | MERGE | INSERT ... ON CONFLICT |
| Common boolean type | boolean | BOOLEAN is an alias for TINYINT(1) | bit | Version- and column-type-dependent | Convention of storing 0/1; no dedicated BOOLEAN storage class |
| Extract current date | CURRENT_DATE | CURRENT_DATE | CAST(GETDATE() AS date) | CURRENT_DATE | CURRENT_DATE (result is text-formatted) |

*In SQLite, key properties and rowid generation have detailed rules; do not assume every INTEGER column auto-increments identically. SQLite's AUTOINCREMENT keyword also carries specific semantics and should not be added out of habit.*

The subsections below explain why these differences can directly affect your data.

### 5.1. Identifiers and Quotes

In SQL, **string literals** are normally enclosed in single quotes:

~~~sql
SELECT ma_khach_hang
FROM khach_hang
WHERE trang_thai = 'ACTIVE';
~~~

Under standard SQL's delimited identifier syntax, special column or table names can be enclosed in **double quotes**:

~~~sql
SELECT "ten_khach_hang"
FROM "khach_hang";
~~~

However, DBMSs add their own conventions:

| DBMS | Common Delimited Identifier Convention |
|---|---|
| PostgreSQL, Oracle | "ten_cot" |
| MySQL | \`ten_cot\` by default; ANSI_QUOTES can be enabled |
| SQL Server | [ten_cot], or "ten_cot" when QUOTED_IDENTIFIER is appropriately set |
| SQLite | "ten_cot"; also accepts several compatible forms |

**Do not confuse** single quotes for string values with quotes for identifiers. Case-folding rules for identifiers are also inconsistent: PostgreSQL folds unquoted identifiers to lowercase, whereas the SQL standard specifies uppercase folding; MySQL also has table-name differences depending on OS and configuration.

**Recommendation:** prefer names without spaces, special characters, reserved words, or case-sensitivity dependencies—for example **ma_don_hang** instead of a spaced name like **Order Detail**. Consistent naming conventions reduce the need for system-specific quoting.

### 5.2. Strings and String Functions

Consider concatenating last and first names; each DBMS may express it differently:

~~~sql
-- PostgreSQL, Oracle, SQLite
SELECT ho || ' ' || ten AS ho_ten
FROM nhan_vien;
~~~

~~~sql
-- MySQL
SELECT CONCAT(ho, ' ', ten) AS ho_ten
FROM nhan_vien;
~~~

~~~sql
-- SQL Server
SELECT CONCAT(ho, ' ', ten) AS ho_ten
FROM nhan_vien;
~~~

The **||** operator is string concatenation in standard SQL, yet MySQL by default treats it as logical OR unless PIPES_AS_CONCAT mode is enabled. Even the CONCAT function can differ in how it handles NULL arguments. For instance, one system may treat NULL as an empty string during concatenation, while another propagates NULL to the result.

Define the desired rule explicitly rather than guessing from the function name. When business logic treats NULL as an empty string, you can normalize inputs:

~~~sql
SELECT
    COALESCE(ho, '') AS ho_hien_thi,
    COALESCE(ten, '') AS ten_hien_thi
FROM nhan_vien;
~~~

Then choose the corresponding concatenation operator/function in each dialect.

Another easily missed difference is **string length**. For example, MySQL distinguishes LENGTH() (byte length) from CHAR_LENGTH() (character length); SQL Server uses LEN() with specific rules for trailing spaces; PostgreSQL has CHAR_LENGTH(); SQLite has length(). With accented Vietnamese and Unicode text, byte vs. character differences can directly affect data validation.

### 5.3. Fetching N Rows and Pagination

Business requirement: "Fetch 10 customers, starting from position 21, sorted by customer ID ascending."

~~~sql
-- PostgreSQL, MySQL, SQLite
SELECT ma_khach_hang, ten_khach_hang
FROM khach_hang
ORDER BY ma_khach_hang
LIMIT 10 OFFSET 20;
~~~

~~~sql
-- SQL Server (2012 and later)
SELECT ma_khach_hang, ten_khach_hang
FROM khach_hang
ORDER BY ma_khach_hang
OFFSET 20 ROWS FETCH NEXT 10 ROWS ONLY;
~~~

~~~sql
-- Oracle Database (12c and later)
SELECT ma_khach_hang, ten_khach_hang
FROM khach_hang
ORDER BY ma_khach_hang
OFFSET 20 ROWS FETCH NEXT 10 ROWS ONLY;
~~~

Several DBMSs also support near-standard **OFFSET ... FETCH** syntax; however, differences in ORDER BY requirements and version support still need to be verified.

**Important notes:**

- Without ORDER BY, the notion of "first 10 rows" has no stable meaning.
- ORDER BY solely on a column with duplicate values can still produce unstable ordering among tied rows. Add a unique key at the end of the sort criteria when stable pagination is required.
- Large OFFSET values can be expensive. For screens scrolling through very large datasets, consider **keyset pagination** (fetching the next page based on the last key value of the previous page).
- Over continuously changing records, even an explicit ORDER BY does not keep OFFSET pages invariant across queries. Design an appropriate data consistency level.

Example of keyset pagination by ascending key:

~~~sql
-- Fetch the next page when the previous page ended at ID 1050.
-- Use only when ma_khach_hang has an appropriate comparison order.
SELECT ma_khach_hang, ten_khach_hang
FROM khach_hang
WHERE ma_khach_hang > 1050
ORDER BY ma_khach_hang;
~~~

To cap the page row count, the application must still append the row-limiting syntax appropriate for the DBMS.

### 5.4. Key Generation and Default Values

Designing an "auto-generated ID column" is one of the hardest points to port at the DDL layer.

~~~sql
-- PostgreSQL: a modern declaration style
CREATE TABLE nhom_hang (
    ma_nhom BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ten_nhom VARCHAR(100) NOT NULL
);
~~~

~~~sql
-- MySQL
CREATE TABLE nhom_hang (
    ma_nhom BIGINT AUTO_INCREMENT PRIMARY KEY,
    ten_nhom VARCHAR(100) NOT NULL
);
~~~

~~~sql
-- SQL Server
CREATE TABLE nhom_hang (
    ma_nhom BIGINT IDENTITY(1, 1) PRIMARY KEY,
    ten_nhom VARCHAR(100) NOT NULL
);
~~~

Oracle Database includes identity features in modern versions, yet details of defining and retrieving the newly inserted ID still differ. SQLite uses a rowid mechanism with specific declaration cases.

When migrating systems, do not just swap keywords: examine **how values are allocated, rollback behavior, how generated keys are retrieved, manual insert permissions, numeric limits, and sequence synchronization**. Application code should use key-retrieval mechanisms supported by the driver/library or DBMS and back them with real integration tests.

### 5.5. Combining INSERT and UPDATE on Key Conflict (UPSERT)

Business rule: there is a table **ton_kho(ma_san_pham, so_luong)**, where **ma_san_pham** has a UNIQUE or PRIMARY KEY. When receiving 5 units of product P01, the system must insert a row if absent, or add 5 if already present.

~~~sql
-- PostgreSQL
INSERT INTO ton_kho (ma_san_pham, so_luong)
VALUES ('P01', 5)
ON CONFLICT (ma_san_pham)
DO UPDATE
SET so_luong = ton_kho.so_luong + EXCLUDED.so_luong;
~~~

~~~sql
-- MySQL
INSERT INTO ton_kho (ma_san_pham, so_luong)
VALUES ('P01', 5)
ON DUPLICATE KEY UPDATE
    so_luong = so_luong + 5;
~~~

Modern SQLite supports **ON CONFLICT** syntax similar to PostgreSQL for many cases. SQL Server and Oracle can often use **MERGE** or a transactional update/insert pattern. However, safety under concurrent transactions depends on the DBMS, unique constraints, locking behavior, and isolation levels. Never conclude "MERGE is equivalent to UPSERT" in every situation.

**Key insight:** in PostgreSQL, the conflict target in the example is tied specifically to **ma_san_pham**; in MySQL, ON DUPLICATE KEY UPDATE can trigger on a violation of any relevant UNIQUE or PRIMARY KEY. If a table has multiple UNIQUE keys, two seemingly similar statements may update different rows. That is a **semantic** difference, not just syntax.

### 5.6. Data Types: Same Name Does Not Mean Same Behavior

Management systems differ on:

| Item | Aspects to Verify |
|---|---|
| Integers | Value range, UNSIGNED support or lack thereof, overflow behavior |
| DECIMAL/NUMERIC | Precision, scale, rounding, resulting type after arithmetic |
| FLOAT/REAL/DOUBLE | Binary floating-point error, type and precision |
| VARCHAR/CHAR/TEXT | Byte vs. character length, trailing spaces, collation |
| BOOLEAN | True boolean type, numeric type, or storage convention |
| DATE/TIME/TIMESTAMP | Time-zone awareness; precision; casting rules |
| BLOB/BINARY | Size limits, parameter binding, and comparison |
| JSON | Storage format, access operators, indexing, and query syntax |
| UUID | Native type vs. string/binary storage |

For example, a **BOOLEAN** declaration may be accepted in multiple systems, yet SQL Server commonly uses **BIT**, MySQL treats BOOLEAN as an alias for **TINYINT(1)**, and SQLite uses dynamic storage classes. Therefore, an application should never assume every DBMS returns the same value, same driver type, or same type-casting rules.

For monetary amounts, prefer a **DECIMAL/NUMERIC** type with precision and scale determined by requirements, and verify how the DBMS performs arithmetic on it. Using FLOAT for amounts requiring exact precision commonly causes representation errors.

### 5.7. NULL and Three-Valued Logic

In SQL, NULL indicates an unknown/missing value in the data model, and many expressions produce three logical outcomes: **TRUE**, **FALSE**, **UNKNOWN**.

~~~sql
-- Incorrect for the intent of finding rows with a NULL email:
SELECT ma_khach_hang
FROM khach_hang
WHERE email = NULL;
~~~

~~~sql
-- Correct:
SELECT ma_khach_hang
FROM khach_hang
WHERE email IS NULL;
~~~

The following statements have different meanings:

~~~sql
SELECT COUNT(*) FROM khach_hang;
-- Counts total rows.

SELECT COUNT(email) FROM khach_hang;
-- Counts rows where email is not NULL.
~~~

~~~sql
SELECT ma_khach_hang
FROM khach_hang
WHERE email IS NOT NULL;
~~~

Even though **IS NULL** and **COALESCE** are common tools, check specific rules around empty strings and NULL. Oracle has traditionally treated zero-length character strings as NULL in many contexts; PostgreSQL and MySQL distinguish empty strings from NULL. Thus, inputting **''** can yield different filtering or constraint-check outcomes.

**Pitfall with NOT IN:** if the subset contains NULL, a NOT IN expression can evaluate to UNKNOWN and return no rows unexpectedly.

~~~sql
-- Usually easier to reason about than NOT IN when the subset may contain NULL:
SELECT k.ma_khach_hang
FROM khach_hang k
WHERE NOT EXISTS (
    SELECT 1
    FROM don_hang d
    WHERE d.ma_khach_hang = k.ma_khach_hang
);
~~~

### 5.8. Dates, Times, Time Zones, and Type Casting

A string like **'2026-11-14'** might be inferred as a date type in one DBMS yet treated as text or require an explicit conversion in another.

Standard SQL defines temporal types and expressions, yet handling of instants, time-zone-aware types, input formats, local time, and precision still differs.

For example, the expression:

~~~sql
SELECT CURRENT_TIMESTAMP;
~~~

is widely supported, yet its **returned data type, time zone, and precision** are not necessarily identical.

Recommendations for applications:

1. Explicitly decide whether the business concept is a **calendar date** or an **absolute instant**.
2. Pass values via **typed parameters** in the driver/ORM, avoiding hand-built date/time strings.
3. Standardize time-zone storage and conversion, typically storing instants in UTC and converting to the user's time zone for display.
4. Test day boundaries, time-zone transitions, and sub-second precision truncation/rounding edge cases.
5. Avoid copying dialect functions like GETDATE(), NOW(), SYSDATE, or "date + integer" arithmetic to another DBMS without checking semantics.

### 5.9. String Comparison, Unicode, and Collation

**Collation** determines how strings are compared and sorted, potentially accounting for case, diacritics, language rules, and other factors. Two DBMSs running the same query:

~~~sql
SELECT ten_khach_hang
FROM khach_hang
ORDER BY ten_khach_hang;
~~~

can still sort Vietnamese names differently due to column or connection collation. **LIKE** conditions, **=** comparisons, **UNIQUE** constraints on strings, and trailing-space rules can also yield different outcomes.

For instance, if one environment treats **An** and **an** as equal while another is case-sensitive, migrating the schema can cause existing data to violate UNIQUE or change search results.

The solution is to explicitly define business requirements for **case sensitivity, diacritic sensitivity, Unicode normalization, comparison, and sorting**, then select an appropriate collation or data normalization strategy per DBMS. Never assume default sorting rules match across systems.

## 6. Schemas and Transactions: Often Overlooked When Looking Only at SELECT

A SQL codebase is not just queries. Portability also depends on how tables, constraints, and schema changes are managed.

### 6.1. Constraints Must Be Verified with Test Data

Concepts like **PRIMARY KEY**, **UNIQUE**, **FOREIGN KEY**, **NOT NULL**, and **CHECK** exist widely, yet enforcement and edge-case rules can vary by DBMS, version, and configuration.

Example:

~~~sql
CREATE TABLE don_hang (
    ma_don_hang INTEGER PRIMARY KEY,
    ma_khach_hang INTEGER NOT NULL,
    tong_tien DECIMAL(12, 2) NOT NULL,
    CONSTRAINT ck_tong_tien CHECK (tong_tien >= 0),
    CONSTRAINT fk_don_hang_khach
        FOREIGN KEY (ma_khach_hang)
        REFERENCES khach_hang(ma_khach_hang)
);
~~~

This is an illustrative schema design example for discussion. To run in practice, the **khach_hang** table must exist with compatible key/type definitions.

Things to verify when porting:

- Does the DBMS **actually enforce** CHECK and FOREIGN KEY in the application environment, rather than merely accepting the syntax?
- How many NULL values does UNIQUE allow, and are they treated as duplicates?
- When deleting a parent record, do **ON DELETE CASCADE**, **RESTRICT**, or **NO ACTION** have the exact intended meaning and timing?
- Do changing column types, adding NOT NULL columns, renaming columns, and adding indexes require dialect-specific migration syntax?

SQLite has a foreign key enforcement setting that must be enabled properly; some older MySQL versions accepted CHECK syntax without enforcing it. Therefore, a successful CREATE TABLE cannot be taken as proof that all constraints are guaranteed.

### 6.2. DDL and Transactions Are Not Uniform

For data-manipulation transactions, standard statements are:

~~~sql
BEGIN;
UPDATE tai_khoan
SET so_du = so_du - 100
WHERE ma_tai_khoan = 1;

UPDATE tai_khoan
SET so_du = so_du + 100
WHERE ma_tai_khoan = 2;

COMMIT;
~~~

The **transaction-start** syntax can differ by system (such as START TRANSACTION or BEGIN TRANSACTION), and the example above does not fully handle balance validation or error scenarios. Do not use it as a complete money-transfer workflow.

Differences are even sharper when **CREATE/ALTER/DROP** appear inside a transaction:

- Some DBMSs allow multiple DDL changes to be rolled back.
- Some DBMSs implicitly commit before/after certain DDL commands.
- Certain administrative or index-creation operations have specific restrictions on transaction context.

Therefore, migration scripts must be written and tested for the exact target DBMS rather than assuming "everything between BEGIN and ROLLBACK can be undone".

### 6.3. Syntax Is One Thing, Concurrency Behavior Is Another

The exact same pair of UPDATE/INSERT statements can behave differently under concurrent load due to isolation levels, locking rules, deadlocks, retries, and changes occurring between read and write. **Business-logic portability** requires data constraints, transactions, and conflict handling working together.

For example, a "SELECT to check existence; if absent, INSERT" pattern can hit a race condition if two transactions both observe the row missing. The fix requires a unique constraint and a safe insert/update mechanism suited to the target DBMS.

## 7. From Dialect-Specific Queries to Portable Design

Suppose an application originally ran on SQL Server with this query:

~~~sql
-- SQL Server dependent
SELECT TOP (5)
    [ma_don_hang],
    [ngay_dat],
    [tong_tien]
FROM [don_hang]
WHERE [trang_thai] = 'PAID'
ORDER BY [ngay_dat] DESC, [ma_don_hang] DESC;
~~~

The query contains SQL Server specifics: **TOP** and square brackets for identifiers.

It can be split into two layers.

**Shared logic layer:**

~~~sql
SELECT ma_don_hang, ngay_dat, tong_tien
FROM don_hang
WHERE trang_thai = 'PAID'
ORDER BY ngay_dat DESC, ma_don_hang DESC
~~~

**DBMS-specific row-limiting layer:**

~~~sql
-- PostgreSQL, MySQL, SQLite: append at end of statement
LIMIT 5;
~~~

~~~sql
-- Oracle Database: append at end of statement
FETCH FIRST 5 ROWS ONLY;
~~~

~~~sql
-- SQL Server: choose TOP (5) or appropriate OFFSET/FETCH
-- and keep ORDER BY so results have deterministic meaning.
~~~

This example illustrates **separating business requirements from varying syntax**; it does not mean you can concatenate string fragments mechanically. Complete SQL syntax should be built by a query builder or dialect adapter, and all dynamic values must be parameterized.

### 7.1. Using ROW_NUMBER Windowing When Appropriate

Another option is moving row-numbering logic into the query:

~~~sql
WITH don_da_xep AS (
    SELECT
        ma_don_hang,
        ngay_dat,
        tong_tien,
        ROW_NUMBER() OVER (
            ORDER BY ngay_dat DESC, ma_don_hang DESC
        ) AS so_thu_tu
    FROM don_hang
    WHERE trang_thai = 'PAID'
)
SELECT ma_don_hang, ngay_dat, tong_tien
FROM don_da_xep
WHERE so_thu_tu BETWEEN 1 AND 5
ORDER BY so_thu_tu;
~~~

**ROW_NUMBER() OVER (...)** and CTEs (**WITH**) are supported in modern versions of many major DBMSs. This approach often reduces pagination syntax differences in environments confirmed to support window functions, though it does not guarantee compatibility with older versions or optimal performance. An outer **ORDER BY** is still required to guarantee return order.

### 7.2. Choosing DBMS-Dependency Boundaries Deliberately

In practice, three common strategies exist:

| Strategy | Suitable When | Trade-offs |
|---|---|---|
| Use only the common SQL subset | Multiple target DBMSs, relatively basic queries | May miss powerful DBMS features or optimizations |
| Common SQL + dialect adapters | Most queries are alike, with a few spots like LIMIT/UPSERT differing | Must maintain and test each adapter |
| Use dialect-specific features in the data layer | System is committed to one DBMS and needs specialized features | Porting DBMSs later requires migration and code changes |

**You do not have to chase a single SQL query that "runs everywhere".** A better goal is defining the supported DBMS list upfront, using common features where sensible, and isolating differences into replaceable, well-tested components.

## 8. Writing Safe and Portable SQL in Applications

### 8.1. Parameterization Is the Data-Access Layer's Responsibility

Never build statements by directly concatenating user input:

~~~text
DO NOT:
"SELECT * FROM khach_hang WHERE email = '" + userInput + "'"
~~~

This invites **SQL injection** and fails when values contain quotes, Vietnamese diacritics, or date/time data.

Instead, use the prepared statement / parameter binding API of your data-access library. **Parameter placeholder syntax** varies by driver:

- JDBC commonly uses question marks **?**.
- PostgreSQL native clients commonly use positional **$1**, **$2**, ...
- Some drivers/DBMSs use named parameters like **:email** or **@email**.

Illustrative JDBC-style example:

~~~java
String sql = """
    SELECT ma_khach_hang, ten_khach_hang
    FROM khach_hang
    WHERE email = ?
    """;

try (PreparedStatement stmt = connection.prepareStatement(sql)) {
    stmt.setString(1, email);
    try (ResultSet rs = stmt.executeQuery()) {
        while (rs.next()) {
            System.out.println(rs.getString("ten_khach_hang"));
        }
    }
}
~~~

In Java applications, **JDBC provides a common API** for connecting, executing operations, and retrieving results; however, that does not automatically make every SQL string passed through JDBC portable. Drivers, returned data types, and dialects still must be handled properly.

### 8.2. SQL Variants Should Be Managed in One Place

If supporting both PostgreSQL and SQL Server, you can define a contract:

~~~text
listPaidOrders(limit, offset, sort)
    -> build parameterized SELECT statement
    -> append dialect-appropriate pagination clause
    -> return the same result structure to the business layer
~~~

The business layer should only ask for **the list of paid orders**, without needing to know whether TOP or LIMIT is used. Areas like JSON queries, full-text search, UPSERT, auto-generated keys, and migrations usually need dedicated adapters.

Even when using an ORM or query builder, inspect the actual SQL generated by the library: an abstraction can reduce differences, yet it does not erase every DBMS limitation.

## 9. Portability Assessment Process Before Switching DBMSs

### Step 1 — Lock Down the Support Scope

Specify exact **DBMS names, versions, drivers, and critical settings**. Saying "supports PostgreSQL and SQL Server" is too vague without listing versions as well as relevant collation, timezone, SQL mode, or constraint options.

### Step 2 — Inventory SQL Features in Use

Look for high-risk areas:

- LIMIT, TOP, OFFSET/FETCH, pagination patterns.
- AUTO_INCREMENT, IDENTITY, sequences, retrieving generated keys.
- UPSERT, MERGE, RETURNING/OUTPUT.
- String, JSON, date/time, pattern-matching, and full-text search functions.
- DDL migrations, computed/generated columns, specialized indexes.
- SQL inside stored procedures, triggers, views, or hand-written application queries.

### Step 3 — Classify and Decide on Solutions

For each feature, choose one of three paths:

1. **Keep as-is** if verified to work identically across all target DBMSs.
2. **Convert to a common expression** when a clear equivalent exists.
3. **Split into DBMS-specific variants** when syntax or behavior cannot be safely unified.

Do not swap features merely because their names look similar. For UPSERT, date/time, JSON, and collation, verify semantics too.

### Step 4 — Test Against Real DBMSs

A test suite running only on SQLite is **not sufficient** to verify that statements work on PostgreSQL or SQL Server. Integration tests should run against the actual target DBMSs using datasets covering:

- Rows with no related records, NULLs, empty strings, Unicode characters, and Vietnamese names.
- Duplicate sort values under ORDER BY, multi-page datasets, and concurrent writes/deletes between reads.
- Numeric boundary values at precision/scale limits and time-zone boundary instants.
- UNIQUE key conflicts, concurrent updates, rollbacks, and mid-transaction errors.
- FK/CHECK/UNIQUE constraint enforcement and migrations.

Compare **business-meaningful results**, not just error message strings or execution plans. Beyond correctness, measure runtime and check indexes on realistic data volumes.

### Step 5 — Maintain the Compatibility Contract

Include supported DBMSs in scheduled/CI test runs where feasible. Whenever adding new SQL features or upgrading driver/DBMS versions, re-test affected queries. If a feature runs on only one system, document that architectural decision so maintainers know the compatibility scope.

## 10. Common Misconceptions

| Misconception | What to Understand |
|---|---|
| "Every system supports SQL, so any statement will run anywhere." | Each system implements its own subset of the standard plus proprietary extensions. |
| "If a statement runs without error, the results are guaranteed to match." | NULLs, type casting, collation, time zones, and constraints can alter results. |
| "Having ORDER BY in a subquery keeps the outer result sorted." | To guarantee output order, place ORDER BY on the outermost query. |
| "LIMIT 10 always returns the exact same 10 rows." | Without a deterministic order, the 10 selected rows can change. |
| "Using JDBC/an ORM solves DBMS portability automatically." | A common access API does not standardize SQL syntax, schemas, or transaction semantics. |
| "Same data type name means equivalent data type." | Precision, range, NULLs, time zones, and casting rules must all be checked. |
| "Enabling a compatibility mode makes all differences vanish." | Compatibility settings adjust only partial behavior and can introduce new risks. |
| "Writing standard SQL makes queries fast everywhere." | Syntactic portability does not imply optimal performance. |

## 11. Practice Exercises

### Exercise 1 — Distinguishing Standard and Dialect

A teammate says: "Our query uses TOP, so it isn't SQL anymore."

**Question:** Is that statement true or false? Why?

<details>
<summary>Answer hint</summary>

False. It is still a SQL statement, using the TOP syntax from the SQL Server dialect. "SQL" refers to the overall language; dialect describes product-specific variations.
</details>

### Exercise 2 — NULL

Find customers who have not provided an email. Is the following query correct?

~~~sql
SELECT ma_khach_hang
FROM khach_hang
WHERE email = NULL;
~~~

<details>
<summary>Answer hint</summary>

No. You must use:

~~~sql
SELECT ma_khach_hang
FROM khach_hang
WHERE email IS NULL;
~~~
</details>

### Exercise 3 — LEFT JOIN

A report must display **all** active customers, including those who have not made a purchase yet. Which part of the query below drops customers without purchases?

~~~sql
SELECT k.ma_khach_hang, COUNT(d.ma_don_hang) AS so_don
FROM khach_hang k
LEFT JOIN don_hang d
    ON d.ma_khach_hang = k.ma_khach_hang
WHERE k.trang_thai = 'ACTIVE'
  AND d.trang_thai = 'PAID'
GROUP BY k.ma_khach_hang;
~~~

<details>
<summary>Answer hint</summary>

The condition d.trang_thai = 'PAID' in WHERE eliminates the NULL rows produced by LEFT JOIN. Move the order status condition into ON, while keeping the customer status condition in WHERE.
</details>

### Exercise 4 — Porting Pagination

Rewrite the requirement "fetch the next 10 customers after the first 20 rows" for SQL Server, knowing results must be sorted ascending by ma_khach_hang.

<details>
<summary>Answer hint</summary>

~~~sql
SELECT ma_khach_hang, ten_khach_hang
FROM khach_hang
ORDER BY ma_khach_hang
OFFSET 20 ROWS FETCH NEXT 10 ROWS ONLY;
~~~

This syntax works on SQL Server versions supporting OFFSET/FETCH and requires ORDER BY.
</details>

### Exercise 5 — Portability Assessment

An application is migrating from MySQL to PostgreSQL. Existing queries use CONCAT(), a status flag column declared as BOOLEAN, tables with AUTO_INCREMENT, and ON DUPLICATE KEY UPDATE.

**Question:** Which parts only need a syntax check, and which parts also need semantic and data checks?

<details>
<summary>Answer hint</summary>

All four parts must be checked thoroughly. String concatenation needs NULL-handling and return-type checks; BOOLEAN in MySQL is an alias for a numeric type whereas PostgreSQL has a native boolean type; AUTO_INCREMENT moves to identity/sequence and requires checking allocation and key retrieval; ON DUPLICATE KEY UPDATE differs from ON CONFLICT in both syntax and the scope of unique keys triggering updates. You cannot simply search and replace keywords in SQL files.
</details>

## 12. Key Takeaways and Reference Documentation

- **Standard SQL** establishes a shared language; **dialects** and **implementations** determine what actually runs on a specific DBMS, version, and configuration.
- **Portability** must account for syntax, semantics, constraints, transactions, output data, and performance.
- Constructs such as SELECT, WHERE, JOIN, GROUP BY, CASE, COALESCE, and EXISTS provide a solid foundation for multi-DBMS queries, yet still require testing.
- Areas that commonly need DBMS-specific handling include **pagination, auto-generated keys, UPSERT/MERGE, string/date-time functions, data types, collations, and DDL**.
- In real projects, clearly specify the **supported DBMSs and versions**, isolate dialect-specific features, and test directly against those systems.

When verifying specific syntax or behavior, consult **ISO/IEC 9075** alongside the official SQL documentation for the exact product and version: PostgreSQL Documentation, MySQL Reference Manual, Microsoft Learn (Transact-SQL), Oracle Database SQL Language Reference, and SQLite Documentation. Comparison tables in this lesson are educational; each DBMS's versioned documentation is the authoritative source for production implementation.
