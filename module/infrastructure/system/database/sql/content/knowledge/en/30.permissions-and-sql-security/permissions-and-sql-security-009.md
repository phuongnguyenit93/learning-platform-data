# LIKE Wildcards and How They Differ From SQL Injection Protection

SQL `LIKE` matches strings against a pattern. Its two fundamental wildcards are percent (`%`) and underscore (`_`):

- Percent matches zero, one, or more characters.
- Underscore matches exactly one character according to the DBMS and data-type rules.

Example:

```sql
SELECT product_id, product_name
FROM products
WHERE product_name LIKE 'Phone%';
```

This pattern matches names starting with `Phone`. It is neither a regular expression nor a SQL fragment added by the user.

When search text comes from users, distinguish two separate issues:

1. **SQL injection:** untrusted input is concatenated into SQL text and can alter the syntax or logic of the statement.
2. **LIKE wildcards:** even when a parameter is safely bound, `%` and `_` inside the pattern value still act as wildcards, potentially broadening results beyond intent.

> **Prepared statements protect SQL structure. LIKE escaping protects search-pattern semantics. Both solve different problems and may need to be used together.**

This lesson belongs to the **Database SQL** module, chapter **Permissions and Secure SQL**, topic **"LIKE Wildcards and How They Differ From SQL Injection Protection."** PostgreSQL is the primary illustrative DBMS; later sections compare MySQL, SQL Server, Oracle, and SQLite.

## 1. LIKE Is Pattern Matching

Suppose we have a table:

```sql
CREATE TABLE products (
    product_id INTEGER PRIMARY KEY,
    product_name VARCHAR(150) NOT NULL,
    category VARCHAR(50) NOT NULL
);

INSERT INTO products (product_id, product_name, category)
VALUES
    (1, 'Phone Alpha', 'mobile'),
    (2, 'Phone Beta', 'mobile'),
    (3, 'Headphone Mini', 'accessory'),
    (4, 'Phone Case', 'accessory'),
    (5, 'Smart Watch', 'wearable'),
    (6, 'Phone_Pro', 'mobile'),
    (7, '100% Cotton Cable', 'accessory'),
    (8, 'A!B Adapter', 'accessory');
```

### 1.1. No Wildcards

```sql
SELECT product_id, product_name
FROM products
WHERE product_name LIKE 'Phone Alpha';
```

This matches the string per the DBMS's collation rules. It does not automatically search substrings in the middle.

### 1.2. Starts With a Prefix

```sql
SELECT product_id, product_name
FROM products
WHERE product_name LIKE 'Phone%';
```

`Phone%` matches names starting with `Phone`, followed by zero or more characters—for example `Phone Alpha`, `Phone Beta`, `Phone Case`, and `Phone_Pro`.

### 1.3. Ends With a Suffix

```sql
SELECT product_id, product_name
FROM products
WHERE product_name LIKE '%Mini';
```

`%Mini` matches names ending with `Mini`, such as `Headphone Mini`.

### 1.4. Contains a Substring

```sql
SELECT product_id, product_name
FROM products
WHERE product_name LIKE '%Phone%';
```

`%Phone%` matches `Phone` anywhere in the string. Results can include `Phone Alpha`, `Phone Case`, and `Headphone Mini`.

### 1.5. Underscore Is a Wildcard

```sql
SELECT product_id, product_name
FROM products
WHERE product_name LIKE 'Phone_Pro';
```

The underscore in the middle matches any single character. It does not require a literal underscore. The pattern can match `Phone_Pro`, `PhoneXPro`, or any single character in that position.

## 2. Two Basic Wildcards

| Character | Meaning | Example |
|---|---|---|
| `%` | Zero or more characters | `Cat%` matches `Cat`, `Cats`, `Cat Food` |
| `_` | One character | `C_t` matches `Cat`, `Cot` |
| No wildcard | Exact pattern match | `Cat` |

Test:

```sql
SELECT
    'Cat' LIKE 'Cat%' AS percent_can_match_empty,
    'Cat' LIKE 'C_t' AS underscore_matches_one,
    'Cart' LIKE 'C_t' AS underscore_is_not_many;
```

Percent can match an empty string, so `'Cat' LIKE 'Cat%'` is TRUE. Underscore matches only one character, so `'Cat' LIKE 'C_t'` is TRUE while `'Cart' LIKE 'C_t'` is FALSE.

### 2.1. LIKE Is Not Regex

`LIKE` has a simpler pattern language than regular expressions:

- Percent matches zero or more characters.
- Underscore matches one character.
- `LIKE` does not provide regex groups, lookaheads, quantifiers, or alternations.
- Some DBMSs add proprietary syntax; SQL Server has bracket expressions.

If you need regex, use the DBMS's appropriate regex functions. Do not try simulating complex regexes with `LIKE`.

## 3. Escaping Wildcards to Match Literal Characters

