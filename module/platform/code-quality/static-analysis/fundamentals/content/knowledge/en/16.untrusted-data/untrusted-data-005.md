# The Role of Library Models in Identifying Data Flows

## 1. Why Can Reading Application Code Alone Still Miss Dangerous Data Flows?

Suppose a Java service receives a username from HTTP, normalizes the string via a utility library, and sends it to a database. The business code might be only a few lines:

```java
String name = request.getParameter("name");
String normalized = TextUtils.normalize(name);
repository.searchByName(normalized);
```

To decide whether an **SQL injection** risk exists, a static analysis tool must answer several questions beyond these three lines: does `request.getParameter` obtain data from an untrusted source? Does `TextUtils.normalize` preserve controllability of the data or process it with an appropriate safety measure? Does `repository.searchByName` build a concatenated SQL statement or use `PreparedStatement` with parameterization? If library code is missing from analysis scope, tracing call syntax alone will not suffice.

A **library model** is how an analyzer describes the **essential semantics of an API** without having to traverse its full execution body every time. In untrusted-data analysis (*taint analysis*), a model can specify whether an API is a **source**, **sink**, **propagator**, **sanitizer**, or **validator/guard**. Different tools use summaries, rules, metadata, or framework models to express these facts.

This lesson belongs to the **Untrusted Data** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module. The focus is understanding static analysis principles for **Java source code and bytecode**, connecting CFGs, data flow, abstract interpretation, and interprocedural analysis with reading security alerts, identifying false positives, and integrating tools into the IDE, build, and CI.

**After this lesson, you will be able to:** explain the role of each kind of library model, trace a value across multiple Java APIs, recognize the risks of missing or inaccurate models, distinguish validators from sanitizers by **usage context**, and propose an alert-verification workflow rather than blindly trusting scan results.

> Snippets using servlets, JDBC, or application libraries are **teaching examples**; when running them, provide the corresponding dependencies and environment. Illustrative rules and summaries in this lesson are not necessarily configuration syntax for any specific product.

## 2. First, Understand What "Tainted" Means

In **taint analysis**, a tool attaches a state to data describing its **level of trust for a specific kind of use**. For example, a value received from an HTTP form may be externally controlled; if concatenated directly into SQL text and executed, the code can create an injection risk.

Taint **does not mean the data is definitely malicious**. An ordinary username is also marked tainted if it can come from a user. Taint means: "The analyzer does not yet have sufficiently strong evidence to consider the data safe for the sink under evaluation."

### 2.1. Source, Propagation, and Sink

A simple flow:

```text
HTTP request parameter                  Source: Untrusted
      |
      v
String.trim() / String.toLowerCase()     Propagator: still Untrusted
      |
      v
StringBuilder.append()                   Propagator: result depends on input
      |
      v
Statement.executeQuery(sql)              Sink: dynamic SQL syntax
```

When a source → sink path is **feasible** and lacks appropriate protection for the sink, the tool can emit an alert. Many analyzers also inspect **path conditions**, calling context, argument values, and effects of intermediate calls to reduce false alerts.

### 2.2. Abstract States: A Minimal Model

For study, we can use a simple label set:

| Label | Interpretation | Key reminder |
| --- | --- | --- |
| `Untrusted` | Data may be externally controlled or depend on such data. | Not proof of exploitation. |
| `CleanFor(SQL_VALUE)` | Data has been processed by a suitable mechanism **when used as an SQL value**. | Not automatically safe for HTML, shell, URLs, or file paths. |
| `Unknown` | Insufficient info about origin, library effects, or branches. | Handling depends on the analyzer's conservatism policy. |

In practice, the abstract domain may store **sets of taint kinds**, origins, propagation paths, applied sanitizers, branch conditions, and certainty levels. Never interpret a global `Clean` label as sufficient for every sink. For instance, **HTML escaping** and **SQL parameterization** solve completely different contextual problems.

### 2.3. Data Flow Differs from Control Flow

A CFG shows which **edges the program can take**; data flow shows **which value's information flows where**. Two paths may involve the same sink while only one carries data from a source:

```java
static String chooseName(boolean useInput, String userInput) {
    return useInput ? userInput : "anonymous";
}
```

In a path-sensitive analysis, the `useInput == false` path returns the constant `"anonymous"`, whereas `useInput == true` returns a value depending on `userInput`. After a join, a simple analysis may mark **the result as potentially tainted**, matching the question "does a path carrying untrusted input exist?". To substantiate an alert at a sink, one must also inspect whether **that path can simultaneously reach the sink**.

## 3. What Information Does a Library Model Actually Provide?

| Model role | Typical API/scenario | Information the analyzer needs | Risk if missing or wrong |
| --- | --- | --- | --- |
| **Source** | HTTP parameters, message contents, external data | Which values start marked untrusted? | Unmarked source → dangerous flows missed. |
| **Propagator** | `String.trim`, `StringBuilder.append`, `Map.put/get` | From which argument/field does taint flow to which return/heap? | Taint lost or spread too broadly. |
| **Sink** | Dynamic SQL, shell commands, HTML output, sensitive file access | Which position/parameter is sensitive to which kind of data? | Missing sink → missed bugs; overly broad sink → false alerts. |
| **Sanitizer/neutralizer** | SQL parameterization, context-appropriate output encoding | How is a **specific risk category** neutralized? | Over-trusting wrong sanitizer → missed bugs; missing valid defense → over-reporting. |
| **Validator/guard** | Allowlist checks, enum values, domain constraints | Which branch/condition narrows the input set? | Ignoring valid guard → false positive; over-trusting guard → false negative. |
| **Effects/summary** | Native libraries, `Map`-mutating methods, callbacks, parsing | Heap reads/writes, aliases, exceptions, returns, callbacks | Modeling a call as a no-op can drop real flows. |

Category names vary across tools. One API can simultaneously **propagate taint**, **produce new data**, or act as a **sink for multiple risk groups**. A good model specifies **which argument, which data type, which conditions, and which result**, rather than vaguely tagging an entire method.

### 3.1. The Same API Can Have Different Roles Depending on the Goal

For instance, `System.getenv("CONFIG_PATH")` supplies data from the **process environment**; under some threat models, this value may be externally modifiable and treated as tainted. In tightly locked deployment environments, an analyzer might make another assumption. Whether `System.getenv` is a **source** is not an immutable truth of the API; it depends on the **trust boundaries** defined for the application and the vulnerability class under inspection.

Similarly, `Connection.prepareStatement(sql)` helps **parameterize values** when SQL uses placeholders, yet its `sql` argument still holds the **SQL statement structure**. If that structure was concatenated directly from untrusted input, calling `prepareStatement` **does not automatically make the SQL safe**.

### 3.2. A Model Is a Behavioral Contract, Not the Library Itself

A summary might state "the return value of `trim()` depends on the receiver's data" or "the first parameter of `executeQuery(String)` is interpreted as SQL text." The analyzer applies the summary at call sites even without library source code. This saves time and handles native APIs or code too complex to analyze fully.

