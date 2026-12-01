# Unicode, Character Sets, and String Collation Rules

In **SQL Databases**, character data types determine far more than how many letters a column can hold. How the database management system (**DBMS**) encodes text, transmits text over a connection, and compares or sorts values directly affects query correctness. An application storing accented Vietnamese text, personal names, emoji, or multilingual data must clearly distinguish **Unicode**, **character set**, **encoding**, and **collation**.

The practical goal of this lesson is to store and retrieve Unicode text reliably, understand why two visually identical strings can compare differently, explain `ORDER BY` ordering, and choose comparison settings suited to your data.

## 1. Four Concepts to Keep Separate

| Concept | Question It Answers | Example |
| --- | --- | --- |
| **Unicode** | Which abstract characters are represented and what are their code points? | `A` is U+0041, `á` is U+00E1, `😀` is U+1F600 |
| **Character set** | Which set of characters does the system support/map? | Unicode; narrower historical sets like Latin-1 |
| **Encoding** | How does a sequence of character code points become bytes? | UTF-8, UTF-16; UTF-8 for `á` is the two bytes `C3 A1` |
| **Collation** | By what rules are strings compared and sorted? | Case/accent sensitivity or insensitivity; language-specific ordering |

**Unicode is not synonymous with UTF-8.** Unicode defines code points and character properties; UTF-8 is one way of encoding those code points into bytes. Two systems can both store Unicode content while using different storage encodings.

**Collation is not encoding.** The same UTF-8 text can be sorted by raw byte order, by Vietnamese linguistic rules, or by a case-insensitive rule set. Changing collation never fixes text that was decoded with the wrong encoding and never converts character encodings.

A mental model:

```text
User types "Cà phê"
        ↓
Application / driver (character string + transport encoding)
        ↓
DBMS connection (client/connection character set)
        ↓
Database column (data type + storage encoding)
        ↓
Comparisons =, search, ORDER BY (collation / operators)
        ↓
Result returned to application (decoding and display)
```

When encountering garbled characters or unexpected search results, determine whether the issue lies in the **byte representation layer** or the **comparison rule layer** before changing configuration.

## 2. Unicode Code Points, Bytes, and User-Perceived Characters

Unicode identifies characters using **code points** written as `U+...`. For example:

| Character | Unicode Code Point | UTF-8 in Hexadecimal |
| --- | --- | --- |
| `A` | U+0041 | `41` |
| `é` | U+00E9 | `C3 A9` |
| `中` | U+4E2D | `E4 B8 AD` |
| `😀` | U+1F600 | `F0 9F 98 80` |

In UTF-8, a single code point typically takes **1 to 4 bytes**. Therefore, text length in characters and in bytes are not necessarily equal.

At least three ways of counting length must be distinguished:

1. **Bytes:** amount of encoded data; critical for byte limits and storage footprint.
2. **Unicode code points:** number of Unicode elements in the decoded string; typically aligns with character-counting functions in UTF-8 DBMSs.
3. **Grapheme clusters (visible characters):** one character as perceived by a user. A single cluster may comprise multiple code points.

For example, the character `é` can be represented as a single code point `U+00E9` or as a two-code-point sequence `U+0065 U+0301` (letter `e` plus combining acute accent). Both forms can **look identical** on screen yet differ in code point count and byte count.

A compound person/family emoji can consist of multiple code points joined by special joiner characters, even though a user sees a single icon. Thus, **counting characters in SQL does not inherently equal counting visible glyphs on screen**.

### PostgreSQL Example: Counting Characters and Bytes

The following applies when the PostgreSQL database uses `UTF8` encoding:

```sql
SHOW server_encoding;

SELECT
    char_length('A') AS a_characters,
    octet_length('A') AS a_bytes,
    char_length('á') AS accented_characters,
    octet_length('á') AS accented_bytes,
    char_length('😀') AS emoji_characters,
    octet_length('😀') AS emoji_bytes;
```

Expected results under UTF-8: `A` is 1 character/1 byte, `á` is 1 character/2 bytes, `😀` is 1 code point/4 bytes.

To construct both representations of `é` reliably without depending on keyboard input or editor auto-normalization, PostgreSQL supports Unicode escape literals:

