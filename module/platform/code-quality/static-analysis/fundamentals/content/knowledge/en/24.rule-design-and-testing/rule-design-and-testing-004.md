# Designing Useful Diagnostics, Locations, and Path Evidence

## 1. A Rule That Detects Accurately with a Confusing Message Is Still Hard to Fix

Suppose a Java static analysis tool detects a path that can throw a `NullPointerException`. The report only prints:

```text
Warning: Null pointer.
File: CustomerService.java
```

This output lacks almost everything a developer needs: **which value can be null, where it came from, where it is dereferenced, what condition leads flow there, and where to fix it**. Another output:

```text
RULE J-NUL-001 — Possible dereference of a null value
CustomerService.java:42:19

The return value of repository.findName(id) may be null when no
customer is found. On that path, customerName.trim() is called
without a null check.

  [1] CustomerService.java:39  repository.findName(id) returns null
  [2] CustomerService.java:40  Result assigned to customerName
  [3] CustomerService.java:42  customerName.trim() dereference

Suggestion: handle the customer-not-found case per business contract,
or adjust the repository contract if it cannot be null.
```

The second report helps the reader **assess the bug’s feasibility**, locate the exact code snippet, and start building a regression test. However, if the tool did not genuinely prove `repository.findName(id)` returns null, the phrase “returns null when not found” becomes **an unsubstantiated claim**. A good diagnostic must be **useful and honest about the precision of the analysis**.

The lesson **“Designing Useful Diagnostics, Locations, and Path Evidence”** belongs to the **Rule Design and Testing** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. The module studies static analysis of source code and bytecode, control-flow graphs (CFGs), data flow, abstract interpretation, bug and security risk detection rules, false positive evaluation, and integrating Java tools into IDEs, builds, and CI. This lesson focuses on **diagnostic quality**: from the analyzer’s internal conclusions to information that helps developers actually verify and fix bugs.

After this lesson, you will be able to:

1. Design diagnostics containing **rule ID, problem, conditions, impact, evidence, and remediation hints**.
2. Choose **primary location** and **secondary/related locations** according to the bug mechanism rather than whatever location is convenient for the engine.
3. Present data paths, branch conditions, interprocedural calls, and abstract states without fabricating an execution path.
4. Accurately convey **possible/confirmed/unknown** levels, distinguishing severity, confidence, and priority.
5. Structure findings into machine-readable form with source ranges, traces, and provenance, supporting IDE, CLI, and CI.
6. Design positive, negative, boundary, location, and path-trace tests for a rule.
7. Avoid false positives from nonsensical traces, missing classpath, or faulty branch/alias merging.
8. Evaluate diagnostic quality from the triage engineer’s perspective: is there enough information to decide to **fix, investigate further, or verify a false positive**?

## 2. A Diagnostic Is Not Just a Line of Text

A **finding/diagnostic** should be treated as an object holding a conclusion with provenance:

```text
Diagnostic
  ruleId / ruleVersion
  message / messageArguments
  category / severity / confidence
  primaryLocation
  relatedLocations[]
  codeFlow / trace[]
  conditions / assumptions
  suggestedRemediation
  helpLink
  analysisScope / analysisStatus
  sourceAndToolProvenance
```

Not every tool supports every field. A simple style rule might only need one location and one message. An interprocedural taint rule usually needs multi-step paths. Generate only details the analyzer **actually knows**; when evidence is missing, state limitations clearly rather than filling in imagined content.

### Why Separate the Fields?

- **Humans** need a clear sentence and prominent evidence.
- **IDEs** need precise ranges to underline the right expression.
- **CI** needs rule identifiers, severity, scan status, and file paths.
- **Issue trackers** need fingerprints to track findings across scans.
- **Rule authors** need locations, path facts, and test fixtures to check detector bugs.

A single text string struggles to serve these needs and is hard to keep stable across localization, line number shifts, or ruleset upgrades.

## 3. Before Writing the Message, Write the Rule Specification

Example specification for a nullable dereference rule:

```text
Rule ID: J-NUL-001             (HYPOTHETICAL ID in this lesson)
Title: Possible null dereference
Property: receiver value at the dereference point may be null
Sink: field access / method invocation / array access requiring a receiver
Sources: null literal, nullable return, nullable field/parameter, ...
Abstract domain: nullness + path constraints
Report condition: modeled feasible path leads to NULL receiver
Primary location: receiver or dereference expression at sink
Secondary locations: null source, assignments, and relevant guards/branches
Remediation: satisfy null contract at the right boundary
Non-goals: does not prove all nullness rules or runtime paths
```

`J-NUL-001` is only a teaching symbol, **not a rule ID of SpotBugs, PMD, Error Prone, or any specific tool**. In real projects, rule keys must come from the metadata of the analyzer in use.

### Seven Questions You Must Be Able to Answer

1. **Which property** does the rule protect? Nullness, resources, taint, types, permissions, or style?
2. What is the specific **faulty point** in Java/bytecode?
3. **Where** must the analyzer observe data and conditions to conclude?
4. Is a finding reported when the bug is **definite**, **possible**, or merely **suspicious**?
5. Is the highlighted location where **the violation is observed** or **its root origin**?
6. What can the recipient do to fix **the actual root cause**?
7. What tests are needed to prove the detector reports accurately and **does not falsely report** on similar-looking code?

If these are not clearly answered, wordsmithing alone usually fails to fix rule quality.

## 4. A Useful Message Template

A concise message can follow a template:

```text
[Rule] [Value/operation] may [violate] at [sink],
because [verified source or condition].
[Action]: [contract-consistent remediation].
```

Examples:

**Poor:**

```text
Potential issue detected.
```

**Better:**

```text
Value "name" from Map.get(id) may be null; the call name.trim()
will throw NullPointerException if id is absent from the map.
Handle the missing value according to the method's contract.
```

**Good when the full contract is unknown:**

```text
Cannot prove that the result of repository.find(id) is non-null.
The result is dereferenced at find(id).name(). Verify the repository
contract and handle the missing-data case.
```

Important distinction: “cannot prove non-null” does not mean “found an input that makes the method return null.” Do not insert a fake concrete path into the report when there is only an abstract possibility.

## 5. Messages Must Identify the Faulty Action, Not Just the Error Category

Compare:

| Rule Type | Vague Description | Action-Oriented Description |
| --- | --- | --- |
| Nullness | Possible NPE | Result of `lookup(id)` may be null before `trim()` |
| Array bounds | Invalid index | `index == length` still reaches `items[index]` |
| Resource leak | Stream leaked | `InputStream` opened at line A but `return` path at B does not close it |
| SQL injection | Dangerous input | Data from request `q` is concatenated into SQL text at `executeQuery` |
| Path traversal | Untrusted path | Client input enters a file path without being restricted to the root directory |
| API contract | Wrong API call | `Optional.get()` is called on a path that may be empty |
| Concurrency | Race condition | Two accesses to shared state may lack a happens-before relation under the model |
| Type safety | Unchecked conversion | Casting `Object` to `List<String>` without checking element types |

