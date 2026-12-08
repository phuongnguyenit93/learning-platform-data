# Using a Baseline While Preserving the Ability to Detect New Issues

A long-lived codebase may contain hundreds of static analysis warnings, legacy tests with low coverage, inconsistent formatting rules, and previously recorded technical issues. Turning on a new quality gate requiring "zero warnings" can block nearly every change from the start. Yet disabling all checks so the team can keep shipping allows new defects to slip in alongside existing technical debt.

A **baseline** bridges that gap. A baseline records pre-existing issues at a trusted reference point so the workflow can focus on blocking **newly introduced issues** while tracking the gradual reduction of old debt. A baseline does not render known issues harmless, nor is it an excuse to ignore severe defects.

This lesson belongs to the **Existing Code** chapter of **CODE_QUALITY_FUNDAMENTALS**. Aligned with the module goal — understanding the properties that determine whether source code is **reliable, understandable, and easy to change** — it explains how to establish a baseline, compare check results across changes, preserve new-issue detection, govern baseline updates, and avoid turning temporary exceptions into permanent policy.

## 1. Why Does Existing Code Need a Baseline?

A greenfield project can start with a strict rule set and require all checks to pass. In a repository developed over many years, the situation is usually different:

- Many warnings existed before the team adopted new tooling.
- Tests may be slow, unstable, or missing coverage in legacy areas.
- Some modules do not yet follow current conventions.
- Fixing every issue at once can heighten regression risk.
- The team must continue delivering features and bug fixes while improving quality.

If a gate checks only the **current total issue count**, a small PR can be blocked by hundreds of unrelated findings. If the gate checks nothing, a PR can introduce many new issues unnoticed.

A baseline creates a reference point:

> **Issues recorded at the baseline are tracked as existing debt; new issues introduced afterward must be detected, triaged, and handled per gate policy.**

This lets the team improve incrementally while enforcing standards on new changes.

### 1.1. A Baseline Does Not Mean "Quality Met"

Suppose an analysis tool finds 300 findings on the main branch. The team creates a baseline for them. A PR adding zero new findings may pass the "does not increase debt under this rule" gate.

However, that outcome **does not mean**:

- The repository has no bugs.
- All 300 findings have had their risks accepted.
- There are no severe vulnerabilities.
- Legacy tests are reliable.
- Overall quality has reached an absolute standard.

A baseline only describes **what was recorded within a specific scope and configuration**. Any broader claim requires separate evidence.

### 1.2. When Is a Baseline Useful?

Baselines are typically useful when:

- Adding static analysis or linting to an existing codebase.
- Applying new rules to a repository with many historical violations.
- Introducing "new code" coverage or metrics into a quality gate.
- Migrating gradually from old conventions to new ones.
- Separating technical-debt cleanup from feature PRs.
- Tracking a verified list of findings across tool versions.

Not every check should use a baseline. A test protecting transactions or a mandatory authorization check should not be exempted merely because the flaw pre-existed.

## 2. What Does a Baseline Record?

A baseline can be a snapshot of findings at a commit, a fingerprinted manifest, or state stored by a quality platform. Regardless of storage format, you must know **what is being recorded**.

A finding record may contain:

| Field | Purpose |
| --- | --- |
| **Fingerprint / identity** | Identify the same finding across analysis runs |
| **Rule ID** | Know which rule detected the issue |
| **Path** | Identify the file or module |
| **Reference location** | Help locate current code; may shift after refactoring |
| **Severity / category** | Express issue severity and kind per the tool |
| **First seen / baseline commit** | Know when the finding first appeared |
| **Analyzer and version** | Know which tool generated the result |
| **Configuration identity** | Know which rule set and configuration applied |
| **Disposition / owner** | Record handling status and owner if workflow requires |

Not every tool provides all fields. What matters is that the baseline retains enough information to **compare and investigate**, rather than storing only a total count.

### 2.1. Conceptual Manifest Example

~~~yaml
baseline:
  createdAt: "2026-11-16"
  sourceCommit: "abc1234"
  analyzer:
    name: "example-static-analyzer"
    version: "4.2"
    configurationId: "java-quality-v3"
  findings:
    - fingerprint: "rule-null-8a71..."
      ruleId: "JAVA_NULL_DEREFERENCE"
      path: "src/main/java/example/LegacyMapper.java"
      severity: "major"
      firstSeen: "2026-11-16"
    - fingerprint: "rule-complexity-1f90..."
      ruleId: "METHOD_COMPLEXITY"
      path: "src/main/java/example/LegacyPricing.java"
      severity: "minor"
      firstSeen: "2026-11-16"
