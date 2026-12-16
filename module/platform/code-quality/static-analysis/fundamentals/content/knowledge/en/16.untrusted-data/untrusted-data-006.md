# The Path from HTTP Parameter to Query or System Operation

## 1. The Problem: Data Crosses Multiple Layers Before Becoming an Action

Suppose a Java service receives a `name` parameter over HTTP, passes it through a controller, service, and repository, and uses it to query a database:

```text
HTTP request: ?name=...
         |
         v
Controller: reads parameter name
         |
         v
Service: normalizes / applies business filtering
         |
         v
Repository: constructs query
         |
         v
SQL driver / database
```

Someone reading the code might look only at two lines in the controller and think the input has already been handled. Yet **safety depends on the entire data path** and how the data is used at the endpoint. If `name` becomes part of SQL syntax via string concatenation, that poses an SQL injection risk. If the string becomes part of a shell command line, that poses a command injection risk. If input is used as a file path or outbound connection URL, other issues can emerge.

In static analysis, we commonly refer to:

- **Source:** where untrusted data enters the program (e.g., query parameters, request body, headers, or cookies).
- **Propagation:** assignments, string combinations, function calls, stores into fields/collections, and returns that keep data moving.
- **Sink:** a sensitive operation where data usage can cause danger (e.g., `Statement.executeQuery`, running OS commands, reading files, connecting to URLs).
- **Sanitizers, validators, guards:** operations that process or constrain inputs. Their value **depends on sink type, API semantics, and path conditions**.

The topic **"The Path from HTTP Parameter to Query or System Operation"** belongs to the **Untrusted Data** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** course. The module covers static analysis of Java source code and bytecode, CFGs, data flow, abstract interpretation, bug and security-risk detection, reading alerts and false positives, and integrating tools in the build, IDE, and CI. This lesson ties those principles together using a practical HTTP processing chain.

**After this lesson, you will be able to:**

1. Trace **source → propagation → sink** across multiple Java methods.
2. Distinguish untrusted HTTP sources from dangerous usage points, avoiding equating "input can contain weird characters" with "a vulnerability definitely exists."
3. Read a **taint trace** alongside branch conditions, aliases, and library summaries.
4. Explain why parameterized queries, avoiding shells, allowlists, and path controls solve **different problems**.
5. Avoid treating `trim()`, a regex, or a method named `sanitize` as proof of safety for every sink type.
6. Identify false positives, false negatives, and assumptions around servlets, Spring, JDBC, operating systems, files, and networking.
7. Propose ways to triage, fix, and verify using tests, analyzers, and CI.

## 2. Trust Boundary: Which Boundary Produces Untrusted Inputs?

A **trust boundary** is a boundary where data from a domain controlled externally or with lower trust enters a component authorized to perform important actions. HTTP is an obvious example: clients can craft requests arbitrarily rather than being forced to use only the web UI published by the application.

| Data source | Java/framework example | Note |
| --- | --- | --- |
| Query parameter | `request.getParameter("name")` | Request sender can alter values |
| Form data | `getParameter` or binding to a DTO | DTO validation must actually be triggered |
| JSON request body | Deserialization via Jackson/framework | Java types do not prove contents are safe for every sink |
| URL path segment | Controller path variable | May be used as an ID, file path, or route |
| HTTP header | `request.getHeader("X-...")` | Do not assume arbitrary headers are trusted |
| Cookie | `request.getCookies()` | Clients can edit unauthenticated cookies |
| Multipart upload | Filename, content, declared MIME | Client-supplied metadata is not proof of file type |
| Data stored in DB/cache | Result of a prior request | Stored data does not automatically become trusted |
| External configuration | Properties, message queues, environment | Depends on who has write access and how it is loaded |

**Not all data coming from HTTP is dangerous in every use.** Printing a string to the console is not necessarily command injection. Conversely, a `String` parameter named `id` can be very dangerous if concatenated directly into a shell command. Risk forms when **untrusted data reaches a sink in a context allowing it to control unintended structure or behavior**.

### "Authenticated User" Does Not Mean "Trusted Data"

Logged-in users can still send arbitrary strings or attempt unintended actions. *Authentication* answers **who is making the request**; *authorization* answers **whether that actor is allowed to perform this action**; input/sink handling answers **whether the data is used safely**. All three complement rather than replace one another.

## 3. HTTP → SQL Example: Bugs Arise Where Strings Are Concatenated

The example uses Servlet API/Jakarta Servlet; compiling requires servlet, JDBC dependencies, and an appropriate application environment. This is an **illustrative snippet**, not a standalone Java file.

```java
// UNSAFE CODE ILLUSTRATION: Do not use in real applications.
String name = request.getParameter("name");
String sql = "SELECT id FROM users WHERE name = '" + name + "'";
try (java.sql.Statement statement = connection.createStatement();
     java.sql.ResultSet result = statement.executeQuery(sql)) {
    while (result.next()) {
        System.out.println(result.getInt("id"));
    }
}
```

What matters is **not** that `name` has type `String`, but that `name` is concatenated into **SQL statement syntax**. When a controllable string becomes part of the query, client-supplied characters can alter syntactic meaning instead of representing only a data value.

Taint path:

```text
SOURCE: request.getParameter("name") [TAINTED]
              |
              v
LOCAL: name [TAINTED]
              |
              v
CONCAT: "SELECT ... '" + name + "'" [TAINTED SQL text]
              |
              v
SINK: Statement.executeQuery(sql)
              |
              v
Potential SQL injection if input reaches this path
```

