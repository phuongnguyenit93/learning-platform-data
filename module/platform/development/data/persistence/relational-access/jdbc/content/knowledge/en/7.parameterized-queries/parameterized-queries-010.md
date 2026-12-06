# Handling Wildcard Characters in LIKE Conditions with JDBC

## 1. The problem: parameterization still requires understanding LIKE rules

In **JDBC (Java Database Connectivity)**, Java applications query relational databases using APIs such as `Connection`, `PreparedStatement`, and `ResultSet`. When searching strings, a common predicate is:

~~~sql
SELECT id, display_name
FROM app_user
WHERE display_name LIKE ?;
~~~

The `?` is a **JDBC placeholder**: the application passes a value via `PreparedStatement.setString(...)`. This separates **data** from **SQL structure**, preventing SQL injection caused by concatenating user input directly into the statement.

However, the parameter value can still carry **special meaning inside `LIKE` pattern syntax**. For example:

~~~java
String input = "50%";
statement.setString(1, "%" + input + "%");
~~~

The actual parameter becomes `%50%%`. The `%` entered by the user is treated by the database as a **wildcard character**, so the query can match strings such as `"500 products"` instead of only strings containing the literal percent sign `"50%"`.

Therefore, a `LIKE` search must address **two separate responsibilities**:

1. **Parameter binding:** pass the pattern via `PreparedStatement` instead of concatenating data into SQL.
2. **Wildcard escaping:** decide whether `%` and `_` in **user input** are literal characters or search pattern operators.

**Lesson objectives:** Construct `LIKE` patterns matching search intent, handle `%`, `_`, and the escape character itself, test against the specific driver/DBMS, and avoid confusing Java, SQL literal, and `LIKE` escaping.

## 2. How SQL LIKE interprets wildcard characters

In standard SQL, `LIKE` checks whether a character value matches a **pattern**.

| Character in Pattern | Common Meaning | Pattern Example | Can Match |
| --- | --- | --- | --- |
| `%` | Any sequence of characters, including empty string. | `'Lan%'` | `Lan`, `Lan Anh`. |
| `_` | A single character per DBMS matching rules. | `'A_'` | `An`, `A1`. |
| Regular character | Matches that exact character per DBMS collation/comparison rules. | `'Lan'` | `Lan`, possibly case variants depending on collation. |
| Declared escape character | Turns the immediately following special character into a literal match. | `'50!%' ESCAPE '!'` | String `50%`. |

Examples with column `title`:

~~~sql
-- Starts with Java (may be just the single word Java)
WHERE title LIKE 'Java%'

-- Contains Java anywhere
WHERE title LIKE '%Java%'

-- Has exactly one character between A and C
WHERE title LIKE 'A_C'

-- Contains an actual percent character
WHERE title LIKE '%!%%' ESCAPE '!'
~~~

**Portability note:** The meanings of `%` and `_` above are widely shared, yet handling of Unicode, trailing spaces, case sensitivity, and extended character sets depends on the DBMS, column type, and collation. For example, do not assume a single `_` counts complex Unicode characters identically across every DBMS.

### 2.1. Easily confused scenarios

Suppose a table contains these values:

| ID | `title` |
| --- | --- |
| 1 | `100% cotton` |
| 2 | `1000 cotton` |
| 3 | `file_name` |
| 4 | `fileXname` |
| 5 | `Hello! Java` |
| 6 | `O'Brien` |
| 7 | `50%_off!` |

If you want to find the **literal string `100%`**, the pattern `%100%%` can match **both ID 1 and ID 2** because the middle `%` is a wildcard. If you want the **literal string `file_name`**, the pattern `%file_name%` can also match `fileXname` because the underscore is a wildcard.

This is a **search semantics bug**, not necessarily SQL injection. Even when `PreparedStatement` binds safely, wildcard characters remain active unless escaped.

## 3. Define search intent before building a pattern

Before writing a pattern helper, decide what your API intends.

| Mode | Meaning | Example for Input `cat` |
| --- | --- | --- |
| **Contains** | Column contains the exact user string anywhere. | `%cat%` |
| **Starts with** | Column begins with the exact user string. | `cat%` |
| **Ends with** | Column ends with the exact user string. | `%cat` |
| **Literal LIKE** | Column matches the user string with no extra wildcards. | `cat` |
| **Advanced pattern search** | User is intentionally allowed to use `%` / `_` as wildcards. | `c_t%` per allowed syntax. |

