# Differences in Boolean, UUID, Empty Strings, and NULL

## 1. Why Do These Four Concepts Often Break When Switching DBMSs?

An application may work cleanly on one database management system (DBMS), yet fail after migrating from PostgreSQL to MySQL, SQL Server, Oracle, or SQLite. Part of the cause comes from seemingly minor differences:

- One DBMS has a true SQL `BOOLEAN` type; another uses `BIT`, `TINYINT`, or integer conventions.
- One DBMS has a native 128-bit UUID type; another stores UUIDs as text or 16 raw bytes.
- An empty string `''` can be a valid value elsewhere, while Oracle treats zero-length character strings as `NULL`.
- `NULL` is not zero, an empty string, `FALSE`, or an ordinary "unknown" constant.
- Comparisons, string concatenation, `UNIQUE` constraints, `CHECK` constraints, and JDBC mappings can differ across engines.

These four concepts frequently appear together in user, order, configuration, status, and integration tables. For example:

~~~sql
CREATE TABLE app_user (
    user_id      UUID,
    is_active    BOOLEAN,
    external_ref VARCHAR(100)
);
~~~

This DDL works in PostgreSQL, yet cannot be copied verbatim to every DBMS. When designing across engines, decide **data semantics first**, then choose the right representation for each DBMS.

This lesson belongs to **Database SQL → Cross-Database SQL**. Examples compare PostgreSQL, MySQL, SQL Server, Oracle, and SQLite; version-dependent differences are noted explicitly.

## 2. Distinguishing Boolean, UUID, Empty String, and NULL

| Concept | Meaning | Not Equivalent To |
| --- | --- | --- |
| Boolean `TRUE`/`FALSE` | Logical true or false value | Arbitrary numbers, `"true"`/`"false"` strings |
| UUID | 128-bit identifier in UUID format | Auto-increment numbers, arbitrary strings |
| Empty string `''` | String of length 0 | SQL `NULL`, whitespace strings |
| SQL `NULL` | Missing/unknown value per SQL semantics | `0`, `FALSE`, `''`, the string `"NULL"` |

SQL also uses *three-valued logic*. Whenever a comparison involves `NULL`, the result can be:

- `TRUE`;
- `FALSE`;
- `UNKNOWN` (typically represented as `NULL` in SQL expressions).

Consequently, a nullable Boolean column does not just hold `TRUE` and `FALSE`—it also has the SQL `NULL` state.

Example:

| Column `enabled` value | Meaning under the application contract? |
| --- | --- |
| `TRUE` | Explicitly enabled |
| `FALSE` | Explicitly disabled |
| `NULL` | Not yet set / unknown / not applicable, per business logic |

If an application only needs two states, enforce `NOT NULL` and an explicit `DEFAULT`. If an "unknown" state is needed, preserve `NULL` deliberately and handle it explicitly.

## 3. Boolean Types Across DBMSs

### 3.1. PostgreSQL: BOOLEAN Is a Dedicated Type

PostgreSQL has a native `BOOLEAN` type with `TRUE`, `FALSE`, and `NULL`.

~~~sql
CREATE TABLE feature_flags (
    flag_key TEXT PRIMARY KEY,
    is_enabled BOOLEAN NOT NULL DEFAULT FALSE
);

INSERT INTO feature_flags (flag_key, is_enabled)
VALUES
    ('new_checkout', TRUE),
    ('legacy_export', FALSE);
~~~

Literals can be written directly:

~~~sql
SELECT
    TRUE AS enabled,
    FALSE AS disabled,
    NULL::BOOLEAN AS unknown_value;
~~~

PostgreSQL accepts flexible input representations such as `'true'`, `'yes'`, `'on'`, or `'1'` when cast to Boolean. However, for readable and portable code, use `TRUE`/`FALSE` literals and properly typed bind parameters instead of relying on loose string parsing.

Filtering enabled rows:

~~~sql
SELECT flag_key
FROM feature_flags
WHERE is_enabled IS TRUE;
~~~

PostgreSQL offers useful predicates:

- `IS TRUE`: matches only `TRUE`;
- `IS FALSE`: matches only `FALSE`;
- `IS UNKNOWN`: matches `NULL`;
- `IS NOT TRUE`: matches `FALSE` or `NULL`;
- `IS NOT FALSE`: matches `TRUE` or `NULL`.

These predicates differ from `= TRUE` because `IS` expressions always return a definite Boolean result rather than `UNKNOWN` when the value is `NULL`.

### 3.2. MySQL: BOOLEAN/BOOL Is an Alias for TINYINT(1)

MySQL does not store an independent Boolean type like PostgreSQL. `BOOLEAN` and `BOOL` are synonyms for `TINYINT(1)`.

~~~sql
CREATE TABLE feature_flags (
    flag_key VARCHAR(100) PRIMARY KEY,
    is_enabled BOOLEAN NOT NULL DEFAULT FALSE
);
~~~

In practice, values are typically represented as:

- `0` = false;
- `1` = true;
- `NULL` = unknown if nullable.

Because the underlying type is an integer, the column can accept values other than 0/1 unless constrained. If the contract only allows 0 or 1, add a `CHECK` constraint:

~~~sql
CREATE TABLE feature_flags (
    flag_key VARCHAR(100) PRIMARY KEY,
    is_enabled TINYINT NOT NULL DEFAULT 0,
    CONSTRAINT chk_feature_enabled
        CHECK (is_enabled IN (0, 1))
);
~~~

MySQL enforces `CHECK` constraints starting in MySQL 8.0.16; older versions historically parsed yet ignored `CHECK`. On older engines, verify the version and enforce integrity via other mechanisms.

MySQL `TRUE`/`FALSE` literals evaluate to `1`/`0`. Therefore:

~~~sql
SELECT TRUE, FALSE, TRUE + 1;
~~~

has numeric semantics, not a standalone Boolean type.

### 3.3. SQL Server: Uses BIT

SQL Server uses `BIT` for logical flags:

~~~sql
CREATE TABLE dbo.feature_flags (
    flag_key VARCHAR(100) NOT NULL PRIMARY KEY,
    is_enabled BIT NOT NULL
        CONSTRAINT df_feature_enabled DEFAULT (0)
);
~~~

`BIT` stores `0`, `1`, or `NULL` if nullable. When converting numbers to `BIT`, SQL Server applies its own conversion rule: `0` becomes `0`, and any nonzero number becomes `1`. Thus, if strict input validation is needed, do not rely solely on `BIT` to ensure callers only supply 0 or 1.

Filtering:

~~~sql
SELECT flag_key
FROM dbo.feature_flags
WHERE is_enabled = 1;
~~~

SQL Server does not use `TRUE`/`FALSE` Boolean literals in T-SQL expressions like PostgreSQL; `1`/`0` are used instead.

### 3.4. Oracle: Differs by Version

In Oracle Database prior to Oracle Database 23c, SQL had no standard `BOOLEAN` column type. PL/SQL had `BOOLEAN`, which does not mean tables could declare a `BOOLEAN` column in older versions.

Common representations:

~~~sql
CREATE TABLE feature_flags (
    flag_key VARCHAR2(100) PRIMARY KEY,
    is_enabled NUMBER(1) DEFAULT 0 NOT NULL,
    CONSTRAINT chk_feature_enabled
        CHECK (is_enabled IN (0, 1))
);
~~~

Some systems use `CHAR(1)` with `'Y'`/`'N'`, provided the contract is consistent:

~~~sql
is_enabled CHAR(1) DEFAULT 'N' NOT NULL
    CHECK (is_enabled IN ('Y', 'N'))
~~~

Oracle Database 23c and later added a native SQL `BOOLEAN` type. If an application must run across multiple Oracle generations, never assume every database supports `BOOLEAN` columns; verify the target version before choosing DDL.

### 3.5. SQLite: Dynamic Typing, Booleans Typically 0/1

SQLite has no separate Boolean storage class. `TRUE`/`FALSE` values are stored as integers `1`/`0`. Modern SQLite versions support `TRUE` and `FALSE` as aliases for those integer literals.

~~~sql
CREATE TABLE feature_flags (
    flag_key TEXT PRIMARY KEY,
    is_enabled INTEGER NOT NULL DEFAULT 0
        CHECK (is_enabled IN (0, 1))
);
~~~

SQLite uses dynamic typing and type affinity. `CHECK` constrains allowed values per contract, yet you still must understand SQLite affinities and type conversions.

Avoid writing `'true'`/`'false'` strings expecting SQLite to coerce them the same way PostgreSQL does.

### 3.6. Boolean Comparison Table

