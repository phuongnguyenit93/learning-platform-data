# LIKE with Wildcards and ESCAPE

In **Database SQL**, the `LIKE` condition is used when filtering text by a **pattern**, such as item codes starting with `AB`, names containing `SQL`, or codes of exactly three characters. Unlike the `=` comparison, `LIKE` treats certain characters in the pattern as **wildcards**. Consequently, a percent sign `%` or underscore `_` appearing in data can cause a query to match more values than intended if not handled properly.

The `ESCAPE` clause defines a character used to turn `%` and `_` from **wildcards** into **literal characters to match**. This lesson focuses on syntax, pattern interpretation, combining with `ESCAPE`, effects of `NULL` and collation, passing patterns safely from applications, and differences across database management systems (DBMSs).

## 1. How does LIKE operate on a pattern?

The common form in a `SELECT` query is:

```sql
SELECT column_name
FROM table_name
WHERE column_name LIKE 'pattern';
```

The left-hand expression is the value to test; the right-hand side is the **string pattern**. The DBMS determines whether the value matches **the entire pattern**. To describe a substring appearing anywhere, we deliberately place wildcards around the target text.

| Pattern | Meaning | Example matching values |
| --- | --- | --- |
| `'AB'` | Exact pattern `AB`, per DBMS/collation comparison rules | `AB` |
| `'AB%'` | Starts with `AB`, followed by 0 or more characters | `AB`, `AB1`, `ABCD` |
| `'%AB'` | Ends with `AB` | `AB`, `XAB` |
| `'%AB%'` | Contains `AB` anywhere | `AB`, `XABY` |
| `'A_B'` | `A`, followed by exactly one character, then `B` | `A1B`, `A_B` |
| `'A__B'` | `A`, followed by exactly two characters, then `B` | `A12B` |
| `'___'` | Exactly three characters per DBMS character-counting rules | `ABC`, `123` |
| `'%'` | Any string, including empty string; does not match `NULL` | `''`, `ABC` |

The examples below run directly on **PostgreSQL** without creating a table:

```sql
SELECT
    'AB' LIKE 'AB%'     AS prefix_exact,
    'AB123' LIKE 'AB%'  AS prefix_longer,
    'ZABZ' LIKE '%AB%'  AS contains_ab,
    'A7B' LIKE 'A_B'    AS one_character_between,
    'A77B' LIKE 'A_B'   AS two_characters_not_one;
```

The first four expressions return `TRUE`, and the last returns `FALSE`. When a pattern has wildcards, the arbitrary portion can be any length with `%`, whereas **each `_` stands for exactly one character per DBMS semantics**.

> Column and table names in some following examples are illustrative. The hands-on section in section 11 creates a complete dataset to run sequentially on PostgreSQL.

## 2. Two fundamental wildcards: % and _

### The percent sign %: zero or more characters

`%` matches a string of **0 or more characters**, so `'AB%'` also matches `'AB'`.

```sql
-- Find product codes starting with AB:
SELECT product_code
FROM products
WHERE product_code LIKE 'AB%';

-- Find codes ending with 01:
SELECT product_code
FROM products
WHERE product_code LIKE '%01';

-- Find all names containing the text SQL:
SELECT product_name
FROM products
WHERE product_name LIKE '%SQL%';
```

In the last example, `'%SQL%'` only checks for the contiguous character sequence `SQL`. It is not natural-language word search: it does not strip diacritics automatically, find synonyms, or rank by relevance.

### The underscore _: exactly one character

`_` matches **exactly one character** and cannot match an empty string.

```sql
SELECT
    'A1' LIKE 'A_'    AS one_character,
    'A12' LIKE 'A_'   AS too_many,
    'A' LIKE 'A_'     AS missing_character,
    'A12' LIKE 'A__'  AS two_characters;
```

In PostgreSQL, the results are `TRUE`, `FALSE`, `FALSE`, `TRUE`, respectively.

Some combined patterns:

| Pattern | Meaning |
| --- | --- |
| `'A_%'` | Starts with `A`, with **at least one** character following |
| `'_AB%'` | Has at least one character before `AB`, then anything |
| `'AB__'` | Exactly four characters, first two are `AB` |
| `'%_X'` | Ends with `X` and has at least one character before `X` |
| `'%__%'` | Has at least two characters |
| `'A_%Z'` | Starts with `A`, ends with `Z`, and has at least one character in between |

Do not confuse `_` with **underscores in column names**, such as `product_code`. An underscore in an **identifier** is not a wildcard; it only carries special meaning **inside a `LIKE` pattern**.

### "One character" and Unicode

