# Controlled Gate Changes Instead of Lowering Thresholds to Pass Failures

A Quality Gate is a policy used to decide whether a change meets agreed-upon quality requirements. When a gate fails, the right reaction is to find which condition missed, inspect the evidence, and address the root cause. Lowering the threshold right away just to turn a PR green can mask problems, weaken policy, and make results across commits incomparable.

That does not mean a Quality Gate must stay frozen forever. Thresholds, rules, and evaluation scopes need calibration as the project evolves, when data shows a rule is noisy, when the baseline improves, or when risk requirements shift. The difference lies in how decisions are made: **a valid gate change must have a rationale, evidence, approvers, scope, version, and impact-verification plan**. Changing the gate merely to pass a failing run without fixing the cause is bypassing policy.

## 1. Why Shouldn't You Lower Thresholds Just to Pass a PR?

Suppose a Quality Gate requires at least 80% coverage on new code. A PR reaches only 72%. If the team drops the threshold to 70% during review, the gate flips to Passed, yet tests were never added and risk remains unaddressed. The new status merely reflects altered configuration, not better code.

Arbitrarily lowering thresholds causes several consequences:

- **Masks root causes:** the team never learns whether tests are missing, reports are broken, the baseline is wrong, or the scanner errored.
- **Erodes shared standards:** subsequent PRs can introduce more problems because safeguards were lowered.
- **Breaks comparability:** the same commit can pass on a later run merely because the threshold changed, even though code and evidence are unchanged.
- **Sets a precedent for bypassing the gate:** under deadline pressure, teams get used to editing policy instead of addressing quality.
- **Conceals cumulative risk:** many small threshold relaxations can let codebase quality slide while the dashboard stays green.
- **Distorts accountability:** reviewers struggle to tell whether a PR passed through real fixes or lowered standards.

A gate is not a target for optimizing green checks. It is a mechanism for enforcing quality policy. A Passed result is meaningful only when conditions are properly applied, data is complete, and configuration provenance is clear.

## 2. Distinguishing Code Fixes, Data Fixes, and Policy Changes

When a gate fails, identify the true cause category before choosing an action. Not every failure means source code needs editing; nor does every case call for changing the gate.

| Cause | Signs | Appropriate action |
|---|---|---|
| New code genuinely violates condition | Findings point to valid locations, tests show missing branches, metrics fail within right scope | Fix code, add tests, or refactor; rerun on new commit |
| Missing or wrong input data | Coverage report absent, artifacts not loaded, baseline undefined | Fix data generation/collection step; keep unevaluated or errored state per policy |
| Tool or infrastructure error | Scanner crashed, parser failed on report, analysis service unavailable | Investigate job, versions, and connectivity; rerun after fixing |
| False-positive rule | Evidence shows the alert condition does not apply in specific context | Verify false positive, document reason, and create a narrow suppression if needed |
| Policy no longer fits | Threshold fails to reflect current goals, rule creates systematic noise, or gate scope is wrong | Propose gate change through a controlled workflow with impact review |
| Deliberately accepted risk | Issue is real but backed by business justification and mitigations | Grant an exception with approver, owner, expiration, and review condition |

For example, PR coverage reads 72%, yet the report covers only one module because another test job was skipped. That is a data and pipeline issue; lowering the coverage threshold will not fix the missing report. If the report is complete and tests genuinely skipped an important branch, add tests. Only if repeated applications prove a threshold is ill-suited to the analyzed code type should the team propose a separate policy calibration.

## 3. What Makes a Quality Gate Change Valid?

A valid gate change is purposeful, data-driven, reviewed by the right stakeholders, and traceable. Before editing, the proposer should answer:

1. Which issue in the current gate needs solving?
2. What evidence shows the current condition no longer fits or is misbehaving?
3. Which metrics, rules, modules, branches, or PR types are affected?
4. Which risks increase or decrease under the change?
5. Could this be solved by fixing code, fixing reports, adjusting scanner config, or granting a narrow exception?
6. Who approves, and who owns post-change monitoring?
7. From which time/version does the change take effect, and how can it roll back?

Valid reasons can include:

