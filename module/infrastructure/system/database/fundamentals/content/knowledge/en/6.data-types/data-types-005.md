# Fixed-Length and Variable-Length Strings

> **Chapter:** Data Types  
> **Scope:** `DATABASE_FUNDAMENTALS` — foundations of database management systems, relational and non-relational models, table structures, keys, integrity constraints, normalization, foundational SQL, transactions, concurrent access, indexes, along with principles for selecting, joining, and operating on data.

## 1. An Application Has Many Kinds of Strings

Suppose a sales system has three fields:

| Field | Example | Business Characteristics |
|---|---|---|
| Country code | `VN`, `US` | By ISO 3166-1 alpha-2 convention, always exactly two letters |
| Customer name | `Nguyễn Minh An`, `Lê` | Length varies across records |
| Delivery note | `Gọi trước khi giao` | Length is hard to predict and can be quite large |

All three are text data, yet they should not necessarily be declared with the same type. Relational database management systems typically provide **fixed-length character strings** and **variable-length character strings**. Familiar type names are `CHAR(n)` and `VARCHAR(n)`; some DBMSs also provide `TEXT` or proprietary string types.

The difference is not just how many bytes are saved. It affects **input limits, blank-padding behavior, comparison semantics, Unicode data, SQL portability, and table design choices**.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish `CHAR(n)`, `VARCHAR(n)`, and `TEXT` by logical semantics and typical behavior.
2. Explain the difference between lengths measured in characters, bytes, and Unicode code units.
3. Identify padding spaces, trailing spaces, empty strings, and `NULL`.
4. Choose suitable types for fixed codes, names, phone numbers, free-form content, and other fields.
5. Write DDL, `INSERT`, `SELECT`, and `CHECK` examples to constrain data while recognizing differences among PostgreSQL, MySQL, SQL Server, and SQLite.

## 2. What Do Fixed Length and Variable Length Mean?

A **fixed-length string** is declared with a fixed number of character positions as defined by the system. For example, `CHAR(5)` expresses a character type with a declared length of 5. In many DBMSs, a shorter value is **right-padded with spaces** to reach the fixed length according to that type's semantics.

A **variable-length string** is declared with a **maximum limit**. For example, `VARCHAR(5)` can hold `'A'`, `'AB'`, or `'ABCDE'` (provided the values are valid for the type and character set), without automatically padding to 5 characters.

Conceptual illustration:

```text
Input value:                   'AB'             (2 characters)

CHAR(5) — logical form:        'AB···'          (3 space-padding slots)
VARCHAR(5) — stored value:     'AB'             (no added spaces)

The · symbol only visualizes spaces; it is not a stored character.
```

**Note:** The diagram illustrates SQL padding semantics. Actual bytes on disk, how a DBMS returns results, when padding spaces are stripped, and comparison behavior can vary by product, type, and configuration. Do not infer universal physical storage rules for every system from this diagram.

| Criterion | `CHAR(n)` | `VARCHAR(n)` |
|---|---|---|
| Declared meaning | Fixed-length string per type definition | Variable-length string with a maximum length cap |
| Input shorter than `n` | Typically right-padded with spaces | Typically preserves input length |
| Input exceeding `n` | Usually errors or follows DBMS conversion rules | Usually errors or follows DBMS/configuration rules |
| Used for | Certain short codes with genuinely fixed length | Names, addresses, titles, variable-length codes |
| Trailing-space comparison | Product-specific semantics | Also influenced by DBMS and collation |
| Storage cost | Implementation-dependent; does not always consume exactly `n` bytes | Depends on content byte length and storage metadata |

SQL standard names are commonly written `CHARACTER(n)` and `CHARACTER VARYING(n)`, while `CHAR(n)` and `VARCHAR(n)` are familiar shorthand forms. Support for `TEXT`, `NVARCHAR`, `NCHAR`, or unbounded length strings varies as extensions/differences across DBMSs.

## 3. Understanding Parameter `n`: Characters or Bytes?

A critical design question is: **In `VARCHAR(20)`, up to 20 of what?**

There is no single answer across all DBMSs:

- **PostgreSQL:** `CHAR(n)` and `VARCHAR(n)` enforce limits in **characters**; `TEXT` requires no declared `n` limit.
- **MySQL:** parameter `M` in `CHAR(M)` and `VARCHAR(M)` represents **characters**, though required byte storage depends on the character set; row-size and byte limits still apply.
- **SQL Server:** parameter `n` in `CHAR(n)`/`VARCHAR(n)` is counted in **bytes**; `NCHAR(n)`/`NVARCHAR(n)` counts **byte-pairs (2-byte UTF-16 code units)**, which do not necessarily equal the characters a user sees.
- **SQLite:** declaring a column as `VARCHAR(20)` typically **does not automatically enforce** a 20-character cap; SQLite uses a flexible type-affinity system and requires explicit constraints when needed.

Thus, a migration using `VARCHAR(20)` on one DBMS may not preserve all rules when moved to another.

### 3.1. Unicode Characters Do Not Always Take One Byte

UTF-8 uses a variable number of bytes per Unicode code point. For example:

| Value | Unicode Code Points in Example | UTF-8 Bytes |
|---|---:|---:|
| `AB` | 2 | 2 |
| `Hà` (`à` in precomposed form) | 2 | 3 |
| `Việt` (precomposed form) | 4 | 6 |

These numbers assume UTF-8 encoded text with precomposed accented letters. Data may also be represented differently: `é` can be a single precomposed code point or `e` plus a combining acute accent. Both look identical in a UI yet differ in code point count and byte count.

In UTF-8 PostgreSQL, you can check:

```sql
SELECT
    char_length('Hà')  AS number_of_characters,
    octet_length('Hà') AS number_of_bytes;
```

Output for this string:

| number_of_characters | number_of_bytes |
|---:|---:|
| 2 | 3 |

`char_length` (alias `character_length`) counts characters under PostgreSQL semantics; `octet_length` counts bytes. Neither function **equals counting perceived visual characters (grapheme clusters)**: a composite emoji, a letter with combining diacritics, or joined characters may look like a single unit to a user while spanning multiple code points.

### 3.2. Do Not Infer Storage Size Directly from Visible Character Count

A `VARCHAR(100)` column does not guarantee each value occupies at most 100 bytes. There are also length headers, internal encodings, compression, alignment, and row/index structures in the DBMS. Conversely, never assume `CHAR(20)` always takes exactly 20 bytes on every engine.

Separate three questions:

1. **Business limit:** how many characters or graphemes may a user enter?
2. **Type limit:** does the DBMS check characters, bytes, or which code units?
3. **Physical footprint:** how many bytes does the actual value occupy in rows, indexes, and backups?

They are related, yet none substitutes for the others.

## 4. `CHAR(n)`: Suitable When Structure Is Truly Fixed

In some domains, length is part of the convention: two-letter country codes, single-character status codes, fixed-format identifiers. In such cases `CHAR(n)` can express design intent, provided you understand the DBMS's padding and comparison rules.

PostgreSQL example:

```sql
CREATE TABLE shipping_regions (
    region_id INTEGER PRIMARY KEY,
    country_code CHAR(2) NOT NULL
);

INSERT INTO shipping_regions (region_id, country_code)
VALUES (1, 'VN'), (2, 'US');
```

Here `country_code` has a declared size of 2 characters. If an application sends `'V'`, `CHAR(2)` does not understand "a country code must be two valid letters": it may space-pad according to PostgreSQL rules. **Declaring the right length does not replace content validation.**

An illustrative structural check constraint in PostgreSQL:

```sql
CREATE TABLE country_codes (
    code CHAR(2) PRIMARY KEY,
    CONSTRAINT country_code_format
        CHECK (code ~ '^[A-Z]{2}$')
);
```

The regular expression requires two uppercase letters A through Z. It verifies **shape**, not whether the code actually belongs to the current ISO list. If business rules require recognized codes only, maintain a lookup table and foreign key or reference validation.

### 4.1. Why Do Trailing Spaces Matter?

The string `'AB'` has two characters. `'AB  '` has four characters, ending with two spaces. On fixed-length types, a DBMS may add padding spaces and ignore them when comparing `CHAR` values.

PostgreSQL is an example where trailing spaces are ignored when comparing two `CHAR(n)` values:

```sql
SELECT
    CAST('AB' AS CHAR(4)) =
    CAST('AB  ' AS CHAR(4)) AS same_char_value;
```

This evaluates to `TRUE` in PostgreSQL. This is specific to **`CHAR` values**; do not infer that all `VARCHAR`/`TEXT` comparisons across all DBMSs behave identically. Collation rules can also affect case, accents, and ordering.

