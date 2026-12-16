# Difference Between False Positives and Project-Accepted True Violations

In a Java static analysis scan, two warnings may both be labeled **"Won't fix"** and both avoid failing CI, yet have completely different meanings:

- **False positive:** the tool asserts or suspects a violation, while evidence shows the **violation the rule aims to detect does not exist** within the defined scope and contract.
- **Accepted true positive / accepted violation:** the rule **accurately detected a violation**; the team knows about it and deliberately **permits it to remain** under a documented decision. Acceptance does not make a violation safe, does not make the rule wrong, and does not change program behavior.

This lesson belongs to the **False Positives and Negatives** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module. The topic connects directly to static analysis of Java source/bytecode, bug and security detection rules, interpreting control-flow/data-flow paths, identifying false positives, and governing analysis outputs in IDEs, builds, and CI.

**Learning objective:** you will learn to ask the right questions before closing a warning, separate **technical validity of a finding** from **project handling disposition**, verify real Java examples, classify exceptions, document risk acceptance responsibly, and avoid fabricating pretty quality metrics through mislabeling.

## 1. Two Independent Questions: "Is the Warning True?" and "What Do We Do?"

A common mistake is using a single label to answer two questions at once:

1. **Evaluating detection correctness:** under Java semantics, API contracts, and analysis scope, **does the violation described by the rule actually exist**?
2. **Handling decision:** will the team **fix immediately**, **schedule a fix**, **accept the risk**, **adjust the model**, or **grant an exception**?

For instance, if a method intentionally leaves a resource unclosed despite a contract requiring closure, a leak-detection rule may be **right**. The project may still allow it temporarily to preserve release compatibility; that changes the **disposition**, not the **truth** of the finding.

Conversely, a tool might warn that `String.length()` could dereference null, while every path to that statement passes a guard proving the receiver non-null. Here the problem lies in the **analyzer's assumptions or precision**. Instead of "accepting a bug," clarify that this is a **false positive at that location** once the conditions are verified.

| Evaluation Dimension | Question | Example Values |
| --- | --- | --- |
| **Technical validity** | Does the violation under the rule and contract exist? | Confirmed / False positive / Unknown |
| **Actual impact** | If real, what consequences can occur? | NPE, resource leak, SQL risk, naming deviation |
| **Scope** | Where does the conclusion apply? | Method, library API, deployment, profile, entrypoint |
| **Disposition** | How does the organization handle it? | Fix now / Fix later / Accept / Model correction / Suppress |
| **Evidence** | What supports the conclusion? | Trace, contract, CFG, test, proof, artifact/version |
| **Accountability** | Who is responsible for the decision? | Reviewer, owner, approver, review trigger/date |

**Core principle:** "False positive" assesses the **analysis result**; "Accepted" reflects a **governance/risk-scope decision**.

## 2. A Simple Matrix That Must Be Read Carefully

Suppose a rule aims to find **possible runtime bugs within a defined scope**. Define:

- **Real bug exists:** a valid execution path violates the property/contract.
- **Tool warns:** the analyzer emits a finding for that rule.

| Reality / Output | **Finding present** | **No finding** |
| --- | --- | --- |
| **Real violation exists** | **True positive (TP)**, whether fixed, unfixed, or accepted | **False negative (FN)** |
| **No real violation** | **False positive (FP)** | **True negative (TN)** |

**A project-accepted real violation** still belongs in the **TP** cell. The decision "Accepted" does not create a new cell in the detector's truth matrix. It is a **workflow tracking label** layered on top of a TP.

For example, a **naming convention** rule flags field `user_id` for violating the team's published `lowerCamelCase` standard. If the name truly breaks the rule, **the rule is right per policy**; the team might grant an exception because the field name must match an external protocol. That is a **valid style finding with an approved exception**, not a false positive for that style rule.

**Important condition:** true/false positive only makes sense once the **target property** is fixed. An operation with NPE risk differs from one guaranteed to throw NPE; "possibility" and "certainty" are different claims.

## 3. "Warning" Does Not Mean "Proven Bug"

Static analyzers can use:
- **Syntactic/AST patterns:** matching suspicious expressions or structures.
- **Type and symbol information:** knowing which Java methods/fields are invoked.
- **CFG and data-flow:** propagating nullness, value ranges, resource states.
- **Abstract interpretation:** retaining possibilities via abstract domains, usually **over-approximations**.
- **Symbolic execution:** using path constraints to search for candidate inputs.
- **Taint analysis:** tracing data from sources to sinks.

If a tool reports **possible NPE**, a `MAYBE_NULL` state may only mean the analyzer **could not rule out** null; it does not mean it found an input guaranteed to trigger NPE there. Before declaring TP or FP, read the **rule's claim strength**.

| Message | What Can Be Asserted? | What Cannot Yet Be Asserted? |
| --- | --- | --- |
| "`==` used on two `String` expressions" | Reference comparison exists, if type resolution is accurate | Developer definitely intended content comparison |
| "Receiver may be null" | Model permits null state at use site | An input actually triggers NPE at that site |
| "Source could reach SQL sink" | A source–sink path exists in the model | Path is feasible and SQL syntax is injectable at runtime |
| "Resource may not be closed" | Some path or ownership state is not proven closed | Callee truly owns the resource and must close it here |
| "Method length > threshold" | Measurement exceeds limit if tool counts accurately | Method contains a bug or must be refactored |

A finding can be **structurally accurate** yet **fail to prove the stronger conclusion** a reader reads into it. Do not call a rule a false positive merely for flagging a **suspicious pattern** without claiming certainty; read the **rule's own contract**.

## 4. Example A — False Positive for NPE After a Guard

Consider the Java method:

```java
import java.util.Objects;

final class Names {
    static int lengthOrFail(String name) {
        Objects.requireNonNull(name, "name");
        return name.length();
    }
}
```

