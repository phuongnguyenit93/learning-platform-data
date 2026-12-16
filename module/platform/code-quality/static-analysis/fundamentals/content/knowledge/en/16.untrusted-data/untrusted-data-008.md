# Why a Suspicious Data Path Alone Is Not Enough to Conclude Exploitability

## Learning Objectives

A taint analysis tool reports that data from a request can reach an SQL query, OS command, file path, or HTML output. That is an important signal, yet **a suspicious data-flow path does not by itself prove an attacker can exploit a vulnerability**. You must determine whether the data is genuinely controlled by an untrusted actor, whether the path is feasible under real execution conditions, in what context the receiving site interprets the data, and whether appropriate defenses lie between source and sensitive point.

This lesson belongs to the **Untrusted Data** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. It connects data-flow principles, call graphs, path conditions, source/sink/sanitizer models, and reading security alerts in Java. The focus is on evaluating **exploitability** rigorously with evidence, rather than treating every taint alert as a confirmed vulnerability.

After this lesson, you will be able to:

- Distinguish **data source**, **sink**, **taint propagation path**, and **exploitation conditions**.
- Assess how much control an attacker has over the data, whether it can reach the sink under the deployment configuration, and in what context the sink interprets the data.
- Distinguish **validation**, **encoding**, **sanitization**, and **parameterization**; understand why there is no single "sanitize everything" function.
- Identify limits from path feasibility, aliasing, call graphs, reflection, libraries, configuration, privileges, and deployment environments.
- Read SQL injection, XSS, command injection, path traversal, and SSRF alerts accurately in Java code.
- Classify alerts as confirmed vulnerabilities, conditional risks, evidenced false positives, or insufficient data to conclude.
- Build a safe verification workflow through reviews, controlled testing, and IDE/build/CI configuration.

## 1. What Does a Taint Path Say?

**Taint analysis** tracks data originating from locations marked untrusted, across assignments, calls, transformations, and data structures, to places where security impact can occur.

Three basic concepts:

- **Source:** point where data enters analysis scope and receives an untrusted label, e.g., HTTP parameters, headers, cookies, message queues, uploaded files, or data from external systems.
- **Sink:** operation where data can affect syntax, privileges, or sensitive actions, e.g., executing SQL, launching processes, building HTML, accessing files, or sending HTTP requests.
- **Propagation:** how taint labels spread across variables, fields, parameters, return values, collections, objects, and method calls.

Example:

```java
static void search(HttpServletRequest request,
                   Connection connection) throws SQLException {
    String name = request.getParameter("name"); // source
    String sql = "SELECT id FROM users WHERE name = '" + name + "'";
    Statement statement = connection.createStatement();
    statement.executeQuery(sql);                // sink
}
```

An analyzer can construct the path:

```text
request.getParameter("name")
    → name
    → SQL string concatenation
    → statement.executeQuery(sql)
```

This path shows **labeled data from the source can influence the sink argument**. That is evidence requiring investigation. It does not yet fully answer:

- Is the endpoint exposed to attackers?
- Can an attacker send requests and control the `name` field?
- Are there validations, encodings, parameterizations, or constraints unmodeled by the analyzer?
- Is the call path feasible under the deployment configuration being evaluated?
- What SQL semantics does the sink actually apply to the string?
- What privileges does the database account hold, and what impact could occur?

### 1.1. Taint Is an Analysis Label, Not an "Evil" Property of a String

A tainted string does not necessarily contain a malicious payload. For example, a user-entered display name is still untrusted data, yet can be handled safely if passed as an **SQL parameter value** or encoded for the right HTML context.

Conversely, a string not marked tainted by an analyzer can still be dangerous if:

- The source was not declared.
- Data arrived via reflection, native code, libraries, or an unmodeled channel.
- Taint was dropped by a bogus sanitizer or misconfiguration.
- Sensitive/privileged data enters a sink unsafely without matching the taint kind checked by the rule.

Thus, **"tainted" does not mean "malicious,"** and **"untainted" in a report does not mean "proven safe."**

## 2. From Data Path to Exploitability

A source-to-sink path typically becomes exploitable only when multiple favorable conditions hold simultaneously. It can be evaluated via six questions:

1. **Attacker control:** can an untrusted actor influence data at the source, and which part do they control?
2. **Reachability:** can the entry point and branches leading to the sink execute in the real configuration?
3. **Data semantics:** is data reaching the sink still interpreted as syntax/commands/paths/network destinations, or separated into a safe value?
4. **Effective defenses:** are validation, encoding, parameterization, allowlists, or other controls actually applied along every relevant path?
5. **Environment and privileges:** under which permissions does the sink run, where does it connect, and what network/file/process restrictions apply?
6. **Impact:** if conditions align, what could the consequences be and what mitigations exist?

```mermaid
flowchart TD
    S["Source: input data"] --> C{"Attacker-controlled?"}
    C -->|"No or constrained"| R["Assess control level and origin"]
    C -->|"Possible"| P{"Path to sink feasible?"}
    P -->|"No within proven scope"| F["Possibly non-exploitable alert in scope"]
    P -->|"Possible"| D{"Context-right defenses on all paths?"}
    D -->|"Yes, with evidence"| M["Re-evaluate sink and defense effectiveness"]
    D -->|"No or unclear"| K["Inspect sink, environment, and privileges"]
    K --> I["Assess impact and verify under control"]
```

