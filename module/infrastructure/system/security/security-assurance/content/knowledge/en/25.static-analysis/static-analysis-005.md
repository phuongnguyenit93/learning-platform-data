# Data Flow Analysis in Static Analysis for Security Assurance

## 1. What Is Data Flow Analysis?

**Data flow analysis (DFA)** is a program analysis method for inferring **information about values, origins, states, and data usage as data moves across statements and control branches**, without necessarily executing the program on every real-world input.

In **Static analysis**, DFA helps answer questions such as:

- Which values can reach a statement?
- Where was a value defined here and how has it been modified?
- Can untrusted input reach SQL, a shell, a file path, or an HTTP client?
- Can sensitive data reach logs, responses, or an external service?
- Can a variable be null or uninitialized?
- Can a branch be reached under specific conditions?
- Is there a path routing data through a sanitizer or authorization check?
- What security state changes can a method or component cause?

In the **SECURITY_SECURITY_ASSURANCE** module, DFA results serve as **conditional static analysis evidence**, supporting the chain:

**Security objective → Threat scenario → Requirement → Static-analysis rule/model → Finding/trace → Triage → Remediation → Security test → Verified evidence.**

DFA often forms the foundation of **taint analysis**, checking injection flaws, uncontrolled data flows, and many SAST rules. It also supports compiler optimization and code quality checks, though this lesson focuses on **security and assurance**.

> **Key point:** DFA reasons over a program model and tool assumptions. An alert is evidence of a flow path worth examining; it does not automatically prove real-world exploitability. Conversely, zero alerts does not prove the application has no vulnerabilities.

### 1.1. Distinguishing Data Flow Analysis from Data Flow Diagrams

Two similarly named concepts serve different purposes:

| Concept | Analysis level | Example | Output |
| --- | --- | --- | --- |
| **Data Flow Diagram (DFD)** | Architecture/system | Browser → API → database | Data flows across components, trust boundaries |
| **Static data flow analysis** | Code/program representation | Request parameter → variable → SQL call | Facts at program points and paths/source–sink |
| **Dynamic taint tracking** | Execution of selected real inputs | Tagged data propagated at runtime | Flows observed in specific executions |
| **Control flow analysis** | Control transfer possibilities across basic blocks | if/else/loop/exception | Control Flow Graph, reachability |
| **Data lineage** | Data/analytics systems | Source table → ETL → report | Data provenance across data pipelines |
| **Information flow security** | Information propagation properties | Secrets must not influence public output | Noninterference/declassification policies per model |

DFA uses a **Control Flow Graph (CFG)** to compute facts over code. Architecture-level DFDs help identify **sources/sinks and boundaries** needing code-level modeling. Both support threat modeling, yet must not be equated.

### 1.2. Small Example

~~~java
String search = request.getParameter("q");
String sql = "SELECT * FROM orders WHERE reference = '" + search + "'";
jdbcTemplate.execute(sql);
~~~

Data flow analysis questions:

1. Does **search** originate from client-controlled data?
2. Does string concatenation propagate the **untrusted** property to **sql**?
3. Is **sql** passed to a SQL execution method?
4. Is there any parameter binding, validation, or sanitizer between source and sink?
5. If not, should **potential SQL injection** be reported for testing/review?

This identification **requires no concrete SQL payload execution**, yet API, connection context, and actual exploitability must still be assessed before concluding.

## 2. Why Is DFA Essential for Security Assurance?

A scanner searching only for keywords might detect **execute(sql)** without distinguishing:

- SQL built from trusted constants.
- SQL concatenated with user input.
- SQL using proper parameterized queries.
- SQL assembled across multiple methods and wrappers.
- SQL on an unreachable code path.
- SQL stored in an object and used later in another module.

DFA places detections in the **context of value propagation**, thereby improving SAST signal quality and prioritizing reviews.

### 2.1. From Checklists to Evidence-Based Assessment

A checklist item saying “no SQL injection” is insufficient without knowing how to verify it. DFA can provide:

- Source location receiving untrusted data.
- Propagation and transformation steps.
- Sensitive sink and API semantics.
- Checks/sanitizers recognized by the tool.
- File/line/function and call chain.
- Rule/query ID, tool version, and scan configuration.
- Assumptions about libraries, entry points, and control flow.

However, it must be paired with:

- **Code/architecture review:** verify semantics of sources, sinks, and validation.
- **Unit/integration tests:** confirm behavior on real builds.
- **Runtime/cloud tests:** check permissions and data access.
- **Threat model:** assess reachability, attacker control, and business impact.
- **Assurance review:** inspect scope, evidence quality, and residual risk.

### 2.2. Value Across Development Stages

| Stage | How DFA helps | Evidence to retain |
| --- | --- | --- |
| Design | Identify untrusted/trusted data boundaries needing rules | Requirements, threat model, source–sink taxonomy |
| Development | Early feedback when code introduces unsafe flows | IDE/PR findings, diffs, reviewers |
| Build/CI | Scan defined code/version/rule sets | Scan ID, commit, config, SARIF/reports |
| Triage | Identify flows and exploit conditions | Source–sink trace, applicability review |
| Fix | Design cuts to unsafe paths at the right spot | Patches, guards, API migrations |
| Test | Verify behavior against threats | Positive/negative tests, build digests |
| Release | Prevent scanner bypasses or unresolved blockers | Gate decisions, exceptions |
| Operation | Monitor drift and recurring vulnerabilities | Scan trends, production artifact linkage |
| Audit | Prove process and selected code properties | Reviews, evidence lineage, closures |

## 3. Foundational Concepts: Program Point, CFG, and Def-Use

### 3.1. Program Point

A **program point** is a position immediately before or after an instruction or statement where we want to know a fact.

Example:

~~~java
String input = request.getParameter("name");   // p1
String normalized = input.trim();              // p2
String msg = "Hello " + normalized;            // p3
logger.info(msg);                              // p4
~~~

Facts may be:

- At p1: input originates from a request parameter.
- At p2: normalized remains influenced by input; trim does not by itself make it safe.
- At p3: msg is constructed from input.
- At p4: message passed to a logging sink contains client-controlled data.

If input were a secret from a confidential source, the same flow could involve **sensitive data disclosure** rather than log injection.

### 3.2. Basic Block and CFG

A **basic block** is a linear sequence of statements with a single entry and exit; a **Control Flow Graph** connects basic blocks via directed edges representing possible control transfers.

~~~java
String value = request.getParameter("q");
if (value == null) {
    value = "";
}
String normalized = value.strip();
use(normalized);
~~~

Simplified CFG:

~~~mermaid
flowchart TD
    A["Entry: value = request.getParameter(q)"] --> B{"value == null?"}
    B -- "true" --> C["value = empty string"]
    B -- "false" --> D["keep value"]
    C --> E["normalized = value.strip()"]
    D --> E
    E --> F["use(normalized)"]
~~~

To infer facts at **E**, the engine must **merge facts from predecessor paths**. If one branch is safe and the other remains tainted, the merged result depends on the data-flow domain and operator.

### 3.3. Control Flow Differs from Data Flow

**Control flow** asks: can execution move from node A to node B?

**Data flow** asks: if B executes, which values can reach B, from where, and in what state?

These relationships are connected yet distinct. An unreachable branch can eliminate a data-flow path; conversely, an edge in the CFG does not prove user input actually traverses that edge.

### 3.4. Definition and Use

A **definition (def)** writes a value to a variable or memory location. A **use** reads that value.

~~~java
int total = 0;                 // def total #1
if (premium) {
    total = 100;               // def total #2
}
int fee = total / 10;          // use total, def fee
~~~

At the use of total, it may receive definition #1 or #2 depending on the path. **Reaching definitions analysis** determines which definitions can reach a use without being overwritten.

### 3.5. Def-Use Chains and Use-Def Chains

- **Def-use:** from an assignment, find where that value is used.
- **Use-def:** at a use, find which definitions can supply that value.

These links trace:

**request input → intermediate variable → method argument → database query**.

When dealing with mutable variables, aliases, collections, and heap state, a definition is no longer a simple single-line assignment; engines must model memory locations and side effects.

### 3.6. SSA and Phi Nodes

**Static Single Assignment (SSA)** ensures each variable version is defined only once. Values merged across branches are represented by a **phi node**.

Conceptual example:

~~~text
v1 = getUntrustedInput()
if condition:
    v2 = sanitize(v1)
else:
    v3 = v1
v4 = phi(v2, v3)
sendToSink(v4)
~~~

If the else branch passes unprotected v1 to the sink, the data-flow join must preserve the **untrusted** possibility. Calling sanitize on one path does not prove all paths are safe.

SSA is a representation assisting analysis, not an automatic data protection mechanism.

## 4. Essential Data-Flow Framework Theory

A data-flow problem typically consists of:

1. **Program graph:** CFG or interprocedural graph.
2. **Domain:** facts to track.
3. **Transfer function:** how each instruction transforms facts.
4. **Merge/meet operator:** combines facts from multiple paths.
5. **Direction:** forward or backward analysis.
6. **Boundary conditions:** initial facts at entry/exit.
7. **Solver:** iterative algorithm reaching a fixpoint or approximation.

### 4.1. Forward Analysis Equations

For node n:

\[
IN[n] = \bigsqcup_{p \in pred(n)} OUT[p]
\]

\[
OUT[n] = F_n(IN[n])
\]

Where:

- **IN[n]:** facts before the node.
- **OUT[n]:** facts after the node.
- **pred(n):** predecessors in the CFG.
- **F_n:** transfer function of the node.
- **\(\bigsqcup\):** domain-appropriate merge operator; e.g., **union** for a may-taint analysis.

Not every problem uses union: **must analysis** may use intersection/meet with different initialization. The right operator depends on the lattice and what needs to be proven.

### 4.2. Backward Analysis Equations

For backward data-flow, use successors:

\[
OUT[n] = \bigsqcup_{s \in succ(n)} IN[s]
\]

\[
IN[n] = F_n(OUT[n])
\]

For example, **liveness analysis** asks which variables may be used in the future before being redefined.

In security, backward slicing from a sink finds sources or paths capable of influencing the sink.

### 4.3. Domain, Lattice, and Information Ordering

A simple taint-source domain example:

- **CLEAN:** no untrusted flow found in the model.
- **TAINTED:** potentially influenced by untrusted input.
- **UNKNOWN:** model cannot determine in this situation.

These labels are illustrative. An implementation may use a **set of source IDs**, a **set of taint kinds**, a product lattice, or context-specific states. If a tool treats UNKNOWN as safe, it can introduce serious false negatives.

For may-taint using sets of sources:

- Domain: set of source IDs reachable at a program point.
- Bottom: empty set.
- Merge: set union.
- Assignments generally copy or transform source sets.
- Source instructions add source IDs.
- Sanitizers have sink/context-specific semantics and can remove or transform a taint kind.
- Fixpoint: reached when no facts change further.

### 4.4. Transfer Functions and GEN/KILL

For reaching definitions, we can write:

\[
OUT[n] = GEN[n] \cup (IN[n] \setminus KILL[n])
\]

- **GEN[n]:** definitions created by the node.
- **KILL[n]:** older definitions overwritten.
- **IN[n]:** definitions able to reach the node.
- **OUT[n]:** definitions continuing out of the node.

For taint, the same **propagate/overwrite** idea must account for strong vs weak updates and aliasing; never apply naive GEN/KILL to arbitrary heap updates.

