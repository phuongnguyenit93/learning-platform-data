# Configuration Recovery Process When Changes Cause Wrong Verdicts

Continuous Inspection reaches conclusions based on source code, input data, and analysis configuration. A configuration change can flip a Quality Gate from Passed to Failed or vice versa even when code is unchanged. If a rule is disabled, a threshold relaxed, a directory excluded, or a coverage report imported inaccurately, the system may declare code compliant despite insufficient evidence. Conversely, a new rule, unsuitable threshold, or broken build config can mark a valid change as failed.

When a wrong verdict caused by a configuration change is detected, teams must first restore trustworthy evaluation capability, bound the affected results, re-run analysis on the exact commit and inputs, and then update current statuses. Recovery must be controlled so it neither erases traces of the wrong verdict, accidentally overwrites newer results, nor turns a configuration incident into unnecessary code edits.

This lesson presents a practical workflow to identify, contain, roll back or fix configurations, verify outcomes, and prevent similar incidents from recurring in Continuous Inspection.

## 1. What Constitutes a Wrong Verdict Caused by Configuration?

A wrong verdict occurs when displayed results fail to reflect the approved quality policy or lack valid supporting analysis data.

There are two primary forms:

- **False pass:** the system reports passing despite one or more mandatory conditions actually going unchecked or unmet.
- **False fail:** the system reports failing because outcomes were skewed by misconfiguration, missing data, or inapplicable conditions.

Additionally, reports may present metrics with the wrong scope, stale results, or numbers incomparable to the baseline. These are also faulty conclusions requiring action, even if the gate status happens to read Passed.

### Examples

| Configuration change | Possible wrong verdict |
|---|---|
| Disabling a critical security rule | False pass because findings are no longer detected |
| Raising maximum duplication limit | Gate Passed even though duplication violates approved policy |
| Mistakenly excluding a source folder | Coverage or findings appear better because code left scope |
| Importing coverage report from an old commit | Displayed coverage does not belong to the evaluated code |
| Unplanned New Code Definition change | New findings get reclassified as legacy or vice versa |
| Upgrading scanner altering parser without compatibility tests | False fail or lost findings from unstable parsing |
| Changing operator from `>=` to `<=` | Gate condition logic can invert |
| Using the wrong Quality Profile | Rules unsuitable for the project's language or standard |
| Skipping step waiting for scanner completion | Pipeline publishes status before valid results exist |

Not every metric shift is a wrong verdict. When policy changes legitimately with approval and effective dates, new results may validly differ. Problems arise when active configuration mismatches the approved version, misses intent, corrupts scope, or lacks evidence.

## 2. Separating Configuration Faults from Code Issues

Before rolling back, verify the root cause. Do not assume every Quality Gate failure after a change is a configuration fault; equally, do not ask developers to modify code to work around a misconfigured policy.

Check these questions:

1. Does the analyzed commit match the current source/target branch?
2. Did the scanner and plugins complete execution cleanly?
3. Are the Quality Profile, Quality Gate, and thresholds on the exact approved versions?
4. Did scope, exclusions, or New Code Definition change?
5. Do test and coverage reports belong to the exact commit/run?
6. Are metric definitions, units, operators, and denominators accurate?
7. Is the result stale or overwritten by an older job?
8. On the same commit and inputs, did the previous configuration yield a different result?

### Initial Diagnostic Matrix

| Symptom | Causes to check |
|---|---|
| Finding count drops abruptly while code is unchanged | Rule disabled, exclusions broadened, profile swapped, or scanner failed |
| Coverage jumps sharply after a pipeline edit | Scope or report import changed; inspect denominators and commits |
| Multiple PRs fail together after a policy release | Threshold/profile changed or input data broke |
| Only one branch shows abnormal results | Branch-specific config, baseline, or target SHA |
| Gate Passed with no analysis report | Job skipped, wrong status published, or integration broke |
| Flood of findings after scanner upgrade | Parser/rule behavior changed; run same-commit comparison |
| Results fluctuate across runs | Unpinned dependencies, caches, test reports, or configurations |