This diagram is a **triage framework**, not a mathematical formula asserting every bug must follow six steps in one strict order. You might spot an impossible condition early; or a source not directly created by an attacker might still be indirectly controlled through stored data or configuration.

### 2.1. Attacker Control Takes Many Forms

| Scenario | What can the attacker control? | What to verify |
| --- | --- | --- |
| Request parameter | Can send values within protocol and server limits | Authentication, authorization, validation, size limits |
| HTTP header/cookie | Can set or modify certain headers/cookies | Does a proxy overwrite them, where are headers trusted from |
| Database data | Can influence indirectly via data-writing features | Who can write, is data imported externally |
| File in shared directory | Can alter contents or filename | Write permissions, symlinks, file-processing jobs, read timing |
| Message queue | Can send messages directly or via another service | Authorized producers, schemas, signatures, tenant isolation |
| Deployment config | Can affect env vars or secrets in some environments | Who manages config, deploy permissions, artifact origin |
| Internal value | May be computed from multiple inputs | Formulas, invariants, state, and call paths |

**Do not evaluate sources solely by API name.** `getParameter()` is usually an untrusted source in web applications, yet a method reading a string from a database may also need treatment as a source if the database stores user-entered content. Conversely, tightly controlled internal configuration may have a different threat model from public requests.

### 2.2. Attackers Do Not Necessarily Control the Whole String

Example:

```java
String tenant = authenticatedUser.getTenantId();
String reportId = request.getParameter("reportId");
String fileName = tenant + "/" + reportId + ".csv";
```

An attacker can control `reportId`, though not necessarily `tenant`. Still, if `reportId` can contain path separators or navigation segments, it can still influence the final path. Analysis should track **which segment is controlled by whom**, rather than just tagging the entire string as "user input."

An analyzer may collapse the whole string into a single taint label, losing the distinction between trusted and untrusted parts. That typically makes alerts more conservative.

## 3. Reachability: Paths in the Call Graph May Not Be Actual Runtime Paths

A static analyzer may construct a conservative call graph, adding extra edges to cover all potential call targets. A source-to-sink path found on that call graph is a **path possible under the model**, not guaranteed to exist in a specific deployment configuration.

Example:

```java
interface QueryExecutor {
    void execute(String query);
}

final class LoggingExecutor implements QueryExecutor {
    public void execute(String query) {
        System.out.println(query);
    }
}

final class JdbcExecutor implements QueryExecutor {
    public void execute(String query) throws SQLException {
        try (Connection connection = dataSource.getConnection();
             Statement statement = connection.createStatement()) {
            statement.execute(query);
        }
    }
}
```

`QueryExecutor.execute` has two implementations. A call site may invoke it via the interface:

```java
static void run(QueryExecutor executor, String input) {
    executor.execute(input);
}
```

If the analyzer does not know the dependency-injection configuration, it may treat both implementations as possible targets. A path to the SQL sink inside `JdbcExecutor` may be reported even when the environment under review only wires `LoggingExecutor`.

However, do not rely on a single test or local setup to exclude `JdbcExecutor` from production scope. Require evidence from runtime configuration, module wiring, containers, profiles, and actual deployment setups.

### 3.1. Branch Conditions Can Make Paths Infeasible

```java
static void maybeExecute(boolean enabled, String input) {
    if (enabled && input == null) {
        return;
    }

    if (enabled && input != null) {
        executeSafely(input);
    }
}
```

A path-sensitive analyzer can track `enabled` and `input != null` across branches. An analysis that merely merges states can lose correlation and fabricate impossible combinations.

With many branches, path conditions become complex. Symbolic execution or SMT can check path-condition feasibility, yet remains subject to data-type models, heap models, calls, and solver limits.

### 3.2. Limits from Loops and Recursion

If an executor unrolls loops only up to a bound, deeper paths may never be explored. Likewise, call-stack depth limits can miss paths passing through many helpers or recursion.

A report stating "no source-to-sink path found" holds only within the **explored scope and executed rules**. If the tool stopped due to timeouts or resource limits, keep the status inconclusive.

### 3.3. Reflection, Callbacks, and Dynamic Code

Java can invoke methods via reflection, proxies, service loaders, callbacks, event listeners, or dynamic class loading. If the call graph misses those targets, a real path can be missed. If the call graph adds too many targets, spurious paths can appear.

Check:

- Does the framework register handlers/controllers via annotations or configuration?
- Does reflection take class/method names from external data?
- Are callbacks invoked synchronously or asynchronously?
- Do libraries include native methods or plugin extensions?
- Does production configuration differ from test/local?

## 4. Sinks Determine the Context Interpreting Data

A string is dangerous only relative to a **usage context**. Untrusted strings passed into SQL, HTML, shells, file paths, or URLs have different protection requirements.

