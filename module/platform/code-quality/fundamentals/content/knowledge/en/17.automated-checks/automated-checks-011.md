# Difference Between Warning Severity and Confidence

An automated analysis tool returns two warnings in the same Java change. The first is labeled **High severity, Low confidence**: an unsafe SQL query might occur, yet the tool has not determined whether external input actually reaches that query path. The second is **Low severity, High confidence**: an unused import, where the tool has direct syntactic proof.

Which warning should the team address first? Can you conclude the first warning is wrong because its confidence is low? Does the second warning being undeniably true make it the higher priority risk?

In the **CODE_QUALITY_FUNDAMENTALS** module, we study the properties that determine whether source code is **reliable, understandable, and easy to change**. Within the **Automated Checks** chapter, this lesson clarifies three easily conflated concepts: **severity**, **confidence**, and **remediation priority**. Separating them helps teams leverage tools effectively without mistaking a number or color badge for real quality proof.

## Learning objectives

After this lesson, you will be able to:

- Explain that **severity** describes potential impact if an issue is real, whereas **confidence** describes how certain the tool is of its claim.
- Distinguish both attributes from **exploitability**, **exposure**, **verified status**, and **priority**.
- Analyze high-severity, low-confidence alerts without ignoring risks or jumping to claim a confirmed vulnerability.
- Use Java code, tests, and data context to verify SAST, nullability, data-flow, and code-quality warnings.
- Apply an evidence-based triage workflow, manage false positives/suppressions, and set quality gates matched to real risk.

## 1. What does a tool warn about?

Automated tools analyze syntax, types, control flow, data flow, configuration, dependencies, or program behavior. Output is typically a **finding**—a claim that a location shows signs of a rule violation or risk.

For example, a finding might include:

~~~text
Rule: JDBC_SQL_CONCATENATION
Location: ReportRepository.java:42
Severity: HIGH
Confidence: MEDIUM
Summary: External value may be concatenated into SQL query
Evidence: Data reportId flows to Statement.executeQuery(...)
~~~

This is an **illustrative sample**, not standard output from a specific tool. Each tool has its own rule names, scales, and algorithms; some tools do not publish a `confidence` field at all.

A finding does not automatically prove a product defect. It is a **lead to investigate**, carrying the evidence and assumptions supplied by the analyzer. Conversely, zero findings does not prove code is safe or bug-free.

## 2. Severity: if the issue is real, what is the consequence?

**Severity** represents how serious the impact of an issue category **could be if the claim is confirmed in the context under review**.

Examples:

- Exposing sensitive data through a public endpoint can carry very high impact.
- Computing wrong totals in a checkout flow directly harms financial integrity and correctness.
- An inconsistent naming warning hurts maintainability yet usually lacks the consequences of broken access control.
- An unused import typically creates minor noise or a style violation with low direct impact.

Severity answers:

> **If this warning describes a real bug in the system under review, how large could the damage or quality degradation be?**

It **does not** directly answer:

- Has the bug been proven to exist?
- Can anyone outside reach the affected code path?
- Is it definitely exploitable?
- Must it be fixed today or can it be scheduled?

Those questions require **context, evidence, and prioritization decisions**.

### No single severity scale is shared across all tools

Some tools use `BLOCKER / CRITICAL / MAJOR / MINOR`, while others use `CRITICAL / HIGH / MEDIUM / LOW / INFO`. Some scales fold likelihood into risk scores; others rate pure rule impact; still others separate **security severity** from **maintainability impact**.

When comparing alerts across sources, know **each scale's definition** rather than assuming two `HIGH` badges represent equal risk. A rule's default severity label may also need adjustment for verified asset scope and actual impact.

## 3. Confidence: how much evidence supports the claim?

**Confidence** reflects how certain the analyzer is that **the warning corresponds to a real issue**, given the data and model available to the tool.

Examples:

- An unreferenced import in a Java file is directly observable by the compiler/syntax parser; confidence is usually high.
- A clearly traced path from HTTP input to unparameterized SQL concatenation yields higher confidence than guessing from a method name.
- If data passes through a custom library or helper unknown to the tool, safety claims along that path carry lower confidence.
- With reflection, callbacks, native code, or dynamically built config, analysis lacks information to conclude precisely.

Confidence answers:

> **Based on what the tool observes and assumes, how sure are we that the described condition is actually present?**

