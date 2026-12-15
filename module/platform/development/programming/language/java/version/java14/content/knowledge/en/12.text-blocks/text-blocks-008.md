# Text Blocks in Java: Building SQL, JSON, HTML, and Multiline Message Templates

## 1. Why Use Text Blocks?

When a Java string contains multiple lines of SQL, JSON, HTML, or message content, writing it with many `+`-concatenated strings quickly becomes cluttered by newlines, double quotes, and escape characters. **Text blocks** let you write multiline content closely resembling the actual text, directly inside Java source code:

```java
String greeting = """
        Xin chào,
        Chào mừng bạn đến với Java.
        """;
```

The expression above produces a string with two lines of content and a trailing newline character:

```text
Xin chào,
Chào mừng bạn đến với Java.
```

In a Java string, the content corresponds to `"Xin chào,\nChào mừng bạn đến với Java.\n"`. Source-code alignment indentation is normally stripped by Java according to *incidental indentation* rules rather than becoming a series of leading spaces on every line of the output.

**Current status:** Text blocks appeared in Java 13/14 as a preview feature, became an **official feature in Java 15** (JEP 378), and work normally in Java 17, 21, and newer Java releases. Examples in this article do not need `--enable-preview`. Even though this lesson is studied under the Java 14 topic, use the **stabilized** syntax instead of old preview guides.

A text block is **a `String` expression**—not a new data type, not a SQL/JSON/HTML parser, and **it does not automatically substitute variables or escape untrusted data**. Text construction and security handling must be kept clearly separate.

## 2. Basic Syntax and Meaning of Line Breaks

Declaration template:

```java
String text = """
        Dòng thứ nhất
        Dòng thứ hai
        """;
```

A text block has:

1. **Opening delimiter** `"""`, followed by optional whitespace and **a mandatory newline**; content does not start immediately after `"""` on the same line.
2. **Content**: one or more lines. May contain ordinary `"` characters without writing `\"` for every quote.
3. **Closing delimiter** `"""`, placed either on its own line or right after the last content character. Its position affects the resulting string, especially the trailing newline.

Same text with different trailing newlines:

```java
String hasFinalNewline = """
        A
        B
        """;

String noFinalNewline = """
        A
        B""";

System.out.println(hasFinalNewline.endsWith("\n")); // true
System.out.println(noFinalNewline.endsWith("\n"));  // false
```

This snippet belongs inside a method, not as a standalone program. The first string contains `"A\nB\n"`; the second contains `"A\nB"`. The difference matters when building messages, SQL sent to external tools, or strings compared exactly in tests.

Java normalizes line endings inside text block content to **LF** (`\n`) and removes indentation depending on source layout. Therefore, do not assume a text block preserves every space, tab, or line-ending style from the source file; if formatting is part of a protocol, inspect the exact resulting string.

## 3. Using Text Blocks for SQL

### 3.1. Writing Readable Queries

No need to concatenate strings across multiple lines:

```java
String sql = """
        SELECT id, name, created_at
        FROM customers
        WHERE status = ?
        ORDER BY created_at DESC
        """;
```

Thanks to multiline syntax, the `SELECT`, `FROM`, `WHERE`, and `ORDER BY` clauses appear just like an actual SQL query. This is still **a `String` object**; the text block does not understand SQL syntax and does not check table names, column names, or database dialect compatibility.

**Important security concern:** text blocks **do not prevent SQL injection**. When query conditions come from user input, use a **prepared statement and parameter binding**—never concatenate data directly into the SQL string.

### 3.2. Binding Parameters with JDBC