| Sink | What data can affect | Common appropriate defenses |
| --- | --- | --- |
| SQL query | SQL syntax or query values | Prepared statements/parameterized queries; allowlists for identifiers |
| HTML text | Content interpreted by browsers | HTML context encoding or template auto-escaping |
| HTML attribute | HTML attribute value | Attribute encoding and attribute constraints |
| JavaScript context | JavaScript code or literals | Avoid dynamic inline scripts; encoding for exact JS context |
| Shell/command | Program name and arguments/commands | Process API with argument list, allowlists, avoid shells |
| File path | File path/object accessed | Server-side path policy, canonical/real path checks, filesystem permissions |
| HTTP destination | Host, scheme, port, and redirects | Destination allowlist, DNS/IP validation, egress controls |
| LDAP/XML/Expression | Target language syntax | Parameterized APIs or context-right encoders/parsers |

An encoding function built for HTML is not automatically safe for JavaScript, SQL, or shells. **There is no single sanitizer shared across all sinks.**

## 5. Distinguishing Validation, Encoding, Sanitization, and Parameterization

These terms are often conflated yet have distinct objectives.

### 5.1. Validation — Does Data Meet Input Rules?

Validation checks whether data lies in an accepted domain.

Example of a fixed-format order ID:

```java
private static final Pattern ORDER_ID =
        Pattern.compile("[A-Z0-9]{8}");

static String requireOrderId(String raw) {
    if (raw == null || !ORDER_ID.matcher(raw).matches()) {
        throw new IllegalArgumentException("Invalid order id");
    }
    return raw;
}
```

This allowlist fits if the contract genuinely specifies order IDs as 8 uppercase alphanumeric characters. If valid IDs contain hyphens or other lengths, validation will reject legitimate data. Therefore, rules must derive from **business specifications**, not an arbitrary regex.

Good validation typically includes:

- Explicitly defined allowed value domains.
- Default rejection of unrecognized forms when appropriate to the contract.
- Checking at data-ingestion boundaries.
- Re-checking at protected boundaries if data can mutate or arrive via alternate channels.
- Separating valid format from permission to perform the action.

### 5.2. Encoding — Representing Data Safely in One Context

Encoding transforms data into a representation the target context interprets as **data** rather than active syntax. Encoding must match the exact usage site.

HTML text example with OWASP Java Encoder:

```java
import org.owasp.encoder.Encode;

static String renderName(String name) {
    return "<p>" + Encode.forHtmlContent(name) + "</p>";
}
```

This encoder is for **HTML content**. Do not assume it fits when placing data inside:

- HTML attributes.
- Inline JavaScript.
- CSS.
- URLs.
- An HTML fragment intentionally permitting markup.

Each context has its own encoding rules. Best practice is using an auto-escaping template engine in the right mode and avoiding dynamic data insertion into script/style contexts.

### 5.3. Sanitization — Transforming to Remove or Neutralize a Specific Risk

Sanitization is an intentional transformation. It is reliable only when you know:

- The sink type and target context.
- Which syntax or structures must be neutralized.
- Whether the sanitizer library and configuration fit.
- Whether post-sanitization data gets concatenated further or interpreted in another context.

For instance, `trim()` removes only leading/trailing whitespace per method semantics; it is **not** an SQL, HTML, or shell sanitizer.

An HTML filter allowing a subset of tags may suit rich text, yet cannot automatically protect JavaScript or URLs. Sanitizers can also be misconfigured or outdated.

### 5.4. Parameterization — Separating Data from Query/Command Structure

For SQL, the preferred way is passing values as parameters rather than splicing directly into the query:

```java
static List<String> findUsers(Connection connection, String name)
        throws SQLException {
    String sql = "SELECT username FROM users WHERE username = ?";

    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setString(1, name);

        try (ResultSet rows = statement.executeQuery()) {
            List<String> result = new ArrayList<>();
            while (rows.next()) {
                result.add(rows.getString("username"));
            }
            return result;
        }
    }
}
```

Here `name` is passed as a **parameter value**, not concatenated into SQL syntax. Still, parameterization does not automatically protect table names, column names, or SQL keywords if built dynamically via strings. Structural elements like sort direction or column names generally must be chosen from a **fixed allowlist**.

```java
private static final Map<String, String> SORT_COLUMNS = Map.of(
        "created", "created_at",
        "name", "username"
);

static String sortColumn(String requested) {
    String column = SORT_COLUMNS.get(requested);
    if (column == null) {
        throw new IllegalArgumentException("Unsupported sort field");
    }
    return column;
}
```

Never place request values directly into `ORDER BY`; use an allowlist key to select a code-defined identifier.

## 6. SQL Injection: Suspicious Paths and Exploitation Evidence

### 6.1. Risky Pattern

```java
static ResultSet search(Connection connection, String query)
        throws SQLException {
    String sql = "SELECT id FROM products WHERE name LIKE '%"
            + query + "%'";
    Statement statement = connection.createStatement();
    return statement.executeQuery(sql);
}
```

If `query` comes from a request and can contain attacker-controlled content, it directly affects SQL structure. The source-to-sink path is suspicious and must be treated as a serious security risk.

### 6.2. Parameterized Fix

```java
static List<Long> search(Connection connection, String query)
        throws SQLException {
    String sql = "SELECT id FROM products WHERE name LIKE ?";
    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setString(1, "%" + query + "%");

        try (ResultSet rows = statement.executeQuery()) {
            List<Long> ids = new ArrayList<>();
            while (rows.next()) {
                ids.add(rows.getLong("id"));
            }
            return ids;
        }
    }
}
```

