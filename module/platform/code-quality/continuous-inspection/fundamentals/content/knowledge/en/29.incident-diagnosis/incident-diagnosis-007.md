# Mass Gate Failures After Changing a Profile or Analyzer Version

When multiple Quality Gates simultaneously transition to Failed immediately after a Quality Profile change or analyzer version upgrade, treat it as a potential broad-impact incident. A shared change can alter enabled rules, code parsing behavior, metric calculations, or gate conditions across many repositories at once.

However, timing coincidence alone is insufficient to conclude all failures are false failures. A new analyzer may catch real issues missed by the old version; a new profile may intentionally tighten standards; or pipelines may lack data, use the wrong scope, or hit compatibility errors. The diagnostic goal is to distinguish these possibilities using evidence, restore reliable feedback, and handle affected commits/PRs properly.

A safe workflow consists of: confirming the incident and limiting rollout, collecting analysis metadata, scoping affected repositories and runs, comparing on the same commit, classifying the cause, choosing rollback or forward fix, and then rerunning analysis with traceable status updates.

## 1. Recognizing Signs of a Broad-Impact Incident

An incident is usually suspected when multiple repositories, branches, or pull requests start failing within a short window and share a recent change.

Notable signs:

- Multiple Quality Gates turn Failed right after a profile or analyzer update.
- A batch of new rules appears simultaneously across many repositories.
- Finding counts spike or drop abruptly without corresponding commit changes.
- Coverage or duplication shifts sharply across many projects at once.
- Scanners begin reporting parser, plugin, runtime, or language compatibility errors.
- Analysis completes, yet gates fail on the same new condition.
- Pipelines stop importing reports or fail to publish analysis results.
- Repositories sharing a profile encounter issues, while repositories on another profile remain normal.

A single repository failing may be a local issue. Many repositories failing together after a shared change is a signal to check broader scope.

### Distinguishing Initial States

| Observed symptom | Possibilities to investigate |
|---|---|
| Analysis Completed, Quality Gate Failed | New rules/findings, changed thresholds, or different scope |
| Analysis Error / Incomplete | Scanner, plugin, build, report import, or infrastructure |
| Gate Passed yet findings dropped abnormally | Rules disabled, exclusions broadened, or incomplete results |
| Metrics dropped to 0 or No Data | Missing report, wrong mapping, or collection step did not run |
| Only one language fails after analyzer upgrade | Plugin/parser or compatibility of that language |
| Same rule appears across many projects | Shared profile, rule parameter, or analyzer change |
| Results change across runs on the same commit | Cache, dependencies, environment, or unstable input data |

Do not lump every situation into a generic "CI failed" state. Gate failure means analysis produced an unsatisfactory result; analysis error means no trustworthy result exists yet to draw conclusions.

## 2. Immediate Actions to Contain Impact

When suspecting a shared change causes mass failures, limit the scope before continuing rollout.

Initial actions:

1. Record the start timestamp and most recent change.
2. Pause rollout of the profile/analyzer to repositories not yet updated.
3. Preserve the current policy version and analyzer version for investigation.
4. Do not automatically loosen thresholds or disable rules just to turn PRs green again.
5. Identify merge/release decisions currently relying on the new results.
6. Notify quality/platform owners and teams owning affected repositories.
7. If results are not yet trustworthy, mark them as needing verification or analysis incomplete per workflow; never publish Passed.
8. Create an incident or change record to centralize timelines, run IDs, and decisions.

Pausing rollout does not mean disabling all inspection. If a set of projects continues analyzing stably without using the affected configuration, they can proceed under verified policies. Isolate the shared change and keep reliable controls active.

### Do Not Fix by Turning All Gates Green

A wave of mass failures creates pressure for quick recovery, yet disabling rules, skipping scanner jobs, or raising thresholds across the board can turn false failures into false passes. Before changing standards, determine whether gates failed due to real findings, intentional new policy, or invalid analysis.

## 3. Collecting Evidence Before Making Changes

For diagnosis, you must be able to reproduce results and compare before/after. Save details for at least one representative project and a few differently affected projects.

### Analysis Metadata

