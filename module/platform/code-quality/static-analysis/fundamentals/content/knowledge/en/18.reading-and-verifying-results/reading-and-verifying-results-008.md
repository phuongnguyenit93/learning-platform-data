# Choosing Between Fixing Root Causes, Tuning Models, or Evidence-Backed Exceptions

A Java static analysis warning does not tell the development team on its own whether to **fix the code**, **fix how the tool understands the code**, or **accept a justified exception**. All three choices may reduce the dashboard warning count equally, yet their impacts on **correctness**, **analysis trustworthiness**, and **future bug detection** are vastly different.

This lesson belongs to the **Reading and Verifying Results** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module. The module studies static analysis of source code and bytecode, control/data flow, abstract interpretation, bug and security detection rules, and identifying false positives in IDEs, builds, and CI. Therefore, the decision on how to handle a finding must rest on **Java semantics, API contracts, feasible paths, model limitations**, and verifiable evidence—not merely on severity or the fact that the tool labeled it “bug”.

**Learning objectives:** after this lesson, you will be able to classify a finding as a confirmed defect, unverified risk, evidence-backed false positive, or convention/design warning; choose among **fix root cause**, **improve model**, and **narrow exception/suppression**; document reproducible reasoning; protect detection capability in CI; and avoid “turning reports green” by masking real bugs.

## 1. Three Handling Options Have Different Meanings

| Option | Where Does the Change Happen? | When Appropriate? | Risk If Chosen Wrongly |
| --- | --- | --- | --- |
| **Fix root cause** | Application code, API contract, runtime config, or architecture | Real bug/risky behavior needing elimination | Patching symptoms, breaking contracts, or adding insufficient guards |
| **Improve analysis model** | Analyzer config, entrypoints, framework/library summaries, type/nullness/taint contracts, scan scope | Tool **misunderstands or misses** real behavior, lowering accuracy | Making false claims about framework or data, causing **false negatives** |
| **Evidence-backed exception** | Narrowly scoped suppression/baseline/waiver for one finding or rule | Unactionable finding, proved false positive, or owner-accepted risk | Masking future bugs, leaving non-expiring waivers, eroding coverage |

These three directions are not always mutually exclusive. You can **fix a real bug** while also **improving summaries** so the analyzer understands a new API; or **temporarily waive** a known risk with an expiration while awaiting a fix. Still, an exception is a **governance decision**, not proof of safe behavior.

**Guiding principle:** the decision must answer: *What is actually wrong—the program, the tool's model, or the assumptions/standard used for evaluation?*

## 2. Start with a Precise Statement of the Warning

Before picking a response, read the finding in terms of the **property** the rule is checking.

Example:

```text
Rule category: Possible null dereference
Location: CustomerService.displayName(...)
Message: The receiver may be null before calling length()
Path: request -> service -> repository -> String.length()
Confidence: potential / requires review
```

This is an **illustrative report sample**, not the log of a specific engine. It states a possibility that **the receiver may be null** in the model. It neither proves every request throws NPE nor proves the application violates its contract.

An initial investigation profile should include:

- **Rule and property kind:** nullness, resource, taint/security, arithmetic, concurrency, style, or metric.
- **Location:** file path, method/class, line, code/commit revision, and matching bytecode.
- **Source and use site:** which assignment/input (*source*) leads to the dangerous operation (*sink*) or dereference?
- **Path:** branch conditions, interprocedural calls, exception edges, aliases, field/array accesses.
- **Analysis assumptions:** annotations, entrypoints, classpath, framework bindings, dependency versions, timeouts.
- **Conclusion strength:** syntactic pattern, may-bug, SAT witness, proof within model, or replayed behavior.
- **Contract:** which inputs are allowed, which states are guaranteed, which exceptions are acceptable.

The more clearly conditions are recorded, the easier it becomes to separate **real bugs** from **model imprecision**.

## 3. Classify by Evidence, Not Only by Severity

A useful question is “**If the tool is right, what happens?**”, followed immediately by: “**Which conditions must hold for it to happen?**”

| Status | Meaning | Next Action |
| --- | --- | --- |
| **Confirmed defect** | Property/contract-violating path is well-grounded or reproduced | Prioritize fixing root cause and add regression tests |
| **Potential defect** | Model has an unverified error path | Trace branches, entrypoints, data, and contracts |
| **Evidence-backed false positive** | Reported path proved infeasible or out of scope/spec | Improve model/rule; if impossible yet, narrowly suppress with evidence |
| **Unknown/inconclusive** | Missing source, model, budget, or inconclusive replay | Keep unverified; gather evidence, do not assume safe |
| **Valid style/design finding** | Accurate per convention/threshold, not necessarily a runtime bug | Fix style/refactor if worthwhile or waive per policy |
| **Accepted risk** | Risk is real, yet accepted conditionally by the organization | Record owner, mitigations, review date, and explicit scope |

**Severity** is impact if the bug occurs; **confidence** is evidence certainty; **priority** is prioritization in project context. A SQL injection finding may have high impact while its source–sink path remains unverified; a variable-naming finding may have very high certainty yet low runtime impact.

Never equate “not reproduced yet” with false positive. Bugs depending on concurrency, configuration, or rare inputs can be very hard to reproduce. Conversely, not every bug requires a JUnit test if a **sufficiently strong semantic and contract proof** exists within that scope.