### 4.5. Fixpoints and Loops

Loops introduce cycles into the CFG:

~~~java
String result = "";
for (String piece : pieces) {
    result = result + piece;
}
send(result);
~~~

The engine iterates propagating facts along edges until no new information emerges. With finite-height lattices and monotonic transfer functions, worklist solvers converge. Infinite domains or complex numerical abstractions typically require **widening/narrowing** to guarantee convergence.

### 4.6. Worklist Solver Pseudocode

~~~text
for every node n:
    IN[n]  = initial_fact(n)
    OUT[n] = initial_fact(n)

worklist = all_reachable_nodes

while worklist is not empty:
    n = remove_one(worklist)
    new_in  = merge(OUT[p] for p in predecessors(n))
    new_out = transfer(n, new_in)

    if new_in != IN[n] or new_out != OUT[n]:
        IN[n] = new_in
        OUT[n] = new_out
        add successors(n) to worklist
~~~

This is **pseudocode**, not a complete general solver; initialization, backward traversal, exceptions, call summaries, and termination depend on the analysis problem.

## 5. Hand-Traced Example: Source → Intermediate Variable → Sink

Consider the program:

~~~java
String user = request.getParameter("user");
String prefix = "welcome:";
String result;

if (enabled) {
    result = prefix + user;
} else {
    result = prefix;
}

logger.info(result);
~~~

Assume the rule objective is detecting **untrusted data reaching a logging sink**.

### 5.1. Initial Facts

- `getParameter` is source S-REQ.
- **user** carries taint set {S-REQ}.
- **prefix** has the empty taint set.

### 5.2. Handling Branches

- `enabled` branch: `result` carries {S-REQ}.
- `else` branch: `result` carries the empty set.
- At join: may-taint merge = {S-REQ} ∪ {} = {S-REQ}.

### 5.3. Sink

- `logger.info(result)` receives a value **potentially influenced by the user**.
- The engine may report a taint path.
- Whether it is a **vulnerability** depends on rule criteria: log injection, log forging, high-cardinality logging, data tier, encoding, log processors, and policy.

**An untrusted flow to a logger does not automatically mean a vulnerability.** Reviewers must determine if the value poses danger at that specific sink or is safely handled in logs.

### 5.4. Taint Is Not the Same as Secret

“Untrusted” and “sensitive” data are two distinct label classes:

- **Untrusted:** attacker can control content; tied to injection/SSRF/path traversal.
- **Sensitive:** information whose disclosure must be restricted; tied to confidentiality/privacy/secrets.
- A value can be both untrusted and sensitive.
- An input-validated value may still be **disallowed from disclosure**.
- An internally generated secret is not untrusted input, yet must still never enter public responses.

Rule design needs distinct **taint kinds** and tailored sources/sinks rather than collapsing everything into one Boolean flag.

## 6. Classic Data-Flow Problems

| Problem | Typical direction | Tracked fact | Security application |
| --- | --- | --- | --- |
| **Reaching definitions** | Forward | Which assignments can reach a use | Data origin tracing |
| **Live variables** | Backward | Variables usable before overwrite | Code quality, supports slicing |
| **Available expressions** | Forward must | Expressions guaranteed already computed | Compiler/analysis optimization |
| **Constant propagation** | Forward | Constants or unknown | Identify reachable branches and insecure flags |
| **Nullness analysis** | Forward | Null/non-null/maybe null | NPE, error-path analysis |
| **Taint analysis** | Forward or backward | Untrusted/sensitive source provenance | Injection, disclosure, unsafe dataflow |
| **Typestate/resource analysis** | Multi-directional/modeled | Object/resource state transitions | Unclosed resources, invalid API sequences |
| **Range/interval analysis** | Forward | Numeric value bounds | Bounds, overflow, validation |
| **Value-set analysis** | Forward | Possible variable/address values | Pointer targets, unsafe calls |
| **Security slicing** | Forward/backward | Statements affecting a source/sink | Focused triage and review |

Not every SAST tool supports all analyses or achieves equal precision. A primarily pattern-matching engine may catch some cases, yet **must not be called path-sensitive interprocedural DFA** if it lacks those capabilities.

### 6.1. Why Is Taint Analysis Popular?

Security flaws commonly arise when **data from a lower trust level influences an operation with higher privileges**:

- Strings steering SQL executed with database privileges.
- Request URLs causing the server to make HTTP calls.
- File paths determining which resource is read/written.
- HTML content turning into executable browser scripts.
- Untrusted values reaching shell interpreters.
- Secrets/PII flowing to logs or external disclosure.
- Tenants/roles from requests treated as trusted authorization facts.

Taint analysis surfaces candidates for these flows, yet **business authorization invariants** and stateful workflows typically need semantic models or supplemental tests.

## 7. Taint Analysis: Source, Sink, and Sanitizer

### 7.1. Source

A **source** is an API or entry point producing data that must be tracked.

Examples of sources for untrusted input:

- HTTP path/query/body/header/cookie.
- WebSocket messages.
- Queue/event payloads from producers without guaranteed trust.
- File upload contents, filenames, or metadata.
- External API responses and webhooks.
- Environment variables if an attacker can influence context.
- Database fields previously populated from user input.
- Command-line arguments or plugin/extension inputs.

Examples of sources for sensitive data:

- Secret manager responses.
- Access/refresh tokens, credentials, API keys.
- PII/health/financial records per data classification.
- Private keys and signing material.
- Service-generated confidential documents.

A database field is **not trusted by default** just because it passed through persistence; examine who can write it and its data lineage.

### 7.2. Sink

A **sink** is an operation requiring data constraints when invoked:

| Sink class | Example | Security concern |
| --- | --- | --- |
| SQL execution | Building raw SQL statements | Injection |
| OS command execution | Runtime.exec/shell | Command injection |
| HTTP client | Request-derived URL/host/path | SSRF, data exfiltration |
| File path | Files.read/write/delete | Path traversal |
| Template/HTML | Unsafe HTML/DOM sinks | XSS |
| XML/XPath | Dynamic expressions/parsers | Injection, XXE if parser misconfigured |
| Logging | Raw secrets/PII or unescaped log entries | Confidentiality/log forging |
| Public response | Returning objects with sensitive fields | Data disclosure |
| Message broker | Publishing to wrong topics | Cross-tenant/data leak |
| Deserialization | Untrusted serialized bytes | Unsafe object construction |
| Authorization decision | Client-asserted role/tenant | Privilege escalation |
| Database mutation | Untrusted amount/state/owner fields | Business logic tampering |

An API can be a sink for **taint kind A** while safe for **taint kind B**. For instance, context-correct HTML encoding does not replace SQL parameterization.

### 7.3. Sanitizers and Validation

A **sanitizer** is a transformation or check modeled as reducing a specific risk at a sink **under specific conditions**.

Distinguish:

- **Normalization:** standardizing case/Unicode/paths; does not make input safe by itself.
- **Validation:** rejecting invalid input based on schema/allowlists.
- **Encoding:** encoding for a specific output context (HTML text/attribute/JS string differ).
- **Parameterization:** separating data from SQL syntax; generally preferred over manual escaping.
- **Canonicalization + containment:** used for file paths alongside target directory and symlink/race checks.
- **Authorization:** verifying actor permissions for resource/action/context; cannot be replaced by string sanitizers.
- **Declassification:** policy decision allowing partial disclosure of sensitive data under conditions.

A function named **sanitize()** does not make a value safe by name alone. Tools must understand actual semantics, context, and execution conditions.

### 7.4. Validating Only One Branch Is Insufficient

~~~java
String value = request.getParameter("target");

if (isAllowedTarget(value)) {
    audit.info("allowed");
}

httpClient.get(value);
~~~

If the validator only logs or fails to block invalid branches, the source still reaches the sink. Static analyzers must inspect **control dependence** or predicate semantics rather than assuming the mere presence of `isAllowedTarget` suffices.

### 7.5. Avoid Context-Mismatched Sanitizers

Examples:

- HTML-encoding before building SQL does not stop SQL injection.
- SQL-escaping before emitting HTML does not stop XSS.
- Stripping dots from paths does not stop traversal/encoding variants.
- Blocking “localhost” strings in URLs does not cover DNS rebinding or redirects.
- Truncating tokens in logs may still reveal enough secret material to violate policy.
- Verified JWT signatures do not permit skipping resource authorization.

## 8. Dimensions of Precision in Data-Flow Analysis

### 8.1. Flow-Sensitive vs Flow-Insensitive

**Flow-sensitive** respects statement order and can tell when a variable is overwritten before a sink:

~~~java
String x = request.getParameter("q");
x = "constant";
use(x);
~~~

A flow-sensitive analysis recognizes `x` at `use` no longer depends on `q`. Flow-insensitive analysis merely aggregates assignments per variable and may over-report.

However, if aliases/side effects exist, clearing taint merely upon assignment can be unsound for related memory locations.

### 8.2. Path-Sensitive vs Path-Insensitive

**Path-sensitive** tracks branch conditions to identify feasible paths:

~~~java
String input = request.getParameter("q");
if (input == null) {
    return;
}
if (isTrustedConstant(input)) {
    doSafeAction();
} else {
    doOtherAction();
}
~~~

A path-insensitive engine can combine facts from mutually exclusive branches, generating false positives. Path sensitivity increases accuracy at the risk of **path explosion**, especially across many branches and loops.

### 8.3. Context-Sensitive vs Context-Insensitive

The same method called from two contexts:

~~~java
String safe = transform("constant");
String unsafe = transform(request.getParameter("q"));
~~~

Context-sensitive analysis distinguishes results by call site, parameter mapping, or call-string/object context. Context-insensitive analysis merges call sources and alerts on the safe call too.

### 8.4. Field-Sensitive vs Field-Insensitive

~~~java
class Event {
    String publicLabel;
    String secretToken;
}
~~~

Field-sensitive analysis tracks **publicLabel** and **secretToken** independently. Field-insensitive analysis may treat the whole object as tainted/sensitive, causing over-reporting or misses depending on abstraction.

### 8.5. Object- and Heap-Sensitive

When code involves:

- Collections, maps, and arrays.
- Mutable objects.
- Shared references.
- DI containers and singleton state.
- ORM entities and proxies.
- Reflection and generated code.

The engine must model aliases/pointer targets and heap locations. Calling **event.setTenantId()** can mutate state visible through multiple aliases.

### 8.6. Strong Updates vs Weak Updates

A **strong update** clears old facts when guaranteed to overwrite **exactly one** memory location.

A **weak update** retains both old and new facts when an assignment may affect multiple locations due to aliasing.

Using strong updates erroneously under aliasing creates **false negatives**, which are more dangerous than an extra trace.

### 8.7. Interprocedural vs Intraprocedural

**Intraprocedural:** analyzes within a single function/method.

**Interprocedural:** tracks values across calls/returns, parameters, captured state, exceptions, and side effects between methods.

Real vulnerabilities typically flow across:

**Controller → Service → Repository → HTTP client / Database**.

If an engine stops at method boundaries or unmodeled framework APIs, the trace breaks.

### 8.8. Precision vs Performance Trade-Off

