# String Functions, Concatenation Operators, and Collation Rules

In a sales system, two customer names might differ only in casing; a product SKU might contain an underscore; an address might be entered using precomposed Unicode or combining diacritics. Reports need names sorted according to user language, while APIs must join first and last names without injecting the literal word `NULL` in between.

All of these requirements involve **character strings**, yet SQL has no single uniform set of rules across every database management system. Functions have different names, index positions can differ, concatenation handles `NULL` differently, and **collation** governs comparison, sorting, and sometimes how `LIKE` or `UNIQUE` behave.

This lesson, **"String Functions, Concatenation Operators, and Collation Rules,"** belongs to the **Cross-Database SQL** chapter of the **Database SQL** module. It explains common functions and differences across **PostgreSQL, MySQL, SQL Server, Oracle Database, and SQLite**, focusing on:

- String length: characters, bytes, and Unicode units.
- Substring extraction, searching, replacement, trimming, and normalization.
- Concatenation via operators or functions, especially behavior with `NULL`.
- Character sets, encodings, collations, and rules for casing, accents, and whitespace.
- Unicode normalization, indexing, comparisons, `ORDER BY`, and uniqueness.
- Bind parameters, wildcards, SQL injection, and multi-dialect testing.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish fixed-length, variable-length, and large-text string types.
2. Choose functions that measure length in **characters** versus **bytes**.
3. Use function groups for slicing, searching, replacing, trimming, and concatenating strings.
4. Explain why the same concatenation can return `NULL` or an empty string across different engines.
5. Distinguish **character set/encoding** from **collation**.
6. Read collation suffixes such as `CI`, `CS`, `AI`, `AS`, and `BIN`/`BIN2` where supported.
7. Understand how collation affects comparisons, `ORDER BY`, `GROUP BY`, `LIKE`, and `UNIQUE`.
8. Recognize differences between bytes, code points, and grapheme clusters.
9. Handle Unicode, Vietnamese diacritics, and empty strings deliberately.
10. Avoid raw string concatenation of inputs; use bind parameters and proper pattern escaping.
11. Design indexes aligned with your desired search and sort collations.
12. Write deliberate SQL when porting across PostgreSQL, MySQL, SQL Server, Oracle, and SQLite.

## 2. Strings in SQL: Data Types Before Functions

Common string types:

| Type | Typical Meaning | When to Use |
| --- | --- | --- |
| **CHAR(n)** | Fixed-length string, potentially space-padded | Fixed-width codes |
| **VARCHAR(n)** | Variable-length string with a limit | Names, emails, bounded codes |
| **NCHAR/NVARCHAR** | Dedicated Unicode types on some engines, notably SQL Server | Multilingual content in SQL Server |
| **TEXT/CLOB** | Long text; storage details depend on engine | Article bodies, long notes |

Identical type names do not guarantee identical limits or encodings across engines:

- PostgreSQL provides **text**, **varchar(n)**, and **char(n)**; `text`/`varchar` store Unicode according to the database encoding.
- MySQL provides **CHAR/VARCHAR/TEXT** paired with column-level character sets and collations.
- SQL Server provides **char/varchar** and **nchar/nvarchar**; `varchar` can also store UTF-8 when paired with a UTF-8 collation.
- Oracle provides **CHAR/VARCHAR2/NCHAR/NVARCHAR2/CLOB/NCLOB** with dedicated character-set rules.
- SQLite uses the **TEXT** storage class under dynamic typing; declaring `VARCHAR(n)` does not enforce length `n` like other RDBMSs.

### 2.1. CHAR and VARCHAR Are Not Identical

With `CHAR(n)`, the engine typically pads unused positions with spaces to a fixed width per type rules. `VARCHAR` stores variable-length strings.

~~~sql
CREATE TABLE code_demo (
    country_code CHAR(2),
    display_name VARCHAR(100)
);
~~~

`CHAR` fits two-letter country codes; user names fit `VARCHAR`. However, comparing strings with trailing spaces depends on type, collation, and engine. Never assume trailing spaces are always preserved or always ignored across all comparisons.

### 2.2. Length Limits Are Not Uniform

The parameter in `VARCHAR(n)` can measure characters or bytes depending on RDBMS and type. In Oracle, declarations can specify **BYTE** or **CHAR** semantics; in SQL Server, `varchar`/`nvarchar` limits follow distinct byte rules; SQLite does not enforce `VARCHAR(n)` as an automatic constraint.

If length is a business rule, add explicit constraints or validate in both the application and database using the exact unit required.

## 3. Three Length Concepts: Bytes, Code Points, and Graphemes

A string displayed to a user does not always map 1-to-1 to a byte or a unit counted by SQL string functions.

Examples:

~~~text
A
é
e + combining acute accent
🇻🇳
👩‍💻
~~~

These strings can differ in byte count, Unicode code point count, and **grapheme cluster** count.

| Unit | Description | Used For |
| --- | --- | --- |
| **Byte** | Encoded storage unit | Storage and network payload size |
| **Unicode code point** | A single Unicode scalar value | Certain RDBMS string measurements |
| **Grapheme cluster** | Closest to a user-perceived character | UI character limits, cursor movement, deletion |

A precomposed vs. decomposed accented letter can consist of a base letter plus combining marks. Emoji can combine multiple code points via variation selectors or zero-width joiners. Hence, **`CHAR_LENGTH` does not automatically equal the number of user-perceived characters**.

## 4. String Length Functions by Engine

Familiar functions do not share the same names:

| Goal | PostgreSQL | MySQL | SQL Server | Oracle | SQLite |
| --- | --- | --- | --- | --- | --- |
| Character length | `CHAR_LENGTH` / `CHARACTER_LENGTH` | `CHAR_LENGTH` | `LEN` | `LENGTH` | `length` |
| Byte length | `OCTET_LENGTH` | `LENGTH` | `DATALENGTH` | `LENGTHB` | `length(BLOB)` / byte expression |
| Specific Unicode units | Depends on type/encoding | By character set | `DATALENGTH`/`LEN` and `SC` collations | `LENGTHC`/`LENGTH2`/`LENGTH4` | `length(TEXT)` by code point |

### 4.1. PostgreSQL

~~~sql
SELECT
    CHAR_LENGTH('cà phê') AS char_count,
    OCTET_LENGTH('cà phê') AS byte_count;
~~~

- **CHAR_LENGTH** counts characters per PostgreSQL's database encoding rules.
- **OCTET_LENGTH** returns byte count.

In a UTF-8 database, accented characters take multiple bytes. The two values are not equal.

### 4.2. MySQL

~~~sql
SELECT
    CHAR_LENGTH('cà phê') AS char_count,
    LENGTH('cà phê') AS byte_count;
~~~

In MySQL, **CHAR_LENGTH** counts characters according to the character set; **LENGTH** returns byte count. The same string can yield different `LENGTH` values when columns or literals use different character sets.

### 4.3. SQL Server

~~~sql
SELECT
    LEN(N'cà phê') AS len_value,
    DATALENGTH(N'cà phê') AS bytes_value;
~~~

- **LEN** counts characters while ignoring trailing spaces.
- **DATALENGTH** returns the number of bytes stored for the expression.
- For `NVARCHAR`, storage generally uses UTF-16 code units; supplementary characters may require `SC`-enabled collations for counting/slicing functions to behave as expected.

Never use `LEN` to measure storage size.

### 4.4. Oracle

~~~sql
SELECT
    LENGTH('cà phê') AS char_length,
    LENGTHB('cà phê') AS byte_length,
    LENGTHC('cà phê') AS complete_char_length,
    LENGTH2('cà phê') AS ucs2_length,
    LENGTH4('cà phê') AS ucs4_length
FROM dual;
~~~