In Unicode data, "one character" in SQL does not necessarily equal "one visual symbol seen by a user." An accented letter may be stored as a single precomposed code point or as a base character plus a combining mark; compound emoji can have multiple code points. How `_` matches is determined by the DBMS, encoding, and in some engines by collation. If a requirement asks for "exactly three user-perceived characters," you must define the **grapheme cluster** concept and application handling separately; never assume `LIKE '___'` counts three graphemes across every engine.

## 3. LIKE matches the whole value, not a substring automatically

This is a common beginner mistake:

```sql
-- PostgreSQL:
SELECT
    'SQL Server' LIKE 'SQL' AS match_entire_value,
    'SQL Server' LIKE 'SQL%' AS match_prefix,
    'SQL Server' LIKE '%SQL%' AS match_anywhere,
    'Intro to SQL' LIKE '%SQL' AS match_suffix;
```

`'SQL Server' LIKE 'SQL'` returns `FALSE` because the remainder ` Server` is not consumed by the pattern. The other three expressions return `TRUE`.

Comparing the meanings of filter styles:

| Condition | Question answered |
| --- | --- |
| `name = 'SQL'` | Does the value equal `SQL` under equality rules? |
| `name LIKE 'SQL'` | Does the value match the **wildcard-free** pattern `SQL`? |
| `name LIKE 'SQL%'` | Does it start with `SQL`? |
| `name LIKE '%SQL%'` | Does it contain the substring `SQL`? |
| `name LIKE '%SQL'` | Does it end with `SQL`? |

`LIKE` and `=` with a wildcard-free pattern can differ in cases involving trailing whitespace, data types, collation, or DBMS rules. Do not mechanically replace `=` with `LIKE` when testing an **exact** identifier key.

## 4. When % and _ are real data: using ESCAPE

Suppose an item code literally looks like `A_1`, a percentage label is `100%`, or `!` appears in a name. To match those characters **literally**, we must prevent the `LIKE` parser from treating them as wildcards.

Common syntax:

```sql
expression LIKE 'pattern' ESCAPE '!'
```

In this example, `!` is the **pattern escape character**. When placed before `%` or `_`, it makes that wildcard be interpreted literally.

| Pattern with `ESCAPE '!'` | Matches | Does not match |
| --- | --- | --- |
| `'A!_1'` | `A_1` | `AB1`, `A%1` |
| `'A!%1'` | `A%1` | `A_1`, `AX1` |
| `'100!%'` | `100%` | `1000` |
| `'A!!B'` | `A!B` | `A_B` |
| `'%!%%'` | Any string containing `%` | Strings without `%` |
| `'%!_%'` | Any string containing `_` | Strings without `_` |
| `'%!!%'` | Any string containing `!` | Strings without `!` |

Read each case carefully:

- `!%` means a **literal % sign**, not a wildcard.
- `!_` means a **literal _ sign**, not a wildcard.
- `!!` means a **literal ! sign**, because the escape character itself must also be escaped when it appears in the pattern.
- `%` **without a preceding !** still acts as a wildcard.

PostgreSQL example:

```sql
SELECT
    'A_1' LIKE 'A!_1' ESCAPE '!' AS underscore_literal,
    'AX1' LIKE 'A!_1' ESCAPE '!' AS not_underscore,
    'A%1' LIKE 'A!%1' ESCAPE '!' AS percent_literal,
    'A!B' LIKE 'A!!B' ESCAPE '!' AS escape_character_literal,
    '20% off' LIKE '%!%%' ESCAPE '!' AS contains_percent;
```

The literal-match expressions return `TRUE`; `'AX1' LIKE 'A!_1' ESCAPE '!'` returns `FALSE`.

### A pattern can combine literal characters and wildcards

```sql
-- Starts with the exact two characters A_, followed by any number of characters:
SELECT product_code
FROM products
WHERE product_code LIKE 'A!_%' ESCAPE '!';

-- Contains the exact sequence A% anywhere:
SELECT product_code
FROM products
WHERE product_code LIKE '%A!%%' ESCAPE '!';
```

The pattern `'A!_%'` reads as:

```text
A    ! _    %
|     |     |
|     |     +--- wildcard: 0 or more trailing characters
|     +--------- literal _ sign
+--------------- literal letter A

Matching values: A_, A_1, A_2026
Non-matching: AX1, A%1
```

This is the benefit of `ESCAPE`: **disable only the wildcards that must be treated as data**, while keeping other wildcards active to match prefixes, suffixes, or substrings.

## 5. Rules for choosing the ESCAPE character and common pitfalls