The example Java method below accepts an already-open JDBC connection and a user-supplied status:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public class CustomerQuery {
    static void printCustomers(Connection connection, String status)
            throws SQLException {
        String sql = """
                SELECT id, name
                FROM customers
                WHERE status = ?
                ORDER BY id
                """;

        try (PreparedStatement statement =
                     connection.prepareStatement(sql)) {
            statement.setString(1, status);

            try (ResultSet rows = statement.executeQuery()) {
                while (rows.next()) {
                    System.out.println(rows.getLong("id")
                            + ": " + rows.getString("name"));
                }
            }
        }
    }
}
```

This is a **valid class** with a method callable from application code; actually running it requires a `Connection` to a database with matching tables and columns, plus a JDBC driver. There is no fixed stdout because results depend on database rows.

- `?` is a placeholder for a **data value**, supplied via `statement.setString(1, status)`.
- The query keeps its SQL structure intact; input data is not interpreted as part of the SQL command.
- `PreparedStatement` and `ResultSet` are closed via *try-with-resources*.
- JDBC placeholders normally **cannot substitute table names, column names, or ORDER BY keywords**. If a column name must vary, use an explicit *allowlist* of permitted column names instead of concatenating arbitrary user strings.

**Insecure approach:**

```java
// Do not do this with untrusted data:
String unsafeSql = """
        SELECT id, name
        FROM customers
        WHERE status = '%s'
        """.formatted(status);
```

Using `formatted` only substitutes text into the string; it does not bind parameters, does not properly escape SQL, and can introduce SQL injection. Tidy multiline formatting does not make a query safer.

## 4. Using Text Blocks for JSON

### 4.1. Static JSON Data

Text blocks are particularly convenient for JSON because `"` characters appear frequently:

```java
String json = """
        {
          "event": "created",
          "count": 2,
          "active": true,
          "tags": ["java", "text-block"]
        }
        """;
```

This snippet is a **fixed JSON string value** inside a method, well suited for sample responses, test fixtures, or documentation examples. Double quotes in JSON **do not need** `\"` simply because they sit inside a text block.

However:

- Text blocks **do not automatically validate** JSON. Trailing commas, duplicate keys, or wrong types remain the responsibility of your parser/schema and application logic.
- **No automatic interpolation**: tokens like `%s` are not automatically replaced; you must call `formatted(...)` if you intentionally want such formatting.
- If JSON contains special characters inside a **dynamic value** (quotes, control characters, newlines, backslashes), simple string substitution **does not guarantee valid or intended JSON**.

### 4.2. Dynamic JSON: Use a Serializer

For data coming from requests or databases, choose a serialization library suited to your project (such as Jackson) rather than assembling JSON manually with `String.formatted`:

```java
// Illustrative when the project has the Jackson databind dependency:
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.Map;

class JsonExample {
    static String toJson(String userInput) throws Exception {
        ObjectMapper mapper = new ObjectMapper();
        return mapper.writeValueAsString(
                Map.of("message", userInput, "active", true)
        );
    }
}
```

This snippet requires the **Jackson databind** dependency on the classpath/module path; it is not a Java SE-only example. The serializer handles JSON escaping for `userInput`. For example, input containing `"` or newline characters is encoded properly per JSON rules; manually writing `"""{"message": "%s"}"""` and calling `formatted(...)` cannot do that safely.

**Practical exception:** When every value in the JSON is a controlled constant, a static text block remains very useful. When values are dynamic, building an object model and serializing it is usually safer, easier to extend, and easier to test.

### 4.3. Text Blocks Are Not Raw Strings

Although text blocks greatly reduce escaping, they **still process Java escape sequences**. For instance, `\n` in Java source produces a newline character in the string; if JSON requires **the two characters** backslash and `n` inside a value, Java source must escape the backslash appropriately. When `"""` itself must appear inside content, at least one quote must be escaped to avoid being treated as the closing delimiter.

This is another reason why building **JSON with dynamic data** should be delegated to a serializer. Do not assume that because text inside a text block looks like JSON, it automatically has valid JSON encoding.

## 5. Using Text Blocks for HTML

### 5.1. Declaring Multiline Markup

```java
String html = """
        <section class="notice">
          <h2>Thông báo</h2>
          <p>Nội dung đã sẵn sàng.</p>
        </section>
        """;
```

`"` characters in HTML attributes are written directly; no need to concatenate multiple strings or repeat `\n`. Text blocks suit HTML fixtures, email templates, static notice snippets, or expected outputs in tests.

Yet a text block produces only a **`String`**. It does not run an HTML parser, does not validate the DOM, does not prevent XSS, and does not automatically encode characters when inserting user-supplied data.

