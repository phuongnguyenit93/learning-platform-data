# Tuning Properties, Thresholds, and Warning Levels

## Learning Objectives

When bringing Java static analysis into the IDE, build, and CI, teams often have to choose **which rules are enabled**, **which parameters are used**, **which thresholds trigger warnings**, and **which warning levels block pull requests**. If configured too strictly, the team may be flooded with low-value alerts; if relaxed without justification, the tool may silently miss serious bugs. And an exception added to "make CI green" can linger for years without anyone remembering the original reason.

This lesson belongs to the **Policies and Exceptions** chapter in the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** course. Its goal is to understand how to design and tune static analysis policies across source code and bytecode, including warnings related to CFG, data flow, nullness, resources, security, and quality rules. Examples use Java, Maven, and several configuration samples, explicitly noting when syntax is purely illustrative.

After this lesson, you can:

- Distinguish **rule properties**, **detection thresholds**, **severity levels**, **build-blocking policies (quality gates)**, and **exceptions/suppressions**.
- Explain which changes can **reduce bug-detection capability** and which only change **display/classification**.
- Choose thresholds based on specifications, analysis data, and review cost rather than tuning to eliminate warnings.
- Design policies for **new code**, **legacy technical debt**, **critical security flaws**, and **incomplete analysis results**.
- Record exceptions with an owner, reason, scope, evidence, and expiration/invalidation conditions.
- Verify real configurations in IDE, Maven/Gradle, and CI to avoid "tool installed, yet rules never ran."
- Accurately classify false positives, accepted risks, fixed issues, and inconclusive findings.

## 1. Five Distinct Tuning Knobs—Do Not Mix Them Up

Imagine an analyzer flagging a Java method that is overly complex, might dereference `null`, or uses untrusted data to build SQL. Maintainers have at least five distinct decision types:

| Tuning Type | Question | Example | Risk If Misused |
| --- | --- | --- | --- |
| **Enable/disable rule** | Should this issue class be checked at all? | Enable null dereference checks | Disabling a rule eliminates detection for that bug class in scope |
| **Rule property** | How does the rule analyze or recognize patterns? | Line-length limit, source/sink list, analysis depth | Wrong property skews detection or causes missed bugs |
| **Detection threshold** | What value begins to count as a violation? | Complexity exceeds allowed limit | Too high lets cases needing review slip through |
| **Finding severity** | What priority label is attached to the issue? | Info, warning, error, or high/medium/low | Severity mistaken for proof of a real bug |
| **Quality gate & exceptions** | When is merge blocked, and when is controlled exemption allowed? | No new high-severity security bugs allowed | Vague policy easily hides real bugs or makes CI falsely green |

**Key point:** changing a finding's `severity` from `error` to `warning` **does not necessarily stop the rule from detecting it**. However, raising a rule's threshold or disabling a source/sink model can **alter the set of generated findings**. Changing the quality gate can allow merges even when the report stays identical.

### 1.1. Flow from Code to Decision

```mermaid
flowchart TD
    S["Java code + dependencies + config"] --> A["Analyzer + enabled rules"]
    A --> P["Rule properties + data models"]
    P --> R["Finding set and analysis status"]
    R --> V["Severity, confidence, classification"]
    V --> G{"Quality gate / CI policy"}
    G -->|"Pass"| OK["Allow to proceed"]
    G -->|"Fail"| NO["Block or require approval"]
    R --> E["Triage + evidence-backed exceptions"]
    E --> G
```

The diagram shows policy layers, not that every tool executes the exact same internal order. Some tools filter findings before emitting a report; others place the quality gate in an external CI system. When changing config, know **which layer is being modified**.

### 1.2. Rule and Property Are Two Different Concepts

- **Rule**: a detection condition or strategy, e.g., "possible null dereference", "method too long", "unchecked cast".
- **Property**: a parameter of a rule or analyzer, e.g., maximum character count, packages to scan, effort level, list of APIs treated as sources or sanitizers.

The word `property` can also denote a **program property to prove** (*program property*), such as "no null dereference." Read context carefully to avoid confusion: a **program property** is something true or false about the program; a **configuration property** is a value controlling how the tool behaves.

## 2. Configuration Changes Can Act at Three Layers

A change should be classified before review:

### Layer A — Detection Changes

Examples:

- Removing a SQL injection detection rule.
- Stopping `request.getParameter` from being treated as a taint source.
- Reducing call graph depth.
- Raising the complexity threshold from 10 to 20.
- Excluding a package or generated sources.

These changes can alter **the set of detected bugs**, not merely make the report look cleaner.

### Layer B — Presentation or Prioritization Changes

Examples:

- Labeling a code style rule as `info` instead of `warning`.
- Grouping duplicate-path findings on a dashboard.
- Showing only "new issues" by default while preserving the raw report.
- Adding a "needs review" tag for findings lacking evidence.

This layer mainly governs how users consume results, **if and only if** the analyzer still runs the same rules/models and does not filter out findings upfront.

### Layer C — Enforcement Policy Changes

Examples:

- Blocking merges on new high-priority security findings.
- Showing style warnings at `warning` level without failing the build.
- Requiring time-bound approval for accepted risks.
- Running in observation mode before activating a quality gate.

This layer decides **when a pipeline succeeds or blocks**, which is distinct from whether a program property has been proven.

### 2.1. Example Comparing Results of the Same Scan

Suppose an analyzer finds:

```text
F-101  Possible null dereference    [HIGH]
F-102  Long method                  [MEDIUM]
F-103  Line length                  [LOW]
```

Changing F-103 from `warning` to `info` may leave **all three findings present**. If the gate only blocks `error`, merge behavior might change without touching Java code.