Key semantics:

1. `Objects.requireNonNull(name)` **throws `NullPointerException`** when `name == null`.
2. If that method **returns normally**, `name != null`.
3. There is no reassignment of `name` between the guard and `name.length()`.
4. Therefore `name.length()` **cannot throw NPE due to a null receiver** on paths reaching that statement.

Suppose the analyzer lacks a postcondition model for `requireNonNull` and still warns:

```text
Possible null dereference at name.length()
```

Once the conditions above are verified, this is a **false positive at `length()`**. The right remediation is prioritizing **fixing the library summary/nullness model**, or applying an evidenced narrow suppression if the tool lacks model support.

**Do not say:** "This method can never throw NPE." If the caller passes `null`, NPE occurs **at the guard**, by fail-fast design. A warning about **method-wide NPE** could be true, whereas a warning specifically at `length()` is false.

### The Summary Model Must Be Accurate

```text
Objects.requireNonNull(x):
  if x == null:
      throw NullPointerException
  otherwise:
      return x; x is non-null on normal continuation
```

A summary stating merely "always returns non-null and never throws" would be **too strong**, risking hiding real exception paths. Fixing false positives must not create **false negatives**.

## 5. Example B — Real NPE Violation Permitted to Remain by Project Decision

Consider a hypothetical internal utility:

```java
final class DiagnosticFormatter {
    static int width(String label) {
        return label.length();
    }
}
```

Suppose the confirmed contract of this module states: `label == null` **is allowed** and the app must return width 0. In reality:

```java
DiagnosticFormatter.width(null);
// Throws NullPointerException.
```

This is a **reproducible contract violation**. If the team decides to keep the code for a short-term release due to compatibility constraints—with caller guards and a scheduled fix—the finding remains a **temporarily accepted true positive**.

A disposition might look like:

```text
Technical status: TRUE_POSITIVE / CONFIRMED
Disposition: ACCEPTED_TEMPORARILY
Reason: legacy diagnostic path; callers currently guard input
Known violation: direct call with null throws NPE contrary to API contract
Compensating control: validated callers in this deployment
Owner: diagnostics-team
Review trigger: next compatibility release or any new public caller
Expiry: explicitly recorded project date
```

These fields are an **illustrative template**, not confirmation of a real project. Saying "current callers have guards" **does not prove** the helper is safe if exported as a public API, called via reflection, or reused elsewhere.

### Why Can It Not Be Changed to False Positive?

- **Witness input:** `null`.
- **Actual behavior:** NPE.
- **Desired contract:** return 0.
- **Discrepancy:** clear, even if no customer has hit the bug yet.
- **Team decision:** do not fix right away; that decision alters none of the four lines of evidence above.

If a dashboard labels it false positive to clear the backlog, history falsely records that **the analyzer was wrong**. Future maintainers may assume the code is safe and skip edge tests.

## 6. Two Examples Sharing the Label "Suppressed" with Different Natures

Direct comparison:

| | **False positive** | **Accepted true positive** |
| --- | --- | --- |
| Illustrative code | `requireNonNull(x); x.length();` | `x.length();` when contract permits `null` |
| Warning text | "May NPE at `length()`" | "May NPE at `length()`" |
| Evidence | Guard blocks null before use site | `null` input causes NPE violating contract |
| Detection quality | Analyzer too coarse or lacks summary | Analyzer accurately flagged risk; verifiable |
| Violation exists at runtime? | No, **at the reported site** within proven scope | Yes, on contract-violating input |
| Why code is unchanged | Code already satisfies contract at that point | Prioritization / risk-acceptance decision |
| Proper technical label | `FALSE_POSITIVE` | `TRUE_POSITIVE` |
| Additional governance label | `MODEL_LIMITATION` / `WAIVED_FP` | `ACCEPTED_RISK` / `KNOWN_DEVIATION` |
| What must be reviewed | Model, callers, version, guard | Risk owner, expiry, input/caller changes, compensating controls |

**Suppression** is an action hiding/muting reports; it does not tell you which column in this table is true. Store **both verdict and disposition** even if a tool's UI provides only one status field.

## 7. SQL Example: Redundant Warning vs. Temporarily Accepted Real Risk

### 7.1. Fixed SQL Flagged by an Overly Broad Rule

```java
static long countUsers(Connection connection) throws SQLException {
    String sql = "SELECT COUNT(*) FROM users";

    try (Statement statement = connection.createStatement();
         ResultSet rows = statement.executeQuery(sql)) {
        rows.next();
        return rows.getLong(1);
    }
}
```

This JDBC example requires importing `java.sql.*`. `sql` is a fixed literal carrying no untrusted data. Assuming no other assignments/aliases in analyzed paths affect `sql`, there is **no SQL injection path through `executeQuery`'s argument** here.

If a rule asserts SQL injection **merely because `Statement.executeQuery(String)` is called**, that can be a **false positive for SQL injection vulnerabilities**. Yet if the rule only advises "Avoid string-taking SQL APIs" as a **preventive convention**, the finding can be **true per policy**. Determine whether the rule checks **vulnerability** or **API usage convention** before classifying.

There is no need to rewrite a constant query into a `PreparedStatement` just to trick a model that ignores untrusted data tracking; however, using uniform APIs across a codebase may be a separate policy choice.

### 7.2. Concatenating Request Input into SQL Is a Real Risk

```java
static void findUser(
        HttpServletRequest request,
        Connection connection) throws SQLException {
    String name = request.getParameter("name");
    String sql = "SELECT id FROM users WHERE name = '" + name + "'";

    try (Statement statement = connection.createStatement();
         ResultSet rows = statement.executeQuery(sql)) {
        // Read results...
    }
}
```

