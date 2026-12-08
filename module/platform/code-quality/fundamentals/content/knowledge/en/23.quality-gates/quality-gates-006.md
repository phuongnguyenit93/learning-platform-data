# Preventing New Bugs While Managing Backlog with Baselines

## 1. Lesson Objectives

In the **Quality Gates** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, we learn how to apply a practical quality gate to a repository that already contains legacy code and a large backlog of existing issues. The goal is **to prevent new changes from degrading quality further**, while keeping existing issues visible with a plan to resolve them.

The module aims to **understand the attributes that determine whether source code is reliable, understandable, and changeable**. A long-lived repository may contain static analysis warnings, missing tests, high complexity, or suboptimal dependencies. Requiring all issues to reach zero before enabling CI may prevent the team from ever adopting it. Ignoring all warnings because "legacy code has always been like this" allows new bugs to keep accumulating.

After this lesson, you can:

- Explain what a **baseline** is and how it differs from disabling rules or ignoring warnings.
- Distinguish **total existing issues** from **new or worsened issues in the current change**.
- Design issue identification using stable fingerprints, avoiding naive reliance on line numbers or total warning counts.
- Gate new code, control exceptions, and shrink the baseline over time.
- Walk through a Java example where a new integer-overflow bug is caught while legacy warnings remain in the repository.
- Integrate checks into CI with complete scanning, the exact commit, and the right scope.
- Evaluate false-positive and false-negative risks and handle tool or baseline failures.

## 2. The Problem: A Repository with Existing Quality Debt

Suppose a Java application has been developed over several years. The initial scan records:

- 45 reliability warnings, including several potential bugs requiring investigation.
- 70 maintainability warnings such as overly complex methods or duplicated logic.
- 5 improper architectural dependencies.
- Several packages lacking sufficient test coverage.

These are **hypothetical numbers for illustration**, not an evaluation benchmark for every project.

If the team sets the condition "CI is green only when the entire repository has zero warnings," every PR is blocked by problems that may have existed for years, lie outside the change's scope, and require their own remediation plan.

If the team turns off static analysis or marks all warnings as unimportant, new bugs introduced by PRs can slip through as well.

A balanced approach is:

1. **Record the reviewed current state** at a reference milestone.
2. Continue displaying and managing existing issues.
3. Compare each change against that milestone to detect **new or worsened issues**.
4. Accept a PR only when it introduces no new violations within the gate scope and all other required checks pass.
5. As old issues are fixed, update the baseline so the debt gradually shrinks.

That is the meaning of **preventing new bugs while managing backlog with baselines**. A baseline helps manage the starting point; it does not turn existing issues into correct or safe code.

## 3. What Is a Baseline?

A **quality baseline** is a record of existing issues accepted as managed debt at a specific reference point in time or version. The system uses it to distinguish:

- **Existing (legacy) issue:** an issue already present in the baseline and not yet fixed.
- **New issue:** an issue not in the baseline that appears in the code under check.
- **Worsened issue:** an existing issue that changes in a way that increases its severity or widens its impact according to defined policy.
- **Fixed issue:** an issue in the baseline that is no longer detected by the tool or has been confirmed resolved.
- **Reintroduced issue:** an issue previously fixed and removed from the baseline that later reappears.

A baseline can be represented as an issue list, a report snapshot, a commit milestone, or a tool's "new code" comparison mechanism. Implementation depends on the tool, but the **governance semantics must be clear**: old issues remain visible, while new changes must pass the appropriate gate.

### What Is a Baseline Not?

| Practice | Is It a Good Baseline? | Reason |
| --- | --- | --- |
| Saving a triaged list of issues at a reference commit | **Possibly** | Enables matching individual issues and tracking fixes. |
| Disabling a rule that reports many errors | **No** | Loses the ability to detect new bugs of the same kind. |
| Excluding an entire legacy directory without scope/rationale | **No** | New bugs inside that very directory may go undetected. |
| Recording a number "currently 120 warnings" and blocking only above 120 | **Insufficient** | One new issue can appear while one old issue disappears; the total remains unchanged. |
| Marking all warnings as false positives | **No** | Classification is not based on investigation and distorts information. |
| Taking a snapshot, reviewing by category, and assigning owners to legacy debt | **Possibly** | Establishes an accountable starting point that can shrink. |