```sql
SELECT
    char_length(U&'\00E9') AS composed_characters,
    octet_length(U&'\00E9') AS composed_bytes,
    char_length(U&'e\0301') AS decomposed_characters,
    octet_length(U&'e\0301') AS decomposed_bytes;
```

Under UTF-8, the precomposed form is **1 code point, 2 bytes**; the decomposed form is **2 code points, 3 bytes**. This is a difference in the underlying data even when visual rendering looks the same.

## 3. UTF-8, UTF-16, and Other Encodings

### UTF-8

UTF-8 offers practical advantages for modern SQL systems:

- Encodes Unicode using a variable number of bytes per character (1 to 4).
- Basic ASCII characters use identical single-byte values as ASCII, ensuring strong tooling compatibility.
- Stores Latin text compactly; accented characters, CJK ideographs, or emoji generally require more bytes.
- Fits multilingual data, APIs, and most web applications well.

**Never infer** that a `VARCHAR(100)` column always occupies exactly 100 bytes. Actual limit semantics and physical storage depend on the DBMS, charset, and type definition.

### UTF-16

UTF-16 represents Unicode using **16-bit code units**. A code point outside the Basic Multilingual Plane, such as many emoji, requires **two code units** (a surrogate pair), totaling 4 bytes for that content before other overhead.

SQL Server commonly stores `NVARCHAR` in UTF-16; some other database engines or clients also use UTF-16 at one layer of the stack. Never apply a blanket "one character = two bytes" rule: supplementary characters require two 16-bit units, and storage bytes also depend on data type, driver, and engine.

### Other Encodings and Data Loss Risks

Encodings such as Latin-1 or legacy code pages cannot represent all scripts or emoji. When inserting an unsupported character, the system may **raise an error, substitute a placeholder, transliterate**, or follow DBMS/driver policy. Once data has been replaced with question marks or replacement characters, changing encoding on read cannot recover the original text.

Also distinguish:

- **Byte Order Mark (BOM)** is an encoding signature that may appear in **text files**; it is not a required prefix on SQL Unicode values.
- **Import file charset** (CSV/SQL) can differ from **connection charset** and **target column charset**. All layers must be configured consistently.

## 4. Collation: Comparison, Search, and Sort Order

A **collation** governs how the DBMS classifies and compares strings. Common properties include:

| Property | Practical Question | Examples of Differences |
| --- | --- | --- |
| **Case sensitivity** | Are `A` and `a` treated as equal in comparisons? | Case-sensitive (CS) or case-insensitive (CI) |
| **Accent sensitivity** | Are `e` and `é` treated as equal? | Accent-sensitive (AS) or accent-insensitive (AI) |
| **Locale** | Which language/region determines alphabetical order? | Vietnamese, German, Turkish, generic Unicode collation |
| **Binary/deterministic comparison** | How strictly are strings distinguished by bytes/code points? | Binary rules often differ from linguistic rules |
| **Auxiliary rules** | Are full-width characters, kana, or other variants distinguished? | Depends on DBMS and specific collation name |

There is **no single "correct" sort order** for all languages. `ORDER BY name` can return different orderings when collation changes, even on the exact same dataset.

### Equality (`=`) and Sorting (`ORDER BY`) Do Not Always Use the Same Mechanism

One DBMS may use collation for both **string equality** and **sort order**. Another may use collation primarily for sorting, while equality also depends on collation determinism, data type, or operator semantics.

For instance, in PostgreSQL, a **deterministic** ICU collation still distinguishes byte-different strings in equality checks even when ICU assigns equal weights at certain comparison levels. To treat byte-different strings as equal under collation rules, you need an appropriate **nondeterministic** collation (subject to version/feature constraints and performance trade-offs). Never assume that naming a collation "case-insensitive" makes every DBMS handle `=` identically.

### Example Impact on UNIQUE and JOIN

Suppose a `users` table has a `username` column. If the column and unique constraint use a **case-insensitive** rule, the database may treat `'Minh'` and `'minh'` as duplicate keys, depending on the DBMS/collation. Under a case-sensitive collation, both values can coexist.

