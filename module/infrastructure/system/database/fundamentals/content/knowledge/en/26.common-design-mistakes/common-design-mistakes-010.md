# Assuming All DBMSs Share Identical Behavior, Syntax, and Naming

A course management application running smoothly on PostgreSQL may fail when ported to MySQL, SQL Server, or Oracle Database. Some SQL statements still run yet return different results; others fail due to differing syntax; table names change casing; date/time columns are interpreted under different time zones; and migrations assumed to roll back may actually auto-commit.

**SQL has a shared standard, yet each database management system (DBMS) has its own dialect, data types, naming rules, and operational behavior.** Portability is not just fixing syntax errors. Applications must also preserve semantics, data integrity, transactions, security, and performance.

This lesson belongs to the **Common Design Mistakes** chapter of the **DATABASE_FUNDAMENTALS** module. It compares PostgreSQL, MySQL, SQL Server, Oracle Database, and SQLite. Examples focus on common differences encountered when developing, integrating, and migrating DBMSs; exact details still depend on version, edition, storage engine, collation, and configuration.

After this lesson, you can:

- Explain why standard SQL does not guarantee identical execution across DBMSs.
- Distinguish SQL syntax, dialect, driver, and runtime behavior.
- Avoid bugs caused by casing, quoted identifiers, reserved keywords, and schema names.
- Choose portable data types and understand vendor-specific types.
- Handle `NULL`, booleans, dates/times, time zones, collations, and strings properly.
- Compare identity, auto-increment, sequences, and ways to retrieve generated keys.
- Recognize differences in upserts, pagination, functions, and parameter markers.
- Understand differences in DDL transactions, isolation levels, locking, and indexing.
- Design migrations and data access layers with explicit dialect isolation.
- Test on target DBMSs and versions rather than relying solely on SQLite or a single dev environment.

## 1. Standard SQL vs. SQL Dialects

SQL is standardized by ISO/IEC, yet DBMSs implement the standard to varying scopes and schedules. Furthermore, each vendor extends the language with proprietary features.

For example, basic statements like these are widely portable:

```sql
SELECT student_id, full_name
FROM students
WHERE student_id = 1001;

INSERT INTO students (student_id, full_name)
VALUES (1001, 'Nguyen An');

UPDATE students
SET full_name = 'An Nguyen'
WHERE student_id = 1001;
```

However, when auto-generating keys, upserting, paginating, returning newly inserted data, building indexes concurrently, using JSON types, or altering schemas inside transactions, syntax and behavior diverge substantially.

A **SQL dialect** is the set of syntax, functions, data types, and extensions supported by a DBMS. PostgreSQL has the PostgreSQL SQL dialect; MySQL has its own syntax and functions; SQL Server uses Transact-SQL (T-SQL); Oracle uses SQL with PL/SQL; SQLite has its own SQL subset and flexible typing.

### Standardization Does Not Guarantee Semantic Equivalence

Two DBMSs can accept the exact same SQL statement yet differ in:

- Default transaction behavior.
- String comparison rules.
- `NULL` sort ordering.
- Isolation levels and locking.
- Underlying data types.
- DDL handling.
- Implicit type conversions.
- Constraint violation behavior.

Therefore, when switching DBMSs, inspect **statements**, **results**, and **operational impact**.

## 2. Distinguishing Four Compatibility Layers

An application may be compatible at one layer yet incompatible at another.

| Layer | Question | Example Failure |
| --- | --- | --- |
| Syntax | Does the DBMS parse the SQL statement? | Using `LIMIT` in SQL Server without adapting syntax. |
| Semantics | Does the statement mean the same thing? | Using `TIMESTAMP` expecting identical time zone rules. |
| Runtime / driver | Do driver and DBMS exchange types, parameters, and errors properly? | Incompatible placeholders or UUID types. |
| Operations | Do transactions, locks, backups, and migrations behave as intended? | Assuming DDL rolls back across all DBMSs. |

An ORM can generate dialect-specific SQL, yet cannot automatically eliminate differences in time zones, isolation, collations, constraints, or performance.

## 3. Naming Rules and Case Sensitivity

A frequent bug source is table or column names created with varying letter casing across environments.

### PostgreSQL

Unquoted identifiers are folded to lowercase:

```sql
CREATE TABLE StudentProfile (
    StudentID BIGINT PRIMARY KEY
);
```

The actual stored and referenced names become `studentprofile` and `studentid`. Quoted identifiers preserve exact casing:

```sql
CREATE TABLE "StudentProfile" (
    "StudentID" BIGINT PRIMARY KEY
);
```

Once created with quotes like this, queries must match that exact casing:

```sql
SELECT "StudentID"
FROM "StudentProfile";
```

### Oracle Database

Unquoted identifiers are normalized to uppercase. Quoted identifiers preserve exact casing and become case-sensitive when referenced.

### MySQL

Database and table names can be case-sensitive depending on operating system, filesystem, and `lower_case_table_names` configuration. Column names generally follow different rules than database/table names. Never assume Windows and Linux environments treat table names identically.

### SQL Server

Identifier case sensitivity depends on database or server collation. A system with a case-insensitive collation treats `Student` and `student` as identical; a case-sensitive system may not.

### SQLite

Identifiers are generally case-insensitive in references, yet sticking to a uniform naming convention avoids relying on engine-specific quirks.

### Safe Naming Conventions

- Use lowercase, `snake_case`, or a consistent convention.
- Avoid distinguishing two tables solely by case.
- Avoid names matching SQL keywords.
- Do not quote identifiers inconsistently in some queries while leaving them unquoted in others.
- If quoting is necessary, follow dialect rules precisely.
- Avoid spaces or special characters in names unless strictly required.

A portable convention uses names like `students`, `student_profiles`, `course_id`, and `created_at`.

## 4. Identifier Quoting and Reserved Keywords

Standard SQL generally uses double quotes for identifiers:

```sql
SELECT "order", "group"
FROM "sales_records";
```

Yet DBMSs add their own conventions:

| DBMS | Common Identifier Quoting |
| --- | --- |
| PostgreSQL | Double quotes. |
| Oracle | Double quotes. |
| MySQL | Backticks; double quotes may depend on SQL mode. |
| SQL Server | Square brackets; double quotes when `QUOTED_IDENTIFIER` is enabled. |
| SQLite | Double quotes are standard; also accepts several other quote forms for compatibility. |