Oracle provides multiple measurements:

- **LENGTH:** length in characters of the character set.
- **LENGTHB:** byte count.
- **LENGTHC:** Unicode complete characters as defined by Oracle.
- **LENGTH2:** UCS2 code units.
- **LENGTH4:** UCS4 code units.

`LENGTHC`/`LENGTH2`/`LENGTH4` have restrictions with certain LOB types and character sets; check your exact Oracle version when using them in production designs.

### 4.5. SQLite

~~~sql
SELECT
    length('cà phê') AS text_length,
    length(CAST('cà phê' AS BLOB)) AS byte_length;
~~~

For `TEXT`, **length** counts Unicode code points as defined by SQLite, stopping at the first `NUL` character if `U+0000` appears. For `BLOB`, `length` returns byte count.

### 4.6. Do Not Use Byte Count to Cap UI Characters

If the requirement is "display name up to 30 user-visible characters," a byte-counting function can truncate Unicode text mid-character. Conversely, if the limit is network payload or column byte capacity, bytes are the metric to enforce.

**The measurement unit must match the business requirement.**

## 5. Substring Extraction: SUBSTRING, SUBSTR, LEFT, and RIGHT

All engines provide slicing functions, yet names, parameters, and indexing rules differ.

| Engine | Common Functions |
| --- | --- |
| PostgreSQL | `SUBSTRING`, `SUBSTR`, `LEFT`, `RIGHT` |
| MySQL | `SUBSTRING`/`SUBSTR`, `LEFT`, `RIGHT` |
| SQL Server | `SUBSTRING`, `LEFT`, `RIGHT` |
| Oracle | `SUBSTR`, `SUBSTRB`, `SUBSTRC`, `SUBSTR2`, `SUBSTR4` |
| SQLite | `substr`, `substring` (alias in supported versions) |

### 5.1. PostgreSQL

~~~sql
SELECT
    SUBSTRING('PostgreSQL' FROM 1 FOR 4) AS first_four,
    LEFT('PostgreSQL', 4) AS left_four,
    RIGHT('PostgreSQL', 3) AS right_three;
~~~

Results: **Post**, **Post**, **SQL**.

Function-call style is also supported:

~~~sql
SELECT SUBSTRING('Database' FROM 5) AS tail_text;
~~~

### 5.2. MySQL

~~~sql
SELECT
    SUBSTRING('PostgreSQL', 1, 4) AS first_four,
    LEFT('PostgreSQL', 4) AS left_four,
    RIGHT('PostgreSQL', 3) AS right_three,
    SUBSTRING('PostgreSQL', -3) AS from_end;
~~~

MySQL uses 1-based start positions; negative positions in `SUBSTRING` count backward from the end of the string.

### 5.3. SQL Server

~~~sql
SELECT
    SUBSTRING(N'PostgreSQL', 1, 4) AS first_four,
    LEFT(N'PostgreSQL', 4) AS left_four,
    RIGHT(N'PostgreSQL', 3) AS right_three;
~~~

SQL Server uses 1-based start positions. `SUBSTRING` has strict rules on start/length across character/binary expressions; consult your version's docs before relying on omitted lengths or negative values.

### 5.4. Oracle

~~~sql
SELECT
    SUBSTR('PostgreSQL', 1, 4) AS first_four,
    SUBSTR('PostgreSQL', -3) AS right_three
FROM dual;
~~~

Oracle provides `SUBSTRB`, `SUBSTRC`, `SUBSTR2`, and `SUBSTR4` to slice by bytes, complete characters, UCS2, or UCS4 units where supported.

### 5.5. SQLite

~~~sql
SELECT
    substr('PostgreSQL', 1, 4) AS first_four,
    substr('PostgreSQL', -3) AS right_three;
~~~

SQLite `substr` supports negative start indices counting from the end. Verify start positions and lengths carefully when porting across engines.

### 5.6. Off-by-One Trap

Java's `String.substring(start, end)` uses **0-based** indexing with an exclusive end index; SQL `SUBSTRING` is generally **1-based** with a length argument. Never transfer indices directly without converting conventions.

~~~text
Java: substring(0, 4)  → first four characters
SQL:  SUBSTRING(x, 1, 4) → first four characters
~~~

## 6. Finding Substring Positions

Position-finding functions typically return a **1-based starting index**, or `0` when not found; verify each engine individually.

| Engine | Function | General Arguments |
| --- | --- | --- |
| PostgreSQL | `POSITION(sub IN str)`, `STRPOS(str, sub)` | Substring, source string |
| MySQL | `LOCATE(sub, str)`, `INSTR(str, sub)` | Substring, source string |
| SQL Server | `CHARINDEX(sub, str [, start])` | Substring, source, start position |
| Oracle | `INSTR(str, sub [, start [, occurrence]])` | Source, substring, start, occurrence |
| SQLite | `instr(str, sub)` | Source string, substring |

### 6.1. PostgreSQL

~~~sql
SELECT
    POSITION('SQL' IN 'PostgreSQL') AS pos_position,
    STRPOS('PostgreSQL', 'SQL') AS pos_strpos,
    STRPOS('PostgreSQL', 'Oracle') AS not_found;
~~~

The starting position of `SQL` in `PostgreSQL` is **8**; not found returns **0**.

### 6.2. MySQL

~~~sql
SELECT
    LOCATE('SQL', 'PostgreSQL') AS pos_locate,
    INSTR('PostgreSQL', 'SQL') AS pos_instr;
~~~

Notice the reversed argument order between `LOCATE` and `INSTR`.

### 6.3. SQL Server

~~~sql
SELECT
    CHARINDEX(N'SQL', N'PostgreSQL') AS pos_sql,
    CHARINDEX(N'Oracle', N'PostgreSQL') AS not_found;
~~~

`CHARINDEX` returns `0` when not found. You can pass `start_location` to begin searching from a specific offset.

### 6.4. Oracle

~~~sql
SELECT
    INSTR('PostgreSQL SQL', 'SQL') AS first_pos,
    INSTR('PostgreSQL SQL', 'SQL', 1, 2) AS second_pos
FROM dual;
~~~

Oracle `INSTR` accepts an `occurrence` parameter to locate the second, third, etc. match, and supports backward searching via negative `start` values per Oracle rules.

### 6.5. SQLite

~~~sql
SELECT
    instr('PostgreSQL', 'SQL') AS pos_sql,
    instr('PostgreSQL', 'Oracle') AS not_found;
~~~

### 6.6. Never Assume Position Searches Are Case-Insensitive

These functions match according to the expression's comparison/collation rules. If business logic requires case-insensitive matching, specify the collation or normalize inputs explicitly. Never generalize from a local dev machine's result to assume every environment shares the same collation.

## 7. Replacing Substrings: REPLACE and TRANSLATE

**REPLACE** substitutes every occurrence of a substring with a replacement string.

~~~sql
-- PostgreSQL example
SELECT REPLACE(
    'SQL, PostgreSQL, MySQL',
    'SQL',
    'DATABASE'
) AS replaced;
~~~

Output:

~~~text
DATABASE, PostgreDATABASE, MyDATABASE
~~~

`REPLACE` operates strictly on substrings; it has no concept of word boundaries. To replace only standalone `SQL` words, use tokenization, regex, or appropriate logic instead of plain `REPLACE`.

### 7.1. TRANSLATE

PostgreSQL, Oracle, and some other engines provide `TRANSLATE` to map characters positionally:

~~~sql
-- PostgreSQL / Oracle-style example
SELECT TRANSLATE('abc123', 'abc', 'ABC');
~~~

Result: **ABC123**. `TRANSLATE` maps individual characters from a source character set; `REPLACE` substitutes multi-character substrings. MySQL and older SQL Server versions lack identical `TRANSLATE` syntax; SQL Server introduced `TRANSLATE` in SQL Server 2017.