In most ordinary search boxes, users expect **literal substring matching**. When they type `"50%"`, `%` is normally part of the product text, not an instruction to "match arbitrary characters".

Conversely, an advanced search tool may deliberately support wildcard syntax. That is a **different API contract**. Do not apply an escape function unconditionally while advertising that the search box supports wildcards: the behavior has changed.

**Rule:** Choose the policy first, then build the pattern. Do not assume `*` typed by a user should automatically turn into `%`; translating a user wildcard syntax is a separate processing step that needs documentation and testing.

## 4. Using ESCAPE to match percent and underscore literally

SQL lets you declare an **escape character** for `LIKE`. Example using the exclamation mark `!`:

~~~sql
SELECT id, title
FROM search_demo
WHERE title LIKE ? ESCAPE '!';
~~~

In this pattern:

- `!%` means a **literal percent character**.
- `!_` means a **literal underscore**.
- `!!` means a **literal exclamation mark**.
- `%` and `_` not preceded by the escape character retain their normal wildcard roles.

Examples:

| Intent | Bound Pattern | Explanation |
| --- | --- | --- |
| Contains `%` | `%!%%` | Leading/trailing `%` are wildcards; `!%` in the middle is a literal percent sign. |
| Contains `file_name` | `%file!_name%` | `!_` is a literal underscore. |
| Contains `Hello!` | `%Hello!!%` | `!!` represents a literal `!`. |
| Contains `50%_off!` | `%50!%!_off!!%` | Escapes percent, underscore, and exclamation mark in order. |
| Starts with `100%` | `100!%%` | `!%` is the literal content; trailing `%` allows any suffix. |

### 4.1. Why choose `!` instead of backslash?