Names such as `user`, `order`, `group`, `rank`, or `key` may be reserved keywords in a given dialect or version. A valid name in PostgreSQL may be invalid in SQL Server or Oracle.

**The best practice is to avoid keywords and ambiguous names altogether**, rather than relying on quoting to force names to work.

## 5. Differences in Database, Schema, and Namespace

Not every DBMS uses the terms "database" and "schema" the same way.

| DBMS | High-Level Namespace Model |
| --- | --- |
| PostgreSQL | One server/cluster holds multiple databases; each database holds schemas. |
| MySQL | Database and schema are generally used synonymously. |
| SQL Server | One database can contain multiple schemas, each holding objects. |
| Oracle Database | Schemas tie to users; schema name is typically the object namespace. |
| SQLite | One main database file; additional files can be `ATTACH`ed under schema names. |

PostgreSQL example:

```sql
SELECT *
FROM app.students;
```

SQL Server example:

```sql
SELECT *
FROM app.students;
```

Identical two-part syntax appears in both, yet the meaning of `app` and database management differ. In MySQL, `app.students` normally means database `app` and table `students`; in PostgreSQL or SQL Server, `app` is typically a schema inside the connected database.

When designing connection strings, migrations, or multi-schema SQL, clarify whether each component is a database, schema, catalog, or owner in the target DBMS.

## 6. Numeric Types and Precision

`INTEGER`, `BIGINT`, and `DECIMAL`/`NUMERIC` exist across many DBMSs, yet ranges, conversions, and overflow rules can vary.

### Integers

- PostgreSQL offers `SMALLINT`, `INTEGER`, `BIGINT` and has no built-in unsigned integer types equivalent to MySQL.
- MySQL supports the `UNSIGNED` attribute on several numeric types.
- SQL Server offers `TINYINT`, `SMALLINT`, `INT`, `BIGINT`; `TINYINT` is unsigned `0–255`.
- Oracle commonly uses `NUMBER` with precision/scale instead of an `INT` family with PostgreSQL semantics.
- SQLite uses the `INTEGER` storage class under dynamic typing, storing signed 64-bit integers.

If an application needs values from `0` to `4 billion`, do not assume `INT` shares the exact same range across every DBMS.

### Decimals

For currency or data requiring exactness, prefer `DECIMAL(p,s)` or `NUMERIC(p,s)` when supported by the DBMS as needed.

```sql
CREATE TABLE invoices (
    invoice_id BIGINT PRIMARY KEY,
    total_amount DECIMAL(18, 2) NOT NULL
);
```

Never use `FLOAT`/`REAL` for monetary calculations needing decimal precision, as they are binary floating-point types.

Check maximum precision, maximum scale, rounding rules, overflow during addition or multiplication, numeric conversion rules, and support for negative/unsigned values.

### SQLite Dynamic Typing Requires Care

SQLite uses type affinity and storage classes. Declaring `DECIMAL(18,2)` does not guarantee fixed-decimal behavior and precision enforcement like a static-decimal DBMS. If strict validation is required, design explicit checks and tests.

## 7. `BOOLEAN` Differs Across DBMSs

Example storing active status:

| DBMS | Common Type |
| --- | --- |
| PostgreSQL | `BOOLEAN`. |
| MySQL | `BOOLEAN`/`BOOL` is an alias for `TINYINT(1)`. |
| SQL Server | `BIT`. |
| Oracle | SQL `BOOLEAN` exists in newer versions; older systems commonly use `NUMBER(1)` with `CHECK`. |
| SQLite | Commonly uses `INTEGER` with `0`/`1` convention. |

Do not assume every DBMS shares identical `TRUE`/`FALSE` literals, return types, and driver mappings.

In MySQL, `BOOL` is a numeric alias; values outside `0` and `1` can exist without an appropriate constraint. You can enforce:

```sql
CHECK (is_active IN (0, 1))
```

Check your MySQL version, though, as older versions prior to `CHECK` enforcement handle constraints differently.

In SQLite, use `CHECK` when restricting values:

```sql
CREATE TABLE feature_flags (
    flag_name TEXT PRIMARY KEY,
    is_enabled INTEGER NOT NULL CHECK (is_enabled IN (0, 1))
);
```

## 8. Character Strings and Length Limits

DBMSs support `VARCHAR`/`NVARCHAR` or equivalents, yet length may be measured in characters, bytes, or different code units depending on type and engine.

Distinguish between:

- User-perceived character length.
- Unicode code point count.
- Encoded byte length.
- Physical storage size.
- Collation and comparison rules.

For instance, a Vietnamese string with diacritics occupies more bytes in UTF-8 than visible characters. Avoid enforcing API limits by byte count if the database and driver measure length in characters, or vice versa.

### `VARCHAR` and `TEXT`

- PostgreSQL has `VARCHAR(n)`, `CHARACTER VARYING(n)`, and `TEXT`; `TEXT` carries no declared length cap like `VARCHAR(n)`.
- MySQL has `VARCHAR` with limits governed by row size, charset, and version; `TEXT` is a separate type family.
- SQL Server has `VARCHAR`, `NVARCHAR`, `VARCHAR(MAX)`, `NVARCHAR(MAX)`.
- Oracle has `VARCHAR2` and `CLOB`; limits depend on version and configuration.
- SQLite stores strings as `TEXT` and does not enforce `VARCHAR(n)` limits the way statically typed DBMSs do.

If a business limit is needed, e.g., display name at most 200 characters, verify both application validation and constraints in the target DBMS.

## 9. `UUID`, `JSON`, and Vendor-Specific Types

### `UUID`

| DBMS | Common Storage |
| --- | --- |
| PostgreSQL | Native `UUID` type. |
| SQL Server | `UNIQUEIDENTIFIER`. |
| MySQL | `BINARY(16)` or `CHAR(36)`, depending on implementation. |
| Oracle | `RAW(16)` or `CHAR`/`VARCHAR2` by convention. |
| SQLite | `TEXT` or `BLOB` by application convention. |

If using UUIDs across multiple DBMSs, standardize byte encoding, byte order, string formatting, and driver mapping. Never compare type names alone.