However, if signatures, overloads, API contracts, or implementation behavior change, **an old summary can become wrong**. Soundness of conclusions depends on **model alignment with the library version**, not merely the existence of a model.

## 4. Why Isn't Reading Library Bytecode Enough?

An analyzer may read both application source and JAR classfiles on the classpath. That helps, yet does not eliminate the need for library models:

1. **Complexity:** a small application method may call hundreds of library methods; analyzing every detail inflates CFGs, call graphs, and solver cost.
2. **Missing Java bodies:** JNI/native code, foreign code, or system-call APIs may expose only method signatures.
3. **Inversion of control in frameworks:** callback/controller code may be invoked via reflection, proxies, or containers rather than direct call edges in source.
4. **External semantics:** APIs querying databases, networks, or filesystems exchange data with external systems that Java bytecode does not fully describe.
5. **Security specificity:** reading `StringBuilder.append`'s body shows how strings concatenate, yet calling `executeQuery` an *SQL injection sink* requires **security knowledge** about SQL syntax and untrusted data.

```mermaid
flowchart TD
    A["Application Java code"] --> B["Data-flow analysis"]
    L["Library + framework API models"] --> B
    C["Classpath, bytecode, call graph"] --> B
    B --> D["Taint from sources via returns/heap"]
    D --> E{"Does sink receive dangerous data?"}
    E -- "Yes, feasible path" --> F["Alert needing verification"]
    E -- "No / protected" --> G["No alert for that path"]
    E -- "Insufficient info" --> H["UNKNOWN or conservative analysis"]
```

Models **must not be replaced by convenient unfounded assumptions** like "every library method returns clean strings." They must reflect actual behavior or record what remains unknown.

## 5. Propagators: Why Does Untrusted Data Persist After Transformation?

A common beginner mistake in taint analysis is treating every "normalize" or "encode" method as a sanitizer. In reality, many APIs merely **transform the representation** of data; users can still control most of its content afterward.

### 5.1. Immutable Strings and Common Transformations

```java
import java.util.Locale;

static String normalize(String raw) {
    if (raw == null) return "";
    return raw.trim().toLowerCase(Locale.ROOT);
}
```

If `raw` is an untrusted source, the results of `trim()` and `toLowerCase(...)` still **depend on `raw`**. They do not guarantee safety when concatenated into SQL, shell commands, HTML, or paths. An appropriate model can express:

```text
taint(receiver of String.trim) -> taint(return)
taint(receiver of String.toLowerCase) -> taint(return)
```

This does not mean the two transforms are useless: they can serve business normalization. Yet **normalization** differs from **neutralizing risk for a specific sink**.

### 5.2. String Concatenation and `StringBuilder` Need Object-Effect Modeling

```java
static String buildSqlFragment(String userName) {
    StringBuilder builder = new StringBuilder();
    builder.append("name = '");
    builder.append(userName);
    builder.append("'");
    return builder.toString();
}
```

If `userName = Untrusted`, `builder.append(userName)` makes **the contents of the `builder` object** depend on untrusted data. `toString()` returns a string depending on those contents. The taint model must track **flow through heap state**:

```text
userName : Untrusted
append(userName) : taint content of builder
builder.toString() : return receives taint from builder
```

If a model looks only for a direct relation from argument to **`append`'s own return** without updating `builder`'s state, the analyzer can lose track. Conversely, marking every `StringBuilder` in the program tainted after one unrelated call causes over-reporting. In Java, `append` usually returns the builder itself to support *fluent API* chaining, so the model must account for **receiver, return alias, and internal object contents**.

### 5.3. `Map`, `List`, and Taint-Holding Data Structures

```java
import java.util.HashMap;
import java.util.Map;

static String throughMap(String userInput) {
    Map<String, String> values = new HashMap<>();
    values.put("user", userInput);
    return values.get("user");
}
```

The real flow goes from `userInput` through **the value stored in `Map`** to the `get` result. A model must understand that `put` modifies container contents and `get` reads them. With a constant key `"user"`, a sufficiently precise analysis can match the `put/get` pair accurately.

In frameworks, data also commonly flows through DTOs, JSON trees, `Optional`, collections, `Stream`, or custom wrappers. Looking only at local assignments misses flows through **fields, arrays, callbacks, and collections**. A simple model may taint the **entire container** if one element is tainted; this is usually conservative, yet risks false alerts when reading an unrelated key/element.

Example illustrating precision loss:

```java
Map<String, String> values = new HashMap<>();
values.put("name", userInput);         // possibly tainted
values.put("role", "viewer");          // trusted constant in example
String role = values.get("role");      // actually "viewer"
```

A **key-insensitive** model tainting the entire `Map` after `put("name", userInput)` may claim `role` is also tainted. A **key-aware** model avoids the false alert in this exact case. This is a trade-off between **precision** and analysis cost.

### 5.4. Parser Outputs Can Still Depend on Input

```java
static int parseNumber(String userInput) {
    return Integer.parseInt(userInput);
}
```

`Integer.parseInt` checks a numeric format according to parsing rules; if it returns normally, the result has type `int`. That can **eliminate certain SQL character-based injections when properly used as a numeric value**, yet does not prove the value lies within business-permitted bounds (e.g., `1 <= id <= 1000`) or that the user has permission to access the referenced resource.

An analyzer can model **by risk category**: after parsing to an integer, the original string's SQL characters are absent from `int`; yet the numeric value remains **externally determined input**. For *authorization* checks or business logic, the "untrusted origin" status can still be useful. Do not use a single generic `Clean` label to wipe out all taint kinds.

## 6. Source: Which APIs Bring External Data Into the Program?

A **source model** marks where untrusted data **begins** within the analyzed code scope. Common groups:

| Potential source | Java API / scenario | Assumption notes |
| --- | --- | --- |
| HTTP query/form/header | `HttpServletRequest.getParameter`, `getHeader` | Servlet API is a dependency/framework, not core JDK. |
| HTTP body or JSON | Parsers reading `InputStream`, framework-bound DTOs | Parsers transform structure without validating field trustworthiness. |
| Message queue / event | Callbacks receiving broker payloads | Entry points and sources must be configured in handlers. |
| Socket/network | `Socket.getInputStream`, HTTP client APIs | Bytes are external data; trust depends on endpoint and threat model. |
| File | `Files.readString`, `Files.readAllBytes` | Not every file is adversary-controlled. |
| Environment and CLI args | `System.getenv`, `main(String[] args)` | Trust level depends on deployment and argument passing. |
| Database | Fields retrieved from `ResultSet` | Stored data may originate from prior user input (*second-order injection*). |

### 6.1. Framework Models Must Understand Entry Points and Parameter Binding

Jakarta Servlet example (requires matching dependency):

```java
import jakarta.servlet.http.HttpServletRequest;

static String readName(HttpServletRequest request) {
    return request.getParameter("name");
}
```