## 4. Decision Tree: Fix, Improve Model, or Exception?

```mermaid
flowchart TD
    A["Receive finding and read rule/trace"] --> B{"Property and scope clear?"}
    B -->|No| C["Gather info, keep status unknown"]
    B -->|Yes| D{"Violating path feasible and breaks contract?"}
    D -->|Yes| E["Fix root cause + regression test"]
    D -->|Unknown| F["Check CFG, aliases, entrypoints, tests, model"]
    F --> D
    D -->|No| G{"Caused by imprecise model/rule?"}
    G -->|Yes| H["Tune model, verify on positive/negative cases"]
    G -->|No or cannot change model yet| I{"Evidence and exception policy exist?"}
    I -->|Yes| J["Narrow suppression/waiver with owner and review trigger"]
    I -->|No| C
    H --> K["Re-run scan and verify warning behavior"]
    E --> K
    J --> K
```

This flowchart is a **decision heuristic**, not an algorithm capable of deciding every finding automatically. For example, a real bug might coincide with a **wrong analyzer summary**, requiring both an implementation fix and a model upgrade. And a finding that “does not violate the contract” should not automatically be ignored if the API contract itself is a security flaw.

A very practical sanity check: **After this change, what actually became safer?** If only the warning count dropped while dangerous behavior remains, this was not a root-cause fix.

## 5. Option 1 — Fix Root Cause: Change Dangerous Behavior

Consider a method receiving a name from a source that may return null:

```java
static int displayWidth(String displayName) {
    return displayName.length();
}
```

If the contract permits `displayName == null` and defines default display width as 0, `displayWidth(null)` throws `NullPointerException` and is a **correctness bug**.

Fix according to contract:

```java
static int displayWidth(String displayName) {
    return displayName == null ? 0 : displayName.length();
}
```

Another case: if the API **does not accept null**, a truer contract fix might be:

```java
static int displayWidth(String displayName) {
    Objects.requireNonNull(displayName, "displayName");
    return displayName.length();
}
```

This code deliberately throws NPE at the guard when a caller violates the precondition. It **does not** turn null into valid input; rather, it moves failure to an explicit point and makes the normal path after the guard safe.

### Fixing Root Cause Requires Knowing Ownership

If a repository's contract promises non-null yet occasionally returns `null` due to a mapping bug, sprinkling `if (value == null) return ""` across every caller can **mask the broken contract**. The real fix may be fixing the repository, fixing the mapping, or changing the API to return `Optional` when absence is valid.

There is no universal quick fix for every NPE: you must know **whether null is valid**, whether fault belongs to caller or callee, and what behavior is expected when data is missing.

### Root-Cause Fix Example for a Resource Leak

```java
static String firstLine(Path path) throws IOException {
    BufferedReader reader = Files.newBufferedReader(path);
    return reader.readLine();
}
```

If the method owns `BufferedReader` and must close it, calling `reader.close()` after `return` is unreachable, and putting `close()` after `readLine()` without handling exceptions still leaks when reading fails.

Fix per resource-ownership contract:

```java
static String firstLine(Path path) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(path)) {
        return reader.readLine();
    }
}
```

`try-with-resources` closes the resource on scope exit, including exception paths, per the `AutoCloseable` contract. This is a **resource-management fix**, not a rule suppression.

**Example note:** `Files`, `Path`, `BufferedReader`, and `IOException` belong to Java standard libraries needing imports; the snippet illustrates core logic rather than a full Java file with all imports.

## 6. Verifying a Bug Fix on Both Error and Valid Paths

A fix must not only clear the warning, it must **preserve right behavior**.

JUnit 5 unit test example for the `displayWidth(null) == 0` contract:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class DisplayWidthTest {
    @Test
    void nullNameUsesZeroWidth() {
        assertEquals(0, DisplayNames.displayWidth(null));
    }

    @Test
    void ordinaryNameKeepsLength() {
        assertEquals(3, DisplayNames.displayWidth("Lan"));
    }
}
```

Assume `DisplayNames.displayWidth` is the production method containing the fix. The tests above confirm **two specific cases**, not all possible inputs. If the bug involves SQL, filesystems, or frameworks, integration tests are needed to verify logic works **where runtime actually invokes it**.

After fixing:
1. Verify **old failing inputs** no longer violate the contract.
2. Verify **valid paths** still behave as before.
3. Verify **no new bugs** were introduced (overflow, swallowed exceptions, lost resources, wrong semantics).
4. Re-run the analyzer with identical rules/config and save the warning diff.
5. Attach tests or proof arguments to the triage report.

Never fix by **swallowing all exceptions**:

```java
try {
    return dangerousOperation();
} catch (Exception ignored) {
    return null;
}
```

Unless the contract allows swallowing exceptions, this may simply **transform the failure**, turning a visible exception into null data flowing further downstream. It is not a reliable root-cause fix.

## 7. Option 2 — Improve the Model: The Flaw Is in How the Tool Understands Java

Sometimes code obeys its contract yet the analyzer warns falsely because of **lost information**. Example:

```java
static int width(String text) {
    Objects.requireNonNull(text, "text");
    return text.length();
}
```

On the **normal return** path from `Objects.requireNonNull(text)`, `text` is non-null. An analyzer unaware of `Objects.requireNonNull`'s postcondition may still treat `text` as `MAYBE_NULL` and warn at `length()`.

If the tool supports **library summaries/models**, the right fix is describing it accurately:

```text
Objects.requireNonNull(x):