If root cause remains undetermined, mark results as needing verification or untrustworthy per organizational workflow. Never publish a fresh verdict as confirmed solely by re-running the pipeline.

## 3. Recording the Incident Before Changing Configuration

When a wrong verdict is detected, preserve evidence of the current state before rolling back. This enables reproducing the fault, identifying impacted runs, and explaining subsequent decisions.

Capture:

- Project/repository and branch or pull request.
- Source commit SHA and target/base SHA if applicable.
- Analysis ID, pipeline run ID, and timestamp.
- Scanner/plugin versions.
- Quality Profile, Quality Gate, and policy versions.
- Config digest or configuration snapshot if available.
- Baseline and New Code Definition.
- Exclusions/inclusions and file scope.
- Test reports, coverage reports, and artifact digests.
- Current verdict and involved gate conditions.
- Most recent config change, actor, and linked PR/ticket.
- Examples of impacted findings or metrics.

Do not save only dashboard screenshots. Retain reports or data traceable back to commits and policies. Screenshots capture UI state, yet rarely suffice to reproduce an analysis.

### Illustrative Incident Record

~~~text
Incident: QI-CONFIG-024
Project: order-service
Affected branch: main
Analyzed commit: a1b2c3d
Previous policy version: backend-gate-v3
Current policy version: backend-gate-v4
Changed setting: exclusion pattern
Observed result: coverage increased from 78% to 91%
Suspected cause: source directory matched by the new exclusion
First affected run: run-1842
Detection time: 2026-12-13T09:20Z
Owner: quality-platform
Status: investigating
~~~

Information is illustrative only. Real records must use system IDs, timestamps, and live data.

## 4. Identifying Which Configuration Changed

Do not roll back the entire platform when the fault lies in one exclusion or one threshold. First isolate the changed component and dependent outcomes.

Configuration areas to inspect:

| Group | Example changes |
|---|---|
| Scanner/runtime | Scanner, plugin, parser, runtime, or build integration versions |
| Quality Profile | Rule activations, severities, parameters, or custom rules |
| Quality Gate | Metrics, operators, thresholds, mandatory conditions |
| Scope | Include/exclude patterns, source/test/generated code mappings |
| Baseline | Reference branch, previous version, specific analysis, or New Code period |
| Build/test | Compiler flags, test selection, test environment |
| Report ingestion | Paths, formats, mappings, and commit bindings of reports |
| Pipeline | Job execution conditions, step ordering, timeouts, retries, and publishing |
| Permissions/integration | Token scopes, project bindings, webhooks, or required checks |
| Cache | Cache keys, dependency metadata, and invalidation rules |

Compare active configuration against the most recent approved version. If policy lives on the server, export snapshots or check audit history. If policy lives in a repository, inspect the commits and pull requests that changed it.

### Using the Same Commit to Isolate Configuration Impact

A useful control test is running the exact same commit under the old and new configurations in a controlled environment. Holding code and input reports constant isolates deltas caused by scanner/policy/scope shifts.

Never run two configurations on different commits and conclude configuration caused the difference. When multiple inputs vary simultaneously, impact cannot be reliably isolated.

## 5. Bounding the Affected Scope

Determine when the wrong verdict began and how far it spread.

Identify:

- When the policy/config was changed.
- Which repositories, projects, and branches use that configuration.
- Which pipeline runs executed with the faulty configuration version.
- Which PRs or releases relied on those results.
- Which metrics and rules were impacted.
- Which findings may have been missed or misclassified.
- Which gate statuses were published to SCM or dashboards.
- Which downstream systems consumed results, such as merge queues or release workflows.

A shared policy can impact numerous repositories. A local config might affect only one module. Never limit investigation solely to where the issue was first spotted if configurations are inherited or shared.

### Listing Affected Runs