- Repository/project, branch, and pull request.
- Source commit SHA and target/base SHA.
- Merge-base or New Code baseline.
- Analysis ID, pipeline run ID, and attempt.
- Start/end timestamps.
- Analysis mode and completeness status.
- Scanner/analyzer version.
- Plugin, language analyzer, and runtime versions.
- Quality Profile ID/version and rule parameters.
- Quality Gate ID/version, metrics, operators, and thresholds.
- Exclusions/inclusions and source/test mappings.
- Build tool, compiler, framework, and dependency lockfile.
- Test report, coverage report, and artifact digests.
- Cache state, runner image, and execution environment.

### Change Evidence

- PR/commit modifying the Quality Profile or rules.
- Analyzer/plugin release notes.
- List of added, modified, disabled, or re-severitized rules.
- Parameter and threshold changes.
- Baseline, exclusion, or scope changes.
- Compatibility matrices and migration warnings.
- Scanner, server, and pipeline logs.
- Most recent analysis results prior to rollout.

Do not save only dashboard screenshots. Save reports and configurations that tie to commits, policy versions, and analysis IDs. Having only total finding counts without rules, components, and locations makes root cause classification difficult.

## 4. Building a Timeline and Pinpointing the Start

A timeline tests whether a configuration or analyzer change correlates with when failures started.

A timeline table might include:

| Time | Event | Scope | Evidence |
|---|---|---|---|
| T0 | Last analysis with old configuration | Projects A/B/C | Run ID, commit, policy version |
| T1 | New Quality Profile published | Projects bound to profile | Change record, profile diff |
| T2 | Analyzer/plugin upgraded | Java language group | Version, deployment logs |
| T3 | First PRs fail | Multiple repositories | Gate results and finding lists |
| T4 | Rollout paused | Related project group | Incident update |
| T5 | Same-commit comparison started | Representative project | Analysis IDs |

Mark precisely which change happened at T1 and T2. If profile and analyzer updated together, separate them in comparison runs to see which factor caused the delta.

## 5. Scoping the Blast Radius

Not every repository is impacted equally. List by shared component:

- Repositories using the recently changed Quality Profile.
- Projects using the newly upgraded analyzer/plugin.
- Languages and frameworks supported by that plugin.
- Branches and PRs analyzed during the incident window.
- Projects sharing a baseline or Quality Gate.
- Pipeline templates or scanner images updated simultaneously.
- Release/merge decisions already made on potentially inaccurate results.

### Affected Scope Matrix

| Group | Profile | Analyzer | Symptom | Investigation priority |
|---|---|---|---|---|
| Project A | Profile v4 | Analyzer v7 | Gate fail, sharp spike in new rules | High |
| Project B | Profile v4 | Analyzer v7 | Parser error | High |
| Project C | Profile v3 | Analyzer v7 | Gate still Passed | Analyzer control |
| Project D | Profile v4 | Analyzer v6 | Gate fail | Profile control |
| Project E | Profile v3 | Analyzer v6 | Unchanged | Control group |

The table above is illustrative. Use it to partition groups by profile and analyzer rather than grouping solely by failure time. If all projects updated simultaneously, pick a fixed commit and rerun each configuration separately in a controlled environment.

## 6. Distinguishing Four Primary Root Cause Categories

A wave of mass gate failures after a change usually falls into one or more of these groups.

### A. Policy or Quality Profile Changes

- Newly enabled rules.
- Changed rule parameters.
- Changed severity or activation.
- Profile inherited from a new parent profile.
- Profile assigned to the wrong project or language.
- Modified custom rules or rule templates.

Signs: analysis completes; new findings cluster around the recently changed rules/profile.

### B. Analyzer or Plugin Changes

- Parser changed how syntax is interpreted.
- Rule implementations changed.
- Framework models or symbol resolution changed.
- Plugin incompatible with server/scanner/runtime.
- Bug regression in the new version.
- Certain languages or source levels no longer supported as before.

Signs: identical profile yet the new analyzer yields different results; may include warnings, parser errors, or altered rule behavior.

### C. Data, Scope, or Baseline Changes

- Exclusions/inclusions changed.
- Wrong source/test mapping.
- New Code Definition or reference branch changed.
- Coverage report belongs to another commit.
- Incomplete dependency graph or build output.
- Cache reused from an old configuration.

Signs: metrics or findings shift because the analyzed dataset changed, not necessarily rule logic.

### D. Pipeline or Infrastructure Changes