If the threat model treats HTTP parameters as client-controlled, the model marks **the return of `getParameter`** as a source. When a framework automatically binds a request body into a DTO, sources may sit on **fields of the bound object**, with no explicit `getParameter` call in the controller. The analyzer must understand the *framework lifecycle* or be configured appropriately to place sources accurately.

**Do not infer** that every `String` object is untrusted or that every `request.getParameter` always carries malicious data. We are identifying data paths **that can be influenced externally**, not predicting individual request intent.

### 6.2. Indirect Sources: Store First, Use Later

```text
HTTP input (day 1)
  -> saved to database
  -> next day service reads ResultSet
  -> constructs dynamic SQL / HTML / OS command
```

If sources are marked only at the current HTTP controller, the analyzer can miss **stored untrusted data**. A rule may need to mark specific database fields as sources, or model cross-process storage paths when sufficient information exists. However, marking all database data dangerous for every sink can generate many false positives. Decide based on **trust boundaries, data provenance, and security requirements**.

## 7. Sink: Why Must Models Know *Which Parameter* Is Dangerous?

A **sink** is a usage point where **untrusted data can cause harm** if improperly handled. A sink model must specify **API, overload, parameter position, and vulnerability class**, rather than relying only on method name.

| Risk category | Illustrative usage point | Dangerous mechanism to evaluate |
| --- | --- | --- |
| SQL injection | `Statement.executeQuery(String sql)` | SQL string built from untrusted data alters query syntax. |
| Command injection | Command string passed to shell like `sh -c` or `cmd /c` | Input enters the **shell's command language**. |
| Path traversal | File path built from input and passed to file API | Input can access outside permitted boundaries. |
| XSS | User value inserted into HTML/JavaScript in response | Output can be interpreted as code by browsers. |
| SSRF | URL/host target chosen by input, then server sends request | Server can connect to unauthorized resources. |
| Log injection | External content placed into logs without format controls | Can forge lines or corrupt log formatting depending on system. |

Not every API in the table is **always** dangerous. `Files.readString(path)` can be completely valid with a safe path; `HttpClient.send` can be safe with a fixed URL; `Statement.executeQuery` poses no injection risk if the query is a trusted constant. Alerts require a **source–propagation–sink path**, feasibility conditions, and application context.

### 7.1. Distinguishing Overloads and Argument Positions

A model describing `java.sql.Statement.executeQuery(String sql)` must flag **the `sql` argument** as SQL text to check, whereas `PreparedStatement.executeQuery()` executes an already-prepared statement and takes no SQL string at the call site. Treating every `executeQuery` identically by short name causes confusion.

Similarly, `ProcessBuilder` accepts a list of **process arguments**, differing from handing one string to a **shell interpreter**. Do not conclude that every `ProcessBuilder` call containing external data is shell-style command injection; examine whether `sh -c`/`cmd /c` is used, what the actual command is, and how parameters are selected. Data controlling the **executable name** can still pose other risks if users may choose which program runs.

### 7.2. Code Safe for One Property Is Not Necessarily Safe for Another

```java
String original = request.getParameter("name");
String encoded = java.net.URLEncoder.encode(original, java.nio.charset.StandardCharsets.UTF_8);
```

`URLEncoder` encodes data per URL form conventions (`application/x-www-form-urlencoded`), **not as an SQL sanitizer**. If `encoded` is concatenated into SQL, you cannot cite the name "encode" to claim SQL injection protection. Similarly, Base64, JSON serialization, or hashes/signatures **are not automatically safe handling for every sink**.

In the snippet above, `request` represents a servlet object provided by the environment; standalone, the snippet omits enclosing class/method declarations and must be placed in a valid Java context to run.

## 8. Central Example: JDBC Modeling Decides the SQL Injection Alert

### 8.1. Sink Receiving Directly Concatenated SQL String

```java
import java.sql.SQLException;
import java.sql.Statement;

static void unsafeFind(Statement statement, String userInput)
        throws SQLException {
    String sql = "SELECT id FROM users WHERE name = '" + userInput + "'";
    statement.executeQuery(sql);
}
```

Suppose `userInput` is an untrusted source and `statement` is non-null. Path:

```text
userInput [Untrusted]
   -> String concatenation [propagates]
   -> sql [Untrusted SQL text]
   -> Statement.executeQuery(sql) [SQL sink]
```

Because the user can affect **the executed SQL text structure**, the model should detect SQL injection risk when this path can run. The tool does not need a concrete exploit payload to raise a **potential warning**; declaring a verified real-world vulnerability requires checking driver semantics, environment, and supporting evidence.

### 8.2. Using `PreparedStatement` to Parameterize *Values*

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

static void safeFind(Connection connection, String userInput)
        throws SQLException {
    String sql = "SELECT id FROM users WHERE name = ?";
    try (PreparedStatement query = connection.prepareStatement(sql)) {
        query.setString(1, userInput);
        try (ResultSet rows = query.executeQuery()) {
            while (rows.next()) {
                System.out.println(rows.getLong("id"));
            }
        }
    }
}
```

Here the SQL structure is fixed in constant `sql`, while `userInput` is placed **at the parameter value position** via `setString(1, userInput)`. For **SQL injection through that value**, JDBC parameterization is the appropriate mechanism. An SQL-aware model should not warn solely because `setString` receives tainted data; that flow is **handled in a parameterized context**, not concatenated into SQL syntax.

**Distinguish two crucial arguments:**

```text
connection.prepareStatement(sqlText)  // sqlText: SQL structure
query.setString(1, userInput)         // userInput: parameter value
query.executeQuery()                  // runs prepared SQL
```

A model marking `setString` as an "SQL injection sink" for all external data creates **false positives**. A model marking `prepareStatement` as a "sanitizer for all input strings" is also wrong: `sqlText` itself can still be user-controlled.

### 8.3. `PreparedStatement` Does Not Protect SQL Concatenated Earlier

```java
static void unsafeOrder(Connection connection, String requestedColumn)
        throws SQLException {
    String sql = "SELECT id, name FROM users ORDER BY " + requestedColumn;
    try (PreparedStatement query = connection.prepareStatement(sql);
         ResultSet rows = query.executeQuery()) {
        while (rows.next()) {
            System.out.println(rows.getString("name"));
        }
    }
}
```

In this example, `requestedColumn` is concatenated **directly into SQL structure** before `prepareStatement`. Standard `?` placeholders are for **values**, not directly for substituting **column names or SQL keywords**. For a finite column list, one mitigation maps input to **permitted constant identifiers**:

```java
static String allowedSortColumn(String requested) {
    if ("name".equals(requested)) return "name";
    if ("id".equals(requested)) return "id";
    throw new IllegalArgumentException("Unsupported sort column");
}