Changing F-102's rule to flag only methods twice as long may make F-102 **disappear during analysis itself**. Hence, comparing "total findings dropped from 3 to 2" without a config diff **does not prove code quality improved**.

## 3. Selecting Rules by the Property to Protect

Not all rules should be treated alike. A style checklist, a resource-bug rule, and a security taint rule verify different things.

| Group | Example | What to Prevent | Appropriate Prioritization Approach |
| --- | --- | --- | --- |
| **Correctness** | NPE, divide by zero, broken equals/hashCode | Wrong runtime behavior | Prioritize by likelihood and impact |
| **Security** | SQL injection, path traversal, SSRF | Misuse of data or privileges | Evaluate source/sink, feasibility, privileges, and impact |
| **Resource** | Unclosed stream/connection | Leaks and resource exhaustion | Account for exception paths, ownership, environment |
| **Maintainability** | Complexity, method length, duplication | Hard to review, modify, and test | Pick practical thresholds, track trends |
| **Style/consistency** | Imports, naming, line length | Consistency and readability | Auto-fix where feasible, avoid excessive noise |
| **Performance heuristic** | Expensive loop/string-concatenation patterns | Latency, resource cost | Requires real measurements and workload context |

A style rule should not automatically carry the same priority as a confirmed SQL injection path. Conversely, a style rule may be strictly enforced when a project relies on automated formatting to reduce review friction.

### 3.1. A Rule Name Is Not a Business Specification

A "high complexity" rule typically evaluates a **structural code metric**, not proof that the method is buggy. A "possible null dereference" rule states a **dangerous state may be reachable under the model**, not certainty that users will hit an NPE.

For each group, write down:

```text
Rule/Property:
  What does it check?

Scope:
  Which modules, methods, entrypoints?

False-positive causes:
  Which modeling limitations commonly occur?

Decision:
  When must a warning be fixed vs. merely reviewed?

Evidence:
  What must conclusions rely on?
```

If a team cannot answer these questions, changing severities risks becoming a gut-feel decision.

## 4. Detection Thresholds: Not All Numbers Mean the Same Thing

A **threshold** is the boundary where a rule or gate changes behavior. Separate two kinds:

1. **Detection threshold:** determines whether a rule emits a finding.
2. **Gate threshold:** determines how many findings or metric points cause the pipeline to fail.

Example:

```text
Detection:
  Method complexity > 12  => emit finding

Gate:
  Any new finding with severity HIGH => block merge
```

The threshold `12` here is an **illustrative value**. Different tools compute complexity differently, use `>` vs. `>=`, and choose different metrics. Read the rule definition and actual config before comparing.

### 4.1. Watch Out for `>` vs. `>=`

```text
Rule A: metric > 12  => 12 passes, 13 violates
Rule B: metric >= 12 => 12 violates
```

A single operator difference alters boundary outcomes. Configuration tests should include **cases below, equal to, and above the threshold** if the tool/rule allows stable fixtures.

### 4.2. Choosing Complexity Thresholds with Data

If a team wants to bound Java method complexity, it can:

- Specify the exact metric: cyclomatic or cognitive complexity, rule version, and counting rules.
- Collect the metric distribution on **current code** as initial data, without treating it as the "right" threshold.
- Pick a boundary suited to review depth and testability.
- Use key methods as reference cases: a clear multi-branch dispatcher vs. a short yet intricate logic method.
- Observe noise and processing time during a trial period.
- Re-evaluate when rule versions or project architecture change.

**Do not raise a threshold just because one method triggers a warning** without first checking whether that method deserves splitting or extra tests.

### 4.3. Finding-Count Thresholds Are Not Risk Thresholds

```text
"Allow at most 5 warnings"
```

Such a policy is too blunt: 5 style warnings and 1 injection warning are not equivalent. If using a **warning budget**, break it down by category, priority, new code, and triage status, while keeping stricter rules for high-risk issues.

## 5. Severity: Priority Level Is Not Certainty

Systems use different scales:

- `error / warning / info`: usually describes diagnostic display or severity level.
- `critical / high / medium / low`: usually describes priority or impact level.
- `confidence`: degree of certainty that the finding is real, if provided by the tool.
- `priority`: handling order according to organizational policy.

There is no universal mapping from tool A's `warning` to tool B's `high`. Maintain a **versioned internal mapping table** noting its rationale and limits.

### 5.1. Avoid Three False Equivalences

- **High severity ≠ definite bug.** A conservative analysis may report possible SQL injection on an infeasible path.
- **Low severity ≠ zero impact.** A seemingly minor configuration warning can have serious impact when combined with another data path.
- **Not blocking merge ≠ risk accepted.** Gate policy and owner decisions are two distinct matters.

### 5.2. Assessing Severity in Context

| Criterion | Question |
| --- | --- |
| Property | Is it correctness, security, availability, or style? |
| Feasibility | Is the path in the CFG/call graph actually executable? |
| Input | How much control does a user/attacker have over the data? |
| Impact | Data loss, info disclosure, downtime, or maintainability burden? |
| Scope | Public endpoint, internal, batch, test, or dead code? |
| Compensating controls | Authorization, network egress, DB privileges, retry, rate limit? |
| Confidence | Reproduced, abstract trace only, or incomplete analysis? |

If a finding has potentially high impact yet its execution path is unconfirmed, it can receive **high investigation priority** while remaining **POTENTIAL** rather than being declared **CONFIRMED**.

## 6. One Rule Can Have Many Properties

Some properties change only **formatting**; some change **the checked property**; some change **precision or coverage**.