| DBMS | Common Type | TRUE/FALSE Representation | Notes |
| --- | --- | --- | --- |
| PostgreSQL | `BOOLEAN` | `TRUE`/`FALSE` | Native logical type; nullable adds `UNKNOWN` |
| MySQL | `BOOLEAN`/`BOOL` (`TINYINT`) | `1`/`0` | Integer alias; add `CHECK` to restrict domain |
| SQL Server | `BIT` | `1`/`0` | No equivalent SQL `TRUE`/`FALSE` literals |
| Oracle prior to 23c | `NUMBER(1)`, `CHAR(1)` | `1`/`0` or `'Y'`/`'N'` | No SQL `BOOLEAN` column type |
| Oracle 23c+ | `BOOLEAN` | `TRUE`/`FALSE` | Verify target deployment version |
| SQLite | `INTEGER` convention | `1`/`0` | No separate Boolean storage class |

## 4. Nullable Booleans and Three-Valued Logic

### 4.1. Truth Tables for AND, OR, and NOT

When a Boolean can be `NULL`, SQL logic has three states. Below, `U` stands for `UNKNOWN`:

**AND**

| A | B | A AND B |
| --- | --- | --- |
| TRUE | TRUE | TRUE |
| TRUE | FALSE | FALSE |
| TRUE | U | U |
| FALSE | TRUE | FALSE |
| FALSE | FALSE | FALSE |
| FALSE | U | FALSE |
| U | TRUE | U |
| U | FALSE | FALSE |
| U | U | U |

**OR**

| A | B | A OR B |
| --- | --- | --- |
| TRUE | TRUE | TRUE |
| TRUE | FALSE | TRUE |
| TRUE | U | TRUE |
| FALSE | TRUE | TRUE |
| FALSE | FALSE | FALSE |
| FALSE | U | U |
| U | TRUE | TRUE |
| U | FALSE | U |
| U | U | U |

**NOT**

| A | NOT A |
| --- | --- |
| TRUE | FALSE |
| FALSE | TRUE |
| U | U |

Easy rules to remember:

- `FALSE AND UNKNOWN = FALSE`.
- `TRUE OR UNKNOWN = TRUE`.
- `NOT UNKNOWN = UNKNOWN`.

### 4.2. WHERE Only Keeps Rows Evaluating to TRUE

PostgreSQL example:

~~~sql
CREATE TABLE subscribers (
    subscriber_id BIGINT PRIMARY KEY,
    marketing_opt_in BOOLEAN
);

INSERT INTO subscribers VALUES
    (1, TRUE),
    (2, FALSE),
    (3, NULL);
~~~

Query:

~~~sql
SELECT subscriber_id
FROM subscribers
WHERE marketing_opt_in;
~~~

Only the `TRUE` row is returned. Both `FALSE` and `NULL` fail the `WHERE` filter.

To include both users who opted out and users who have not yet chosen, state it explicitly:

~~~sql
SELECT subscriber_id
FROM subscribers
WHERE marketing_opt_in IS NOT TRUE;
~~~

This returns both `FALSE` and `NULL`. Do not use it if business rules require only confirmed `FALSE` rows.

### 4.3. Distinguishing FALSE From UNKNOWN

A common design bug is treating `NULL` as `FALSE` without aligning with business semantics.

For example, `is_verified`:

- `FALSE`: user was checked and confirmed unverified;
- `NULL`: system has not checked yet or lacks data.

If those two states are distinct, queries and APIs must preserve all three states.

If no unknown state is needed, declare:

~~~sql
is_verified BOOLEAN NOT NULL DEFAULT FALSE
~~~

in PostgreSQL, or the equivalent type with `NOT NULL` on other DBMSs.

### 4.4. Comparing Nullable Booleans

Do not write:

~~~sql
WHERE is_enabled = NULL
~~~

because comparing with `NULL` evaluates to `UNKNOWN`, not `TRUE`.

Use:

~~~sql
WHERE is_enabled IS NULL
~~~

To test Boolean states:

~~~sql
WHERE is_enabled IS TRUE
WHERE is_enabled IS FALSE
WHERE is_enabled IS UNKNOWN
~~~

Predicate syntax varies across DBMSs. For numeric 0/1 columns, a more portable comparison is:

~~~sql
WHERE is_enabled = 1
~~~

though you must still match the DBMS's actual column type.

### 4.5. CHECK Constraints and NULL

A `CHECK` constraint normally rejects a row only when the expression evaluates to `FALSE`; `UNKNOWN` from `NULL` passes. For instance:

~~~sql
CHECK (is_enabled IN (0, 1))
~~~

does not automatically require the column to be populated. If `NULL` is disallowed, add:

~~~sql
is_enabled NOT NULL
~~~

This holds across many DBMSs. `CHECK` and `NOT NULL` have two distinct responsibilities:

- `CHECK` restricts non-null values to an allowed domain;
- `NOT NULL` forbids missing values.

## 5. What Is a UUID and When Should You Use It?

### 5.1. UUID Identifiers

A UUID (*Universally Unique Identifier*) is a 128-bit identifier commonly formatted as 36 characters:

~~~text
550e8400-e29b-41d4-a716-446655440000
~~~

The canonical text representation groups hex digits as `8-4-4-4-12`: 32 hex characters and 4 hyphens.

UUIDs are commonly used when:

- Multiple systems generate IDs independently without querying a central sequence;
- Data is created offline and synchronized later;
- IDs need to be less predictable than sequential integers;
- Multiple services create records autonomously;
- IDs must stay collision-free when merging datasets from multiple sources.

UUIDs are not automatically secrets or authentication tokens. Never rely on a UUID for authorization; always verify access permissions on the object.

### 5.2. UUID Versions

Common versions in UUID specifications:

| Version | Generation Source | Characteristics |
| --- | --- | --- |
| v1 | Timestamp and node identifier | Contains time component; may leak node/time metadata |
| v3 | Namespace + name, MD5 | Deterministic: identical namespace/name yields identical UUID |
| v4 | Random numbers | Common, simple; relies on a proper RNG |
| v5 | Namespace + name, SHA-1 | Deterministic; uses SHA-1 per UUID spec |
| v6 | Time-ordered variant derived from v1 | Improves index locality in certain workloads |
| v7 | Unix time milliseconds + random/sequence bits | Roughly ordered by creation time |

Not every DBMS or driver provides generators for every version. Distinguish the **UUID specification** from the **UUID generator functions offered by a specific DBMS**.

UUIDv4 is unordered over time. UUIDv7 supports approximate time ordering, yet does not guarantee strict global ordering across machines with clock skew.

### 5.3. UUIDs vs. Auto-Increment Integers

| Criterion | BIGINT Identity/Sequence | UUID |
| --- | --- | --- |
| Typical size | 8 bytes | 16 bytes |
| Distributed generation | Needs central sequence/ID service | Can be generated independently |
| Sequentiality | Typically monotonic | Depends on UUID version |
| Predictability | Easy to guess next ID | Hard to guess if properly random, though not authorization |
| Index locality | Usually good on ascending inserts | v4 can scatter; v7 preserves time locality |
| Human readability | Easier | Longer |
| System interoperability | Universal | Great for distributed integration |

A UUID is twice the size of a `BIGINT`, enlarging indexes, foreign keys, and network payloads. Choose UUIDs when distributed generation or merge safety justifies the cost—not merely because they seem "more modern."

## 6. Representing UUIDs Across DBMSs

### 6.1. PostgreSQL: Native UUID Type

PostgreSQL has a native `UUID` type:

~~~sql
CREATE TABLE documents (
    document_id UUID PRIMARY KEY,
    title TEXT NOT NULL
);
~~~

Standard-format literals bind cleanly:

~~~sql
INSERT INTO documents (document_id, title)
VALUES (
    '550e8400-e29b-41d4-a716-446655440000',
    'Example'
);
~~~

`gen_random_uuid()` generates a random UUIDv4 in modern PostgreSQL:

~~~sql
INSERT INTO documents (document_id, title)
VALUES (gen_random_uuid(), 'Example');
~~~

It can also serve as a default:

~~~sql
CREATE TABLE documents (
    document_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    title TEXT NOT NULL
);
~~~

Older PostgreSQL versions relied on extensions such as `uuid-ossp` or `pgcrypto` depending on the function and release. Verify installed versions and extensions in your target environment; never assume older servers provide the same built-ins.

### 6.2. MySQL: CHAR(36) or BINARY(16)

MySQL has no native `UUID` type equivalent to PostgreSQL's `UUID`. Two common choices:

**Text form:**

~~~sql
CREATE TABLE documents (
    document_id CHAR(36) CHARACTER SET ascii COLLATE ascii_bin
        NOT NULL PRIMARY KEY,
    title VARCHAR(255) NOT NULL
);
~~~

Pros:

- Easy to read and debug;
- Easy to exchange with APIs;
- Easy to copy/paste and compare across systems.

Cons:

- 36 characters occupy more space than 16 bytes;
- Larger indexes;
- Requires standardizing format and collation.