~~~

This is an **illustrative data-structure example**, not a valid config file for a specific analyzer. Field names, fingerprint algorithms, and baseline formats must follow the actual repository tooling.

### 2.2. Baselines Must Be Tied to a Milestone and Configuration

A snapshot is meaningful only if readers know it was produced from:

- Which commit or code version.
- Which branch is the authoritative source.
- Which analyzer version.
- Which rules are enabled, disabled, or changed in severity.
- Which modules/files were scanned.
- Which build profile, JDK, and dependency model applied.
- How generated files, test files, and legacy files were handled.

If the tool runs 50 rules today and 70 rules next month, finding counts may rise due to **broader detection scope**, not because code suddenly got worse. When upgrading tools or changing configuration, record the milestone and evaluate the delta.

## 3. Distinguish Old, New, and Reintroduced Issues

This is the core decision of baselining.

| Status | Meaning | How to Handle |
| --- | --- | --- |
| **Existing finding** | Finding was in the baseline and remains present | Track under technical-debt plan; do not auto-treat as new |
| **New finding** | Finding not present in a trusted baseline | Handle per severity and gate policy |
| **Resolved finding** | Finding was in the baseline and is no longer detected | Record as resolved after verification |
| **Changed / moved finding** | Appears to match, though location or fingerprint changed | Reconcile manually or via tool tracking |
| **Reintroduced finding** | Issue was previously fixed and reappeared | Treat as new or regression per policy |
| **Unknown / unclassified** | Insufficient data to classify as old or new | Do not ignore automatically; triage |

A **new finding** does not have to live in a new file. A PR can edit an existing file and introduce a new defect in that very file. Conversely, a finding at a different line number might be an old finding shifted by refactoring.

### 3.1. Simple Example

The baseline has:

- One complexity warning in `LegacyPricing.java`.
- One nullability warning in `LegacyMapper.java`.

A PR edits `LegacyPricing.java`, introduces a SQL injection warning in that same file, and eliminates the old complexity warning.

Classification outcome:

- The old complexity finding is resolved.
- The SQL injection finding is **new**, even though it resides in a file already carrying debt.
- The nullability finding in the untouched file remains an existing finding.

Never apply a rule like "if a file is in the baseline, ignore all new findings in that file." Comparison must occur at the **finding level or a sufficiently precise unit**, not merely the file level.

### 3.2. A Disappearing Finding Is Not Guaranteed Fixed

A warning can disappear because:

- The code was properly fixed.
- The file was renamed or moved.
- The rule was disabled.
- The file was excluded from scan scope.
- The analyzer failed to parse the code or build.
- The fingerprint changed.
- Generated source code was excluded from reports.

Thus, **"no longer seen" does not equal "fixed."** Confirm the same scope and rules still ran, or document the technical reason tracking no longer applies.

## 4. How Should a PR Be Compared Against the Baseline?

Implementations vary, yet logic must ensure PR results are compared against **a trusted baseline from the target branch**, not an arbitrary snapshot modified by the PR itself.

~~~mermaid
flowchart TD
    A[Target branch with reviewed baseline] --> B[Run analyzer on base commit]
    C[PR commit] --> D[Run same analyzer and config]
    B --> E[Compare findings]
    D --> E
    E --> F{Finding in baseline?}
    F -- Yes --> G[Existing: track legacy debt]
    F -- No --> H[New: classify per gate]
    H --> I{Severity and policy}
    I -- Blocking --> J[Block and require action]
    I -- Non-blocking --> K[Warn / record]
    G --> L[Track debt reduction]
    J --> M[Review and update PR]
    K --> M
~~~

The diagram shows a conceptual comparison model. In practice, analyzers may use server-side issue tracking, baseline files, diff analysis, or another mechanism.

### 4.1. The Baseline Source Must Be Trustworthy

If the pipeline reads the baseline directly from the PR branch, an author could accidentally or intentionally delete findings from the baseline while modifying code. Then the gate compares against a reference point altered by the very change under evaluation.