Design implications:

- Never use trailing spaces to distinguish two `CHAR` codes.
- When exporting, casting, or passing over APIs, know which layer keeps or strips padding spaces.
- Unique keys and search predicates reflect type/collation comparison semantics rather than naive byte comparison.
- `TRIM` helps normalize input, yet **never blindly trim every field**: whitespace can carry meaning, especially in free-form text.

### 4.2. `CHAR` Does Not Automatically Make Data "Well-Formatted"

For example, if a tracking code must be exactly 10 uppercase ASCII alphanumeric characters, `CHAR(10)` alone does not guarantee valid characters. Add `CHECK` or application validation:

```sql
-- PostgreSQL example.
CREATE TABLE parcels (
    parcel_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tracking_code VARCHAR(10) NOT NULL UNIQUE,
    CHECK (tracking_code ~ '^[A-Z0-9]{10}$')
);
```

Here `VARCHAR(10)` paired with `CHECK` also clearly communicates **require exactly ten characters with no padding**. Choosing `VARCHAR` for fixed-length codes is reasonable when you want to avoid `CHAR` blank-padding surprises. "Fixed-length data" **does not mandate** using `CHAR`.

## 5. `VARCHAR(n)`: Actual Length Varies

`VARCHAR(n)` fits when a field has variable length yet the business sets a sensible ceiling:

- Display names, titles, product names.
- Customer codes with variable prefixes and digit counts.
- Emails, short paths, labels, order codes.
- Phone numbers in a uniform representation.

PostgreSQL example:

```sql
CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    phone_e164 VARCHAR(16),
    country_code CHAR(2)
);

INSERT INTO customers (full_name, phone_e164, country_code)
VALUES
    ('An', '+84901234567', 'VN'),
    ('Nguyễn Minh An', NULL, 'VN');
```

`'An'` is two characters long while `'Nguyễn Minh An'` is longer. `VARCHAR(120)` does not space-pad to 120 characters like `CHAR(120)`.

**Phone numbers should be stored as strings**, not integers: they can include `+`, leading zeros, and are not arithmetic quantities. If using E.164 format, normalize and validate content separately; `VARCHAR(16)` merely fits a plus sign and up to 15 ASCII digits—it does not guarantee the phone number exists or works.

### 5.1. A Maximum Limit Is Not a Minimum Length Requirement

In PostgreSQL, `VARCHAR(120)` normally allows short values like `'An'`. To ensure a name is non-empty and not purely whitespace, add a constraint:

```sql
CREATE TABLE customer_profiles (
    profile_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    display_name VARCHAR(120) NOT NULL,
    CONSTRAINT display_name_nonblank
        CHECK (char_length(btrim(display_name)) > 0)
);
```

`NOT NULL` only forbids `NULL`; in PostgreSQL it does not forbid `''` (empty string) or `'   '` (spaces only). The `CHECK` above catches both after trimming leading/trailing spaces. Trim behavior and whitespace definitions can differ among DBMSs; if all Unicode whitespace must be forbidden, enforce explicit rules at the application layer or DBMS accordingly.

### 5.2. Why Not Declare `VARCHAR(10000)` on Every Column?

Length limits should carry **meaning for the data**. If a product name is capped at 200 characters, `VARCHAR(200)` helps catch malformed inputs. Setting an arbitrarily huge limit offers no real safeguard, while setting it too short drops valid names or content.

Putting the limit directly in the type is not always the best choice: in PostgreSQL, `TEXT` with `CHECK` can also express business limits. Choose one consistent, maintainable, and testable pattern.

## 6. `TEXT` and Long Strings: Relationship to `VARCHAR`

Many DBMSs offer string types or families for long content:

- **PostgreSQL:** `TEXT` is a variable-length string requiring no declared `n` limit; `VARCHAR` without a length limit is also supported. Practical system size limits still apply.
- **MySQL:** has the `TINYTEXT`, `TEXT`, `MEDIUMTEXT`, and `LONGTEXT` family with differing byte limits; `TEXT` does not mean "unlimited."
- **SQL Server:** typically uses `VARCHAR(MAX)` or `NVARCHAR(MAX)` for long text; legacy `TEXT`/`NTEXT` types are deprecated for new development.
- **SQLite:** `TEXT` is a text storage class; limits are governed mainly by system configuration/quotas and added constraints.

PostgreSQL example:

```sql
CREATE TABLE support_tickets (
    ticket_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    subject VARCHAR(200) NOT NULL,
    description TEXT NOT NULL,
    CONSTRAINT description_nonempty
        CHECK (char_length(description) > 0)
);
```

An issue description can be far longer than a subject line. `TEXT` suits fields without a tight fixed ceiling, yet **that does not mean** the application should accept arbitrary payloads. Enforce API request size limits, storage budgets, search limits, backups, content moderation, and UX considerations.

### 6.1. Is `VARCHAR(n)` Faster Than `TEXT`?

There is no universal rule. In PostgreSQL, `VARCHAR` and `TEXT` generally share similar storage and performance characteristics for identical actual data; the `VARCHAR(n)` cap mainly adds a length check. `CHAR(n)` can even incur blank-padding overhead.

In other DBMSs, `TEXT` may use separate out-of-row storage or follow different indexing, sorting, comparison, and length rules than `VARCHAR`. Base choices on product documentation and workload benchmarks rather than assuming "fixed length is always fastest."

## 7. Key Differences Across DBMSs

String types are one of the most error-prone areas when migrating databases or copying SQL syntax across products.

| DBMS | Common Types | Meaning of Declared Length | What to Watch Out For |
|---|---|---|---|
| PostgreSQL | `CHAR(n)`, `VARCHAR(n)`, `TEXT` | `n` in characters | `CHAR` has blank-padding and special comparison; `TEXT` needs no `n` |
| MySQL | `CHAR(M)`, `VARCHAR(M)`, `TEXT` family | `M` in characters | Character set determines byte count; watch row limits and collation `PAD SPACE`/`NO PAD` |
| SQL Server | `CHAR(n)`, `VARCHAR(n)`, `NCHAR(n)`, `NVARCHAR(n)` | `CHAR`/`VARCHAR`: bytes; `NCHAR`/`NVARCHAR`: 2-byte code units | Pick appropriate Unicode/UTF-8 types; `n` is not automatically visible characters |
| SQLite | `TEXT`; declarations like `VARCHAR(20)` | The number in the type name usually is not enforced | Add `CHECK` or explicit validation to enforce length limits |

### 7.1. PostgreSQL: Clear Value and Type Semantics

```sql
CREATE TABLE pg_example (
    fixed_code CHAR(4),
    short_title VARCHAR(80),
    long_description TEXT
);
```

PostgreSQL supports `CHARACTER(n)`, `CHARACTER VARYING(n)`, and `TEXT`. `CHAR(n)` values are space-padded, and trailing spaces are ignored when comparing `CHAR(n)` values. `VARCHAR` and `TEXT` are not padded to a declared width.

When inputs exceed `n`, inspect statement semantics and **explicit casting** carefully: PostgreSQL has specific exceptions allowing truncation on explicit casts or when excess characters are trailing spaces. Therefore, for strict format validation, add explicit constraints and test boundary inputs.

### 7.2. MySQL: Character Sets, Collations, and Whitespace

```sql
CREATE TABLE mysql_example (
    country_code CHAR(2),
    full_name VARCHAR(120),
    notes TEXT
) CHARACTER SET utf8mb4;
```

`utf8mb4` allows storing Unicode characters requiring up to four UTF-8 bytes. `VARCHAR(120)` sets a character cap, yet byte usage can exceed 120 bytes and remain subject to MySQL row-size limits.

For `CHAR`, MySQL typically pads trailing spaces on storage and strips trailing padding spaces on retrieval depending on type and mode. For `VARCHAR`, trailing spaces are retained. However, **equality comparisons** may treat trailing spaces as significant or insignificant depending on **collation** and padding attributes (such as `PAD SPACE` vs. `NO PAD`). Never infer from seeing `VARCHAR` that comparisons always distinguish every trailing space.

### 7.3. SQL Server: `n` Is Not Always Character Count

```sql
CREATE TABLE dbo.customer_names (
    customer_id INT NOT NULL PRIMARY KEY,
    display_name NVARCHAR(120) NOT NULL,
    country_code CHAR(2) NOT NULL
);
```

In SQL Server:

- `CHAR(n)`/`VARCHAR(n)`: `n` is **bytes**; with UTF-8 collations, fewer than `n` characters fit if multi-byte characters are present.
- `NCHAR(n)`/`NVARCHAR(n)`: `n` is **byte-pairs** (2-byte UTF-16 code units); characters outside the Basic Multilingual Plane require surrogate pairs and consume two units.
- `VARCHAR(MAX)`/`NVARCHAR(MAX)`: used for large strings within product limits and storage rules.

