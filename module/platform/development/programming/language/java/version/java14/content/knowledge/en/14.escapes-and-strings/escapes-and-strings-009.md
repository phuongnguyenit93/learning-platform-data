# Avoiding Treating Text Blocks or `String.formatted()` as Data-Injection Prevention

> **Topic:** Java 14 → *Escapes and Strings* → **Avoiding treating text blocks or formatted as data-injection prevention**. Text blocks were introduced as preview features in Java 13–14, but **became stable in Java 15 (JEP 378)**. `String.formatted(Object...)` dates from Java 15. This lesson uses Java 17+, and the security rules still apply today without requiring preview mode.

## 1. The Problem: Representing a String vs. Protecting Where It Is Used

~~~java
String username = "An";
String sql = """
        SELECT id
        FROM users
        WHERE username = '%s'
        """.formatted(username);
~~~

This is valid Java (placed inside a method), yet **unsafe if `username` comes from an external source and the string is executed as SQL**. Readable syntax does not isolate values from SQL syntax.

Distinguish clearly:

- **Text block (`"""`)** is a multiline `String` literal syntax. Java processes newlines, indentation, and escape sequences of **Java source code**; it does not parse embedded SQL/HTML/JSON inside the string.
- **`String.formatted(args)`** formats arguments according to `%s`, `%d`, etc. in the format string. It returns a new `String`, **has no idea** where the output will be used, and does not perform SQL binding, HTML output encoding, JSON serialization, or shell quoting.
- **Injection** occurs when untrusted data enters a **syntactically meaningful position for the target context's parser** (SQL engine, browser, shell, etc.), causing data to be interpreted as commands, operators, tags, or structure rather than ordinary values.

For example, `"<p>%s</p>".formatted(value)` merely builds HTML text; if `value` contains HTML tags and the result is parsed as HTML, those tags can alter the DOM. Similarly, single quotes in SQL input can break out of an SQL string literal when concatenated directly.

**Risk depends on the consumption point (sink), not on the string-construction operator (`+`, `StringBuilder`, text block, or `formatted`).**

### Mental Model

~~~text
UNTRUSTED INPUT
       |
       +--> Validate: type, length, domain range, permissions (as needed)
       |
       +--> WHEN PASSING TO A SINK:
              SQL:       PreparedStatement + bound parameter values
              HTML:      autoescape / context-specific output encoder
              JSON:      spec-compliant JSON serializer
              OS shell:  separate executable and argument list; avoid shell
              URL:       encode the right component and validate destination
              Logs:      structured logging and control-character handling
~~~

**Input validation does not replace binding or output encoding**; both serve distinct roles. A valid username may still contain apostrophes or special Unicode characters.

## 2. Three Completely Different Types of Escaping

| Tool / transformation | Actual effect | What it does NOT guarantee |
| --- | --- | --- |
| Java `"\n"`, `"\\""`, `"\\"`, `\s` in text blocks | Represents characters in a **Java `String`** after compilation | Preventing SQL injection, XSS, or JSON injection |
| `"Hi %s".formatted(name)` | Replaces `%s` with the string representation of an argument | Proper SQL/HTML/JSON/shell quote escaping |
| `String.stripIndent()`, `translateEscapes()` | Processes indentation and Java escapes at the string level | Enforcing target system security policies |
| JDBC `PreparedStatement` + `setString` | Binds **values** separate from SQL structure | Access control checks or arbitrary dynamic SQL identifiers |
| HTML text-node output encoding | Ensures special characters render as **text** in HTML text context | Safety inside JavaScript, CSS, URLs, or event attributes |
| JSON serializer | Escapes strings per **JSON syntax** and emits a value model | Validating business rules or safety if injected verbatim into arbitrary scripts |

There is no universal `escape(String)` function that works for every language. A string encoded for HTML text can be wrong as a database value or URL. Keep data **as raw data** as long as possible and apply context-appropriate handling **right at the sink**.

## 3. SQL Injection: Do Not Substitute Data into SQL Text Blocks with `formatted`

### 3.1. Unsafe String-Substitution Pattern

~~~java
String username = requestUserName; // from request, illustrative only
String sql = """
        SELECT id
        FROM users
        WHERE username = '%s'
        """.formatted(username);

// Do not pass this SQL to Statement.executeQuery(sql).
~~~

If the input is:

~~~text
' OR '1'='1
~~~

then the result is:

~~~sql
SELECT id
FROM users
WHERE username = '' OR '1'='1'
~~~

Here `OR` and the quotes from the data have become **SQL query syntax**. Depending on the database, privileges, and query, the filter condition can be altered. This lesson only **prints the string**, without executing the dangerous query.

