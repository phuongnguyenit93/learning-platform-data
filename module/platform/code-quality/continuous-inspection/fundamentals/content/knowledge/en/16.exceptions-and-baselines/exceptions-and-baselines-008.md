# Do Not Automatically Regenerate Baselines to Mask New Issues

In continuous code quality evaluation, a baseline is a reference milestone used to define new code, compare metrics, or identify findings that existed before a change. Baselines help long-lived projects keep improving without forcing every pull request (PR) to resolve all historical technical debt. However, if a system automatically regenerates the baseline whenever a Quality Gate fails, data is missing, or new findings appear, newly introduced issues can be reclassified as "old issues" and escape intended controls.

A baseline is not a tool to clean up reports. It is a milestone with a defined origin, scope, and timestamp. Shifting the reference milestone alters how the system classifies new code, new issues, and metric trends even when source code has not changed. Therefore, baselines must be versioned, justified, and owned. When a baseline is missing or invalid, the system must clearly report that state and investigate the cause; never grab the current commit as a baseline to fabricate a passing result.

## 1. What Is a Baseline and What Is It Used For?

A baseline is a reference state selected to compare a current analysis run. Depending on the tool and objective, a baseline may be a commit, reference branch, release tag, timestamp, or analysis result snapshot.

A baseline typically serves three purposes:

- **Identify new code:** detect lines or segments added/modified since the reference milestone, usually to evaluate PRs and new-code Quality Gates.
- **Distinguish new from pre-existing findings:** determine which issues appeared after the baseline and which belong to prior technical debt.
- **Compare metrics over time:** track coverage, duplication, complexity, or other measures across analyses with compatible scopes.

For example, a long-lived repository has hundreds of old issues. The team selects a commit on the main branch as the baseline. New PRs are evaluated only on findings introduced in changes relative to that commit. Old issues remain stored and tracked in the backlog, yet are not misattributed as new bugs of the current PR.

A baseline answers "compared against which milestone?". It does not itself answer whether an issue is dangerous, whether it is a false positive, or whether an exception should be accepted. Those decisions require dedicated evidence and workflows.

## 2. Common Baseline Types

Not all tools use identical terminology. Identify precisely which baseline type is configured and which metrics/findings depend on it.

| Baseline type | Reference milestone | Common purpose | Key considerations |
|---|---|---|---|
| SCM commit baseline | A specific commit SHA | Compare diffs between two code versions | Commit must exist and belong to the right repository |
| Target branch baseline | PR target branch at analysis time | Identify PR changes relative to merge target | Branch advances; record actual target commit per run |
| Release/version baseline | Previous release tag or version | Measure changes since last release | Define which tags count and how hotfixes work |
| Date/new-code period baseline | A start date or point in time | Track new code within a period | Clocks, timezones, and old commits must be consistent |
| Analysis snapshot baseline | Metric/finding snapshot from an analysis run | Compare quality trends or states | Must save config and tool version producing the snapshot |
| Legacy issue baseline | Set of findings recorded as pre-existing at a point in time | Manage old debt while gating new findings | Never use to exempt new issues or delete issue history |

A project can use multiple baseline types simultaneously. For example, PRs use the target branch commit to compute diffs; trend dashboards use per-release snapshots; legacy backlogs store lists of old findings. Avoid calling everything simply "baseline" without specifying type and purpose.

## 3. How Baselines Affect New Code and New Finding Detection

Suppose commit `A` is the baseline and commit `B` is the PR version. The scanner compares the two states to identify new or modified code. Findings in modified parts may be treated as new findings; findings already present in the baseline may be classified as legacy.

```mermaid
flowchart LR
    A[Baseline commit A] --> C[Compare SCM and analysis results]
    B[PR commit B] --> C
    C --> D[New code / modified sections]
    C --> E[Pre-existing findings]
    D --> F[New-code Quality Gate]
    E --> G[Legacy backlog and separate tracking]
```

Classification depends on how the tool handles diffs, renames, issue fingerprints, and analysis scope. If the baseline is wrong, results can go wrong accordingly:

- Baseline points to current commit: diff may be empty, leaving new code unevaluated.
- Baseline is too recent: newly introduced changes and findings get treated as pre-existing.
- Baseline is too old or wrong branch: unrelated changes can get swept into new code.
- Baseline lacks SCM history: the tool may fail to resolve blame or version relationships.
- Baseline snapshot uses a different profile: finding counts and metrics may not be directly comparable.

A newer baseline does not mean better quality. It only shifts the milestone used for classification and comparison.

## 4. Why Auto-Regenerating Baselines Can Mask New Issues

