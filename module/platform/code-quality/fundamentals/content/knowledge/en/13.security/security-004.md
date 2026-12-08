# Separating Data from Statements or Execution Structures

A user-entered string may be used for searching, naming files, displaying on a web page, or passing to an external program. Danger arises when the application **concatenates that string into a place another system parses as syntax**: a SQL statement, shell command, HTML, JavaScript, or search expression. At that point, data risks being interpreted as part of a command or control structure.

In the **Security** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, separating data from syntax is an essential property for keeping source code **reliable, understandable, and maintainable**. Developers must clearly identify which parts are **application-controlled structure**, which parts are **externally supplied values**, and which mechanisms keep the two in separate roles.

Practical principle:

> Let the execution engine receive command structure from the application and values through a separate data channel. When dynamic structure must be chosen, select only from predefined options.

This prevents many forms of **injection**. However, proper parameterization does not replace access control, business validation, or resource limits.

## 1. Looking from Data Source to Interpretation Point

~~~text
Source: Form, URL, JSON, CSV, DB, message
            |
            v
Java Application: read, validate, transform
            |
            v
Interpretation point: SQL, shell, HTML, JS,
                      template, XPath, regex, ...
~~~

A **data source** (*source*) is where a value enters or is retrieved into the system. A **syntax-interpreting usage point** (*sink*) is where another system can interpret characters in that value as part of a control language.

For example, a username containing an apostrophe can be completely valid data. Yet if that name is concatenated directly into SQL text, the SQL parser reads that apostrophe as a statement character. The bug occurs **at the query-assembly point**, not necessarily when the username was received.

### 1.1. Distinguishing Layers of Defense

| Mechanism | Purpose | Does Not Guarantee on Its Own |
| --- | --- | --- |
| **Validation** | Check type, value domain, length, and business rules | Does not replace parameter binding |
| **Parameterization** | Pass values separately from SQL structure or similar APIs | Does not replace record-level authorization |
| **Contextual output encoding** | Display values without turning into HTML/JS syntax | No single encoding works for every language |
| **Structural allowlist** | Restrict column names, sort directions, operation types | Does not verify the user is allowed to perform the operation |
| **Authorization** | Control who may read or modify which data | Does not fix improperly concatenated statements |

These layers **complement each other**. An email validated for proper format must still be passed as a SQL parameter. Conversely, parameterized SQL can still accidentally return records belonging to another account if access-control conditions are missing.

## 2. SQL: Separating Values from Query Structure

### 2.1. The Easy Mistake: String Concatenation

~~~java
// Do not use if username comes from outside.
String sql = "SELECT id FROM accounts WHERE username = '"
        + username + "'";
Statement statement = connection.createStatement();
ResultSet rows = statement.executeQuery(sql);
~~~

Here **username** is a comparison value, yet it is embedded directly into **SQL text**. Data containing characters meaningful to SQL syntax can alter how the query is parsed or trigger syntax errors.

Do not invent custom quote-replacing helpers or filter a few "suspicious" characters. The standard mechanism is **PreparedStatement** with **bind parameters**:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;

public final class AccountRepository {
    public List<Long> findIdsByUsername(
            Connection connection, String username)
            throws SQLException {

        String sql = """
                SELECT id FROM accounts
                WHERE username = ?
                """;
        List<Long> ids = new ArrayList<>();

        try (PreparedStatement query =
                     connection.prepareStatement(sql)) {
            query.setString(1, username);

            try (ResultSet result = query.executeQuery()) {
                while (result.next()) {
                    ids.add(result.getLong("id"));
                }
            }
        }
        return ids;
    }
}
~~~

In the example:

1. The application fixes the table, column, and comparison operator.
2. **?** marks a slot for a **value**, not a place to insert arbitrary SQL.
3. **setString(1, username)** lets the driver pass the value as data; quotes or keywords in the name do not become SQL conditions.
4. **try-with-resources** closes JDBC objects scoped to the method.
5. **Connection** is passed in by the caller, so the method does not close it. Whoever owns borrowing the connection cleans it up per contract.

The code uses a **text block**, available in Java 15 and later. Text block syntax only formats the SQL string; it **does not prevent injection on its own** if untrusted data is concatenated inside it.