Backslash `\` easily causes confusion because it can appear at **three different layers**:

1. **Java source** string escaping, e.g., `"\\"` to write a single backslash character.
2. **SQL string literal** escaping, which varies by DBMS and configuration.
3. **`LIKE` pattern** escaping, controlled by `ESCAPE` or DBMS-specific defaults.

Using `ESCAPE '!'` and binding the pattern via `setString(...)` makes examples clearer: you only manage `!%`, `!_`, and `!!` without counting backslashes across multiple layers.

**Whichever character you pick, be consistent.** If SQL declares `ESCAPE '!'`, the input escaping function **must** use `!`; never use a function that inserts `\` while SQL specifies `!`.

### 4.2. Checking driver/DBMS support

You can query metadata:

~~~java
try (Connection connection = dataSource.getConnection()) {
    DatabaseMetaData metadata = connection.getMetaData();

    if (!metadata.supportsLikeEscapeClause()) {
        throw new SQLFeatureNotSupportedException(
                "DBMS/driver does not report LIKE ESCAPE support");
    }
}
~~~

This snippet requires importing `java.sql.Connection`, `java.sql.DatabaseMetaData`, and `java.sql.SQLFeatureNotSupportedException`, and using an application-supplied `javax.sql.DataSource`.

`DatabaseMetaData.supportsLikeEscapeClause()` is a **signal of syntax support**, not proof that every escape character, collation, or query behaves identically. For critical environments, run an actual test query containing `%`, `_`, and `!` before deploying to production.

JDBC also defines **escape processing syntax**:

~~~sql
SELECT id, title
FROM search_demo
WHERE title LIKE ? {escape '!'};
~~~

The driver can translate JDBC escape syntax into the syntax supported by the DBMS when JDBC escape processing is enabled. Do not mix both forms in the same SQL. The main examples here use `ESCAPE '!'` directly, as it is widely supported across DBMSs; if your target driver requires another syntax, follow that driver's documentation and test it.

## 5. Writing a correct escape function: escape the escape character too

A commonly broken implementation is:

~~~java
// INCOMPLETE: does not escape ! itself in the user input.
static String incompleteEscape(String text) {
    return text.replace("%", "!%")
               .replace("_", "!_");
}
~~~

If the user types `Hello!`, the pattern becomes `Hello!`. The trailing `!` may be viewed by the driver as a dangling escape with no following character; depending on the DBMS, results may be wrong or the query may fail.

### 5.1. Concise approach: ordered replacements

~~~java
static String escapeLikeLiteral(String input) {
    return input.replace("!", "!!")
                .replace("%", "!%")
                .replace("_", "!_");
}
~~~

Replacing `!` **first** is essential: if you first added `!` to escape `%` and then replaced all `!`, you would accidentally double the newly inserted escape characters.

The output of this function is only the **escaped literal content**. Appending wildcards for contains/prefix/suffix modes should happen **afterward**.

### 5.2. General approach: character-by-character scan

This avoids creating multiple intermediate strings and makes the rules explicit:

~~~java
import java.util.Objects;

public final class LikePatterns {
    private LikePatterns() {}

    private static final char ESCAPE = '!';

    public enum MatchMode {
        CONTAINS,
        STARTS_WITH,
        ENDS_WITH,
        LITERAL
    }

    public static String escapeLiteral(String input) {
        Objects.requireNonNull(input, "input");

        StringBuilder out = new StringBuilder(input.length());
        for (int i = 0; i < input.length(); i++) {
            char ch = input.charAt(i);
            if (ch == ESCAPE || ch == '%' || ch == '_') {
                out.append(ESCAPE);
            }
            out.append(ch);
        }
        return out.toString();
    }

    public static String pattern(String input, MatchMode mode) {
        String literal = escapeLiteral(input);

        return switch (Objects.requireNonNull(mode, "mode")) {
            case CONTAINS    -> "%" + literal + "%";
            case STARTS_WITH -> literal + "%";
            case ENDS_WITH   -> "%" + literal;
            case LITERAL     -> literal;
        };
    }
}
~~~

`pattern(...)` neither accepts nor generates SQL: it only produces **a value** to bind into a placeholder. The `ESCAPE '!'` rule remains declared statically in the SQL statement.

Iterating Java `char`s preserves UTF-16 code units that are not special characters; it does not perform Unicode normalization or decide collation. How the DBMS compares diacritics, letter case, and complex Unicode characters is a separate concern.

### 5.3. Output examples

| Input | `escapeLiteral(input)` | `pattern(input, CONTAINS)` |
| --- | --- | --- |
| `Java` | `Java` | `%Java%` |
| `100%` | `100!%` | `%100!%%` |
| `file_name` | `file!_name` | `%file!_name%` |
| `Hello!` | `Hello!!` | `%Hello!!%` |
| `50%_off!` | `50!%!_off!!` | `%50!%!_off!!%` |
| `O'Brien` | `O'Brien` | `%O'Brien%` |
| Empty string | Empty string | `%%` |

The single quote in `O'Brien` **does not need manual "SQL escaping" in Java** when using `PreparedStatement.setString(...)`. That value is not concatenated into SQL syntax; the driver binds it. By contrast, `%` and `_` still must be handled **if literal matching is desired** because they sit inside the `LIKE` pattern value.

Empty strings require an explicit policy: in contains mode, `%%` typically matches every **non-NULL** string. If you do not want an empty search box to return huge numbers of rows, reject or handle it explicitly at the API layer.

## 6. Complete JDBC repository example

This example uses Java 17+, an `app_user(id, display_name)` table, and a properly configured `DataSource`. The API below implements **literal substring search**, not treating user-entered `%` or `_` as wildcards.

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import javax.sql.DataSource;

public final class UserSearchRepository {
    private final DataSource dataSource;

    public record UserRow(long id, String displayName) {}

    public UserSearchRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public List<UserRow> findContaining(String searchText)
            throws SQLException {
        Objects.requireNonNull(searchText, "searchText");

        // API convention: do not run search on empty string.
        if (searchText.isEmpty()) {
            return List.of();
        }

        String sql = """
                SELECT id, display_name
                FROM app_user
                WHERE display_name LIKE ? ESCAPE '!'
                ORDER BY id
                """;

        String pattern = LikePatterns.pattern(
                searchText, LikePatterns.MatchMode.CONTAINS);

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {

            // Bind ONE pattern value; never concatenate searchText into SQL.
            ps.setString(1, pattern);

            try (ResultSet rs = ps.executeQuery()) {
                List<UserRow> users = new ArrayList<>();

                while (rs.next()) {
                    users.add(new UserRow(
                            rs.getLong("id"),
                            rs.getString("display_name")));
                }

                return List.copyOf(users);
            }
        }
    }
}
~~~

