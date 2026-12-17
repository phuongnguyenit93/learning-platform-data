# Reading Data-Flow Traces of Security Findings

## 1. Why Must a CodeQL Alert Be Read as a Data Path?

In API systems, security vulnerabilities rarely sit on a single line. Data from an HTTP parameter can travel through a controller, service, utility library, and repository before becoming a SQL statement, file path, outbound URL, or command execution argument. A tool that only points at the **sink** can leave readers guessing **which source** delivered data there. **CodeQL** uses a source code model and data-flow analysis to help locate and present such connections.

Suppose CodeQL reports: *"A value from an HTTP request may reach an unsafely executed SQL statement argument."* At the `executeQuery` call site, the developer sees only the variable `sql`. A **data-flow path/trace** may suggest steps: request parameter → controller argument → service parameter → string concatenation → JDBC execution. To decide whether to fix, accept, or dismiss the alert, the reader must inspect **each step**, checking **execution conditions**, **sanitization**, and **actual impact**.

In the **SAST with CodeQL** chapter of the **DEVSECOPS_SAST_DAST** module, the main objective is **reading, explaining, and verifying traces**, not just memorizing rule names or clicking alerts. This lesson also clarifies when to combine **Semgrep** for pattern recognition, **OWASP ZAP** and API tests to verify running applications, and how to bring evidence-backed results into **CI/CD**.

**Core note:** the path displayed by CodeQL is a **possible path under a static analysis model**, **not a log of steps that occurred at runtime**. Results depend on CodeQL version, query pack, database extraction, source/sink/flow/sanitizer models, and build scope. A clear trace speeds up verification, yet **does not by itself prove the system has been exploited**.

## 2. Learning Objectives

After this lesson, readers can:

1. Distinguish **finding**, **problem**, **path-problem**, **source**, **sink**, **data-flow node**, **edge**, **taint step**, and **call path**.
2. Read a CodeQL trace from source to sink, tracing back every parameter, return value, assignment, string concatenation, and wrapper.
3. Distinguish **value-preserving data flow**, **taint tracking**, **control-flow feasibility**, and **runtime execution**.
4. Cross-check a source–sink trace against guards, validation, sanitization, frameworks, and business/security invariants.
5. Recognize false positives, false negatives, duplicates, missing coverage, or flawed models without treating an empty report as safe.
6. Read relevant SARIF fields such as `ruleId`, `locations`, `codeFlows`, and `threadFlows` when actually supplied by the report.
7. Verify fixes for SQLi, SSRF, XSS, or authz using code review, tests, and runtime evidence on the exact artifact.
8. Record traceable triage decisions and integrate CodeQL alongside Semgrep/ZAP into CI/CD quality gates.

## 3. Distinguishing Location-Only Alerts from Path Alerts

A CodeQL alert may indicate either a single **location** requiring review or a **data-flow path** explaining a source → sink relationship. Not every rule produces a trace.

| Result Type | Typically Represents | What Reviewers Should Ask |
|---|---|---|
| **Problem/location alert** | A code/config location violating a query condition | Is this pattern actually dangerous in context? |
| **Path-problem/data-flow alert** | A modeled path from source to sink with intermediate steps | Is propagation valid? Are there guards, sanitizers, or infeasible paths? |
| **Multiple paths/related results** | Multiple paths or shared root cause across locations | Same logical vulnerability or distinct issues? |
| **No finding** | No results in scanned report | Did tools/queries/models/coverage all run sufficiently? |
| **Incomplete/failed analysis** | DB build, query, or report hit an error | Cannot conclude absence of vulnerabilities |

In CodeQL queries built to report paths, metadata usually relates to `@kind path-problem` and the query constructs `PathGraph`; however, **how paths are displayed depends on the query, SARIF producer, and code scanning UI**. For a location-only result, do not invent claims that the tool proved dataflow.

### 3.1. Alert Name Does Not Replace Trace Content

An alert labeled "SQL injection" may simply reflect **input flowing into SQL text**. It does not tell you what privileges the DB role has, whether the route is public, whether unmodeled validation exists, or whether an attacker accessed data. Read **query help, source, sink, assumptions, and security context** rather than deciding from title/severity alone.

## 4. Language of a Data-Flow Trace: Source, Step, Sink

| Term | Meaning in Trace | Java/Spring Example |
|---|---|---|
| **Source** | Node the query treats as the start of untrusted data | `request.getParameter("ref")` |
| **Propagation step** | Relation from one node to the next per data-flow/taint model | `ref → search(ref) → repository.search(ref)` |
| **Transformation** | Data is processed while influence may remain | Concatenating `"SELECT ... '" + ref` |
| **Sink** | Node the query treats as a sensitive usage point | SQL text argument of `Statement.executeQuery` |
| **Sanitizer/barrier** | Condition/conversion the model treats as blocking dangerous flow | Converting user input into an enum/constrained value with right semantics |
| **Guard** | Conditional/authorization check that may prevent path execution | Feature flag, role check, owner/tenant policy |
| **Path node** | Representation unit inside a query-generated path | Argument, local variable, return, field |
| **Path edge** | Modeled step connecting two path nodes | Assignment, parameter passing, return, taint step |
| **Finding location** | Primary reported position, usually near sink | SQL execution line |

**Do not assume the first node is "actually attacker-controlled."** A query may mark every API framework method parameter as a source by convention. Determine whether requests actually receive client-supplied values and whether an earlier layer constrains them.

## 5. Overview Diagram: A Trace Is One Chosen Path in a Graph

```mermaid
flowchart LR
    A["HTTP request: reference"] --> B["Controller method argument"]
    B --> C["OrderService.search(reference)"]
    C --> D["OrderRepository.search(reference)"]
    D --> E["SQL string concatenation"]
    E --> F["JDBC Statement.executeQuery(sql)"]
    G["CodeQL source model"] -.-> A
    H["CodeQL propagation model"] -.-> C
    I["CodeQL sink model"] -.-> F
    F --> J["Finding: review potential SQL injection"]
    J --> K["Human validates guard, exploit prerequisites, impact"]
```

**The real graph can contain many branches.** The UI usually displays one prominent path or a few helpful paths; it need not list every source–sink combination. A path shown by the analyzer **does not guarantee** every branch executes that way at runtime, nor does it prove other paths do not exist.

## 6. Running Example: HTTP Request to Dynamic SQL

Suppose a Java/Spring service uses a customer-supplied string to look up orders. The code below is **deliberately unsafe** for practicing trace reading—never deploy to production:

```java
@RestController
class OrderController {
    private final OrderService service;

    @GetMapping("/api/orders/search")
    public List<OrderDto> search(@RequestParam String reference) {
        return service.searchByReference(reference);
    }
}

class OrderService {
    private final OrderRepository repository;

    public List<OrderDto> searchByReference(String reference) {
        String normalized = reference.trim();
        return repository.findMatching(normalized);
    }
}

class OrderRepository {
    private final Connection connection;

    public List<OrderDto> findMatching(String reference) throws SQLException {
        String sql = "SELECT id, reference FROM orders WHERE reference = '"
                   + reference + "'";
        try (Statement stmt = connection.createStatement();
             ResultSet rs = stmt.executeQuery(sql)) {
            return mapRows(rs);
        }
    }
}
```

The code is abridged to focus on dataflow, omitting constructors, exception handling of the classes above, and owner/tenant policies. In a real application, beyond SQL injection, **per-order authorization** must also be checked, since fixing SQL binding does not fix BOLA.

### 6.1. What Can Already Be Inferred from Code

- `reference` is HTTP input supplied by the caller on this route.
- `trim()` only removes leading/trailing whitespace; **it does not ensure** input is safe to enter SQL structure.
- `reference` is concatenated into `sql` and passed to `Statement.executeQuery`.
- No parameter binding appears in this example; the SQL statement is built via string concatenation.
- Final impact depends on DB permissions, queried objects, route access, frameworks, and other controls.

