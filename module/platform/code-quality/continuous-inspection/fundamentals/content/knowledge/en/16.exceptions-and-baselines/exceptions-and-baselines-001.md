# What a Baseline Is and How to Record Pre-Existing Issues Before Adoption

When first adopting continuous code quality analysis for a long-lived repository, a scanner may detect hundreds or thousands of pre-existing issues. If you immediately use all historical findings as a condition to block every commit and pull request (PR), the team may be unable to merge new changes even when they introduce no additional issues. Conversely, if you ignore all old findings, critical bugs and security risks may continue to exist without anyone accountable.

A baseline helps describe the quality state at a defined milestone. With a baseline, the team can distinguish issues that existed before adopting the new policy from issues introduced by subsequent changes. For a baseline to be valuable, the team must record the snapshot, analysis scope, tool configuration, and inventory of existing issues. A baseline is a milestone for measuring and managing progress; it is not a license to ignore risk.

## Baselines in Code Quality Inspection

A baseline is a set of reference information locked at a specific point in time or code version. It can include:

- The reference commit or tag, branch, and timestamp of analysis.
- The list of files, modules, and languages within scope.
- The scanner version, rules, Quality Profile, and analysis parameters.
- Initial metric results such as coverage, duplication, and complexity.
- The inventory of pre-existing findings, their type, severity, location, and verification status.
- Approved exceptions, owners, rationales, and review dates.

A baseline answers the question: "At this milestone, what issues did the system already have and what state was quality in?" When new changes occur, the team can compare results against the baseline to see what has been resolved, what still exists, and what has newly appeared.

You should not use the word baseline for every kind of milestone without stating its meaning clearly. In practice, there can be multiple reference milestones:

| Baseline type | Purpose | Example |
|---|---|---|
| **Code baseline** | Identifies the code version used as the analysis milestone. | Commit SHA of the main branch at the time scanner adoption begins. |
| **Quality baseline** | Records the state of metrics and findings at that milestone. | Coverage 62%, duplication 8%, list of open issues. |
| **New-code reference** | Identifies which changes are considered new code. | PR merge base, previous release, or a selected point in time. |
| **Exception baseline/register** | Records issues temporarily accepted or excluded from gate conditions by policy. | List of legacy findings with owner, rationale, and review deadline. |

These milestones are related but do not replace one another. A commit baseline indicates which code is measured; a quality baseline records the measurement results; a new-code reference defines the scope of changes; an exception register records the governance decision for a specific issue.

## Why Record Pre-Existing Issues Before Adoption?

### Avoid Attributing Old Issues to New Changes

A PR modifies one line in a file that already has 20 findings. Without a baseline, the author might be asked to fix all issues even though most are unrelated to the change. Recording the prior state helps reviewers determine which findings already existed, which findings are new, and which old findings are affected by the current change.

### Adopt the Quality Gate Incrementally

The team can start with a strict gate for new code: do not introduce new critical bugs or vulnerabilities, add tests for changed logic, and control new duplication/complexity. Old findings are tracked in a separate backlog with priority and owners. This approach allows new standards to take effect immediately without forcing every PR to resolve all historical technical debt.

### Measure Improvement Progress

If you only look at total finding counts on each scan, it is hard for the team to tell whether counts changed due to code fixes, rule/profile changes, or a different analysis scope. Consistent baselines and snapshots help measure the number of closed issues, newly introduced issues, metric trends, and completion progress on the legacy plan.

### Establish a Basis for Controlled Exceptions

Some findings may not be fixed immediately due to high refactoring cost, lack of reproducibility, or dependencies on other systems. A baseline helps record pre-existing issues, but a decision to accept risk still requires assessment, an approver, scope, mitigations, and a review deadline. Merely being in the baseline does not mean a finding has been exempted.

## Choosing an Appropriate Baseline Milestone

A baseline milestone must be stable, reproducible, and suited to how the team develops. Common options include:

### Fixed Commit or Tag

Select a commit on the main branch or a release tag as the milestone. This approach is easy to trace because a Git commit has a specific identifier. It is suitable when the team starts adopting a scanner or Quality Gate from an agreed-upon version.

The advantage is that results can be tied to the exact source SHA. The limitation is that as the main branch continues to evolve, the team needs to distinguish the initial baseline from the latest snapshot. You should not move the baseline commit just to change how many findings are considered new.

### Latest Release

Select the previous tag or release as the milestone to track changes since the last release. This approach suits teams with a clear release cadence that want to see the quality of code developed between two releases.

It is necessary to clearly define which tag is used and how hotfixes and parallel release branches are handled. If tags are altered or history is missing, comparison results may no longer be reproducible.

### PR Merge Base

When inspecting a PR, the merge base between the source branch and target branch is commonly used to determine the diff. This is a dynamic comparison milestone based on the relationship between two branches, not a fixed baseline for the entire project.