Normally, the argument after `ESCAPE` must represent **a single character** per DBMS rules. You can choose `!`, `#`, or another supported character; choosing `!` is often convenient to avoid backslash differences across systems.

```sql
-- Two conceptually equivalent approaches:
SELECT 'A_1' LIKE 'A!_1' ESCAPE '!' AS using_bang;
SELECT 'A_1' LIKE 'A#_1' ESCAPE '#' AS using_hash;
```

If the pattern needs to contain **the escape character itself**, double it:

```sql
-- Find a literal ! at any position:
SELECT 'A!B' LIKE '%!!%' ESCAPE '!' AS has_bang;
```

Never leave the escape character at the end of the pattern without a character following it to escape:

```sql
-- Invalid pattern rule: trailing ! is not followed by an escaped character.
-- On PostgreSQL, LIKE can raise an error at runtime:
-- SELECT 'A!' LIKE 'A!' ESCAPE '!';
```

Some escape combinations are invalid or handled differently across DBMSs. Place the escape character only before `%`, `_`, or the escape character itself; do not put `!` before arbitrary letters out of programming-language habit.

### LIKE ESCAPE vs. SQL string literal escaping

A statement has **two layers of interpretation**:

1. The SQL parser reads `'A!_%'` into a **string value** containing the characters `A`, `!`, `_`, `%`.
2. The `LIKE` operator reads **that string value** as a pattern, using `ESCAPE '!'` to recognize `!_` as a literal underscore.

Example containing a single quote inside the search data itself:

```sql
-- Want to find names containing the exact substring O'Brien (where ' is data).
-- Inside a SQL literal, a ' in data must be written as ''.
SELECT customer_name
FROM customers
WHERE customer_name LIKE '%O''Brien%';
```

The apostrophe in `O'Brien` must be **doubled inside the SQL literal**. It is not a `LIKE` wildcard, so `ESCAPE` is not needed to handle the apostrophe in this example.

Conversely, searching for literal `%` or `_` in text cannot be solved just by doubling quotes: you must handle **`LIKE` wildcards** via `ESCAPE` or a DBMS-specific mechanism.

## 6. NULL, NOT LIKE, and three-valued logic

In SQL, comparing with `LIKE` against `NULL` typically returns the logical result **UNKNOWN**. Rows with `NULL` are not selected by `WHERE`, even when the pattern is `'%'`.

```sql
-- PostgreSQL:
SELECT
    'ABC' LIKE 'A%' AS normal_match,
    CAST(NULL AS VARCHAR(30)) LIKE 'A%' AS missing_value,
    'ABC' LIKE CAST(NULL AS VARCHAR(30)) AS missing_pattern;
```

`normal_match` is `TRUE`; the other two expressions are `NULL` (UNKNOWN state), not `FALSE`.

The same happens with `NOT LIKE`:

```sql
SELECT note_text
FROM products
WHERE note_text NOT LIKE '%!%%' ESCAPE '!';
```

This selects **non-NULL** values that do not contain `%`. It **does not** return rows with `note_text IS NULL` because `NOT UNKNOWN` is still UNKNOWN.

To include rows without notes as well:

```sql
SELECT note_text
FROM products
WHERE note_text NOT LIKE '%!%%' ESCAPE '!'
   OR note_text IS NULL;
```

One more point: in DBMSs that distinguish `''` from `NULL` such as PostgreSQL, `'' LIKE '%'` is `TRUE` while `NULL LIKE '%'` is UNKNOWN. **Oracle Database** currently treats empty strings as `NULL` in character-string contexts, so results involving empty strings must be checked specifically for Oracle.

## 7. Case sensitivity, diacritics, and collation

`LIKE` does not carry a universal "always case-sensitive" or "always case-insensitive / accent-insensitive" rule across all DBMSs. Results are also shaped by **collation**, character types, engine versions, or comparison modes.

| DBMS | What to know when using LIKE |
| --- | --- |
| **PostgreSQL** | `LIKE` follows PostgreSQL semantics and collation; `ILIKE` is PostgreSQL-specific syntax for locale-based case-insensitive matching. |
| **MySQL / MariaDB** | `LIKE` is affected by the expression/column collation: many `_ci` collations are case-insensitive, while `_bin` or `_cs` collations behave differently. |
| **SQL Server** | Collation, often with `CI`/`CS` and `AI`/`AS` suffixes, governs comparison; T-SQL also supports bracket character-class patterns. |
| **SQLite** | Default `LIKE` is usually case-insensitive for basic ASCII, without full Unicode case folding; extensions like ICU can change this behavior. |
| **Oracle Database** | Comparison behavior depends on collation configuration, version, and active linguistic comparison rules. |