JDBC provides type-appropriate bind methods such as **setString**, **setLong**, **setInt**, **setTimestamp**, and **setNull**. Never convert every input to strings and stitch them into SQL manually. Proper binding still needs validation alongside it: a negative ID or huge query limit may not be injection yet still violates the contract.

### 2.2. Dynamic Queries Do Not Mean Arbitrary Syntax

A trickier case is sorting by a user-chosen column. **PreparedStatement** generally binds **expression values**, not **?** placeholders for table names, column names, or keywords:

~~~java
// ORDER BY ? typically sorts by a constant value, not a dynamic column selection.
String sql = "SELECT id FROM orders ORDER BY ?";
~~~

Concatenating a query parameter straight into SQL is equally unsafe:

~~~java
// Risk if sortBy comes directly from HTTP:
String sql = "SELECT id FROM orders ORDER BY " + sortBy;
~~~

Map the external choice to **application-owned syntax**:

~~~java
public final class OrderSortSql {
    private OrderSortSql() {}

    public static String orderBy(String requestedField,
                                 boolean descending) {
        if (requestedField == null) {
            throw new IllegalArgumentException("Missing sort field");
        }

        String column = switch (requestedField) {
            case "createdAt" -> "created_at";
            case "totalVnd" -> "total_vnd";
            default -> throw new IllegalArgumentException(
                    "Unsupported sort field");
        };
        String direction = descending ? "DESC" : "ASC";
        return " ORDER BY " + column + " " + direction;
    }
}
~~~

When building the query:

~~~java
String sql = """
        SELECT id, total_vnd FROM orders
        WHERE customer_id = ?
        """ + OrderSortSql.orderBy(requestedField, descending);

try (PreparedStatement query = connection.prepareStatement(sql)) {
    query.setLong(1, customerId);
    // Read ResultSet inside a corresponding try-with-resources.
}
~~~

The string concatenation in the second example uses only **allowlisted constants**. The **customerId** value continues to be bound. This differs fundamentally from concatenating arbitrary user-supplied SQL fragments.

If the application uses an ORM, query builder, or native SQL, still review whether **values are genuinely bound** and **dynamic syntax components come strictly from predefined structures**. Using a framework does not automatically eliminate all injection risks.

### 2.3. LIKE: Parameter Binding and Wildcard Handling Are Separate

**%** and **_** act as wildcards in many SQL **LIKE** usages. Parameter binding stops them from becoming SQL structure, yet **does not automatically make them literal characters**.

If business logic requires matching a *literal* substring inside a field, build a pattern like this:

~~~java
public static String literalContainsPattern(String text) {
    String escaped = text
            .replace("!", "!!")
            .replace("%", "!%")
            .replace("_", "!_");
    return "%" + escaped + "%";
}
~~~

With a DBMS supporting this syntax:

~~~sql
SELECT id FROM products
WHERE name LIKE ? ESCAPE '!'
~~~

Then **bind** the result of **literalContainsPattern** to **?**. Check syntax, collation, and case-sensitivity rules of your actual DB. **ESCAPE '!'** handles LIKE semantics; it does not replace **PreparedStatement**.

## 3. OS Commands: Arguments Are Not a Shell String

An approach to avoid with user-entered filenames:

~~~java
// Unsafe: data becomes part of a shell command string.
new ProcessBuilder(
        "sh", "-c", "cat /srv/reports/" + fileName
).start();
~~~

This call explicitly asks **sh -c** to parse a command string. If **fileName** comes from outside the application, the shell may interpret its characters as syntax rather than a plain filename.

### 3.1. Prefer Dedicated APIs When Only Manipulating Data

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public static String readReport(Path path) throws IOException {
    return Files.readString(path, StandardCharsets.UTF_8);
}
~~~

**Files.readString** requires no shell. However, this snippet only removes the command-parsing boundary; it **does not yet ensure the path stays within permitted scope**. When accepting user-supplied paths, permitted directories, symlinks, and access permissions must still be controlled.

### 3.2. When Running an External Program Is Unavoidable

~~~java
public static ProcessBuilder buildExport(String customerCode) {
    if (customerCode == null
            || !customerCode.matches(
                    "[A-Za-z0-9][A-Za-z0-9_-]{0,39}")) {
        throw new IllegalArgumentException("Invalid customer code");
    }

    return new ProcessBuilder(
            "/opt/tools/export-report",
            "--customer-code",
            customerCode);
}
~~~