Switching to `"WHERE username = '" + username + "'"` or `StringBuilder.append(username)` **does not fix the flaw**. The Java string-building API changed, while the loss of data boundary stays identical.

### 3.2. The Right Approach: Text Block Containing **`?`**, Data Sent via JDBC

~~~java
static boolean usernameExists(
        java.sql.Connection connection,
        String username) throws java.sql.SQLException {

    String sql = """
            SELECT 1
            FROM users
            WHERE username = ?
            """;

    try (java.sql.PreparedStatement ps =
                 connection.prepareStatement(sql)) {
        ps.setString(1, username);

        try (java.sql.ResultSet rs = ps.executeQuery()) {
            return rs.next();
        }
    }
}
~~~

This is a **method** inside a Java class, usable on JDK 17+ when the project has a JDBC driver/`Connection` and matching `users` table. It cannot run against a real database without providing a `Connection`.

Safety comes from **separating SQL structure from SQL values**:

1. `?` is a parameter marker at a data position in the SQL statement.
2. `ps.setString(1, username)` binds the value to the first parameter. Quotes and operators inside `username` are treated as **data**, not extensions of the SQL statement.
3. `executeQuery()` executes the query using the fixed structure.
4. `try-with-resources` closes resources properly across their lifecycle.

Do not write `WHERE username = '?'`: a `?` inside quotes is a literal string in SQL, not a bindable parameter marker. Do not write `WHERE username = '%s'` and call `setString` afterward: `setString` only binds actual parameter markers.

**`PreparedStatement` does not eliminate authorization checks:** ensure queries only return records the caller is permitted to see; multi-tenant apps still require tenant filtering and authorization.

### 3.3. When SQL Structure Itself Must Vary

You cannot use a parameter marker to arbitrarily substitute **column names, table names, or SQL keywords** like `ASC`/`DESC`. When a user selects a sort mode, map that choice to a programmer-defined fixed token:

~~~java
static String safeSortColumn(String userOption) {
    return switch (userOption) {
        case "name" -> "display_name";
        case "newest" -> "created_at";
        default -> throw new IllegalArgumentException(
                "Unsupported sort option");
    };
}
~~~

This is a standalone Java 17+ method; it never concatenates untrusted input directly. When building SQL from allowlisted column names, search values must still be bound.

Another important note: `LIKE ?` prevents users from injecting **SQL syntax**, yet `%` and `_` still act as **wildcards** inside LIKE values; if literal character matching is needed, escape wildcards per your database dialect. For variable-length `IN` lists, generate the matching number of markers or use a list-binding helper—**never concatenate elements directly into SQL**. Avoid rolling your own "escape `'` with `replace`" instead of prepared statements: syntax and escape modes vary by database.

## 4. XSS/HTML Injection: `.formatted()` Does Not Encode HTML

### 4.1. Misleading Example

~~~java
String userText = "<script>alert('x')</script>";
String html = "<p>%s</p>".formatted(userText);
~~~

Result:

~~~html
<p><script>alert('x')</script></p>
~~~

If this string is sent to a browser as **HTML source**, the browser can parse the `script` tag instead of treating the entire input as text. Whether the HTML is declared with a text block or a `"<p>..."` literal makes no difference to this vulnerability.

A record already stored in a database **does not automatically become trusted data**: previously submitted user content can still cause *stored XSS* when rendered later.

### 4.2. Protections by Target Context

| Output context | Appropriate protection |
| --- | --- |
| **Text between standard HTML tags**, e.g. `<p>...` | Template engine default **autoescape**, HTML text encoder, or creating a DOM text node |
| Value of a quoted **HTML attribute** | HTML **attribute** encoding, fixed attribute names; additional rules if the attribute is a URL |
| JavaScript string inside `<script>` | Avoid dynamic concatenation; if unavoidable, use an encoder built for **JavaScript-in-HTML context** |
| Event handler attributes like `onclick` | Avoid placing data in executable code; use application-controlled handlers |
| URL in `href`/`src` | Validate target scheme/host, apply proper URL and attribute encoding |
| CSS or user-authored raw HTML | Do not use a generic HTML text encoder; use CSS context handling or an HTML sanitizer with a strict policy |
| JavaScript DOM manipulation | Use `element.textContent = data` for text data; avoid unprotected `innerHTML` |

**A single HTML escaping function is not enough for all contexts.** For instance, a text-node encoder has no contract to protect data inside `onclick` or a JavaScript literal.

### 4.3. Learning Example Limited to HTML Text Nodes

The function below illustrates how special characters stop being parsed as tags inside **text between `<p>` and `</p>`**:

~~~java
static String escapeHtmlText(String value) {
    return value.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;");
}
~~~

This function is **for illustration only**, not an HTML sanitizer or complete encoder for all positions. It does not handle attributes, URLs, JS, CSS, or raw HTML. In real applications, use your **framework's autoescaping** or a library like **OWASP Java Encoder** with the context-specific method; if accepting user-written HTML, use a trusted **HTML sanitizer** instead of HTML text encoding.

When manipulating the DOM in JavaScript, `textContent` inserts data straight into a text node **without manually converting it to HTML entities first**. If that data is later read and passed into `innerHTML`, reassess the risk at that new sink.

## 5. Complete Java 17+ Program: Observing Boundaries

This program **does not connect to a database and does not render HTML in a browser**; it only prints strings to illustrate the differences. Thus learners do not need to set up a server or JDBC driver.

**File: `StringBoundaryDemo.java`**

~~~java
public class StringBoundaryDemo {

    // Illustrates HTML text-node encoding only.
    static String escapeHtmlText(String value) {
        return value.replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;");
    }

    // Makes line breaks clearly visible in the string.
    static String visible(String value) {
        return value.replace("\n", "\\n");
    }

    public static void main(String[] args) {
        String username = "' OR '1'='1";

        // UNSAFE if executed as SQL.
        String unsafeSql = """
                SELECT id
                FROM users
                WHERE username = '%s'
                """.formatted(username);

        // Proper SQL template; value must be bound via JDBC.
        String parameterSql = """
                SELECT id
                FROM users
                WHERE username = ?
                """;

        String suppliedMarkup = "<script>alert('x')</script>";

        // Must NOT be rendered directly as HTML.
        String unsafeHtml =
                "<p>%s</p>".formatted(suppliedMarkup);

        // Illustrates HTML text context ONLY; DO NOT use for all contexts.
        String encodedTextHtml =
                "<p>%s</p>".formatted(escapeHtmlText(suppliedMarkup));

        System.out.println("unsafeSQL=" + visible(unsafeSql));
        System.out.println("safeSQL=" + visible(parameterSql));
        System.out.println("boundValue=" + username);
        System.out.println("unsafeHTML=" + unsafeHtml);
        System.out.println("encodedTextHTML=" + encodedTextHtml);
    }
}
~~~

~~~bash
javac --release 17 -encoding UTF-8 StringBoundaryDemo.java
java StringBoundaryDemo
~~~

**Stdout:**

~~~text
unsafeSQL=SELECT id\nFROM users\nWHERE username = '' OR '1'='1'\n
safeSQL=SELECT id\nFROM users\nWHERE username = ?\n
boundValue=' OR '1'='1
unsafeHTML=<p><script>alert('x')</script></p>
encodedTextHTML=<p>&lt;script&gt;alert('x')&lt;/script&gt;</p>
~~~

**Explanation:**

1. `visible` turns newline characters into two characters `\n` to display the result clearly on one console line.
2. `unsafeSQL` replaced `%s` with a string containing SQL operators, showing how interpolation alters query structure.
3. `safeSQL` is **only the SQL string with parameter marker `?`**, without binding data or running a query. To make the query genuinely safe, call `connection.prepareStatement(parameterSql)` and `ps.setString(1, username)`.
4. `unsafeHTML` contains a tag that a browser can parse if emitted as HTML.
5. `encodedTextHTML` demonstrates character encoding only for an **HTML text node**; this is a scoped demo, not a universal helper for all HTML outputs.

An isolated string may print **harmlessly to the console**, yet become dangerous when that exact string reaches an SQL statement or HTML parser. That is why you must trace **data flow to the sink**, rather than judging safety from the string expression alone.

## 6. JSON: `formatted` Is Not a Serializer

Example:

~~~java
String json = """
        {"displayName": "%s"}
        """.formatted(untrustedName);
~~~

This is an **illustrative snippet** assuming `untrustedName` already exists; not a standalone Java program. With input containing double quotes, backslashes, newlines, or control characters, the resulting string can be **invalid JSON** or have an unintended structure.

**Right approach:** build an object/value model and use a maintained JSON serializer with a pinned version and configuration, rather than manually formatting values into JSON source. For HTTP JSON, send the appropriate `Content-Type: application/json` header while still validating schema, types, sizes, and access control.

**Never confuse "valid JSON" with "safe to embed verbatim into JavaScript inside HTML".** Those are two distinct sinks. When a server passes data to a browser, prefer a JSON endpoint parsed by a JSON parser or framework-protected embedding suited to the exact context.