| Run | Commit | Policy version | Result | Action |
|---|---|---|---|---|
| run-1842 | a1b2c3d | v4 faulty | Passed | Re-analyze using valid policy |
| run-1843 | b2c3d4e | v4 faulty | Passed | Re-analyze using valid policy |
| run-1844 | c3d4e5f | v3 valid | Passed | Keep as historical evidence |
| run-1845 | d4e5f6a | v4 faulty | Failed | Re-analyze and update check |

This table is purely an illustrative tracking pattern. Preserve historical results for audit; once verified, publish fresh current statuses bound to the exact commits.

## 6. Choosing Rollback vs. Forward Fix

Two recovery paths exist:

- **Rollback:** revert configuration to the known-good version prior to the faulty change.
- **Forward fix:** release a new configuration version fixing the exact root cause while keeping other valid changes intact.

The choice depends on fault severity, root-cause clarity, and safety of the prior version.

| Situation | Usually appropriate approach |
|---|---|
| One threshold edited by mistake; prior version still valid | Roll back threshold |
| New exclusion mistakenly omits source code | Roll back or narrow exclusion via forward fix |
| New scanner incompatible with current builds | Temporarily pin verified version, then retry upgrade later |
| Policy release had many changes; root cause not isolated yet | Roll back entire policy release to known-good version |
| One rule parameter has a clear bug while other changes are verified | Forward fix that parameter |
| Baseline pointed to wrong branch | Restore correct reference, then recompute New Code |
| Report imported against wrong commit | Fix mapping and re-import accurate report; no full profile rollback needed |

Do not blindly roll back the whole system if only one local setting broke. Conversely, if you cannot isolate the faulty element within a large policy release, reverting to a known-good version reduces risk faster.

## 7. Controlled Configuration Rollback Process

A rollback should be executed as a reviewable, traceable change:

1. Identify the known-good policy version or config commit.
2. Confirm that version remains compatible with current scanners and platforms.
3. Identify affected repositories, branches, and projects.
4. Create a rollback change referencing the incident/ticket.
5. Obtain review from the policy owner or delegated authority.
6. Restore exact pre-change values.
7. Validate schema, syntax, and policy checks.
8. Release or apply the rollback configuration.
9. Verify the active runtime config digest/version.
10. Re-run analysis on a representative commit.
11. Update current status only after valid results return.
12. Monitor subsequent runs to confirm the fault is resolved.

### Do Not Rewrite History to Hide Incidents

Do not delete audit events, edit old reports, or alter commit metadata to make dashboards look as though a wrong verdict never happened. Retain old results as historical evidence linked to the incident and re-analysis outcomes.

If the platform supports marking a result as `superseded`, `invalidated`, or `withdrawn`, apply the appropriate status and keep links to the rationale.

## 8. Recovery by Change Category

### Quality Profile or Rule Changed

- Compare rule activations and parameters against the approved profile.
- Identify findings that may have been missed or added falsely.
- Restore the profile or fix rule parameters.
- Re-run analysis on the same commit.
- Review findings affected during the window when the faulty policy was active.

### Quality Gate or Threshold Changed

- Check metrics, operators, thresholds, and scope.
- Verify old thresholds match approved policy.
- Restore gate version or apply forward fix.
- Re-evaluate commits/PRs gated under the faulty config.
- Publish new statuses tied to exact commits.

### Exclusions/Inclusions Changed

- Compare the list of actually analyzed files.
- Identify source/test/generated/vendor files dropped by mistake.
- Narrow patterns and add scope checks.
- Re-run full analysis if the change affected denominators or project-wide findings.
- Verify coverage and duplication since both shift with scope.

### Baseline or New Code Definition Changed

- Verify reference branch/version/analysis ID.
- Restore baseline per policy.
- Recompute New Code scope.
- Re-evaluate gates on relevant PRs/branches.
- Never convert findings to "legacy" just to avoid failing gates.

### Scanner or Plugin Upgraded