Do not apply fix suggestions mechanically. For nullness, returning an empty string, throwing an exception, returning `Optional`, or changing the contract may all be **business-distinct options**. A good message states the **safety goal**, without imposing unrequested behavior.

## 6. Be Accurate with Variable, Type, Method, and Context Names

A diagnostic should use specific enough names for the programmer to locate:

```java
static int size(java.util.Map<String, String> names, String id) {
    String value = names.get(id);
    return value.trim().length();
}
```

With symbol resolution, it can state:

```text
Local variable "value" receives the result of Map.get(id), a call
that may return null. The dereference at "value.trim()" is unguarded.
```

Do not say:

```text
Variable "id" is definitely null.
```

Because on the failing path, `id` could be completely non-null yet **have no mapping** in the map. Pointing to the wrong target in the message can mislead the fixer into adding a wrong guard and missing the root cause.

### Overloaded Method Names

When code has multiple `parse(...)` overloads, prefer names including class/signature when needed:

```text
demo.Parser.parse(String)
demo.Parser.parse(byte[])
```

However, do not make the first message line overly long; the UI can display short names and keep the **fully qualified symbol** in details.

## 7. Avoid Definite Claims If the Analyzer Only Knows Approximations

Abstract analysis works with **sets of possible states**. Example nullness domain:

```text
NULL         : definitely null in the abstract state under consideration
NON_NULL     : definitely non-null in the state under consideration
MAYBE_NULL   : may be null or non-null
BOTTOM       : infeasible path / no reachable state depending on domain
```

The wording must differ:

- **“May be null”** when the receiver is `MAYBE_NULL` and the path has not been eliminated.
- **“Null on this path”** when the engine has adequate evidence for the failing path.
- **“Cannot determine nullness”** when types/contracts are missing or the result is unknown.
- **“Definitely throws NPE”** only when sufficient facts about execution paths exist and no unchecked assumptions remain.

In particular, an analyzer may retain an **infeasible path due to conservative over-approximation**. Even then, “may” must be framed **according to the analysis model**, without promising a runtime exploit/counterexample.

## 8. Separate Severity, Confidence, and Priority

| Attribute | Question | Example |
| --- | --- | --- |
| **Severity** | If the issue is real, how serious is the impact? | Taint reaching SQL can pose a major security risk |
| **Confidence** | How certain is the analysis evidence? | Full call trace and contracts vs. unknown APIs |
| **Priority** | When should the team address it? | Depends on exposure, data, deadlines, owners |
| **Reachability** | From which entry points can the fault be reached in the model? | Public HTTP endpoint vs. test helper |
| **Exploitability** | Are real-world exploitation conditions met? | Requires verifying environment, privileges, and inputs |

Do not infer automatically:

```text
Severity = HIGH => Confidence = HIGH
Rule is SECURITY => Exploitable = TRUE
No runtime reproduction => False positive
```

A high-severity yet low-confidence warning may still merit early investigation; a low-severity warning with a **runtime counterexample** might be fixed immediately because the cost is low. Do not collapse all three concepts into one word “Critical” without definition.

## 9. Primary Location: Where the Reader Should Look First

**Primary location** is where the IDE/report navigates the user when clicking a diagnostic. It should sit near the **operation where the property is violated**, often called the *sink* in many rules.

Example:

```java
String result = repository.find(id);
return result.length();
```

If the rule is null dereference, underlining **`result.length()`** or the receiver `result` at that operation is usually more helpful than underlining the entire `handleRequest` method.

### Choices by Rule Type

| Rule | Suggested Primary Location | Secondary Info to Provide |
| --- | --- | --- |
| Nullable dereference | Receiver/dereference | Nullable origin and relevant guards |
| SQL injection | SQL execution/query construction sink per rule | HTTP source and propagation |
| Resource leak | Resource open site or exit site defined by rule | Exit paths missing close |
| Wrong API usage | Contract-violating invocation | Preconditions or state |
| Unchecked cast | Cast expression | Actual/assumed types |
| Condition always true | Conditional expression | Facts making the condition invariant |
| Missing authorization | Operation requiring permission | Entry point and missing permission check |

**There is no single absolute rule for all detectors.** One resource leak tool may pick the allocation site as primary, while another picks the exit point. What matters is **consistency with remediation goals and rule documentation**, while keeping the remaining location as a related location.

## 10. Secondary Locations and Related Locations

An interprocedural warning may require multiple locations:

```text
Primary:  UserController.java:51 -> response.getName()
Related:  UserRepository.java:84 -> return null
Related:  UserService.java:36    -> return repository.find(id)
Related:  UserController.java:47 -> call service.load(id)
```

Related locations should each serve a purpose:

- **Source:** where did the suspicious data or state originate?
- **Propagation:** which local variables, arguments, fields, collections, or returns carried it?
- **Condition:** which branch created the condition leading to the sink?
- **Side effect:** which method mutated the object or resource state?
- **Contract:** which annotation/precondition is relevant?

Avoid dumping dozens of locations merely because they sit on the same call graph without helping prove the issue. Readers need a **representative, meaningful path**, not a printout of the entire CFG.

## 11. Source Ranges Must Cover the Meaningful Expression

In IDEs, accurate underlining matters more than people think:

```java
int length = customer.getName().trim().length();
```

For nullness:

1. `customer` may be null → the bug could be at `customer.getName()`.
2. `customer.getName()` may return null → the bug could be at `.trim()`.
3. `.trim()` on a non-null string returns non-null, though in code a nullness checker still needs to understand API contracts.

**Do not lump** all issues into one whole-line warning when you can pinpoint **which receiver**. A good location should include:

```text
file URI / path
start line / column
end line / column (if supported by tool)
logical symbol / method (if available)
```

### Locations Shift When Code Is Formatted

Source ranges can shift when comments or formatting are added, while warning semantics stay unchanged. Therefore **do not rely solely on line numbers as long-term identifiers**. Retain symbols, rule IDs, and expression/path fingerprints as supported by the tool and always cross-check commits.

## 12. AST, Compiler Symbols, and Bytecode Locations

Source-reading analyzers can typically obtain **source positions** from the AST/compiler front-end. Bytecode-reading analyzers can use:

- `LineNumberTable` if the class file has adequate debug line metadata.
- Method descriptors, class names, and bytecode offsets.
- Source file metadata or source mapping mechanisms when available.

Not all bytecode contains full line/column details:

```text
Java source
    |
    v
javac / annotation processing
    |
    v
.class instructions + optional line information
    |
    v
Bytecode analyzer findings
```

Compilers can generate bridge/synthetic methods, lambda code, or bytecode from generated sources. One instruction does not always map one-to-one to a source expression. **Do not fabricate exact columns** when only bytecode offsets or approximate lines are known.

### When Source Location Is Insufficient

Report honestly:

```text
demo.CustomerService.load(String)
Bytecode offset: 37
Source line: unavailable
```

If the pipeline allows, keep the method/bytecode location and guide users on finding the corresponding source, rather than falsely reporting “line 1” just to fill a line number.

## 13. Generated Code and Multi-Module: Which Location Is Fixable?

A checker may report inside:

```text
build/generated/sources/annotationProcessor/java/main/...
```

Yet developers usually should not edit generated files; the next build overwrites them. Diagnostics should help identify:

1. **Primary generated location** where the tool observed the issue.
2. **Related handwritten source** (annotations/models/templates/callers) if the tool has evidence.
3. **True owner** of the root cause: generator configuration source, library API, caller, or the generator itself.
4. **Fix scope** that does not break the build.

Do not automatically remap a finding from a generated file to a source declaration **without direct correspondence**, as that can send readers to fix the wrong place. If mapping is lacking, state “in generated code” clearly and retain the generated path for reproduction.

## 14. Path Evidence Is a Sequence of Events, Not a File List

A useful trace must convey **causal relationships**:

```text
1. HTTP parameter "q" is read (tainted source)
2. Value is passed to SearchService.search(q)
3. Service calls QueryBuilder.build(q)
4. QueryBuilder concatenates q into SQL text
5. Statement.executeQuery(sql) executes SQL text (sink)
```

Useless trace:

```text
Controller.java
Service.java
QueryBuilder.java
Database.java
```

A list of files does not say **which variable** moved from one step to the next or **which operation** introduced risk.

A trace event should have:

```text
step:
  kind: source | assignment | call | return | branch | field-write | sink
  location: file/line/column/method
  value: variable name or abstract value, if verified
  effect: state change or path condition
  explanation: why this step is relevant
```

This is an **illustrative schema**, not a mandatory JSON format of any specific tool.

## 15. Is the Trace a Feasible Execution Path or Only a Dependence Path?

Two types of evidence are easily confused:

- **Control-flow path:** a sequence executable through branches/calls per the model.
- **Data-dependence/taint path:** a chain of data relationships from source to sink; not every stitched dependence chain forms a single execution path.

A tool may construct a data path from source to sink without accurately solving path conditions. If two branches are mutually exclusive, raw dataflow relations can still produce **false positives**.

### Example of Mutually Exclusive Branches

```java
static String onlySafe(boolean useFallback, String raw) {
    if (useFallback) {
        return "fixed";
    }
    if (raw == null) {
        return "missing";
    }
    return raw;
}
```

On every normally completing path, the result of `onlySafe` is non-null. A context-insensitive or path-insensitive analyzer can lose the invariant and mark `MAYBE_NULL`. If a trace claims “returns null from `onlySafe`” when no matching execution path exists, it fabricates **false evidence**.

**Communication rule:** clearly distinguish “possible flow under abstraction” from “feasible execution path confirmed by constraints”; do not advertise an abstract trace as a real runtime test case.

## 16. Path Conditions Are the Missing Piece in Many NPE Messages

Consider:

```java
static int readLength(String value, boolean enabled) {
    if (!enabled) {
        return 0;
    }
    return value.length();
}
```

Failing condition:

\[
PC_{\mathrm{error}} =
    (\mathrm{enabled}=\mathrm{true})
    \land
    (\mathrm{value}=\mathrm{null})
\]

Good trace:

```text
1. Branch enabled == true is taken.
2. Value "value" may be null.
3. Call value.length() on that receiver.
```

If the tool only knows `value` may be null without proving the `enabled` branch is feasible together with null state, the message can say:

```text
Possible null dereference when enabled is true; verify whether callers
can pass value == null in this case.
```

Conversely, if a caller passes `(null, true)`, there is a concrete runtime counterexample. A message should leverage **the exact level of evidence** the rule actually has.

## 17. Path Feasibility: When a Trace Looks Plausible Yet Cannot Happen

```java
static int guarded(String value) {
    if (value == null) {
        return 0;
    }
    return value.length();
}
```

If a trace reports:

```text
1. value == null
2. takes branch "value != null"
3. value.length() throws NPE
```

then the constraints contradict. Under the single-threaded/unreassigned local parameter model here:

\[
(value=null)\land(value\neq null)=\mathrm{UNSAT}
\]

That trace is not feasible runtime evidence. Rule authors should:

1. Check CFG and phi/join points.
2. Keep true/false branch states separate when the rule needs them.
3. Never connect a source on branch A to a sink only reachable on branch B without checking compatibility.
4. When using symbolic execution/solvers, clearly state **SAT, UNSAT, or UNKNOWN** and corresponding assumptions.

**UNKNOWN is not SAT.** Solver timeouts, missing models, or insufficient conditions do not permit writing “exploitation proven.”

## 18. Interprocedural Traces Must Connect Caller and Callee Properly

```java
static String identity(String input) {
    return input;
}

static int caller(String raw) {
    String name = identity(raw);
    return name.length();
}
```

Trace:

```text
Caller: caller(raw) receives raw = NULL (possible)
Call:   identity(raw)
Callee: returns argument[0] unchanged
Return: name receives possible NULL
Sink:   name.length() dereferences name
```

If the analyzer only has the signature of `identity` without body or summary, it **must not** assert “identity always returns its input unchanged.” It may say “unknown library return may be null” if the model is conservative, but it must distinguish **model inference** from **observed body**.

### Presenting Method Transfers

Each call/return step should clearly indicate:

- Which receiver/arguments are passed.
- Which parameter receives the value.
- Which return value or heap effect comes back to the caller.
- Which dynamic targets were considered or remain unknown.

A pretty trace that omits this mapping information can hide **faulty summary** bugs.

## 19. Call Graphs Are Insufficient Under Dynamic Dispatch

```java
interface Lookup {
    String find(String key);
}

static int size(Lookup lookup, String key) {
    return lookup.find(key).length();
}
```

The true target of `lookup.find` depends on runtime type. If the analyzer has two implementations in scope:

```text
CachedLookup.find  -> NON_NULL
LegacyLookup.find  -> MAYBE_NULL
```

A path trace valid only for `LegacyLookup` should explicitly record the target assumption:

```text
Dynamic dispatch target: LegacyLookup.find(String)
Assumption: lookup may refer to LegacyLookup
```

If the classpath lacks implementations or runtime uses plugins/reflection, report **unknown targets/limited scope**. Do not pick a single target merely because it appeared first during analysis.

## 20. Heap and Aliases: Data Flow Does Not Only Go Through Local Variables

```java
final class Holder {
    String value;
}

static void reset(Holder holder) {
    holder.value = null;
}

static int length(Holder holder) {
    Holder alias = holder;
    reset(alias);
    return holder.value.length();
}
```

Path causing NPE:

```text
1. holder and alias point to the same heap object H.
2. reset(alias) assigns H.value := NULL.
3. Reading holder.value also reads H.value.
4. holder.value.length() dereferences NULL.
```

Showing only `holder.value.length()` makes it hard for readers to see why the checker thinks the field became null. Yet if the analyzer **did not prove aliasing**, it should not write “definitely same object”; it can show `may-alias` and corresponding confidence.

### Building Traces from Heap Effects

When using method summaries:

```text
reset(arg0):
  may-write field arg0.value := NULL
```

The trace can state “from summary of `reset`” rather than pretending to have inlined the full body. Recording summary provenance helps readers assess dependency impacts and false positives.

## 21. Resource Leak: Evidence Must Include Exit Paths

