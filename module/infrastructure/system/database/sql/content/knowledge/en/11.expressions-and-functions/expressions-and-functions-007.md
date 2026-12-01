# Finding Positions, Splitting Strings, and Handling Regular Expressions Across SQL Dialects

In databases, text data is not limited to person names or descriptions. Many systems store **transaction codes** such as `ORD-2025-0017`, **email addresses** such as `an@example.com`, **tag lists** such as `sql|java|backend`, or **log lines** containing error codes and timestamps. When querying, we may need to locate where a delimiter appears, extract part of a string, split fields, validate a format, or replace segments matching a pattern.

SQL provides string functions for these tasks, but **function names, syntax, and regular expression (regex) capabilities vary across DBMSs**. For instance, PostgreSQL has `POSITION`, `SPLIT_PART`, and the `~` operator; MySQL has `LOCATE`, `SUBSTRING_INDEX`, and `REGEXP_SUBSTR`; SQL Server has `CHARINDEX` and `STRING_SPLIT`; Oracle has `INSTR` and the `REGEXP_*` family; SQLite offers `instr` and `substr` without a comparable built-in standard regex engine.

This lesson explains how to pick the right tool for three goals—**locate position → split strings → handle complex patterns**—with full hands-on practice in **PostgreSQL**, followed by comparisons with MySQL, SQL Server, Oracle Database, and SQLite.

## 1. Distinguishing Three Types of Tasks

| Need | Typical Approach | Example |
|---|---|---|
| **Find position** of a substring or delimiter | `POSITION`, `STRPOS`, `LOCATE`, `INSTR`, `CHARINDEX` | At which character position does `@` start in an email? |
| **Split strings by a fixed delimiter** | `SPLIT_PART`, `STRING_SPLIT`, `SUBSTRING_INDEX`, `SUBSTR`/`SUBSTRING` | Extract `2025` from `ORD-2025-0017` |
| **Validate, extract, or replace by pattern** | Regex: `REGEXP_LIKE`, `REGEXP_SUBSTR`, `REGEXP_REPLACE`, `~`, ... | Validate a code matching three letters, hyphen, four digits |

**Not every string search problem needs regex.** If you only want the substring after `@` or to split on a fixed `|`, position and splitting functions are usually easier to read. Regex fits when the target text **varies according to a rule**, such as "one or more digits", "arbitrary whitespace", or "code must match an entire format".

Before writing SQL, clarify:

1. Do you need a **position** (a number), an **extracted value** (a string), or **rows** produced by splitting?
2. Is there a single fixed delimiter or multiple variations?
3. If the delimiter is not found, should the result be `NULL`, the original string, or an error?
4. Can inputs be `NULL`, empty strings, or contain consecutive delimiters?
5. Which **DBMS and version** must run the query?

## 2. Sample Data for PostgreSQL Examples

Run the following statements in a **dedicated learning database**, for example via `psql` or a PostgreSQL SQL editor:

```sql
CREATE TABLE text_samples (
    id INTEGER PRIMARY KEY,
    external_code TEXT,
    tags TEXT,
    contact TEXT
);

INSERT INTO text_samples (id, external_code, tags, contact)
VALUES
    (1, 'ORD-2025-0017', 'sql|java|backend', 'an@example.com'),
    (2, 'ORD-2025-0018', 'database|report', 'binh@company.vn'),
    (3, 'REQ-2026-0005', 'sql|testing', 'not-an-email'),
    (4, 'ORD-2025-0020', NULL, NULL),
    (5, NULL, 'sql||advanced', 'chi@example.com');

SELECT id, external_code, tags, contact
FROM text_samples
ORDER BY id;
```

| id | external_code | tags | contact |
|---:|---|---|---|
| 1 | ORD-2025-0017 | sql\|java\|backend | an@example.com |
| 2 | ORD-2025-0018 | database\|report | binh@company.vn |
| 3 | REQ-2026-0005 | sql\|testing | not-an-email |
| 4 | ORD-2025-0020 | `NULL` | `NULL` |
| 5 | `NULL` | sql\|\|advanced | chi@example.com |

These cases are chosen deliberately: codes starting with `ORD` or `REQ`; tags with differing segment counts; row 5 containing **two consecutive `|` characters** creating an empty segment; an email missing `@`; and `NULL` cells. The query outputs below use these exact five rows.

## 3. Finding Substring Positions

### 3.1. POSITION and STRPOS in PostgreSQL

`POSITION` syntax:

```sql
POSITION(chuoi_can_tim IN chuoi_nguon)
```

Example:

```sql
SELECT POSITION('2025' IN 'ORD-2025-0017') AS pos_year;
-- 5

SELECT POSITION('-' IN 'ORD-2025-0017') AS first_dash;
-- 4
```

PostgreSQL also provides `STRPOS` with argument order **source string first, search string second**:

```sql
SELECT STRPOS('an@example.com', '@') AS at_pos;
-- 3
```

Position functions typically return the starting index of the **first match**. With PostgreSQL `POSITION` and `STRPOS`:

- Positions start at **1**, not 0 as in string indexing in many programming languages.
- If the pattern is **not found**, the result is **0**.
- If either the source string or search pattern is `NULL`, the result is **`NULL`**.

Test on the sample table:

```sql
SELECT
    id,
    external_code,
    POSITION('2025' IN external_code) AS year_pos,
    STRPOS(contact, '@') AS at_pos
FROM text_samples
ORDER BY id;
```