Ways to mitigate this risk:

- Read the baseline from the **merge base or protected target branch** per repository rules.
- If the baseline is a Git file, require dedicated review when that file changes.
- Protect analyzer configurations and rule lists with code owners or proper permissions.
- Accept baseline updates only through a documented workflow.
- Log the source commit and configuration in CI reports.

No single tool or layout is mandatory; what matters is ensuring **a PR cannot hide new findings by silently altering the comparison reference**.

### 4.2. Full-Scan Analysis vs Diff Analysis

| Analysis Approach | Strengths | Limitations |
| --- | --- | --- |
| **Full scan + baseline compare** | Catches cross-file effects and new findings anywhere | Slower, requires stable identity tracking |
| **Changed-line analysis** | Fast, focused on added/edited lines | Can miss bugs caused by changed calls or contracts in other files |
| **New-code period** | Evaluates new code over a time window | Depends on how the tool defines "new code" |
| **PR diff checks** | Good for fast author feedback | Does not replace integration/system-wide checks |

If modifying an interface exposes a bug in another implementation, scanning only diff lines can miss it. For rules requiring call graphs, data flow, or global architecture, keep **full-scope analysis** and use the baseline to classify outcomes.

### 4.3. Do Not Compare Counts Alone

Suppose the baseline has 100 findings and the PR has 100 findings. Those two sets may be very different:

- The same 100 old findings remain.
- 10 old findings were fixed and 10 new ones were introduced.
- One new critical finding appeared while several minor findings vanished.
- The analyzer skipped a module so the total dropped.

Compare **identity, rule, severity, status, and scope**, not just total counts.

## 5. Fingerprinting: Identifying Findings Across Changes

A fingerprint aims to recognize the same issue across analysis runs. It can be derived from rule ID, code snippet, symbol, path, or context.

### 5.1. Why Line Numbers Are Not Enough

Suppose a warning is on line 120. Adding a comment at the top of the file shifts it to line 121. If the baseline uses only `path + line`, the system may flag it as a new finding.

The opposite also happens: two different issues successively occupy line 120 after refactoring. If identification relies solely on location, the system can confuse them as one.

Therefore:

- Prefer tool-provided fingerprints or issue identities that support tracking.
- Keep paths and line numbers as navigation metadata, not the sole identity.
- When renaming or moving files, check the tool's rename/tracking capabilities.
- When rules or analyzers change, check for mass fingerprint churn.
- Never assume a finding was fixed merely because its old fingerprint disappeared.

### 5.2. Fingerprints Have Limitations Too

Fingerprints can change when:
- Rule IDs change.
- An analyzer upgrade changes identification logic.
- Methods or symbols are split/merged.
- Files are moved.
- Code structure changes heavily.
- One rule produces multiple similar findings in the same context.

Hence, unmatched fingerprints should enter a **needs reconciliation** state rather than being automatically classified as "new" or "fixed" in all cases.

### 5.3. Avoid Overly Naive Homegrown Fingerprints

A key like `ruleId + filePath + lineNumber` is easy to implement yet breaks under refactoring. If you must build one yourself, test renames, inserted lines, multiple findings of the same rule in one method, and edits to surrounding context. Prefer built-in tool tracking when available.

## 6. Gate Policy: Block New Issues While Keeping Legacy Debt Visible

A baseline is useful only alongside **clear policy on new findings**.

Example policy:

| New Finding Category | Illustrative Policy |
| --- | --- |
| Critical security or data-loss risk | Block; requires fix or authorized risk decision |
| High severity with clear runtime impact | Block per agreed rules and scope |
| Correctness defect in new code | Block when confirmed or backed by strong evidence |
| Medium maintainability issue | May block per rule or require a ticket, depending on impact |
| Minor style issue handled by formatter | Auto-fix via tool or warn |
| Unclassified finding | Route to triage; do not auto-treat as existing |

Severity levels must follow **project and tool definitions**, never tossing around "critical" without criteria. Analyzer warnings also need verification: false positives should not become permanent blockers.

### 6.1. Old Debt Is Not an Absolute Immunity Zone

Suppose a null-dereference finding is already in the baseline. A PR edits that exact area and adds a new call path making dereferencing more likely. You cannot say "it's an old warning, ignore it."