static void safeOrder(Connection connection, String requestedColumn)
        throws SQLException {
    String column = allowedSortColumn(requestedColumn);
    String sql = "SELECT id, name FROM users ORDER BY " + column;
    try (PreparedStatement query = connection.prepareStatement(sql);
         ResultSet rows = query.executeQuery()) {
        while (rows.next()) {
            System.out.println(rows.getString("name"));
        }
    }
}
```

Along normal return paths of `allowedSortColumn`, `column` can only be one of two **internal constants**, never an arbitrary user-supplied string. A path-sensitive analyzer that understands guards/allowlists can verify this. Do not replace it with an overly broad regex accepting any "column-like" string and assume it is safe unless proven to restrict strictly to application-permitted identifiers.

## 9. A Sanitizer Is Not a Universal `Clean` Stamp for Every Purpose

The term **sanitizer** commonly refers to a step that reduces or eliminates a class of risk as data reaches **the right target context**. Distinguish:

- **Contextual neutralization/encoding:** converts data into a form that the target context treats as **data**, not control syntax.
- **Parameterization:** separates command structure from data values, such as `PreparedStatement`.
- **Allowlist validation:** accepts only values or structures in an approved set, potentially mapping them to internal constants.
- **Normalization:** standardizes format; useful for consistent checks, yet **not itself a sanitizer**.

| Measure | Can be valid for | Must not be inferred |
| --- | --- | --- |
| JDBC parameterization | SQL injection via **parameter values**. | Previously concatenated SQL text, access permissions, or business logic are safe. |
| HTML escaping suited to HTML text context | Preventing data from being interpreted as markup in **HTML text positions**. | Automatically valid for JavaScript strings, CSS, URLs, or HTML attributes without a model matching that context. |
| URL form encoding | Representing data in `application/x-www-form-urlencoded`. | Eliminating SQL injection, SSRF, or all malicious paths. |
| `Integer.parseInt` | Converting strings to integers or throwing on invalid format. | The integer lies within authorized business bounds/state. |
| Constant-mapping allowlist | Small output value set defined by the application. | Every subsequent step is safe when using the constant in another context. |
| `Path.normalize()` | Normalizing syntactic path components like `.` and `..`. | Proving by itself that the path does not escape the root directory, especially with symlinks or races. |

### 9.1. Why Are `trim`, `replace`, or Base64 Not General Sanitizers?

```java
import java.nio.charset.StandardCharsets;
import java.util.Base64;

static String encode(String input) {
    return Base64.getEncoder().encodeToString(
            input.getBytes(StandardCharsets.UTF_8));
}
```

`encode` merely changes data representation. If another part of the application or a library **decodes** the string and passes the result to a sensitive sink, the input's influence can reappear. Likewise, `String.replace` on a few characters cannot form a **universal** neutralizer when each context interprets syntax differently.

In particular, never recommend manual quote replacement as a general SQL solution; manual escaping depends on database, driver, charset, and syntax, and is far more error-prone than **parameterization** when passing values.

### 9.2. Validation Must Bind to the Success Path, Not Just Function Name

```java
static String limitedRole(String input) {
    if ("viewer".equals(input)) return "viewer";
    if ("editor".equals(input)) return "editor";
    throw new IllegalArgumentException("Unknown role");
}
```

On every **normal return path**, the result can only be `"viewer"` or `"editor"`. A model can express that postcondition; it need not claim all of `input` is always trusted. When `input` is invalid, the method throws an exception—a failure edge that must exist in the CFG.

Compare:

```java
static String passThrough(String input) {
    if (input == null) throw new IllegalArgumentException("missing");
    return input;
}
```

`passThrough` guarantees **non-`null`** on the normal return path, yet does not neutralize SQL injection, XSS, or SSRF. A taint model treating `Objects.requireNonNull` or an `input != null` guard as a *generic sanitizer* risks missing security flaws.

### 9.3. Path Traversal: Normalization Is Not Enough

A path-traversal detector generally cares about **which file can be opened** from input. `Path.normalize()` processes only syntactic components; it **does not automatically block** absolute inputs, traversal after resolution, or following symbolic links.

```java
import java.nio.file.Path;

static Path candidate(Path base, String requested) {
    return base.resolve(requested).normalize();
}
```

The snippet above is **not** a proof that the result remains inside `base`. A safe design must verify appropriate conditions on the **resolved/canonicalized path per the threat model**, access permissions, symbolic links, and the possibility of paths changing between check and open. Specific defenses depend on OS and access policy; thus `normalize()` cannot be tagged a full sanitizer by API name alone.

## 10. Library Summaries Must Describe Where Flow Goes From and To

An **accurate summary** for taint is more than a `thisMethodIsTainted` flag. It should describe the relevant **data locations (*access paths*)**: receiver, parameters, return, collection elements, heap fields, or objects that may be mutated.

### 10.1. A Conceptual Summary Language

```text
# PSEUDO-MODEL; NOT actual config for any specific product.

model java.lang.String.trim():
    return.taint <- receiver.taint

model java.lang.StringBuilder.append(java.lang.String value):
    receiver.content.taint <- receiver.content.taint UNION value.taint
    return.alias <- receiver

model java.lang.StringBuilder.toString():
    return.taint <- receiver.content.taint

model java.util.Map.put(key, value):
    receiver.entries[key].taint <- value.taint

model java.util.Map.get(key):
    return.taint <- receiver.entries[key].taint

model java.sql.Statement.executeQuery(java.lang.String sql):
    sink(category = SQL_INJECTION, argument = sql)
```

Paths like `entries[key]` are **analysis concepts**, not public Java fields on `Map`. Real analyzers may use key-sensitive heap abstractions or merge elements when info is scarce. `UNION` symbolizes **joining taint labels**, not necessarily runtime syntax or operations.

### 10.2. Distinguish Return, Receiver, and Pass-by-Reference Parameters

Java passes **the value of object references** into methods (*pass-by-value*), yet methods can mutate the state of the receiver or passed objects. For example, `builder.append(input)` **need not return a new string** to propagate taint; it modifies the builder's contents. A model tracking only `return` misses propagation via **side effects**.

Conversely, an API like `String.trim()` returns a `String` and does not mutate the original `String` object, because `String` is immutable. Modeling both APIs as mutating their receivers sacrifices precision.

### 10.3. Data Flow Across Multiple Object Levels and Aliases

```java
class Payload {
    String value;
}

static void update(Payload target, String input) {
    target.value = input;
}

static String later(Payload target) {
    return target.value;
}
```

When calling `update(payload, userInput)` and later `later(payload)`, data flows through **the object's `value` field**. If two references point to the same `Payload`, **aliasing** must be considered. A model or summary missing mutated fields can lose the source; one assuming every field is mutated can raise false alerts on completely unrelated fields.

### 10.4. Exceptional Control Flow and Conditional Summaries

A parser can **return a value** on the success path or **throw an exception** on the failure path. For example, `Integer.parseInt` can throw `NumberFormatException` if the string is not a valid integer. A model stating "output is always a valid integer" holds only **if the call completes normally**; it does not let the tool skip `catch` blocks or assume input was validated beforehand.

Summaries may need to state **preconditions, postconditions, exceptions, heap effects, callbacks, and taint kinds**. For native code and libraries without bodies, recording an **unknown effect** is usually safer than fabricating a `no side effects` assumption.

## 11. Tracing Flow Across Multiple Libraries and Methods

In real projects, source and sink can be separated by many layers: controller receives request, service normalizes, repository builds query, driver executes. At every API crossing, the analyzer needs a **valid data-flow edge**. Missing just one critical edge can make a taint path vanish from reports.

### 11.1. Java Example Using a Chain of Wrappers

```java
import java.sql.SQLException;
import java.sql.Statement;
import java.util.HashMap;
import java.util.Locale;
import java.util.Map;