Here the HTTP data source may be user-controlled and is **concatenated directly** into SQL structure. Provided this route can be invoked and input reaches the sink, this is a **well-founded SQL injection risk pattern**; having authentication does not automatically make input safe.

The root fix for **value parameters** is parameterization:

```java
String sql = "SELECT id FROM users WHERE name = ?";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, name);
    try (ResultSet rows = statement.executeQuery()) {
        // Read results...
    }
}
```

If deployment constraints prevent **fixing immediately** and proper risk acceptance is authorized, the finding **remains a real risk**. It must have an owner, an appropriately short expiry, a remediation plan, and **verified** mitigations; do not label it false positive or treat login as a default fix for SQL injection.

**Distinguish evidence strength:** the snippet demonstrates input flowing into SQL. Determining exploitability **in a specific deployment** requires verifying routes, privileges, reachable values of `name`, DB configuration, and execution feasibility. Never downgrade a warning just because no exploit payload was built yet; equally, do not claim an exploit occurred when you only have a static trace.

## 8. Resource Example: Distinguishing Ownership Transfer from Genuine Missing Close

An analyzer reports "resource not closed" when a method opens an `InputStream` without closing it.

Case of **valid ownership transfer**:

```java
static InputStream openForCaller(Path file) throws IOException {
    return Files.newInputStream(file);
}
```

If the API contract states "caller owns and must close the returned stream," then **not closing before returning** is correct. A rule assuming every resource-opening method must close it itself produces a **false positive** here. Fixing it with `try-with-resources` **inside this method** would close the stream before the caller reads it, breaking the contract.

Case of **genuine ownership violation**:

```java
static String readFirstLine(Path file) throws IOException {
    BufferedReader reader = Files.newBufferedReader(file);
    return reader.readLine();
}
```

If the method owns `reader` and does not transfer closing responsibility to the caller, it has a completion path that **fails to close the resource**, and exceptional paths also fail to guarantee closure. This is a resource-management contract violation that needs fixing, for instance:

```java
static String readFirstLine(Path file) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(file)) {
        return reader.readLine();
    }
}
```

A team might temporarily tolerate legacy code in a one-shot CLI tool, yet **"the process is about to exit" does not mean the resource was closed per contract**. The OS reclaiming handles at process termination does not negate violating resource-closure rules prior to process exit.

| | **Ownership transfer** | **Failing to close an owned resource** |
| --- | --- | --- |
| Who must close? | Caller per contract | Method holding ownership |
| Not closing in callee | May be completely right | Usually a violation |
| Warning from rule lacking ownership model | Can be false positive | Can be true positive |
| If not fixed immediately | Add summary/contract or narrow FP waiver | Time-bounded risk acceptance; do not change to FP |

To conclude, inspect the **ownership contract** rather than merely counting `close()` calls within the same method.

## 9. An Excepted Real Convention Violation Is Not a False Positive

Consider a naming policy:

```text
POLICY:
  Java instance fields must follow lowerCamelCase.
```

A field named `external_customer_id`:

```java
final class LegacyRecord {
    String external_customer_id;
}
```

The naming rule flagging this field is **accurate per policy**. Yet the project might retain it because an external system or legacy mapper depends on the name; that condition must be verified rather than assumed.

When approved:
- **Technical outcome:** valid convention violation.
- **Disposition:** approved exception due to compatibility.
- **Evidence:** mapping/serialization contract, compatibility tests, consumer version.
- **Scope:** exact field or class, not disabling the naming rule project-wide.
- **Review trigger:** changing serializer, schema, protocol, or upgrading the integrated system.

Do not change the label to false positive just to remove it from reports. If the policy **explicitly defines an exception** for fields carrying a mapping annotation, inspect the rule's own logic: when the rule fails to apply that documented exception condition, the finding can be a **false positive against the complete policy**. Thus to classify accurately, read the **entire rule, including its exceptions**.

### Metrics Must Be Read Similarly

Suppose a method has cyclomatic complexity 18 under the analyzer's definition, while the team's threshold is 15. If measured accurately, "exceeds threshold" is a **valid finding per policy**, even if the team intentionally keeps the method because its branches form a clear protocol dispatch table with full tests.

The project can **accept exceeding the threshold** as a design exception. You cannot conclude the metric is "wrong" merely because refactoring adds no value. However, ensure the tool formula/version is known; two engines computing different complexity numbers **do not automatically prove** one has a bug.

## 10. When Does "Out of Scope" Differ from "False Positive"?

Suppose a method genuinely risks an NPE, yet lies off any execution path of **deployment A**. The team is evaluating deployment A specifically, not the whole library.

- If the finding asserts **a bug reachable from deployment A's roots**, and full evidence proves the method cannot be invoked from those roots, it can be a **false positive for scope A**, or labeled `OUT_OF_SCOPE` if the tracker distinguishes it.
- If the finding asserts only that **the method has a local null-dereference path under arbitrary input**, it remains a **true positive for the method-local contract**, even if deployment A never calls it.
- If the method is a **public library API** with external clients outside the repository, concluding "no internal callers" does not prove it cannot execute.

Therefore, being **outside the evaluated deployment scope** is not a blanket excuse to erase a real violation.

### Illustrative Example

```java
public final class LegacyHelper {
    public static int length(String text) {
        return text.length();
    }
}

final class App {
    static int safe(String text) {
        if (text == null) {
            return 0;
        }
        return LegacyHelper.length(text);
    }
}
```

If analyzing only `App.safe` as the entrypoint of a closed-world application, every call reaching `length` passes non-null. Yet `LegacyHelper.length(null)` still throws NPE if external clients call it directly. The right label depends on the **assurance scope**: closed application, library API, or standalone method.

**Invariant to maintain in reports:** never convert "unreachable in the current model" into "bug-free in all environments."

## 11. Distinguishing Accepted Violation, Risk Acceptance, and "Won't Fix"

