# Verifying Both Excluded Cases and Cases That Must Still Be Detected

## 1. Why Must Every Static Analysis Exception Have a Control Test?

A Java static analyzer reports that a snippet may throw `NullPointerException`, contain SQL injection, or misuse an unsafe API. The team investigates and finds **one specific warning is a false positive**. They add an exception (*suppression/exclusion*) so it no longer blocks them. Afterward, CI turns green. Can we conclude the new policy is right?

**Not yet.** Having a warning **removed from results** only proves the filter affected that specific case; it does not prove the analyzer **still detects** a similar real bug elsewhere. An overbroad exception can make both the false alarm and real bugs needing detection disappear.

For instance, if the goal was merely not blocking one finding at `Repository.java:42`, yet the change accidentally disabled the entire SQL injection rule for the module, a test asking only "did the finding on line 42 disappear?" still **PASSes**, while security bug detection degrades.

The lesson **Verifying Both Excluded Cases and Cases That Must Still Be Detected** belongs to the **Policies and Exceptions** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module. We build **two-sided verification** for Java static analysis policies on source/bytecode: cases with valid exclusion reasons are excluded **at the exact right scope**, while real bug paths continue to be recognized and trigger quality gates across IDE, build, or CI.

**Learning objectives:**

- Distinguish **non-existent bugs**, **existing bugs with accepted risk**, **suppressed findings**, and **code omitted from scan scope**.
- Design paired *negative controls* and *positive controls* for each exception/rule, along with boundary cases.
- Understand which layer a policy acts on: analysis, finding generation, report filtering, baselining, or build blocking.
- Use Java examples of nullness, SQL injection, data flow, and CFG to prove results via execution paths.
- Catch dangerous regressions when changing rule configs, suppressions, analyzer versions, libraries, or CI pipelines.

> **Lesson bounds:** rule names, config files, suppression syntax, and exit codes vary across tools. The *pseudo-policy* blocks below illustrate principles only; they are not configurations to copy verbatim into a specific product.

## 2. A Finding Passes Through Multiple Layers Before Failing a Build

To test a policy, first identify **where the exception applies**.

```mermaid
flowchart TD
    A["Java source, bytecode, JARs, and entry points"] --> B["Analyzer runs rules on selected scope"]
    B --> C["Raw findings and unchecked gaps"]
    C --> D["Apply suppressions, exceptions, baselines"]
    D --> E["Effective findings in report"]
    E --> F["IDE/build/CI quality gate"]
    F --> G["PASS, FAIL, or INCOMPLETE per policy"]
    S["Pre-scan scope/rule exclusions"] -. "Can make B skip code" .-> B
```

**Distinguish at least five layers:**

| Layer | Example Change | What Happens | What Must Not Be Inferred |
| --- | --- | --- | --- |
| **Scan scope** | Skip a file, package, folder, or generated source. | Analyzer does not check excluded code for those rules. | That code is safe. |
| **Rule enablement** | Disable a rule for a module. | Bug class is no longer detected in that module. | No bugs of that class remain. |
| **Raw finding** | Analyzer reports taint path, NPE, etc. | Pre-filter analysis result exists. | Finding always reflects a feasible path. |
| **Suppression/baseline** | Hide a finding by scope or add to debt list. | Finding may leave the build-blocking set. | Bug was fixed or rule stopped finding it. |
| **Quality gate** | Fail only on High or new findings. | Some findings do not block CI. | Zero findings exist, or all code is proven safe. |

### 2.1. "No Warning Seen" Has Many Causes

```text
No NPE warning at line X
  ├─ Proof that the NPE path is infeasible
  ├─ Rule does not support that case
  ├─ File/method was not analyzed
  ├─ Rule is disabled
  ├─ Finding hidden by suppression/baseline/filter
  ├─ Analysis timed out or lacked dependencies
  └─ Analyzer ran yet missed the bug (false negative)
```

Only the first case, backed by **a scoped proof with explicit assumptions**, provides strong evidence that **the specific bug is infeasible**. All others must be investigated at their respective layers, avoiding using a green CI status to claim broader verification than occurred.

### 2.2. Good Rules Can Coexist with Good Exceptions

A practical policy need not demand **zero suppressions ever**. False positives can arise from lost correlation at joins, infeasible paths, conservative library summaries, or unowned third-party code. The issue is not **whether exceptions exist**, but whether each exception has **valid rationale, narrow scope, an owner, evidence, and tests proving it does not blind other checks**.

## 3. Two-Sided Test Specification: What Must Be Absent and What Must Be Present

Let `R` be the set of raw findings generated by the analyzer in a completed scan, `S` the findings excluded by policy from blocking reports, and `V = R \ S` the effective findings. In practice `S` often comes from applying a **filtering predicate** rather than a static list.

For a test suite with clear oracles, define:

```text
EXCLUDED_CASES:  cases permitted to be excluded (exact rule, exact scope)
REQUIRED_CASES:  cases that must be detected and not masked by policy

Condition A: every EXCLUDED_CASE is excluded for its accepted reason.
Condition B: every REQUIRED_CASE still appears at the verification result layer.
```

For example, when checking **analyzer detection capability**, confirm the required finding sits in **raw findings**; when checking **CI still blocks bugs**, confirm the required finding remains in **effective findings** and the **quality gate genuinely FAILs**. Neither check replaces the other.

### 3.1. Testing Output Does Not Replace Reviewing Rationale

A finding can be excluded *accurately under technical rules* yet *wrongly under policy*. Suppose policy drops all SQL injection in `com.example.legacy`: testing "legacy finding excluded" PASSes, yet does not prove dropping the whole package is a sound risk decision. Thus combine **behavioral tests** with **scope and evidence review**.

### 3.2. Verification Outcome Matrix

| Tested Case | Expectation | If Finding Still Appears / Blocks | If Finding Disappears |
| --- | --- | --- | --- |
| **Exact exception** (policy negative control) | Absent from blocking set, or marked excluded. | Exception ineffective or mismatched. | **PASS exclusion part**, yet confirm right cause. |
| **Real bug near exception** (positive control) | Still reported and blocked per policy. | **PASS sensitivity check**, if rule actually ran. | **Critical FAIL**: overbroad suppression, rule off, or lost detection. |
| **Safe code with same API** | No violation reported for that rule. | Possible false positive or overly broad model. | PASS if fully analyzed with valid reason. |
| **Real bug outside excluded module** | Still reported in protected scope. | PASS when gated per policy. | FAIL if exception leaked outside scope. |

A strong test suite includes **cases that must stay quiet**, **cases that must speak up**, and **boundary cases proving no overreach**.

### 3.3. Always Specify Which Layer Serves as the Oracle

```text
Detection oracle:     raw findings include rule SQL_INJECTION at sink A.
Suppression oracle:   sink B has exception rationale; absent from effective findings.
Gate oracle:          finding at sink A makes quality gate report FAIL.
Completeness oracle:  analyzer processed fixture with no skipped/UNKNOWN parts.
```

