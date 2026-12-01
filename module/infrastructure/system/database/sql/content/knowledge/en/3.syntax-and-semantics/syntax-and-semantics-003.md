# String Literals, Single Quotes, and Escape Characters

In **SQL Databases**, character strings appear in data retrieval queries, filter conditions, insert/update statements, pattern matching, and text-processing expressions. The easiest points to confuse are: which quote characters delimit a *string value*, how to represent a single quote inside a string, when a backslash has special meaning, and why "escaping characters" in SQL statements differs from handling application input parameters.

This lesson presents common SQL rules first, and then points out cases that depend on the **database management system (DBMS)**. Examples are labeled PostgreSQL, MySQL, SQL Server, SQLite, or Oracle when dialect-specific syntax is involved.

## 1. What Is a String Literal?

A **string literal** is a text value written directly inside an SQL statement. In standard SQL syntax, a string is enclosed by **two ASCII single quotes** (`'`): one opening quote and one closing quote.

```sql
SELECT 'Hello SQL' AS message;
SELECT 'Nguyễn Văn A' AS full_name;
SELECT '123' AS text_value;
SELECT 123 AS numeric_value;
```

In most DBMSs, `'123'` is a **string value**, whereas `123` is a **numeric value**. A DBMS may perform implicit type conversion in certain comparisons, but you should not rely on it because conversion rules, error behavior, and performance can vary across systems.

Cases to distinguish:

| Expression | Meaning |
| --- | --- |
| `'SQL'` | A string of three characters: S, Q, L |
| `''` | An empty string in most DBMSs; **Oracle Database treats an empty character string as `NULL`** |
| `' '` | A string containing one space, not an empty string |
| `'NULL'` | Four characters N, U, L, L; not an SQL null value |
| `NULL` | Marker indicating no SQL value; not a text string |
| `'2026-11-14'` | Text formatted like a date; to treat it as DATE/TIMESTAMP, convert/cast it to the appropriate type |

Curly quotes from word processors, such as `‘SQL’` or `“SQL”`, are **not** valid ASCII single-quote delimiters for SQL strings. Always type straight `'` characters from your keyboard or code editor.

> **Environment note:** In Oracle Database, many versions require `FROM DUAL` for a `SELECT` statement that only evaluates expressions (for example, `SELECT 'Hello' FROM DUAL;`). The `SELECT '...' AS ...;` examples without `FROM` here work directly in PostgreSQL, MySQL, SQLite, and SQL Server; adjust the `FROM` clause when using Oracle versions that require `DUAL`.

## 2. Single Quotes Differ from Double Quotes and Identifier Delimiters

In standard SQL:

- `'student'` represents a **string value**.
- `"student"` represents a **quoted identifier** (such as a column or table name).
- Unquoted `student` is an **unquoted identifier** when appearing in a position expecting a column or table name.

PostgreSQL example:

```sql
-- Text string:
SELECT 'display_name' AS example_text;

-- Values from a column named display_name:
SELECT display_name FROM students;

-- Column name enclosed in double quotes:
SELECT "display_name" FROM students;
```

Do not use double quotes instead of single quotes just because a statement "happens to run" on one DBMS. MySQL has an `ANSI_QUOTES` mode that changes the meaning of double quotes; SQL Server is affected by the `QUOTED_IDENTIFIER` setting; MySQL commonly uses backticks `` `...` `` for identifiers, and SQL Server also supports `[Column Name]`. To write portable string literals across systems, **use single quotes**.

Semicolons, spaces, or SQL keywords **inside** a string remain data:

```sql
SELECT 'SELECT * FROM students;' AS just_text;
SELECT 'a,b;c -- still text' AS sample;
```

Inside those literals, `SELECT`, `;`, and `--` do not start a new statement or comment.

## 3. Putting a Single Quote Inside a String: Double the Quote

To include a `'` character inside a string literal, the standard and broadly compatible SQL approach is to **write two consecutive single quotes**: `''`.

```sql
SELECT 'O''Brien' AS customer_name;
SELECT 'I''m learning SQL' AS sentence;
SELECT 'She said: ''Hello!''' AS quotation;
```

Breakdown of the first example:

```text
SQL literal: 'O''Brien'
             ^ ^^     ^
             | ||     |--- closing quote of the string
             | ||--------- two quotes inside the string represent one ' in the data
             |------------ opening quote of the string

Resulting value: O'Brien
```

Two *adjacent* single quotes inside the string produce one single quote in the data. They do not create two strings or add extra quotes to the result.