Ask:
- Does the PR introduce a new data path to the dangerous spot?
- Does the old finding become easier to trigger?
- Did severity or runtime conditions change?
- Can it be fixed in the same PR at reasonable cost?

An old finding can **become a new problem in impact** when context shifts. A baseline tracks history; it does not replace current risk assessment.

### 6.2. Do Not Exempt Overly Broad Files or Directories

If all of `legacy/` is excluded from the analyzer, new defects inside that directory also go undetected. When an exception for a special area is needed, document:
- Exact scope.
- Rationale and evidence.
- Which rule types are excluded.
- Owner.
- Review conditions and schedule.

Prefer **finding-level baselining** over excluding entire files/modules, unless tooling has documented technical limitations.

## 7. Ratchet: Hold or Improve Debt Levels Without Silent Regressions

A **ratchet** prevents quality from slipping backward: new changes cannot add debt, and over time the baseline shrinks as findings are resolved.

Example:
- Initially, 300 findings are recorded.
- After several PRs, 285 old findings remain.
- A new PR introduces 2 new findings while fixing 10 old ones.
- The "no new findings" policy still blocks that PR or requires resolving the 2 new findings before merge.

This prevents teams from trading away new severe defects by cleaning up minor legacy debt.

### 7.1. Total-Count Ratchets Can Hide Shifts

If a gate only enforces `currentCount <= baselineCount`, a PR could delete 20 minor warnings while adding 1 critical warning and still pass. Therefore combine:

- **Delta by finding identity:** which new findings appeared?
- **Severity/category:** what kind of new issues are they?
- **Resolved findings:** which old issues were actually fixed?
- **Scope completeness:** did the scan run completely?
- **Aggregate metrics:** use only as supplementary signals, not in place of the finding list.

### 7.2. "Do Not Make Things Worse" Must Be Clearly Defined

A policy might state:
- Zero new blocker findings.
- No increase in new findings for selected maintainability rules.
- Coverage on new code not below the module threshold.
- No new flaky tests or skipped required checks.
- Baseline may only shrink or change with review.

Avoid vague rules like "quality score must not decrease" unless you specify how the score is calculated, what data is excluded, and how severities are weighted.

## 8. Handling Old Findings When a PR Touches That Code

This situation is frequently mishandled.

An old finding sits in a method. A PR modifies that method for a new requirement. There are three possibilities:

1. **Old issue remains unaffected:** continue tracking it, while checking whether the PR raises risk.
2. **Old issue is resolved:** verify the rule no longer triggers and update baseline status per process.
3. **Old issue shifts or changes location:** match identity rather than treating it as fixed or newly created solely by line number.

### 8.1. When Should Fixing in the Same PR Be Required?

It can be required when:
- The old finding sits right in the edited lines and fixing it is low-risk.
- It alters the behavior of the new feature.
- It is a blocker under current policy.
- The PR makes the finding easier to exploit or broader in impact.
- New tests would be unreliable while the old issue remains.

Do not force authors to clear an entire module's debt when touching an unrelated branch. If expanding scope makes the PR hard to review or roll back, file a separate issue linked to the finding.

### 8.2. Do Not Turn Baselined Files into "No-Touch Zones"

If every file containing a finding requires fixing everything before editing, the team will avoid improving existing code. A balanced approach:
- Keep old findings traceable.
- Evaluate the impact of the current diff.
- Fix directly related issues when justified.
- Split independent debt into tracked work.

A baseline should **pave the way for safe changes**, not freeze legacy code.

## 9. How Should the Baseline Be Updated?

The baseline needs updating when:
- One or more findings have been fixed and verified.
- Rules or analyzers are intentionally upgraded.
- Module scope changes.
- Files are moved or restructured such that identities need reconciliation.
- Severity policies or rule groups change.
- An exception is approved with defined scope and expiration.

However, updating the baseline must be **a reviewed change**, not an automatic step running after every PR.

### 9.1. Controlled Update Workflow

1. Run the analyzer on the reference milestone with the recorded version and config.
2. Generate a diff between the current baseline and the new snapshot.
3. Classify added, retained, fixed, disappeared, or unmatched findings.
4. Confirm disappeared findings were actually fixed, not dropped by rule/file exclusions.
5. Review new findings or severity changes.
6. Record rationale and owners for any exceptions.
7. Commit the baseline along with evidence and any config changes.
8. Monitor pipeline outcomes after merge.