Suppose a user enters `Phone_Pro` and wants to match the literal underscore. `%Phone_Pro%` falls short because `_` remains a wildcard.

We choose `!` as the escape character:

```sql
SELECT product_id, product_name
FROM products
WHERE product_name LIKE '%Phone!_Pro%' ESCAPE '!';
```

In the pattern:

- `!_` represents a literal underscore.
- `!%` represents a literal percent sign.
- `!!` represents a literal exclamation mark.
- The outer two `%` signs remain wildcards for substring matching.

### 3.1. Matching a Literal Percent Sign

```sql
SELECT product_id, product_name
FROM products
WHERE product_name LIKE '%100!%%' ESCAPE '!';
```

This matches strings containing `100%`. The inner `!%` is a literal percent sign; the outer `%` signs are wildcards.

### 3.2. Matching the Literal Escape Character

```sql
SELECT product_id, product_name
FROM products
WHERE product_name LIKE '%A!!B%' ESCAPE '!';
```

Two consecutive exclamation marks represent one literal exclamation mark in the target data.

### 3.3. Application-Layer Escape Function

If input is literal text, construct the pattern:

```python
def escape_like_literal(value: str) -> str:
    return (
        value
        .replace("!", "!!")
        .replace("%", "!%")
        .replace("_", "!_")
    )

def contains_pattern(value: str) -> str:
    return "%" + escape_like_literal(value) + "%"
```

Always escape the escape character first, then `%` and `_`. If you replaced `%` first, the newly inserted escape characters would be escaped a second time, corrupting the pattern.

| Literal input | Contains pattern |
|---|---|
| `Phone` | `%Phone%` |
| `Phone_Pro` | `%Phone!_Pro%` |
| `100%` | `%100!%%` |
| `A!B` | `%A!!B%` |
| `100!_%` | `%100!!!_!%%` |

### 3.4. LIKE Escaping Differs From SQL String Escaping

- SQL string quoting handles quotes and literal boundaries in a SQL statement.
- LIKE escaping controls whether `%` and `_` act as wildcards or literal search characters.

Escaping `%` and `_` **does not stop SQL injection**. Manually doubling quotes also does not replace prepared statements.

## 4. LIKE Wildcards Differ From SQL Injection

### 4.1. SQL Injection From Concatenating Input Into SQL

Unsafe code:

```python
user_input = request.args["q"]

sql = (
    "SELECT product_id, product_name "
    "FROM products "
    "WHERE product_name LIKE '%" + user_input + "%'"
)
```

A user could enter:

```text
%' OR 1=1 --
```

After concatenation, the SQL becomes:

```sql
SELECT product_id, product_name
FROM products
WHERE product_name LIKE '%%' OR 1=1 --%';
```

The single quote closes the literal, `OR 1=1` alters the logic, and `--` can start a comment depending on DBMS syntax. This is SQL injection because input alters statement structure.

### 4.2. Valid Wildcards Are Not Injection

Consider a prepared statement:

```sql
SELECT product_id, product_name
FROM products
WHERE product_name LIKE ?;
```

If the bound parameter is just `%`, the DBMS receives a valid pattern value. It cannot close the literal or append SQL clauses, yet it still matches every non-NULL name.

That is **LIKE semantics**, not SQL injection.

### 4.3. Two Layers of Protection

| Case | Parameter binding | LIKE escaping |
|---|---|---|
| Input contains quotes | Cannot become SQL syntax | Not LIKE escaping's job |
| Input contains `%` | Not injection, still wildcard | Escape to `!%` if literal needed |
| Input contains `_` | Not injection, still wildcard | Escape to `!_` |
| Input is `%' OR 1=1 --` | Treated wholly as a value, no SQL condition injected | Escape `%` if literal needed |
| Input chooses table name | Placeholders do not replace identifiers | Unrelated |
| Input chooses `ASC`/`DESC` | Placeholders do not replace keywords | Unrelated |

### 4.4. Prepared Statements Can Still Match Too Broadly

Binding `%100%%` is SQL-safe yet matches strings starting with `100` followed by anything. It does not necessarily match the literal `100%`.

For literal matching, escape `%` inside the pattern. A query can be **SQL-safe yet semantically wrong for search**.

### 4.5. Wildcard Abuse Is a Separate Risk

A user entering `%` can cause a query to return almost all data within their permitted scope. This can lead to broad result sets, expensive queries, CPU/I/O load, and bandwidth consumption.

That is a feature-control, authorization, and resource-management issue. Do not label every `%` input as SQL injection.

## 5. Prepared Statements Are the Primary Defense

### 5.1. Java: Unsafe String Concatenation

```java
String sql =
    "SELECT product_id, product_name " +
    "FROM products " +
    "WHERE product_name LIKE '%" + userInput + "%'";

Statement statement = connection.createStatement();
ResultSet rs = statement.executeQuery(sql);
```

User data is spliced directly into SQL text and can alter syntax.