| Property Type | Conceptual Example | Risk When Changed |
| --- | --- | --- |
| Style threshold | Maximum line length | Can increase/decrease style findings |
| Metric threshold | Allowed method complexity | Can overlook hard-to-maintain methods |
| Source/sink API set | Which APIs are tainted inputs / SQL sinks | Missing sources/sinks can cause security false negatives |
| Sanitizer model | Which functions remove taint for which context | Mislabeling a sanitizer can mask vulnerabilities |
| Call depth, time budget | Interprocedural depth, timeout | Reduces coverage, yields incomplete results |
| Nullness defaults | Package/method defaults nullable vs. non-null | Alters contract assumptions; can cause FPs/FNs |
| Exclusions | Ignored modules or paths | Issues in excluded scope go unreported |
| Severity | Error/warning/info label | Can change gate decisions even when findings stay identical |
| Output/fingerprint | SARIF export, issue matching | Can make new/existing counts fluctuate |

### 6.1. Special Caution on Sanitizers

Suppose Java has a helper:

```java
static String normalize(String input) {
    return input == null ? "" : input.trim();
}
```

`trim()` removes certain leading/trailing whitespace; **it is not an SQL sanitizer**. If someone configures the analyzer to treat `normalize` as an "SQL-safe sanitizer" to reduce warnings, taint paths can be cut improperly, creating false negatives.

Proper SQL protection usually means **separating data from query structure** using `PreparedStatement` with placeholders; dynamic identifiers must use an appropriate allowlist. Sanitizer properties must be reviewed as part of the **security model**, not as a noise-reduction trick.

### 6.2. Lowering Analysis Bounds Must Explicitly Show as a Limitation

If symbolic execution depth or call-graph depth is lowered so CI runs faster, the report must state:

```text
Coverage changed:
  Call-depth bound: old -> new
  Loop-unroll bound: old -> new
  Time/resource budget: old -> new

Effect:
  Paths longer than the new bounds are not guaranteed to be analyzed.

Result policy:
  INCOMPLETE/BOUND-LIMITED must not be merged into PROVED SAFE.
```

Property names in this template are **conceptual**, not universal configuration keys across all analyzers. Consult the specific tool version's documentation during implementation.

## 7. Real Configuration Example: Properties and Severity in Checkstyle

Checkstyle analyzes **Java source rules**, typically checking code style conventions and certain code structures. It is not a general prover for NPEs, SQL injection, or arbitrary execution paths.

Example Checkstyle XML configuration snippet:

```xml
<?xml version="1.0"?>
<!DOCTYPE module PUBLIC
    "-//Checkstyle//DTD Checkstyle Configuration 1.3//EN"
    "https://checkstyle.org/dtds/configuration_1_3.dtd">
<module name="Checker">
    <module name="LineLength">
        <property name="max" value="120"/>
        <property name="severity" value="warning"/>
    </module>
</module>
```

In this example:

- `LineLength` is the rule checking line length.
- `max = 120` is the detection threshold property for this rule.
- `severity = warning` is the diagnostic level of reported violations in Checkstyle.
- It is not a rule detecting SQL injection or null dereferences.

This is a **Checkstyle configuration example**; it does not automatically enable the rule in Maven or CI. The project must still configure the plugin/task, specify the config file, pin the tool version, and ensure the analysis target runs.

### 7.1. Two Types of Edits Lead to Different Outcomes

| Action | Expected Effect | What to Check |
| --- | --- | --- |
| Raise `max` from 120 to 140 | Lines 121–140 chars long may no longer violate this rule | Was the style convention intentionally changed? |
| Keep `max = 120`, change `severity` | Length violations may still be reported at the new level | Does the CI plugin block on the new severity? |
| Remove `LineLength` completely | Line length is no longer scanned by that rule | Is another rule or formatter covering it? |
| Exclude a path | Rule is not scanned in the excluded path per tool mechanics | Is the path generated code or production output needing control? |

**Do not assume `warning` makes a Maven build pass.** Build-failure behavior also depends on the plugin/quality gate version and configuration, not solely on the severity inside the Checkstyle file.

### 7.2. How to Test a Property Change

With a source fixture, create three lines near the boundary, run the **exact tool version/config**, and record:

```text
Tool version: <version observed>
Rule: LineLength
Property: max = 120
Severity: warning
Fixture cases: length 119, 120, 121
Expected detection boundary: confirm against actual rule behavior
Actual output: <paste observed diagnostics>
```

Never write `PASS` without actually running the check. Other auxiliary properties (such as ignored patterns) and length-calculation rules can affect the numbers. Fixtures verify real config behavior instead of guessing from property names.

## 8. Compiler Warnings and Build Errors: Another Policy Example

The Java compiler supports warning flags like `-Xlint` and `-Werror` to treat emitted compiler warnings as compilation errors.

```bash
javac -Xlint:unchecked -Werror Example.java
```

This illustrates a **compiler warning policy**, not a command enabling all static analyzers in the Java ecosystem. Depending on the code, JDK, and actually emitted warnings, the command may succeed or fail.

```java
import java.util.ArrayList;
import java.util.List;

final class Example {
    static List<String> strings() {
        List raw = new ArrayList();
        raw.add("hello");
        return raw; // Converting raw List to List<String> may emit an unchecked warning.
    }
}
```

With `-Xlint:unchecked`, the compiler may display a warning about the unchecked conversion, and `-Werror` causes compilation to fail if a warning is emitted. To verify, inspect **output from the exact JDK in use** rather than assuming the command ran in the pipeline.

### 8.1. Fix the Cause Instead of Broadly Suppressing

You can write this more type-safely:

```java
static List<String> strings() {
    List<String> values = new ArrayList<>();
    values.add("hello");
    return values;
}
```