PostgreSQL example:

```sql
-- LIKE and ILIKE are two distinct operators in PostgreSQL:
SELECT
    'Sql' LIKE 'SQL' AS ordinary_like,
    'Sql' ILIKE 'SQL' AS ignore_case_like;

-- Find names with prefix Sql case-insensitively:
SELECT product_name
FROM products
WHERE product_name ILIKE 'sql%';
```

Do not assume `ILIKE` strips Vietnamese diacritics or performs fuzzy matching automatically. Case-insensitivity, accent-insensitivity, Unicode normalization, and fuzzy search are **distinct requirements**.

If an application needs exact matching rules, document the DBMS, version, collation, and test cases such as `'A'`/`'a'`, `'a'`/`'á'`, as well as precomposed vs. decomposed Unicode strings.

## 8. Distinguishing LIKE from equality and regular expressions

`LIKE` fits a simple set of patterns, but it is not a regular expression language.

| Goal | Use |
| --- | --- |
| Exact match to a code | `=` with suitable collation and data type |
| Starts with a prefix | `LIKE 'ABC%'` |
| Contains a substring | `LIKE '%ABC%'` |
| Exactly one arbitrary character | `LIKE '_'` |
| Match literal `%` or `_` | `LIKE ... ESCAPE '!'` |
| Multi-group patterns, `A` or `B` alternation, complex repetition | Check DBMS-specific regex features or another data model |
| Word/semantic/relevance-ranked text search | Full-text search or a dedicated search engine |

`^` and `$` are **not start/end anchors in LIKE** as in many regex engines. `*` also does not substitute for `%`. For example, `LIKE 'A*'` typically searches only for the two-character literal string `A*`, not "starts with A."

Example:

```sql
-- With LIKE, * is not a standard SQL wildcard:
SELECT
    'ABCD' LIKE 'A*' AS regex_assumption_wrong,
    'A*' LIKE 'A*' AS literal_star;
```

On PostgreSQL, the first expression is `FALSE` and the second is `TRUE`.

In SQL Server, T-SQL `LIKE` also supports bracket syntax like `[abc]`, `[a-z]`, and `[^abc]`. That is a **proprietary extension**; a T-SQL pattern with square brackets will not mean the same thing on PostgreSQL, MySQL, SQLite, or Oracle. If users can enter `[`/`]` in strings meant for literal matching on SQL Server, you must handle T-SQL `LIKE`'s special characters per SQL Server rules.

## 9. Using LIKE safely on application input

A very common scenario: an application accepts a user keyword and runs a query to find products whose names contain that keyword.

**Never concatenate keywords directly into SQL text**, because input may contain single quotes or SQL fragments leading to **SQL injection**.

```java
// Do not use this pattern with user input:
String sql = "SELECT * FROM products WHERE product_name LIKE '%"
        + userInput + "%'";
```

The safeguard for SQL syntax is **prepared statements and parameter binding**. Yet you must distinguish **two goals**:

1. **SQL injection safety:** pass the keyword into a placeholder rather than concatenating it into the statement.
2. **Literal search:** if `%`, `_`, or the escape character appears in the keyword, escape them before building the **pattern**.

Parameter binding alone only solves the first goal. For instance, if a user enters `A_1` and the app binds `'%A_1%'`, there is no SQL injection, yet `_` still acts as a wildcard, so results may include `AX1`.

### 9.1. Escaping into a literal pattern before binding

**Java JDBC with PostgreSQL** example (pattern escaping with `ESCAPE '!'` also works across many DBMSs supporting that syntax):

```java
// inputText is a user-entered search string, not SQL.
String inputText = "A_1";

// Escape the escape character first, then the two wildcards.
String escaped = inputText
        .replace("!", "!!")
        .replace("%", "!%")
        .replace("_", "!_");

// Append wildcards added deliberately by the APPLICATION for a "contains" search.
String likePattern = "%" + escaped + "%";

String sql = """
        SELECT product_id, product_name
        FROM products
        WHERE product_name LIKE ? ESCAPE '!'
        ORDER BY product_id
        """;

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, likePattern);

    try (ResultSet rs = statement.executeQuery()) {
        while (rs.next()) {
            System.out.println(rs.getLong("product_id")
                    + ": " + rs.getString("product_name"));
        }
    }
}
```

This example assumes `connection` is an active `java.sql.Connection`; `PreparedStatement`/`ResultSet` belong to `java.sql`. In production code, check for `null` input and manage connections, errors, and pagination per application requirements.

