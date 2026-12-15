# Avoiding Concatenating Unvalidated Data into Query or Markup Syntax

Java applications frequently construct text from data received via forms, APIs, files, or databases: SQL statements, HTML content, URLs, JSON, or messages. **Never concatenate untrusted data directly into positions where a downstream system will interpret it as syntax capable of altering behavior.** A single quote can alter an SQL condition; `<` and `>` characters in a comment can be interpreted by a browser as HTML tags.

This principle applies to **Java 15 and later**, including modern Java. The `+` concatenation operator, `StringBuilder`, `String.format(...)`, `String.formatted(...)` (introduced in Java 15), and `"""` text blocks **all merely construct strings**. They do not sanitize data, bind SQL parameters, or encode HTML. To be safe, choose data-handling APIs suited to the **context in which the string will be used**.

## 1. Which Data Must Be Treated as Untrusted?

Data sources include URL parameters, HTTP requests, usernames, comments, search keywords, uploaded files, message queues, third-party service APIs, and even content already stored in a database that originally came from outside. A value can be completely valid for display while still containing special characters for SQL or HTML.

Example:

```java
String username = "alice' OR '1'='1";
String comment = "<img src=x onerror=alert(1)>";
```

Both variables are simply Java `String` objects. The problem arises **when the application hands them to an SQL or HTML parser in an unsafe position**. Separate two concepts:

- **Data**: values to search for, store, or display literally.
- **Syntax**: SQL command structure, table/column names, HTML tags, attributes, script blocks, and URL rules controlled by the application.

The foundational rule is to **keep data in data positions**, using the target's binding, escaping, or rendering mechanisms; never turn user input into a new code fragment.

## 2. Why Can Concatenating Strings into SQL Cause Vulnerabilities?

**Unsafe** example:

```java
String username = "alice' OR '1'='1";
String sql = "SELECT id FROM users WHERE username = '" + username + "'";

System.out.println(sql);
```

Result:

```sql
SELECT id FROM users WHERE username = 'alice' OR '1'='1'
```

The fragment `OR '1'='1'` can be parsed by the database as part of the filter condition rather than characters inside a username. In this case, data is no longer separated from SQL syntax.

Writing with a text block or `.formatted(...)` **has the exact same problem**:

```java
String sql = """
        SELECT id
        FROM users
        WHERE username = '%s'
        """.formatted(username); // UNSAFE
```

`%s` merely substitutes a `String`; it performs neither SQL escaping nor parameter binding. `String.format` and text blocks are useful for formatting, but **are not SQL injection defenses**.

Manually replacing `'` with an escaped sequence via `replace(...)` is not a reliable general solution because SQL rules vary by dialect and configuration. For **data values** in SQL, use parameters.

## 3. The Right Way: `PreparedStatement` Binds SQL Values

JDBC provides `java.sql.PreparedStatement`. The SQL template defined by the application contains `?` markers at value positions; arguments are passed separately via `setString`, `setInt`, `setLong`, and matching methods.