| Option | Benefit | Cost/risk |
| --- | --- | --- |
| Flow-sensitive | Tracks overwrites/order | More state per program point |
| Path-sensitive | Cuts impossible-path false positives | Branch/loop explosion |
| Context-sensitive | Distinguishes call sites | Larger call graph state space |
| Field-sensitive | Less over-merging within objects | Complex heap/modeling |
| Interprocedural | Finds long data paths | Requires call graphs/summaries |
| Incremental analysis | Fast PR feedback | Must ensure baseline/changed code coverage |
| Bounded analysis | Controls runtime | May drop long paths |
| Whole-program analysis | Broader reach | Expensive, depends on build completeness |

**There is no free “maximum precision.”** Assurance must know the analysis budget, engine limits, and target finding classes.

## 9. Interprocedural Data Flow and Framework Modeling

### 9.1. Call Graph

A call graph represents possible caller-callee relationships. In Java, resolving call targets is harder with:

- Interfaces and dynamic dispatch.
- Inheritance and overridden methods.
- Reflection.
- Spring dependency injection/proxies.
- Lambdas and method references.
- Annotation-driven controllers/listeners.
- Serialization/deserialization.
- Framework callbacks.
- Generated code or bytecode instrumentation.
- Native/JNI operations.
- Service-to-service calls crossing process boundaries.

Missing real targets causes false negatives; adding too many spurious targets causes false positives.

### 9.2. Method Summaries

A method summary describes how a method transforms facts without re-analyzing its entire body at every call site.

Conceptual summary example:

~~~text
normalize(input):
    return_taint = input_taint

maskSecret(secret):
    return_sensitivity = depends_on_masking_contract

databaseQuery(sqlText):
    sink = SQL_TEXT_EXECUTION

jdbcQuery(sqlTemplate, parameters):
    sqlTemplate must be trusted SQL structure
    parameters are treated as data values, not SQL syntax
~~~

This is a **hypothetical model**, not an exact specification of a library/SAST engine. Summaries must match exact API overloads and semantic conditions.

### 9.3. Java Framework Sources/Sinks

In Spring Boot, example sources include:

- `@RequestParam`.
- `@PathVariable`.
- `@RequestBody`.
- `HttpServletRequest.getParameter/getHeader`.
- Webhook payload DTOs.
- Kafka/JMS message payloads.
- Redis/database contents previously written by users.

Sinks can reside in:

- JDBC Statement/raw SQL string execution.
- ProcessBuilder/shell.
- HTTP client URL builders.
- Files/path APIs.
- Unsafe HTML/template output.
- Logging/telemetry.
- Secret/external data exports.
- Resource lookups/authorization.

With Spring Data JPA, repository methods can hide underlying SQL; engines do not always understand every derived or custom native query. **Framework models, code review, and integration tests** are needed.

### 9.4. Distributed Data Flows

A single-repo static analyzer may fail to trace:

**API producer → serialized Kafka event → worker consumer → object storage**.

To evaluate end-to-end:

- Link multi-module analyzer results if supported.
- Use contracts/schemas and trust-boundary reviews.
- Tag message fields with source provenance.
- Test workers with forged/replayed/modified events.
- Inspect workload privileges at sinks.
- Supplement evidence with DFDs and runtime audits.

Do not claim a single-repo tool has proven security for an entire distributed architecture.

## 10. Sources and Sinks by Threat Model

Not every data entry point has the same trust level. Build an application-specific taxonomy:

| Threat class | Source | Sink | Security invariant |
| --- | --- | --- | --- |
| SQL injection | Request q/filter | SQL text executor | Data cannot alter SQL structure |
| Command injection | Job parameters | Shell command | Untrusted data cannot become commands |
| SSRF | User callback URL | Server HTTP client | Connect only to approved destinations |
| Path traversal | Client filename/path | File read/write | Confined to authorized resource scope |
| XSS | Stored/reflected user text | Browser HTML/DOM | Contextual encoding/safe DOM APIs |
| Log disclosure | Credentials/PII | Log/trace/error | Do not store raw secrets/sensitive fields |
| Unauthorized export | User-selected tenant/data | Report/file/message sink | Resource authorization prior to release |
| Deserialization abuse | Untrusted serialized bytes | Unsafe object construction | Enforce safe types/formats/limits |
| Tenant spoofing | Client X-Tenant-Id header | DB query/resource decision | Trusted tenant context only |
| Secret exfiltration | Secret store response | External HTTP/client response | Secrets only to approved consumers |
| Weak crypto use | Sensitive plaintext | Cryptographic API | Approved protection/configuration |
| Business logic tampering | Amount/owner fields | DB mutation/refund | Server-side invariants and authorization |

DFA helps detect **value flows**, yet some security requirements require evaluating **state transitions, business invariants, control dependencies, or external authorization**. Avoid forcing everything into a single source–sink rule.

## 11. Java/Spring Boot Example: SQL Injection via User Data

### 11.1. Risky Code

Suppose an API searches orders by reference:

~~~java
@GetMapping("/orders/search")
public List<OrderView> search(@RequestParam String ref) {
    String sql = "SELECT id, reference FROM orders WHERE reference = '"
            + ref + "'";
    return jdbcTemplate.query(sql, orderMapper);
}
~~~

A trace could look like:

~~~mermaid
flowchart LR
    A["@RequestParam ref (untrusted source)"] --> B["String concatenation"]
    B --> C["SQL query text"]
    C --> D["JdbcTemplate.query(sql) sink"]
    D --> E[("Database with service privileges")]
    F["No parameter binding in this path"] -. "finding evidence" .-> D
~~~

**DFA facts:**

1. `ref` receives an HTTP value.
2. Concatenation inserts `ref` into SQL syntax text.
3. SQL text passes into the query call.
4. Analyzer flags the source–sink path.
5. Reviewer evaluates exploit conditions, affected permissions, and query execution semantics.

No destructive payload is needed to illustrate an injection risk.

### 11.2. Remediation Design via Parameter Binding

~~~java
@GetMapping("/orders/search")
public List<OrderView> search(@RequestParam String ref) {
    String sql = """
            SELECT id, reference
            FROM orders
            WHERE reference = ?
            """;

    return jdbcTemplate.query(sql, orderMapper, ref);
}
~~~

**Parameter binding** separates input data from SQL structure, reducing SQL injection risk from `ref` when used properly. Still verify:

- Dynamic table/column/order-by expressions if any: parameters do not replace SQL identifiers.
- Tenant scope and object authorization.
- Field-level masking and data classification.
- Input length/rate limits to avoid resource exhaustion.
- Relevant driver and library behavior.
- Service account SQL privileges.
- Other queries sharing the same anti-pattern.

**A parameterized query may eliminate SQL injection while still leaking data if authorization is missing.**

### 11.3. Unit Tests Alone Are Insufficient for DB Integrity

A mocked `JdbcTemplate` test can prove the controller passes a placeholder SQL string, yet does not verify:

- The real driver handles parameter binding properly.
- Real queries enforce tenant constraints.
- DB roles/RLS apply properly.
- Other endpoint paths avoid unsafe SQL.
- Staging/prod runs the fixed build.

Add integration tests against a representative DB/SQL layer and API security tests.

## 12. Java Example: Log Leakage and Taint Kinds

A value can be a **sensitive source** even when not user-controlled.

### 12.1. Risky Code

~~~java
String accessToken = tokenProvider.getAccessToken();
logger.info("Using access token: {}", accessToken);
~~~

DFA can model:

**tokenProvider.getAccessToken → sensitive-taint → logger.info sink**.

However, if the engine only has untrusted-input taint rules, it may **fail to report secret exposure**. Rules need matching taint kinds or data classifications.

### 12.2. Fix Aligned with Security Objectives

~~~java
String accessToken = tokenProvider.getAccessToken();
logger.info("Request to partner initiated, correlationId={}",
        correlationId);
partnerClient.callWithToken(accessToken);
~~~

Still review:

- Does the HTTP client accidentally log the Authorization header via a debug interceptor?
- Do exceptions/traces dump request headers?
- Does third-party telemetry retain tokens?
- Does correlation ID contain PII or attacker-controlled control characters?
- Is the token sent only to authorized destinations?
- Token lifecycle/rotation and response masking?

Do not “sanitize” an access token by truncating a few characters and logging it if policy bans storing raw/semi-raw secrets.

## 13. Java Example: SSRF and Network Sinks

### 13.1. Unsafe Dynamic URL

~~~java
@GetMapping("/preview")
public String preview(@RequestParam String url) {
    return restClient.get().uri(url)
            .retrieve().body(String.class);
}
~~~

A static taint rule can detect:

**HTTP request parameter → RestClient URI → outbound request**.

This is an **SSRF candidate** if an attacker can steer destinations to touch internal metadata/admin services.

### 13.2. No Single Simple String Sanitizer Suffices

Safety requires inspecting:

- Accurate URL parsing/canonicalization.
- Scheme allowlist, usually restricted to specific protocols.
- Purpose-bound hostname/domain allowlist.
- Redirect policy: never auto-follow to destinations outside the allowlist.
- DNS resolution, rebinding, and IPv4/IPv6.
- Private/link-local/loopback/metadata addresses.
- Egress firewall/proxy policies.
- TLS verification and outbound credentials.
- Request timeouts, sizes, methods, and retry limits.
- Client DNS caching or proxy behavior.
- Can we switch to **server-side fixed destinations** instead of user-supplied URLs?

DFA only helps track values reaching the HTTP client; **network-level controls and runtime tests** verify blocking unintended destinations.

### 13.3. Design Reducing Attack Surface

If the business only needs metadata from three partners, place destinations in a **trusted server-side mapping**, letting users pick a partner ID rather than entering arbitrary URLs.

~~~java
public URI endpointFor(Partner partner) {
    return switch (partner) {
        case ALPHA -> URI.create("https://alpha.partner.example/api");
        case BETA -> URI.create("https://beta.partner.example/api");
        case GAMMA -> URI.create("https://gamma.partner.example/api");
    };
}
~~~

Hostnames are **illustrative placeholders**. Outbound identity, TLS, timeouts, redirects/egress, and credential scope still depend on architecture.

## 14. Java Example: File Paths and Traversal

### 14.1. Risk

~~~java
public byte[] download(String requestedPath) throws IOException {
    return Files.readAllBytes(
            Paths.get("/srv/exports/" + requestedPath));
}
~~~

If `requestedPath` comes from HTTP, an analyzer can detect:

**path parameter → string join → file read sink**.

Validation like “no double-dots” is insufficient against encoding, separators, symlinks, canonicalization, and races.

### 14.2. Input-Constraining Design

One attack-surface-reducing solution is **accepting only server-managed export IDs**, looking up metadata/ownership in the DB, and using an internal storage key rather than letting clients supply arbitrary paths.

~~~java
public byte[] downloadExport(
        UUID exportId,
        VerifiedPrincipal caller) throws IOException {
    ExportRecord record = exportRepository
            .findAuthorized(exportId, caller.subjectId(), caller.tenantId())
            .orElseThrow(ResourceNotFoundException::new);

    Path base = exportRoot.toRealPath();
    Path candidate = base.resolve(record.serverManagedFilename()).normalize();

    if (!candidate.startsWith(base)) {
        throw new SecurityException("Export path outside allowed root");
    }

    return Files.readAllBytes(candidate);
}
~~~