Tracking labels are easily conflated:

| Operational Label | What It May Mean | What Must Not Be Inferred |
| --- | --- | --- |
| **Accepted violation** | Team knows rule is broken and chooses to keep it | No risk exists, or rule is wrong |
| **Risk accepted** | Real risk accepted under proper authority | Bug is fixed, unconditionally safe |
| **Won't fix** | No plan to fix in current workflow | Definitely an FP |
| **False positive** | Claimed rule violation does not occur within proven scope | All rules of the tool are inaccurate |
| **Out of scope** | Finding falls outside stated scan/evaluation scope | This code cannot have bugs |
| **Not applicable** | Rule does not apply to this case by policy definition | Bug exists yet temporarily accepted |
| **Suppressed** | Currently omitted in tool due to filtering mechanism | Violation disappeared |
| **Resolved / fixed** | Change eliminated target issue and was verified | All related risks are gone |

Some tools offer only `FIXED`, `FALSE_POSITIVE`, `WONT_FIX`. Lacking an `ACCEPTED_TRUE_POSITIVE` status, record the **independent verdict** in the issue tracker or exception-management metadata; never misuse `FALSE_POSITIVE` merely because the UI lacks a convenient label.

### Is "Won't Fix" Due to Low Priority Always Risk Acceptance?

Not always. A style rule flagging a variable name can be a **real low-impact violation**, handled via a convention exception. A confirmed security finding is a **risk acceptance** requiring formal workflow, approvers, and accountability. Do not put them under the same approval tier or review cycle.

## 12. Evidence: What Must Be Proven to Call Something a False Positive?

A well-founded FP claim typically contains:

1. **Rule claim:** which property does the warning claim is violated, at which site?
2. **Scope:** which build, entrypoints, threads, framework config, and Java version does the conclusion cover?
3. **Premises:** which invariants, preconditions, library contracts, and alias models are relied upon?
4. **Reasoning:** across all permitted paths to the site, why can the violating event never occur?
5. **Cross-check:** what tests, traces, logs, model assertions, or independent reviews support it?
6. **Limitations:** which reflection, callbacks, concurrency, dependencies, and inputs remain uncovered?

Example with `Objects.requireNonNull`:

```text
Rule: possible-null-dereference
Location: Names.lengthOrFail, expression name.length()
Scope: Java code shown, normal control flow from method entry
Proof: requireNonNull(name) either throws or returns with name != null
Alias/reassignment: no reassignment of local name before dereference
Conclusion: FP at name.length(), not a claim that method cannot throw NPE
Review trigger: code changes between guard and dereference
```

Stating simply "all tests pass" **is insufficient**. Tests exercise specific inputs, not all untested paths. Likewise, "no errors in production for six months" does not prove a bug cannot occur.

### Strong vs. Weak Evidence

| Evidence | Value | Limitation |
| --- | --- | --- |
| **Reasoning from Java semantics/guards** | Can rule out an entire state set | Must account for all paths, side effects, and assumptions |
| **Proved invariant with accurate model** | Proves property within scope | Wrong model/missing entrypoint invalidates conclusion |
| **Concrete reproduction of bug** | Confirms real behavior occurs | Must check against contract to classify as defect |
| **Passing unit/integration tests** | Protects tested cases | Does not guarantee all inputs or interleavings |
| **No exceptions in logs** | Observation of current workload | Does not prove absence of error paths |
| **"This is legacy code"** | Historical context | Proves neither FP nor acceptable risk |
| **Warning count dropped** | Workflow signal | Could result from disabled rules, missing artifacts, or suppression |

Especially when bugs depend on races/concurrency, hard reproduction is normal. Never use "not yet reproduced" as FP evidence.

## 13. Evidence: What Must Be Recorded to Accept a Real Violation?

For an accepted true positive, the question is no longer "is the tool right?" but **"why did the project decide to carry the risk or keep the exception, and within what boundaries?"**

A decision should include:

| Field | Required Content |
| --- | --- |
| **Technical verdict** | `CONFIRMED_TRUE_POSITIVE`; description of the violation |
| **Contract/policy breached** | Specific business, safety, security, or convention requirement |
| **Impact & likelihood** | Consequences, trigger conditions, actual exposure |
| **Rationale** | Why an immediate fix is impractical or inappropriate |
| **Compensating controls** | Verified boundary guards, access controls, monitoring, tests, or manual procedures |
| **Owner & approver** | Code owner and authorized approver commensurate with risk level |
| **Scope** | File, symbol, call path, deployment, version, or rule involved |
| **Expiry/review** | Time bound and re-evaluation trigger events |
| **Remediation plan** | Planned change or condition terminating the exception |
| **Evidence links** | Reproducer, review, contract, ticket, and follow-up status |

Never write "approved by team" without naming **the specific accountable individuals**; for security or compliance risks, organizational policy may require designated functional approvers.

### Acceptance Is Not a "Guarantee It Won't Happen"

A proper risk acceptance expresses uncertainty: "A real error path exists under condition X; impact is Y; the project accepts it until date Z with compensating control C." It does **not** assert "there is no bug because it was accepted."

Approval is valid only within the **approved scope**. If a method is reused as a public API or exposed on a new HTTP endpoint, the old decision must be revisited.

## 14. Why Does Labeling Affect Quality Metrics?

Suppose in one triage cycle there are 20 findings:

- 10 findings are real violations to be fixed.
- 4 findings are real violations **documented as accepted**.
- 3 findings have evidence of being false positives.
- 3 findings remain unknown.

Among the 17 verified findings (excluding unknowns), TPs = `10 + 4 = 14` and FPs = `3`. A calculation of **precision on verified findings** is:

\[
Precision_{\text{verified}} = \frac{TP}{TP+FP} = \frac{14}{14+3} \approx 82.35\%
\]

