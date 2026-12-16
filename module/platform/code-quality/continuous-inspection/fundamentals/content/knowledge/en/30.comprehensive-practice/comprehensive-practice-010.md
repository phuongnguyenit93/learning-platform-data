# Comparing Two Analyses and Explaining Metric Fluctuations

Continuous inspection produces numerous metrics after every analysis run: coverage, duplication, complexity, finding counts by severity, quality gate status, and execution duration. When comparing two analyses, teams may see a metric rise, fall, or stay flat. However, numbers are meaningful only in proper context: which repository and revisions were analyzed, whether they share the same baseline, whether analyzer/rule profiles match, whether source scope changed, and whether reports are complete.

Ignoring these conditions can lead to false conclusions that code improved or degraded. Coverage can rise because hard-to-test files were excluded from scope; findings can drop because rules were disabled; duplication can shift from an analyzer upgrade; and a gate can flip from pass to fail due to a new threshold. Conversely, a genuine code change might leave overall metrics nearly unchanged because legacy code dominates the denominator.

This lesson falls under **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, chapter **Comprehensive Practice**. You will complete an end-to-end exercise: verify comparability of two analysis runs, compute deltas and normalized rates, explain fluctuations in coverage/duplication/complexity/findings, pinpoint causes needing investigation, and write an evidence-backed comparison report.

## 1. Practice Objectives

After this lesson, you will be able to:

- Determine whether two analysis runs qualify for direct comparison.
- Cross-check repository, commit SHA, branch, baseline, analyzer, rule profile, and source scope.
- Separate metric changes caused by source edits from changes caused by measurement or environment drift.
- Compute absolute deltas, relative deltas, percentage points, and finding densities.
- Interpret coverage, duplication, complexity, findings, and quality gates in one unified view.
- Spot missing, stale, incomplete, or misattributed reports.
- Formulate hypotheses for unusual fluctuations and verify them against reports/source/tests.
- Prioritize actions by severity, impact, and evidence.
- Write a comparison report with clear conclusions, limitations, and next actions.

## 2. Questions to Answer When Comparing Two Analysis Runs

Before looking at numbers, establish the purpose of the comparison:

1. **Did the code change?** Do the two analyses inspect the same commit or two different commits?
2. **Was the measurement identical?** Were the analyzer, language plugin, rule profile, thresholds, and exclusions held constant?
3. **Was the scope identical?** Same repository, modules, source sets, and new-code definition?
4. **Was the data complete?** Did builds, tests, analyzers, and report uploads finish completely?
5. **Which metrics actually changed?** What are the absolute values, percentages, densities, and severity distributions?
6. **What causes explain the changes?** Source diffs, test edits, profile updates, baseline shifts, or environment changes?
7. **What decision is needed?** Gate pass/fail, remediation, further investigation, or measurement adjustment?

A strong comparison does more than state "metrics went up or down." It establishes trustworthiness, interprets significance, and defines next steps.

## 3. Identifying Each Analysis Run

Treat every analysis run as a uniquely identified record. Never compare two dashboard screenshots based solely on execution date.

| Field to Cross-Check | Meaning |
|---|---|
| Repository/project | Ensures both reports belong to the same codebase. |
| Commit SHA | Identifies the exact source revision analyzed. |
| Branch/PR and target branch | Establishes change context and baseline. |
| Analysis/run ID | Retrieves raw reports and run logs. |
| Analyzer engine/version | Detects changes in analysis behavior. |
| Language plugin/rule engine | Verifies parsers, detectors, and semantics. |
| Quality profile/ruleset revision | Shows enabled rules and active parameters. |
| Build tool/JDK/compiler | Verifies class files, language level, and build model. |
| Source scope/exclusions | Identifies included and ignored files. |
| New-code baseline | Defines the code set used for new-code metrics. |
| Gate policy/threshold | Explains quality gate pass/fail outcomes. |
| Report completeness | Confirms scans and reports finished without missing modules. |
| Timestamp/environment | Assists investigating runners, caches, dependencies, and timing. |

### Two Distinct Comparison Modes

**Same commit, different environment/tooling:** source is unchanged while analyzer, JDK, plugins, or profiles may differ. Purpose: measure tool drift and compatibility.

**Two different commits, identical measurement:** source changed while analyzer, profile, scope, and baseline policy remained stable. Purpose: evaluate quality shifts across development.

