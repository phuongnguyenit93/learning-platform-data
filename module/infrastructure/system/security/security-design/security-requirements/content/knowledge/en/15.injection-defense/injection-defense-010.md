# Safe API instead of string concatenation

## 1. The issue is not the `+` character, but structural control

Applications often need to combine fixed parts with input data: looking up a customer in the database, invoking a report generator, building a display page, or sending requests to another service. Injection risk arises when untrusted data is concatenated into a representation that a downstream component parses as commands or structured language.

For example, a customer name concatenated into SQL can alter query syntax. A filename concatenated into a shell command can alter the executed action. A text snippet concatenated into HTML can become elements or attributes rather than merely displayed text.

A safe API in this lesson is an API chosen and used under an explicit contract so data stays in data slots while operation structure remains controlled by the application. No absolute “safe” label applies universally to every method in a library.

A verifiable security requirement is:

> Untrusted data must not be concatenated or interpolated into command structure at interpreting sinks. Applications must use value binding, structured argument passing, or context-appropriate output APIs. Choices carrying structural meaning must be mapped onto a server-owned value set.

This goal does not forbid all string concatenation in a program. Concatenating a display code from ordinary values differs from placing that string into SQL, a shell, or HTML. What needs control is **the target sink, authority to choose structure, and how the receiving component interprets the data**.

## 2. Evaluate an API by its contract, not its name

Before calling an API a safe choice for a data flow, answer:

1. Does the API take structure and values separately, or only a pre-concatenated string?
2. Which parameters are data, and which select fields, operators, templates, programs, or execution modes?
3. Does the API expose `raw`, `unsafe`, escape-disabling, or expression-evaluating methods?
4. Does any component re-parse or re-evaluate data after this API step?
5. Does behavior depend on drivers, operating systems, configurations, or language modes?
6. Which properties must still be verified outside anti-injection controls?

A builder function can help write structured code yet still accept arbitrary field names. A template engine can escape by default yet still expose a raw HTML output mode. A process API can split arguments yet the child program still interprets an argument as an option capable of changing behavior.

Therefore, requirements must specify permitted usage patterns. “Use library X” is insufficient if the same library has both a value-binding path and a raw-expression execution path.

### Three layers of responsibility to separate clearly

| Responsibility | What must be decided |
|---|---|
| Syntactic control | Data does not alter language structure at the sink |
| Capability control | Caller can select only granted operations, fields, options, and resources |
| Business and resource control | Values fit domain, permissions, timing, and processing limits |

Properly binding an ID does not prove the caller may read the resource with that ID. Building a syntactically valid URL does not prove the network target is permitted. Properly splitting argv does not prove the child program is permitted to read that path.

## 3. Choosing APIs per interpretation context

| Context | Risk pattern | Design direction |
|---|---|---|
| SQL or ORM query languages | Concatenating input into query text | Bind values; dynamic structures go through finite mappings |
| Document queries or pipelines | Turning raw client objects into DB operations | Narrow-schema commands; fields and operators built by server |
| Running external programs | Concatenating a command string or feeding input to a shell | Prefer direct libraries; if a process is needed, fix program and pass discrete arguments |
| Displaying text on pages | Concatenating data into raw HTML | Text APIs or templates with escaping matching the usage slot |
| File paths | Concatenating paths and trusting it's an authorized resource | Path APIs combined with scope and permission checks; not just joining separators |
| URLs to external services | Concatenating arbitrary schemes, hosts, paths, and queries | Structured URL APIs combined with destination and redirect policies |

The table shows design responsibilities, not an assertion that calling one function completes all defense. For paths and URLs, syntactically valid representation still requires checking resource access or connection target permissions.

There is no universal `sanitize(String)` function sufficient to prepare the same data for every row in the table. One language's rules do not automatically protect another language, and data processed for one context may require different handling in the next context.

## 4. Inventory data flows before changing code

A useful unit of review is a flow from source to sink:

```text
Untrusted source
  -> parse / type conversion / normalization
  -> business command
  -> permission and condition checks
  -> build application-owned structure
  -> pass values via data slots of API
  -> sink executes or renders
```

Sources are not limited to HTTP bodies. Data can arrive from query parameters, messages, imported files, stored content, or another service's responses. If users ever controlled a value, storing it in the database does not make it trustworthy enough to concatenate into statements later.

A sink inventory should record at least: call site, interpreted language, API in use, provenance of each parameter, execution privileges, and intended replacement pattern. When encountering wrappers, read the wrapper's contract or trace through to the underlying API rather than stopping at a name like `safeExecute`.