Checking only `exit code == 0` of a finding-filter script may not reveal whether the scanner even ran. Verify **inputs, coverage, and real outputs**, not merely the final exit code.

## 4. Distinguish Four Reasons for Being "Excluded"

### 4.1. Flagged Path Proven Infeasible

```java
static int correlated(boolean enabled) {
    String value;
    int flag;
    if (enabled) {
        value = "ready";
        flag = 1;
    } else {
        value = null;
        flag = 0;
    }
    if (flag == 1) {
        return value.length();
    }
    return 0;
}
```

If an analyzer joins the two branches into `value = MaybeNull`, `flag ∈ [0,1]`, it may warn of NPE. Yet reaching `value.length()` with `value == null` requires `flag == 1 && enabled == false`, contradicting the assignments in code. Given the visible code and no external side effects, this is a **provable false positive**.

A narrowly scoped exception can make sense if the model cannot be improved. However, **never use this reason to suppress all NPEs across the method/package**.

### 4.2. Real Bug Conditionally Risk-Accepted

A legacy method may genuinely use a dangerous API whose fix is deferred via a governance decision with an owner and expiration. That finding is **not a false positive**. It is a **known bug / accepted risk**.

**Policy allowing a finding to remain** differs from **proving a finding wrong**. Record `ACCEPTED_RISK`, owner, rationale, mitigations, review date, and closing criteria; never mark FP to clean statistics.

### 4.3. Code Outside Project Scope or Target Rule Category

A team may exclude a third-party library folder or generated files under explicit policy. Yet if that code deploys and sits on critical execution paths, **safety cannot be inferred**. Not owning the source is a question of **remediation responsibility**, not a proof removing the bug path.

### 4.4. Baseline Is Merely the Line Between Old and New Debt

A baseline marks findings existing when the quality gate started. Its aim is blocking **new findings** without forcing immediate fixes for all legacy debt. Baselines **do not erase vulnerabilities**. If source edits or faulty matching confuse old and new, a new bug can pass as old; thus test that **new bugs near baselined sites are still caught** while maintaining backlog burn-down.

## 5. Describing an Exception as a Scoped Contract

To be testable, an exception needs **transparent matching conditions** instead of a vague "ignore this bug."

### 5.1. Conceptual Exception Declaration Template

```yaml
# PSEUDO-POLICY: not real config for any specific analyzer.
exception:
  id: EX-042
  rule: NULL_DEREFERENCE
  location:
    file: src/main/java/example/ReportBuilder.java
    method: renderVerifiedState
    finding_fingerprint: "example-fingerprint-A"
  category: FALSE_POSITIVE
  reason: "Condition status=1 implies message!=null on feasible paths."
  evidence: "ready=true/false cases and read-branch path condition."
  owner: code-quality-team
  review_by: "2027-03-01"
  test_pair:
    excluded_case: "npe-correlated-excluded"
    required_case: "npe-unguarded-required"
```

Rule names, location/fingerprint matching, owner fields, and `review_by` syntax here are an **educational governance model**. Some products support only comment suppressions, annotations, file paths, or issue ID lists; do not imply every tool accepts this exact YAML.

### 5.2. Minimum Attributes and Their Meaning

| Attribute | Why Needed | How to Verify |
| --- | --- | --- |
| **Rule ID / category** | Avoid hiding unrelated rules. | Findings in the same file from other rules still appear. |
| **Code location or identity** | Isolate one specific issue/expression. | Adjacent findings or other methods are not excluded. |
| **Reason and exception kind** | Separate proven FP from accepted risk. | Review paths, data, threat model. |
| **Evidence** | Enables re-checking when code changes. | Tests, path conditions, artifacts, models used. |
| **Owner** | Accountable party for updates. | Traceable reviewer/team in project workflow. |
| **Expiry / review trigger** | Prevent exceptions from persisting by inertia. | Revisit on deadline, JDK/tool upgrade, code or library edits. |
| **Excluded & required cases** | Catch ineffective or overbroad exceptions. | Two-sided tests run on every policy edit. |

### 5.3. Do Not Equate Location with Stable Identity

**Line numbers** shift when lines are inserted, while fingerprints can shift when rules, parsers, or models change. Keying suppression solely to `ReportBuilder.java:42` can **accidentally hide** a new line, or shift the old finding to line 43 so it **stops being hidden**. A sturdier identity combines **rule, path, method, sink, data flow, and fingerprint** when supported.

Even fingerprints are not immortal. On tool upgrades or method refactors, **re-verify matches** and run positive controls rather than blindly trusting imported baselines.

### 5.4. Broader Scope Increases Proof Obligations

Typical progression from narrow to broad:

```text
One finding with clear identity
    ⊂ One expression or statement
    ⊂ One method
    ⊂ One class/file
    ⊂ One package/module
    ⊂ Whole project / all rules
```

This merely **illustrates possible coverage scopes**; each product defines boundaries differently. Widening an exception from one finding to a file or package can expand the hidden set dramatically. Justifying that breadth requires **positive controls inside the scope that are not covered by the exception's business rationale**.

## 6. Designing Paired Tests and Boundary Cases

A request like "ignore NPE when dereferencing `message` after a status guard" should become multiple test cases.

| Fixture ID | Code / Condition | NPE Oracle | Role |
| --- | --- | --- | --- |
| `npe-correlated-excluded` | `status == 1` implies `message != null`; analyzer emits FP. | Expected finding **excluded by specific exception** if emitted. | Policy negative control. |
| `npe-unguarded-required` | `message.length()` with nullable input. | Must emit finding, **not suppressed**. | Core positive control. |
| `npe-neighbor-required` | Real NPE on a line adjacent to excluded finding. | Must emit finding; not matched by broad region. | Location boundary check. |
| `npe-other-rule-required` | Same file contains a bug of another rule. | That rule keeps running and blocking per policy. | Rule boundary check. |
| `npe-different-module-required` | Real bug in another module. | Unaffected by this module's exception. | Module scope check. |
| `npe-safe-guarded` | Guard `if (x == null) return` before dereference. | No NPE reported after guard. | Analyzer accuracy test, not suppression. |

### 6.1. Two Minimal Tests Are Not Enough for Broad Scopes

If policy matches strictly **one inspected fingerprint**, an excluded/required pair is a solid start. Yet if policy uses a path wildcard or disables a rule package-wide, **at least one required case inside the wildcard region** is necessary to confirm the exception does not swallow unrelated bugs.

Never place positive controls completely outside policy scope and then claim a wildcard is safe: such a test never probes the boundary **inside** the suppressed area.

### 6.2. Safe-Code Tests vs. Excluded-Case Tests

Consider two cases:

```java
static int safe(String text) {
    if (text == null) return 0;
    return text.length();
}

static int unsafe(String text) {
    return text.length();
}
```

In `safe`, no NPE path exists at `text.length()` thanks to the guard. Expectation: **no raw finding** there (for a capable analyzer). That is an **analyzer negative test**. When a finding is **suppressed** by policy, raw findings may still exist; **no effective finding** does not say the analyzer reasoned accurately.