**We cannot yet conclude** who can call the route in production, which queries/data the DB role can read, or whether an exploit occurred. Distinguish **source code evidence** from **runtime impact evidence**.

## 7. Reading a Trace Top-Down: A Step-by-Step Table

An **illustrative** path corresponding to the example above:

| Step | Hypothetical Code/Location | Dataflow Interpretation | Verification Question |
|---:|---|---|---|
| 1 | `OrderController.search(reference)` | `reference` enters from HTTP binding | Is there auth/validation before the controller? |
| 2 | `service.searchByReference(reference)` | Argument passed to service | Does any wrapper alter the value? |
| 3 | `OrderService.searchByReference(String reference)` | Parameter receives data | Is this parameter from the exact route call? |
| 4 | `reference.trim()` | Input changes form yet retains caller-controlled content | Does `trim` eliminate SQL structure risk? |
| 5 | `repository.findMatching(normalized)` | Argument passed to repository | Is there an allowlist hidden from the trace? |
| 6 | `"SELECT ..." + reference + "'"` | SQL string built from input | Is this a bound value or SQL text? |
| 7 | `stmt.executeQuery(sql)` | Sink processes SQL text | `stmt` type, DB role, and reachable path? |

**Crucial step:** mark each step as **source-verified**, **model-inferred**, or **unclear**. For long traces, parameter and return steps may be abbreviated in the UI. When needed, open code on **both caller and callee sides** to inspect actual data transfer.

## 8. How to Read a Source: Where Does Input Come From and Who Controls It?

Sources in security queries can be:

- HTTP requests: `@RequestParam`, `@PathVariable`, headers, cookies, JSON bodies.
- Servlets: `HttpServletRequest.getParameter`, `getHeader`, `getInputStream`.
- Webhook payloads, message queues, partner data.
- File uploads, environment/config, or database content **if the trust boundary requires it**.
- Custom-declared sources in CodeQL models for internal frameworks.

For every source, record:

1. **Actual method/route:** which GET/POST, URL, version, and handler?
2. **Actor:** anonymous, regular user, support, admin, or service account?
3. **Input origin:** does the caller send free-form values or only server-restricted IDs/enums?
4. **Source constraints:** size, charset, parser, schema validation, pre-auth middleware.
5. **Reachability:** is the route deployed/enabled, or blocked by a feature flag or proxy?
6. **Trust level:** attacker-controlled, untrusted third-party, partially trusted, or server-generated?

### 8.1. Example of a Request-Looking Source That Is Not Attacker-Controlled

A controller may accept `@RequestParam String sort` and **map sort to a fixed enum** before calling the repository. If the path graph connects the parameter to a SQL builder while skipping the mapping step, actual code review is required. Conversely, **`@Validated` on a DTO alone** does not prove the mapping is an allowlist for all SQL identifier types.

## 9. How to Read a Sink: Which Argument Holds the Danger?

A sink is a node **selected by the query**—not every scary-sounding method behaves identically.

| Sink Category | Examples | What to Check |
|---|---|---|
| **SQL query structure** | `Statement.executeQuery(sql)`, dynamic JPQL | Can input control SQL/JPQL text structure? |
| **OS command** | `Runtime.exec(command)`, `ProcessBuilder(...)` | Are operations/arguments server-restricted? |
| **Network request** | `RestTemplate.getForObject(url, ...)` | Are scheme/host/redirect/egress policies enforced? |
| **Filesystem** | `Files.readString(path)`, file response | Root/path, symlinks, object-level authorization |
| **HTML/DOM output** | Raw template output, `innerHTML` | Contextual escaping and browser execution |
| **Deserialization** | Deserializer on untrusted input | Type allowlists, dependencies, gadgets/context |
| **Authorization-sensitive operation** | Repository fetch/update by ID | Are proper owner/tenant/field/role guards present? |

CodeQL queries can place the sink on an **argument expression**, **receiver**, **API call**, or **summary node** depending on query definition. For SQL injection, the sink must typically relate to the **SQL statement text**, not just a "data value bound" into a prepared statement. Read query help/source/sink models and inspect the **precise selected node**.

### 9.1. Identical Method Names Do Not Guarantee Identical Semantics

A method named `executeQuery` on a custom class is not necessarily `java.sql.Statement`. A wrapper `safeQuery(sql, args)` may bind values safely despite a dangerous-looking name. Conversely, a method named `findOrders` might execute raw SQL. **Object type and implementation** matter more than method name strings.

## 10. Propagation Steps: Assignment, Parameter, and Return

Traces typically traverse a few basic constructs:

```java
String input = request.getParameter("q"); // source
String local = input;                     // assignment
String cleaned = local.trim();            // transformation
String sql = buildSql(cleaned);           // argument -> function -> return
statement.executeQuery(sql);             // sink
```

Reading each edge:

- `input → local`: value copied via assignment.
- `local → local.trim()`: data transformed; **taint may persist**.
- `cleaned → buildSql(cleaned)`: input enters function parameter.
- `buildSql(...) → sql`: returned data goes back to caller; open implementation to see if allowlisting/binding occurs.
- `sql → executeQuery(sql)`: input potentially influences the sink.

Do not confuse a **function call path** with a **data-flow path**. A call graph shows a function can call another; dataflow shows **a data value/influence** can pass between nodes. An edge in a call graph does not automatically prove a specific argument is controlled by HTTP input.

## 11. Value-Preserving Flow vs. Taint Tracking

Two easily confused concepts when reading CodeQL results:

| Analysis | Tracks | Example |
|---|---|---|
| **Value-preserving data flow** | Values or objects transferred via fairly direct modeled steps | `x = userInput; process(x)` |
| **Taint tracking** | Data influence remains relevant even if value transforms | `"SELECT ... '" + userInput + "'"` |
| **Control flow** | Possible execution branches/paths | `if (authorized) { execute(...) }` |
| **Runtime trace** | Operations actually occurring in a run | Logs/spans after calling test API |

In the SQL example, the query text **no longer equals** `reference`. Analysis must recognize **the new query string remains influenced** by `reference` via concatenation. That is the type of relationship taint tracking aims to represent.

### 11.1. A Step in a Trace Is Not Always the Dangerous Operation

`String.trim()`, `toLowerCase()`, or passing between DTO/service may just be intermediate steps. Do not label the whole method a vulnerability. Focus on **which part of the sink untrusted data can control** and **whether any transformation/validation boundary actually guarantees the invariant**.

## 12. Reading a Path Graph with Branches and Abbreviated Paths

```mermaid
flowchart TD
    A["Request parameter q"] --> B["Controller: normalize(q)"]
    B --> C["Service.search(q)"]
    C --> D{"Code path branch"}
    D --> E["Repository.rawQuery(q)"]
    D --> F["Repository.preparedQuery(q)"]
    E --> G["String concatenation"]
    G --> H["Statement.executeQuery(sql)"]
    F --> I["PreparedStatement.setString(1, q)"]
    I --> J["PreparedStatement.executeQuery()"]
    H --> K["SQL text sink candidate"]
    J --> L["Value bound as data, not SQL structure"]
```

A graph can contain both an unsafe path and a path using parameter binding properly. **If CodeQL picks a path through `rawQuery`**, the reviewer must identify what condition activates that branch: flag, role, input type, runtime config? If `rawQuery` is dead code in the released build, triage differs from when a public route calls it regularly. If a modeled path is infeasible due to relevant guards, it may be a false positive **within the proven scope**—not a reason to dismiss all other paths.

## 13. Step-by-Step Procedure to Read Paths in Code Scanning UI