**Critically:** `HIGH confidence` does not mean severe impact; `LOW confidence` does not mean trivial impact. Confidence is usually **not a calibrated statistical probability**. An `80%` label in a tool should not be read as "80 out of 100 alerts are true" unless the tool publishes and validates such calibration.

Furthermore, **tool confidence** differs from **team verification status**:

| Attribute | Supplied by | Example |
| --- | --- | --- |
| Initial confidence | Tool or analysis rule | `LOW` due to missing model for a sanitizer helper |
| Investigation evidence | Reviewer, tests, traces, live data | Actual input reaches SQL directly |
| Verification status | Team triage workflow | `CONFIRMED`, `FALSE_POSITIVE`, `NEEDS_MORE_EVIDENCE` |
| Assessed severity | Tool policy combined with project context | Actual impact on customer data |
| Priority | Team owning delivery planning | Fix before release, this sprint, or accept with expiration |

A `LOW confidence` alert can become a **confirmed defect** after investigation. When that happens, do not pretend the machine had high confidence from the start; simply record the new evidence and updated status.

## 4. Two-dimensional matrix: do not merge severity with confidence

Consider a simple high/low table. This is a **guide for investigation**, not an automated prioritization formula.

| | **High confidence** | **Low confidence** |
| --- | --- | --- |
| **High severity** | Likely a high-impact issue. Verify context and prioritize fixing if valid. | High potential consequence, yet evidence is incomplete. **Investigate early**; neither ignore by default nor claim confirmed flaw. |
| **Low severity** | Well-evidenced issue with minor impact. Often suited for auto-fix or batched cleanup. | Low impact, uncertain claim. Rank lower, sample, or triage as needed. |

Examples close to Java work:

| Illustrative finding | Severity | Confidence | Appropriate mindset |
| --- | --- | --- | --- |
| HTTP value may flow into concatenated SQL | High | Low/medium | Inspect data origin, path, and parameter binding; do not conclude from a single label |
| Untrusted input proven to flow straight into concatenated SQL | High | High | Prioritize confirming scope and fixing query construction |
| Unused import flagged by syntax parser | Low | High | Fix via IDE/formatter; not an urgent risk |
| Code flagged as unreachable after a very complex branch | Low | Low | Review real control flow before deleting code |

**Key lesson:** A `HIGH severity / LOW confidence` finding is **not lower risk** than a `LOW severity / HIGH confidence` finding merely because the tool is less certain. The first decision is **whether investigating is worth prioritizing**, not "the tool is sure here so fix this first."

## 5. Priority is a handling decision, not simple label math

**Priority** answers: *When, by whom, and before which action must this issue be investigated or fixed?*

Deciding requires weighing multiple dimensions:

| Factor | Questions to evaluate |
| --- | --- |
| Severity / impact | If real, what is the consequence for users, data, and operations? |
| Confidence / evidence | Is the defect confirmed? How clear is reproduction? |
| Exposure scope | Does code run on a public endpoint, internal job, or undeployed test helper? |
| Reachability of failure path | Under what inputs, permissions, and states can the path execute? |
| Affected assets | Dummy test data or sensitive customer records / real money? |
| Existing controls | Are validation, input caps, storage isolation, or other safeguards active? |
| Change timing | Is this new code about to ship or legacy code? Is a release imminent? |
| Fix cost and risk | Is there a clean, safe fix? What regressions might a rush fix introduce? |
| Team policy | Are there mandatory gates, SLAs, or legal/contract obligations? |

Avoid mechanical formulas like:

~~~text
priority = severity * confidence
~~~

This multiplication misleads: qualitative labels lack arithmetic units; worse, low confidence **does not rule out massive consequences** worth checking immediately. A warning hinting at sensitive data leaks without complete trace proof may warrant immediate investigation rather than waiting for a tool to become more confident.

A sound workflow separates **two decisions**: *investigation priority for a finding* and *remediation priority once a defect is confirmed*. This prevents treating unverified leads as confirmed bugs while keeping high-impact risks visible.

## 6. Java example: from SAST alert to data-flow verification

Suppose a system lets authenticated users view report titles by `reportId`. The HTTP layer passes that ID to a JDBC repository.

The snippet below has a dangerous design pattern:

~~~java
import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.Optional;
import javax.sql.DataSource;

public final class UnsafeReportRepository {
    private final DataSource dataSource;