| id | year_pos | at_pos |
|---:|---:|---:|
| 1 | 5 | 3 |
| 2 | 5 | 5 |
| 3 | 0 | 0 |
| 4 | 5 | `NULL` |
| 5 | `NULL` | 4 |

**Distinguish `0` from `NULL`:** `0` means *a source string exists, but the pattern was not found*; `NULL` means *the input is unknown or missing*, so position cannot be determined.

### 3.2. Using Position to Filter Data

Find rows containing `@` in `contact`:

```sql
SELECT id, contact
FROM text_samples
WHERE POSITION('@' IN contact) > 0
ORDER BY id;
-- id: 1, 2, 5
```

The `> 0` condition excludes values without `@`. The row with `contact = NULL` is also excluded because `NULL > 0` evaluates to `UNKNOWN`, and `WHERE` keeps only `TRUE`.

**Containing `@` is not enough for a valid email.** The string `'a@@b'` also contains `@`; real email validation involves formatting rules, normalization, verification, and product requirements.

### 3.3. Combining POSITION with SUBSTRING

Extracting the part **before `@`**:

```sql
SELECT
    id,
    contact,
    CASE
        WHEN POSITION('@' IN contact) > 0
        THEN SUBSTRING(contact FROM 1 FOR POSITION('@' IN contact) - 1)
        ELSE NULL
    END AS local_part
FROM text_samples
ORDER BY id;
```

The results are **`an`, `binh`, `NULL`, `NULL`, `chi`**, respectively.

Here:

- `POSITION('@' IN contact)` finds the delimiter index.
- `SUBSTRING(contact FROM 1 FOR n)` extracts `n` characters starting at position 1.
- `CASE` invokes slicing only when the delimiter is found; if not found or data is missing, the result is `NULL`.

Extracting the part **after `@`**:

```sql
SELECT
    id,
    CASE
        WHEN STRPOS(contact, '@') > 0
        THEN SUBSTRING(contact FROM STRPOS(contact, '@') + 1)
        ELSE NULL
    END AS domain_part
FROM text_samples
ORDER BY id;
```

Results: **`example.com`, `company.vn`, `NULL`, `NULL`, `example.com`**.

If the delimiter is missing, naive expressions like `SUBSTRING(contact FROM STRPOS(contact, '@') + 1)` start at position 1 and return **the entire invalid string**. Wrapping with `CASE` handles that case intentionally.

## 4. Splitting Strings on a Fixed Delimiter

### 4.1. SPLIT_PART: Getting the Nth Segment in PostgreSQL

`SPLIT_PART` fits when you know the **delimiter** and want a segment by ordinal index:

```sql
SPLIT_PART(chuoi_nguon, dau_phan_cach, so_thu_tu)
```

`so_thu_tu` normally starts at **1**:

```sql
SELECT
    SPLIT_PART('ORD-2025-0017', '-', 1) AS loai,
    SPLIT_PART('ORD-2025-0017', '-', 2) AS nam,
    SPLIT_PART('ORD-2025-0017', '-', 3) AS so_hieu;
-- ORD | 2025 | 0017
```

No regex is needed for this simple format. Splitting directly on table data:

```sql
SELECT
    id,
    SPLIT_PART(external_code, '-', 1) AS prefix,
    SPLIT_PART(external_code, '-', 2) AS year_text,
    SPLIT_PART(external_code, '-', 3) AS serial_text
FROM text_samples
ORDER BY id;
```

For the three parts of `ORD-2025-0017`, the values are `ORD`, `2025`, and `0017`. They remain **strings**, so `0017` keeps its leading zeros. Using `CAST(... AS INTEGER)` turns `0017` into integer `17`; only convert types when business logic requires it.

### 4.2. Empty Segments Differ from Non-Existent Segments

Inspect tags:

```sql
SELECT
    SPLIT_PART('sql|java|backend', '|', 2) AS second_a,
    SPLIT_PART('sql||advanced', '|', 2) AS second_b,
    SPLIT_PART('sql|java', '|', 3) AS third_c;
```

| second_a | second_b | third_c |
|---|---|---|
| java | `''` | `''` |

In PostgreSQL, the second part of `sql||advanced` is an **empty string** due to two adjacent `|` delimiters. Meanwhile, the third part of `sql|java` does not exist, yet `SPLIT_PART` also returns an **empty string**. If these two cases must be distinguished, do not rely solely on `SPLIT_PART`; check delimiter counts or use an array/table representation with explicit data rules.

When `tags = NULL`, `SPLIT_PART(tags, '|', 1)` returns `NULL`, not an empty string. Never silently turn missing data into an empty tag without a business rule.

### 4.3. STRING_TO_ARRAY and UNNEST: Splitting into Multiple Rows

To parse all tags, PostgreSQL can split a string into an **array**:

```sql
SELECT STRING_TO_ARRAY('sql|java|backend', '|') AS tag_array;
-- {sql,java,backend}
```

To expand parts into **multiple rows** with ordinal numbers, combine `UNNEST` and `WITH ORDINALITY`:

```sql
SELECT
    t.id,
    x.ordinality AS tag_position,
    x.tag
FROM text_samples AS t
CROSS JOIN LATERAL
    UNNEST(STRING_TO_ARRAY(t.tags, '|'))
    WITH ORDINALITY AS x(tag, ordinality)
WHERE t.id IN (1, 5)
ORDER BY t.id, x.ordinality;
```