**A baseline is not a license to ignore bugs.** It is a way to record debt under control while maintaining standards for new changes.

## 4. Comparing New Issues Instead of Only Total Counts

Suppose the baseline has 120 issues. A PR:

- Fixes 1 old issue.
- Introduces 2 new issues.

The total after the change is **121**.

If the gate only checks "total issues must not exceed 120," the PR is blocked—which may be reasonable because the net count increased. However, that count does not reveal **which two new issues were created**, which old issue was fixed, or the severity of each.

A more dangerous case:

- A PR fixes 5 old issues.
- The PR introduces 5 new issues, including a critical security bug.
- The total remains 120.

A gate based solely on total count may let it pass, even though the change introduced a severe new risk.

| Comparison Method | What It Can Answer | Weakness |
| --- | --- | --- |
| **Total issue count** | How much did current debt grow or shrink? | Does not identify identity, severity, or origin of new issues. |
| **Issue count by severity** | Did critical warnings increase? | Can still hide a new issue replacing an old issue of the same severity. |
| **Issue diff by fingerprint** | Which issues are new, old, fixed, or changed? | Requires stable fingerprints and consistent scan scope. |
| **New-code analysis** | Do changes within the "new code" period/diff have violations? | Depends on the reference milestone and how the tool defines new code. |
| **Checks on changed lines** | Which issues map directly to the current diff? | Can miss bugs caused by changes in configuration, dependencies, or related flows outside the diff lines. |

**Use issue identity and severity to decide the gate; use totals to track debt trends.** The two metrics answer two different questions.

## 5. Fingerprints: Identifying an Issue Across Multiple Scans

To know whether an issue was already in the baseline or newly introduced, the tool needs a way to identify it. A **fingerprint** is an identifier for an issue across analysis runs.

A fingerprint may be based on a combination of:

- Rule ID or issue type.
- Related artifact/package/class/method.
- A slice of code context or logical location.
- Normalized source position as supported by the tool.
- Additional information needed to distinguish multiple violations of the same rule in one class.

Illustrative example:

```text
Rule: java:Sxxxx
Component: checkout-core
Symbol: CheckoutCalculator#calculateTotal
Context: multiplication of price and quantity without overflow check
Fingerprint: <value generated by the analysis tool>
```

This is a **conceptual description**, not the fingerprint format of a specific tool.

### Why Shouldn't You Rely Solely on Line Numbers?

Suppose an issue is on line 80. When a comment or import is added at the top of the file, the issue shifts to line 84 even though the logic has not changed. If the baseline identifies issues solely by line number, it may be treated as a new issue.

Conversely, a different issue added at line 80 after the old line was fixed could be mistaken for the old issue if the identifier is too coarse.

A good fingerprint should be **stable when code is moved or formatted**, while still distinguishing different violations. This capability varies by tool and rule type; no tool has perfect fingerprints in all situations.

### Review Required When Fingerprints Change

An issue may appear as new after:

- Renaming a package, class, or method.
- Splitting/merging files and moving logic.
- Upgrading the analyzer version, changing how fingerprints are computed.
- Changing rules or profiles, altering classification.

Do not automatically assume every issue with a new fingerprint is a new bug; nor should you automatically assume it is an old issue. Inspect the **context, diff history, and relevant rule** before updating the baseline.

If the tool does not support stable fingerprints, combine **new-code comparison**, changed-line scopes, and manual review. Document the limitations so the gate is not claimed to be stronger than it actually is.

## 6. Baselines and "New Code" Are Not Identical

Two common implementation approaches:

### 6.1. Baseline Snapshot Comparison

A scan generates an issue list at a reference commit. Each PR is scanned again, and issue identities are compared:

- Present in both: existing issue still remaining.
- Present only in new results: new issue or an existing issue not stably matched.
- Present only in baseline: fixed issue, no longer detected, or outside the new scan scope.

The advantage is tracking **individual specific issues**. The drawback is maintaining the snapshot and handling fingerprint changes, rule config changes, and analyzer upgrades.

### 6.2. "New Code" Analysis

Some quality platforms allow defining new code by:

- Changes since a specific date or release version.
- Differences against the main branch or a reference branch.
- The pull request's commit/merge base.

The gate applies certain conditions only to the new-code scope. This reduces manual baseline file management, but requires properly configuring the **reference branch, merge base, or time window**.