Button names differ across CodeQL CLI, VS Code extension, GitHub code scanning, and SARIF import tools. However, the reading workflow stays consistent:

1. **Open the alert** and note rule/query ID, severity, language, file, and corresponding commit.
2. Check whether the result has a **data-flow path/code flow**. Never assume every alert has a trace toggle.
3. Identify the **source** starting the path: expression, type, method, and trust boundary.
4. Walk sequentially through **intermediates**, opening files/functions on both sides of calls/returns.
5. Note meaningful **transformations, assignments, conversions, and object fields**.
6. Reach the **sink**: check receiver type, actual argument, API semantics, and guards.
7. Cross-check **branch feasibility, auth/validation/sanitization, feature flags** that were abbreviated or unmodeled.
8. Inspect **deployment context**, data/roles/assets, and impact if the sink can be controlled.
9. Record the **triage conclusion with evidence**, state, and fix/verification steps.

### 13.1. Avoid Looking Only at Both Ends of the Arrow

Two screenshots of "HTTP source" and "SQL sink" can hide an intermediate **effective allowlist**, or conversely an **uncontrolled helper**. Do not conclude before reading the steps needed to understand how data was transformed.

## 14. Clues Along the Path: Parameters, Locals, Fields, and Returns

When clicking each node, classify it:

| Node in UI | Question to Ask | Reason |
|---|---|---|
| `Parameter reference` | Which caller passes input? | Verify true origin |
| `Argument expression` | Which argument position and which overload? | Does sink model fit exact API? |
| `Local variable` | Is it reassigned or shadowed? | Distinguish same variable name in different scopes |
| `Field read/write` | Which object instance? Mutable/shared state? | Aliasing can mislead |
| `Return expression` | Does the function have multiple return branches? | Verify path conditions |
| `String concat/format` | Does tainted input enter **structure** or just data? | Assess injection |
| `Collection/map access` | Which index/key or value is retrieved? | Is element modeling accurate? |
| `Library summary` | Real implementation or summary model? | Assess path trustworthiness |

**Line numbers are not a stable finding identity.** Refactoring or code formatting shifts locations; linking history requires rule IDs, source/sink, symbols, fingerprints, and review when needed.

## 15. A Trace Note Table for Consistent Triage

For the SQLi case in Section 6, complete the table:

| Signal | Code Evidence | Certainty Level |
|---|---|---|
| Input comes from client | `@RequestParam String reference` | Present in example |
| Input reaches service/repository | Calls with `reference/normalized` | Present in source |
| Intermediate step removes risk | Only `trim()` | **Insufficient** as SQL sanitizer |
| Sink is SQL text | `Statement.executeQuery(sql)` | Yes |
| Values are bound | No `PreparedStatement` seen on this path | Absent in example |
| Route reachable in production | No deploy/auth info | Unverified |
| DB read/write privileges | No DB grants/profile | Unverified |
| Tenant/owner risk | No policy seen; SQL returns orders | Requires separate assessment |

The last rows cannot automatically flip from "unverified" to "safe" or "exploited." An accurate conclusion separates **static findings** from **impact/exploitability**.

## 16. SARIF: Format Carrying Path Information When Supported by Producer

In many pipelines, CodeQL outputs **SARIF (Static Analysis Results Interchange Format)** for code scanning systems or internal reporting. Fields you may encounter:

| SARIF Component | Purpose |
|---|---|
| `version` | SARIF version, typically 2.1.0 in modern reports |
| `runs[].tool.driver` | Tool name/version, query/rule metadata |
| `runs[].results[]` | Alerts/results from the analysis run |
| `ruleId` | Rule that emitted the finding |
| `message.text` | Issue description from the query |
| `locations` | Primary location of the result |
| `codeFlows` | Flows reported in the result, if any |
| `threadFlows[].locations[]` | Sequence of steps/locations in a represented flow |
| `physicalLocation` | File URI/region of a step or result |
| `partialFingerprints` | Fingerprint field **if supported by producer** |
| `relatedLocations` | Supplementary references, not necessarily the full path |

**Do not assume every SARIF includes `codeFlows`.** Some results have only `locations`; UIs may render traces via separate mechanisms, or import tools may drop metadata. Some steps may share locations or custom explanatory metadata—never fabricate "edges" if the producer did not supply enough data.

## 17. Example of Reading an Abridged SARIF codeFlow

This JSON is an **educational illustration**, not actual CodeQL output:

```json
{
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "ExampleCodeQLLikeProducer",
          "version": "PINNED_VERSION",
          "rules": [
            {
              "id": "java/example-unsafe-sql-flow",
              "shortDescription": {
                "text": "Potential request input in SQL text"
              }
            }
          ]
        }
      },
      "results": [
        {
          "ruleId": "java/example-unsafe-sql-flow",
          "level": "warning",
          "message": {
            "text": "Review request-derived data reaching SQL query text."
          },
          "locations": [
            {
              "physicalLocation": {
                "artifactLocation": {
                  "uri": "src/main/java/example/OrderRepository.java"
                },
                "region": {"startLine": 57}
              }
            }
          ],
          "codeFlows": [
            {
              "threadFlows": [
                {
                  "locations": [
                    {
                      "location": {
                        "physicalLocation": {
                          "artifactLocation": {
                            "uri": "src/main/java/example/OrderController.java"
                          },
                          "region": {"startLine": 18}
                        },
                        "message": {"text": "Request reference enters here"}
                      }
                    },
                    {
                      "location": {
                        "physicalLocation": {
                          "artifactLocation": {
                            "uri": "src/main/java/example/OrderService.java"
                          },
                          "region": {"startLine": 33}
                        },
                        "message": {"text": "Value is passed to repository"}
                      }
                    },
                    {
                      "location": {
                        "physicalLocation": {
                          "artifactLocation": {
                            "uri": "src/main/java/example/OrderRepository.java"
                          },
                          "region": {"startLine": 57}
                        },
                        "message": {"text": "SQL text is executed here"}
                      }
                    }
                  ]
                }
              ]
            }
          ]
        }
      ]
    }
  ]
}
```

How to read it:

1. `ruleId` identifies the **query** that raised the alert.
2. `locations` highlights the primary emphasized spot, here near the sink.
3. Under `codeFlows`, `threadFlows[].locations[]` lists path points reported by the producer: controller → service → repository.
4. Minor steps like assignments/returns/trim may be omitted due to output summarization; **do not assume they do not exist**.
5. Do not treat sample file paths and line numbers as real coordinates; open the **exact source version** of the scan.

### 17.1. Linking Reports to Analysis Runs

SARIF alone may omit full build provenance. Store a manifest alongside it: **source SHA, CodeQL CLI version, query pack revision, DB creation status, language, module coverage, report SHA-256, runner ID, and timestamp**. If a report was mistakenly uploaded from another run, the path may look plausible yet be unrelated to the candidate under review.

## 18. Reading Paths in CodeQL Queries: What Does "path-problem" Mean?

For queries written to report flows, a CodeQL query may declare `@kind path-problem`, using DataFlow/TaintTracking models and `PathGraph` to emit source–sink results. Illustrative **Java query outline**:

```ql
/**
 * @name Example request-derived SQL text
 * @description Educational flow illustration; not a production rule.
 * @kind path-problem
 * @problem.severity warning
 * @id java/example-request-sql-flow
 */
import java
import semmle.code.java.dataflow.DataFlow
import semmle.code.java.dataflow.TaintTracking

module Config implements DataFlow::ConfigSig {
  predicate isSource(DataFlow::Node source) {
    exists(MethodAccess call |
      call.getMethod().getName() = "getParameter" and
      source.asExpr() = call
    )
  }

  predicate isSink(DataFlow::Node sink) {
    exists(MethodAccess call |
      call.getMethod().getName() = "executeQuery" and
      sink.asExpr() = call.getArgument(0)
    )
  }
}

module Flow = TaintTracking::Global<Config>;
import Flow::PathGraph

from Flow::PathNode source, Flow::PathNode sink
where Flow::flowPath(source, sink)
select sink.getNode(), source, sink,
  "Review request input flowing into SQL query text."
```