    public UnsafeReportRepository(DataSource dataSource) {
        this.dataSource = java.util.Objects.requireNonNull(dataSource);
    }

    public Optional<String> findTitle(String reportId)
            throws SQLException {
        String sql = "SELECT title FROM reports WHERE report_id = '"
            + reportId + "'";

        try (Connection connection = dataSource.getConnection();
             Statement statement = connection.createStatement();
             ResultSet rs = statement.executeQuery(sql)) {
            return rs.next()
                ? Optional.ofNullable(rs.getString("title"))
                : Optional.empty();
        }
    }
}
~~~

A SAST tool may warn of **SQL injection** from concatenating `reportId` into the query. If `reportId` originates from caller-controlled data without safe constraints before reaching SQL, confidentiality/integrity of data is at risk. Actual impact varies with DB account privileges and system context.

### Why can the same pattern yield different confidence levels?

In the snippet above, some tools recognize directly that `reportId` enters `Statement.executeQuery`. In real applications, data travels across layers:

~~~text
HTTP request (reportId)
          |
          v
   ReportController
          |
          v
  ReportIdNormalizer
          |
          v
 UnsafeReportRepository
          |
          v
  Statement.executeQuery
~~~

A tool unfamiliar with `ReportIdNormalizer` may mark "unsure whether value remains dangerous," or conversely guess "possibly dangerous" even if the normalizer constrains to a safe fixed identifier set. Reviewers must **inspect real rules and execution paths**, rather than assuming a class named `Normalizer` or `Sanitizer` guarantees safety.

Conversely, when user-supplied `reportId` is concatenated directly as shown, data-flow evidence is stronger. Severity still depends on **DB privileges, involved data, endpoint scope, and other defenses**; impact cannot be inferred from a single line of code.

### Fix the root cause, not the confidence badge

For SQL query values, use **bound parameters** instead of concatenating straight into SQL syntax:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;
import javax.sql.DataSource;

public final class ReportRepository {
    private final DataSource dataSource;

    public ReportRepository(DataSource dataSource) {
        this.dataSource = java.util.Objects.requireNonNull(dataSource);
    }

    public Optional<String> findTitle(String reportId)
            throws SQLException {
        if (reportId == null || reportId.isBlank()) {
            throw new IllegalArgumentException("reportId is required");
        }

        String sql = "SELECT title FROM reports WHERE report_id = ?";
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setString(1, reportId);
            try (ResultSet rs = statement.executeQuery()) {
                return rs.next()
                    ? Optional.ofNullable(rs.getString("title"))
                    : Optional.empty();
            }
        }
    }
}
~~~

`PreparedStatement` with `?` and `setString` separates **input values** from **query syntax**, preventing input strings from becoming SQL structure at parameterized value positions. This is far sounder than hand-escaping characters in select spots.

**Important caveat:** `?` placeholders do not directly replace table/column names or arbitrary dynamic syntax. If the app must choose a sort column dynamically, use an **allowlist** mapped to fixed column names instead of concatenating raw inputs into SQL. Meanwhile, parameterizing queries **does not solve per-report authorization**; the repository or business layer must still check caller permissions.

### Verification evidence needed

- **Code review:** confirm all relevant data paths use bound parameters or equivalent safe mechanisms.
- **SAST:** re-run rules; check whether the original finding clears and whether similar paths exist elsewhere.
- **Integration test:** against a test database, check that a `reportId` with quotes or special characters acts as a **value** without altering query structure.
- **Authorization test:** User A cannot view User B's reports if ownership policy applies.
- **Regression tests:** query still returns valid existing reports and empty results for missing IDs.

A unit test asserting only that a SQL string contains `?` is **weak evidence**: it does not prove real adapters bind properly, queries run cleanly, or permissions are enforced. Match test depth to what the warning describes.

## 7. Another example: high-confidence yet low-impact warning

Consider this Java snippet:

~~~java
import java.util.ArrayList;
import java.util.List;

public final class LabelFormatter {
    public String firstLabel(List<String> labels) {
        return labels.isEmpty() ? "" : labels.get(0);
    }
}
~~~

Since `ArrayList` is unused, an import-checking rule can conclude with very high confidence that `import java.util.ArrayList;` is redundant. Removing it generally causes no runtime change. This finding can be fixed by **organize imports** or formatter conventions.