### `JSON`

- PostgreSQL offers `JSON` and `JSONB` with different storage/indexing characteristics.
- MySQL offers a native `JSON` type and JSON functions.
- SQL Server traditionally stores JSON in `NVARCHAR` using JSON functions; native `JSON` type support depends on recent versions.
- Oracle offers JSON capabilities depending on version and chosen column type.
- SQLite can use JSON functions/extensions; data is usually stored as `TEXT` or suitable storage class—do not assume a physical JSON type identical to PostgreSQL.

If JSON holds critical business data, verify validation, indexing, query operators, path semantics, and mappings across DBMSs.

### `ENUM` and User-Defined Types

PostgreSQL supports `ENUM` and rich user-defined types. MySQL has its own `ENUM`. SQL Server commonly uses `CHECK` or lookup tables. Oracle has different type mechanisms. SQLite usually uses `TEXT`/`INTEGER` with `CHECK`.

If migrating frequently across DBMSs, a status lookup table or `VARCHAR` with `CHECK` may port more cleanly than native enums, depending on needs.

## 10. Key Generation: `IDENTITY`, `AUTO_INCREMENT`, and `SEQUENCE`

There is no single syntax for auto-incrementing columns.

### PostgreSQL

```sql
CREATE TABLE students (
    student_id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    full_name VARCHAR(200) NOT NULL
);
```

PostgreSQL also offers standalone sequences and older `serial` syntax. For new schemas, identity columns express intent more clearly.

### MySQL

```sql
CREATE TABLE students (
    student_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    full_name VARCHAR(200) NOT NULL
);
```

### SQL Server

```sql
CREATE TABLE students (
    student_id BIGINT IDENTITY(1, 1) PRIMARY KEY,
    full_name NVARCHAR(200) NOT NULL
);
```

### Oracle Database

```sql
CREATE TABLE students (
    student_id NUMBER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    full_name VARCHAR2(200) NOT NULL
);
```

Identity columns exist from Oracle 12c onward; legacy systems often use sequences and triggers.

### SQLite

```sql
CREATE TABLE students (
    student_id INTEGER PRIMARY KEY,
    full_name TEXT NOT NULL
);
```

In SQLite, `INTEGER PRIMARY KEY` aliases `ROWID` in standard rowid tables. The `AUTOINCREMENT` keyword carries special semantics preventing reuse of deleted `ROWID`s and adds overhead; it is unnecessary merely to get auto-incrementing keys.

### Never Generate IDs Using `MAX(id) + 1`

This introduces a race condition when two concurrent transactions read the same `MAX` value and generate the same ID. Use DBMS key generation, UUIDs, or a concurrency-safe ID generator service.

## 11. Retrieving Generated Keys After `INSERT`

Ways to fetch generated keys differ:

| DBMS | Common Mechanism |
| --- | --- |
| PostgreSQL | `INSERT ... RETURNING`. |
| SQL Server | `OUTPUT INSERTED.column`. |
| Oracle | `RETURNING ... INTO` or sequence/identity via appropriate API. |
| MySQL | `LAST_INSERT_ID()` on the same connection or driver generated-keys API. |
| SQLite | `RETURNING` on supported versions; or `last_insert_rowid()` on the same connection. |

PostgreSQL:

```sql
INSERT INTO students (full_name)
VALUES ('Nguyen An')
RETURNING student_id;
```

SQL Server:

```sql
INSERT INTO students (full_name)
OUTPUT INSERTED.student_id
VALUES (N'Nguyen An');
```

Oracle:

```sql
INSERT INTO students (full_name)
VALUES ('Nguyen An')
RETURNING student_id INTO :new_student_id;
```

MySQL:

```sql
INSERT INTO students (full_name)
VALUES ('Nguyen An');

SELECT LAST_INSERT_ID();
```

`LAST_INSERT_ID()` is scoped per connection; never query it on a different connection from a pool. With JDBC or similar drivers, generated-keys APIs are generally safer and cleaner than chaining manual queries.

## 12. `NULL` and Three-Valued Logic

SQL uses three-valued logic: `TRUE`, `FALSE`, and `UNKNOWN`. Comparing against `NULL` normally yields `UNKNOWN`, not `TRUE` or `FALSE`.

Do not write:

```sql
SELECT *
FROM students
WHERE phone = NULL;
```

Use:

```sql
SELECT *
FROM students
WHERE phone IS NULL;
```

`IS NULL` is widely standardized across DBMSs, yet other `NULL`-related operations still vary across functions, sort order, and constraints.

### `COALESCE` and `NULL`-Substitution Functions

`COALESCE` is a standard expression supported by many DBMSs:

```sql
SELECT COALESCE(display_name, full_name, 'Unknown')
FROM students;
```

Common vendor-specific functions:

| DBMS | Common Functions |
| --- | --- |
| PostgreSQL | `COALESCE`, `NULLIF`. |
| MySQL | `COALESCE`, `IFNULL`. |
| SQL Server | `COALESCE`, `ISNULL`. |
| Oracle | `COALESCE`, `NVL`. |
| SQLite | `COALESCE`, `IFNULL`. |

`COALESCE` is usually the portable option. Note that SQL Server's `ISNULL` and Oracle's `NVL` apply specific return-type rules; mechanically swapping them can alter result types or lengths.

### `UNIQUE` and `NULL`

How many `NULL`s are permitted in a unique constraint/index differs by DBMS and syntax. If business rules demand at most one unassigned row, or allow multiple `NULL` rows, verify the target DBMS's semantics and design matching indexes/constraints.

## 13. Sorting `NULL` and Collations

When running `ORDER BY` on a nullable column, default `NULL` placement can vary.

PostgreSQL supports `NULLS FIRST` and `NULLS LAST`:

```sql
SELECT student_id, graduation_date
FROM students
ORDER BY graduation_date NULLS LAST;
```

Other DBMSs use different defaults and syntax support. For portability, sort using a `CASE` expression:

```sql
SELECT student_id, graduation_date
FROM students
ORDER BY
    CASE WHEN graduation_date IS NULL THEN 1 ELSE 0 END,
    graduation_date;
```

Collation governs string comparison and sorting, including:

- Case sensitivity.
- Accent sensitivity.
- Language-specific sorting rules.
- Unicode normalization handling.
- Whether comparisons depend on locale or collation version.

A name search in a case-insensitive environment may return different rows than in a case-sensitive one. Unique constraints on `email` or `username` can also behave differently if collations change.

Never assume `LOWER(column)` or default collations yield identical outcomes across DBMSs. Define explicit normalization and comparison rules for business data.

## 14. Dates, Times, and Time Zones

Date/time handling is a major source of bugs when migrating DBMSs.

### PostgreSQL

- `DATE` stores calendar dates.
- `TIMESTAMP WITHOUT TIME ZONE` stores date and time without time zone.
- `TIMESTAMP WITH TIME ZONE` (`timestamptz`) represents an instant; PostgreSQL normalizes internally and formats per session time zone. It does not retain the original input zone name.

### MySQL

- `DATETIME` stores date/time values without automatic session time zone conversion.
- `TIMESTAMP` converts between session time zone and UTC on write/read; valid ranges and behaviors depend on version.
- Configure server/session time zones and inspect existing data during migrations.

### SQL Server

- `DATETIME2` stores date/time with higher precision than legacy `DATETIME`, without an offset.
- `DATETIMEOFFSET` stores date/time alongside an offset.
- Regional zone names like `Asia/Ho_Chi_Minh` cannot be inferred automatically from a fixed offset.

### Oracle

- `DATE` stores date and time down to seconds.
- `TIMESTAMP` stores date/time with fractional seconds.
- Offers `TIMESTAMP WITH TIME ZONE` and `TIMESTAMP WITH LOCAL TIME ZONE` with distinct semantics.

### SQLite

SQLite has no native date/time storage types. Applications typically store times as ISO-8601 `TEXT`, Julian day `REAL`, or Unix time `INTEGER`. Standardize formats and time zones explicitly.

### Design Rules

- Use `DATE` for calendar dates like birth dates or start dates.
- Use clearly defined timestamps for event instants.
- Standardize storing instants in UTC where appropriate.
- Store regional time zone names separately when business logic needs local schedules.
- Do not treat offsets as time zone names.
- Test transitions across daylight saving time boundaries if users span multiple zones.
- Never depend on the default time zone of the app host or database server.

PostgreSQL example:

```sql
SELECT CURRENT_TIMESTAMP;
```

SQL Server example:

```sql
SELECT SYSDATETIMEOFFSET();
```

These functions return different types and semantics. Standardize into a consistent temporal model in the application layer.

## 15. Strings, Concatenation, and Built-in Functions

Function names and operators can differ:

| Need | PostgreSQL | MySQL | SQL Server | Oracle |
| --- | --- | --- | --- | --- |
| Concatenation | `\|\|` or `concat` | `CONCAT`; `\|\|` depends on SQL mode | `+` or `CONCAT` | `\|\|` or `CONCAT` |
| `NULL` fallback | `COALESCE` | `COALESCE`/`IFNULL` | `COALESCE`/`ISNULL` | `COALESCE`/`NVL` |
| Current date | `CURRENT_DATE` | `CURRENT_DATE` | `CAST(GETDATE() AS date)` | `TRUNC(SYSDATE)` or `CURRENT_DATE` |
| Substring | `SUBSTRING` | `SUBSTRING` | `SUBSTRING` | `SUBSTR` |
| String length | `LENGTH`/`CHAR_LENGTH` | `LENGTH`/`CHAR_LENGTH` | `LEN`/`DATALENGTH` | `LENGTH` |

Do not substitute functions by name alone. For instance, `LENGTH` may count bytes in one DBMS or data type while `CHAR_LENGTH` counts characters. SQL Server's `LEN` strips trailing spaces while `DATALENGTH` measures bytes. Oracle and PostgreSQL functions also differ semantically.

For portable logic, implement helpers in the application layer or use an SQL subset verified on each DBMS. Do not assume concatenation shares the same operator.

## 16. Upsert: `INSERT` If Absent, `UPDATE` If Present

Upsert is common, yet syntax varies widely.

### PostgreSQL

```sql
INSERT INTO course_settings (course_id, visibility)
VALUES (10, 'public')
ON CONFLICT (course_id)
DO UPDATE SET visibility = EXCLUDED.visibility;
```

### MySQL

```sql
INSERT INTO course_settings (course_id, visibility)
VALUES (10, 'public')
ON DUPLICATE KEY UPDATE
    visibility = VALUES(visibility);
```

MySQL's syntax for referencing new values has evolved across versions; certain uses of `VALUES(column)` are deprecated in newer versions. Follow the syntax recommended for your exact version.

### SQLite

SQLite supports `ON CONFLICT ... DO UPDATE` in versions with UPSERT support (3.24.0+):

```sql
INSERT INTO course_settings (course_id, visibility)
VALUES (10, 'public')
ON CONFLICT(course_id)
DO UPDATE SET visibility = excluded.visibility;
```

### SQL Server

You can run `UPDATE` then `INSERT` inside a transaction with appropriate locking and race handling; `MERGE` has its own syntax and requires careful evaluation of version-specific limits/bugs and edge cases. Do not treat `MERGE` as portable syntax.

### Oracle

Oracle supports `MERGE` with its own syntax.

### Considerations

- Identify which `UNIQUE` or `PRIMARY KEY` defines conflict.
- Ensure concurrent transactions cannot create duplicate rows.
- Check triggers, defaults, and side effects on `INSERT` vs. `UPDATE` branches.
- Verify affected row counts and ID retrieval.
- Define explicitly which columns update on conflict.

For high portability, place dialect-specific repository implementations behind an interface while keeping `UNIQUE` constraints in the database as the final guardrail.

## 17. Pagination and `LIMIT`/`OFFSET`

PostgreSQL, MySQL, and SQLite commonly support `LIMIT`/`OFFSET`:

```sql
SELECT student_id, full_name
FROM students
ORDER BY student_id
LIMIT 20 OFFSET 40;
```

SQL Server commonly uses `OFFSET`/`FETCH` with `ORDER BY`:

```sql
SELECT student_id, full_name
FROM students
ORDER BY student_id
OFFSET 40 ROWS FETCH NEXT 20 ROWS ONLY;
```