Normal return:
    x != null
    result == x

Exceptional exit:
    if x == null, throws NullPointerException

Side effects:
    no mutation of x or its object by this operation
```

This is a **conceptual summary**, not valid configuration syntax for any specific SAST engine. Do not edit source code to add a redundant `if (text == null)` just to silence a warning **when the guard is already sufficient and the reported path is infeasible**.

### Models Must Hold Across All Call Sites

A new summary must not merely make this single warning disappear. Test at least:
- **Safe case:** `Objects.requireNonNull(x)` before `x.length()`.
- **Dangerous case:** dereferencing `x.length()` **before** the guard when `x` may be null.
- **Exception case:** caller catching `NullPointerException` from the guard if permitted by contract.
- **Alias/reassignment case:** is the receiver reassigned or a field mutated after the guard before dereference?

If the model marks `NON_NULL` on **every** variable named `text`, or forgets the exceptional edge, it can introduce **false negatives** elsewhere. Improving a model means **increasing soundness/accuracy**, not just clearing red squiggles on one line.

## 8. Common Types of Model Discrepancies

| Analysis Component | Missing/Wrong Example | Symptom | Model Fix Direction |
| --- | --- | --- | --- |
| **Entrypoint/call graph** | Unaware of Spring controllers, listeners, schedulers | Misses paths or misjudges reachability | Declare roots/extension points, verify routes and callbacks |
| **Nullness/API contract** | Unaware `requireNonNull` returns non-null | Possible NPE after valid guard | Add accurate normal/exception summary |
| **Taint source** | `request.getParameter` not marked untrusted | Fails to report data reaching SQL sink | Add source model and propagation |
| **Taint sink/sanitizer** | Treats any method named `execute` as SQL sink | False warnings on unrelated APIs or wrong sanitizer assessment | Use resolved signatures and concrete API contracts |
| **Heap/alias** | Fails to link two references to same object | Loses field write–read flow, misses taint | Improve points-to and effect summaries |
| **Field sensitivity** | Conflates `rawInput` with `safeSql` | Safe SQL treated as tainted | Track fields separately where supported |
| **Path/flow sensitivity** | Merges infeasible branches | Spurious NPE/out-of-range warnings | Retain path constraints or refine states |
| **Framework lifecycle** | Assumes validation annotations run everywhere | Tool misses real null/invalid inputs | Model where validation actually triggers |
| **Numeric semantics** | Uses mathematical integers for Java `int` | Misses overflow or yields bogus witnesses | Accurate Java bit-vector/numeric semantics |
| **Concurrency** | Assumes no other thread modifies fields | Misses data races or infers stale states | Model shared state, synchronization, happens-before |

**Distinguish model bugs from inherent analyzer limits.** An engine might **not support** deep path sensitivity, yet lacking that capability does not mean every warning across merged branches is false. Unless you can prove a warning spurious, its status remains **unverified**, not grounds for blanket suppression.

## 9. Typical Case: Caller Precondition vs. Method-Local State

Consider this helper:

```java
static int at(int[] array, int index) {
    return array[index];
}
```

Analyzing each method in isolation, with unconstrained parameters, may report `NullPointerException` or `ArrayIndexOutOfBoundsException`. Yet a guarded caller exists:

```java
static int safeAt(int[] array, int index) {
    if (array == null || index < 0 || index >= array.length) {
        return -1;
    }
    return at(array, index);
}
```

Along the call from `safeAt`, `array != null` and `0 <= index < array.length`. Therefore, if **this is the sole caller within a proved closed-world scope**, access failures via `at` are infeasible from that root.

There are three decision paths depending on scope:

1. **Fix root cause:** if `at` is a public API callable by external clients and the contract requires self-checking inputs, add guards or clarify the contract.
2. **Tune model:** if the tool failed to propagate caller constraints or missed helper preconditions, enable interprocedural analysis/contract summaries if supported.
3. **Narrow exception:** if the analyzer cannot be improved and `at` is proved to be called only through guards within a **specific closed-world application**, record a waiver for that exact finding with evidence of roots, call graph, and conditions.

**Crucial point:** a method unsafe on arbitrary inputs **does not become safe as a general-purpose API** simply because one specific application currently guards its calls. Never carry closed-world conclusions into an open-world library unchecked.

## 10. Tuning Models Does Not Mean Over-Strong Declarations

A wrong “fix” for spurious nullness warnings:

```text
Assume all values returned by Repository.findName(...) are NON_NULL.
```

If the repository can return `null` when data is absent, that assumption is **unsound** relative to real semantics, causing the analyzer to miss genuine NPEs at callers.

Better practice:
- Read Javadoc/interface contracts and real implementations.
- Confirm normal/exception paths and absent-data cases.
- If no valid value exists, consider changing the API to return `Optional<String>` or defining nullness explicitly.
- Mark `NON_NULL` only with evidence from implementation, guards, or enforced contracts.
- Test the model on both **not-found** and **found** inputs.

Annotations like `@NonNull`, `@NotNull`, or framework validations carry meaning **dependent on libraries, tools, and call paths**. Never add annotations solely to lower warning counts if the implementation does not uphold the guarantee.

### Model Edits Need Negative and Positive Tests

A `sanitize(x)` model claimed to strip taint should be tested with:
- **Suspicious inputs:** does the sanitizer truly protect the exact sink/encoding?
- **Valid inputs:** does the sanitizer avoid corrupting legitimate data?
- **Other contexts:** HTML-safe output is not automatically SQL-safe.
- **Overloads/versions:** do all modeled signatures uphold the same contract?

A rule emitting fewer warnings after adding a sanitizer **is insufficient proof** that the model is accurate.

## 11. Security Example: Fix SQL Injection, Do Not Suppress the Sink

Consider JDBC query code:

```java
void findUser(HttpServletRequest request, Connection connection)
        throws SQLException {
    String name = request.getParameter("name");
    String sql = "SELECT id FROM users WHERE name = '" + name + "'";

    try (Statement statement = connection.createStatement();
         ResultSet rows = statement.executeQuery(sql)) {
        // Process results...
    }
}
```

If the request supplies `name` and the query executes as above, untrusted data is concatenated directly into SQL syntax. This is a **well-grounded security risk**; do not suppress it simply because the endpoint currently checks authentication. Authenticating the caller does not turn arbitrary input into safe SQL text.

**Root-cause fix** using value parameterization:

```java
void findUser(HttpServletRequest request, Connection connection)
        throws SQLException {
    String name = request.getParameter("name");
    String sql = "SELECT id FROM users WHERE name = ?";

    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setString(1, name);
        try (ResultSet rows = statement.executeQuery()) {
            // Process results...
        }
    }
}
```

`HttpServletRequest` and `Connection` require appropriate dependencies/imports; the example focuses on how data enters SQL. `PreparedStatement` with placeholders is the right mechanism for **values** when used properly, though not a mechanism allowing direct parameterization of arbitrary table/column names.

### When Should You Fix the Model Instead of Editing SQL?

Consider:

```java
String sql = "SELECT COUNT(*) FROM users";
try (Statement statement = connection.createStatement();
     ResultSet rows = statement.executeQuery(sql)) {
    // ...
}
```

If the tool warns of SQL injection **solely because it sees `executeQuery`**, with no untrusted source or data path, the problem may lie in an **overly broad rule** or lack of taint tracking. The right improvement is distinguishing fixed SQL literals from input-concatenated SQL via symbol/data-flow tracking, rather than forcing rewrites of a query that has no injection path within the evaluated scope.

Before concluding false positive, still verify `sql` is not overwritten via aliases/calls, does not come from attacker-modifiable config, and the call targets the expected API.

## 12. Option 3 — Evidence-Backed Exceptions Are Managed Decisions

**Suppression** instructs a tool **not to report** one or more findings within a defined scope. It can take the form of:
- Inline annotations or comments when supported by the tool.
- Configuration excluding a rule on specific files/methods/paths.
- Baselines for pre-existing findings.
- Waivers in an alert management system, retaining the finding yet marking it **accepted exception**.

**Suppression neither fixes code nor fixes models.** If a real NPE or SQL injection exists, runtime behavior remains identical after suppression.

An evidence-backed exception should answer:

| Field | What to Record |
| --- | --- |
| **Finding ID/rule** | Exact rule and detection site, preferring stable fingerprints |
| **Reason** | False positive, intentional style exception, or accepted risk |
| **Evidence** | Guard, invariant, call graph, test, API contract, sample input, or proof |
| **Scope** | Single line/method/finding; why it does not apply elsewhere |
| **Owner** | Individual/team responsible for periodic re-check |
| **Applicable versions** | Commit, Java/analyzer version, framework/config |
| **Expiration/review trigger** | Review date, contract change, model change, dependency or entrypoint change |
| **Fallback/mitigation plan** | Bug/model fix plan, covering tests, or compensating controls |

Never use the label “false positive” just because “we aren't prioritizing a fix”. If a risk is **real yet accepted**, record it explicitly as **risk acceptance**, with impact and compensating controls; never falsely state the analyzer erred.

## 13. Narrow Exceptions Are Better Than Disabling Rules Globally

Suppose an analyzer warns on a self-assignment that the team intentionally retains in generated code:

```java
generatedField = generatedField;
```

A self-assignment rule may be syntactically accurate, yet auto-generated code is not manually edited or requires special compatibility. Once the organization confirms keeping it is appropriate, you can apply an exception **scoped specifically to that generated-code set** along with generator version and rationale.

**Never** disable the rule across all modules just because one generated file has an exception. Broad disabling can hide dangerous self-assignments in constructors:

```java
final class User {
    private String name;