### 9.2. Do Not Auto-Accept Every New Finding into the Baseline

A common anti-pattern:

~~~text
Every PR:
  run analyzer
  overwrite baseline with all current results
  run gate against the newly written baseline
~~~

If you do that, new findings enter the baseline inside the PR itself and are never caught. The gate becomes **a recorder that rubber-stamps issues after letting them pass**.

The baseline should be updated only through a protected workflow, typically after a PR has been evaluated and an explicit decision has been made.

### 9.3. Analyzer Upgrades Require a New Reference Milestone

When upgrading versions, results can:
- Add new rules.
- Fix false positives.
- Change severities.
- Change fingerprints.
- Analyze deeper and surface previously unreported old issues.
- Remove rules or alter calculations.

Do not dump hundreds of findings from a version upgrade into the baseline without triage. Create a separate PR for the upgrade, analyze the delta, and decide which new rules start blocking from that point forward.

## 10. Distinguish Baseline, Suppression, and Risk Acceptance

These three mechanisms are often confused:

| Mechanism | Purpose | Consequence |
| --- | --- | --- |
| **Baseline** | Record findings existing at a baseline milestone to compare later runs | Old findings remain visible and trackable |
| **Suppression / ignore** | Suppress display or application of a rule/finding in a defined scope | Can lose signal if scope is too broad |
| **Risk acceptance** | Authorized person accepts an identified risk under specific conditions | Risk persists and requires controls/tracking |

For instance, a security warning is confirmed as a real issue yet cannot be fixed immediately. The team may record it in the baseline for history, but **must not use the baseline to pretend the risk has been accepted**. Temporary acceptance requires a decision, rationale, compensating controls, owner, and expiration.

### 10.1. Suppressions Must Be Narrow and Justified

If a finding is verified as a false positive, location- or rule-level suppression may be needed depending on the tool. Document rationale and evidence. Do not turn off a rule repository-wide for one special case.

### 10.2. Do Not Use a Baseline to Bypass Vulnerability Processes

Findings involving exposed secrets, authorization, injection, or data loss must be evaluated under security policy. Having pre-existed does not automatically reduce their severity.

## 11. Java Example: Classifying New Findings Against a Baseline

Real analyzers have their own fingerprinting mechanisms. The example below illustrates only the **comparison policy** using a tool-provided list of identities; do not build fingerprints from raw source lines yourself.

~~~java
import java.util.Objects;
import java.util.Set;

record Finding(String fingerprint, String ruleId, String path) {
    Finding {
        Objects.requireNonNull(fingerprint, "fingerprint");
        Objects.requireNonNull(ruleId, "ruleId");
        Objects.requireNonNull(path, "path");
    }
}

enum FindingState {
    EXISTING,
    NEW
}

final class BaselineComparator {
    static FindingState classify(
            Finding finding,
            Set<String> baselineFingerprints) {

        Objects.requireNonNull(finding, "finding");
        Objects.requireNonNull(
                baselineFingerprints, "baselineFingerprints");

        return baselineFingerprints.contains(finding.fingerprint())
                ? FindingState.EXISTING
                : FindingState.NEW;
    }
}
~~~

This code expresses the rule: **a finding whose identity is in the baseline is classified as existing; otherwise it is new**. In a real system, add unknown/moved states, rule versions, scope completeness, and severity. Never let such a simple comparator make the entire merge decision alone.

### 11.1. Testing the Classification Rule

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Set;
import org.junit.jupiter.api.Test;

class BaselineComparatorTest {
    @Test
    void classifiesKnownFingerprintAsExisting() {
        Finding finding = new Finding(
                "fp-legacy-001",
                "METHOD_COMPLEXITY",
                "src/main/java/example/Legacy.java");

        assertEquals(
                FindingState.EXISTING,
                BaselineComparator.classify(
                        finding, Set.of("fp-legacy-001")));
    }

    @Test
    void classifiesUnknownFingerprintAsNew() {
        Finding finding = new Finding(
                "fp-new-002",
                "SQL_INJECTION",
                "src/main/java/example/Legacy.java");

        assertEquals(
                FindingState.NEW,
                BaselineComparator.classify(
                        finding, Set.of("fp-legacy-001")));
    }
}
~~~