class UserSearch {
    static String normalizeName(String name) {
        return name.trim().toLowerCase(Locale.ROOT);
    }

    static String passThroughMap(String input) {
        Map<String, String> values = new HashMap<>();
        values.put("searchName", normalizeName(input));
        return values.get("searchName");
    }

    static void find(Statement statement, String userInput)
            throws SQLException {
        String normalized = passThroughMap(userInput);
        StringBuilder sql = new StringBuilder(
                "SELECT id FROM users WHERE name = '");
        sql.append(normalized).append("'");
        statement.executeQuery(sql.toString());
    }
}
```

Suppose `userInput` is passed from an external source. Taint path:

```mermaid
flowchart TD
    A["userInput: Untrusted source"] --> B["normalizeName: trim + lowerCase"]
    B --> C["Map.put(searchName, value)"]
    C --> D["Map.get(searchName)"]
    D --> E["StringBuilder.append(normalized)"]
    E --> F["StringBuilder.toString(): SQL text"]
    F --> G["Statement.executeQuery: SQL sink"]
```

To detect this SQL injection risk, the tool must understand at least:

- `trim()` and `toLowerCase()` **preserve data dependence** from receiver to return.
- `Map.put`/`get` transfers values through container contents and relevant keys.
- `StringBuilder.append` mutates the builder, and `toString` retrieves the updated contents.
- Interprocedural calls `find` → `passThroughMap` → `normalizeName` pass parameters/returns properly.
- `Statement.executeQuery(String)` consumes **SQL text potentially influenced by external data**.

Missing any key model can break the **source–sink connection**. If a tool has only basic taint tracking for local variable assignments, it may miss many steps hidden inside libraries even though the real runtime flow exists.

### 11.2. Interprocedural Summaries and Call Graphs

An analyzer can inspect `normalizeName`'s body and synthesize a summary like:

```text
normalizeName(name): return depends on taint(name)
passThroughMap(input): return depends on taint(input)
find(statement, userInput): may transfer taint(userInput) to SQL sink
```

When `find` is called from a controller, the analyzer can apply the summary rather than re-inlining each method and every `HashMap` operation repeatedly. With **recursion, interface dispatch, callbacks, reflection, or dynamic class loading**, precision also depends on **whether the call graph includes actual targets**.

### 11.3. Reflection and Native Code Can Cause Missing Path Segments

```java
Class<?> type = Class.forName(handlerClassName);
Object handler = type.getDeclaredConstructor().newInstance();
type.getMethod("handle", String.class).invoke(handler, userInput);
```

Here `Method.invoke` is in Java, yet the `handle` body is selected **at runtime**. If the analyzer sees only `java.lang.reflect.Method.invoke` without knowing the target, it cannot automatically locate a sink inside a specific plugin. Likewise, a native method accepting a `String` and calling back into Java can create a taint path undescribed in Java bytecode.

**Never treat "unknown target" as "no target."** The tool must apply suitable models/scopes or disclose its limitations. Claiming "no warnings" while ignoring unresolved calls is a much weaker statement than **proving no source–sink path exists**.

## 12. Why Do Wrong Library Models Cause False Negatives or False Positives?

### 12.1. False Negative: Losing Track Across a Propagator

Suppose an analyzer knows `userInput` is a source and `executeQuery` is a sink, yet **lacks a model for `StringBuilder`** and does not analyze JDK bodies deeply enough. It may see:

```text
userInput [Untrusted] --X--> sql.toString() [treated as Unknown/Clean]
```

If the tool **defaults unknown results to clean**, the taint path is severed and SQL injection bugs can be **missed**. That is not proof of safe code; it is a **potential false negative from missing models or an unsound unknown-handling policy**.

### 12.2. False Positive: Overly Coarse Container Model

```java
Map<String, String> map = new HashMap<>();
map.put("comment", userComment);
map.put("sortColumn", "name");
String selected = map.get("sortColumn");
```

If a model marks **every `get` from the map** as tainted because `userComment` entered the map, `selected` gets tainted even though in this example it is the constant `"name"`. A subsequent report at an SQL sink can be a **false positive** due to lacking key discrimination, assuming no other effect mutates the map.

### 12.3. False Negative: Mislabeling an Unrelated API as a Sanitizer

```java
String filtered = java.util.Objects.requireNonNull(userInput).trim();
String sql = "SELECT id FROM users WHERE name = '" + filtered + "'";
statement.executeQuery(sql);
```

`requireNonNull` guarantees non-`null` **on normal return paths**; `trim` strips leading/trailing whitespace. Neither **parameterizes SQL**. If a model treats `requireNonNull` or `trim` as "sanitize all taint," it can miss real injection risks.

### 12.4. False Positive: Failing to Model `PreparedStatement` Semantically

If a tool flags "any tainted value passed to `PreparedStatement.setString` is dangerous," even a query with **constant SQL and properly placed placeholders** gets flagged. For SQL injection via parameter values, that can be a **false positive caused by a sink model failing to distinguish APIs**.

Still, **never suppress all alerts involving `PreparedStatement`**: the SQL string passed to `prepareStatement` can still be built from untrusted input (such as dynamic `ORDER BY` in Section 8). A good model must separate **SQL text** from **parameter values**.

### 12.5. Discrepancies Due to Path Sensitivity or Side Effects

```java
static void maybeExecute(Statement statement, String input, int role)
        throws SQLException {
    if (role <= 0) return;
    if (role < 0) {
        statement.executeQuery(
                "SELECT id FROM users WHERE name = '" + input + "'");
    }
}
```

The path to the sink requires `role > 0 ∧ role < 0`, which is **infeasible**. A tool matching source and sink without checking path conditions can falsely report SQL injection on this line. **This is a path-sensitivity limitation**, not evidence that the `executeQuery` API model is wrong. When investigating, distinguish **API modeling** from **path feasibility reasoning**.

Conversely, if a library call **has side effects** altering `role`, or the parameter/variable is re-read from a mutable source between the two checks, do not apply contradiction logic meant for **an immutable value** across two different values. Accurate models of both data flow and CFG are needed for right conclusions.

### 12.6. Root-Cause Diagnosis Table

| Symptom | First technical suspect | How to inspect |
| --- | --- | --- |
| Clear source and sink, yet no path | Missing propagator/collection/field model | Check return/receiver/heap taint step by step. |
| Alert despite proper SQL placeholders | Wrong `setString` model or missing parameterization recognition | Compare **SQL text** vs. **parameter values**. |
| Safe map key marked tainted | Key-insensitive or object-insensitive model | Inspect which key/field data is attached to. |
| Alert on contradictory branch path | Missing path/condition refinement | Write out PC and check if `UNSAT`. |
| Sink inside plugin not found | Call graph lacks reflective/dynamic targets | Supply classpath, plugin artifacts, framework models. |
| Documented sanitizer yet alert remains | Checker fails to recognize it or wrong sanitizer context | Identify rule/kind and model applicability conditions. |
| Sudden spike in alerts after library upgrade | Signatures, overloads, or summaries changed | Compare APIs and model configs across versions. |

## 13. Designing and Testing a Reliable Library Model

Adding a model is more than **putting a method name in a list**. A reliable workflow includes:

1. **Identify threat model and sink category:** SQL value, SQL structure, HTML output, command argument, filesystem path, or SSRF URL?
2. **Determine exact signature:** class/package, parameter types, overloads, static/instance method, and dependency version.
3. **Check real behavior:** does the API return new data, preserve aliases, mutate receiver, mutate object parameters, throw exceptions, or invoke callbacks?
4. **Write access-path summary:** receiver/argument → return or field/collection contents; tag sources and sinks on exact arguments.
5. **Define sanitizer/validator conditions:** apply strictly to the right **taint kind, data position, and success path**; never broaden to "all clean."
6. **Create counterexamples:** at least one dangerous path must be detected and one equivalent safe path must not alert.
7. **Test harder structures:** data via `Map`, `StringBuilder`, aliases, generics, exceptions, callbacks, and external libraries.
8. **Record limits and maintain:** JDK version, libraries, frameworks, native summaries, rule sets, and unproven assumptions.

### 13.1. A Minimal Test Suite Needs Both Positive and Negative Cases

| Test case | SQL injection expectation | What the model must understand |
| --- | --- | --- |
| `userInput` concatenated into `Statement.executeQuery(sql)` | **Alert** if path is feasible. | Source + concatenation + SQL sink. |
| `userInput` through `trim` then concatenated into SQL | **Alert**. | `trim` preserves taint for this risk category. |
| `userInput` through `StringBuilder` then concatenated into SQL | **Alert**. | Heap/receiver propagation. |
| `userInput` through `Map.put/get` then concatenated into SQL | **Alert**. | Collection flow. |
| Constant SQL with `?`, `setString(1, userInput)` | **No SQL injection alert via this value**. | JDBC parameterization. |
| `ORDER BY` concatenates input before `prepareStatement` | **Alert** when input is unconstrained. | SQL structure remains controlled. |
| `ORDER BY` selects from two constants via allowlist | **No alert for this structural flow** if logic is proven. | Guard/postcondition. |
| Sink lies on path `x > 0 && x < 0` | **No alert for infeasible path** if solver proves it. | Path sensitivity/feasibility. |

**Do not confuse model testing with application testing:** a model test verifies whether **the analyzer emits expected alerts**, not that the application connects to a real database or that all libraries operate safely. For the SQL placeholder case, stay clear that the conclusion speaks strictly about **injection risk via the parameterized value**.

### 13.2. Should Models Always Try to Suppress Every Alert?

No. An overly optimistic model like "unknown APIs have no side effects and return clean data" makes reports look prettier yet **no longer reflects real data paths**. When information is lacking, a conservative model may assign `Unknown` or `MayTainted`, producing additional alerts to inspect. Excessive alert noise should be reduced via **more precise models** rather than **unconditionally erasing taint labels**.

Soundness is always scoped: a model written for a specific library version and sink group may become invalid with another implementation, runtime plugin, or unanalyzed native call.

## 14. Standalone Java Experiment: Data Passing Through Libraries Retains Its Origin

The following example **uses only the JDK** and requires no database connection. It lets you observe an input value passing through `trim`, `toLowerCase`, `HashMap`, and `StringBuilder`, then becoming **concatenated SQL text**. The program **does not execute SQL**; printed lines illustrate data so you can draw the taint-flow graph yourself.

```java
import java.util.HashMap;
import java.util.Locale;
import java.util.Map;