### 7.2. Do Not Use REPLACE for Ad-Hoc Linguistic Normalization

~~~sql
SELECT REPLACE('cà phê', 'à', 'a');
~~~

This only replaces the exact specified character sequence. It does not handle:

- Precomposed vs. decomposed combining diacritics.
- Other accented characters.
- Upper/lower casing.
- Synonyms or punctuation.
- Homoglyphs with distinct code points.

Multilingual text normalization requires an explicit Unicode/locale policy, not an unprincipled chain of `REPLACE` calls.

## 8. TRIM, LTRIM, and RTRIM

Trimming functions strip characters from the beginning and/or end of a string:

~~~sql
SELECT
    TRIM('   SQL   ') AS both_sides,
    LTRIM('   SQL') AS left_side,
    RTRIM('SQL   ') AS right_side;
~~~

### 8.1. TRIM Does Not Remove Every Whitespace Character

Never assume default `TRIM` strips all of these:

- Tabs.
- Newlines.
- Non-breaking spaces (`NBSP`).
- Thin spaces.
- Zero-width characters.
- Arbitrary Unicode whitespace.

Many engines strip only ASCII space by default or a specific character set per syntax. When sanitizing inputs from diverse sources, define the exact character list explicitly and test it.

### 8.2. Syntax by Engine

PostgreSQL supports:

~~~sql
SELECT TRIM(BOTH 'x' FROM 'xxxSQLxxx');
~~~

MySQL shares similar syntax:

~~~sql
SELECT TRIM(BOTH 'x' FROM 'xxxSQLxxx');
~~~

SQL Server provides `TRIM` in supported versions alongside `LTRIM`/`RTRIM`; newer versions extend character removal arguments.

~~~sql
SELECT TRIM('   SQL   ');
~~~

Oracle:

~~~sql
SELECT TRIM(BOTH 'x' FROM 'xxxSQLxxx')
FROM dual;
~~~

SQLite provides `trim(X [, Y])`, `ltrim`, and `rtrim`, where `Y` is a set of characters to strip per function rules:

~~~sql
SELECT trim('xxxSQLxxx', 'x');
~~~

Never assume argument `Y` always means "longest substring match"; in most trim functions, it specifies a **set of characters** to strip from the ends.

## 9. String Concatenation: Operators and Functions

This is one of the easiest places for cross-database differences to cause bugs.

| Engine | Common Operator | Concatenation Functions |
| --- | --- | --- |
| PostgreSQL | `\|\|` | `concat`, `concat_ws` |
| MySQL | `CONCAT_WS`; `\|\|` is logical OR by default unless SQL mode changes it | `CONCAT`, `CONCAT_WS` |
| SQL Server | `+` | `CONCAT`, `CONCAT_WS` |
| Oracle | `\|\|` | `CONCAT` (two args), or `\|\|` |
| SQLite | `\|\|` | `concat`, `concat_ws` in supported versions |

### 9.1. PostgreSQL: || and concat

~~~sql
SELECT
    'SQL' || ' ' || 'Guide' AS operator_result,
    concat('SQL', ' ', 'Guide') AS function_result,
    concat_ws(' ', 'SQL', 'Guide') AS ws_result;
~~~

All three return **SQL Guide**.

With `NULL`:

~~~sql
SELECT
    'SQL' || NULL::TEXT AS operator_null,
    concat('SQL', NULL::TEXT, 'Guide') AS concat_value,
    concat_ws(' ', 'SQL', NULL::TEXT, 'Guide') AS ws_value;
~~~

- The **`||`** operator yields `NULL` if either side is `NULL`.
- **`concat`** treats `NULL` arguments as empty strings.
- **`concat_ws`** uses the first argument as a separator and skips subsequent `NULL` arguments.

### 9.2. MySQL: CONCAT and CONCAT_WS

~~~sql
SELECT
    CONCAT('SQL', ' ', 'Guide') AS normal_concat,
    CONCAT('SQL', NULL, 'Guide') AS null_concat,
    CONCAT_WS(' ', 'SQL', NULL, 'Guide') AS ws_concat;
~~~

- **`CONCAT`** returns `NULL` if any argument is `NULL`.
- **`CONCAT_WS`** skips `NULL` arguments after the separator.
- If the **`separator`** of `CONCAT_WS` itself is `NULL`, the result is `NULL`.

In MySQL, **`||`** defaults to logical OR in standard SQL modes. The **PIPES_AS_CONCAT** mode alters its semantics. In cross-database SQL, use `CONCAT`/`CONCAT_WS` instead of assuming `||` concatenates strings.

### 9.3. SQL Server: + and CONCAT

~~~sql
SELECT
    N'SQL' + N' ' + N'Guide' AS plus_result,
    CONCAT(N'SQL', NULL, N'Guide') AS concat_result,
    CONCAT_WS(N' ', N'SQL', NULL, N'Guide') AS ws_result;
~~~

- **`+`** concatenates string operands, subject to `CONCAT_NULL_YIELDS_NULL` (always `ON` in modern SQL Server releases).
- **`CONCAT`** converts `NULL` arguments to empty strings.
- **`CONCAT_WS`** skips `NULL` arguments after the separator.

Ensure operands have compatible string types to prevent arithmetic addition or unintended implicit conversions.

### 9.4. Oracle: ||

~~~sql
SELECT
    'SQL' || ' ' || 'Guide' AS joined_text,
    'SQL' || NULL AS null_side,
    CONCAT('SQL', ' Guide') AS concat_two_args
FROM dual;
~~~

Oracle treats **zero-length character strings** as `NULL` in many SQL contexts; concatenation with `NULL` follows special rules where concatenating a string with `NULL` returns the remaining string. This differs sharply from PostgreSQL/SQLite `||`, where one `NULL` operand yields `NULL`.

Oracle's **`CONCAT`** takes two arguments; for more parts, use `||` or nested `CONCAT` calls as needed.

### 9.5. SQLite: || and concat

~~~sql
SELECT
    'SQL' || ' ' || 'Guide' AS operator_result,
    concat('SQL', NULL, 'Guide') AS function_result,
    concat_ws(' ', 'SQL', NULL, 'Guide') AS ws_result;
~~~

Traditional `||` returns `NULL` if either operand is `NULL`; `concat`/`concat_ws` in supporting SQLite releases skip `NULL`. When targeting older SQLite runtimes, check the version and available built-ins rather than assuming every build includes them.

### 9.6. NULL Concatenation Comparison Table

| Expression | PostgreSQL | MySQL | SQL Server | Oracle | SQLite |
| --- | --- | --- | --- | --- | --- |
| String `+/||` with `NULL` | `\|\|` returns `NULL` | `CONCAT` returns `NULL`; `\|\|` is OR by default | `+` yields `NULL` when `CONCAT_NULL_YIELDS_NULL` is ON | `\|\|` returns the other string due to empty-string/`NULL` rules | `\|\|` returns `NULL` |
| `CONCAT('A', NULL, 'B')` | `'AB'` | `NULL` | `'AB'` | Two-arg `CONCAT`; follows Oracle `NULL` rules | `'AB'` on supported builds |
| `CONCAT_WS('-', 'A', NULL, 'B')` | `'A-B'` | `'A-B'` | `'A-B'` on supported builds | No identical built-in; write explicit logic | `'A-B'` on supported builds |

**Never use a single concatenation expression expecting identical NULL results across every engine.** For portable logic, define your `NULL` policy first and write `CASE`/`COALESCE` accordingly.

## 10. COALESCE and NULLIF in String Processing

**COALESCE** returns the first non-NULL expression:

~~~sql
SELECT COALESCE(email, '') AS email_for_display
FROM customers;
~~~

**NULLIF** returns `NULL` if both expressions are equal:

~~~sql
SELECT NULLIF(TRIM(display_name), '') AS normalized_name
FROM customers;
~~~

These two functions clarify:

- `NULL` means unknown / not entered.
- An empty string means a present value with zero characters.
- Whether whitespace-only strings should be treated as empty.

### 10.1. COALESCE Before Concatenation

~~~sql
SELECT
    COALESCE(first_name, '')
    || ' '
    || COALESCE(last_name, '') AS full_name
FROM people;
~~~

This follows PostgreSQL/SQLite/Oracle style, keeping in mind that **Oracle treats empty strings as `NULL`** and **MySQL needs `CONCAT`** for portability.

### 10.2. Separator Policy When Components Are Missing

If `first_name` is `NULL` and `last_name` is `"Nguyen"`, simply wrapping both sides with `COALESCE` produces a leading space. Use `CONCAT_WS` or `CASE` to omit missing components cleanly:

~~~sql
SELECT CONCAT_WS(' ', first_name, middle_name, last_name)
FROM people;
~~~

This works in PostgreSQL, MySQL, and supported SQL Server versions; check SQLite version support. Oracle requires custom expressions such as `CASE` or trimmed concatenation logic.

## 11. Character Sets, Encodings, and Collations

Three concepts often conflated:

| Concept | Question Answered |
| --- | --- |
| **Character set** | Which characters are supported? |
| **Encoding** | How are characters encoded into bytes? |
| **Collation** | Which rules govern comparison, sorting, and sometimes pattern matching? |

For instance, UTF-8 is an encoding; Unicode is a character set/code-point standard; a Vietnamese or case-insensitive collation defines locale-specific comparison and ordering rules.

**UTF-8 does not automatically define Vietnamese sort order**, nor does it make comparisons accent-insensitive or case-insensitive.

## 12. What Does Collation Govern?

Collation defines string comparison rules. It can affect:

- Equality and inequality comparisons.
- `ORDER BY`.
- `GROUP BY` and `DISTINCT`.
- `JOIN` on string columns.
- `UNIQUE` indexes and constraints.
- `LIKE` and pattern searches depending on engine.
- Case, accent, and character-equivalence evaluation.

### 12.1. Case Sensitivity

Given two values:

~~~text
SQL
sql
~~~

A **case-insensitive (CI)** collation treats them as equal in comparisons; a **case-sensitive (CS)** collation distinguishes uppercase from lowercase.

### 12.2. Accent Sensitivity

~~~text
cafe
café
~~~

An **accent-insensitive (AI)** collation may treat them as equal; an **accent-sensitive (AS)** collation distinguishes accents. Exact matching depends on language and collation rules.

### 12.3. Binary Collations

Binary collations (`BIN`/`BIN2` or equivalents) compare strings based on their binary/code-point representation per engine rules. This suits exact technical identifiers, yet **binary order is not natural human dictionary order**.

### 12.4. Collation Is Not Normalization

Two visually identical Unicode strings can consist of different code point sequences. While some collations treat canonical equivalents as equal during comparison, do not assume collation transforms NFC/NFD inputs into one unified stored representation. If a canonical stored representation is needed, normalize Unicode in a controlled layer.

## 13. Common Collation Suffixes

In several engines, collation names follow conventions:

| Suffix | Common Meaning |
| --- | --- |
| **CI** | Case-insensitive |
| **CS** | Case-sensitive |
| **AI** | Accent-insensitive |
| **AS** | Accent-sensitive |
| **BIN/BIN2** | Binary-oriented comparison |
| **SC** | Supplementary-character support in certain SQL Server collations |
| **UTF8** | UTF-8 encoding in certain SQL Server collations |

These suffixes are prominent in SQL Server and MySQL, though they are not a universal standard across all DBMSs. Always verify the exact collation definition.

## 14. PostgreSQL: Collation and String Comparison

PostgreSQL supports collations at the database, column, or expression level. Collation providers include `libc` and `ICU` depending on build and configuration.

### 14.1. Inspecting Collations

~~~sql
SELECT
    datname,
    datcollate,
    datctype
FROM pg_database
WHERE datname = current_database();
~~~

Listing available collations:

~~~sql
SELECT
    collname,
    collprovider,
    collisdeterministic
FROM pg_collation
ORDER BY collname
LIMIT 30;
~~~

### 14.2. COLLATE on Expressions

~~~sql
SELECT
    name,
    name COLLATE "C" AS binary_like_order
FROM people
ORDER BY name COLLATE "C";
~~~

**"C"** applies simple C/POSIX byte-order rules, useful when deterministic binary-like sorting is needed for technical tasks. It is not equivalent to a user-friendly Vietnamese linguistic collation.

### 14.3. ILIKE and Collation

PostgreSQL offers **ILIKE** for case-insensitive pattern matching under the active locale:

~~~sql
SELECT name
FROM people
WHERE name ILIKE '%nguyen%';
~~~

`ILIKE` is not a portable operator. For accent-insensitive Vietnamese search, build a dedicated pipeline (such as `unaccent`, dictionaries, or a normalized column); `ILIKE` alone does not strip accents.

### 14.4. ICU Nondeterministic Collations

PostgreSQL supports **ICU collations** and nondeterministic collations in supported versions to apply linguistic rules such as case- and accent-insensitivity per ICU configuration. Nondeterministic collations have compatibility limits with certain operators, indexes, and pattern matching; do not create one and assume every `LIKE` or regex works out of the box.

When upgrading ICU or `libc`, sort orders and comparisons can shift. Indexes depending on affected collations may require **REINDEX** after a collation version mismatch is detected.

## 15. MySQL: Character Sets and Collations

MySQL attaches character sets and collations at the server, database, table, column, or expression level.

### 15.1. utf8mb4

~~~sql
CREATE TABLE people (
    person_id BIGINT PRIMARY KEY,
    display_name VARCHAR(200)
        CHARACTER SET utf8mb4
        COLLATE utf8mb4_0900_ai_ci
);
~~~

**utf8mb4** supports the full Unicode range in MySQL. **utf8mb4_0900_ai_ci** is an example Unicode 9.0 accent-insensitive, case-insensitive collation in MySQL 8.0.

Ensure the collation name exists in your MySQL version. Never copy `0900` collations onto older MySQL versions without checking.

### 15.2. Overriding Collation on an Expression

~~~sql
SELECT
    display_name
FROM people
WHERE display_name COLLATE utf8mb4_0900_ai_ci = 'nguyen';
~~~

This illustrates overriding collation in an expression; literal and column character sets must be compatible. MySQL also applies **collation coercibility** rules when expressions combine multiple sources.

### 15.3. CI/AI and Binary

Collations ending in **_ci** are case-insensitive; **_ai** are accent-insensitive; **_as_cs** are accent-sensitive and case-sensitive; **_bin** compare binary code-unit values.

Not all collations share identical padding rules. Many legacy collations use **PAD SPACE**, whereas newer Unicode collations such as `0900` use **NO PAD**. This affects trailing-space comparisons and `UNIQUE` constraints.

### 15.4. Inspecting Configuration

~~~sql
SELECT
    @@character_set_server AS server_charset,
    @@collation_server AS server_collation,
    @@character_set_database AS database_charset,
    @@collation_database AS database_collation;

SHOW FULL COLUMNS FROM people;
~~~

Checking the **actual column collation** matters more than checking server defaults, since columns can override them.

## 16. SQL Server: Collation Is Integral to String Types

SQL Server attaches collations at server, database, column, and expression levels. Collation names commonly carry suffixes like **CI/CS**, **AI/AS**, **BIN2**, **SC**, or **UTF8**.