The tests verify the comparator under the illustrative policy. They **do not verify** that the analyzer produces stable fingerprints or that the pipeline pulls the baseline from the right branch. Those conditions must be verified at integration level.

### 11.2. New Findings in Old Files Must Still Be Caught

In the second test, the SQL injection finding in `Legacy.java` is classified as new because its fingerprint is not in the baseline. File path alone does not determine whether a finding is old or new.

That is why you should avoid logic like:

~~~java
// Insufficiently precise: exempts every finding in a file that once had issues.
if (baselinePaths.contains(finding.path())) {
    return FindingState.EXISTING;
}
~~~

One file can contain multiple distinct issues introduced at different times.

## 12. Using Baselines for Coverage and "New Code" Metrics

Static analysis is not the only place needing a baseline. Several quality metrics are evaluated on **new or modified code**.

### 12.1. Coverage

Suppose a legacy module has 42% line coverage. Setting a gate requiring 80% across the entire module may be impossible to adopt immediately. A transitional policy might:
- Prevent coverage on new code from dropping below a chosen threshold.
- Require tests for new critical business branches.
- Track overall coverage as a long-term improvement goal.
- Add tests for high-risk areas on a schedule.

However, coverage is not an oracle. A test executing lines without verifying outcomes can still miss defects. Gates must consider **whether tests verify key behavior**, not just percentages.

### 12.2. Complexity and Duplication

A module with many historically complex methods can use a baseline to avoid adding new methods above threshold while gradually reducing old hotspots. Avoid practices like:
- Splitting methods solely to lower complexity scores when the flow becomes harder to follow.
- Copying code to another file so duplication falls outside scope.
- Adding directory-wide exclusions without justification.
- Lowering thresholds or altering rules inside feature PRs just to pass gates.

### 12.3. Stable Tests and Flaky Checks

Do not add a flaky test to the baseline and consider it solved. A separate quarantine status may be needed, yet the test must remain executed and tracked. Baseline findings and test stability status are two different types of data.

### 12.4. New Quality and Legacy Debt Should Have Two Views

A dashboard can display:
- **New code gate:** new issues in the PR or development period.
- **Legacy debt:** existing findings by severity, age, and owner.
- **Debt trend:** findings resolved, newly added, or reintroduced.
- **Coverage/metric trend:** changes by module and over time.

Do not collapse everything into a single score if readers cannot tell **what improved and what risks remain**.

## 13. Common Baseline Failure Modes

### 13.1. PR Updates the Baseline Itself to Pass the Gate

**Signal:** baseline file changes in the same PR with no explanation of added/removed findings.

**Risk:** new findings silently accepted.

**Control:** baseline updates require separate review; pipeline pulls reference from the target branch and reports finding diffs.

### 13.2. Rules Disabled and Findings Vanish

**Signal:** finding count drops sharply right after a config edit.

**Risk:** dashboard shows debt shrinking while the analyzer simply stopped looking for issues.

**Control:** review rule/config edits, record configuration identity, and compare scan scopes.

### 13.3. File Renames Turn Old Findings into "New" Ones

**Signal:** PR moves a package and reports many new findings matching old ones.

**Risk:** path-dependent fingerprints or tool lacking rename tracking.

**Control:** use appropriate tracking features, reconcile diffs, and keep moved/unknown states when uncertain.

### 13.4. Incomplete Full Scan Still Passes the Gate

**Signal:** build misses dependencies, modules are skipped, or analyzer reports incomplete while pipeline checks only finding count.

**Risk:** zero findings merely because code could not be analyzed.

**Control:** gates must verify scan status, module coverage, and analysis errors; incomplete must never count as pass.

### 13.5. Severity Shifts After an Upgrade

**Signal:** the same finding moves from minor to critical or vice versa.

**Risk:** comparing only by fingerprint misses risk changes.

**Control:** analyze severity deltas and roll out new policies in a controlled way. Old findings may need re-triage if impact is reassessed.

### 13.6. Stale Baseline Without Owners

**Signal:** many findings have existed for years with nobody knowing why or any remediation plan.

**Risk:** baseline becomes an indefinite exemption list.

**Control:** categorize by module/owner, age, severity, and risk; plan debt reduction and review periodically.

## 14. Process for Rolling Out a Baseline the First Time

### Step 1 — Choose the Gate Objective