Similarly, `JOIN ... ON a.name = b.name`, `GROUP BY name`, `DISTINCT name`, and `COUNT(DISTINCT name)` can produce different groups or counts when collation equality rules change. Therefore, **choosing a collation is a decision about data semantics**, especially for account codes, usernames, and unique keys.

## 5. Unicode Normalization: Same Visual Form, Different Code Point Sequences

**Unicode normalization** converts equivalent representations into a canonical form. Commonly referenced forms include:

- **NFC:** canonical composition, combining character sequences into precomposed code points wherever possible.
- **NFD:** canonical decomposition, splitting characters into their canonically decomposed sequences.
- **NFKC/NFKD:** additionally applies **compatibility equivalence**, which may alter visually/semantically important distinctions in some applications.

Example of NFC and NFD for `é`:

```text
Visual form: é

NFC (common): U+00E9
NFD:          U+0065 U+0301
```

**Normalization is distinct from collation.** Normalization alters the **data representation**; collation decides **how data is compared**. A collation that compares both forms as equal does not mean the DBMS rewrote them into identical byte sequences.

When designing multilingual input handling:

1. Decide whether to normalize Unicode upon data ingestion, and select the appropriate form (NFC is commonly chosen for general text).
2. Apply it consistently only at well-defined boundaries: before computing lookup keys, before writing to normalized columns, or in a dedicated preprocessing layer.
3. Never blindly apply NFKC/NFKD to identifiers, tokens, digital signatures, or data where character distinctions matter.
4. Specify comparison policies explicitly, since **identical Unicode normalization still does not resolve case or accent differences on its own**.

Visually similar characters belonging to **different code points** (homoglyphs) are not necessarily Unicode-equivalent. For instance, Latin `a` and a visually identical `a`-shaped letter from another script remain distinct code points; Unicode normalization does not merge all such cases into one.

## 6. Character Data Types and Column Length

Key characteristics of text data types:

| Common Type | Purpose | Things to Watch |
| --- | --- | --- |
| `CHAR(n)` | Fixed-length or strictly specified fields | Engine-dependent padding/trailing-space rules; may affect `=` and length |
| `VARCHAR(n)` | Variable-length text with an upper bound | `n` may count characters or other units depending on DBMS/type |
| `TEXT` / `CLOB` / `VARCHAR(MAX)` | Long text | Indexing, operations, and specific limits vary |
| `NCHAR` / `NVARCHAR` | Dedicated Unicode types in certain DBMSs | Typical in SQL Server; not every system requires an `N` prefix |

Key DBMS distinctions:

- **PostgreSQL:** in a `UTF8`-encoded database, `VARCHAR(n)` bounds character count, while physical byte storage can be larger. `TEXT` supports variable-length text without `n`.
- **MySQL:** `CHAR` and `VARCHAR` have a character set and collation; `utf8mb4` supports full Unicode up to 4 bytes per character. Row/column limits and index key limits must be budgeted in bytes during design.
- **SQL Server:** `NVARCHAR(n)` measures `n` in **byte-pairs** (typically UTF-16 code units), so it does not guarantee storing `n` user-perceived characters when surrogate pairs appear. `VARCHAR` uses a code page, or UTF-8 when paired with a `_UTF8` collation.
- **Oracle Database:** `VARCHAR2(n BYTE)` and `VARCHAR2(n CHAR)` separate byte limits from character limits; `NCHAR` and `NVARCHAR2` use the national character set.
- **SQLite:** declaring `VARCHAR(20)` does not enforce a 20-character limit under SQLite's flexible typing system; enforcing it requires an explicit check constraint.

When a requirement says *"maximum 100 user-visible characters,"* do not blindly use `VARCHAR(100)` and consider the job done. SQL length limits and UI grapheme counting can diverge. Clarify the unit being enforced, the DBMS, and real storage limits.

## 7. PostgreSQL Lab: Inspecting Encoding and Collation

The queries in this section target **PostgreSQL**. Run them against the exact connection/database used in your practice environment.

### 7.1. Checking Current Session Settings