public class LibraryTaintDemo {
    static String normalize(String raw) {
        return raw.trim().toLowerCase(Locale.ROOT);
    }

    static String throughMap(String input) {
        Map<String, String> map = new HashMap<>();
        map.put("name", normalize(input));
        return map.get("name");
    }

    static String unsafeSqlText(String input) {
        StringBuilder sql = new StringBuilder(
                "SELECT id FROM users WHERE name = '");
        sql.append(throughMap(input));
        sql.append("'");
        return sql.toString();
    }

    static String allowedSort(String requested) {
        if ("id".equals(requested)) return "id";
        if ("name".equals(requested)) return "name";
        throw new IllegalArgumentException("invalid column");
    }

    public static void main(String[] args) {
        String userInput = args.length > 0 ? args[0] : "O'Reilly";
        String normalized = throughMap(userInput);

        System.out.println("Input: " + userInput);
        System.out.println("Normalized: " + normalized);
        System.out.println("Unsafe SQL text: " + unsafeSqlText(userInput));

        // Simulates the difference between an SQL template and a parameter value.
        System.out.println("Prepared SQL template: "
                + "SELECT id FROM users WHERE name = ?");
        System.out.println("Bound value: " + normalized);

        // A finite allowlist returning internal constants.
        System.out.println("ORDER BY " + allowedSort("name"));
    }
}
```

Save as `LibraryTaintDemo.java` in a study directory, then run with the JDK:

```bash
javac LibraryTaintDemo.java
java LibraryTaintDemo
```

Expected output with default input:

```text
Input: O'Reilly
Normalized: o'reilly
Unsafe SQL text: SELECT id FROM users WHERE name = 'o'reilly'
Prepared SQL template: SELECT id FROM users WHERE name = ?
Bound value: o'reilly
ORDER BY name
```

The apostrophe in `O'Reilly` illustrates how **splicing data into SQL text can alter syntax**. No malicious payload is required to see the difference between "SQL text" and a "parameter value." **Note:** the two lines `Prepared SQL template` and `Bound value` only print a **simulation** and do not call JDBC; actual SQL injection protection in real applications must come from using `PreparedStatement` properly as in Section 8.

### 14.1. Self-Labeling Each Step

| Value in demo | Output | Taint for SQL injection if input is externally controlled |
| --- | --- | --- |
| `userInput` | Initial string | `Untrusted` under exercise assumption. |
| `normalize(userInput)` | Trimmed/lowercased string | Still `Untrusted` for SQL text. |
| Value in `Map` key `name` | `normalized` | Still depends on `userInput`. |
| `StringBuilder` after `append` | SQL text containing input | Can pose risk at an SQL sink. |
| Constant with `?` | SQL template | Fixed structure, input data separated. |
| `allowedSort("name")` | Constant `"name"` | Constrained by allowlist in example. |

If configured for SQL injection, an analyzer **should** recognize risk at a **real JDBC sink call** receiving `unsafeSqlText(userInput)` from an untrusted source; the demo only prints strings, so an analyzer **not reporting SQL injection on `println`** is not a false negative of a JDBC rule. Distinguishing **a data-flow path to a string** from **an execution path to a dangerous sink** is worth remembering.