Do not relabel the 4 accepted findings as FPs just because they need no immediate fix, as that turns the metric into `10/(10+7)≈58.82%`—**failing to reflect the analyzer's true accuracy**. Nor should the 3 unknown findings be placed into TP or FP.

**Note on evaluation samples:** this is precision **over 17 triaged findings**, not an unbiased estimate over all findings if sampling favored cases easier to verify. Measuring missed-defect detection (*recall*) also requires **real violations the tool did not report**, which is hard to gather without independent ground truth/benchmarks.

### Does "Accepted" Reduce the Number of Outstanding Bugs?

Maybe on a dashboard: open fix tickets drop, yet the **real violations still exist**. Therefore separate metrics:
- **Confirmed violations detected** (real violations found).
- **Confirmed violations open/unfixed** (real violations not yet fixed).
- **Accepted active exceptions** (real violations with active approvals).
- **False positives validated** (proven false detections).
- **Unknown findings pending review** (unclassified).
- **Suppression coverage** (rule scope hidden and its impact on detection).

If a report displays "0 issues" because all were accepted/suppressed, it must show a separate panel for **known accepted risks** so decision-makers are not misled.

## 15. Two-Axis Triage Workflow

A repeatable workflow has **two separate phases**.

### Phase A — Determine Whether Detection Is True or False

1. Read rule ID, message, source/sink, and claim strength.
2. Identify the property/contract and applicable scope.
3. Reconstruct the path: CFG, guards, def–use, fields/aliasing, call graph, exceptions, inputs.
4. Verify Java semantics, library contracts, annotations, and runtime/framework behavior.
5. Use unit/integration tests or valid proofs to verify; record limitations.
6. Assign verdict `TRUE_POSITIVE`, `FALSE_POSITIVE`, or `UNKNOWN`. For conventions/metrics, note the property type so everything is not conflated with runtime bugs.

### Phase B — Decide Handling Action

7. If TP: evaluate impact, ownership, and fix options; choose `FIX_NOW`, `FIX_PLANNED`, `ACCEPTED`, or `RISK_REVIEW`.
8. If FP: prioritize improving model/rule; if impossible, apply a narrow evidenced waiver and keep a test case to catch recurring model bugs.
9. If UNKNOWN: keep pending investigation; never convert to FP merely because time ran out.
10. For all branches: record **owner, review condition, version, and CI impact**; after code/model/suppression changes, verify the rule still catches similar bugs elsewhere.

```mermaid
flowchart TD
    A["Finding from analyzer"] --> B["Read claim and scope"]
    B --> C{"Sufficient evidence?"}
    C -->|Not yet| D["UNKNOWN: continue investigating"]
    C -->|Yes| E{"Violation exists?"}
    E -->|No| F["FALSE POSITIVE"]
    E -->|Yes| G["TRUE POSITIVE"]
    F --> H["Fix model / narrow FP waiver"]
    G --> I{"Fixed immediately?"}
    I -->|Yes| J["Fix + regression test"]
    I -->|No| K["Risk review / approved exception"]
    K --> L["Owner + scope + expiry + controls"]
    H --> M["Re-run scan, verify coverage"]
    J --> M
    L --> M
```

This diagram shows only the **decision flow**, not replacing security assessments or organizational approval processes.

## 16. The Trap of "Compensating Controls Exist, So No Bug Remains"

A project may protect an unsafe API using a guard in another layer:

```java
final class Lookup {
    static int length(String text) {
        return text.length();
    }
}

final class Handler {
    static int handle(String text) {
        if (text == null) {
            return 0;
        }
        return Lookup.length(text);
    }
}
```

If `Handler.handle` is the **sole caller in a closed deployment** with no reflection/callbacks, the path from this root to `Lookup.length` passes non-null. A warning asserting "NPE from Handler.handle" can be false **under that scope**.

Yet if `Lookup.length`'s public contract allows null, the method-local defect remains real. The team may choose a **caller guard mitigation** in one deployment and **accept reuse risk**. Verdict recording must be explicit:

```text
Application-level reachability:
  No NPE from the proved Handler.handle path.

Library-level contract:
  Lookup.length(null) still throws contrary to assumed nullable contract.

Disposition:
  Scoped accepted violation for public API, or fix API contract/implementation.
```

Concluding "this caller is safe" does not eliminate other callers. **Never use a local guard as a global proof.**

## 17. Accepting Violations with Clear Boundaries: How to Decide

Teams typically weigh three types of cost:

1. **Cost and risk of immediate fix:** will fixing break compatibility, require data migration, or impact release schedules?
2. **Cost of keeping the violation:** likelihood of occurrence, affected data, deployment scale, incident response cost.
3. **Effectiveness of compensating controls:** do boundary guards, isolation, access controls, monitoring, or input restrictions **genuinely eliminate/reduce the risk path**?

For instance, a legacy endpoint might risk division by zero if `count == 0`, yet the API gateway currently blocks 0. If the gateway rule is verified and cannot be bypassed in the current deployment, temporary acceptance may rest on **risk reduction**. Yet the method itself remains **unsafe** if internal callers can invoke it; reliance on the gateway also requires monitoring and making the precondition explicit.

**The safer behavior remains fixing the root cause** where appropriate:

```java
static int unitCost(int total, int count) {
    if (count == 0) {
        throw new IllegalArgumentException("count must be nonzero");
    }
    return total / count;
}
```

Preconditions should match the contract; if count must be **positive**, the guard must be `count <= 0`. Blocking only zero does not enforce other business bounds.

### When Should You Not Unilaterally Accept?

For high-risk findings such as injection, unauthorized access, sensitive data exposure, or integrity-affecting concurrency bugs, **the code author should not unilaterally close a finding as FP or accepted** without sufficient authority and evidence. Acceptance must follow organizational risk/security governance and applicable obligations.