If both source and toolchain changed together, you cannot attribute the entire difference to code. Isolate variables by re-running a fixed commit under both old and new configurations, or explicitly state the limitation if reproduction is impossible.

## 4. Deciding Whether Two Reports Are Directly Comparable

Classify before calculating:

| Comparability Level | Condition | Interpretation |
|---|---|---|
| **Comparable** | Identical metric definitions, scope, profile, baseline policy, and report completeness; source revisions may differ intentionally. | Can compare fluctuations and investigate code impact. |
| **Comparable with caveats** | Minor known differences exist that can be quantified or isolated. | Comparable, yet caveats and their impact must be stated explicitly. |
| **Not directly comparable** | Analyzer, rules, source scope, baseline, or metric definitions changed significantly. | Do not connect into one continuous trendline; require dual-run or new anchor. |
| **Invalid/incomplete** | Wrong repository/SHA, missing reports, errored scan, or stale artifacts. | Do not draw quality conclusions; fix data or re-run. |

### Comparability Checklist

- Repository and module scopes match.
- Exact commit SHAs recorded for each run.
- Identical new-code/merge-base definitions.
- Analyzer and language plugins unchanged, or dual-run available.
- Rule profile, severity mappings, and parameters held constant.
- Exclusions and generated-code handling identical.
- Build/test/analyzer finished as required.
- Reports belong to the exact runs and not stale artifacts.
- Gate thresholds and policy revisions recorded separately.

If any condition fails, do not mask differences behind totals. Mark the comparison conditional or invalid.

## 5. Selecting Metrics and Understanding Their Calculations

Common metrics do not share units and should not be compared identically.

| Metric | Value Type | Appropriate Comparison | Notes |
|---|---|---|---|
| Line/branch coverage | Percentage | Percentage points plus scope/denominator. | Separate overall from new-code coverage. |
| Duplication | Percentage or clone count | Percentage points, clone groups, and source scope. | Threshold/token rules affect outcomes. |
| Complexity | Score or functions over threshold | Identical definition, distribution, and modules/hotspots. | Never mix cyclomatic with cognitive complexity. |
| Bugs/vulnerabilities | Finding count by severity/status | Count, density, and finding identity. | Do not treat all findings as equal risk. |
| Code smells | Finding count or effort estimate | Count, density, age, and remediation status. | Separate new issues from legacy issues. |
| Technical debt | Estimated time or ratio | Identical model and rule set. | Estimates depend on tool and policy. |
| Analysis duration | Duration | Seconds/minutes and p50/p95 across runs. | Separate queue time from execution time. |
| Quality gate | Pass/fail | Conditions, actual values, and policy revision. | Gates can flip from threshold or baseline shifts. |

### Percentage Points vs. Relative Percentage

When a rate moves from 84% down to 76%, the difference is:

\[
\Delta_{\text{pp}} = 76\% - 84\% = -8 \text{ percentage points}
\]

The relative change is:

\[
\frac{76 - 84}{84}\times 100 \approx -9.5\%
\]

In coverage/duplication reports, prefer percentage points (pp) to avoid ambiguity. If reporting relative change, state so explicitly.

### Count vs. Density

When code volume changes, absolute finding counts can rise simply because more new code was written. One normalization formula is:

\[
\text{Finding density} =
\frac{\text{Finding count}}{\text{Analyzed KLOC}}
\]

or findings per 1,000 lines of new code:

\[
\text{New-code finding density} =
\frac{\text{New findings}}{\text{New LOC}}\times 1000
\]

Use density only when numerator and denominator share the same scope, revision, and counting rules. Density adds context; it does not replace reviewing severities and individual findings.

### When the Initial Value Is Zero

You cannot compute relative percentage change by dividing by an initial value of 0. Report the count delta—for example, "increased from 0 to 1 high vulnerability"—and interpret its severity. Never write "infinite percent increase" as a meaningful finding.

## 6. Case Study Exercise: Two Analyses of the Orders Service

A team developing a Java Orders service wants to evaluate changes after a large PR. Two analyses were run on the same repository:

- **Analysis A:** baseline commit on the feature branch before changes.
- **Analysis B:** new commit after adding pricing logic and adjusting order-processing flows.

Environment metadata:

| Property | Analysis A | Analysis B |
|---|---|---|
| Repository | orders-service | orders-service |
| Commit | a1b2c3d | d4e5f6a |
| Branch | feature/new-pricing | feature/new-pricing |
| Analyzer | 6.2.1 | 6.2.1 |
| Java plugin | 4.5.0 | 4.5.0 |
| JDK/compiler toolchain | JDK 17 | JDK 17 |
| Quality profile | qp-java-17 | qp-java-17 |
| Gate policy | gate-v12 | gate-v12 |
| Source scope | src/main/java | src/main/java |
| Generated code exclusion | Identical | Identical |
| New-code baseline | c0ffee1 | c0ffee1 |
| Build/analyzer report | Complete | Complete |

Both reports share identical measurement rules and scope, while source revisions differ. Thus, this comparison is valid for assessing fluctuations caused by code changes, provided we also verify baseline and report metadata genuinely match.

### Raw Data

| Metric | Analysis A | Analysis B |
|---|---:|---:|
| Total analyzed LOC | 10,000 | 10,500 |
| New LOC | 500 | 700 |
| Overall coverage | 78% | 78% |
| New-code coverage | 84% | 76% |
| Overall duplication | 3.8% | 4.1% |
| New-code duplication | 2.0% | 4.5% |
| New bugs | 4 | 6 |
| New High vulnerabilities | 0 | 1 |
| New code smells | 8 | 11 |
| Total open findings | 38 | 42 |
| Functions exceeding complexity threshold | 12 | 14 |
| Analysis duration | 8 min 20 sec | 9 min 10 sec |
| Quality gate | PASS | FAIL |

Gate policy in this exercise:

- New-code coverage must be at least 80%.
- New-code duplication must not exceed 3%.
- Zero new High vulnerabilities.
- Scanner must complete and reports must attach to the exact commit.

These numbers are simulated data for practice. In real projects, pull values from raw reports and metadata of both runs.

## 7. Computing Differences Between Two Analyses

Conventions:

- A is the earlier analysis.
- B is the later analysis.
- Absolute delta = B minus A.
- For percentages, deltas are expressed in percentage points (pp).
- Relative delta is calculated only when A is non-zero and meaningful for that metric.

| Metric | A | B | Delta | Initial Interpretation |
|---|---:|---:|---:|---|
| Total LOC | 10,000 | 10,500 | +500 | Scope grew by 5% code. |
| New LOC | 500 | 700 | +200 | New code volume increased 40%. |
| Overall coverage | 78% | 78% | 0 pp | Unchanged across overall codebase. |
| New-code coverage | 84% | 76% | -8 pp | Clear drop in new code. |
| Overall duplication | 3.8% | 4.1% | +0.3 pp | Slight overall duplication increase. |
| New-code duplication | 2.0% | 4.5% | +2.5 pp | New code exceeds gate threshold. |
| New bugs | 4 | 6 | +2 | Count rose 50%. |
| New High vulnerabilities | 0 | 1 | +1 | New severe finding introduced. |
| New code smells | 8 | 11 | +3 | Count rose 37.5%. |
| Total open findings | 38 | 42 | +4 | Inspect issue lifecycle and scope. |
| High-complexity functions | 12 | 14 | +2 | Count rose; need denominator for rate. |
| Analysis duration | 500 sec | 550 sec | +50 sec | Increased 10%. |

Not every positive delta is bad, nor every negative delta good. Higher LOC can reflect new features; higher finding counts must be normalized by code volume and classified by severity. Dropping coverage and a new High vulnerability are top-priority signals to investigate.

## 8. Normalizing Findings by New Code Volume

New LOC grew from 500 to 700, a 40% increase. Looking purely at bug count rising from 4 to 6 exaggerates the degradation rate.

### Bug Density

Analysis A:

\[
\frac{4}{500}\times1000 = 8
\]

Analysis B:

\[
\frac{6}{700}\times1000 \approx 8.57
\]

Bug density rose from 8 to roughly 8.57 bugs per 1,000 new LOC, roughly a 7.1% increase. Count rose 50%, whereas density rose ~7.1%. Report both figures so readers see the effect of code volume.

### Code Smell Density

Analysis A:

\[
\frac{8}{500}\times1000 = 16
\]

Analysis B:

\[
\frac{11}{700}\times1000 \approx 15.71
\]

Code smell count rose from 8 to 11, yet density dipped slightly from 16 to ~15.71 per 1,000 new LOC. You cannot conclude from count alone that the code smell rate worsened. Inspect individual rules, severities, effort, and which findings genuinely belong to new code.

### Overall Issue Density

Analysis A:

\[
\frac{38}{10000}\times1000 = 3.8
\]

Analysis B:

\[
\frac{42}{10500}\times1000 = 4.0
\]

Open finding density rose from 3.8 to 4.0 per 1,000 LOC. This signal merits inspection, though total open issues can include legacy findings, new findings, and status changes. Verify issue identities and history before blaming the PR.

## 9. Interpreting Coverage Within Its Proper Scope

In the case study data:

- Overall coverage stayed flat at 78%.
- New-code coverage dropped from 84% to 76%, a drop of 8 percentage points.
- The gate requires at least 80% new-code coverage, so Analysis B fails this condition.

This shows overall metrics can mask degradation in new code. Legacy code makes up most of the denominator, keeping overall percentages stable even when test coverage on new changes drops sharply.

### What to Check Next?

- Were new tests added alongside the new functionality?
- Are pricing, rounding, boundary, and error paths tested?
- Do tests assert business outcomes or merely invoke methods?
- Did test tasks finish and produce complete reports?
- Is the new-code baseline accurately set to `c0ffee1`?
- Did source/test exclusions match between both runs?
- Were any production files reclassified into generated/test scope?

Coverage signals code execution, not test sufficiency. To assess test quality, inspect test cases, assertions, branch coverage, and regression evidence.

## 10. Interpreting Duplication and Complexity

### Duplication

New-code duplication rose from 2.0% to 4.5%, exceeding the 3% threshold. Investigate:

- Which files/modules contain the new clone groups?
- Do duplicated snippets share business meaning, or are they merely syntactically similar?
- Was validation/pricing logic copy-pasted?
- Can a shared abstraction be extracted without increasing coupling?
- Did generated code or exclusions change?

Do not refactor solely to lower a percentage. A wrong abstraction can tightly couple modules or obscure business differences. Use clone reports, reviews, and tests to decide.

### Complexity

Functions exceeding the threshold rose from 12 to 14. Without total function counts or module breakdown, we cannot compute a rate. Gather:

- Total measured functions.
- Before/after complexity values per function.
- Modified modules and files.
- Whether new functions or previously existing functions crossed the threshold.
- Which complexity metric was used.

If complexity rose in pricing logic, inspect conditional branches, nested flows, and rounding paths. Splitting into tiny methods does not automatically lower overall complexity; evaluate readability, cohesion, coupling, and testability.

## 11. Interpreting Findings by Severity and Status

Analysis B reports:

- 6 new bugs, up 2 from A.
- 1 new High vulnerability, up from 0 in A.
- 11 new code smells, up 3.
- Total open findings rose from 38 to 42.

Do not lump these together as "4 worse issues" or use density to downplay a High vulnerability. Classify findings:

| Group | Handling |
|---|---|
| New High vulnerability | Triage with top priority; verify exploitability, data flow, affected components, and remediation. |
| New bugs | Inspect rules, locations, callers, and tests; separate true positives from false positives. |
| New code smells | Assess maintainability, hotspots, and effort; prioritize by impact. |
| Open legacy findings | Track in separate backlog; do not blame the new PR without evidence. |
| Disappeared findings | Check remediation, suppression, scope, and rule status before closing. |

Cross-reference finding identities between both reports to see which issues are new, persisting, or resolved. Never infer per-finding state from net count deltas.

## 12. Explaining Quality Gate Fluctuations

Analysis A passed the gate; Analysis B failed. Under the hypothetical policy:

| Condition | Threshold | A | B | B Outcome |
|---|---:|---:|---:|---|
| New-code coverage | >= 80% | 84% | 76% | FAIL |
| New-code duplication | <= 3% | 2.0% | 4.5% | FAIL |
| New High vulnerabilities | = 0 | 0 | 1 | FAIL |
| Scanner/report completeness | Complete | Complete | Complete | PASS |

Gate B failed because three quality conditions were unmet. Since the scanner completed, this is neither an operational failure nor a missing report.

### Do Not Confuse Gate Failure with Analyzer Error

- **Gate fail:** reports complete, metrics/findings evaluated, and at least one policy condition unmet.
- **Analyzer error:** tool failed to complete or reports are untrustworthy.
- **Incomplete/unknown:** missing data, missing modules, or report/revision mismatch.
- **Pass:** all mandatory conditions evaluated and satisfied.

If the scanner errored, never interpret that as zero findings. If the gate failed on real findings, never bypass it merely to make the PR green.