## 15. Reading and Handling Alerts in the IDE, Build, and CI

Suppose a tool emits a conceptual alert:

```text
Rule: POTENTIAL_SQL_INJECTION
Source: WebRequest.getParameter("name")
Propagation: String.trim -> Map.put/get -> StringBuilder.append
Sink: Statement.executeQuery(sql)
Call path: Controller.handle -> Service.search -> Repository.find
Confidence: POTENTIAL
```

This is a **self-authored illustrative log**, not the output format of any particular product. Responsible triage must verify whether the reported path matches real behavior and **which library models were used**.

### 15.1. Repeatable Investigation Workflow

| Step | Question | Evidence to look for |
| --- | --- | --- |
| 1. Identify source | Does the value really come from an untrusted side under the threat model? | HTTP entry point, message, file, database, env. |
| 2. Check propagation | Does taint flow via returns, receivers, fields, or collections? | Data-flow trace, summaries of each API. |
| 3. Identify sink | Which API and **argument/overload** is flagged? | `Statement`/`PreparedStatement` signature, SQL text position. |
| 4. Assess protections | Is there parameterization, an allowlist, or sink-appropriate encoding? | Guard code, API binding, context-appropriate sanitizer contract. |
| 5. Check feasibility | Can source and sink lie on the same executable path? | CFG, branch conditions, exceptions, witness. |
| 6. Check model coverage | Are there unresolved calls, bodyless libraries, native code, reflection, or timeouts? | Classpath, model diagnostics, incomplete status. |
| 7. Conclude | Bug to fix, evidenced false positive, or uninspected area? | Clear rationale, build ID, and dependency versions. |

### 15.2. Signs That You Should Fix the Model Before Fixing Code

If an SQL injection alert fires on a **constant SQL template and standard `PreparedStatement.setString`**, check whether the analyzer mistakenly marked `setString` as a sink. Never rewrite parameterized code into string concatenation just to silence a rule.

If risk clearly flows from `StringBuilder` to `Statement.executeQuery` yet the analyzer **finds no flow**, check propagation models for the builder and intermediate methods. When a class sits in a JAR missing from the classpath or a dynamically loaded plugin, supply the **artifact, call-graph model, or summary** before concluding the code is safe.

### 15.3. Evaluating the Same Rule Across IDE, Build, and CI

| Environment | What to verify | Why |
| --- | --- | --- |
| **IDE** | Is the rule enabled, does the analyzer have full classpath, and does it understand newly written wrappers? | Fast feedback may run only a subset of rules or contexts. |
| **Local build** | Which dependency versions and modeled libraries is the analyzer using? | Different JAR versions can have different signatures/effects. |
| **CI / pull request** | Rule versions, taint config, custom summaries, exit policy, baseline | Avoid "green CI" caused by disabled rules or truncated scope. |
| **Deep scan** | Paths through plugins, reflection, native code, and time budgets | Catches flows outside fast-scan scope. |

Some tools support **custom taint models**, some only source/sink lists, and some include built-in framework models. **There is no universal config format** across all products; read the documentation for your exact tool version when deploying. Validating with **known-safe and known-dangerous cases** is usually more informative than guessing from an option's name.

### 15.4. Incomplete Results Differ from Proving Safety

```text
Analysis: INCOMPLETE
Unresolved library targets: 3
Unknown native summaries: 1
Truncated interprocedural paths: 12
Findings: 0
```

An illustrative report like this says only that **no findings were reported within the executed scope**. It does not prove no source–sink paths exist inside unresolved methods. If results gate merges/deployments, CI policy should **distinguish** confirmed findings, alerts needing review, and **incomplete/unknown** analyses, instead of treating every `0 findings` run as proof of safety.

## 16. Common Pitfalls When Reading Library Models

| Pitfall | Why it is wrong | Correct principle |
| --- | --- | --- |
| "Data ran `trim`, so it is no longer tainted." | `trim` only changes string representation. | Preserve provenance until sink-appropriate protection is applied. |
| "Every `encode` is a sanitizer." | Encodings vary by context; many can be decoded back. | Identify taint kind and target context. |
| "With `PreparedStatement`, all SQL is safe." | SQL text may have concatenated input before preparing. | Separate SQL structure from bound parameters. |
| "`requireNonNull` ran, so it is security-safe." | Nullness does not decide injection, access control, or SSRF. | Analyze the exact target property. |
| "Without a source model, input is trusted." | That may simply be a missing configuration. | Cross-check threat model and entry points. |
| "No source→sink trace means no vulnerability." | Propagation, call graph, or native data flow may be missing. | Inspect logs for unresolved calls/model coverage. |
| "Reporting a tainted flow means an exploit exists." | An approximated path may be infeasible. | Inspect PC, exact API, and evidence. |
| "Only return models are needed, not heap." | `StringBuilder`, collections, and mutable objects propagate via side effects. | Model receivers/fields/aliases. |
| "Same method name means same sink." | Overloads, receivers, and parameters carry different semantics. | Match signature, parameter position, and API contract. |
| "Write a model once for every version." | APIs and implementations/frameworks evolve. | Version models and maintain regression tests. |

## 17. Self-Check Exercises on Library Models

Try identifying **sources, propagation steps, sinks, path feasibility, and protections** before opening the answers. Standalone Java snippets may need enclosing classes and appropriate `import`/dependency declarations if compiled.

### Exercise 1 — Recognizing Sources by Threat Model

A controller receives `String input` from an HTTP parameter, while another module reads `System.getenv("APP_MODE")`. Can we claim both outputs are definitely malicious data? When writing a source model, what information about **trust boundaries** must be specified?

### Exercise 2 — Does Normalization Strip Origin?

```java
String userInput = request.getParameter("name");
String normalized = userInput.trim().toLowerCase(Locale.ROOT);
String sql = "SELECT id FROM users WHERE name = '" + normalized + "'";
statement.executeQuery(sql);
```

Suppose `userInput` is an untrusted source and execution reaches the sink. Which APIs are propagators? Is there an appropriate SQL injection sanitizer?

### Exercise 3 — Data Passing Through `StringBuilder`

```java
StringBuilder out = new StringBuilder("WHERE name = '");
out.append(input).append("'");
String sql = "SELECT * FROM users " + out.toString();
```

Is an analyzer that propagates taint only from parameters to **the return of `String`-returning methods** enough to detect flow through the builder? Which data locations must be modeled?

### Exercise 4 — Key-Sensitive Collection Analysis

```java
Map<String, String> map = new HashMap<>();
map.put("comment", userComment);
map.put("role", "viewer");
String role = map.get("role");
```

If `userComment` is a source, is `role` actually tainted in this example? Why might a model tainting the whole container over-report?

### Exercise 5 — JDBC and Parameterization

```java
String sql = "SELECT id FROM users WHERE name = ?";
PreparedStatement query = connection.prepareStatement(sql);
query.setString(1, userInput);
ResultSet rows = query.executeQuery();
```