Note that if data was already HTML-encoded before JSON serialization, content can become corrupted due to **double encoding**. Keep data in logical form and encode only at the actual output context.

## 7. Shell, URLs, and Logs Share Similar Risks

### 7.1. Shell Commands

~~~java
// Buggy example; DO NOT run with untrusted data.
String command = "grep '%s' logfile.txt".formatted(userPattern);
new ProcessBuilder("sh", "-c", command).start();
~~~

When invoking `sh -c` or a similar shell, the string is parsed further by the **shell parser**. Text blocks, `formatted`, or concatenation cannot establish a boundary between input and shell operators.

Whenever possible, pass **each argument separately** without invoking a shell:

~~~java
// Illustrative example; run only when the environment has grep
// and the application controls the executable, options, and file path.
ProcessBuilder builder =
        new ProcessBuilder("grep", "--", userPattern, "logfile.txt");
Process process = builder.start();
int exitCode = process.waitFor();
~~~

Both snippets above are **illustrative**, not required runnable code for this lesson. `grep` and the `--` option depend on the executable/platform. Bypassing the shell parser prevents **shell injection** this way, though it does not automatically stop tool **option injection**, path traversal, or letting users pick arbitrary executables. Control executables and arguments according to the target tool's contract.

### 7.2. URLs

~~~java
String url = "https://example.test/search?q=%s"
        .formatted(searchTerm);
~~~

Characters like `&`, `#`, and special symbols have syntactic meaning in URLs. For APIs using `application/x-www-form-urlencoded` query parameters, `URLEncoder.encode(searchTerm, StandardCharsets.UTF_8)` is a tool **for query parameter values**, not a solution for encoding full URLs, path segments, or all URL parts.

Beyond encoding each component properly, when a destination URL comes from a user, still validate scheme, host, port, and network access policies to avoid risks such as SSRF or open redirects. Building a URL with `formatted` enforces none of these checks.

### 7.3. Logs

~~~java
String message = "User=%s".formatted(userName);
~~~

If `userName` contains newlines or control characters, a plain-text log system can suffer **log forging** or scrambled structure. Prefer structured logging, bound data lengths, and sanitize control characters per log policy; never log passwords, tokens, or sensitive secrets. Logging framework placeholders are **not SQL parameter binding**.

A subtle detail of `formatted`: in `"%s".formatted(untrusted)`, a `%` **inside the argument** is not recursively parsed as a format string. However, if **the format string itself** comes from external input, unexpected conversions or flags can throw `IllegalFormatException` or produce unwanted output. Keep format strings controlled by the application. That is a formatting error, **distinct** from SQL/XSS issues.

## 8. Application Design: Sink-Specific Protections and Access Control

Core principles of effective prevention:

- **SQL values:** always bind. Using text blocks to store **fixed SQL templates** is a good choice.
- **SQL identifiers/keywords:** pick from fixed allowlists, never arbitrary user strings.
- **HTML:** autoescaping and **context-appropriate** encoding; avoid or sanitize raw HTML.
- **JSON:** standard serializer, never manually substitute `%s` into JSON source.
- **Shell:** avoid `sh -c`; use argument-list APIs; validate options/executables.
- **URL:** encode the right component; validate destinations where appropriate.
- **Logs:** structured logging and character/content limits.
- **Every layer:** authentication, authorization, tenant checks, size limits, rate limiting, and business invariants remain separately required.

You cannot "sanitize once and reuse everywhere". A string `O'Reilly & Sons <VIP>` must be passed **verbatim** to a JDBC parameter, yet requires **HTML text encoding** inside a `p` tag, a **JSON serializer** in a JSON response, and **query value encoding** inside a URL. Those are four distinct consumption contexts.

Avoid blacklisting words like `SELECT`, `OR`, or characters `'`, `"`: it both blocks legitimate data and fails to cover every attack encoding. Validate against **business domain rules**, and prevent injection according to the **syntax interpretation context**.

## 9. Common Mistakes Table