## 13. Checking Data Integrity Before Explaining Fluctuations

Before attributing shifts to source edits, verify reports:

1. Commit SHAs for A and B match the two intended revisions.
2. Both reports belong to the same repository and branch context.
3. Analyzer/language plugin versions match.
4. Quality profiles and rule parameters are unchanged.
5. New-code baseline matches and makes sense.
6. Source scope, exclusions, and generated-code handling are unchanged.
7. Builds and tests completed; no modules were unexpectedly skipped.
8. Scanner reported no parser errors, missing classes, or partial analysis.
9. Reports were not pulled from caches or stale artifacts.
10. Gate policy and thresholds are recorded separately.

If differences appear, classify their impact:

- **No impact on inspected metric:** note it, while still comparing unaffected metrics.
- **Partial impact:** compare with caveats, isolating affected metrics.
- **Direct impact:** re-run or establish a new comparison anchor.

For example, if the scanner version changed while coverage reports still came from the same JaCoCo version and test data, coverage may remain comparable even if issue counts are not directly comparable. Do not discard all data when only one metric is affected; isolate scope accurately.

## 14. Distinguishing Source Changes from Tool/Configuration Drift

When a metric shifts unexpectedly, check these cause categories:

| Cause Category | Signals | Evidence |
|---|---|---|
| Source change | Diff adds new logic, tests, or modules. | Commit diff, changed LOC, file/module list. |
| Analyzer upgrade | Findings appear/disappear on unchanged source. | Tool versions, release notes, dual-run. |
| Rule/profile change | One rule group shifts in count or severity. | Profile revision, enabled rules, parameters. |
| Baseline change | New-code metrics shift despite similar diff. | Baseline SHA, merge base, new-code definition. |
| Scope/exclusion change | LOC or file counts shift unexpectedly. | Source inventory, exclusion list, generated-code rules. |
| Build/test change | Coverage or class analysis changes. | Test results, compiler/JDK, execution data. |
| Environment drift | Runtime or report completeness fluctuates. | Runner image, caches, memory, timeouts, logs. |
| Issue lifecycle change | Finding counts shift without matching source edits. | Issue status history, suppressions, deduplication. |

### How to Isolate Tool Impact

If an analyzer upgrade is suspected:

1. Pick one fixed commit.
2. Run both old and new analyzers on the exact same source scope.
3. Keep profiles equivalent or note exact differences.
4. Compare finding IDs, rule mappings, severities, and report completeness.
5. Triage newly appearing/disappearing findings.
6. Only then interpret differences across commits as source changes.

This is a same-commit dual-run. It separates tool drift from code changes.

## 15. When Should Two Runs Not Be Directly Compared?

| Change Between Two Runs | Problem | Handling |
|---|---|---|
| Analyzer version changed | Detectors/parsers may differ. | Dual-run on same commit or mark metrics non-comparable. |
| Rule profile changed | Finding sets and severities shift. | Record profile revision, map rules, and re-baseline if needed. |
| Source scope/exclusions changed | Denominators and file sets differ. | Compare over intersecting scope or report both scopes separately. |
| Baseline changed | New-code sets differ. | Re-establish baseline and do not chain old trendlines blindly. |
| JDK/compiler changed | Bytecode, API models, and coverage mappings may shift. | Check compatibility and re-run on locked toolchain. |
| Incomplete report | Missing findings or metrics. | Do not draw conclusions; re-run or mark incomplete. |
| Commit/repository mismatch | Comparing the wrong targets. | Discard report and fetch accurate artifacts. |

Partial comparison is possible when you know precisely which metrics are unaffected. Still state caveats explicitly and never generalize beyond the evidence.

## 16. Moving from Fluctuations to Root-Cause Hypotheses

Every fluctuation should yield a testable hypothesis.

Examples:

| Observation | Hypothesis | How to Verify |
|---|---|---|
| New-code coverage dropped 8 pp | PR added logic without tests for new branches. | Inspect diff, test cases, branch reports, and assertions. |
| New-code duplication rose 2.5 pp | Pricing logic was copied across service and handler. | Inspect clone groups and dependency graph. |
| Bug density rose slightly | Several new faulty patterns were added. | Review the 6 findings and confirm true positives. |
| 1 new High vulnerability | New data flow reaches a dangerous sink. | Inspect source/sink, data flow, dependencies, and exploitability. |
| Complexity count rose by 2 | Pricing method gained more branches. | Inspect complexity report and control-flow diff. |
| Scan duration rose 10% | Source grew or analyzer ran deeper data-flow checks. | Separate queue/execution times, module times, and runner resources. |