| id | tag_position | tag |
|---:|---:|---|
| 1 | 1 | sql |
| 1 | 2 | java |
| 1 | 3 | backend |
| 5 | 1 | sql |
| 5 | 2 | `''` |
| 5 | 3 | advanced |

`WITH ORDINALITY` adds the position column; `ORDER BY` at the end ensures deterministic row ordering. If `tags` is `NULL`, `UNNEST(STRING_TO_ARRAY(NULL, '|'))` yields no elements for `CROSS JOIN LATERAL`. To keep source rows without tags, consider `LEFT JOIN LATERAL ... ON TRUE`.

**Data modeling note:** if tags are frequently queried, filtered, or updated, a relational junction table `sample_tags(sample_id, tag)` is usually far better than stuffing all tags into one `|`-delimited text column. String splitting helps during external ingestion or cleaning legacy data, not always as an optimal storage design.

## 5. When Are Regular Expressions Needed?

**Regex** describes a **character pattern** rather than a fixed literal string. For example:

- `[0-9]`: one digit from 0 to 9.
- `[0-9]{4}`: exactly four consecutive digits.
- `[A-Z]+`: one or more letters from A to Z.
- `^` and `$`: start and end of string anchors (check anchor and multiline semantics per engine).
- `(...)`: capturing group, often used to extract matched subparts.
- `[[:space:]]*`: zero or more whitespace characters per supported POSIX character classes.

Common pattern symbols:

| Pattern Symbol | Common Meaning | Illustration |
|---|---|---|
| `^ABC` | Starts with ABC | `ABC-01` |
| `XYZ$` | Ends with XYZ | `01-XYZ` |
| `[0-9]` | One ASCII digit | `7` |
| `[A-Z]{3}` | Three uppercase ASCII letters | `ORD` |
| `.` | One character per regex engine rules | `a` |
| `*` | Repeat 0 or more times | `a*` |
| `+` | Repeat 1 or more times | `a+` |
| `?` | Optional (0 or 1 time) | `a?` |
| `(foo\|bar)` | Either branch | `foo` or `bar` |
| `[^|]+` | One or more characters other than `|` | `java` |

Regex has many **dialects**: engines can differ on Unicode classes, group backreferences, lookarounds, case-insensitive flags, newline handling, or character escaping. A pattern that works in PostgreSQL does not automatically carry identical semantics in MySQL, Oracle, or SQL Server.

### 5.1. LIKE Is Not Regex

SQL `LIKE` supports two standard wildcards:

- `%`: zero or more characters.
- `_`: exactly one character.

Example:

```sql
SELECT id, external_code
FROM text_samples
WHERE external_code LIKE 'ORD-%'
ORDER BY id;
-- id: 1, 2, 4
```

This searches for a **fixed prefix**, requiring no regex. In regex, `.*` matches an arbitrary sequence of characters; `LIKE`'s `%` **does not mean the same thing** in regex. Never mix `LIKE` and regex patterns as if they shared syntax.

## 6. Regex in PostgreSQL: Matching, Extracting, Replacing, and Splitting

### 6.1. Validating That an Entire String Matches a Format

Suppose valid order codes must follow the form:

```text
ORD-YYYY-NNNN

Example: ORD-2025-0017
```

Where `YYYY` and `NNNN` each have exactly four digits. PostgreSQL uses the `~` operator for case-sensitive regex matching:

```sql
SELECT id, external_code
FROM text_samples
WHERE external_code ~ '^ORD-[0-9]{4}-[0-9]{4}$'
ORDER BY id;
-- id: 1, 2, 4
```

Explanation:

- `^ORD-` requires the code to start with exact `ORD-`.
- `[0-9]{4}` requires four digits.
- The next `-` is a literal hyphen delimiter.
- `[0-9]{4}$` requires four trailing digits and the end of the string.

Without `^` or `$` anchors, regex can match **a substring** inside a longer string, allowing codes with extra prefixes or suffixes to pass. For whole-string format validation, anchors are critical.

Useful PostgreSQL operators:

| Operator | Meaning |
|---|---|
| `text ~ pattern` | Matches regex, case-sensitive |
| `text ~* pattern` | Matches regex, case-insensitive |
| `text !~ pattern` | Does not match regex, case-sensitive |
| `text !~* pattern` | Does not match regex, case-insensitive |

When `external_code` is `NULL`, standard match operators return `NULL`/`UNKNOWN`, so `WHERE` excludes the row. If business rules treat `NULL` as invalid, express it as:

```sql
WHERE external_code IS NULL
   OR external_code !~ '^ORD-[0-9]{4}-[0-9]{4}$'
```

On the sample data, this returns **id 3 and id 5**. The output reflects both error types: wrong format and missing code.

### 6.2. Extracting a Regex Match

PostgreSQL's `SUBSTRING(... FROM pattern)` has a regex variant:

```sql
SELECT
    id,
    external_code,
    SUBSTRING(external_code FROM '[0-9]{4}$') AS last_four_digits
FROM text_samples
ORDER BY id;
```

| id | last_four_digits |
|---:|---|
| 1 | 0017 |
| 2 | 0018 |
| 3 | 0005 |
| 4 | 0020 |
| 5 | `NULL` |

Extraction returns a **string**, so leading zeros are preserved. Note that this query also extracts the last four digits of the `REQ` code; **successfully extracting a fragment does not prove the whole code matches `ORD`**. When format validity matters, validate the entire string first.

To capture multiple groups, PostgreSQL provides `REGEXP_MATCH`:

```sql
SELECT
    id,
    REGEXP_MATCH(
        external_code,
        '^([A-Z]+)-([0-9]{4})-([0-9]{4})$'
    ) AS code_parts
FROM text_samples
WHERE id = 1;
-- code_parts: {ORD,2025,0017}
```

Parentheses create **three capturing groups**: prefix, year, and serial number. `REGEXP_MATCH` returns a **text array** in PostgreSQL; to project them into three columns, index the array elements (PostgreSQL arrays are 1-based by default). If there is no match or the input is `NULL`, the result is `NULL`.

### 6.3. Replacing All Regex Matches

`REGEXP_REPLACE` substitutes segments matching a pattern:

```sql
SELECT REGEXP_REPLACE('a1b2c3', '[0-9]', '', 'g') AS letters_only;
-- abc
```

In PostgreSQL, the `'g'` argument is the **global** flag: replace **all** matches, not just the first. Compare:

```sql
SELECT
    REGEXP_REPLACE('a1b2c3', '[0-9]', '') AS first_only,
    REGEXP_REPLACE('a1b2c3', '[0-9]', '', 'g') AS every_match;
-- first_only: ab2c3
-- every_match: abc
```

Another scenario is normalizing whitespace in input text:

```sql
SELECT REGEXP_REPLACE(
    '  SQL   and    Database  ',
    '[[:space:]]+',
    ' ',
    'g'
) AS normalized_spaces;
-- ' SQL and Database ' (still has one leading and one trailing space)
```

To also strip leading and trailing whitespace, wrap with `BTRIM(...)`:

```sql
SELECT BTRIM(REGEXP_REPLACE(
    '  SQL   and    Database  ',
    '[[:space:]]+',
    ' ',
    'g'
)) AS normalized_text;
-- 'SQL and Database'
```

These operations only change the **expression result**. To update stored table data, use `UPDATE ... SET col = REGEXP_REPLACE(...)` after verifying scope and business rules.

### 6.4. Splitting on Multiple Delimiters

If data uses both commas and semicolons with arbitrary surrounding spaces, a single fixed delimiter is insufficient. PostgreSQL provides:

```sql
SELECT REGEXP_SPLIT_TO_TABLE(
    'sql, java; database',
    '[[:space:]]*[,;][[:space:]]*'
) AS token;
```

The result has three rows: **`sql`**, **`java`**, **`database`**.

Here:

- `[,;]` matches either a comma or a semicolon.
- `[[:space:]]*` on both sides consumes whitespace adjacent to the delimiter.
- `REGEXP_SPLIT_TO_TABLE` returns **multiple rows**; `REGEXP_SPLIT_TO_ARRAY` returns an **array**.

Splitting on a fixed `|` can also be written:

```sql
SELECT REGEXP_SPLIT_TO_ARRAY('sql|java|backend', '[|]');
-- {sql,java,backend}
```

In regex, `|` means **alternation (OR)**. Placing it inside a character class `[|]` matches a **literal vertical bar**, avoiding confusion with the regex operator.

### 6.5. Extracting Multiple Matches

When text contains multiple IDs, `REGEXP_MATCHES` with flag `'g'` can return multiple rows:

```sql
SELECT REGEXP_MATCHES(
    'id=12; id=34; id=56',
    'id=([0-9]+)',
    'g'
) AS captured_id;
```

The result is three array rows: **`{12}`**, **`{34}`**, **`{56}`**. This is a **set-returning function**, unlike `REGEXP_MATCH` which returns only the first match. If an application needs a list of match positions and contents, select functions suited to your PostgreSQL version and desired output structure.

## 7. Syntax Comparison Across SQL Dialects

To avoid memorizing one statement and misapplying it on another DBMS, review common equivalents:

| DBMS | Find Substring Position | Split String | Typical Regex |
|---|---|---|---|
| **PostgreSQL** | `POSITION(sub IN s)`, `STRPOS(s, sub)` | `SPLIT_PART`, `STRING_TO_ARRAY`, `REGEXP_SPLIT_TO_TABLE` | `~`, `~*`, `REGEXP_MATCH`, `REGEXP_REPLACE` |
| **MySQL 8.0** | `LOCATE(sub, s)`, `INSTR(s, sub)` | `SUBSTRING_INDEX`; nest multiple calls for Nth part | `REGEXP_LIKE`, `REGEXP_SUBSTR`, `REGEXP_INSTR`, `REGEXP_REPLACE` |
| **SQL Server** | `CHARINDEX(sub, s)` | `STRING_SPLIT` returns rows; `SUBSTRING` + `CHARINDEX` for a specific part | Native regex depends on version/platform; `LIKE`/`PATINDEX` are not full regex |
| **Oracle Database** | `INSTR(s, sub[, start[, occurrence]])` | `SUBSTR`, `INSTR`, `REGEXP_SUBSTR` | `REGEXP_LIKE`, `REGEXP_SUBSTR`, `REGEXP_INSTR`, `REGEXP_REPLACE` |
| **SQLite** | `instr(s, sub)` | `substr`, recursive CTE, or application-layer parsing | No full regex suite built in by default; requires extensions/UDFs |

Most position functions in the table above **index characters from 1** and return **0 when not found**; nevertheless, check behavior on empty strings, `NULL`, start positions, binary types, and Unicode characters for the **specific function and version**. Argument order also differs: MySQL's `LOCATE(sub, s)` is the **reverse** of PostgreSQL's `STRPOS(s, sub)`.