`LikePatterns.pattern(...)` was defined in the previous section; place both classes in your application source or adjust packages/imports before compiling.

Points to observe:

1. The SQL structure contains **fixed `LIKE ? ESCAPE '!'`**.
2. `escapeLiteral` turns user-entered wildcards into literal text.
3. `CONTAINS` mode adds only the two **application-supplied** wildcards.
4. `setString(1, pattern)` binds the entire pattern as **one parameter**.
5. `ResultSet` is materialized into `List<UserRow>` while `Connection` is open; resources are closed via `try-with-resources`.

### 6.1. Calling from the service layer

~~~java
UserSearchRepository repository =
        new UserSearchRepository(dataSource);

List<UserSearchRepository.UserRow> users =
        repository.findContaining("50%_off!");

for (UserSearchRepository.UserRow user : users) {
    System.out.println(user.id() + " - " + user.displayName());
}
~~~

The bound pattern value is `%50!%!_off!!%`. The SQL includes `ESCAPE '!'`, so `%`, `_`, and `!` **inside the user's string** are matched as data, while the two application-added percent signs remain wildcards.

**Example limitation:** This method loads all matching rows into memory. For large datasets, add pagination, result limits, and deterministic sorting using DBMS-appropriate syntax; do not treat wildcard escaping as a performance solution.

## 7. Distinguishing three layers of escaping in Java code

This is a very common source of confusion:

~~~mermaid
flowchart TD
    A[User input: 50%_off!] --> B[Escape LIKE literal]
    B --> C[50!%!_off!!]
    C --> D[Add API-controlled wildcards]
    D --> E[%50!%!_off!!%]
    E --> F[PreparedStatement.setString]
    F --> G[SQL: LIKE ? ESCAPE '!']
    G --> H[DBMS matches pattern against data]
~~~

**Layer 1: Java source.** If you write strings with backslashes in source code, Java needs its own escape syntax. That does not create `LIKE` escaping.

**Layer 2: SQL text/literal.** The SQL contains `ESCAPE '!'` as part of **fixed syntax**, not user input concatenated into the statement.

**Layer 3: SQL LIKE pattern.** The value passed through `setString(...)` is interpreted by the DBMS as a **pattern**, where `%`, `_`, and `!` follow `ESCAPE` rules.

### 7.1. Wrong examples and why they fail

~~~java
// WRONG: data is not bound; SQL injection and syntax bugs.
String sql = "SELECT * FROM app_user WHERE display_name LIKE '%"
        + userInput + "%'";

// WRONG for literal semantics: prepared statement prevents SQL injection,
// yet user-entered % and _ remain wildcards.
ps.setString(1, "%" + userInput + "%");

// WRONG: Pattern.quote is for Java regex, not SQL LIKE.
ps.setString(1, "%" + Pattern.quote(userInput) + "%");

// CORRECT for literal contains intent (SQL uses ESCAPE '!').
ps.setString(1, LikePatterns.pattern(
        userInput, LikePatterns.MatchMode.CONTAINS));
~~~

In this comparison, `Pattern.quote(...)` belongs to `java.util.regex.Pattern`. Java regex has **different** metacharacters and escaping rules from `LIKE`; for instance, `.` and `*` are not standard `LIKE` wildcards.

### 7.2. Do not "double-escape single quotes"

Some developers try to handle `O'Brien` via:

~~~java
String escaped = input.replace("'", "''");
ps.setString(1, "%" + escaped + "%");
~~~

When binding with `PreparedStatement`, doubling single quotes like this **alters the search data** into a string containing two single quotes. The doubled-quote rule applies to **SQL string literals written directly in SQL text**; for JDBC parameters, let the driver bind the raw input string.

Escaping `%`, `_`, and the escape character for `LIKE` is a separate step, not a substitute for safe parameter binding.

## 8. When users genuinely want to enter wildcards

In an advanced search tool, you might design a **pattern search** mode where user-entered `%` and `_` are intentional syntax. For example:

~~~text
Input:  A_%  -> Match strings starting with A, followed by at least one character.
Input:  10%  -> Match strings starting with 10.
~~~