A few special cases:

| Desired Value to Store/Display | SQL Literal to Write |
| --- | --- |
| `It's ready` | `'It''s ready'` |
| `'SQL'` (with quotes at both ends of the data) | `'''SQL'''` |
| Only a single `'` character | `''''` (four consecutive single quotes) |
| Empty string in PostgreSQL/MySQL/SQL Server/SQLite | `''` |

**Count quotes in pairs**: the outermost quotes open and close the literal, and each `'` belonging to the content is written as a pair `''`. A common mistake is:

```sql
-- WRONG: the string terminates prematurely
SELECT 'O'Brien' AS customer_name;

-- CORRECT: the quote inside the name is doubled
SELECT 'O''Brien' AS customer_name;
```

Doubling quotes solves **writing literals directly in an SQL statement**, but when values come from users or applications, you also need **parameterized queries** (Section 7).

## 4. Backslashes Do Not Have the Same Meaning in Every DBMS

In many programming languages, `\n` means newline, `\t` means tab, and `\'` escapes a quote. **SQL does not standardize backslash usage across all systems in the same way.**

In standard SQL string literal syntax, single quotes inside a string are doubled. Some DBMSs additionally support backslash escapes, while others only support them in special literals or when specific modes are toggled.

| DBMS | Practical Rule to Remember |
| --- | --- |
| **PostgreSQL** | `'...'` literals with `standard_conforming_strings = on` treat backslashes as ordinary characters; `E'...'` syntax supports escape sequences like `\n`, `\t`, `\\`, and `\'`. |
| **MySQL / MariaDB** | `'...'` literals normally interpret backslash escapes such as `\n`, `\t`, `\\`, `\'`; `NO_BACKSLASH_ESCAPES` changes this behavior. Always check `sql_mode` when relying on backslashes. |
| **SQL Server** | Does not use `\` as a general escape character in T-SQL string literals; write `''` for a single quote. `CHAR(10)`/`NCHAR(10)` and string concatenation can be used for control characters. |
| **SQLite** | Inside SQL literals, a backslash is an ordinary character; write `''` for a single quote. The `char(...)` function can generate characters from code points. |
| **Oracle Database** | Use `''` or alternative quoting syntax `q'[...]'`; backslashes are generally not escape characters in regular literals. |

### PostgreSQL: Distinguishing Standard Literals and `E'...'`

The example below is **for PostgreSQL with `standard_conforming_strings = on`**:

```sql
SHOW standard_conforming_strings;

-- The characters \ and n are kept literally:
SELECT 'Line 1\nLine 2' AS text_with_backslash;

-- \n is interpreted as an actual newline character:
SELECT E'Line 1\nLine 2' AS text_with_newline;

-- Another way to include a single quote in an E-string:
SELECT E'It\'s ready' AS sentence;

-- Standard SQL form, without the E-prefix:
SELECT 'It''s ready' AS portable_sentence;
```

Both expressions containing `\n` look similar, yet **produce different results** because the backslash is parsed differently. Never guess output from the visible characters alone: state the DBMS and execution mode explicitly.

PostgreSQL also offers **dollar-quoted strings**, useful when content contains many single quotes (common in functions/procedures):

```sql
-- PostgreSQL-specific syntax:
SELECT $$O'Brien said: 'Hello!'$$ AS statement;
SELECT $note$Line 1
Line 2 with 'quotes'$note$ AS multiline_text;
```

Everything between the two `$$` or `$note$` delimiters is kept as string content. If the content itself contains the delimiter you chose, change the delimiter tag. This is **not portable SQL syntax across all DBMSs**.

### MySQL: Checking the SQL Mode

```sql
-- MySQL:
SELECT VERSION() AS engine_version, @@SESSION.sql_mode AS sql_mode;

-- If NO_BACKSLASH_ESCAPES is NOT enabled, \n may produce a newline character:
SELECT 'Line 1\nLine 2' AS example_value;