**Binary form:**

~~~sql
CREATE TABLE documents (
    document_id BINARY(16) NOT NULL PRIMARY KEY,
    title VARCHAR(255) NOT NULL
);
~~~

MySQL provides helper functions:

~~~sql
UUID_TO_BIN('550e8400-e29b-41d4-a716-446655440000')
BIN_TO_UUID(document_id)
~~~

Since MySQL 8.0, the swap flag in `UUID_TO_BIN(uuid, 1)` and `BIN_TO_UUID(binary, 1)` reorders time-based UUID bytes (specifically UUIDv1) to improve B-tree locality. Never enable the swap flag blindly for every UUID version; all writers and readers must follow the **exact same convention**.

Consistent write/read example without byte swapping:

~~~sql
INSERT INTO documents (document_id, title)
VALUES (
    UUID_TO_BIN('550e8400-e29b-41d4-a716-446655440000'),
    'Example'
);

SELECT BIN_TO_UUID(document_id) AS document_id
FROM documents;
~~~

MySQL's `UUID()` generates a MySQL-defined UUID (v1-style); do not assume it produces UUIDv4. If your application requires a specific version, generate it via an explicit library or verify your DBMS version's capabilities.

### 6.3. SQL Server: UNIQUEIDENTIFIER

SQL Server has the `UNIQUEIDENTIFIER` type:

~~~sql
CREATE TABLE dbo.documents (
    document_id UNIQUEIDENTIFIER NOT NULL
        CONSTRAINT pk_documents PRIMARY KEY
        DEFAULT NEWID(),
    title NVARCHAR(255) NOT NULL
);
~~~

`NEWID()` generates a new GUID. SQL Server also offers `NEWSEQUENTIALID()`:

~~~sql
CREATE TABLE dbo.documents_sequential (
    document_id UNIQUEIDENTIFIER NOT NULL
        CONSTRAINT df_documents_id DEFAULT NEWSEQUENTIALID(),
    title NVARCHAR(255) NOT NULL,
    CONSTRAINT pk_documents_sequential PRIMARY KEY (document_id)
);
~~~

`NEWSEQUENTIALID()` can only be used inside a `DEFAULT` constraint—it cannot be called directly as a general expression in `SELECT`/`INSERT`. It generates sequential GUIDs within SQL Server's mechanism to reduce page splits compared to random GUIDs in some workloads. Do not treat it as a global chronological order or a security mechanism.

Literals can be written in standard form:

~~~sql
INSERT INTO dbo.documents (document_id, title)
VALUES (
    '550e8400-e29b-41d4-a716-446655440000',
    N'Example'
);
~~~

### 6.4. Oracle: RAW(16) or CHAR(36)

Oracle traditionally lacked a native UUID column type like PostgreSQL. A space-efficient option is `RAW(16)`:

~~~sql
CREATE TABLE documents (
    document_id RAW(16) PRIMARY KEY,
    title VARCHAR2(255) NOT NULL
);
~~~

`SYS_GUID()` returns a 16-byte `RAW` value that is globally unique under Oracle's mechanism:

~~~sql
INSERT INTO documents (document_id, title)
VALUES (SYS_GUID(), 'Example');
~~~

`SYS_GUID()` is Oracle's global unique identifier; do not assume it conforms to the exact RFC 4122/9562 UUID structure or version your application expects.

If you need to store service-generated canonical UUIDs, you can store `CHAR(36)`:

~~~sql
CREATE TABLE documents_text (
    document_id CHAR(36) PRIMARY KEY,
    title VARCHAR2(255) NOT NULL
);
~~~

Or parse the UUID into 16 bytes in the application and bind into `RAW(16)`. Align byte order and conversion formats carefully across Java, Oracle, and other systems.

Oracle Database 23c adds modern SQL capabilities, yet portable designs must still match the actual deployed version and supported types.

### 6.5. SQLite: TEXT or 16-Byte BLOB

SQLite has no dedicated UUID storage class. You can store text:

~~~sql
CREATE TABLE documents (
    document_id TEXT PRIMARY KEY,
    title TEXT NOT NULL
);
~~~

Or 16 bytes:

~~~sql
CREATE TABLE documents_binary (
    document_id BLOB PRIMARY KEY
        CHECK (length(document_id) = 16),
    title TEXT NOT NULL
);
~~~

When storing text, standardize on canonical lowercase with hyphens (or another explicit format) and validate inputs. SQLite type affinity does not enforce valid UUID syntax on its own.

When storing `BLOB`, the application must convert UUIDs into exact 16-byte arrays using identical byte-order conventions on both writes and reads. Never mix byte layouts across Java `UUID`, SQL Server `UNIQUEIDENTIFIER`, and MySQL `UUID_TO_BIN` without verification.

### 6.6. UUID Comparison Table

| DBMS | Common Storage Type | DB-Side Generation | Notes |
| --- | --- | --- | --- |
| PostgreSQL | `UUID` | `gen_random_uuid()` in modern releases | Native 128-bit |
| MySQL | `BINARY(16)`, `CHAR(36)` | `UUID()` | No native UUID type |
| SQL Server | `UNIQUEIDENTIFIER` | `NEWID()`, `NEWSEQUENTIALID()` in `DEFAULT` | Native GUID type |
| Oracle | `RAW(16)`, `CHAR(36)` | `SYS_GUID()` for `RAW` | `SYS_GUID` does not guarantee a specific RFC UUID version |
| SQLite | `BLOB(16)`, `TEXT` | Usually generated in app | No UUID storage class |

## 7. Store UUIDs as Strings or Binary?

### 7.1. CHAR(36) Text Form

Canonical example:

~~~text
550e8400-e29b-41d4-a716-446655440000
~~~

Pros:

- Human-readable and easy to compare;
- Easy to use in logs, CSVs, and APIs;
- Fewer cross-DBMS byte-order conversion bugs;
- Easy to validate with regex/parsers in the application layer.

Cons:

- Consumes 36 characters (or more than 36 bytes under multi-byte charsets);
- Larger indexes and foreign keys;
- Collation/casing can affect comparisons;
- Multiple formatting variants can sneak in without normalization.

If using `CHAR`/`VARCHAR`, prefer an ASCII/binary collation and normalize to lowercase; canonical UUIDs use lowercase hex digits.

### 7.2. BINARY(16) / RAW(16) Form

Pros:

- Exactly 16 bytes per UUID;
- Smaller indexes and foreign keys than 36-character text;
- No string casing differences;
- Lower I/O and memory footprint.

Cons:

- Harder to read directly;
- Prone to byte-order mismatches when different systems convert bytes;
- Debugging and export tools must format back to canonical text;
- Drivers may map binary columns differently.

### 7.3. Byte-Order Convention Is Part of the Schema Contract

A UUID is 128 bits, yet conversion APIs may group and order those bytes differently. SQL Server `UNIQUEIDENTIFIER` uses a distinct mixed-endian internal byte layout in certain operations compared to the big-endian canonical byte sequence an application might expect.

Therefore, whenever PostgreSQL `UUID`, MySQL `BINARY(16)`, Oracle `RAW(16)`, SQL Server `UNIQUEIDENTIFIER`, and Java `UUID` exchange the same ID, specify:

1. Which canonical string format is used on APIs;
2. How it is parsed into 16 bytes;
3. The byte order stored on disk;
4. How it is serialized back;
5. Fixed test vectors verified across every service and DBMS.

Do not test with just one random UUID. Use known test vectors and verify exact round-trip fidelity:

~~~text
UUID text
   |
   v
parse per chosen standard
   |
   v
canonical 16 bytes
   |
   v
store in DBMS
   |
   v
read 16 bytes
   |
   v
format back to UUID text
   |
   v
must equal original UUID
~~~

### 7.4. Index Locality and UUID Versions

Random UUIDv4 spreads keys uniformly across the index space. Used as a clustered primary key or B-tree insert key, this can increase page splits and scatter pages compared to sequential IDs.

Options:

- `BIGINT` identity/sequence if only sequential internal IDs are needed;
- UUIDv7 or time-ordered variants if distributed IDs with better locality are needed;
- UUIDv4 if autonomous generation is required and index scatter is acceptable;
- An internal sequential surrogate key paired with a public UUID if workloads need both properties.

This is a workload trade-off with no universal winner. Benchmark with realistic table sizes, insert patterns, indexes, and target DBMSs.

## 8. Empty Strings and NULL: The Most Critical Difference

### 8.1. PostgreSQL, MySQL, SQL Server, and SQLite Distinguish Empty Strings From NULL

Example:

~~~sql
INSERT INTO sample_text (value)
VALUES (''), (NULL);
~~~

In these engines, the two values mean different things:

- `''`: a present string value of length 0;
- `NULL`: no value / unknown.

You can observe this directly:

~~~sql
SELECT
    value,
    value IS NULL AS is_null
FROM sample_text;
~~~

A nullable `VARCHAR` column can hold both states.

### 8.2. Oracle Treats Zero-Length Character Strings as NULL

In Oracle Database, a zero-length string assigned to standard character types such as `VARCHAR2` is treated as `NULL`.

Example:

~~~sql
INSERT INTO sample_text (value)
VALUES ('');
~~~

The stored value is treated as `NULL`. Thus Oracle does not preserve the distinction between an "intentional empty string" and `NULL` for ordinary character columns.

This is a major difference during data migration:

- In PostgreSQL, `''` and `NULL` can represent two distinct states.
- Once moved to Oracle, empty strings become `NULL`.
- When migrating back, you cannot tell whether a `NULL` was originally `NULL` or an empty string unless external metadata tracked it.

Never design a portable contract requiring Oracle to distinguish those two states inside a plain `VARCHAR2` column.

### 8.3. Empty String Comparison Table

| DBMS | `''` vs. `NULL` | Notes |
| --- | --- | --- |
| PostgreSQL | Distinct | Empty string is a valid text value |
| MySQL | Distinct | `VARCHAR` can hold empty strings |
| SQL Server | Distinct | `VARCHAR`/`NVARCHAR` can hold empty strings |
| Oracle | Empty string treated as `NULL` | Applies to standard character types like `VARCHAR2` |
| SQLite | Distinct | Empty `TEXT` differs from SQL `NULL` |

### 8.4. Whitespace Strings Are Not Empty Strings

These values:

~~~text
''       -- length 0
' '      -- one space
'   '    -- three spaces
NULL     -- no value
~~~

are all distinct states in engines that keep empty strings separate. Even though Oracle converts `''` to `NULL`, a string containing spaces remains a non-null character string.

If an application wants whitespace-only strings treated as blank, define explicit trimming rules in the app or SQL. Never assume every DBMS trims identically.

### 8.5. CHAR and VARCHAR Differ

`CHAR(n)` is typically fixed-length and may pad values with spaces. `VARCHAR`/`VARCHAR2` is variable-length per DBMS specifications.

For example, a `CHAR(5)` column can pad `'A'` to length 5. Comparisons and length functions may be affected by DBMS padding and collation rules.

When storing canonical UUIDs or codes needing exact matching, consider appropriate variable-length types, explicit collations, and validation instead of picking `CHAR` merely because the display width is fixed.

## 9. SQL NULL: Not an Ordinary Value

### 9.1. NULL Represents Absence or Unknown

`NULL` can represent:

- Data not provided;
- Data unknown;
- Attribute not applicable;
- Value not yet computed;
- Hidden or unsynchronized information.

These meanings are not interchangeable. Overloading `NULL` for too many reasons makes a column ambiguous. Use an explicit status column or state table rather than packing multiple meanings into `NULL`.

### 9.2. Equality Operators Do Not Match NULL

Wrong:

~~~sql
SELECT *
FROM customers
WHERE phone = NULL;
~~~

Right:

~~~sql
SELECT *
FROM customers
WHERE phone IS NULL;
~~~

And:

~~~sql
SELECT *
FROM customers
WHERE phone IS NOT NULL;
~~~

Any standard comparison such as `=`, `<>`, `<`, or `>` against `NULL` yields `UNKNOWN`.

### 9.3. The NOT IN and NULL Trap

Suppose:

~~~sql
SELECT 1
WHERE 5 NOT IN (1, 2, NULL);
~~~

This returns zero rows, because the test is equivalent to:

~~~sql
5 <> 1
AND 5 <> 2
AND 5 <> NULL
~~~

The first two conditions are `TRUE`, the last is `UNKNOWN`, and `TRUE AND TRUE AND UNKNOWN = UNKNOWN`. `WHERE` discards `UNKNOWN`.

Using `NOT IN` with a subquery that can return `NULL` causes rows to vanish unexpectedly.

A safer alternative in many cases is `NOT EXISTS`:

~~~sql
SELECT c.customer_id
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
);
~~~

`NOT EXISTS` tests whether any correlated row exists and avoids the `NOT IN` `NULL` trap. Still, if the relationship has special `NULL` semantics, verify the correlation predicate against business rules.

### 9.4. COALESCE

`COALESCE` returns its first non-NULL argument:

~~~sql
SELECT COALESCE(phone, 'Not provided')
FROM customers;
~~~

Use it for display fallbacks or explicit defaults in calculations:

~~~sql
SELECT COALESCE(discount_amount, 0)
FROM orders;
~~~

Do not replace `NULL` with `0` blindly everywhere. `NULL` can mean something different from `0`; only substitute a fallback when the business contract explicitly treats them as equivalent for that computation.

### 9.5. NULLIF

`NULLIF(a, b)` returns `NULL` if both arguments are equal; otherwise it returns `a`:

~~~sql
SELECT NULLIF(input_text, '');
~~~

In PostgreSQL, MySQL, SQL Server, and SQLite, this normalizes empty strings to `NULL`. In Oracle, empty strings are already `NULL`, so it produces no additional state change.

Be careful using `NULLIF` in division:

~~~sql
SELECT numerator / NULLIF(denominator, 0)
FROM measurements;
~~~

If `denominator` is 0, the expression yields `NULL` instead of a divide-by-zero error (verify numeric type/engine details). The application must still decide what a `NULL` quotient means.

### 9.6. COUNT(*) and COUNT(column)

~~~sql
SELECT
    COUNT(*) AS total_rows,
    COUNT(phone) AS rows_with_phone
FROM customers;
~~~

- `COUNT(*)` counts all rows.
- `COUNT(phone)` skips rows where `phone` is `NULL`.

If `phone` is `''` in PostgreSQL, MySQL, SQL Server, or SQLite, `COUNT(phone)` counts it because an empty string is not `NULL`. In Oracle, empty character strings are `NULL` and are skipped.

This difference silently skews reports during DBMS migrations.

### 9.7. Aggregates Ignore NULLs

Aggregates like `SUM`, `AVG`, `MIN`, and `MAX` normally ignore `NULL` inputs; if no non-NULL values exist, the result is `NULL` (`COUNT` has its own rules).

~~~sql
SELECT
    AVG(score) AS average_score,
    COUNT(score) AS known_scores,
    COUNT(*) AS all_rows
FROM exam_results;
~~~

If no scores exist, `AVG` is `NULL`. Wrapping with `COALESCE(..., 0)` may suit a dashboard UI, yet turns "no data available" into "average score is 0."

## 10. NULL-Safe Comparisons Across DBMSs

When comparing two nullable columns, you often want to know whether they **differ including NULL state**.

### 10.1. PostgreSQL: IS DISTINCT FROM

~~~sql
SELECT
    NULL::TEXT IS DISTINCT FROM NULL::TEXT AS same_nulls,
    NULL::TEXT IS DISTINCT FROM 'x' AS null_vs_value,
    'x' IS DISTINCT FROM 'x' AS same_values;
~~~

Results are `FALSE`, `TRUE`, `FALSE`.

`IS DISTINCT FROM` and `IS NOT DISTINCT FROM` treat two `NULL`s as equal in a null-safe comparison.

### 10.2. MySQL: The <=> Operator

MySQL provides null-safe equality:

~~~sql
SELECT
    NULL <=> NULL AS same_nulls,
    NULL <=> 'x' AS null_vs_value,
    'x' <=> 'x' AS same_values;
~~~

`<=>` returns `1` if both operands are equal or both are `NULL`, otherwise `0`. Negate it when checking for inequality.

### 10.3. SQL Server: IS [NOT] DISTINCT FROM

SQL Server 2022 and later support:

~~~sql
SELECT
    CASE
        WHEN NULL IS NOT DISTINCT FROM NULL THEN 1
        ELSE 0
    END AS same_nulls;
~~~

On older versions, use explicit conditions or compatible comparison logic. Never introduce new syntax into an application that still supports older SQL Server releases without checking compatibility.

### 10.4. SQLite: IS and IS NOT

SQLite supports `IS` and `IS NOT` with null-safe equality semantics:

~~~sql
SELECT
    NULL IS NULL,
    NULL IS NOT 'x',
    'x' IS 'x';
~~~

Use these for null-safe checks in SQLite. Never copy MySQL's `<=>` syntax into SQLite.

### 10.5. Oracle: Explicit Predicates or DECODE

Oracle can use `DECODE`, which treats two `NULL`s as equivalent:

~~~sql
SELECT
    DECODE(a, b, 0, 1) AS is_distinct
FROM sample_values;
~~~

Or write explicit predicates, which are more portable:

~~~sql
WHERE
    (a <> b)
    OR (a IS NULL AND b IS NOT NULL)
    OR (a IS NOT NULL AND b IS NULL)
~~~