### 16.1. Case- and Accent-Insensitive Collation Example

~~~sql
SELECT
    CASE
      WHEN N'cafe' COLLATE Latin1_General_100_CI_AI
         = N'CAFÉ' COLLATE Latin1_General_100_CI_AI
      THEN 'EQUAL'
      ELSE 'NOT EQUAL'
    END AS comparison_result;
~~~

This illustrates a `CI`/`AI` collation on an instance supporting that collation. Verify exact collation names on your SQL Server instance:

~~~sql
SELECT name
FROM sys.fn_helpcollations()
WHERE name LIKE 'Latin1_General%CI%AI%';
~~~

### 16.2. Forcing COLLATE on Columns/Expressions

~~~sql
SELECT CustomerName
FROM dbo.Customers
WHERE CustomerName COLLATE Latin1_General_100_CI_AI = N'NGUYEN';
~~~

Forcing a different collation can prevent the optimizer from using an existing index on that column. If such searches are frequent, configure the column/index collation appropriately rather than forcing `COLLATE` in every query.

### 16.3. varchar and nvarchar

SQL Server provides:

- **varchar:** character data governed by code page/collation; supports UTF-8 when paired with a UTF-8 collation.
- **nvarchar:** Unicode stored as UTF-16.

Unicode literals require the **N** prefix:

~~~sql
SELECT N'Điện thoại và cà phê';
~~~

Omitting `N` under a code page that cannot represent those characters corrupts characters in the literal before storage.

### 16.4. LEN and Trailing Spaces

SQL Server **LEN** ignores trailing spaces, while **DATALENGTH** measures stored bytes. Never use `LEN` to measure byte size or check whether a field retains trailing spaces.

## 17. Oracle: NLS and Collation

Oracle provides **NLS_SORT**, **NLS_COMP**, and column/expression `COLLATE` depending on version.

### 17.1. Inspecting NLS

~~~sql
SELECT parameter, value
FROM nls_session_parameters
WHERE parameter IN (
    'NLS_COMP',
    'NLS_SORT',
    'NLS_LENGTH_SEMANTICS'
)
ORDER BY parameter;
~~~

### 17.2. Case- and Accent-Insensitive Comparisons

Oracle can use linguistic sort keys such as **BINARY_CI** or **BINARY_AI** via `NLS_SORT` in appropriate contexts:

~~~sql
ALTER SESSION SET NLS_COMP = LINGUISTIC;
ALTER SESSION SET NLS_SORT = BINARY_AI;

SELECT customer_name
FROM customers
WHERE customer_name = 'cafe';
~~~

Session settings govern comparisons subject to `NLS_COMP`/`NLS_SORT` per Oracle rules. Do not mistake a session setting for a database-wide collation change or default for other connections.

### 17.3. NLSSORT

~~~sql
SELECT
    customer_name
FROM customers
ORDER BY NLSSORT(
    customer_name,
    'NLS_SORT=BINARY_CI'
);
~~~

`NLSSORT` produces sort keys for the specified linguistic rule. Function-based indexes can optimize frequent queries, provided the expression and NLS settings match consistently.

### 17.4. CHAR Semantics vs. BYTE Semantics

In Oracle, columns can be declared with **BYTE** or **CHAR** length semantics:

~~~sql
CREATE TABLE name_demo (
    name_byte VARCHAR2(30 BYTE),
    name_char VARCHAR2(30 CHAR)
);
~~~

With multi-byte UTF-8 characters, these two limits mean very different things. Explicitly specify `CHAR` or `BYTE` according to your requirement rather than picking `30` assuming both hold the same character count.

### 17.5. Oracle Empty Strings

Oracle treats **zero-length character strings** as `NULL` in many SQL contexts:

~~~sql
SELECT
    CASE WHEN '' IS NULL THEN 'EMPTY IS NULL' ELSE 'OTHER' END
FROM dual;
~~~

This affects concatenation, `NULLIF`, `UNIQUE`, comparisons, and application logic. Never port the assumption that "empty strings differ from NULL" from PostgreSQL, MySQL, or SQL Server to Oracle.

## 18. SQLite: BINARY, NOCASE, RTRIM, and Unicode

SQLite provides three built-in collations:

- **BINARY:** compares raw byte/code-point representation per SQLite rules.
- **NOCASE:** case-insensitive for ASCII characters under built-in behavior.
- **RTRIM:** ignores trailing ASCII spaces during comparison per collation rules.

### 18.1. COLLATE

~~~sql
CREATE TABLE people (
    name TEXT COLLATE NOCASE
);

SELECT name
FROM people
WHERE name = 'nguyen';
~~~

SQLite's built-in `NOCASE` **does not perform full Unicode case folding**. Do not assume it handles Vietnamese accented letters or non-ASCII scripts like an ICU collation.

### 18.2. LIKE in SQLite

SQLite `LIKE` is ASCII case-insensitive by default in many cases, yet non-ASCII Unicode characters may remain case-sensitive. Accented character pairs are not guaranteed to fold as users expect.

For Unicode-aware case-insensitive search, use the **ICU extension** or register a custom collation/function in the host application.

### 18.3. COLLATE Does Not Automatically Change All LIKE Behavior

Do not assume setting `COLLATE NOCASE` makes every `LIKE`, regex, or substring operation in SQLite Unicode-insensitive. Each operator has its own rules; test against your actual SQLite version and extensions.

## 19. Unicode Normalization and Visually Identical Data

The letter "é" can be represented in two ways:

~~~text
U+00E9                 → é (precomposed)
U+0065 U+0301          → e + combining acute accent
~~~

Two strings can look identical yet have different byte and code-point sequences. Under binary comparison, they are unequal.

### 19.1. NFC and NFD

- **NFC:** Canonical Composition form, combining base characters and diacritics into precomposed characters where defined.
- **NFD:** Canonical Decomposition form, splitting characters into base letters plus combining marks.

`NFKC`/`NFKD` also apply compatibility normalization and can alter compatibility characters. Never apply compatibility normalization blindly to identifiers or legal text.

### 19.2. Databases Do Not Always Normalize on INSERT

Storing UTF-8 does not mean every engine converts NFC and NFD into a single canonical form. When accepting text from web UIs, CSVs, mobile devices, and external APIs, decide:

1. Where normalization happens: application or database?
2. Whether NFC or another policy is used?
3. Whether the unnormalized original must be kept for legal/audit records?
4. Whether `UNIQUE` considers both forms equivalent?
5. Whether indexes/search pipelines must be rebuilt when rules change?

### 19.3. Stripping Accents Is Not Plain Unicode Normalization

Turning "cà phê" into "ca phe" is **accent folding** or transliteration, not NFC/NFD normalization. It collapses distinct words in tonal/accented languages. Use it only for search/matching when the business accepts that trade-off and tests it.

## 20. Collation Affects UNIQUE and GROUP BY

Suppose two names exist:

~~~text
An
AN
~~~

Under a case-insensitive collation, they compare equal. Consequently:

- `GROUP BY` merges them into one group.
- `DISTINCT` deduplicates them per collation.
- `UNIQUE` indexes/constraints reject inserting both values.
- `JOIN` on string columns matches more rows than binary comparison.

### 20.1. Choose Collation Before Creating UNIQUE

If usernames must be case-sensitive, a `CI` collation violates requirements. If usernames are case-insensitive, define canonicalization and handle conflicts when two accounts differ only in casing.

**Collation is part of your identity model**, not merely cosmetic sorting.

### 20.2. Emails and Identifiers

Do not blindly apply `AI`/`CI` collations to every column:

- Display names may benefit from user-friendly linguistic sorting.
- Usernames need a clear canonical form and uniqueness contract.
- Emails have provider-dependent rules; never automatically assume local-parts are always case-insensitive.
- Order codes and SKUs often require exact/binary matching per contract.
- Long-form text may use a different collation from key columns.

## 21. Collations and Indexes

Indexes are ordered according to the comparison/collation rules of the indexed column or expression. When a query evaluates with a different collation, the database may be unable to use the existing index as expected.

### 21.1. Avoid Wrapping Columns in LOWER Arbitrarily

~~~sql
SELECT *
FROM users
WHERE LOWER(username) = LOWER($1);
~~~

This predicate may bypass a standard B-tree index on `username` because the search expression is `LOWER(username)`.

Options:

- Use an appropriate case-insensitive collation on the column/index.
- Create an expression/function-based index on `LOWER(username)`.
- Maintain a separate normalized column consistently.

### 21.2. PostgreSQL Expression Indexes

~~~sql
CREATE INDEX users_username_lower_idx
ON users (LOWER(username));

SELECT *
FROM users
WHERE LOWER(username) = LOWER('AnNguyen');
~~~

An expression index helps only when queries use a matching expression. Weigh maintenance overhead and `LOWER`/collation Unicode semantics.

### 21.3. MySQL

If a column uses an appropriate `CI` collation, equality predicates can use the column index directly. Wrapping the column in functions, `CAST`, or a different `COLLATE` can prevent index usage—verify with `EXPLAIN`.

### 21.4. SQL Server

You can index an appropriate computed column if it meets SQL Server's indexable/persisted criteria, or choose the right column collation upfront. Overriding `COLLATE` on every query can trigger scans or conversions that hinder index seeks.

### 21.5. Oracle

With `NLSSORT` or `LOWER`, consider a **function-based index** matching the exact expression and sort key. Manage NLS settings consistently so queries actually use the index.

### 21.6. SQLite

SQLite supports indexes with explicit `COLLATE`:

~~~sql
CREATE INDEX people_name_nocase_idx
ON people(name COLLATE NOCASE);
~~~

Queries must use matching comparison semantics for the index to apply. Built-in `NOCASE` remains limited mostly to ASCII as noted earlier.

## 22. Dynamic SQL, Bind Parameters, and Wildcards

Never concatenate user strings directly into SQL:

~~~text
sql = "SELECT * FROM users WHERE name = '" + input + "'"
~~~

This is a classic SQL injection vulnerability.

Use bind parameters:

~~~sql
-- PostgreSQL
PREPARE find_user(TEXT) AS
SELECT user_id, username
FROM users
WHERE username = $1;

EXECUTE find_user('An Nguyen');
DEALLOCATE find_user;
~~~

Or use driver placeholders such as **`?`** in JDBC.

### 22.1. Bind Parameters Cannot Substitute Column Names

You cannot pass a value placeholder to substitute an identifier such as a table or column name in standard SQL APIs:

~~~sql
SELECT ? FROM users;
~~~

This returns the parameter value as a constant expression rather than selecting a column matching that name. For dynamic columns or sorting:

1. Use an allowlist of permitted column names.
2. Map user choices to fixed identifiers in code.
3. Quote identifiers using the DBMS/driver's safe helper.
4. Never interpolate raw user input as table or column names.

### 22.2. Literal Substring Matching with LIKE

If a user searches for **100%_complete** literally, escape wildcard characters:

~~~sql
-- PostgreSQL-style pattern: ! used as escape character
SELECT *
FROM products
WHERE product_name LIKE '%' ||
      REPLACE(
        REPLACE(
          REPLACE($1, '!', '!!'),
          '%', '!%'
        ),
        '_', '!_'
      ) || '%'
ESCAPE '!';
~~~

Escaping order matters: escape the escape character itself first, then `%` and `_`. Otherwise newly inserted escape characters get escaped a second time.

### 22.3. SQL Injection and Wildcard Injection Are Distinct Issues

Prepared statements prevent user input from altering SQL syntax, yet users can still enter **`%`** to trigger expensive broad scans if the app passes raw input into `LIKE`. If business logic wants literal substring search, escape wildcards; if user-authored wildcards are intentional, bound length and query cost.

## 23. Other Useful String Functions

### 23.1. LOWER and UPPER

~~~sql
SELECT
    LOWER('PostgreSQL') AS lower_value,
    UPPER('PostgreSQL') AS upper_value;
~~~

Case conversion follows the engine's encoding and locale rules. It is not synonymous with full Unicode case folding across all languages, nor is it the only way to implement case-insensitive search.

### 23.2. REVERSE

Some engines provide `REVERSE`:

~~~sql
SELECT REVERSE('SQL');
~~~

Result: **LQS**. On complex Unicode strings (combining marks, emoji), code-unit/code-point reversal may not preserve grapheme clusters as a user expects.

### 23.3. LPAD and RPAD

~~~sql
-- PostgreSQL / Oracle-style
SELECT
    LPAD('42', 5, '0') AS left_padded,
    RPAD('SQL', 6, '.') AS right_padded;
~~~

Results: **00042** and **SQL...**. MySQL also supports `LPAD`/`RPAD`; SQL Server commonly uses `REPLICATE`/`RIGHT`/`CONCAT`; SQLite does not provide the same built-ins across all versions.

### 23.4. SPLIT_PART, SUBSTRING_INDEX, and STRING_SPLIT

Different engines split strings differently:

- PostgreSQL: **split_part(string, delimiter, field)**.
- MySQL: **SUBSTRING_INDEX(str, delim, count)**.
- SQL Server: **STRING_SPLIT** on supported versions, with an ordinal option in newer versions.
- Oracle: `REGEXP_SUBSTR` and related functions.
- SQLite: typically uses recursive CTEs or application-side splitting; no universal built-in equivalent to `STRING_SPLIT`.

PostgreSQL example:

~~~sql
SELECT split_part('sales.eu.orders', '.', 2) AS region;
~~~

Result: **eu**.

MySQL example:

~~~sql
SELECT SUBSTRING_INDEX('sales.eu.orders', '.', 2) AS prefix;
~~~

Result: **sales.eu**.

Never port string-splitting syntax from one engine to another without adjusting delimiter rules, indexing, and ordinals.

## 24. String Function Comparison Matrix

| Need | PostgreSQL | MySQL | SQL Server | Oracle | SQLite |
| --- | --- | --- | --- | --- | --- |
| Character length | `CHAR_LENGTH` | `CHAR_LENGTH` | `LEN` (drops trailing spaces) | `LENGTH` | `length(TEXT)` |
| Byte length | `OCTET_LENGTH` | `LENGTH` | `DATALENGTH` | `LENGTHB` | `length(BLOB)` |
| Substring | `SUBSTRING`/`SUBSTR` | `SUBSTRING`/`SUBSTR` | `SUBSTRING` | `SUBSTR` | `substr` |
| Position | `POSITION`/`STRPOS` | `LOCATE`/`INSTR` | `CHARINDEX` | `INSTR` | `instr` |
| Concatenation | `\|\|`, `concat` | `CONCAT` | `+`, `CONCAT` | `\|\|`, `CONCAT` (2 args) | `\|\|`, `concat` |
| Null-safe concat | `concat`/`concat_ws` | `CONCAT_WS` | `CONCAT`/`CONCAT_WS` | `CASE`/custom expression | `concat_ws` on supported versions |
| Trim | `TRIM`/`LTRIM`/`RTRIM` | `TRIM`/`LTRIM`/`RTRIM` | `TRIM`/`LTRIM`/`RTRIM` | `TRIM`/`LTRIM`/`RTRIM` | `trim`/`ltrim`/`rtrim` |
| Replace substring | `REPLACE` | `REPLACE` | `REPLACE` | `REPLACE` | `replace` |
| Character map | `TRANSLATE` | No identical built-in | `TRANSLATE` (2017+) | `TRANSLATE` | `replace`/host logic |
| Collation expression | `COLLATE` | `COLLATE` | `COLLATE` | `COLLATE`/NLS/`NLSSORT` | `COLLATE` |