-- Always use standard syntax for single quotes:
SELECT 'O''Brien' AS customer_name;
```

For real-world data like file paths `C:\new\logs`, placing the raw path in a literal with backslash escaping can yield surprising results (`\n` parsed as a newline). The robust approach is to **pass values via parameters**; if you must write a literal directly, apply the exact escaping rules for the DBMS and active `sql_mode`.

### SQL Server, Oracle, and Unicode

SQL Server uses the `N` prefix to create a **Unicode string literal (NVARCHAR)**:

```sql
-- SQL Server:
SELECT N'Tiếng Việt có dấu' AS unicode_text;
SELECT N'O''Brien' AS customer_name;
```

For Unicode data in T-SQL, `N'...'` is the standard choice, especially when comparing or storing `NVARCHAR` columns. The rule for internal single quotes remains `''`.

Oracle Database provides alternative quoting to avoid doubling many single quotes in quote-heavy strings:

```sql
-- Oracle (q-quoting); DUAL is for Oracle versions requiring FROM:
SELECT q'[It's called 'SQL']' AS message FROM DUAL;

-- Standard syntax also works:
SELECT 'It''s called ''SQL''' AS message FROM DUAL;
```

In `q'[ ... ]'`, `[` and `]` act as the delimiter pair for the string content. Do not use this syntax in PostgreSQL/MySQL/SQL Server unless explicitly supported.

## 5. Escaping Inside `LIKE` Is a Different Concept

In a `LIKE` condition, two characters carry special meaning inside a **search pattern**:

- `%` matches any sequence of 0 or more characters.
- `_` matches exactly **one** character according to the DBMS/collation matching rules.

PostgreSQL example (assuming a `product_code` column):

```sql
-- Codes starting with A:
SELECT product_code FROM products WHERE product_code LIKE 'A%';

-- Codes with exactly one character after A:
SELECT product_code FROM products WHERE product_code LIKE 'A_';
```

If you need to search for a **literal percent sign or underscore**, define an explicit escape character using the `ESCAPE` clause:

```sql
-- Match the exact string A_1, without treating _ as a wildcard:
SELECT product_code
FROM products
WHERE product_code LIKE 'A!_1' ESCAPE '!';

-- Match the exact string 100%, without treating the trailing % as a wildcard:
SELECT product_code
FROM products
WHERE product_code LIKE '100!%' ESCAPE '!';

-- Find strings containing a literal % character anywhere:
SELECT product_code
FROM products
WHERE product_code LIKE '%!%%' ESCAPE '!';
```

In `LIKE 'A!_1' ESCAPE '!'`:

1. The `'...'` quotes still delimit the **SQL literal**.
2. The `!` preceding `_` causes `_` to be treated as a literal underscore during **pattern matching**.
3. `!` itself has no escape meaning in an ordinary SQL literal unless `ESCAPE '!'` is specified in the `LIKE` expression.

Keep these two processing layers separate:

| Concern | Mechanism |
| --- | --- |
| Writing a literal containing a single quote `'` | Double it as `''` in the SQL literal (or use a parameter) |
| Writing newline/tab characters in a literal | DBMS-specific syntax/expression, e.g., PostgreSQL `E'...\n...'` |
| Matching a literal `%` or `_` in `LIKE` | Use `LIKE ... ESCAPE '!'` and `!%` / `!_` |
| Passing application input into `WHERE` or `INSERT` | Use bind parameters / prepared statements |

The `ESCAPE` clause is supported by many DBMSs, though default rules and dialect features differ (for example, SQL Server supports square-bracket patterns). Pick an explicit escape character, document the target engine, and **do not assume a backslash is always the `LIKE` escape character**.

## 6. Strings, Special Characters, and `NULL`

### Whitespace and Case Sensitivity

The two literals `'SQL'` and `' SQL '` do not contain the same character sequence. However, string comparisons can be affected by **collation**, column type (such as fixed-length `CHAR`), and trailing-space handling rules. Consequently, `=` or `LIKE` does not necessarily produce identical results across all DBMSs and collations.

```sql
-- PostgreSQL: observe the length and whitespace of literal values.
SELECT length(' SQL ') AS length_with_spaces,
       length('SQL') AS length_without_spaces;
```

Unicode is also part of string content: accented characters, emojis, or combining characters may be encoded and counted differently depending on encoding, collation, and functions. Always check database/client encoding and column types, particularly when passing Vietnamese text.

### `NULL` Is Not `'NULL'` or an Empty String

```sql
-- PostgreSQL / MySQL / SQLite / SQL Server:
SELECT 'NULL' AS visible_text,
       NULL AS missing_value,
       '' AS empty_text;
```

In SQL, check for `NULL` using `IS NULL`, not `= NULL`:

```sql
-- CORRECT: find rows where note_text is NULL
SELECT id FROM notes WHERE note_text IS NULL;

-- INCORRECT for finding NULL values:
SELECT id FROM notes WHERE note_text = NULL;
```