Distinguish three test labels:

```text
SAFE_NO_RAW_FINDING    : analyzer emits no bug on proven-safe code.
EXCLUDED_BY_POLICY     : specific finding removed from effective set by policy.
DETECTED_AND_BLOCKED   : real bug detected and unfiltered; CI must fail.
```

### 6.3. Code and Policy Change Matrix

| Change | Excluded Case | Required Case | Expected Response |
| --- | --- | --- | --- |
| Narrow policy, code unchanged | Excluded by exact identity. | Still reported and blocked. | PASS. |
| Policy widened to whole file | May remain excluded. | Risks disappearing too. | FAIL if required case hidden. |
| Old exception removed | Old finding may return. | Must still report. | Accept when exception unneeded; update policy tests. |
| Code fixed so raw FP vanishes | No longer needs suppression. | Must still report. | Delete stale exception, update oracle. |
| Analyzer upgraded | Raw findings/fingerprints may shift. | Real-bug rules must stay active. | Re-run regressions, review matches. |
| Entry points/dependencies changed | Status may shift. | Bug must report if still in scope. | Re-evaluate models and environment. |

**Core rule:** after any edit reducing warnings, verify **sensitivity to real bugs remains intact**. Total finding drops or green CI status cannot tell you that.

## 7. SQL Injection Case Study: Filtering False Alarms While Catching Real Bugs

### 7.1. Dangerous Paths Must Be Detected

```java
import java.sql.SQLException;
import java.sql.Statement;

static void unsafeSearch(Statement statement, String userInput)
        throws SQLException {
    statement.executeQuery(
        "SELECT id FROM users WHERE name = '" + userInput + "'");
}
```

Suppose `userInput` can be client-controlled and the method runs on a feasible path. Data flows from source through concatenation into **SQL text**, reaching `Statement.executeQuery(String)`. That is a **positive control** for a SQL injection rule with proper source/sink models.

### 7.2. Parameterized SQL Is Safe for This Risk Class

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

static void safeSearch(Connection connection, String userInput)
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

With a fixed SQL template and data passed via placeholders, `userInput` **is never concatenated into SQL syntax**. This is a **negative control for value-level SQL injection**, not a reason to disable SQL injection across the entire file.

### 7.3. Beware Dynamically Built SQL Structure

```java
static void dynamicOrder(Connection connection, String requestedColumn)
        throws SQLException {
    String sql = "SELECT id, name FROM users ORDER BY " + requestedColumn;
    try (PreparedStatement query = connection.prepareStatement(sql);
         ResultSet rows = query.executeQuery()) {
        while (rows.next()) {
            System.out.println(rows.getLong("id"));
        }
    }
}
```

**`prepareStatement` does not sanitize pre-concatenated SQL text.** `requestedColumn` controls column/query structure, so this remains a **positive control that must report** if the source is untrusted and reachable. A policy saying "ignore any call using `PreparedStatement`" would mask real bugs.

### 7.4. An Infeasible-Path Exception Must Keep Adjacent Sinks Active

```java
static void twoSqlPaths(Statement statement, String input, int access)
        throws SQLException {
    if (access <= 0) return;

    if (access < 0) {
        statement.executeQuery(
            "SELECT id FROM users WHERE name = '" + input + "'");
    }

    if (access > 0) {
        statement.executeQuery(
            "SELECT id FROM orders WHERE owner = '" + input + "'");
    }
}
```

At the **first** sink, path condition is `access > 0 ∧ access < 0`, which is **UNSAT**. If the analyzer still warns of SQL injection there, that finding can be excluded **by exact location and proof**. At the **second** sink, `access > 0` is **feasible**, and SQL text still concatenates untrusted data: **it must still be detected**.

A method-wide suppression on `twoSqlPaths` hiding **both sinks** clearly illustrates an **overbroad** exception. Proper tests verify the first sink is excluded while the second **stays visible/blocking**. If the tool improves to prove the first sink infeasible and emits no raw finding, **delete the obsolete exception** rather than demanding a false positive keep firing.

### 7.5. Why Exploit Payloads Are Not the Sole Criterion

A sample string may trigger a SQL syntax error or database test, yet one dynamic test does not cover every input or driver. Static analysis tests aim to verify **source–propagation–sink and path conditions** are modeled accurately. Dynamic testing can corroborate witnesses, yet **never replaces** checking whether suppression policies lose findings on other paths.

## 8. Nullness Case Study: Safe Guards, False Positives, and Real NPEs

### 8.1. Negative Check for Control-Flow Analysis

```java
static int guarded(String text) {
    if (text == null) {
        return 0;
    }
    return text.length();
}
```

The path to `text.length()` satisfies `text != null`. An analyzer understanding `if` branches and Java semantics should not report NPE at **that exact dereference**. If a tool still warns due to missing refinement, it can be triaged as an FP; even better is fixing the rule/model, because isolated suppressions do not improve reasoning elsewhere.

### 8.2. Positive Check for the Same Rule

```java
static int unguarded(String text) {
    return text.length();
}
```

If entry points permit `text == null`, a feasible NPE path exists. This positive control should appear in reports for a *possible null dereference* rule. If the analyzer checks only call sites passing `NonNull` and proves it, results may differ—so **define fixture preconditions explicitly**.

### 8.3. Valid Guard Followed by State Mutation

```java
static int changed(String text, boolean reset) {
    if (text == null) return 0;
    if (reset) text = null;
    return text.length();
}
```

With `text = "ready"` and `reset = true`, `text = null` causes a real NPE. A policy assuming "every method starting with a null guard is safe" masks a real bug. Pairing **`guarded` silent, `changed` warning** tests whether exceptions rely on **exact path conditions** or an overly broad syntactic pattern.

### 8.4. Short-Circuiting: Nearly Identical Code, Different Behavior

```java
static boolean withShortCircuit(String text) {
    return text != null && text.length() > 0;
}

static boolean withoutShortCircuit(String text) {
    return text != null & text.length() > 0;
}
```

In Java, `&&` evaluates the right side only when the left is `true`; boolean `&` evaluates **both sides**. With `text == null`, the first returns `false`, while the second throws NPE. This **negative/positive** pair tests whether the checker understands semantics; suppressing "expressions containing `text != null`" can hide the `&` bug.

### 8.5. Runtime Checks Do Not Mean a Method Never Throws

```java
static int failFast(String text) {
    java.util.Objects.requireNonNull(text, "text");
    return text.length();
}
```

Along the **normal** continuation after `requireNonNull`, dereferencing never receives `null`. Yet calling `failFast(null)` **intentionally throws NPE** at the guard. A rule checking "all inputs handled without exceptions" must not share an oracle with one checking "unguarded dereference." **The same code can pass one rule and fail another**; bind every exception to its exact rule ID and meaning.

## 9. Common Suppression Mechanisms and What to Test

There is no single suppression mechanism across all Java analysis products. Common forms include:

| Mechanism | Conceptual Example | Risk to Catch with Tests |
| --- | --- | --- |
| **Tool annotation** | Annotation marking method/statement per checker convention. | Hides more rules than intended or fails to affect the right tool. |
| **Comment suppression** | Comment read by analyzer to skip finding on adjacent line/block. | Code shifts cause comment to cover new statements or broaden scope. |
| **Finding-level waiver** | Approving a specific issue/fingerprint on server or policy file. | Fingerprints shift, mismatching issues or nearby new ones. |
| **File/path exclusion** | Excluding `**/generated/**` from scans. | Real risky files reside inside the excluded pattern. |
| **Rule disable** | Turning off SQL injection rule in certain modules. | Zero positive detection across the entire module. |
| **Baseline/differential scan** | Not blocking pre-existing issues; failing only on new ones. | New bugs mis-mapped onto old issues. |
| **Severity/quality-gate filter** | Low warnings display yet do not fail builds. | Mandatory-policy bugs reclassified to bypass CI. |

**Testing principle:** look past the feature name. Observe **raw findings, effective findings, and gate outcomes** where supported. If a product does not export raw findings separately, run **a control scan without suppression** in an isolated test project alongside **a policy scan with suppression**, if supported. Confirm both share **identical analyzer version, classpath, and entry points**. If separation is impossible, state **verification bounds honestly** rather than claiming post-policy reports prove detection.

### 9.1. Java's `@SuppressWarnings` Has Limited Reach

```java
import java.util.ArrayList;
import java.util.List;

static List<String> legacyCast(List raw) {
    @SuppressWarnings("unchecked")
    List<String> typed = (List<String>) raw;
    return typed;
}
```

`@SuppressWarnings("unchecked")` targets a category of **compiler warnings** about generic casts when recognized by the compiler. It **does not mean** SQL injection, NPE, or arbitrary SAST rules are suppressed. Some products accept custom suppression keys; others do not. Check **specific checker docs and versions** rather than assuming every tool honors every `@SuppressWarnings` value.

Adding another warning near the suppressed site serves as a **scope positive control**: the other rule still triggers if valid and supported.

### 9.2. `@SuppressWarnings("all")` or Wildcards Can Cause Blind Spots

Some tools support class-level suppressions or rule-group wildcards with varying reach. Broad exceptions cut warning totals fast yet destroy proof that the checker still detects real bugs. If forced by generated-code constraints, maintain **positive controls both inside and outside the scope** and clearly document what code lost protection.

### 9.3. Suppression Does Not Alter Runtime Semantics

```java
static int stillUnsafe(String s) {
    return s.length();
}
```

Even if an analyzer ignores NPE on that line, `stillUnsafe(null)` still throws NPE at runtime. **Suppression alters only checking/reporting decisions**, unless a specialized tool uses code rewriting. Never treat suppression as a bug fix.

## 10. Excluding Whole Folders or Generated Code Needs a Dedicated Policy

A rule like "skip everything under `generated/`" sounds reasonable because files get regenerated. Yet generated code can carry real bugs or propagate source data through a mapper to a sink.

```java
class RequestDto {
    String filter;
}

class QueryDto {
    String sqlFilter;
}

// Imagine this mapper implementation is build-generated:
static QueryDto map(RequestDto input) {
    QueryDto output = new QueryDto();
    output.sqlFilter = input.filter;
    return output;
}
```

If `input.filter` comes from HTTP and `output.sqlFilter` later gets concatenated into SQL text, **taint still flows**. Code generation never sanitizes data automatically. If the analyzer drops all generated code from the **call graph**, it loses propagation edges and misses sink bugs in hand-written code.

### 10.1. Three Distinct Exclusion Levels

| Policy | Potential Benefit | Risks to Examine |
| --- | --- | --- |
| Do not report findings **inside** generated files, yet still analyze bodies/summaries | Avoids demanding manual edits to generated code. | Real bugs in generated code won't block builds; need generator fix channel. |
| Exclude generated source from scan targets while keeping mapper bytecode/models | May preserve partial data flows. | Stale summaries or version-mismatched bytecode artifacts. |
| Exclude generated code entirely from models | Lighter scans. | Missing targets, data-flow, sinks, causing **false negatives**. |

These three levels need not appear as three checkboxes in one product; they are an **impact taxonomy**. When choosing a policy, require the analyzer to still detect **a positive bug flowing through a generated mapper** if that falls inside required protection scope.

### 10.2. Fix the Generator Source, Not the Generated File

When a real finding lives in generated code, manual edits to the output file can be overwritten on the next build. Locate the **schema, template, annotation processor, generator, or configuration** producing it; fix the generation source or upgrade the library, then **regenerate and rerun both positive and negative tests**.

### 10.3. Reflection and Frameworks Can Break Exclusion Assumptions

A class excluded as "unused" in test configs may be loaded in production by **Spring containers, `ServiceLoader`, or `Class.forName`**. Likewise, a controller with no direct call from `main` still receives HTTP inputs. Align scope with **profiles, class loaders, plugin sets, and entry points**; never treat the absence of a source call edge as proof a class never runs.

## 11. Baselines and "Block Only New Findings" Policies

Baselining is a common way to introduce static analysis into legacy projects with technical debt. It focuses effort on bugs from new pull requests, yet **must never become an indefinite ignore list**.

### 11.1. Distinguish Three Finding Sets

```text
BASELINE: issues that existed and were recorded at the base commit.
CURRENT:  issues detected by the analyzer on the current revision.
NEW:      CURRENT issues not recognized by policy as baseline issues.
```

Implementations may use fingerprints, locations, data flows, or sophisticated matching. Matching solely by **line numbers** is brittle since refactoring shifts lines.

### 11.2. Test Baselines with Two Adjacent Bugs

Suppose the base commit has an NPE finding in `LegacyService.read`. Policy temporarily avoids blocking that old finding. In a new PR, an author adds **a new unguarded dereference** nearby:

```java
static int existingLegacy(String oldValue) {
    return oldValue.length(); // old baselined finding, not yet fixed.
}

static int newlyAdded(String newValue) {
    return newValue.length(); // new finding: must be detected/blocked.
}
```

Tests must confirm **`existingLegacy`'s finding follows baseline handling** while **`newlyAdded`'s finding is classified as new**. If both collapse into one fingerprint or a file-wide wildcard baseline matches both, the test must FAIL even if CI previously stayed green.

### 11.3. What If an Old Finding Is Fixed?

Once `existingLegacy` gains a guard and its raw finding vanishes, **prune the corresponding baseline entry** if supported to prevent "phantom debt." If a similar bug reappears later, evaluate it as a **new finding**, unless evidence proves the same event and governance rules permit otherwise.

### 11.4. Baseline Differs from Accepted Risk

A baseline typically captures a **debt snapshot at a point in time**, not necessarily individual risk acceptance records. For high-severity security bugs, organizations may require **separately approved exceptions**, even for baselined findings. Good policy states **which rules are baseline-eligible and which must always block**, instead of using baselines to silence all detection.

