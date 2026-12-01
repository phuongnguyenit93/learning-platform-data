# Fixed-Length Strings, Variable-Length Strings, and Long Text

In relational databases, text data appears in almost every table: country codes, usernames, email addresses, article titles, product descriptions, comment bodies, and long documents. Although all of them are "strings," their storage mechanisms and length limits can differ significantly.

SQL has three string type categories to distinguish:

1. **Fixed-length strings**: typically `CHAR(n)` or `CHARACTER(n)`.
2. **Variable-length strings**: typically `VARCHAR(n)` or `CHARACTER VARYING(n)`.
3. **Long text**: `TEXT`, `CLOB`, or an equivalent type depending on the database management system (DBMS).

Choosing the right type expresses the column's meaning, enforces input limits, and prevents subtle bugs involving spaces, Unicode, string comparisons, and performance. This lesson explains the general principles and uses **PostgreSQL** as the concrete practice environment. Key differences in MySQL, SQL Server, Oracle, and SQLite are noted separately because DBMSs do not share identical semantics.

## 1. Foundational Concept: What Is the "Length" of a String?

Before choosing a data type, distinguish at least three concepts:

| Concept | Meaning | Example |
|---|---|---|
| **Character count** | Number of character units counted by the DBMS according to type/function rules | `'SQL'` has 3 characters |
| **Byte count** | Storage size representing the string under an encoding | `'SQL'` takes 3 bytes in UTF-8 |
| **User-perceived characters** | Number of grapheme clusters a user sees on screen | An accented character may consist of multiple Unicode code points |

In UTF-8, an ASCII character like `A` typically takes 1 byte; many accented Vietnamese characters take 2–3 bytes; an emoji can take 4 bytes or be a sequence of multiple Unicode code points. Therefore, **5 characters do not necessarily equal 5 bytes**.

For example, in a PostgreSQL database using UTF-8:

```sql
SELECT
    CHAR_LENGTH('SQL') AS sql_characters,
    OCTET_LENGTH('SQL') AS sql_bytes,
    CHAR_LENGTH('á') AS accent_characters,
    OCTET_LENGTH('á') AS accent_bytes;
```

The expected result is `3, 3, 1, 2`. In PostgreSQL, `CHAR_LENGTH` (or `LENGTH` on string types) counts characters, while `OCTET_LENGTH` counts bytes. You can check the database encoding with:

```sql
SHOW server_encoding;
```

**Note on Unicode:** "one character" according to a SQL function is not always equal to "one visible letter" to a user. For example, the letter `á` can be stored as a single precomposed Unicode code point or as `a` plus a combining acute accent; strings that look identical may have different code point counts if not normalized.

## 2. `CHAR(n)` — Fixed-Length Strings

`CHAR(n)` (standard alias: `CHARACTER(n)`) declares a string type with a nominal length of `n` characters under DBMS semantics. In familiar relational DBMSs, values shorter than the declared length are typically **right-padded with spaces**.

A mental model for a `CHAR(5)` column:

```text
Input value:          'AB'
Declared length:      CHAR(5)
Padded form:          'AB   '
                         ^^^ three trailing spaces
```

This **does not mean the application always sees five meaningful characters**, nor that the DBMS necessarily allocates exactly five physical bytes on disk. How values are returned, compared, trimmed, and stored depends on the DBMS.

### 2.1. PostgreSQL Example

```sql
SELECT
    'AB'::CHAR(5) AS fixed_value,
    CHAR_LENGTH('AB'::CHAR(5)) AS logical_characters,
    OCTET_LENGTH('AB'::CHAR(5)) AS padded_bytes,
    CHAR_LENGTH('AB'::VARCHAR(5)) AS varying_characters,
    OCTET_LENGTH('AB'::VARCHAR(5)) AS varying_bytes;
```

In PostgreSQL with UTF-8, the length columns yield:

| Expression | Result |
|---|---:|
| `CHAR_LENGTH('AB'::CHAR(5))` | 2 |
| `OCTET_LENGTH('AB'::CHAR(5))` | 5 |
| `CHAR_LENGTH('AB'::VARCHAR(5))` | 2 |
| `OCTET_LENGTH('AB'::VARCHAR(5))` | 2 |