### 5.2. Java: Binding the Pattern

```java
String sql = """
    SELECT product_id, product_name
    FROM products
    WHERE product_name LIKE ?
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, "%" + userInput + "%");

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            System.out.println(rs.getString("product_name"));
        }
    }
}
```

`PreparedStatement` isolates the value from SQL structure. Quotes, comment markers, or `OR 1=1` inside `userInput` cannot become SQL syntax.

However, `%` and `_` inside `userInput` remain wildcards. For literal matching, add the escaping layer.

### 5.3. Java: Binding an Escaped Pattern

```java
static String escapeLikeLiteral(String value) {
    return value
        .replace("!", "!!")
        .replace("%", "!%")
        .replace("_", "!_");
}

String sql = """
    SELECT product_id, product_name
    FROM products
    WHERE product_name LIKE ? ESCAPE '!'
    """;

String pattern =
    "%" + escapeLikeLiteral(userInput) + "%";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, pattern);

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            System.out.println(rs.getString("product_name"));
        }
    }
}
```

Two distinct layers:

1. Prepared statements protect SQL syntax.
2. The escape function protects the literal meaning of the LIKE pattern.

### 5.4. Intentional Pattern Search

If a feature allows users to enter `Phone%` for prefix matching, bind the pattern verbatim and document the wildcard syntax. Do not escape `%`/`_` when they are intentional features, while still capping input length and query cost.

Prefer separating `searchContainsLiteral(text)` and `searchByPattern(pattern)` APIs instead of mixing both modes.

## 6. Syntax Across DBMSs

### 6.1. PostgreSQL

```sql
SELECT product_id, product_name
FROM products
WHERE product_name LIKE $1 ESCAPE '!';
```

PostgreSQL offers `ILIKE` for case-insensitive matching under applicable locale/collation rules:

```sql
SELECT product_id, product_name
FROM products
WHERE product_name ILIKE $1 ESCAPE '!';
```

`ILIKE` is a PostgreSQL extension, not universal SQL syntax.

In JDBC, use `?` placeholders with `PreparedStatement`:

```java
String sql = """
    SELECT product_id, product_name
    FROM products
    WHERE product_name ILIKE ? ESCAPE '!'
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, containsPattern(userInput));
    // executeQuery...
}
```

### 6.2. MySQL

```sql
SELECT product_id, product_name
FROM products
WHERE product_name LIKE ? ESCAPE '!';
```

Or build wildcards with `CONCAT`:

```sql
SELECT product_id, product_name
FROM products
WHERE product_name LIKE CONCAT('%', ?, '%') ESCAPE '!';
```

If the parameter is literal text, still escape `%`, `_`, and the escape character before binding.

MySQL has backslash and SQL-mode rules affecting escapes. Column/expression collation governs case sensitivity. Using an explicit `ESCAPE` makes the pattern contract clearer, though syntax should still be verified for your exact version and driver.

### 6.3. SQL Server

```sql
SELECT product_id, product_name
FROM dbo.products
WHERE product_name LIKE @pattern ESCAPE N'!';
```

SQL Server also has square-bracket wildcards:

| Pattern | Meaning |
|---|---|
| `[abc]` | One character in the set `a`, `b`, `c` |
| `[a-f]` | One character in range `a` to `f` per collation |
| `[^abc]` | One character not in the set `a`, `b`, `c` |
| `[_]` | Literal underscore in SQL Server patterns |
| `[%]` | Literal percent sign in SQL Server patterns |

Example:

```sql
SELECT product_id, product_name
FROM dbo.products
WHERE product_name LIKE N'%Phone[_]Pro%';
```

When building a dedicated literal-search helper for SQL Server, besides `%` and `_`, handle bracket syntax `[` and `]` per SQL Server rules (e.g., `[[]` for a literal `[` or escaping `[` with the `ESCAPE` character). Test generated patterns against your real SQL Server version and collation.

**Parameter binding does not disable SQL Server's bracket wildcards.**

### 6.4. Oracle Database

```sql
SELECT product_id, product_name
FROM products
WHERE product_name LIKE :pattern ESCAPE '!';
```

Oracle supports `%`, `_`, and `ESCAPE`. Case sensitivity is affected by collation and linguistic settings; never assume every schema yields identical results.

### 6.5. SQLite

```sql
SELECT product_id, product_name
FROM products
WHERE product_name LIKE ?1 ESCAPE '!';
```

SQLite defaults to case-insensitive matching for ASCII characters under standard behavior, yet lacks full Unicode case folding outside ASCII. The ICU extension or custom collations/functions can alter this behavior.

Do not rely on `PRAGMA case_sensitive_like` as a default solution for new applications; this pragma is marked deprecated in current SQLite documentation.

## 7. Collation, Case Sensitivity, and Unicode

Collation determines how a DBMS compares strings: case sensitivity, accent sensitivity, language rules, sort ordering, and certain Unicode/index behaviors.