**Limitation requiring review:** this snippet demonstrates authorization and lexical/real base containment, yet **does not fully resolve symlink race/TOCTOU** if an attacker can modify the filesystem tree. In environments with untrusted filesystem actors, choose storage APIs/capabilities and safe open semantics (e.g., no-follow, directory handles) per OS/runtime; using object storage keys and bucket policies may be preferable. Test authorized/unauthorized exports, symlink handling, and worker-generated filenames.

## 15. Example: Data Flow Alone Does Not Prove Tenant Authorization

### 15.1. Code That Looks “Tenant-Aware” Yet Is Dangerous

~~~java
@GetMapping("/orders/{id}")
public OrderView getOrder(
        @PathVariable UUID id,
        @RequestHeader("X-Tenant-Id") UUID tenantId) {

    return repository.findByIdAndTenantId(id, tenantId)
            .map(OrderView::from)
            .orElseThrow(ResourceNotFoundException::new);
}
~~~

The query filters by tenant, yet `tenantId` comes from a **client-asserted header**. User A can pass tenant B.

DFA path worth tracking:

**Untrusted header → tenantId → repository authorization-relevant query parameter**.

However, a taint analyzer knowing only SQL injection may stay silent because **parameterized SQL is free of injection**. The flaw lies in the **trust/authorization semantics** of the tenant ID.

### 15.2. Fix Using a Trusted Principal

~~~java
@GetMapping("/orders/{id}")
public OrderView getOrder(
        @PathVariable UUID id,
        Authentication authentication) {

    VerifiedPrincipal principal = principalResolver
            .fromVerifiedAuthentication(authentication);

    permissionService.requireAllowed(
            principal, "orders.read", principal.tenantId());

    return repository
            .findByIdAndTenantId(id, principal.tenantId())
            .map(OrderView::from)
            .orElseThrow(ResourceNotFoundException::new);
}
~~~

A complete design must also:

- Validate issuer/audience/signature/expiry and principal mapping.
- Check active tenant membership.
- Check subject–action–resource when roles are insufficient.
- Ensure the real repository executes tenant-scoped queries.
- Prevent leaks via caches/searches/exports/workers.
- Verify support/admin cross-tenant use cases have case/approval scope.
- Never fail-open when the policy service is unavailable.
- Audit decisions per policy.
- Check permissions at actual resource access time, avoiding stale authorization.

**DFA helps review tenant value origin, not replace authorization integration tests.**

## 16. Trace Diagram of an Interprocedural Finding

Example where controller calls service, service calls repository, and repository builds raw SQL:

~~~mermaid
flowchart TD
    A["HTTP /api/orders/search?q=user-input"] --> B["OrderController.search(q)"]
    B --> C["OrderService.search(q)"]
    C --> D["OrderQueryBuilder.build(q)"]
    D --> E["Raw SQL text"]
    E --> F["JdbcTemplate.execute(sql)"]
    F --> G[("Orders Database")]
    H["Source model: request parameter"] -.-> A
    I["Propagation models: assignments, call arguments, returns"] -.-> C
    J["Sink model: SQL-text execution"] -.-> F
    K["Security finding: potential SQL injection"] -.-> E
~~~

In reports, reviewers must distinguish:

- **Observed code path:** call/value steps found by the analyzer.
- **Assumed path:** paths synthesized by the engine due to dynamic dispatch/unknown calls.
- **Validated sanitizer:** transformation proven valid by the engine under specific conditions.
- **Unknown:** dynamic reflection/native/serialization not fully modeled by the engine.
- **Exploitability:** requires additional threat context and testing.

### 16.1. Is a Trace Proof of Exploit?

No. A static trace usually proves **a flow can exist under the model**, not that an attacker exploited it, which payloads the SQL executor actually ran, or that the database was compromised.

Conversely, if real testing reproduces the flaw, runtime evidence raises certainty. Never demand a destructive exploit before acting on static findings.

### 16.2. Long Trace Paths Can Mislead

A 25-step call chain may traverse many legitimate wrappers, yet the security questions remain:

- Is the source truly untrusted in deployment?
- Is it converted into a trusted context per policy anywhere?
- What does the sink mean for that specific overload/API?
- Is it blocked by a required branch?
- Do permission constraints reduce impact?
- Are there alternate paths?

Trace length does not equal severity.

## 17. False Positives and False Negatives in DFA

### 17.1. False Positive

A **false positive** is an alert not matching a real vulnerability within the verified scope.

Causes:

- Source actually receives input only from trusted services, yet is broadly modeled.
- Analyzer merges two mutually exclusive branches.
- Misunderstands sanitizer/parameter-binding API.
- Unaware a method is wrapped by a proper guard.
- Fails to distinguish object fields or contexts.
- Code is absent from the deployed artifact.
- Scanner misinterprets framework behavior.

Do not suppress based on intuition. Record **evidence and conditions** for triage.

### 17.2. False Negative

A **false negative** is an existing vulnerability the tool fails to report.

Causes:

- Unrecognized source/sink/framework.
- Fails to analyze interprocedural or async paths.
- Reflection/native/dynamic dispatch unhandled.
- Taint propagation lost across serializers/ORMs/DTOs.
- Overly broad sanitizer model assumes all output is safe.
- Paths truncated by analysis timeout/budget.
- Scans only changed files, missing inherited dangerous code.
- Generated files/code or modules unbuilt/unindexed.
- Unsupported language/framework/tool version.
- Business logic flaws inexpressible via taint models.

**Zero findings does not equal zero vulnerabilities**, especially in business logic, permission invariants, and distributed workflows.

### 17.3. Soundness and Completeness

In static analysis:

- A **sound may-analysis** tries not to miss behaviors within its abstraction scope, at the cost of reporting infeasible paths.
- Analyses tuned for precision or performance may use heuristics, bounded paths, or modeling gaps.
- Completeness/precision and soundness are defined relative to specific analysis properties, language semantics, and assumptions—never claim generically that “the tool is sound.”

**Do not use the word “sound” absolutely** when an engine does not cover reflection, native operations, or dynamic language features.

### 17.4. Accountable Triaging

An effective workflow:

1. Confirm finding ID, code revision, and rule.
2. Read the source–sink trace.
3. Verify attacker control and data classification.
4. Determine reachability, required privileges, and environment.
5. Review guard/sanitizer semantics and bypass paths.
6. Inspect actual artifacts and affected services.
7. Assess impact and compensating controls.
8. Choose treatment: fix, investigate, not applicable, false positive, or authorized exception.
9. Retain rationale/evidence and reviewer.
10. Reopen when source/model/config/architecture changes.

Marking **FALSE_POSITIVE** requires justification; **LOW_PRIORITY** does not equal FALSE_POSITIVE.

## 18. Hard Flows: Implicit Flows, Aliasing, and External State

### 18.1. Explicit Information Flow

**Explicit flow** occurs when data is directly copied, computed into, or embedded in a new value.

~~~java
String secret = secretStore.read("api-key");
String copied = secret;
return copied;
~~~

A relatively simple sensitive-taint engine can trace:

**secretStore.read → secret → copied → HTTP response**.

### 18.2. Implicit Information Flow

**Implicit flow** occurs when a secret influences control flow, thereby affecting public output even though the secret is not directly copied.

~~~java
boolean privileged = account.isPrivileged();
String result;

if (privileged) {
    result = "yes";
} else {
    result = "no";
}

return result;
~~~

If **privileged** is sensitive information, the public output leaks one bit via control dependence. A taint analyzer tracking only **explicit assignments** may miss this.

Some systems must prevent leaks through implicit flows, yet tracking every control dependence can generate impractical alert volumes. A threat model and specific **information-flow policy** are needed.

### 18.3. Timing and Side Channels

Even when public results match, execution time, resource usage, error codes, or response sizes can leak secrets. Standard DFA **does not prove constant-time behavior** or absence of side channels. Highly sensitive cryptography/protocols require specialized review and testing.

### 18.4. Aliasing and Mutation

~~~java
List<String> values = new ArrayList<>();
List<String> alias = values;

values.add(request.getParameter("q"));
send(alias.get(0));
~~~

An engine unaware of the **values/alias** relationship can lose propagation. Similarly, objects passed via setters/getters, collection wrappers, and ORM hydration require accurate heap/field models.

### 18.5. Serialization Boundaries

~~~text
Producer receives untrusted tenant field
    -> JSON serialization
    -> Kafka message
    -> Consumer DTO
    -> Repository query
~~~

If a scanner does not analyze both producer and consumer, use DFDs/contracts + tests to establish **trust provenance** at the boundary; deserializing a field into a UUID does not make the tenant trusted.

### 18.6. Declassification and Policy

Some sensitive information may be published after controlled transformation—for example, aggregate statistics vetted for disclosure risk.

A rule banning “any sensitive source from ever reaching a public sink” may be overly strict or imprecise. Define:

- Data classification and purpose.
- Authorized disclosure paths.
- Aggregation/redaction semantics.
- Small-group leakage risks.
- Reviewers, policies, and evidence.
- Negative tests for wrong purpose, scope, or recipient.

**Declassification is a conditional security decision**, not merely naming a function to strip taint in the analyzer.

## 19. Building Data-Flow Models Tailored to an Application

### 19.1. Rule Design Steps

1. Define **security objectives** and threat classes.
2. Select **source kinds**: untrusted, secret, PII, tenant context, privilege claims.
3. Select **sink kinds**: SQL, HTTP, shell, file, response, log, privileged data access.
4. Document **propagation semantics** across assignments, method returns, wrappers, collections.
5. Document **sanitizers/validators** with exact contexts and conditions.
6. Identify framework entry points and callbacks.
7. Define **scope**: languages, modules, runtime, dependencies.
8. Create positive/negative fixtures.
9. Test rules against safe and unsafe code patterns.
10. Map severity/priority and triage workflows.
11. Version rules/models/configs with reviewers.
12. Monitor false positives/false negatives and iterate.

### 19.2. Sample Source/Sink Catalog

| Model ID | Kind | API/Boundary | Notes |
| --- | --- | --- | --- |
| SRC-HTTP-01 | UNTRUSTED | Spring request parameters | Caller-controllable |
| SRC-HTTP-02 | UNTRUSTED | HTTP headers/body | Some headers may be proxy-protected; requires trust model |
| SRC-QUEUE-01 | UNTRUSTED | Event payload from external producer | Verify provenance and schema |
| SRC-SECRET-01 | SENSITIVE | Secret store/key retrieval | Must not flow to public sinks |
| SRC-PII-01 | SENSITIVE | Customer record fields | Output/analytics per policy |
| SRC-TENANT-01 | UNTRUSTED_AUTH_CONTEXT | Client tenant header | Never use as verified ownership |
| SINK-SQL-01 | SQL_TEXT | Raw statement execution | Detect concatenated/untrusted SQL structure |
| SINK-HTTP-01 | NETWORK_DESTINATION | Outbound client URI | SSRF and exfiltration |
| SINK-LOG-01 | LOG_DISCLOSURE | Logger/tracer | Secrets/PII redaction |
| SINK-RESP-01 | PUBLIC_OUTPUT | API response | Sensitive information policy |
| SINK-FILE-01 | FILE_PATH | Read/write/delete APIs | Path traversal/authorization |
| SINK-PRIV-01 | AUTHORIZATION_INPUT | Tenant/role decision | Caller-controlled trust injection |

The table above is a **suggested catalog**. Actual configs for CodeQL, Semgrep, or other engines have specific syntax and capabilities; do not mechanically translate this table into executable rules.