PostgreSQL pads `CHAR(5)` with spaces, yet character-counting functions and comparisons on this type handle padding spaces according to specific rules. This is a good illustration of why you should never assume **every length function or comparison operator** behaves identically across all string types.

In PostgreSQL, comparing two `CHAR(5)` values ignores trailing padding spaces:

```sql
SELECT
    ('AB'::CHAR(5) = 'AB   '::CHAR(5)) AS fixed_equal,
    ('AB'::VARCHAR(5) = 'AB   '::VARCHAR(5)) AS varying_equal;
```

Result:

```text
 fixed_equal | varying_equal
-------------+--------------
 true        | false
```

Here `VARCHAR(5)` retains the three trailing spaces as part of the value; in PostgreSQL, standard comparisons between `VARCHAR` values distinguish `'AB'` from `'AB   '`. When building applications, **never rely on space padding as a way to "normalize" data**. If leading/trailing spaces must be stripped, normalize intentionally according to business rules.

### 2.2. When Should You Consider `CHAR(n)`?

This type can fit **truly fixed-format values**, such as two-character country codes, one-character flag codes, or fixed-format business codes strictly standardized by the system.

However, `CHAR(2)` **does not automatically guarantee a value contains two meaningful characters**: the string `'V'` can still be accepted and padded to length two. If the business requires exactly two characters, add a corresponding constraint, for example in PostgreSQL:

```sql
CREATE TABLE country_codes (
    code CHAR(2) PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    CONSTRAINT code_exactly_two_chars
        CHECK (CHAR_LENGTH(BTRIM(code)) = 2)
);
```

Here `BTRIM` strips leading/trailing spaces so the length check does not mistake padding spaces for content characters. If the code must belong to the set of two uppercase Latin letters, you also need a format check or reference to an allowed lookup table. In practice, **`VARCHAR(2)` combined with `CHECK`** is also a solid choice and often avoids surprises caused by padding.

Do not default to `CHAR(n)` for phone numbers, postal codes, or identifiers simply because they *look* fixed. Lengths, `+` signs, leading zeros, country prefixes, or future formats can change; such values are still **strings**, yet they often fit `VARCHAR` better.

## 3. `VARCHAR(n)` — Variable-Length Strings

`VARCHAR(n)` (full name: `CHARACTER VARYING(n)`) stores strings up to a **maximum** length of `n`, rather than padding every value to the same nominal width.

Example:

```text
VARCHAR(20)
   'An'                 ← 2 characters
   'Nguyễn Văn An'      ← more characters
   'sql-starter'        ← another value
```

Values are not padded with spaces merely because the column is declared `VARCHAR(20)`. When a value exceeds the limit, DBMSs typically raise an error during normal writes; however, exceptions exist depending on the DBMS and casting behavior. **Do not rely on silent truncation by the DBMS.**

PostgreSQL example:

```sql
CREATE TABLE users_demo (
    user_id INTEGER PRIMARY KEY,
    username VARCHAR(20) NOT NULL UNIQUE,
    display_name VARCHAR(100) NOT NULL
);

INSERT INTO users_demo (user_id, username, display_name)
VALUES (1, 'an01', 'Nguyễn Văn An');

SELECT
    username,
    CHAR_LENGTH(username) AS username_length,
    display_name
FROM users_demo;
```

This inserts a user with a 4-character `username`. A `username` longer than 20 characters is normally rejected when inserted into a PostgreSQL `VARCHAR(20)` column.

### 3.1. `VARCHAR(n)` Checks Length Only, Not Format

For instance, `VARCHAR(255)` on an email column **does not guarantee** the value is a valid email. `VARCHAR(2)` on a country code **does not automatically guarantee** two characters. A string of only spaces can still pass `NOT NULL`.

Combine it with appropriate *domain rules*:

```sql
CREATE TABLE categories_demo (
    category_id INTEGER PRIMARY KEY,
    category_name VARCHAR(80) NOT NULL,
    CONSTRAINT nonblank_category_name
        CHECK (CHAR_LENGTH(BTRIM(category_name)) > 0)
);
```