Important dialect detail: **Oracle Database treats empty strings `''` as `NULL` in many character contexts**. Thus, examples or conditions distinguishing `''` from `NULL` in PostgreSQL/SQLite cannot be ported directly to Oracle.

### Producing Control Characters in Strings

There is no single `\n` notation shared by every engine. When you genuinely need a newline in query output, use your DBMS's syntax:

| DBMS | Example Joining Two Strings with a Newline |
| --- | --- |
| PostgreSQL | `'Line 1' || CHR(10) || 'Line 2'` or `E'Line 1\nLine 2'` |
| MySQL | `CONCAT('Line 1', CHAR(10), 'Line 2')` |
| SQL Server | `N'Line 1' + NCHAR(10) + N'Line 2'` |
| SQLite | `'Line 1' || char(10) || 'Line 2'` |
| Oracle | `'Line 1' || CHR(10) || 'Line 2'` |

How newlines render also depends on the client: some result grids preserve newlines inside a cell, while others display symbols or wrap visually.

## 7. User Input: Use Parameters, Never String Concatenation

Suppose a user enters the name `O'Brien`. If an application concatenates SQL like this:

```java
// Example TO AVOID: concatenating user input directly into SQL.
String sql = "SELECT id, display_name FROM customers WHERE display_name = '"
        + inputName + "'";
```

then the single quote in `inputName` breaks the syntax. Worse, when an attacker crafts malicious SQL fragments, concatenation creates a **SQL injection** vulnerability. Manually calling `replace("'", "''")` is not a general defense strategy, because you must also account for DBMS behavior, encoding, escape modes, data types, and every insertion point in the statement.

**The standard application solution is prepared statements / bind parameters:** the SQL statement is defined separately from its values. JDBC example (assuming `connection` is an open `java.sql.Connection`):

```java
String sql = "SELECT id, display_name FROM customers WHERE display_name = ?";

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, inputName); // inputName can be "O'Brien"

    try (ResultSet rs = statement.executeQuery()) {
        while (rs.next()) {
            System.out.println(rs.getString("display_name"));
        }
    }
}
```

In this example, `?` is a value placeholder; `setString(1, inputName)` binds the string to the first parameter. The JDBC driver and DBMS handle the value at the protocol level instead of making the application stitch quotes together. The same pattern applies to `INSERT`/`UPDATE` statements and `WHERE` operands.

**Limitation:** placeholders are for **data values**, and cannot substitute table names, column names, `ORDER BY` keywords, or entire SQL expressions. If an application lets users pick a sort column, map their choice against a **predefined allowlist of valid column names** before assembling the SQL; still bind all filter values.

Parameterized `LIKE` patterns require extra care: if user input must be matched as **literal text**, the application must explicitly escape `%`, `_`, and the escape character inside the *pattern value*. Bind parameters prevent SQL injection, but they **do not disable `LIKE` wildcards**.

## 8. Hands-On Example in PostgreSQL

To illustrate everything together, this example targets **PostgreSQL** in a practice database using its own small table. If `sql_string_lab` already exists, choose another schema/name or check beforehand to avoid overwriting existing data.

```sql
CREATE TABLE sql_string_lab (
    id         INTEGER PRIMARY KEY,
    full_name  VARCHAR(100) NOT NULL,
    note_text  VARCHAR(200)
);

INSERT INTO sql_string_lab (id, full_name, note_text)
VALUES
    (1, 'O''Brien', '20% discount'),
    (2, 'Minh Anh', 'Code A_1'),
    (3, 'Linh', 'Path C:\docs\sql'),
    (4, 'Hà', NULL),
    (5, 'Quang', '');

-- Check a value containing a single quote:
SELECT id, full_name
FROM sql_string_lab
WHERE full_name = 'O''Brien';

-- Find values containing a literal percent sign:
SELECT id, note_text
FROM sql_string_lab
WHERE note_text LIKE '%!%%' ESCAPE '!';

-- Find values containing a literal underscore:
SELECT id, note_text
FROM sql_string_lab
WHERE note_text LIKE '%!_%' ESCAPE '!';

-- Distinguish NULL and empty string in PostgreSQL:
SELECT id, note_text
FROM sql_string_lab
WHERE note_text IS NULL;

SELECT id, note_text
FROM sql_string_lab
WHERE note_text = '';

-- Inspect backslash handling in a standard PostgreSQL environment:
SHOW standard_conforming_strings;
SELECT id, note_text
FROM sql_string_lab
WHERE id = 3;
```