    User(String name) {
        name = name; // Parameter assigns to itself; field stays null
    }
}
```

This is a classic bug; the right fix is `this.name = name`. Disabling the rule project-wide throws away a valuable signal.

### Conceptual Configuration Suppression Example

```text
Waiver:
  rule: SELF_ASSIGNMENT
  match: generated/schemas/**, specific tool finding fingerprint
  reason: generated code, source generator tracked separately
  evidence: generator version and source template reviewed
  owner: platform-team
  review: when generator version changes
```

This is **policy pseudocode**, not a valid config file for every tool. Suppression syntax, fingerprint support, and granularity depend on the plugin/analyzer in use.

**Rule:** when unable to fix immediately, hide the **smallest** scope for the **shortest** time possible, preserving detection on new code.

## 14. Risks of Suppressing via Annotations/Comments

Some tools support `@SuppressWarnings`-style annotations or specialized comments. However, **key names and suppression effects depend on the tool**; the Java compiler does not understand every PMD, SpotBugs, Error Prone, or SAST rule ID identically.

For instance, Java's `@SuppressWarnings("unchecked")` applies to the compiler's corresponding unchecked warning:

```java
@SuppressWarnings("unchecked")
static <T> T unsafeCast(Object value) {
    return (T) value;
}
```

The annotation merely **silences the matching warning**; it **does not verify** the cast is safe at runtime. If `value` has the wrong runtime type, `ClassCastException` can still occur where the compiler inserts casts or when the value is used at the target type.

Therefore, never reason: “There is a `@SuppressWarnings`, so the code is proved correct.” When suppression is necessary:
1. Scope it to the **narrowest level** supported by the tool.
2. Explain why the code satisfies the contract or why the risk is accepted.
3. Have appropriate tests or verification for the suspect branch.
4. Avoid suppressing **all warnings** on a class/package when only one call has an exception.
5. Re-review when changing types, generics, dependencies, or APIs.

### Do Not Suppress a Security Finding Just Because “No Exploit Was Seen”

A sensitive point such as a SQL sink or request-derived file path may have an exploit route hard to test in staging. Failing to craft a working payload **is insufficient** to conclude false positive. Gather evidence on **source–sink, runtime validation, permissions, paths, API contracts**, and models before silencing warnings.

## 15. Baselines Differ from Justified Suppressions

A **baseline** records findings **already present** at a point in time so CI can focus on newly introduced issues. It does not state that old findings are false positives, security-accepted, or fixed.

Distinctions:

| Mechanism | Meaning | Common Abuse |
| --- | --- | --- |
| **Baseline** | “This issue existed before the new quality gate took effect.” | Treating legacy backlog as safe or unowned |
| **Suppression** | “Do not report this finding in the specified scope.” | Broadly hiding useful rules without justification |
| **False-positive disposition** | “Proved finding does not correspond to a bug in this scope.” | Applying label merely when reproduction hasn't succeeded |
| **Risk acceptance** | “Risk is real; organization accepts it under controls.” | Using as a permanent substitute for root-cause fixes |
| **Model correction** | “Fix assumptions/summaries so analysis matches real semantics.” | Relaxing assumptions too aggressively, causing false negatives |

A CI pipeline can both use a baseline to manage legacy debt and require triage ownership on every new finding. Even so, **severe security warnings in a baseline** still need a dedicated risk-handling process; a baseline must not become a permanent “trash bin”.

## 16. Reading Nullness Warnings: Three Different Decisions

Consider:

```java
static int readLength(String name) {
    return name.length();
}
```

### Case A — API Accepts Null

The contract says `null` is valid and returns `0`. This is a **bug** if `name.length()` throws NPE. Fix the code to return `0` on null, adding null/non-null tests.

### Case B — API Requires Non-Null, Yet Callers Violate It

If callers can pass null despite the contract forbidding it, **fix the callers** or enforce the precondition at the boundary; do not treat changing the callee's return arbitrarily as the standard fix. The analyzer may be right to warn at callers.

### Case C — API Is Only Called After Validation, Yet the Analyzer Misses It

If every reachable path in the application scope passes through `Objects.requireNonNull` with no aliasing/reassignment, a tool lacking precondition propagation or caller context may warn of a **false positive for that workload**. Improve the guard/entrypoint model or contract; use narrow suppression only if the model cannot be fixed and scope is proved.

**The exact same line `name.length()` can lead to three different valid decisions.** Hence a warning's title alone is **never enough** to choose an action.

## 17. Reading Resource Warnings: Ownership and Exception Branches

Example:

```java
static String load(Path path) throws IOException {
    BufferedReader reader = Files.newBufferedReader(path);
    return reader.readLine();
}
```

If the resource is created here and ownership is not transferred to the caller, `reader` must be closed. This is a candidate for a **root-cause fix** with `try-with-resources`.

Yet suppose a function returns a resource:

```java
static InputStream openForCaller(Path path) throws IOException {
    return Files.newInputStream(path);
}
```

If the **API contract** explicitly states the caller owns the returned stream and must close it, not closing inside `openForCaller` is **intentional**: closing before returning would break the API. An analyzer lacking **ownership transfer** modeling may emit a spurious resource leak warning.

Decisions may be:
- **Fix code:** when the method genuinely owns the resource and forgot to close it.
- **Fix model:** when the contract transfers ownership yet the tool misunderstands transfers.
- **Narrow exception:** when ownership modeling is unsupported and ownership evidence is clear.

**Never “fix a leak warning” by blindly closing before returning**: that causes “stream closed” errors at callers. Valid evidence must evaluate **ownership**, not merely the presence or absence of `close` at a single spot.

## 18. Reading Arithmetic Warnings and Branch Conditions

```java
static int costPerItem(int total, int items) {
    if (items <= 0) {
        throw new IllegalArgumentException("items must be positive");
    }
    return total / items;
}
```

On paths reaching the division, `items > 0`, so there is no `ArithmeticException` from a zero divisor. If an analyzer still reports “possible divide by zero” on this line, inspect **branch conditions and the `int` model** before editing code.

If the guard is missing:

```java
static int costPerItem(int total, int items) {
    return total / items;
}
```

and the API allows callers to pass 0, that is a **bug/contract violation** requiring a root-cause fix.

Note also that Java `int` has 32-bit signed overflow, and operations can differ from mathematical integers. For example, `Integer.MIN_VALUE / -1` evaluates to `Integer.MIN_VALUE` in Java rather than throwing an integer overflow error. A model using unbounded math incompatible with Java semantics may misjudge overflow; the fix is **tuning the arithmetic model**, not adding unfounded guards.

## 19. When “No Warnings” Is Not a Safety Signal

A change causing a warning to vanish can have four reasons:

1. **Bug was fixed**: the violated property no longer occurs.
2. **Model became more accurate**: an infeasible path was rightly pruned.
3. **Rule was suppressed/disabled**: hidden from output while behavior stays unchanged.
4. **Analysis scope narrowed wrongly**: files/modules/entrypoints dropped from scan.

Among the four, only the first two can represent desired improvements; the third requires an evidence-backed decision, while the fourth risks **false negatives**.

When warning counts drop sharply, check:
- Did analyzer or Java version change?
- Did classpath, generated code, bytecode artifacts, or source roots change?
- Are entrypoints, callbacks, reflection, and framework models still intact?
- Is the rule still enabled, or did severity and suppressions/baselines change?
- Were timeouts, path-depth, loop-unrolling, or memory budgets reduced?
- Are **known** buggy cases still detected by the analyzer in test suites?

This is why **regression tests for analyzer/rule models** are just as important as application regression tests.

## 20. Code Fixes, Model Fixes, and Exceptions Require Different Tests

| Handling Path | Minimum Evidence Needed | Post-Change Verification |
| --- | --- | --- |
| **Root-cause fix** | Contract, error path, test or proof argument | Bug gone, valid paths preserved, scan introduces no new issues |
| **Model improvement** | True API/framework semantics and why old model failed | Positive cases still detected; valid negative cases silent; no coverage loss |
| **Evidence-backed exception** | Why finding needs no fix, scope/owner/review trigger | Suppression affects only target finding; rule still works elsewhere |
| **Temporary risk acceptance** | Known risk, impact, controls, approver | Tracked/review deadline; never mislabeled “fixed” |

A model change may need **negative tests**: e.g., safe code after `requireNonNull` stays silent. It also needs **positive tests**: dereferencing before the guard still warns. Testing only negative cases lets a model that accidentally disabled all nullness checks slip through.

A suppression should have a **scope smoke test**: the rule still catches a similar bug in another file outside the exception.

## 21. An Auditable Triage Decision Record Template

```text
Finding:
  id: EXAMPLE-JAVA-NULL-017
  source: src/main/java/.../CustomerService.java
  rule: possible-null-dereference
  analyzer_version: <record actual version>
  commit: <record commit hash>

Claim:
  Receiver name may be null at name.length()

Scope and assumptions:
  Entry points: HTTP handlers registered in selected profile
  Java/framework versions: <record actual versions>
  Contract: name is required for normal processing
  Model limitation: analyzer did not propagate requireNonNull guarantee

Evidence:
  Before use: Objects.requireNonNull(name)
  CFG: exceptional branch exits before name.length()
  No later assignment to name
  Reproducer: test null -> throws at guard; nonnull -> returns length

Decision:
  MODEL_CORRECTION (preferred)
  Change summary for Objects.requireNonNull normal/exception paths
  Add regression examples for safe and unsafe null dereference

Owner:
  code-quality-team

Verification:
  Safe sample no longer warns
  Unsafe sample still warns
  Same modules/entrypoints scanned

If model cannot be changed:
  Narrow waiver for exact finding, with review trigger/version
```

This is a **record template**, not a mandatory format for any specific tool. Never copy “Evidence” lines as facts for an unchecked project. Placeholders must be filled with real data before marking results verified.

A good report lets another reviewer reproduce the decision: **which code, which rule, which assumptions, which evidence, and what changed**.

## 22. Distinguishing a Valid Exception from Hiding Bugs

**Signs of a trustworthy exception:**
- Has **proof or tests** directly tied to the finding, not just “no bug seen”.
- Scope attached to one rule and a stable location.
- Has owner, rationale, and re-review trigger.
- Does not mask similar unverified cases.
- Model fix or root-cause fix was considered before suppressing.
- CI still detects new bugs under the same rule.

**Warning signs to watch out for:**
- “Suppress because CI must be green.”
- “It's a false positive because current tests pass.”
- “All system outputs are validated” without pointing to the actual validation path.
- “This class only runs internally” while public APIs/plugins can invoke it.
- “It has `@NotNull` so it can't be null” even though the annotation is unenforced/unverified.
- “Used a sanitizer” yet the sanitizer does not fit the sink context.
- Disabling an entire rule or dropping an entire module from scanning over one warning.

Unfounded exceptions can make quality metrics **look better** while stripping the system of protection.

## 23. A Real Bug Can Coexist with a Wrong Model

Not every case has a single choice.

Example:
1. A repository API **can actually return null**, yet a `@NonNull` annotation falsely promises non-null.
2. Callers dereference the result unguarded.
3. The analyzer **trusts the annotation** and stays silent.

Here:
- **Application code has a bug** if callers can encounter null without handling it.
- **Wrong contract/annotation** must be fixed to reflect behavior or the implementation fixed to keep the non-null promise.
- **Analyzer model** should verify implementation consistency if capable; turning off caller checks would make things worse.

Good handling typically combines **fixing contract and code**, then checking whether the analyzer detects the previous error case. Even a good model may not prove everything about frameworks or native code; record remaining limitations clearly.

### “Fixing the Warning” Is Not “Fixing the Cause”

```java
@SuppressWarnings("null")
String name = repository.load();
return name.length();
```

This is merely an example of the **suppression idea**: the key `"null"` may mean nothing to the active analyzer. Even if accepted by the tool, it never changes `name` when the repository returns `null`. If the bug is real, suppression does not make it vanish.

Conversely, blindly adding `Objects.requireNonNull(name)` does not ensure right business behavior either if the API was supposed to **handle** missing data gracefully.

## 24. Choosing Policy Across IDE, Build, and CI

A layered workflow handles warnings at the right moment:

| Layer | Goal | Applying the Three Options |
| --- | --- | --- |
| **IDE** | Fast feedback where code is written | Read rules, inspect flows, fix obvious bugs; report missing models if IDE misreads annotations |
| **Build** | Enforce technical contracts and stable rules | Fail high-confidence violations; never warp code to please a buggy rule |
| **CI/SAST** | Track cross-module, dependencies, taint, and new findings | Triage by risk/confidence; fix root causes; update models with regression tests; owned waivers |
| **Security review** | Assess consequences across source–sink, privileges, deployment | Never suppress high risks just for lack of exploit replay; require evidence or authorized risk acceptance |
| **Tech debt review** | Assess smells/style/metrics and legacy backlog | Refactor by change rate and value; never mark baseline items “fixed” |

Java tools like PMD, SpotBugs, Error Prone, and specialized SAST engines have **different rule definitions, configs, models, and suppressions**. Keep **principles and criteria** consistent, then adapt to the exact syntax/capabilities of the active tool; do not assume one annotation works identically across all engines.

### Risk-Based Quality Gates

A sensible policy might be:
- **Verified critical bugs:** block release until fixed or formally risk-accepted.
- **New high-impact unverified warnings:** require evidence-backed review, never assume false positive.
- **Proved false positives:** prefer fixing model/rule; if impossible, use evidence-backed suppression.
- **Legacy warnings in baseline:** keep records and remediation plans; never confuse with resolved.
- **Style/smell/metrics:** decide gates on maintainability value and team policy, distinct from runtime bugs.

**Never use “zero warnings” as the sole definition of quality.** A pipeline can reach zero findings by disabling all rules, catching zero bugs afterward.

## 25. Decision Practice: Three Comprehensive Scenarios

### Scenario 1: Real Bug in Java Code

```java
static int average(int total, int count) {
    return total / count;
}
```

The contract allows `count == 0` and specifies throwing `IllegalArgumentException` with a clear message. Actual code throws `ArithmeticException` on division by zero.

**Decision:** fix root cause with a `count == 0` guard before division, then test zero and valid paths. **Do not** suppress the divide-by-zero rule. This is not an arbitrary exception swap; it satisfies the **stated contract**.

### Scenario 2: Missing Nullness Model

```java
static int countLetters(String text) {
    Objects.requireNonNull(text, "text");
    return text.length();
}
```

The tool warns at `length()` because it ignores `requireNonNull`'s normal postcondition, even though the method never reassigns `text`.

**Decision:** once confirmed, improve the summary/contract in the analyzer. For null input, NPE still happens **at the guard**; the right conclusion is **no null-receiver NPE occurs on line `length()` along paths reaching it**, not “the method never throws NPE”.

### Scenario 3: Justified Style Exception

Schema-generated code must preserve field names to stay compatible with a legacy protocol. The team's naming convention rule flags violations, yet renaming inside generated code cannot be applied directly and would break binding.

**Decision:** prefer fixing the generator/mapping if feasible; otherwise apply a narrow exception for that specific **generated code**, recording generator version, owner, and review trigger. Do not disable the naming rule for ordinary application code.

### Decision Comparison Table

| Scenario | Where Is the Issue? | Primary Option | Success Sign |
| --- | --- | --- | --- |
| Division by 0 breaks contract | Runtime behavior | Fix code | Right guard, contract tests pass, related warning resolved |
| Right guard, tool misses it | Analyzer model | Tune model | Safe cases stop warning, unguarded cases still warn |
| Protocol names in generated code | Valid convention exception | Narrow waiver or fix generator | Compatibility kept, regular code still linted |

## 26. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| “If the tool warns, the code is definitely wrong.” | Warning may be risk, heuristic, or approximation; check evidence and contracts. |
| “Tests pass means warning is false positive.” | Tests cover finite inputs/environments; may miss the error path. |
| “Suppressing means fixed.” | Changes reporting only, not runtime behavior. |
| “Every false positive requires editing source.” | When code is right and model is wrong, fixing the model is usually better. |
| “Tuning models to emit fewer warnings is always good.” | Overly aggressive models can mask real bugs, causing false negatives. |
| “A non-null annotation is absolute proof.” | Depends on implementation, tool, and runtime/framework. |
| “No reproduced exploit means the security warning is wrong.” | May simply lack the right input, environment, or privileges to reproduce. |
| “One waiver can stay forever without harm.” | Code, dependencies, frameworks, and contracts evolve; waivers need re-review. |
| “Old warnings in a baseline are resolved.” | Baselines only classify by timestamp; they do not remove risk. |
| “Lower total warnings after a fix is enough.” | Must preserve detection coverage, tests, and unshrunk scan scope. |
| “Adding guards everywhere is always a good fix.” | Can hide root causes, break contracts, or introduce new bugs. |
| “If the model can't be fixed, suppress everything.” | Keep unknown status, minimize exception scope, and prioritize by risk. |

## 27. Self-Check Exercises

**Exercise 1 — Choosing Action by Contract**

```java
static int size(String value) {
    return value.length();
}
```

The contract states `null` is valid and must return 0. The analyzer reports possible NPE. Choose one of the three main options and explain.

**Exercise 2 — Wrong Model After Guard**

```java
static int size(String value) {
    Objects.requireNonNull(value);
    return value.length();
}
```

The analyzer warns at `length()` because it misses `requireNonNull`. Give one safe test and one dangerous test to verify the updated model.

**Exercise 3 — Resource Ownership Transfer**

An `open()` method returns an `InputStream` that callers must close, yet the tool warns of a leak because no `close()` appears in `open()`. Should you fix the code by closing before `return`? Why?

**Exercise 4 — Naming Exception**

An auto-generated Java file has field names dictated by an external schema. The team wants to keep the naming rule for handwritten source. Propose a waiver scope and three metadata fields to store.

**Exercise 5 — SAT Is Not Runtime Conclusion**

A symbolic executor generates an input making path constraints reach division-by-zero and the solver returns SAT, with no replay yet. Can you mark “confirmed defect” immediately? What must be added?

**Exercise 6 — Severity and Confidence**

A scanner reports High-severity SQL injection merely upon seeing `Statement.executeQuery(sql)`. Inside the method, `sql` is a fixed literal unmodifiable along any modeled path. What decision fits if this proof holds? Why not rewrite with prepared statements unconditionally just to silence warnings?

**Exercise 7 — Broad Suppression Consequences**

A team disables the entire nullness rule over one spurious warning. What can happen when a real NPE appears later in another module? What is a better approach?

**Exercise 8 — Application vs. Library**

An array-access helper does not guard itself, yet every caller in the current application guards first; however, the helper lives in a public library. Can you use a “nobody calls it wrong” waiver for all clients?

**Exercise 9 — Verifying After Model Correction**

After adding a library summary, warning counts drop by 70%. Which checks help confirm the model improved rather than the analyzer dropping real bugs?

**Exercise 10 — Reading a Triage Record**

A finding is marked “false positive” with the sole reason “no errors seen in production for 6 months”. Do you agree? State what evidence is missing.

**Exercise 11 — Combining Two Fixes**

A repository has `@NonNull` yet contains a `return null` branch; callers use `result.length()` unguarded. The analyzer trusts the annotation and stays silent. What changes should be considered?

**Exercise 12 — Choosing Quality Gates**

CI shows 40 old naming warnings, 1 new SQL injection with a feasible source–sink trace, and 3 unknown nullness findings. Propose a handling order without conflating warning types.

### Suggested Answers

1. **Fix root cause**: handle `null` to return 0 and add both null/non-null tests. Since the contract permits null, suppressing is wrong.
2. Safe case: guard then dereference must not warn **at the dereference**. Dangerous case: `value.length()` **before the guard** with nullable input must still warn.
3. **No.** Closing before `return` breaks the contract of returning a usable stream. Improve ownership-transfer modeling; until supported, use a narrowly justified waiver.
4. Limit to generated-code files/blocks and the exact finding, keeping the rule active on ordinary code. Store reason, generator/schema version, owner, and review trigger.
5. **Not yet.** SAT is only a solver result under the model; verify Java semantics, path reachability, replay if possible, and compare against contracts to classify the bug.
6. If proved no taint path reaches the sink in scope, this is a **false positive from an overly broad rule**; fix the rule/model, then consider a narrow waiver if needed. Prepared statements help when binding value parameters, whereas rewriting fixed literals blindly fails to address the misbehaving rule.
7. Disabling the rule misses future real NPEs (**false negatives in reporting**). Fix the model or suppress solely the false finding, pairing with tests confirming the rule still fires elsewhere.
8. **No.** Closed-world guarantees for one application do not suffice for open-world public clients. Specify and enforce preconditions or keep the warning for the library.
9. Run positive/negative regression samples, check classpath/modules/roots/rule configs, path coverage, security source–sink paths, and model versions; reduced warning counts alone are insufficient.
10. **No.** Unobserved failures do not prove infeasibility. You need CFG paths, contracts, entrypoints, input constraints, aliases/callbacks, and relevant model or test evidence.
11. Fix **contract and implementation/callers** so behavior aligns; the analyzer should also check implementations against annotations rather than trusting wrong summaries unconditionally. Never just suppress.
12. Prioritize verifying/fixing the SQL injection with a feasible trace; classify and investigate the 3 unknown nullness findings by risk; place old naming warnings into a scheduled cleanup baseline without marking them fixed bugs.

**Key takeaway:** Decisions after a static analysis warning must rest on **semantics and evidence**. **Fix root causes** when the program violates contracts; **tune models** when the analyzer misunderstands or misses real behavior; **accept evidence-backed exceptions** when findings are inapplicable or risks are managed, with narrow scope, an owner, and a review trigger. More important than warning counts is that **real bugs are eliminated, models still catch similar bugs, and every exception is explainable and auditable** across IDE, build, and CI.