Example:

```sql
WHERE product_name LIKE 'phone%'
```

can match `Phone Alpha` under a case-insensitive collation while failing to match under a case-sensitive collation.

| DBMS | Behavior to note |
|---|---|
| PostgreSQL | `LIKE` and `ILIKE`; collation/locale |
| MySQL | Collation and character set |
| SQL Server | Column/expression collation |
| Oracle | Collation and linguistic settings |
| SQLite | Default ASCII case-insensitive; watch Unicode |

### 7.1. One Character Is Not Always One Visible Character

Underscore is commonly described as matching one character, yet Unicode can represent a single visible character using multiple code points, such as a base letter plus combining diacritics. Engine, encoding, and collation rules vary.

Do not use `LIKE` with a single `_` to validate the number of visible UI characters across all languages. If length limits by grapheme cluster are needed, handle them with a Unicode library in the application layer.

### 7.2. Trailing Whitespace

Fixed-length `CHAR`, `VARCHAR`, and collations can affect trailing-space comparisons. For identifiers or strings needing exact matching, test leading/trailing spaces, tabs, newlines, empty strings, `NULL`, case sensitivity, and combining Unicode characters.

Never blindly `TRIM` all input if whitespace can be a valid part of the value.

## 8. NULL and LIKE

`NULL` is not an empty string:

```sql
SELECT
    NULL LIKE 'A%' AS null_result,
    '' LIKE 'A%' AS empty_result;
```

The first expression evaluates to `UNKNOWN`/`NULL`; the second evaluates to `FALSE`. In `WHERE`, only `TRUE` rows are selected.

If a column is nullable and business rules treat `NULL` like an empty string, you can write:

```sql
WHERE COALESCE(product_name, '') LIKE :pattern
```

However, wrapping a column in a function can hinder index usage. Define a clear `NULL` policy and design queries accordingly.

## 9. LIKE and Indexes

### 9.1. Prefix Search

```sql
SELECT *
FROM products
WHERE product_name LIKE 'Phone%';
```

A B-tree index can accelerate some prefix patterns depending on collation, DBMS, operator class, statistics, and selectivity.

```sql
CREATE INDEX products_name_idx
ON products(product_name);
```

In PostgreSQL, certain collations require an operator class such as `text_pattern_ops` for prefix matching. Never add specialized indexes without inspecting execution plans.

### 9.2. Suffix and Contains

```sql
WHERE product_name LIKE '%Pro'
```

```sql
WHERE product_name LIKE '%Phone%'
```

Leading wildcards prevent a standard B-tree from locating a contiguous prefix range, forcing the query to scan many rows.

In PostgreSQL, `pg_trgm` can accelerate contains patterns using GIN/GiST trigram indexes:

```sql
CREATE EXTENSION IF NOT EXISTS pg_trgm;

CREATE INDEX products_name_trgm_idx
ON products
USING GIN (product_name gin_trgm_ops);
```

Measure:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT *
FROM products
WHERE product_name ILIKE '%phone%';
```

Very short patterns may not yield enough useful trigrams.

### 9.3. Indexes on LOWER

PostgreSQL supports expression indexes:

```sql
CREATE INDEX products_name_lower_idx
ON products (LOWER(product_name));
```

Query:

```sql
SELECT *
FROM products
WHERE LOWER(product_name) LIKE LOWER($1);
```

Expression indexes can assist compatible expressions. There is no guarantee every wildcard shape, collation, or contains pattern will use the index.

### 9.4. Reading Plans Properly

A Seq Scan on a small table can beat an Index Scan. When evaluating, compare identical data and filters, check estimated vs. actual rows, buffers, pattern length, selectivity, and multiple runs. The goal is good overall performance, not forcing the planner to pick an index at all costs.

## 10. Dynamic Identifiers and SQL Injection

Placeholders bind values; they do not substitute table names, column names, operators, or keywords.

The following does not work as intended:

```sql
SELECT * FROM ? WHERE product_name LIKE ?;
```

If users choose a sort column, map choices through an allowlist:

```java
Map<String, String> sortColumns = Map.of(
    "name", "product_name",
    "price", "unit_price",
    "id", "product_id"
);

String sortColumn = sortColumns.get(requestedSort);
if (sortColumn == null) {
    throw new IllegalArgumentException("Invalid sort field");
}

String sql =
    "SELECT product_id, product_name, unit_price " +
    "FROM products WHERE product_name LIKE ? " +
    "ORDER BY " + sortColumn;