With untrusted `userInput`, should SQL injection be warned **solely because** it is passed to `setString`? Under what conditions would the conclusion change?

### Exercise 6 — Concatenating SQL Structure Before `prepareStatement`

```java
String sql = "SELECT id FROM users ORDER BY " + userSort;
PreparedStatement query = connection.prepareStatement(sql);
```

If `userSort` is client-controlled, why is `PreparedStatement` insufficient protection? Propose an approach suited for a finite set of column names.

### Exercise 7 — Distinguishing Sanitizer and Validator

```java
static String check(String input) {
    if (input == null) throw new IllegalArgumentException();
    return input.trim();
}
```

What does this function's contract guarantee on normal return? Does it eliminate SQL injection risk if the result is concatenated into an SQL statement?

### Exercise 8 — Does URL Form Encoding Help SQL?

```java
String encoded = URLEncoder.encode(input, StandardCharsets.UTF_8);
```

Can `encoded` be tagged `CleanFor(SQL_VALUE)` solely from this call? Why does a sanitizer require a **specific sink context**?

### Exercise 9 — Missing Model vs. Infeasible Path

An analyzer cannot find the body of `Plugin.process(input)` and therefore never sees `Statement.executeQuery` inside the plugin. Does "0 SQL injection findings" prove the application is safe? What factors must be checked before trusting the result?

### Exercise 10 — Contradictory Path Conditions

```java
static void run(Statement statement, String input, int access)
        throws SQLException {
    if (access <= 0) return;
    if (access < 0) {
        statement.executeQuery("SELECT * FROM users WHERE name = '" + input + "'");
    }
}
```

Suppose `input` is a source and the JDBC model recognizes the sink accurately. Should we assert **this path actually reaches the sink**? Write the path condition.

### Exercise 11 — Untrusted Data Stored in Database

An application writes user-supplied content into a database; another job reads that field from `ResultSet` and inserts it into HTML output. If the model tags only HTTP parameters in the first service, what can happen? What should be considered regarding **second-order taint flow**?

### Exercise 12 — Testing Models After Adding a Custom Wrapper

```java
static String wrap(String userInput) {
    return "prefix:" + userInput;
}
```

An application library has `wrap()`, whose result reaches a sink. Propose **one dangerous case and one safe case** to test the model's taint preservation through `wrap`. Why is testing only the dangerous case insufficient?

### Exercise 13 — When the Analyzer Returns `UNKNOWN`

A scan reports `0 findings`, yet logs show three unresolved reflective targets, two native methods lacking summaries, and several timed-out paths. Can this be taken as proof of zero data-flow vulnerabilities? How should the result be described?

### Exercise 14 — Taint Kind and Per-Property Protection

A `String` has been checked non-`null`, bounded to length 32, and URL-form-encoded. It is used as a **value inside a concatenated SQL query**. What properties have the existing steps verified? What must be done to address SQL injection through that value?

<details>
<summary>Answers and Explanations</summary>

1. No. "Untrusted" means data **can be influenced externally under the threat model**, not always malicious. You must specify which clients control HTTP, who can modify environment variables, the deployment environment, and the sink category under evaluation.
2. `trim()`, `toLowerCase()`, and string concatenation are propagators; `executeQuery(sql)` is the SQL sink. Without parameterization or an SQL-specific mechanism, risk remains if the path to the sink is feasible.
3. Insufficient. You must model that `append` **modifies the receiver's content state**, `append`'s return can alias the receiver, and `toString()` transfers taint from builder content to the returned `String`.
4. Given the operations shown and no other aliases/side effects, `role` equals the constant `"viewer"` and does not depend on `userComment`. A key-insensitive model merging taint across the entire `Map` can produce a false positive.
5. No. With a constant SQL template and placeholders used properly for **parameter values**, `setString` safely passes values against SQL injection at that position. If SQL text is concatenated from input elsewhere or APIs are misused semantically, analyze that separately.
6. `userSort` already affected **SQL structure** before preparing the statement; `?` cannot directly substitute column names/keywords. Use an allowlist mapping input to **constant column names** permitted by the application.
7. The function guarantees `input != null` on normal return and returns a `trim`med string. It does **not** create an SQL sanitizer; the result still depends on input data and requires parameterization for SQL values.
8. No. URL-form encoding applies only to URL form data representation and does not ensure safe SQL syntax. A sanitizer must match the **risk category, position, and how data is interpreted** at the sink.
9. No. Verify whether plugin classes/JARs are on the classpath, whether reflective call models resolve the target, plugin summaries, and whether execution paths reach an SQL sink. `unknown target` is not `UNSAT`.
10. No. Reaching the sink requires `access > 0 ∧ access < 0`, a contradiction on the same `int` value, making it infeasible in the given code. If an alert fires, inspect path sensitivity/feasibility rather than assuming the JDBC model is wrong.
11. The source in the second job can be missed because the HTTP request source is no longer visible. You need to model stored-data provenance, database fields/taint, or treat fields writable by external parties as sources under the reading job's threat model.
12. Dangerous case: tainted source → `wrap(userInput)` → SQL concat → `Statement.executeQuery`, expect alert. Safe case: `wrap("constant")` or passing output into SQL **via placeholder**, expect no alert for SQL value risk. Both are needed to catch models that **under-propagate** and models that **over-propagate/over-report**.
13. No. Report `INCOMPLETE/UNKNOWN`: no findings reported on inspected paths, with unresolved reflective/native calls and unanalyzed paths remaining. Supply missing artifacts/models or scan further before drawing stronger conclusions.
14. Checked properties: nullness, length, and URL-form representation conversion. SQL injection safety when concatenated into SQL text is not established. Use `PreparedStatement` with placeholders and matching setters to pass **values** without splicing them into SQL structure.

</details>

## 18. Summary: Understanding APIs Correctly Is Required to Track Data Correctly

A **library model** bridges **Java's call graph/CFG** and the **semantics of data passing through APIs**. For taint analysis, it must accurately indicate **what is a source, sink, propagator, sanitizer, or validator**, while describing flows through **returns, receivers, heaps, collections, aliases, and callbacks**. Missing models can drop source–sink paths; overly broad models can cause false alerts; context-mismatched sanitizer models can create dangerous false negatives.

When evaluating an alert, do not ask only "was the data filtered?". Ask **who controls the data, which APIs it traversed, what those APIs actually guarantee, and in what context the sink interprets the data?** `String.trim`, `URLEncoder`, `null` checks, SQL parameterization, and allowlists all address distinct properties. No universal `Clean` label can substitute for risk-specific reasoning.

In the IDE, build, and CI, trustworthy conclusions rely on **version-accurate library models, complete classpaths, feasible call paths, and visibility into uninspected areas**. When encountering false positives, inspect container models, sanitizers, and path conditions; when a dangerous flow shows no alerts, check sources, propagation, sinks, callbacks, and unknown targets. **Finding zero alerts** does not by itself prove zero vulnerabilities when library models still contain gaps.