- Scanner job runs with different parameters.
- Runtime/runner image changed.
- Missing token or access permissions.
- Report upload failed.
- Job timed out or published before analysis finished.
- Old results overwrote new status.

Signs: analysis incomplete, missing reports, or infrastructure errors in pipeline logs.

Multiple causes can coexist. For example, a new analyzer may report genuine findings while the pipeline simultaneously imports coverage wrongly. Analyze each result type independently.

## 7. Comparing on the Same Commit to Isolate Causes

This is the most critical step to see how profile vs. analyzer changes impacted results. Pick one or a few representative commits and hold fixed:

- Source commit SHA.
- Target SHA/baseline if results depend on PR context.
- Build configuration and dependencies.
- Test and coverage reports.
- Scanner parameters outside what is being tested.
- Exclusions and source mappings.
- Execution environment as closely matched as possible.

Then execute the necessary matrix runs:

| Run | Profile | Analyzer | Purpose |
|---|---|---|---|
| A | Old | Old | Known baseline |
| B | New | Old | Isolate profile impact |
| C | Old | New | Isolate analyzer impact |
| D | New | New | Reproduce incident state |

Compare findings by rule ID, component, location, severity, and evidence; compare metrics across the same scope. If the old analyzer cannot run with the new profile due to compatibility, note the constraint and use an appropriate comparison plan.

### Example Comparison Output

| Result | A: old/old | B: new/old | C: old/new | D: new/new |
|---|---:|---:|---:|---:|
| Total findings | 42 | 68 | 51 | 79 |
| Findings from newly enabled rules | 0 | 26 | 0 | 26 |
| Findings changed by analyzer | 0 | 0 | 9 | 11 |
| Parser errors | 0 | 0 | 2 | 2 |
| Gate | Passed | Failed | Passed | Failed |

Numbers are illustrative. The table shows the new profile accounts for most of the finding increase, while the new analyzer introduces a separate delta and parser errors needing dedicated investigation.

Do not compare total finding counts alone. A new finding may be a true detection; a vanished finding may result from a disabled rule or parser failure on a file. Review representative samples from each change group.

## 8. Evaluating Quality Profile Diffs

When a profile changes, inspect rule by rule rather than comparing version numbers alone.

Questions to answer:

- Which rules were newly enabled?
- Which rules were disabled?
- Which rules changed severity?
- Which parameters changed values?
- Were rules inherited from a parent profile?
- Do rules apply only to a specific language/framework?
- Was the project assigned the wrong profile?
- Were custom rules published at the right version?
- Did exclusions or suppressions change at the same time?

### Classifying Findings from a New Profile

| Finding category | How to handle |
|---|---|
| New, accurate, significant risk | Keep, triage, and remediate per policy |
| New, accurate, outside current gate | Record and schedule; do not loosen gate arbitrarily |
| New, verified false positive | Create narrow exception/suppression with owner and justification |
| New due to overly sensitive parameter or wrong framework context | Tune profile after review and regression testing |
| Old finding vanished because rule was disabled | Restore rule if disabling was unapproved |
| Finding changed severity | Review severity mapping and gate policy |

Never disable an entire rule simply because finding volume grew. Distinguish rules detecting real problems from low-quality rules or misconfigured parameters.

## 9. Evaluating Analyzer/Plugin Version Changes

Upgrading an analyzer can alter parsers, semantic models, rule implementations, vulnerability data, or framework support.

Check:

- Scanner, server, and language plugin versions.
- Required runtime version.
- Supported languages, source levels, and frameworks.
- New rules, deprecated rules, and behavior changes.
- Published known issues or regressions.
- Database/advisory feed changes if SCA is involved.
- Cache format or index schema changes.
- Requirements for re-indexing or full analysis.
- Compatibility between plugins and server.
- Log warnings related to parsing/type resolution.

### Distinguishing New Detections from Regressions

A new analyzer may catch problems the old version missed. Do not roll back solely because findings rose. Sample and verify:

1. Does the finding reproduce on the exact same commit?
2. Does the evidence describe a valid dataflow or code path?
3. Does the rule description apply to the framework in use?
4. Can you write a test or reproduce the condition?
5. Does the new version emit parser warnings or symbol resolution errors?
6. Was the finding independently confirmed by a reviewer?

If findings are confirmed genuine, keep them in the backlog or gate per policy. If it is an analyzer regression, save a reproduction and pin a known-stable version per procedure.