```

The identifier comes from a fixed application-controlled set; the pattern stays bound. Sort directions `ASC`/`DESC` should also go through an allowlist.

### 10.1. Stored Procedures Can Still Suffer Injection

A stored procedure concatenating input into dynamic SQL still carries injection risk. Use your DBMS's bind mechanism: PostgreSQL `EXECUTE ... USING`, Oracle `EXECUTE IMMEDIATE ... USING`, SQL Server parameterized `sp_executesql`, or MySQL prepared statements.

A stored procedure is a way to organize logic, not an automatic sanitizer for input.

### 10.2. Do Not Use Blacklists

Never simply strip quotes, comment markers, semicolons, the word `SELECT`, or percent signs. Blacklists miss edge syntax and corrupt valid data. Use bind parameters for values, allowlists for dynamic syntax, and LIKE escaping for literal patterns.

## 11. Data Authorization Is Independent of LIKE

A SQL-safe query can still have an authorization flaw:

```sql
SELECT product_id, product_name
FROM products
WHERE tenant_id = :tenant_id
  AND product_name LIKE :pattern;
```

`tenant_id` must come from a trusted server authentication context or undergo permission checks. Trusting a client-supplied `tenant_id` lets users view another tenant's data despite parameterization.

A user entering `%` can retrieve all products within their authorized scope. That may be overly broad for the UI, yet it is not injection.

| Layer | Mechanism |
|---|---|
| SQL structure | Prepared statement / bind parameters |
| LIKE pattern | Escape wildcards if literal |
| Dynamic identifiers | Allowlist and DBMS-specific quoting |
| Data scope | Authorization, tenant filters, RLS/views |
| System load | Input caps, timeouts, rate limits, pagination |
| Unicode/case | Collations and realistic test data |
| Logs | Proper redaction and retention |
| Dynamic SQL | Bind variables and allowlists |

To curb wildcard abuse, limit pattern length, result counts, query timeouts, and call rates. You can require minimum query length for contains search or use trigram/full-text indexes where appropriate.

`LIMIT` does not replace authorization; it only caps returned rows.

## 12. Literal Search and Pattern Search Are Two API Contracts

### 12.1. Literal Search

A user types `100%` wanting to find the literal percent sign. The app escapes the escape character, `%`, and `_`, adds outer wildcards if doing contains matching, binds the pattern, and includes `ESCAPE`.

### 12.2. Pattern Search

A user types `Phone%` wanting `%` to act as a wildcard. The app binds the pattern as-is, documents the syntax, and limits resources. Do not escape wildcards when the feature intentionally exposes them.

Avoid overloading one parameter to act ambiguously as both literal and pattern.

## 13. LIKE, Full-Text, Trigram, and Regex

`LIKE` with leading and trailing wildcards is easy to understand, yet not optimal for every text-search workload.

### 13.1. Full-Text Search

When you need word matching, stemming, tokenizers, language rules, and relevance ranking, consider:

- PostgreSQL: `tsvector`, `tsquery`, `to_tsvector`.
- MySQL: `FULLTEXT` and `MATCH ... AGAINST`.
- SQL Server: Full-Text Search.
- Oracle: Oracle Text.
- SQLite: FTS5.

Full-text has different semantics than `LIKE`; tokenizers and languages affect matches. It does not replace literal substring matching.

### 13.2. Trigram

PostgreSQL `pg_trgm` accelerates contains and fuzzy matching. It is a search/performance tool, not a SQL injection defense. Input must still be bound.

### 13.3. Regex

PostgreSQL, MySQL, and Oracle provide regex functions/operators; SQLite depends on extensions or application functions; core SQL Server lacks an equivalent built-in regex suite.

Regex is more expressive than `LIKE` and can burn CPU on complex patterns. Cap pattern complexity and execution time.

## 14. Testing LIKE and SQL Injection

Sending only one injection payload is insufficient. Separate tests for SQL structure from tests for pattern semantics.

### 14.1. Input Matrix for Literal Contains

| Input | What to match | Expected |
|---|---|---|
| `Phone` | Substring `Phone` | Matches names containing `Phone` |
| `Phone_Pro` | Literal underscore | Does not treat `_` as wildcard |
| `100%` | Literal percent | Does not expand to arbitrary suffixes |
| `A!B` | Literal escape char | Escapes the escape character itself |
| `' OR 1=1 --` | Literal string | Does not alter SQL structure |
| `%` | Literal percent | Matches only names containing `%` |
| Empty string | Empty input | Reject or follow explicit policy |
| `NULL` | Missing input | Handle per API contract |

### 14.2. Testing Parameterization

- Bind input containing quotes.
- Bind input containing comment markers.
- Bind input containing semicolons.
- Bind input containing `%` and `_`.
- Confirm SQL text never changes.
- Confirm only matching data returns.

Run tests in a test database; never send dangerous payloads against production.

### 14.3. Testing the Escape Function

```python
cases = {
    "Phone": "%Phone%",
    "Phone_Pro": "%Phone!_Pro%",
    "100%": "%100!%%",
    "A!B": "%A!!B%",
}

for raw, expected in cases.items():
    actual = "%" + escape_like_literal(raw) + "%"
    assert actual == expected
```