When passing Unicode string literals directly in T-SQL, the `N` prefix is typically needed for Unicode literals:

```sql
INSERT INTO dbo.customer_names
    (customer_id, display_name, country_code)
VALUES
    (1, N'Nguyễn Minh An', 'VN');
```

Never assume `NVARCHAR(120)` holds **120 graphemes** regardless of characters. Display-length caps must account for Unicode and application rules. Also note that `CHAR`/`VARCHAR` in SQL Server counts `n` in bytes, unlike PostgreSQL and MySQL.

### 7.4. SQLite: `VARCHAR(20)` Does Not Automatically Block Long Strings

In SQLite, a column declared `VARCHAR(20)` usually receives **TEXT affinity**. The number 20 in the type name is not automatically used by SQLite to reject a 21-character string.

Example:

```sql
-- SQLite: declare CHECK if an actual length limit is required.
CREATE TABLE labels (
    label_id INTEGER PRIMARY KEY,
    label_text TEXT NOT NULL
        CHECK (length(label_text) BETWEEN 1 AND 20)
);
```

`length(label_text)` counts Unicode code points for TEXT values in SQLite, not necessarily perceived graphemes. If the application needs display-unit limits, add appropriate handling. When porting migrations from PostgreSQL or MySQL to SQLite, always verify length constraints.

## 8. Empty Strings, Whitespace-Only Strings, and `NULL`

These three cases are **not equivalent** in most SQL systems:

| Value | Intuitive Meaning | Typical Character Length |
|---|---|---:|
| `NULL` | Missing or unknown value | No length value (`NULL`) |
| `''` | Empty string | 0 |
| `'   '` | String of three spaces | 3 |

In PostgreSQL:

```sql
SELECT
    char_length('')    AS empty_length,
    char_length('   ') AS spaces_length,
    char_length(NULL::TEXT) AS missing_length;
```

The results are `0`, `3`, and `NULL`, respectively. `WHERE value IS NULL` finds missing values, whereas `WHERE value = ''` finds empty strings. `WHERE value = NULL` is not the right way to test for missing data because `NULL` comparisons follow SQL three-valued logic.

**Important exception:** Oracle Database treats empty strings as `NULL` in many contexts. This lesson does not assume that behavior for PostgreSQL, MySQL, SQL Server, or SQLite. If targeting Oracle, verify its specific rules.

### 8.1. `NOT NULL` Is Not Enough to Require Content

A `VARCHAR(100) NOT NULL` column can still hold empty strings or whitespace-only strings depending on the DBMS and constraints. If a name must have at least one non-space character:

```sql
-- PostgreSQL example.
CREATE TABLE categories (
    category_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    category_name VARCHAR(100) NOT NULL,
    CHECK (char_length(btrim(category_name)) > 0)
);
```

Agree with the product team on handling leading/trailing whitespace: auto-trim before saving, reject with a validation error for the user to fix, or preserve verbatim. For notes, poetry, or formatted text, whitespace can be meaningful; do not apply name rules blindly to every text column.

## 9. Comparison, Sorting, and Uniqueness Depend on More Than String Type

Length is one dimension of a string type; **collation** governing text comparison and sorting is another. With the exact same `VARCHAR(50)` type, two databases can produce different results for:

- `'An'` and `'an'` — is case distinguished?
- `'e'` and `'é'` — are accents distinguished?
- `'AB'` and `'AB '` — do trailing spaces matter in comparisons?
- Two Unicode representations of an accented letter — are they treated as equivalent?

Depending on the DBMS, collation can be set at the database, column, or expression level. `UNIQUE` constraints use the system/collation comparison semantics and may reject or allow values users perceive as "the same."

Business example: if login names must be case-insensitive, merely declaring `VARCHAR(60) UNIQUE` may **fail to satisfy the requirement** under a case-sensitive collation. You may need a normalized key, an appropriate collation, or an expression index depending on DBMS capabilities.

```sql
-- PostgreSQL: example unique index on lowercase form.
CREATE TABLE user_accounts (
    user_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    login_name VARCHAR(60) NOT NULL
);

CREATE UNIQUE INDEX uq_login_name_lower
    ON user_accounts (lower(login_name));
```