## 25. Collation and Unicode Matrix

| Engine | Primary Configuration | Case/Accent | Notes |
| --- | --- | --- | --- |
| PostgreSQL | Database/column/expression collation; libc/ICU | `ILIKE`; ICU collations | Supports deterministic/nondeterministic collations; version-sensitive |
| MySQL | Character set + collation at server/DB/table/column/expression | `CI`/`CS`, `AI`/`AS`, `BIN` suffixes | `utf8mb4`; `PAD SPACE`/`NO PAD` varies by collation |
| SQL Server | Server/DB/column/expression collation | `CI`/`CS`, `AI`/`AS`, `BIN2`, `SC`, `UTF8` | `varchar`/`nvarchar`; `N` prefix for Unicode literals |
| Oracle | `NLS_SORT`/`NLS_COMP`, `COLLATE`, `NLSSORT` | `BINARY_CI`/`BINARY_AI` and linguistic sorts | `BYTE`/`CHAR` semantics; empty strings treated as `NULL` |
| SQLite | `BINARY`, `NOCASE`, `RTRIM`, or custom/ICU | Built-in `NOCASE` is mostly ASCII | `LIKE` Unicode support incomplete without ICU/custom logic |

## 26. Testing String Functions and Collations

A solid test suite should include:

| Category | Inputs to Test | What to Verify |
| --- | --- | --- |
| NULL | `NULL`, empty string, whitespace strings | `NULL`/empty policy |
| Length | ASCII, Vietnamese, emoji, combining marks | Bytes / code points / graphemes |
| Substring | Start 1, negative start, length 0, out-of-bounds | 1-based indexing and boundaries |
| Concatenation | `NULL` at start/middle/end, `NULL` separator | Per-function semantics |
| Trim | Space, tab, newline, NBSP | Set of characters stripped |
| Case | `abc`/`ABC` | `CI`/`CS` collation |
| Accent | `cafe`/`café` | `AI`/`AS` collation |
| Unicode | NFC/NFD | Canonical equality |
| Search | Substring, whole token, prefix | Function semantics |
| Sort/group | Accented and mixed-case names | Locale ordering |
| UNIQUE | Strings differing only by case/accent | Collisions under collation |
| Injection | Quotes, `%`, `_`, identifiers | Binding and escaping |

### 26.1. Testing NULL Concatenation

Do not test only strings where all three parts are present. Test:

~~~text
first = NULL, middle = 'Van', last = 'An'
first = 'Le', middle = NULL, last = 'An'
first = 'Le', middle = '', last = NULL
separator = NULL
~~~

Document expected outputs before choosing `CONCAT`, `CONCAT_WS`, `||`, or `COALESCE`.

### 26.2. Testing Unicode Normalization

Construct two visually identical strings with different Unicode representations from test code; compare:

- Byte sequences.
- Lengths across functions.
- Equality under collation.
- `UNIQUE` index behavior.
- Search and `ORDER BY` results.

Do not create tests simply by typing two strings in an editor assuming their code points differ; construct test inputs from explicit Unicode code points.

### 26.3. Testing Collation After Upgrades

When upgrading ICU, `libc`, MySQL collation versions, or changing a database collation, evaluate:

- Did sort orders change?
- Do two previously distinct values now compare equal?
- Do `UNIQUE` indexes hit conflicts?
- Do indexes need to be rebuilt?
- Does the application rely on old pagination ordering?

## 27. Choosing a String Data Strategy

Before creating columns and indexes, answer:

1. Must the original raw text be preserved verbatim?
2. Must comparisons be case-sensitive?
3. Must comparisons be accent-sensitive?
4. Are leading/trailing spaces significant?
5. Are length limits measured in bytes, code points, or graphemes?
6. Do queries need substring, prefix, or exact equality matching?
7. Is language-aware sorting needed?
8. Must uniqueness apply to canonical forms?
9. Will multiple database engines share this data?
10. How are migrations and index rebuilds managed when collations change?

### 27.1. Do Not Force One Collation on Every Column

A system may require:

- **username:** canonical case-insensitive uniqueness per login contract.
- **display_name:** user-friendly linguistic sorting.
- **sku:** exact/binary comparison.
- **search_text:** normalized or full-text search pipeline.
- **legal_name:** preserved verbatim without stripping accents.

The right collation depends on each field's role.

### 27.2. Store Both Raw and Normalized When Needed

A schema can include:

~~~text
display_name_raw
display_name_normalized
~~~

`raw` is for display and audit; `normalized` is for search or uniqueness per policy. Decide clearly:

- What updates `normalized`?
- Which normalization algorithm/version is used?
- Are existing rows rebuilt when the algorithm changes?
- Does the `UNIQUE` index sit on `raw` or `normalized`?
- Are original accents and casing preserved without data loss?

Never let the two columns drift out of sync; use generated columns, triggers, or controlled application logic depending on engine capabilities.

## 28. Common Mistakes

| Mistake / Misconception | Consequence | Fix |
| --- | --- | --- |
| Using `LENGTH` assuming it always counts characters | MySQL `LENGTH` counts bytes | Use the function matching the unit |
| Using SQL Server `LEN` to measure bytes | `LEN` drops trailing spaces | Use `DATALENGTH` |
| Using Oracle `LENGTH` when bytes are needed | Wrong storage limit | Choose `LENGTHB` / `BYTE` semantics |
| Treating code points as visible characters | Splits emoji/combining marks | Use grapheme-aware logic in Unicode layer |
| Assuming `SUBSTRING` uses identical indices everywhere | Off-by-one or shifted results | Check 1-based indexing and negative starts |
| Mixing up `LOCATE`/`INSTR` argument order | Searches wrong string | Document exact signatures per engine |
| Using `REPLACE` to swap standalone words | Modifies substrings inside other words | Use tokens, regex, or FTS |
| Assuming `TRIM` strips all Unicode whitespace | Leaves NBSP/tabs behind | Define the explicit character set |
| Using `\|\|` in default MySQL | Acts as logical OR | Use `CONCAT` |
| Assuming `\|\|` + `NULL` matches across all engines | Returns `NULL` vs. string differently | Define explicit `NULL` policy |
| Using `CONCAT` forgetting MySQL `NULL` behavior | Entire output becomes `NULL` | Use `CONCAT_WS`/`COALESCE` per contract |
| Using `CONCAT_WS` with a `NULL` separator | Returns `NULL` | Validate separator |
| Assuming Oracle empty strings differ from `NULL` | Broken concatenation and unique checks | Account for Oracle empty-string rules |
| Using `LOWER` for CI search without indexing | Forces table scans | Use proper collation or expression indexes |
| Thinking UTF-8 is a collation | Wrong sorting and equality | Choose an explicit collation |
| Thinking `AI` is always safe for names/codes | Merges distinct values | Choose per business identity rules |
| Thinking SQLite `NOCASE` handles full Unicode | Wrong Vietnamese casing | Use ICU or custom collations |
| Thinking NFC/NFD normalize automatically on `INSERT` | Visually identical strings fail equality | Normalize explicitly in pipeline |
| Stripping accents with manual `REPLACE` chains | Corrupts text and loses data | Use proper normalization/locale policies |
| Creating `UNIQUE` before finalizing collation | Migration collisions | Define equality rules first |
| Forcing a different `COLLATE` in every query | Index cannot be used | Design column/index collations properly |
| Concatenating raw input into SQL | SQL injection | Use prepared statements |
| Binding `LIKE` patterns without escaping `%`/`_` | Users inject wildcards | Escape literals when needed |
| Binding column names as value parameters | Cannot select dynamic identifiers | Allowlist and quote identifiers safely |
| Relying on implicit `ORDER BY` ordering | Unstable pagination | Specify explicit `ORDER BY` |