Decide whether the baseline covers static analysis, tests, coverage, complexity, or specific rule groups. Do not try to solve every problem with one baseline.

### Step 2 — Select the Authoritative Source

Choose the protected branch and defined commit. Record tool version, configuration, JDK, and scope.

### Step 3 — Run Full Analysis

Ensure build and scan complete. Record any analysis errors, skipped modules, and limitations. Never build a baseline from a partial run.

### Step 4 — Triage High-Risk Findings

Before recording all debt, inspect critical/high security, data loss, access control, and correctness findings. Severe findings must not be auto-"accepted" just because they are old.

### Step 5 — Create and Review the Baseline

Save the snapshot or tracking config. Review the diff, identities, severities, scope, and data source. Record separately approved exceptions.

### Step 6 — Enable the Gate for New Findings

Choose which rules block, which warn, and which conditions require investigation. Trial on a few PRs to verify baseline tracking works as expected.

### Step 7 — Protect Baseline Updates

Define who can edit it, what evidence must accompany edits, how it is reviewed, and where decisions are recorded. Never let every PR overwrite the baseline automatically.

### Step 8 — Monitor and Reduce Debt

Assign owners for critical areas, watch trends, and resolve old findings by risk. When findings are fixed, update the baseline after verification.

## 15. Sample Repository Baseline Policy

The template below is a conceptual policy document, not a concrete CI config:

~~~markdown
# Quality baseline policy

Baseline source:
- Authoritative branch:
- Commit:
- Analyzer/version:
- Configuration identity:
- Module and file-type scope:

Comparison rules:
- Finding identity comes from:
- How new findings are classified:
- How moved/unknown findings are triaged:
- How resolved findings are verified:

Quality gate:
- Mandatory blocking finding groups:
- Warning finding groups:
- Incomplete scan handling:
- Retry and quarantine policy if applicable:

Baseline maintenance:
- Who may propose updates:
- Who reviews and approves:
- Evidence required:
- How analyzer/config upgrades are handled:
- Legacy debt review schedule:

Risk management:
- Severe security findings:
- Risk acceptance process:
- Owner, deadline, and compensating controls:

Reporting:
- New findings:
- Resolved findings:
- Existing debt by severity/owner:
- Scope and scan status:
~~~

A good policy must answer: **if a PR introduces one new bug into a file that already has ten old bugs, how will the gate catch it?** If the answer is merely "count total findings," the policy is not precise enough.

## 16. Common Mistakes

**"Having a baseline means old findings are accepted."** No. A baseline only records history; risk acceptance is a separate decision with an owner and conditions.

**"Files with existing findings need not block new findings."** Wrong. An old file can receive new vulnerabilities or defects; comparison must be at the finding level.

**"Total findings not increasing means the gate passes."** Insufficient. One new critical finding can be masked by several disappearing minor findings.

**"Re-running the analyzer and overwriting the baseline is a fast update."** This can absorb new issues without triage. Baseline updates need review and evidence.

**"Disappearing findings are fixed."** They might disappear due to excluded files, disabled rules, incomplete scans, or changed fingerprints. Verify scope and cause.

**"Line numbers are stable identities."** No. Adding lines or moving code shifts positions; use proper tracking and handle unmatched findings.

**"The baseline should always live on the PR branch so pipelines run easily."** If a PR can modify the reference benchmark unchecked, the gate can be bypassed. The baseline source must be trusted and protected.

**"Legacy code does not need security checks."** Wrong. Existing severe risks still need handling under security policy even if pre-existing.

**"High new-code coverage means good tests."** No. Coverage does not prove assertions and oracles are right.

**"Fewer baseline findings prove higher quality."** Only when scan scope and configuration match, findings are verified, and items were not arbitrarily excluded.

**"Old debt unrelated to the PR needs no tracking."** No. It still needs owners, trends, and remediation plans matched to risk.

## 17. Applied Exercises

### Case A — New Finding in a File with Old Debt

The baseline records two complexity warnings in `LegacyOrderService.java`. A PR edits that class and introduces a SQL injection warning in a new method.

**Question:** How should the gate classify them?

**Hint:** The two known complexity findings remain existing if identities match; the SQL injection is a new finding even though the file is in the baseline. Handle per security policy, without path-based exemptions.

### Case B — Findings Drop After Disabling a Rule