The following is a **valid Java 17+ method inside a class**, requiring an active `Connection`, a JDBC driver, and an actual `users(id, username)` table. Because it accesses a database, it is an integration example with **no fixed stdout**:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public final class UserQueries {
    private UserQueries() {}

    public static void findIds(Connection connection, String username)
            throws SQLException {
        String sql = """
                SELECT id
                FROM users
                WHERE username = ?
                """;

        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setString(1, username);

            try (ResultSet rows = statement.executeQuery()) {
                while (rows.next()) {
                    System.out.println(rows.getLong("id"));
                }
            }
        }
    }
}
```

In this example:

1. The text block contains only **fixed SQL structure** with `?` markers.
2. `statement.setString(1, username)` binds the variable's value to the **first** parameter position; JDBC numbers parameters starting at 1.
3. Values containing quotes or SQL keywords remain **values to compare against**, never becoming new condition clauses.
4. `try-with-resources` closes `PreparedStatement` and `ResultSet` properly.

This class compiles on Java 17 or newer, though calling `findIds` requires a real database connection. Do not assume the `?` syntax protects a query simply by appearing in a string: it takes effect when passed to `connection.prepareStatement(sql)` and **bound** through the API.

## 4. Boundaries of SQL Parameters: Column Names and ORDER BY

The `?` marker is for **values** and cannot arbitrarily replace table names, column names, or keywords like `ASC`/`DESC`. If users are allowed to pick a sort column, **map** their choice to a fixed set of application-controlled column names:

```java
public static String allowedSortColumn(String requested) {
    return switch (requested) {
        case "name" -> "username";
        case "recent" -> "created_at";
        default -> throw new IllegalArgumentException("Unsupported sort column");
    };
}
```

Then you can concatenate a value from the allowlist:

```java
String column = allowedSortColumn(requestedSort);
String sql = "SELECT id, username FROM users ORDER BY " + column;
```

Here only hardcoded strings `username` or `created_at` written **in code** appear in the SQL syntax, never arbitrary user-supplied text. If sort direction can also vary, map input strictly to the two fixed syntax choices `ASC`/`DESC`.

**Do not use an allowlist as a substitute for binding values in `WHERE`.** Structural choices require an allowlist, while search values still require `PreparedStatement`.

Note: using `LIKE ?` with a value containing `%` or `_` still prevents SQL injection, yet wildcards can make results broader than intended. If the business logic requires literal matching, escape wildcards as supported by the database (e.g., an `ESCAPE` clause); this is a **search semantics** concern, separate from SQL structural safety.

## 5. Markup: Never Let User Text Become HTML

Unsafe example if the resulting string is used as HTML:

```java
String comment = "<img src=x onerror=alert(1)>";
String html = "<p>" + comment + "</p>";
```

The resulting string is:

```html
<p><img src=x onerror=alert(1)></p>
```

When a browser parses that string as HTML, the comment can be interpreted as an `img` tag with an event-handler attribute. This is a form of XSS (*cross-site scripting*) or markup injection risk.

If the intent is to **display the comment as text** between two ordinary HTML tags, the content must be encoded for the **HTML text context**. The value:

```html
<p>&lt;img src=x onerror=alert(1)&gt;</p>
```

renders literal `<` and `>` characters instead of creating an `img` tag.

In real applications, prefer a template system that **auto-escapes output**, or an appropriate output encoding library. If data is inserted into the DOM via JavaScript, use the `textContent` property of an **ordinary HTML element**:

```javascript
const element = document.getElementById("comment");
element.textContent = userComment; // Sets a text node, does not parse HTML.
```

Do not pass `userComment` directly to `innerHTML` when the intent is simply to display text. When using `textContent`, pass the raw data; do not HTML-encode it beforehand, because this API already treats it as text.

## 6. HTML Must Be Handled According to Context

**No single escape function works for every position in HTML.** Depending on where data is inserted, browsers apply different parsing rules:

| Where Data Is Used | Appropriate Handling |
| --- | --- |
| Text between ordinary HTML tags, e.g., `<p>... </p>` | Template auto-escaping or an HTML text encoder |
| Text attribute values, e.g., `title="..."` | Use an HTML attribute encoder, wrap in quotes, keep attribute names fixed |
| URLs in `href`/`src` | Validate allowed URL schemes/destinations **and** encode for the attribute context |
| Content created via JavaScript DOM APIs | Use `textContent` for text; avoid `innerHTML` with untrusted data |
| Strings inside `<script>`, event handlers, or CSS | Avoid direct insertion; use data APIs and context-specific encoders if unavoidable |
| User-authored rich HTML content | Use a maintained HTML sanitizer with an allowlist of permitted tags/attributes |
| JSON strings returned from a backend | Use a JSON serializer, never hand-assemble syntax, return `Content-Type: application/json` |

For example, encoding `<` as `&lt;` is **not sufficient** for every case: URL values also involve schemes like `javascript:`; HTML attribute values have quoting rules; CSS/JavaScript have their own parsers. Using the wrong encoder in the wrong context still leaves security flaws.

If you genuinely want to allow users to submit HTML with tags, **encoding everything as text prevents tags from rendering**. In that case, use an HTML sanitizer with an allowlist policy rather than passing unvalidated HTML through verbatim.

## 7. HTML Text Encoding Function Only to Illustrate the Principle

Inside an **ordinary HTML text node**, `&`, `<`, and `>` have special meaning to the parser. This plain Java example illustrates turning them into entities:

```java
static String encodeHtmlTextOnly(String value) {
    return value.replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;");
}
```

`&` must be replaced **first**, otherwise the `&` introduced in `&lt;` would be encoded again. Passing `"<img src=x onerror=alert(1)>"` yields `"&lt;img src=x onerror=alert(1)&gt;"`.

**Mandatory limitation:** this helper illustrates **HTML text context only**; it is not a general HTML encoder and must not replace a maintained library in your project. It does not secure HTML attributes, URLs, JavaScript, CSS, or cases where rich HTML is permitted. In production systems, prefer auto-escaping template engines, libraries like OWASP Java Encoder, or an appropriate sanitizer.

Furthermore, output encoding does not replace validating **values** and **access permissions**: a properly encoded link can still point to an unauthorized page, and a database account must still follow least privilege.

## 8. Standalone Java 17+ Program with Exact Output

The following program **only prints strings**; it neither executes SQL nor renders HTML in a browser. It illustrates the distinction between **syntactic structure** and **data values**. The proper way to execute queries is the `PreparedStatement` example in Section 3.

Create the file `InjectionBoundaryDemo.java` in UTF-8:

```java
public class InjectionBoundaryDemo {
    // Illustrates HTML text context only, not a replacement for an encoder library.
    private static String htmlText(String raw) {
        return raw.replace("&", "&amp;")
                  .replace("<", "&lt;")
                  .replace(">", "&gt;");
    }