A typical static analysis alert is "untrusted input flows into SQL query construction." That is a **suspected data path from source to sink**, not automatic proof of exploitable impact on a particular database. You must check call conditions, validation, APIs, drivers, and reachability.

### Proper Fix: Bind *Values* via `PreparedStatement`

```java
static void findUsers(
        java.sql.Connection connection, String name)
        throws java.sql.SQLException {

    String sql = "SELECT id FROM users WHERE name = ?";

    try (java.sql.PreparedStatement statement =
             connection.prepareStatement(sql)) {
        statement.setString(1, name);
        try (java.sql.ResultSet result = statement.executeQuery()) {
            while (result.next()) {
                System.out.println(result.getInt("id"));
            }
        }
    }
}
```

Here the **SQL structure is defined separately**, while `name` is passed as a data parameter via the JDBC API. With an appropriate driver/JDBC implementation, the parameter value is not interpreted as SQL syntax of the original statement. This is the foundational defense for SQL **values**.

**Do not overextend that claim:**

- Not every position in SQL accepts placeholders (e.g., dynamically chosen table or column names); structural parts require an **allowlist** and separate query design.
- `PreparedStatement` does not verify data access permissions. Appropriate **authorization** and query limits are still required.
- Do not assume driver, schema, credentials, or database all behave properly from the snippet alone.
- `null` values have distinct SQL semantics; if searching for null fields, write the appropriate query clause rather than treating `setString(..., null)` as `IS NULL`.

## 4. Not Every Transformation Removes Taint

Consider a service:

```java
static String normalized(String raw) {
    return raw == null ? "" : raw.trim().toLowerCase(
        java.util.Locale.ROOT);
}
```

This method can offer a stronger **nullness contract**: the result is non-null on valid runtime inputs. It also normalizes whitespace and casing. Yet `trim()` and `toLowerCase()` **are not defenses against SQL injection or shell injection**.

For taint analysis purposes:

```text
input: TAINTED
  |
  v
trim(): TAINTED
  |
  v
toLowerCase(): TAINTED
  |
  v
return: TAINTED
```

An analyzer can propagate taint across string transformations, removing taint marks only when there is **valid justification for the specific property and sink being checked**.

| Operation | Useful for | Does not automatically guarantee |
| --- | --- | --- |
| `trim()` | Normalizing leading/trailing whitespace | SQL/command/path/HTML safety |
| `toLowerCase(Locale.ROOT)` | Locale-stable case normalization | Stripping control characters or preventing injection |
| Alphanumeric regex with bounded length | Constraining data format for a specific field | Authorization, safety across every sink |
| HTML encoding | Specific HTML output context | Safety for SQL, shell, or arbitrary JavaScript contexts |
| URL encoding | Representing URL components in a defined context | SSRF prevention or target host assurance |
| `PreparedStatement` binding | Separating data values from SQL syntax | Preventing all logic/authorization bugs |
| Avoiding shell, passing fixed `argv` | Avoiding many forms of shell interpretation | Automatically eliminating **argument injection** in child programs |
| Operation/feature allowlist | Limiting executable operations | Controlling side effects of every parameter |

**Format checking (validation)** and **safe sink usage** should work together: validation enforces business rules; parameterization/typed APIs/avoiding shells prevent input from turning into control syntax.

## 5. Multi-Tier Path: Controller → Service → Repository

This structure resembles a Java service using Spring. The snippet illustrates annotations and data flow and **requires Spring and JDBC dependencies** to compile:

```java
@org.springframework.web.bind.annotation.RestController
final class UserController {
    private final UserService service;

    UserController(UserService service) {
        this.service = service;
    }

    @org.springframework.web.bind.annotation.GetMapping("/users/search")
    java.util.List<Long> search(
        @org.springframework.web.bind.annotation.RequestParam String name)
        throws java.sql.SQLException {
        return service.searchByName(name);
    }
}

final class UserService {
    private final UserRepository repository;

    UserService(UserRepository repository) {
        this.repository = repository;
    }

    java.util.List<Long> searchByName(String name)
        throws java.sql.SQLException {
        String normalized = name.trim();
        return repository.findByName(normalized);
    }
}

final class UserRepository {
    private final javax.sql.DataSource dataSource;

    UserRepository(javax.sql.DataSource dataSource) {
        this.dataSource = dataSource;
    }

    java.util.List<Long> findByName(String name)
        throws java.sql.SQLException {
        java.util.List<Long> ids = new java.util.ArrayList<>();
        try (java.sql.Connection c = dataSource.getConnection();
             java.sql.PreparedStatement ps = c.prepareStatement(
                 "SELECT id FROM users WHERE name = ?")) {
            ps.setString(1, name);
            try (java.sql.ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    ids.add(rs.getLong("id"));
                }
            }
        }
        return ids;
    }
}
```

Key points:

1. `@RequestParam` indicates data coming from a request when the framework invokes the endpoint; this can be a **source** in a taint model.
2. `name.trim()` transfers data into a new string without "erasing taint."
3. `findByName` receives an untrusted value in its parameter, yet **the sink operation uses parameter binding**, rather than concatenating the value into SQL.
4. An analyzer must understand how Spring feeds data into controller parameters and JDBC summaries to reach the right conclusion.
5. Nullness alerts are a separate issue: if the framework/controller can pass `null` or a missing value, `trim()` could throw an NPE depending on contracts and request-binding config. Do not assume mapping annotations guarantee non-null across all call contexts.