### 7.1. MySQL 8.0: LOCATE, SUBSTRING_INDEX, and REGEXP_*

Finding position:

```sql
-- MySQL
SELECT LOCATE('2025', 'ORD-2025-0017') AS pos_year;
-- 5

SELECT INSTR('an@example.com', '@') AS at_pos;
-- 3
```

`LOCATE(substr, str[, pos])` allows passing a starting search position. `INSTR(str, substr)` takes the source string as its first argument.

To extract the second part in a `|`-delimited string:

```sql
-- MySQL
SELECT SUBSTRING_INDEX(
    SUBSTRING_INDEX('sql|java|backend', '|', 2),
    '|',
    -1
) AS second_tag;
-- java
```

`SUBSTRING_INDEX(str, delim, count)` with `count > 0` returns everything **to the left of the `count`-th occurrence** of the delimiter; with `count < 0`, it takes from the right. Nesting two calls can extract the Nth part. However, if the string **lacks enough delimiters**, some cases return the whole source string or an unexpected slice; validate format before treating it as a general parser.

MySQL 8.0 provides Unicode-capable regex functions:

```sql
-- MySQL 8.0
SELECT REGEXP_LIKE(
    'ORD-2025-0017',
    '^ORD-[0-9]{4}-[0-9]{4}$'
) AS valid_code;
-- 1 (true)

SELECT REGEXP_SUBSTR(
    'ORD-2025-0017',
    '[0-9]{4}$'
) AS serial_text;
-- 0017

SELECT REGEXP_REPLACE('a1b2c3', '[0-9]', '') AS letters_only;
-- abc
```

**Difference from PostgreSQL:** `REGEXP_REPLACE` in MySQL 8.0 replaces **all matches by default**; PostgreSQL needs the `'g'` flag in its three-argument form to replace all occurrences. MySQL regex functions accept additional position, occurrence, and `match_type` parameters depending on the function; for example, `'i'` or `'c'` flags control case sensitivity. Behavior also depends on string type and collation, so never assume regex rules match PostgreSQL.

### 7.2. SQL Server: CHARINDEX, STRING_SPLIT, PATINDEX

Finding position:

```sql
-- SQL Server
SELECT CHARINDEX('2025', 'ORD-2025-0017') AS pos_year;
-- 5

SELECT CHARINDEX('@', 'not-an-email') AS at_pos;
-- 0
```

`CHARINDEX(expressionToFind, expressionToSearch[, start_location])` takes the search pattern first and the source string second.

Splitting a list into **multiple rows**:

```sql
-- SQL Server 2022+ and platforms supporting enable_ordinal
SELECT value, ordinal
FROM STRING_SPLIT('sql|java|backend', '|', 1)
ORDER BY ordinal;
```

| value | ordinal |
|---|---:|
| sql | 1 |
| java | 2 |
| backend | 3 |

`STRING_SPLIT` takes a source string and delimiter; **the row order returned by `STRING_SPLIT` is not guaranteed**. The third parameter `1` enables the `ordinal` column on **supporting versions** (such as SQL Server 2022+ with compatible configuration); add `ORDER BY ordinal` to preserve original order. Older versions may not support the third argument or provide `ordinal`.

`PATINDEX` finds positions using **`LIKE` patterns**, not a full regex engine:

```sql
-- SQL Server
SELECT PATINDEX('%[0-9]%', 'code-A7') AS first_digit_pos;
-- 7
```

Here `[0-9]` belongs to **SQL Server `LIKE` pattern syntax** and does not imply `PATINDEX` supports `+`, `{4}`, capturing groups, or lookarounds. Newer SQL Server versions/platforms may add native regex functions; check **version, compatibility level, and feature documentation** before use rather than assuming all SQL Server instances either support or lack regex.

### 7.3. Oracle Database: INSTR, SUBSTR, and REGEXP_SUBSTR

Finding position:

```sql
-- Oracle
SELECT INSTR('ORD-2025-0017', '2025') AS pos_year
FROM dual;
-- 5
```

`INSTR(source, substring[, position[, occurrence]])` can locate the **Nth occurrence** and control search direction via `position`. `SUBSTR(source, start[, length])` extracts a substring by position.

To extract the second part using regex:

```sql
-- Oracle
SELECT REGEXP_SUBSTR('sql|java|backend', '[^|]+', 1, 2) AS second_tag
FROM dual;
-- java
```

The pattern `[^|]+` matches **one or more non-`|` characters**. It **skips empty segments**: for `sql||advanced`, the second match of this pattern is `advanced`, not the empty string between the two bars. If empty segments must be preserved, use a different splitting technique and define rules clearly.

A few regex functions:

```sql
-- Oracle
SELECT REGEXP_SUBSTR(
    'ORD-2025-0017',
    '[0-9]{4}$'
) AS serial_text
FROM dual;
-- 0017

SELECT REGEXP_REPLACE(
    'a1b2c3',
    '[0-9]',
    ''
) AS letters_only
FROM dual;
-- abc
```

In Oracle, `REGEXP_REPLACE` replaces all matches by default when occurrence is omitted. Another nuance: in many Oracle character operations, **the empty string `''` is treated as `NULL`**; therefore distinguishing empty segments from missing values can differ from PostgreSQL. Always test edge cases before porting a parser across DBMSs.

### 7.4. SQLite: instr, substr, and Default Regex Limitations

SQLite provides two core functions:

```sql
-- SQLite
SELECT instr('ORD-2025-0017', '2025') AS pos_year;
-- 5

SELECT substr('ORD-2025-0017', 5, 4) AS year_text;
-- 2025
```

`instr` returns the first match position (1-based) or 0 if not found; `substr` extracts a substring by position. SQLite has no universal built-in `SPLIT_PART` or `STRING_SPLIT`. If you must split into rows purely in SQLite SQL, you can use a **recursive CTE**:

```sql
-- SQLite: split string on | and preserve order
WITH RECURSIVE parts(pos, rest, part) AS (
    SELECT 0, 'sql|java|backend|', NULL
    UNION ALL
    SELECT
        pos + 1,
        substr(rest, instr(rest, '|') + 1),
        substr(rest, 1, instr(rest, '|') - 1)
    FROM parts
    WHERE rest <> ''
)
SELECT pos, part
FROM parts
WHERE pos > 0
ORDER BY pos;
```

Results: `(1, sql)`, `(2, java)`, `(3, backend)`. Here we append a trailing `|` so the algorithm captures the last element. This snippet illustrates a simple single-character delimiter case; for large datasets, empty inputs, complex delimiters, or performance needs, choose a more suitable strategy.

SQLite has `REGEXP` syntax as an extension hook, but **no `regexp` implementation is built in across all standard builds**. Using it requires registering a user-defined function or extension. Never rely on regex availability when deploying to another SQLite environment unless extensions are controlled.

## 8. Differences to Understand Before Porting Dialects

### 8.1. Starting Position and Not-Found Return Value

| Case | Typical Result | Example Function |
|---|---|---|
| Pattern at the first character | `1` | `POSITION('A' IN 'ABC')` |
| Pattern in the middle | Position `>= 2` | `STRPOS('ABC', 'B') = 2` |
| Pattern absent from non-null string | `0` | `CHARINDEX('@', 'abc') = 0` |
| Source string is `NULL` | `NULL` | `STRPOS(NULL, '@')` |

Never treat 0 as the first character position. With Unicode data, character counts, code points, bytes, and lengths can vary across data types and functions. Do not mix `LENGTH`/`CHAR_LENGTH`, byte lengths, `SUBSTRING`, and positions returned from another function if they use different units.

### 8.2. Escaping Rules in SQL Strings and Regex

A regex passes through **two syntax layers**: the SQL string literal and the regex language. For instance, `|` means **OR** in regex, so `[|]` can be used to match a literal `|`. Backslashes `\` also have their own escaping rules depending on DBMS, SQL string mode, and regex engine.

To keep examples portable and simple, this lesson uses `[0-9]` and `[[:space:]]` rather than assuming every dialect handles `\d` or `\s` identically. When writing complex regexes, test backslash, single-quote, and special-character escaping on the **actual target DBMS**, not only in a web regex tester.

### 8.3. Empty Strings, NULL, and Empty Split Segments

Three cases can carry distinct meanings:

| Input | Example Meaning |
|---|---|
| `NULL` | No source string |
| `''` | String exists but is empty |
| `'a||c'` | Three split positions, with the second segment empty |

PostgreSQL distinguishes `NULL` from `''`; Oracle typically treats `''` as `NULL` for character strings. Some split functions may **skip** empty segments. When handling formatted data across DBMSs, explicitly define how missing and empty parts are represented.

### 8.4. Case Sensitivity and Collation

`'abc'` vs. `'ABC'` may be treated as equal or different depending on data type, collation, function, and flags. For regex:

- PostgreSQL has `~` and `~*` to choose case-sensitive or case-insensitive matching.
- MySQL `REGEXP_LIKE` accepts `match_type`, and collation also affects behavior.
- Oracle `REGEXP_LIKE` supports matching parameters such as `'i'` for case-insensitive matching under applicable rules.
- SQL Server `CHARINDEX` and `PATINDEX` depend on collation; native regex (where available) must be checked in version docs.

Never treat `LOWER` or an `'i'` flag as an absolute guarantee across all Unicode alphabets. For business identifiers, standardize storage formatting and matching rules.

### 8.5. A Valid Regex on One DBMS May Fail or Differ Elsewhere

Engines differ on capturing groups, backreferences, lookahead/lookbehind, Unicode character classes, multiline mode, global flags, and pattern length limits. For example:

- PostgreSQL requires the `'g'` flag for `REGEXP_REPLACE` to replace **all** matches in its standard extended signature.
- MySQL 8.0 and Oracle replace all matches by default in their respective functions.
- `PATINDEX` in SQL Server uses `LIKE`-style patterns and does not replace full regex capabilities.
- SQLite requires an extension or application-supplied function for regex.

Thus, when porting a query to another DBMS, verify **both output semantics and edge cases**, not just function names.

## 9. Business Examples: Parsing Codes and Input Data

### 9.1. Accept Only Pattern-Valid Codes, Then Split Parts

Suppose a system only processes codes matching `ORD-YYYY-NNNN`. Use regex to **validate**, then a simple split function to **extract parts**:

```sql
-- PostgreSQL
SELECT
    id,
    external_code,
    SPLIT_PART(external_code, '-', 2) AS year_text,
    SPLIT_PART(external_code, '-', 3) AS serial_text