Never conclude root causes from metrics alone. Verify hypotheses with raw reports, source diffs, tests, or environment data.

## 17. Prioritizing Actions After Comparison

Not all fluctuations carry the same urgency. Rank by impact, severity, confidence, and effort.

An illustrative priority order for this scenario:

1. **New High vulnerability:** triage immediately per security workflow; determine affected paths and remediation.
2. **New-code coverage below gate:** add tests for critical business branches and error paths.
3. **New-code duplication above threshold:** inspect clone groups and refactor if blocks share responsibility.
4. **New bug findings:** verify each finding and add regression tests for true positives.
5. **Increased complexity:** prioritize hotspots with high churn or high impact.
6. **Increased analysis duration:** investigate if exceeding SLOs or slowing developer feedback.

This order fits the simulated dataset. In real projects, security policies, exploitability, business criticality, and available mitigations may adjust priorities.

## 18. Post-Remediation Verification Plan

After fixing, do not merely check whether the dashboard turned green. Also:

- Create a new commit and record its SHA.
- Run full builds/tests per policy.
- Run the analyzer on the exact source scope.
- Verify no modules are missing or reports stale.
- Verify target finding identities are resolved.
- Confirm coverage/duplication/complexity use identical definitions.
- Check gate conditions and actual values.
- Save before/after reports along with metadata.
- Document remaining findings, suppressions, or accepted risks.

If remediation altered source scope or baseline, document that change explicitly. Never compare new numbers against old ones as if measurement stayed identical.

## 19. Step-by-Step Practice Workflow

Follow the exercise in this sequence:

### Step 1 — Verify Metadata

- Record repository, commit SHAs, branch, run IDs, and timestamps for A/B.
- Compare analyzer, plugin, JDK, profile, gate policy, baseline, and exclusions.
- Assign a comparability level.

**Output:** metadata table with comparable/not comparable status and caveats.

### Step 2 — Normalize Data

- Confirm LOC and New LOC.
- Clarify whether coverage is overall or new-code.
- Clarify whether duplication is overall or new-code.
- Classify findings by bug, vulnerability, code smell, and severity.
- Clarify complexity metric and threshold.
- Confirm report completeness.

**Output:** normalized metric table with explicit definitions.

### Step 3 — Calculate Fluctuations

- Compute absolute deltas for each metric.
- For percentages, compute percentage points.
- For finding counts, compute density per KLOC/New LOC where useful.
- Avoid relative percentages when the baseline value is 0.
- Record pass/fail status and failing gate conditions separately.

**Output:** A/B comparison table with deltas and initial interpretations.

### Step 4 — Verify Causes

- Read the source diff and changed file list.
- Open raw reports for new/disappeared findings.
- Inspect test results, coverage details, and clone groups.
- Check tool/profile/baseline/scope changes.
- Separate source regressions from measurement drift.

**Output:** list of hypotheses, confirming evidence, and open unknowns.

### Step 5 — Prioritize Remediation

- Rank by severity, impact, confidence, and effort.
- Assign owners and due dates.
- Define tests/evidence required to close findings.
- Record accepted risks if temporarily unresolved, with approver and review date.

**Output:** action plan with owners and acceptance criteria.

### Step 6 — Report

- Present observed results.
- Explain fluctuations with evidence.
- State data limitations.
- State gate decision and next actions.

**Output:** reviewable and reproducible comparison report.

## 20. Project Comparison Table Template

Use this table as a standard structure:

| Metric | Definition/scope | Run A | Run B | Delta | Normalized delta | Evidence | Interpretation/action |
|---|---|---:|---:|---:|---:|---|---|
| New-code coverage | Branch coverage, new code |  |  |  |  | Coverage XML |  |
| Overall coverage | Line coverage, main source |  |  |  |  | Coverage report |  |
| New-code duplication | Same threshold/profile |  |  |  |  | Clone report |  |
| New bugs | Confirmed findings |  |  |  | Per 1k New LOC | Analyzer report |  |
| New vulnerabilities | Severity grouped |  |  |  | Do not normalize severity | Security report |  |
| Code smells | Rule set fixed |  |  |  | Per KLOC | Analyzer report |  |
| High-complexity functions | Same metric/threshold |  |  |  | Per total functions if available | Complexity report |  |
| Analysis duration | Execution time only |  |  |  | Relative % | CI logs |  |
| Quality gate | Same policy revision |  |  |  | N/A | Gate response |  |