The `LIKE` parameter still carries wildcard semantics `%` and `_`. If business rules require literal matching, escape wildcard characters per SQL/driver rules and specify a matching `ESCAPE` clause. **Parameterization protects the syntax boundary**, without deciding search semantics by itself.

### 6.3. What to Check Before Concluding Exploitability

- Does `query` come from an attacker-controlled endpoint or source?
- Is the endpoint accessible in production?
- Is there authorization or validation making the path infeasible?
- Is the string passed to `PreparedStatement` or concatenated into `Statement`?
- Are table/column names or other syntax parts taken from the request?
- Which read/write/delete privileges does the database account hold?
- Did the analyzer accurately model JDBC wrappers, helpers, and query builders?

Once it is confirmed that attacker-controlled data can affect SQL syntax at an executed sink, that is a well-founded vulnerability. You do not need to prove every payload or exploit production to prioritize fixing it.

## 7. XSS: Same Data, Multiple Output Contexts

Cross-site scripting occurs when data is placed into content interpreted unsafely by browsers, allowing unintended content to become markup or script.

```java
static String page(String displayName) {
    return "<h1>Welcome " + displayName + "</h1>";
}
```

If `displayName` is user-controlled, direct concatenation into HTML is a risky pattern.

### 7.1. Encode for HTML Text Context

```java
import org.owasp.encoder.Encode;

static String page(String displayName) {
    return "<h1>Welcome " + Encode.forHtmlContent(displayName) + "</h1>";
}
```

This encoder is for **HTML content**. Do not assume it fits when placing data inside:

- HTML attributes.
- Inline JavaScript.
- CSS.
- URLs.
- An HTML fragment intentionally permitting markup.

Each context has its own encoding rules. Best practice is using an auto-escaping template engine in the right mode and avoiding dynamic data insertion into script/style contexts.

### 7.2. Encoding Is Not Access Control

A properly encoded display name can still hold sensitive data the user is not authorized to see. XSS prevention and authorization are two separate properties.

An analyzer finding taint to HTML output does not prove the data is sensitive or whether the viewer has access rights. Conversely, passing an authorization check does not prevent XSS if content is rendered unsafely.

### 7.3. When Might an Alert Be a False Positive?

For example, a template engine escapes by default, yet the analyzer lacks understanding of the template boundary or encoding helper. It may report a taint path to the response even though data was properly encoded **before the exact sink context**.

To conclude false positive, verify:

- The exact encoder matches the context.
- Data is not subsequently decoded or concatenated after encoding.
- The template does not mark the content raw/unescaped.
- The final sink is genuinely HTML text rather than another context.
- Production template configuration matches what was reviewed.

## 8. Command Injection: Distinguishing Arguments from Shell Syntax

An application may invoke an external program:

```java
static Process runReport(String fileName) throws IOException {
    String command = "report-tool --input " + fileName;
    return Runtime.getRuntime().exec(command);
}
```

The data path from `fileName` to the command string is suspicious. Examine how the API tokenizes and how the executable interprets arguments. If the application uses a shell or shell wrapper, data can alter command syntax.

### 8.1. Use Argument Lists Instead of Concatenated Command Strings

```java
static Process runReport(Path inputFile) throws IOException {
    ProcessBuilder builder = new ProcessBuilder(
            "report-tool",
            "--input",
            inputFile.toString()
    );
    return builder.start();
}
```

`ProcessBuilder` takes the executable and each argument separately; it does not pass the whole list through a shell as a single command string. This eliminates a layer of shell interpretation in standard usage.

However, **argument separation does not replace validation**:

- `report-tool` may treat an argument starting with `-` as an option.
- The invoked program may have its own language or syntax.
- Users might select an unauthorized file.
- The path to the executable must also be trustworthy.
- If the executable itself is `sh`, `cmd.exe`, or a shell, arguments can still be interpreted as scripts accordingly.

### 8.2. Allowlists and Execution Privileges

If only a few report types are valid, map request values to fixed options in code. Never let users arbitrarily choose executables or sensitive options. Use configured absolute paths for trusted programs where appropriate, limit child-process privileges, and avoid running under over-privileged accounts.

A taint alert to `ProcessBuilder` must distinguish **argument data** from **shell command syntax**; an overly coarse sink model may flag every argument as if it were command injection, yet data can still cause option injection or unintended file access.

## 9. Path Traversal: Path Strings Alone Are Not Enough to Assess File Access

```java
static byte[] readDocument(Path root, String name) throws IOException {
    Path file = root.resolve(name);
    return Files.readAllBytes(file);
}
```

If `name` is request-controlled, attackers may steer resolution outside the intended directory. This is a suspicious data path from source to filesystem sink.

### 9.1. Constraining Paths Under a Root Directory

A basic defense normalizes and checks path containment:

```java
static Path resolveUnderRoot(Path root, String suppliedName)
        throws IOException {
    Path realRoot = root.toRealPath();
    Path candidate = realRoot.resolve(suppliedName).normalize();

    if (!candidate.startsWith(realRoot)) {
        throw new SecurityException("Path escapes root");
    }

    return candidate;
}
```