Some pipelines are configured to create a baseline when a reference file is missing, when a scanner errors, or when branches change. If fallback logic sets the commit currently under inspection as the baseline, the system can compare a version against itself. The diff becomes empty or tiny; newly introduced issues may stop being classified as new.

Example:

1. A PR adds an incorrect error-handling branch and the scanner detects a new finding.
2. The Quality Gate fails because the new finding falls in a blocked severity level.
3. A script automatically regenerates the baseline from the current PR commit to "recover" analysis state.
4. The next run compares the commit against the new baseline, so the finding may be viewed as pre-existing.
5. The gate flips to Passed or stops evaluating that finding in new-code scope, even though source code and risk remain unfixed.

That is a change in classification, not a quality improvement. Similarly, if metric baselines are regenerated from current results after coverage drops, dashboards can start a new series at a lower level and erase signs of the recent regression.

### Dangerous Reset Patterns

- Setting baseline to `HEAD` whenever the reference branch is missing.
- Taking a fresh snapshot right after a gate fail without reviewing findings.
- Deleting and recreating an issue baseline to turn all current issues into legacy.
- Resetting the new-code period start date every time a pipeline fails.
- Switching to a different branch or project key upon analysis error without checking scope.
- Creating an empty baseline when the scanner fails to read SCM history or reports.
- Treating a "no data" state as a valid baseline with zero findings.

These behaviors keep dashboards green while detection of new issues is silently degraded.

## 5. Distinguishing Valid Baseline Updates from Evasive Baseline Resets

Baselines can legitimately need updates over a project's lifecycle. What matters is the reason, timing, and execution.

| Situation | Can baseline be updated? | Appropriate handling |
|---|---|---|
| PR target branch advances to a new commit | Yes, per defined PR rules | Record the new target commit and re-run analysis on the updated diff |
| Project selects a new release as milestone for next cycle | Yes | Approve release milestone, archive old snapshot, and record effective date |
| Completed a legacy debt reduction program | Possibly | Confirm resolved issues, preserve open list, and establish new milestone with audit trail |
| Repository moved or renamed identifier | May need migration | Map history, verify commits and issue identities before switching |
| Scanner/profile changed metric formulas | May need new technical baseline | Evaluate retroactively, split incompatible metric series, and record versions |
| Gate failed due to new finding | Not a valid reason to reset | Fix the issue, verify false positive, or use a controlled exception |
| Baseline missing due to checkout error | Must not auto-create from current commit | Fix SCM checkout or restore saved baseline |
| Coverage report missing | Must not regenerate baseline to bypass | Fix report generation/import; leave status unevaluated per policy |

### Natural Reference Updates in PRs

When the target branch receives new commits, using the target branch at analysis time can be expected behavior. That is a reference update following a defined workflow, not a reset to hide issues. Pipelines must record the exact target commit used, re-run analysis on the updated diff, and never convert a PR's findings into legacy merely because the gate is failing.

### Creating a New Baseline After Legacy Cleanup

A team can choose a new milestone after resolving a batch of technical debt. However, creating a milestone does not erase responsibility for remaining findings. Unresolved issues, active exceptions, and remaining risks must stay tracked in the backlog or corresponding system. The new baseline only defines the control scope for the next phase.

## 6. Handling Missing, Incorrect, or Unreadable Baselines

An invalid baseline is a data or analysis configuration problem. Never assume that having no baseline means having no issues.

### Check in Order

1. **Identify baseline type:** commit, branch, release, date, snapshot, or legacy issue set.
2. **Verify identifiers:** are repository/project key, branch, commit SHA, tag, or timestamp accurate?
3. **Check SCM:** does the commit exist, does checkout have enough history, was the target branch fetched, and did the scanner receive metadata?
4. **Check permissions and storage:** was the snapshot or artifact deleted, expired, re-permissioned, or moved?
5. **Check compatibility:** did scanner, plugins, language analyzers, rules/profiles, or exclusions change?
6. **Inspect logs:** distinguish baseline-not-found errors from parser, network, authentication, or report import errors.
7. **Restore known milestone:** if a valid baseline was stored, restore the exact version and verify checksum/metadata.
8. **Re-run analysis:** link new results to the verified commit and baseline.

If unrecoverable, status should be `unknown`, `not_evaluated`, or CI error per policy. For mandatory gates, fail-closed prevents merging when evidence is missing. Never turn missing-data states into Passed.

### Do Not Fall Back to HEAD