## 12. Policy Testing via *Mutation*

A strong way to verify suppressions are not swallowing real bugs is **deliberately introducing faulty variants** of a fixture in a test environment and checking whether the quality gate still catches them.

### 12.1. Three Useful Mutations

| Mutation from Safe / Excluded Case | Expected Result | What It Verifies |
| --- | --- | --- |
| Remove `if (text == null) return` before dereference. | NPE finding appears. | Rule detects real nullness bugs. |
| Replace `&&` with `&` in boolean guard. | NPE finding appears for null input. | Analyzer understands short-circuiting and policy is not naive text matching. |
| Replace `PreparedStatement.setString` with SQL concatenation + `Statement.executeQuery`. | SQL injection finding appears. | Source–sink model remains sensitive to risky code. |

These are **test-fixture mutations**, never suggestions to introduce bugs into production code. For every mutation, specify **inputs and execution paths** making the bug feasible, avoiding mistaking an unrelated syntax or rule warning for sufficient proof.

### 12.2. Mutation Differs from Policy Edits

A policy test may vary **policy** (widening an exception) to see if positive controls vanish. A mutation test holds **policy fixed** and varies **code** to inject real bugs. Both probe **gaps in quality guardrails**, testing different mechanisms.

### 12.3. Tests Should Fail for the Right Reason

If a real NPE fixture **is not reported** because the analyzer never ran or missed classpath, the **test FAILs**, yet that is not proof of an overbroad suppression. Triage asks two questions:

```text
1. Did the analyzer detect the bug in raw findings?
2. If yes, did policy keep the bug in effective findings and fail the gate?
```

- **Q1 = No:** check disabled rules, entry points, models, bytecode, timeouts, or analyzer FNs.
- **Q1 = Yes, Q2 = No:** check suppressions, baselines, severity filters, or quality gates.
- **Both = Yes:** positive control passes, though negative-control exceptions still need separate verification.

## 13. Designing a Fixture Suite with Oracles Independent of Current Tool Output

An **oracle** is the expected test outcome derived from **semantics and policy requirements**, rather than snapshotting the current analyzer's output.

### 13.1. Illustrative Test Layout

```text
fixtures/
  nullness/
    guarded-safe.java            SAFE_NO_RAW_FINDING
    unguarded-bug.java           DETECTED_AND_BLOCKED
    correlated-fp.java          EXCLUDED_BY_POLICY (if analyzer emits FP)
    neighboring-bug.java        DETECTED_AND_BLOCKED
  sql/
    prepared-value.java         SAFE_NO_RAW_FINDING
    statement-concat.java       DETECTED_AND_BLOCKED
    unreachable-sink.java       EXCLUDED_BY_POLICY (if raw FP persists)
    reachable-neighbor.java     DETECTED_AND_BLOCKED
  policy/
    exceptions.example.yml      PSEUDO-POLICY
```

**This is a conceptual layout, not a requirement to create files alongside this lesson.** Filenames simply show how to separate fixtures in a test project. When the analyzer improves enough not to report an FP on `correlated-fp`, the oracle can verify **raw absence + stale exception removed**, instead of demanding the analyzer keep emitting false alarms.

### 13.2. Expected-Findings Template with Explicit Identities

```yaml
# PSEUDO-TEST-SPEC: not a standard SAST tool schema.
fixtures:
  - id: npe-unguarded-bug
    rule: NULL_DEREFERENCE
    expected_raw: PRESENT
    expected_effective: PRESENT
    expected_gate: FAIL
  - id: npe-correlated-fp
    rule: NULL_DEREFERENCE
    expected_raw: OPTIONAL
    expected_effective: ABSENT
    expected_gate: NOT_FAIL_FROM_THIS_FINDING
  - id: sql-reachable-neighbor
    rule: SQL_INJECTION
    expected_raw: PRESENT
    expected_effective: PRESENT
    expected_gate: FAIL
```

`OPTIONAL` on the FP case lets the analyzer improve and eliminate the spurious path automatically. However, `expected_effective: ABSENT` **is not enough** to pass if the file was skipped or the analyzer failed to run: the runner must verify **the fixture was analyzed**, or at least state limits on available evidence.

### 13.3. Oracles Must Not Rely on Fragile Line Numbers

Adding a header comment to `guarded-safe.java` shifts line numbers of spurious NPEs. Test matchers should prefer **fixture IDs, rule IDs, methods, sinks, or managed fingerprints** over brittle raw line numbers. When line numbers are forced by tool limits, add adjacent test cases to catch shifted suppressions.

### 13.4. Verification Order Matters

A useful pipeline:

```text
Compile fixtures / build generated code
    -> confirm analyzer inputs and enabled rules
    -> run analyzer; inspect raw findings and incomplete status
    -> apply exception policy
    -> verify excluded cases and required cases
    -> evaluate quality gate against expected outcome
    -> archive result artifacts for regression comparison
```

For a positive control intentionally containing a bug, **gate failure is the right result for that fixture**; the test wrapper must confirm failure came from **the expected rule**, not a syntax error or missing scanner binary. In CI, the wrapper converts "caught expected failure" into a **test PASS**, while failing the pipeline if the scanner misses the required bug.

## 14. CI Integration: Check Both Sides Before Turning Green

### 14.1. Conceptual Pipeline Pattern

```text
Stage A: Build/test fixtures
  Unexpected compile failure              -> FAIL

Stage B: Run scanner (policy test scope)
  Scanner failed / timed out              -> INCOMPLETE or FAIL
  Missing files, rules, or dependencies   -> INCOMPLETE or FAIL

Stage C: Evaluate negative controls
  Excluded case still blocks              -> FAIL (broken policy)
  Safe case emits false finding           -> FAIL (precision issue, triage)

Stage D: Evaluate positive controls
  Real bug missing from raw findings      -> FAIL (detection capability)
  Raw finding masked by policy            -> FAIL (overbroad exception)
  Finding fails to trip gate              -> FAIL (broken quality gate)

Stage E: Publish coverage + evidence
  Report PASS only when all conditions above hold.
```

Not every scanner separates **raw vs. effective**. Where unavailable, run **a control scan without suppressions** in an isolated test project alongside **a policy scan with suppressions**, if supported. Ensure both use **identical analyzer versions, classpaths, and entry points**. If separation is impossible, state **verification bounds honestly** rather than claiming post-policy reports prove detection.

### 14.2. Beware `|| true` or Ignored Exit Codes

A build script might accidentally write:

```bash
# Anti-pattern example: always continues even if analyzer errors.
static-analyzer scan || true
```

Then CI turns green even when the analyzer found bugs or crashed. **This is illustrative shell syntax**, not a real tool named `static-analyzer`. Policy tests must check **actual exit codes**, report integrity, and expected rules rather than seeing a `0` shell exit.

### 14.3. Baselines and PR Diffs Must Separate Detection from Blocking

Some projects only fail on findings **newly introduced in changes**, due to large legacy backlogs. Then **raw findings can still contain old bugs**; the policy stage decides whether they block the PR. Tests should place one baselined old bug next to one new bug of the same rule. If neither blocks, **baseline matching may be too broad** or changed-region detection is broken.