### 5.2. Inserting Dynamic Text into HTML Requires Escaping

When placing **text content inside an HTML element**, syntactically significant characters such as `&`, `<`, and `>` must be escaped before insertion:

```java
static String escapeHtmlText(String input) {
    return input.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;");
}

static String notice(String userInput) {
    return """
            <section class="notice">
              <p>%s</p>
            </section>
            """.formatted(escapeHtmlText(userInput));
}
```

These two methods belong inside a Java class. If `userInput` is `"A&B <ready>"`, the inserted text is `A&amp;B &lt;ready&gt;`; the browser displays it as literal text rather than treating `<ready>` as markup.

**Important limitation:** the `escapeHtmlText` helper above **illustrates only insertion into an HTML text node**. It is **not** a complete escaping solution for:

- HTML attribute values (such as `href`, `title`, `data-*`).
- URL, CSS, or JavaScript contexts embedded inside HTML.
- Places requiring URL protocol validation or HTML sanitizer/CSP policies.

For dynamic HTML in real applications, use a **template engine with context-aware escaping** and your framework's XSS protections. Never concatenate untrusted data into `<script>` tags or event attributes just because the source string is a text block.

## 6. Using Text Blocks for Message Templates

Text blocks make multiline message templates easy to read:

```java
String template = """
        Xin chào %s,
        Đơn hàng %s đã được xác nhận.
        Cảm ơn bạn đã sử dụng dịch vụ.
        """;

String message = template.formatted("Lan", "DH-42");
System.out.println(message);
```

This snippet sits inside a method; `message` contains three lines and a trailing newline:

```text
Xin chào Lan,
Đơn hàng DH-42 đã được xác nhận.
Cảm ơn bạn đã sử dụng dịch vụ.
```

`String.formatted(...)` uses `Formatter`-style format syntax (`%s` for strings, `%d` for integers in the appropriate context, `%%` for a literal percent sign). The `formatted` method has been available in modern Java since Java 15 and works on text blocks like any other string.

Notes:

- Choose an **application-controlled template string** and pass values to `formatted`. Never use untrusted data as the format string itself, because `%` symbols in the format string have special meaning.
- `formatted` **does not perform SQL parameter binding, JSON escaping, or HTML escaping**. Use it only for formatting a string where direct substitution fits the context.
- Format specifier counts and types must match the arguments; otherwise `Formatter` may throw exceptions such as `MissingFormatArgumentException` or `IllegalFormatConversionException`.
- Multilingual templates, pluralization rules, or translated content should use proper i18n/resource systems and template mechanisms rather than hardcoding every translation in source code.

If you do not want a blank line at the end of a message, control the **trailing newline** in the text block or apply an intentional transformation such as `stripTrailing()`; avoid `trim()` or `strip()`, which might unintentionally remove meaningful whitespace at both ends of the content.

## 7. Complete Java 17+ Program Demonstrating All Four Content Types

Save the entire program below as **`Main.java`**. It uses text blocks for SQL, JSON, HTML, and message templates, printing concise verification results so the output is short and easy to compare. No JDBC driver or JSON library is needed because SQL and JSON here are **static illustrative strings**.

```java
public class Main {
    static String escapeHtmlText(String input) {
        return input.replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;");
    }

    public static void main(String[] args) {
        String sql = """
                SELECT id, name
                FROM customers
                WHERE status = ?
                ORDER BY id
                """;

        String json = """
                {
                  "event": "created",
                  "count": 2
                }
                """;

        String html = """
                <div class="notice">
                  <strong>Thông báo</strong>
                  <p>%s</p>
                </div>
                """.formatted(escapeHtmlText("A&B <ready>"));

        String message = """
                Xin chào %s,
                Đơn %s đã được xác nhận.
                """.formatted("Lan", "DH-42");

        System.out.println("SQL=" + sql.stripTrailing().replace("\n", " | "));
        System.out.println("JSON=" + json.contains("\"count\": 2"));
        System.out.println("HTML=" + html.contains("A&amp;B &lt;ready&gt;"));
        System.out.println("MESSAGE=" + message.stripTrailing().replace("\n", " | "));
        System.out.println("TRAILING_NEWLINE=" + message.endsWith("\n"));
    }
}
```