Modern Oracle Database supports `OFFSET`/`FETCH`; older versions often use `ROWNUM` or nested subqueries.

Never paginate without a deterministic `ORDER BY`. If multiple rows share the same sort key, pages can duplicate or skip rows.

On large datasets, large `OFFSET` values become costly as the DBMS walks past many rows before returning the requested page. Keyset pagination can be much more efficient:

```sql
SELECT student_id, full_name
FROM students
WHERE student_id > 1000
ORDER BY student_id
FETCH FIRST 20 ROWS ONLY;
```

`FETCH FIRST` is not available uniformly across every DBMS/version; the keyset concept relies on using a stable sort key as a cursor, while row-limiting syntax is adapted per dialect.

## 18. `INSERT`/`UPDATE`/`DELETE` and Returning Modified Data

PostgreSQL has `RETURNING`:

```sql
UPDATE enrollments
SET status = 'completed'
WHERE enrollment_id = 501
RETURNING enrollment_id, status;
```

SQL Server has `OUTPUT`:

```sql
UPDATE enrollments
SET status = 'completed'
OUTPUT INSERTED.enrollment_id, INSERTED.status
WHERE enrollment_id = 501;
```

Oracle has `RETURNING ... INTO` for certain DML forms; retrieving values through drivers differs from ordinary result sets. MySQL typically uses generated-keys APIs for new IDs and a follow-up query when other columns are needed; do not assume PostgreSQL-style `RETURNING`. SQLite supports `RETURNING` starting in version 3.35.0.

When building repository layers, define business-oriented methods such as `updateEnrollmentStatusAndReturn` and implement them per DBMS capability. Avoid coupling application logic directly to one engine's `RETURNING` syntax if multiple engines must be supported.

## 19. Parameter Markers and Prepared Statements

Drivers do not share the same placeholder syntax.

| API / Driver | Common Placeholder |
| --- | --- |
| JDBC | `?` |
| ODBC | `?` |
| PostgreSQL `libpq` protocol | `$1`, `$2`, ... at protocol level; client libraries may expose other forms. |
| `psycopg` | `%s` or `%(name)s` depending on API. |
| MySQL Connector/Python | `%s` in common cursor API. |
| SQL Server `SqlClient` | `@parameterName`. |
| Oracle driver | `:parameterName`. |
| SQLite API | `?`, `?1`, `:name`, or forms supported by the API. |

JDBC example:

```java
PreparedStatement ps = connection.prepareStatement(
    "SELECT student_id FROM students WHERE email = ?"
);
ps.setString(1, email);
```

SQL Server example:

```sql
SELECT student_id
FROM students
WHERE email = @email;
```

Never concatenate user input into SQL strings. Parameter binding prevents SQL injection and lets drivers transmit strongly typed values.

Placeholders are only for values. Table names, column names, or keywords cannot be bound as standard parameters. Dynamic identifiers must be mapped through an allowlist and quoted per dialect.

## 20. DDL and Transactions: Not All DBMSs Roll Back Alike

A dangerous assumption is that every `CREATE`, `ALTER`, and `DROP` rolls back like DML.

### PostgreSQL

Many DDL statements participate in transactions, though exceptions exist. For example, `CREATE INDEX CONCURRENTLY` cannot run inside a standard transaction block.

```sql
BEGIN;
CREATE TABLE migration_example (
    id BIGINT PRIMARY KEY
);
ROLLBACK;
```

In PostgreSQL, the newly created table rolls back cleanly with the transaction.

### MySQL

Many DDL statements trigger an implicit commit. You cannot assume `ROLLBACK` will undo `CREATE TABLE` or `ALTER TABLE` like DML. Behavior also depends on statement type, version, and storage engine.

### Oracle Database

Many DDL statements perform implicit commits before and after execution. Therefore, do not group DDL inside a long transaction expecting full rollback if a later statement fails.

### SQL Server

Many DDL operations can run inside transactions, yet exceptions and locking/schema-lock implications still exist. Check statement types, features, and versions.

### SQLite

Many schema operations participate in transactions, though certain commands or operations like `VACUUM` have specific transaction limits. Check version documentation.

**Migration runners must know the target DBMS and each command's transaction behavior.** Never blindly wrap every migration in a transaction if the dialect includes commands that forbid it.

## 21. Transaction Isolation: Same Name Does Not Mean Identical Behavior

`READ COMMITTED`, `REPEATABLE READ`, and `SERIALIZABLE` share names from the SQL standard, yet implementations diverge.

| DBMS | Common Characteristics |
| --- | --- |
| PostgreSQL | `READ COMMITTED` creates a snapshot per statement; `REPEATABLE READ` holds a transaction snapshot; `SERIALIZABLE` uses anomaly detection and may raise serialization errors. |
| MySQL InnoDB | `REPEATABLE READ` is typically default; consistent reads use snapshots while locking reads can use next-key/gap locks. |
| SQL Server | `READ COMMITTED` is common default; `READ_COMMITTED_SNAPSHOT` or `SNAPSHOT` can be enabled with suitable configuration. |
| Oracle | `READ COMMITTED` uses statement-level read consistency; `SERIALIZABLE` has specific semantics and can raise serialization errors. |
| SQLite | Uses its own transaction and locking model; writes are serialized, while WAL allows concurrent readers and a writer within limits. |

Do not pick an isolation level by name alone. Identify the business anomalies to prevent:

- Dirty reads.
- Non-repeatable reads.
- Phantoms.
- Lost updates.
- Write skew.
- Read skew.
- Duplicate processing.

Then test on the actual engine with concurrent transactions. You may need `SELECT FOR UPDATE`, optimistic concurrency with a version column, unique constraints, or retries on serialization failure.

## 22. Row Locking and Locking Syntax

PostgreSQL and Oracle support `SELECT ... FOR UPDATE` under their own rules. MySQL InnoDB also supports locking reads. SQL Server commonly uses table hints like `UPDLOCK` or locking behaviors via isolation levels. SQLite uses different transaction locking and does not provide the same row-level locking model as PostgreSQL.

PostgreSQL example:

```sql
BEGIN;

SELECT remaining_seats
FROM class_offerings
WHERE offering_id = 100
FOR UPDATE;

UPDATE class_offerings
SET remaining_seats = remaining_seats - 1
WHERE offering_id = 100
  AND remaining_seats > 0;

COMMIT;
```