- Inspect compatibility matrices and release notes.
- Compare same-commit results between old and new versions.
- Determine whether shifts stem from parsers, rule implementations, or bugs.
- Temporarily pin a verified prior version if severe bugs exist.
- Plan a fresh upgrade once fixes or compatible configs are ready.

### Test/Coverage Reports Imported Wrongly

- Verify reports come from the exact commit and test run.
- Check source mapping, paths, formats, and timestamps.
- Remove or mark invalid reports via platform mechanisms.
- Re-import valid reports.
- Recompute coverage within the exact scope.
- Never flip gate status to Passed while reports remain missing or mismatched.

## 9. Verifying Results After Recovery

A technically successful rollback does not prove verdicts are accurate again. Run post-recovery verification.

A verification suite should check:

- Active config version or digest matches the known-good version.
- Scanner completes cleanly and analyzes the exact commit.
- File scope matches expected configuration.
- Test and coverage reports belong to the same commit/run.
- Quality Profile contains the right rules and parameters.
- Quality Gate uses accurate metrics, operators, thresholds, and New Code scope.
- Known critical findings surface as expected.
- Unrelated findings do not vanish unexpectedly.
- PR/branch checks bind to the exact commit.
- No stale jobs overwrite newer results.
- Audit log records rollback/forward fix and approvers.

### Before and After Cross-Check

| Attribute | Faulty configuration | After recovery |
|---|---|---|
| Commit | a1b2c3d | a1b2c3d |
| Scanner | v5 | v5 |
| Profile | backend-v4 | backend-v3 |
| Exclusion | `src/**` | `build/generated/**` |
| Coverage | 91% | 78% |
| Known security findings | 0 | 1 |
| Gate | Passed | Failed |
| Verdict | Untrustworthy | Reflects active policy |

This example shows a Failed gate after rollback can be the right outcome. Recovery aims for verdict accuracy—not forcing status back to Passed.

## 10. When Is Full Re-Analysis Required?

Not every configuration error requires re-scanning the entire repository. Choose re-analysis scope based on the affected component.

| Change | Suggested verification scope |
|---|---|
| Fixing a message or doc link | No code re-analysis needed if policy is unaffected |
| Fixing a gate threshold | Recompute gate over analyses with valid data; scanner rerun not strictly needed |
| Fixing a rule parameter affecting a subset of files | Re-analyze affected rule scope or full if scope cannot be isolated |
| Fixing exclusions/includes | Full analysis or re-index scope to recompute findings and metrics |
| Changing baseline/New Code Definition | Recompute New Code and gate under new baseline |
| Upgrading scanner/parser | Full re-analysis per compatibility and comparability requirements |
| Fixing report imports | Re-import reports and recompute related metrics |
| Changing build/source configuration | Rebuild or re-analyze affected components |

When uncertain of impact scope, choose full re-analysis on affected projects. Rerun cost is usually far more predictable than the risk of relying on untrustworthy verdicts.

## 11. Updating Published Results

Wrong verdicts may have already been sent to PRs, branch dashboards, release reports, or downstream systems. After re-analysis, update every consumer accurately.

Steps:

1. Identify everywhere old results were published.
2. Save links to old runs and the incident.
3. Run fresh analysis bound to the exact commit and valid policy.
4. Verify new results are complete and well-supported by data.
5. Update checks on the exact commit/PR.
6. Mark old results stale, superseded, or invalidated if supported by the platform.
7. Refresh current dashboards/reports.
8. Notify PR/release owners if prior decisions were impacted.
9. Check which merges/releases relied on wrong verdicts.
10. Record follow-up remediation decisions.

Never update branch checks solely by branch name. Re-analysis jobs must verify current source/target SHAs so stale runs never overwrite newer commits.

### If a Release Already Relied on a False Pass

Assess impact by finding category and risk severity. For critical security or reliability issues, escalate through organizational incident/risk workflows. Never automatically conclude a release must roll back solely due to misconfiguration; verify actual code, exposure, and mitigations before deciding.