A safe fallback preserves the configured reference milestone or fails loudly. If the reference branch does not exist, the pipeline should report `BASELINE_NOT_FOUND` or an equivalent status, log the expected branch/commit, and halt conditions depending on the baseline. Operators can fix configuration, fetch the right branch, or restore the saved snapshot.

## 7. Metadata to Store Alongside a Baseline

To keep baselines reusable and explainable, store minimum metadata:

- Project/repository identifier and branch or scope.
- Baseline type and reference used.
- Commit SHA, tag, or timestamp; for target branch, store the actual target commit.
- Inspection run ID and creation timestamp.
- Scanner version and plugin/language analyzer versions.
- Quality profile, rule set, gate version, and exclusions.
- Metric snapshot, finding identities/fingerprints, and statuses if the baseline is an analysis snapshot.
- Person or automation creating the baseline, approver, and rationale.
- Checksum or immutable artifact identifier if supported by the platform.

Conceptual metadata example:

```yaml
baseline:
  id: payments-main-2026-12-01
  type: scm_commit
  repository: payments-service
  branch: main
  commit_sha: 4b9e8d2a...
  created_at: "2026-12-01T10:00:00Z"
  created_by: release-quality-process
  approved_by: engineering-quality-owner
  reason: "Start-of-quarter milestone for quality improvement cycle."
  analysis:
    scanner_version: "x.y.z"
    profile_version: backend-profile-12
    gate_version: pull-request-gate-5
    exclusions_version: exclusions-3
  artifact_digest: sha256:...
```

This is a structural example, not a mandatory schema. Never place secrets, tokens, or sensitive data into metadata. If a baseline is purely an SCM commit, do not pretend it contains a metric snapshot; record the exact type and fields actually present.

## 8. Controlled Baseline Update Process

When a valid reason exists to change a baseline, treat it like a quality configuration change affecting CI outcomes.

1. **Open a proposal:** state current baseline, proposed new baseline, goal, and scope.
2. **Gather evidence:** link commit, release, analysis run, reports, and affected findings/metrics list.
3. **Compare before/after:** identify which findings change status, which metrics shift, and which gate conditions are impacted.
4. **Preserve open issues:** export or retain legacy issues, exceptions, owners, and due dates.
5. **Assess risk:** determine whether any new findings get reclassified as old or whether any metrics lose comparability.
6. **Review and approve:** have the code-quality owner, maintainer, or scoped accountable party review.
7. **Create an immutable snapshot:** record ID, reference, commit, configuration, timestamp, and rationale.
8. **Roll out within scope:** update the designated project/branch; do not unintentionally alter baselines of other repositories.
9. **Verify after update:** re-run analysis and inspect new-code diff, findings, and Quality Gate.
10. **Monitor:** observe whether subsequent PRs classify accurately and dashboards preserve history.

If post-update results differ significantly, explain why using diffs and metadata. Never close a proposal merely because the gate turned Passed.

## 9. Baselines, Exceptions, and Suppressions Are Not the Same Concept

A baseline defines a comparison milestone. An exception is an authorized decision accepting a risk or violation within a defined scope and timeframe. Suppression is a mechanism limiting or removing a finding from results per tool rules. The three mechanisms cannot replace one another.

| Mechanism | Function | What not to do |
|---|---|---|
| Baseline | Defines new/old portions or metric milestones | Pushing baseline to current so new findings become legacy |
| Exception | Records approved accepted risk | Using indefinite exceptions to dodge fixing issues |
| Suppression | Skips specific findings within defined scope | Broadly disabling rules due to one hard-to-handle warning |
| False positive disposition | Confirms finding does not reflect an issue in verified context | Marking false positive to pass gates or avoid costly fixes |

If a new finding needs temporary acceptance, keep the baseline intact and create an exception with owner, rationale, mitigations, and review date. When a finding is a false positive, record evidence and narrow suppression if process allows. Never reset the baseline in place of either decision.

## 10. Relating Baselines to Quality Gates

Quality Gates typically evaluate conditions on new code, the whole project, or a configured scope. The baseline determines which data belongs to that scope. Thus, a gate can run logically accurately yet make the wrong decision if the baseline is wrong.

A PR gate should:

- Verify target branch and baseline commit before analyzing.
- Record source and target commit SHAs.
- Use consistent rules for defining new code across compatible runs.
- Check that SCM metadata and required reports exist.
- Return Pending/Unknown/Error when baseline is unavailable.
- Never auto-generate a new baseline to handle a gate fail.
- Display baseline ID/reference alongside findings and metrics in PR results.

Gates can evaluate new issues and new-code metrics separately; project-wide dashboards continue tracking legacy issues. When a baseline changes legitimately, annotate the change milestone so viewers do not misinterpret trends.