| Misconception | Consequence | Fix |
| --- | --- | --- |
| "`"""` makes SQL safer." | SQL text can still contain directly concatenated input | Use a text block with `?` and `PreparedStatement.setXxx` |
| "`.formatted()` escapes quotes." | `%s` merely formats as text | Parameter binding / contextual output encoding |
| "Switching `+` to `StringBuilder` fixes injection." | Only changes string builder API, not the sink | Fix how data is executed or rendered |
| "Replacing `'` with `''` works for every database." | Dialects, encodings, and structures differ | Use prepared statements |
| "`PreparedStatement` can substitute column names in `ORDER BY`." | Parameter markers are not for SQL identifiers | Map allowlists to fixed identifiers |
| "`LIKE ?` means literal matching." | `%` and `_` still act as wildcards | Escape wildcards per dialect when needed |
| "HTML text escaping suffices for `onclick` or `href`." | Event handlers and URLs have separate grammars | Keep input out of executable contexts; validate URLs |
| "Java text blocks are JSON serializers." | JSON lacks escaping for arbitrary input | Use a JSON serialization library |
| "`ProcessBuilder("sh", "-c", ...)` separates data from shell." | The shell still parses the command string | Bypass the shell; pass executable and separate arguments |
| "Data read from DB is guaranteed safe in HTML." | Can cause stored XSS | Encode/protect at render time |
| "Once a query is bound, authorization isn't needed." | Injection and authorization are separate problems | Enforce permissions and data scoping |
| "Arguments containing `%` get re-formatted by `formatted`." | `%s` arguments are not new format strings | Distinguish the format string from arguments |

## 10. Checklist for Reviewing Code Using Text Blocks / `formatted`

- [ ] Do I know exactly **where input values originate** and **which sink the string enters**?
- [ ] Not implicitly treating data as safe just because the string looks tidy or uses Java escapes.
- [ ] In SQL, data goes through **bind parameters**, never interpolated into the SQL query.
- [ ] `?` markers are actually prepared and bound before `executeQuery()`/`executeUpdate()`.
- [ ] Dynamic SQL identifiers/keywords are chosen from code-owned allowlists.
- [ ] In HTML, there is **context-appropriate** encoding, autoescaping, or DOM text-node APIs.
- [ ] If raw HTML is allowed, a trusted sanitizer and policy are applied.
- [ ] JSON is produced via a serializer; unescaped strings are never inserted directly.
- [ ] OS commands avoid shell parsers for untrusted input; executables/options/paths are controlled.
- [ ] URLs are encoded per component and destinations validated when applicable.
- [ ] Logs exclude secrets and control characters that forge entries.
- [ ] Tests cover inputs containing `'`, `"`, `&`, `<`, `%`, newlines, whitespace, and Unicode.
- [ ] Code preserves **authorization, tenant isolation, and business invariant** checks.

## 11. Practice Exercises

1. Given input `' OR '1'='1`, explain why `WHERE username = '%s'` after `formatted` loses its original meaning. Rewrite it using `WHERE username = ?` and write `ps.setString(1, value)`.
2. Refactor a JDBC method that uses a text block with string concatenation into one using `PreparedStatement`, `try-with-resources`, and `ResultSet`.
3. Write a sorting allowlist for two columns `created_at` and `display_name`; reject any other input.
4. Compare HTML output when rendering `<b>hello</b>` as a **text node** vs. as **raw HTML source**; explain why a text encoder must not be used inside `onclick`.
5. Write code using your project's serializer to produce JSON containing `"`, `\`, and newlines. Compare with substituting `"%s"` directly.
6. Explain the limits of `ProcessBuilder` with an argument list: why must you still validate executables, options, and paths?
7. If a user enters `O'Reilly`, why is banning apostrophes a poor general strategy for protecting SQL queries?
8. Distinguish `String.format("%s", value)`, `"%s".formatted(value)`, and letting users **supply the format string**.
9. Review code passing `.formatted(request.getParameter("id"))` into an SQL text block. Propose a concrete fix keeping the text block while using `?` and value binding.
10. Design tests for three sinks: SQL (structure unchanged), HTML text (input does not become tags), JSON (serializer produces parseable JSON).

## 12. Reference Documentation

- [Oracle – Programmer's Guide to Text Blocks, JDK 25](https://docs.oracle.com/en/java/javase/25/text-blocks/index.html): text blocks are a `String` representation with Java indentation/escape rules.
- [Oracle – String.formatted, Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html#formatted(java.lang.Object...)): format strings and arguments; provides no automatic injection defense.
- [Oracle – Formatter, Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Formatter.html): conversion semantics, flags, and format exceptions.
- [Oracle – PreparedStatement, Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/java/sql/PreparedStatement.html): binding values with `setString`/`setXxx`.
- [OWASP – SQL Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet/): parameterized queries, SQL structure allowlisting, and limits of manual escaping.
- [OWASP – Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet/): HTML/attribute/JavaScript/URL contexts, autoescaping, and output encoding.

**Remember:** Text blocks and `String.formatted()` solve **how `String`s are constructed in Java**, not **how untrusted data is handled at target systems**. SQL needs **parameter binding**; HTML needs **context-aware encoding or safe rendering**; JSON needs a **serializer**; shells need **separated arguments and executable control**. Security comes from data architecture, consumption boundaries, and access checks, not from `"""` or `%s`.