After a configuration edit, reports drop from 120 findings to 70. There was no corresponding code PR.

**Question:** Can you conclude technical debt decreased?

**Hint:** Not yet. Check which rules were disabled or changed severity, which modules are still scanned, and analyzer versions. This may be a scope change rather than resolved findings.

### Case C — File Rename Turns Findings into New Ones

A PR moves a package from `legacy.billing` to `billing.core`. 30 old findings reappear under the new paths.

**Question:** How do you handle this without falsely blocking or missing real issues?

**Hint:** Check the analyzer's fingerprinting/tracking and rename mapping. Classify as moved/unknown, reconcile rules, symbols, and code context; do not blindly delete or accept everything.

### Case D — An Old Critical Finding Already in the Baseline

The scanner flags a pre-existing critical authorization flaw. The team wants to enable the new gate and let it pass because "this PR didn't create it."

**Question:** Can the baseline be used to ignore it?

**Hint:** A baseline distinguishes history, not risk acceptance. Triage, remediate, or go through an authorized security risk-acceptance process with an owner and deadline. Policy may block release until decided.

### Case E — PR Adds Its Own Findings to the Baseline

The pipeline runs the scan on the PR, writes new results into the baseline, and compares against that same baseline. The gate always reports zero new findings.

**Question:** What is wrong?

**Hint:** The baseline is no longer an independent trusted benchmark. The pipeline must compare PR results against the baseline from the target branch/reference commit; baseline updates require a separate reviewed workflow.

### Case F — Refactoring Shifts an Old Finding's Line Number

A nullability finding sat on line 80 before refactoring and is now on line 95. Its fingerprint changed, so the tool flags a new finding.

**Question:** Should it automatically be marked existing?

**Hint:** Not automatically without evidence. Reconcile symbol, rule, data path, and content; use moved/unknown status when needed. If refactoring actually created a new null path, that may be a new finding in impact.

### Case G — Baseline Lacks Analyzer Version

After a tool upgrade, the team cannot explain why 50 new findings appeared.

**Question:** What metadata was missing and must be added?

**Hint:** Analyzer/version, configuration identity, rule set, scan scope, commit, and build environment. Establish a controlled upgrade milestone, triage the delta, and then decide gating.

### Case H — New-Code Coverage Passes While Missing Boundary Checks

A PR achieves 90% coverage yet fails to test the fee threshold. A `>` instead of `>=` bug slips through.

**Question:** Is a coverage baseline enough protection?

**Hint:** No. Coverage measures execution, not correctness. You need specification-backed assertions for values just below, at, and above the threshold.

## 18. Checklist Before Adopting a Baseline

- **Objective:** which rules and quality decisions is the baseline used for?
- **Source:** from which authoritative branch/commit is the snapshot taken?
- **Scope:** does the analyzer scan all relevant modules and artifacts?
- **Configuration:** are version, rule set, JDK, and config identity recorded?
- **Identity:** how are findings fingerprinted, and are renames/moves handled?
- **Comparison:** are new findings inside old files still detected?
- **Severity:** are severe issues handled under dedicated policies?
- **Trust:** can a PR alter the baseline or disable rules without review?
- **Updates:** are findings removed from the baseline only after verification rather than mere disappearance?
- **Unknowns:** are unclassified results prevented from being silently ignored?
- **Ratchet:** does the gate block new findings by severity rather than comparing totals alone?
- **Debt:** do old findings have owners, trends, and reduction plans?
- **Integration:** are incomplete, skipped, and failed scans distinguished from passes?
- **Transparency:** do reports clearly separate new, existing, resolved, and moved findings for reviewers?

## 19. Conclusion

**A baseline allows raising quality standards on an existing codebase without forcing the team to fix all technical debt at once.** It establishes a reference point so new changes do not silently degrade quality while old issues remain tracked and addressed by risk.

To preserve detection capability, a baseline needs a trusted source, sufficiently stable identities, verified scan scope, and a reviewed update workflow. New findings in old files must still be caught; severe pre-existing findings still require risk decisions; disappearing findings must be verified before being marked fixed.

In **CODE_QUALITY_FUNDAMENTALS**, using baselines properly makes code **more reliable by preventing new issues from slipping through, easier to understand by separating legacy debt from current changes, and easier to change through verifiable step-by-step quality improvements**.