An index on `lower(login_name)` enforces basic case-insensitivity, yet is **not a complete solution for every Unicode language**. Case folding and locale-aware comparisons can be subtler; align conventions with product requirements and test boundary inputs.

### 9.1. Do Not Use `TRIM` as an Unconditional "Fix"

```sql
-- PostgreSQL: inspect whitespace without altering stored data.
SELECT
    full_name,
    char_length(full_name) AS original_length,
    char_length(btrim(full_name)) AS trimmed_length
FROM customers;
```

If the two lengths differ, the data has leading or trailing spaces in the character set stripped by `btrim`. Before running a bulk update, determine whether those spaces were input errors or intentional content.

## 10. Choosing String Types Based on Data Nature

Use these questions when designing a column:

1. **Is this text?** Phone numbers, tracking codes, postal codes, and SKUs—even if composed of digits—are usually strings. Money, quantities, or arithmetic operands belong in numeric types, not `VARCHAR`.
2. **Is there a genuine fixed-length rule?** E.g., two-letter country codes; do you also need `CHECK`/a lookup table?
3. **Is length variable with a clear business cap?** Pick `VARCHAR(n)` or `TEXT` with `CHECK` depending on the DBMS.
4. **Can it grow very large?** Consider `TEXT`/long-string variants, API limits, search, and storage costs.
5. **What Unicode and comparison rules are needed?** Pick appropriate encoding, Unicode types/variants, and collation.
6. **Does it require security or a specialized type?** Passwords must be hashed with an appropriate algorithm at the application layer; binary data uses binary types; dates, UUIDs, and JSON often have dedicated types.

| Business Field | Reference Choice | Rationale and Conditions |
|---|---|---|
| ISO alpha-2 country | `CHAR(2)` or `VARCHAR(2)` + validation | Two letters; validate format and valid catalog |
| Customer name | `VARCHAR(120)` or `TEXT` + `CHECK` | Variable length, must support Unicode; product determines cap |
| Product title | `VARCHAR(200)` | Sensible length limit, used in listings and search |
| E.164 phone number | `VARCHAR(16)` + format check | `+` sign and leading zeros matter; not for arithmetic |
| Employee code like `EMP-000042` | `VARCHAR(10)` + format rule | Logically fixed length, yet rejects padding/malformed input |
| Comment body | `TEXT` or DBMS long-string type | Unbounded natural length; enforce safe API limits |
| Hashes / random bytes | Binary type or formatted string | Distinguish raw bytes from text; never store plaintext passwords |
| Structured JSON | `JSON`/`JSONB` where supported | May need schema validation and field querying |

No number like `120`, `200`, or `16` is a universal standard for every app. These figures illustrate the reasoning; before implementation, confirm business specs and verify actual DBMS behavior.

## 11. Hands-On Table Design Example in PostgreSQL

Let us build a simple orders table where each string field carries a distinct rule.

```sql
CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_code VARCHAR(12) NOT NULL UNIQUE,
    country_code CHAR(2) NOT NULL,
    recipient_name VARCHAR(120) NOT NULL,
    recipient_phone VARCHAR(16),
    delivery_note TEXT,
    status VARCHAR(20) NOT NULL DEFAULT 'NEW',

    CONSTRAINT order_code_format
        CHECK (order_code ~ '^ORD-[0-9]{8}$'),
    CONSTRAINT country_code_format
        CHECK (country_code ~ '^[A-Z]{2}$'),
    CONSTRAINT recipient_name_nonblank
        CHECK (char_length(btrim(recipient_name)) > 0),
    CONSTRAINT status_valid
        CHECK (status IN ('NEW', 'PAID', 'SHIPPED', 'CANCELED'))
);
```

Design notes:

- `order_code` has the real format `ORD-` plus eight digits (12 characters total). `VARCHAR(12)` plus `CHECK` rejects malformed codes.
- `country_code` uses a short fixed-length type, yet still checks format.
- `recipient_name` must support variable length and Unicode.
- `delivery_note` uses `TEXT` because content has no uniform natural length.
- `status` is a short list of valid values. Larger systems may also require lookup tables or transition rules; `CHECK` only restricts the allowed value set.

Valid data:

```sql
INSERT INTO orders (
    order_code, country_code, recipient_name,
    recipient_phone, delivery_note, status
) VALUES (
    'ORD-00000001',
    'VN',
    'Nguyễn Minh An',
    '+84901234567',
    'Gọi trước khi giao hàng',
    'NEW'
);
```