This is a unit test for the pattern builder. Integration tests against the actual DBMS are still required to verify `ESCAPE`, collation, and Unicode.

### 14.4. Testing Collation

Create test data with `Phone`/`phone`, `cafe`/`café`, accented uppercase/lowercase characters, combining Unicode, trailing spaces, and non-ASCII characters. Record actual behavior for your exact collation and version. Never extrapolate SQLite behavior to MySQL or SQL Server.

## 15. Python With SQLite: Literal Substring Search

```python
import sqlite3

def escape_like_literal(value: str) -> str:
    return (
        value
        .replace("!", "!!")
        .replace("%", "!%")
        .replace("_", "!_")
    )

def search_products(connection, user_text: str):
    pattern = "%" + escape_like_literal(user_text) + "%"

    sql = """
        SELECT product_id, product_name
        FROM products
        WHERE product_name LIKE ? ESCAPE '!'
        ORDER BY product_id
        LIMIT 50
    """

    return connection.execute(sql, (pattern,)).fetchall()
```

The SQL text is fixed; the pattern is bound; wildcards are escaped because input is literal. `LIMIT` caps returned rows without replacing authorization.

If the feature intentionally accepts user patterns, bind the pattern verbatim and document `%`/`_` as wildcards:

```python
def search_by_pattern(connection, user_pattern: str):
    sql = """
        SELECT product_id, product_name
        FROM products
        WHERE product_name LIKE ? ESCAPE '!'
        ORDER BY product_id
        LIMIT 50
    """
    return connection.execute(sql, (user_pattern,)).fetchall()
```