Compile with JDK 17 or newer:

```bash
javac --release 17 -encoding UTF-8 Main.java
java Main
```

**Exact stdout when running the program:**

```text
SQL=SELECT id, name | FROM customers | WHERE status = ? | ORDER BY id
JSON=true
HTML=true
MESSAGE=Xin chào Lan, | Đơn DH-42 đã được xác nhận.
TRAILING_NEWLINE=true
```

Output explanation:

1. `sql.stripTrailing().replace("\n", " | ")` converts line breaks in the query into ` | ` solely for **readability**. The original SQL retains its multiline structure and `?` parameter placeholder. `stripTrailing()` removes the final newline in the string used for printing.
2. `json.contains("\"count\": 2")` is `true`, proving `"` characters appear properly inside the JSON string; this is **not** a JSON parser check and does not prove arbitrary JSON data is valid.
3. `html.contains(...)` is `true` because `A&B <ready>` was escaped when inserted into a text node, producing the corresponding HTML entities.
4. `message` was created with `.formatted("Lan", "DH-42")`; `stripTrailing()` is used only to print a single verification line separated by ` | `.
5. `message.endsWith("\n")` is `true` because the closing delimiter of the text block sits on its own line and the text has a trailing LF. Watch out for this behavior when comparing strings or sending content to other systems.

## 8. Controlling Indentation, Whitespace, and Special Characters

### 8.1. Indentation in Source Code Does Not Mean Indentation in the String

```java
String sample = """
        first
          second
        """;
```

The actual content is `"first\n  second\n"`: Java removes the common margin of the lines per text block rules, while keeping the **two intentional spaces** before `second`. This is ideal when you want nested JSON/HTML to remain readable without manually counting all Java indentation spaces.

The position of the closing `"""` can affect how much margin is removed. When reformatting code with an IDE, verify that the resulting string still matches expectations—especially for character-sensitive SQL or snapshot tests.

### 8.2. Does the String Have a Trailing Newline or Not?

```java
String withNewline = """
        hello
        """;

String withoutNewline = """
        hello""";

System.out.println(withNewline.equals("hello\n")); // true
System.out.println(withoutNewline.equals("hello")); // true
```

Both text blocks look similar to a human reader, yet **produce different strings**. If the format must match an external standard exactly, decide upfront whether a trailing newline is needed and write corresponding tests.

### 8.3. Text Blocks Still Support Escape Sequences

Text blocks are not *raw strings*. Standard escapes such as `\n`, `\t`, `\"`, and `\\` are still processed according to Java rules. Additionally:

- `\s` represents **a single space**, helping preserve trailing whitespace when needed.
- A backslash at the end of a content line **joins lines** without adding that newline to the resulting string.
- To include a sequence of three consecutive double quotes, escape at least one quote so the text block does not terminate accidentally.

These techniques are meant for **cases requiring exact formatting**. In everyday SQL/JSON/HTML, keep the layout simple and avoid complicated escapes when unnecessary.

### 8.4. The `%` Character and Message Formatting

With `String.formatted`, `%` introduces a format specifier. If a message template needs to print a literal percent sign, write `%%` in the template when calling `formatted`:

```java
String notice = """
        Hoàn tất 100%%.
        Tác vụ: %s
        """.formatted("Tải dữ liệu");

System.out.println(notice);
```

Output:

```text
Hoàn tất 100%.
Tác vụ: Tải dữ liệu
```

`%%` is not needed when using a text block simply as an ordinary `String` **without calling** `formatted`/`String.format`. Choosing a formatting tool affects how `%` is interpreted.

## 9. Common Mistakes When Using Text Blocks by Format

