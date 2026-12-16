# Risk of Overbroad Exceptions Hiding New Violations

A Java team begins getting many warnings from a static analysis tool. To cut CI finding counts, the team adds an exception: **hide all warnings under `legacy/**`**. Weeks later, an edit in that directory concatenates untrusted data into a SQL query. The tool may still analyze the code and detect the bug—or might not even scan it, depending on config—yet the dashboard continues displaying **0 new issues**.

This is the central hazard of this lesson: an **overbroad exception** can turn a decision to accept one specific issue into a **mechanism that hides all future violations** in the same code region or under the same rule. An exception can have a valid reason, yet without explicitly defining its **target, scope, expiration, accountable owner, and regression checks**, it easily degrades analysis quality silently.

This lesson belongs to the **Policies and Exceptions** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module. It combines principles of source/bytecode static analysis, reading findings and false positives, and configuring rules, baselines, suppressions, and exemptions across IDE, build, and CI. The focus is keeping exceptions **narrow enough to accept known risks while still catching new violations**.

> **Principle:** Accepting one reviewed finding does not mean accepting **every future finding** of the same rule, file, package, or module.

## Learning Objectives

After this lesson, you can:

1. Distinguish **policy exceptions**, **suppressions**, **baselines**, **rule disabling**, **file exclusions**, and **incomplete-analysis failures**.
2. Show why rule-wide, package-wide, or wildcard suppressions can hide new bugs, including critical security flaws.
3. Design narrow exceptions keyed by **rule ID, logical finding, method/file, code version, rationale, and expiration**.
4. Preserve distinctions among **accepted findings**, **new findings**, **fixed findings**, **relocated findings**, and **unanalyzed findings**.
5. Read the impact of Java annotations, tool filters, baselines, and build settings on visible results.
6. Verify with **diffs, canaries/sentinels, negative tests, manifests, and report provenance** that exceptions do not mask new violations.
7. Design quality gates distinguishing **PASS, FAIL, and INCOMPLETE**, alongside approval, renewal, revocation, and audit workflows.

## 1. Policy, Violation, and Exception Are Three Distinct Concepts

A **policy** states what the system must comply with. A **violation/finding** is a failure to satisfy a rule condition, or a potential violation detected under the tool's model. An **exception/waiver** is a controlled decision permitting non-application of normal remediation for **one identified case**.

Example:

- Policy: "Never concatenate untrusted HTTP data directly into executed SQL."
- Finding: a data path from `request.getParameter("id")` to `Statement.executeQuery(sql)`.
- Exception: for one inspected finding with compensating controls, the team accepts the risk **for a defined period**.
- New violation: another change adds a new SQL injection path in the same file—**not automatically covered by the old exception**.

### 1.1. "Accepted" Does Not Mean "Non-Existent"

A transparent report might say:

```text
Raw findings detected:          18
Previously accepted findings:    6
New findings:                   12
Findings over current gate:      3
Analysis status:          COMPLETE
```

Those `6 previously accepted` findings are still **detected findings** (or re-identifiable by fingerprint); they do not become safe code merely because the team accepted the risk. Acceptance may be valid governance, yet **never alters the correctness of Java behavior**.

### 1.2. Do Not Confuse Analysis Exceptions with Java Exceptions

In this lesson, *exception* mainly refers to **policy exceptions**, not Java's `Throwable` or `Exception`. Still, **runtime exception paths** remain vital for resource-leak, lock-release, or control-flow rules.

For instance, a warning "stream unclosed when `read()` throws `IOException`" can be suppressed by policy; suppression **does not make `finally` or `close()` execute**.

## 2. Six Mechanisms Easily Lumped Under "Ignore Warning"

| Mechanism | What May Actually Happen | Risk When Overbroad |
|---|---|---|
| **Input exclusion** | Files/classes/modules are omitted from the analyzer | Zero chance to catch bugs in that scope |
| **Disable rule** | Detector for that bug class does not run | No results left for the disabled property |
| **Source suppression** | Annotations/comments tell the tool not to report certain findings | Can hide future findings in the same scope |
| **Report filter** | Analysis runs, yet findings are removed from reports | Dashboard hides new violations even if detected |
| **Baseline** | Identifies pre-existing findings to gate/display only new ones | Coarse fingerprints merge new bugs into old ones |
| **Policy waiver** | Process decision accepting a finding/risk | Unbound waivers expand risk beyond approved limits |

**Mechanics depend on the tool.** Some tools suppress in the rule engine; others merely filter reports. Never infer from words like `exclude` or `ignore` whether a file was parsed/scanned. Check **tool, version, and execution stage**.

### 2.1. An Empty Result Has at Least Four Explanations

```text
Report: 0 findings
    ├── Fully scanned, no findings in active ruleset
    ├── Findings exist yet masked by suppression/filter/baseline
    ├── Rule disabled or file/module excluded
    └── Analyzer incomplete, timed out, errored, or stale report
```

Only the first can be a **clean result within scope/rule limits**, and still does not prove the program is free of all bugs. The remaining three require **distinct statuses and handling**.

## 3. What Makes an Exception "Overbroad"?

An exception is overbroad when it covers **more units, rules, time periods, or changes** than the approval decision actually requires.

Examples:

- Disabling the entire `SQL_INJECTION` rule because of one tricky finding.
- Skipping all files under `**/legacy/**` because of two old warnings.
- Suppressing all rules at class level to silence one warning in one method.
- Placing `@SuppressWarnings("all")` on a module or file to stop noise.
- Baselining solely on `(rule_id, file_path)` even when **multiple distinct bugs** of the same rule can exist in one file.
- Creating a permanent waiver with no owner or re-review trigger on code edits.
- Using a severity filter to hide all "MEDIUM" findings even though some medium warnings are real bugs needing review.

### 3.1. Scope Has Multiple Dimensions

An exception can be described along independent dimensions:

\[
X=(R, L, I, V, T, O, E)
\]

where:

- `R`: rule set or rule ID.
- `L`: code location (repository, module, package, class, method, snippet).
- `I`: logical finding/issue identity or trace.
- `V`: code/ruleset version or change condition triggering re-review.
- `T`: validity timeframe.
- `O`: owner/approver.
- `E`: evidence/rationale and compensating controls.