This example assumes **/opt/tools/export-report** is installed and trusted by the application and supports the **--customer-code** option. This is an illustrative path, not a standard Java tool.

**ProcessBuilder** takes the executable and arguments separately, so no shell is needed to parse a command string. However, the **target program** still has its own option parsing syntax. Fix the executable, allow only contract-compliant values, restrict process privileges, and control timeouts, output size, and resources.

Do not assume **Runtime.exec(String)** is always identical to **sh -c**: Java's string tokenization in that API differs from explicitly invoking a shell. The design rule is **never concatenate untrusted data into a command string for an interpreter to parse**, and prefer structured argument passing.

## 4. HTML and JavaScript: Display Content Is Not Executable Code

Suppose the application displays a greeting with the user's name:

~~~java
// Bug-prone if displayName is user-supplied.
String html = "<p>Hello, " + displayName + "</p>";
~~~

Characters in **displayName** may be treated by the browser as HTML syntax instead of text, creating **cross-site scripting (XSS)** risk. Do not handle this by deleting a few characters or applying one generic escape function everywhere.

### 4.1. Context-Appropriate Encoding

If the value is purely **text inside an HTML element**, use a contextual output-encoding library. For example, with the **OWASP Java Encoder** dependency:

~~~java
import org.owasp.encoder.Encode;

String html = "<p>Hello, "
        + Encode.forHtmlContent(displayName)
        + "</p>";
~~~

**forHtmlContent** suits HTML text content. It is **not** a universal solution for HTML attribute values, URLs, CSS, or JavaScript code. Each context has its own rules; pick the encoding API based on where data **is actually output**, not merely where it came from.

When using template engines or web frameworks, rely on **automatic contextual variable escaping**. Avoid raw-HTML output modes when users only enter plain text. In the DOM, assign **textContent** for plain text; **innerHTML** asks the browser to parse strings as HTML, posing risk when untrusted.

### 4.2. When the Application Genuinely Accepts Formatted HTML

An article editor may let users include headings, bold text, or lists. Encoding everything as plain text would break functionality, yet outputting raw HTML is unsafe.

Use a **dedicated HTML sanitizer** with an **allowlist** of permitted elements and attributes, protecting URL/attribute contexts, and test against input variants. Never build a sanitizer out of regex string replacements.

**Output encoding** and **sanitization** are two distinct tasks:

- Output encoding makes data render safely in one specific location.
- Sanitization intentionally preserves a subset of a markup language while removing disallowed structures.

A **Content Security Policy (CSP)** is a helpful defense-in-depth layer, not a replacement for contextual output encoding.

### 4.3. Build JSON with a Serializer, Not String Concatenation

~~~java
// Do not build JSON by concatenating arbitrary data:
String json = "{\"name\":\"" + displayName + "\"}";
~~~

Quotes, newlines, or backslashes in data can corrupt JSON structure. Use a trusted **JSON serializer** such as Jackson, Gson, or your framework's built-in mechanism with explicit data types. Yet valid JSON **does not automatically make it safe** when embedded directly inside a JavaScript or HTML block: protect it according to the context where it appears.

Never use user strings as **JavaScript code** or the source of an evaluated template when the feature only needs to pass a text value.

## 5. Other Interpreters: Templates, Regex, and Specialized Queries

The principle of separating data from syntax extends beyond SQL and shells:

| Usage Point | Risk If Data Becomes Syntax | Protection Direction |
| --- | --- | --- |
| SQL, JPQL, HQL, raw ORM queries | Query conditions and structure altered | Bind values; allowlist dynamic syntax parts |
| Shell or external programs | Data becomes shell syntax, flags, or control arguments | Dedicated APIs, separate arguments, verify tool contracts |
| HTML and DOM | Data becomes tags or attributes instead of text | Contextual output encoding, DOM text APIs |
| JSON or JavaScript code | Text breaks structure or becomes executable code | Serializers and explicit data boundaries |
| Template engines | User data evaluated as template expressions | Application-owned static templates; pass values as variables |
| XPath, LDAP filters, specialized filters | Data alters filter conditions | Bind APIs or language-specific escaping |
| Regular expressions | Literal string parsed as pattern, or causes resource exhaustion | Literal search APIs or Pattern.quote |
| Logs and machine-readable formats | Data injects extra lines, fields, or forged entries | Structured logging, control-character handling, length limits |