FROM text_samples
WHERE external_code ~ '^ORD-[0-9]{4}-[0-9]{4}$'
ORDER BY id;
```

| id | external_code | year_text | serial_text |
|---:|---|---|---|
| 1 | ORD-2025-0017 | 2025 | 0017 |
| 2 | ORD-2025-0018 | 2025 | 0018 |
| 4 | ORD-2025-0020 | 2025 | 0020 |

This is a very practical pairing: **regex for format validation**, **`SPLIT_PART` for known-position extraction**. Splitting without validating first can let malformed strings yield plausible-looking segments.

### 9.2. Extracting Domains from Emails for Preliminary Statistics

```sql
-- PostgreSQL
WITH parsed AS (
    SELECT
        id,
        CASE WHEN STRPOS(contact, '@') > 0
             THEN SUBSTRING(contact FROM STRPOS(contact, '@') + 1)
             ELSE NULL
        END AS domain_part
    FROM text_samples
)
SELECT domain_part, COUNT(*) AS contact_count
FROM parsed
WHERE domain_part IS NOT NULL
GROUP BY domain_part
ORDER BY contact_count DESC, domain_part;
```

Results:

| domain_part | contact_count |
|---|---:|
| example.com | 2 |
| company.vn | 1 |

This is only **exploratory counting on strings containing `@`**, not full email validation. Production data must handle multiple `@` signs, empty domains, whitespace, internationalized domains, and verification rules.

### 9.3. Cleaning Input Codes Does Not Mean Data Is Valid

Strip all non-alphanumeric characters:

```sql
-- PostgreSQL: illustrative string transformation example
SELECT REGEXP_REPLACE(
    'AB-12 / 34',
    '[^A-Za-z0-9]',
    '',
    'g'
) AS compact_code;
-- AB1234
```

This can help when a code convention allows stripping delimiters, but it can also **merge distinct values** into the same string. For example, `'AB-12'` and `'AB 12'` both become `'AB12'`. Never apply automatic stripping to business keys without defining collision rules and uniqueness risks.

## 10. Performance and Safety in String Processing

### 10.1. Prefer the Simplest Expression That Solves the Problem

If the filter is a fixed prefix, `LIKE 'ORD-%'` is easier to understand than regex `'^ORD-.*'`. If there is one fixed delimiter, `SPLIT_PART` or `SUBSTRING_INDEX` is usually more readable than a long regex. It also makes code easier to port across dialects and test.

Regex can be expensive on long strings or large row counts, especially with patterns featuring heavy branching and nested quantifiers. Never assume a regex is fast just because the SQL is short. Measure execution plans and runtime on representative data.

### 10.2. Functions on Columns and Index Usage

Example:

```sql
-- PostgreSQL
WHERE LOWER(contact) = 'an@example.com'
```

`LOWER(contact)` computes an expression over the column value. A standard B-tree index on `contact` **does not necessarily** serve this condition directly; you may need an expression index, an appropriate data type/collation, or another lookup strategy. Similarly, regex searches are not guaranteed to use regular B-tree indexes.

PostgreSQL offers specialized index types and extensions for certain text searches, though the right choice depends on query patterns, data, write volume, and optimizer plans. Small practice tables do not need indexes; on large systems, check `EXPLAIN` and benchmark on representative data before tuning.

### 10.3. Never Concatenate User Input Directly into SQL

If a user supplies a search pattern or lookup value, the application must use **prepared statements / parameterized queries**. Example with JDBC:

```java
String sql = """
    SELECT id, contact
    FROM text_samples
    WHERE contact LIKE ?
    ORDER BY id
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, "%@example.com");
    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            System.out.println(rs.getInt("id") + ": "
                    + rs.getString("contact"));
        }
    }
}
```

This Java snippet requires a `Connection` and JDBC imports to run completely. Parameterization prevents values from being parsed as SQL syntax. However, if users enter raw **`LIKE` patterns or regex**, parameterization **does not disable wildcards/metacharacters within the pattern language itself**; the application must decide whether users search literals or supply patterns, and enforce length and complexity limits when needed.

### 10.4. Do Not Use Regex as a Substitute for Data Modeling

A `tags` column holding `sql|java|backend` may be convenient for sample input, yet if the system needs to query "all articles tagged Java", enforce foreign keys to a tag catalog, delete one tag, or build indexes, a **relational junction table** is usually better.

Similarly, an invoice code may be formatted from independent fields (`type`, `year`, `serial`), but **re-parsing a concatenated string** should not always be the source of truth for business logic. Store meaningful attributes in dedicated columns and format the display string when needed.

## 11. Common Pitfalls

**Confusing 0-based and 1-based positions.** SQL text functions usually return 1 for the first character and 0 for "not found". Never use 0 as the initial index when calling `SUBSTRING`.

**Swapping argument order across dialects.** PostgreSQL `STRPOS(source, needle)`, MySQL `LOCATE(needle, source)`, and SQL Server `CHARINDEX(needle, source)` do not share parameter order. Check function signatures.

**Splitting strings without checking structure.** If delimiters are missing, functions may return the entire string or empty strings, causing application bugs. Define handling for missing segments.

**Assuming empty strings and NULL behave identically.** PostgreSQL separates the two; Oracle has major differences. Empty split segments require explicit handling.

**Assuming SUBSTRING_INDEX and SPLIT_PART share the same syntax.** `SPLIT_PART` selects the Nth segment from the left; `SUBSTRING_INDEX` slices left/right by delimiter count and often requires nesting twice to grab a middle segment.

**Using literal `|` directly in regex when splitting.** In many regex engines, `|` means alternation. Use `[|]` or engine-appropriate escaping.

**Confusing LIKE with regex.** `LIKE 'ORD-%'` uses `%`; regex `'^ORD-.*'` uses `.*`. SQL Server's `PATINDEX` is also not full regex.

**Forgetting global replacement.** PostgreSQL `REGEXP_REPLACE` without the `'g'` flag replaces only the first match; MySQL/Oracle have their own defaults and parameters.

**Confusing partial regex matches with whole-string format checks.** A pattern `[0-9]{4}` finds four digits anywhere in the string; validating `ORD-YYYY-NNNN` requires proper start/end anchors.

**Ignoring DBMS versions.** Certain regex functions or ordinal output in split functions exist only in newer versions. Queries that run on a dev machine may fail on older production versions.

## 12. Practice Exercises

### Exercise 1 — Finding Position and Distinguishing Not-Found from NULL

On `text_samples`, run:

```sql
SELECT id,
       POSITION('2025' IN external_code) AS pos
FROM text_samples
ORDER BY id;
```

Predict `pos` for ids 1 through 5. **Answer:** `5, 5, 0, 5, NULL`. Explain why id 3 returns 0 while id 5 returns `NULL`.

### Exercise 2 — Splitting Parts from an Identifier

Write a query returning `prefix`, `year_text`, and `serial_text` for valid `ORD-YYYY-NNNN` codes using `SPLIT_PART`. Filter for valid rows using regex.

```sql
SELECT id,
       SPLIT_PART(external_code, '-', 1) AS prefix,
       SPLIT_PART(external_code, '-', 2) AS year_text,
       SPLIT_PART(external_code, '-', 3) AS serial_text
FROM text_samples
WHERE external_code ~ '^ORD-[0-9]{4}-[0-9]{4}$'
ORDER BY id;
```

**Answer:** ids **1, 2, 4**; `serial_text` values are `0017`, `0018`, and `0020`, respectively. Being strings, they retain leading zeros.

### Exercise 3 — Empty Segments When Splitting

On `tags = 'sql||advanced'`:

```sql
SELECT
    SPLIT_PART('sql||advanced', '|', 1) AS part_1,
    SPLIT_PART('sql||advanced', '|', 2) AS part_2,
    SPLIT_PART('sql||advanced', '|', 3) AS part_3;
```

**Answer:** `'sql'`, `''`, `'advanced'`. Explain why empty segments should not be silently dropped when positional ordinals carry meaning.

### Exercise 4 — Validating Codes with Regex

Given the values:

```text
ORD-2025-0017
ORD-25-0017
XORD-2025-0017
ORD-2025-0017-extra
REQ-2026-0005
```

With pattern `^ORD-[0-9]{4}-[0-9]{4}$`, **only the first string** is valid. Identify the defect in each remaining string: too few year digits, extra prefix, extra suffix, and wrong code prefix.

### Exercise 5 — Dialect-Specific Regex Replacement

To turn `'a1b2c3'` into `'abc'`, write solutions for PostgreSQL, MySQL 8.0, and Oracle:

```sql
-- PostgreSQL
SELECT REGEXP_REPLACE('a1b2c3', '[0-9]', '', 'g');

-- MySQL 8.0
SELECT REGEXP_REPLACE('a1b2c3', '[0-9]', '');

-- Oracle
SELECT REGEXP_REPLACE('a1b2c3', '[0-9]', '') FROM dual;
```

Explain why PostgreSQL requires the `'g'` flag in this example while the other two syntaxes replace all matches by default.

### Exercise 6 — Splitting into Rows While Preserving Order

Use `STRING_TO_ARRAY`, `UNNEST`, and `WITH ORDINALITY` to split `'sql|java|backend'` into three rows with ordinals 1, 2, 3. Then test `'sql||advanced'` and observe the empty second segment.

On SQL Server 2022+ with the corresponding feature, write the equivalent using `STRING_SPLIT('sql|java|backend', '|', 1)` and `ORDER BY ordinal`. Explain why you should not trust returned row order without `ORDER BY`.

### Exercise 7 — Choosing the Right Solution Instead of Defaulting to Regex

For each requirement below, pick an approach:

1. Extract the year from strings already validated as `ORD-YYYY-NNNN`: use **`SPLIT_PART`** or an equivalent split function.
2. Validate that an entire string has three letters, `-`, and four digits: use **anchored regex**.
3. Find codes starting with `ORD-`: **`LIKE 'ORD-%'`** is usually sufficient.
4. Query and manage tags across millions of articles: consider a **relational tag table**, rather than relying on string splitting in every query.

## Conclusion

When processing text in SQL, choose the tool based on **the nature of the question**:

- **Finding positions:** use `POSITION`/`STRPOS`, `LOCATE`/`INSTR`, `CHARINDEX`, or `instr` per DBMS; remember 1-based indexing and `0` for not found.
- **Splitting strings:** use `SPLIT_PART`, `STRING_TO_ARRAY`, `SUBSTRING_INDEX`, `STRING_SPLIT`, or `SUBSTR`/`INSTR`; decide how missing delimiters, empty segments, and ordering are handled.
- **Complex patterns:** use regex to match, extract, replace, and split by rule; pay attention to syntax, flags, engine behavior, and dialect versions.

In production applications, what matters is not just writing an expression that runs, but **preserving accurate data semantics when encountering `NULL`, empty strings, Unicode characters, and malformed inputs**. Use simple functions when sufficient, validate format before extracting, verify DBMS versions, and test boundary cases so queries stay readable, maintainable, and consistent across environments.