## 16. JDBC: Input Validation and Pattern Binding

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public final class ProductSearch {
    private ProductSearch() {}

    private static String escapeLikeLiteral(String value) {
        return value
            .replace("!", "!!")
            .replace("%", "!%")
            .replace("_", "!_");
    }

    public static void search(
            Connection connection,
            String userText
    ) throws SQLException {
        if (userText == null) {
            throw new IllegalArgumentException(
                "Search text must not be null");
        }
        if (userText.length() > 100) {
            throw new IllegalArgumentException(
                "Search text is too long");
        }

        String pattern =
            "%" + escapeLikeLiteral(userText) + "%";

        String sql = """
            SELECT product_id, product_name
            FROM products
            WHERE product_name LIKE ? ESCAPE '!'
            ORDER BY product_id
            """;

        try (PreparedStatement ps =
                 connection.prepareStatement(sql)) {
            ps.setString(1, pattern);

            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    System.out.println(
                        rs.getString("product_name"));
                }
            }
        }
    }
}
```

The method receives `Connection` from the caller and does not close it; transaction and connection lifecycle remain owned by the caller layer. `PreparedStatement` and `ResultSet` close via try-with-resources.

## 17. Dynamic SQL Inside Stored Procedures

Stored procedures using static parameterized SQL are straightforward to keep safe:

```sql
SELECT product_id, product_name
FROM products
WHERE product_name LIKE p_pattern;
```

However, a procedure concatenating input into dynamic SQL remains vulnerable:

```text
sql_text = 'SELECT ... WHERE product_name LIKE '''
           + p_pattern + '''';
EXECUTE sql_text;
```

When using dynamic SQL, bind variables for values, allowlist dynamic identifiers/keywords, and apply separate LIKE escaping if literal matching is required. Stored procedures do not sanitize input automatically.

## 18. Decision Table

| Requirement | Pattern / Mechanism | Protection |
|---|---|---|
| Prefix `Phone` | `Phone%` | Bind pattern |
| Suffix `Mini` | `%Mini` | Bind; evaluate performance |
| Contains literal `100%` | `%100!%%` with `ESCAPE '!'` | Bind + LIKE escape |
| Contains literal `A_B` | `%A!_B%` | Bind + LIKE escape |
| Allow wildcards | User-supplied pattern | Bind, load limits, authorization |
| Case-insensitive | Collation/`ILIKE`/DBMS function | Bind, verify index usage |
| Word/language search | Full-text | Bind query, resource limits |
| Contains on large data | Trigram/search index | Bind and authorization |
| Dynamic sort column | Identifier allowlist | Never bind identifier as value |
| Tenant selection | ID from auth context | Authorization / RLS |

## 19. Common Misconceptions

1. **Prepared statements turn `%` into a plain character.** False: `%` remains a wildcard.
2. **A user entering `%` is SQL injection.** False: when properly bound, it is LIKE semantics.
3. **Escaping `%` and `_` is enough to stop injection.** False: parameterization is still required.
4. **Replacing `'` with `''` is just as reliable.** Not as reliable as bind parameters.
5. **LIKE is the same as regex.** False: simpler and different pattern language.
6. **All DBMSs share identical wildcards.** False: SQL Server has bracket expressions.
7. **ILIKE exists in every DBMS.** False: it is a PostgreSQL extension.
8. **LIKE with a leading wildcard always uses B-trees.** Usually ineffective.
9. **Placeholders substitute table/column names.** No; identifiers need allowlists.
10. **Stored procedures cannot suffer injection.** False if dynamic SQL concatenates input.
11. **LIMIT solves authorization.** False; access rights must be enforced separately.
12. **NULL LIKE `%` is TRUE.** False; it evaluates to UNKNOWN.
13. **LIKE is always case-sensitive.** Depends on collation and DBMS.
14. **Escaping twice is harmless.** False; it alters the pattern meaning.
15. **Literal search and pattern search share one API.** No; define explicit contracts.
16. **Parameterization removes the need for load limits.** False; wildcards can still trigger broad queries.

## 20. Practice Exercises With Solutions

### Exercise 1. Match Names Starting With Phone

**Solution:** pattern `Phone%`.

### Exercise 2. Match Names Ending With Mini

**Solution:** pattern `%Mini`.

### Exercise 3. Match Names Containing Phone

**Solution:** pattern `%Phone%`.

### Exercise 4. Can Percent Match an Empty String?

**Solution:** Yes. It matches zero or more characters.

### Exercise 5. How Many Characters Does Underscore Match?

**Solution:** One character per the DBMS's LIKE rules.

### Exercise 6. Match Literal Phone_Pro

```sql
WHERE product_name LIKE '%Phone!_Pro%' ESCAPE '!'
```

**Solution:** the underscore is escaped so it matches literally.

### Exercise 7. Match Literal 100%

```sql
WHERE product_name LIKE '%100!%%' ESCAPE '!'
```

**Solution:** the inner percent is escaped; the outer two percents are wildcards.

### Exercise 8. Match Literal A!B

```sql
WHERE product_name LIKE '%A!!B%' ESCAPE '!'
```

**Solution:** two exclamation marks represent one literal exclamation mark.

### Exercise 9. Why Escape the Exclamation Mark First?

**Solution:** so escape characters inserted while escaping `%` and `_` are not escaped a second time.

### Exercise 10. Does Binding % Cause Injection?

**Solution:** No, when properly bound. It can still broaden results because it is a wildcard.

### Exercise 11. What Does Concatenating `%' OR 1=1 --` Into SQL Cause?

**Solution:** it can close the literal, inject a logical condition, and comment out the remainder; this is SQL injection.

### Exercise 12. Primary Defense Against SQL Injection?

**Solution:** prepared statements / bind parameters for values.

### Exercise 13. Do You Manually Escape Quotes in Bound Parameters?

**Solution:** Not to protect SQL structure. For literal LIKE, escape pattern metacharacters per a separate contract.

### Exercise 14. What Unique Wildcards Does SQL Server Have?

**Solution:** bracket expressions such as `[abc]`, `[a-f]`, and `[^...]`.

### Exercise 15. Does PostgreSQL Have ILIKE?

**Solution:** Yes; it is a PostgreSQL extension for case-insensitive matching.

### Exercise 16. How Does MySQL LIKE Handle Case Sensitivity?

**Solution:** Depends on collation and character set.

### Exercise 17. SQLite LIKE With Vietnamese Unicode?

**Solution:** lacks full Unicode case folding outside ASCII by default; consider ICU or a custom solution.

### Exercise 18. What Does `NULL LIKE '%'` Return?

**Solution:** `UNKNOWN`/`NULL`; `WHERE` excludes that row.

### Exercise 19. Why Can Contains Search Be Slow?

**Solution:** leading wildcards prevent standard B-tree prefix index usage. Consider trigram, full-text, or search indexes.

### Exercise 20. Can a Placeholder Replace an ORDER BY Column Name?

**Solution:** No. Use an identifier allowlist and bind values.

### Exercise 21. Is a Stored Procedure Concatenating Dynamic SQL Safe?

**Solution:** Not automatically. Use bind variables and allowlists.

### Exercise 22. How Does Literal Mode Handle `%`?

**Solution:** escape to `!%`, bind the pattern, and include `ESCAPE`.

### Exercise 23. How Does Pattern Mode Handle `%`?

**Solution:** preserve the wildcard intentionally, while binding the parameter and enforcing resource limits.

### Exercise 24. Why Doesn't LIMIT Replace Tenant Authorization?

**Solution:** `LIMIT` only caps row count; it does not prove the user is authorized to read those rows.

### Exercise 25. When Should You Use Full-Text Search?

**Solution:** when tokenization, stemming, language rules, or relevance ranking are needed instead of literal substring matching.

### Exercise 26. Why Avoid Escaping Twice?

**Solution:** the second pass alters escape sequences and corrupts the pattern.

### Exercise 27. SQL Server Literal Underscore Search?

**Solution:** use a bracket pattern `[_]`, e.g., `LIKE N'%Phone[_]Pro%'`.

### Exercise 28. Does Prefix LIKE Always Use an Index?

**Solution:** No. Depends on collation, data type, statistics, operator class, and the planner.

### Exercise 29. What Does a Contains Pattern on an Empty String Mean?

**Solution:** a `%%` pattern can match every non-NULL string; the API needs an explicit policy.

### Exercise 30. Two Defense Layers for Literal Contains?

**Solution:** prepared statements to prevent injection, and LIKE escaping so wildcards match literally.

## 21. Safe Implementation Workflow

1. Clarify whether the feature is literal contains, prefix, suffix, or pattern search.
2. Choose DBMS, collation, and case/Unicode semantics.
3. Keep SQL text static; never concatenate untrusted input.
4. Bind all values.
5. For literals, escape the escape character first, then `%` and `_`, and add `ESCAPE`.
6. For dynamic identifiers, pick from an allowlist.
7. Enforce tenant/owner/role authorization in the server or database.
8. Cap pattern length, row counts, timeouts, and request rates.
9. Choose B-tree, trigram, or full-text based on search type.
10. Test injection and wildcard semantics separately.
11. Test on the exact DBMS, collation, and version.
12. Monitor broad queries, slow queries, and logs containing sensitive data.

## 22. Quick Reference Table

| Topic | Key takeaway |
|---|---|
| `LIKE` | String pattern matching |
| `%` | Zero or more characters |
| `_` | One character |
| `ESCAPE` | Specifies pattern escape character |
| `!_` with `ESCAPE '!'` | Literal underscore |
| `!%` with `ESCAPE '!'` | Literal percent sign |
| `!!` with `ESCAPE '!'` | Literal exclamation mark |
| SQL injection | Input alters SQL structure |
| Prepared statement | Binds values separately from SQL text |
| Parameterized `LIKE` | Stops injection, wildcards remain active |
| Literal `LIKE` | Bind escaped pattern and include `ESCAPE` |
| PostgreSQL | Has `ILIKE` and `pg_trgm` |
| MySQL | Collation and escape mode matter |
| SQL Server | Has bracket wildcards |
| Oracle | Bind variables |
| SQLite | `%`/`_`; limited Unicode case folding |
| B-tree | Useful for some prefix patterns |
| Contains | Leading wildcard usually prevents B-tree usage |
| Full-text | Word/language search, distinct from `LIKE` |
| Dynamic identifiers | Allowlist, never bind as values |
| Authorization | Tenant/owner/RLS independent of pattern |
| Wildcard abuse | Broadens results/load, not injection itself |

## 23. Conclusion

`LIKE` is a pattern-matching tool. `%` and `_` make queries flexible, yet applications must decide explicitly whether input is **literal text** or a **wildcard search pattern**.

Two security layers do not replace each other:

- **SQL injection is prevented primarily by parameterized queries**, never concatenating input into SQL.
- **LIKE wildcards are controlled via escaping and `ESCAPE`** when users need literal character matching.

A prepared statement can be completely safe from SQL injection yet still return too many rows because the pattern contains `%`. Conversely, a string with `%` and `_` escaped can still suffer SQL injection if spliced unsafely into SQL text.

Combine **bind parameters, contract-driven LIKE escaping, allowlists for dynamic syntax, data authorization, and resource limits**. When porting across PostgreSQL, MySQL, SQL Server, Oracle, and SQLite, verify dialect-specific wildcards, collations, Unicode behavior, and index usage.

## References

- [PostgreSQL — Pattern Matching](https://www.postgresql.org/docs/current/functions-matching.html): `LIKE`, `ILIKE`, `SIMILAR TO`, regex, and `ESCAPE`.
- [PostgreSQL — PREPARE](https://www.postgresql.org/docs/current/sql-prepare.html): prepared statements and parameters.
- [PostgreSQL — pg_trgm](https://www.postgresql.org/docs/current/pgtrgm.html): trigram indexes and pattern search.
- [OWASP — SQL Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html): parameterized queries, allowlists, and dynamic SQL.
- [OWASP — Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html): validating input per application semantics.
- [MySQL — String Comparison Functions and Operators](https://dev.mysql.com/doc/refman/8.4/en/string-comparison-functions.html): `LIKE`, wildcards, and collations.
- [Microsoft Learn — LIKE (Transact-SQL)](https://learn.microsoft.com/en-us/sql/t-sql/language-elements/like-transact-sql): wildcards, bracket expressions, and `ESCAPE` in SQL Server.
- [Oracle Database — Pattern-matching Conditions](https://docs.oracle.com/en/database/oracle/oracle-database/19/sqlrf/Pattern-matching-Conditions.html): `LIKE`, `ESCAPE`, and matching conditions.
- [SQLite — LIKE Operator](https://www.sqlite.org/lang_expr.html#like): `LIKE` semantics and `ESCAPE`.
- [SQLite — PRAGMA Statements](https://www.sqlite.org/pragma.html): status and notes on `case_sensitive_like`.