## 10. Distinguishing Gate Failure from Analysis Failure

Before deciding on rollback, confirm whether the pipeline actually produced valid results.

| Status | Meaning | Action |
|---|---|---|
| Analysis Completed + Gate Failed | Scanner finished, yet one or more conditions were not met | Investigate metrics/findings and policy |
| Analysis Completed + Gate Passed | Complete results and gate conditions satisfied | Verify scope and policy version before trusting |
| Analysis Error | Scanner or server did not complete | Investigate runtime, plugin, connectivity, permissions, and logs |
| Analysis Incomplete | Missing files, reports, or analysis steps | Supply missing data and rerun |
| Pending | No final result yet | Wait for pipeline or handle timeout |
| Stale | Results belong to old commit/config | Rerun for current commit and active policy |

Never convert Analysis Error into Gate Passed by skipping checks. Never use repeated retries to mask a consistently reproducible incompatibility.

## 11. Choosing Rollback vs. Forward Fix

Once the cause is identified, choose recovery based on certainty and risk.

| Situation | Approach |
|---|---|
| New profile misassigned to projects or changed unintentionally | Roll back profile assignment/version |
| A rule parameter causes false failures on a specific framework | Forward fix parameter or dedicated profile after verification |
| New analyzer has a severe parser regression | Temporarily pin known-stable version and file issue |
| New analyzer detects real vulnerabilities | Keep findings, triage by risk; do not roll back just to turn gates green |
| Gate threshold changed erroneously | Restore approved threshold |
| Exclusions or source mapping broke metrics | Fix scope, re-import report, and recompute metrics |
| Unclear which change broke things in a large release | Roll back to known-good combination, then retest components one by one |

Rollback does not erase change history. Retain the offending version, incident reference, and comparison results. Forward fixes require review, testing, and staged rollout.

### Selecting a Known-Good Combination

A known-good combination must record:

- Scanner/analyzer version.
- Plugin version.
- Quality Profile version.
- Quality Gate version.
- Runtime/build configuration.
- Baseline and exclusions.
- Compatibility constraints.

Do not pin only the scanner version if the cause lies in a plugin or profile. Conversely, do not roll back an entire profile if only one plugin regressed.

## 12. Step-by-Step Recovery Process

1. **Declare incident:** record incident, start time, and coordinator.
2. **Freeze rollout:** stop expanding the new profile/analyzer.
3. **Preserve evidence:** save configs, versions, logs, run IDs, and reports.
4. **Map blast radius:** identify affected projects, branches, PRs, and releases.
5. **Reproduce:** pick a representative commit and reproduce the failure.
6. **Isolate:** run the old/new profile/analyzer matrix where feasible.
7. **Classify:** classify true findings, false positives, parser errors, data issues, and gate policy issues.
8. **Decide:** roll back, forward fix, or retain valid new findings.
9. **Canary recovery:** apply to a representative group of repositories.
10. **Re-analysis:** rerun on exact commits, scopes, and reports.
11. **Republish:** update checks and dashboards with commit-bound results.
12. **Expand:** resume rollout only when canary and regression checks pass.
13. **Close incident:** document root cause, scope, and preventive measures.

### Diagnostic Flowchart

~~~mermaid
flowchart TD
    A["Multiple Quality Gates Fail Simultaneously"] --> B["Freeze rollout and preserve evidence"]
    B --> C["Inspect analysis status and logs"]
    C --> D{"Did analysis complete?"}
    D -->|No| E["Investigate scanner, plugin, reports, and infrastructure"]
    D -->|Yes| F["Compare profile/analyzer/config versions"]
    F --> G["Run same-commit comparison"]
    G --> H{"Primary cause"}
    H -->|Policy/profile| I["Roll back or forward fix profile/gate"]
    H -->|Analyzer regression| J["Pin known-good version and resolve compatibility"]
    H -->|Real findings| K["Retain findings and triage remediation"]
    H -->|Scope/report| L["Fix mapping/baseline and recompute"]
    E --> M["Recover and re-analyze"]
    I --> M
    J --> M
    K --> N["Update status per policy"]
    L --> M
    M --> O["Canary and verify results"]
    O --> P["Republish and expand controlledly"]
~~~

If multiple causes coexist, address each cause and store the corresponding comparison results. Do not force an incident into a single root cause.