Invalid cases:

```sql
-- Invalid format: missing one digit in code.
INSERT INTO orders (order_code, country_code, recipient_name)
VALUES ('ORD-0000001', 'VN', 'An');

-- Must reject whitespace-only names.
INSERT INTO orders (order_code, country_code, recipient_name)
VALUES ('ORD-00000002', 'VN', '   ');

-- Status outside allowed value set.
INSERT INTO orders (order_code, country_code, recipient_name, status)
VALUES ('ORD-00000003', 'VN', 'Bình', 'UNKNOWN');
```

The last block is meant to **demonstrate validation errors**—do not execute them inside a single unhandled transaction expecting subsequent commands to proceed. In PostgreSQL, a statement error puts a transaction into an aborted state requiring `ROLLBACK`.

### 11.1. Querying Character and Byte Lengths

```sql
SELECT
    order_code,
    char_length(order_code) AS code_characters,
    octet_length(order_code) AS code_bytes,
    recipient_name,
    char_length(recipient_name) AS name_characters,
    octet_length(recipient_name) AS name_bytes
FROM orders;
```

This observes **value-level** lengths, not total row or index storage size. In UTF-8 PostgreSQL, a Vietnamese name can have more bytes than characters because accented letters take multiple bytes.

## 12. Impact on Keys, Indexes, and Performance

Type and length choices affect keys, indexes, and query plans, though there is no universal formula like "`CHAR` is always fast, `VARCHAR` is always slow" across all DBMSs.

### 12.1. Key and Index Width

Primary keys or indexes on long strings can consume more space than small integer keys or short strings. Cost also depends on encoding, collation, index structure, value selectivity, and how the DBMS compresses or stores indexes.

For example, if `order_code` is a customer-facing business code, you can create an internal `BIGINT` primary key and a `UNIQUE` constraint on `VARCHAR(12)` as shown above. That separates a stable technical identifier from a business code whose formatting rules might change later.

### 12.2. A Very Large Declared Length Does Not Preallocate That Space

A row holding `'An'` in a `VARCHAR(500)` column does not store 500 characters of text. Still, large caps can affect memory planning, max row-width checks, index-key limits, or UI assumptions in certain DBMSs. Never deduce physical size from the declaration alone.

### 12.3. Long Content Needs Appropriate Query Strategies

Keyword search inside `TEXT` differs greatly from looking up a unique `VARCHAR(12)` code. For long free-form content, an application may need:

- Full-text indexes or a dedicated search engine.
- API input and response size caps.
- Pagination or fetching summaries only in list views.
- Defined accent normalization, case folding, and language rules for search.

A B-tree index on a string does not automatically provide full-text search capabilities. Features and costs depend on the DBMS.

## 13. Changing String Lengths After Deployment

A team might declare `recipient_name VARCHAR(50)` and later discover valid names exceed 50 characters. Raising the cap is a **schema migration** that must be evaluated.

PostgreSQL syntax example:

```sql
ALTER TABLE orders
ALTER COLUMN recipient_name TYPE VARCHAR(200);
```

Before migrating:

1. Confirm the new cap satisfies business needs and Unicode data.
2. Check applications, APIs, ORMs, forms, and other layers still enforcing 50.
3. Review related `CHECK` constraints, indexes, functions, views, and integrated systems.
4. Test the migration on a production-like environment and assess locks/maintenance impact per the DBMS.
5. Prepare backups, post-migration verification, and a rollback plan if errors occur.

Shrinking `VARCHAR(200)` down to `VARCHAR(50)` is even riskier: existing values may exceed the new limit. Before shrinking, locate long values:

```sql
SELECT order_id, char_length(recipient_name) AS name_length
FROM orders
WHERE char_length(recipient_name) > 50
ORDER BY name_length DESC;
```

Never silently truncate people's names to "fit the column" without an approved policy; that destroys meaningful data.

## 14. Common Misconceptions

**"`CHAR(20)` definitely takes 20 bytes on disk."** You cannot conclude this without knowing the DBMS, encoding, and storage layout. `CHAR` defines fixed-length padding semantics; physical bytes are an implementation detail.

**"`VARCHAR(20)` always holds up to 20 Unicode characters."** False across DBMSs. SQL Server counts `VARCHAR(n)` in bytes and `NVARCHAR(n)` in 2-byte code units; SQLite does not enforce `n` in `VARCHAR(n)`.