With `inputText = "A_1"`, `likePattern` becomes `"%A!_1%"`. This pattern matches **the exact substring `A_1`** anywhere in the name. It does not treat the user's `_` as a wildcard.

**Replacement order matters:** you must replace `!` with `!!` **before** inserting `!` before `%` or `_`. If done in reverse, replacing `!` last would double-escape the escape characters you just added, altering the pattern's meaning.

### 9.2. Separate search modes clearly

If the application lets users **write wildcard patterns themselves**, `%` and `_` may intentionally retain wildcard meaning by product design. Even then, still use prepared statements against SQL injection, document the search syntax, define the escape character, and constrain expensive queries if needed.

If the application only offers a **"Match the exact phrase I typed"** box, escape wildcards in user input for literal matching as in the Java example. The two modes serve different needs.

Note: replacing `!`, `%`, `_` applies to common SQL `LIKE` syntax. **SQL Server** adds `[...]` pattern syntax, so SQL Server applications must also handle T-SQL special characters when literal matching is desired; use escaping logic tailored to the target dialect.

## 10. Performance: which LIKE conditions can use an index?

A `LIKE` expression may scan many values to check the pattern. Index usability depends on wildcard position, index type, collation, DBMS, data distribution, and the execution plan.

| Pattern | Typical situation |
| --- | --- |
| `'ABC%'` | Has a **fixed prefix** `ABC`; a suitable B-tree index can support prefix lookup |
| `'ABC_'` | Has a fixed prefix plus a trailing wildcard; can leverage prefix conditions in some plans |
| `'A!_%' ESCAPE '!'` | Has a **literal** prefix `A_`; can act as a prefix condition |
| `'%ABC'` | Starts with a wildcard; standard B-tree indexes usually struggle to assist efficiently |
| `'%ABC%'` | Arbitrary-position substring search; usually requires specialized text-indexing techniques or scanning |
| `'%'` | Matches every non-`NULL` value; typically low selectivity |

PostgreSQL example:

```sql
EXPLAIN
SELECT product_id, product_code
FROM products
WHERE product_code LIKE 'AB%';

EXPLAIN
SELECT product_id, product_code
FROM products
WHERE product_code LIKE '%AB%';
```

In a small database, the optimizer may choose a **sequential scan** for both queries because it costs less than using an index. In PostgreSQL, to enable B-tree index usage for `LIKE 'prefix%'` under non-`C` collations, you may need an operator class such as `text_pattern_ops`/`varchar_pattern_ops` or an appropriate index strategy. That is an engine- and workload-specific decision, and does not mean adding any index makes every query faster.

For substring searches on large datasets, PostgreSQL offers the `pg_trgm` extension and matching index types to accelerate certain `LIKE`/`ILIKE` queries; other DBMSs have different mechanisms. Weigh storage cost, index write overhead, and extension availability before adopting it.

**Another note:** `LOWER(column) LIKE 'abc%'` or `ILIKE` may require dedicated index setups. If case-insensitive search is a goal, design the right collation or expression index upfront instead of blindly wrapping columns in functions and expecting old indexes to remain effective.

## 11. Complete hands-on practice on PostgreSQL

This section creates a separate `sql_like_lab` table in your practice database. The `SELECT` queries use `COLLATE "C"` on the code column where clear case-sensitive results are needed, avoiding assumptions about environment collations. If a table with the same name already exists, use another test database/schema or rename the table before running.

### 11.1. Creating the table and data

```sql
CREATE TABLE sql_like_lab (
    product_id   INTEGER PRIMARY KEY,
    product_code VARCHAR(20) NOT NULL,
    product_name VARCHAR(100) NOT NULL,
    note_text    VARCHAR(100)
);

INSERT INTO sql_like_lab
    (product_id, product_code, product_name, note_text)
VALUES
    (1,  'AB1',  'Basic shirt',    '20% off'),
    (2,  'AB12', 'Jacket',         'Code A_1'),
    (3,  'A_1',  'Sample shirt',   'Use ! to mark'),
    (4,  'A%1',  'Limited shirt',  NULL),
    (5,  'AX1',  'Bag A',          'Fast delivery'),
    (6,  'B01',  'Sneakers',       ''),
    (7,  'AB',   'Dress shirt',    'A!B'),
    (8,  'ab3',  'Sport shirt',    'On sale'),
    (9,  'ABC',  'Sweater',        '25% off'),
    (10, 'A!2',  'Printed shirt',  'x%y');
```

The table includes ordinary alphanumeric codes (`AB1`, `AX1`), literal wildcard characters in data (`A_1`, `A%1`), an escape character `A!2`, an empty string in row 6's `note_text`, and `NULL` in row 4's `note_text`.