Check the data types, implicit conversions, and collations of both expressions to prevent unwanted type coercion.

## 11. UNIQUE, NULL, and Empty Strings

### 11.1. UNIQUE Does Not Imply NOT NULL

A `UNIQUE` constraint prevents duplicate values per DBMS rules, yet normally does not forbid `NULL`. If a column must always have a value, add `NOT NULL`.

~~~sql
CREATE TABLE users (
    user_id BIGINT PRIMARY KEY,
    email VARCHAR(255) UNIQUE
);
~~~

This still permits `email` to be `NULL` if nullable. How many `NULL`s a unique key allows varies by DBMS.

### 11.2. Differences in NULL Handling Under UNIQUE

Common behaviors:

| DBMS | UNIQUE on a Single Nullable Column |
| --- | --- |
| PostgreSQL | Allows multiple `NULL`s by default; supports `NULLS NOT DISTINCT` in newer versions to treat `NULL`s as duplicates |
| MySQL | Typically allows multiple `NULL`s in a unique index |
| SQL Server | Single-column unique index/constraint normally allows only one `NULL`; use a filtered unique index to allow multiple `NULL`s |
| Oracle | Unique constraints normally allow multiple `NULL`s under Oracle `NULL` rules; composite keys have specific rules |
| SQLite | Allows multiple `NULL`s in `UNIQUE` |

In PostgreSQL, you can declare:

~~~sql
CREATE TABLE contact_points (
    contact_id BIGINT PRIMARY KEY,
    external_code TEXT UNIQUE NULLS NOT DISTINCT
);
~~~

`NULLS NOT DISTINCT` arrived in PostgreSQL 15. For older versions, design an alternative constraint or partial unique index.

In SQL Server, a filtered index pattern:

~~~sql
CREATE UNIQUE INDEX ux_users_email_not_null
ON dbo.users(email)
WHERE email IS NOT NULL;
~~~

This enforces uniqueness on non-NULL emails while permitting multiple `NULL` rows. Choose the right index/constraint for your version and requirements.

### 11.3. Empty Strings and UNIQUE

In DBMSs that distinguish empty strings from `NULL`, a `UNIQUE` index on a text column allows only a single `''` value because empty strings equal each other; multiple `NULL`s are handled separately.

In Oracle, `''` is treated as `NULL`, so `NULL` uniqueness rules apply instead of treating `''` as a distinct value.

This explains why migrating from PostgreSQL/MySQL to Oracle can alter how many rows are accepted when `email` or `external_code` contains empty strings.

### 11.4. Composite Unique Keys and NULLs

Example:

~~~sql
UNIQUE (tenant_id, external_code)
~~~

Handling multiple `NULL`s inside composite unique keys can be subtler than single-column unique constraints and varies across DBMSs. Do not rely solely on summary tables; test the exact key structure, nullable column combinations, and target DBMS version.

## 12. DEFAULT, CHECK, and Nullable Data

### 12.1. DEFAULT Does Not Replace NOT NULL

~~~sql
is_enabled BOOLEAN DEFAULT FALSE
~~~

If an `INSERT` omits the column, `DEFAULT` applies. If an `INSERT` explicitly passes `NULL`, a nullable column still stores `NULL`.

To guarantee `TRUE`/`FALSE`:

~~~sql
is_enabled BOOLEAN NOT NULL DEFAULT FALSE
~~~

On DBMSs without native `BOOLEAN`, use the corresponding type and constraints.

### 12.2. CHECK Does Not Automatically Forbid NULL

~~~sql
CHECK (is_enabled IN (0, 1))
~~~

With `NULL`, the expression evaluates to `UNKNOWN`. `CHECK` rejects only `FALSE`, so `NULL` slips through. Combine with `NOT NULL` if `NULL` must be disallowed.

### 12.3. Normalizing Empty Strings

If business logic treats empty strings and `NULL` identically, normalize inputs:

~~~sql
INSERT INTO contacts (phone)
VALUES (NULLIF(?, ''));
~~~

In PostgreSQL, MySQL, SQL Server, and SQLite, `''` becomes `NULL`. In Oracle, empty strings are already `NULL`.

To strip whitespace as well:

~~~sql
NULLIF(TRIM(?), '')
~~~

Basic `TRIM` syntax is widespread, though Unicode whitespace and collation rules can differ. Standardize normalization in a single layer when data arrives from multiple clients.

### 12.4. Do Not Normalize When Two States Mean Different Things

For example, `nickname`:

- `NULL`: the user has not set a nickname;
- `''`: the user intentionally cleared or set an empty nickname.

If the product contract forbids empty nicknames, validation should reject `''`. If the system distinguishes the two states, never silently erase that distinction with `NULLIF`.

## 13. String Concatenation with NULL

String concatenation is one of the easiest places for cross-DBMS differences to corrupt output.

### 13.1. PostgreSQL

The `||` operator propagates `NULL`:

~~~sql
SELECT 'Hello ' || NULL;
~~~

returns SQL `NULL`.

The `concat` function skips `NULL` arguments:

~~~sql
SELECT concat('Hello ', NULL, 'World');
~~~

returns `Hello World`.

Never assume the operator and the function share identical rules.

### 13.2. MySQL

`CONCAT` returns `NULL` if any argument is `NULL`:

~~~sql
SELECT CONCAT('Hello ', NULL, 'World');
~~~

returns `NULL`.

`CONCAT_WS(separator, ...)` skips `NULL` arguments after the separator:

~~~sql
SELECT CONCAT_WS(' ', 'An', NULL, 'Nguyen');
~~~

returns `An Nguyen`. A `NULL` separator has its own rules and can turn the whole result `NULL`.

### 13.3. SQL Server

SQL Server uses `+` for concatenation, governed by `CONCAT_NULL_YIELDS_NULL` (always `ON` starting in SQL Server 2017). The `CONCAT` function treats `NULL` as an empty string:

~~~sql
SELECT CONCAT('Hello ', NULL, 'World');
~~~

returns `Hello World`.

When supporting older versions, check session settings and dialects rather than assuming `+` always shares the same semantics.

### 13.4. Oracle

Oracle uses `||` to concatenate strings. Under Oracle's empty-string/NULL rules, concatenation behaves differently from PostgreSQL: a `NULL` operand is generally treated like an empty string during concatenation unless both operands are `NULL`.

~~~sql
SELECT 'Hello ' || NULL || 'World'
FROM dual;
~~~

This returns `Hello World` in Oracle.

Do not conclude from this result that Oracle distinguishes empty strings from `NULL`; it is a direct consequence of Oracle treating empty strings as `NULL`.

### 13.5. SQLite

SQLite's `||` operator returns `NULL` if any operand is `NULL`:

~~~sql
SELECT 'Hello ' || NULL || 'World';
~~~

returns `NULL`.

### 13.6. Writing Portably with COALESCE

If the contract treats `NULL` as an empty string during concatenation:

~~~sql
SELECT
    COALESCE(first_name, '')
    || ' '
    || COALESCE(last_name, '')
FROM people;
~~~

Adjust the concatenation operator per DBMS if `||` is not supported identically. SQL Server can use `CONCAT` or `+` with `COALESCE`; MySQL can use `CONCAT` with `COALESCE`.

Before replacing `NULL` with `''`, confirm whether that matches business semantics. If `NULL` means "name unknown," the UI may require an explicit placeholder instead.

## 14. Boolean, UUID, and NULL in Java/JDBC

### 14.1. Primitive boolean vs. Wrapper Boolean

Java provides:

- `boolean`: only `true` or `false`;
- `Boolean`: `true`, `false`, or `null`.

If a SQL Boolean/bit column is nullable, use `Boolean` to preserve all three states:

~~~java
Boolean enabled = resultSet.getObject("is_enabled", Boolean.class);
~~~

Verify driver support for that mapping. When using primitives:

~~~java
boolean enabled = resultSet.getBoolean("is_enabled");
boolean wasNull = resultSet.wasNull();
~~~

`getBoolean` returns `false` for SQL `NULL`, so call `wasNull()` immediately after the getter to distinguish an actual `false` from `null`.

Across SQL Server `BIT`, MySQL `TINYINT(1)`, Oracle `NUMBER(1)`, and SQLite `INTEGER`, drivers may map values differently. A clean approach is reading the underlying numeric/column type and converting explicitly per contract.

### 14.2. UUIDs in Java

Java provides `java.util.UUID`:

~~~java
UUID id = UUID.randomUUID();
String canonical = id.toString();
UUID parsed = UUID.fromString(canonical);
~~~

`UUID.randomUUID()` produces UUIDv4. If the application needs UUIDv7 or another version, use an appropriate library/API and verify the spec—never assume `randomUUID()` generates v7.

### 14.3. JDBC UUID Mapping

The PostgreSQL JDBC driver commonly supports `setObject` with `java.util.UUID` for `UUID` columns:

~~~java
UUID id = UUID.randomUUID();

try (PreparedStatement statement =
         connection.prepareStatement(
             "INSERT INTO documents(document_id, title) VALUES (?, ?)"
         )) {
    statement.setObject(1, id);
    statement.setString(2, "Example");
    statement.executeUpdate();
}
~~~

Reading:

~~~java
UUID id = resultSet.getObject("document_id", UUID.class);
~~~

Verify this mapping per driver and version. On DBMSs storing UUIDs as `CHAR(36)`, `BINARY(16)`, `RAW(16)`, or `UNIQUEIDENTIFIER`, you may need `setString`, `setBytes`, or custom mapping.

### 14.4. setString With Empty Strings Is Not Fully Portable

~~~java
statement.setString(1, "");
~~~

On PostgreSQL, MySQL, SQL Server, and SQLite, this stores an actual empty string. On Oracle `VARCHAR2`, `""` is treated as `NULL`.

If portability is required, pick one of these contracts:

- Empty strings are valid and distinct from `NULL`: Oracle `VARCHAR2` cannot satisfy this directly;
- Empty strings normalize to `NULL`: normalize before binding or adopt Oracle semantics;
- Distinction is required: add an explicit status/flag column or alternative representation instead of relying on empty `VARCHAR2`.

### 14.5. setNull and SQL Types

When binding SQL `NULL`, specify the SQL type:

~~~java
statement.setNull(1, Types.VARCHAR);
statement.setNull(2, Types.BOOLEAN);
statement.setNull(3, Types.BINARY);
~~~

Not all DBMSs support every SQL type identically; `Types.BOOLEAN` may fail on drivers or engines lacking a SQL Boolean type. In cross-database code, pass the actual dialect-specific SQL type or use `setObject(index, null, sqlType)` with the matching type.

### 14.6. NULL in Optional

Avoid using `Optional<Boolean>` automatically for every nullable DTO field, though it can clarify "present/absent" in internal APIs. For object mapping, nullable `Boolean` is usually simpler.

For `String`, Java `null` and `""` remain distinct. Never silently call `trim()` and turn empty strings into `null` unless the contract requires it.

## 15. Cross-Database Schema Design

### 15.1. Define a Canonical Contract

Before writing DDL for multiple DBMSs, define:

**Logical flags**

- Are there only two states, or also an unknown state?
- If unknown exists, what does it mean?
- What is the default value?
- Is `NULL` permitted?

**Identifiers**

- Which UUID version?
- Generated by the database or by the service?
- Stored as text or 16 bytes?
- Does the API return canonical lowercase with hyphens or another format?
- Is chronological ordering required?

**Strings**

- Is an empty string valid?
- Does an empty string mean "not provided"?
- Is whitespace trimmed?
- What are the case-sensitivity and collation rules?

**NULL**

- Does `NULL` mean unknown, not applicable, or not yet entered?
- Does a unique key permit multiple `NULL`s?
- Does the API return `null`, omit the key, or use a fallback?
- How do aggregates and string concatenation treat `NULL`?

### 15.2. A Portable Schema Representation

When targeting maximum portability across many DBMSs, consider:

- Boolean: `SMALLINT`/`TINYINT`/`NUMBER(1)`/`BIT` with `CHECK (col IN (0, 1))` and `NOT NULL` for two-state flags;
- UUID: canonical ASCII `CHAR(36)` or `BINARY(16)`/`RAW(16)` with an explicit byte-order contract;
- Optional text: `VARCHAR` with clear normalization rules; do not rely on empty strings differing from `NULL` on Oracle;
- `NULL`: follow standard SQL semantics and test with `IS NULL`/`IS NOT NULL`.

Neutral logical pseudocode:

~~~sql
-- Pseudocode DDL: substitute types/identity per DBMS.
CREATE TABLE integration_record (
    record_id       /* UUID representation */ NOT NULL,
    is_active       /* 0/1 representation */ NOT NULL,
    external_code   VARCHAR(100) NULL,
    CONSTRAINT chk_is_active CHECK (is_active IN (0, 1))
);
~~~

This is **pseudocode**, not a DDL script runnable verbatim everywhere. Pick concrete column types from the comparison tables above.

### 15.3. Never Sacrifice Semantics Just for Shared Syntax

A schema can execute cleanly across every DBMS yet still corrupt or lose data if it:

- Uses `NUMBER`/`TINYINT` for Booleans without constraining `0`/`1`;
- Stores UUID text without normalizing casing and hyphens;
- Collapses empty strings into `NULL` when business logic distinguishes them;
- Overloads `NULL` for both "unknown" and "not applicable";
- Relies on `UNIQUE` to forbid `NULL`s identically across all DBMSs;
- Uses concatenation without normalizing `NULL` handling.

True portability means **identical data contracts and behavior**, not just identical SQL syntax.

## 16. Data Migration Between DBMSs

### 16.1. Inventory Data Before Migrating

Before migration, measure existing value distributions:

~~~sql
SELECT
    COUNT(*) AS total_rows,
    SUM(CASE WHEN external_code IS NULL THEN 1 ELSE 0 END) AS null_count,
    SUM(CASE WHEN external_code = '' THEN 1 ELSE 0 END) AS empty_count
FROM integration_record;
~~~

This query works on DBMSs that distinguish empty strings from `NULL`. On Oracle, `external_code = ''` does not isolate empty strings because empty strings are already `NULL`; capture source counts **before losing the distinction**.

For 0/1 Booleans:

~~~sql
SELECT is_active, COUNT(*)
FROM integration_record
GROUP BY is_active;
~~~

Check for out-of-range values if the source column allowed them, such as MySQL `TINYINT`:

~~~sql
SELECT COUNT(*)
FROM integration_record
WHERE is_active NOT IN (0, 1)
   OR is_active IS NULL;
~~~

If `NULL` is valid, report `NULL` counts separately rather than lumping them into invalid values.

### 16.2. Normalizing UUIDs

If the source stores UUID text:

- Trim whitespace per agreed rules;
- Normalize to lowercase canonical format;
- Validate exact 36-character format and hyphen positions;
- Parse into UUID objects in the application or DBMS;
- Detect duplicates before creating primary keys;
- Verify round-trip fidelity after converting to binary or native types.

Never check length 36 alone—arbitrary 36-character strings are not valid UUIDs.

### 16.3. Empty Strings Turned Into NULL Cannot Be Recovered Automatically

Once data is written into Oracle `VARCHAR2`, `''` becomes `NULL`. Later exporting to CSV or migrating to PostgreSQL, you cannot tell whether a given `NULL` started out as `NULL` or `''` without extra audit metadata.

If the distinction matters, preserve source metadata prior to writing into Oracle, for example:

~~~text
external_code_value = NULL
external_code_was_empty = TRUE/FALSE
~~~

Or use a dedicated status column aligned with your schema and integration contract.

### 16.4. Migrating Booleans

Suppose a MySQL `TINYINT` source holds `0`, `1`, `2`, `-1` because no `CHECK` existed. Before migrating to PostgreSQL `BOOLEAN`, decide how to map each value:

| Source Value | Possible Handling |
| ---: | --- |
| `0` | `FALSE` |
| `1` | `TRUE` |
| `NULL` | `NULL` if permitted by contract |
| `2` or `-1` | Reject, fix dirty data, or map per business rule |

Never convert every nonzero value to `TRUE` automatically unless that is a confirmed source contract.

### 16.5. Migrating UUID Versions

If the application only needs arbitrary unique UUIDs, v4 suffices. If downstream consumers depend on UUIDv7's approximate time ordering, replacing them with UUIDv4 during migration breaks that contract. Version is part of the contract whenever downstream systems depend on it.

## 17. JSON and APIs: NULL, Missing, Empty String, and False

JSON distinguishes these representations explicitly:

~~~json
{
  "enabled": false,
  "externalCode": "",
  "phone": null,
  "tags": []
}
~~~

These states are all distinct:

- `enabled: false`: Boolean false;
- `externalCode: ""`: empty string;
- `phone: null`: key present with JSON `null`;
- `tags: []`: empty array with 0 elements.

Document:

~~~json
{}
~~~

contains none of those four keys. A missing key differs from a key whose value is `null`.

### 17.1. SQL NULL During JSON Serialization

SQL JSON builders differ in their default `NULL` policies:

- PostgreSQL `jsonb_build_object` typically keeps the key with a JSON `null` when the SQL value is `NULL`;
- SQL Server `FOR JSON PATH` omits `NULL` properties by default unless `INCLUDE_NULL_VALUES` is specified;
- Oracle SQL/JSON offers options like `NULL ON NULL` and `ABSENT ON NULL` depending on function and version;
- MySQL and SQLite follow their own JSON builder rules.