For example, if the reference branch is misconfigured, the entire repository might be treated as "new code," or conversely, the current diff might be skipped. A green gate in that situation is meaningless.

### Which Approach to Choose?

| Project Condition | Suitable Approach |
| --- | --- |
| Tool provides reliable new-code analysis and main branch is steadily managed | Use tool-configured new-code baseline, carefully verifying the reference branch |
| Want to track specific old issues, assign owners and deadlines | Snapshot baseline with issue identities |
| Small repository, few rules, and easy to isolate legacy areas | Controlled baseline or fingerprint-based exception list |
| Substantial generated/vendor code | Clearly partition scope, document exclusion reasons, and verify product code is still scanned |

Approaches can be combined. For example, use a new-code gate for static analysis while maintaining a tracked backlog of existing security issues with owners and remediation plans.

## 7. Java Example: A New Bug in a Repository with Legacy Warnings

Suppose the repository has a legacy class `LegacyInvoiceFormatter` containing several complexity and naming warnings. These warnings are recorded in the baseline with dedicated remediation tickets.

A new PR adds a line-item total calculation function:

```java
// LinePricing.java — version with a new bug.
public final class LinePricing {
    private LinePricing() {}

    public static long lineTotalVnd(long unitPriceVnd, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                    "quantity must be positive");
        }
        // Bug: long multiplication can overflow silently.
        return unitPriceVnd * quantity;
    }
}
```

The code validates quantity but fails to validate negative price, and multiplication can overflow. If the price is `Long.MAX_VALUE` and quantity is 2, the result can become negative or an incorrect value.

Suppose the baseline only contains issues in `LegacyInvoiceFormatter`. The issue in `LinePricing` has no fingerprint in the baseline and must therefore be treated as a **new issue** if the analyzer has a corresponding rule and the scan scope includes this class.

Fixed version:

```java
// LinePricing.java — version handling input contract and overflow.
public final class LinePricing {
    private LinePricing() {}

    public static long lineTotalVnd(long unitPriceVnd, int quantity) {
        if (unitPriceVnd < 0) {
            throw new IllegalArgumentException(
                    "unitPriceVnd must not be negative");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                    "quantity must be positive");
        }
        return Math.multiplyExact(unitPriceVnd, (long) quantity);
    }
}
```

Example contract:

- Price in VND is non-negative.
- Quantity is a positive integer.
- Result is price multiplied by quantity.
- If the product cannot be represented as a `long`, throw `ArithmeticException`.