For example, a wrapper accepting `String sql` and calling `prepareStatement(sql)` cannot protect an SQL string already concatenated at the caller. The boundary separating structure and data was already lost before the wrapper received the parameter.

## 5. JDBC example: keeping queries fixed and binding values

Oracle describes using `PreparedStatement` to pass data via parameters rather than letting data become part of SQL text. This mechanism protects values that are actually bound; it does not fix untrusted text concatenated into the query beforehand. See [Oracle JDBC — Using Prepared Statements](https://docs.oracle.com/javase/tutorial/jdbc/basics/prepared.html).

The Java 17 example below searches orders within a verified tenant scope. Database schema, search permissions, and scope-creation sources are assumptions of the illustrative scenario.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;

public final class OrderLookupRepository {

    private static final String FIND_BY_CUSTOMER = """
        SELECT order_id, state
        FROM orders
        WHERE tenant_id = ? AND customer_name = ?
        ORDER BY created_at DESC, order_id DESC
        """;

    public record AuthorizedScope(String tenantId) {
    }

    public record OrderRow(String orderId, String state) {
    }

    public List<OrderRow> findByCustomer(
            Connection connection,
            AuthorizedScope scope,
            String customerName
    ) throws SQLException {
        if (scope == null
                || scope.tenantId() == null
                || scope.tenantId().isBlank()) {
            throw new IllegalStateException("ACCESS_SCOPE_REQUIRED");
        }
        if (customerName == null
                || customerName.isBlank()
                || customerName.length() > 128) {
            throw new IllegalArgumentException("INVALID_CUSTOMER_NAME");
        }

        List<OrderRow> rows = new ArrayList<>();
        try (PreparedStatement statement =
                connection.prepareStatement(FIND_BY_CUSTOMER)) {
            statement.setString(1, scope.tenantId());
            statement.setString(2, customerName);
            statement.setMaxRows(100);

            try (ResultSet result = statement.executeQuery()) {
                while (result.next()) {
                    rows.add(new OrderRow(
                        result.getString("order_id"),
                        result.getString("state")
                    ));
                }
            }
        }
        return List.copyOf(rows);
    }
}
```

Names like `O'Connor` are passed intact in the parameter position. Do not strip quotes or alter customer names merely to avoid SQL syntax. Business formatting rules still apply, but never substitute them for binding.

Points to understand accurately in the example:

- Placeholders do not sit inside quotes of an SQL string literal.
- Both tenant and customer name are bound, never concatenated into query text.
- Scope must be created by the authentication and authorization layer after verification; the record is only a data model, not proof of trust provenance.
- `PreparedStatement` and `ResultSet` are closed; `Connection` lifecycle is managed by the caller.
- Limits of 128 UTF-16 units and 100 rows are illustrative choices and must be replaced with the real system's contract.
- Row caps do not replace query time budgets, pagination, or index design.
- `SQLException` errors must be mapped at the proper error-handling layer, without returning raw database details to callers.

The following pattern still fails the requirement despite calling `prepareStatement`:

```java
// Wrong structure/data boundary: input already entered SQL text.
String sql = "SELECT order_id FROM orders WHERE customer_name = '"
    + customerName + "'";
PreparedStatement statement = connection.prepareStatement(sql);
```

Calling an API at the end of the chain cannot undo how the caller assembled its contents.

## 6. Dynamic structural parts must be mapped, not disguised as data parameters

Table names, column names, and sort directions are not data values to substitute arbitrarily via placeholders. OWASP recommends keeping them fixed or mapping these choices onto an application-owned value set. See [OWASP — SQL Injection Prevention, Allow-List Input Validation](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html#allow-list-input-validation).

For example, the API publishes only two sort options:

```java
enum OrderSort {
    NEWEST,
    OLDEST
}

static String orderBy(OrderSort sort) {
    return switch (sort) {
        case NEWEST -> "created_at DESC, order_id DESC";
        case OLDEST -> "created_at ASC, order_id ASC";
    };
}
```

The text returned in the example is an application-chosen constant, not a user-sent string. When combining it with a fixed query, keep all data values in separate bind positions. An enum helps little if callers still have a path passing an arbitrary `rawOrderBy` that bypasses mapping.

For `IN` conditions, the server can build the placeholder count from the validated element count and bind each element. Do not concatenate value contents into an SQL list. The contract must define empty arrays, `null` elements, element limits, and driver behavior.

For `LIKE` searches, binding protects the SQL boundary but does not decide whether users search literally or with wildcards. If business logic requires literal matching, a wildcard-handling policy suited to the dialect is needed. Do not treat a query being free of injection as proof that search functionality has the intended semantics or isn't unexpectedly broadened.

## 7. Process example: passing arguments instead of concatenating shell commands

When a library directly performs the needed functionality, OS command creation can be avoided altogether. If running an external tool is mandatory, permitted programs, modes, and resources must be determined by the server.

`ProcessBuilder` models the program and arguments as a list of strings; JDK documentation notes command representation is platform-dependent. Hence verify on the actual OS and executable, rather than extrapolating from tests in a different environment. See [Oracle JDK — ProcessBuilder](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/ProcessBuilder.html).

The snippet below only constructs a builder for a hypothetical rendering tool with a known option contract; it does not launch the process:

```java
// These paths were resolved by the server from an authorized job.
// Never accept arbitrary executables or paths from request bodies.
ProcessBuilder builder = new ProcessBuilder(
    approvedExecutable.toString(),
    "--format", "pdf",
    "--input", approvedInputPath.toString(),
    "--output", approvedOutputPath.toString()
);
builder.directory(approvedWorkingDirectory.toFile());
```

Each option and value goes into its own argument slot. Do not join all of them into one command string, and never pass user data as content for `sh -c`, `cmd /c`, or an equivalent interpreter.

However, splitting arguments does not automatically prevent **argument injection**: the child program can still interpret a passed value as an option, expression, or special resource name. Restrict the exact set of options and operands for the invoked tool. Use end-of-options markers like `--` only when genuinely supported by the tool and the contract is verified. See [OWASP — OS Command Injection Defense](https://cheatsheetseries.owasp.org/cheatsheets/OS_Command_Injection_Defense_Cheat_Sheet.html#argument-injection).

A variable name prefixed `approved` does not make a path trustworthy. Design must specify the ID-to-resource resolution step, read/write permission checks, and actual filesystem handling. Joining paths or calling `normalize()` does not prove a file lies within permitted scope, especially when links or concurrent mutations exist.

When adding actual execution, also restrict process privileges, environment, working directory, runtime, and output size. Manage stdout/stderr to avoid deadlocks or logging sensitive data. These conditions complement the argument boundary; they are not solved merely by changing constructors.

## 8. Display example: using text APIs when the requirement is text

Suppose the UI needs to display a customer name inside a plain `span`. If the feature needs only text, do not build HTML by concatenating the name into a markup string.

```javascript
const customerLabel = document.createElement("span");
customerLabel.textContent = displayName;
container.append(customerLabel);
```

In this text-element context, content is assigned as text rather than sent through an HTML parser. MDN contrasts `textContent` with `innerHTML`, which parses HTML. See [MDN — Node.textContent](https://developer.mozilla.org/en-US/docs/Web/API/Node/textContent#differences_from_innerhtml).

The example does not grant permission to reuse the same data inside script, CSS, URL, or event handler contexts. Nor does it mean reading text back and assigning it straight into `innerHTML` later. The boundary must hold until the final sink.

If business logic genuinely requires rich text, a different contract is needed: which elements, attributes, and URL types are permitted; which processor enforces policy; where output is inserted; and how version updates are verified. Never label a string “safe” simply because the client claims it is sanitized HTML.

A template engine with context-aware escaping can be an appropriate choice. Still, raw output modes or escape-disabling mechanisms must be governed separately. Requirements must specify which paths are forbidden or permitted under a narrow contract, rather than merely naming the engine.

Likewise, a JSON serializer producing syntactically valid JSON does not automatically protect every insertion point inside an HTML page. The enclosing layer has its own grammar; select data-passing and consumption mechanisms suited to the full context rather than assuming one serialization pass suffices for every sink.

## 9. Designing wrappers so callers need not construct languages

A wrapper is useful when it narrows caller authority and keeps sensitive decisions in reviewable locations. If a wrapper merely renames a method executing raw strings, anti-injection benefit is severely limited.

| Abuse-prone contract | Narrower business contract |
|---|---|
| `execute(String query)` | Find orders by scope, customer name, and sort enum |
| `run(String command)` | Render one authorized document in a published format |
| `search(Map<String, Object> filter)` | Search via command with finite fields, types, and operations |
| `show(String html)` everywhere | Display text; rich text flows through a separate policy-enforced path |

Callers of a report export feature typically need only choose document ID and format. They need not know executables, working directories, temp filenames, or renderer options. Keeping those details inside the service cuts the number of places capable of assembling out-of-contract operations.

A narrow-data-type facade might be:

```java
enum ReportFormat {
    PDF,
    CSV
}

record RenderRequest(String documentId, ReportFormat format) {
}
```

The service must still check permissions on `documentId`, formats supported for that document, and used template sources. Enum types constrain only format selection; they do not provide authorization or prove document contents are safe.

If creating types like `ValidatedPath`, `TrustedHtml`, or `AuthorizedScope`, ensure only steps genuinely preserving invariants can construct those values within trusted flows. Never deserialize a “verified” type directly from a request and use its type name as proof.

### Preserving structure across layers

A sound path passes typed structures and separate values to repositories or renderers. A poor path builds a safe query, renders it into value-embedded text, and hands that text to another layer to re-parse.

Multi-tier systems must inventory re-interpretation points: stored procedures building dynamic SQL, workers reading saved filters, nested templates, or external tools reading input-generated config files. Protection at an upstream layer does not automatically propagate into a new language downstream.

When a procedure is called with parameters yet still concatenates data into dynamic SQL inside, the internal SQL construction site must also be protected. Similarly, a process invoked via argv that evaluates one of its arguments as an expression still has a separate boundary requiring specification.

## 10. Writing verifiable security requirements

Saying “do not concatenate strings” often leads to debates over code syntax rather than risk. Requirements should describe sink behavior and corresponding evidence.

| ID | Illustrative requirement | Acceptance evidence |
|---|---|---|
| API-SAFE-01 | Every interpreting sink is inventoried with data sources and contexts | Source-to-sink flow catalog, including workers and stored data |
| API-SAFE-02 | Dynamic values pass through data positions of appropriate APIs; no interpolation into structure | Call-site reviews and integration tests at API/driver boundary |
| API-SAFE-03 | Field names, operators, sorts, programs, and execution modes map from server-permitted sets | Mapping tables and cases submitting out-of-set options |
| API-SAFE-04 | No raw or escape-disabling paths in ordinary flows to bypass contracts | Inventory of special methods, call permissions, and error paths |
| API-SAFE-05 | Permission scopes and mandatory conditions cannot be overwritten or dropped by client data | Multi-tenant, unauthorized resource, and dynamic condition scenarios |
| API-SAFE-06 | Accepted values are never re-parsed or re-evaluated as out-of-contract statements | Tracing data across storage, queues, and subsequent processing layers |
| API-SAFE-07 | Binding errors, operation-building errors, or invalid input yield controlled rejection | Observation of no fallback to string concatenation or broader operations |
| API-SAFE-08 | Sink execution privileges and resource budgets are bounded per business logic | Privilege policies, time limits, output caps, and availability tests |
| API-SAFE-09 | Valid data with delimiters or multilingual characters preserves meaning | Cases with quotes, Unicode, and whitespace per schema |
| API-SAFE-10 | Drivers, runtimes, and configurations affecting interpretation have verified baselines | Configuration profiles and test results on supported environments |
| API-SAFE-11 | Errors and operational observability do not leak credentials, sensitive content, or raw commands outside policy | Inspection of responses, logs, traces, and error reports |
| API-SAFE-12 | Shared wrappers maintain structure/data boundaries and have clear owners | Wrapper contracts, caller scope, and real-flow test evidence |

Requirements in the table are project-building templates, not a claim that merely having these 12 IDs satisfies a specific standard. Each requirement must tie to the threat model, functional scope, and implementing owner.

Application teams typically own API calls and command models. Platform teams own runtime configurations or shared tools. Data teams may own database privileges and procedures. Testing teams verify cross-layer behavior rather than merely confirming a well-named method was invoked.

## 11. Designing acceptance scenarios per sink

The scenarios below guide project verification rounds. They are not reports that code in the lesson was executed in a real system.

| Scenario | What must be proven |
|---|---|
| Customer name contains single quote | Handled as data per schema; query structure unchanged |
| Search value resembles SQL expression | Creates no new conditions or result expansion beyond literal meaning |
| Client sends unpublished column or sort direction | Rejected, never goes straight into query text |
| Empty or over-limit `IN` list | Contract-compliant behavior, never drops filter or runs unbounded query |
| Data stored then used in reports | Still passes through binding at new sink, not trusted because in DB |
| Tool path contains spaces | Passed via exact argument structure on supported environments |
| Value resembles child program option | Selects no out-of-contract capabilities; rejected or treated as operand per design |
| Client proposes custom executable or shell | Cannot replace the feature's fixed program |
| Display name contains `<` and `>` | Inside text elements, characters display rather than creating markup |
| Wrapper passes data through worker | Worker keeps data slots and never rebuilds raw strings for execution |
| Binding or API construction fails | No concatenation fallback to “keep it working” |
| Well-formed data outside permissions | Still denied by authorization checks prior to unauthorized effects |
| Query or child process exceeds time limit | Handled per budget; never retried via broader or less-controlled path |

Tests need valid control data. Rejecting all inputs may avoid certain risks yet fails functionality. The goal is preserving valid data while denying ungranted control authority.

For SQL, driver calls can be observed or operation structure and result sets checked on a test database. A log line showing SQL with values does not prove queries were concatenated in code, because diagnostics can reconstruct display text. Conversely, seeing only `PreparedStatement` in logs does not prove all dynamic slots were bound.

For child processes, a controlled test tool can record the actual argument list rather than running a dangerous tool with test payloads. Verify received executable and arguments, not just a command string printed by the application before execution.

For the DOM, verify node structure and rendered text. Do not merely grep for a string in raw HTML while overlooking that the browser created unexpected elements or attributes.

In all cases, test data and diagnostic outputs must obey security policy. Never use real credentials or turn on production-data logging solely to produce evidence.

## 12. Migrating a legacy flow to structured APIs

Migration should produce a concrete contract for each sink, rather than swapping string concatenation syntax en masse without understanding semantics.

1. Identify desired functionality and input sources, including stored data and queued messages.
2. Separate application-determined structure from user-proposed values.
3. Select APIs and usage patterns capable of maintaining separation at the actual sink.
4. Replace necessary structural choices with enums or mapping tables per feature and permission.
5. Retain type, range, permission, and resource checks; do not drop them because you moved to a new API.
6. Verify valid behavior, error behavior, and downstream interpretation paths before declaring replacement complete.

When modifying shared wrappers, inventory callers that may rely on legacy behavior. For example, a caller previously sending wildcards in a search name may be using a different feature from literal search. Migration must decide which features stay and which require separate contracts.

Do not let two paths coexist indefinitely: a new path using binding and an old path using raw strings for edge cases. If a need is not yet supported by the narrow API, model it as a controlled feature rather than adding a caller-selectable `skipSafety` flag.

Pattern searches or static analysis tools can help locate sites to review. They do not prove you found all data sources, wrappers, dynamic queries in procedures, or indirectly loaded templates. Evidence must match the system's real architecture.

## 13. Approaches that look similar yet fail to hold the boundary

| Approach | Why it fails requirements |
|---|---|
| Swap `+` for `String.format` or interpolation | Data can still sit inside the same interpreted text |
| Call `prepareStatement` after concatenation | Query already contains untrusted structure before prepare |
| Escape SQL once and reuse everywhere | Fails across other contexts or language configurations |
| Use ORM yet concatenate JPQL/HQL text | Another query language still has a structure/data boundary |
| Pass a single command string to process API | Fails to model executable and individual arguments per contract |
| Pass argv then trust any received option | Fails to control meaning assigned to arguments by child program |
| Use template engine then output raw HTML | Removed protection right at the consumption point |
| Build valid JSON then insert in any context | Outer enclosing language may interpret differently |
| Use type name `TrustedValue` for client input | Type names do not establish trust provenance or permissions |
| Block only characters deemed dangerous | Can break valid data without controlling sink structure |

A logger's parameter mechanism is also not SQL binding or HTML escaping. It has the logger's contract. Whenever data switches sinks, re-establish semantics and output policy for that sink.

Structured APIs also do not replace library updates, least privilege, business checks, resource limits, or anomaly detection. These layers protect distinct conditions; do not use one layer's success to infer all risks have vanished.

## 14. Exercise turning principles into requirements

A reporting feature accepts customer name, sort, and file format. The repository currently concatenates the name into SQL. The export worker receives a command string from the API. The UI renders filenames using raw HTML. Report data can also come from a previously saved configuration.

Construct:

1. An inventory of sources, transformations, and sinks for both direct flows and saved configurations.
2. A repository contract distinguishing bound values from server-owned sort selections.
3. A business command for the worker retaining only choices callers should be permitted to select.
4. A filename display pattern suited to text contexts and a separate policy if rich text is needed.
5. Error-handling requirements ensuring no fallback to raw paths when the new API rejects input.
6. An acceptance matrix proving valid data keeps its meaning while preventing extra queries, options, or markup outside permissions.

Results must specify concrete APIs, data slots, fixed structural parts, owners, and evidence. Answering “escape all input” fails to capture those boundaries.

Safe APIs work when their usage preserves the distinction between structure and data all the way to the final point of consumption. Choosing an appropriate API is an implementation step; security requirements must describe what callers may control, what the server retains authority over, and how that boundary is verified.