## 12. Example: Wrong Exclusion Causes Abnormal Coverage Spike

Suppose a team updates exclusion patterns to skip a generated directory. The new pattern accidentally matches the main source directory too. Dashboards show coverage jumping from 76% to 92%, flipping the Quality Gate to Passed despite no new tests.

Recovery workflow:

1. Record run, commit, config version, and coverage report.
2. Compare file scope before/after the exclusion change.
3. Identify the mistakenly excluded source directory.
4. Roll back the pattern or release a narrower forward fix.
5. Review exclusion changes with the module owner.
6. Run full analysis on the same commit and valid report.
7. Verify coverage denominators and analyzed files.
8. Re-evaluate commits/PRs that used wrong results.
9. Update checks and dashboards.
10. Add configuration tests ensuring critical source paths cannot be excluded again.

Post-recovery results may show lower coverage and a Failed Quality Gate. That signals the system is faithfully reflecting real data again—not a failed rollback.

## 13. Example: Scanner Upgrade Generates False Failures

A scanner upgrade alters the parser, causing a rule to emit bursts of findings on valid internal framework patterns. Many PRs flip to Failed.

Handling approach:

1. Pinpoint when the scanner was upgraded and list affected projects.
2. Pick a representative commit exhibiting new findings.
3. Run a controlled comparison with old and new scanners under identical policy and inputs.
4. Verify a sample of findings with the framework owner.
5. If caused by a bug in the new scanner, temporarily pin the verified prior version per policy.
6. If the rule needs framework-specific tuning, test adjustments in a separate profile and review impact.
7. Do not disable the rule organization-wide just to turn PRs green.
8. Re-run analysis and update affected checks.
9. File an issue with the vendor or analyzer maintainers.
10. Upgrade again only after a fix and regression tests are verified.

If the new scanner uncovered genuine bugs missed by the old version, those are not false failures. Reviewers must separate increased detection sensitivity from parser bugs.

## 14. Managing Safe Rollbacks in Policy-as-Code

When policies live in a repository, use version control for reviewed rollbacks.

A suggested workflow:

- Every policy change goes through a pull request.
- Tag or assign release IDs to published policy versions.
- Bind policy commits to analysis results.
- Test schemas, thresholds, and scopes automatically.
- Enforce branch protection and Code Owner reviews.
- Roll back via a new commit restoring known-good values.
- Never rewrite history or force-push to erase bad changes from audit trails.
- After merging a rollback, verify runtime configuration picked up the new version.

Illustrative manifest example:

~~~yaml
policy:
  id: backend-quality
  version: 7
  source_commit: 9f8e7d6

quality_gate:
  new_code_coverage:
    operator: ">="
    threshold: 80