However, accurately detecting a minor issue **does not turn it into a critical defect**. Teams can let formatters auto-fix or batch cleanup, while prioritizing evaluating SQL query paths that threaten data integrity.

On the other hand, a precondition or collection-access rule might warn on:

~~~java
import java.util.List;

public final class UnsafeLabelFormatter {
    public String firstRequiredLabel(List<String> labels) {
        return labels.get(0);
    }
}
~~~

If `labels` can be empty, `get(0)` throws `IndexOutOfBoundsException`. Tool confidence depends on whether it can prove an empty list reaches here. Severity depends on context: does this break a minor display step, or crash a critical payment workflow?

**Ask two separate questions:** *Can a real path pass an empty list here?* and *If so, what is the business consequence?*

## 8. Tests verify hypotheses, not replace reasoning

For `firstRequiredLabel`, if the contract allows empty lists, JUnit 5 can reproduce the failure:

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;
import java.util.List;
import org.junit.jupiter.api.Test;

class LabelFormatterTest {
    @Test
    void emptyListExposesUncheckedPrecondition() {
        UnsafeLabelFormatter formatter = new UnsafeLabelFormatter();

        assertThrows(
            IndexOutOfBoundsException.class,
            () -> formatter.firstRequiredLabel(List.of())
        );
    }
}
~~~

Yet this test only shows **calling with an empty list throws an exception**. It does not define what the right contract should be. After confirming requirements, there are at least three options:

1. If an empty list is **invalid input**, reject explicitly at the boundary with a named error or appropriate exception.
2. If empty is a **normal case**, return an absence-representing value such as `Optional.empty()`.
3. If empty is **ruled out by an enforced invariant**, ensure the invariant is enforced at all entry points rather than assumed.

Example for option two:

~~~java
import java.util.List;
import java.util.Objects;
import java.util.Optional;

public final class SafeLabelFormatter {
    public Optional<String> firstLabel(List<String> labels) {
        Objects.requireNonNull(labels, "labels");
        return labels.stream().findFirst();
    }
}
~~~

With `List.of()`, result is `Optional.empty()`; with `List.of("A")`, result holds `"A"`. If the list contains a `null` element, `Stream.findFirst()` can throw `NullPointerException`, so the contract must clarify whether `null` elements are allowed.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.util.List;
import java.util.Optional;
import org.junit.jupiter.api.Test;

class SafeLabelFormatterTest {
    @Test
    void emptyListMeansNoLabel() {
        SafeLabelFormatter formatter = new SafeLabelFormatter();
        assertEquals(Optional.empty(), formatter.firstLabel(List.of()));
    }

    @Test
    void nonEmptyListReturnsFirstLabel() {
        SafeLabelFormatter formatter = new SafeLabelFormatter();
        assertEquals(
            Optional.of("A"),
            formatter.firstLabel(List.of("A", "B"))
        );
    }
}
~~~

This turns a finding into an opportunity to **clarify the contract**, rather than merely erasing a warning to turn the dashboard green.

## 9. False positives and false negatives

Two crucial error types:

| Concept | Meaning | What to do |
| --- | --- | --- |
| **False positive** | Tool warns of a condition that does not actually exist per confirmed model/contract | Record concrete evidence, rationale, and scope; consider rule tuning or suppression |
| **False negative** | A real issue exists yet goes undetected by the tool | Add review, tests, rules, or other controls; never equate tool silence with safety |

A finding **with low confidence is not automatically a false positive**. Only after investigating thoroughly enough to refute the claim in that specific scope do we have grounds to mark false positive.

Examples:

- A rule warns "untrusted input may concatenate into SQL," yet code binds parameters on all relevant execution paths. After verifying concretely, the finding may be a false positive.
- A rule reports nothing about report IDs, yet the API allows reading other users' documents due to missing permission checks. This may be a **false negative of automated control scope** or simply outside enabled rules.

A low false positive rate does not mean a system is safe if tools miss an entire class of critical bugs. Likewise, producing many alerts does not mean a tool is bad if it deliberately favors **broader discovery** requiring human verification.

### Do not measure effectiveness solely by finding counts

"Alert counts dropped from 200 to 10" may be progress, or it may happen because:

- An important rule was turned off.
- Scanned file scope changed.
- Findings moved into an unreviewed baseline.
- Warnings were ignored or bulk-marked false positive.
- Tool version/config changes altered labels or fingerprints.