### JUnit 5 Tests

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class LinePricingTest {
    @Test
    void calculatesOrdinaryLineTotal() {
        assertEquals(240_000L,
                LinePricing.lineTotalVnd(80_000L, 3));
    }

    @Test
    void rejectsInvalidPriceAndQuantity() {
        assertThrows(IllegalArgumentException.class,
                () -> LinePricing.lineTotalVnd(-1L, 1));
        assertThrows(IllegalArgumentException.class,
                () -> LinePricing.lineTotalVnd(100L, 0));
        assertThrows(IllegalArgumentException.class,
                () -> LinePricing.lineTotalVnd(100L, -1));
    }

    @Test
    void detectsMultiplicationOverflow() {
        assertThrows(ArithmeticException.class,
                () -> LinePricing.lineTotalVnd(Long.MAX_VALUE, 2));
    }

    @Test
    void acceptsLargestRepresentableValueWhenQuantityIsOne() {
        assertEquals(Long.MAX_VALUE,
                LinePricing.lineTotalVnd(Long.MAX_VALUE, 1));
    }
}
```

The tests protect the function's contract; static analysis may detect certain forms of unchecked multiplication depending on rules and configuration. **Do not assume every analyzer has a rule that automatically detects this specific business bug.** Where no suitable rule exists, reviews and tests must still guard the overflow condition.

### How Does the Baseline Apply in This Example?

| Component | Before PR | After Fixed PR | Meaning for the Gate |
| --- | --- | --- | --- |
| `LegacyInvoiceFormatter` | 4 old issues in baseline | 4 old issues remain | Tracked as debt, not blamed on the new PR |
| `LinePricing` | Did not exist | No new issues under enabled rules | No new debt added within scanned scope |
| Pricing unit tests | Did not exist | Normal, invalid-input, overflow tests | Behavioral evidence for the new API |
| Scanner | No PR result yet | Completed on current commit | Mandatory condition for the gate to be meaningful |

If the buggy version of `LinePricing` is submitted in the PR, the gate must detect the corresponding new issue and block per policy. After fixing, the new issue disappears. **The four old issues remain visible and must have a remediation plan**, rather than being stripped from the report just to make the dashboard green.

## 8. Designing a Meaningful Quality Gate

A quality gate is a set of conditions deciding whether a change **is permitted to advance past a stage**. For a repository with a baseline, separate at least two layers:

### 8.1. Conditions for New or Changed Parts

An example policy could be:

- No new high-severity security issues.
- No new confirmed blocker/critical bugs per the rule profile.
- No new cyclic dependencies between modules designated as independent.
- Required tests for the changed parts must pass.
- High-confidence rules must have no new violations.
- If an existing issue increases in severity or impact, it must be reviewed as a new/changed issue.

### 8.2. Conditions for the Entire Run

- The scanner must complete without timeouts or configuration errors.
- The report must correspond to the **exact commit/merge request** under evaluation.
- Scan scope must include all required source sets, modules, and files.
- The baseline/reference branch must be loaded and compared successfully.
- Mandatory rules must not be disabled outside of policy.
- Artifacts or reports must be fresh; do not use results from an earlier commit.

If the scanner fails to run or the baseline fails to load, the outcome must be **inconclusive/failure per policy**, never defaulting to PASS. "No issues reported" is different from "scanned and found no issues."

### 8.3. Tracking Legacy Debt Separately

The overall dashboard should still display:

- Total issues by type and severity.
- Issue age or duration in the backlog.
- Owners and remediation tickets.
- Issues fixed in the period.
- Baseline trend rising/falling across milestones.

The PR gate and the legacy debt dashboard serve **two different goals**: one protects the quality of new changes; the other helps the team pay down existing debt.

## 9. An Illustrative Gate Configuration

The following example illustrates the **configuration concept**, not the actual schema of SonarQube, Gradle, GitHub Actions, or a specific CI platform:

```yaml
qualityGate:
  analysis:
    required: true
    revision: current-pull-request-commit
    scope:
      include: production-source
      exclude:
        - generated-code
        - vendored-dependencies

  baseline:
    reference: approved-main-branch-snapshot
    comparison: issue-fingerprint
    missing-baseline: fail
    allow-automatic-refresh: false

  newIssues:
    security-critical: 0
    confirmed-bugs: 0
    architecture-boundary-violations: 0
    high-confidence-maintainability: 0

  tests:
    required-suites:
      - unit
      - architecture
    failed-tests: 0

  legacyDebt:
    report-all: true
    require-owner: true
    require-review-date: true
    trend: non-increasing
```

The `0` values in the example are **illustrative policies for allowed new issues**, not thresholds suitable for every organization. Rules with high false-positive rates or requiring manual triage can use an exception process. Security and data-corruption rules may need stricter gates than style rules.

The `exclude` section also requires caution: generated code and vendored dependencies may be excluded from certain analyses, but exact paths and generator/original-source verification must be defined. Do not exclude an entire application directory just because a few generated files reside in it.

### Pipeline Model

```mermaid
flowchart TD
    A["Pull request"] --> B["Build and run required tests"]
    B --> C["Static analysis / architecture scan"]
    C --> D{"Scanner and scope valid?"}
    D -->|No| X["FAIL or INCONCLUSIVE"]
    D -->|Yes| E["Compare issues against baseline"]
    E --> F{"Any new issue violating gate?"}
    F -->|Yes| G["FAIL: display new issues"]
    F -->|No| H["PASS: no increase in violations within gate scope"]
    H --> I["Report legacy debt and owners"]