In this mode, you cannot unconditionally call `escapeLiteral(input)` because that would disable the wildcards the user wants. There are two design options:

- **Allow controlled SQL LIKE patterns:** bind the pattern directly, expose `%` / `_` / escape syntax clearly to users, and limit pattern length, result count, and query resources. `PreparedStatement` binding is still mandatory.
- **Define a custom search syntax:** e.g., `*` as multi-character wildcard, `?` as single-character wildcard, `\*` as literal asterisk. Write a parser distinguishing intentional wildcards from literals before translating to `LIKE`. Do not merely run `replace("*", "%")` if other escape/wildcard characters can appear.

Use **mode-explicit APIs**, such as `searchLiteralContains(term)` and `searchByPattern(pattern)`, so neither users nor maintainers have to guess what `%` means.

**Performance and data-access risks:** Patterns like `%` or `%%` can match vast numbers of rows, forcing broad database scans. Parameter binding prevents arbitrary SQL syntax injection but **does not prevent an expensive or overly broad pattern**. Enforce query limits and authorization separately.

## 9. Differences across database management systems

JDBC is a common API layer, yet `LIKE` expressions execute inside the DBMS. When moving applications across PostgreSQL, MySQL, MariaDB, SQL Server, Oracle, or SQLite, verify `ESCAPE` syntax and matching semantics on the specific system.