In this example, `NOT NULL` forbids `NULL` values, while `CHECK` forbids empty or whitespace-only names. Validating email addresses, phone numbers, or identifiers also requires business logic in the application and/or database; never treat a simple regex as sufficient to validate every real-world email.

### 3.2. Must You Always Set `VARCHAR(255)`?

No. The number `255` is a common habit across projects, not a mandatory SQL limit for all strings. Choose `n` based on **the maximum meaningful business length**. If a code is defined as at most 24 characters, `VARCHAR(24)` documents the rule better than `VARCHAR(255)`. If text has no clear business limit, you do not have to invent an arbitrary one.

In PostgreSQL, `VARCHAR` **without a length argument** is also accepted and stores variable-length strings without a specific `n` cap (still bounded by system technical limits). The `TEXT` type is often a more direct and readable way to express "text without a business length limit."

## 4. `TEXT` and `CLOB` — Long Text

Columns such as article bodies, detailed descriptions, long notes, survey responses, or comment contents can exceed lengths suitable for a typical `VARCHAR(n)`.

Depending on the DBMS, you use:

- **`TEXT`**: a variable-length text type supported directly in PostgreSQL, MySQL, SQLite, and others, though **limits and behavior are not uniform**.
- **`CLOB`** (*Character Large Object*): a character large object type in the SQL standard and DBMSs such as Oracle. Reading/writing may require different APIs or mechanisms than short strings, depending on the product.
- **`VARCHAR(MAX)` or `NVARCHAR(MAX)`**: the modern way to represent long strings in SQL Server.

**Never treat `TEXT` as a standardized type with identical capacity, syntax, and features across all DBMSs.** For example, PostgreSQL has a convenient `TEXT` type, whereas SQL Server's legacy `text` type is deprecated for new development.

In PostgreSQL:

```sql
CREATE TABLE articles_demo (
    article_id INTEGER PRIMARY KEY,
    title VARCHAR(200) NOT NULL,
    body TEXT NOT NULL
);

INSERT INTO articles_demo (article_id, title, body)
VALUES (
    1,
    'Learning SQL string types',
    'Part one: CHAR and spaces.'
      || E'\n'
      || 'Part two: VARCHAR and length limits.'
      || E'\n'
      || 'Part three: TEXT for long content.'
);

SELECT article_id, title, CHAR_LENGTH(body) AS body_length
FROM articles_demo;
```

`TEXT` does not force you to declare a length `n`, yet it is **not truly infinite**. Storage limits, out-of-line storage, query cost, and maximum byte counts remain bounded by DBMS technical constraints.

### 4.1. Should Every String Be Stored in `TEXT`?

Not necessarily. A `username` column should express length limits and validity rules for usernames. A `body` column holding a long article fits a long-text type better.

Conversely, avoid using `VARCHAR(10000)` merely out of reluctance to use `TEXT` when no real limit exists. **Business meaning** is the first criterion; operational behavior, indexing, and DBMS-specific limits come next.

### 4.2. Is `TEXT` Prohibited from Indexing or Searching?

There is no such universal rule. In PostgreSQL, you can create B-tree indexes on many `TEXT` columns, though an overly large value may exceed index entry size limits and make that approach unsuitable. A query like `LIKE '%keyword%'` over long text also does not automatically become fast with a standard B-tree index.

When full-scale content search over articles is needed, evaluate **full-text search**, specialized indexes, or a dedicated search engine. Choosing `TEXT` only solves **storing text**, not designing an efficient search strategy.

## 5. Direct Comparison of the Three Type Groups

| Criterion | `CHAR(n)` | `VARCHAR(n)` | `TEXT` / `CLOB` or Equivalent |
|---|---|---|---|
| Declared length | Nominally fixed `n` | Maximum `n` | Typically for long text; limit depends on DBMS |
| Strings shorter than `n` | Usually right-padded with spaces | Not padded per declaration | No fixed `n` like `CHAR(n)` |
| Use cases | Fixed-format codes, after accounting for padding | Names, codes, emails, titles with business limits | Article bodies, long descriptions, documents, long notes |
| Watch-outs | Trailing spaces, comparisons, logical length | Maximum limit, input format, bytes vs. characters | Size limits, search, APIs, and indexing |
| Validates content pattern automatically? | No | No | No |
| Guarantees fastest performance? | No | No | No |