### Two Paths Sharing the Same Helper

```text
HTTP user-controlled name ──> searchByName(name) ──> findByName(name)
                                                        |
Trusted constant --------───> searchByName("system") ───┘
```

An analysis insensitive to calling context may merge **trusted** and **tainted** inputs into a single helper state, producing spurious alerts for trusted callers. An analyzer using **relational** method summaries ("output/argument taint corresponds accordingly") or context sensitivity maintains better precision. Results depend on rules, aliasing, call graph, and API models—not merely a "context-sensitive" label.

## 6. Command Injection: Danger When Input Turns Into Command Syntax

**Unsafe illustrative code**:

```java
// DO NOT use directly in production systems.
String userValue = request.getParameter("name");
new ProcessBuilder(
    "sh", "-c", "printf '%s' " + userValue
).start();
```

In this scenario, a request-controlled string is concatenated into **shell script text** (`sh -c`). Shells have special syntax; when a user string is placed where it can alter syntax, it ceases to be mere data. Depending on OS, shell, and command, the impact can be severe.

**Do not solve this with a generic "escape all weird characters" rule.** Proper quoting/escaping depends on the shell, platform, string nesting, and receiving program. Preferred defenses:

1. **Avoid spawning processes if a Java API exists.** For instance, read files with `Files`, query data via JDBC, process text using Java libraries.
2. **Avoid invoking a shell** unless truly necessary: use `ProcessBuilder` with a fixed executable and separate `argv` elements.
3. **Permit a fixed list of operations** chosen by the server; never let HTTP pick executable paths, scripts, or arbitrary options.
4. **Validate every argument** against business semantics and the CLI contract; prevent argument injection even without a shell.
5. Run with a **least-privilege account**, restricting environment, working directory, resources, and execution time.

### Passing Separate `argv` Elements Is Necessary but Not Always Sufficient

```java
// Conceptual example: application-controlled executable and fixed options.
ProcessBuilder builder = new ProcessBuilder(
    "/usr/bin/tool", "--mode", "fixed", userValue
);
```

This is valid `ProcessBuilder` syntax conceptually on systems with that executable; it is **not a standalone runnable program** and **not a guarantee of safety**. Even without a shell, `userValue` may be **interpreted by `tool` itself as an option or directive**, depending on its CLI contract. Some CLIs support the end-of-options marker `--`, while others do not. Safety requires knowing each program's contract, constraining arguments (e.g., numeric-only IDs or task-name allowlists), and forbidding users from choosing harmful operations.

### Better Design: Keep Commands Out of HTTP-to-OS Flow

Instead of taking `command` from the request:

```java
enum ReportKind { SUMMARY, DAILY }

static ReportKind parseKind(String input) {
    if ("summary".equals(input)) return ReportKind.SUMMARY;
    if ("daily".equals(input)) return ReportKind.DAILY;
    throw new IllegalArgumentException("Unsupported report kind");
}

static String createReport(ReportKind kind) {
    return switch (kind) {
        case SUMMARY -> "Summary report";
        case DAILY -> "Daily report";
    };
}
```

The `switch` expression example requires a supporting Java version (Java 14+ in standard form). This code demonstrates **the server owning the set of permitted actions** and using internal Java APIs instead of letting input construct shell command lines. If the task genuinely requires an external process, selecting commands and arguments must remain controlled backend logic.

## 7. File Paths: Block Traversal Without Forgetting Symbolic Links

A request might include a `fileName` parameter:

```java
// DANGEROUS ILLUSTRATION: do not treat userValue as a trusted path.
String fileName = request.getParameter("file");
java.nio.file.Path file =
    java.nio.file.Path.of("/srv/reports").resolve(fileName);
byte[] data = java.nio.file.Files.readAllBytes(file);
```

If the input contains path navigation components, `resolve` can produce a path outside the intended directory. **Path traversal** is a path-resolution problem, distinct from SQL injection or shell injection.

### Blocking Traversal Syntax with Simple Filenames

When business rules only allow report names with letters, digits, `_`, and `-`, bound the length and **disallow path separators**:

```java
static String validateReportName(String input) {
    if (input == null
            || !input.matches("[A-Za-z0-9_-]{1,40}")) {
        throw new IllegalArgumentException("Invalid report name");
    }
    return input;
}
```

After validation, a name like `daily_2026` is a **single name component**, not an arbitrary relative path. If the design does not require users to pass paths, an even better approach is **having the server map permitted IDs to files**.

### If Relative Paths Must Actually Be Accepted

You can add syntactic checks:

```java
static java.nio.file.Path resolveLexically(
        java.nio.file.Path base, String relative) {
    java.nio.file.Path root = base.toAbsolutePath().normalize();
    java.nio.file.Path result = root.resolve(relative).normalize();
    if (!result.startsWith(root)) {
        throw new IllegalArgumentException("Outside allowed directory");
    }
    return result;
}
```

However, `normalize()`/`startsWith()` is a **lexical path** check. It **does not by itself guarantee** the target file actually lies under `root` once the filesystem resolves **symbolic links**, mounts, or concurrent changes. `Path.startsWith` compares path components per the provider—it is not a promise of file-access authorization.

A full solution must examine simultaneously:

- Do we truly need arbitrary paths, or only server-side IDs?
- Do we call `toRealPath` on existing files/roots and check containment against the canonical root?
- Can symlinks/junctions or file changes occur between check and open (**TOCTOU**)?
- Are safe file-opening mechanisms and restrictive filesystem permissions used?
- Are sensitive paths gated by user authorization?