In standard PostgreSQL, `standard_conforming_strings` is enabled, so the path string in `INSERT` is stored with its `\` characters intact. If an environment changes this setting, results can differ; the `SHOW` command helps detect that.

To clean up the practice data, drop only **the table you just created**:

```sql
DROP TABLE sql_string_lab;
```

Do not run `DROP TABLE` on a database containing data you need to keep.

## 9. Common Errors and How to Diagnose Them

| Symptom | Likely Cause | Fix |
| --- | --- | --- |
| Syntax error near `Brien` in `'O'Brien'` | The literal closed prematurely at the quote inside the name | Write `'O''Brien'`; in applications, bind parameters |
| `"hello"` is treated as a column name or fails | Double quotes denote an identifier or depend on DBMS mode | Use `'hello'` for strings |
| `C:\new\logs` turns into text with an unexpected line break | The DBMS/mode is interpreting `\n` as an escape sequence | Use bind parameters or syntax matching the engine/mode |
| `LIKE 'A_1'` also matches `AB1` | `_` acts as a wildcard | Write `LIKE 'A!_1' ESCAPE '!'` |
| `LIKE '100%'` matches `1000` | `%` acts as a wildcard | Write `LIKE '100!%' ESCAPE '!'` |
| `WHERE col = NULL` finds no NULL rows | Comparing against NULL never returns TRUE | Use `IS NULL` |
| Condition `col = ''` behaves differently on Oracle | Oracle treats empty strings as NULL | Follow Oracle semantics, consider `IS NULL` and data modeling |
| Vietnamese text/names show garbled characters | Encoding, column type, client, or literal mechanism mismatch | Check UTF-8/Unicode, column types, and Unicode literals (e.g., T-SQL `N'...'`) |
| SQL written in Java has many `\` characters | Java string literals have their own escaping layer before SQL is sent | Separate **Java source string → SQL text → SQL literal**; prefer parameters |

**Three layers to track when embedding SQL in application code:** the programming language's source string has its own literal escaping rules; the SQL text sent to the DBMS has its own parser rules; and the final string value stored or evaluated by the DBMS is the resulting layer. For example, `"\n"` in Java creates a newline in the Java string, whereas the two characters `\` and `n` in Java must be written `"\\n"`. By contrast, SQL in standalone `.sql` files does not pass through Java's string-escaping layer.

## 10. Practice Exercises

**Exercise 1 — Identify Values.** Given the literals `'SQL'`, `'SQL '`, `''`, `'NULL'`, and `NULL`, describe each value and state which one is not a string.

**Exercise 2 — Write Valid Literals.** Convert the following text values into SQL literals using single quotes: `I'm ready`; `'Database'` (including the quotes in the data); `O'Brien's book`.

**Exercise 3 — Literal LIKE Matching.** Write `LIKE` expressions to match the exact code `A_1` and to find all notes containing a percent sign `%`, choosing `!` as the escape character.

**Exercise 4 — Explain DBMS Differences.** Why can `SELECT 'A\nB';` produce different outputs between default PostgreSQL and MySQL with `NO_BACKSLASH_ESCAPES` disabled? Should `\'` be used to escape single quotes in cross-DBMS SQL?

**Exercise 5 — Safe Querying.** An application takes a username from a form to query the `customers` table. Write a JDBC-compatible SQL query with a placeholder, and describe the step to bind the string value.

### Suggested Answers

1. `'SQL'` has three characters; `'SQL '` has an extra trailing space; `''` is an empty string in many DBMSs, though Oracle generally treats it as `NULL`; `'NULL'` is a four-character string; `NULL` is not a string.
2. `'I''m ready'`, `'''Database'''`, `'O''Brien''s book'`.
3. `LIKE 'A!_1' ESCAPE '!'` and `LIKE '%!%%' ESCAPE '!'`.
4. PostgreSQL with `standard_conforming_strings = on` keeps backslashes literal inside regular string literals; default MySQL may treat `\n` as a newline. Do not use `\'` as a portable cross-DBMS rule; use `''` or bind parameters.
5. `SELECT id, display_name FROM customers WHERE display_name = ?`; call `PreparedStatement#setString(1, inputName)` to pass the data.

The key takeaway from this practice is knowing how to **distinguish string literal syntax, `LIKE` pattern escaping, and query parameters**. Whenever dialect-specific syntax is involved, note the DBMS along with its version/compatibility mode so others can reproduce the example reliably.