A quick selection guide:

```text
String to store
     |
     +-- Truly fixed length with clear rules?
     |       |
     |       +-- Yes --> Consider CHAR(n), understand padding;
     |       |           add CHECK if exact format is required.
     |       |
     |       +-- No  --> Has a maximum business limit?
     |                       |
     |                       +-- Yes --> VARCHAR(n)
     |                       |
     |                       +-- No / very long
     |                                  --> TEXT/CLOB/DBMS long-text type
```

This diagram is a **selection guide**, not a rigid law. For instance, a two-letter code can still use `VARCHAR(2)` with `CHECK` to avoid padding; in PostgreSQL, `TEXT` also works well for short strings without a business length limit, not only long text.

## 6. Practice: Combining `CHAR`, `VARCHAR`, and `TEXT` in One Table

Example managing multilingual lesson content:

```sql
CREATE TABLE learning_articles (
    article_id INTEGER PRIMARY KEY,
    language_code CHAR(2) NOT NULL,
    slug VARCHAR(80) NOT NULL,
    title VARCHAR(200) NOT NULL,
    body TEXT NOT NULL,
    CONSTRAINT unique_language_slug UNIQUE (language_code, slug),
    CONSTRAINT valid_language_code
        CHECK (CHAR_LENGTH(BTRIM(language_code)) = 2),
    CONSTRAINT nonblank_title
        CHECK (CHAR_LENGTH(BTRIM(title)) > 0)
);

INSERT INTO learning_articles
    (article_id, language_code, slug, title, body)
VALUES
    (1, 'vi', 'sql-string-types',
     'Kiểu dữ liệu chuỗi trong SQL',
     'Tìm hiểu CHAR, VARCHAR và TEXT với ví dụ.'),
    (2, 'en', 'sql-string-types',
     'SQL string data types',
     'Learn about CHAR, VARCHAR and TEXT through examples.');

SELECT
    language_code,
    slug,
    title,
    CHAR_LENGTH(body) AS body_characters
FROM learning_articles
ORDER BY article_id;
```

Here:

- `language_code CHAR(2)` represents a two-character language code for this small example. Systems supporting real-world tags like `zh-Hant` or `en-US` need a more flexible model.
- `slug VARCHAR(80)` enforces a limit for URL slug rules.
- `title VARCHAR(200)` expresses a title length limit.
- `body TEXT` allows storing lesson content with widely varying lengths.
- `UNIQUE (language_code, slug)` allows the same `slug` to have both Vietnamese and English versions, while preventing two articles with the same language and `slug`.

If you try inserting a whitespace-only title, `nonblank_title` blocks it. If you try inserting the pair `('vi', 'sql-string-types')` again, `unique_language_slug` blocks it. Data types and constraints work together to uphold structure and rules.

### 6.1. Observing Differences with Space-Padded Data

Try separately in PostgreSQL:

```sql
SELECT
    'M'::CHAR(4) AS fixed_value,
    'M'::VARCHAR(4) AS varying_value,
    OCTET_LENGTH('M'::CHAR(4)) AS fixed_bytes,
    OCTET_LENGTH('M'::VARCHAR(4)) AS varying_bytes;
```

For the character `M` in UTF-8, `fixed_bytes` is `4` and `varying_bytes` is `1`. Do not interpret this result as "`CHAR` is always slower" or "`VARCHAR` always uses the least memory": systems have their own metadata, row layout, compression, and storage mechanisms. What this directly demonstrates is that **`CHAR(n)` padding can affect a value's byte length**.

### 6.2. Testing a Length Limit

To see the `VARCHAR(80)` limit in action, try inserting more than 80 non-space characters into `slug`. PostgreSQL raises a length error on normal writes. You can run the example inside a transaction and roll back afterward:

```sql
BEGIN;

INSERT INTO learning_articles
    (article_id, language_code, slug, title, body)
VALUES
    (3, 'vi', REPEAT('x', 81), 'Too long example', 'Content');

ROLLBACK;
```

**Note:** in PostgreSQL, when a statement inside a transaction errors, the transaction enters an aborted state; `ROLLBACK` clears that state. If operating via a GUI or application, watch autocommit mode and error handling in your tool. Never run error-testing examples against production tables.