- The project adds a new language or component type with different measurement characteristics.
- A scanner upgrade changes metric definitions or algorithms; calibration is needed to preserve equivalent quality goals.
- The overall project baseline improved enough to raise coverage or duplication standards.
- A rule shows recurring false positives and evidence proves current parameters or scope are unsuitable.
- The gate mistakenly evaluates auto-generated code or areas outside managed scope.
- Security policies, reliability targets, or release requirements change.

Insufficient reasons to change a gate include: a PR is currently blocked, a deadline is looming, the team does not want to write more tests, a finding is hard to fix, or wanting a higher Passed rate without root-cause analysis.

## 4. What Evidence Is Needed to Change a Threshold?

Before changing a threshold, gather representative data across the codebase and recent runs. Never decide from a single PR or isolated metric.

### For coverage

- Confirm line coverage vs. branch coverage and how the scanner calculates it.
- Verify reports cover all expected modules, test suites, and commits.
- Inspect coverage distribution across modules, not just one global percentage.
- Identify coverable code, generated code, and exclusions.
- Evaluate whether tests assert behavior or merely execute lines.
- Compare new-code coverage against overall project coverage and its baseline.

If coverage dropped due to missing reports, fix the pipeline. If new code lacks tests, add tests. Consider changing thresholds only when multi-run data shows current criteria do not align with agreed goals and the team can explain why the new threshold still controls risk.

### For duplication

- Confirm whether the tool measures percentage, line count, or duplicated blocks.
- Check denominator, language, minimum block size, and file scope.
- Review generated code, vendor code, config files, and excluded areas.
- Verify whether actual findings share business meaning or merely syntactic resemblance.
- Evaluate trends by module and new code.

If duplication spiked because generated code entered analysis unexpectedly, fix scope. If a PR copied logic, address the duplicated code. Never raise general thresholds just to ignore an unverified cluster of findings.

### For complexity

- Identify whether the metric is cyclomatic complexity, cognitive complexity, or another measure.
- Verify whether thresholds apply at function, file, or module level.
- Inspect distributions and functions exceeding thresholds rather than total complexity alone.
- Evaluate whether logic is genuinely hard to read, hard to test, or prone to regressions.
- Account for differences across languages, frameworks, and business-processing styles.

If a threshold was copied from another language or applied at the wrong level, calibrate with evidence. If a new function is complex due to mixed responsibilities, revisit its design before altering the gate.

### For issues and severity

- Check rule ID, description, precision, and false-positive rate per finding type.
- Separate new issues from issues present in the baseline.
- Assess severity, exploitability, impact, and blast radius.
- Review rates of confirmed findings, false positives, and missed findings.
- Clarify whether a severity change is a classification correction or a true shift in accepted risk.

Never downgrade severity across an entire rule just because one isolated finding does not apply. Review rule conditions or apply a narrowly scoped exception instead.

## 5. Testing Changes Before Enforcement

A gate change can have broad impact across many repositories and PRs. Before enforcing it as mandatory policy, evaluate the new configuration on historical data or run it in observation mode.

### Historical evaluation

Run the new configuration against a representative set of past commits/PRs that already have outcomes. Compare:

- Number of PRs passing/failing before and after the change.
- Which findings are added, removed, or re-leveled.
- Cases the old gate blocked that the new gate lets through.
- Cases the new gate blocks that the old gate passed.
- False-positive rates and risks that might slip past.
- Differential impact across modules, languages, and change types.

Historical evaluation does not guarantee future results completely, yet it catches unexpected shifts before rollout.

### Shadow mode

Run the new gate alongside the active gate without using the new results to block merges yet. Collect results over a window representative of normal PR types and workload. Compare disagreements, ask reviewers about usefulness, and verify high-impact alerts.

### Phased rollout

For wide-reaching changes, roll out by pilot module, repository, or team first. Set clear success criteria and stop conditions. If false positives spike, reports go missing, or the new gate misses a severe finding type, halt rollout and investigate.

```mermaid
flowchart TD
    A[Propose gate change] --> B[Collect evidence and analyze root cause]
    B --> C[Design new config and assess risk]
    C --> D[Run historical evaluation / shadow mode]
    D --> E{Results meet criteria?}
    E -- No --> F[Refine proposal or reject change]
    F --> B
    E -- Yes --> G[Approve and version]
    G --> H[Deploy to defined scope]
    H --> I[Monitor false positives, false negatives, and impact]
    I --> J{Issues exceed threshold?}
    J -- Yes --> K[Rollback or halt rollout]
    J -- No --> L[Complete and review periodically]
```