```sql
SHOW server_encoding;
SHOW client_encoding;
SHOW lc_collate;
SHOW lc_ctype;

SELECT current_database() AS database_name,
       pg_encoding_to_char(encoding) AS database_encoding,
       datcollate AS database_collation,
       datctype AS character_classification
FROM pg_database
WHERE datname = current_database();
```

Explanation:

- `server_encoding` shows the database/server encoding of the current connection; `UTF8` supports multilingual text.
- `client_encoding` specifies how PostgreSQL interprets/returns text for the client. If a client sends bytes incompatible with the declared encoding, errors or garbled text can occur.
- `lc_collate` relates to the database's default collation rules; `lc_ctype` relates to character classification.
- Database collation metadata may also include provider/locale depending on PostgreSQL version. Two similar locale names do not guarantee identical rules if the underlying locale library or ICU version differs.

### 7.2. Observing Byte Order vs. Default Order

```sql
WITH sample(word) AS (
    VALUES ('A'), ('a'), ('b'), ('á'), ('z'), ('Đ'), ('đ')
)
SELECT word
FROM sample
ORDER BY word COLLATE "C";
```

`COLLATE "C"` applies PostgreSQL's C/binary-style sort order, useful as a baseline against linguistic sorting. Try the same dataset with the default collation:

```sql
WITH sample(word) AS (
    VALUES ('A'), ('a'), ('b'), ('á'), ('z'), ('Đ'), ('đ')
)
SELECT word
FROM sample
ORDER BY word;
```

Actual output depends on the database's collation; never claim an order is "Vietnamese alphabetical order" without checking the locale and provider.

### 7.3. Specifying Collation on an Expression

PostgreSQL supports attaching `COLLATE` to an expression:

```sql
SELECT 'A' COLLATE "C" < 'a' COLLATE "C" AS c_comparison;
```

You can also specify a collation on a column or index, provided **the collation exists in the database**. Avoid copying locale names from another OS without checking the list of available collations.

On PostgreSQL builds with ICU support, if you have permission to create collations and the database supports ICU, you can create a collation purely for **experimentation**:

```sql
-- PostgreSQL with ICU; run in a practice database:
CREATE COLLATION lab_icu_ci (
    provider = icu,
    locale = 'und-u-ks-level2',
    deterministic = false
);

SELECT 'SQL' COLLATE lab_icu_ci = 'sql' AS same_ignoring_case;
```

`und-u-ks-level2` is a common ICU configuration for **case-insensitive yet accent-sensitive** comparison; `deterministic = false` lets byte-different strings compare equal under collation rules. Availability, index cost, and pattern operators like `LIKE` vary by **PostgreSQL version**; this is a **conditional PostgreSQL example**, not universal SQL syntax. If your system lacks ICU or `CREATE COLLATION` privileges, skip this step.

**Maintenance note:** upgrading collation libraries (ICU/libc) can alter sort orders or equality semantics. For indexes that depend on collations, follow DBMS guidance on version checks and index rebuilds when needed.

## 8. MySQL and MariaDB: Charset and Collation at Multiple Levels

In MySQL, character set and collation can be configured at the **server, database, table, column, and expression** levels, while connections also maintain dedicated character set variables.

### Inspecting the Running Environment

```sql
-- MySQL / MariaDB:
SELECT VERSION() AS dbms_version;

SHOW VARIABLES LIKE 'character_set%';
SHOW VARIABLES LIKE 'collation%';

SELECT @@character_set_client AS client_charset,
       @@character_set_connection AS connection_charset,
       @@character_set_results AS results_charset,
       @@collation_connection AS connection_collation;
```

In modern MySQL, `utf8mb4` is the standard choice for full Unicode support, including supplementary characters such as emoji. Older configurations/versions treated `utf8` as `utf8mb3` (limited to 3 bytes), so never rely on the name `utf8` without verifying its actual definition. MySQL and MariaDB also have **different collation names and version support**; never assume a MySQL collation name works verbatim in MariaDB.

### Concrete Collation Example on MySQL 8.0+