Even `toRealPath` before `Files.readAllBytes` can face **races** if the namespace can be altered by another party between operations. Never claim a simple `normalize()` eliminates every variant of path traversal.

## 8. URLs and SSRF: HTTP Data Becoming an Outbound Connection Target

An endpoint receives `url` and calls:

```java
// Code illustrating an SSRF-prone structure.
java.net.URI target = java.net.URI.create(userProvidedUrl);
java.net.http.HttpClient client = java.net.http.HttpClient.newHttpClient();
java.net.http.HttpRequest requestToRemote =
    java.net.http.HttpRequest.newBuilder(target).GET().build();
java.net.http.HttpResponse<String> response = client.send(
    requestToRemote,
    java.net.http.HttpResponse.BodyHandlers.ofString()
);
```

Here the data source selects the **host/network destination** the server connects to. Without controls, this can be **server-side request forgery (SSRF)**. It has nothing to do with whether the string contains SQL quotes.

Design mitigations:

1. Prefer a **fixed list of backend service endpoints**, letting the client pick only an ID from an allowlist.
2. If dynamic URLs are unavoidable, control scheme, host, port, and destination path under an explicit policy.
3. Account for DNS resolution, actual IP addresses, proxies, redirects, and domain changes over time.
4. Use egress/firewall network policies to block connections to unnecessary zones, especially sensitive internal services.
5. Do not gain false confidence because a URL regex looks valid: valid syntax **does not prove the connection destination is allowed**.

If `HttpClient.Redirect` is configured to follow redirects, the URL control policy must inspect subsequent targets as well. If a tool/static analyzer does not model redirects, DNS, or proxies, its conclusions remain scoped accordingly.

## 9. How Does Taint Analysis Represent Data-Flow Paths?

A taint analyzer can represent each value with two components:

```text
AbstractValue = (ordinaryValueInfo, taintInfo)

taintInfo ∈ {CLEAN, TAINTED, MAYBE_TAINTED}
```

This is merely an illustrative domain. Real tools may track multiple **taint kinds**, multiple source/sink labels, sanitizer info, or another lattice.

### Basic Transfer Functions

| Statement/expression | Data propagation | Taint handling capability |
| --- | --- | --- |
| `x = source()` | Assigns value from source | `x` receives the matching source label |
| `y = x` | Copies value | `y` inherits `x`'s taint |
| `z = "a" + x` | Builds string from `x` | `z` usually retains taint if `x` is tainted |
| `z = x.trim()` | Transforms string | Usually preserves taint |
| `obj.field = x` | Writes data to heap | Requires field/alias tracking |
| `y = obj.field` | Reads data from heap | Taint depends on field state |
| `y = helper(x)` | Flows across call | Depends on callee summary/analysis |
| `sink(y)` | Data is consumed | Checks labels/conditions per rule |

**Note:** in a very coarse tool, `TAINTED ⊔ CLEAN` may become `MAYBE_TAINTED`. A tool using source sets or path-sensitive tracking can retain richer information. When a guard rules out dangerous cases, the analyzer must be able to prune **infeasible path states**.

### Tracing on CFG and Method Boundaries

```text
[B1] name = getParameter("name")  --> TAINTED
             |
             v
[B2] if (name == null) return 400
             |
             v
[B3] clean = name.trim()          --> TAINTED
             |
             v
[B4] repository.search(clean)
             |
             v
[R1] sql = PREFIX + clean         --> TAINTED
             |
             v
[R2] Statement.executeQuery(sql) --> SINK
```

At `B2`, proving `name != null` only eliminates certain **null dereference** bugs. It **does not eliminate injection risk** when the string is concatenated into SQL at `R1`. The two analysis properties are independent, even though both share the CFG and input data.

## 10. Aliases, Mutable Objects, and Indirect Data

A taint path can traverse mutable objects:

```java
static void addUserText(StringBuilder output, String userText) {
    output.append(userText);
}

static String assemble(String raw) {
    StringBuilder builder = new StringBuilder("prefix:");
    StringBuilder same = builder;
    addUserText(same, raw);
    return builder.toString();
}
```

If `raw` is tainted, `builder`'s contents can also carry taint because `same` and `builder` reference **the same `StringBuilder` object**. An analyzer tracking only `addUserText`'s `return value` will miss the heap side effect.

With collections:

```java
java.util.List<String> names = new java.util.ArrayList<>();
names.add(raw);
String chosen = names.get(0);
```

The taint path passes through a **list element**, not necessarily a simple local variable. Heap/array/collection modeling, aliasing, and method summaries determine traceability.

### Interprocedural Summary

A good summary for `addUserText` might state:

```text
If arg1 = TAINTED
and arg0 points to builder @B,
then heap(@B) contents after the call may be TAINTED.
```

This is an *input → heap effect* relation. Merely recording "void method returns nothing" is insufficient. When reading alerts, if the trace steps through a library method, know **which summary** the analyzer used for side effects and return values.

## 11. Path Sensitivity: Does the Data Path Actually Reach the Sink?

Consider:

```java
static void route(String input, boolean useTrustedValue,
        java.sql.Connection connection)
        throws java.sql.SQLException {
    String text;
    if (useTrustedValue) {
        text = "constant";
    } else {
        text = input;
    }
    // Using text to build SQL via concatenation is risky
    // on the useTrustedValue == false branch if input is untrusted.
}
```