## 18. Writing an Exception That Does Not Hide Future Bugs

A suppression can live in source, rule configuration, or a finding-management system. Regardless of tool mechanism, a **trustworthy** exception must constrain:

- **One exact rule**, rather than disabling an entire category for one finding.
- **One symbol/file/location**, rather than project-wide unless required.
- **One build/deployment scope**, if compensating controls depend on environment.
- **One specific technical rationale**: proven FP or risk-owner-accepted TP.
- **Re-review date or trigger event**: changing dependencies, frameworks, callers, contracts, or releases.
- **Regression check**: the rule still warns on similar patterns in other code.

Example of a **conceptual waiver record**:

```yaml
finding: "EXAMPLE-NPE-42"
rule: "possible-null-dereference"
verdict: "TRUE_POSITIVE"
disposition: "ACCEPTED_TEMPORARILY"
scope: "LegacyFormatter.width(String)"
reason: "Compatibility dependency; scheduled migration"
evidence: "Reproducer: width(null) throws, contract requires 0"
owner: "diagnostics-team"
approver: "responsible-risk-owner"
review_trigger: "API migration or new caller"
expires_on: "<project-approved-date>"
compensating_control: "All known deployed callers validate non-null"
```

This is purely an **example metadata format**; it is not a configuration file for any specific analyzer, contains no real project data, and **has no effect** if placed into CI.

### "Ignore in Build" Differs from "Erase from All Reports"

A CI gate can allow an approved TP finding **not to fail the build**, while **still keeping it visible in a risk register**. That is far more transparent than deleting the finding completely.

If CI supports only suppressions with no risk-acceptance registry, link to an authorized ticket/waiver so a muted line **does not become an invisible risk**.

## 19. False Positives Should Lead to Model Improvements When Possible

A recurring FP can point to a systemic engine limitation. For example, many `x.length()` lines after `Objects.requireNonNull(x)` are flagged because the model lacks the method's postcondition.

Instead of suppressing each location:

1. Identify the exact version/signature of `Objects.requireNonNull`.
2. Add or enable a verified **library summary**, if supported by the tool.
3. Run the **safe case**: guard present, dereference on normal continuation must not over-warn.
4. Run the **unsafe case**: dereference before the guard must still warn.
5. Verify the exceptional path can still occur when input is null.
6. Compare finding counts and coverage against the old configuration.

Editing a model to treat every `String` as always non-null makes warnings disappear, yet introduces **false negative** risk rather than real improvement.

### When the Model Cannot Be Changed

If the engine does not support custom summaries, a proven FP can receive a narrow waiver. This differs from an accepted TP in the `verdict` field:

```text
verdict = FALSE_POSITIVE
reason = guard proves receiver non-null at the reported dereference
disposition = SUPPRESSED_LOCALLY
review_trigger = analyzer version or guard change
```

Granting a **reporting exception for a false positive** is not accepting a **real violation**. Both may use suppression mechanisms, yet their records must never be mixed.

## 20. Naming, Code Smell, and Metric Rules: Special Cases

Not every finding represents a runtime bug. For a rule like `MethodLength > 80`:

- If a method is 100 lines long per the exact formula, the measurement is accurate.
- If the project allows an exception for an auto-generated parser, that is an **accepted policy violation**.
- If the rule miscounted by including comments when published policy specifies excluding comments, that can be a **false positive against the published rule**.
- If current policy no longer requires the 80-line threshold, the finding may be **not applicable**; update the policy/rule rather than forcing every result to be an accepted TP.

For code smells like "God Class," detection validity can be more **heuristic/contextual** than quantitative rules. Never assign "false positive" or "confirmed bug" solely based on whether a reviewer likes the design; use concrete criteria: class responsibilities, coupling, cohesion, churn rate, testability.

**The goal of this lesson** is not forcing every warning into a simple binary truth, but teaching you to **pinpoint the rule's exact claim** before evaluating and never let **disposition** replace **evidence**.

## 21. Impact on CI Quality When Using Wrong Labels

Suppose a pipeline has a real security warning that was temporarily accepted. Two configurations:

**Wrong on transparency:**

```text
Rule: SQL injection
Status: False positive
Build: PASS
Report: No security issue
```

If the injection path still exists, this report **misstates the technical verdict** and can lead to overlooking the risk during audits or ownership transitions.

**Better:**

```text
Rule: SQL injection
Technical verdict: Confirmed true positive
Disposition: Risk accepted temporarily (approved)
Build gate: Scoped exception for this finding
Risk register: Active, with owner and review date
Remediation: Prepared statement migration planned
Controls: Documented and verified, not assumed
```

Build outcomes may look similar, yet **traceability and accountability** differ completely.

### Metrics That Should Be Shown Separately

| Metric | Why Is It Needed? |
| --- | --- |
| **Untriaged findings** | Know how many findings still lack evidence |
| **Confirmed actionable defects** | Know real bugs needing fixes |
| **Accepted true positives** | Avoid hiding violations that still exist |
| **Verified false positives** | Measure false-warning cost and model-upgrade needs |
| **Resolved by code fix** | Prove behavior/config changed to eliminate bugs |
| **Resolved by model improvement** | Measure gains in analysis precision |
| **Suppressed count and scope** | Keep hidden checks visible |
| **Expired waivers** | Prevent indefinite acceptances |

Do not measure project quality solely by **total remaining visible warnings**. That count can drop by turning off rules, shrinking entrypoints, or adding broad suppressions while actual quality declines.

## 22. Change Control: What Invalidates an Old Verdict?

A false positive proven under one set of assumptions may cease to be an FP after code/config changes.