An exception with `R=ALL`, `L=legacy/**`, `T=forever` covers **countless unexamined cases**. A good exception picks the **smallest set** matching the acceptance rationale.

### 3.2. Two Risk Axes: Breadth and Duration

| Exception | Scope | Duration | Risk |
|---|---|---|---|
| One finding in a method, expires after one review cycle | Narrow | Short | Easy to audit |
| One rule across a package, expires soon | Broad | Short | Still hides new findings during the period |
| One specific finding, no expiration | Narrow | Long | Easily becomes unreviewed debt |
| All rules in a production module, no expiration | Very broad | Long | Major control blind spot |

Risk also depends on **module/rule criticality**, change rate, deployment cadence, and other controls—not merely counting lines covered by a suppression.

## 4. Java Example: A Waiver Masks a New Authorization Bug

Suppose a tool has a custom rule requiring authorization checks' return values to be handled. Code before edits:

```java
final class AccessPolicy {
    static boolean isAdmin(String role) {
        return "ADMIN".equals(role);
    }

    static void risky(String role) {
        isAdmin(role);        // Boolean return value ignored.
        performAdminAction();
    }

    static void performAdminAction() {
        // Illustrative sensitive action.
    }
}
```

If `role` is not `"ADMIN"`, `risky` still calls `performAdminAction()`. That is the **logic bug** in the example. A checker understanding **must-use-result** contracts or a specialized authorization rule may warn, though not every analyzer knows `isAdmin` is a mandatory security check.

If the team puts an **overbroad** suppression annotation on the entire class, a new method with the same bug can go unreported:

```java
// MECHANISM ILLUSTRATION: valid syntax and keys depend on the analyzer.
// Do not copy "all" without knowing the tool's semantics.
@SuppressWarnings("all")
final class AccessPolicy {
    static boolean isAdmin(String role) {
        return "ADMIN".equals(role);
    }

    static void first(String role) {
        isAdmin(role);
        performAdminAction();
    }

    static void second(String role) {
        isAdmin(role);        // New violation risks being hidden.
        performAdminAction();
    }

    static void performAdminAction() { }
}
```

**Do not assume** `@SuppressWarnings("all")` works identically across analyzers. Standard Java annotations store a list of warning categories, yet each compiler/analyzer decides **which keys and scopes it honors**. Some tools reject `"all"` or use custom suppressions.

The key takeaway is the **nature of class-level suppression**: if a tool interprets the annotation as "ignore this rule throughout the class," a new warning in `second` can be masked even though the original exception targeted only `first`.

### 4.1. Fix the Cause Instead of Suppressing

Code implementing the illustrative logic properly:

```java
static void checked(String role) {
    if (!isAdmin(role)) {
        throw new SecurityException("Forbidden");
    }
    performAdminAction();
}
```

This alters **control-flow behavior**: for invalid roles, execution never reaches the sensitive action. That differs fundamentally from suppressing warnings.

### 4.2. "Used Return Value" Does Not Mean Policy Enforced

```java
static void stillWrong(String role) {
    boolean allowed = isAdmin(role);
    System.out.println(allowed);
    performAdminAction(); // Still unguarded.
}
```

A rule checking only "return completely ignored" stays silent here. That is a **rule limitation**, not proof authorization is right. When approving exceptions, understand **the exact property the analyzer checks**, not just the warning title.

## 5. More Severe Example: A Package Exclusion Hides SQL Injection

Suppose a service has:

```text
billing/
  src/main/java/com/acme/billing/legacy/InvoiceDao.java
  src/main/java/com/acme/billing/legacy/ReportDao.java
  src/main/java/com/acme/billing/payment/PaymentService.java
```

The team adds an illustrative config:

```yaml
# ILLUSTRATIVE: not real config for PMD, SpotBugs, or Checkstyle.
analysis:
  excludePaths:
    - "**/legacy/**"
```

Original reason: `InvoiceDao` had a resource leak warning judged a false positive. Later, `ReportDao` receives new code:

```java
import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;

final class ReportDao {
    static int count(Connection connection, String externalOwner)
            throws SQLException {
        String query =
            "SELECT id FROM invoices WHERE owner = '" + externalOwner + "'";

        int count = 0;
        try (Statement st = connection.createStatement();
             ResultSet rs = st.executeQuery(query)) {
            while (rs.next()) {
                count++;
            }
        }
        return count;
    }
}
```

If `externalOwner` comes from an untrusted HTTP request with no guard ensuring SQL syntax safety, external input is **concatenated directly into SQL**, creating a SQL injection hazard pattern.

The problem is not that `legacy` is old code; it is that an exception targeting an **entire directory** stripped **new code** in that directory from planned policy checks.

### 5.1. A Proper Direction for Fixing

Replace concatenation with parameterized **values**:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