| Scenario | Consequence or Misconception | Correct Usage |
| --- | --- | --- |
| Writing a SQL text block and thinking it executes SQL | A `String` is not an executable query | Pass the `String` to JDBC or an appropriate query API |
| Using `formatted(userInput)` to insert values into SQL | Risk of SQL injection and quote errors | `PreparedStatement` + `?` + `setXxx` |
| Concatenating dynamic values directly into JSON | Quotes, backslashes, and control characters can break JSON | Use a JSON serializer |
| Using `formatted` for HTML containing user data | Risk of XSS | Escape properly for **HTML context** or use a template engine |
| Treating text blocks as raw strings | Escape sequences are still processed by Java | Check backslashes, `\n`, `\t`, and quotes |
| Ignoring the trailing newline | Tests or outgoing payloads get an unintended `\n` | Check closing delimiter position / `endsWith("\n")` |
| Assuming Java preserves all indentation | String may lose the common margin | Test `equals` against the expected string and inspect output |
| Putting `%` in a template passed to `formatted` | `Formatter` interprets `%` | Use `%%` for a literal percent sign |
| Missing newline after opening `"""` | Invalid text block syntax | Start content on the line after the opening delimiter |
| Putting untrusted data into the format string itself | Can corrupt formatting or throw format errors | Keep the template fixed and pass data as arguments |

### Syntactically Invalid Example

```java
// Wrong: a text block's opening delimiter must be followed by a line terminator.
// String invalid = """one line""";
```

The line above is commented out to emphasize that **this is not valid Java syntax**. If you only need a single-line string, use the regular string literal `"one line"`.

## 10. When to Choose Text Blocks vs. Other Tools?

**Choose text blocks** when most of the content is **fixed multiline text** and laying it out close to the target format makes source code easier to understand:

- Reasonably long SQL queries with proper placeholders.
- JSON fixtures or fixed sample payloads in tests.
- Static HTML fragments or simple markup.
- Multiline message templates with a few controlled format arguments.

**Choose specialized tools** when the content involves substantial dynamic data or requires format/safety validation:

- **SQL:** JDBC prepared statements, parameterized query APIs, or ORMs supporting binding.
- **JSON:** serializers/parsers with proper validation and encoding.
- **HTML:** template engines, context-aware escaping, and HTML sanitizers when accepting markup input.
- **Multilingual/complex messages:** resource bundles, message template engines, or i18n frameworks handling locale/plurals.

Text blocks and specialized tools **are not mutually exclusive**. For instance, a prepared statement can still take its SQL string from a text block; an HTML template can use text blocks as fixed fixtures; a JSON serializer can be tested against text-block fixtures while dynamic payloads are still serialized properly.

## 11. Self-Check

**Question 1.** Why is the SQL snippet below unsafe when `status` is user-supplied data?

```java
String query = """
        SELECT id FROM orders WHERE status = '%s'
        """.formatted(status);
```

Because `formatted` **interpolates text into SQL syntax** instead of using parameter binding. A better approach is `WHERE status = ?` with `PreparedStatement.setString(...)`.

**Question 2.** How many trailing line breaks does this text block have at the end of its content?

```java
String html = """
        <p>Hello</p>
        """;
```

It has **one trailing LF** after `</p>`. There is no second blank line merely because the closing delimiter sits on its own line.

**Question 3.** Why should `"<p>%s</p>".formatted(userInput)` not be used with arbitrary user input?

Because the input may contain HTML markup. For a text node, escape characters appropriately or use a rendering tool with context-aware XSS protection.

**Question 4.** Can you use text blocks for fixed JSON fixtures while still using a serializer for dynamic JSON data?

Yes. A text block is just a `String`. Static application-controlled data can be written directly; dynamic data should be produced via a serializer.

**Key takeaway:** Text blocks make **multiline strings easier to read**. Ordinary double quotes rarely need escaping, yet Java still applies indentation, escape, and newline rules. For SQL, JSON, and HTML, **safety for dynamic data does not come from text blocks**: bind SQL parameters, serialize JSON, and escape HTML for the right context; for message templates, control the format string and argument count.

### Official References

- [JEP 378 — Text Blocks, standard since Java 15](https://openjdk.org/jeps/378).
- [Java Language Specification — Text Blocks (`3.10.6)](https://docs.oracle.com/javase/specs/jls/se21/html/jls-3.html#jls-3.10.6).
- [Java SE API — String.formatted](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/String.html#formatted(java.lang.Object...)).
- [Java SE API — PreparedStatement](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/java/sql/PreparedStatement.html).