`@SuppressWarnings("unchecked")` only suppresses recognized compiler warnings in its scope. It **does not prove** every cast is safe and is not a universal key to suppress SpotBugs, PMD, or SonarJava.

## 9. Thresholds for New Code vs. Legacy Technical Debt

A mature application can have many historical findings. If CI blocks all of them immediately, the team struggles to improve while shipping features; if all are ignored, technical debt keeps growing.

A commonly useful strategy is:

- **Protect new code:** disallow adding issues in committed categories/severities.
- **Keep a legacy debt baseline:** store known findings so they are not confused with new ones.
- **Maintain a burn-down plan:** owner, targets, priorities, and review milestones.
- **Still address severe real-risk bugs promptly:** do not treat "old bug" as sufficient reason to defer indefinitely.

### 9.1. A Baseline Is a Comparison Anchor, Not a Safety Certificate

```text
Baseline snapshot:
  Revision: <commit SHA>
  Analyzer: <tool/version>
  Rule profile: <identifier/version>
  Existing findings: <artifact or fingerprint set>
  Approved by: <owner/reviewer>
```

A finding being in the baseline means **it was known at that point**. It does not prove the finding is a false positive, that its risk was accepted, or that it has no impact.

### 9.2. Example Reporting by Origin

| Finding | Time Classification | Risk | Handling |
| --- | --- | --- | --- |
| New NPE on public API | New | Potentially high | Block / prioritize fix per policy |
| Pre-existing long method | Existing | Maintainability | Track and refactor gradually |
| Confirmed legacy SQL injection | Existing | Very high depending on context | Escalate; do not merely leave in baseline |
| Evidenced false positive | Reviewed false positive | No bug in scope | Narrow suppression, monitor when code changes |
| Scanner timeout on new module | Incomplete | Unknown | Fail pipeline or require rerun |

### 9.3. Before/After Finding Comparison Is Not Just Line Counting

Changing a rule threshold, version, path, or fingerprint can make findings disappear and reappear. When reporting **new** and **resolved** counts, check:

- Same analyzer/version and rule profile?
- Same modules and exclusions?
- Did fingerprint calculation change?
- Did a refactor alter symbol/line while the bug remains?
- Did the finding vanish because code was fixed or because the scanner stopped running?

Never attribute every change in finding count to a change in code quality.

## 10. Designing a Multi-Dimensional Quality Gate

A quality gate is a **decision policy** applicable to outputs from one or more tools. A sound gate normally distinguishes severity, finding origin, analysis status, and approved exceptions.

The following **policy pseudoconfig** is **not valid syntax for Maven, Gradle, SonarQube, or any specific analyzer**:

```yaml
policy_example_only:
  analyzed_scope:
    - src/main/java
  new_code:
    block_on:
      - confirmed_security_issue
      - unreviewed_high_priority_finding
    maximum_new_medium_findings: 2
  existing_code:
    require_baseline_reference: true
    require_remediation_owner_for_confirmed_high_risk: true
  analysis_run:
    on_timeout: fail_or_explicitly_inconclusive
    on_missing_required_module: fail
  exception:
    require_owner: true
    require_evidence: true
    require_expiry_or_review_date: true
```

This is a **policy model for discussion**, which must be translated into real tool mechanisms, check scripts, and review workflows. Conditions like "confirmed issue" require human triage, which cannot be inferred directly from every SARIF line.

### 10.1. A Gate Is Only as Good as Its Input Data

If the analyzer only scans `src/test` yet the gate reports "0 critical issues," we do not know whether `src/main` has issues. Thus, before applying thresholds, verify:

- The analyzer actually ran and completed.
- Required rules/profiles were enabled.
- Modules/source sets to protect were not excluded.
- Dependencies/classpath and generated sources were adequately modeled.
- Baselines/suppressions did not hide new issues.
- Timeouts and tool errors were not collapsed into `PASS`.

### 10.2. Gates Should Separate Three Outcomes

```text
ANALYSIS_STATUS:
  COMPLETE / INCOMPLETE / ERROR

FINDING_STATUS:
  NEW / EXISTING / TRIAGED_FALSE_POSITIVE /
  CONFIRMED / ACCEPTED_RISK / FIXED_VERIFIED

GATE_DECISION:
  PASS / FAIL / NEEDS_APPROVAL
```

A **COMPLETE** job can still **FAIL** due to new findings. An **INCOMPLETE** job must not be treated as **PASS with 0 findings** merely because the scanner emitted no results. An `ACCEPTED_RISK` issue may be allowed by process, yet it does not become `FIXED`.

## 11. When Is an Exception Allowed?

A **policy exception** is a controlled decision allowing a finding or rule not to apply normally within a specific scope. It differs from:

- **Fixing the bug:** removing the root cause.
- **False positive:** proving the warning does not reflect a violation in scope.
- **Accepted risk:** confirming the risk remains, yet an authorized party temporarily accepts it.
- **Disabling a rule:** stopping a rule across a scope, potentially affecting many unrelated findings.

An exception must have a **concrete reason**; otherwise it is just a way to cut noise blindly.

### 11.1. Recommended Fields

```text
EXCEPTION_ID:
RULE_ID_AND_VERSION:
FINDING_OR_SCOPE:
CLASSIFICATION:
JUSTIFICATION:
EVIDENCE_LINK:
OWNER:
REVIEWER_OR_APPROVER:
CREATED_AT:
EXPIRES_OR_REVIEW_AT:
REOPEN_TRIGGER:
REMEDIATION_OR_COMPENSATING_CONTROL:
```

