# Identifier Rules, Delimiters, and Case Sensitivity in Cross-Database SQL

> **Module:** Database SQL  
> **Chapter:** Cross-Database SQL  
> **Lesson:** Identifier Rules, Delimiters, and Case Sensitivity

A query may run cleanly on PostgreSQL yet fail on Oracle because the table name's casing changed; run on SQL Server yet fail on MySQL because of square brackets; or create a table on Windows yet fail to find it on Linux because of how the operating system and MySQL handle file and table names.

These differences revolve around **identifiers**—names used to refer to SQL objects such as databases, schemas, tables, columns, views, indexes, constraints, sequences, procedures, and aliases.

An identifier can be written unquoted, such as **don_hang**, or delimited/quoted, such as **"don_hang"**, backticks, or square brackets depending on the DBMS.

Delimiters affect how the parser recognizes names, preserves uppercase/lowercase, and handles special characters. However, **delimiters do not make every DBMS follow the same case-sensitivity rules**. PostgreSQL, MySQL, SQL Server, Oracle, and SQLite behave differently; some behaviors also depend on version, configuration, collation, and operating system.

This lesson explains how to write portable object names, how to read generated names, how to qualify schemas/tables/columns, and how to build dynamic SQL safely when object names come from configuration or metadata.

---

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish identifiers from literals/values in SQL.
2. Explain regular identifiers and delimited identifiers.
3. Identify the roles of double quotes, backticks, and square brackets.
4. Understand case-folding rules for unquoted names.
5. Compare case sensitivity across PostgreSQL, MySQL, SQL Server, Oracle, and SQLite.
6. Distinguish object-name comparison from collation when comparing data values.
7. Understand reserved keywords and why they should not be used as table/column names.
8. Know identifier length limits and the risks of truncation.
9. Understand differences in Unicode, encoding, and character normalization in names.
10. Write consistent database, schema, table, and column names.
11. Understand qualified names and how DBMSs resolve objects via default schemas or search paths.
12. Convert delimited names from one DBMS to another.
13. Avoid name collisions when migrating from a case-sensitive environment to a case-insensitive one (and vice versa).
14. Use `PreparedStatement` properly and recognize why you cannot bind a table name as a value.
15. Construct dynamic SQL with identifiers controlled by an allowlist and proper dialect quoting rules.
16. Handle JDBC metadata, ORMs, aliases, and mixed-case column names.
17. Build a migration checklist and test on the exact target version and configuration.

## 2. What Is an Identifier?

An identifier is a name identifying an object or element in an SQL statement.

Example:

~~~sql
SELECT ten_khach_hang, email
FROM khach_hang
WHERE id = 100;
~~~

In the statement above:
- `ten_khach_hang` is a column name.
- `email` is a column name.
- `khach_hang` is a table name.
- `id` is a column name.
- `100` is a numeric literal, not an identifier.

Another example:

~~~sql
UPDATE don_hang
SET trang_thai = 'PAID'
WHERE ma_don = 'ORD-001';
~~~

`don_hang`, `trang_thai`, and `ma_don` are identifiers; `'PAID'` and `'ORD-001'` are string literals.

### 2.1. Why Distinguish Them?

SQL handles object names and values through two different mechanisms:

- **Identifiers** are typically resolved by the parser into tables, columns, indexes, or schemas during statement compilation.
- **Values** are data passed at execution time; they can be bound using parameter markers.

JDBC example:

~~~java
String sql = """
    SELECT id, ten_khach_hang
    FROM khach_hang
    WHERE email = ?
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, email);
    try (ResultSet rs = ps.executeQuery()) {
        // Process results.
    }
}
~~~

The `?` placeholder represents the **email value**, not a table name or column name.

### 2.2. You Cannot Bind a Table Name Like a Value

The following does not mean "read the table whose name is supplied by the parameter":

~~~sql
SELECT * FROM ?;
~~~

Neither the DBMS nor the driver treats that parameter as an identifier. Parameter markers represent expressions/values in permitted positions, not structural SQL tokens.

If you need to select a table dynamically, construct the SQL using a validated identifier and quote it according to the DBMS. Never concatenate raw user input into the statement.

## 3. Regular Identifiers and Delimited Identifiers

Two common forms:

**Regular identifier (unquoted):**

~~~sql
SELECT ten_khach_hang
FROM khach_hang;
~~~

Names typically follow the DBMS's standard character set and lexical rules. A name like `don_hang` is usually easy to port.

**Delimited identifier (quoted):**

~~~sql
SELECT "ten khach hang"
FROM "bang khach hang";
~~~

Delimiters allow spaces, keywords, or special characters according to DBMS rules. They also affect how uppercase/lowercase casing is preserved.

### 3.1. Common Delimiters

| DBMS | Common Identifier Delimiter | Examples |
|---|---|---|
| PostgreSQL | Double quotes | `"Order"` |
| Oracle | Double quotes | `"Order"` |
| SQL Server | Square brackets; double quotes when `QUOTED_IDENTIFIER` is `ON` | `[Order]`, `"Order"` |
| MySQL | Backticks; double quotes when `ANSI_QUOTES` is enabled | `` `Order` ``, `"Order"` |
| SQLite | Double quotes; also accepts certain compatibility forms | `"Order"`, `` `Order` ``, `[Order]` |

Single quotes are for **string literals**, not standard identifiers. Some DBMSs have legacy compatibility behaviors with single or double quotes, but you should never rely on them.

### 3.2. Quotes Are Not Decoration

Two names may be distinct:

~~~sql
CREATE TABLE don_hang (...);
CREATE TABLE "Don_Hang" (...);
~~~

In PostgreSQL and Oracle, these can be two different identifiers depending on case-folding rules. Once an object is created with delimiters, every query must reference the exact spelling/case required by that DBMS.

### 3.3. Names Without Spaces Are Usually Better

Names like `"Chi tiet don hang"` work technically, but require quoting every time and easily cause bugs in ORMs, migrations, dynamic SQL, and admin tools. Prefer:

~~~sql
chi_tiet_don_hang
~~~

Clear names that require no quoting are much more portable.

## 4. Case Sensitivity Rules: Key Concepts

Separate three distinct stages:

1. **Input spelling:** how you write the identifier in the SQL statement.
2. **Identifier folding/storage:** how the DBMS normalizes or stores that spelling.
3. **Name comparison/resolution:** how the DBMS compares names when looking up an object.

For example, if you write `Don_Hang`, a DBMS may:
- Fold it to lowercase.
- Fold it to uppercase.
- Store the spelling and compare case-insensitively.
- Store the spelling while comparison depends on collation or configuration.

Therefore, there is no universal "SQL is case-insensitive" rule applying to all identifiers across all DBMSs.

### 4.1. Summary Table

| DBMS | Unquoted Identifier | Quoted Identifier | Notable Rules |
|---|---|---|---|
| PostgreSQL | Folded to lowercase | Preserves exact case | `"Don_Hang"` differs from `don_hang` |
| Oracle | Folded to uppercase | Preserves exact case | `"Don_Hang"` differs from `DON_HANG` |
| SQL Server | Follows database/catalog collation | Delimiters do not force case sensitivity | CI/CS collation governs comparison |
| MySQL | Database/table depends on `lower_case_table_names` and platform | Backticks do not eliminate config differences | Keep names consistent across OSs |
| SQLite | ASCII case-insensitive for identifiers | Quotes do not make names case-sensitive | `TableA` and `tablea` refer to the same identifier normally |

This is an overview. Exact details also depend on version, collation, SQL mode, database compatibility settings, and initialization configuration.

## 5. PostgreSQL: Unquoted Identifiers Fold to Lowercase

PostgreSQL folds **unquoted** identifiers to lowercase.

The following statements reference the same name:

~~~sql
CREATE TABLE Don_Hang (
    ID BIGINT PRIMARY KEY,
    Ma_Don TEXT
);
~~~

~~~sql
SELECT id, ma_don
FROM don_hang;
~~~

PostgreSQL treats unquoted names as if written in lowercase. Hence unquoted `Don_Hang`, `DON_HANG`, and `don_hang` all resolve to `don_hang`.

### 5.1. Quoted Identifiers Preserve Case

~~~sql
CREATE TABLE "Don_Hang" (
    "ID" BIGINT PRIMARY KEY,
    "Ma_Don" TEXT
);
~~~

Queries must use exact casing:

~~~sql
SELECT "ID", "Ma_Don"
FROM "Don_Hang";
~~~

The following are not equivalent:

~~~sql
SELECT id FROM "Don_Hang";
~~~

~~~sql
SELECT "id" FROM "Don_Hang";
~~~

The column was created as `"ID"`, not `id` or `"id"`.

### 5.2. Common ORM Mistake

A migration creates a table with quoted `"Customer"`, while the ORM emits unquoted SQL:

~~~sql
SELECT id FROM Customer;
~~~

PostgreSQL looks for lowercase `customer` and fails to find `"Customer"`.

Solutions:
- Use unquoted lowercase names for new schemas.
- Or configure the ORM to always quote names consistently.
- Never mix both conventions within the same schema.

### 5.3. Identifier Length

PostgreSQL defaults to a limit of **63 bytes** per identifier (controlled by `NAMEDATALEN` at compile time). The limit is in bytes, not always Unicode characters.

Longer names may be silently truncated on the server. Two names differing only after the limit can become identical after truncation, causing collisions or wrong references.

Illustrative example:

~~~text
customer_order_history_archive_2026_version_a
customer_order_history_archive_2026_version_b
~~~

If names exceed the limit and differ only in the truncated tail, shorten them deliberately.

### 5.4. Schemas and search_path

PostgreSQL resolves unqualified table names using `search_path`:

~~~sql
SHOW search_path;
~~~

If both `public.khach_hang` and `app.khach_hang` exist, the query:

~~~sql
SELECT * FROM khach_hang;
~~~

selects the first matching object found in `search_path`.

In application code and critical migrations, qualify explicitly:

~~~sql
SELECT * FROM app.khach_hang;
~~~

`search_path` also has security implications: never place a schema where untrusted users can create functions or tables ahead of trusted schemas in the application's search path.

## 6. Oracle: Unquoted Identifiers Fold to UPPERCASE

Oracle folds unquoted identifiers to uppercase.

~~~sql
CREATE TABLE Don_Hang (
    ID NUMBER PRIMARY KEY,
    Ma_Don VARCHAR2(40)
);
~~~

The unquoted names created correspond to `DON_HANG`, `ID`, and `MA_DON`.

The following unquoted statements reference the same object:

~~~sql
SELECT id, ma_don FROM don_hang;
~~~

~~~sql
SELECT ID, MA_DON FROM DON_HANG;
~~~

### 6.1. Quoted Identifiers Preserve Case

~~~sql
CREATE TABLE "Don_Hang" (
    "Id" NUMBER PRIMARY KEY,
    "Ma_Don" VARCHAR2(40)
);
~~~

Reference:

~~~sql
SELECT "Id", "Ma_Don"
FROM "Don_Hang";
~~~

`"Don_Hang"` is case-sensitive. Writing unquoted `DON_HANG` looks for `DON_HANG`, not `"Don_Hang"`.

### 6.2. Avoid Creating Mixed-Case Quoted Names

~~~sql
CREATE TABLE "OrderItem" (...);
~~~

forces every query, migration, ORM, and tool to quote with exact casing. This typically increases integration cost. Unless there is a specific reason, use unquoted names like `ORDER_ITEM`.

### 6.3. Oracle Length Limits

Oracle supports identifiers up to **128 bytes for most object names in modern versions (12.2 and later)**. In older versions or databases with a low `COMPATIBLE` setting, the common limit is **30 bytes**. Some identifier types have specific rules.

If an application must run on older Oracle versions, keep names within 30 bytes for relevant object types; if targeting only modern releases, document the minimum version and verify specific identifier types.

### 6.4. Schemas in Oracle

A schema is typically tied to a user/owner. The query:

~~~sql
SELECT * FROM SALES.DON_HANG;
~~~

references the `DON_HANG` object in the `SALES` schema.

Oracle schemas do not use `database.schema` like SQL Server; database links use separate syntax, such as an object name followed by `@database_link`.

## 7. MySQL: Backticks and lower_case_table_names

MySQL typically uses backticks to quote identifiers:

~~~sql
CREATE TABLE `don_hang` (
    `id` BIGINT AUTO_INCREMENT PRIMARY KEY,
    `ma_don` VARCHAR(40) NOT NULL
);
~~~

Unquoted names are also valid for normal identifiers:

~~~sql
SELECT id, ma_don
FROM don_hang;
~~~

### 7.1. Double Quotes in MySQL

By default, double quotes usually denote string literals:

~~~sql
SELECT "don_hang";
~~~

Do not assume this is an identifier.

When the **ANSI_QUOTES** SQL mode is enabled, double quotes are used to quote identifiers and are no longer treated as normal string literal delimiters.

~~~sql
SET sql_mode = 'ANSI_QUOTES';
~~~

Production SQL modes usually contain multiple flags; never overwrite the entire `sql_mode` in production just to enable one flag. When writing cross-database SQL, backticks are MySQL-specific syntax; double quotes work for identifiers only when the mode is configured accordingly.

### 7.2. lower_case_table_names

MySQL database and table name behavior is governed by **lower_case_table_names** and the underlying filesystem/OS.

Common values:

| Value | General Model |
|---:|---|
| 0 | Stores names as declared and compares case-sensitively; typical default on Unix/Linux |
| 1 | Stores names in lowercase and compares case-insensitively; common on Windows |
| 2 | Stores as declared but looks up in lowercase; historically used on some case-insensitive filesystems |

Which values are valid depends on the OS, filesystem, and server initialization rules. Never change this setting arbitrarily on an already-initialized data directory; consult the exact version's documentation.

For example, one environment may distinguish:

~~~sql
SELECT * FROM Don_Hang;
~~~

and:

~~~sql
SELECT * FROM don_hang;
~~~

while another environment treats them as the exact same table.

### 7.3. Column Names and Table Names

Do not assume all MySQL identifier types follow identical case rules. Database/table names, column names, aliases, routine names, and trigger names can each have distinct rules. Filesystem differences primarily make database and table names environment-sensitive.

### 7.4. Deployment Rules

- Use lowercase for database and table names.
- Use identical spelling across all migrations.
- Never rely on case differences to distinguish two tables.
- Run integration tests on the exact production OS and MySQL configuration.
- Never move a schema created on Windows to Linux without verifying object names.

### 7.5. Length Limits

MySQL enforces limits by identifier type; database/table/column/index names typically have a 64-character limit, while aliases and certain other objects have separate limits. Do not apply a single number to every name category; check the version documentation for each object type.

## 8. SQL Server: Collation and QUOTED_IDENTIFIER

SQL Server supports two common delimiter styles:

~~~sql
SELECT * FROM [Order];
~~~

and:

~~~sql
SELECT * FROM "Order";
~~~

Square brackets are SQL Server-specific. Double quotes are interpreted as delimited identifiers when **QUOTED_IDENTIFIER ON** is active.

### 8.1. QUOTED_IDENTIFIER

This can be checked or configured per session:

~~~sql
SET QUOTED_IDENTIFIER ON;
~~~

When `ON`, `"Order"` is an identifier. When `OFF`, double quotes may be interpreted as string delimiters under legacy T-SQL behavior; do not rely on `OFF` in new code.

SQL Server requires `QUOTED_IDENTIFIER ON` for features such as indexed views, indexes on computed columns, and other objects under specific rules. Use `ON` consistently in scripts.

### 8.2. Bracket Quoting

~~~sql
SELECT [OrderId], [Customer Name]
FROM [sales].[Order];
~~~

If a name contains a closing square bracket, escape it by doubling the closing bracket per SQL Server rules:

~~~sql
SELECT [Column]]Name]
FROM [dbo].[SomeTable];
~~~

In dynamic SQL, use `QUOTENAME()` to quote SQL Server identifiers instead of unsafe string concatenation.

### 8.3. Case Sensitivity via Collation

SQL Server resolves object names according to the collation of the relevant catalog/database. Collations can be:
- `CI`: case-insensitive.
- `CS`: case-sensitive.
- `AI`: accent-insensitive.
- `AS`: accent-sensitive.

For example, under a `CI` collation, table names `Customer` and `customer` are treated as the same name. Under a `CS` collation, casing affects resolution.

**Square brackets or double quotes do not turn a CI collation into CS.** Quoting delimits tokens/names; it is not a case-sensitivity toggle.

### 8.4. Length Limits

SQL Server limits standard identifiers to 128 characters. Local temporary table names have a shorter effective limit because SQL Server appends an internal suffix. Certain objects or aliases have specific rules; check the identifier type.

### 8.5. Fully Qualified Names

SQL Server supports multipart names:

~~~sql
[server].[database].[schema].[object]
~~~

Not every context allows all four parts; linked servers, permissions, and statement types impose their own rules. Two-part names typically refer to `schema.object` in the current database.

## 9. SQLite: Flexible Quoting, ASCII Case-Insensitive Identifiers

SQLite accepts standard double quotes:

~~~sql
CREATE TABLE "don_hang" (
    "id" INTEGER PRIMARY KEY,
    "ma_don" TEXT NOT NULL
);
~~~

It also accepts compatibility forms such as backticks and square brackets:

~~~sql
SELECT `id` FROM [don_hang];
~~~

Prefer double quotes whenever quoting identifiers is truly necessary, to stay closer to the SQL Standard.

### 9.1. Case-Insensitive Identifiers

SQLite treats identifiers as ASCII case-insensitive during normal resolution. For example, `Don_Hang` and `don_hang` refer to the same object.

This applies to identifier names, not text value comparisons inside tables. Data comparisons still depend on collation and expressions.

### 9.2. Do Not Use Quotes to Create Two Tables Differing Only in Case

You cannot rely on:

~~~sql
CREATE TABLE "Customer" (...);
CREATE TABLE "customer" (...);
~~~

to create two independent tables in standard SQLite. The identifiers are treated as the same name under case-insensitive rules.

### 9.3. Database Qualifiers

SQLite commonly uses:
- `main.table_name` for the main database.
- `temp.table_name` for the temporary database.
- `alias.table_name` for an `ATTACH`ed database.

This is not a multi-tier schema hierarchy like PostgreSQL or SQL Server.

## 10. Delimiters and Literals: Comparison Table

| Syntax | Standard / Typical SQL Meaning | Notes |
|---|---|---|
| `'PAID'` | String literal | Uses single quotes |
| `100` | Numeric literal | Unquoted |
| `"order"` | Delimited identifier | Standard SQL; SQL Server needs `QUOTED_IDENTIFIER ON`, MySQL needs `ANSI_QUOTES` |
| `` `order` `` | Identifier | MySQL; SQLite also accepts it for compatibility |
| `[order]` | Identifier | SQL Server; SQLite also accepts it for compatibility |
| `N'Hello'` | Unicode string literal | T-SQL-specific prefix |
| `:order_id` | Bind placeholder in some clients/DBs | Not an identifier |
| `?` | Positional parameter marker | JDBC/SQLite/MySQL/drivers as supported |
| `$1` | Positional parameter in PostgreSQL protocol/SQL clients | Not standard JDBC syntax |
| `@p1` | T-SQL variable/parameter | Not a table identifier |

### 10.1. Single Quotes Are Not for Quoting Table Names

Incorrect or non-portable:

~~~sql
SELECT * FROM 'don_hang';
~~~

A DBMS may treat `'don_hang'` as a string literal rather than a table name. SQLite historically had certain compatibility quirks in token interpretation, but never rely on them.

Correct:

~~~sql
SELECT * FROM don_hang;
~~~

or quote using the appropriate dialect when needed:

~~~sql
SELECT * FROM "don_hang";
~~~

## 11. Reserved Keywords and Object Names

Words like `SELECT`, `TABLE`, `ORDER`, `GROUP`, `USER`, `INDEX`, `KEY`, `VALUE`, `LIMIT`, and `OFFSET` can be reserved or nonreserved depending on DBMS, version, and context.

For example, a table name:

~~~sql
CREATE TABLE order (...);
~~~

may fail because `ORDER` is a keyword.

If forced to use that name, you must quote it per dialect:

~~~sql
-- PostgreSQL, Oracle, SQLite:
CREATE TABLE "order" (...);
~~~

~~~sql
-- MySQL:
CREATE TABLE `order` (...);
~~~

~~~sql
-- SQL Server:
CREATE TABLE [order] (...);
~~~

However, renaming is usually better:

~~~sql
CREATE TABLE sales_order (...);
~~~

### 11.1. Keywords Change Across Versions

A name that was nonreserved in an older DBMS version can become a keyword in a newer release. New features add keywords that can break older migrations after an upgrade.

Therefore:
- Avoid names colliding with common keywords.
- Check the keyword list of your target DBMS and version.
- For broad portability, choose descriptive business names such as `sales_order`, `user_account`, or `group_member`.
- Never use quoting to mask a poor naming convention.

### 11.2. Identifiers Matching Function Names

Names such as `user`, `rank`, `value`, `position`, `current_date`, or function names can introduce ambiguity depending on the DBMS. Avoid naming columns after special keywords or built-in functions unless there is a clear benefit.

## 12. Identifier Length Limits

Limits are not uniform across systems or object types:

| DBMS | Common Limit | Notes |
|---|---|---|
| PostgreSQL | 63 bytes default | `NAMEDATALEN-1`; longer names may be truncated |
| Oracle | 128 bytes on modern versions; 30 bytes on older config/versions | `COMPATIBLE` and object type can affect limits |
| SQL Server | 128 characters for standard identifiers | Local temp tables have a lower effective limit |
| MySQL | Typically 64 characters for databases/tables/columns/indexes | Other identifier types may differ |
| SQLite | Depends on build/parser limits | Do not rely on extremely long names; check runtime/build |

### 12.1. Bytes and Characters Are Not the Same

Unicode names can use multiple bytes per UTF-8 character. Names containing accented Vietnamese characters can exceed byte limits before reaching the visible character count.

Never measure identifier length solely by the number of visible characters in your editor.

### 12.2. Truncation Causes Collisions

If a DBMS truncates long names, two names:

~~~text
ix_customer_order_archive_for_region_north
ix_customer_order_archive_for_region_south
~~~

can collide after truncation if the distinguishing portion falls beyond the limit.

Create intentionally short names, place distinguishing suffixes before the threshold, and inspect metadata after running DDL.

### 12.3. Cross-Version Rules

If a product must support older Oracle releases with a 30-byte limit, keep the naming policy under that threshold for affected object types. If targeting only modern engines, you can adopt wider limits, but document the minimum supported versions explicitly.

## 13. Unicode and Object Names

Some DBMSs allow Unicode in identifiers. However, parser support, byte limits, normalization, and administrative tooling vary.

Names like:

~~~text
khach_hang
khách_hàng
khach_hang_đã_xóa
~~~

may be valid in one system yet cause friction across clients, shell scripts, ORMs, migration tools, or filesystems.

### 13.1. Unicode Normalization

Two strings can look identical while having different Unicode encodings:
- An accented character represented by a precomposed code point.
- Or a base letter plus a combining mark.

Object names may not be normalized identically across DBMSs and toolchains. When generating names from external metadata, canonicalize them or reject names violating policy.

### 13.2. Unicode Case Folding

Case folding in ASCII, Turkish, German, and other scripts has complex rules. Never assume every DBMS uses the same Unicode version or identical case-conversion behavior.

### 13.3. Recommendations

For schemas requiring portability:
- Use lowercase ASCII.
- Use underscores.
- Avoid Vietnamese diacritics in identifiers.
- Avoid spaces and special characters.
- Keep names short.
- Keep accented display text in data values, not in table or column names.

Data values and object names have different requirements; never sacrifice Unicode support in user data just to keep identifiers simple.

## 14. Portable Naming Conventions

A portable naming convention:

| Element | Recommended Convention | Example |
|---|---|---|
| Database | lowercase ASCII | `sales_app` |
| Schema | lowercase ASCII | `sales` |
| Table | `snake_case` | `sales_order` |
| Column | `snake_case` | `created_at` |
| Primary key | `pk_<table>` | `pk_sales_order` |
| Foreign key | `fk_<child>_<parent>` | `fk_order_customer` |
| Unique | `uq_<table>_<column>` | `uq_customer_email` |
| Check | `ck_<table>_<rule>` | `ck_order_total_nonnegative` |
| Index | `ix_<table>_<columns>` | `ix_order_customer_created` |
| Sequence | `seq_<table>_<column>` | `seq_order_id` |
| View | `v_<purpose>` or clear business name | `v_open_orders` |
| Procedure | prefix per policy | `usp_close_order` |
| Trigger | `trg_<table>_<event>` | `trg_order_audit` |

These are conventions, not mandatory laws. Avoid the `sp_` prefix for stored procedures in SQL Server if your organization follows standard guidance, as names may conflict with system stored procedures and affect resolution; prefer `usp_` or a schema-based prefix.

### 14.1. A Short Rule Set

1. Start with a letter.
2. Use only `a-z`, `0-9`, and underscores.
3. Use lowercase.
4. Avoid spaces, hyphens, and dots inside a single identifier.
5. Avoid keywords.
6. Do not quote unless necessary.
7. Name constraints and indexes explicitly.
8. Keep names within the lowest limit of all target DBMSs.
9. Never create two names differing only by case.
10. Use explicit schema qualification in critical SQL.

### 14.2. Singular or Plural?

You may use `sales_order` or `orders`. What matters is consistency across the entire schema and documentation. There is no universal SQL rule requiring tables to be singular or plural.

### 14.3. Business-Meaningful Names

Prefer:

~~~text
customer_email
order_created_at
invoice_due_date
~~~

over:

~~~text
c1
dt2
val
data
~~~

Clear names make code, logs, metadata, and migrations much easier to read.

## 15. Schemas, Catalogs, and Fully Qualified Names

An object can be referenced by a simple name or a qualified name.

### 15.1. PostgreSQL

~~~sql
SELECT * FROM sales.customer;
~~~

The basic structure is `schema.table` within the connected database. PostgreSQL does not support three-part `database.schema.table` names to query another database like SQL Server; that requires a separate connection or mechanisms such as FDW/dblink.

### 15.2. MySQL

~~~sql
SELECT * FROM sales_db.customer;
~~~

Database and schema are synonymous in MySQL. There is no nested schema namespace inside a database like in PostgreSQL or SQL Server.

### 15.3. SQL Server

~~~sql
SELECT * FROM [SalesDB].[sales].[Customer];
~~~

The structure is typically `database.schema.object`; a leading server part may also appear when supported:

~~~sql
SELECT * FROM [LinkedServer].[SalesDB].[sales].[Customer];
~~~

### 15.4. Oracle

~~~sql
SELECT * FROM SALES.CUSTOMER;
~~~

Schemas are typically tied to a user/owner. Accessing another database can use a database link:

~~~sql
SELECT * FROM SALES.CUSTOMER@REMOTE_DB;
~~~

### 15.5. SQLite

~~~sql
SELECT * FROM main.customer;
~~~

You can `ATTACH` databases and assign aliases:

~~~sql
ATTACH DATABASE 'archive.db' AS archive;
SELECT * FROM archive.customer;
~~~

SQLite does not have multi-tier schema namespaces like PostgreSQL.

### 15.6. Summary Table

| DBMS | Common Qualifier Form | Meaning |
|---|---|---|
| PostgreSQL | `schema.table` | Schema within the connected database |
| MySQL | `database.table` | Database/schema synonym |
| SQL Server | `database.schema.object` | Database + schema + object |
| Oracle | `schema.object` | Owner/schema + object |
| SQLite | `database_alias.table` | `main`/`temp`/attached database |

Do not port `database.schema.table` strings across engines simply by swapping quote characters. The underlying namespace structures are genuinely different.

## 16. Name Resolution: Which Object Does the DBMS Find?

When you write:

~~~sql
SELECT * FROM customer;
~~~

the DBMS must locate `customer` in the default namespace or current search path.

Mechanisms:
- PostgreSQL: `search_path`.
- MySQL: current database.
- SQL Server: default schema, database context, and name resolution rules.
- Oracle: current schema, private/public synonyms, and object resolution.
- SQLite: database aliases/namespaces such as `main`, `temp`, and attached DBs.

### 16.1. Two Schemas with the Same Table Name

Suppose you have:
- `sales.customer`
- `support.customer`

The statement:

~~~sql
SELECT * FROM customer;
~~~

may read different tables depending on current schema, search path, or default database.

To be unambiguous:

~~~sql
SELECT * FROM sales.customer;
~~~

or use the appropriate qualifier for the DBMS.

### 16.2. Default Schema Is Not Access Permission

A table may be resolved via schema lookup while the user still lacks `SELECT` permission. Conversely, having permissions does not guarantee an unqualified name resolves to the intended object.

Check all of the following:
- Object resolution.
- Ownership.
- `GRANT`/roles.
- Search path / default schema.
- Row-level security if applicable.

### 16.3. Search Path and Security

If untrusted users can create functions or tables in a schema appearing ahead of the application schema in `search_path`, an unqualified query can invoke the wrong object. In PostgreSQL, manage `CREATE` privileges and `search_path` carefully; schema-qualify sensitive functions when appropriate.

## 17. Aliases and Case Sensitivity

Aliases give temporary names to columns or tables:

~~~sql
SELECT
    c.customer_id AS customer_id,
    c.display_name AS display_name
FROM customer AS c;
~~~

An alias does not create a new physical column. It names an output column or table reference within the query.

### 17.1. Quoted Aliases

~~~sql
SELECT total_amount AS "Total Amount"
FROM sales_order;
~~~

The result has a label containing a space. Clients and ORMs must read the exact column label.

More portable:

~~~sql
SELECT total_amount AS total_amount
FROM sales_order;
~~~

### 17.2. Mixed-Case Aliases

~~~sql
SELECT total_amount AS "TotalAmount"
FROM sales_order;
~~~

In PostgreSQL, quoted aliases preserve case; unquoted aliases fold to lowercase. Oracle also folds unquoted aliases to uppercase. SQL Server and MySQL have their own metadata/display rules. If the application reads columns by name, test `ResultSetMetaData.getColumnLabel()` on the real driver.

### 17.3. Aliases in WHERE

Not all DBMSs allow select-list aliases in `WHERE`, because logically `WHERE` is evaluated before output aliases are created.

Non-portable example:

~~~sql
SELECT price * qty AS line_total
FROM order_item
WHERE line_total > 100000;
~~~

Repeat the expression or use a subquery/CTE:

~~~sql
SELECT *
FROM (
    SELECT price * qty AS line_total
    FROM order_item
) AS x
WHERE x.line_total > 100000;
~~~

### 17.4. Aliases in ORDER BY

`ORDER BY` can generally reference select-list aliases, though when an alias matches a column name or keyword, engine-specific resolution rules can apply. Use simple, unique aliases and avoid keyword names.

## 18. Object Names and Namespace Collisions

Not all object types have independent namespaces or the same scope.

For example:
- Indexes may be scoped to a table or schema.
- Constraints have different naming scopes across DBMSs.
- Sequences typically reside in a schema.
- Triggers are normally tied to a table/schema.
- Procedures/functions can be overloaded by signature in some DBMSs.
- Temporary objects are scoped to a session/connection or transaction depending on the DBMS.
- Synonyms can shadow real objects.

### 18.1. Do Not Assume Constraint Names Are Database-Wide Unique

PostgreSQL, Oracle, SQL Server, and MySQL have different namespace rules for constraints, indexes, and triggers. During migration, DBMS-generated names can differ and collide after schema reorganization.

Explicitly naming constraints in DDL helps:
- Make errors easier to read.
- Simplify migration management.
- Avoid unpredictable auto-generated names.
- Map constraints cleanly in application error handling.

Still, always respect the target DBMS's length limits and uniqueness scope.

### 18.2. Index Names

~~~sql
CREATE INDEX ix_order_customer_created
ON sales_order(customer_id, created_at);
~~~

Syntax may vary in schema/table placement or options; index names may also need uniqueness within different scopes. Verify the target DDL instead of only swapping delimiters.

## 19. Temporary Tables and Special Names

Temporary tables have different scopes:
- SQL Server: names usually start with `#` or `##`, local/global temp tables stored in `tempdb`.
- PostgreSQL: `CREATE TEMP TABLE`, typically bound to session or transaction lifetime via `ON COMMIT`.
- MySQL: `CREATE TEMPORARY TABLE`, session-scoped.
- Oracle: global temporary tables have persistent definitions while rows are session/transaction-scoped; private temporary tables depend on version.
- SQLite: `TEMP`/`TEMPORARY` tables live in the connection's `temp` database.

Never port `#`-prefixed names from SQL Server to PostgreSQL or assume MySQL `TEMPORARY` semantics match Oracle global temporary tables.

Temp table names can also collide across sessions, database contexts, or schemas; understand their lifecycle and cleanup clearly.

## 20. Dynamic SQL: Identifiers Cannot Be Bound, They Must Be Controlled

Suppose a user chooses a sort field:

~~~text
sort_by = "created_at"
direction = "DESC"
~~~

You cannot write:

~~~sql
SELECT *
FROM sales_order
ORDER BY ?;
~~~

passing `created_at` as a parameter and expecting it to become a column name. The DBMS interprets the parameter as a constant value.

### 20.1. Identifier Allowlisting

Java:

~~~java
Map<String, String> allowedSortColumns = Map.of(
    "createdAt", "created_at",
    "total", "total_amount",
    "status", "status"
);

String column = allowedSortColumns.get(request.sortBy());
if (column == null) {
    throw new IllegalArgumentException("Unsupported sort field");
}

String direction = switch (request.direction()) {
    case "ASC" -> "ASC";
    case "DESC" -> "DESC";
    default -> throw new IllegalArgumentException("Invalid direction");
};

String sql = "SELECT id, ma_don FROM sales_order ORDER BY "
        + column + " " + direction;
~~~

Here:
- `column` comes from a fixed allowlist.
- `direction` comes from an enum/allowlist.
- Any filter values are still bound via `PreparedStatement`.
- Raw user input is never concatenated into SQL.

### 20.2. Quote Identifiers Using the Right Dialect

If an identifier contains special characters, quote it using DBMS rules:
- PostgreSQL/Oracle: double quotes, escaping internal double quotes by doubling them.
- MySQL: backticks, escaping internal backticks by doubling them.
- SQL Server: `QUOTENAME()` or a safe helper, usually using square brackets.
- SQLite: double quotes with internal double quotes escaped per SQLite rules.

Do not use a single quoting function across all five engines unless you have a well-tested dialect abstraction.

### 20.3. Quoting Does Not Replace Allowlisting

Properly quoting malicious input may turn it into a non-existent object name, yet it could still access a table or column the user is not authorized to query. Therefore, always:
1. Allowlist permitted objects.
2. Quote according to dialect.
3. Bind all values.
4. Enforce authorization.
5. Never trust unvalidated metadata from user input.

### 20.4. Do Not Use String-Quoting Functions for Identifiers

MySQL `QUOTE(value)` produces an escaped string literal; it is not an identifier-quoting function. SQL Server `QUOTENAME()` is for identifiers. PostgreSQL has `quote_ident()`. Oracle provides `DBMS_ASSERT` helpers and appropriate quoting utilities.

## 21. Stored Procedures and Dynamic SQL by DBMS

### 21.1. PostgreSQL

Use `%I` in `format()` to quote identifiers in PL/pgSQL:

~~~sql
EXECUTE format(
    'SELECT count(*) FROM %I.%I',
    schema_name,
    table_name
);
~~~

Use `%I` for identifiers and `USING` for values:

~~~sql
EXECUTE format(
    'SELECT count(*) FROM %I.%I WHERE status = $1',
    schema_name,
    table_name
)
INTO row_count
USING wanted_status;
~~~

### 21.2. SQL Server

`QUOTENAME()` quotes an identifier safely:

~~~sql
DECLARE @table_name sysname = N'sales_order';
DECLARE @sql nvarchar(max);

SET @sql = N'SELECT COUNT(*) FROM '
         + QUOTENAME(N'sales')
         + N'.'
         + QUOTENAME(@table_name);

EXEC sys.sp_executesql @sql;
~~~

When values are dynamic, pass them as parameters to `sp_executesql`; never concatenate values into the SQL string.

### 21.3. Oracle

Oracle provides `DBMS_ASSERT` to validate/quote names for specific identifier types. Dynamic SQL uses `EXECUTE IMMEDIATE` or `DBMS_SQL`, binding variables for values. Do not treat `DBMS_ASSERT` as a complete replacement for authorization or allowlisting.

### 21.4. MySQL

MySQL dynamic SQL typically uses `PREPARE`/`EXECUTE`. Parameter markers bind values; identifiers must be placed into the SQL text after allowlisting and proper backtick quoting. Never concatenate raw input.

### 21.5. SQLite

The SQLite API binds values; table and column names must appear in the SQL text. Applications must allowlist and quote identifiers properly, or use a controlled query-builder/metadata API.

## 22. JDBC Metadata and Identifier Names

JDBC exposes metadata:

~~~java
DatabaseMetaData meta = connection.getMetaData();

String quote = meta.getIdentifierQuoteString();
String product = meta.getDatabaseProductName();
String version = meta.getDatabaseProductVersion();

System.out.println(product + " " + version);
System.out.println("Quote = " + quote);
~~~

`getIdentifierQuoteString()` returns the quote string reported by the driver for the DBMS; it may be a double quote, backtick, or empty string if the driver does not support or use delimiters via that API.

### 22.1. Metadata Patterns

Methods like `getTables` and `getColumns` often accept patterns. `%` and `_` can act as wildcards in metadata patterns; to match a name containing literal wildcard characters, escape them using `getSearchStringEscape()`.

Example:

~~~java
String escape = meta.getSearchStringEscape();
~~~

Never pass a table name containing an underscore and assume metadata treats it as a literal underscore; it may be interpreted as a single-character wildcard depending on the API.

### 22.2. getColumnName and getColumnLabel

- `getColumnName()`: the underlying source column name as reported by the driver.
- `getColumnLabel()`: the alias/output label if specified.

When a query uses an alias:

~~~sql
SELECT customer_id AS customer_ref
FROM customer;
~~~

applications should normally read by label:

~~~java
rs.getString("customer_ref");
~~~

Labels are subject to DBMS/driver case and quoting rules; test if using mixed case.

### 22.3. Case-Insensitive Maps in Applications

Some frameworks map column labels case-insensitively. This can mask bugs on PostgreSQL or Oracle when quoted identifiers are case-sensitive. Never rely on a convenience map as proof that a schema is portable.

## 23. ORMs and Naming Strategies

ORMs typically separate two concepts:
- **Implicit naming strategy:** derives table/column names from entity/property names.
- **Physical naming strategy:** transforms logical names into physical names such as `snake_case`.

Java example:

~~~java
@Entity
@Table(name = "sales_order")
public class SalesOrder {
    @Id
    @Column(name = "id")
    private Long id;

    @Column(name = "created_at")
    private Instant createdAt;
}
~~~

Never let one environment create `SalesOrder` while another creates `sales_order` due to inconsistent naming strategies.

### 23.1. Quoted Identifiers in ORMs

An ORM can enable global quoting, causing every table and column to be quoted. This alters PostgreSQL/Oracle case-folding semantics and can break schemas created by unquoted SQL scripts.

If you use quoting:
- Decide upfront.
- Apply it consistently across migrations and the ORM.
- Never vary it between environments.
- Test schema validation.
- Check constraint and index names generated by the ORM.

### 23.2. Schema Validation

An entity mapping passing on H2 may still fail on PostgreSQL, MySQL, or SQL Server due to identifier folding or keyword differences. H2 is not sufficient proof of portability. Run integration tests on the production DBMS or Testcontainers/equivalent runtimes.

## 24. Migrations: Case-Insensitive to Case-Sensitive and Vice Versa

This is a major source of migration bugs.

### 24.1. Two Tables Differing Only by Case

A PostgreSQL source may contain:

~~~sql
CREATE TABLE customer (...);
CREATE TABLE "Customer" (...);
~~~

Because unquoted `customer` folds to lowercase while quoted `"Customer"` preserves case, both tables can coexist.

When migrating to a SQL Server database with a `CI` collation, the two names collide. MySQL in a case-insensitive setup or SQLite also cannot create both.

### 24.2. Conversely: Mixed-Case Names on Oracle/PostgreSQL

An Oracle schema with unquoted tables stores uppercase `CUSTOMER`. A migration script to PostgreSQL using unquoted `CREATE TABLE CUSTOMER` creates lowercase `customer`—unquoted queries still run, yet metadata and ORMs may observe different casing.

If the migration quotes `"CUSTOMER"` in PostgreSQL, the name stays uppercase and unquoted `customer` queries can no longer find it.

### 24.3. Build an Inventory Before Migrating

Catalog all of the following:
- Full names and schemas.
- Object types.
- Actual stored case.
- Folded names on the target DBMS.
- Truncated names under target length limits.
- Collisions caused by collation or case folding.
- Newly reserved keywords.
- Special Unicode characters or normalization differences.
- Dependent indexes, constraints, and routines.

### 24.4. Renaming Rules

Choose a canonical naming policy, such as lowercase ASCII `snake_case`. Create an explicit mapping:

| Source Name | Target Name | Reason |
|---|---|---|
| `"Customer"` | `customer` | Remove mixed-case quoting |
| `ORDER` | `sales_order` | Avoid keyword |
| `CustomerEmail` | `customer_email` | Standardize to `snake_case` |
| `ix_order_customer_created_at_archive` | `ix_order_cust_created` | Reduce length |

Apply the mapping consistently across DDL, foreign keys, views/procedures/triggers, ORM annotations, native SQL, reports/ETL, monitoring/metadata queries, and operational scripts.

### 24.5. Do Not Blindly Rename Using LOWER()

If two objects fold to the same lowercase string, a collision occurs. Resolve each mapping and dependent objects before executing `ALTER`/renames.

## 25. Keywords, Aliases, and Function Names Across Versions

Keyword lists evolve across DBMS versions. Identifiers such as `rank`, `json`, `window`, `user`, `system`, or `offset` might work in an older version and break in a newer release.

Strategy:
1. Choose names that are not common keywords.
2. Avoid naming columns `value`, `order`, `group`, `key`, `user`, `table`, or `index` when clearer business names exist.
3. If legacy names must stay, quote them per dialect.
4. Run parser and migration tests on both minimum and target DB versions.
5. When upgrading a DBMS, check release notes for newly reserved words.

### 25.1. Aliases Can Collide with Keywords

~~~sql
SELECT COUNT(*) AS count
FROM sales_order;
~~~

may work, while aliases like `order`, `group`, `rank`, or `key` easily cause issues depending on context. Prefer aliases like `order_count`, `group_name`, or `rank_score`.

## 26. Distinguishing Identifier Case From Data Case

These are two completely separate layers.

Identifier:

~~~sql
SELECT Customer_ID FROM customer;
~~~

Data:

~~~sql
SELECT *
FROM customer
WHERE display_name = 'Hoa';
~~~

The case sensitivity of `Customer_ID` is a column-naming rule. The case sensitivity of `'Hoa'` depends on collation, operators, data types, and the DBMS.

For example:
- A SQL Server `CI` collation treats `'Hoa'` and `'hoa'` as equal.
- PostgreSQL text comparison is normally case-sensitive by default; `ILIKE`, collations, or `citext` can be used as needed.
- MySQL comparison depends on the column's or expression's collation.
- Oracle depends on binary/linguistic collation, functions, and settings.
- SQLite depends on `BINARY`/`NOCASE`/`RTRIM` and collation rules; built-in `NOCASE` does not perform full Unicode case folding.

Never use identifier quoting to solve case-insensitive data searches.

## 27. Object Names and Collation in SQL Server / MySQL

### 27.1. SQL Server

Collation governs comparison and sorting rules and can affect object-name resolution in the database/catalog. For example:
- `CI_AS`: case-insensitive, accent-sensitive.
- `CS_AS`: case-sensitive, accent-sensitive.
- `CI_AI`: case-insensitive, accent-insensitive.

Choosing a database collation is an architectural decision; changing it later can be complex due to dependent indexes, constraints, and data.

### 27.2. MySQL

Column collation affects string data comparisons. Meanwhile, case sensitivity of database and table names depends on `lower_case_table_names` and the filesystem/platform. Never conflate the two layers.

### 27.3. PostgreSQL

Identifier folding is independent of data collation. Text data uses collations for sorting and comparison, while unquoted identifiers still fold to lowercase.

### 27.4. Oracle

Identifier case and data collation are likewise separate concerns. Quoted identifiers preserve case; text comparisons depend on collation/linguistic settings and expressions.

### 27.5. SQLite

Identifier lookup and text collation are separate. `NOCASE` has limited Unicode behavior (primarily ASCII); use ICU/extensions or application logic when full Unicode case folding is required.

## 28. Temporary Objects, Synonyms, and Search Paths

An unqualified name can resolve to different objects depending on the environment:
- PostgreSQL `search_path` can resolve a temp table before a permanent table in certain cases.
- SQL Server has local temp tables in `tempdb` with distinct resolution rules.
- Oracle synonyms can redirect short names to other objects.
- MySQL current database governs unqualified names.
- SQLite `temp`/`main`/attached DBs each have separate namespaces.

Therefore, in application code:
- Do not create temp tables with the same name as important permanent tables and assume resolution order.
- Do not rely on synonyms if portability is a goal.
- Schema/database-qualify names when needed.
- Use explicit transaction/lifecycle management for temporary objects.
- Test across multiple connections and connection pools.

## 29. Identifiers in Generated SQL, Migrations, and Scripts

A DDL migration may run inside a SQL client yet fail when sent by a driver as a single statement because of:
- `;` delimiters and batch separators.
- SQL Server `GO`, which is a client command, not a T-SQL statement sent over JDBC.
- Oracle `/`, which is a SQL*Plus/SQLcl delimiter, not a standard SQL statement.
- MySQL `DELIMITER`, which is a client command, not a SQL statement sent to the server.
- Quoted identifiers and embedded quotes.
- Case and keywords.
- Schema resolution.

Never send a raw SQL file containing `GO` or `DELIMITER` directly to `PreparedStatement` if the driver does not handle those batch delimiters. Migration tools must parse and execute scripts per dialect.

### 29.1. Delimiters Inside Names

If an identifier contains a delimiter character, it must be escaped:
- Standard SQL double quotes: an internal `"` is written `""`.
- MySQL backticks: an internal backtick is doubled.
- SQL Server brackets: `]` is written `]]`.

Names containing delimiters are usually legacy artifacts to preserve, not conventions to adopt for new schemas.

### 29.2. Schema Names in Configuration

If configuration contains:

~~~text
schema = sales
table = sales_order
~~~

store each identifier separately, validate it against policy, and compose SQL via a dialect helper. Never store a raw SQL fragment supplied by a user and execute it directly.

## 30. Example: Naming a Table Across Five DBMSs

Suppose the goal is a `sales_order` table with columns `order_id`, `customer_id`, `created_at`.

**PostgreSQL:**

~~~sql
CREATE TABLE sales_order (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL
);
~~~

**MySQL:**

~~~sql
CREATE TABLE sales_order (
    order_id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    created_at TIMESTAMP NOT NULL
);
~~~

**SQL Server:**

~~~sql
CREATE TABLE dbo.sales_order (
    order_id BIGINT IDENTITY(1,1) NOT NULL PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    created_at DATETIME2 NOT NULL
);
~~~

**Oracle:**

~~~sql
CREATE TABLE sales_order (
    order_id NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id NUMBER(19) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL
);
~~~

**SQLite:**

~~~sql
CREATE TABLE sales_order (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL,
    created_at TEXT NOT NULL
);
~~~

This example intentionally uses unquoted lowercase ASCII names. Key and timestamp types still require separate mapping; this lesson focuses on identifiers. SQLite `TEXT` timestamps require the application to define a strict format/UTC contract.

## 31. Checklist for Naming a New Schema

Before creating objects:

- [ ] Is this token an identifier or a value? If it is a value, bind it as a parameter.
- [ ] Is the name free of reserved keywords in all target DBMSs?
- [ ] Does it use lowercase ASCII and underscores?
- [ ] Is it free of spaces, Vietnamese diacritics, and special characters?
- [ ] Does it avoid relying on case alone to distinguish two objects?
- [ ] Does it fit within the length limit of the lowest-limit target DBMS/version?
- [ ] Are constraint and index names declared explicitly rather than relying on long auto-generated names?
- [ ] Are schema/database qualifiers clearly defined?
- [ ] Are `search_path`/default schema/current database settings clear?
- [ ] Does the ORM naming strategy match the migrations?
- [ ] Does dynamic SQL use an allowlist + dialect-appropriate quote helper?
- [ ] Have driver metadata and column-label casing been tested?
- [ ] Do migrations run on the exact OS, collation, SQL mode, and DB version used in production?

## 32. Identifier Migration Checklist

Before migrating a schema:

1. Export the full list of objects and their exact stored names.
2. Determine case-folding rules for both source and target.
3. Check SQL Server collation/name comparison or MySQL `lower_case_table_names`.
4. Identify name pairs differing only by case.
5. Identify names colliding with keywords on the target DBMS.
6. Identify identifiers exceeding target byte/character limits.
7. Identify special Unicode characters or normalization discrepancies.
8. Build a canonical source → target mapping.
9. Check dependent foreign keys, views, routines, triggers, synonyms, indexes, and ORM mappings.
10. Generate DDL in the right dialect, quoting intentionally.
11. Test migrations on a clone matching production configuration.
12. Compare metadata after migration.
13. Run query integration tests through the application's actual driver.
14. Verify operational, backup, restore, and ETL scripts.
15. Prepare rollback/rename procedures in case of collisions.

## 33. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Assuming SQL is always case-insensitive | Wrong object resolved or not found | Understand each DB's folding and collation |
| Creating `"Customer"` in PostgreSQL then querying `customer` | Object not found | Keep exact quoted case or rename |
| Creating mixed-case `"OrderItem"` in Oracle | Every query must quote exact case | Use unquoted uppercase-compatible names |
| Using backticks on PostgreSQL | Syntax error | Use double quotes if quoting is truly needed |
| Using `[]` on PostgreSQL/MySQL | Syntax error | Use dialect-specific delimiters |
| Using `"name"` in default MySQL | May be treated as string literal | Use backticks or deliberate `ANSI_QUOTES` |
| Using `'table'` as an identifier | String literal / unexpected behavior | Use unquoted or valid identifier quotes |
| Enabling `ANSI_QUOTES` inconsistently | Legacy SQL changes meaning | Manage `sql_mode` carefully |
| Quoting identifiers inconsistently | ORM/migration mismatch | Enforce one naming/quoting policy |
| Using a keyword as a table name | Parser error | Rename to a clear business term |
| Relying on MySQL Windows case behavior | Breaks when deployed on Linux | Use lowercase and test on target OS |
| Changing `lower_case_table_names` arbitrarily | Metadata/filesystem mismatch | Decide at server initialization |
| Thinking `[]` makes SQL Server case-sensitive | Incorrect | Collation governs case sensitivity |
| Creating two tables differing only by case | Collision when migrating engines | Inventory and build rename mappings |
| Overly long names | Truncation/collision/DDL failure | Stay under conservative limits |
| Counting characters instead of bytes | Exceeds byte limits with Unicode | Measure per DBMS rules |
| Using Vietnamese diacritics in identifiers | Tooling/normalization errors | Use ASCII identifiers |
| Concatenating user input as a table name | SQL injection | Allowlist + quote |
| Binding `?` for a column name | Parser rejects or treats as value | Compose validated identifiers safely |
| Using string-quoting functions for identifiers | Incorrect escaping | Quote per dialect rules |
| Omitting schema qualification | Resolves wrong same-named table | Use `schema.table` |
| Uncontrolled `search_path` | Object shadowing / security risk | Qualify names and lock down `CREATE` privileges |
| Mixed-case aliases read with different casing | JDBC mapping failures | Use stable lowercase aliases |
| Using aliases in `WHERE` | Non-portable | Use a subquery/CTE or repeat the expression |
| Testing only on H2 | Differs from production behavior | Run integration tests on real DBMSs |
| Metadata patterns with `_`/`%` | Matches unintended objects | Escape via metadata API |
| Sending `GO` over JDBC | Driver syntax error | Let migration tools handle batching |
| Sending `DELIMITER` to the server | Syntax error | Use clients/tools supporting delimiters |
| Long auto-generated names | Collisions after truncation | Name constraints/indexes concisely |
| Renaming tables while forgetting FKs/views | Migration fails | Inventory all dependencies |
| Untested case-only renames | Fails on another OS/DB | Test in the exact target environment |

## 34. Practice Exercises with Answers

These exercises use examples from the lesson. Each question checks an identifier rule and does not require running against production.

### Exercise 1 — Identifier or Literal?

In `SELECT ten_khach_hang FROM khach_hang WHERE id = 10`, which elements are identifiers?

<details>
<summary>Answer</summary>

`ten_khach_hang`, `khach_hang`, and `id` are identifiers. `10` is a numeric literal.

</details>

### Exercise 2 — Value or Column Name?

In a `PreparedStatement` with `WHERE email = ?`, can you bind a column name to the question mark?

<details>
<summary>Answer</summary>

No. `?` binds permitted values/expressions, not identifier tokens.

</details>

### Exercise 3 — Regular Identifiers

What are the advantages of an unquoted name like `don_hang`?

<details>
<summary>Answer</summary>

Easy to write, minimal delimiter dependency, avoids spaces/special characters, and generally more portable.

</details>

### Exercise 4 — Standard Quote Character

What is the SQL Standard delimiter for identifiers?

<details>
<summary>Answer</summary>

Double quotes, e.g., `"don_hang"`. Note that SQL Server and MySQL have mode conditions, while backticks and brackets are dialect-specific.

</details>

### Exercise 5 — Single Quotes

Is `'order'` a standard identifier?

<details>
<summary>Answer</summary>

No. It is a string literal. Never use single quotes to delimit table or column names.

</details>

### Exercise 6 — PostgreSQL Folding

In PostgreSQL, what name does an unquoted `CREATE TABLE Customer (...)` create?

<details>
<summary>Answer</summary>

The name folds to lowercase: `customer`.

</details>

### Exercise 7 — PostgreSQL Quoted Names

Can `CREATE TABLE "Customer" (...)` be referenced using `FROM customer`?

<details>
<summary>Answer</summary>

No. `FROM customer` looks for lowercase `customer`; the quoted table is `"Customer"` with exact casing.

</details>

### Exercise 8 — Oracle Folding

In Oracle, how is an unquoted `CREATE TABLE customer (...)` stored?

<details>
<summary>Answer</summary>

The identifier folds to uppercase `CUSTOMER`.

</details>

### Exercise 9 — Oracle Mixed Case

Why is `"OrderItem"` hard to maintain?

<details>
<summary>Answer</summary>

Because quoted names preserve case and every query must quote the exact spelling; ORMs, migrations, and tools easily emit mismatched SQL.

</details>

### Exercise 10 — MySQL Delimiter

What does MySQL use by default to quote identifiers?

<details>
<summary>Answer</summary>

Backticks, e.g., the identifier `Order` enclosed in backticks.

</details>

### Exercise 11 — MySQL Double Quotes

In default MySQL, is `"order"` guaranteed to be an identifier?

<details>
<summary>Answer</summary>

No. It is normally a string literal; when `ANSI_QUOTES` is enabled, double quotes are used for identifiers.

</details>

### Exercise 12 — lower_case_table_names

What factors govern MySQL table-name case behavior?

<details>
<summary>Answer</summary>

The `lower_case_table_names` variable, the operating system/filesystem, and how the server was initialized.

</details>

### Exercise 13 — SQL Server Brackets

Write an identifier named `Order` in SQL Server.

<details>
<summary>Answer</summary>

~~~sql
SELECT * FROM [Order];
~~~

</details>

### Exercise 14 — SQL Server Double Quotes

What setting is normally required for `"Order"` to be treated as an identifier in SQL Server?

<details>
<summary>Answer</summary>

`QUOTED_IDENTIFIER ON`.

</details>

### Exercise 15 — SQL Server Case Sensitivity

Do square brackets automatically change a `CI` collation to `CS`?

<details>
<summary>Answer</summary>

No. Delimiters do not change collation; collation/catalog rules govern case comparison.

</details>

### Exercise 16 — SQLite Case Sensitivity

Does standard SQLite distinguish `TableA` from `tablea` during identifier resolution?

<details>
<summary>Answer</summary>

No, standard SQLite identifier lookup is ASCII case-insensitive.

</details>

### Exercise 17 — Reserved Keywords

What risk comes with naming a table `order`?

<details>
<summary>Answer</summary>

`ORDER` is a keyword in many engines/contexts; DDL and queries may fail or require quoting. Prefer `sales_order`.

</details>

### Exercise 18 — PostgreSQL Length

How is PostgreSQL's default identifier length limit measured?

<details>
<summary>Answer</summary>

63 bytes by default, not necessarily 63 Unicode characters.

</details>

### Exercise 19 — Oracle Length

What is the common byte limit for most identifiers in modern Oracle versions?

<details>
<summary>Answer</summary>

128 bytes in appropriately modern versions; older versions or low `COMPATIBLE` settings often retain a 30-byte limit.

</details>

### Exercise 20 — SQL Server Length

What is SQL Server's standard identifier length limit?

<details>
<summary>Answer</summary>

128 characters; local temporary tables have a lower effective limit.

</details>

### Exercise 21 — Unicode Length

Why can 40 Vietnamese characters consume more bytes than 40 ASCII characters?

<details>
<summary>Answer</summary>

UTF-8 uses variable byte counts per code point; accented characters typically take more than one byte.

</details>

### Exercise 22 — Unicode Normalization

Do two identifiers that look identical necessarily have the same sequence of Unicode code points?

<details>
<summary>Answer</summary>

No. A character can be represented as a precomposed code point or as a base letter plus a combining mark.

</details>

### Exercise 23 — Naming Convention

Propose a portable name for an "Order Details" table.

<details>
<summary>Answer</summary>

`chi_tiet_don_hang` or `order_item`, using lowercase ASCII and underscores.

</details>

### Exercise 24 — Schema Qualifier

In PostgreSQL, what are the parts of `sales.customer`?

<details>
<summary>Answer</summary>

Schema `sales` and table `customer` in the connected database.

</details>

### Exercise 25 — MySQL Qualifier

In MySQL, what does `sales_db.customer` usually mean?

<details>
<summary>Answer</summary>

Table `customer` in database `sales_db`. Database and schema are synonymous in MySQL.

</details>

### Exercise 26 — SQL Server Qualifier

What are the parts of `[dbo].[sales_order]`?

<details>
<summary>Answer</summary>

Schema `dbo` and object `sales_order` in the current database.

</details>

### Exercise 27 — Oracle Qualifier

What does `SALES.CUSTOMER` usually mean?

<details>
<summary>Answer</summary>

Object `CUSTOMER` in schema/owner `SALES`.

</details>

### Exercise 28 — SQLite Qualifier

What does `main.customer` mean?

<details>
<summary>Answer</summary>

Table `customer` in the SQLite connection's `main` database.

</details>

### Exercise 29 — Search Path

Two schemas contain a table named `customer`. Why might `SELECT * FROM customer` read the wrong table?

<details>
<summary>Answer</summary>

The DBMS resolves unqualified names using `search_path`/default schema/current database/synonyms. Qualify the schema when clarity is needed.

</details>

### Exercise 30 — Identifier Injection

Why must you never concatenate `request.sortBy` directly into `ORDER BY`?

<details>
<summary>Answer</summary>

The input may contain malicious SQL syntax or select unauthorized columns. Use an identifier allowlist, dialect-appropriate quoting, and bound values.

</details>

### Exercise 31 — Binding Identifiers

Does `SELECT * FROM ?` use the parameter to substitute a table name?

<details>
<summary>Answer</summary>

No. Parameter markers cannot replace structural SQL tokens.

</details>

### Exercise 32 — Quoting Identifiers

How do PostgreSQL and Oracle escape a double quote inside a quoted identifier?

<details>
<summary>Answer</summary>

By doubling the double quote inside the identifier, e.g., `"a""b"`.

</details>

### Exercise 33 — SQL Server QUOTENAME

Which function is used to quote identifiers in SQL Server?

<details>
<summary>Answer</summary>

`QUOTENAME()`.

</details>

### Exercise 34 — PostgreSQL format

In PL/pgSQL `format()`, which placeholder quotes an identifier?

<details>
<summary>Answer</summary>

`%I`. Use `USING` or appropriate parameter binding for values.

</details>

### Exercise 35 — Metadata Wildcards

`getTables`/`getColumns` receive a name containing an underscore. Why should you be careful?

<details>
<summary>Answer</summary>

In metadata patterns, an underscore can act as a single-character wildcard. Use `DatabaseMetaData.getSearchStringEscape()` when matching exact names.

</details>

### Exercise 36 — Aliases

What portability drawback does `SELECT total_amount AS "Total Amount"` have?

<details>
<summary>Answer</summary>

The output label contains a space and is quoted; clients/ORMs must match the exact label and case. Simple lowercase aliases are usually more portable.

</details>

### Exercise 37 — Aliases in WHERE

Can a select-list alias always be used in `WHERE`?

<details>
<summary>Answer</summary>

No. Use a subquery/CTE or repeat the expression for portability.

</details>

### Exercise 38 — Temporary Tables

Can SQL Server's `#temp` syntax be copied verbatim to PostgreSQL?

<details>
<summary>Answer</summary>

No. PostgreSQL uses `CREATE TEMP TABLE`; lifetimes and namespaces differ.

</details>

### Exercise 39 — GO

Is `GO` a T-SQL server statement understood over JDBC?

<details>
<summary>Answer</summary>

No. `GO` is a batch separator used by certain clients/tools, not a normal T-SQL statement sent to the server.

</details>

### Exercise 40 — MySQL DELIMITER

Is `DELIMITER` a SQL statement executed on the server via `PreparedStatement`?

<details>
<summary>Answer</summary>

No. It is a client command used to change the delimiter when entering routine bodies.

</details>

### Exercise 41 — Case Collisions

A source has `customer` and `"Customer"`; the target is SQL Server with a `CI` collation. What is the risk?

<details>
<summary>Answer</summary>

The two objects can collide because the target is case-insensitive. Build an inventory and rename mapping prior to migration.

</details>

### Exercise 42 — Naming Policy

What convention should a multi-DBMS schema adopt?

<details>
<summary>Answer</summary>

Lowercase ASCII `snake_case`, non-keyword names, no spaces or special characters, conservative lengths, explicit schema qualifiers, and a unified quoting policy.

</details>

### Exercise 43 — Identifier vs. Data Collation

Does using `"Customer"` make `WHERE name='Hoa'` case-sensitive?

<details>
<summary>Answer</summary>

No. Quoting identifiers affects object names; data comparisons depend on the expression's collation and operators.

</details>

### Exercise 44 — SQL Server CI

What does the collation suffix `CI_AS` mean?

<details>
<summary>Answer</summary>

Case-insensitive, accent-sensitive: ignores uppercase/lowercase differences while distinguishing accents per the collation.

</details>

### Exercise 45 — SQLite NOCASE

Does SQLite `NOCASE` perform full Unicode case folding?

<details>
<summary>Answer</summary>

No. Built-in `NOCASE` is limited, primarily covering ASCII; use ICU/extensions or application-level handling if full Unicode case folding is needed.

</details>

### Exercise 46 — Case-Only Renames

Should you simply run `LOWER()` on all object names when migrating?

<details>
<summary>Answer</summary>

No. That can introduce collisions; build an inventory, calculate target DBMS folding, and map each object explicitly.

</details>

### Exercise 47 — Dynamic Values

When dynamic SQL selects a table from configuration, should filter values be concatenated alongside the identifier?

<details>
<summary>Answer</summary>

No. Identifiers are allowlisted and quoted; values always use bind parameters.

</details>

### Exercise 48 — Synthesis

A system runs on both PostgreSQL and SQL Server. Propose a naming and quoting policy for a new schema.

<details>
<summary>Answer</summary>

Use lowercase ASCII `snake_case`, avoid keywords, omit spaces and Vietnamese diacritics, keep names short (respecting both PostgreSQL's 63-byte limit and SQL Server's 128-character limit), and never create names differing only by case. Avoid quoting in standard DDL/DML. Schema-qualify critical objects. For dynamic identifiers, allowlist and quote using a dialect helper; always bind values. Test against both real DBMSs, not just H2.

</details>

## 35. Standard Workflow for Designing and Migrating Identifiers

**Step 1 — Classify tokens.** Identify which parts are identifiers, which are literals/values, and which are keywords/operators.

**Step 2 — Choose a convention.** Use lowercase ASCII, underscores, short names, and avoid reserved words.

**Step 3 — Check folding.** PostgreSQL folds lowercase, Oracle folds uppercase, SQL Server follows collation, MySQL follows `lower_case_table_names` for databases/tables, and SQLite is ASCII case-insensitive.

**Step 4 — Decide on quoting.** Do not quote unless required. If quoting is necessary, use the dialect-correct delimiter and escaping.

**Step 5 — Qualify namespaces.** Use explicit schema/database names and verify `search_path`, default schema, or current database.

**Step 6 — Check limits.** Measure bytes/characters per DBMS and check for truncation or collisions.

**Step 7 — Check keywords and versions.** Do not rely on outdated keyword lists.

**Step 8 — Protect dynamic SQL.** Allowlist identifiers, quote properly, and bind values.

**Step 9 — Align ORM and migrations.** Enforce one naming strategy, one quoting policy, and one schema source of truth.

**Step 10 — Test in a real environment.** Match the production OS, filesystem, collation, SQL mode, DB version, and JDBC driver.

## 36. Key Takeaways

1. **Identifiers are object names; literals are data.** `PreparedStatement` binds values, never table or column names.
2. Regular identifiers are generally much easier to port than delimited identifiers.
3. Double quotes are the SQL Standard delimiter; backticks are MySQL-style; square brackets are SQL Server-style. SQL modes and settings can alter how they are interpreted.
4. PostgreSQL folds unquoted identifiers to **lowercase**; Oracle folds them to **uppercase**.
5. SQL Server depends on **collation** when resolving identifiers; quoting does not alter collation.
6. MySQL database/table casing depends on **lower_case_table_names**, OS, and filesystem; never rely on a development machine's case behavior.
7. SQLite normally resolves identifiers ASCII case-insensitively; quoting cannot create two objects differing only by case.
8. Quoted mixed-case names can force every query to quote with exact spelling; avoid them in new schemas.
9. Reserved keywords change across versions; pick clear business names instead of quoting keywords.
10. Identifier limits differ and may be measured in bytes or characters: PostgreSQL defaults to 63 bytes, older Oracle uses 30 bytes while modern Oracle commonly allows 128 bytes, SQL Server typically allows 128 characters, and MySQL typically allows 64 characters for many objects.
11. Unicode identifiers carry normalization, case-folding, and tooling risks; lowercase ASCII is the portable convention.
12. Schema qualification differs: PostgreSQL `schema.table`, MySQL `database.table`, SQL Server `database.schema.object`, Oracle `schema.object`, SQLite `alias.table`.
13. Name resolution depends on `search_path`, default schema, current database, and synonyms; unqualified names can resolve to the wrong object.
14. Identifier quoting is not a mechanism for handling **data** case sensitivity; data collation is a separate concern.
15. Dynamic SQL must use **allowlisting + dialect-appropriate identifier quoting + parameter binding for values**.
16. JDBC metadata patterns treat `_` and `%` as wildcards; use `getSearchStringEscape` when matching exact names.
17. ORM naming strategies and DDL migrations must agree on casing and quoting.
18. Migrations must detect case collisions, keyword collisions, length truncation, Unicode issues, and dependencies before renaming.
19. `GO` and `DELIMITER` are batch/client commands in their respective tools, not universal SQL statements.
20. Always ask: **"In what form does the DBMS store this name, by what rules does it look it up, and do the SQL queries and driver use the exact right spelling and namespace?"**

### Official Documentation to Consult

When implementing, consult the exact documentation for your DBMS and version:

- **PostgreSQL Documentation:** Lexical Structure; Identifiers and Key Words; Schemas; `search_path`; `format()` and Dynamic SQL.
- **MySQL Reference Manual:** Schema Object Names; Identifier Case Sensitivity; `lower_case_table_names`; `ANSI_QUOTES`; SQL Modes; Prepared Statements.
- **Microsoft Learn — SQL Server:** Database Identifiers; `QUOTED_IDENTIFIER`; Collations; `QUOTENAME`; multipart names; `sp_executesql`.
- **Oracle Database SQL Language Reference:** Database Object Names and Qualifiers; Naming Rules; Schema Objects; Quoted Identifiers; `DBMS_ASSERT`.
- **SQLite Documentation:** Keywords; SQLite SQL Language Expressions; Object Names; `ATTACH DATABASE`; Application-Defined SQL Functions.
- **JDBC Documentation:** `DatabaseMetaData`; `getIdentifierQuoteString`; `getSearchStringEscape`; `ResultSetMetaData`; `PreparedStatement`.
- **Hibernate/JPA Documentation:** `PhysicalNamingStrategy`; `ImplicitNamingStrategy`; globally quoted identifiers; schema validation.

**Final takeaway:** For stable cross-database SQL, keep object names simple and consistent, understand how each DBMS folds and compares identifiers, qualify namespaces when needed, and quote per dialect only when genuinely required. In dynamic SQL, identifiers must be allowlisted and safely quoted while all data values remain bound as parameters. This prevents "table not found" errors, migration collisions, and identifier-based SQL injection.