## 13. Re-Analyzing Affected PRs and Branches

Once configuration is restored or fixed, determine which analyses must rerun.

Priorities:

- Open PRs waiting on Quality Gate.
- Main branches or release branches.
- Commits already merged on the basis of false passes.
- Analyses with missing reports or wrong commits.
- Repositories with critical new findings needing triage.
- Projects sharing the affected profile/analyzer.

Each rerun must attach to:

- Source commit SHA.
- Target SHA and merge-base if it is a PR.
- Analyzer/plugin version.
- Quality Profile and Gate versions.
- Baseline/New Code Definition.
- Report/test artifacts.
- Analysis ID and run ID.

An older run can finish after a newer run. Publishers must prevent old results from overwriting current status. If the branch updates during re-analysis, mark old results stale and rerun for the new commit.

### Preserving Result History

Do not delete old analyses or edit historical reports to hide an incident. If supported by the platform, mark results as superseded, invalidated, or withdrawn, alongside the incident reference and link to the replacement analysis.

## 14. Canary Rollout and Post-Recovery Verification

Before expanding the fixed configuration, validate on a representative set of projects:

- A project exercising many rules in the profile.
- A project with complex legacy code.
- A project using frameworks sensitive to the analyzer.
- A project with a full pipeline and coverage reports.
- A control project not using the new profile/analyzer.

Canary criteria:

- Analysis completes without unexplained parser/runtime errors.
- Sampled new findings are verified by reviewers.
- No existing findings vanish unexpectedly.
- Metrics have accurate scope and reports.
- Quality Gate enforces the right thresholds and baselines.
- PR checks attach to the right commit.
- Runtime and resource consumption stay within limits.
- Retries and concurrent runs do not corrupt status.
- No policy drift or unexpected exceptions occur.

A passing canary does not prove every repository is compatible. Expand by language/framework groups and continue monitoring.

## 15. Communicating with Developers and Stakeholders

During a broad-impact incident, communications should state what is known and what remains under investigation.

Details to include:

- Relevant profile/analyzer change and timestamp.
- Affected repositories/branches/PRs.
- Whether it is a gate failure or analysis error.
- Whether current results are trustworthy.
- Whether merge/release pauses are required by policy.
- Approved temporary workarounds.
- Incident coordinator and next update time.
- How to distinguish verified new findings from findings under investigation.

Never announce "all findings are false positives" prior to review. Nor should you ask developers to fix batches of new findings before verifying profile/analyzer behavior.

If a release already shipped based on a false pass, escalate impact assessment to product, security, or operations owners per organizational incident procedures. Release rollback decisions depend on actual findings and exposure, not solely on the fact that a Quality Gate was misconfigured.

## 16. Example: New Profile Enables Rules Causing Mass Failures

Backend profile v5 enables additional rules on exception handling and null handling. After publishing, 40 pull requests across multiple repositories fail simultaneously.

Investigation steps:

1. Identify repositories using profile v5.
2. Compare the rule diff between v4 and v5.
3. Pick a commit analyzed under v4 and rerun under v5.
4. Group findings by rule, language, framework, and component.
5. Reviewers verify sampled findings.
6. If most findings are real issues, keep them and plan remediation by severity.
7. If one rule produces false positives concentrated on a specific framework, apply a narrow profile/parameter fix and retest.
8. Do not roll back the entire profile if most new rules add value.
9. Canary the tuned profile on a few repositories.
10. Re-analyze PRs and update checks.

If the new policy was deliberately approved, gate failures may be the intended outcome. The team must decide rollout and remediation rather than automatically calling it a defect just because many PRs turned red.

## 17. Example: New Analyzer Causes Parser Regressions

A new analyzer version rolls out for a language. Many repositories experience parser errors or floods of findings on internal framework syntax.

Investigation steps:

1. Record analyzer/plugin/runtime versions and scanner logs.
2. Pick a reproducible commit.
3. Run the same commit with old and new analyzers.
4. Hold Quality Profile, build settings, and source scope constant.
5. Identify parser errors and affected files.
6. Check release notes, compatibility, and known issues.
7. If a regression is confirmed, pin the known-stable version per procedure.
8. Create a reproduction and send to the analyzer maintainers/vendor.
9. Rerun affected projects using the stable combination.
10. Upgrade again only after regression tests and canary pass.