The same business intent on SQL Server may require locking hints or a conditional `UPDATE` design. Never copy locking syntax verbatim across DBMSs.

A logically more portable pattern uses a conditional `UPDATE` and inspects the affected row count:

```sql
UPDATE class_offerings
SET remaining_seats = remaining_seats - 1
WHERE offering_id = 100
  AND remaining_seats > 0;
```

If affected rows equals `0`, either no seats remain or the row does not exist. Test isolation and race behavior on the target DBMS; constraints and transactions remain essential.

## 23. Foreign Keys and Constraint Enforcement

Not all DBMSs enable or enforce every constraint identically by default.

For example, SQLite requires verifying connection foreign-key enforcement settings; in many setups, it must be enabled explicitly:

```sql
PRAGMA foreign_keys = ON;
```

If an application tests only against SQLite while running PostgreSQL in production, bugs can slip through because the test environment did not enforce FKs as expected.

MySQL requires a storage engine supporting foreign keys, typically InnoDB. `CHECK` constraint behavior also changed by version; MySQL prior to 8.0.16 did not enforce `CHECK` the way newer versions do.

PostgreSQL and Oracle support deferrable constraints in appropriate cases; MySQL and SQL Server have different limitations. SQLite supports deferred foreign keys inside transactions with its own syntax.

Verify:

- Are constraints genuinely enforced?
- Can they be deferred until transaction end?
- Which `ON DELETE`/`ON UPDATE` actions are supported?
- How does `UNIQUE` handle `NULL`?
- Are `CHECK` constraints ignored in older versions?
- Do FKs require manual indexes on the referencing side or does the DBMS auto-create them?

Never infer identical semantics solely from constraint names or statements succeeding.

## 24. Indexes and DBMS-Specific Index Features

Basic B-tree indexes exist across many DBMSs, yet advanced features differ.

| Feature | Differences to Note |
| --- | --- |
| Partial index | Supported by PostgreSQL and SQLite; SQL Server has filtered indexes; MySQL often needs alternatives like generated columns / functional indexes per version. |
| Expression / function index | Syntax and limitations vary. |
| Included columns | SQL Server and PostgreSQL have distinct syntax/capabilities; not fully portable. |
| Online / concurrent build | PostgreSQL has `CONCURRENTLY`; SQL Server and Oracle offer online options per edition/version; MySQL offers online DDL per operation. |
| Index types | `GIN`, `GiST`, `BRIN`, `SP-GiST` are PostgreSQL-specific; other DBMSs have their own index types. |
| Collation / index | Comparison rules affect index usability and uniqueness. |

Do not create an index in one syntax and expect every DBMS optimizer to use it identically. Inspect execution plans, statistics, and workloads on each engine.

## 25. Stored Procedures, Functions, and Triggers

DBMSs differ in procedural languages and routine models:

- PostgreSQL uses PL/pgSQL and supports several other languages.
- SQL Server uses T-SQL.
- Oracle uses PL/SQL.
- MySQL has its own stored procedure/function syntax.
- SQLite has no built-in server-side stored procedures comparable to the DBMSs above.

Differences include:

- Variable declaration and control-flow syntax.
- Exception handling.
- Transaction control inside routines.
- Return values and result sets.
- Trigger timing and row vs. statement level.
- Execution privileges and security definer/invoker.
- Debugging, versioning, and deployment practices.

If business logic must run across multiple DBMSs, consider placing most logic in the application layer or building dialect-specific adapters/routines. Never assume a stored procedure translates verbatim between PostgreSQL and SQL Server.

## 26. Error Codes and Error Handling

Each DBMS represents errors differently:

- PostgreSQL provides SQLSTATE and detailed fields.
- MySQL provides error numbers and SQLSTATE.
- SQL Server provides error numbers, severity, and state.
- Oracle typically uses `ORA-xxxxx` codes.
- SQLite provides result codes and extended result codes.

Two DBMSs can share an SQLSTATE while differing in detail fields or driver exception mapping.

Applications should classify errors by meaning:

- Data/constraint errors: do not retry blindly.
- Auth/permission errors: fix configuration or privileges.
- Syntax/schema errors: fix code or migrations.
- Deadlock/serialization errors: can retry the whole transaction per policy.
- Network errors with unknown commit state: verify idempotency before retrying.
- Overload/timeout errors: retry with backoff and limits.

Never catch every exception and return a generic "database unavailable" message. Logs should capture error codes, operation, correlation ID, and non-sensitive context for troubleshooting.

## 27. Differences in Defaults, Sequences, and Date/Time Values

Default values can be computed in the database or in the application. A default like `CURRENT_TIMESTAMP` carries semantics dependent on DBMS and column type.

PostgreSQL:

```sql
created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
```

SQL Server:

```sql
created_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()
```

Oracle:

```sql
created_at TIMESTAMP WITH TIME ZONE DEFAULT SYSTIMESTAMP NOT NULL
```

MySQL:

```sql
created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
```

SQLite:

```sql
created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
```

These examples are not completely equivalent in data type, time zone, and precision. If the application requires a single consistent temporal model, standardize in the application layer and verify driver read/write behavior.

## 28. Migration Portability and ORM Tools

ORMs or migration frameworks can reduce hand-written SQL dialect code:

- Hibernate/JPA.
- Entity Framework Core.
- SQLAlchemy/Alembic.
- Django ORM.
- Prisma.
- Flyway or Liquibase.

Yet abstractions do not erase every difference:

- A data type may map to different underlying types.
- Expression or partial indexes may work only on certain providers.
- Auto-generated migrations may not optimize locks or online DDL.
- Raw SQL inside migrations remains dialect-dependent.
- Constraints, isolation, and transactions still carry engine-specific semantics.
- Some DBMS features have no portable abstraction.

Always read generated migration SQL, test on the target DBMS, and never treat an ORM supporting a provider as proof that all behaviors match.

## 29. Structuring Code to Isolate Dialects

An application supporting multiple DBMSs should avoid scattering engine-specific SQL throughout the codebase.

A clean structure:

- **Domain/service layer:** holds business rules, independent of SQL syntax.
- **Repository/interface:** defines data operations by business meaning.
- **Dialect adapter:** implements engine-specific queries for PostgreSQL, MySQL, or SQL Server.
- **Migration per DBMS:** maintains migration scripts and workflows per engine.
- **Integration tests:** verify real behavior on each DBMS.

Conceptual interface example:

```text
StudentRepository
  findById(studentId)
  create(student)
  updateEmail(studentId, email)
  createOrUpdatePreference(studentId, preference)
```

The PostgreSQL repository can use `ON CONFLICT`; the SQL Server repository can use a transaction and suitable T-SQL statements. The service layer calls the exact same business method.

### Avoid Leaky False Abstractions

Do not build a "universal SQL" layer forcing every engine through one syntax while hiding critical semantic differences. Good abstractions define shared contracts; dialect adapters take care of genuine engine differences.

## 30. Choosing a Portable SQL Subset

If a system must support multiple DBMSs, define an approved feature subset:

- Use data types with clear mappings.
- Use simple, consistent table and column names.
- Favor standard `JOIN`, `WHERE`, `GROUP BY`, `ORDER BY`, and common constraints.
- Use driver parameter binding.
- Avoid relying on implicit casts.
- Never rely on row ordering without `ORDER BY`.
- Never rely on default `NULL` sort ordering.
- Limit proprietary raw functions.
- Encapsulate upserts, pagination, and generated-key retrieval inside adapters.
- Write dialect-specific migrations where DDL differs.
- Never rely solely on a lightweight test engine when production semantics matter.

A portable subset reduces divergence, yet integration tests remain essential because identical SQL can behave differently.

## 31. Testing on the Target DBMS

Testing solely with SQLite when production runs PostgreSQL or SQL Server can miss:

- Data type differences.
- Constraints not enforced the way production enforces them.
- Different isolation and locking.
- Different collations.
- Different DDL transaction behavior.
- Different functions and operators.
- Different indexes and query planners.
- Different generated keys and sequences.

A useful test matrix:

| Test Group | Coverage |
| --- | --- |
| Schema | Table creation, FKs, `UNIQUE`, `CHECK`, indexes, and migrations. |
| CRUD | Inserts, selects, updates, deletes, and `NULL` handling. |
| Data types | Unicode, decimals, booleans, UUIDs, JSON, dates/times. |
| Concurrency | Concurrent transactions updating or creating the same business key. |
| Transactions | Commit, rollback, mid-flight failures, and DDL. |
| Drivers | Parameter binding, generated keys, cursors, and exception mapping. |
| Performance | Query plans, indexes, pagination, and representative load. |
| Security | Roles, schema/table privileges, TLS, and secrets. |
| Restore | Backup/restore if application depends on DBMS operational behavior. |

Run integration tests against the exact target DBMS version and production-like configuration, ideally inside containers or managed test instances.

## 32. Example Porting a Query Across DBMSs

Suppose an application needs to list students by name, skipping rows without an email, and fetch the first 20 results.

Business logic:

- Include only students with an email.
- Sort deterministically by name then ID.
- Paginate with offset/limit.
- Use parameter binding when search filters apply.

PostgreSQL:

```sql
SELECT student_id, full_name, email
FROM students
WHERE email IS NOT NULL
ORDER BY full_name, student_id
LIMIT $1 OFFSET $2;
```

MySQL:

```sql
SELECT student_id, full_name, email
FROM students
WHERE email IS NOT NULL
ORDER BY full_name, student_id
LIMIT ? OFFSET ?;
```

SQL Server:

```sql
SELECT student_id, full_name, email
FROM students
WHERE email IS NOT NULL
ORDER BY full_name, student_id
OFFSET @offset ROWS FETCH NEXT @page_size ROWS ONLY;
```

Modern Oracle:

```sql
SELECT student_id, full_name, email
FROM students
WHERE email IS NOT NULL
ORDER BY full_name, student_id
OFFSET :offset ROWS FETCH NEXT :page_size ROWS ONLY;
```

SQLite:

```sql
SELECT student_id, full_name, email
FROM students
WHERE email IS NOT NULL
ORDER BY full_name, student_id
LIMIT ? OFFSET ?;
```

Filtering and ordering logic stay shared; placeholders and pagination differ. Table/column names, data types, and collations still need verification on each engine.

## 33. Checklist When Migrating or Adding a New DBMS

Before declaring an application portable, check:

- [ ] Target DBMS, version, and edition are identified.
- [ ] Database/schema naming and casing rules are checked.
- [ ] No reliance on reserved identifiers or engine-specific quoting.
- [ ] Numeric, string, boolean, UUID, JSON, and binary types are mapped.
- [ ] `NULL`, `UNIQUE`, and `CHECK` semantics are confirmed.
- [ ] Time zones, timestamps, and collations are standardized.
- [ ] Identity, sequences, and generated-key retrieval are handled.
- [ ] Upsert, pagination, and `RETURNING`/`OUTPUT` are verified.
- [ ] Parameter binding uses driver-appropriate syntax.
- [ ] DDL implicit commits and transaction support are checked.
- [ ] Isolation, locking, and retries are tested.
- [ ] Indexes and migrations use dialect-appropriate syntax.
- [ ] Foreign keys and constraints are genuinely enforced.
- [ ] ORM/migration output has been reviewed.
- [ ] Integration tests run on the real target DBMS and version.
- [ ] Query plans and representative workloads have been measured.
- [ ] Backup/restore and operations are evaluated per engine.

## 34. Common Mistakes