`Path.startsWith` compares by path components; do not replace it with string checks like `candidate.toString().startsWith(root.toString())`. For example, directory names sharing a prefix can fool naive string checks.

This remains only one layer of control. If attackers can create symlinks inside the directory tree, or files change between check and open, `normalize()` and lexical path comparison are insufficient to ensure the real filesystem object resides under `root`.

### 9.2. Symlinks and TOCTOU

To evaluate more thoroughly, examine:

- Can attackers create symlinks in the root or subdirectories?
- Can files be swapped after checking and before opening?
- Should `toRealPath()` be called on existing targets and checked against real paths?
- Can directory-handle relative APIs/`SecureDirectoryStream` be used on supported filesystems?
- Do OS process permissions restrict access outside the root?

When creating new files, server-generated filenames and storage directories unmodifiable by attackers typically reduce risk surface. Never treat a short `normalize()` snippet as a general proof against all path traversal.

### 9.3. File Uploads: Original Filenames Should Not Become Trusted Storage Names

Browser-submitted filenames can contain paths, special characters, or misleading values. Good design generates random storage names or server-controlled IDs, stores display names separately, validates content type and size, and stores files outside the web root or in an isolated area.

Filename validation does not replace filesystem permissions and download access controls.

## 10. SSRF: URL Data Influencing Outbound Connection Targets

Server-side request forgery occurs when a server sends requests to targets an attacker can influence, leading to access to internal networks, admin services, or unintended resources.

Suspicious example:

```java
static HttpResponse<String> fetch(String address)
        throws IOException, InterruptedException {
    HttpClient client = HttpClient.newHttpClient();
    HttpRequest request = HttpRequest.newBuilder(URI.create(address))
            .GET()
            .build();
    return client.send(request, HttpResponse.BodyHandlers.ofString());
}
```

If `address` comes from a request and the server connects, an attacker can influence the network target. Yet destination policies, DNS, redirects, proxies, egress, and environment config must also be checked.

### 10.1. Why Checking Only the URL String Is Insufficient

A URL can involve:

- Unwanted schemes.
- Hosts in alternative representations.
- Disallowed ports.
- Hostnames resolving to internal network addresses.
- Redirects pointing elsewhere.
- DNS changing between validation and connection time.
- Userinfo or authority syntax causing parser confusion.

Never use a simple regex to decide whether a URL is safe.

### 10.2. Defense Layers

- Permit only required schemes, typically HTTPS when business logic allows.
- Use a trusted-config allowlist of hostnames/targets rather than accepting arbitrary user hosts.
- Parse URLs with standard `URI`/APIs and check host, port, userinfo, and path per policy.
- Resolve and check IP addresses against network policies; account for DNS rebinding and connection timing.
- Disable automatic redirects or re-validate each redirect target.
- Use egress firewall/proxy policies to block disallowed network ranges.
- Cap timeouts, response sizes, and content types; prevent external requests from tying up unbounded resources.

Application-level hostname checks do not replace infrastructure egress controls. In particular, if DNS can change after checking, design to ensure the actual connected address still obeys policy.

## 11. Taint Paths Do Not Replace Authorization Checks

Consider an endpoint:

```java
static Order getOrder(String orderId) {
    return orderRepository.findById(orderId);
}
```

`orderId` from a request may pass safely into a parameterized query with zero SQL injection. Yet if the endpoint does not check whether the user is permitted to view that order, a **broken access control / IDOR** bug can still exist.

This is a different property from taint:

- Taint asks whether data affects sink syntax/behavior unsafely.
- Authorization asks **whether the current principal has permission to perform the action on the specific object.**
- Tenant isolation asks whether data is accessed across tenants.
- Authentication asks whether identity was established reliably.

Service-layer permission check example:

```java
static Order getOrderForUser(String orderId, UserPrincipal user) {
    Order order = orderRepository.findById(orderId);

    if (!order.getTenantId().equals(user.tenantId())) {
        throw new AccessDeniedException("Not allowed");
    }

    if (!order.getOwnerId().equals(user.userId())
            && !user.hasRole("ORDER_ADMIN")) {
        throw new AccessDeniedException("Not allowed");
    }

    return order;
}
```

This example illustrates one policy only. Production apps must handle missing orders, null checks, tenant-scoped admin roles, and avoiding information leaks via response differences where required by security policy.

A taint analyzer may stay silent because `orderId` reaches no dangerous sink, even while an authorization flaw exists. Dedicated access-control rules and tests are required.

## 12. Sanitizers Must Match the Sink and Usage Position

Marking a method as a sanitizer in analyzer config can clear taint from data after the call. If marked too broadly or with wrong semantics, the tool can **miss real alerts**.

Example:

```java
static String clean(String value) {
    return value.trim();
}
```

If tool config treats `clean()` as an SQL sanitizer, taint paths get severed even though `trim()` removes no dangerous SQL syntax. That is a serious configuration mistake.

### 12.1. Context-Specific Sanitization