### 19.3. Sanitizer Models Must Be Conditional

A model prone to false negatives:

~~~text
function named "sanitize*" -> remove all taint kinds
~~~

This is an **anti-pattern**: a function might only trim whitespace. Instead:

~~~text
parameterized SQL binding:
    untrusted data is allowed as data parameter
    does not permit attacker-controlled SQL structure

HTML encoding:
    safe only for the output context it is designed for

trusted principal resolver:
    may produce verified identity attributes
    only if token validation and membership conditions hold

URL validation:
    requires destination policy, redirect handling and egress enforcement
    not a generic "clean URL" guarantee
~~~

### 19.4. Never Create Framework Models from Unverified Assumptions

Suppose a repository method is named `findAuthorizedOrder`. If a model marks all returns of that method authorized, yet the implementation only filters by a client-supplied tenant ID, the scanner can **miss real vulnerabilities**.

Require:

- Review of implementation/contracts and callers.
- Verification of preconditions.
- Positive and negative path tests.
- API/model versioning upon changes.
- Restricting trusted annotations/allowlists lacking owners.
- Recording assumptions in assurance evidence.

## 20. Data-Flow Rules in the SAST Toolchain

### 20.1. Approaches

| Approach | Capability | Limitations |
| --- | --- | --- |
| **Pattern matching** | Fast detection of dangerous APIs/coding patterns | Usually cannot track multi-step propagation |
| **AST-aware rules** | Understands syntax, context, and constructs | May not track data across calls |
| **CFG/data-flow engine** | Tracks definitions, assignments, conditions | Depends on interprocedural/framework modeling |
| **Taint tracking** | Tracks source–sink/sanitizers | Depends on source/sink taxonomy and trust semantics |
| **Symbolic execution** | Builds path constraints, finds feasible paths | Resource-heavy, bounded state space |
| **Abstract interpretation** | Over-approximates program states over domains | Precision/soundness depend on abstraction |
| **Hybrid static + runtime context** | Uses reachability/traces/asset context | Limited runtime visibility and may miss paths |

One product may combine techniques. Check the actual capabilities of the **version in use** rather than inferring from product names.

### 20.2. Selecting SAST for a Module

Questions:

- Which Java versions and Spring Boot/frameworks are supported?
- Does it scan source code, compiled bytecode, or both?
- Does it model Spring MVC, JPA, JDBC, Kafka, HTTP clients?
- Does it provide interprocedural taint analysis or pattern matching only?
- Does it support custom source/sink/sanitizer models?
- Does it explain traces and code locations?
- Does it support PR incremental analysis and full baseline scans?
- Are timeouts, budgets, and skipped files visible?
- Does it export machine-readable reports like SARIF?
- Can false positives/suppressions be tracked by rule+fingerprint?
- Are data retention/access policies suitable for source code and findings?
- Can scan results bind to commits/builds/artifacts?
- Do licensing, deployment, and access controls align with policy?

No single SAST tool guarantees covering every vulnerability class in every codebase. Complement with other threat-driven tools: SCA, secrets scanning, IaC scanning, dynamic tests, architecture reviews, API security tests.

### 20.3. Common Tools and Accurate Understanding

Frequently encountered names in the field:

- **CodeQL:** supports code-model queries and data flow for supported languages.
- **Semgrep:** provides pattern rules and taint analysis depending on product/engine/rule semantics.
- **SpotBugs/FindSecBugs:** checks Java bytecode for bug/security patterns within applicable scope.
- **Sonar analyzers:** quality analysis and selected security rules depending on edition/language/version.
- **Compiler analyzers/IDE inspections:** assist with data-flow/nullness/quality diagnostics.

These are **tool category examples**, not endorsements of current versions, nor assertions that each has identical path sensitivity or model support. Before baselining, verify documentation/versions and results on your actual codebase.

### 20.4. Rule Identity and Versioning

A finding should retain:

- Tool and version.
- Rule/query ID and rule pack revision.
- Custom models version.
- Build mode and source revision.
- Scan coverage, exclusions, and timeouts.
- Finding fingerprint/correlation identity.
- Source–sink steps if available.
- Rule severity and organization-determined risk-based priority.

A rule update can change finding counts even when code stays unchanged. Record **rule-set drift** when comparing trends.

## 21. Testing Rules and Models with Controlled Fixtures

### 21.1. Positive Test Case for a SQL Injection Rule

Intentionally unsafe example in a **test fixture**:

~~~java
final class UnsafeQueryFixture {
    List<Map<String, Object>> search(
            String userInput, JdbcTemplate jdbc) {
        String sql = "SELECT * FROM orders WHERE reference = '"
                + userInput + "'";
        return jdbc.queryForList(sql);
    }
}
~~~

A source–sink rule is expected to report if `userInput` is labeled untrusted at an entry point. If the fixture does not model the source, the analyzer may stay silent despite the risky raw query.

### 21.2. Negative Test Case for Parameter Binding

~~~java
final class SafeQueryFixture {
    List<Map<String, Object>> search(
            String userInput, JdbcTemplate jdbc) {
        String sql = "SELECT * FROM orders WHERE reference = ?";
        return jdbc.queryForList(sql, userInput);
    }
}
~~~

The rule is expected **not to report SQL structure injection for this data parameter**. However, that does not test authorization or application business logic.

### 21.3. Positive Test Case for Secret-to-Log

~~~java
final class UnsafeSecretLoggingFixture {
    void run(SecretReader secretReader, Logger logger) {
        String credential = secretReader.loadCredential();
        logger.info("Credential: {}", credential);
    }
}
~~~

The rule must know `loadCredential` returns sensitive data and `info` is a disallowed sink for raw credentials.

### 21.4. Negative Test Case for Secret Logging

~~~java
final class SafeSecretLoggingFixture {
    void run(SecretReader secretReader, Logger logger) {
        String credential = secretReader.loadCredential();
        logger.info("Operation started, credentialPresent={}",
                credential != null);
        executeAuthorizedOperation(credential);
    }
}
~~~

**Limitation:** logging a Boolean here only illustrates omitting raw credentials; in specific systems, even revealing a credential's existence may be sensitive metadata. Safety is governed by data classification/logging policy.

### 21.5. Aspects Rule Tests Should Cover

- Direct source → sink.
- 2–5 step propagation.
- Calls/returns across methods.
- Field/collection/alias flows.
- Safe overwrites before sinks.
- Conditional sanitizers on the right branch.
- Context-wrong sanitizers do not silence alerts.
- Impossible branches or unreachable paths.
- Async/serialization boundaries if supported.
- Modeled reflection/framework callbacks.
- Same method called from trusted/untrusted contexts.
- New API overloads and dependency versions.
- Timeouts/skips never counted as rule PASS.

### 21.6. Rule Tests Differ from Application Tests

- **Rule test:** checks that the engine detects or ignores code patterns as expected.
- **Security regression test:** checks that the real application obeys security requirements.
- **End-to-end test:** checks integration/runtime/deployment and authorization.

A passing rule test does not prove production code is safe; a passing application test does not prove SAST rule coverage is adequate.

## 22. Java Demo: Value-Level Taint Propagation Model

To understand the **join** operation, we can build a toy model in Java. It **does not analyze source code**, parse AST/CFG, or replace a SAST engine.

~~~java
import java.util.Collections;
import java.util.EnumSet;
import java.util.Set;

enum DataTag {
    UNTRUSTED,
    SECRET
}

record Fact(Set<DataTag> tags) {
    Fact {
        tags = tags.isEmpty()
                ? Collections.emptySet()
                : Collections.unmodifiableSet(EnumSet.copyOf(tags));
    }

    static Fact clean() {
        return new Fact(Collections.emptySet());
    }

    static Fact of(DataTag tag) {
        return new Fact(EnumSet.of(tag));
    }

    Fact join(Fact other) {
        EnumSet<DataTag> merged = EnumSet.noneOf(DataTag.class);
        merged.addAll(tags);
        merged.addAll(other.tags());
        return new Fact(merged);
    }

    boolean has(DataTag tag) {
        return tags.contains(tag);
    }
}

final class ToyFlowModel {
    static Fact concat(Fact left, Fact right) {
        return left.join(right);
    }

    static Fact mergeBranches(Fact branchA, Fact branchB) {
        return branchA.join(branchB);
    }

    static Fact overwriteWithTrustedConstant() {
        return Fact.clean();
    }
}
~~~

### 22.1. JUnit 5 Tests for Join

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class ToyFlowModelTest {
    @Test
    void untrustedInputPropagatesAcrossConcatenation() {
        Fact userInput = Fact.of(DataTag.UNTRUSTED);
        Fact constant = Fact.clean();

        Fact result = ToyFlowModel.concat(constant, userInput);

        assertTrue(result.has(DataTag.UNTRUSTED));
        assertFalse(result.has(DataTag.SECRET));
    }

    @Test
    void joinIncludesAnyTaintedBranch() {
        Fact safe = Fact.clean();
        Fact unsafe = Fact.of(DataTag.UNTRUSTED);

        Fact merged = ToyFlowModel.mergeBranches(safe, unsafe);

        assertTrue(merged.has(DataTag.UNTRUSTED));
    }

    @Test
    void separateSensitiveAndUntrustedKinds() {
        Fact merged = ToyFlowModel.concat(
                Fact.of(DataTag.SECRET),
                Fact.of(DataTag.UNTRUSTED));

        assertTrue(merged.has(DataTag.SECRET));
        assertTrue(merged.has(DataTag.UNTRUSTED));
    }

    @Test
    void trustedOverwriteCanClearOldValueFact() {
        Fact result = ToyFlowModel.overwriteWithTrustedConstant();

        assertFalse(result.has(DataTag.UNTRUSTED));
    }
}
~~~

These tests describe the **semantics of joins and taint kinds**, not results executed in the project. Specifically, overwriting is safe only if the engine is certain the exact memory location was overwritten with no remaining aliases.

### 22.2. What Does the Toy Model Omit?

- Parser/AST and CFG.
- Interprocedural calls and path constraints.
- Aliasing, heap, concurrency.
- Reflection and framework semantics.
- Actual source/sink API catalogs.
- Conditional sanitization.
- SQL/HTML/HTTP API-specific semantics.
- Exception flows.
- Runtime data classification.
- Assurance confidence.

This illustrates why building a quality SAST engine goes far beyond summing taint flags.

## 23. Case Study: Multi-Tenant Orders API

### 23.1. Architecture

A hypothetical SaaS platform includes:

- Browser and mobile clients.
- Identity provider/API gateway.
- Orders API written in Java/Spring Boot.
- PostgreSQL and Redis cache.
- Event bus/report worker.
- Payment/webhook integration.
- Secret manager and audit pipeline.
- Support console for operations.

Illustrative data classes: customer addresses/emails and order/payment metadata classified Confidential by the organization.

### 23.2. System-Level Data Flow Diagram

~~~mermaid
flowchart LR
    U["Customer / Support"] -->|"Request + token"| GW["Gateway"]
    GW --> API["Orders API"]
    API --> ID["Identity / Authorization"]
    API --> DB[("PostgreSQL")]
    API --> CACHE[("Redis")]
    API --> QUEUE[("Event Bus")]
    QUEUE --> WORK["Report Worker"]
    WORK --> FILE[("Private Export Storage")]
    API --> AUDIT[("Audit Pipeline")]
    WORK --> AUDIT
    SECRET["Secret Manager"] --> API
    PROVIDER["Payment Provider"] -->|"Webhook"| API