Thus the exact same SQL row can serialize to different JSON shapes across DBMSs unless the `NULL` policy is configured explicitly.

### 17.2. JSON Booleans Are Not JSON Numbers

JSON has dedicated `true`/`false` literals:

~~~json
{"enabled": true}
~~~

This differs from:

~~~json
{"enabled": 1}
~~~

Even when MySQL, SQL Server, or SQLite stores Booleans numerically, the serialization layer should emit JSON Booleans if the API defines a Boolean field. Never force clients to guess whether `1` means `true` or a status code.

### 17.3. UUIDs in JSON Are Typically Strings

UUIDs are not a distinct JSON scalar type. Serialize them as canonical strings:

~~~json
{"id": "550e8400-e29b-41d4-a716-446655440000"}
~~~

Enforce canonical format and validate UUIDs when parsing requests. Never encode a UUID as a 128-bit JSON number, as JSON parsers and runtimes like JavaScript cannot represent arbitrary 128-bit integers accurately.

## 18. Cross-Database Querying and Testing

### 18.1. Minimum Test Matrix

| Test Case | Boolean | UUID | Text | NULL |
| --- | --- | --- | --- | --- |
| Normal value | `TRUE`/`1` | Valid UUID | `"abc"` | Non-NULL |
| False/negative case | `FALSE`/`0` | Another UUID | `"x"` | — |
| Empty value | — | N/A | `''` | — |
| Whitespace only | — | — | `' '` | — |
| NULL | `NULL` if nullable | `NULL` if nullable | `NULL` | `IS NULL` |
| Duplicate | Same state | Same UUID | Same string | Unique semantics |
| Invalid | `2`/`-1` for int mapping | Malformed UUID | Encoding/length | — |

Run this matrix against the exact production DBMS versions and drivers, not just an in-memory mock database.

### 18.2. Testing Three-State Booleans

Create test rows with `TRUE`, `FALSE`, and `NULL`. Verify:

- `WHERE column` keeps only `TRUE`;
- `IS FALSE` keeps only `FALSE`;
- `IS NULL` keeps only unknown;
- `NOT column` does not match `NULL` in `WHERE`;
- `CHECK` and `NOT NULL` behave as designed.

### 18.3. Testing UUID Round-Trips

1. Construct a fixed test UUID in the application.
2. Write it to the DBMS.
3. Read it back via JDBC.
4. Serialize to canonical text.
5. Verify UUID equality.
6. Run across every database and driver in the matrix.

For binary storage, verify the raw byte sequence as well, not just the final formatted string.

### 18.4. Testing Empty Strings

Insert three inputs:

~~~text
NULL
''
' '
~~~

Read them back after `INSERT` and verify on each DBMS. Oracle will not keep `''` distinct from `NULL` in `VARCHAR2`; tests should document that limit explicitly so the application never relies on an unrepresentable state.

### 18.5. Testing Nullable Unique Columns

Test inserting two rows with matching emails, two `NULL` emails, and two empty-string emails. Record the exact target DBMS behavior. Never extrapolate from PostgreSQL results that SQL Server or Oracle will accept the exact same rows.

## 19. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Declaring `BOOLEAN` on every DBMS | DDL fails on some engines | Pick types per DBMS/version |
| Using `TINYINT` as Boolean without `CHECK` | Values like `2` or `-1` sneak in | Add `CHECK` 0/1 and validation |
| Treating SQL Server `BIT` as having `TRUE` literal | T-SQL syntax error | Use `1`/`0` |
| Assuming all Oracle versions have SQL `BOOLEAN` | Incompatible DDL | Verify version; use `NUMBER(1)`/`CHAR(1)` if needed |
| Mapping nullable Boolean to Java primitive | `NULL` silently becomes `false` | Use `Boolean` wrapper or `wasNull()` |
| Assuming SQLite has a `BOOLEAN` storage class | Misunderstands storage | Use `INTEGER` convention + `CHECK` |
| Treating UUIDs as arbitrary strings | Malformed IDs, duplicates | Parse and validate UUIDs |
| Assuming MySQL `UUID()` creates v4 | Breaks version contract | Specify generator and version explicitly |
| Treating `SYS_GUID` as RFC UUID without checking | Wrong format/version | Check Oracle semantics; generate RFC UUIDs if required |
| Storing binary UUIDs without agreeing on byte order | Different systems read different IDs | Define canonical byte contract and test vectors |
| Using UUIDv4 as clustered PK while ignoring locality | Index scatter / page splits | Benchmark; consider v7 or sequential keys |
| Using UUIDs as authorization tokens | Leaked IDs grant unauthorized access | Always enforce authorization |
| Assuming `''` always differs from `NULL` | Data loss when moving to Oracle | Define empty-string contract |
| Treating whitespace strings as empty strings | Inconsistent normalization | Trim explicitly per rules |
| Using `= NULL` | Matches no rows | Use `IS NULL` |
| Using `NOT IN` with subqueries containing `NULL` | Results vanish due to `UNKNOWN` | Use `NOT EXISTS` or filter out `NULL` |
| Thinking `CHECK` forbids `NULL` | `NULL` slips through | Add `NOT NULL` |
| Thinking `DEFAULT` replaces `NOT NULL` | Explicit `NULL` inserts stay `NULL` | Combine `DEFAULT` and `NOT NULL` |
| Using `UNIQUE` to forbid multiple empty/null states identically | `NULL` rules differ across engines | Test unique semantics and exact indexes |
| Concatenating strings without handling `NULL` | Output differs across DBMSs | Use `COALESCE`/`CONCAT` per contract |
| Assuming `COUNT(column)` handles empty strings identically | Skewed counts on Oracle | Verify empty-string semantics |
| Serializing SQL `NULL` to JSON assuming one default | Inconsistent `null` vs. omitted keys | Configure JSON `NULL` policy explicitly |
| Encoding UUIDs as JSON numbers | Precision loss | Serialize UUIDs as strings |
| Relying on implicit casts | Breaks on driver/version upgrades | Bind and cast explicitly |

## 20. Practice Exercises with Answers

### Exercise 1 — Three-State Boolean

A PostgreSQL column `is_active BOOLEAN` allows `NULL`. What SQL logical values can it produce?

**Answer:** `TRUE`, `FALSE`, and `UNKNOWN` (SQL `NULL`). If business logic only needs two states, add `NOT NULL` and `DEFAULT`.

### Exercise 2 — MySQL Boolean Type

How does MySQL store `BOOLEAN`?

**Answer:** As a `TINYINT(1)` alias. `TRUE`/`FALSE` map to `1`/`0`; if only `0`/`1` should be permitted, add a `CHECK` constraint on MySQL versions that enforce `CHECK`.

### Exercise 3 — SQL Server

Which type is commonly used for Boolean flags in SQL Server?

**Answer:** `BIT`, which stores `0`, `1`, and `NULL` if nullable.

### Exercise 4 — Legacy Oracle

Why might DDL with a `BOOLEAN` column fail on older Oracle releases?

**Answer:** SQL `BOOLEAN` columns were only introduced in newer Oracle releases such as 23c; older versions typically use `NUMBER(1)` or `CHAR(1)` with a `CHECK` constraint.

### Exercise 5 — SQLite

How are Booleans typically stored in standard SQLite?

**Answer:** Using an `INTEGER` `1`/`0` convention; SQLite has no separate Boolean storage class. `CHECK` helps constrain the domain.

### Exercise 6 — WHERE with Nullable Boolean

In PostgreSQL, does `WHERE is_active` keep `NULL` rows?

**Answer:** No. `UNKNOWN` predicates are filtered out by `WHERE`; only `TRUE` rows are kept.

### Exercise 7 — Selecting FALSE and NULL

Write a PostgreSQL condition matching both `FALSE` and `NULL`.

**Answer:**

~~~sql
WHERE is_active IS NOT TRUE
~~~

If only confirmed `FALSE` rows are wanted, use `IS FALSE`.

### Exercise 8 — CHECK and NULL

Does `CHECK (is_active IN (0,1))` forbid `NULL` by itself?

**Answer:** No. `UNKNOWN` from `NULL` is normally not rejected by `CHECK`. Add `NOT NULL` if `NULL` is disallowed.

### Exercise 9 — UUID Length

How many characters are in canonical UUID text, including hyphens?

**Answer:** 36 characters: 32 hex digits and 4 hyphens in `8-4-4-4-12` groups.

### Exercise 10 — UUIDv4

Which UUID version does `UUID.randomUUID()` in Java generate?

**Answer:** UUIDv4, based on random values per the Java implementation.

### Exercise 11 — UUIDv7

What advantage does UUIDv7 offer over UUIDv4 in certain indexed workloads?

**Answer:** Its timestamp prefix keeps generated IDs roughly ordered by creation time, improving index locality. It does not guarantee strict global ordering.