| Context | Protection example | Must not be inferred |
| --- | --- | --- |
| SQL value | Prepared statement parameter | Dynamic SQL identifiers are automatically safe |
| HTML text | HTML content encoding or template auto-escape | JavaScript/URL/attribute contexts are also safe |
| HTML attribute | Attribute encoding and attribute-name control | Value can be placed in arbitrary event handlers |
| URL component | URI component encoding and scheme/host allowlist when needed | Target URL is trustworthy |
| Shell | Argument list, executable/argument allowlists | Child program has no option injection |
| Filesystem | Path policy, canonical/real paths, and access permissions | Symlinks/TOCTOU are eliminated |
| LDAP/XML | Parameterized APIs or grammar-right encoders/parsers | SQL/HTML sanitizers can substitute |

**Encoding and validation play different roles.** Encoding prevents data from becoming syntax in one context; validation bounds value domains; parameterization separates syntax from data; authorization enforces permissions. Never substitute one for all.

### 12.2. Taint Can Return After a Sanitizer

Example:

```java
String encoded = Encode.forHtmlContent(userInput);
String output = encoded + "<script>" + anotherInput + "</script>";
```

The first value may be properly encoded for HTML text, yet `anotherInput` remains unsafe in JavaScript context. Moreover, if an encoded string gets decoded or moved into another context, the old "safe" label no longer holds.

A good taint model tracks **which context is protected**, not merely a boolean `sanitized=true` for the entire string.

## 13. Path Feasibility and SMT: When Is a Taint Path Spurious?

Suppose an analyzer reports input reaching a sink in a branch:

```java
static void process(String input, boolean trustedMode) {
    if (trustedMode) {
        return;
    }

    if (!trustedMode && input != null) {
        execute(input);
    }
}
```

A path-conditional analysis can express:

```text
PC = (trustedMode == false) AND (input != null)
```

If a caller adds a constraint that `trustedMode` is always `true`, this path is infeasible **within that caller's scope**. A global call graph may lack that constraint and still report it.

### 13.1. Solver Results Must Be Read Relative to the Query

If a symbolic executor queries `PC AND badCondition`:

- **SAT:** a solution exists in the model; yields candidate inputs and a path to verify.
- **UNSAT:** no violating solution exists for the encoded formula.
- **UNKNOWN:** the solver could not decide.

UNSAT rules out a violation only when **paths, semantics, and assumptions are modeled completely**. If the executor did not explore all branches, or skipped reflection/callbacks, an UNSAT query does not prove the entire application safe.

### 13.2. When Should Something Be Called a False Positive?

Classify as false positive only with **concrete evidence**, such as:

- The path has contradictory conditions and is proven infeasible.
- Data is parameterized/encoded for the exact context, with no subsequent step stripping protection before the sink.
- The reported call target cannot be selected under verified production config.
- The source is actually not attacker-controlled in the threat model, with evidence of data origin/permissions.
- The rule misunderstands a wrapper/framework whose contract and behavior have been verified.

"It didn't happen in my tests" or "I don't think users can send that string" is insufficient to conclude false positive.

### 13.3. When Must Status Remain Undetermined?

- The analyzer stopped due to timeout or memory limits.
- Actual production configuration is unknown.
- Source/sink/library models are missing.
- Reflection or dynamic dispatch remains unresolved.
- Sanitizer semantics are unclear.
- Unable to reproduce due to missing environment while path infeasibility remains unproven.

In these cases, mark **inconclusive / needs investigation**, rather than flipping to "safe."

## 14. Verifying with Controlled Tests

Tests can help confirm a buggy path, yet passing tests do not prove all paths safe. Design tests around **properties and exploitation conditions**, not merely a single arbitrary input string.

### 14.1. Testing Parameterized SQL

```java
@Test
void searchTreatsInputAsValue() throws Exception {
    // Use an isolated test database or appropriate mock.
    // Verify query keeps placeholder and input is bound separately.
}
```

Tests should verify how the repository calls JDBC or run integration tests against a test database. Do not just assert loosely on a final SQL string without proving the value is bound separately.

### 14.2. Testing Path Policies

```java
@Test
void rejectsPathOutsideStorageRoot() throws Exception {
    Path root = tempDirectory.resolve("uploads");
    Files.createDirectories(root);

    assertThrows(SecurityException.class,
            () -> resolveUnderRoot(root, "../outside.txt"));
}
```

This test verifies one basic traversal case against the policy function. It does not cover symlinks, race conditions, or real filesystem permissions. Those require appropriate tests and environment configuration.

### 14.3. Testing Authorization Separately from Taint

```java
@Test
void userCannotReadAnotherUsersOrder() {
    // Create two users/tenants and an order belonging to the other user.
    // Call service with an unauthorized principal.
    // Verify the request is rejected.
}
```

Authorization tests must set up explicit principals, objects, and permission relations. A passing SQL injection test does not confirm IDOR has been eliminated.

### 14.4. Verifying in a Safe Environment

When reproducing alerts, use an isolated test environment, synthetic data, least-privilege accounts, and isolated sinks where appropriate. Never test payloads or requests against production systems without authorization and a test plan. The goal is verifying **data paths and conditions**, not causing unintended impact.

## 15. Evidence-Based Alert Triage