### 5.1. When You Only Want Literal Substring Search, Do Not Turn It into Regex

If a feature only needs substring matching, the direct approach is:

~~~java
boolean containsLiteral(String source, String term) {
    return source.contains(term);
}
~~~

If an API requires regex while the input must match literally, use **Pattern.quote**:

~~~java
import java.util.regex.Pattern;

boolean matchesLiteral(String source, String term) {
    return Pattern.compile(Pattern.quote(term))
            .matcher(source)
            .find();
}
~~~

Both examples assume non-null inputs. **Pattern.quote** preserves the meaning of a **literal pattern**; it is insufficient to control complexity if the application actually lets users submit **arbitrary regexes**. That case requires explicit rules on supported features, size limits, and CPU consumption.

### 5.2. Templates and Dynamic Expressions

When displaying a greeting, pass the user's name as a **data variable** into an application-managed template. Never accept a user string and compile/execute it as **template source**.

Similarly, if a UI only lets users pick from a few operations, use an **enum or list of permitted action names** instead of accepting arbitrary "executable expressions" via scripting, eval, or custom query languages.

Clarifying syntax boundaries also improves readability: during review, readers immediately see **which operation is selected** and **what is merely a value for that operation**.

## 6. Paths and URLs: Structured Data Also Carries Risk

A path or URL may not execute as code, yet it still carries **navigation semantics and access privileges**. Separating statements from data is only part of secure design.

### 6.1. Reading Files by User-Supplied Path

~~~java
// Insufficiently safe if requestedName is untrusted:
Path candidate = rootDirectory.resolve(requestedName);
String content = Files.readString(candidate);
~~~

Parent-directory traversal or absolute paths can escape the intended area. A check for an **existing file** could look like:

~~~java
Path root = rootDirectory.toRealPath();
Path candidate = root.resolve(requestedName).toRealPath();

if (!candidate.startsWith(root)) {
    throw new SecurityException("Outside permitted directory");
}

String content = Files.readString(candidate);
~~~

**toRealPath** resolves the real path, including symlinks by default. Yet between **checking** and **opening**, a race condition (*time of check to time of use*) can occur if another party can modify the directory tree. For directories concurrently manipulated by untrusted users, filesystem permissions or safer opening APIs such as **SecureDirectoryStream** (where platform-supported) are also needed.

For business resources, a better design is usually accepting a **reportId**, checking that the user may read that report, and looking up a system-controlled path. A syntactically valid filename does not prove the caller has access permission.

### 6.2. URLs and SSRF

If an application accepts a URL from a client and fetches content itself, the user can steer the **network destination**. **Server-side request forgery (SSRF)** risk is not solved simply by URL-encoding strings.

Depending on architecture, layers of defense include:

- Restricting allowed hosts, schemes, ports, and endpoints.
- Using a standard URL parser and controlling redirects.
- Controlling the actual IP address connected to, accounting for DNS changes or redirects.
- Enforcing timeouts, response size limits, and allowed response types.
- Never forwarding tokens or sensitive credentials to user-determined destinations.

**URL encoding** handles how values are represented inside a URL; it does not govern **which hosts are allowed**.

## 7. Testing: Unusual Data Must Remain Just Data

Security testing should verify at least two things:

1. **Valid but unusual values** are handled properly rather than arbitrarily rejected just for containing quotes, Unicode characters, percent signs, or newlines.
2. Input data **cannot alter execution structure**, access out-of-scope targets, or cause unintended side effects.

Do not merely throw strings with weird characters and declare the system safe. Define the **oracle** at each usage point: SQL must preserve query structure, HTML must render text, access control must block unauthorized records.

### 7.1. JDBC Integration Testing with JUnit 5

The following example uses **JUnit 5** and an **H2 in-memory** database. H2 requires a separate test dependency; the example illustrates parameter binding, not a claim across every driver and DBMS.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.Statement;
import org.junit.jupiter.api.Test;