```java
static int readFirst(java.nio.file.Path path)
        throws java.io.IOException {
    java.io.InputStream in =
        java.nio.file.Files.newInputStream(path);
    return in.read();
}
```

A resource leak rule may report that the stream is not closed. The trace needs:

```text
1. Files.newInputStream(path) opens an InputStream.
2. Method retains ownership of the stream in variable "in".
3. in.read() is called.
4. Method exits without calling close on the normal path
   and without guaranteeing close on exceptional exits.
```

Exceptional paths are crucial: `in.read()` can throw `IOException`. Adding `in.close()` **only after** `read()` does not guarantee closing when reading fails.

### Appropriate Remediation

```java
static int readFirstSafely(java.nio.file.Path path)
        throws java.io.IOException {
    try (java.io.InputStream in =
             java.nio.file.Files.newInputStream(path)) {
        return in.read();
    }
}
```

Traces may have **multiple exit paths**. For a single diagnostic, pick a representative path, or clearly show multiple branches if the rule needs them; avoid merging steps from two incompatible paths into a fake “execution trace.”

## 22. Taint Analysis: Show Source, Propagation, and Sink Completely

```java
// Pseudocode tied to HTTP/JDBC frameworks, requiring appropriate dependencies.
String name = request.getParameter("name");
String sql = "SELECT id FROM users WHERE name = '" + name + "'";
statement.executeQuery(sql);
```

Weak message:

```text
SQL injection at line 20.
```

Evidence-rich message:

```text
Data from HTTP parameter "name" is concatenated into SQL text and then
passed to Statement.executeQuery. Embedding untrusted values into
query syntax may lead to SQL injection.

SOURCE: request.getParameter("name")
FLOW:   name -> sql concatenation
SINK:   statement.executeQuery(sql)
FIX:    Use PreparedStatement and bind parameters for data values.
```

**Untrusted input does not automatically equal an exploit.** Concluding security severity/reachability requires examining authentication, authorization, framework behavior, SQL APIs, and real-world conditions. Still, a properly modeled source→sink proof remains a useful triage signal.

### Parameter Binding Differs from String Escaping

```java
static void search(java.sql.Connection connection, String name)
        throws java.sql.SQLException {
    try (java.sql.PreparedStatement query =
            connection.prepareStatement(
                "SELECT id FROM users WHERE name = ?")) {
        query.setString(1, name);
        try (java.sql.ResultSet result = query.executeQuery()) {
            while (result.next()) {
                result.getLong(1);
            }
        }
    }
}
```

Fixing a query to be safe with **data values** does not prove proper authorization. An SQL injection rule message should not claim authorization policies were verified.

## 23. Do Not Confuse Sources, Sanitizers, and Validation

An analyzer may model:

```text
Untrusted source -> transformations -> sanitizer/guard -> sink
```

Yet “sanitize” is only meaningful **for a specific sink and context**:

- HTML encoding is not SQL parameter binding.
- URL encoding is not enough against SSRF or path traversal.
- `trim()` does not make an HTTP string trusted.
- A regex does not necessarily control all Unicode character classes or encoding variants.
- Input validated for format is not necessarily **authorized**.

Traces should record actual sanitizer events:

```text
Candidate sanitizer: allowListedOperation(input)
Verifier note: only values "read" and "summary" can pass normally
```

Without knowing the callee body or matching summary, do not label it “sanitized” as fact. A wrong sanitizer model can create **false negatives** worse than missing a line of explanatory text.

## 24. Which Facts Should Appear in a Trace?

| Fact | When to Show | Example |
| --- | --- | --- |
| Source | A suspicious value/state originates | HTTP parameter, nullable return |
| Assignment | Value moves across variables | `name = raw` |
| Branch | Branch determines sink reachability | `if (enabled)` |
| Call | Crosses a method boundary | `service.search(name)` |
| Return | Propagates value back to caller | `return repository.find(id)` |
| Heap write | Alias/field state is the cause | `box.value = null` |
| Exception edge | Bug depends on exceptional flow | `read()` throws |
| Sink | Property violation happens here | `name.length()`, `executeQuery` |
| Guard/sanitizer | A condition may remove risk | `name != null`, allowlist |
| Assumption | Incomplete types/targets/models | “receiver may target implementation X” |

Longer traces are not automatically more accurate. **Quality** comes from keeping **key state-changing steps**, dropping intermediate assignments that do not aid understanding, and never mixing mutually exclusive paths.

## 25. Path Ordering and Length: Two-Tier Presentation

In an IDE, provide:

**Short tier:**

```text
HTTP input "name" reaches SQL execution without parameter binding.
Source: Controller.java:34
Sink:   Repository.java:88
```

**Expanded tier:**

```text
1. Controller.java:34   getParameter("name") -> raw
2. Controller.java:35   service.search(raw)
3. Service.java:51      repository.findByName(raw)
4. Repository.java:86   sql = prefix + raw
5. Repository.java:88   executeQuery(sql)
```

File/line examples are illustrative, not results of an actual scan performed. Two-tier presentation lets the fixer quickly read **the core problem**, then open evidence if they need to check for false positives.

### Trace Condensation Criteria

Keep events that:

1. **Change the abstract property** of the value.
2. Cross important **method/context/heap boundaries**.
3. Select the **branch path** enabling sink reachability.
4. Explain the difference between safe code and dangerous code.

If the analyzer only has marked points without enough facts to build an execution sequence, use **“data-flow path”** rather than claiming “runtime steps definitely execute in this order.”

## 26. Designing Messages for Users at Different Experience Levels

A useful message should be readable without learning full analyzer jargon, yet offer deep technical details for investigators.

Example:

```text
Short title:
  Possible method call on a null value

Main message:
  The result of Map.get(id) may be null when the key is absent, yet
  code calls .trim() without checking.

Technical detail:
  Abstract nullness at sink: MAYBE_NULL
  Propagation: Map.get -> local name -> invokevirtual String.trim
  Guard: none on reported path
  Scope: configured Java source + resolved classpath

Suggested action:
  Handle the missing-key case per contract before calling .trim().
```

Technical details should not drop terms like “lattice join” unless the finding actually proves them relevant. A plain-language message **does not mean trading away accuracy**.

## 27. Separating Message Templates from Sensitive Data

An engine should store **templates** and **arguments**:

```text
Template:
  "Value {valueName} from {producer} may be null before {sink}."

Arguments:
  valueName = "name"
  producer  = "Map.get(id)"
  sink      = "name.trim()"
```

Benefits:

- Localization is possible while keeping rule IDs stable.
- IDEs can render symbol names as code.
- Message templates can be tested independently.
- Avoids uncontrolled string concatenation when building reports.

### Avoiding Exposing Secrets or User Data

If a trace contains input literals, URIs, SQL fragments, or paths that may hold credentials/PII, the tool should **mask/redact** per policy rather than dumping everything onto dashboards.

For example, do not print:

```text
Password value: real-user-secret
Authorization: Bearer <real-token>
```

Replace with a property description:

```text
Untrusted HTTP header value (redacted) reaches logging sink.
```