Therefore, track **verification status, evidence quality, scan-scope coverage, and new/resolved defect counts**.

## 10. Evidence-based triage workflow

When receiving a finding, follow these steps:

1. **Identify accurately:** save rule ID, tool version, commit, location, severity, confidence, data flow / stack trace if present, and scan configuration.
2. **Read contract and execution path:** where does input originate, what data type, what conditions trigger the branch, and which control layers exist?
3. **Evaluate impact if true:** are data, money, permissions, correctness, availability, or maintainability affected?
4. **Verify hypothesis:** targeted code review; unit/integration tests or safe test environments where appropriate. Never run harmful exploit attempts on production data.
5. **Classify conclusion:** `CONFIRMED`, `FALSE_POSITIVE`, `NEEDS_MORE_EVIDENCE`, or `ACCEPTED_RISK` (after authorized decision), never lumping all into "resolved."
6. **Pick action:** fix code, add validation/transactions, fix config, replace dependency, tune rules, or record justified exception.
7. **Verify post-change:** rerun rules and relevant tests; confirm no critical behavioral regressions.
8. **Document residual risk and owner:** especially for high-severity findings, issues already in releases, or behaviors still unproven.

A concise record template:

~~~text
Finding: F-017
Rule: JDBC_SQL_CONCATENATION
Commit / scan config: <verified commit hash and scan config>
Severity (tool): HIGH
Confidence (tool): MEDIUM
Observed path: request.reportId -> repository.findTitle -> SQL
Verification: CONFIRMED
Impact context: endpoint used by authenticated users,
                queries report data, DB account has read privileges
Decision: switch to PreparedStatement with bound parameter
Evidence after fix: review + integration tests + re-scan
Residual risk: per-report authorization check tracked separately
Owner: service-owning team
~~~

Never mark "fixed" merely because a warning line vanished; verify **the underlying dangerous condition is genuinely controlled**.

## 11. Suppressions, baselines, and quality gates: avoiding both extremes

If tools generate many false positives, teams may feel tempted to disable entire rules. Conversely, forcing every low-impact warning to be fixed before merge buries teams in low-value work and invites workarounds.

A healthy process distinguishes:

| Mechanism | Legitimate purpose | Risk if abused |
| --- | --- | --- |
| **Suppression** | Ignore a specific finding after investigation and evidence | Hides new bugs if suppression scope is too broad |
| **Baseline** | Record existing debt so focus stays on new findings | Turns old warnings into ownerless ghosts |
| **Quality gate** | Block changes violating agreed quality criteria | Blocks on noise, incentivizing relabeling/bulk suppressions |
| **Rule tuning** | Adjust sources, sanitizers, scope, or thresholds to real architecture | Weakens detection if tuned without tests |
| **Manual review / exception** | Handle special cases needing human context | Hard to audit if rationale and approver go unrecorded |

A sound suppression needs **finding/rule ID, exact scope, verifiable rationale, owner, and review condition**. For high risks, require review before suppressing. When code changes or tools upgrade, revisit prior false-positive conclusions.

### Illustrative quality gate rules

No single threshold fits every product. For instance, a team might:

- Block merges when **confirmed issues** severely threaten data or access permissions in new code.
- Require prompt review of **high-severity findings lacking full proof**, instead of treating them as "ignore."
- Let formatters auto-fix import/style warnings so low-impact items avoid costly manual approvals.
- Track existing debt via an owned baseline with a reduction plan rather than silently marking them "no longer issues."
- Periodically review true-positive rates, rule coverage, escaped production bugs, and triage overhead.

These choices are **illustrative policies** to calibrate against project risk, workflows, and authority. Never treat examples as SLAs or release rules for a specific system.

## 12. Reading multi-tool reports

A project may run formatters/linters, static analyzers, security scanners, dependency scanners, and tests in CI. Each source reflects a different dimension:

| Check type | Example finding | What to watch when comparing |
| --- | --- | --- |
| **Formatter / syntax linter** | Unused import, bad formatting | Usually directly deterministic, yet impact may be minor |
| **Data-flow static analysis** | Possible `null`, untrusted data reaching sink | Depends on models of calls, sanitizers, frameworks |
| **Security SAST** | Unparameterized query, unsafe file path | Inspect source/sink, permissions, exploitation scope |
| **SCA / dependency scanning** | Library has advisory at a version | Advisory severity does not prove the flawed path is reachable in the app |
| **Test runner** | Failed assertion, timeout | Evidence from one run with specific inputs/environment; lacks SAST-style confidence labels |
| **Coverage** | Unexecuted branch in tests | Neither bug severity nor confidence; reflects executed scope only |