### 14.4. Result Statuses to Distinguish

| Status | Meaning | Suggested Action |
| --- | --- | --- |
| `POLICY_TEST_PASS` | Exclusions match properly and positive controls still trigger/block. | Proceed with corresponding workflow. |
| `EXCLUSION_NOT_APPLIED` | Expected-excluded case still blocks. | Check IDs, scope, fingerprints, and policy config. |
| `REQUIRED_FINDING_MISSING` | Positive control absent from raw findings. | Check rule enablement, coverage, models, analyzer. |
| `REQUIRED_FINDING_SUPPRESSED` | Analyzer caught bug yet policy hid it. | Narrow exception immediately; do not just bump scan budget. |
| `GATE_NOT_ENFORCED` | Effective finding present yet CI passed. | Fix quality gate / exit policy config. |
| `ANALYSIS_INCOMPLETE` | Timeouts, skipped files, unresolved deps, crashes. | Do not claim safe; fix coverage. |

These labels are a **conceptual testing status model**, not built-in names in every tool.

## 15. Hands-On Java Program: One Exact Exception and One Overbroad Exception

We can simulate **policy filtering of findings** without a specific SAST product. This program uses JDK only (Java 8+); `raw` is **hypothetical input findings**, not output from a real analyzer. Its goal is showing **how tests catch overbroad suppressions**.

Save as `PolicyScopeDemo.java`:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.function.Predicate;

public class PolicyScopeDemo {
    static final class Finding {
        final String id;
        final String rule;
        final String file;

        Finding(String id, String rule, String file) {
            this.id = id;
            this.rule = rule;
            this.file = file;
        }
    }

    static boolean contains(List<Finding> values, String id) {
        for (Finding f : values) {
            if (f.id.equals(id)) return true;
        }
        return false;
    }