CI needs to fetch sufficient history and the correct target branch. When a PR is rebased or the target branch changes, the merge base can change; therefore, analysis results need to be tied to both the source SHA and base SHA of the run.

### Time-Based Milestone

Some tools allow defining new code by date or time period. This can be useful when the team does not have regular releases, but you need to understand how the tool assigns timestamps to commits and handles merged branches. A time-based milestone alone can be harder to reproduce than a commit SHA if Git history is rewritten.

### Baseline Selection Criteria

Consider these questions:

- Does the team need to evaluate quality from the start of adoption or changes since the previous release?
- Does a PR always know the exact target branch and merge base?
- Does the repository have multiple parallel release or hotfix branches?
- Is Git history complete in CI?
- Can results be reproduced with the same commit, scanner, and configuration?
- When changing the baseline, who approves it and what impacts must be recorded?

A repository can use a fixed code baseline to manage technical debt and a merge-base reference for PR checks. Name each milestone type clearly to avoid mixing them up.

## Process for Creating an Initial Quality Baseline

A reliable baseline needs to be created from valid data, not just from the scanner's overview page. You can follow these steps:

1. **Select the snapshot:** identify the repository, branch, commit SHA or tag, and starting timestamp.
2. **Lock the scope:** determine which modules, directories, languages, production code, test code, generated code, and vendor code are included.
3. **Lock tools and configuration:** record the scanner version, plugins, rules, Quality Profile, parameters, and include/exclude policies.
4. **Verify input data:** ensure the scanner reads the right files and receives the necessary SCM metadata, test reports, and coverage reports.
5. **Run a full analysis:** save logs, metric results, findings, and Quality Gate status at the snapshot.
6. **Validate integrity:** verify there are no analysis errors, missing reports, or wrong project/branch/commit associations; distinguish missing data from a zero value.
7. **Review findings:** classify issue types, perform initial confirmation, detect duplicates, and identify issues requiring specialist evaluation.
8. **Record the legacy inventory:** store findings that existed before the new policy took effect, along with owner, priority, and status.
9. **Approve and publish the baseline:** quality owners, module owners, and required specialists confirm the scope and limitations.
10. **Start enforcing the gate:** set conditions for new code while managing old findings under a separate plan.

You should not create a baseline from an analysis run with missing data and use it as the official milestone. If coverage reports were not imported or the scanner missed a source directory, the baseline must be corrected or marked incomplete before enforcing any gate that depends on that metric.

## Recording the Inventory of Pre-Existing Issues

A useful legacy inventory needs enough information for others to understand a finding and track it until resolution. Depending on the system, the data may reside in an issue tracker, an analysis dashboard, or a technical debt management record.

Information to record:

- **Identifier:** issue key or stable scanner fingerprint.
- **Source:** repository/project, rule ID, finding type, and profile version.
- **Location:** file, symbol/function, line, or code region at the baseline.
- **Version:** baseline SHA, branch, snapshot, and analysis date.
- **Classification:** bug, vulnerability, code smell, security hotspot, or appropriate category.
- **Severity and priority:** tool-assigned severity and internal priority after risk review.
- **Evidence:** description of conditions, data path, tests, logs, or reason verification is needed.
- **Verification status:** confirmed, needs review, false positive, or insufficient data.
- **Owner:** team/module owner and assigned individual tracking it.
- **Plan:** ticket, due date, mitigations, and next review date.
- **Exception:** acceptance or deferral decision, approver, scope, and expiration date if applicable.

Example of a condensed record:

| Field | Illustrative value |
|---|---|
| Finding | `ISSUE-482` / rule `complex-condition` |
| Project/module | `order-service` |
| Baseline | `main` at commit `a1b2c3d` |
| Location | `src/order/RefundService.java`, method `calculateRefund` |
| Type / severity | Code smell / Major |
| Status | Confirmed, existed before gate adoption date |
| Owner | Team Order Platform |
| Priority | P2 - address when modifying the refund flow |
| Plan | Add characterization tests, then extract refund calculation policy |
| Exception | None; remains in legacy backlog |

The values above only illustrate the structure. You do not need to duplicate every field across multiple systems if an authoritative source already exists; what matters is traceability from the finding to the snapshot, owner, and handling decision.

### Distinguishing Old Findings from New Findings

When a new snapshot arrives, classification needs to rely on the same baseline definition and the ability to match findings. Possible cases include:

- **Existing:** a finding that was in the baseline and still exists.
- **New:** a finding not in the baseline that appears within the newly analyzed scope.
- **Fixed/Resolved:** a finding in the baseline that no longer appears after changes; needs confirmation on the new commit.
- **Reopened/Regression:** a finding that was closed but reappears or whose root cause recurs.
- **Changed/Relocated:** a finding that may have moved due to refactoring, file renaming, or changes in how the scanner identifies findings.
- **Unknown:** insufficient data to match due to missing history, rule changes, or non-equivalent scope.