Examples:
- A call is added between `requireNonNull` and `length()` that reassigns the variable/field used by the dereference.
- A method becomes a public API for external callers, breaking a closed-world assumption.
- A new Spring profile registers another handler or drops validation on one call path.
- Library version changes and nullness/sanitization contracts differ.
- Code moves from single-threaded to shared mutable state, breaking invariants.
- A suppression/exception for generated code leaks onto handwritten source due to a directory layout change.
- Naming policy or metric thresholds change, making the exception unnecessary or under-scoped.

An accepted TP also needs re-evaluation when:
- Exposure increases (internal endpoint becomes internet-facing).
- Data becomes more sensitive or user volume grows.
- Mitigations are removed or stop working.
- The fix deadline passes with the violation still present.
- Remediation becomes feasible at lower cost.

Hence **review triggers** are needed rather than "discussed last year" in a ticket.

## 23. Reading Three States Properly: False Positive, Accepted, Unknown

To avoid both irresponsible conclusions, use a minimal label set:

```text
FALSE_POSITIVE:
  Evidence shows the rule's claim is false within stated scope.
  Action: correct model/rule or narrow FP waiver.

TRUE_POSITIVE_ACCEPTED:
  Evidence shows a real violation under contract/policy.
  Action: risk/exception approval, owner, controls, expiry.

UNKNOWN:
  Insufficient data to confirm or refute violation.
  Action: investigate; do not auto-relabel as false positive.
```

**Unknown is not a failure**: it expresses honesty about analysis limits. A hard-to-reproduce security warning may require more time, test fixtures, or environment verification. Marking unknown preserves investigation rather than forcing it into FP for lack of an immediate fix decision.

### What If a Warning Is "True to the Rule, Yet Wrong for Policy Intent"?

Suppose a rule sets an 80-line threshold, yet updated policy agreed on 120. The tool warns accurately under the **old configuration**, not under the **new policy**. The best action is **updating the rule configuration** and recording the policy change rationale; no need to count it arbitrarily as a semantic false positive or an accepted violation.

This is why **policy version/config** must be stored alongside findings.

## 24. Synthesis Scenario: Same "Possible Null" Warning Across Three Projects

### Project A: Public Library with Nullable Contract

```java
public static int size(String value) {
    return value.length();
}
```

Documented contract permits null, returning 0. `size(null)` causes NPE. **Verdict:** TP. If the project documents and accepts it until the next compatible release, **Disposition:** accepted TP, not FP.

### Project B: Application with Guard Before Every Call

```java
static int safeSize(String value) {
    Objects.requireNonNull(value);
    return value.length();
}
```

The finding at `length()` still permits null because the model lacks the guard's postcondition. **Verdict:** FP at the reported site along the examined paths. **Disposition:** fix model or narrow FP waiver.

### Project C: Annotated API with Buggy Implementation

```java
// Assumes @NonNull is an annotation supported by the analyzer.
@NonNull
static String load(boolean found) {
    return found ? "OK" : null;
}
```

When `found == false`, the implementation returns null, **violating the annotation**. If callers dereference under the non-null contract, NPE can occur. This is a **real violation**, not a false positive merely because `@NonNull` is present. If the analyzer trusts the annotation and skips `return null`, we also have a **false negative** in implementation checking.

All three projects involve nullness, yet differ in **contracts**, **models**, and **accountability**. You cannot pick disposition from the rule name alone.

## 25. Two-Field Triage Report Template

```text
Finding identity
  rule: <exact rule ID>
  location: <file:line or stable fingerprint>
  analyzed artifact: <commit/build>
  tool/version: <analyzer and rule config>

Claim & scope
  claimed violation: <property>
  contract/policy: <explicit expectation>
  roots/environment: <entrypoints, framework profile>
  constraints: <preconditions and assumptions>

Technical verdict
  category: TRUE_POSITIVE | FALSE_POSITIVE | UNKNOWN
  evidence: <reproducer, trace, proof, contract>
  limitations: <unmodeled reflection, concurrency, API...>

Disposition
  action: FIX | MODEL_CORRECTION | ACCEPT | INVESTIGATE
  reason: <why this action>
  owner / approver: <responsible roles>
  controls / mitigations: <verified measures>
  expiry or review trigger: <date or condition>
  follow-up issue: <link or identifier>

Validation
  application regression test: <result>
  analyzer rule regression test: <result>
  scope / classpath / root unchanged: <yes/no + evidence>
  suppression limited to target: <yes/no + evidence>
```

Never fill placeholders with unverified claims. For example, if you have not checked the call graph, write "call graph unknown" instead of asserting "not reachable."

The most important point in the record is that **technical verdict and disposition are two independent fields**; that lets others know whether **risk was resolved** or merely **reporting was altered**.

## 26. Post-Disposition Workflow to Avoid Missed Defects

### If False Positive

1. Preserve the fixture proving the false positive.
2. Check whether type/flow/path/alias/framework models can be improved.
3. Verify **negative** case (false warning disappears).
4. Verify **positive** case (similar real bugs are still caught).
5. If suppression is necessary, scope tightly to rule/location with a review trigger.

### If Accepted True Positive

1. Keep the record of the **real bug/violation** and its impact.
2. Ensure approval matches risk level.
3. Bound by deployment, API, module, and expiry date.
4. Verify compensating controls genuinely work, via tests or config checks.
5. Maintain visibility in backlog/risk register even when CI passes.
6. Revisit whenever callers, inputs, dependencies, routes, products, or exposure change.

### If Unknown

1. Document which step lacks evidence: reachability, model, input, contract, or runtime.
2. Prioritize by potential impact and likelihood.
3. Build tests/harnesses/traces to gather missing facts.
4. Do not mark accepted TP or FP without technical grounds; separate **temporary operational decisions** from the unknown verdict if needed.

## 27. Self-Check Exercises

### Exercise 1 — Two Non-Equivalent Labels

A SQL injection finding has a verified source–sink path. The team approves deferring the fix for one short cycle. What should the technical verdict and disposition be?