If an analyzer merges both branches into "`text` may be tainted," it fails to isolate the **trusted branch**. A path-sensitive analysis can attach conditions:

```text
Path 1: useTrustedValue = true
        text = "constant"     -> CLEAN

Path 2: useTrustedValue = false
        text = input          -> TAINTED if input tainted
```

Alert feasibility queries typically look like:

```text
PC_error =
  PC_reaches_sink
  ∧ input_is_untrusted
  ∧ dangerous_use_at_sink
  ∧ no_effective_guard_on_path
```

In symbolic execution, a solver can be queried `SAT/UNSAT/UNKNOWN` for the modeled constraints. **SAT** means a solution exists in the model, not automatically that a real exploit is proven; **UNSAT** rules out the queried path under its assumptions; **UNKNOWN** lacks sufficient basis. A path-insensitive analyzer reporting a "possible" alert is not being conservatively wrong if the path can actually exist.

### Real Guards vs. Guards That Only Look Like Sanitization

```java
if (!user.isAllowedToAccess(reportId)) {
    throw new SecurityException("Access denied");
}
return reportService.load(reportId);
```

If `isAllowedToAccess` is genuinely enforced for the relevant object and user, this is an **authorization guard**, ruling out an unauthorized access path. Yet it **does not replace** safe handling when `reportId` is used as a path or command. Distinguish which property each guard establishes.

## 12. Per-Sink Defense Mechanisms

| Sink or risk | Primary defense | Additional checks |
| --- | --- | --- |
| SQL data values | JDBC `PreparedStatement`/bind parameters | Authorization, schema, query limits, driver |
| Client-selected SQL table/column names | Allowlist mapping logical names to server-managed SQL structure | Never concatenate arbitrary identifiers |
| Shell command | Avoid shell, invoke Java APIs or fixed operation set | Operation allowlist, `argv` control, process privileges |
| CLI arguments | Validate per CLI contract, forbid arbitrary options | Prevent argument injection, check `--` if supported |
| File read/write | Server-side ID mapping, path policy, file permissions | Symlinks, canonical paths, TOCTOU, authorization |
| Network URL | Endpoint allowlist and egress policy | DNS, IPs, redirects, proxies, scheme/port |
| HTML output | Context-aware output encoding/template autoescaping | Does not substitute for SQL/command safety |
| Logging input | Proper logging APIs, avoid secrets, cap log size | Control chars, multiline logs, and secrets |

A sanitizer is valid only for **a specific sink or context**. For instance, HTML escaping for HTML text nodes is not guaranteed right for JavaScript string literals, URL attributes, or CSS. Similarly, URL encoding is not an SSRF defense.

### Keep the Principle of Least Privilege

Even when injection is prevented, restricting database, filesystem, network, and process permissions remains valuable: if another flaw appears, blast radius can be reduced. Yet **least privilege does not replace fixing dangerous data paths**; it is a defense-in-depth layer.

## 13. A Standalone Compilable and Runnable Java Example

Create `UntrustedDataLab.java`. The code demonstrates **business validation and server-side operation selection**, performing no database queries, shell invocations, or network calls:

```java
import java.util.Locale;

public final class UntrustedDataLab {
    private UntrustedDataLab() {}

    enum ReportKind {
        SUMMARY, DAILY
    }

    static ReportKind parseReportKind(String raw) {
        if (raw == null) {
            throw new IllegalArgumentException("Missing report kind");
        }
        String value = raw.trim().toLowerCase(Locale.ROOT);
        return switch (value) {
            case "summary" -> ReportKind.SUMMARY;
            case "daily" -> ReportKind.DAILY;
            default -> throw new IllegalArgumentException(
                "Unsupported report kind");
        };
    }

    static long parsePositiveId(String raw) {
        if (raw == null || !raw.matches("[1-9][0-9]{0,17}")) {
            throw new IllegalArgumentException("Invalid numeric ID");
        }
        long result = Long.parseLong(raw);
        if (result <= 0) {
            throw new IllegalArgumentException("Invalid numeric ID");
        }
        return result;
    }

    static String validateFileLabel(String raw) {
        if (raw == null ||
                !raw.matches("[A-Za-z0-9_-]{1,40}")) {
            throw new IllegalArgumentException("Invalid file label");
        }
        return raw;
    }

    static String describe(ReportKind kind, long reportId,
            String fileLabel) {
        return switch (kind) {
            case SUMMARY -> "Summary " + reportId + " / " + fileLabel;
            case DAILY -> "Daily " + reportId + " / " + fileLabel;
        };
    }

    public static void main(String[] args) {
        ReportKind kind = parseReportKind(" SUMMARY ");
        long reportId = parsePositiveId("123");
        String label = validateFileLabel("daily_2026");
        System.out.println(describe(kind, reportId, label));

        try {
            parseReportKind("not-supported");
        } catch (IllegalArgumentException ex) {
            System.out.println("Rejected unknown report kind");
        }

        try {
            validateFileLabel("../outside");
        } catch (IllegalArgumentException ex) {
            System.out.println("Rejected path-like label");
        }
    }
}
```

Compile/run with a JDK supporting switch expressions (Java 14+):

```bash
javac UntrustedDataLab.java
java UntrustedDataLab
```

Expected output:

```text
Summary 123 / daily_2026
Rejected unknown report kind
Rejected path-like label
```