| Wrong Assumption | Consequence | Fix |
| --- | --- | --- |
| Standard SQL means identical syntax | Queries fail when switching DBMSs. | Identify dialects and use adapters. |
| Table names are case-insensitive everywhere | Works on Windows, breaks on Linux or another engine. | Use simple lowercase naming conventions. |
| Identifier quoting is universal | Table names fail to parse. | Quote per dialect or avoid names needing quotes. |
| `INT` has the same range everywhere | Numeric overflow or data loss. | Check ranges and pick compatible types. |
| `BOOLEAN` behaves identically | Broken mappings or invalid values. | Map types per engine and enforce constraints. |
| `TIMESTAMP` always carries time zone | Timestamps shift during migration. | Define explicit UTC/zone semantics. |
| `NULL` sorts the same everywhere | Page ordering changes. | Use `CASE` or explicit `NULLS` syntax. |
| `CONCAT`/`\|\|`/`+` behave identically | Concatenation breaks or fails syntax. | Use adapters or tested expressions. |
| Every DBMS shares the same upsert | Duplicates or lost updates. | Use dialect syntax plus unique constraints. |
| `LIMIT`/`OFFSET` exists everywhere | Queries fail to run. | Encapsulate pagination in adapters. |
| Generated IDs are retrieved identically | Fetches wrong ID or uses wrong connection. | Use driver generated-keys APIs or dialect syntax. |
| DDL always rolls back | Migrations leave partial state. | Check implicit commits and transactional DDL. |
| `READ COMMITTED` has identical semantics | Race conditions or inconsistent reads. | Test concurrency on target engine. |
| Foreign keys are always enabled | Orphaned rows sneak into tests. | Enable and verify constraint enforcement. |
| ORMs hide all differences | Runtime bugs and performance issues. | Review generated SQL and run integration tests. |
| SQLite tests prove PostgreSQL/MySQL correctness | Misses locking, types, and dialect quirks. | Test on production DBMS. |
| Retry every SQL error | Re-executes transactions or masks data bugs. | Classify SQLSTATE/vendor errors and ensure idempotency. |

## 35. Portability Assessment Process

When preparing to support an additional DBMS:

1. **Inventory dependencies:** locate raw SQL, migrations, stored procedures, functions, triggers, and vendor-specific types.
2. **Lock down business semantics:** `NULL`, time zones, collations, keys, currency, statuses, and concurrency rules.
3. **Map data types:** identify corresponding types and limits per engine.
4. **Choose naming conventions:** standardize lowercase, separators, and keyword avoidance.
5. **Build adapters:** isolate upserts, pagination, generated keys, JSON, and locking.
6. **Write dedicated migrations:** control DDL, transactions, indexes, and constraints.
7. **Run integration tests:** test CRUD, boundary data, concurrency, and rollbacks on each DBMS.
8. **Measure performance:** compare execution plans, indexes, latency, and throughput.
9. **Test operations:** backup, restore, replication, and failover per engine.
10. **Monitor post-cutover:** SQL errors, conversion errors, deadlocks, query latency, and data drift.

## 36. Self-Check Exercises

### Exercise 1 — Standard SQL and Dialects

Why might a SQL query running on PostgreSQL fail on SQL Server?

**Hint:** The two DBMSs differ in dialect, built-in functions, data types, and pagination/upsert syntax.

### Exercise 2 — Identifiers

A table was created using a quoted name `"StudentProfile"` in PostgreSQL. Why might querying `studentprofile` fail to find the table?

**Hint:** Quoted identifiers preserve casing; unquoted names are folded to lowercase.

### Exercise 3 — Namespaces

In MySQL, how is `app.students` normally interpreted, and how does that differ from PostgreSQL?

**Hint:** MySQL generally treats database and schema synonymously; in PostgreSQL, `app` is usually a schema inside the current database.

### Exercise 4 — Booleans

Why should you not assume MySQL's `BOOL` matches PostgreSQL's `BOOLEAN`?

**Hint:** MySQL `BOOL`/`BOOLEAN` is a numeric alias for `TINYINT(1)`; check value ranges and constraints.

### Exercise 5 — Dates and Times

An application stores registration timestamps in MySQL `DATETIME` and migrates to PostgreSQL `timestamptz`. What must be verified?

**Hint:** `DATETIME` carries no time zone itself; you must know the source data's time zone before converting to a UTC instant.

### Exercise 6 — Generated Keys

Why must MySQL's `LAST_INSERT_ID()` be called on the exact same connection that ran `INSERT`?

**Hint:** The value is scoped to the connection/session; calling it on another pooled connection can return the wrong value.

### Exercise 7 — Upsert

PostgreSQL uses `ON CONFLICT`. Can that exact syntax be copied to MySQL?

**Hint:** No. MySQL uses `ON DUPLICATE KEY UPDATE` with its own rules.

### Exercise 8 — Pagination

Why does SQL Server usually reject `LIMIT 20 OFFSET 40` used in PostgreSQL?

**Hint:** SQL Server uses `OFFSET`/`FETCH` paired with `ORDER BY`, or other version-dependent approaches.

### Exercise 9 — DDL Transactions

A migration creates a table and then fails on the next statement. Why can the resulting database state differ between PostgreSQL and Oracle?

**Hint:** PostgreSQL allows rolling back many DDL statements inside a transaction; Oracle performs implicit commits for many DDL statements.

### Exercise 10 — Isolation

Two DBMSs are both configured to `READ COMMITTED`. Can we conclude all concurrent queries produce identical results?

**Hint:** No. Snapshots, locking, and prevented anomalies depend on each engine's implementation.

### Exercise 11 — Foreign Keys

Tests running on SQLite miss orphaned rows that production PostgreSQL rejects. What is a likely cause?

**Hint:** Foreign key enforcement on SQLite may not have been enabled for the test connection.

### Exercise 12 — JSON

Why can't PostgreSQL `JSONB` serve as a drop-in replacement for a MySQL `JSON` column?

**Hint:** Storage formats, operators, indexes, functions, and query semantics differ.

### Exercise 13 — ORMs

Does an ORM supporting both PostgreSQL and MySQL guarantee identical transaction behavior?

**Hint:** No. ORMs provide abstractions, yet isolation, DDL, locking, and constraints still depend on the DBMS.

### Exercise 14 — Portability Strategy

An application must run on PostgreSQL and SQL Server. Where should upsert and pagination differences live?

**Hint:** Isolate them in repository/dialect adapters; the service layer uses business-oriented interfaces.

---

**Takeaway:** Portability does not come merely from writing standard SQL or adopting an ORM. Each DBMS can differ in identifiers, data types, `NULL`, dates/times, functions, upserts, pagination, transactions, isolation, constraints, and indexes. Define business semantics first, choose a suitable SQL subset, isolate dialect-specific syntax in adapters/migrations, and run integration tests against the exact target DBMS and version. When switching DBMSs, verify both data outcomes and operational behavior rather than just fixing syntax errors.