### Exercise 2 — Warning at `length()` After a Guard

```java
static int calc(String s) {
    Objects.requireNonNull(s);
    return s.length();
}
```

The analyzer warns of NPE at `s.length()`. Explain why that specific finding may be a false positive, and why you cannot conclude the method never throws NPE.

### Exercise 3 — Are Caller Guards Enough?

A public helper calls `list.get(index)` without bounds checking. In app A, all internal callers guard indices. Can all warnings about the helper be closed as FP for a **public library**?

### Exercise 4 — Generated Code Violating Naming

A field name in generated code violates `lowerCamelCase` yet must match a legacy schema. The rule measured the field name accurately. Classify the finding and propose an exception.

### Exercise 5 — False Positive or Accepted?

A method opens an `InputStream` and returns it to the caller, under a contract that the caller must close it. The tool reports a resource leak in the callee. What should you check first?

### Exercise 6 — Precision Metric

There are 8 TPs to fix, 2 accepted TPs, 5 FPs, and 5 unknowns. Compute precision **over verified findings**, and explain why accepted TPs must not be added to FPs.

### Exercise 7 — Not Reproducible

A rare race bug has not reproduced in tests; the analyzer warns based on aliasing and shared state, while the call graph is incomplete. What verdict should be assigned? What evidence is needed?

### Exercise 8 — Overly Broad Rule

An analyzer flags every call to `executeQuery(String)` as SQL injection, even fixed literals independent of input. What might need fixing: source code, model, or policy rule?

### Exercise 9 — Expired Exception

A TP was accepted because an endpoint was internal-only, yet the endpoint was just exposed to external partners. What must happen to the old decision?

### Exercise 10 — Real Violation with Low Impact

A method has cyclomatic complexity 17 while the team threshold is 15; the measurement is accurate. The team keeps the method because it is well-tested and rarely changes. Is this an FP?

### Exercise 11 — Overly Broad Suppression

An engineer disables the entire nullness rule due to one false finding. What consequences can follow? Propose an alternative.

### Exercise 12 — Distinguishing "Not Applicable"

A project rule mandates `lowerCamelCase` naming, except on fields marked as generator-produced schema mappings. Such a field is still flagged because the tool misses the annotation. Is this an accepted violation or an FP against the **complete policy**?

### Exercise 13 — Contract Mismatch

An API returns `null` when a record is missing, yet is annotated `@NonNull` and callers dereference it. The tool trusts the annotation and stays silent. What needs fixing, and how is this gap classified?

### Exercise 14 — Governance Reporting

A dashboard reports "0 warnings" after 6 findings are marked accepted and 4 are suppressed as false positives. Is the statement "the application has no remaining known bugs" accurate?

### Suggested Answers

1. **Technical verdict: TRUE_POSITIVE**, **disposition: ACCEPTED_TEMPORARILY/RISK_ACCEPTED** with approval, owner, review deadline, compensating controls, and fix plan. Do not record FP.
2. `requireNonNull` prevents normal execution from reaching `length()` with `s == null`; the finding there may be an FP due to a missing model. Yet `calc(null)` still throws NPE at the guard.
3. **No.** Safety can be concluded for app A's callers/entrypoints if fully proven, yet the public helper can still receive invalid inputs from external clients; library scope differs from app A.
4. **Accepted policy violation** if the rule lacks that exception: true style finding + accepted exception, with schema evidence, generator version, and narrow scope. Do not turn it into FP just to avoid renaming.
5. Check the **resource ownership contract**: if callers own the stream per API, not closing in the callee is intentional; the leak warning can be an FP from a model unaware of ownership transfer.
6. Verified TPs = `8+2=10`, FPs = `5`. `Precision = 10/(10+5)=2/3≈66.67%` across 15 verified findings. The 2 accepted TPs remain true detections; the 5 unknowns are excluded.
7. `UNKNOWN/POTENTIAL` while unverified. Check shared objects, locks/happens-before, interleavings, runtime traces, call reachability, and concurrency models. Do not call it FP merely because it hasn't reproduced.
8. If the rule claims vulnerability and the SQL literal is proven untainted, it is an FP; improve the **taint/data-flow model** or narrow the rule, testing both true/false cases. If the rule is merely an API-avoidance convention, evaluate against policy first.
9. Re-review immediately: exposure/entrypoints changed, and compensating controls may no longer suffice. Reassess impact and approvals, prioritizing fixing the risk; never let the old waiver carry over automatically.
10. **No.** The value 17 remains accurate and breaches threshold 15. This is an **accepted metric/design exception**, not a measurement bug if the formula is right.
11. The rule can miss real NPEs in other code → increasing false negative risk. Fix the model if possible; otherwise waive the exact finding with evidence and verify the rule still runs elsewhere.
12. If policy **already excludes** auto-generated mapping fields yet the tool fails to enforce the exception, the finding is an **FP against the complete policy**. Fix config/rule; do not treat it as an accepted policy violation.
13. Implementation and API contract conflict, exposing callers to real NPEs. Fix the API/implementation or callers under a valid contract and verify annotations. The analyzer missing the real path risks a **false negative**.
14. **No.** The 6 accepted findings remain existing real violations. The 4 FPs may validly be muted, yet accepted TPs must remain visible in the risk register/backlog with accurate classification.

**Key takeaway:** **False positive** describes a warning **incorrect about the violation the rule targets** within proven scope. **An accepted true violation** remains a **true positive**—only its **handling decision** permits it to stay under defined conditions. To run Java static analysis reliably in IDEs, builds, and CI, separate **technical verdict** from **disposition**, preserve reproduction or proof evidence, and require every real exception to have an **owner, scope, compensating controls, expiry, or review trigger**. Fewer visible warnings matter far less than **knowing exactly which bugs were fixed, which real ones remain accepted, and which models were improved**.