```sql
-- MySQL 8.0+ syntax/collation name:
CREATE TABLE unicode_customer_lab (
    id INT PRIMARY KEY,
    customer_name VARCHAR(100)
        CHARACTER SET utf8mb4
        COLLATE utf8mb4_0900_ai_ci NOT NULL
);

INSERT INTO unicode_customer_lab (id, customer_name)
VALUES
    (1, 'Café'),
    (2, 'cafe'),
    (3, 'Cà phê');

SELECT id, customer_name
FROM unicode_customer_lab
WHERE customer_name = 'CAFE'
ORDER BY id;
```

The name `utf8mb4_0900_ai_ci` denotes a collation based on Unicode Collation Algorithm 9.0 that is **accent-insensitive and case-insensitive**. Consequently, `WHERE` can match multiple case or accent variants; keep this in mind if using the column as an identifier key. When accent and case sensitivity are required, pick an appropriate collation **that actually exists in your engine version** rather than guessing suffixes.

You can inspect column metadata:

```sql
SHOW FULL COLUMNS FROM unicode_customer_lab;
```

If you only created the table for practice, you can drop it after verification once sure it is the table you just created:

```sql
DROP TABLE unicode_customer_lab;
```

**On connections:** declaring `utf8mb4` on a column cannot fix input already mis-decoded on the client. Use a Unicode-capable driver, align connection settings, and verify with accented text and emoji.

## 9. SQL Server: NVARCHAR, Unicode Literals, and Collation Suffixes

In **Microsoft SQL Server**, two details frequently trip people up:

1. `NVARCHAR` stores Unicode in UTF-16; `VARCHAR` depends on the collation's code page, or can use UTF-8 with `_UTF8` collations on supported SQL Server versions.
2. When writing **Unicode literals** in T-SQL, the `N` prefix is essential to avoid implicit conversion through a non-Unicode code page.

```sql
-- SQL Server:
SELECT N'Tiếng Việt có dấu' AS unicode_value;

SELECT
    SERVERPROPERTY('Collation') AS server_collation,
    DATABASEPROPERTYEX(DB_NAME(), 'Collation') AS database_collation;
```

SQL Server collation names usually include rule suffixes:

- `CI`: case-insensitive; `CS`: case-sensitive.
- `AI`: accent-insensitive; `AS`: accent-sensitive.
- Some names include `_SC` to indicate supplementary character support within that collation family's rules.
- Some `_UTF8` collations enable UTF-8 encoding for `VARCHAR` on supported SQL Server releases.

Example overriding collation for a single comparison:

```sql
-- SQL Server; use Unicode literal N'...':
SELECT
    CASE
        WHEN N'café' COLLATE Latin1_General_100_CI_AI
           = N'CAFE' COLLATE Latin1_General_100_CI_AI
        THEN N'Equal under collation'
        ELSE N'Different'
    END AS comparison_result;
```

**Never assume** every `_CI_AI` suffix behaves identically for all Unicode characters across every collation family or version. Check the **full collation name**, actual database/column settings, and SQL Server version.

When changing a column from `VARCHAR` to `NVARCHAR`, check the application, indexes, and storage footprint; when changing collation on a column with existing data or constraints, check its impact on values currently treated as distinct.

## 10. SQLite and Oracle Database: Specific Rules

### SQLite

SQLite supports UTF-8 or UTF-16 text storage, but its column and collation model differs from client-server DBMSs. Notable built-in collations:

- `BINARY`: binary comparison based on SQLite's internal representation.
- `NOCASE`: case-insensitive **for basic ASCII only**, not full Unicode case folding.
- `RTRIM`: ignores trailing spaces under SQLite rules.

```sql
-- SQLite:
PRAGMA encoding;

SELECT 'A' = 'a' COLLATE NOCASE AS ascii_equal;
SELECT 'Á' = 'á' COLLATE NOCASE AS unicode_case_equal;
```

The first query demonstrates `NOCASE` on ASCII; do not expect the second query to behave like full multilingual Unicode comparison. For advanced Unicode collation, the application must extend SQLite with ICU or register a custom collation. Note that extensions are not present in every SQLite build.

### Oracle Database

Oracle Database separates the **database character set** from the **national character set** used by `NCHAR`/`NVARCHAR2`. The standard database character set for full Unicode is `AL32UTF8`. You can inspect:

```sql
-- Oracle Database:
SELECT parameter, value
FROM nls_database_parameters
WHERE parameter IN ('NLS_CHARACTERSET', 'NLS_NCHAR_CHARACTERSET');

SELECT parameter, value
FROM nls_session_parameters
WHERE parameter IN ('NLS_SORT', 'NLS_COMP');
```

Collation and comparison in Oracle are affected by version, column definitions, NLS parameters, and the chosen linguistic comparison mode. Never alter NLS parameters in a shared environment without understanding their impact on queries and indexes.

Oracle also has a notable quirk: **the empty string `''` is generally treated as `NULL`** for character types; when designing normalization and unique constraints, this differs from PostgreSQL, MySQL, and SQL Server.

## 11. When Changing Collation, Which Queries Can Change?

Consider this customer data:

| id | display_name |
| --- | --- |
| 1 | `An` |
| 2 | `an` |
| 3 | `Án` |
| 4 | `Ân` |

The following operations can change results when switching between case/accent-sensitive and insensitive collations:

```sql
-- Common SQL syntax illustration; results depend on DBMS + collation
SELECT DISTINCT display_name FROM customers;

SELECT display_name, COUNT(*)
FROM customers
GROUP BY display_name;

SELECT id, display_name
FROM customers
WHERE display_name = 'an';

SELECT id, display_name
FROM customers
ORDER BY display_name;
```

A collation change can also impact:

- **`UNIQUE`/`PRIMARY KEY` on character columns:** key uniqueness rules can shift; existing data may block creating a new unique index.
- **`FOREIGN KEY` and `JOIN`:** compared columns must have compatible collations per DBMS rules.
- **Indexes/query plans:** predicates forcing a different collation or calling `LOWER(...)` may require matching indexes to avoid large scans.
- **Pagination:** sort order is ambiguous when multiple values share the same collation weight; add a deterministic tie-breaker such as `ORDER BY display_name, id`.
- **Reporting outputs:** `GROUP BY`, `DISTINCT`, and distinct counts can change under new equivalence rules.

Collations are chosen per data domain. **Personal names** may benefit from flexible linguistic matching, whereas **order codes, tokens, or signatures** often require exact byte-level or explicitly canonicalized matching. Never apply an accent-insensitive collation globally just because searching names feels more convenient.

## 12. Real-World Scenarios: Corrupted Vietnamese Data and Wrong Search Results

### Scenario A: Write `Tiếng Việt`, Read Back Garbled Text

Corrupted output such as `Tiáº¿ng Viá»‡t` usually indicates that UTF-8 bytes were interpreted under another encoding at some layer in the pipeline. Verification steps:

1. Record the **original raw input**, ingestion source (form, CSV, API), and declared encoding.
2. Check the **file encoding** and import settings; never judge solely by `.csv` or `.sql` extension.
3. Check the **driver, connection encoding**, engine/database encoding, and column type.
4. Compare query results across two independent clients; if both show corruption, determine whether stored bytes in the database were altered or only mis-decoded on display.
5. Inspect raw stored bytes/hex values with appropriate tools; only run data repair scripts once you know the exact prior misconversion.

**Never change collation** to "fix Vietnamese diacritics": collation cannot repair bytes that were mis-decoded.

### Scenario B: Searching `cafe` Matches `café`

This may be the **intended** effect of an accent-insensitive collation. Ask the business stakeholder: does this field store a **product name for fuzzy search** or an **identifier requiring exact equality**?

- For text search, you can use an appropriate collation or a dedicated normalized search column that ignores case/accents.
- For identifiers, constraints and normalization must be formally designed; choose exact comparison semantics accordingly.

Do not blindly switch to `LOWER(...)` and assume all cases are solved: `LOWER` does not strip accents, follows locale rules, and can affect index usage.

### Scenario C: Changing Collation Triggers a UNIQUE Error

Suppose a table already contains `Minh` and `minh`. Switching the column or unique index to a case-insensitive collation can surface **duplicate keys**.

The sound process is to **audit candidate duplicate groups under the new rules**, resolve them according to business rules, update valid data first, and only then alter the constraint/index in a reversible migration. Never randomly delete one row just to force a collation migration through.