**Warning about this example:** this is an **educational sketch using the modular data-flow API**; verify compilation on your actual CodeQL version and Java libraries/query packs before use. It is intentionally **broad**: matching only method names `getParameter/executeQuery` without constraining declaring types, framework sources, overloads, sanitizers, query context, or version models. It can produce many false positives and false negatives. **Never use directly as a production quality gate.**

### 18.1. Reading Queries to Understand Where Results Come From

Focus on the key components:

- `isSource`: defines **which node** is considered untrusted input.
- `isSink`: defines which node is sensitive—here the first argument of a method named `executeQuery`.
- `TaintTracking::Global`: taint propagation model broader than direct local-value matching.
- `PathGraph`: enables path visualization for this result kind.
- `flowPath(source, sink)`: requires a modeled flow path from source to sink.
- `select`: attaches the primary location plus source and sink of the alert.

When verifying a real alert, read the **query help, source/sink specs, and model code/overrides** of the version used rather than guessing all logic from the rule name.

## 19. Data Paths May Not Cover Every Execution

Static analysis is an **approximation**. Key reasons:

1. **Framework callbacks** may be incompletely modeled.
2. **Reflection, dynamic dispatch, dependency injection** make call paths hard to resolve.
3. **Third-party libraries** may use models/summaries rather than full source.
4. **Native methods, networks, message queues, RPC** often require cross-boundary modeling.
5. **Aliasing/mutable objects** cause multiple references to point to the same data.
6. **Control-flow/path feasibility** is not always proven accurately.
7. **Sanitizers/validators** may be under-modeled or over-broadly modeled.
8. **Build extraction** failed to include required code in the database.

Absence of a path does not mean safety; presence of a path does not automatically prove it runs on every request. **Separate model limitations** from conclusions about actual code.

## 20. Conditional Branch Guards: Data Reaching Sink Does Not Guarantee Branch Runs

Consider this example:

```java
String value = request.getParameter("reference");
if (!featureFlags.isEnabled("legacySearch")) {
    return List.of();
}
if (!accessPolicy.canUseLegacySearch(currentUser)) {
    throw new AccessDeniedException("Not allowed");
}
String sql = "SELECT id FROM orders WHERE reference = '" + value + "'";
return runRawQuery(sql);
```

A trace may show **request input → SQL text**, yet the reviewer must determine:

- In which environments is `legacySearch` enabled? Could it be turned on later?
- Which roles, tenants, and states does `canUseLegacySearch` check? Are there bypasses?
- Can untrusted users call the route, or only internal jobs?
- Does `runRawQuery` actually run raw SQL or safely rebind?
- If the feature flag is off today, does policy require fixing the **latent vulnerability** before enabling it later?

**Never assume "a guard exists" equals "the guard is correct."** A feature flag off in staging yet on in production changes the conclusion. If conditions remain unverified, status is **NEEDS_REVIEW**, never auto-dismissed.

## 21. Sanitizer: Distinguishing Data Transformation from Risk Elimination

This is the area most prone to false positives or false negatives when reading traces.

| Transformation | Ensures Safety for SQL Structure? | Why? |
|---|---|---|
| `trim()` | No | Only removes whitespace |
| `toLowerCase()` | No | Changes case, still user-controlled |
| `replace("'", "")` | Insufficient | Character blacklists do not replace safe binding |
| Fixed regex allowlist for an enum | Can reduce risk for specific input | Must check whether used as value or SQL identifier |
| `PreparedStatement.setString` for `?` | **Appropriate for SQL values** | Separates data from SQL structure |
| Server-side allowlist for `ORDER BY` column | Appropriate for identifiers when mapped properly | Never allow client to supply free-form SQL tokens |
| HTML escaping | Appropriate for some output contexts | Not a SQL sanitizer |
| URL encoding | No | Encoding alone does not block SSRF/SQLi |

### 21.1. The Mistake: "Validation Exists, So the Path Is a False Positive"

`@NotBlank` or length limits do not make raw SQL concatenation safe. `@Pattern(regexp = "[A-Za-z0-9]+")` may be a useful business-reference input restriction, yet you must prove that invariant **is sufficient, unbypassable, and enforced on the real path**. For SQL values, **parameter binding** remains the standard fix, avoiding reliance on brittle validation assumptions.

### 21.2. Dataflow Taint and Sanitizer Models Are Not Ground Truth

A query may treat a method as a sanitizer/barrier; if the method implementation changes while the model stays outdated, the analyzer can **miss dangerous paths**. Conversely, an unmodeled real sanitizer can produce **false positives**. Review both model and code when a trace looks unusual.

## 22. Fixing SQL Injection at the Root: Prepared Statements and Verification

Replace the raw query snippet:

```java
String sql = "SELECT id, reference FROM orders WHERE reference = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, reference);
    try (ResultSet rs = ps.executeQuery()) {
        return mapRows(rs);
    }
}
```

Here input `reference` still **reaches the database**, but **as a bound value**, not as SQL tokens controlling query structure. That is the crux: **not every flow of untrusted data to a DB is SQL Injection**.

### 22.1. Checks Beyond "The Alert Disappeared"

1. The CodeQL database contains the **fix commit** and exact codepath.
2. An equivalent CodeQL query pack ran and the report is complete.
3. The old path no longer places untrusted input into raw SQL text.
4. Integration tests using synthetic fixtures confirm normal input returns expected results.
5. Negative tests confirm data with special characters is treated as a **value**, without changing query semantics.
6. Verify owner/tenant policies separately; parameter binding does not fix authorization.
7. If staging is used, verify the image digest links to the fix commit.

**Do not close `FIXED_VERIFIED` merely because CodeQL stopped alerting** if the file was excluded, the query pack changed, or the build database omitted the service.

## 23. JPQL/HQL and Dynamic Queries: Same Principle, Different Sinks

A JPA repository may construct JPQL:

```java
// Risky if filterValue is caller-controlled.
String jpql = "SELECT o FROM Order o WHERE o.reference = '" +
              filterValue + "'";
List<Order> orders = entityManager.createQuery(jpql, Order.class)
                                  .getResultList();
```

In this case, the sink is not `Statement.executeQuery` but `EntityManager.createQuery`. **A CodeQL query modeling only JDBC Statement will not catch all JPQL.** Check whether the query pack models JPA/Hibernate and project builders.

Fix:

```java
List<Order> orders = entityManager.createQuery(
    "SELECT o FROM Order o WHERE o.reference = :reference", Order.class)
    .setParameter("reference", filterValue)
    .getResultList();
```

If the dynamic part is a **column name/ORDER BY**, query parameters cannot substitute for identifiers; explicit allowlisting is required. Traces should be read by **sink semantics** rather than merely grepping for `createQuery`.

## 24. SSRF Scenario: URL Source to HTTP Client

```java
@GetMapping("/api/preview")
public String preview(@RequestParam String targetUrl) {
    // Lab-only sample: no destination policy.
    return restTemplate.getForObject(targetUrl, String.class);
}
```

A CodeQL/taint trace may show:

```text
HTTP request.targetUrl
  → PreviewController.preview(targetUrl)
  → RestTemplate.getForObject(targetUrl, String.class)
```

**Questions to ask:** Can the client freely pick the URL? Is there a server-side allowlist for scheme/hostname/port? Are redirects, DNS resolution/rebinding, and private IP/egress policies handled? Is the URL restricted to permitted test domains? Where can outbound network traffic reach?