Key point: `parseReportKind` returns a **server-controlled enum**, not a string passed to a shell. `parsePositiveId` converts input into a **valid numeric value under the example's policy**. `validateFileLabel` accepts only **a single label**, not a path. Yet these methods **do not automatically guarantee** SQL or OS operations are safe if someone else modifies code consuming the values; proper APIs and authorization are still required at sinks.

### Edge Cases to Test

| Input | Function | Expected result |
| --- | --- | --- |
| `"summary"` | `parseReportKind` | `SUMMARY` |
| `" DAILY "` | `parseReportKind` | `DAILY` |
| `null` | `parseReportKind` | Rejected |
| `"abc"` | `parsePositiveId` | Rejected |
| `"0"` | `parsePositiveId` | Rejected |
| `"12"` | `parsePositiveId` | 12 |
| `"../outside"` | `validateFileLabel` | Rejected |
| `"a-b_09"` | `validateFileLabel` | Accepted |

The ID regex `[1-9][0-9]{0,17}` allows only positive numbers up to 18 digits. That is an **assumed application rule**, not a mandatory template for all IDs. If your domain uses UUIDs, valid 0s, or structured paths, design rules accordingly.

## 14. From Source Code to Bytecode: What Does the Analyzer See?

In Java servlets/Spring, controllers may carry annotations indicating routes and bindings. A **source/AST** analyzer typically sees parameter names and method calls; a **bytecode** analyzer sees `invokeinterface`/`invokevirtual`/`invokestatic` instructions, string operations, and parameter transfers across methods.

Conceptual analysis steps:

```text
Source or bytecode
       |
       v
Call graph + CFG / interprocedural CFG
       |
       v
Mark HTTP source arguments as TAINTED
       |
       v
Propagate through local assignments / heap / calls / returns
       |
       v
Recognize dangerous sink with context-specific rule
       |
       v
Check guards, sanitizer semantics and feasibility
       |
       v
Report source-to-sink trace + assumptions
```

With frameworks, the analyzer must also know runtime-created entry points: HTTP handlers are invoked by containers even when no `main()` in the application directly calls the controller. If the framework model is missing, sources may **go unrecognized**, leading to false negatives. If dependency JARs/classpath entries are missing, the tool may fail to follow call paths or fall back to overly broad summaries.

### Do Not Guess from Tool Names

- One checker might detect "request string concatenated into SQL" using simple syntactic rules.
- Another checker might have **interprocedural taint tracking** covering heaps/aliases/collections.
- Yet another might detect only a few specific sinks and lack models for the HTTP framework you use.

Java tools like SpotBugs, PMD, Error Prone, or code-analysis platforms like Sonar differ in scope and rules by version and configuration. **Do not assume** all perform end-to-end taint tracking or share the same source/sink/sanitizer rules. To know which algorithm produced a specific alert, read the actual rule/plugin documentation.

## 15. Common Causes of False Positives

An alert may not reflect an actual buggy path when:

1. The analyzer merges data from **two different callers**: one tainted input, one constant value, causing the trusted path to be flagged.
2. It fails to recognize **`PreparedStatement` binding** APIs accurately and treats data parameters as SQL text.
3. It ignores validation/allowlist branches, making a reported path **infeasible**.
4. An overly coarse heap/alias model attributes taint from one object to another that cannot alias it.
5. Framework summaries mismatch method overloads or dependency versions.
6. A sanitizer genuinely suits the sink, yet the tool does not recognize its semantics.

**Do not dismiss an alert as a false positive merely because a regex "looks tight."** You must prove the path to the sink is eliminated or the API genuinely separates syntax and data on all relevant branches.

### Example Distinguishing "Safe" and "Risky" Calls

```java
static void query(java.sql.Connection c, String name)
        throws java.sql.SQLException {
    try (java.sql.PreparedStatement ps =
             c.prepareStatement(
                 "SELECT id FROM users WHERE name = ?")) {
        ps.setString(1, name);
        try (java.sql.ResultSet rs = ps.executeQuery()) {
            while (rs.next()) {
                rs.getLong(1);
            }
        }
    }
}
```

If an analyzer raises an SQL injection alert merely because `name` from HTTP is passed to `setString`, verify **whether the rule distinguishes parameter binding from SQL concatenation**. If the same `name` is also used elsewhere to build a dynamic table name, the answer can differ.

## 16. Common Causes of False Negatives

A bug may go unreported because:

1. Controllers/handlers are not marked as HTTP sources due to a missing framework model.
2. Data is stored into **fields, collections, message queues, or databases** and read later at a sink; the analyzer misses indirect flows.
3. The call graph omits callbacks, reflection, proxies, dynamic dispatch, or native code.
4. The analyzer trusts a `@Sanitized` annotation whose implementation does not actually sanitize for the sink.
5. The rule checks only `Statement.executeQuery` while dangerous data flows through another overload or query library.
6. Analysis hits its time/path budget or the file lies out of scope.
7. Missing dependencies/classpath, generated code, or build artifacts differing from the reviewed source.
8. The flaw sits in OS/URL/file operations not defined as sinks in that specific taint rule.

A tool reporting no findings on the cases above **does not prove the entire codebase is safe**; it may simply lack the required rule or framework support.

## 17. Evidence-Based Alert Triage

When seeing "tainted data reaches a sensitive sink," do not start by deleting the rule. Build an **evidence chain**:

| Step | Question | Evidence to collect |
| --- | --- | --- |
| **1. Identify source** | Which HTTP parameter enters? | Route/controller, field name, request origin |
| **2. Identify sink** | Which dangerous API consumes the data? | Method name/overload, line number, operation type |
| **3. Trace propagation** | Through which variables, helpers, fields, or collections? | Call chain, assignments, heap effects |
| **4. Control paths** | Are there guards/branches excluding the dangerous path? | CFG, path conditions, proper validation |
| **5. Tool model** | Which sources/sinks/sanitizers does the analyzer understand? | Rule ID, tool/version, docs/summaries |
| **6. Sink defenses** | Are parameterization, allowlists, or typed APIs used? | Exact code at the action boundary |
| **7. Runtime evidence** | Are safe and edge-case tests valid? | Unit/integration tests, lawful reproduction |
| **8. Conclusion** | True, over-reported, or insufficient evidence? | Trace + assumptions + action |

### Logging Template

```text
Finding / rule ID:
Tool / version:
Commit / JDK / classpath:
HTTP entry point:
Untrusted parameter:
Call chain:
Propagation steps:
Sink API and dangerous argument:
Guards / sanitizers and their exact semantics:
Authorization requirements:
Framework/library/environment assumptions:
Test evidence:
Conclusion: true positive / false positive / needs investigation
Fix or risk acceptance record:
```

**Classify clearly:** "unable to reproduce yet" does not equal false positive. Over HTTP, a bug may require specific request forms, database states, dependency versions, OS types, or user privileges; safe testing must occur in an authorized environment with controlled impact.

## 18. Remediation Workflow by Sink Type

### SQL

Replace string-concatenated `Statement` with `PreparedStatement` and placeholders for **values**. If query structure depends on user requests, map allowed selections to **server-defined SQL fragments**; never let clients provide arbitrary SQL fragments.

### Command/Process

Prefer Java APIs or server-defined tasks. If a process is truly needed, never build shell scripts from requests; validate task type and every `argv` against the child program's contract, fix the executable, minimize privileges, and bound resources. Never treat `ProcessBuilder` alone as proof against argument injection.

### File

Do not accept raw paths when IDs can be used. Restrict file types/operations, path policies, authorization, and filesystem permissions. With genuinely dynamic paths, address canonicalization, symlinks, and races; **lexical normalization is a check step, not a universal solution**.

### Network

Allow only valid endpoints; control scheme/host/port, DNS, redirects, and egress. Never let a server's HTTP client connect arbitrarily to internal networks or sensitive resources.

### After Fixing

Re-run tests, build, and analyzer on the **same commit/rule set**, documenting taint-path changes, edge cases, and regression tests. An alert disappearing because the sink was properly fixed is good; an alert disappearing due to suppression, timeouts, or narrowed scope **does not prove** the risk is resolved.

## 19. IDE, Build, and CI: Keeping Analysis Reproducible

| Environment | What to do | Limitations to remember |
| --- | --- | --- |
| **IDE** | Follow source→sink traces, navigate call hierarchy, inspect rules | IDE may lack full classpath/generated code |
| **Build** | Scan exact modules, dependencies, and bytecode/source of the release build | May omit code outside compile targets |
| **CI** | Pin rule sets, quality gates, and baselines; save reports with commit | Caching and exclusions can mask differences between scans |
| **Integration test** | Test routing, binding, JDBC/OS sandboxes, and authorization | Proves behavior only for executed inputs/environments |
| **Production logging** | Observe real errors, audit access per security policy | Avoid logging secrets/sensitive input; logging is not proof |

Information to record when a finding differs between IDE and CI:

1. JDK, source/target release, compiler, and annotation processors.
2. Tool, plugin version, rule ID, and taint source/sink configurations.
3. Classpath, dependency versions, generated sources, and framework models.
4. Commit, branch, analyzed artifact, and exclusion scope.
5. Runtime duration, timeouts, path budgets, caches, and completed/incomplete scan status.
6. Deployment setup: whether the controller/route is actually wired, and DB driver/OS/network policies.

Do not assume two tools disagree because one is "smarter" if they are actually scanning different scopes and classpaths.

## 20. Practice Exercises

### Exercise A — Drawing an HTTP → SQL Taint Trace

Given:

```java
String keyword = request.getParameter("q");
String cleaned = keyword == null ? "" : keyword.trim();
String sql = "SELECT id FROM products WHERE title = '" + cleaned + "'";
statement.executeQuery(sql);
```

1. Identify the source, propagation steps, and sink.
2. Does handling `null` and `trim()` eliminate SQL injection? Explain.
3. Rewrite the sink using a prepared statement and one `?` for the `title` value.
4. Are separate catalog-view authorization checks or query limits needed?

### Exercise B — Do Not Confuse Issue Types

Examine four inputs:

```text
?name=...
?file=...
?targetUrl=...
?task=...
```

For each input, state **one matching sink** (SQL, file, network, process) and **an appropriate defense**. Why cannot the same alphanumeric regex be a universal solution for all operations?

### Exercise C — Aliasing in Taint Analysis

For `assemble(raw)` in Section 10, draw:

```text
rho(builder) = @B
rho(same)    = @B
heap(@B).content taint = ?
```

Explain why after `addUserText(same, raw)`, `builder.toString()` can be tainted despite no `builder = raw` statement.

### Exercise D — Guards Prove Only Their Exact Property

Given:

```java
if (userId == null) {
    throw new IllegalArgumentException("Missing id");
}
String sql = "SELECT * FROM users WHERE id='" + userId + "'";
statement.executeQuery(sql);
```