| Classification | Indicators | Conclusion to record |
| --- | --- | --- |
| **Confirmed vulnerability** | Attacker-controlled source, feasible path, dangerous sink interpretation, missing/wrong defense, clear impact | Verified vulnerability; fix per priority |
| **Likely exploitable / high confidence** | Most conditions proven, a few environment assumptions left to confirm | High risk; prioritize fixing and verifying environment |
| **Potential issue** | Taint path exists yet reachability, control, or sink semantics unclear | Potential alert; investigate |
| **False positive with evidence** | Proof of infeasible path or context-right defense covering all paths | Close alert with concrete evidence |
| **Inconclusive** | Missing models, timeout, unknown deployment or privileges | Insufficient data to conclude |
| **Not exploitable under stated scope** | Excluding evidence within stated scope and assumptions | Conclude non-exploitable solely within that scope |

Do not use tool-generated severity alone to conclude exploitability. Severity may be computed from sink type and default sensitivity, whereas deployment environment, privileges, and real data alter actual risk.

### 15.1. An Auditable Triage Record

```text
FINDING_ID:
RULE_ID_AND_TOOL_VERSION:
SOURCE:
SINK:
CALL_PATH:
ATTACKER_CONTROL:
PATH_FEASIBILITY:
CONTEXT_AND_INTERPRETATION:
VALIDATION_OR_DEFENSE:
DEPLOYMENT_PRECONDITIONS:
PRIVILEGES_AND_IMPACT:
EVIDENCE:
CLASSIFICATION:
REMAINING_UNCERTAINTY:
REMEDIATION:
REGRESSION_TEST:
```

This template forces investigators to state explicitly why a flow is dangerous or unexploitable. If a field is unknown, write `unknown` instead of guessing.

## 16. IDE, Build, and CI: Keeping Results in Scope

### 16.1. IDE

When the IDE shows a source-to-sink path:

1. Open the path and identify **source, sink, and intermediate helpers**.
2. Check whether each transformation truly makes data safe for the exact context.
3. Inspect call sites, overrides, wrappers, aliases, and branch conditions.
4. Check whether the running rule understands the framework/template/JDBC/process APIs.
5. Document evidence if the alert is infeasible; never suppress solely because code "looks validated."

### 16.2. Java Build

Example:

```bash
mvn -B clean verify
```

This command runs only plugins/goals configured in the lifecycle. It **does not automatically enable** every taint, SQL injection, XSS, path traversal, or SSRF rule. Bytecode analyzers require compiled class files; source analyzers require matching classpath, JDK, and configuration.

If the project uses PMD, SpotBugs, SonarJava, or specialized checkers, verify:

- Which rules and versions are enabled.
- Which modules/source sets are scanned.
- Whether source/sink and sanitizer models are configured.
- Which libraries and frameworks are supported.
- Timeouts, call depth, loop unrolling, and resource limits.
- Which rules fail the build versus only log warnings.
- Whether baselines/suppressions hide new findings.

### 16.3. CI Must Not Turn "Zero Findings" Into "Proven Safe"

A pipeline can pass green because:

- Rules were disabled.
- Modules or source sets were excluded.
- The scanner failed to load dependencies/models.
- Analysis timed out yet the pipeline proceeded.
- Findings were suppressed or baselined.
- New sinks were absent from the rule set.

Therefore, reports should distinguish **analysis completed**, **analysis incomplete**, **finding reported**, and **no finding in configured scope**. Merge-blocking policies are risk-management decisions; they do not elevate the formal assurance of the analyzer.

## 17. Questions to Answer Before Closing a Finding

- Where does the data originate, and who can modify it?
- Does the attacker control all or only part of the data?
- Can the entry point be invoked in production config?
- Is there a real call path to the sink, or only a conservative edge?
- Can the branch conditions hold simultaneously?
- Under which grammar/context does the sink interpret the data?
- Is there validation, encoding, parameterization, or an allowlist?
- Is the defense context-right and applied along every path?
- Could safety be lost via decoding, concatenation, or context switching?
- How do process, database, filesystem, and network privileges bound impact?
- Did the analyzer model aliases, reflection, callbacks, libraries, and frameworks?
- Were there timeouts or incomplete coverage limits?
- What evidence confirms false positive or exploitability?
- Are there regression tests and a fix at the right boundary?

## 18. Self-Check Exercises

### Exercise 1 — Does Source-to-Sink Equal Exploit?

An analyzer reports a request parameter passing through three helpers to `Statement.executeQuery`.

**Task:** List at least five things to verify before concluding exploitability.

**Suggested answer:** check whether the endpoint is exposed; how far the attacker controls the parameter; whether data is parameterized; whether dynamic SQL identifiers are concatenated; whether the call path is feasible; database privileges and environment; and whether source/sink models are accurate. Knowing the flow path alone is insufficient.

### Exercise 2 — Is `trim()` an SQL Sanitizer?

```java
String input = request.getParameter("q");
String cleaned = input.trim();
String sql = "SELECT id FROM products WHERE name = '" + cleaned + "'";
```

**Task:** Evaluate `trim()`'s role and propose a fix.

**Suggested answer:** `trim()` removes only leading/trailing whitespace and does not neutralize SQL syntax. Use `PreparedStatement` with placeholders; if dynamic identifiers exist, use a separate allowlist.

### Exercise 3 — HTML Text and JavaScript Context

A string passes through `Encode.forHtmlContent` and is then inserted into a JavaScript string inside an event-handler attribute.