Not every field must sit directly in a code comment; they can live in a ticket or exception governance system. However, the rationale and accountable party must be **traceable**.

### 11.2. Example of a Scoped Exception

```text
ID: STATIC-EXC-014                       [illustrative]
Rule: <actual analyzer/rule/version>
Finding: <fingerprint at specific method>
Scope: LegacyReportParser.parseHeader
Classification: FALSE_POSITIVE
Reason:
  At the read site, input is already checked in the same method;
  all paths to the sink satisfy length >= 4.
Evidence:
  <commit, path, test or path-condition proof>
Owner: Team A
Reviewer: Reviewer B
Recheck:
  When parser/validator changes or after recorded review date.
```

A description like "legacy code, don't want to fix" **is not false-positive evidence**. It might initiate an **accepted risk** request, which still requires impact assessment and authorized decision-making.

## 12. Exception Scope: Keep It as Narrow as Possible

Exceptions can apply at different granularities:

| Scope | Example | Risk |
| --- | --- | --- |
| Single line/expression | Suppress one reviewed unchecked cast | Risk is relatively easy to contain |
| Single method | Ignore a rule on one helper | May mask new findings if method body changes |
| Single class | Ignore a rule in a generated class | Hand-written code added later may be masked |
| Single package | Ignore all classes in a package | Unchecked area grows over time |
| Single module | Disable rule in legacy module | Easily loses detection of new bugs |
| Entire repository | Disable rule or lower gate globally | Can neutralize policy across many teams |

**Principle:** choose the smallest scope supported by the tool that can still be re-verified. If all generated code must be excluded, confirm **the generator source, output location, which code is excluded, and boundaries with hand-written source**.

### 12.1. In-Source Java Suppression

```java
@SuppressWarnings("unchecked")
static <T> T castUnchecked(Object value) {
    return (T) value;
}
```

This is a compiler-warning example. Do not assume `@SuppressWarnings` suppresses every rule of every tool; some analyzers use dedicated annotations or filters. Suppressing only alters the **diagnostic**, not making the cast safe. Also note type erasure: `ClassCastException` may surface at a later value use site depending on compilation context.

### 12.2. File Exclusions Are Not Always Justified Exceptions

A file produced by a code generator may be excluded from style checks if the generator is the single source of truth. Yet if generated code can carry SQL injection or security flaws injected from templates, "generated" is not by itself a reason to drop all safety analysis.

Separate **style rules targeting human-authored source** from **security rules targeting runtime artifacts**. Exclusion decisions should follow the property being checked, not directory names alone.

## 13. Scenario 1: Downgrading NPE Warnings Can Create False Security

Java code:

```java
final class UserProfile {
    static int nameLength(String name) {
        return name.length();
    }
}
```

If `name` can be `null` under the caller contract, a path throws `NullPointerException`. A nullness analyzer may report `possible null dereference`.

### 13.1. Lowering Severity Does Not Fix the Bug

Suppose a developer changes the rule from `error` to `info` so CI does not block the merge. The code still behaves identically. Instead, clarify the contract:

**If null is allowed:**

```java
static int nameLength(String name) {
    if (name == null) {
        return 0;
    }
    return name.length();
}
```

**If null is disallowed:**

```java
static int nameLength(String name) {
    Objects.requireNonNull(name, "name");
    return name.length();
}
```

The two options have different semantics: returning a default value vs. failing intentionally. Choose based on business requirements, not merely to make the warning vanish.

### 13.2. When Could the Warning Be a False Positive?

If every analyzed caller truly guarantees `name != null` with evidence, the warning may stem from the tool lacking context sensitivity. The record should state:

- Callers within the examined scope.
- Specific guards or preconditions.
- No other entry paths capable of passing null.
- Tool/rule/version, path model, and review evidence.
- Condition to re-check when new callers are added.

Do not suppress all nullness checks for the module just because one call site was proven safe.

## 14. Scenario 2: Raising Complexity Thresholds Can Hide New Debt

Consider a condensed example:

```java
static int shippingFee(Order order) {
    int fee = 0;
    if (order.isExpress()) {
        fee += 20;
    }
    if (order.isInternational()) {
        fee += 50;
    }
    if (order.isFragile()) {
        fee += 10;
    }
    if (order.hasCoupon()) {
        fee -= 5;
    }
    return Math.max(0, fee);
}
```

The method has several branches yet remains readable. A complexity rule may warn depending on metric and threshold. You cannot state **the true complexity is N** without knowing the rule's counting formula.

### 14.1. Questions to Ask Before Adjusting the Threshold

- Does the code have many business cases that make tests hard to cover?
- Do branches combine into complex condition combinations?
- Should the method actually be split into smaller policy helpers?
- Is the current threshold applied consistently across the team?
- Do similar examples create many false positives?
- Would raising the threshold let genuinely unreadable methods slip through?

You can decide to keep the code as-is and record a justified exception when complexity is high yet the design is clear. To adjust a project-wide threshold, use **consistent data and policy**, not a single method.

### 14.2. Threshold Validity Is a Governance Decision

No single complexity threshold is universally right for every Java project. Methods implementing protocols, parsers, algorithms, or business orchestration have different structures. A maintainability rule helps **prioritize reviews**, rather than dictating a single design style.

## 15. Scenario 3: Do Not "Tune Away" Security Warnings

Example:

```java
static List<String> findUsers(Connection connection, String username)
        throws SQLException {
    String sql = "SELECT name FROM users WHERE username='" + username + "'";
    try (Statement statement = connection.createStatement();
         ResultSet rows = statement.executeQuery(sql)) {
        List<String> result = new ArrayList<>();
        while (rows.next()) {
            result.add(rows.getString(1));
        }
        return result;
    }
}
```