If the new analyzer only increased finding counts without parser errors, verify findings before concluding it is a regression.

## 18. Tracking Incident and Recovery Metrics

Metrics help evaluate incident response effectiveness:

| Metric | Meaning |
|---|---|
| Time to detect | Time from rollout to detecting anomalous gates |
| Time to contain | Time to halt rollout or limit impact |
| Time to restore | Time to restore trustworthy results |
| Affected repositories/PRs | Impact scope |
| Analysis error rate | Percentage of incomplete analyses |
| Gate failure rate by rule | Gate failure rate per rule/condition |
| False-positive rate in reviewed sample | Share of sampled findings confirmed false positives |
| Re-analysis completion | Percentage of affected runs re-evaluated |
| Stale result rate | Rate of old results published or retained as current |
| Rollback/forward-fix recurrence | Repeat incidents after recovery |

Metrics require clear denominators and time windows. For instance, 20 false positives out of 100 reviewed findings differs from 20 out of 10,000 findings. Never use raw counts to compare repositories of vastly different sizes.

## 19. Preventing Similar Incidents

### Version and Compatibility Management

- Pin scanner, plugin, and runtime to verified versions.
- Maintain a compatibility matrix per language/framework.
- Read release notes and migration notes before upgrading.
- Never upgrade org-wide simultaneously without a canary.
- Store policy version/digest alongside analysis results.

### Testing Policies and Analyzers

- Use reference codebases with verified findings.
- Run a regression suite before publishing profiles.
- Compare results on the same commit across two versions.
- Check new rules, deprecated rules, and severity changes.
- Verify parsers and framework-specific code.
- Test Quality Gate operators, thresholds, scope, and missing-data behavior.

### Controlled Rollouts

- Pilot on a representative project group.
- Use report-only or non-blocking mode when appropriate.
- Monitor false-positive feedback and analysis errors.
- Maintain a known-good version and rollback procedure.
- Expand by language/framework.
- Assign an owner and post-rollout review deadline.

### Post-Release Monitoring

- Alert when gate failures spike abruptly after a policy release.
- Alert when finding counts drop abnormally.
- Monitor parser errors and incomplete analyses.
- Check for policy drift and project-profile assignment issues.
- Monitor freshness, report ingestion, and stale results.

## 20. Mass Gate Failure Diagnostic Checklist

- [ ] Confirmed multiple projects/PRs affected within the same timeframe.
- [ ] Recorded timestamp and latest profile/analyzer change.
- [ ] Paused further rollout given broad impact risk.
- [ ] Saved commit SHAs, run IDs, logs, reports, and config versions.
- [ ] Identified repositories using the changed profile/analyzer.
- [ ] Distinguished Analysis Error, Incomplete, and Gate Failed.
- [ ] Compared Quality Profile rule/parameter diffs.
- [ ] Checked analyzer/plugin/runtime compatibility and release notes.
- [ ] Checked scope, baseline, exclusions, and report ingestion.
- [ ] Ran same-commit comparison with old/new configurations where feasible.
- [ ] Classified new findings into true positive, false positive, or needs review.
- [ ] Did not disable rules or loosen thresholds broadly just to make gates green.
- [ ] Chose rollback or forward fix based on root cause.
- [ ] Canaried recovery configuration on representative projects.
- [ ] Re-analyzed affected PRs/branches on exact commits.
- [ ] Retained historical results and marked them appropriately.
- [ ] Publisher prevents stale runs from overwriting new statuses.
- [ ] Developers and stakeholders received evidence-backed updates.
- [ ] Added regression tests, compatibility matrix updates, and rollout guardrails post-incident.

## Conclusion

When multiple Quality Gates fail immediately after a Quality Profile or analyzer change, investigate it as a potential broad-impact incident. Preserve evidence, freeze rollout, map affected projects and runs, and compare on the same commit to isolate impacts of profile, analyzer, data, and infrastructure.

Higher finding counts do not automatically prove an analyzer bug; a new version may detect real issues. Conversely, passing gates after findings vanish do not automatically prove better code. Decisions to roll back or forward fix must rest on rule diffs, compatibility, evidence, and risk level. After recovery, canary, re-analyze, update results on exact commits, and preserve incident history. This approach restores reliable feedback without inadvertently ignoring real quality or security issues.