Never enter 0 when a report is missing. Use **missing**, **partial**, **not applicable**, or **not comparable** instead of 0.

## 21. Result Report Template

~~~markdown
# Comparison of Two Analyses — <repository/module>

## 1. Analysis Identity
- Run A / commit SHA:
- Run B / commit SHA:
- Branch/PR:
- Analyzer/plugin versions:
- Quality profile/gate revision:
- Baseline/source scope:
- Report completeness:

## 2. Comparability
- Conclusion: comparable / caveats / not comparable
- Differences in toolchain, profile, baseline, or exclusions:
- How differences are handled:

## 3. Metric Fluctuations
- Overall and new-code coverage:
- Overall and new-code duplication:
- Complexity:
- Findings by severity/type:
- Density/denominators:
- Analysis duration:
- Quality gate:

## 4. Explanation
- Key observations:
- Root-cause hypotheses:
- Supporting evidence:
- Unverified factors:

## 5. Actions
- Finding/action:
- Priority:
- Owner:
- Due date:
- Acceptance criteria:

## 6. Limitations
- Missing/partial reports:
- Non-equivalent metrics:
- Baseline/scope changes:
- Conclusions that cannot yet be drawn:
~~~

## 22. Common Pitfalls

| Mistake | Consequence | Fix |
|---|---|---|
| Comparing dashboards without checking commit SHA. | May compare wrong revision or repository. | Verify run identity and SHA first. |
| Comparing two different analyzer versions as identical measurement. | Tool drift is mistaken for source change. | Dual-run on same commit or mark non-comparable. |
| Using overall coverage to judge new code. | New-code regression is masked by legacy code. | Report overall and new-code coverage separately. |
| Comparing absolute finding counts only. | Ignores volume of changed code. | Add density and classify severity. |
| Normalizing vulnerabilities by LOC and downplaying severity. | Critical risks can be masked. | Keep severity/impact as independent conditions. |
| Treating increased complexity count as sufficient conclusion. | Lacks denominator and hotspot focus. | Inspect function distribution, metric definition, and hotspots. |
| Treating gate failure as scanner error. | Misdirected investigation. | Separate policy failure from analyzer/infra error. |
| Using partial reports as complete data. | Metrics and gate become untrustworthy. | Mark incomplete and re-run as needed. |
| Closing findings just because they vanished. | Suppression or scope shifts mistaken for fixes. | Verify identity, source diff, and report completeness. |
| Inferring causation from two snapshots alone. | Correlation mistaken for causation. | Form hypotheses and verify with multiple pieces of evidence. |

## 23. Pre-Publication Comparison Checklist

### Metadata and Comparability

- [ ] Both reports belong to the exact repository and commit SHAs.
- [ ] Branch, PR, target, and baseline recorded.
- [ ] Analyzer, plugin, JDK, and build tool versions cross-checked.
- [ ] Quality profile, rule parameters, and gate policy verified.
- [ ] Source scope, exclusions, and generated-code handling consistent.
- [ ] Report completeness and module coverage confirmed.

### Metrics and Calculations

- [ ] Overall and new-code metrics separated.
- [ ] Percentage points used for rate differences.
- [ ] Counts normalized by LOC/PR where appropriate.
- [ ] No division by zero or misleading relative percentages.
- [ ] Complexity uses identical metric and threshold.
- [ ] Findings grouped by severity, rule, and status.
- [ ] Gate result includes actual values and policy revision.

### Interpretation and Actions

- [ ] Fluctuations cross-checked against source diff and raw reports.
- [ ] Tool/configuration drift checked.
- [ ] Root-cause hypotheses backed by evidence.
- [ ] Severe security findings triaged independently of density.
- [ ] Missing, stale, and partial reports disclosed.
- [ ] Every action has an owner, priority, and acceptance criteria.
- [ ] Conclusion states limitations and what remains unproved.

Comparing two analyses is valuable only when the team verifies both reports measure the same target in a sufficiently equivalent way. Start with commits, toolchains, profiles, baselines, and source scope; only then compute deltas, percentage points, and densities. By interpreting coverage, duplication, complexity, findings, and gates alongside raw evidence, teams distinguish real code changes from measurement shifts, prioritize true risks, and drive verifiable improvements.