If `username` comes from an untrusted source, concatenating it into SQL structure is a suspicious path. A decision like "configure `username` as trusted" just to silence the warning can create false negatives.

### 15.1. Fix the Data and Syntax Boundary

```java
static List<String> findUsers(Connection connection, String username)
        throws SQLException {
    String sql = "SELECT name FROM users WHERE username = ?";

    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setString(1, username);

        try (ResultSet rows = statement.executeQuery()) {
            List<String> result = new ArrayList<>();
            while (rows.next()) {
                result.add(rows.getString(1));
            }
            return result;
        }
    }
}
```

This changes **the actual defensive logic**. Analyzer properties or severities never make a SQL string safe on their own. For dynamically chosen tables or columns, use an allowlist for those syntax elements; bind parameters handle **values**, not arbitrary identifiers.

### 15.2. When Is Lowering Security Severity Justified?

A finding's remediation priority may be lowered given evidence of an **infeasible path**, **context-appropriate defense**, **restricted privileges**, or **smaller impact than default assumptions**. Still distinguish:

- **False positive:** no violation within the proven scope.
- **Risk reduced:** violation may exist, mitigated by compensating controls.
- **Accepted risk:** an authorized party accepts the remaining risk.
- **Fixed:** code changed with post-fix evidence.

Do not label a real vulnerability "false positive" just because the system sits behind a firewall or on an internal network.

## 16. Policy for Incomplete Results

An analyzer may fail to finish due to timeouts, memory limits, missing classpaths, bytecode parsing errors, unresolved dynamic calls, or unavailable dependencies.

### 16.1. Incomplete Status Is Not Zero Findings

```text
Scanner output:
  Analyzed modules: 3 of 5
  Warnings found: 0
  Scan status: INCOMPLETE
```

You cannot conclude "0 warnings across 5 modules"; two modules were never scanned. If a report displays 0, it must include the scope and completion status.

### 16.2. Fail-Open or Fail-Closed?

Two common policies:

- **Fail-closed for mandatory checks:** if a critical security analyzer fails to complete, the pipeline does not auto-PASS.
- **Controlled fail-open for auxiliary checks:** may proceed after flagging the interruption, requiring an owner, ticket, and tracking mechanism.

Not every tool outage must halt every project. The decision depends on risk level, operational capacity, and organizational policy. What is never acceptable is **silently folding incomplete runs into "verified clean."**

### 16.3. Analyzer Incident Record

```text
Analysis run:
  Tool: <name/version>
  Commit: <revision>
  Required scope: <modules>
  Completed scope: <modules>
  Error: timeout while analyzing <symbol>
  Status: INCOMPLETE

Gate decision:
  NEEDS_APPROVAL or FAIL according to policy

Recovery:
  Rerun with correct classpath/budget
  Confirm all required modules analyzed
  Link follow-up CI job
```

This way reviewers know whether the problem lies in **application code** or in the **analysis run**.

## 17. An Auditable Policy-Tuning Workflow

Before changing a property, threshold, severity, or exclusion:

1. **Write the change request:** what problem occurs currently, and what does the team want to solve?
2. **Classify the change:** does it affect detection, display, or the gate?
3. **Capture a baseline:** record tool version, rule set, scope, finding counts, and completion status.
4. **Analyze sample findings:** include real bugs, false positives, boundary cases, and a definite violation.
5. **Propose new values:** state rationale, expected impact, and risks.
6. **Run A/B on the same revision:** identical environment/source, changing only the target config.
7. **Inspect both disappeared and new findings:** do not look only at totals.
8. **Evaluate gate impact:** which issues will stop blocking PRs?
9. **Independent review:** have rule owners and domain/security specialists review together if needed.
10. **Record the decision:** config commit, ticket, approver, review date.
11. **Monitor post-rollout:** verify rules actually run and noise does not spike abnormally.
12. **Have a rollback plan:** know how to restore thresholds/models if misses are discovered.

### 17.1. Before–After Verification Matrix

| Field | Before | After | What Must Be Proven |
| --- | --- | --- | --- |
| Java revision | Same commit | Same commit | Only config changed |
| Tool/JDK | Fixed | Fixed | Avoid version-induced drift |
| Rule property | Value A | Value B | Intentional difference |
| Confirmed findings | List X | List Y | Required real bug cases not lost |
| False positives | Reviewed sample | Reviewed sample | How much noise dropped |
| Coverage | Complete | Complete | Not traded off against incomplete scans |
| Gate outcome | PASS/FAIL | PASS/FAIL | New decision matches policy |
| Review | Owner A | Owner A/B | Rationale and approval recorded |

### 17.2. "Reduced Noise" Must Rely on Verified Samples

If total findings drop 80% after a config change, there are at least three possible explanations:

- The rule triggers fewer false positives thanks to more accurate modeling.
- The rule was disabled or overly broadened, dropping genuine bugs as well.
- The scanner analyzed fewer modules or exited incomplete.

Without knowing **which findings vanished** and **why**, a lower count does not equate to success.

## 18. Metrics That Do Not Mislead

| Metric | What It Measures | Why Not Read Alone |
| --- | --- | --- |
| Total visible findings | Displayed alerts | Drops when rules are disabled or suppressed |
| New findings in PR | Regressions in changed scope | Depends on baseline and diff matching |
| Reviewed FP share | Signal quality in a sample | Sampling bias can skew ratios |
| Confirmed-bug fix time | Remediation capability | Must separate severity and owner |
| Findings with overdue exceptions | Governance debt and forgotten risks | Requires review/expiry tracking |
| Scanner coverage | Analyzed modules/source sets | Must be verified before trusting finding counts |
| Incomplete/error scans | Tool operational quality | Must not be merged with zero findings |