class ParameterBindingTest {
    private int countByUsername(
            Connection connection, String input) throws Exception {
        String sql =
                "SELECT COUNT(*) FROM accounts WHERE username = ?";

        try (PreparedStatement query =
                     connection.prepareStatement(sql)) {
            query.setString(1, input);
            try (ResultSet rows = query.executeQuery()) {
                rows.next();
                return rows.getInt(1);
            }
        }
    }

    @Test
    void specialCharactersDoNotAlterSqlStructure() throws Exception {
        try (Connection connection =
                     DriverManager.getConnection("jdbc:h2:mem:")) {

            try (Statement setup = connection.createStatement()) {
                setup.execute(
                        "CREATE TABLE accounts (username VARCHAR(100))");
                setup.execute(
                        "INSERT INTO accounts (username) VALUES ('alice')");
            }

            assertEquals(1, countByUsername(connection, "alice"));
            assertEquals(0, countByUsername(
                    connection, "' OR '1'='1"));
            assertEquals(0, countByUsername(
                    connection, "O'Brian"));
        }
    }
}
~~~

The unusual strings in the test are **search values**, not requests to execute another SQL condition. For values absent from test data, the expected count is **0 records**. Testing catches implementation changes where values stop being properly bound.

Creating a table and inserting sample data using fixed SQL in test setup does not carry the same risk as concatenating untrusted strings into application queries. Even when this test passes, the application still needs checks on remaining queries, authorization, and production deployment configuration.

### 7.2. Testing Structural Allowlists

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class OrderSortSqlTest {
    @Test
    void mapsKnownChoicesToOwnedSql() {
        assertEquals(" ORDER BY created_at DESC",
                OrderSortSql.orderBy("createdAt", true));
        assertEquals(" ORDER BY total_vnd ASC",
                OrderSortSql.orderBy("totalVnd", false));
    }

    @Test
    void rejectsUnknownStructure() {
        assertThrows(IllegalArgumentException.class,
                () -> OrderSortSql.orderBy(
                        "arbitraryExpression", true));
    }

    @Test
    void rejectsMissingSortField() {
        assertThrows(IllegalArgumentException.class,
                () -> OrderSortSql.orderBy(null, false));
    }
}
~~~

This test does not hit a DB, yet proves non-allowlisted choices do not become SQL fragments from arbitrary input. Integration testing is still needed to confirm the complete query returns right data and enforces permissions.

### 7.3. Edge-Case Data Matrix

| Usage Point | Inputs to Try | Evidence to Look For |
| --- | --- | --- |
| Parameterized SQL | Names with quotes, spaces, Unicode | Quotes stay inside value, opening no extra condition |
| LIKE | Keywords with **%**, **_**, escape chars | Literal match vs. wildcard per contract |
| ORDER BY column/direction | Valid choices, unknown values, null | Produces only allowlisted syntax |
| External program args | Special chars, long strings, flag-like values | Data adds no extra commands or switches execution mode |
| HTML content | Angle brackets, quotes, tag-like strings | Displayed as text, produces no unintended DOM nodes |
| Templates | Content resembling template expressions | Passed as value, not evaluated as expression |
| File paths | Traversal segments, symlinks, duplicate names | Never reads outside permitted directory and privileges |
| URLs | Non-allowlisted hosts, redirects, internal network targets | Client does not connect to forbidden endpoints |
| Multi-line data | Newlines or control chars in logs | Does not spoof log records or leak sensitive data |
| Authorized API | Record ID belonging to another user | Denied even when SQL is safely parameterized |

Note that **data with special characters is not invalid by default**. A person's name with an apostrophe or Vietnamese accents can be completely valid. Test suites must distinguish business format errors from data becoming execution structure.

## 8. How to Review Data Flow Paths

When reviewing an API, trace in order:

1. **Identify sources:** Does the value arrive from query parameters, HTTP body, headers, cookies, DB, files, or messages?
2. **Track transformations:** Is it trimmed, decoded, normalized, concatenated, serialized, cached, or passed through helpers?
3. **Identify interpretation points:** SQL, shell, HTML, templates, regex, file paths, or URLs?
4. **Point out trusted syntax:** Fixed SQL, fixed executables, application-owned templates, or allowlisted sort fields.
5. **Verify value channels:** SQL binding, separate ProcessBuilder arguments, DOM text APIs, serializers, or contextual encoders?
6. **Isolate dynamic structure:** If column names or actions can be chosen, is data mapped to predefined options?
7. **Control permissions:** Is the caller allowed to read that record, open that file, or access that endpoint?
8. **Test unusual cases:** Do quotes, Unicode, special characters, or out-of-scope paths produce right outcomes?
9. **Error handling:** Do messages avoid leaking sensitive details? Do logs avoid tokens/passwords? Are resources released?