Do not assume every disappeared finding has been fixed. It may disappear because a file was excluded, a rule was disabled, severity changed, or the scanner failed to parse the file. Similarly, a newly appearing finding may be due to a newly enabled rule/profile rather than the code just introducing the issue. When configuration changes, mark the cause so reports do not misattribute result changes to code changes.

## A Baseline Is Not an Exemption List

This is the most important governance point. A finding being in the baseline only means it existed at the recorded milestone. It does not automatically mean:

- The finding has been verified as a false positive.
- The finding no longer carries risk or does not need fixing.
- Management has accepted the risk.
- The finding is exempt from all future Quality Gates.
- The finding can remain indefinitely without an owner.

A baseline distinguishes when an issue arose; an exception is an intentional decision about how to handle a specific issue. The two concepts must be stored separately.

For example, a vulnerability that existed before adopting the scanner is still a vulnerability that needs handling. It might not be counted as a new finding in a PR gate, but it must have an owner, priority, and remediation plan according to security policy. If the organization accepts it temporarily, that decision must be approved and reviewed.

## Classifying and Prioritizing Issues in the Baseline

Do not work through a legacy backlog solely by count or the order listed by the scanner. Prioritize based on risk and impact:

| Group | Example | How to manage |
|---|---|---|
| High security risk | Missing access control, unsafe sensitive data flow. | Route to security owner, assess exploitability and deadline per security policy. |
| Bugs affecting correctness | Incorrect monetary calculation, data loss, transaction error, or inconsistent state. | Assign to module owner, add reproduction test and fix plan. |
| Frequently bug-inducing technical debt | Complex functions in frequently changed modules, duplication causing policy drift. | Prioritize during related changes; break refactoring into small steps. |
| Low-risk maintainability issues | Unclear naming, minor duplication in stable areas. | Put in backlog or address opportunistically. |
| Findings with insufficient evidence | Hotspots or configuration-dependent warnings not yet verified. | Assign to a specialist for triage; do not mark false positive merely because it is not yet reproduced. |

Priority should consider severity, likelihood, exposure, affected data, change frequency, and fix cost. A medium-severity finding in an active transaction flow can often be fixed earlier than a low code smell in a rarely changed module.

## Connecting the Baseline to the Quality Gate for New Code

Once the baseline is locked, the team can enforce a gate based on the principle of not degrading the quality of changed code. Illustrative conditions:

- No new bugs or vulnerabilities added at the specified severity levels.
- Coverage of new code meets the target based on data and risk.
- New duplication does not exceed reasonable limits.
- New or modified functions do not exceed complexity thresholds without appropriate review.
- Required test and analysis reports must have valid data.

The gate must use the right reference to determine new code. For PRs, this may be the merge base with the target branch; for release tracking, it may be the previous release tag. If SCM history or base SHA is missing, the tool may misclassify findings. In that case, the gate status lacks sufficient basis.

New code should be controlled from the start, while old findings are handled via the backlog and governed exceptions. If a PR directly modifies an area containing an old finding, the team should consider improving the related part when scope and risk allow. Do not use the baseline to ignore a severe old bug just because the current PR did not create it.

## Recording Baseline Metrics Properly

For each metric, store both the value and the information needed to interpret it:

| Metric | Information to record | Comparison notes |
|---|---|---|
| Coverage | Coverage type, covered lines/branches, executable lines/branches, report source, and commit. | Do not compare line coverage with branch coverage; distinguish no data from 0%. |
| Duplication | Duplicated lines/blocks, total lines of code, language/file scope, and generated code policy. | Changing include/exclude can shift ratios even when code is unchanged. |
| Complexity | Metric type, per-function distribution, count of functions exceeding threshold, and rule version. | Do not compare cyclomatic with cognitive complexity or look only at averages. |
| Findings | Counts by type/severity, identifiers, statuses, and locations. | Rule/profile changes can create or make findings disappear. |
| Tests | Counts of run/passed/failed/skipped tests, test type, and report. | Test execution reports differ from coverage reports. |

When aggregating ratios, store numerator and denominator instead of keeping only percentages. For complexity, store function-level data or distributions if hotspot analysis is needed. For findings, store fingerprints or stable identifiers to match across snapshots.

## Managing Baseline Changes

A baseline may need updating when the repository undergoes major changes, such as splitting modules, moving the source tree, changing languages, upgrading the scanner, or changing analysis policies. Updates must be controlled because they can alter how the system classifies old and new issues.

A baseline change process should include:

1. State the reason: new release, repository restructuring, scope change, or tool/configuration change.
2. Record the old baseline: commit, metrics, findings list, and exception register.
3. Select the new snapshot and confirm the corresponding scope.
4. Run the new analysis with the documented configuration.
5. Reconcile findings: fixed, existing, new, reopened, relocated, and unknown.
6. Explain all changes caused by rules, profiles, scanner, or include/exclude rules.
7. Request approval from the quality owner and affected teams.
8. Preserve the old/new baseline history so trends can be explained.

Do not overwrite the old baseline without leaving an audit trail. If a milestone reset is needed due to a major tool change, keep the previous snapshot and clearly note that figures between the two periods are not fully comparable.

## Exceptions Related to Baselines

An exception is a scoped decision for a specific finding or gate condition. An exception may be needed when:

- A finding has been verified as a false positive, but the tool lacks a way to eliminate it accurately at the rule level.
- A risk is temporarily accepted under proper authority.
- Fixing immediately poses a greater regression risk and a temporary mitigation is in place.
- A metric does not apply to a specific code type or module under an agreed policy.
- Remediation must wait for a planned dependency or architectural change.

An exception record should include:

- The exact finding/rule/gate condition and scope.
- Rationale along with technical evidence.
- Impact and remaining risk.
- Authorized approver.
- Owner responsible for tracking.
- Mitigations and remediation plan.
- Expiration date or next review point.

Exceptions should be narrow and time-bound. Do not exempt an entire module just because one file has a warning. Do not use false positive status for a real issue that you simply do not want to fix yet; that case requires accepted risk or deferred status per process. When an exception expires, the finding must be reviewed again and a decision made to continue, fix, or close with evidence.

## Example: Adopting a Scanner for a Repository with Technical Debt

Suppose a team starts adopting continuous analysis for a repository with three modules: Identity, Orders, and Reporting. The first analysis on commit `b7c4e21` shows:

| Module | Recorded bugs/vulnerabilities | Coverage | Duplication | Notes |
|---|---:|---:|---:|---|
| Identity | 4 | 68% | 5% | One hotspot in the authentication flow requires security review. |
| Orders | 7 | 54% | 9% | One refund calculation method has high complexity; module changes frequently. |
| Reporting | 2 | 42% | 12% | Much code generated from schemas; duplication metric needs scope review. |

The team verifies coverage data and file scope, then locks the commit as the code baseline. Findings are placed into a legacy inventory with owners and priorities. The hotspot in Identity is routed to the security owner for verification; bugs affecting monetary calculations in Orders get high priority; low-risk code smells in Reporting are scheduled for when the module is modified.

The team enforces a Quality Gate for new code: no new critical vulnerabilities, tests for new logic, coverage meeting agreed thresholds, and no new duplication/complexity exceeding limits. A subsequent PR adds an order lookup API. The scanner detects a new bug in a null-data handling branch; this finding is not in the baseline, so it is classified as new and the gate fails. The author adds handling and tests, CI re-runs, and the finding disappears on the new commit.

Meanwhile, historical findings in Orders continue to be tracked separately. Passing the PR gate does not close old issues; their presence in the baseline also does not exempt them from being handled. The dashboard can report simultaneously: new-code gate passed, legacy backlog has 13 remaining findings, one hotspot pending verification, and one vulnerability with a remediation plan.

The example shows that baselines and gates answer two different questions: the baseline shows the pre-existing state; the gate controls the quality of changes being introduced into the system.

## Checklist Before Publishing a Baseline

- [ ] Repository, branch, commit SHA/tag, and baseline timestamp are clearly recorded.
- [ ] File scope, modules, languages, and include/exclude policies are locked.
- [ ] Scanner version, Quality Profile, rules, and parameters are saved.
- [ ] Tests, coverage, and SCM metadata are verified on the exact snapshot.
- [ ] No unexplained analysis errors or missing data exist.
- [ ] Metrics store numerator, denominator, unit, and measurement scope where appropriate.
- [ ] Findings have identifiers, types, severities, locations, and evidence.
- [ ] Pre-existing issues are distinguished from new issues and insufficient-data findings.
- [ ] Critical findings have owners, priorities, and remediation plans.
- [ ] False positives, accepted risks, and deferred items are recorded separately with appropriate approval.
- [ ] The old baseline is preserved whenever the milestone or configuration changes.
- [ ] The Quality Gate for new code uses the right reference and does not hide legacy risks.

## Conclusion

A baseline records the quality state at a traceable milestone, helping the team recognize issues that existed before adopting a new policy and measure improvement progress. For a baseline to be trustworthy, you must lock the commit, scope, scanner, profile, metrics, and findings inventory, while verifying input data before publishing. Distinguish baselines from exceptions: a baseline records facts at a point in time, whereas an exception is an accountable decision for a specific risk. When the Quality Gate focuses on new code and legacy findings have owners, priorities, and plans, the team can continuously raise standards without neglecting important pre-existing issues.