## 29. Practice Exercises

Run these exercises separately on each RDBMS. Never send a PostgreSQL snippet verbatim to MySQL, SQL Server, Oracle, or SQLite expecting identical function names and semantics.

1. Create a `people` table with `CHAR`, `VARCHAR`, and a long notes column appropriate for your DBMS.
2. Compare `CHAR_LENGTH`, `LENGTH`, and `OCTET_LENGTH` in PostgreSQL.
3. Compare `CHAR_LENGTH` and `LENGTH` in MySQL on a UTF-8 Vietnamese string.
4. Compare `LEN` and `DATALENGTH` in SQL Server, including strings with trailing spaces.
5. Compare `LENGTH` and `LENGTHB` in Oracle; test `BYTE` vs. `CHAR` semantics.
6. Compare `length(TEXT)` and `length(BLOB)` in SQLite.
7. Explain bytes, code points, and grapheme clusters using an emoji example.
8. Write `SUBSTRING` extracting the first four characters of `'PostgreSQL'` across all five engines.
9. Test negative start positions in `SUBSTR`/`SUBSTRING`; record which engines support them and their outputs.
10. Convert Java `substring(0, 4)` into SQL `SUBSTRING` with accurate indices.
11. Use `POSITION`/`STRPOS`, `LOCATE`/`INSTR`, `CHARINDEX`, `INSTR`, and SQLite `instr` to locate `"SQL"`.
12. Find the second occurrence using Oracle `INSTR`.
13. Use `REPLACE` to swap `SQL` in `"PostgreSQL, MySQL"`; explain why it substitutes substrings.
14. Use `TRANSLATE` to map `abc` to `ABC` on supported engines.
15. Compare `TRIM`/`BOTH`/`LTRIM`/`RTRIM`; test tabs, newlines, and NBSP.
16. Concatenate three name parts containing `NULL` using PostgreSQL `||`, `concat`, and `concat_ws`.
17. Run `CONCAT` with `NULL` in MySQL and compare against `CONCAT_WS`.
18. Compare SQL Server `+`, `CONCAT`, and `CONCAT_WS` when one argument is `NULL`.
19. Test Oracle concatenation of empty strings and `NULL`.
20. Test SQLite `||` and `concat` on your installed version.
21. Use `COALESCE`/`NULLIF` to turn whitespace-only strings into `NULL`.
22. Compare `abc` and `ABC` equality under `CI` and `CS` collations.
23. Compare `cafe` and `café` under `AI` and `AS` collations.
24. Query the list of available collations in MySQL or SQL Server.
25. Use PostgreSQL `COLLATE "C"` and compare with the default collation.
26. Use Oracle `NLS_SORT`/`NLS_COMP` or `NLSSORT` to sort names.
27. Use SQLite `NOCASE` to compare ASCII letters and accented Vietnamese letters.
28. Construct two visually identical NFC and NFD strings; compare bytes and equality.
29. Create a `UNIQUE` index with a `CI`/`AI` collation and try inserting two values differing only in case or accents.
30. Write a prepared statement looking up a username by equality.
31. Write a `LIKE` query matching literal `%` and `_` using a custom escape character.
32. Design an allowlist for dynamic `ORDER BY` columns and explain why identifiers cannot be bound as values.
33. Create a `LOWER(username)` expression index and run `EXPLAIN` on a matching query.
34. Design `raw`/`normalized` columns for accent-insensitive search and describe how they stay synchronized.
35. Build a test matrix covering `NULL`, empty strings, Unicode, trailing spaces, collations, and uniqueness.

### Self-Check Questions

**Question 1.** Do MySQL `LENGTH` and `CHAR_LENGTH` always return the same value?

**Answer:** **No.** `LENGTH` returns bytes; `CHAR_LENGTH` returns character count per character set.

**Question 2.** Does SQL Server `LEN` count trailing spaces?

**Answer:** **No.** `LEN` drops trailing spaces; `DATALENGTH` measures bytes.

**Question 3.** Does one Unicode code point always equal one user-perceived character?

**Answer:** **No.** A single grapheme cluster can contain multiple code points.

**Question 4.** Do PostgreSQL `||` and `concat` behave identically when an argument is `NULL`?

**Answer:** **No.** `||` returns `NULL`; `concat` skips `NULL` arguments.

**Question 5.** Does MySQL `||` always mean string concatenation by default?

**Answer:** **No.** It normally means logical OR; specific SQL modes change its semantics.

**Question 6.** Does Oracle keep empty strings distinct from `NULL` like PostgreSQL?

**Answer:** **No.** Oracle treats zero-length character strings as `NULL` in many contexts.

**Question 7.** Does UTF-8 automatically make comparisons accent-insensitive?

**Answer:** **No.** Encoding and collation are two separate concepts.

**Question 8.** Can `CI`/`AI` collations affect `UNIQUE` constraints?

**Answer:** **Yes.** Values differing only in case or accents can be treated as duplicates under those collations.

**Question 9.** Does SQLite's built-in `NOCASE` perform full Unicode case folding?

**Answer:** **No.** Built-in scope is primarily ASCII; use ICU or custom logic for Unicode requirements.

**Question 10.** Do bind parameters automatically escape `%` and `_` wildcards in `LIKE`?

**Answer:** **No.** Binding prevents SQL syntax injection, while wildcard characters still retain pattern meaning.

**Question 11.** Can you bind a column name into `ORDER BY` like a value?

**Answer:** **Not via ordinary value placeholders.** Use an allowlist and safe identifier quoting.

**Question 12.** Can you change a collation without checking `UNIQUE` constraints and indexes?

**Answer:** **No.** Equality and sort rules can change, causing conflicts or requiring index rebuilds.

## 30. Core Takeaways

**String functions manipulate content; collation governs how that content is compared and sorted.** Pick the right function for your measurement unit and goal, and choose collations aligned with business rules.

Quick reference for cross-database SQL:

~~~text
Length:
  PostgreSQL  CHAR_LENGTH / OCTET_LENGTH
  MySQL       CHAR_LENGTH / LENGTH
  SQL Server  LEN / DATALENGTH
  Oracle      LENGTH / LENGTHB / LENGTHC / LENGTH2 / LENGTH4
  SQLite      length(TEXT) / length(BLOB)

Position:
  PostgreSQL  POSITION / STRPOS
  MySQL       LOCATE / INSTR
  SQL Server  CHARINDEX
  Oracle      INSTR
  SQLite      instr

Concatenation:
  PostgreSQL  || / concat / concat_ws
  MySQL       CONCAT / CONCAT_WS
  SQL Server  + / CONCAT / CONCAT_WS
  Oracle      ||
  SQLite      || / concat (supported builds)
~~~

Never assume **NULL concatenation**, **empty strings**, **trailing spaces**, **length units**, **`SUBSTRING` indexing**, or **case/accent sensitivity** behave identically across engines. UTF-8 is an encoding, whereas collation defines comparison rules; a code point is not always a grapheme cluster. For Vietnamese and multilingual data, test Unicode normalization, diacritics, and sorting on the exact target engine.

Finally, use bind parameters to separate input from SQL syntax, escape wildcards when matching literal substrings with `LIKE`, and allowlist identifiers in dynamic SQL. Ensure indexes match query expressions and collations. A sound design keeps raw values, normalization rules, uniqueness, and sort order explicit so data behavior never shifts unexpectedly across environments or upgrades.