### 24.1. A False-Positive Candidate Example

Controller accepts `destinationId` yet maps it to a **preconfigured constant URL**:

```java
URI uri = switch (destinationId) {
    case "catalog" -> URI.create("https://catalog.example.test/api");
    case "status"  -> URI.create("https://status.example.test/api");
    default -> throw new IllegalArgumentException("unsupported");
};
return restTemplate.getForObject(uri, String.class);
```

If the model mistakes `destinationId` for a free-form URL and links source→sink without reflecting the mapping, inspect trace and implementation. Even so, a **constant allowlist** still requires reviewing redirects/egress policy; do not close the issue merely on seeing a switch statement.

### 24.2. Safe DAST Verification

Use only endpoints **authorized for testing** in isolated staging, with network allowlists and request limits. Never attempt pointing to internal metadata endpoints or out-of-scope external services. A **mock HTTP service** can prove requests reach only permitted destinations.

## 25. OS Command Scenario: Sinks Need Not Invoke a Shell to Be Dangerous

```java
@PostMapping("/api/reports/run")
public String run(@RequestParam String operation) throws Exception {
    Runtime.getRuntime().exec(operation); // intentionally dangerous in lab
    return "submitted";
}
```

The trace may start at `@RequestParam operation` and reach the argument of `Runtime.exec`. During triage:

1. Is `operation` an **action name** or a **free-form command string**?
2. Does the app map it to server-side fixed operations?
3. Is there a shell interpreter or direct process invocation; how are arguments handled?
4. With what privileges and in which sandbox/container does the service run?
5. Does the route enforce auth/role guards and allowlists?
6. Is there a design that avoids invoking OS commands from requests altogether?

**Do not infer "every `Runtime.exec` is command injection":** a constant command may be legitimate in an internal service, though it remains a sensitive sink. Conversely, `ProcessBuilder` or custom helpers can still be dangerous; unsupported queries/models will miss them.

### 25.1. Fixing Based on Operation IDs

The API should accept an **operation ID from an allowed set**, map it to a server-controlled action, and explicitly verify roles/arguments. Do not merely strip a few characters with regex or rename variables to silence the analyzer. Negative test cases must verify arbitrary commands cannot execute.

## 26. XSS Scenario: Dataflow to HTML/DOM Sinks

On the web frontend:

```javascript
const message = new URLSearchParams(location.search).get("message");
document.getElementById("result").innerHTML = message;
```

A CodeQL JavaScript query may model:

```text
URLSearchParams(...).get("message")  [source]
  → variable message                [propagation]
  → element.innerHTML = message     [sink]
```

### 26.1. Reading the Right HTML Context

- `innerHTML` parses strings as markup; `textContent` renders literal text.
- If user-controlled HTML is an explicit business requirement, use an appropriate sanitizer and DOM sink policy.
- A sanitizer valid for **HTML text** may fail for **URLs/attributes/JavaScript strings**.
- **CSP is defense-in-depth**, not a replacement for fixing unsafe DOM sinks.
- Static paths may need browser tests with **harmless markers** to verify DOM behavior; never test destructive payloads.

Reading a trace means asking not only "does input reach the sink?" but **in what context the sink actually processes the data**. A JSON response differs from an HTML response; the same input string produces different impact.

## 27. BOLA/IDOR: When Data-Flow Paths Cannot Replace Authorization Policy

```java
@GetMapping("/api/orders/{orderId}")
public OrderDto getOrder(@PathVariable String orderId) {
    return mapper.toDto(repository.findById(orderId));
}
```

A static trace may connect `orderId` from the URL to a repository lookup. This **does not automatically prove** whether the user is permitted to read that order. CodeQL/call graphs help locate **where guards need review**, yet object-level authorization requires understanding:

- **Actor:** Alice, Bob, Carol, service/system.
- **Tenant/owner:** who owns the order, who may access it?
- **Policy:** can normal users read only their own orders or the whole tenant's?
- **Guard location:** controller, service, repository, or DB-level RLS?
- **State:** draft, paid, archived, shared; do permissions vary by state?

### 27.1. Fixtures and Negative Controls

| Actor | Tenant | Order Fixture | Marker |
|---|---|---|---|
| `alice-blue` | `tenant-blue` | `order-a` | `SYNTHETIC_ORDER_A` |
| `bob-blue` | `tenant-blue` | `order-b` | `SYNTHETIC_ORDER_B` |
| `carol-red` | `tenant-red` | `order-c` | `SYNTHETIC_ORDER_C` |

Positive control: Carol legitimately accesses `order-c`. Negative control: Alice accessing `order-c` is denied by policy without exposing marker C in responses or side effects. If deployed code differs from CodeQL-scanned code, verification must be marked **not equivalent**, never auto-closing the finding.

**SQL parameter binding does not solve BOLA**, and a data-flow trace from orderId to repository is insufficient to conclude BOLA. Both security layers are tested independently.

## 28. Distinguishing False Positives, False Negatives, and Model Limits

| Phenomenon | Example | Required Action |
|---|---|---|
| **False positive candidate** | CodeQL claims input reaches raw sink, yet real path has verified allowlist | Review guard/model and test, record evidence |
| **False negative candidate** | Query misses sink inside `EntityManager.createQuery` | Check scope/query pack/model |
| **Unreachable path** | Sink lies inside a feature disabled across all target environments | Verify deploy/flags, assess latent risk |
| **Source not attacker-controlled** | Input is mapped server-side from enum to constant | Review trust boundary, not just variable name |
| **Sink has different semantics** | Wrapper safely uses parameter binding | Check actual implementation/type |
| **Outdated model** | New framework, custom controller annotations | Update model/query pack or add custom tests |
| **Coverage gap** | CodeQL DB build missed a module | BLOCKED/NOT_ASSESSED, not TN |
| **Duplicate paths** | Multiple traces share same SQL sink/root cause | Deduplicate logical issue, keep occurrences |

A `FALSE_POSITIVE` conclusion requires **evidence that the alert's hypothesis is wrong within an explicit scope**. Never dismiss simply because "could not reproduce" when ZAP was unauthenticated or feature flags were unknown.

## 29. False Positives Often Begin with Wrong Model Assumptions

Example:

```java
String userChoice = request.getParameter("sort");
String sortColumn = switch (userChoice) {
    case "date" -> "created_at";
    case "name" -> "customer_name";
    default -> "created_at";
};
String sql = "SELECT id FROM orders ORDER BY " + sortColumn;
```

Technically, `sortColumn` is picked from a **constant allowlist**, not accepting arbitrary SQL tokens from the request. If a query flags SQL injection by tracking influence without understanding the switch mapping, the reviewer must prove:

1. No other branch allows injecting free-form input.
2. Resulting SQL characters are solely one of the server-selected **literal tokens**.
3. No other query uses raw `userChoice`.
4. Allowed column sets are not loaded from untrusted sources.
5. Runtime behavior matches the allowlist.

This is a **false positive candidate for SQL injection under the declared invariant**, not a guarantee that future changes to dynamic `ORDER BY` remain safe. Record the scope and re-review trigger when the mapping changes.

## 30. False Negatives Can Stem from Missing Source, Propagation, or Sink

No result is emitted when a query misses at least one link in the chain:

```text
Source model missing?          [unrecognized request/header/body]
       ↓
Propagation model missing?     [custom wrapper, serialization, event bus]
       ↓
Sink model missing?            [custom query builder, new framework]
       ↓
No path reported
```

Beyond models, the database can also miss **modules, libraries, generated code, build profiles**. A full scan reporting 0 findings on a DB missing source does not mean zero bugs.

### 30.1. Investigating a Broken Path