**"`VARCHAR` means unlimited."** `VARCHAR(n)` typically enforces its declared limit and remains bound by system limits. `TEXT` does not mean infinite capacity either.

**"`CHAR` is better for all codes and keys."** Fixed-length codes can still use `VARCHAR(n)` plus `CHECK` to enforce format and avoid blank-padding issues.

**"`NOT NULL` guarantees the user typed text."** In many systems, empty strings and whitespace-only strings are distinct from `NULL`. Validate content explicitly.

**"Two strings that look identical always compare equal in the database."** Unicode allows multiple representations, and collation governs DBMS comparison rules. Define normalization and comparison expectations explicitly.

**"Changing `CHAR` to `VARCHAR` completes data cleanup."** Changing types does not normalize bad codes, remove duplicates, or fix inconsistent input validation.

**"Phone numbers are integers because they are all digits."** Phone numbers are identifiers that may have `+` and leading zeros; they are not used for addition or subtraction.

## 15. Practice Exercises

### Exercise 1: Choosing Types

An application needs to store:

1. A country code of two uppercase letters.
2. Student names of variable length.
3. Multi-paragraph review comments.
4. Phone numbers starting with `+`.

**Question:** Which types would you choose, and what extra constraints are needed?

*Suggested answer:* `CHAR(2)` or `VARCHAR(2)` with code validation; `VARCHAR(n)` or `TEXT` with a reasonable cap for names; `TEXT`/long string for comments; `VARCHAR(16)` or appropriate string type for E.164 phone numbers. Adjust choices to the specific DBMS and product policy.

### Exercise 2: Character vs. Byte Length

In UTF-8 PostgreSQL, what are `char_length` and `octet_length` of the precomposed string `'Hà'`?

*Answer:* **2** characters and **3** bytes, respectively. You cannot deduce byte count from character count when non-ASCII Unicode is involved.

### Exercise 3: Checking Empty Strings

In PostgreSQL, can `full_name VARCHAR(120) NOT NULL` accept `''` or `'   '`? What is needed if names must contain content?

*Answer:* Both are accepted without an extra constraint. Use `CHECK (char_length(btrim(full_name)) > 0)`, and define whitespace handling rules in the application.

### Exercise 4: Porting SQL Across DBMSs

You move a `VARCHAR(20)` schema from PostgreSQL to SQL Server and then to SQLite. Can you rely on all three enforcing a max of 20 Unicode characters?

*Answer:* **No.** PostgreSQL counts characters; SQL Server `VARCHAR(n)` counts bytes; SQLite does not enforce the number in `VARCHAR(n)`. Test and add matching types/constraints.

### Exercise 5: Trailing Spaces

An application treats `'AB'` and `'AB '` as two distinct codes. Should you declare `CHAR(4)` with no extra checks?

*Answer:* **No.** `CHAR` padding and comparison rules may prevent trailing spaces from being distinguished as expected. Better to define input rules (e.g., forbid leading/trailing spaces), pick a suitable type, and test collation/`UNIQUE`.

### Exercise 6: When to Use `TEXT`?

A system records multi-page incident descriptions. The team picks `VARCHAR(50)` thinking short strings "query faster." Is this reasonable?

*Suggested answer:* Unsuitable for the data's nature. Consider `TEXT` or the DBMS's long-string variant, combined with API limits, search, specialized indexes, and storage policies. Measure performance on real queries rather than guessing from type names.

## 16. Takeaways

- **`CHAR(n)`** represents fixed-length strings and typically applies **blank padding**.
- **`VARCHAR(n)`** represents variable-length strings with a **declared cap**, without padding to `n` characters under normal semantics.
- **`TEXT`** or long-string types suit content of unpredictable length; limits and capacities vary by DBMS.
- **`n` does not mean the same unit across all engines:** some count characters, some count bytes or code units, and some do not enforce the declared number.
- **`NULL`, `''`, and whitespace-only strings** must be distinguished when validating data.
- **Character sets and collations** affect Unicode storage, length counting, comparison, sorting, and uniqueness enforcement.
- Choose types from **business rules**, add appropriate keys and constraints, and test boundary data on the actual DBMS.

Understanding fixed-length and variable-length strings helps design unambiguous tables, avoid unintended truncation, protect record integrity, and reduce risk during database migrations and operations.