## 7. Differences Across Database Management Systems

SQL shares common standards, yet the interpretation of `n`, available string types, and long-text capabilities vary by DBMS:

| DBMS | Fixed / Variable Strings | Long Text | Key Points to Remember |
|---|---|---|---|
| **PostgreSQL** | `CHAR(n)`, `VARCHAR(n)`, unbounded `VARCHAR` | `TEXT` | `TEXT` and unbounded `VARCHAR` share similar storage mechanics; `CHAR(n)` pads and has specific trailing-space handling |
| **MySQL** | `CHAR(M)`, `VARCHAR(M)` | `TINYTEXT`, `TEXT`, `MEDIUMTEXT`, `LONGTEXT` | `VARCHAR(M)` limits characters but remains subject to byte/row-size limits; the `TEXT` family has multiple capacity tiers and distinct index rules |
| **SQL Server** | `CHAR(n)`, `VARCHAR(n)`; `NCHAR(n)`, `NVARCHAR(n)` | `VARCHAR(MAX)`, `NVARCHAR(MAX)` | `n` in `VARCHAR` relates to bytes, `n` in `NVARCHAR` relates to 2-byte units; legacy `text`/`ntext` types should not be used in new designs |
| **Oracle Database** | `CHAR(n)`, `VARCHAR2(n)` with BYTE/CHAR length semantics depending on declaration/config | `CLOB`, `NCLOB` | Distinguish byte vs. character limits; `VARCHAR2` is used rather than relying on `VARCHAR` as a distinct type |
| **SQLite** | `CHAR(n)`, `VARCHAR(n)` declarations are accepted | `TEXT` | SQLite uses dynamic typing; declaring `VARCHAR(20)` does not automatically enforce a 20-character limit like PostgreSQL |

The key takeaway is **never copy PostgreSQL conclusions directly to another DBMS without checking its documentation and configuration**.

### 7.1. "`VARCHAR(10)`" Does Not Always Mean "10 Unicode Characters"

- In PostgreSQL, the `VARCHAR(10)` limit is measured in characters as defined by the DBMS, not simply 10 UTF-8 bytes.
- In MySQL, `VARCHAR(M)` uses a maximum character length, yet byte storage, charset, and row-size limits still govern what fits.
- In SQL Server, `VARCHAR(n)` measures `n` in **bytes**, while `NVARCHAR(n)` measures `n` in **2-byte units**. Supplementary Unicode characters can require two UTF-16 code units, so `NVARCHAR(10)` cannot always hold 10 user-perceived characters.
- In Oracle, `VARCHAR2(10 BYTE)` and `VARCHAR2(10 CHAR)` have different limit semantics.
- In SQLite, `VARCHAR(10)` is typically just a type/affinity declaration; enforcing a 10-character limit requires a constraint such as `CHECK (length(value) <= 10)` and consideration of how Unicode is counted.

Thus, an identical design in terms of type names is not guaranteed to port intact across systems.

### 7.2. Unicode and `N`-Prefixed Types

Types like `NCHAR`, `NVARCHAR`, or `NVARCHAR2` (depending on DBMS) relate to a product's national/Unicode character set support. However, **there is no universal rule that `VARCHAR` can never store Vietnamese**.

For instance, PostgreSQL on a UTF-8 database uses `VARCHAR` and `TEXT` to store Vietnamese directly. In SQL Server, you must understand the difference between collation/encoding-based `VARCHAR` and Unicode `NVARCHAR`, along with SQL Server's string literal syntax. When designing multilingual applications, inspect **database encoding, column type, collation, and how the driver transmits strings**.

## 8. Spaces, String Comparison, and Sorting

Choosing a string type affects not only storage size but also comparison operations.

### 8.1. Trailing Spaces

`CHAR(n)` typically uses padding; DBMSs have different rules for comparing, returning, or trimming trailing spaces. In PostgreSQL, trailing padding spaces in `CHAR` comparisons are treated as insignificant; in `VARCHAR`/`TEXT`, trailing spaces are part of the value in ordinary comparisons.

Example:

```sql
SELECT
    ('code'::CHAR(8) = 'code    '::CHAR(8)) AS char_equal,
    ('code'::TEXT = 'code    '::TEXT) AS text_equal;
```

The results are `true` and `false` in PostgreSQL. **Never use `CHAR` as an automatic way to handle user input with extra spaces**; instead, decide explicitly whether to `TRIM`/`BTRIM` values on input.

### 8.2. Collation, Case Sensitivity, and Vietnamese Diacritics

Differences between `'a'` and `'A'`, the sort order of `'á'` relative to `'a'`, or whether accented strings are treated as equivalent in search **cannot be decided by `CHAR`, `VARCHAR`, or `TEXT` alone**. These behaviors also depend on **collation** (comparison and sorting rules), the DBMS, and query operators.

For example, `ORDER BY title` sorts according to the collation applied to the column/expression. Queries needing case-insensitive or accent-insensitive search must choose a technique suited to the DBMS and user requirements. Avoid assuming `LOWER(...)` or `LIKE` solves all Unicode issues on its own.

### 8.3. `NULL` Is Different from an Empty String

In many DBMSs, `NULL` denotes the absence of a value; `''` is a zero-length string; `' '` is a string containing one space. PostgreSQL example:

```sql
SELECT
    CHAR_LENGTH(''::TEXT) AS empty_length,
    CHAR_LENGTH(' '::TEXT) AS space_length,
    (NULL::TEXT IS NULL) AS missing_value;
```

The results are `0`, `1`, and `true`, respectively. In **Oracle**, empty character strings are currently treated as `NULL` in many contexts, so PostgreSQL behavior cannot be transferred verbatim to Oracle.

If a column is `NOT NULL` and you also want to prohibit empty strings and whitespace-only strings, add an appropriate domain constraint, such as `CHECK (CHAR_LENGTH(BTRIM(title)) > 0)` in PostgreSQL.

## 9. Storage and Performance: Common Myths

**"`CHAR` is always faster than `VARCHAR` because it has fixed length."** There is no universal conclusion. Searching, reading, and writing also depend on row layout, indexes, collation, buffer caches, data volume, and execution plans. In PostgreSQL, `CHAR(n)` can increase storage overhead due to padding and offers no default performance advantage over `VARCHAR`/`TEXT`.

**"`VARCHAR(255)` always pre-allocates 255 bytes."** False as a general rule. `VARCHAR` is designed to store variable-length strings; metadata layout and storage differ across DBMSs. Moreover, byte count can differ from character count.

**"`TEXT` is always stored out-of-line and cannot be indexed."** False across all DBMSs and false as a blanket rule in PostgreSQL. Large values may use special DBMS storage mechanisms; index key size limits, `LIKE` costs, and full-text search must be evaluated per system.

**"Choosing a string type is enough to keep data valid."** Data type is only one layer. `VARCHAR(100)` does not verify that a string is a valid email, personal name, or product code. Combine constraints, input validation, and business rules.

**"Long text does not require thinking about size."** Long text still consumes disk space, network bandwidth, memory, read latency, and backup time. If an API only needs a list of titles, do not query the entire `body` column and return it to the application. Select only the needed columns:

```sql
SELECT article_id, title
FROM learning_articles
ORDER BY article_id;
```

When heavy searching inside `body` is required, design indexes or a search strategy tailored to that query pattern. If you need to store binary files such as images, PDFs, or videos, evaluate binary types and object storage; **`TEXT` is not an appropriate type for arbitrary binary bytes**.

## 10. Practical Type Selection Guidelines

| Data Field | Common Choice | Rationale and Notes |
|---|---|---|
| Flag code `A`/`I` | `CHAR(1)` or `VARCHAR(1)` with `CHECK` | Small value domain, validate allowed set |
| Two-letter country code | `CHAR(2)` or `VARCHAR(2)` with constraint | Validate format and account for padding |
| Username | `VARCHAR(n)` | Business length limit, typically with `UNIQUE` and format validation |
| Email | `VARCHAR(n)` | Intentional cap; needs dedicated normalization and validation rules |
| Phone number | `VARCHAR(n)` | Has `+`, leading zeros, and multiple formats; do not use numeric types |
| Postal code | `VARCHAR(n)` | Can contain letters, spaces, and leading zeros |
| Article title | `VARCHAR(n)` or `TEXT` | Choose based on the product's realistic max limit |
| Long product description | `TEXT` or DBMS-appropriate long-text type | No clear short upper bound |
| Article content, documents | `TEXT` / `CLOB` / `NVARCHAR(MAX)` per DBMS | Evaluate searchability, size, and retrieval patterns |
| Log payloads or JSON | Consider specialized types first | PostgreSQL has `JSONB` for structured JSON queries; logs may need dedicated storage |