## 13. Choosing Configuration Early in Database Design

A development team can document decisions per data domain:

| Data | What to Specify | Suggested Test Cases |
| --- | --- | --- |
| Person/product names | Full Unicode storage, linguistic sorting, whether accent-insensitive search is needed | `Cà phê`, `Đặng`, `Ánh`, NFC/NFD forms |
| Email/username | Normalization policy and case/accent sensitivity per app rules | Duplicate `A`/`a`, equivalent characters, `UNIQUE` constraints |
| Order/technical codes | Exact comparison matching data format | `ab-01` vs. `AB-01`, trailing whitespace |
| Descriptive text | Ensure accented letters, emoji, and long text fit cleanly | Vietnamese text, emoji, combining characters |
| CSV imports | File encoding, delimiter, import pipeline, target column collation | Records match identically before and after import |

When creating a new column, document in the schema design: **DBMS + version**, **database encoding**, **column type**, **column collation** (if explicitly set), **normalization policy**, **length unit**, and **comparison/uniqueness rules**.

For multilingual applications, select character sets supporting full Unicode across all required layers. However, deciding **whether two strings are considered equal** must come from business requirements and explicit collation rules, never inferred from encoding.

## 14. Comprehensive Hands-On Lab

**Goal:** directly observe three independent concerns: byte count, Unicode representation, and comparison rules.

### Part A — UTF-8 and Length (PostgreSQL)

Run:

```sql
SHOW server_encoding;
SHOW client_encoding;

SELECT
    char_length('Cà phê') AS character_count,
    octet_length('Cà phê') AS byte_count;

SELECT
    char_length(U&'\00E9') AS nfc_like_count,
    char_length(U&'e\0301') AS nfd_like_count;
```

Record the output, explain why `character_count` and `byte_count` differ, and explain why the two representations of `é` can have different code point counts.

### Part B — Sort Order and Equality Rules (PostgreSQL)

```sql
WITH names(name) AS (
    VALUES ('An'), ('an'), ('Án'), ('Ân')
)
SELECT name FROM names ORDER BY name COLLATE "C";

WITH names(name) AS (
    VALUES ('An'), ('an'), ('Án'), ('Ân')
)
SELECT name FROM names ORDER BY name;
```

Record the DBMS, database collation, and results of each query. Even if both sort orders match, that is still meaningful: it reflects the active configuration; never assume two collations are universally synonymous.

### Part C — Inspect Your Own Environment

If using **MySQL/MariaDB**, run the `character_set%`/`collation%` queries in Section 8. If using **SQL Server**, retrieve the server/database collation names from Section 9. If using **SQLite**, check `PRAGMA encoding` and `NOCASE`. If using **Oracle**, query the NLS parameters in Section 10.

Fill in the checklist:

```text
DBMS and version:
Connected database:
Character set / server encoding:
Client/connection encoding:
Default collation:
Tested column collation (if any):
Case-sensitivity rule:
Accent-sensitivity rule:
Example Unicode string and byte length:
Example comparison or ORDER BY:
Notes on normalization / length limits:
```

### Review Questions

1. **Are Unicode and UTF-8 the same thing?** — No: Unicode is the system of code points/characters; UTF-8 is one encoding of Unicode.
2. **Can two visually identical strings have different byte lengths?** — Yes, due to encoding and code point representation (such as precomposed vs. decomposed forms).
3. **Can changing collation repair encoding-corrupted text?** — No; collation only changes how strings are compared and sorted.
4. **Why can changing collation affect `UNIQUE`?** — Because the rules deciding whether two strings are equal may change.
5. **Does `LOWER(name)` completely replace collation?** — No; accents, locale, normalization, indexes, and other comparison rules still apply.
6. **Does SQL Server's `NVARCHAR(10)` guarantee storing 10 supplementary emoji?** — No; `n` counts UTF-16 byte-pairs/code units, and many emoji require two units.

When working with text in SQL, track **stored values**, **encoding**, and **comparison rules** separately. These three layers explain why displayed data, query filters, and sort orders can yield different results even when SQL statements look simple.