Traces still need enough details to verify data paths, but **should not require placing sensitive production data into reports**.

## 28. Designing Fix Hints: There Is Not Always One Quick Fix

With nullness, several choices can all be syntactically valid yet have different contracts:

```java
String name = repository.find(id);
int length = name.length();
```

Handling options:

1. Return a default result when not found.
2. Throw a business exception if not found is an error.
3. Change the API to return `Optional<String>` to express optionality explicitly.
4. Add a guard or check before dereferencing.
5. Fix the value source if an “always present” contract was verified yet the implementation is wrong.

A diagnostic should say:

```text
Handle the missing value before dereferencing according to the API contract.
```

rather than always demanding:

```text
Replace null with "".
```

The second suggestion can introduce a new business logic bug. **Rules report technical properties; behavioral decisions must follow system requirements.**

### Auto-Fixes Have Higher Requirements Than Messages

Any tool-proposed auto-fix must:

- Preserve intended semantics under the contract in applicable conditions.
- Not alter side effects, exception behavior, or ownership unexpectedly.
- Avoid duplicate edits when multiple findings overlap.
- Withstand formatting/code changes and match AST/ranges.
- Have tests for both applicable and non-applicable cases.

If the tool cannot guarantee these conditions, provide only **fix guidance**, not an automatic patch.

## 29. Tools Can Show Evidence Without a Single “Standard Trace”

Some analyzers produce:

- **Control-flow traces** along CFG edges.
- **Data-flow traces** along dependence graphs.
- **Call traces** across caller/callee.
- **Counterexamples** from symbolic execution.
- **Explanations** via abstract-state joins.
- **Resource state transitions** such as OPEN → ESCAPED/CLOSED.

Do not force every tool into one “runtime path” format when evidence types differ. For example, a taint engine may know **data reaches sink** without claiming it found a concrete SQL-injection input; a symbolic execution engine may yield a SAT path constraint under its model yet still require framework and environment verification.

**An evidence-kind field** should be part of the report:

```text
evidenceKind:
  dataflow | controlflow | symbolic-counterexample |
  abstract-state | rule-pattern | contract-violation
```

This is a suggested list for designing internal schemas, not an official enum of a specific reporting standard.

## 30. Normalizing Reports to Integrate IDE, Build, and CI

A conceptual record:

```json
{
  "tool": "ExampleAnalyzer",
  "toolVersion": "example-version",
  "ruleId": "EXAMPLE_NULL_001",
  "message": "Value name may be null before name.trim().",
  "severity": "warning",
  "confidence": "possible",
  "primary": {
    "file": "src/main/java/demo/Service.java",
    "line": 42,
    "column": 12,
    "symbol": "name.trim()"
  },
  "related": [
    {
      "file": "src/main/java/demo/Service.java",
      "line": 40,
      "kind": "nullable-producer"
    }
  ],
  "trace": [
    { "step": 1, "kind": "source", "value": "Map.get(id)" },
    { "step": 2, "kind": "assignment", "value": "name" },
    { "step": 3, "kind": "sink", "value": "name.trim()" }
  ],
  "status": "needs-triage"
}
```

**Note:** this is an **illustrative internal JSON schema**, not an actual report and **not the official SARIF structure**. Tool name, rule ID, locations, and confidence are dummy data for design illustration.

### Fields That Must Not Be Lost During Normalization

| Field | Why Needed |
| --- | --- |
| Original tool/rule ID | Opens documentation, suppressions, and matching bug patterns |
| Source commit/module | Knows which code the report refers to |
| JDK/classpath/analysis scope | Traces type resolution limitations |
| Primary location | Navigates to the fix site |
| Related locations | Explains origins and state transitions |
| Evidence kind/trace | Evaluates bug mechanism, false positives |
| Separate severity/confidence | Avoids conflating impact with certainty |
| Raw report reference | Avoids losing information through converters |
| Analyzer completion status | Distinguishes no findings from unexecuted scans |

A common schema facilitates data exchange, yet **does not by itself verify traces are right**. Mapping tool-specific outputs requires dedicated adapter tests.

## 31. SARIF: Expressing Locations and Code Flows in Tool Reports

**SARIF (Static Analysis Results Interchange Format)** is a standardized JSON format for static analysis results. Common concepts include:

- `runs`: groups results and metadata of an analysis run.
- `tool.driver` and `rules`: tool and rule metadata.
- `results`: findings.
- `ruleId` and `message`: rule identifier and diagnostic message.
- `locations`: primary/result locations.
- `relatedLocations`: additional relevant locations.
- `codeFlows` and `threadFlows`: sequences of flow-related locations when the tool has appropriate evidence.

Not every analyzer emits SARIF, and converters may not retain full trace/bytecode provenance. **SARIF itself does not prove a flow is feasible**, does not replace rule tests, and does not automatically deduplicate results sharing a root cause.

### Practical Lesson

When writing adapters, do not fabricate `codeFlows` “just to fill the field” if the source tool only emits a single location. Likewise, do not drop related locations when converting a report into a single warning, because source/sink/guard are precisely what help triage engineers spot false positives.

## 32. Standalone Java Lab: Diagnostics, Data Paths, and Fix Contracts

Create `DiagnosticEvidenceLab.java`. The following example **runs standalone on JDK 11+**; it contains one method intentionally carrying an NPE risk and one fixed according to the contract “missing key → length 0”:

```java
import java.util.HashMap;
import java.util.Map;

public final class DiagnosticEvidenceLab {
    private DiagnosticEvidenceLab() {}

    // Source of nullable value in this example: Map.get may return null.
    static String lookup(Map<String, String> labels, String key) {
        return labels.get(key);
    }

    // Rule target: dereferencing a possibly null result.
    static int unsafeLength(
            Map<String, String> labels,
            String key,
            boolean enabled) {
        if (!enabled) {
            return -1;
        }
        String value = lookup(labels, key);
        return value.trim().length();
    }

    // Fix per example contract: missing key -> 0.
    static int safeLength(
            Map<String, String> labels,
            String key,
            boolean enabled) {
        if (!enabled) {
            return -1;
        }
        String value = lookup(labels, key);
        if (value == null) {
            return 0;
        }
        return value.trim().length();
    }

    public static void main(String[] args) {
        Map<String, String> labels = new HashMap<>();
        labels.put("ok", " hello ");

        System.out.println(safeLength(labels, "ok", true));
        System.out.println(safeLength(labels, "missing", true));
        System.out.println(unsafeLength(labels, "missing", false));

        try {
            unsafeLength(labels, "missing", true);
        } catch (NullPointerException ex) {
            System.out.println("NPE reproduced");
        }
    }
}
```

Compile/run commands for learners to execute:

```bash
javac DiagnosticEvidenceLab.java
java DiagnosticEvidenceLab
```

Expected output:

```text
5
0
-1
NPE reproduced
```

**No claim is made that these commands were executed while authoring this text.** This is an example for learners to compile and observe; static analyzer results still depend on ruleset, tool/version, and configuration.

### Analyzing Failing Path Conditions

`unsafeLength(labels, "missing", true)`:

1. `enabled == true`, so it does not `return -1`.
2. `lookup(labels, "missing")` calls `Map.get` and returns null because the key does not exist.
3. `value == null`.
4. `value.trim()` throws NPE.

Non-failing path:

`unsafeLength(labels, "missing", false)` returns `-1` before calling `lookup`. An analyzer that merges branches may still flag the method as “possible NPE,” yet a trace attached to the **`enabled=false` branch** would be wrong.

### Choosing Primary/Related Locations

```text
Primary:
  unsafeLength -> value.trim()

Related:
  unsafeLength -> String value = lookup(labels, key)
  lookup       -> return labels.get(key)
  unsafeLength -> branch enabled == true

Evidence:
  Map.get may return null for missing key
  null value reaches String.trim()
```

The main message should mention **that `Map.get`’s result may be null**, not say “key is definitely null.” Nor should the rule force users to alter `lookup` if the API intentionally distinguishes missing keys via null.

## 33. Writing JUnit Tests to Verify Behavior, Without Confusing Them with Rule Tests

JUnit Jupiter example requires matching dependencies and test runner in the project:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.Map;
import org.junit.jupiter.api.Test;

final class DiagnosticEvidenceLabTest {
    @Test
    void existingKeyWorks() {
        assertEquals(5,
            DiagnosticEvidenceLab.safeLength(
                Map.of("ok", " hello "), "ok", true));
    }

    @Test
    void missingKeyHasSafeFallback() {
        assertEquals(0,
            DiagnosticEvidenceLab.safeLength(
                Map.of("ok", " hello "), "missing", true));
    }

    @Test
    void disabledBranchSkipsRiskyLookup() {
        assertEquals(-1,
            DiagnosticEvidenceLab.unsafeLength(
                Map.of(), "missing", false));
    }

    @Test
    void unsafeBranchHasRuntimeCounterexample() {
        assertThrows(NullPointerException.class,
            () -> DiagnosticEvidenceLab.unsafeLength(
                Map.of(), "missing", true));
    }
}
```

These tests verify **runtime behavior**, not that a checker emits warnings. To test the **rule**, you must also run the analyzer on matching code fixtures and assert **rule ID, location, message, trace, and silence on safe cases**.

After removing buggy methods from production code, a test expecting NPE on the old method can be kept in **rule fixtures** to test the detector, but should not be kept as a behavioral contract for the fixed method. Clearly separate **product tests** from **analyzer tests**.

## 34. Golden Tests for Messages and Source Ranges

A **golden test** compares analyzer output against verified expected results.

Suppose we have a fixture:

```java
final class BadExample {
    static int value(String input) {
        return input.length();
    }
}
```

If the method input lacks a non-null contract, a checker may report a possible dereference. However, **not every analyzer treats unannotated parameters as nullable**. Golden fixtures need **clear nullness convention configuration**, or use a reliably nullable source such as `Map.get` to avoid ambiguous defaults.

Conceptual expectation example:

```text
ruleId: EXAMPLE_NULL_001
primarySymbol: "value.length()"
messageContains: "may be null"
relatedKinds: ["nullable-producer", "dereference"]
codeFlowRequired: true
```

This is not the syntax of a specific test framework; it illustrates **what must be checked**, beyond just “there is 1 warning.”

### Two Snapshot Modes

1. **Exact snapshot:** matches exact message, range, and trace. Useful for catching unintended UI/report changes, but brittle when formatting/line numbers shift.
2. **Semantic assertions:** checks rule ID, symbol/sink, source→sink relation, path condition, and scope. Usually more durable across presentation changes.

A good test suite can use both: semantic assertions as the core, and targeted snapshots where formatting is an interface contract.

## 35. Negative Tests: What Must the Rule Not Report?

If you only test buggy cases:

```java
String value = map.get(key);
return value.length();
```

a rule can trivially be implemented crudely as “report every `Map.get`.” Add safe cases:

```java
String value = map.get(key);
if (value == null) {
    return 0;
}
return value.length();
```

And a case without dereferencing:

```java
return map.get(key); // Does not itself cause NPE here.
```

**Negative tests** should not merely expect “0 warnings overall,” but check that **the rule under test does not report** on the verified-safe snippet. If the fixture triggers other rules, keep each rule’s results separate.

### Branches to Cover

| Case | What to Verify |
| --- | --- |
| Caller passes null to dereference branch | Reports and traces the right condition |
| Caller passes null but early return branch triggers | Does not construct a bogus trace |
| Guard checking a local variable | Recognizes the safe path |
| Guard checking a mutable shared field | Does not assume field stays unchanged when mutation is possible |
| Method returns nullable | Tracks return across caller |
| Method returns non-null per body | Does not blindly warn just because method is named “find” |
| Missing classpath/callee | Records unknown, does not assert unseen body |
| Two call sites with different inputs | Does not merge contexts into a wrong trace without explanation |

## 36. Path-Trace Tests: Every Link Must Be Verified

For a taint rule, a test should verify:

```text
Expected source: request.getParameter("name")
Expected propagation:
  local raw -> service argument -> repository query builder
Expected sink: executeQuery(sql)
Expected ordering/relationship:
  source precedes sink on reported flow
Expected message:
  untrusted data may influence SQL text
```

Another test must **not report** when the same source is passed to `PreparedStatement.setString` as a data value in a parameterized query, if the rule only checks SQL injection via SQL text concatenation.

Do not merely verify that the trace contains the right file names:

```text
Controller.java
Service.java
Repository.java
```

because a trace can pass through those exact three files while **tracking the wrong variable**, linking a source from request A to a sink from request B, or merging two infeasible branches.

## 37. Using Mutation Testing to Detect Insensitive Messages/Traces

**Mutation testing** for a rule can change a small detail of the program and expect findings to update reasonably:

| Mutation | Nullness/Taint Rule Expectation |
| --- | --- |
| Add guard `if (value == null) return;` | Nullness warning disappears when guard dominates sink |
| Move guard after dereference | Warning remains |
| Change `return null` to `return "ok"` | Dependent call may become non-null |
| Change parameterized SQL to concatenation | Taint rule may emit a new warning |
| Rename variable only | Rule still detects issue; message/ranges update |
| Add comment before sink | Rule still detects issue; line location updates |
| Change caller passing non-null literal to null | Context-specific nullness path changes |
| Add method writing field via alias | Heap-aware trace must update |

If the rule does not change output when a pivotal condition is modified, check whether the engine tracks data/paths or only matches syntax. If the rule emits an extra finding when a comment changes, check source mapping and fingerprints.

## 38. Determinism, Trace Ranking, and Length Limits

One bug may have multiple paths:

```text
Source A ----\
              -> Service -> Sink