## 11. Example: PR Blocked Due to a New Finding

A PR adds payment data processing. The scanner detects a new finding about ignoring error results from a provider. The gate is configured to block merges when new findings of critical severity appear.

The current pipeline has a step that auto-creates a baseline if a cache file is missing. Because the cache was cleared, the script uses the current PR commit to create a new baseline. The next analysis run no longer sees the finding as new and the gate turns Passed. Yet the code still ignores errors and the risk remains.

The right workflow must:

1. Preserve the approved baseline or restore the snapshot from the artifact store.
2. Verify target and source commits, SCM history, and scanner logs.
3. Re-run analysis against the valid baseline.
4. Confirm the finding is still classified as new.
5. Fix the logic and add regression tests if the condition can recur.
6. Run CI on the new commit and check the gate under the same policy.

If the baseline cannot be restored, the pipeline must stay unevaluated and require fixing configuration. Never treat a baseline-less run as a clean analysis.

## 12. Tracking History and Trends After a Baseline Changes

A trustworthy dashboard must show viewers which reference milestone applied to each period. When a baseline changes, record an event on the timeline or split metric series to avoid stitching incompatible data together.

Track:

- Baseline ID, baseline type, and effective timestamp.
- New findings introduced before and after the change.
- Legacy findings still open, fixed, and covered by exceptions.
- Coverage, duplication, and complexity under consistent definitions and scope.
- Scanner/profile/gate versions and exclusions.
- Reason for baseline change, approver, and impact assessment report.
- Analysis runs unable to evaluate due to missing baseline or SCM metadata.

To compare before/after a scanner upgrade, run retroactively on the same commit with both old and new configurations. That separates toolchain changes from source changes. Do not overwrite old results; store each run alongside its configuration.

## 13. Common Mistakes in Baseline Management

1. **Defaulting to HEAD when reference is lost:** produces empty diffs and can hide new findings.
2. **Resetting baseline right after a gate fail:** changes classification instead of addressing the issue.
3. **Not saving the PR's target commit:** hard to explain why two runs had different new-code scopes.
4. **Using snapshots created by another profile:** finding and metric comparisons become incompatible.
5. **Treating missing reports as a clean baseline:** turns unknown data into a passing conclusion.
6. **Deleting legacy issues when creating a new baseline:** loses accountability and technical debt history.
7. **Using baselines instead of exceptions:** leaves accepted risks without owners, rationales, or deadlines.
8. **Not versioning baselines:** cannot reproduce past gate decisions.
9. **Not annotating change milestones on dashboards:** viewers misread metric rises/drops as code quality shifts.
10. **Updating baselines system-wide for a single PR:** causes out-of-scope impact and corrupts other teams' results.

## 14. Checklist Before Creating or Updating a Baseline

- [ ] Baseline type and intended purpose are clearly defined.
- [ ] Repository, project, branch, commit, or reference timestamp is exact.
- [ ] Reason for change is independent of a currently failing gate.
- [ ] Affected findings and metrics have been reconciled before/after.
- [ ] Lists of open legacy issues and active exceptions remain preserved.
- [ ] Scanner, profile, gate, exclusions, and analysis scope are recorded.
- [ ] Reviewed/approved per policy.
- [ ] Snapshot or reference has an immutable identifier and history.
- [ ] Pipeline does not fall back to HEAD when baseline is missing.
- [ ] Post-update analysis results tie to the exact commit and new baseline.
- [ ] Dashboard marks change milestones to preserve comparability.

## 15. Practical Principles

- Use baselines as provenance-backed reference milestones, not to scrub findings clean.
- Distinguish SCM baselines, target branches, release baselines, analysis snapshots, and legacy issue baselines.
- Never auto-create a baseline from the current commit when references are missing or a Quality Gate fails.
- When baselines are unavailable, report Unknown/Not Evaluated or error per policy; never default to Passed.
- Restore the saved baseline before considering creating a new milestone.
- Update baselines only for explainable, evidenced, and approved reasons.
- Keep legacy issues, exceptions, and metric history intact after moving to a new baseline.
- Version baselines alongside scanner, profile, gate, and exclusions.
- Tie every result to source commit, target commit, baseline ID, and inspection run.
- Use exceptions for accepted risks and narrow suppressions for verified findings; never substitute baseline resets.

A reliable baseline helps teams separate new issues from pre-existing technical debt. Automatically regenerating baselines on errors erases that boundary and lets Quality Gates report passing even without code improvement. By keeping reference milestones immutable, handling missing-data states transparently, and governing every change with evidence, teams can keep improving codebases without masking new problems.