1. Locate source/sink in code via static search or a Semgrep pattern rule.
2. Confirm the CodeQL DB contains both source and sink (matching language/build).
3. Check whether the query supports that framework and sink kind.
4. Break down source–parameter–return–sink; locate where the model stops connecting.
5. Check whether a sanitizer/barrier was modeled too broadly.
6. Build a minimal fixture with a simplified data path to reproduce.
7. If needed, use a reviewed and tested custom CodeQL model/query, or API tests.

**Never disable sanitizers globally just to generate more alerts.** Model adjustments must have regression tests for both true positives and hard negative cases.

## 31. Reading Long Traces: Split into Meaningful Segments

With traces spanning many classes, reading line by line without structure becomes exhausting. Split into:

```text
Segment A — Entry / source
  HTTP request binding → controller parameter

Segment B — Application propagation
  controller → service → normalization → repository argument

Segment C — Sensitive construction
  query builder → concatenation / formatted SQL text

Segment D — Sink / operation
  Statement.executeQuery(sql)

Segment E — Security context
  role/tenant guard, feature flags, DB permissions, deployed artifact
```

Each segment can record an **evidence ref** (commit/file/method/test). Segment E is often **not fully represented in the trace**, yet dictates impact. That is why CodeQL dataflow and DAST/API testing complement one another.

## 32. When One Finding Has Multiple Source–Sink Paths

Suppose the same `runRawQuery(sql)` is called from:

- Public route `GET /api/orders/search` with free-form input.
- A batch job receiving data from a third-party queue.
- A migration job using a server-configured constant SQL string.

One CodeQL result might display **one path**, multiple results sharing the sink, or summarized paths. Never assume only a single path exists. When fixing:

1. Enumerate **callers/entrypoints** to inspect.
2. Distinguish **sharing one root cause** from distinct vulnerabilities.
3. Assess each source by trust boundary and exposure.
4. Fix at a shared safe layer if sensible, yet test every critical entrypoint.
5. Do not close all occurrences just because one API test passed.

### 32.1. Deduplication Without Losing Original Traces

Triage systems may group multiple occurrences under one **logical finding ID**; keep source, sink, rule, path reports, and tool versions. When code moves, fingerprints may change; review mappings instead of automatically treating findings as new or fixed.

## 33. Question-by-Question Triage and Confidence-Labeled Conclusions

| Question | Evidence Type | Conclusion to Record |
|---|---|---|
| Is source caller-controlled? | Controller/parser/actor tests | CONFIRMED or NEEDS_REVIEW |
| Is propagation valid? | Callsites, assignments, wrappers, model | VALID_FLOW / MODEL_GAP |
| Does sink have risky semantics? | API type, implementation, driver | CONFIRMED_SINK / TYPE_MISMATCH |
| Is sanitizer sufficient? | Allowlist, prepared binding, unit tests | EFFECTIVE / INSUFFICIENT / UNKNOWN |
| Do guards allow path feasibility? | Auth roles, flags, code branches | REACHABLE / CONDITIONED / UNVERIFIED |
| What is the impact? | Data class, DB grants, synthetic runtime tests | OBSERVED / PLAUSIBLE / UNKNOWN |
| Has fix been verified? | Fix commit + scan + test on right digest | FIXED_VERIFIED or FIX_PENDING |

**Scanner confidence ≠ post-triage confidence ≠ risk level.** A trace with a clear source–sink affecting only public data carries different impact from one reading multi-tenant secrets. Conversely, an uncertain trace reaching an extremely dangerous sink deserves **priority review**, not an automatic Low.

## 34. Template for Recording Triage Notes of a CodeQL Path Finding

```yaml
# Illustrative internal data, not an original CodeQL schema.
finding_id: SEC-QL-014
tool: CodeQL
rule_id: java/example-request-sql-flow
scan:
  source_sha: "<FULL_SOURCE_SHA>"
  language: java
  query_pack_revision: "<PINNED_QUERY_PACK>"
  database_id: codeql-java-db-1042
  scan_status: completed
  report_sha256: "<REPORT_SHA256>"
path:
  source: "OrderController.search(reference)"
  intermediate:
    - "OrderService.searchByReference(reference)"
    - "OrderRepository.findMatching(normalized)"
  sink: "Statement.executeQuery(sql)"
  key_transformation: "String concatenation in SQL text"
review:
  source_control: request_parameter
  guard: NEEDS_REVIEW
  sanitizer: INSUFFICIENT
  impact: UNKNOWN
  confidence: HIGH_CONFIDENCE_STATIC_FLOW
  disposition: NEEDS_REVIEW
  owner: orders-service-team
  next_action: "Replace raw SQL concatenation with parameter binding"
evidence_refs:
  - "reviews/source-sink-SEC-QL-014"
  - "tests/sql-reference-regression"
```

**Example only**, not claiming an actual scan occurred. A good record does not just state `severity=HIGH`, it holds **the path, rationale, missing pieces, owner, and verification steps**. Avoid copying raw secrets or request tokens into reports.

## 35. SAST Paths and Runtime Verification Are Two Different Evidences

A CodeQL trace appears on **source commit c2**; runtime verification requires ensuring staging runs the **artifact built from c2**. If staging still runs an image from c1, ZAP seeing no issue **does not prove fix c2 works**.

```mermaid
sequenceDiagram
    participant Dev as Developer
    participant CI as Trusted CI
    participant QL as CodeQL
    participant Env as Isolated staging
    participant Test as ZAP/API tests
    Dev->>CI: PR fix commit c2
    CI->>QL: Analyze exact source c2 + pinned queries
    QL-->>CI: SARIF path results + scan manifest
    CI->>CI: Build immutable image digest d2
    CI->>Env: Deploy d2 + config revision k2
    Env-->>CI: Verify rollout d2 stable
    CI->>Test: Run authorized synthetic tests
    Test-->>CI: Runtime behavior + sanitized evidence
    CI-->>Dev: Triage decision + verified artifact/evidence refs
```

For SQLi, DAST/API tests should verify **input is processed as data, responses are valid, and no policy-violating side effects occur** on fixtures. Passive ZAP scans cannot always test SQLi, especially when routes require auth, session state, or complex workflows.

## 36. Semgrep and CodeQL: Reading Pattern Findings vs. Trace Findings

**Semgrep** lets you write concise rules:

```yaml
rules:
  - id: java.review-direct-sql-concat
    languages: [java]
    severity: WARNING
    message: Review concatenated SQL text passed directly to JDBC executeQuery.
    pattern: $STMT.executeQuery($LEFT + $RIGHT)
```

This structural rule matches only **direct string concatenation in the argument**; it can miss `String sql = ... + input; executeQuery(sql)`. CodeQL dataflow can detect intermediate paths when queries/models support them, yet may also yield false positives/false negatives due to guards/models.

| Criterion | Semgrep Structural Rule | CodeQL Path/Dataflow Result |
|---|---|---|
| Primary signal | Questionable code structure worth reviewing | Modeled source–sink path |
| Evidence | Rule ID, location, metavariables | Source, steps, sink, code flow |
| Common misses | Intermediate variables, helpers, refactors | Missing models, DB coverage, sanitizer assumptions |
| Best suited for | Specific patterns for early PR scanning | Tracing flows across multiple methods |
| Limitations | Does not prove exploitability | Does not prove runtime exploitability |
| Supplements | Semgrep taint depending on version/rules | API/DAST tests, framework/business review |

**Never assume one tool is "always more accurate"** without comparing on representative datasets with matching bug classes and ground truth. Use complementary outputs to verify traces and broaden detection.

## 37. Running a Review Session: From Alert to Action

A team workflow:

1. **AppSec** reads query help, source/sink, and flags assumptions.
2. **Developer** opens controller/service/repository implementations to confirm propagation.
3. **Domain owner** identifies assets, roles, tenants, and impact.
4. **QA/security tester** builds positive/negative controls on synthetic fixtures.
5. **Developer** fixes the root cause; avoids mere suppressions or variable renames.
6. **CI** re-scans the exact source/build, recording scan health and reports.
7. **Tester** verifies staging at the matching digest if runtime behavior is needed.
8. **Reviewer** concludes, recording disposition, scope, remediation deadline, and evidence refs.

### 37.1. Sample Well-Written Explanation

> Source is `reference` from `GET /api/orders/search`; the variable passes through `OrderService.searchByReference`, `trim()` does not make it safe SQL literal content, and the repository concatenates input into SQL text before calling `Statement.executeQuery`. Replace with parameter binding and verify positive/negative fixtures; DB privileges, role/tenant checks, and deployment state remain unverified.

This is far more useful than "CodeQL reported High, fix immediately" because it lists **the evidence chain, assumptions, and concrete actions**.

## 38. CodeQL CLI/SARIF in CI: Keeping Exact Run Provenance

In an environment with a CodeQL database built from the **right source/build and language**, an analysis example:

```bash
# Illustrative example. ./codeql-db and suite must exist and match the language.
codeql database analyze ./codeql-db \
  ./queries/security.qls \
  --format=sarif-latest \
  --output=codeql-results.sarif
```

**Merely running the command is not enough**:

- CodeQL CLI version and query pack/suite must be pinned.
- CodeQL database must include all required modules/languages.
- Build/extraction errors, query failures, timeouts, and partial results must be detected.
- SARIF needs schema/integrity validation and linkage to the DB's source SHA.
- A query pack change can raise/lower path counts **even with unchanged code**.
- Reports must have restricted access; code snippets and internal paths can be sensitive.

Do not infer `0 paths = safe` if queries failed to run, the database lacks the service, or source/sink models do not cover the framework.

### 38.1. Storing Metadata Alongside the Report

```json
{
  "scanRunId": "codeql-java-1042",
  "sourceSha": "<FULL_SOURCE_SHA>",
  "codeqlVersion": "<PINNED_CLI_VERSION>",
  "queryPackRevision": "<PINNED_QUERY_REVISION>",
  "databaseBuildStatus": "completed",
  "languages": ["java"],
  "modulesAssessed": ["orders-api"],
  "modulesNotAssessed": ["billing-api"],
  "reportRef": "reports/codeql-java-1042.sarif",
  "reportSha256": "<REPORT_SHA256>",
  "scanStatus": "partial"
}
```

This **hypothetical** manifest deliberately records `billing-api` as unscanned, so it must not be used to **PASS the entire monorepo**. The `partial` status must be clearly surfaced in the quality gate.

## 39. CodeQL Baselines: Same Finding or New Path?

When introducing CodeQL into a legacy codebase, many old alerts may exist. A **debt baseline** separates inventoried issues from **newly detected PR findings**; a **PR merge-base** is the commit compared for source changes—the two baselines do not necessarily coincide.

| Case | How to Evaluate |
|---|---|
| Same source/sink, shifted line numbers | Likely `EXISTING` after correlation/review |
| Added path from public route to old sink | Risk may increase, despite old sink fingerprint |
| Query pack upgrade finds extra path in old code | `NEWLY_DETECTED`, not necessarily `NEWLY_INTRODUCED` |
| Finding vanishes because file was excluded | `NOT_ASSESSED`, not `FIXED` |
| DB build fails yet SARIF is empty | `BLOCKED` |
| Trace fixed with binding and tests PASS | `FIXED_CANDIDATE` → verify per policy |
| Rationalized suppression with limited review | `FALSE_POSITIVE` or scoped exception, preserve audit |

Never reset the debt baseline after every merge to reclassify new findings as "legacy." **An existing verified alert with severe impact can still block release** under policy, even if the PR did not introduce it.

## 40. Quality Gate for Path Findings: Separating Scan Health and Risk

A secure pipeline should decide in order:

```mermaid
flowchart TD
    A["CodeQL report + source SHA + query pack"] --> B{"DB build and scan coverage valid?"}
    B -- "No" --> X["BLOCKED / NOT_ASSESSED"]
    B -- "Yes" --> C["Parse SARIF, correlate finding + path"]
    C --> D["Source / propagation / sink / guard review"]
    D --> E{"Evidence sufficient per policy?"}
    E -- "No" --> R["NEEDS_REVIEW + owner + deadline"]
    E -- "Yes" --> F{"Blocking new risk or legacy critical?"}
    F -- "Yes" --> G["FAIL + remediation/approved mitigation"]
    F -- "No" --> H["PASS within scope, continue tracking debt"]
    H --> I["Build/deploy staging digest"]
    I --> J["ZAP / API regression + release evidence"]
```

**PR gate PASS does not prove production is secure.** It shows checks **evaluated in that stage** passed. Releases may still need DAST/authorization tests on the exact artifact digest, and a Critical legacy finding can still trigger `FAIL`.

## 41. Multi-Actor Scenario: One Trace Does Not Replace Role/Tenant Tests

In the ordering system:

```text
Alice (tenant-blue) → GET /api/orders/order-a  [valid]
Alice (tenant-blue) → GET /api/orders/order-c  [must be denied]
Carol (tenant-red)  → GET /api/orders/order-c  [valid]
```

CodeQL can trace `orderId` to a SQL/query parameter, yet does not verify the owner/tenant guard is correct. Having a **clean trace for SQL injection** speaks only to SQL statement handling, not which user owns the data. Teams must verify:

1. **Positive controls:** right session/role/tenant accesses the right resource.
2. **Negative controls:** wrong actor cannot read markers or trigger side effects.
3. **Preflight:** valid tokens, right API routes, populated fixtures.
4. **Correct build:** staging digest matches release candidate.
5. **Oracle:** status codes, response bodies, database/event mutations.

Never use real customer data as proof. Synthetic markers `SYNTHETIC_ORDER_A/B/C` verify enforcement without leaking personal data.

## 42. Practice Exercise A: Annotate a SQL Trace

**Given hypothetical trace:**

```text
1  Controller.search(@RequestParam reference)
2  Service.searchByReference(reference)
3  String normalized = reference.trim()
4  Repository.findMatching(normalized)
5  String sql = "SELECT ..." + normalized + "'"
6  Statement.executeQuery(sql)
```

**Tasks:**

1. Identify the source, sink, and propagation/transformation steps.
2. Explain why `trim()` does not make a SQL value safe.
3. Distinguish what is known from source vs. what must be checked at runtime.
4. Propose a fix using `PreparedStatement`.
5. Write positive/negative controls using fixtures; use no real data.
6. Explain why **fixing SQLi does not automatically fix BOLA**.
7. Choose triage states before and after fixing/testing.

### 42.1. Solution Guide

**Source** is HTTP `reference`, **sink** is SQL text in `Statement.executeQuery`, with steps through service/trim/repository and concatenation. `trim` only alters whitespace, not separating code from data. Static flow risk is grounded; **exploit prerequisites and impact** still need checking. Fix via binding, rescan the right commit, test query semantics and owner/tenant permissions, then close per policy.

## 43. Practice Exercise B: Classify Misleading Trace Cases