A string that *looks fixed* is not guaranteed to have fixed length across all markets. For example, international phone codes, addresses, and full names can exceed initial test samples; length limits must come from product requirements rather than a few random samples.

## 11. Knowledge Check and Practice Exercises

### Exercise 1 — Reading Data Types

Suppose a table has the structure:

```sql
CREATE TABLE notes_demo (
    note_id INTEGER PRIMARY KEY,
    locale_code CHAR(2),
    short_title VARCHAR(60),
    note_body TEXT
);
```

Explain why `locale_code` has a fixed type, `short_title` has a limit, and `note_body` uses `TEXT`. If you needed to support tags like `en-US`, how would you change `locale_code`? Extended language tags can exceed two characters, so both the length limit and code storage rules must be revisited.

### Exercise 2 — Measuring Bytes and Characters

On UTF-8 PostgreSQL, predict the result:

```sql
SELECT
    CHAR_LENGTH('á') AS a_char,
    OCTET_LENGTH('á') AS a_bytes,
    CHAR_LENGTH('AB'::CHAR(5)) AS fixed_chars,
    OCTET_LENGTH('AB'::CHAR(5)) AS fixed_bytes;
```

**Expected answer:** `a_char = 1`, `a_bytes = 2`, `fixed_chars = 2`, `fixed_bytes = 5`. The result highlights character length, UTF-8 byte count, and padding spaces as three distinct aspects.

### Exercise 3 — Distinguishing Length Constraints from Format

Does declaring `country_code VARCHAR(2) NOT NULL` necessarily block the string `'X'`? **No**: a one-character string is still within the limit. In PostgreSQL, you can add:

```sql
CHECK (CHAR_LENGTH(BTRIM(country_code)) = 2)
```

If you need to verify exact recognized country codes, it is even better to reference a valid code lookup table or apply explicit business rules.

### Exercise 4 — Choosing String Types

You are designing a table with `status_flag` accepting only `Y` or `N`, `display_name` up to 120 characters, and `article_body` of arbitrary content length. Choose appropriate types and constraints. One PostgreSQL solution is:

```sql
CREATE TABLE submissions_demo (
    submission_id INTEGER PRIMARY KEY,
    status_flag CHAR(1) NOT NULL
        CHECK (status_flag IN ('Y', 'N')),
    display_name VARCHAR(120) NOT NULL
        CHECK (CHAR_LENGTH(BTRIM(display_name)) > 0),
    article_body TEXT NOT NULL
);
```

After creating it, test valid and invalid values in a separate practice database to observe `CHECK` and `NOT NULL` errors.

### Exercise 5 — When Migrating DBMSs

A project is migrating from PostgreSQL to SQL Server and currently uses `TEXT` for articles. Should the `TEXT` definition be kept as-is? **Never infer equivalence from type names alone**. Evaluate `VARCHAR(MAX)`/`NVARCHAR(MAX)`, Unicode requirements, application data types, and how long content is accessed.

## Conclusion

`CHAR(n)` describes strings with a nominally fixed length and usually **space padding**; `VARCHAR(n)` describes variable-length strings with a **maximum limit**; `TEXT`, `CLOB`, or equivalent large-string types serve **long text**. They serve different purposes, and selection must account for column meaning, business constraints, Unicode, collation, comparison semantics, and DBMS limits.

In practice, start by asking: *"Is this value truly fixed-length, does it have a clear business limit, and how long can it get?"* Then pick the appropriate type and add `NOT NULL`, `CHECK`, and `UNIQUE` where needed. Grasping the differences between **characters and bytes**, **padding spaces and real spaces**, and **data type limits versus business validation** leads to clearer, safer, and more maintainable SQL table designs.