### 11.2. Filtering by prefix and character count

```sql
-- Codes starting specifically with AB, case-sensitive:
SELECT product_id, product_code
FROM sql_like_lab
WHERE product_code COLLATE "C" LIKE 'AB%'
ORDER BY product_id;

-- Codes with AB followed by exactly one character:
SELECT product_id, product_code
FROM sql_like_lab
WHERE product_code COLLATE "C" LIKE 'AB_'
ORDER BY product_id;
```

Expected results:

| Condition | `product_id` |
| --- | --- |
| `LIKE 'AB%'` | 1, 2, 7, 9 |
| `LIKE 'AB_'` | 1, 9 |

`AB12` does not match `AB_` because it has **two characters** after `AB`; `AB` does not match because it has **0 characters** after `AB`. `ab3` matches neither pattern in the `COLLATE "C"` example due to case difference.

### 11.3. Observing the bug when forgetting ESCAPE

```sql
-- Wrong if only code A_1 is desired: _ here acts as a wildcard.
SELECT product_id, product_code
FROM sql_like_lab
WHERE product_code COLLATE "C" LIKE 'A_1'
ORDER BY product_id;
```

The query above matches three codes: `A_1` (id 3), `A%1` (id 4), and `AX1` (id 5). Because `_` stands for any single character, both the letter `X` and the `%` sign in the **data** are accepted.

Fix with `ESCAPE`:

```sql
-- Match literal _ only:
SELECT product_id, product_code
FROM sql_like_lab
WHERE product_code COLLATE "C" LIKE 'A!_1' ESCAPE '!'
ORDER BY product_id;

-- Match literal % only:
SELECT product_id, product_code
FROM sql_like_lab
WHERE product_code COLLATE "C" LIKE 'A!%1' ESCAPE '!'
ORDER BY product_id;

-- Match literal ! only:
SELECT product_id, product_code
FROM sql_like_lab
WHERE product_code COLLATE "C" LIKE 'A!!2' ESCAPE '!'
ORDER BY product_id;
```

The three queries return `product_id` 3, 4, and 10, respectively.

### 11.4. Finding special characters at any position

```sql
-- Notes containing a literal percent sign %:
SELECT product_id, note_text
FROM sql_like_lab
WHERE note_text LIKE '%!%%' ESCAPE '!'
ORDER BY product_id;

-- Notes containing a literal underscore _:
SELECT product_id, note_text
FROM sql_like_lab
WHERE note_text LIKE '%!_%' ESCAPE '!'
ORDER BY product_id;

-- Notes containing a literal escape character !:
SELECT product_id, note_text
FROM sql_like_lab
WHERE note_text LIKE '%!!%' ESCAPE '!'
ORDER BY product_id;
```

Expected results:

| Character searched | `product_id` |
| --- | --- |
| `%` | 1, 9, 10 |
| `_` | 2 |
| `!` | 3, 7 |

The `%` wildcards on **both ends** of `'%!%%'` search at any position. The `!%` in the middle is a single percent sign to match literally.

### 11.5. NOT LIKE and NULL

```sql
SELECT product_id, note_text
FROM sql_like_lab
WHERE note_text NOT LIKE '%!%%' ESCAPE '!'
ORDER BY product_id;

SELECT product_id, note_text
FROM sql_like_lab
WHERE note_text NOT LIKE '%!%%' ESCAPE '!'
   OR note_text IS NULL
ORDER BY product_id;
```

The first query excludes rows with `NULL` and rows containing `%`. The second query **additionally includes** the row with `note_text IS NULL` (id 4). The row with an empty string (id 6) is selected by both queries because it is a known string value that does not contain `%`.

### 11.6. Counting pattern-matching rows

```sql
SELECT
    COUNT(*) AS total_rows,
    COUNT(*) FILTER (
        WHERE product_code COLLATE "C" LIKE 'AB%'
    ) AS codes_starting_ab,
    COUNT(*) FILTER (
        WHERE note_text LIKE '%!%%' ESCAPE '!'
    ) AS notes_containing_percent,
    COUNT(note_text) AS non_null_notes
FROM sql_like_lab;
```

This uses PostgreSQL's `FILTER` syntax. With the sample data, the results are:

- `total_rows = 10`.
- `codes_starting_ab = 4`.
- `notes_containing_percent = 3`.
- `non_null_notes = 9` (the empty string is counted by `COUNT(column)` because it is not `NULL`).

### 11.7. Dropping the test table when no longer needed