Which bug class does the guard eliminate? Why can `userId` not automatically be treated as safe for SQL? If the domain uses numeric IDs, how should types and APIs be designed?

### Exercise E — Paths and Symlinks

Explain the difference among `Path.normalize()`, `Path.startsWith(root)`, `toRealPath()`, and filesystem permissions. Why can a check-then-read still face **TOCTOU** if another party can modify paths/symlinks?

### Exercise F — Shell vs. CLI Arguments

Contrast two strategies:

```java
// UNSAFE: input is inserted into a shell script.
new ProcessBuilder("sh", "-c", "tool " + userInput).start();

// No shell, yet argv still must be validated for tool.
new ProcessBuilder("/usr/bin/tool", userInput).start();
```

Why does the second case remove one layer of shell syntax without automatically solving **argument injection**? Propose a Java API or server-defined task enum.

### Exercise G — Distinguishing False Positives and False Negatives

An analyzer flags a query using `PreparedStatement#setString` as "having untrusted data." What will you examine before calling it a false positive? Conversely, if a Spring route uses a repository through an unmodeled callback and raises zero alerts, why is that not proof of safety?

### Exercise H — Verifying a Finding in a Project

Pick **one real alert** from a Java tool or construct a simulated example if the project has none. Record:

| Field | Content |
| --- | --- |
| HTTP source | Entry point and input name |
| Propagation | Variables/functions/fields/callbacks that carried data |
| Sink | API, argument, and context needing protection |
| Guard | Path conditions and properties checked |
| Fix | Appropriate mechanism at the sink |
| Evidence | Tests, code review, and analyzer configuration |
| Verdict | True positive / false positive / needs investigation |

Do not fabricate rule IDs, claims about internal tool algorithms, or conclusions that "scanning found nothing so no bugs exist."

## 21. Common Misconceptions

1. **"An HTTP parameter after login is trusted."** Logging in does not make client-entered strings safe for SQL, files, or shells.
2. **"All data from HTTP creates vulnerabilities."** A dangerous sink and a feasible path are required.
3. **"`trim()` or `toLowerCase()` is a sanitizer for every sink."** Those are data transformations, not universal injection defenses.
4. **"Having a regex makes prepared statements unnecessary."** SQL values should still be bound via the proper API.
5. **"`PreparedStatement` solves authorization on its own."** No: queries still need access-control policies.
6. **"`ProcessBuilder` always prevents all command injection."** It avoids shell interpretation when passing direct `argv`, yet argument injection and dangerous operations remain possible.
7. **"`Path.normalize()` guarantees the real file stays under root."** Symlinks and races must be addressed.
8. **"A URL valid under a regex can be connected to safely."** SSRF concerns real network targets and egress policies.
9. **"Taint does not propagate through mutable objects."** Heaps, aliases, and collections can propagate data indirectly.
10. **"A taint alert guarantees a successful exploit."** A finding is model-based data-path info that needs verification.
11. **"No findings means every route, framework, and library was checked."** Scopes/call graphs may have gaps.
12. **"An HTML sanitizer can be shared with SQL."** Sink-specific encoding and parameterization differ.
13. **"Only check controllers, not repositories."** Issues frequently arise in how data is consumed at the sink.
14. **"If an alert disappears after suppression, the code is fixed."** Suppression changes reporting only.
15. **"Every tool traces HTTP across all callbacks."** Coverage depends on rules, versions, and framework models.

## 22. End-of-Lesson Self-Check Questions

1. What are source, propagation, and sink in an HTTP → SQL flow?
2. Why can untrusted data reside in a database rather than only in the current request?
3. Which property does `String.trim()` address and which does it not?
4. Why does `PreparedStatement` with bound parameters differ from concatenating `name` into a query string?
5. Why must an allowlist be used for SQL table/column names when business logic allows dynamic selection?
6. How does invoking `sh -c` differ from invoking `ProcessBuilder` with separated `argv`?
7. Can argument injection exist without a shell? What must be done to prevent it?
8. When receiving a filename over HTTP, why is `normalize()` alone still insufficient?
9. Why does a client-supplied URL pose an SSRF risk even when syntactically valid?
10. How do aliases and heap effects make taint flow through `StringBuilder` harder to analyze than local assignments?
11. Why is checking `input != null` not evidence against SQL injection?
12. How can context sensitivity and method summaries reduce false positives?
13. If a Spring handler or JDBC overload is unmodeled, what can happen?
14. When a finding has an `UNSAT` path condition, what can you conclude and where do model limits lie?
15. Why can safety not be inferred solely from a tool emitting zero alerts?
16. To reproduce an alert between IDE and CI, which details should be recorded?
17. If policy requires returning only the current user's data, do anti-injection measures prove that policy?
18. After fixing a sink, what must regression tests and static analysis reports demonstrate?

**Remember:** When analyzing **the path from an HTTP parameter to a query or system operation**, always identify the **untrusted source, each data propagation step, path conditions, and the exact sink**. Taint does not vanish through assignments, string normalization, or mutable objects. Defenses must match **sink semantics**: bind SQL values, avoid shells and constrain CLI arguments, use IDs/allowlists and filesystem policies for files, and use allowlists/egress controls for network URLs. Static analyzers supply valuable evidence, yet depend on framework/library models, CFGs, heaps, scope, and budgets; therefore cross-check with tests, reviews, and deployment configurations before classifying alerts or declaring safety.