## 6. Gate Change Management Process

A workflow can follow these steps:

1. **Open proposal:** record gate ID, current condition, reason for change, and desired scope.
2. **Gather evidence:** link relevant inspection runs, reports, findings, metrics, PRs, or incidents.
3. **Analyze root cause:** determine whether the issue lies in code, data, scanner, rules, baseline, or policy.
4. **Evaluate options:** compare fixing code, fixing pipeline, tuning rules, creating narrow exceptions, or changing thresholds.
5. **Assess impact:** simulate on history or shadow mode; review impact on PRs, modules, and finding types.
6. **Approve:** obtain sign-off from code owners, quality profile maintainers, quality leads, or security owners per scope.
7. **Version:** create a new gate version; record digest, author, approver, effective date, and rationale.
8. **Roll out:** deploy to exact scope, communicate how to interpret results, and monitor rollout.
9. **Review:** compare real outcomes against success criteria; roll back if unintended impact appears.

### Who should participate?

| Role | Responsibility |
|---|---|
| Proposer / developer | Supply PRs, findings, logs, and description of the problem encountered |
| Code owner / maintainer | Confirm code context and module impact |
| Quality owner | Evaluate metrics, rules, baseline, and gate consistency |
| Security owner | Participate when changes affect security findings or dependency policies |
| CI/platform owner | Verify pipeline, check statuses, artifacts, and rollout feasibility |
| Approver | Accept policy change according to scope and risk level |

In small projects, one person may wear multiple hats. However, changes affecting security risk or critical merge conditions should receive independent review if organizational policy requires it.

## 7. Distinguishing Policy Changes from Single-PR Exceptions

Sometimes a PR has legitimate grounds to proceed despite a failing gate—for instance, an urgent hotfix release or a finding verified as non-applicable. That is an exception case, not necessarily a reason to alter the shared gate.

**A PR-level exception** should document:

- Specific PR and commit covered.
- Failing gate condition and supporting evidence.
- Rationale to proceed and residual risk.
- Mitigations or follow-up fix plan.
- Approver and accountable owner.
- Expiration time or conditions.
- Audit record so gate history still shows the original condition failed and an exception was granted.

**A general gate change** applies to future runs across the specified scope. It needs review and testing as a policy change and should never be done hastily just to unblock one PR.

An exception must never erase the original failure trail. Dashboards can show `Failed – Exception Approved` or an equivalent state to distinguish it from `Passed`. If the tool lacks that state, store the exception decision separately and link it to the inspection run.

## 8. Configuration and Versioning Example

The example below illustrates storing gate versions and change rationale. Actual field names, syntax, and enforcement depend on the CI/quality platform.

```yaml
quality_gate:
  id: backend-pr-gate
  version: 8
  scope: new_code
  effective_from: "2026-12-20T00:00:00Z"
  owner: code-quality-maintainers
  approved_by:
    - engineering-quality-owner
  change_reason: "Adjust duplication condition after confirming the scanner's new calculation method."
  evidence:
    - inspection_run: run-2026-12-10-a12b
    - evaluation_report: reports/gate-v8-shadow-evaluation.json
  conditions:
    - metric: new_critical_issues
      operator: "="
      threshold: 0
    - metric: new_line_coverage
      operator: ">="
      threshold: 80
      unit: percent
    - metric: new_duplication
      operator: "<="
      threshold: 4
      unit: percent
```

This example shows a version with an effective timestamp, owner, approver, rationale, and evaluation report. The 4% duplication threshold is purely illustrative; do not copy it into a project without matching data and decisions.

When changing a gate, retain:

- Previous and new versions, along with immutable config snapshots.
- Exact diff of changed conditions.
- Creator, reviewers, and approvers.
- Effective time and repository/branch/module scope.
- Historical evaluation or shadow mode results.
- Rollback plan and restorable prior version.

Never mutate snapshots of old inspection runs. If the same commit is re-evaluated under a new gate version, that is a new run with a new configuration; store both results separately to explain why verdicts differ.

## 9. When Should You Adjust Rules, Profiles, or Gates?

Not every quality issue is solved by changing gate thresholds. Picking the right configuration layer keeps changes narrow and policies understandable.