    public static void main(String[] args) {
        String username = "alice' OR '1'='1";
        String comment = "<img src=x onerror=alert(1)>";

        // Unsafe SQL statement if executed.
        String unsafeSql =
                "SELECT id FROM users WHERE username = '" + username + "'";

        // Fixed template: execution must use PreparedStatement and setString.
        String query = """
                SELECT id FROM users WHERE username = ?""";

        String unsafeMarkup = "<p>" + comment + "</p>";
        String encodedMarkup = "<p>" + htmlText(comment) + "</p>";

        System.out.println("SQL unsafe: " + unsafeSql);
        System.out.println("SQL template: " + query);
        System.out.println("Parameter 1: " + username);
        System.out.println("HTML unsafe: " + unsafeMarkup);
        System.out.println("HTML text: " + encodedMarkup);
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 InjectionBoundaryDemo.java
java InjectionBoundaryDemo
```

Output verified on modern JDKs:

```text
SQL unsafe: SELECT id FROM users WHERE username = 'alice' OR '1'='1'
SQL template: SELECT id FROM users WHERE username = ?
Parameter 1: alice' OR '1'='1
HTML unsafe: <p><img src=x onerror=alert(1)></p>
HTML text: <p>&lt;img src=x onerror=alert(1)&gt;</p>
```

On the `SQL template` line, `?` only acts as an SQL parameter when used via JDBC. The `Parameter 1` line simply prints the value to be bound; this program has no database and does not simulate query results.

## 9. Input Validation Must Accompany Context-Appropriate Handling at the Point of Use

Data validation enforces business rules: field lengths, valid emails, supported filenames, dates/times, or numeric types. However, **validation is a complement, not a replacement for binding or encoding**.

For example:

- A valid name can contain `'`, such as `O'Reilly`; it still must be bound in SQL.
- A comment about web code can contain `<script>`; it still must be rendered as text when markup is disallowed.
- A string stored in the database may be reused on another page; it still must be encoded on output.
- Even after `username` passes a length check, `PreparedStatement` is still required.
- When allowing sort-column selection, accept only **mapped options** into application-controlled syntax.

The flow can be pictured as:

```text
External data → Validate type / format / business rules
                         |
             +-----------+-----------+
             |                       |
             v                       v
         SQL Query              Render to HTML
        (bind values)      (context-appropriate encoding)
             |                       |
             v                       v
      Database receives       Browser receives
       fixed syntax       application-controlled markup
```

## 10. Common Mistakes and Fixes

| Misconception | Reality | Correct Practice |
| --- | --- | --- |
| Text blocks are safer than string concatenation against SQL injection | Text blocks only produce a `String` | Write fixed SQL and bind values with `PreparedStatement` |
| `.formatted(userText)` escapes HTML | `formatted` has no escaping capability | Auto-escaping templates or context-appropriate encoders |
| `replace("'", "''")` suffices for all databases | SQL escaping depends on dialect/config | Use parameters for values |
| `?` can substitute for table and column names | Parameter markers represent values | Allowlist mapping for SQL identifiers |
| Filtering input at form submission is enough | Data may later flow into multiple different parsers | Protect at the point of use: SQL, HTML, URL, JSON |
| HTML text escaping works for all attributes | Each context has its own rules | Choose the right encoder/validator |
| `textContent` and `innerHTML` are equivalent | `innerHTML` parses HTML; `textContent` sets a text node | Use the API matching your intent |
| Encoding a URL like HTML text makes it safe | URL schemes/targets can still be dangerous | Validate URLs and encode when placing into HTML |
| Values from the database are always trusted | Stored data may also originate from users | Continue enforcing context-appropriate controls |

## 11. Self-Check Exercises

Choose the best handling approach for each scenario:

1. Finding a user named `O'Reilly` with a `WHERE username = ...` query.
2. Displaying the literal comment `<b>Hello</b>` inside a `<p>` block without allowing users to create markup.
3. Allowing `sort=recent` to sort by the `created_at` column.
4. Displaying a user-provided link inside an `href` attribute.
5. Calling `htmlTemplate.formatted(comment)` and returning the string to the client as HTML.

**Answers:**

1. Use `PreparedStatement` and `setString`; `'` must be treated as data.
2. Use HTML text encoding or `textContent`; do not let the comment be parsed as a `b` tag.
3. Map `recent` to the fixed column name `created_at`; never concatenate input directly.
4. Validate allowed schemes and destinations, then encode for a properly quoted HTML attribute value.
5. `.formatted(...)` does not HTML-encode; use an auto-escaping template or context-appropriate encoder before rendering.

## Still-Applicable Reference Documentation

- [OWASP — SQL Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html): parameterized queries, allowlists, and limits of manual escaping.
- [OWASP — Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html): HTML contexts, `textContent`, output encoding, and HTML sanitizers.
- [Oracle Java SE 25 — PreparedStatement API](https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/java/sql/PreparedStatement.html): parameter binding and JDBC methods.
- [Oracle Java SE 25 — String API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html): `String`, `format`, `formatted`.