### Exercise 12 — PostgreSQL UUID

Which column type stores native UUIDs in PostgreSQL?

**Answer:** `UUID`. Modern PostgreSQL versions provide `gen_random_uuid()` to generate UUIDv4.

### Exercise 13 — MySQL UUID Storage

What are the two common ways to store UUIDs in MySQL?

**Answer:** `CHAR(36)` and `BINARY(16)`. Binary is more compact, yet requires consistent byte-order and conversion functions.

### Exercise 14 — SQL Server UUID

Which SQL Server type stores GUIDs?

**Answer:** `UNIQUEIDENTIFIER`. `NEWID()` generates a GUID; `NEWSEQUENTIALID()` is allowed only inside `DEFAULT` constraints.

### Exercise 15 — Oracle SYS_GUID

Can you assume `SYS_GUID()` always returns an RFC v4 UUID?

**Answer:** No. It returns a 16-byte `RAW` global unique identifier generated by Oracle's mechanism, not necessarily a specific RFC UUID version.

### Exercise 16 — Empty Strings in Oracle

How is `''` handled in Oracle `VARCHAR2`?

**Answer:** As `NULL`. A standard `VARCHAR2` column cannot keep `''` and `NULL` as two separate states.

### Exercise 17 — Empty Strings in PostgreSQL

Does PostgreSQL distinguish `''` from `NULL`?

**Answer:** Yes. `''` is a zero-length string; `NULL` means missing/unknown.

### Exercise 18 — Whitespace Strings

Is `' '` identical to `''`?

**Answer:** No. The first string contains a space character. If business logic treats whitespace-only strings as empty, trim and normalize explicitly.

### Exercise 19 — Comparing NULL

Why is `WHERE phone = NULL` wrong?

**Answer:** Comparing with `NULL` yields `UNKNOWN`. Use `WHERE phone IS NULL`.

### Exercise 20 — NOT IN and NULL

Why does `5 NOT IN (1,2,NULL)` fail to return `TRUE`?

**Answer:** It expands to an `AND` of inequalities; `5 <> NULL` evaluates to `UNKNOWN`, making the entire expression `UNKNOWN`. Use `NOT EXISTS` or exclude `NULL` in the subquery when appropriate.

### Exercise 21 — COUNT on Empty Strings

A column contains one `''` row and one `NULL` row. How does `COUNT(column)` differ between PostgreSQL and Oracle?

**Answer:** PostgreSQL counts the empty string and skips `NULL`, returning 1. Oracle treats `''` as `NULL`, skipping both and returning 0.

### Exercise 22 — DEFAULT and NULL

A column has `DEFAULT FALSE`, yet an `INSERT` explicitly passes `NULL`. Does `DEFAULT` replace `NULL` with `FALSE`?

**Answer:** No. `DEFAULT` normally applies when the column is omitted or `DEFAULT` is specified; an explicit `NULL` remains `NULL` if nullable. Add `NOT NULL` if `NULL` is disallowed.

### Exercise 23 — MySQL String Concatenation

What does `CONCAT('A', NULL, 'B')` return in MySQL?

**Answer:** `NULL`. `CONCAT_WS` skips `NULL` arguments after the separator; pick the function matching your contract.

### Exercise 24 — Nullable UNIQUE Columns

Can you assume every DBMS permits multiple `NULL`s in a `UNIQUE` constraint?

**Answer:** No. PostgreSQL, MySQL, and SQLite generally allow multiple `NULL`s in a unique index; SQL Server single-column unique indexes normally allow only one `NULL`; Oracle has its own rules. Test the exact DBMS/version and composite key behavior.

### Exercise 25 — Java Booleans

A nullable SQL `BIT`/`BOOLEAN` column requires three-state mapping. Should you use Java `boolean` or `Boolean`?

**Answer:** The `Boolean` wrapper, which holds `true`, `false`, and `null`. If using primitive `getBoolean`, call `wasNull()` immediately after the getter.

### Exercise 26 — Empty String Migration

After migrating Oracle `VARCHAR2` data to PostgreSQL, can you tell whether a `NULL` used to be an empty string or `NULL`?

**Answer:** Not unless external metadata preserved that distinction. Oracle already collapsed empty strings into `NULL`. Preserve that state before migrating if it matters.

### Exercise 27 — UUIDs in JSON

Should UUIDs be serialized as JSON numbers or strings?

**Answer:** Typically canonical strings. JSON numbers and runtimes like JavaScript cannot represent arbitrary 128-bit integers accurately.

### Exercise 28 — Normalizing Source Booleans

A MySQL `TINYINT` column contains `0`, `1`, `2`, and `NULL`. When migrating to PostgreSQL `BOOLEAN`, should every nonzero number become `TRUE`?

**Answer:** Only if the confirmed business contract defines nonzero values that way. Otherwise, inventory and handle `2` and out-of-range values explicitly rather than silently losing information.

## 21. Design and Migration Checklist

Before shipping a cross-database schema, confirm:

1. **Boolean semantics:** two states or three states?
2. **Nullability:** does `NULL` carry a specific business meaning?
3. **Defaults:** is `DEFAULT` paired properly with `NOT NULL`?
4. **Boolean representation:** `BOOLEAN`, `BIT`, `TINYINT`, `NUMBER(1)`, or `INTEGER`?
5. **Constraints:** is the `0`/`1` or `'Y'`/`'N'` domain enforced?
6. **Oracle version:** is SQL `BOOLEAN` genuinely supported in the target environment?
7. **UUID version:** v4, v7, or another deterministic/time-based version?
8. **UUID generation:** generated by the DBMS or by the service?
9. **UUID storage:** native `UUID`, `CHAR(36)`, `BINARY(16)`, or `RAW(16)`?
10. **Byte order:** do all apps and DBMSs follow the exact same convention?
11. **UUID format:** are lowercase, hyphens, and canonical text standardized?
12. **Empty strings:** are they distinguished from `NULL`?
13. **Whitespace:** is trimming and normalization defined?
14. **NULL comparisons:** using `IS NULL`/`IS NOT NULL` and avoiding `= NULL`?
15. **Three-valued logic:** do `WHERE`/`NOT`/`AND`/`OR` conditions handle `UNKNOWN`?
16. **NOT IN:** could any subquery return `NULL`?
17. **UNIQUE:** are `NULL` and empty-string uniqueness rules tested on the target DBMS?
18. **CHECK:** is everyone clear that `CHECK` does not forbid `NULL`?
19. **Concatenation:** does `NULL` turn concatenated strings into `NULL`?
20. **Aggregates:** does `COUNT(column)` skip empty strings/`NULL` per contract?
21. **JDBC:** are Boolean/UUID/NULL mappings verified with the real driver?
22. **JSON/API:** are `false`, `null`, missing keys, empty strings, and empty arrays kept distinct?
23. **Migration:** have data distributions been audited and potential losses identified beforehand?
24. **Integration tests:** is there a test matrix across every target DBMS and version?
25. **Rollback:** does the migration have backup, validation, and recovery plans?

## 22. Summary

SQL portability is not just about swapping type names. **Booleans, UUIDs, empty strings, and NULLs all carry semantics that directly affect data and application logic**:

- PostgreSQL provides native `BOOLEAN` and `UUID`; MySQL commonly uses `TINYINT` for Booleans and `CHAR(36)`/`BINARY(16)` for UUIDs; SQL Server provides `BIT` and `UNIQUEIDENTIFIER`; legacy Oracle uses `NUMBER(1)`/`CHAR(1)` and `RAW(16)`/`CHAR(36)`; SQLite uses `INTEGER` and `TEXT`/`BLOB`.
- Nullable Booleans follow three-valued logic. `WHERE` keeps only `TRUE`; both `FALSE` and `UNKNOWN` are filtered out.
- UUIDs have multiple versions. Specify version, generation point, storage type, and byte order as part of the schema contract.
- PostgreSQL, MySQL, SQL Server, and SQLite distinguish empty strings from `NULL`; Oracle treats zero-length character strings as `NULL` in ordinary character columns.
- `NULL` cannot be compared with `=`; use `IS NULL`, `IS NOT NULL`, or DBMS-appropriate null-safe comparisons.
- `UNIQUE`, `CHECK`, `DEFAULT`, `COUNT`, and string concatenation each follow distinct rules around `NULL` and empty strings.
- Java's `Boolean` wrapper preserves `null`; UUIDs use `java.util.UUID`; JDBC drivers must be tested against actual column types.
- JSON distinguishes `false`, `null`, `""`, and missing keys; never collapse them into a single state.

**Core principle:** before switching DBMSs, standardize the data contract and verify actual behavior on the exact target version. Having DDL execute without syntax errors is not enough—queries, constraints, JDBC mappings, migrations, and JSON/APIs must preserve the exact same meaning.