### 18.1. Defining False-Positive Share on the Right Sample

If 100 findings are reviewed and 30 are confirmed false positives, you can state:

```text
False-positive share among reviewed findings = 30 / 100 = 30%
```

You cannot extrapolate 30% to **all unreviewed findings** if sampling was biased (for example, reviewing only findings suspected to be wrong). Record the sample, rule, timeframe, and selection criteria.

### 18.2. Do Not Optimize Around a Single Metric

One team can drive new findings to 0 by disabling rules. Another team can see findings jump because it just enabled an important security check. Therefore track together:

- Configuration and scan scope.
- Confidence of confirmed samples.
- Legacy debt and burn-down progress.
- Impact on CI workflows.
- Resolution time and actual code improvements.

Metrics should drive **better decisions**, not reward cleaning dashboards at any cost.

## 19. Applying Across IDE, Maven/Gradle, and CI

### 19.1. IDE: Fast, Yet Needs Alignment with Policy

IDEs typically show inspections according to user or project profiles. If machine A enables a rule while CI does not, the two environments diverge.

Recommended practices:

- Share profiles or commit analyzer configurations.
- Align severity/inspection rules by purpose.
- Test with a definite violation to verify the warning appears.
- Do not mark false positive merely because the IDE stopped showing it after a profile edit.
- Prefer fixing code properly over changing local warning levels for comfort.

### 19.2. Maven: Distinguish Lifecycle from Plugins

```bash
mvn -B clean verify
```

This command runs goals bound in the Maven lifecycle and project config; it **does not automatically enable all static analysis tools**.

To claim "the build checks policy," know:

- Which analyzer plugins are configured in `pom.xml`.
- Plugin versions and core tool/ruleset versions.
- Which phases goals bind to, or whether they are invoked explicitly.
- Which levels fail the build.
- Whether source/bytecode exists at the right analysis stage.
- Which properties, exclusions, and baselines apply.

The same holds for Gradle: declaring a plugin without invoking the right task provides no evidence the rule ran in that job.

### 19.3. A Gate Decision Requires at Least Two Checks

```text
1. Did the required analysis actually complete?
2. Did the completed analysis satisfy the configured policy?
```

If (1) fails, never answer (2) as "Yes." If (1) passes and new findings exceed thresholds, the gate can FAIL. Both need verifiable logs or artifacts.

### 19.4. Watch for Local vs. CI Drift

Differences in JDK, dependencies, rule versions, generated code, exclusions, branch baselines, or plugin profiles cause discrepancies. When someone says "it didn't warn on my machine," compare **identical revision, configuration, and scope**, not just screenshots.

## 20. How to Record an Evidence-Backed Property Change

A concise template:

```text
POLICY_CHANGE_ID:
PROPERTY_OR_RULE:
OLD_VALUE:
NEW_VALUE:
CHANGE_TYPE: DETECTION / SEVERITY / GATE / EXCLUSION

RATIONALE:
  Actual problem to address.

SCOPE:
  Repo/module/source set and related rules.

EVIDENCE:
  Analyzer + version:
  Revision used for comparison:
  Baseline artifact:
  Confirmed findings retained:
  False positives affected:
  New or missing findings:
  Tests / reproducible probes:

RISK_ASSESSMENT:
  Risk of missing new bugs:
  Impact on security/correctness:
  Unanalyzed modules:

APPROVAL:
  Owner:
  Reviewer:
  Approved at:
  Revisit date:
  Rollback condition:
```

Without A/B results or checks on disappeared findings, record **insufficient data** and hold off on broad rollout.

## 21. Practice Exercises

### Exercise 1 — Classify the Change

A team has three proposals:

A. Increase maximum line length from 100 to 120.

B. Keep the nullness rule but lower severity from error to warning.

C. Skip running the analyzer on module `payment-service`.

**Prompt:** classify each change and its risk.

**Suggested answer:** A changes a style rule's detection threshold; B changes classification/gate depending on config, not necessarily detection; C changes scope/coverage and may drop many rules. C requires serious impact review, especially if the module handles sensitive data.

### Exercise 2 — Threshold at the Boundary

An illustrative rule warns when `complexity > 12`. A method has complexity exactly 12.

**Prompt:** is a finding emitted? What if the condition changes to `>= 12`?

**Suggested answer:** with `> 12`, no; with `>= 12`, yes. That is the logic of the illustrative threshold, without asserting how any specific tool computes complexity.

### Exercise 3 — Severity vs. Correctness

An analyzer finds a reproducible NPE path. The team changes the rule from high to info.

**Prompt:** has the bug been fixed?

**Suggested answer:** no. Severity may change prioritization or build blocking, yet the code and execution paths remain unchanged. Fix the guard/contract and add tests, or record an accepted risk if justified and authorized.

### Exercise 4 — Creating a Wrong Sanitizer

A helper that only calls `trim()` is declared as an SQL sanitizer to cut taint findings.

**Prompt:** what is the risk and how should it be handled?

**Suggested answer:** the config creates false negatives because `trim` does not separate data from SQL syntax. Remove the invalid sanitizer declaration, use `PreparedStatement` with parameters for SQL values, review masked findings, and add tests/source-sink models.

### Exercise 5 — Baseline Is Not a Permanent Exemption

A SQL injection confirmed 2 years ago sits in the baseline. Policy only blocks new issues.

**Prompt:** can it be considered safe?

**Suggested answer:** no. A baseline only distinguishes pre-existing findings. Confirmed risks must be evaluated by the owner, prioritized, and given a remediation plan or authorized risk acceptance; do not downgrade to false positive.