Source B ----/
```

If the analyzer displays a random path on each run, reviewers struggle to compare and snapshots get noisy. A rule/report layer can:

- Prefer short, relevant, and easily verifiable traces.
- Sort stably by source/sink and symbols.
- Limit displayed traces while preserving metadata on remaining trace count.
- Never drop **source or sink** just to shorten.
- Link back to the full raw report if available.

**The shortest trace is not necessarily the most valuable trace.** In security, a path from a public HTTP entry point to a sink may matter far more than one from a test helper. Rank by **verified semantics and risk**, not just length.

### When Resource-Constrained

If the analyzer times out or traces are truncated by budget:

```text
Evidence incomplete: analysis budget exhausted.
Partial path: Controller -> Service -> [unknown callee].
```

Do not fabricate a complete imaginary step sequence and present it as proven. **Analysis incomplete** must be distinguished from “no issues.”

## 39. Reducing False Positives via Evidence Quality, Not Just Post-Filtering

A diagnostic with clear source/sink yet an infeasible path condition **is not a good warning**. Strategies:

1. **Path feasibility:** check branch conditions when the rule requires them.
2. **Context sensitivity:** distinguish different callers passing different data.
3. **Heap/alias models:** link fields/collections to the right objects.
4. **Method summaries:** use proven return/side-effect contracts or appropriate conservative models.
5. **Framework models:** recognize entry points and sanitizers/sinks accurately for the version.
6. **Unknown handling:** do not treat unknown as definitely safe or definitely unsafe.
7. **Diagnostic ranking:** prioritize findings with strong evidence and high impact, while retaining uncertain findings per policy.

Higher precision carries analysis cost. Rule designers should measure **false-positive rate on a triaged fixture set**, runtime/CI latency, and false-negative cases. Do not arbitrarily cut warnings by **skipping complex paths** without reporting the coverage gap.

## 40. When to Report One Finding vs. Split Them?

A single code point can contain multiple violations:

```java
statement.executeQuery(prefix + request.getParameter("q").trim());
```

There may be:

- NPE if `getParameter("q")` returns null and `.trim()` is called.
- SQL injection if untrusted data enters SQL text.

Two rules share the **same location or same source**, yet have distinct properties, impacts, and fixes. Do not merge them into a vague “unsafe input” message.

On the other hand, a single root cause affecting multiple callers with NPE can be **linked** under one work item while preserving individual findings or at least key traces. Do not build one giant message bundling every violation just to shrink the displayed issue count.

### Reasonable Triage Rules

| Relationship | Presentation |
| --- | --- |
| Two detectors report the same root cause and sink | Can group into an issue, preserving each rule’s provenance |
| One source causes errors across multiple callers | Link traces, clearly indicating differing reachability |
| One line has both NPE and SQL injection | Two separate findings or two separate sub-issues |
| One report imported twice | Deduplicate technical duplicates, keep raw report |
| Same message text but different paths | Do not auto-dedup based solely on text |

## 41. Aligning IDE, Build, and CI So Diagnostics Do Not Drift

A finding shown in the IDE can differ from CI results because:

- IDE scans unsaved/uncompiled edits; CI scans pushed commits.
- JDK, classpath, module path, or generated code differs.
- Checker/plugin/rule versions differ.
- IDE runs incremental analysis; CI runs a full scan.
- A source annotation is understood by the IDE, while a bytecode analyzer lacks corresponding metadata.
- CI applies a different baseline/suppression or quality profile.

### Metadata Needed Alongside Reports

```text
Git commit:
Module / source set:
JDK / language or bytecode target:
Analyzer / plugin version:
Ruleset / enabled checks:
Classpath / module path assumptions:
Generated code present:
Scan scope / exclusions:
Analysis complete / partial / failed:
```

Do not describe “CI is clean” simply because total findings equal 0 if the scan did not finish or missed modules. A diagnostic is only trustworthy when **inputs and analysis status** are recorded as well.

## 42. Metrics for Measuring Diagnostic Quality

Finding counts alone do not evaluate a rule. Trackable metrics include:

| Metric | Question |
| --- | --- |
| True-positive rate on triaged sample | How many findings are accurate per published criteria? |
| False-positive rate on triaged sample | How many warnings lack a valid error path? |
| Location accuracy | Does the primary range point to the right expression/sink? |
| Trace validity | Are source→sink/call/branch steps verified? |
| Actionability | Can the recipient identify the root cause and how to handle it? |
| Time to triage | How long does it take to decide true/false/unknown? |
| Fix success and regression | After fixing, do rules/tests yield the right results? |
| Noise from duplicates | How many records represent the exact same issue? |
| Scan completion/coverage | Actual coverage of the ruleset? |
| Message stability | Do minor refactors alter output unreasonably? |

### Do Not Conflate Metrics

A rule with few warnings may suffer from **false negatives**. A rule with long traces may still have **infeasible paths**. A rule with accurate locations yet the message “Security issue” lacks actionability. When optimizing, measure **the exact property being improved** with a labeled dataset, recording unknowns separately.

## 43. Review Checklist Before Releasing a Rule

| Question | Passes When |
| --- | --- |
| Rule spec clear? | Predicate, sources/sinks, domain, assumptions known |
| Rule ID stable? | Has identifier and docs/versioning |
| Message reflects certainty accurately? | Does not confuse possible with confirmed |
| Message actionable? | Includes value, operation, and consequence |
| Primary location sensible? | Highlights the right sink/expression |
| Related locations helpful? | Shows source, propagation, guard, or effect |
| Trace consistent? | Never combines contradictory branches |
| Call trace accurate? | Argument/return mapping and dynamic targets |
| Alias/heap respected? | Does not invent same-object relations without basis |
| Unknown/timeout clear? | Does not report full paths when models are missing |
| Fix hints safe? | Does not pick behavior outside contract |
| No secrets exposed? | Sensitive values appropriately redacted |
| Positive tests exist? | Emits warnings on verified buggy code |
| Negative tests exist? | Silent on similar-looking safe cases |
| Location/trace tests exist? | Checks both messages and evidence paths |
| CI/source mapping exists? | Records commit, tool version, and scan status |
| Rollback plan exists? | Can handle noisy rules without hiding other bugs |

This checklist is an educational framework, not a claim that a specific tool satisfies every item by default.

## 44. Scenario Exercises

### Exercise A — Rewriting an Overly Vague Message

Initial finding:

```text
Bad pointer at Example.java:25.
```

Code snippet:

```java
String label = labels.get(key);
return label.length();
```

Create a message following the template: **target – source – sink – condition – consequence – action**. Choose a primary location, one related location, and a remediation hint that does not impose business logic.

### Exercise B — Two Dereferences on the Same Line

```java
return user.getProfile().getName().trim();
```

Suppose `user` and the result of `getProfile()` have different nullness. Do the following:

1. List the receivers that can cause NPE.
2. Choose separate ranges for each warning.
3. Explain why underlining the entire line is insufficient.
4. Write messages distinguishing `user == null`, `profile == null`, and `name == null`.

### Exercise C — Infeasible Branch Path

For `guarded(value)` in Section 17, a checker reports the trace “value null → value non-null branch → dereference.” Write the path condition, conclude SAT/UNSAT, and describe a test ensuring the rule **does not report** this case.

### Exercise D — Interprocedural Call Trace

`Service.normalize` calls `Repository.findName`, whose result may be null, then `Controller.render` calls `trim`. Design a trace with **call, return, local assignment, and sink**; specify when the trace must note “unknown callee body.”

### Exercise E — Taint HTTP → SQL

From request `q` to `Statement.executeQuery` across three layers:

1. Choose the primary location.
2. Choose the source location and propagation points.
3. Write a message that avoids claiming an exploit is proven.
4. Write a positive test for SQL concatenation and a negative test for `PreparedStatement` value binding.
5. State why SQL parameterization does not solve authorization.

### Exercise F — Resource Leak

A method opens an `InputStream`, calls `read()`, and returns the result. Design two traces: one normal path and one `IOException` path. Which location should be primary? When should allocation be included as a related location?

### Exercise G — Heap Alias

With `Holder` in Section 20, draw heap object H and the two references `holder`/`alias`. Write a 4-step trace and a negative test where the two references point to two distinct objects.

### Exercise H — Designing a Golden Test

Create a fixture for a possible NPE rule containing:

- Hypothetical Rule ID.
- Primary method/symbol and source range.
- Expected message fragments.
- Related location/source.
- Path condition.
- Guarded negative fixture.

Explain which test checks **right message** and which checks **right semantics**. Why is asserting only “one warning” insufficient?

### Exercise I — Report Conversion

A bytecode analyzer only has method signatures and bytecode offsets, without source lines. Convert it into an IDE report **without fabricating fake line numbers**; document limitations and data for user traceability.

### Exercise J — False Positive from Context Sensitivity

Two callers call `identity(String)` with different arguments; caller A always passes non-null, yet the checker merges returns into `MAYBE_NULL`. Do the following:

1. Analyze why a coarse summary causes a warning.
2. Craft an honest message if the path is unproven.
3. Propose positive/negative tests for the two contexts.
4. State how to improve the summary/rule to eliminate the false positive.

### Exercise K — Security and Confidence

A report says `"SQL injection confirmed"` yet the tool only has a taint path without solving path feasibility. Rewrite the severity/confidence/evidence fields and explain what additional evidence is needed to use the word `confirmed`.

### Exercise L — Checking After Refactoring

A developer adds 40 lines of comments before a sink; scanner output shifts line numbers while the root cause stays identical. Explain how to test messages/locations after refactoring and why line numbers should not be the sole fingerprint.

## 45. Common Misconceptions

1. **“A rule emitting the right warning is done.”** Message, location, and evidence still determine fixability.
2. **“Just printing `possible NPE` is enough.”** Users need the value, origin, and dereference.
3. **“Primary location must always be the source.”** For many rules, the sink is the convenient place to start fixing.
4. **“Underlining the whole method is fine.”** It loses the specific expression.
5. **“Bytecode analyzers always know source columns.”** Metadata may be absent or imprecise.
6. **“A data-flow graph path is definitely a feasible execution path.”** Path conditions may contradict.
7. **“Solver returning UNKNOWN means there is a real bug.”** UNKNOWN is not SAT.
8. **“Same file and line means just one bug.”** NPE and SQL injection can be independent.
9. **“Messages should sound definite so users pay attention.”** Claims beyond evidence destroy trust.
10. **“HIGH severity means definite evidence.”** Impact and confidence are distinct.
11. **“An unknown call is treated as a sanitizer.”** Without body/model, do not assume safety.
12. **“The longer the trace, the better.”** Redundant steps can obscure root causes.
13. **“One source/sink pair suffices to describe every security finding.”** Context, sanitizers, and conditions must be examined.
14. **“Location tests are unnecessary.”** Findings pointing to wrong lines prevent fixes.
15. **“A failing runtime test proves the rule ran.”** Those are two distinct kinds of testing.
16. **“Testing only buggy cases is enough.”** Negative tests are needed to prevent overly broad checkers.
17. **“Snapshot output is semantic proof.”** Snapshots can stay stable even when traces are wrong.
18. **“Fix every null with an empty string.”** Business contracts may require exceptions or `Optional`.
19. **“Analyzer reports contain no sensitive info.”** Literals/traces may hold secrets.
20. **“SARIF proves the results.”** It is a representation format, not engine verification.
21. **“A scan that timed out with no findings means clean code.”** Scans must complete and cover the right scope.
22. **“Messages using `confirmed` are always better.”** Only use it when model/evidence suffice.
23. **“Any old warning shifting after refactor is a new issue.”** Line/location shifts do not change root cause.
24. **“Same rule ID across versions shares identical semantics.”** Check version/config and checker changes.
25. **“Any finding can be auto-fixed.”** Auto-fixes must prove they do not break behavior.

## 46. End-of-Lesson Self-Check Questions

1. What components besides message text make up a diagnostic?
2. Why write the rule specification before polishing message wording?
3. What facts should a good NPE message state?
4. Distinguish severity, confidence, priority, and exploitability.
5. What two goals do primary and related locations serve?
6. When is source position in bytecode insufficient to determine a column?
7. Why might a generated source location not be where the user should edit?
8. How does a file-list trace differ from a causal-event trace?
9. Distinguish a data dependence path from a feasible runtime path.
10. With `if (value == null) return;`, why is a null→dereference trace after the guard invalid under simple conditions?
11. What do solver outputs `UNSAT`, `SAT`, and `UNKNOWN` mean within a model?
12. How does dynamic dispatch complicate call-trace verification?
13. Why must alias/heap writes appear in certain NPE traces?
14. How do resource leaks require exceptional-exit evidence?
15. In SQL taint, how must sources, sanitizers, and sinks be distinguished?
16. Why does a regex or `trim()` not automatically make HTTP input safe for every sink?
17. How do message templates and message arguments support internationalization?
18. How do you avoid exposing sensitive data when showing path evidence?
19. When should only fix guidance be given instead of an auto-fix?
20. Why should fake `codeFlows` not be fabricated in reports when the underlying tool only provides one location?
21. How do runtime unit tests differ from analyzer golden tests?
22. How do negative tests help reduce false positives?
23. How should golden tests verify locations/traces beyond rule IDs?
24. When should a finding carry multiple related locations?
25. Why should NPE and SQL injection not be deduplicated even on the same source line?
26. What must be recorded to compare IDE and CI regarding a finding?
27. Which metrics reflect actionability beyond warning counts?
28. How should a rule with a neat trace yet contradictory path constraints be evaluated?
29. When should `analysis incomplete` be displayed instead of a full path?
30. After upgrading an analyzer, which tests protect diagnostic quality?

**Key takeaway:** Designing a Java static analysis rule does not stop at computing an abstract state and printing “warning.” A trustworthy diagnostic must **report the right property and right certainty level**, **point its primary location to the problematic operation**, **pinpoint sources/conditions in related locations**, and **produce consistent traces along CFG, data flow, calls, heap/aliases, or exception flow**. Every conclusion must rest on real evidence; when models/classpath are missing or a solver returns unknown, disclose limitations instead of fabricating counterexamples. Rule testing must cover **positive warnings, negative cases, locations, wording, trace feasibility, and post-fix regressions**, then verify reports from IDE to CI. **A good diagnostic does not merely say “something might be wrong,” it helps developers understand “what can go wrong, why, where, and how to verify/fix it.”**