```sql
-- Run only if you created sql_like_lab yourself for this lesson:
DROP TABLE sql_like_lab;
```

Never run `DROP TABLE` on real business tables or in a shared database.

## 12. Syntax and behavior differences across DBMSs

### PostgreSQL

PostgreSQL supports `LIKE`, `NOT LIKE`, `ILIKE`, and `ESCAPE`:

```sql
-- PostgreSQL:
SELECT 'A_1' LIKE 'A!_1' ESCAPE '!' AS literal_underscore;
SELECT 'Sql' ILIKE 'SQL' AS ignore_case;
```

In PostgreSQL, backslash can act as the default escape character in `LIKE` if `ESCAPE` is omitted. Meanwhile, how **backslashes inside SQL string literals** are interpreted depends on literal syntax and settings such as `standard_conforming_strings`. To keep this lesson clear and portable, all examples specify `ESCAPE '!'` explicitly, avoiding mixing SQL literal escaping with pattern escaping.

PostgreSQL also allows certain specific forms like `ESCAPE ''` to disable pattern escaping where supported; do not assume that syntax is portable across all DBMSs.

### MySQL and MariaDB

MySQL/MariaDB support `LIKE` and `ESCAPE`. When matching literal `%` and `_` in patterns:

```sql
-- MySQL / MariaDB:
SELECT 'A_1' LIKE 'A!_1' ESCAPE '!' AS literal_underscore;
SELECT 'A%1' LIKE 'A!%1' ESCAPE '!' AS literal_percent;
```

Case-matching outcomes depend on collation. In addition, backslash handling inside **string literals** and **`LIKE` patterns** can depend on `sql_mode`, especially `NO_BACKSLASH_ESCAPES`; verify before using examples involving `\`. Choosing `ESCAPE '!'` states the pattern's intent clearly without relying on default backslash behavior.

A practical note: MySQL and MariaDB differ across collations and versions. If a project requires accent-sensitive or accent-insensitive search, verify the **specific collation** rather than assuming `LIKE` strips Vietnamese diacritics automatically.

### SQL Server (T-SQL)

SQL Server supports `LIKE ... ESCAPE`:

```sql
-- SQL Server:
SELECT
    CASE
        WHEN N'A_1' LIKE N'A!_1' ESCAPE N'!' THEN 1
        ELSE 0
    END AS literal_underscore;
```

The `N` prefix creates a Unicode string literal in T-SQL. SQL Server also has special **bracket-pattern** characters such as `[A-Z]` or `[^0-9]`. Those are not part of standard SQL's two basic wildcards; therefore, a literal-input escaper for SQL Server must account for bracket rules. Never blindly apply code that only escapes `%`, `_`, and `!` from a PostgreSQL application.

SQL Server commonly uses collations to control case and accent sensitivity. A condition like `LIKE N'%Áo%'` can produce different results depending on the collation's `CI`/`CS` or `AI`/`AS` suffixes.

### SQLite

SQLite supports `LIKE` and the `ESCAPE` clause:

```sql
-- SQLite:
SELECT 'A_1' LIKE 'A!_1' ESCAPE '!' AS literal_underscore;
```

Default `LIKE` configuration typically performs case-insensitive matching for basic **ASCII**, without full Unicode case folding. SQLite can extend matching capabilities via extensions such as ICU, though not every build includes that extension by default.

When using `LIKE` with `ESCAPE`, specify the escape character explicitly and test with accented data to confirm the behavior of your SQLite build.

### Oracle Database

Oracle supports `LIKE ... ESCAPE`, for example:

```sql
-- Oracle Database; FROM DUAL works across many Oracle versions:
SELECT
    CASE
        WHEN 'A_1' LIKE 'A!_1' ESCAPE '!' THEN 'MATCH'
        ELSE 'NO MATCH'
    END AS matching_result