~~~

Trust boundaries to evaluate:

- Client → API.
- Identity claims → resource authorization.
- API → database/cache.
- Producer → queue → worker.
- Workload → secret store.
- Worker → external/export storage.
- Provider → webhook receiver.
- Support operator → cross-tenant data.

### 23.3. Seven Illustrative Data-Flow Findings

| Finding | Source | Sink | Threat |
| --- | --- | --- | --- |
| **DF-ORD-01** | HTTP query ref | Raw SQL query text | SQL injection |
| **DF-ORD-02** | Client X-Tenant-Id | Repository tenant scope | Wrong tenant authorization |
| **DF-ORD-03** | Secret store access token | Application logger | Credential disclosure |
| **DF-ORD-04** | User-supplied callback URL | HTTP client destination | SSRF |
| **DF-ORD-05** | Report queue event tenant | Worker export storage | Cross-tenant disclosure |
| **DF-ORD-06** | Customer PII fields | Telemetry exporter | Data minimization/privacy gap |
| **DF-ORD-07** | User filename | File read | Path traversal |

Not every SAST engine detects all seven classes. Some require **custom models** or **dynamic/architecture tests**.

### 23.4. Mapping Findings to Security Requirements

| Finding | Requirement | Proposed control | Verification |
| --- | --- | --- | --- |
| DF-ORD-01 | SQL text independent of untrusted data | Parameterized queries | Rule test + DB integration |
| DF-ORD-02 | Tenant context comes from verified identity | Trusted principal, resource authz | Cross-tenant API tests |
| DF-ORD-03 | Secrets never logged raw | Redaction + minimal logging | Canary secret log tests |
| DF-ORD-04 | Outbound requests only to authorized destinations | Server-side mapping, egress controls | Controlled SSRF negative tests |
| DF-ORD-05 | Exports preserve verified tenant/recipient | Worker authorization and signed artifact links | Queue tamper/export tests |
| DF-ORD-06 | Telemetry receives only permitted fields | Approved schema, masking | Data-flow review + runtime samples |
| DF-ORD-07 | Read only exports owned by user/tenant | Resource lookup and safe storage access | Path and ownership negative tests |

### 23.5. A SAST Flow Can Be Very Accurate Yet Insufficient

Suppose the engine proves DF-ORD-01 is fixed via parameterized SQL. That still does not prove DF-ORD-02 is resolved if the repository continues accepting tenant IDs from the client. These are two distinct security properties.

Accurate conclusion:

> In the scanned build, SQL queries within rule scope were checked for untrusted-to-raw-SQL flows per the tool model; authorization paths and cache/worker flows remain incompletely verified.

Incorrect conclusion:

> Data flow analysis has zero alerts, therefore the Orders API has no security vulnerabilities.

### 23.6. Cross-Tenant Authorization Requires Multiple Layers

Security invariant:

> A user in tenant A must never view or export tenant B resources via API, search, cache, or worker, even if they know the object ID.

Required evidence:

- Trusted identity/tenant membership source.
- Code review of the authorization PEP.
- Repository query/DB RLS review where applicable.
- Positive/negative API tests.
- Cache cross-tenant tests.
- Worker event provenance and authz tests.
- Role/permission revocation behavior.
- Runtime digest/config identity and protected audit trails.

DFA is only **one among several sources of evidence** for this claim.

## 24. From Data-Flow Trace to Explainable Triage

### 24.1. A 10-Question Reviewer Checklist

1. Is the source truly attacker-controlled or sensitive within scope?
2. Does the sink actually use the data in a dangerous way?
3. Does propagation match actual code/overloads and type semantics?
4. Does a sanitizer/validator exist? Is it valid for the sink/context?
5. Is the branch/path executable?
6. Are there method/heap/serialization modeling gaps?
7. Is the affected code in the deployed artifact?
8. What identity, role, permissions, and conditions does an attacker need?
9. Do network/IAM/DB/data controls reduce the exploit path?
10. What are the corresponding security requirement and business impact?

### 24.2. Triage Dispositions

- **CONFIRMED:** threat path and context verified as problematic.
- **LIKELY:** trace is credible, though some assumptions need checking.
- **NEEDS_EVIDENCE:** applicability/exploitability not yet determined.
- **FALSE_POSITIVE:** engine alerted erroneously within evidenced scope.
- **NOT_APPLICABLE:** component/path outside the checked asset/version scope.
- **MITIGATED:** compensating control evidenced.
- **VERIFIED_FIXED:** fix tested on matching build/deployment.
- **EXCEPTION_APPROVED:** risk conditionally accepted.

Do not use a single **SUPPRESSED** status to replace all dispositions. Suppressions require reason, owner, scope, and expiry/triggers where appropriate.

### 24.3. Risk-Based Prioritization

Consider:

- Is there active exploitation or an applicable public PoC?
- Is the source easily controllable from the Internet?
- Does the sink have read/write privileges across multiple tenants?
- What data/secrets risk exposure?
- Is there a chain to RCE, lateral movement, or control plane?
- Is an effective mitigation actually operating?
- Is there alert or incident evidence?
- Certainty and impact of the finding?

**Tool severity is not organizational priority.** A production secret-to-log flow can be severe even if the rule defaults to Medium; an injection trace into an undeployed query test helper needs applicability review.

## 25. SARIF and Storing Structured Analysis Results

### 25.1. What Is SARIF?

**Static Analysis Results Interchange Format (SARIF)** is a standardized JSON format for exchanging static analysis results under an appropriate schema/version (e.g., SARIF 2.1.0).

Results can contain:

- Tool and rule information.
- Rule ID and message.
- Source locations.
- Related locations/code flows.
- Severity levels and properties.
- Fingerprints or correlation metadata.
- Artifact URIs and source references.

SARIF assists dashboard integration, IDE/PR reviews, and evidence storage. However, **not every tool or rule outputs identical full taint traces**.

### 25.2. Condensed SARIF Example

~~~json
{
  "version": "2.1.0",
  "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "IllustrativeStaticAnalyzer",
          "rules": [
            {
              "id": "SEC-SQL-001",
              "shortDescription": {
                "text": "Untrusted SQL query construction"
              }
            }
          ]
        }
      },
      "results": [
        {
          "ruleId": "SEC-SQL-001",
          "level": "error",
          "message": {
            "text": "Untrusted request value reaches a raw SQL sink"
          },
          "locations": [
            {
              "physicalLocation": {
                "artifactLocation": {
                  "uri": "src/main/java/example/OrderSearch.java"
                },
                "region": {
                  "startLine": 25
                }
              }
            }
          ]
        }
      ]
    }
  ]
}
~~~

This is an **illustrative report**, not generated by an executed tool. Real data must encode exact file/line paths and traces; do not fabricate confidence or exploit proof from JSON.

### 25.3. Evidence Linked to SARIF

Record additionally:

- Source commit.
- Build mode and module selection.
- Tool/rule pack/model versions.
- CI run ID and environment.
- Coverage/exclusions/timeouts.
- SARIF artifact digest or protected reference.
- Reviewer and triage decisions.
- Related security requirements, findings, and retests.
- Production artifact/deployment identity if used for release conclusions.

A SARIF file alone does not contain all information required for assurance.

## 26. CI/CD: When to Scan and When to Block Releases

### 26.1. Scan Trigger Points

- In IDE/PR for fast feedback.
- On merge or release build.
- Periodic full baseline scans.
- When updating SAST rules, source/sink models, or tools.
- When adding frameworks/libraries/entry points.
- When discovering new flaw classes or post-incident.
- Before high-risk releases and after significant remediation.

### 26.2. Incremental Scans vs Baseline Scans

**Incremental/PR scans** cut feedback latency, yet may:

- Fail to analyze cross-module code adequately.
- Miss long-standing findings untouched by the PR.
- Lose call graphs if builds are incomplete.
- Miss new rules catching issues in unchanged code.

Combine with **regular full scans and coverage monitoring** rather than making PR scans the entire assurance program.

### 26.3. Conceptual Pipeline

~~~mermaid
flowchart TD
    A["Source commit / PR"] --> B["Build/index + dependency modeling"]
    B --> C["Run DFA / SAST rules"]
    C --> D["Validate scan completeness and tool status"]
    D --> E{"Scanner completed with expected coverage?"}
    E -- "No" --> F["BLOCKED: investigate missing evidence"]
    E -- "Yes" --> G["Normalize findings / SARIF"]
    G --> H["Correlate new, old, and suppressed findings"]
    H --> I{"New applicable blocking findings?"}
    I -- "Yes" --> J["Fix / reviewer decision / approved exception"]
    J --> B
    I -- "No" --> K["Security tests + artifact build"]
    K --> L["Release evidence and decision"]
    L --> M["Deploy / runtime validation / periodic reassessment"]
~~~

### 26.4. Gate Policy: What Must Be Explicit

- Which rule families are mandatory per service/risk tier?
- New findings relative to baseline or all open findings?
- How are blocker severities/priorities defined?
- Do false-positive dispositions have reviewers and evidence?
- How are scanner timeouts, crashes, partial indexes, or unsupported files handled?
- How do rule/model updates affect the baseline?
- Do suppressions have expirations and reviews?
- Do tool reports have integrity/access controls?
- Is there an emergency exception process?
- How does patch verification close findings?

**Scanner failures must never be treated as zero findings.** Report **NOT_RUN/BLOCKED/PARTIAL_SCAN** instead of PASS.

### 26.5. Avoid Turning CI into a Pointless Bottleneck

Balance:

- Fast PR scans for feedback.
- Full/interprocedural scans in build/release/periodic windows.
- Baseline/suppression governance.
- Parallelized jobs and incremental indexing where supported.
- Rule quality tests to minimize noise.
- Human triage for complex paths.
- Focus aligned to threat model and asset criticality.

An overly noisy policy gets ignored or mass-suppressed by developers; improving rules/models matters as much as mandating tool execution.

## 27. How Data-Flow Models in CI Can Drift

### 27.1. Framework Upgrades

Upgrading Spring Boot, JDBC clients, logging frameworks, or HTTP clients can:

- Change method overloads.
- Alter annotations/callbacks.
- Introduce wrapper classes.
- Change bytecode structure.
- Add unmodeled API entry points.
- Alter dependency resolution.
- Render an old sanitizer model inaccurate.

After upgrades, run **rule regression fixtures** and coverage reviews rather than simply running the same scanner version and trusting outputs.

### 27.2. New Language/Compiler Features

Records, pattern matching, sealed types, lambdas, or code generation can change parsers/call graphs. Tool support and build modes must stay compatible.

### 27.3. Generated Code and Annotation Processors

If generated code governs authorization, deserialization, or SQL:

- Does the analyzer scan generated source/bytecode?
- Does the build run processors before scanning?
- Are there hidden download/build-time risks?
- Do findings map back to original source?
- Do tests run against the resulting artifact?

Never exclude generated code by default on the premise “humans didn't write it.”

### 27.4. Reflection and Runtime Configuration

Paths can be activated via:

- Reflection.
- Dependency injection.
- Config profiles and feature flags.
- Plugin registries.
- Runtime class loading.
- Expression languages.
- Database-driven rules.

If SAST models them incompletely, document uncertainty and compensate with appropriate tests/reviews.