**Task:** Can we conclude safety?

**Suggested answer:** No. An HTML-content encoder is not meant for JavaScript or event-handler contexts. Avoid dynamic inline scripts; if JS data must be produced, use context-matched serialization/encoding design.

### Exercise 4 — Does `ProcessBuilder` Eliminate Every Command Risk?

```java
new ProcessBuilder("tool", userArgument).start();
```

**Task:** How is shell injection risk reduced, and what must still be checked?

**Suggested answer:** Argument lists avoid concatenating a command string interpreted by a shell in normal usage. Yet the child program may parse the argument as an option; executables/paths could be manipulated; argument allowlists, least privilege, and verifying no intermediate shell is invoked are still needed.

### Exercise 5 — Path Normalization

A method calls `root.resolve(name).normalize()` and reads the file.

**Task:** Why is that insufficient to eliminate all path traversal?

**Suggested answer:** You need `startsWith(root)` checked by path components, symlinks, real paths, TOCTOU, and filesystem permissions. If attackers can swap symlinks/files between check and open, lexical path checks do not guarantee the real target.

### Exercise 6 — SSRF and Redirects

The server allowlists the initial hostname, yet `HttpClient` automatically follows redirects to another hostname.

**Task:** What can happen and what should be done?

**Suggested answer:** The final target can bypass the initial allowlist. Disable automatic redirects or re-validate each redirect target; combine with DNS/IP validation, appropriate DNS-rebinding defenses, and egress network controls.

### Exercise 7 — Infeasible Taint Path

An analyzer reports source-to-sink, yet callers always pass `enabled = true` while the sink sits under `enabled == false`.

**Task:** What evidence is required to close the alert?

**Suggested answer:** Prove the caller constraint holds on every entry path into scope; verify no other call sites, reflection, or overrides exist; confirm contradictory path conditions in an appropriate model. Do not rely on a single test.

### Exercise 8 — Are Zero Findings Enough?

CI reports 0 taint findings, yet the source model does not recognize a message-queue consumer.

**Task:** Can we claim the system has no untrusted data flows to sinks?

**Suggested answer:** No. Missing source models can cause false negatives. Add the source/model or state explicitly that scanned scope excludes that consumer.

### Exercise 9 — Does Validation Replace Authorization?

`orderId` matches a format regex and is queried via `PreparedStatement`.

**Task:** Is that enough to prove the current user may view the order?

**Suggested answer:** No. Validation checks format only; parameterization protects SQL structure. Owner/tenant/role relationships must be checked in the service or appropriate policy.

### Exercise 10 — Status Classification

A solver returns `UNKNOWN` due to timeout on `PC AND bad`, and the executor unrolled loops up to bound 4.

**Task:** How should the finding be classified?

**Suggested answer:** `INCONCLUSIVE`. Neither presence nor absence of a bug can be concluded; record the timeout and loop bound, extend analysis, or gather additional evidence. Never turn `UNKNOWN` into false positive or pass.

## 19. Exploitability Assessment Checklist

- [ ] Source accurately identified with clear origin.
- [ ] Degree of attacker control over the data described.
- [ ] Entry point and call path reachable under target configuration.
- [ ] Path condition non-contradictory; branches and loops examined in scope.
- [ ] Sink accurately identified and interpretation context understood.
- [ ] Validation, encoding, parameterization, or allowlist matches the sink.
- [ ] Defense applies across all relevant paths and is not invalidated by decoding/context switching.
- [ ] Libraries, frameworks, reflection, callbacks, and aliases modeled as needed.
- [ ] Runtime privileges, network egress, filesystem, and database rights reviewed.
- [ ] Impact assessed against real data and privileges.
- [ ] Timeouts, incomplete analysis, excluded modules, and suppressions documented.
- [ ] False positives backed by concrete evidence; insufficient evidence marked inconclusive.
- [ ] Regression tests or controlled-environment verification performed after fixes.

## 20. Summary

- **A taint path is evidence of a data relationship in a model**, not automatic proof of a feasible exploit.
- Exploitability depends on **attacker control, reachability, sink semantics, defenses, deployment conditions, privileges, and impact**.
- **Sources, sinks, and sanitizers are analyzer models**; missing or misdeclared models can cause false positives, false negatives, or overbroad conclusions.
- **Validation, encoding, sanitization, parameterization, and authorization** solve distinct problems. There is no single "sanitize everything" function.
- SQL, HTML, shells, paths, and URLs have distinct contexts; use defenses matching the final point of interpretation.
- Path feasibility, call graphs, reflection, callbacks, aliases, and solver limits determine how realistic reported paths are.
- **SAT** is a model solution, **UNSAT** rules out only the encoded formula, and **UNKNOWN** is undecided. Executor coverage must also be checked.
- During triage, distinguish confirmed vulnerabilities, conditional risks, evidenced false positives, and inconclusive results. Never convert "no findings" into "proven safe."

When receiving a taint alert, the key question does not stop at **"does data reach the sink?"** Keep asking **"who controls the data, is the path feasible, how does the sink interpret it, which defenses are effective, and in what environment?"** Answering those questions enables accurate exploitability assessment, prioritizing the right fixes, and drawing trustworthy conclusions in Java static analysis workflows.