A reviewable design often clearly lays out its branches:

~~~text
HTTP request
      |
      v
Parse and validate contract
      |
      +--> Filter values -------> PreparedStatement bind
      |
      +--> Sort selection ------> enum / allowlist -> fixed SQL
      |
      +--> Display text --------> output encoding / textContent
      |
      +--> Report code ---------> permission check -> path lookup
~~~

Each branch uses input data yet goes to a different **point of use**, requiring an appropriate protection mechanism. A single **sanitizeInput** function shared across all branches hides contextual differences, hurts readability, and invites mistakes when features grow.

## 9. Common Misconceptions

**"Input was validated, so concatenating into SQL is fine."** Validation verifies business validity, not syntax boundaries. Values should still be bound.

**"Just escape single quotes."** SQL, shells, HTML, JavaScript, and other languages have different syntax rules. Do not invent a one-size-fits-all escaper.

**"PreparedStatement handles table names and ORDER BY too."** Parameter binding is for values; dynamic column names, table names, and keywords require structural allowlists.

**"Using an ORM means no injection."** Raw queries or string-concatenated SQL fragments inside an ORM can still be misparsed.

**"ProcessBuilder automatically prevents all command injection."** Separate arguments prevent many shell issues, yet the executable and target program's option parser still need control.

**"One HTML encode function covers everything."** HTML text content, attributes, URLs, and JavaScript have different contexts; using the wrong one can be unsafe.

**"URL is encoded, so connecting anywhere is safe."** SSRF concerns permitted network destinations, not just URL string encoding.

**"Query has no injection, so the user is allowed to see results."** Authorization must still protect individual data and actions.

## 10. Practical Scenario

An order-export API receives:

~~~text
GET /orders/export
  ?customerId=...
  &search=...
  &sortBy=...
  &direction=...
  &format=...
~~~

An initial implementation does:

~~~java
String sql = "SELECT * FROM orders WHERE customer_id = "
        + customerId
        + " AND note LIKE '%" + search + "%'"
        + " ORDER BY " + sortBy + " " + direction;

String command = "export-tool --format " + format;
// Then executes command via shell to generate the file.
~~~

Analyze:

1. Which inputs enter **SQL syntax**, and which enter **shell syntax**?
2. How should **customerId** and **search** be passed to a PreparedStatement?
3. Why must **sortBy** and **direction** be mapped through an allowlist rather than used directly?
4. If only **CSV** and **JSON** exports are supported, how should the API represent **format** to avoid arbitrary command syntax?
5. If generating export files asynchronously, who owns temporary files, when are they deleted, and how do you prevent reading outside the directory?
6. If a user tries picking a **customerId** belonging to another account, does SQL parameterization alone block unauthorized access?
7. Which test cases are needed for special characters, access permissions, invalid sort fields, and exported files?

**Reference hints:** **customerId** and the **search** pattern must be bound; for literal matching, escape wildcards per LIKE rules as well. **sortBy**, **direction**, and **format** should be mapped from finite choices to application-owned codes or structures. CSV/JSON generation libraries can be used instead of invoking a shell. **CustomerId** requires independent access-control checks. Temporary files need proper lifecycles and path-containment enforcement. Tests must prove data neither alters statement structure nor bypasses permissions, and exports adhere to contract.

## 11. Key Takeaways

- **Injection** occurs when untrusted data is interpreted as part of a statement or control structure.
- For SQL, use **bind parameters** for values; for dynamic syntax parts, map choices via an **allowlist** to application-owned constants.
- For OS operations, prefer **dedicated APIs or separate arguments**, avoiding concatenating data into shell strings.
- For web output, use **serializers, contextual output encoding, and text-only DOM APIs**; never apply one escaper to every context.
- Even after separating data from syntax, always check **access permissions, file paths, network destinations, error handling, and edge cases**.