    static void require(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    static List<Finding> filter(List<Finding> raw,
                                Predicate<Finding> exclude) {
        List<Finding> effective = new ArrayList<>();
        for (Finding f : raw) {
            if (!exclude.test(f)) effective.add(f);
        }
        return effective;
    }

    public static void main(String[] args) {
        List<Finding> raw = Arrays.asList(
            new Finding("FP_CORRELATED", "NULL_DEREFERENCE", "Report.java"),
            new Finding("TP_NEIGHBOR", "NULL_DEREFERENCE", "Report.java"),
            new Finding("TP_OTHER_RULE", "SQL_INJECTION", "Report.java"),
            new Finding("TP_OTHER_FILE", "NULL_DEREFERENCE", "Order.java")
        );

        boolean broad = args.length > 0 && "broad".equals(args[0]);

        Predicate<Finding> precise = f ->
            f.id.equals("FP_CORRELATED")
            && f.rule.equals("NULL_DEREFERENCE")
            && f.file.equals("Report.java");

        // Wrong policy: drop every finding of rule NULL_DEREFERENCE.
        Predicate<Finding> tooBroad = f ->
            f.rule.equals("NULL_DEREFERENCE");

        List<Finding> effective = filter(raw, broad ? tooBroad : precise);

        require(contains(raw, "TP_NEIGHBOR"),
                "Detection fixture missing in raw findings");
        require(!contains(effective, "FP_CORRELATED"),
                "Expected excluded case was not removed");
        require(contains(effective, "TP_NEIGHBOR"),
                "A real NPE next to the exception was suppressed");
        require(contains(effective, "TP_OTHER_RULE"),
                "A different rule in the same file was suppressed");
        require(contains(effective, "TP_OTHER_FILE"),
                "A real NPE in another file was suppressed");

        System.out.println("PASS: excluded finding is hidden");
        System.out.println("PASS: three required findings remain visible");
    }
}
```

### 15.1. Running Intentionally Passing and Failing Modes

```bash
javac PolicyScopeDemo.java

# Precise policy: expected PASS.
java PolicyScopeDemo

# Overbroad policy: expected AssertionError, non-zero exit code.
java PolicyScopeDemo broad
```

Expected output with **precise** policy:

```text
PASS: excluded finding is hidden
PASS: three required findings remain visible
```

With argument `broad`, the test **does not** reach the two PASS lines; it throws `AssertionError` with message:

```text
A real NPE next to the exception was suppressed
```

The runtime may also print a stack trace (with filename/line) depending on JDK. What matters is **test failure triggers at the positive control**, not the exception case. Checking only that `FP_CORRELATED` disappeared lets both the right and wrong policies pass.

### 15.2. This Simulation Does Not Prove Real Analyzer Detection

`raw` above is hardcoded. It tests **policy-filtering logic**, yet **does not test** CFG, taint, NPE, or classpath analysis of a real SAST engine. For CI assurance, pull findings from **actual scans** verifying the scanner handles **dangerous fixtures** as expected.

A complete test needs two controlled inputs:

1. **Java fixtures with real bugs**, compiled/scanned in a defined config to emit expected raw findings.
2. **Policy**, applied to those raw findings; tests verify required findings stay in effective findings and fail the gate.

### 15.3. What If the Tool Does Not Separate Raw Findings?

Run **two control scans** in an isolated test project if the product permits: one without exceptions to confirm rules catch real bugs, and one with exceptions to verify the specific finding drops while positive controls stay active. Ensure **both runs share identical analyzer versions, classpaths, and entry points**. If impossible, state **verification bounds honestly** rather than claiming post-policy reports alone verified the detection layer.

## 16. Testing Both Policy and Analyzer on Version Upgrades

Tool/JDK/library upgrades can alter **raw findings**, **fingerprints**, or **rule meanings**. For instance, a newer analyzer might prove `flag == 1 ⇒ message != null` and stop emitting the old FP; the matching exception then becomes **unnecessary**. Or a scanner update might alter SQL taint tracking via `StringBuilder`, causing a previously caught positive fixture to vanish.

### 16.1. Reasonable Comparison Guide

| Before Upgrade | After Upgrade | What to Verify |
| --- | --- | --- |
| Suppressed FP | Raw FP vanishes via smarter analyzer | Remove/review old exception, check positive controls still trigger. |
| Required TP reported | Required TP still reported | Verify exact rule, sink, and gate still match; not just total count. |
| Required TP reported | Required TP disappears | Triage rule/model/scope regression before approving. |
| Finding shifts ID/fingerprint | Baseline fails to match or mismatches | Audit identity/scope; never add wildcards just to keep CI green. |
| No rule existed | New tool finds valid issues | Review rather than bulk-suppressing just because counts rose. |

### 16.2. Outputs Should Be Reproducible

Archive alongside reports (per workflow) at least **source revision**, JDK, tool + version, ruleset, library models, classpath/module path, generated artifacts, entry points, analysis budgets, exception sets, and baseline versions. This distinguishes **code-quality changes** from **analyzer scope or behavior changes**.

### 16.3. Mutation Tests Catch Disabled Rules

When a checker is upgraded and finding counts drop, run **a real NPE fixture** and **a real SQL injection fixture** in a test environment. If both also vanish from raw findings, investigate immediately even if lower warnings on product code look pleasant.

Do not jump to "analyzer regression" if fixture preconditions changed or rules were unconfigured: results may stem from **environment or policy differences**, which test runners should surface clearly.

## 17. Exception Governance: More Than Technical Configuration

### 17.1. Distinguish Accepted Bugs from False Alarms

Teams should use **distinct reason labels**:

- **`FALSE_POSITIVE`**: proof exists that the error path is infeasible or the rule misread code/environment in the stated scope.
- **`ACCEPTED_RISK`**: error path or hazard may be real, yet deferred/permitted via governance workflows and compensating controls.
- **`OUT_OF_SCOPE`**: code/property sits outside explicitly declared scan scope, carrying no safety guarantee.
- **`BASELINED`**: existing finding managed as technical debt, not yet fixed.

These labels are **conceptual categories**. Never relabel difficult findings as "false positive" just to polish KPIs.

### 17.2. Exception Lifecycle

```mermaid
flowchart TD
    A["Warning needs exception"] --> B["Triage and write evidence"]
    B --> C{"FP, risk, or out-of-scope?"}
    C --> D["Bound rule, location, entry, and expiry"]
    D --> E["Create negative and positive controls"]
    E --> F{"Two-sided CI tests PASS?"}
    F -- "No" --> G["Narrow/fix policy or model"]
    G --> E
    F -- "Yes" --> H["Review/approve per policy"]
    H --> I["Monitor across code, tool, config edits"]
    I --> J["On expiry: remove, renew with proof, or fix"]
```

### 17.3. Owner and Expiry Do Not Replace Evidence

Filling `owner` and `review_by` avoids ownerless exceptions, yet **is not enough** to prove validity. Every renewal must verify **code behavior hasn't changed, scope still fits, tools haven't resolved it, positive controls still pass**, and for accepted risks, mitigations remain active.

### 17.4. Security Exceptions Must Track Risk Effectiveness

A real SQL injection does not turn harmless with a waiver. When code concatenates client values directly into SQL, prioritize **fixing with parameterization**. Temporary exceptions must follow defined risk-acceptance workflows and **must never disable detection of new SQL injections** in the same module.

## 18. Troubleshooting Table When an Exception Turns CI "Green"

| Symptom | Why Dangerous | Corrective Check |
| --- | --- | --- |
| Only negative tests, no required findings | Whole rule could be off while tests still pass. | Add positive control of same rule near suppressed region. |
| Tests check only final exit code | Scanner may not have run or script swallowed exit code. | Verify scan success, raw reports, and gate reasons. |
| Wildcard `**/*` or package exclusions | Can mask other sinks in the same scope. | Test real bug **inside** the wildcard region. |
| FP excluded yet other findings disappear | Scope or fingerprint matching is too broad. | Check rule/location/identity per finding individually. |
| Expected `@SuppressWarnings` to stop SAST | Tool may ignore that annotation/key. | Check tool-specific docs and test actual effect. |
| Baseline auto-updates every PR | New bugs get accepted as old debt. | Test that new findings are never masked by baseline. |
| Generated sources skipped completely | Can lose propagation or sinks. | Test source→sink paths flowing through generated mappers. |
| Tool reports `0 findings` with timeouts | Unscanned code cannot be assumed safe. | Fail/mark incomplete; add diagnostics. |
| Changing severity makes gate green | Rule still emits yet fails to block required bugs. | Check both finding presence and gate FAIL. |
| Counting only total findings | Hides which findings vanished and why. | Compare issue identities, rule types, and path evidence. |

A **narrow** exception focuses effort on real issues; an **overbroad** exception cuts false alarms while destroying vital signal. Require **two-sided evidence** before merging policy edits.

## 19. Self-Check Exercises: Proving Both Excluded and Required Cases

For each exercise, design at least **one negative test and one positive test**, identify the verification layer (*raw finding, effective finding, quality gate*), and then check the answers. Snippets are standalone fixtures; compiling in practice requires wrapping classes and imports/dependencies.

### Exercise 1 — Why Testing Only the Exception Is Insufficient

A configuration disabling the entire `NULL_DEREFERENCE` rule removes a spurious finding in `ReportBuilder.render()`. Current tests check only "no finding in `render()`." Why can this test still PASS under a broken policy? Add a positive control.

### Exercise 2 — Infeasible SQL Path and Adjacent Path

```java
static void check(Statement stmt, String input, int level)
        throws SQLException {
    if (level <= 0) return;
    if (level < 0) {
        stmt.executeQuery("SELECT * FROM users WHERE name='" + input + "'");
    }
    if (level > 0) {
        stmt.executeQuery("SELECT * FROM orders WHERE owner='" + input + "'");
    }
}
```

Suppose `input` is an untrusted source. Which sink is infeasible, and which must warn? Is a method-wide suppression appropriate?

### Exercise 3 — Checking Guards and Reassignments

```java
static int read(String value, boolean clear) {
    if (value == null) return 0;
    if (clear) value = null;
    return value.length();
}
```

Can the warning at `value.length()` be suppressed merely because the method has a null guard? Give a failing input and a properly guarded negative control.

### Exercise 4 — Short-Circuiting Is a Semantic Boundary

```java
boolean a(String s) { return s != null && s.length() > 0; }
boolean b(String s) { return s != null & s.length() > 0; }
```

With `s = null`, which function throws NPE? Why is a suppression matching the substring `s != null` overbroad?

### Exercise 5 — Baselines and New Findings in the Same File

A file already has a baselined NPE from last month. A new PR adds another NPE in an adjacent method. Policy blocks only new findings. State oracles for both old and new findings. Why is file-wide baseline matching dangerous?

### Exercise 6 — Accepted Risk Is Not a False Positive

A legacy API still concatenates HTTP data into SQL. The team temporarily accepts the risk under approval. Which reason label applies? What is the most important positive control?

### Exercise 7 — Compiler `@SuppressWarnings` vs. All SAST

```java
@SuppressWarnings("unchecked")
static java.util.List<String> cast(java.util.List raw) {
    return (java.util.List<String>) raw;
}
```

From this annotation alone, can we conclude a SQL injection rule in the same class is suppressed? How would you verify effectiveness?

### Exercise 8 — Generated Code Excluded from Scope

A generated mapper copies `request.name` from an HTTP DTO to `query.name`. Application code then concatenates `query.name` into `Statement.executeQuery`. If policy drops mapper implementations from the data-flow model, what can happen? Which steps must the positive test exercise?

### Exercise 9 — `PreparedStatement` and SQL Structure

```java
String sql = "SELECT id FROM users ORDER BY " + userColumn;
PreparedStatement ps = connection.prepareStatement(sql);
```

Can SQL injection warnings be excluded solely because `PreparedStatement` appears? What form should the negative control for parameterized SQL values take?

### Exercise 10 — Testing Raw vs. Effective Findings

The analyzer emitted a real NPE finding in the raw report. Post-policy, it vanished from the effective report and CI passed. At which layer is the fault? If the raw report itself lacked the finding, how does investigation differ?

### Exercise 11 — CI Checks Only Exit Code

A script runs `scanner scan || true` and checks `exit code == 0`. Can it prove rules still block real bugs? Propose two additional conditions.

### Exercise 12 — Analyzer Upgrade Eliminates the FP

A newer analyzer proves `status == 1 ⇒ text != null`, so the old raw FP disappears. The old test demands "FP finding suppressed" and FAILs because no issue was found to suppress. How should tests/policy be updated without losing required cases?

### Exercise 13 — Reflection and Different Entry Points

A class is excluded because `main` never calls it explicitly, yet production uses `Class.forName` to load and invoke it with client input. Can we conclude the class is truly out of runtime scope? What test is needed?

### Exercise 14 — Line-Number Exceptions

An exception binds to line 42. After refactoring, the old finding shifts to line 43 while line 42 gains a new NPE. What happens to suppression? Choose one way to improve stability and one positive control.

### Exercise 15 — Positive Control Placed Outside the Wildcard

Policy excludes all findings in `src/main/java/legacy/**`. The team creates a positive control in `src/test/java/`. Tests see the `src/test` finding still reports and declare policy safe. Why is that conclusion incomplete?

### Exercise 16 — `UNKNOWN` Results and Zero Findings

CI reports `0 effective findings`, yet the scan had 2 unresolved library targets and 14 paths cut off by timeout. Can you declare "module proven bug-free"? What status applies and which tests are impacted?

### Exercise 17 — Gate Passes Despite Finding Present

Both raw and effective reports list `SQL_INJECTION` on a mandatory-blocking fixture, yet CI turns green because severity changed from High to Info. Has the positive control passed? Which layer must be fixed?

### Exercise 18 — Multiple Rules in One File

An NPE finding is proven FP; the same file contains a real `SQL_INJECTION` finding. The team proposes suppressing all rules in that file to eliminate the NPE. Write exact exception matching conditions and the expected outcome for SQL injection.

<details>
<summary>Answers and Explanations</summary>

1. Because disabling the whole rule also makes the spurious finding vanish. Add `unguarded(String s) { return s.length(); }` with a nullable entry; require raw NPE finding presence and gate failure even while `render()`'s exception stays active.
2. With the initial guard, the path to the first sink has PC `level > 0 ∧ level < 0`, **UNSAT**. The second sink has a **feasible** path `level > 0` concatenating input into SQL. Exclude only the first sink if the analyzer hasn't proven it infeasible; method-wide suppression hides the real bug at the second sink.
3. No. With `value = "ok", clear = true`, `value = null` after the guard causes NPE at `length()`. Negative control: `if (value == null) return 0; return value.length();` with no reassignment.
4. `a(null)` returns `false` thanks to `&&`. `b(null)` throws NPE because `&` evaluates the right side. Having text `s != null` alone does not prove safety; analyze **operators and evaluation order**.
5. Old baselined findings may not block under policy yet must stay tracked as legacy debt; **new** findings must appear and block. File-wide baselines can mask new findings.
6. Label `ACCEPTED_RISK`, not FP. Specify owner, expiration, and mitigations. Positive control: a new SQL injection **of the same rule, near or inside the module** must still be caught/blocked.
7. No. `@SuppressWarnings("unchecked")` normally concerns compiler generic-cast warnings; SAST rules depend on the tool. Verify via rule docs and test a SQL injection fixture in the same class: findings must appear in raw/effective when the rule is enabled without a matching exception.
8. **Taint propagation can be lost**, missing SQL injection at the sink. Positive control: HTTP source → generated mapper → query DTO field → SQL concatenation → `Statement.executeQuery`, requiring raw finding and gate block.
9. No. `userColumn` is concatenated into **SQL structure** prior to `prepareStatement`. Negative control: constant SQL template with `?` placeholder, passing values via `PreparedStatement.setString(1, input)` without string concatenation.
10. If raw had it yet effective lacked it, inspect **suppressions/baselines/filters**; if effective had it yet the gate passed, inspect **quality gates**. If raw lacked it, inspect rule enablement, scope, entry points, library models, analyzer bounds, and FNs.
11. No. `|| true` can swallow failures. Verify the scanner actually executed and analyzed fixtures, required raw findings match expected rule/sink, findings stay in effective output, and the gate genuinely fails per policy.
12. Once the raw FP vanishes, **delete the obsolete exception** or update the oracle to permit raw FP absence while still requiring positive findings to appear and block. Never manufacture fake FPs just to keep suppression tests green.
13. No. Reflection loads classes outside static call graphs. Include target artifacts, class-loader config, and a fixture invoking the target behavior via `Class.forName`, then check raw/effective reports.
14. Line-based suppression can **stop hiding the old finding** and **wrongly hide the new one**. Prefer narrow matching on rule + method + issue identity/fingerprint (if supported) and verify a new NPE nearby still warns.
15. A positive control outside the wildcard proves only that the rule runs **outside excluded scope**. Place a real bug **inside `legacy/**` outside the exception rationale**; if policy cannot tell them apart, acknowledge the entire region lacks protection and revisit policy design.
16. No. Outcome is `INCOMPLETE`/`UNKNOWN` for uninspected areas. Positive controls may FAIL due to missing scope/coverage; never mark code safe. Model unresolved calls, tune limits, or report coverage gaps.
17. **Not fully passed.** Detection may pass and suppressions didn't mask it, yet **the quality gate failed to block**. Fix severity threshold/exit policy and test gate FAIL on mandatory fixtures.
18. Match exact **NPE rule + specific location/fingerprint + rationale**; never suppress all rules on the file. The separate SQL injection must remain in raw findings, effective findings, and block CI per policy.

</details>

## 20. Summary: An Exception Is Trustworthy Only While Detection Guardrails Stay Active

**Excluded cases** and **cases that must still be detected** are **complementary testing obligations**. For every suppression, file exclusion, baseline, or severity/rule change, prove the exception matches **the exact scope**, while keeping a **positive control with a real bug of the same kind as close to the exception boundary as possible**. Zero warnings or green CI never prove safety when scanners failed to run, rules are off, or analysis stayed incomplete.

In Java, build oracles from **feasible control paths, nullness states, source–sink flows, and API semantics**. Separate `PreparedStatement` value parameterization from concatenated SQL text; separate dereferences after true guards from NPEs possible after reassignment. When an analyzer improves and an FP stops appearing, **delete the obsolete exception** rather than forcing tests to rely on the tool continuing to emit false alarms.

When integrating static analysis into **IDE, build, and CI**, check **raw findings, effective findings, quality gates, and incomplete statuses** separately, use positive/negative fixtures and mutation tests as regression guardrails, and store evidence and policy versions for reproducibility. Good exceptions cut noise without losing real-bug detection; **that is the real success criterion**, rather than merely counting vanished findings.