## 28. Security Claims and Conclusion Boundaries

### 28.1. Writing Appropriate Claims

Good:

> For the scanned commit and modules, rule SEC-SQL-001 found no paths from untrusted request input to raw SQL execution through the APIs modeled in this scan. Dynamic native queries and out-of-scope workers were not verified.

Too loose:

> The system has no SQL injection.

Good:

> The secret-to-log finding was fixed on the identified code path with unit/integration log tests, linked to the build and environment in the evidence record.

Too loose:

> SAST is green so secrets cannot leak.

### 28.2. When Is a Finding Closed?

Typically requires:

1. Finding and root cause confirmed.
2. Patch/change reference.
3. SAST re-scan with the same or valid updated rules/models.
4. Targeted security regression tests.
5. Integration/runtime tests if behavior-related.
6. Artifact/deployment identity.
7. Important alternate paths reviewed.
8. Reviewer, residual risk, and evidence refs.

A finding may be **FALSE_POSITIVE or NOT_APPLICABLE**, yet still requires evidence confirming scope rather than tweaking rules to silence the alert.

### 28.3. What Does Zero Findings After a Scan Mean?

You may conclude:

- No violations of the executed rules were observed in the scanned modules under those model/coverage assumptions.

You cannot conclude:

- No exploit paths exist.
- No business logic bugs exist.
- The entire dependency graph is safe.
- Infrastructure/network policies are right.
- Production runs the exact artifact.
- No runtime misconfigurations exist.
- No threat actor can exploit the system.

## 29. Assurance: Design, Implementation, and Operating

| Layer | Question | Evidence |
| --- | --- | --- |
| **Design effectiveness** | Do source/sink models and rules reflect threats and requirements? | Threat model, rule design, model reviews, test fixtures |
| **Implementation effectiveness** | Does the analyzer run properly on code/builds, and are findings fixed? | Scan logs, SARIF, coverage, rule tests, code changes, negative tests |
| **Operating effectiveness** | Are scan/triage/exception/retest processes sustained effectively over periods? | CI history, unresolved findings, SLA reports, post-release incidents, audits |

### 29.1. Evidence Quality

- **Relevance:** rules and traces map to the exact security objective.
- **Completeness:** scanned languages/modules/paths are known.
- **Correctness:** code locations and source/sink semantics are trustworthy.
- **Freshness:** matches current commit, tool, and rule pack.
- **Traceability:** finding → decision → fix → test → release.
- **Integrity:** artifacts and logs are protected.
- **Repeatability:** scan instructions/configs are recorded.
- **Independence:** reviewers have appropriate independence.
- **Confidentiality:** no secrets/PII leaked in logs/reports.
- **Limitations:** unsupported frameworks, exclusions, timeouts are documented.

### 29.2. Tools Produce Strong Evidence Yet Still Need Reviewers

DFA is often strong on certain data-flow vulnerability classes, yet reviewers must determine:

- Does the model fit the application architecture?
- Which paths bypass the analyzer?
- Is the finding potential or confirmed?
- What is the actual security impact?
- Are closure conditions met?
- Which compensating controls are verified?
- Which gaps must escalate to architecture review or testing?

**Security assurance is substantiated evaluation, not summing alert counts or relying on a PASS label.**

## 30. Finding Lifecycle and Remediation

~~~mermaid
stateDiagram-v2
    [*] --> DETECTED
    DETECTED --> TRIAGE
    TRIAGE --> CONFIRMED
    TRIAGE --> NEEDS_EVIDENCE
    NEEDS_EVIDENCE --> TRIAGE
    TRIAGE --> FALSE_POSITIVE: Evidence supports invalid finding
    CONFIRMED --> PRIORITIZED
    PRIORITIZED --> FIX_IN_PROGRESS
    PRIORITIZED --> MITIGATED: Verified compensating control
    PRIORITIZED --> EXCEPTION: Authorized bounded risk
    MITIGATED --> FIX_IN_PROGRESS
    FIX_IN_PROGRESS --> READY_FOR_RETEST
    READY_FOR_RETEST --> VERIFIED_FIXED: Scan + tests + deployment evidence
    READY_FOR_RETEST --> FIX_IN_PROGRESS: Retest fails
    EXCEPTION --> TRIAGE: Expired or evidence changes
    VERIFIED_FIXED --> CLOSED
    FALSE_POSITIVE --> CLOSED
~~~

### 30.1. Remediation Patterns

| Finding class | Preferred direction | Retest |
| --- | --- | --- |
| Raw SQL injection | Parameter binding; minimize DB privileges | Query/API negative tests + SAST |
| Shell injection | Avoid shells; use typed args/allowlists | Command boundary tests |
| SSRF | Fixed destinations, allowlist + egress | Redirect/DNS/internal-target negative tests |
| Path traversal | Server-managed IDs, scoped storage APIs | Ownership/path/symlink tests |
| XSS | Contextual output encoding/safe DOM APIs | Browser and context-specific tests |
| Secret logging | Remove raw values, redaction and log policies | Canary log/trace scans |
| Client tenant trust | Verified server-side principal/authorization | Cross-tenant API/cache/worker tests |
| Unsafe deserialization | Safe formats/types, limits, no arbitrary object construction | Untrusted input parser tests |
| Wrong secret destination | Egress allowlists, workload identity | Negative network/IAM tests |
| Missing audit | Proper event schema and reliable collection | Event delivery and retention tests |

### 30.2. Reviewing Root Causes

If a SQL injection pattern repeats across services:

- Are shared safe query APIs missing?
- Did SAST rules/models miss that code path?
- Were code review guidelines skipped?
- Does the build pipeline scan the right module?
- Does the team understand the data vs SQL syntax boundary?
- Was an unsafe helper copy/pasted?
- Should architecture requirements or service templates be updated?
- Are rule fixtures needed for internal library wrappers?

Effective remediation may demand **systemic prevention**, not just patching a single line.

## 31. KPI/KRI for a Data-Flow Analysis Program

| Metric | Decision supported | Limitations |
| --- | --- | --- |
| **Eligible code coverage** | Share of source/modules scanned | Line coverage does not guarantee semantic coverage |
| **Rule family coverage** | Threat classes with rules/models | Having rules does not guarantee catching all variants |
| **Source/sink model completeness** | Key framework APIs modeled | Catalog needs updates when dependencies change |
| **New findings by risk tier** | New code introducing risk | Tool severity may not reflect business impact |
| **Confirmed finding rate** | Ruleset noise/quality | Skewed if triage is incomplete |
| **False-positive rate** | Rules needing improvement | Unjustified suppressions create artificially good numbers |
| **Rule regression test pass rate** | Models still detect fixtures | Fixtures do not represent all production paths |
| **Scan completeness** | Tool completes all modules without timeout | Completing does not prove accuracy |
| **Time to triage** | Ability to verify findings | Varies by risk level |
| **Time to verified remediation** | Speed of evidenced risk reduction | Differs from time to merge |
| **Recurring data-flow defects** | Persistent shared root causes | Requires pattern-based grouping |
| **Open critical taint paths** | Concentration of open risks | Applicability must be verified |
| **Exception age/expiry** | Accepted risks still tracked | Exception ≠ fixed |
| **Finding trace completeness** | Sufficient source/sink/call steps? | Trace may fit model yet be infeasible |
| **SAST-to-security-test linkage** | Findings have integration/negative tests? | Existing test does not mean executed |
| **Post-release missed findings** | Bugs on code paths missed by tool | Depends on detection and incident visibility |

### 31.1. Coverage Example

Suppose 20 Java modules fall in product scope, yet the scanner indexes and succeeds on only 16 modules.

- **Module scan completion** = 16/20 = **80%** on that population.
- Does not mean the system is 80% secure.
- The four unscanned modules might contain critical authorization or signing services.
- Counting parsed files alone does not tell how well dynamic reflection, frameworks, call graphs, and sinks were modeled.

### 31.2. Caution with “Zero Findings”

Low finding counts can happen because:

- Code is genuinely solid and controls are strong.
- Rules are unsuitable.
- Scans were skipped/timed out.
- Sources/sinks went unrecognized.
- Baselines were suppressed too broadly.
- Only changed files were scanned.
- Critical services were excluded.
- Tools did not run after dependency changes.

Require **coverage and quality evidence** alongside finding counts.

## 32. Roles and RACI

| Role | Responsibility |
| --- | --- |
| **AppSec/Static Analysis Owner** | Rule models, scan policy, risk-based triage, tooling strategy |
| **Developer/Application owner** | Fix code, test, explain business paths, maintain framework integrations |
| **Security architect** | Threat models, trust boundaries, and source/sink policies |
| **Build/DevEx team** | CI integration, reliable scans, indexing, artifact linkage |
| **Security QA/Tester** | Negative/security regression tests and runtime verification |
| **Platform/SRE** | Deployment, network/IAM, telemetry, operations evidence |
| **Data/privacy owner** | Data classifications and authorized disclosure contexts |
| **Risk owner** | Residual risk/exceptions within authority |
| **Assurance/Auditor** | Evidence quality, scope, effectiveness conclusions |

Illustrative RACI:

| Activity | AppSec | Dev Owner | Build/Platform | QA | Risk Owner | Assurance |
| --- | --- | --- | --- | --- | --- | --- |
| Threat→rule requirements | **A/R** | C | C | C | I | C |
| Source/sink model review | **A/R** | R | C | C | I | C |
| Scan execution reliability | C | C | **A/R** | I | I | C |
| Finding triage | **A** | R | C | C | C | C |
| Code remediation | C | **A/R** | C | R | I | C |
| Security regression tests | R | R | C | **A/R** | I | C |
| Risk exception | C | C | C | I | **A/R** | I |
| Independent assurance conclusion | C | C | C | C | I | **A/R** |

Real organizations must tailor approval authorities, especially for suppressing high-risk findings or skipping scans in releases.

## 33. Data Flow Analysis Assurance Record Template

The YAML below is an **illustrative template**, not actual SAST results:

~~~yaml
assessment_id: "STATIC-DFA-DEMO-005"
module: "SECURITY_SECURITY_ASSURANCE"
chapter: "Static analysis"
topic: "Data flow analysis"
service: "orders-api"
assessment_status: "DRAFT"
scope:
  language: "java"
  runtime: "spring-boot"
  environments:
    - "ci"
    - "integration"
  modules:
    - "orders-api"
    - "orders-query"
  excluded:
    - "external-payment-provider-source-code"
source_identity:
  commit: "NOT_VERIFIED"
  build_id: "NOT_VERIFIED"
  deployed_artifact_digest: null
engine:
  name: "NOT_SELECTED"
  version: "NOT_VERIFIED"
  rule_pack_version: "NOT_VERIFIED"
  custom_model_version: "NOT_VERIFIED"
  scan_completed: false
  indexed_module_count: null
  expected_module_count: 2
  excluded_files: []
  timeouts: []
source_models:
  - "spring-http-request-input"
  - "secret-store-return-value"
  - "client-controlled-tenant-header"
sink_models:
  - "raw-sql-execution"
  - "outbound-http-uri"
  - "raw-secret-logging"
  - "tenant-authorization-input"
security_requirements:
  - "SEC-SQL-001"
  - "SEC-SECRET-001"
  - "SEC-TENANT-001"