### Exercise 6 — Incomplete Status

The scanner covered 4/6 modules and reported zero warnings.

**Prompt:** should the quality gate report "0 bugs across 6 modules"?

**Suggested answer:** no. Record scanned coverage as 4/6, status INCOMPLETE, and apply the appropriate fail/approval policy; never count unscanned modules as clean.

### Exercise 7 — Choosing Suppression Scope

A method processing external data has a proven false-positive NPE warning due to a guard the tool does not understand.

**Prompt:** suppress at the line/method level or disable the entire nullness rule?

**Suggested answer:** prefer the narrowest suppression supported by the tool, recording guard evidence, rule ID, owner, and review conditions. Do not disable nullness for the module or entire repo over one false positive.

### Exercise 8 — Choosing Evaluation Metrics

A team cuts total findings from 1,000 to 100 by disabling 3 rules and excluding 20% of the code.

**Prompt:** can they conclude quality improved by 90%?

**Suggested answer:** no. Detection and coverage changed, so counts are no longer directly comparable. Run A/B on the same scope, inspect lost findings, retain confirmed issues, and measure false-positive share on a valid sample.

### Exercise 9 — Mapping Severities

Tool A has `error/warning/info`; tool B has `critical/high/medium/low`.

**Prompt:** can `warning` always be converted to `medium` across every rule?

**Suggested answer:** there is no universal mapping. Inspect each tool/rule's semantics, property, impact, feasibility, and confidence, and maintain a versioned mapping table. Severity is a prioritization policy, not a proof.

### Exercise 10 — Rule Version Change

After upgrading the analyzer, 30 "fixed" findings vanish without any source code changes.

**Prompt:** how should this be classified?

**Suggested answer:** cannot yet be called FIXED. Check rule/heuristic changes, config, scope, fingerprints, and scanner status. If code did not change, the disappearance may be due to tool or reporting changes; record the true cause.

### Exercise 11 — Testing a Property on a Fixture

A team raises `LineLength` from 120 to 140 but does not know whether the pipeline reads the new config file.

**Prompt:** what minimum evidence confirms it?

**Suggested answer:** use a fixture with lines straddling both thresholds, run the exact Checkstyle version through the real job, inspect diagnostics/rule IDs and loaded config logs, ensuring the same revision and rule scope. Editing XML without running the task is not evidence.

### Exercise 12 — What Must an Accepted Risk Contain?

A potential resource leak occurs in a batch job. The team accepts it temporarily because the job runs once daily under process limits.

**Prompt:** what should be recorded so the decision is auditable?

**Suggested answer:** identify the finding and leak path, frequency/impact, resource limits, reason not yet fixed, authorized owner, review/expiry date, monitoring, and remediation plan. Do not call it a false positive if the leak path is real.

## 22. Pre-Merge Checklist for Policy Changes

- [ ] Clearly distinguish changes to **detection, threshold, severity, gate, or exclusion**.
- [ ] Record version-accurate rule/property names rather than guessed config names.
- [ ] Know the program property the rule actually checks.
- [ ] Verify correctness of sources/sinks/sanitizers and library models for security rules.
- [ ] Identify the exact modules and entrypoints that must be scanned.
- [ ] Test configuration against a definite violation and a valid case where appropriate.
- [ ] Compare identical revision/toolchain when measuring config impact.
- [ ] Inspect findings that **disappeared or stopped blocking**, not just total counts.
- [ ] Assess impact on high-risk security/correctness findings.
- [ ] Distinguish **false positive**, **accepted risk**, **baseline**, and **fixed**.
- [ ] Exceptions include reason, evidence, owner, narrow scope, and review date.
- [ ] Scanner must complete; timeouts/errors must never become "0 bugs."
- [ ] IDE and CI configurations stay close enough to avoid dangerous drift.
- [ ] Links exist to artifacts, config diff, approver, and rollback plan.
- [ ] Policy creates no incentive to hide bugs by disabling rules or raising thresholds arbitrarily.

## 23. Summary

1. **Rule properties, detection thresholds, severity, quality gates, and exceptions** are distinct decision layers. Never swap them as if all meant "safer."
2. Changing a **property** can alter the detected bug set; changing **severity** may only change reporting or CI blocking; changing **exclusions** can lose coverage.
3. **Thresholds** need clear metric definitions, sample data, and boundary points. No single complexity threshold fits every Java application.
4. **Severity** prioritizes work; it does not confirm likelihood, path feasibility, or exploitability.
5. **Baselines** help manage legacy debt without erasing risk; new code needs dedicated protection and confirmed critical bugs still require handling.
6. **Exceptions** must have small scope, evidenced reasons, owners, and review conditions. Accepted risk is not a false positive; suppression is not a fix.
7. **Security warnings** must not be masked via wrong sanitizer models, reduced coverage, or downgraded severities just to keep dashboards green.
8. **Incomplete analysis** must be reported separately. A pipeline missing required rules/modules does not prove code safe.
9. **Policy-change workflows** should keep a baseline, run before–after comparisons, inspect lost findings, and store auditable decisions.
10. **IDE, build, and CI** only deliver trustworthy results when tool/version/rules/profile, scope, and completion status are known; `mvn -B clean verify` does not automatically run every static analyzer.

When a team proposes "lowering the warning level" or "raising the threshold," the first question is not **"how many fewer findings will we get?"**, but **"are we changing detection, prioritization, or blocking conditions, and what evidence shows we aren't obscuring risks we need to protect against?"**. That mindset keeps Java static analysis policy practical operationally while staying transparent about what has and has not been checked.