FROM DUAL;
```

Oracle has differences in collation, empty-string handling, and Unicode types. When matching by specific Unicode character/code-unit granularity is needed, Oracle also provides `LIKEC`, `LIKE2`, and `LIKE4` variants depending on version; do not treat them as portable syntax across other engines.

## 13. Common mistakes when using LIKE and ESCAPE

| Symptom | Cause | Solution |
| --- | --- | --- |
| `LIKE 'A_1'` also returns `AX1` | `_` is a single-character wildcard | `LIKE 'A!_1' ESCAPE '!'` |
| `LIKE '100%'` also matches `1000` | `%` is a multi-character wildcard | `LIKE '100!%' ESCAPE '!'` |
| `LIKE 'SQL'` fails to find `Intro SQL` | Pattern must match the entire string | `LIKE '%SQL%'` |
| `LIKE 'AB_'` does not match `AB` | `_` requires one character | Use `LIKE 'AB%'` if zero or more characters are allowed |
| `LIKE '%!%%'` is hard to read | Contains both wildcards and literal percent | Break pattern into `%` + `!%` + `%` |
| Pattern with literal `!` fails to match | `!` is defined as the escape character | Change `!` to `!!` in the pattern |
| `NOT LIKE` omits `NULL` rows | `UNKNOWN` is not selected by `WHERE` | Add `OR col IS NULL` if required by business logic |
| Results vary across DBMSs | Different collation, Unicode, or pattern syntax | Document DBMS/version/collation; test thoroughly |
| Form search returns too many rows when `%` is typed | User wildcards were not escaped | Bind parameter and escape `%`/`_`/escape char for literal search |
| SQL breaks or gets injected from input | Concatenating raw data into SQL text | Use prepared statements and parameter binding |
| Searching `'%abc%'` is slow on large tables | Leading wildcard usually cannot leverage standard B-trees | Evaluate specialized indexes/search strategies and execution plan |
| `\` causes unexpected results | String literal or LIKE escape rules differ by DBMS/mode | Use explicit `ESCAPE` and separate the two escape layers |

## 14. Practice exercises

### Exercise 1 — Interpreting wildcards

Given the strings `AB`, `AB1`, `AB12`, `A_1`, `AX1`, `A%1`, and `XYZ`, list which strings match each pattern below, assuming case-sensitive matching:

1. `'AB%'`
2. `'AB_'`
3. `'A_1'`
4. `'%1'`
5. `'A%'`

### Exercise 2 — Writing ESCAPE

Use `ESCAPE '!'` to write patterns for the requirements:

1. Product code **equals exactly** `A_1`.
2. Product code **starts** with the literal two characters `A%`.
3. Note **contains** a `%` sign anywhere.
4. Note **contains** an `_` sign anywhere.
5. Note **contains** an `!` sign anywhere.

### Exercise 3 — Distinguishing two escape layers

Why does `LIKE '%O''Brien%'` require two single quotes, while `LIKE '%!_%' ESCAPE '!'` uses `!`? In these two examples, which mark belongs to **SQL literal syntax** and which belongs to the **LIKE pattern**?

### Exercise 4 — NULL and NOT LIKE

A `notes` table has three rows: `note_text = '20% off'`, `note_text = 'Pending approval'`, and `note_text = NULL`. Write a condition to retrieve **notes not containing `%`**, **including records with missing notes**.

### Exercise 5 — Application search

A user enters `A_1` into a "Match exact phrase" box. Why can using `PreparedStatement` alone with pattern `'%A_1%'` still return wrong results? Write the correct pattern value with `ESCAPE '!'`.

### Exercise 6 — Performance and prefix conditions

Compare `WHERE product_code LIKE 'AB%'` with `WHERE product_code LIKE '%AB%'`: which generally has a better chance of using a B-tree index and why? What must you inspect before asserting that a query will use an index?

### Answer hints

1. `'AB%'`: `AB`, `AB1`, `AB12`; `'AB_'`: `AB1`; `'A_1'`: `A_1`, `AX1`, `A%1`; `'%1'`: `AB1`, `A_1`, `AX1`, `A%1`; `'A%'`: all strings starting with `A` in the list.
2. `LIKE 'A!_1' ESCAPE '!'`; `LIKE 'A!%%' ESCAPE '!'`; `LIKE '%!%%' ESCAPE '!'`; `LIKE '%!_%' ESCAPE '!'`; `LIKE '%!!%' ESCAPE '!'`.
3. `''` represents a single apostrophe inside a **SQL literal**; `!_` represents a literal underscore inside a **LIKE pattern** when `ESCAPE '!'` is specified.
4. `WHERE note_text NOT LIKE '%!%%' ESCAPE '!' OR note_text IS NULL`.
5. `PreparedStatement` protects SQL syntax, yet `_` inside the pattern still acts as a wildcard. The right pattern is `'%A!_1%'`.
6. `'AB%'` usually has a better chance of leveraging an index for a fixed prefix, whereas `'%AB%'` starts with a leading wildcard. You need to inspect the DBMS, index type/operator class, collation, data size, and `EXPLAIN`.

Understanding `LIKE` means understanding its **pattern language**: `%` allows an arbitrary-length substring, `_` requires exactly one character, and `ESCAPE` clarifies when those symbols must be treated as **literal data**. When queries are built from user input, always use SQL parameters and handle wildcards according to the search behavior the application promises.