scope:
  include:
    - src/**
  exclude:
    - build/generated/**
~~~

This is an illustrative structure, not a universal scanner schema. In practice, follow the format supported by your policy engine. What matters is having versions, source commits, scope, and change history.

## 15. Preventing Recurring Configuration Incidents

After recovery, address root causes instead of merely reverting to an older version.

Preventive controls:

- Version Quality Profiles, Quality Gates, and exclusions.
- Require independent review for wide-impact changes.
- Run policy validation prior to release.
- Compare the same commit under old and new policies.
- Add regression tests for thresholds, operators, and scopes.
- Assert critical source directories cannot be unintentionally excluded.
- Require report metadata to carry commit SHA and config digest.
- Never publish Passed when analysis is incomplete or reports mismatch commits.
- Monitor abnormal spikes or drops in finding counts.
- Maintain rollback procedures and known-good versions.
- Restrict permissions to alter policies and bypasses.
- Check periodically for policy drift.
- Document incidents and update runbooks.

### Automated Configuration Assertions

Build policy-level assertions such as:

- Mandatory security rules must not be disabled.
- Thresholds must stay within approved bounds.
- Exclusions must not cover critical source directories.
- Quality Gates must retain required conditions.
- New Code Definitions must reference valid baselines.
- Scanner versions must belong to the supported list.
- Report artifacts must match the analyzed commit.

Assertions should reflect organizational policy. Avoid hardcoding illustrative thresholds or paths if each project holds its own standards.

## 16. Monitoring Configuration Health and Recoverability

Track operational metrics:

| Metric | Meaning |
|---|---|
| Configuration change failure rate | Percentage of config changes causing incidents or needing rollbacks |
| Mean time to detect | Time from faulty change to detection |
| Mean time to restore | Time from detection to restoring trustworthy results |
| Affected analyses | Count of impacted analyses/runs |
| Re-analysis completion | Percentage of impacted results re-analyzed |
| Policy drift count | Number of live configs differing from approved versions |
| Rollback frequency | Frequency of rollbacks by change category |
| False pass/false fail incidents | Count of verified wrong-verdict incidents |
| Recovery verification rate | Percentage of rollbacks with complete verification evidence |

Use these metrics to improve change workflows and recovery capability—never to blame individuals. A timely rollback can indicate healthy controls; focus on root causes, blast radius, and preventing recurrence.

## 17. Quick Recovery Runbook

When abnormal Quality Gate or metric verdicts appear after a configuration change, follow this sequence:

1. **Capture:** save run ID, commit SHA, policy version, config digest, and reports.
2. **Classify:** identify false pass, false fail, stale result, or missing data.
3. **Contain scope:** pinpoint change time and list impacted projects/branches/runs.
4. **Containment:** pause publishing untrustworthy verdicts or mark as needing verification per workflow.
5. **Choose path:** roll back to known-good version or apply a reviewed forward fix.
6. **Apply:** execute configuration change with approval and audit.
7. **Re-analyze:** rerun on the exact commit and inputs; use full scan if impact scope is unclear.
8. **Verify:** check policy version, scope, reports, findings, and gate conditions.
9. **Republish:** update exact PR/branch commits and flag old results.
10. **Communicate:** notify affected owners and release stakeholders.
11. **Learn:** run root-cause analysis, add guardrails, and add regression tests.

If sufficient verification data is unavailable, never force status to Passed. Keep results unevaluated or pending verification per platform mechanisms.

## 18. Checklist for Configuration Recovery After Wrong Verdicts

- [ ] Classified wrong verdict as false pass, false fail, stale, or incomplete.
- [ ] Saved run ID, commit SHA, reports, and config/policy versions.
- [ ] Pinpointed the faulty configuration change and actor.
- [ ] Bounded affected repositories, branches, PRs, releases, and analyses.
- [ ] Compared against known-good configuration.
- [ ] Selected rollback or forward fix based on root-cause scope.
- [ ] Recovery change reviewed, approved, and audited.
- [ ] Verified scanner, profile, gate, thresholds, scope, and baseline.
- [ ] Verified test/coverage reports match the exact commit.
- [ ] Re-ran analysis with appropriate scope.
- [ ] Used full re-analysis whenever incremental scope could not be proven complete.
- [ ] Bound new results to exact source/target commits.
- [ ] Preserved and appropriately flagged historical old results.
- [ ] Updated affected PRs, branch dashboards, and release reports.
- [ ] Notified relevant owners and stakeholders.
- [ ] Added regression tests or guardrails to prevent recurrence.
- [ ] Closed incident after recovery evidence was reviewed.

## Conclusion

When configuration changes cause Continuous Inspection to emit wrong verdicts, recovery aims to restore accurate evaluation aligned with approved policy and exact commit evidence. Teams must preserve current state, isolate the faulty setting, bound impacted outcomes, and either roll back to a known-good version or release a controlled forward fix.

Following recovery, run appropriate re-analysis, verify scope, reports, baselines, rules, and Quality Gates, and update published statuses while keeping incident history intact. Policy versioning, configuration regression tests, audits, and runbooks minimize recurrence. A successful rollback does not necessarily flip a gate to Passed; it makes the verdict trustworthy again.