final class SafeReportDao {
    static int count(Connection connection, String externalOwner)
            throws SQLException {
        String query = "SELECT id FROM invoices WHERE owner = ?";
        int count = 0;

        try (PreparedStatement st = connection.prepareStatement(query)) {
            st.setString(1, externalOwner);

            try (ResultSet rs = st.executeQuery()) {
                while (rs.next()) {
                    count++;
                }
            }
        }
        return count;
    }
}
```

This **separates SQL syntax from value data** via JDBC parameter binding. JDBC placeholders cannot arbitrarily substitute table or column names; if those vary by input, use an appropriate SQL-expression selection policy.

At the same time, **remove or narrow the exclusion**, otherwise the tool may still miss both fixes and future bugs.

## 6. Differences Among Method-, File-, Package-, Module-, and Rule-Level Suppression

| Granularity | Illustrative Example | Considerations |
|---|---|---|
| **Finding instance** | One specific logical issue ID | Narrowest if fingerprint is stable enough |
| **Statement/expression** | Warning at a specific call site | Easy to audit, may need updates on refactor |
| **Method** | Suppress one rule on one method | Can mask new warnings added inside the method |
| **Class/file** | Suppress warnings across a class/file | Expands blast radius over future edits |
| **Package/directory** | `**/legacy/**` | Can skip critical runtime code altogether |
| **Module/repository** | Disable a detector project-wide | Eliminates results for that bug class everywhere |
| **Rule wildcard** | "all rules" in a region | Masks unrelated bug classes beyond initial rationale |

A method-level exception **is not automatically narrow enough**. If the method is edited often or holds lots of code, a new finding of the same rule can still be masked. Pair **rule ID + logical issue identity + invalidation conditions**.

### 6.1. Moving Code Shifts an Exception's Effect

A waiver keyed by `file_path + line_number` can break after refactoring; the old warning returns. Conversely, if a new file reuses the name or the matcher is too broad, a different warning may be **mistakenly treated as accepted**.

Hence, exception records should store:

- A fingerprint capable of identifying the **logical finding**.
- The rule and associated trace/source–sink or resource state.
- Human-readable location and commit of approval.
- Rules for fingerprint changes (moved, ambiguous, new).
- A **re-review** trigger when evidence changes.

## 7. Proper Baselines: Accept Legacy Debt While Blocking New Violations

A **baseline** typically lets a team focus on **new findings** without requiring all technical debt to be fixed overnight. This can be practical for large repositories if baselines use **accurate identifiers** and are maintained.

### 7.1. Summary Example

Before PR:

```text
Known findings in baseline: 40
New findings:               0
Analysis completeness: COMPLETE
```

After PR:

```text
Known findings still present: 39
Old finding fixed:            1
New findings introduced:      2
Analysis completeness: COMPLETE
```

Correct conclusions:

- `1` old finding vanished; verify whether it was genuinely fixed.
- `39` old findings stay tracked under the baseline.
- `2` **new** findings must be evaluated and may block the PR per policy.
- Never report "0 new" just because all `41` remaining findings reside in baselined files.

### 7.2. Weak Fingerprints Cause Misattribution

Suppose a baseline uses the key:

```text
(rule_id, file_path)
```

With `ReportDao.java` already carrying one accepted SQL injection, a PR adds a **second distinct** SQL injection in the same file. Both share `rule_id` and `file_path`, so overly broad matching may treat the new warning as old.

A stronger fingerprint might consider:

```text
(rule_id,
 logical code location or symbol,
 source/propagation/sink trace,
 stable context of violation)
```

Still, richer fingerprints can also change during refactoring. No fingerprint is perfect across every tool. Policy should handle **ambiguous matches** and verify **occurrence counts**, rather than accepting every finding in a "bucket" because one baseline entry exists.

### 7.3. Invariant to Protect

If only one logical finding `F1` is accepted, when `F2` later appears in the same method:

\[
F_2 \notin \operatorname{Exception}(F_1)
\]

unless a **new decision** explicitly places `F2` inside the same accepted risk scope. This is a logical requirement, not automatically enforced by every baseline tool.

## 8. Distinguishing New, Existing, and Unanalyzed Findings

A helpful status table:

| Status | Meaning | Auto-Ignorable? |
|---|---|---|
| `EXISTING_ACCEPTED` | Previously approved logical finding | Only under valid conditions and review |
| `NEW` | Violation introduced after baseline/reference config | **No**, must triage |
| `PERSISTENT_UNACCEPTED` | Old warning lacking a valid exception | No, policy still applies |
| `RESOLVED_CANDIDATE` | Previous finding absent from valid report | Verify it was not masked |
| `MOVED/RENAMED` | Same logical issue with shifted location | Match with evidence |
| `SUPPRESSED` | Finding hidden by rule/filter | Neither auto-FP nor fixed |
| `EXPIRED_EXCEPTION` | Exception validity ended | Must re-review/renew per policy; never auto-continue |
| `UNKNOWN/INCOMPLETE` | Rule/file did not finish analyzing | Cannot infer safety from absence |

An exception should scope only **the status of an adjudicated case**, without erasing visibility into how many new violations appear.

### 8.1. Reports Must Separate Raw and Displayed Findings

```text
Raw findings:                  47
Existing accepted:             38
New findings:                   4
Unreviewed older findings:      5
Displayed in developer view:    9
Analysis status:         COMPLETE
```

Even if the dashboard shows `9`, the report should still expose `47` and the classification policy. "Displayed findings" and "all detected findings" are **two distinct metrics**.

## 9. Policy Exceptions Must Have Technical Rationale

An exception may be considered when:

1. **Proven false positive:** static path is infeasible under Java semantics, contracts, or concrete heap state.
2. **Real risk temporarily accepted:** rationale, bounded scope, approver, and compensating controls exist.
3. **Outside owned scope:** generated/vendor code evaluated through a suitable separate process.
4. **Missing analyzer model:** tool lacks ownership transfer, reflection, or framework callbacks; supplementary evidence and model-improvement plan exist.
5. **Policy mismatch:** a style rule was applied in the wrong context; adjust policy cleanly rather than suppressing ad hoc.

Reasons **insufficient** on their own:

- "Build has been red too long."
- "Too many warnings, reviewers are tired."
- "Old code doesn't need checking."
- "No tests fail."
- "Tool is noisy, this one is probably wrong too."
- "Won't fix due to deadline" without risk approval.

### 9.1. False Positives Require a Proof Path

Example:

```java
static int safeLength(String name) {
    if (name == null) {
        return 0;
    }
    return name.length();
}
```

If the analyzer warns of a possible null dereference at `name.length()`, a reviewer can cite the CFG: the branch reaching dereference has `name != null`; local `name` is not reassigned, ruling out NPE from a null receiver. This is **technical FP evidence** given exact location and model.

Conversely:

```java
final class Holder {
    String name;

    int length(Runnable callback) {
        if (name == null) {
            return 0;
        }
        callback.run();
        return name.length();
    }
}
```

Here `callback` can mutate `name` via an alias; another thread could also alter the field without proper synchronization. Never suppress solely because a guard appeared a few lines earlier. **Data and state can change between check and use.**

## 10. Java: Suppression Annotations Must Be Interpreted Per Exact Tool

Java provides standard `@SuppressWarnings`, yet **valid warning categories and scopes are defined by the compiler/analyzer**.

Standard, explicit example:

```java
import java.util.ArrayList;
import java.util.List;

final class LegacyAdapter {
    @SuppressWarnings("unchecked")
    static List<String> copyAsStrings(Object value) {
        return (List<String>) value; // Cast may be unsafe.
    }
}
```

This snippet merely illustrates an unchecked-cast warning. **Never treat suppression as proof the cast is safe**: `value` could be a `List<Integer>`, failing only when elements are read as `String`. Without input-contract evidence, hiding the warning risks masking a type-safety bug.

### 10.1. Suppression Values Depend on the Rule Engine

One analyzer may use `"unchecked"`, another its own rule ID or `@SuppressFBWarnings` from another library. Writing `@SuppressWarnings("SQL_INJECTION")` alone does not guarantee a SQL injection detector recognizes it.

Before using suppression:

- Verify the **fully qualified annotation name**.
- Verify the exact **rule ID / key**.
- Verify **scope inheritance** (method, class, package) per tool/version.
- Verify the suppression appears in output **with auditable metadata**.
- Test a **second violation** nearby to check whether the exception hides new alerts.

### 10.2. Never Default to the `"all"` Key

```java
// ILLUSTRATION OF A RISKY CONFIG PATTERN; not recommended.
@SuppressWarnings("all")
class EntireModuleAdapter {
    // New warnings may be hidden if the analyzer supports this key/scope.
}
```

There is no guarantee every Java tool interprets `"all"` identically. Yet if a tool defines it as "hide all warnings under this class," it is a **very broad** choice that must be reviewed like a module-level policy change, not a single bug fix.

## 11. Java: Use Resource Ownership Instead of Wrong Suppression

A resource-leak warning can be a **false positive** when a method opens a resource and **transfers ownership** on return:

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

final class StreamFactory {
    // Contract: caller is responsible for closing the returned stream.
    static InputStream openForCaller(Path path) throws IOException {
        return Files.newInputStream(path);
    }
}
```

If policy is clear and callers must close it, the method should not close before returning. A checker lacking ownership-transfer summaries may over-report.

Preferred remediation order:

1. Add/formalize **Javadoc/contracts**.
2. If supported by the tool, add **proper ownership annotations or summaries**.
3. Verify callers actually close resources via `try-with-resources`.
4. If the tool still warns, suppress **only that single logical finding**, with evidence and review date.
5. **Never** exclude all of `io/**` or disable leak rules repo-wide.

### 11.1. When Exceptions Make the Warning Real

```java
static int unsafeRead(java.nio.file.Path path) throws IOException {
    InputStream in = Files.newInputStream(path);
    int result = in.read(); // May throw IOException.
    in.close();             // Bypassed on exception path.
    return result;
}
```

Here a path opens the stream, then `read()` throws before `close()`. If this method owns the resource, that is a real violation path.

Fix with:

```java
static int safeRead(java.nio.file.Path path) throws IOException {
    try (InputStream in = Files.newInputStream(path)) {
        return in.read();
    }
}
```

**Do not** suppress this warning just because `in.close()` sits at the bottom: the CFG has an exception edge bypassing that line. Keeping leak rules active on other methods is precisely the purpose of narrow exceptions.

## 12. Use Structured Exception Files Instead of Vague Wildcards

An exception governance system can store metadata like:

```yaml
# ILLUSTRATIVE MODEL; not default schema for any specific tool.
exceptionId: SA-EXC-042
state: APPROVED
ruleId: RESOURCE_LEAK
project: shop
module: billing
sourceSet: main
symbol: com.acme.billing.InvoiceDao.fetch
logicalFinding: "resource-owner-return-at-specific-callsite"
codeContextHash: "reviewed-context-fingerprint"
reasonType: VERIFIED_FALSE_POSITIVE
reason: "Method transfers ownership to caller; contract and callers reviewed."
evidence: "review artifact or issue URL"
owner: "billing-code-owner"
approvedBy: "security-and-quality-reviewer"
createdAt: "2026-12-14"
reviewBy: "2027-01-31"
affectedToolVersion: "example-analyzer-v1"
onCodeChange: RECHECK
```

Store such details in the **team's internal workflow**, rather than pasting verbatim into tool config files unsupported for that schema. Key fields:

| Field | Function |
|---|---|
| `exceptionId` | Track an independent decision |
| `ruleId` | Avoid masking other rules |
| `module / symbol / location` | Bound code region |
| `logicalFinding / fingerprint` | Avoid accidentally accepting new bugs in the same file |
| `reason / evidence` | Technical evidence and decision |
| `owner / approvedBy` | Accountability and approval control |
| `createdAt / reviewBy` | Prevent forgotten eternal exceptions |
| `toolVersion / ruleset` | Know when models changed |
| `onCodeChange` | Specify when re-assessment is triggered |

Some teams bind exceptions to **finding fingerprints from standard reports** while keeping governance metadata in an issue tracker. What matters is the link to the finding and **auditable** rationale.

### 12.1. Never Put Secrets in Exception Records

Security traces may expose paths, endpoint structures, or sensitive data. Store enough for review while **never putting access tokens, secrets, or real customer data** into suppression comments or public reports. Use IDs, access-controlled docs, and sanitized examples.

## 13. Set Time Limits and Invalidation Conditions

A sound waiver should include:

- **Review/expiration date** per organizational policy.
- **Current owner** responsible for closing or renewing.
- **Invalidation conditions** when code, rules, tools, dependencies, models, or scope change.
- **Temporary mitigations** and their operational status.
- **Expiry handling workflow**: warn, require review, or fail gate per policy.

For example, an exception accepting a security risk for one release should continue only if acceptance conditions **still hold**. When a module starts taking direct Internet input, risk can jump sharply even if the flagged lines never changed.

### 13.1. Timeframes and Provenance Are Different

An exception valid until next month that **broke code assumptions** after refactoring should not remain active. Likewise, a still-matching fingerprint whose approver left the team and lacks an owner signals a need for re-assessment.

Check:

```text
exception.state == APPROVED
AND current_date <= review_deadline
AND logical_finding_identity_matches
AND code_and_rule_assumptions_still_valid
AND responsible_owner_exists
```

These are **illustrative policy conditions**, not built-in rules of every tool. In some organizations, `reviewBy` is a review checkpoint rather than a hard-expire date; document semantics clearly.

## 14. Where Should the Exception Go Once an Old Finding Is Fixed?

When the original finding disappears, baseline entries/waivers should not persist indefinitely over a wide file region.

### 14.1. Normal Case

```text
Before:
  F1 exists.
  Exception E1 approves F1 only.

After code fix:
  F1 is no longer detected.
  F2 appears in same class and same rule.
```

Desired rules:

- `E1` transitions to `NO_LONGER_APPLICABLE / CLOSED` once `F1` is verified fixed.
- `F2` is **NEW** and must be reviewed.
- Never let "E1 applies to this class" auto-hide `F2`.

### 14.2. Checking Whether "Resolved" Is Truly Resolved

A finding disappears because:

1. Code was fixed.
2. Rule was disabled.
3. File was excluded.
4. Tool/parser/classpath failed.
5. Finding was newly suppressed/filtered.
6. Fingerprint shifted after refactoring.
7. Report read a stale artifact or wrong commit.

Only the first case (after verifying conditions) justifies **resolved by code change**. The rest need other labels or **INCOMPLETE** status.

## 15. Policy Pattern: Forbid Wildcard Suppressions on Critical Areas

An organization may apply different standards by code type:

| Code / Rule Group | Suggested Policy | Reason |
|---|---|---|
| Authentication/authorization | Disallow package-wide security rule suppressions | Each new violation has major impact |
| SQL/command/path injection | Mandate per-logical-finding triage; waivers need security approval | Avoid masking new source-to-sink paths |
| Resource/lock lifecycle | Prioritize fixes and ownership contracts; narrow waivers | Exceptions can skip new exceptional paths |
| Generated source style | Style rules may be exempted within defined generator scope | Cuts noise unrelated to runtime behavior |
| Legacy production | Baseline per finding, add deadlines and regression checks | Still runs in production; not "outside protection" |
| Test fixtures | Allow fitting rule exceptions per source set | Never treat `Test` in filename as automatic proof |
| Vendor/library code | Use appropriate scope and SCA workflows | Do not stretch Java source analyzer claims to unscanned artifacts |

This table is a **design guide**, not rigid policy for every team. Controls must match the **actual risk of the code**.

### 15.1. Special Caution with Directory Names

`legacy`, `generated`, `migration`, or `internal` are just **names**. They do not prove code is unreachable at runtime, touches no sensitive data, or has no useful rules.

Before excluding:

- Verify whether specific files/classes ship in release artifacts.
- Check entry points, callbacks, dependency injection, or reflection.
- Review active rules and compensating controls.
- Inspect the list of files losing coverage after configuration.
- Re-check whenever builds or source sets change.

## 16. Verify Exceptions Do Not Mask New Violations Using Sentinel Regression Tests

A **sentinel** is an intentionally crafted test case proving **the rule still detects new violations inside the protected scope**.

A safe test inside a sandbox/test branch:

1. Pick a rule known to catch a simple bug pattern.
2. Create **fixture F_old** matching the approved exception precisely.
3. Create **fixture F_new** containing **a new violation of the same rule**, placed in the same file/package or right next to the exception boundary.
4. Run the analyzer with real config, source sets, and classpath.
5. Confirm `F_old` is marked **accepted/suppressed per policy**.
6. Confirm `F_new` still appears as **NEW** and triggers the gate.
7. Keep fixtures out of production artifacts; save the test or verification output.
8. If `F_new` is hidden, **the exception is not narrow enough** or matching/fingerprinting is flawed.

### 16.1. Example Distinguishing Two Findings in One File

```java
final class ExampleWithTwoProblems {
    static int oldReviewedCase(String original) {
        // Assume this case was reviewed under a specific external contract.
        return original.length();
    }

    static int newlyIntroducedCase(String possiblyNull) {
        return possiblyNull.length(); // New violation that must be detected.
    }
}
```

This is a **fixture testing finding classification**, not safe production code. In real systems, `oldReviewedCase` should receive an exemption only with valid input-contract evidence. `newlyIntroducedCase`, accepting potentially null input, must be analyzed independently.

If the exception sits at class level for `NULL_DEREFERENCE`, **both** warnings can be hidden. If the exception binds strictly to the **logical finding of `oldReviewedCase`**, `newlyIntroducedCase` must keep warning.

### 16.2. Sentinels Must Test Both Engine and Gate

If `F_new` fails to appear, possible causes include:

- The rule was disabled.
- The fixture file fell outside source sets or classpath.
- The parser failed on syntax.
- The analyzer timed out or failed to complete.
- Report filters hid the warning.
- The baseline matcher misgrouped the new case.
- The fixture did not actually violate the rule's checked contract.

Therefore, tests must check **fixture discovery, successful analysis, rule execution, raw finding presence/absence, and gate outcome**. Checking an empty dashboard alone is insufficient.

## 17. Exception Diffs: Config Changes Must Be Reviewed Like Code Changes

A PR modifying `exclusions.yml` or adding `@SuppressWarnings` can **reduce protective coverage** without touching runtime logic.

Reviewers should ask:

1. What exception was added/edited/removed, and **why**?
2. Which rules, files/methods, and how many findings does it affect?
3. Are any new findings hidden by this change?
4. Is production, auth, payment, DB, resource, or locking code inside the affected area?
5. Can scope narrow from module to file/method/finding?
6. Is there false-positive evidence or a risk-acceptance decision?
7. Are owner, approver, expiration, and invalidation triggers defined?
8. Does a sentinel prove new findings still appear?
9. Do comparison reports use the same commit, analyzer, ruleset, and classpath?
10. When rules/tools change, must the exception be re-reviewed?

### 17.1. Comparing Before/After Impact Sets

A diff report should show:

```text
New exception entries:                2
Expanded exception scopes:            1
Exceptions expired/removed:           3
Existing findings newly suppressed:   4
New logical findings now hidden:      1  <-- BLOCKER
Rules disabled:                       0
Required units unexpectedly excluded: 0
Analysis status:                COMPLETE
```

Even if a PR "cuts 4 old warnings," if it simultaneously **hides one unapproved new finding**, that is a blocking issue. Evaluations must never rely solely on final finding totals.

## 18. Metrics for Exception Policy Quality

Do not count only displayed warnings; measure:

| Metric | Purpose |
|---|---|
| **Raw findings** | Know detector output volume before filtering |
| **Accepted logical findings** | Track approved bugs/risks |
| **New unsuppressed findings** | Issues needing attention in the current PR |
| **New findings accidentally suppressed** | Detect overbroad exceptions |
| **Suppression scope size** | Track affected files/methods/rules |
| **Expired exceptions** | Spot unreviewed decisions |
| **Exceptions without owner/evidence** | Audit governance quality |
| **Time-to-remediate** | Track time to discover and fix issues |
| **False-positive rate on reviewed sample** | Measure noise without extrapolating from total suppressions |
| **Required analysis coverage** | Ensure skips/timeouts never turn into "accepted" |

### 18.1. A Misleading Ratio

Suppose:

```text
Raw findings:       100
Displayed findings:   5
```

You cannot conclude "95% false positives." Among those 95 unshown findings may be:

- Real bugs already baselined.
- Temporarily risk-accepted findings.
- True false alarms properly suppressed.
- Findings hidden by broken filters.
- Findings misgrouped by baselines.
- Findings from another rule omitted due to scope/status.

**False-positive rate** must be calculated from **adjudicated labels**, not hidden-finding counts.

## 19. Evaluation Matrix for Good vs. Bad Waiver Scenarios

| Scenario | Assessment | Reason |
|---|---|---|
| Suppress one proven false-positive nullness warning | Potentially valid | Guard/path evidence stored, narrow scope |
| Suppress all rules on a class containing one style warning | Overbroad | Hides unrelated future bugs |
| Baseline individual old findings and still catch new ones | Policy-sound | Does not treat old debt as clean |
| Baseline by `(rule, file)` without counting occurrences | Risky | New violations in the same file merge into old ones |
| Exclude all of `security/**` | Very risky | Stops checking code at security boundaries |
| Exempt style rules on generated files under a controlled generator | Potentially fitting | Narrow rule/scope with compensating controls |
| Disable SQL injection rule project-wide due to FPs | Unsuitable as a "fix" | Loses detection of real new bugs |
| Unexpired waiver yet call graph/contract changed | Must re-review | Old evidence may be invalid |
| Finding gone because analyzer was skipped | Cannot mark resolved | Missing analysis output |
| New finding next to old waived finding | Still needs triage | Old waiver does not cover new bugs |

Tools may **not automatically separate** these states. Governance systems should construct an **audit trail linking evidence and policies**, rather than relying solely on summary reports.

## 20. CI Quality Gate: Do Not Let Exceptions Replace Analysis Evidence

A reliable quality gate checks in sequence:

```text
       [Commit + policy config]
                 |
                 v
     [Expected scope / rule inventory]
                 |
                 v
      [Analyzer ran and completed?]
             /            \
            no            yes
            |              |
       INCOMPLETE      [Raw findings]
                           |
                           v
               [Match approved exceptions]
                           |
                           v
             [Ambiguous/overbroad matches?]
                  /                 \
                yes                 no
                 |                   |
            REVIEW/BLOCK       [Unaccepted new]
                                     |
                            Violates policy?
                              /          \
                            yes           no
                             |             |
                            FAIL          PASS
```

### 20.1. Illustrative Pseudocode

```text
function evaluate(run, expected, exceptions, policy):
    if not run.started:
        return INCOMPLETE("Analyzer not run")

    if not run.reportCurrentOrValid:
        return INCOMPLETE("Missing, stale or invalid report")

    if not run.successfulUnitsCover(expected.requiredUnitsAndRules):
        return INCOMPLETE("Missing required analysis")

    if run.hasRequiredRuleTimeoutOrError:
        return INCOMPLETE("Timeout or analysis error")

    for exception in exceptions:
        if not approvedAndCurrent(exception):
            return FAIL_OR_REVIEW("Invalid or expired exception")

        if exception.scopeTooBroadForEvidence:
            return FAIL_OR_REVIEW("Exception scope requires narrowing")

    for finding in run.rawFindings:
        matches = approvedExceptionsMatchingLogicalFinding(finding)
        if matches.ambiguous:
            return REVIEW_REQUIRED("Ambiguous baseline/suppression match")

        if matches.empty and finding.exceedsPolicyThreshold:
            return FAIL("New or unaccepted policy finding")

    return PASS("Complete scan; only explicitly approved findings remain")
```

This is **design pseudocode**, not an API provided out of the box by SpotBugs, PMD, Checkstyle, Error Prone, or CI platforms. Some tools do not emit raw findings once source suppressions apply; in those cases, use **complementary methods** to audit hidden parts, such as config audits, appropriate audit modes, or test-environment sentinels.

### 20.2. FAIL and INCOMPLETE Must Be Distinguished

- **FAIL:** detected violations or non-compliant exceptions.
- **INCOMPLETE:** insufficient evidence that mandatory code/rules were inspected.
- **PASS:** checks completed and met active policy.

If both severe findings and timeouts occur, reports should preserve **both flags** instead of dropping findings or reporting PASS. An organization may proceed under an approved operational exception, yet must never label an incomplete analysis clean.

## 21. Risks When Tasks, Filters, and Baselines Drift Across IDE, Build, and CI

A patch adding a suppression can produce different outcomes:

| Environment | What May Happen | What to Verify |
|---|---|---|
| **IDE** | IDE honors `@SuppressWarnings`, warning vanishes | Do inspection profiles/rule IDs match CI? |
| **Local build** | Compiler/analyzer runs on certain source sets | Was the task actually invoked on the right files? |
| **CI** | Separate report filters or baselines | Does an overbroad matcher hide new findings? |
| **Bytecode analyzer** | Sees only compiled classes/JARs | Is the annotation retained/read by the tool? |
| **Multi-module build** | New module lacks analyzer task binding | Does expected inventory match actual source/classes? |

### 21.1. Gradle and Maven Examples

For Gradle, a project might run:

```bash
./gradlew --no-daemon check
```

For Maven:

```bash
mvn -B -ntp verify
```

Both commands **only run tasks/goals bound into the lifecycle**. Never conclude all rules ran merely because the build reports `SUCCESS`. If reports still hide findings, inspect filters, plugins, and corresponding modules.

A bytecode analyzer requires **fresh classfiles**: if code changed yet the pipeline reused an old JAR, exceptions can mis-match or real bugs get mis-evaluated.

### 21.2. Suppression Config Does Not Change Raw Bug State

An annotation or baseline is a **reporting/control decision** for the tool; it never fixes exception paths, heap aliases, call graphs, or taint propagation. If a method opens an `InputStream` and skips closing on the `IOException` path, resource leaks remain a runtime possibility even when dashboards show zero warnings.

That is why **root causes** must be reviewed alongside configurations.

## 22. Large-Scale Changes Require Policy Regression Testing

When migrating repositories or upgrading tools, teams may need to rebuild baselines. That is an easy moment to accidentally create overbroad exceptions.

Recommended workflow:

1. **Snapshot the old report** along with commit, tool version, ruleset, scope, and fingerprints.
2. **Run the new analyzer on the same commit** and verify completion.
3. Match logical findings by rule/trace/symbol, flagging **moved/renamed/ambiguous**.
4. Classify diffs into detector changes, new config, or code differences.
5. Verify each waiver still rests on **valid evidence**.
6. Never automatically "baseline all current findings" if doing so could **legitimize unreviewed new violations**.
7. Check sentinels so post-migration new findings still surface.
8. Record approvals, owners, and expiration dates.

### 22.1. Trap: "Regenerate Baseline Until CI Green"

A script can read every current warning and write all of them into a new baseline. Applied unconditionally, it turns "no new findings" into "every existing finding is accepted."

Distinguish:

```text
Initial baseline generation:
    Evaluate each finding set and assign accountability.

Baseline refresh:
    Update only proven fingerprints/moves;
    new findings require independent review.
```

Do not let a job auto-edit the baseline and self-pass in the same PR without separate approval controls.

## 23. Strategies for Handling False Positives Without Masking New Bugs

Instead of package-level suppression or disabling rules, you can:

1. **Prove the dangerous path infeasible:** analyze guards, CFG, exceptions, state/aliasing.
2. **Improve API contracts:** use nullable/non-null or ownership-transfer annotations when genuinely accurate.
3. **Add models/summaries:** help the analyzer understand sanitizers, validators, wrappers, or callees.
4. **Shrink suppression scope:** prefer logical findings; if the tool only allows method scope, add audit/owner/expiry controls.
5. **Deduplicate warnings:** group multiple traces for one root bug without dropping signals for distinct bugs.
6. **Separate display from gates:** cut IDE noise while retaining full reporting for CI/security reviews.
7. **Track technical debt:** use expiring, counted baselines rather than hiding forever.
8. **Evaluate rule-specifically:** if a rule performs poorly on one API, address that case group without weakening the whole project.

A rule that stopped being useful may need a **policy or config change**, yet base that on **labeled sample sets, FP/FN trade-offs, and security impact**, not a feeling of "too many warnings."

## 24. Synthesis Scenario: Two "0 New" States with Different Risk Levels

Suppose a Java repository has `120` production classes, and policy mandates scanning all of them.

### 24.1. State A — Narrow Baseline, Complete Scan

```text
Expected classes:                120
Analyzed successfully:          120
Known accepted logical findings:  8
New raw findings:                 0
Unexpected skips/timeouts:        0
Final gate:                     PASS (under approved debt policy)
```

Meaning: no new findings violate policy within the checked scope. `8` accepted findings still remain; saying "zero bugs" is inaccurate.

### 24.2. State B — Broad Exclusion and Flawed Matcher

```text
Expected classes:                120
Analyzed successfully:           90
Excluded unexpectedly:           30
Known accepted entries:           8
New raw findings in 90 classes:    0
Potential new violations in 30:  UNKNOWN
Dashboard:                  "0 new"
Correct status:          INCOMPLETE
```

Although both dashboards display "0 new," **State B fails** because `30` mandatory classes went unanalyzed. If a class holding a new bug sits among those 30, a narrow baseline cannot rescue missing coverage.

### 24.3. State C — Complete Scan Yet Overbroad Baseline

```text
Expected classes:                120
Analyzed successfully:          120
Raw findings:                     11
Previously approved findings:      8
Actually new findings:             3
New findings shown after filter:   0
Dashboard:                  "0 new"
Correct status:      FAIL/REVIEW REQUIRED
```

In State C, the flaw lies in **broken finding matching/suppression**, not coverage. Fix the matcher, classify the three new findings, and keep raw evidence. These are two distinct control layers:

- **Coverage gate** ensures code/rules were analyzed.
- **Exception integrity gate** ensures only approved logical findings are exempted.

## 25. Self-Check Exercises

### Exercise 1 — Identifying Overbroad Exceptions

A resource leak rule reports one finding in `legacy/FileHelper.java`. A developer excludes `**/legacy/**` and CI turns green. Why is this overbroad? Name two new bug classes it can hide.

### Exercise 2 — New or Existing?

A baseline holds one `SQL_INJECTION` finding at `ReportDao.queryByName`. A new PR adds `queryByRegion`, also concatenating external input into SQL. The baseline matcher uses only `(rule_id,file_path)`. Is this a new or accepted finding? Why is the matcher wrong?

### Exercise 3 — Suppression and Runtime Errors

A class has `@SuppressWarnings("all")` and the analyzer stops reporting possible NPEs. Does the program automatically avoid `NullPointerException` on null inputs? What must be checked about annotation semantics?

### Exercise 4 — Evidenced False Positive

```java
if (value == null) {
    return;
}
value.length();
```

Assume `value` is an unreassigned local variable. Explain why an NPE warning at `length()` is a path-based false positive, and suggest a reasonable exception scope if the tool keeps warning.

### Exercise 5 — Fields and Callbacks

```java
if (holder.name == null) {
    return;
}
callback.run();
holder.name.length();
```

Why cannot Exercise 4's reasoning apply without further checks? If the tool reports an NPE, what must be investigated?

### Exercise 6 — Stale Baseline Entry

A finding is fixed in the current commit, yet the method's exception entry remains and suppresses a different new warning at the same spot. How should this be handled?

### Exercise 7 — Review Deadline

A waiver has an owner and rationale, yet passed `reviewBy`. Can it be assumed valid by default? How should a review deadline differ from a hard expiration?

### Exercise 8 — Measuring Metrics

A scan produces `50` raw findings: `30` properly accepted via baseline, `5` suppressed without evidence, `15` still displayed. Can you conclude the false-positive rate is `35/50`? Why?

### Exercise 9 — Sentinel

You accept an old resource leak finding in class `OldReader`. Describe a test verifying that a **new** leak in another method of the same class is still reported.

### Exercise 10 — Incomplete Scan

A module containing auth code is skipped because the analyzer task is not wired into `check`. CI reports `0 new findings`. What should the quality gate decide, and what evidence is required before trusting a scan?

### Exercise 11 — Ownership Transfer

A factory returns an `InputStream` to callers and Javadoc states callers must close it. The tool warns of a leak at the return. What evidence must be checked before creating a suppression? Why should the rule not be disabled module-wide?

### Exercise 12 — PR Decision

A PR widens suppression from one method to the entire package because the "rule is noisy." Two new findings inside the package become hidden. As reviewer, what changes must you demand before approving?

### Exercise 13 — Two Gate Layers

Explain the difference between the **coverage gate** and **exception integrity gate** in Section 24. Why are both needed?

### Exercise 14 — Designing Metadata

Design a minimal exception record for a `NULL_DEREFERENCE` finding proven to be a false positive. List at least six fields and their roles.

### Suggested Answers

- **Exercise 1:** Excluding all of `legacy` drops every future rule/file, not just the old leak; it can hide SQL injection, NPEs, resource-closing bugs, and authorization flaws.
- **Exercise 2:** `queryByRegion` is a **new finding**, despite sharing rule/file. A `(rule,file)` matcher ignores logical location/traces and falsely merges distinct issues.
- **Exercise 3:** No. Annotations affect only warnings supported by the compiler/analyzer; they do not fix runtime data. Check `"all"` key support and scope per tool/version.
- **Exercise 4:** The branch reaching `length()` runs only when local `value != null`, and without reassignment the receiver is non-null. Prefer fixing the model; if suppressing, target the exact rule/finding with evidence.
- **Exercise 5:** `holder.name` is a field that `callback` can mutate via aliases or other threads; check call graphs, side effects, concurrency, and the second field read.
- **Exercise 6:** Verify the old finding is resolved and close the old exception; triage the new warning independently without inheriting old approval.
- **Exercise 7:** No. Clarify policy: a review deadline may mandate re-approval, whereas a hard expiration auto-invalidates the waiver; without a fresh decision, never assume continued validity.
- **Exercise 8:** No. The `30` accepted may be real bugs; `5` lack evidence. False-positive rates must rely on adjudicated labels, not hidden warning counts.
- **Exercise 9:** Build a sandbox fixture with a new leak in another method, run the same analyzer/ruleset, confirm the raw finding appears and the gate flags it; the old exception matches only the approved logical finding.
- **Exercise 10:** `INCOMPLETE`; verify tasks, modules/source sets, file/class inventory, rule execution, report provenance, and absence of unexpected skips.
- **Exercise 11:** Check ownership contract, return paths, callers closing via try-with-resources, and tool summaries/aliases. Suppress only that logical finding if FP is confirmed; keep the rule active on the module to catch other leaks.
- **Exercise 12:** Require narrowing to the finding/method, adding evidence, owner, review date, impact diff, and sentinels; the two new findings must be reviewed rather than hidden silently.
- **Exercise 13:** Coverage gate proves required units/rules ran; exception integrity gate proves only approved findings are exempted. Full coverage with a broken filter still hides new bugs; strict filtering with missing scope still omits code.
- **Exercise 14:** `exceptionId, ruleId, logicalFinding/fingerprint, module/symbol, reason/evidence, owner, approvedBy, reviewBy, toolVersion, onCodeChange`; each supports identification, auditing, or re-assessment.

## 26. Pre-Merge Exception Review Checklist

- [ ] Exception has a **clear technical rationale or risk acceptance decision**.
- [ ] **False positive**, **accepted true risk**, and **unknown** are distinguished.
- [ ] Rule ID and **logical finding** are identified narrowly enough.
- [ ] No `all`, rule-wide, or package-wide wildcards when only one case needs exemption.
- [ ] Has **owner, approver, review/expiration date**, and code-change handling.
- [ ] Contains CFG, data-flow, alias, summary, or ownership evidence matching rule type.
- [ ] No **new violations** of the same rule/file/method are misgrouped into the old baseline.
- [ ] Includes diff of **raw findings / displayed findings / newly accepted / new unaccepted**.
- [ ] Sentinel test verifies new findings near the exception **still appear**.
- [ ] Package/file globs, inputs, source sets, bytecode, and build tasks verified.
- [ ] No timeouts, parse errors, or skipped modules/rules causing incomplete reports.
- [ ] IDE, build, and CI use versions/analyzers/rulesets with well-understood suppression semantics.
- [ ] Baselines are never auto-updated to rubber-stamp all warnings unreviewed.
- [ ] Old exceptions are closed or re-reviewed when findings are fixed, moved, or contracts change.
- [ ] Critical security rules remain enforced at important entry points and sinks.
- [ ] Plan exists to remove, narrow, or periodically audit existing broad waivers.

## 27. Summary

**Overbroad exceptions are a control debt**: they do not merely skip a known finding, they can **mask violations that did not even exist when the exception was approved**. In Java static analysis, this hazard arises through class-level suppression annotations, wildcard filters, weak baseline fingerprints, disabled rules, excluded paths, and incomplete build configurations.

A sound policy requires two invariants: **every mandatory unit/rule must be fully analyzed**, and **only the exact approved logical finding may be exempted**. Any new warning—even in the same file, method, or rule—must be classified and reviewed independently when outside the old approval rationale.

To cut false positives without losing bug-detection capability, **fix root causes, improve models/contracts, use evidenced narrow exceptions, run sentinel tests, and audit raw-vs-displayed finding gaps**. Then require IDE, build, and CI to verify completion status, provenance, and baseline integrity. **The goal is not an empty warning board, but an inspection process that still sees new risks even while carrying legacy exceptions.**