| Sign | Component to examine | Example action |
|---|---|---|
| Rule detects wrongly or description mismatches pattern | Rule | Fix rule or update plugin version; verify on sample code |
| Rule is valid but ill-suited to one language/module | Quality Profile | Adjust profile or parameters for the right scope |
| Certain conditions fail to reflect current quality goals | Quality Gate | Change conditions/thresholds after impact evaluation |
| Auto-generated files analyzed as hand-written code | Scope / exclusions | Fix analysis scope, document exclusion rationale |
| Metrics shifted due to scanner upgrade | Toolchain and baseline | Re-evaluate metrics, record version milestone, and calibrate with evidence |
| One PR has special justification to proceed | Exception workflow | Scoped, time-bound exception; keep general gate intact |

For instance, if a complexity rule repeatedly fires false alarms on generated code, adjusting scope or profile for the generated-code directory makes more sense than raising complexity thresholds for every function in the project. If a scanner alters how duplication is computed, verify the new definition and re-evaluate data before editing the gate.

## 10. Post-Change Monitoring

After rollout, the team must confirm the new gate behaves as intended. Track at minimum:

- PR pass/fail rate and failure causes.
- New finding counts by type and severity.
- False-positive rate and findings requiring manual review.
- Counts of unknown, missing-report, or CI error cases.
- Number of requested, approved, and overdue exceptions.
- Pipeline duration and PR turnaround time.
- Incidents or regressions linked to changed conditions.
- Divergence between old and new gates during observation.

Define success criteria before rollout. For example, a rule change might aim to reduce false positives without increasing missed severe findings. A threshold change might aim to preserve equivalent control after a scanner alters a metric definition. Measuring against the right goal tells whether the change worked or merely inflated gate pass counts.

If unintended effects appear, halt rollout or restore the prior version. When rolling back, record the reason, affected runs, and follow-up plan. Never delete history of deployed versions.

## 11. Signs a Team Is Gaming the Quality Gate

Review workflows closely if these signs appear:

- Thresholds are changed right after a PR fails without independent review.
- Rules are disabled globally to silence a single finding.
- Severities are downgraded without changes in description, evidence, or risk.
- Broad exclusions are added with no stated rationale or owner.
- CI marks pass when reports are missing or scanners failed to run.
- Exceptions lack approvers, expirations, or mitigations.
- Gate versions change with no release notes, diffs, or audit trails.
- Dashboards report pass rates without showing which configuration applied.

Upon spotting these signs, inspect configuration history and related runs, pinpoint which decisions altered outcomes, and re-assess risk. The goal is to restore transparency and trust in the gate.

## 12. Practical Example: PR Blocked Due to Coverage

A PR adds a shipping-fee calculation branch. The Quality Gate requires at least 80% new-code coverage, yet a valid report shows 72%. The reviewer notes that tests cover standard shipping but skip free shipping and out-of-zone addresses.

The team considers three options:

1. Lower the threshold to 70% so the PR passes immediately.
2. Add tests for the two missing branches and rerun CI.
3. If reports or baselines are wrong, fix pipeline/config and trigger a new inspection run.

The team checks the report and confirms the baseline is right, so the cause is missing tests. The developer adds tests for the uncovered cases. CI reruns on the new commit, generates full reports, and reaches 86% new-code coverage. The gate retains its original version and threshold, while the PR turns Passed because the evidence improved.

If data from many later PRs shows 80% does not fit a specific type of generated code, the team can open a separate proposal to adjust scope or profile. That proposal requires historical evaluation and approval; never use the current PR's failure as an automatic excuse to relax the shared threshold.

## 13. Practical Principles

- Investigate why a gate failed before changing policy.
- Fix code or data when the issue lies in source code, reports, baseline, or pipeline.
- Calibrate thresholds, rules, or profiles only with evidence that current configuration no longer fits.
- Evaluate changes on historical data or shadow mode before mandatory enforcement.
- Record scope, rationale, risk, owner, approver, version, and effective time.
- Separate single-PR exceptions from general gate changes; preserve original condition trails.
- Monitor false positives, false negatives, missing-data states, and operational impact post-rollout.
- Maintain a rollback plan and never alter historical results to prettify reports.

A trustworthy Quality Gate can evolve, yet every change must align policy more closely with risk and evidence. When teams address root causes first, test changes under control, and log decisions, the gate continues protecting quality rather than becoming a formality to bypass.