```

The final condition does not mean "the repository has no bugs left." It only means **the defined conditions were met on the exact scan and configured scope**.

## 10. Process for Creating the Initial Baseline

Do not create a baseline by grabbing all current warnings and automatically marking them valid. Perform it with review:

1. **Choose a reference milestone:** usually a stable commit on the main branch that has been fully built and analyzed.
2. **Pin tools and rule profiles:** record scanner version, configuration, source scope, and exclusions.
3. **Run a comprehensive analysis:** ensure the scanner completes without missing modules/source sets.
4. **Classify issues:** bug, vulnerability, maintainability, architecture; evaluate severity, confidence, and exploitability/impact.
5. **Fix critical issues first:** do not put high-risk bugs into the baseline merely because they live in old code.
6. **Confirm false positives:** only close or suppress with evidence, rationale, and specific scope.
7. **Record fingerprints and metadata:** reference commit, rule, component, severity, owner, ticket, and review date.
8. **Review the baseline:** at least the quality lead and technical owner agree on the accepted debt.
9. **Enable the gate for new changes:** test with a PR containing a new issue and a PR that only fixes an old issue.
10. **Monitor the dashboard:** the baseline is the starting point of a debt-reduction plan, not the destination.

If the first scan reports 500 warnings, that does not mean all 500 must be accepted. Issues that can cause data loss, unauthorized access, or severe failures need remediation or an explicit risk decision before locking the baseline.

### Creating a Reproducible Baseline

For someone else to understand the results, a baseline should record:

| Information | Purpose |
| --- | --- |
| Commit SHA or reference release | Know the exact code serving as the starting point |
| Scanner version and rule profile | Explain differences when upgrading tools |
| Source scope and exclusions | Avoid comparing two different sets of code |
| Issue fingerprint/ID | Identify each issue across scans |
| Severity, confidence, issue type | Prioritize remediation and set appropriate gates |
| Owner/ticket | Know who tracks it and the remediation plan |
| Creation date and review date | Prevent the baseline from existing indefinitely |

Do not store secrets, customer data, or sensitive content in the baseline. Scanner reports may contain internal paths or code snippets; apply appropriate access policies.

## 11. Managing Exceptions Without Turning the Baseline into a Dump

Sometimes an investigated issue cannot be fixed immediately:

- A legacy API must remain compatible during a migration period.
- A rule triggers a false positive due to analyzer limitations, with confirmed evidence.
- A piece of generated code cannot be edited directly; the generator must be fixed.
- An architectural change must wait for an external dependency or release plan.

An exception should have:

1. **Specific issue** or very narrow rule/path.
2. **Technical rationale** and investigation evidence.
3. **Responsible owner** or owning team.
4. **Ticket/mitigation measures** if risk exists.
5. **Expiration date or review date**.
6. **Scope of applicability** and how to verify the exception does not mask new issues.

Do not suppress an entire rule because of a few false positives. Also do not use broad wildcards like `src/main/java/**` to silence all warnings in production source.

### Example Time-Bound Exception

```yaml
exception:
  issueFingerprint: "tool-generated-fingerprint"
  reason: "False positive confirmed via data-flow inspection"
  owner: "team-catalog"
  trackingTicket: "QUALITY-142"
  reviewBy: "2026-12-15"
  scope: "single issue in a single method"
```

This is an **illustrative template**, not configuration syntax for a specific tool. When the review date arrives, the team must verify whether the rule still triggers falsely, whether the analyzer version changed, and whether the issue can now be resolved differently.

## 12. Shrinking the Baseline Over Time

A baseline is only valuable if it **can shrink**. If every PR appends new issues to the baseline just to turn CI green, the baseline will grow forever and the quality gate becomes purely ceremonial.

A shrinking process:

1. When a PR fixes an old issue, confirm the issue actually disappears in the new scan.
2. Remove that issue from the baseline via a review process; do not simply delete metadata lines before scanning.
3. Update the ticket and owner to record the resolved debt.
4. Periodically select a group of issues by risk, age, or high-churn area to pay down.
5. When upgrading the scanner/rule profile, analyze the delta and update the baseline **deliberately**.
6. Track new issues, fixed issues, and debt age; do not look only at the end-of-period total.

Example quarterly report:

| Metric | Start of Period | Newly Introduced | Resolved | End of Period |
| --- | ---: | ---: | ---: | ---: |
| Critical issues | 8 | 1 | 3 | 6 |
| High maintainability issues | 42 | 4 | 10 | 36 |
| Architecture violations | 6 | 0 | 2 | 4 |

These numbers only illustrate how to read the report. For reclassified, reopened, or fingerprint-changed issues, the report needs clear accounting rules to avoid miscounting.

### Ratchet: Moving Only Toward Better Quality

A **ratchet** is the principle of preventing the quality of new or covered code from slipping backward past an agreed threshold. For example:

- Do not introduce new critical issues.
- Do not introduce new cyclic dependencies between protected modules.
- Do not let new-code coverage drop below a threshold the team confirmed is meaningful.
- Do not increase new debt under high-confidence rules.

A ratchet does not force every metric to decrease in every PR. A PR may increase local complexity when adding a valid business algorithm; evaluate with context and evidence rather than mechanically rejecting just because one number increased.

## 13. Configuration Mistakes Causing False Greens or False Reds

### 13.1. Scanner Does Not Scan Enough Yet Pipeline Passes

For example, a module is omitted from the analysis task or a source set is excluded in configuration. Reporting zero issues in that module does not mean the module is clean.

**How to mitigate:** check the count of analyzed files/modules, completion status, scanner logs, and scope configuration; scanner errors or incomplete reports must result in failure/inconclusive.

### 13.2. Baseline Regenerated on Every PR

If the pipeline captures a snapshot from the very commit under evaluation and compares that commit against itself, no issue will ever be flagged as new.

**How to mitigate:** the baseline must come from an approved reference milestone, never auto-refreshed to make the current PR green.

### 13.3. Wrong Reference Branch

New-code analysis may use the wrong merge base or reference branch. When the reference branch shifts, the scope of new code shifts too.

**How to mitigate:** test configuration on sample PRs, display the exact commit being compared against, and ensure the main branch is properly updated.

### 13.4. Unstable Fingerprints

Simply moving a method causes an existing issue to be flagged as new; or an overly broad fingerprint merges two distinct issues together.

**How to mitigate:** use the tool's semantic identifiers where available; inspect deltas after refactors and analyzer upgrades; do not blindly accept every fingerprint shift.

### 13.5. Relaxed Rule Profile

A PR modifies config to disable a rule or lower severity, making the gate green while actual quality does not improve.

**How to mitigate:** protect quality configuration files with proper review; every rule change must state rationale, scope, and impact assessment.

### 13.6. Overly Broad Exclusions

Excluding an entire directory because it contains some generated files leaves product code inside that directory unchecked.

**How to mitigate:** restrict exclusions to exact paths or source sets; inspect the list of scanned files after changing configuration.

### 13.7. Gating Solely on Counts

A critical new issue can be masked by several fixed old issues so the total count does not rise.

**How to mitigate:** compare individual issues or use new-code analysis; separate by severity and issue category.

### 13.8. Accepting Ownerless Suppressions

Suppressions live forever, no one remembers why they were added, and new issues can slip under the same scope.

**How to mitigate:** specific fingerprint, owner, rationale, ticket, and review deadline; inspect suppression scope during code review.

## 14. Distinguishing Quality Gates from Other Checks

A quality gate does not replace other quality assurance activities. It **combines results from multiple steps** under decision criteria.

| Mechanism | Purpose | Relationship to Baseline |
| --- | --- | --- |
| **Formatter** | Standardize code presentation | Can often be applied across the codebase automatically; large diffs still need review |
| **Compiler/build** | Verify syntax, types, and packaging | New build errors must block; a baseline of old warnings does not make broken builds valid |
| **Unit/integration tests** | Verify behavior and interactions | Existing failing tests should not be treated as ignorable debt if they are required PR tests |
| **Static analysis** | Find bug patterns and code risks | Baselines can separate old vs. new issues by fingerprint |
| **Architecture tests** | Protect dependency direction and boundaries | Can enforce that no new violations are introduced |
| **Dependency/security scan** | Detect outdated libraries, vulnerabilities, and license risks | Requires policy by severity and exploitability; never auto-accept critical vulnerabilities just because they are old |
| **Quality gate** | Aggregate PASS/FAIL conditions for a stage | Combines baseline, new code, tests, and scanner health |
| **Human review** | Evaluate intent, contracts, and context | Triage false positives, decide exceptions, and assess remaining risks |

Especially for **critical security vulnerabilities**, having existed before the baseline does not reduce their impact. A baseline records history; the organization still needs urgent remediation policies and explicit risk decisions. Do not use "legacy" as an automatic reason to keep deploying critical risks.

## 15. Handling a PR When New Issues Appear

When the gate reports errors, the author and reviewer can follow these steps:

1. **Verify the report belongs to the exact commit.** Check revision, reference branch, scan timestamp, and scanner status.
2. **Open the specific issue.** Read the rule, location, context, and data flow; do not look solely at counts.
3. **Verify the issue is real.** Construct the scenario, check the contract, test, or investigate false positives.
4. **Classify severity.** Bug, security, reliability, maintainability, or architecture; evaluate impact and confidence.
5. **Choose an action.** Fix, redesign, add tests, or propose a narrow exception with an owner and expiration if justified.
6. **Re-scan the exact revision.** Confirm the issue disappeared and no other new issue was introduced.
7. **Update the baseline if needed.** Only after a review decision; never add a new issue to the baseline just to bypass the gate.
8. **Record evidence.** Link the PR, ticket, test results, and rationale for risk acceptance.

If an issue is re-reported because its fingerprint changed after a refactor, the reviewer should verify whether it is **the same issue moved** or a brand-new violation. Do not force the author to disable the rule just to avoid handling an identification mismatch.

## 16. Self-Check Exercises

### Exercise 1 — Unchanged Total Count

The baseline has 80 issues. A PR fixes 4 old issues and introduces 4 new issues, including one high-severity security issue. The total remains 80.

**Question:** Can a gate checking only total count let it pass? How should it check instead?

**Hint:** It could pass if the condition is only that total count does not increase. Compare issues by fingerprint and severity or use new-code analysis; new security issues must be evaluated under their own policy.

### Exercise 2 — Baseline Created from the PR

The team's pipeline runs the scanner on the PR commit, saves the result as the new baseline, and then compares that same result against itself. The gate is always green.

**Question:** What is wrong? Where should the comparison reference come from?

**Hint:** The baseline is not independent of the change being checked. Use an approved snapshot from the main branch/reference release or configure a meaningful new-code period.

### Exercise 3 — Issue Disappears After Renaming

A class is moved to another package and renamed. The old issue vanishes from the list; an issue for the same rule appears at the new location.

**Question:** Should the old issue automatically be considered fixed and the new one considered new debt?

**Hint:** Insufficient basis. Inspect the fingerprint, logical context, and diff. It may simply be the same issue moved, or it could be a new violation. Triaging with review is required.

### Exercise 4 — Incomplete Scanner Run

Static analysis times out on the last module, yet the pipeline accepts the partial report and marks PASS because no new issues were reported.

**Question:** Is the result trustworthy? How should the gate handle it?

**Hint:** No. Without a complete report, the status must be failure/inconclusive per policy. Re-run or fix the scanner; never interpret missing data as "no bugs."

### Exercise 5 — Legacy Vulnerability

An old dependency has a critical vulnerability that predates the baseline. A PR only renames a variable and does not touch dependencies.

**Question:** Should it automatically pass because the issue is old?

**Hint:** You cannot conclude that based solely on the baseline. Apply security policy, exploitability, exposure, and mitigation controls; a baseline is not a risk exemption.

## 17. Pre-Activation Gate Checklist

- **Clear reference milestone:** which commit/branch/release serves as the baseline?
- **Reliable scanner:** are the tool, version, rule profile, and scan scope pinned?
- **Complete reporting:** does CI detect timeouts, import errors, missing modules, or stale reports?
- **Accurate issue comparison:** is there a reliable fingerprint or new-code mechanism?
- **Risk-based gating:** which rules must have zero new issues; which require manual review?
- **Reviewed baseline:** have critical issues been triaged, with owners and plans?
- **Bounded exceptions:** does every suppression have a rationale, scope, owner, and review date?
- **No automatic refresh:** can a PR add new issues to the baseline on its own to make the gate green?
- **Tested gate configuration:** is a PR with a new issue blocked; is a PR fixing an old issue recognized; does a failing scanner avoid reporting PASS?
- **Debt-reduction plan:** does a dashboard track existing issues, fixed issues, and backlog age?

A cautious rollout may run the gate in **report-only** mode briefly to verify configuration, but there must be a scheduled transition to enforcement and a designated owner. If report-only lasts indefinitely, the team becomes desensitized to warnings without taking action.

## 18. Key Takeaways

**Baselines prevent new bugs without forcing a repository to resolve all legacy debt at once.** Record the current state at a reviewed milestone, identify issues via reliable fingerprints or new-code mechanisms, gate by risk level, and keep the scanner running completely on the exact commit. Old issues must remain visible with owners and plans; new issues must never be auto-merged into the baseline just to make CI green. When each PR adds no new violations and the baseline shrinks deliberately, quality can **improve continuously without halting development**.