| Scenario | Key Question | Handling Direction |
|---|---|---|
| **B1** Taint reaches `Statement.executeQuery`, yet value passes narrow enum mapping | Is the mapping truly constant/allowlist across all branches? | Review; false-positive candidate if invariant holds |
| **B2** CodeQL SQLi path silent on `EntityManager.createQuery` | Do queries/models support JPQL? | Capability/coverage review, check for FN |
| **B3** Source→`RestTemplate` URL, host chosen by caller | Are there server-side destination/egress controls? | SSRF triage, staging mock test |
| **B4** Source→`Runtime.exec`, admin-only route | Should admins be allowed arbitrary commands? | Do not treat auth as a substitute for operation allowlist |
| **B5** Route looks up order ID, SQL properly bound | Is there owner/tenant authorization? | Independent API BOLA test |
| **B6** Empty SARIF, CodeQL DB lacks billing-api | Is scan coverage trustworthy? | BLOCKED, do not mark 0 vulnerabilities |
| **B7** CodeQL paths change after query pack upgrade | Did source/sink/fingerprint/rule models change? | Newly detected vs. new code review |
| **B8** CodeQL path gone, staging runs old image | Do fix commit and digest match? | Runtime verification BLOCKED |

### 43.1. Supplementary Question

If a CodeQL query only models sources from `HttpServletRequest.getParameter`, can it miss Spring's `@RequestBody`? Possibly, depending on models/queries. What if Semgrep detects a dangerous sink while CodeQL emits no path? Verify DB/query scope, input sources, and propagation models; do not assume CodeQL "refutes" Semgrep merely by staying silent.

## 44. Practice Exercise C: Write an Evidence-Backed Finding Record

Create a record for `SEC-QL-014` containing at least:

- Rule/query ID, **source SHA**, and CodeQL database/build status.
- Source expression, propagation sequence, sink, and type/overload.
- Guards/sanitizers, known gaps, auth/feature-flag assumptions.
- Asset, assumed impact, confidence, review status.
- Fix commit/PR, positive/negative tests, staging image digest (if any).
- Report hash, query pack revision, owner, due date, decision.

**Grade on reasoning quality, not field count.** A `CONFIRMED` record lacking evidence, route, and asset details is weaker than a `NEEDS_REVIEW` record explicitly naming what is missing and the verification plan.

## 45. Gherkin: Acceptance Criteria for Reading and Verifying Traces

```gherkin
Feature: Reading and verifying data-flow traces from CodeQL

  Scenario: Distinguish source, propagation, and sink
    Given a trace from an HTTP request parameter through a service to JDBC Statement
    When a reviewer reads the path in the CodeQL report
    Then the reviewer identifies source, intermediate steps, and sink
    And the reviewer documents assumptions about guards and runtime reachability

  Scenario: Trim is not treated as a SQL sanitizer
    Given HTTP input is trimmed before concatenation into SQL text
    When a reviewer evaluates the dataflow to Statement.executeQuery
    Then trim is not treated as parameter binding
    And the finding still requires remediation or verification per policy

  Scenario: Prepared statement handles input as data
    Given a SQL statement uses a placeholder for reference
    And the application binds reference via PreparedStatement.setString
    When running tests with synthetic values and special characters
    Then the query preserves its SQL structure
    And behavior is correct for valid data

  Scenario: Missing CodeQL database module does not prove safety
    Given service billing-api is within mandatory scan scope
    And the CodeQL database does not contain billing-api code
    When SARIF shows no findings in billing-api
    Then billing-api coverage is BLOCKED or NOT_ASSESSED
    And CI does not automatically report security PASS for the module

  Scenario: Do not infer BOLA from an ID-to-repository data path
    Given an API looks up an order by orderId
    And dataflow to the repository is displayed
    When a reviewer assesses object authorization
    Then the reviewer must separately check owner/tenant policy
    And negative API tests use two synthetic tenants to verify

  Scenario: Closing a finding requires matching source and artifact
    Given the SQL injection fix is in commit c2
    And staging currently runs an image from commit c1
    When DAST does not reproduce the alert on staging
    Then runtime verification of c2 is BLOCKED
    And the finding is not automatically closed as FIXED_VERIFIED for c2

  Scenario: Upgrading CodeQL query pack does not mean the PR introduced the bug
    Given the source SHA is unchanged
    And the new query pack detects an additional flow compared to the old pack
    When the pipeline classifies findings
    Then the newly visible finding is recorded as NEWLY_DETECTED for triage
    And is not automatically flagged NEWLY_INTRODUCED by the current PR
```

Gherkin represents **acceptance criteria**, not runnable tests without fixtures, step definitions, CodeQL analysis, scanner manifests, and API tests. Never use live exploit payloads or unauthorized targets to satisfy learning exercises.

## 46. Checklist Before Concluding a CodeQL Path Finding

- [ ] Recorded exact **query ID, version, source SHA, database build status, and report hash**.
- [ ] Determined whether the result has an actual **code flow/path** or only a location alert.
- [ ] Distinguished **static** path graphs from runtime execution traces.
- [ ] Read the source: request, message, file, config, or other origin; actor/trust boundary?
- [ ] Read the sink: method type/overload and which argument is sensitive?
- [ ] Walked every propagation step, including assignments, parameters, returns, and object fields.
- [ ] Identified transformations such as concat, trim, parse, mappings, and aliases.
- [ ] Distinguished value flow from taint tracking; transformed data is not automatically safe.
- [ ] Checked whether the source–sink connection is modeled accurately for the framework.
- [ ] Checked **auth, owner/tenant, feature flags, and control-flow reachability** outside the path.
- [ ] Checked whether sanitizers/allowlists are **effective for the sink context**, not just by function name.
- [ ] Never treated `trim` or `replace` as a SQL sanitizer instead of prepared binding.
- [ ] Never treated CSP as a replacement for contextual output encoding.
- [ ] Distinguished SQL value binding from dynamic SQL identifiers requiring allowlists.
- [ ] Checked for additional callers and paths reaching the same root cause; preserved occurrence evidence.
- [ ] Documented unknown assumptions instead of guessing exploitable/safe.
- [ ] Assessed impact by data class, role, tenant, and DB/network/process permissions.
- [ ] False positives have evidence and review scope; avoided blanket suppressions.
- [ ] False negatives/coverage gaps are documented when query packs or DBs lack models/code.
- [ ] SARIF `codeFlows` read from actual data; no nonexistent steps fabricated.
- [ ] `0 findings` applies strictly within the completed and verified query/DB scope.
- [ ] Never substituted a PR source SHA for the deployed runtime digest.
- [ ] Tested fixes with positive/negative tests; never relied solely on alert disappearance.
- [ ] Separate API tests cover BOLA/mass assignment and owner/tenant business logic.
- [ ] ZAP/passive scans are not mistaken for complete SQLi/authz testing.
- [ ] Tool errors, invalid reports, or missing coverage produce `BLOCKED`, not PASS.
- [ ] Legacy baseline has owner/SLA; newly detected from rule changes separated from newly introduced.
- [ ] Scan reports and triage records leak no real tokens/PII/secrets.
- [ ] Security gate records risk, confidence, owner, deadline, decision, and evidence refs.
- [ ] Review path exists when CodeQL/Semgrep results disagree; neither tool assumed infallible.

## 47. Summary

**Reading data-flow traces of security findings** is an essential skill when using **CodeQL**: start at the **source**, follow **arguments, parameters, assignments, returns, and transformations**, then inspect the **sink and security invariant**. Distinguish **static data-flow/taint paths** from **runtime execution paths**, checking **guards, sanitizers, model gaps, and database coverage** before deciding whether an alert is true, false, or needs verification. A SQLi path may lead to a parameter-binding fix, yet **a path does not prove exploitability**, and its disappearance does not prove the bug is fixed.

In **DEVSECOPS_SAST_DAST**, use **CodeQL/SARIF** to trace source–sink flows and drive root-cause fixes; **Semgrep** complements with structural patterns and early PR checks; **OWASP ZAP with API/browser tests** verifies behavior on deployed artifacts in authorized staging with synthetic data. Combine these pieces in CI/CD alongside source SHA, query pack, coverage, owner, and triage records to make explainable decisions. **A skilled trace reader not only follows arrows to the sink, but verifies whether data, permissions, and execution conditions actually create risk within the examined scope.**