In particular, **a CVE/advisory severity score**, **SAST finding confidence**, **maintainability ratings**, and **ticket priorities** cannot automatically merge into one numeric scale without defining conversions and limits.

When reporting to stakeholders, clearly separate **new findings**, **confirmed issues**, **under investigation**, **false positives**, **assessed impact**, and **remediation progress**. That is far more actionable than presenting an undefined "composite quality score."

## 13. Checklist when reviewing an alert

Before clicking "Fix," "Ignore," or "Accept," ask:

1. **Which rule raised the alert?** Are version, config, and scan scope clear?
2. **How does the tool define severity here?** Default rule impact or system-contextual impact?
3. **What evidence backs confidence?** Did the tool trace source → sink, execution paths, and triggers, or merely spot a syntactic pattern?
4. **Is the scenario feasible?** Which inputs and states bring execution to the flagged line?
5. **Which assets are affected?** Personal data, money, permissions, integrity, availability, or style only?
6. **What controls already exist?** Validation, parameter binding, authorization, transactions, privilege limits, deployment boundaries?
7. **What verification is needed?** Code review, unit tests, integration tests, load tests, config checks, or runtime observability?
8. **Is the status accurately classified?** Insufficient proof differs from false positive; "accepted risk" differs from "fixed."
9. **If suppressing, where are evidence and owner?** Are scope and review conditions sufficiently narrow?
10. **After fixing, does business behavior still honor the contract?** A warning vanishing can simply mean checks no longer see the code.

In team reviews, a brief finding summary using **hypothesis → evidence → conclusion → action** communicates far better than arguing solely over red/yellow/green badges.

## 14. Case study exercise

You receive an automated report with four findings:

| ID | Description | Tool severity | Tool confidence |
| --- | --- | --- | --- |
| A | Data flow may pass a request parameter into string-concatenated SQL | High | Low |
| B | An unused import in a Java class | Low | High |
| C | `Optional.get()` may be called when empty in a payment task | Medium | High |
| D | A dependency has a critical advisory; unclear if affected path runs in the app | High | Medium |

**Question A.** Can you rely solely on confidence to prioritize B ahead of A? Why or why not?

**Question B.** For finding C, what must be verified before deciding actual impact and remediation?

**Question C.** For D, what information separates "dependency has a warning" from "current app faces exploitation risk"?

**Question D.** If review reveals A is a false positive because all SQL values are safely bound at a boundary unknown to the tool, should the SQL injection rule be disabled project-wide?

### Answer hints

**A.** No. B has high certainty on a minor issue, whereas A raises a hypothesis with severe consequences. **Investigate A early based on risk**, while handing B to the formatter. Do not assert A is a real bug prior to investigation.

**B.** Check whether `Optional` can be empty on real paths; if so, when `NoSuchElementException` throws, what state is the payment task in—are money or partial transactions left dangling, and can retries cause duplicate processing? Depending on the contract, fail early on input, handle `Optional.empty()` explicitly, or protect invariants. Tests should cover both empty cases and business side effects.

**C.** Check the active dependency version, impact conditions in the advisory, whether affected APIs/configs are used, code reachability, existing safeguards, and fixed versions. A dependency advisory is an **important investigation lead**, while application impact must be verified in context.

**D.** Do not disable globally. Document evidence for that specific finding and consider a **narrow suppression** or updating the tool's sanitizer/taint model. Disabling the whole rule risks false negatives if a truly dangerous SQL path appears later.

## Key takeaways

**Severity** measures **potential impact if the issue is real**; **confidence** measures **certainty of the tool's claim**; and **priority** is the **investigation and remediation decision in project context**. The three concepts relate closely yet must never be equated.

A high-severity, low-confidence finding still warrants risk-based investigation; a high-confidence, minor finding can be batched. To turn automated alerts into quality evidence, **inspect execution paths and contracts, verify with appropriate tests/reviews, record status and rationale**, and fix **real root causes** rather than merely chasing green scanner badges.