| Aspect | What to Verify on Target DBMS/Driver |
| --- | --- |
| `ESCAPE '!'` | Does the DBMS support the escape clause? Does the driver handle JDBC escape syntax specially? |
| Case sensitivity | Column, database, and connection collations plus specialized operators can change `LIKE` results. |
| Diacritics / Unicode | Collations may compare accents, combining characters, character widths, and case differently. |
| Extra special characters | **SQL Server** also supports bracket pattern syntax `[ ... ]`; matching a literal `[` requires SQL Server-specific handling. |
| Backslash | Some DBMSs have default rules involving `\`; even when picking `!` as escape, verify on the real server and configuration. |
| Trailing spaces | Some comparisons depend on `CHAR`/`VARCHAR` types and how the DBMS handles trailing spaces. |
| Indexes | Prefix vs. contains patterns yield different execution plans; collations and column functions affect index usage. |

### 9.1. PostgreSQL

PostgreSQL provides `LIKE` and the `ILIKE` operator for case-insensitive matching under PostgreSQL rules. If choosing `ILIKE`, user input still needs wildcard escaping when literal search is intended.

~~~sql
-- PostgreSQL-specific syntax:
SELECT id, title
FROM search_demo
WHERE title ILIKE ? ESCAPE '!';
~~~

Do not assume every DBMS has `ILIKE` or identical Unicode/collation results to PostgreSQL. Accent-insensitive or full-text search is a separate requirement beyond `LIKE` wildcard handling.

### 9.2. MySQL and MariaDB

Case sensitivity typically depends on **collation**. A column using a case-insensitive collation can cause `LIKE 'java%'` to match both `Java` and `JAVA`. Do not assume moving from dev to production produces identical results if collations differ.

Specifying an explicit escape character like `ESCAPE '!'` avoids some reliance on default backslash interpretation, yet you must still test on the actual server and driver versions.

### 9.3. Microsoft SQL Server

In SQL Server, `LIKE` also supports character-class syntax like `[abc]` or negated brackets. Consequently, a helper that only escapes `%`, `_`, and `!` is **insufficient to guarantee all inputs are literal** on SQL Server when `[` is permitted.

For SQL Server, add escaping rules for opening brackets per supported `ESCAPE` syntax or another documented mechanism, and test strings such as `"[A]"`, `"50[kg]"`, and `"[%]"`. Avoid patching patterns based on assumptions verified only on another DBMS.

### 9.4. Oracle, SQLite, and other DBMSs

These DBMSs support `LIKE`, yet details such as collations, operator variants, case-conversion functions, data types, and index optimization are not identical. To build portable applications:

1. Centralize escaping and pattern-building rules in one place.
2. Record supported driver/DBMS versions in project configuration.
3. Run **integration tests with sample data and real SQL** on each target DBMS.

## 10. NULL, empty strings, and whitespace

The condition:

~~~sql
WHERE display_name LIKE ?
~~~

does not make a row with `display_name IS NULL` match pattern `%`. Under SQL three-valued logic, `NULL LIKE '...'` evaluates to **UNKNOWN**, not `TRUE`.

That differs from:

- A column holding an **empty string**, which may match `%` depending on the DBMS.
- A string containing only **spaces**, which generally matches `%`, though exact matching depends on data type/collation.
- The user passing no parameter and expecting **no filter applied**.

### 10.1. Designing an explicit API policy

You can choose one of three policies for empty input:

1. **Return empty results** without querying, as in `findContaining("")`.
2. **Omit the LIKE condition** when a screen offers "view all", while enforcing pagination and access control.
3. **Return a validation error** if blank keywords are invalid.

Never let `"%%"` silently expose all data. To match `NULL` rows, use a separate SQL predicate like `IS NULL` or explicit filter logic.

**Do not automatically call `trim()`/`strip()` if spaces are part of the search content.** For instance, if a user wants to find a product name containing two consecutive spaces, arbitrary normalization alters the meaning.

### 10.2. Unicode and text normalization

If business rules require accented strings represented by different Unicode sequences to match equivalently, `escapeLiteral` does not solve that. Design appropriate normalization, collation, and indexing rules and test on the real DBMS. Do not treat `LIKE` as a full natural-language search engine.

## 11. Performance: a correct pattern can still be slow

Proper escaping solves **keyword correctness**; it does not make queries fast on its own.

| Pattern Shape | Typical Optimization Behavior |
| --- | --- |
| `term%` | Has a chance to use prefix indexes in certain DBMSs/collations/configs. |
| `%term` | Usually cannot use a standard B-tree index for direct prefix lookup. |
| `%term%` | Usually scans many rows; consider specialized indexes if this is a primary use case. |
| `%` or `%%` | Can match very large numbers of non-NULL rows; risk of huge result sets. |
| `LOWER(column) LIKE ...` | Wrapping the column in a function can defeat normal indexes; check expression/function indexes if supported. |

When contains search is frequent on large tables, evaluate **trigram/text indexes, full-text search, or a search engine** suited to your DBMS and application requirements. These solutions have their own syntax and semantics and should not be dropped in as blind replacements for `LIKE`.

Practical safeguards:

- **Limit results on the server**, with pagination and deterministic ordering. `LIMIT`, `FETCH FIRST`, and `OFFSET/FETCH` syntax varies by DBMS.
- Cap keyword length per business rules, apply timeouts, and enforce authorization.
- Inspect execution plans and real metrics on representative data; measure p95/p99 latency if the query is central to an API.
- If offering advanced wildcard mode, consider rate limits or quotas to prevent overly broad patterns.
- Check the impact of collations and case functions before concluding why an index isn't used.

**Non-equivalent optimization example:** Changing `LIKE '%java%'` to `LIKE 'java%'` may run faster, yet it **changes the requirement from "contains" to "starts with"**. Only make that change if the product accepts the semantic change.

## 12. Testing: verify pattern generation first, then test the database

### 12.1. Pure Java tests for the escape helper

`escapeLiteral` is easy to test without a DB. Key cases include:

| Input | Expected `escapeLiteral` Output | Why |
| --- | --- | --- |
| `abc` | `abc` | No special characters. |
| `%` | `!%` | Escapes percent. |
| `_` | `!_` | Escapes underscore. |
| `!` | `!!` | Escapes the escape character itself. |
| `!%_` | `!!!%!_` | Three consecutive special characters. |
| `100% cotton` | `100!% cotton` | Percent is literal. |
| `file_name` | `file!_name` | Underscore is literal. |
| `O'Brien` | `O'Brien` | Single quote needs no modification for JDBC binding. |
| `Java 😀` | `Java 😀` | Leaves non-wildcard Unicode intact. |

JUnit 5 example:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class LikePatternsTest {
    @Test
    void escapesWildcardAndEscapeCharacter() {
        assertEquals("!%", LikePatterns.escapeLiteral("%"));
        assertEquals("!_", LikePatterns.escapeLiteral("_"));
        assertEquals("!!", LikePatterns.escapeLiteral("!"));
        assertEquals("!!!%!_", LikePatterns.escapeLiteral("!%_"));
        assertEquals("100!% cotton",
                LikePatterns.escapeLiteral("100% cotton"));
        assertEquals("O'Brien",
                LikePatterns.escapeLiteral("O'Brien"));
    }

    @Test
    void addsApplicationWildcardsAfterEscaping() {
        assertEquals("%50!%!_off!!%", LikePatterns.pattern(
                "50%_off!",
                LikePatterns.MatchMode.CONTAINS));

        assertEquals("file!_name%", LikePatterns.pattern(
                "file_name",
                LikePatterns.MatchMode.STARTS_WITH));

        assertEquals("%100!%", LikePatterns.pattern(
                "100%",
                LikePatterns.MatchMode.ENDS_WITH));
    }
}
~~~

Pure Java tests verify **pattern transformation**; they do not verify that the SQL driver interprets `ESCAPE '!'` as expected.

### 12.2. Integration tests with sample table data

You can create a dedicated test table; adjust DDL/insert syntax if your DBMS uses specific table rules:

~~~sql
CREATE TABLE search_demo (
    id INTEGER PRIMARY KEY,
    title VARCHAR(100)
);

INSERT INTO search_demo(id, title) VALUES (1, '100% cotton');
INSERT INTO search_demo(id, title) VALUES (2, '1000 cotton');
INSERT INTO search_demo(id, title) VALUES (3, 'file_name');
INSERT INTO search_demo(id, title) VALUES (4, 'fileXname');
INSERT INTO search_demo(id, title) VALUES (5, 'Hello! Java');
INSERT INTO search_demo(id, title) VALUES (6, 'O''Brien');
INSERT INTO search_demo(id, title) VALUES (7, '50%_off!');
~~~

To test the SQL query, use `PreparedStatement`:

~~~java
String sql = """
        SELECT id
        FROM search_demo
        WHERE title LIKE ? ESCAPE '!'
        ORDER BY id
        """;

try (Connection connection = dataSource.getConnection();
     PreparedStatement ps = connection.prepareStatement(sql)) {

    ps.setString(1, LikePatterns.pattern(
            "file_name", LikePatterns.MatchMode.CONTAINS));

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            System.out.println(rs.getInt("id"));
        }
    }
}
~~~

With the sample data, expected literal contains matches (assuming collation does not equate other values):

| Input | Bound Pattern | Expected ID |
| --- | --- | --- |
| `100%` | `%100!%%` | 1 |
| `file_name` | `%file!_name%` | 3 |
| `Hello!` | `%Hello!!%` | 5 |
| `O'Brien` | `%O'Brien%` | 6 |
| `50%_off!` | `%50!%!_off!!%` | 7 |

If searching `100%` also returns ID 2, the percent sign in the input likely was not escaped as a literal. If searching `file_name` returns ID 4, the underscore was not escaped properly or the SQL did not apply the clause as expected.

**Test on the real DBMS:** In-memory tests only verify that in-memory DBMS; they do not guarantee identical behavior on production PostgreSQL, MySQL, MariaDB, or SQL Server. Specifically add bracket tests if targeting SQL Server, as well as case/collation tests for your system's Unicode data.

### 12.3. Testing invalid and edge inputs

Beyond matching cases, decide and test:

- `null` input: API throws a clear error instead of turning into `"null"`.
- Empty string: API returns empty, omits filter, or returns a validation error per contract.
- Only `%`, only `_`, and only `!`: must match literal characters when using contains mode.
- Multiple consecutive escape characters: must not double in the wrong order.
- Very long keywords: bounded per business rules to prevent expensive patterns.
- Keywords with single quotes, double quotes, backslashes, and Unicode: still bound as a single value, not concatenated into SQL.
- NULL columns and empty strings: matching behavior must be explicitly specified.

## 13. Troubleshooting when LIKE does not behave as expected

| Symptom | Common Cause | What to Check First |
| --- | --- | --- |
| Searching `100%` also returns `1000` | Bound pattern contains unescaped `%`. | Log sanitized pattern, inspect escape function and SQL `ESCAPE`. |
| Searching `file_name` returns `fileXname` | `_` interpreted as wildcard. | Verify `!_` in bound parameter. |
| Searching `Hello!` returns no results or errors | Forgot to escape `!` itself. | Verify `!!`. |
| `LIKE ESCAPE` throws syntax error | DBMS/driver lacks syntax support, invalid escape char, or bad SQL. | Check `supportsLikeEscapeClause()`, driver docs, minimal SQL. |
| Case sensitivity differs from expected | Collation or column type differs across environments. | Compare DB/column collations, server versions, and operators. |
| Fails only when `[` appears | SQL Server uses bracket pattern syntax. | Add SQL Server-specific escaping and integration tests. |
| Query is accurate but very slow | Leading wildcard, large table, or unable to use index. | EXPLAIN/query plan, row counts, indexes, result limits. |
| Records with `NULL` not found | SQL three-valued logic. | Check whether `IS NULL` is required. |
| Using `Pattern.quote` gives no matches | Confused SQL LIKE with Java regex. | Replace with a `LIKE` escaping helper. |

When diagnosing with logs, avoid logging full user keywords if they may contain sensitive data. You can log **search mode, DBMS type, logical query name, input length, row count, duration**, and `SQLState`/vendor error codes. If you need actual patterns for debugging, use a test environment with synthetic data.

Never work around errors by removing `ESCAPE '!'` or disabling `PreparedStatement`. Those shortcuts can broaden matches unexpectedly or eliminate SQL injection protection.

## 14. Designing a consistent search API workflow

A JDBC search API can be designed in these steps:

1. **Define the search contract:** literal contains, prefix, suffix, or advanced pattern. Specify whether users may enter wildcards.
2. **Identify DBMS/driver behavior:** check `ESCAPE`, collations, vendor-specific wildcards, and data-type limits.
3. **Pick an escape character:** e.g., `!`; keep it fixed in SQL and the pattern helper.
4. **Escape user data:** handle `%`, `_`, the escape character, and DBMS-specific characters as needed.
5. **Add application wildcards after escaping:** e.g., `%literal%` for contains.
6. **Bind via `PreparedStatement.setString()`:** never concatenate user keywords into SQL.
7. **Define null/empty/length policies:** avoid accidentally turning blank input into matching all records.
8. **Limit resources and access:** server-side pagination, data permissions, timeouts, and latency monitoring.
9. **Test on the real DBMS:** include special characters, Unicode/collations, empty data, and query plans.
10. **Document decisions:** record the helper name, SQL escape clause, and tested DBMS/driver versions.

~~~mermaid
flowchart LR
    A[User input] --> B{Search mode?}
    B -->|Literal| C[Escape %, _, !]
    B -->|Advanced pattern| D[Parse permitted wildcard syntax]
    C --> E[Add wildcards per mode]
    D --> E
    E --> F[PreparedStatement.setString]
    F --> G[LIKE ? ESCAPE '!']
    G --> H[DBMS returns matching rows]
~~~

Diagram note: in advanced pattern mode, the parser must preserve the distinction between permitted wildcards and literal characters. If a parser has not been built, expose only literal mode to avoid surprising results.

## 15. Checklist for working with LIKE conditions

- [ ] Know whether users want **literal text** search or are allowed to enter **wildcard patterns**.
- [ ] Use `PreparedStatement` and a placeholder for the **pattern value**.
- [ ] For literal search, escape at least `%`, `_`, and **the escape character itself**.
- [ ] Keep the escape function synchronized with the `ESCAPE '!'` clause.
- [ ] Append application-supplied `%` **after escaping** the input.
- [ ] Never use `Pattern.quote()`, HTML escaping, or SQL quote escaping in place of LIKE escaping.
- [ ] Do not manually double single quotes when binding values via `setString(...)`.
- [ ] Verify extra DBMS wildcards, especially brackets in SQL Server.
- [ ] Define empty input, `NULL`, collation, case sensitivity, and Unicode behavior per business requirements.
- [ ] Limit results, paginate, and inspect query plans for `%term%` on large tables.
- [ ] Test strings `100%`, `file_name`, `Hello!`, `O'Brien`, and Unicode on the target DBMS.
- [ ] Keep `ResultSet`/`PreparedStatement`/`Connection` inside `try-with-resources`; never return closed JDBC resources.

**Takeaway:** `PreparedStatement` binds data safely, yet **does not disable `LIKE` wildcards automatically**. When searching literal strings, properly escape `%`, `_`, and the escape character before adding wildcards for contains/prefix/suffix matching. Keep the SQL structure fixed, bind patterns via JDBC, and verify behavior on the actual database management system.