test_plan:
  - id: "T-DFA-01"
    case: "unsafe-sql-source-to-sink"
    expected: "FINDING"
    observed: "NOT_RUN"
  - id: "T-DFA-02"
    case: "parameterized-sql"
    expected: "NO_SQL_STRUCTURE_FINDING"
    observed: "NOT_RUN"
  - id: "T-DFA-03"
    case: "secret-to-logger"
    expected: "FINDING"
    observed: "NOT_RUN"
  - id: "T-DFA-04"
    case: "wrong-tenant-access"
    expected: "DENY_AT_RUNTIME"
    observed: "NOT_RUN"
findings: []
sarif_ref: null
rule_test_evidence_refs: []
runtime_test_evidence_refs: []
reviewer: null
risk_owner: "Orders Product Risk Owner"
design_effectiveness: "NOT_VERIFIED"
implementation_effectiveness: "NOT_VERIFIED"
operating_effectiveness: "NOT_VERIFIED"
assurance_conclusion: "INSUFFICIENT_EVIDENCE"
next_action: "Validate models and execute scan and security tests"
~~~

Before saving a real report, replace placeholders with source commit, tool/rule versions, scan coverage, actual results, finding IDs, protected evidence, reviewer, and deployment identity.

### 33.1. Why Record NOT_RUN and INSUFFICIENT_EVIDENCE?

A test plan with expected results does not prove actual results. A SARIF file generated by an analyzer does not prove the full release was checked. Reports must distinguish:

- Planned.
- Executed PASS.
- Executed FAIL.
- BLOCKED/NOT_RUN.
- Partially scanned.
- Verified fixed.
- Accepted residual risk.

Never report **EFFECTIVE** when only a YAML design exists.

## 34. Data Flow Analysis Assessment Checklist

- [ ] Corresponding security objectives, risks/threats, and requirements exist.
- [ ] Static data-flow analysis is distinguished from architectural DFDs.
- [ ] Source kinds are cataloged: untrusted, secret, PII, authorization context.
- [ ] Sink taxonomy exists: SQL, shell, HTTP, file, log, response, privileged action.
- [ ] Propagation semantics across assignments, method calls, and returns are documented.
- [ ] Framework models cover critical entry points and sinks.
- [ ] Sanitizers are evaluated by context, not function name.
- [ ] Tenant/role models do not treat client-provided values as verified context.
- [ ] Flow sensitivity and overwrites have been considered.
- [ ] Path sensitivity or analyzer limitations have been considered.
- [ ] Context sensitivity and method summaries have been considered.
- [ ] Heap/alias/field sensitivity matches codebase needs.
- [ ] Reflection, generated code, and native methods are addressed.
- [ ] Explicit vs implicit information flow is distinguished where threats require.
- [ ] Test fixtures cover unsafe and safe patterns.
- [ ] Negative examples guard against overly broad sanitizer models.
- [ ] Tool/rule versions and scan configuration are recorded.
- [ ] Language/module inventory and coverage/exclusions are documented.
- [ ] Scan timeouts/partial statuses are never reported PASS.
- [ ] Correlation exists between source commits and tested/deployed artifacts.
- [ ] Findings include source–sink traces and threat applicability reviews.
- [ ] Tainted-to-sink is not automatically treated as exploitable without context.
- [ ] Absence of findings is not treated as absence of risk.
- [ ] Prioritization reflects exploitability, impact, and compensating controls.
- [ ] Suppressions/false positives have owners, rationales, and review triggers.
- [ ] Each confirmed finding has a control owner, fix plan, and tests.
- [ ] Security regressions include positive and negative/bypass cases.
- [ ] Distributed queue/cache/worker paths are checked separately.
- [ ] Requirements unprovable by DFA are paired with other tests/reviews.
- [ ] Evidence includes SARIF/reports, logs, test runs, reviewers, and policy versions.
- [ ] Evidence is redacted and stored with appropriate access/integrity controls.
- [ ] CI gates enforce rules for skipped scanners and incomplete evidence.
- [ ] Re-scan plans exist when frameworks, source/sink models, tools, or code change.
- [ ] Closure rests on matching build/deployment and scoped retesting.
- [ ] Conclusions state assumptions, exclusions, uncertainty, and residual risk.

Checklists organize assessments; they do not by themselves prove an application is protected.

## 35. Practical Exercises

### Exercise 1 — Computing May-Taint by Hand

Given code:

~~~java
String a = request.getParameter("q");
String b = "constant";
String c;

if (featureEnabled) {
    c = a + b;
} else {
    c = b;
}

send(c);
~~~

Identify:

1. Source.
2. Taint facts of `a` and `b`.
3. Taint on each branch of `c`.
4. Join at the sink.
5. When is the finding truly a vulnerability?
6. What changes if `featureEnabled` is always false in production?

### Exercise 2 — Finding Context-Mismatched Sanitizers

A developer applies HTML escaping before passing a query parameter to SQL string concatenation.

Explain:

- Why this is not equivalent to parameter binding.
- How a rule model “escape() clears all taint” is dangerous.
- Required refactoring.
- Test fixtures for unsafe and safe cases.
- Evidence required before closing the finding.

### Exercise 3 — Long Interprocedural Path

Construct the call chain:

**Controller → Service → QueryBuilder → Repository → JDBC**.

A request parameter enters the controller and is concatenated into raw SQL in QueryBuilder.

Tasks:

- Draw the CFG/data-flow trace.
- Identify source/sink.
- Write the rule requirement.
- State what interprocedural summaries the engine needs.
- List possible false positives/false negatives.
- Propose unit/integration tests.

### Exercise 4 — Tenant Spoofing

Orders API reads tenant ID from client-sent `X-Tenant-Id`, then passes it as a query parameter.

Analyze:

- Why parameterized SQL can still violate authorization.
- How DFA can detect data origin.
- Requirements for trusted tenant context.
- Unit/integration/cross-tenant negative tests.
- Cache/worker alternate paths.
- Evidence for production deployment.

### Exercise 5 — Secret Leakage

An HTTP client interceptor enables debug logging and logs all request headers. An access token is added in the Authorization header before calling a partner.

Tasks:

- Identify sensitive source and log sink.
- Model propagation through the interceptor/framework API.
- Check whether the static analyzer actually models client interceptors.
- Choose a safe logging alternative.
- Write canary tests and log scans.
- Document limitations when staging differs from production logging config.

### Exercise 6 — Triaging an Uncertain Finding

SAST reports a tainted URL reaching an HTTP client. The business owner says hosts are always allowlisted, yet the code allows automatic redirects.

Decide:

- What evidence is needed to verify the allowlist?
- How do redirects, DNS, IPv6, and egress affect risk?
- What static and dynamic tests are needed?
- When to set CONFIRMED, FALSE_POSITIVE, or NEEDS_EVIDENCE?
- Who approves residual risk?

### Exercise 7 — Dashboard Design

20 modules are in scope, yet the scanner processed 16, timed out on 3, and failed to index 1. There are 12 new findings, 7 confirmed, 3 needing evidence, and 2 reviewed false positives.

Build metrics for:

- Scan completeness.
- Confirmed findings.
- Incomplete scans and action owners.
- Time to triage.
- Rule quality.
- Residual risk.
- Verified closure.

Never say “80% modules scanned means the system is 80% safe.”

## 36. Self-Check Questions

1. How does static data flow analysis differ from an architectural DFD?
2. What do CFGs and basic blocks help DFA determine?
3. What is a program point? Why are there IN and OUT facts?
4. How do reaching definitions differ from taint analysis?
5. What role do def-use chains play when investigating unsafe dataflows?
6. How do SSA and phi nodes merge data across branches?
7. In may-taint set analysis, why do we typically merge using set union?
8. Can must analysis use a different operator? Why?
9. What do transfer functions and GEN/KILL mean?
10. Why does a CFG with loops require fixpoint iteration?
11. What conditions help a worklist analysis converge?
12. When are widening/narrowing needed?
13. How do forward and backward data flow differ?
14. Does an untrusted value mean a secret?
15. Give three typical sources and three sinks in Spring Boot.
16. Why must input validation and output encoding account for sink context?
17. Why is parameter binding generally safer than manual SQL escaping?
18. How do flow-sensitive and flow-insensitive differ in an overwrite example?
19. Which false positives can path sensitivity reduce?
20. Why does path sensitivity increase computational cost?
21. How is context sensitivity needed when a method is called from trusted and untrusted callers?
22. How does field sensitivity help with a DTO containing `publicLabel` and `secretToken`?
23. How can strong updates cause false negatives under aliasing?
24. How do reflection and Spring DI complicate call graphs?
25. What semantics must method summaries describe?
26. Why does a single-repo static scan not prove system-wide queue/worker flows?
27. What is an implicit flow? Can explicit taint miss it?
28. Does DFA prove the absence of timing side channels?
29. What false negatives result from overly broad sanitizer models?
30. Why is a function named `sanitize` insufficient proof of safety?
31. Which situations cause false positives from path merging?
32. What can be concluded from a scan with zero findings?
33. Why does raw SQL parameterization not solve BOLA?
34. Can a tenant ID in a client header be trusted as verified identity?
35. Why can SSRF still happen even when the initial URL passes an allowlist?
36. Why do `path.normalize` and `startsWith` not eliminate symlink races?
37. How do SAST rule tests differ from API security regression tests?
38. What kinds of information can SARIF store?
39. Why must commit, rule pack, and model versions be recorded?
40. How can PR incremental scans miss flaws in unchanged code?
41. Why must a scan tool timeout never be treated as PASS?
42. Are tool CVSS/severity scores enough for organizational priority?
43. When is a finding marked `FALSE_POSITIVE`?
44. What evidence is required to close an injection finding?
45. How do design, implementation, and operating effectiveness differ?
46. Why is a long static trace not necessarily a real exploit path?
47. If SAST does not model a custom repository wrapper, what should you do?
48. What factors can distort a “zero findings” KPI?
49. Which security claims require supplemental runtime verification?
50. When a module upgrades its framework/DI library, how should rule models be re-evaluated?

## 37. Summary

**Data flow analysis** is a static analysis method that infers facts about data origins, values, and propagation across instructions, branches, function calls, and memory state. Its foundations include **CFGs, program points, definitions/uses, transfer functions, merge operators, lattices, and fixpoint computation**. In security, **taint analysis** uses DFA to model **sources, propagations, sinks, sanitizers, and trust boundaries**, helping detect candidates for SQL injection, SSRF, path traversal, unsafe output, secrets/PII leaks, and certain data-origin issues in authorization.

DFA quality depends on **flow/path/context/field sensitivity, interprocedural models, alias/heap analysis, framework coverage, and computational budgets**. A trace may contain a false positive; a scan with zero findings may still suffer false negatives, especially with **reflection, distributed flows, business logic, and runtime policies**. Findings must be triaged by **attacker control, exploitability, data classification, asset exposure, and security requirements**, then tied to **owners, remediation, targeted negative tests, and retests**.

In the **SECURITY_SECURITY_ASSURANCE** module, DFA delivers value when establishing an **evidence chain from threat/requirement → static rule/model → scan version/result → finding/trace → fix → security test → deployed artifact → assurance conclusion**. Never equate scanner PASS with a secure system, never treat approved exceptions as fixes, and always record **scope, exclusions, tools, configurations, confidence, and residual risk**. When code, frameworks, trust boundaries, or deployments change, DFA models and evidence must be re-evaluated.
