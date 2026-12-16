# Establishing a Baseline and Preventing New Issues

In the **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS** module, teams integrate continuous code quality inspection into commits, pull requests (PRs), and CI using rules, quality profiles, quality gates, and coverage, duplication, and complexity metrics. On a long-lived codebase, enabling every check rule and demanding immediate resolution of all legacy issues can cause pipelines to fail continuously, making the team lose the ability to distinguish new risks from previously accumulated technical debt.

A practical, incremental approach is **establishing a quality baseline**, recording pre-existing issues at a specific revision, and then enforcing policies that prevent new changes from introducing fresh problems into the codebase. The team continues to see and manage old technical debt, while PRs are evaluated on new or modified code according to a published definition.

A baseline is not an indefinite exemption list. It is a measurement reference point with clear provenance, scope, and configuration versions. If a baseline is created arbitrarily, or if source scope is altered, rules disabled, or reports skipped, numbers can look better while real quality fails to improve. Therefore, a baseline must be combined with quality profiles, a New Code definition, a Quality Gate, legacy issue handling workflows, and exception governance.

This lesson explains how to capture the current quality snapshot, select suitable revisions and scopes, classify legacy issues, design a gate for New Code, handle changes touching legacy code, track technical debt trends, and govern controlled baseline updates.

## 1. Why Is a Baseline Needed When Applying Inspection to Legacy Code?

A long-lived repository often contains multiple kinds of issues:
- Bugs or weaknesses present before the team enabled continuous inspection.
- Code smells and hard-to-maintain structures accumulated over years.
- Low coverage in older modules.
- Duplication across independently developed areas.
- High-complexity functions or modules.
- Findings that are untriaged, unowned, or accepted under risk governance.

Applying a Quality Gate across the entire codebase immediately can cause small PRs to be blocked by issues unrelated to their changes. The team would have to clear a massive backlog before being able to use the pipeline to guard new changes.

A baseline divides the objective into two tracks:

1. **Prevent new issues:** current changes must satisfy agreed quality criteria.
2. **Improve existing issues:** legacy technical debt is classified, prioritized, and resolved according to plan.

Both tracks coexist. A baseline neither erases old issues, proves them safe, nor replaces a technical debt reduction plan.

### 1.1. Example of Difficulties Without a Baseline

A payment system has 1,200 open issues, 58% overall coverage, and 11% duplication density. The team begins requiring every PR to bring the whole codebase to 80% coverage and zero critical issues.

A PR simply adding a refund-limit check gets blocked by:
- Old issues in the reporting module.
- Low coverage in a historical package untouched by the PR.
- Duplication in a shared library.
- Newly enabled rules repo-wide lacking a remediation plan for pre-existing findings.

As a result, the team cannot tell whether the PR degraded quality. A baseline allows measuring changes under the New Code policy while keeping Overall figures to manage the legacy backlog.

### 1.2. A Baseline Is Not a Quality Target

A baseline captures state at a point in time. It does not imply that state is good or acceptable forever.

For example:
- Baseline has 1,200 open issues.
- After one quarter, the team fixes 150 issues.
- Current analysis shows 1,050 issues remaining.

These figures show backlog reduction if scope, rules, and counting remain unchanged. If the team simply altered exclusions so 150 issues vanished from reports, that is not genuine improvement.

### 1.3. New Code Gate and Overall Trend Serve Different Roles

| Perspective | Objective | Question |
|---|---|---|
| New Code | Prevent new changes from degrading quality | Does this PR introduce new issues or metric violations? |
| Overall Code | Manage codebase health and technical debt | Where does accumulated debt reside and how is it shrinking? |
| Baseline | Record reference point | What was the initial state at a given revision and config? |
| Remediation plan | Turn technical debt into owned work | Which old issues should be tackled next? |

Do not add New Code and Overall together as two independent sets. New Code is typically a subset of Overall according to the tool's baseline.

## 2. What Is a Baseline and What Must Be Recorded?

A baseline is a reference point used to distinguish existing code or findings from what policy treats as new. A baseline may be anchored to a commit, release, reference branch, analysis snapshot, or mechanism provided by the inspection platform.

A reproducible baseline must record at minimum:

- Project/repository and branch.
- Commit SHA or release tag.
- Analysis timestamp.
- Source scope, module list, and exclusions.
- Scanner and analyzer versions.
- Quality profile and rule parameters.
- Quality Gate configuration.
- New Code definition.
- Recorded metrics and issue list.
- Artifact or analysis ID for traceability.

Without this metadata, teams struggle to explain why results shifted or reconstruct the original state.

### 2.1. Choosing a Reference Point

Common approaches:

| Anchor Method | Meaning | Best Suited For |
|---|---|---|
| Commit SHA | An immutable revision | Initial baseline capture or investigation |
| Release tag | A released state | Tracking improvements across releases |
| Main branch at a commit | Shared anchor for PRs | PR analysis and merge policies |
| Analysis snapshot | Metrics and issues of one analysis run | Saving an auditable initial state |
| Date or time period | Defines New Code by elapsed time | Periodic dashboards, if supported by platform |

For PRs, baselines are usually set via target branch or merge base. For long-term legacy management, teams may use a release or initial snapshot to track debt reduction. Keep these two purposes explicit so an inappropriate baseline is not reused across all reports.

### 2.2. Capturing the Baseline on a Stable Revision

Before capturing:
1. Pick a confirmed commit or release.
2. Check out the exact revision.
3. Verify source scope and module list.
4. Run standardized build/tests and scanner.
5. Wait for analysis completion.
6. Verify required reports and metrics.
7. Save analysis ID and metadata.
8. Export issue inventory or snapshot if supported by the tool.

Do not capture a baseline from a run missing modules, missing coverage reports, or still Pending. An incomplete snapshot becomes a flawed anchor for future comparisons.

### 2.3. Storing the Baseline as an Artifact with Provenance

Conceptual manifest example:

~~~yaml
quality_baseline:
  project: payment-platform
  branch: main
  commit_sha: "7f2a91c"
  release: "2026.04"
  analysis_id: "analysis-1842"
  captured_at: "2026-04-18T09:30:00Z"
  source_scope: "scope-v3"
  exclusions_version: "exclude-v2"
  scanner_version: "pinned-version"
  quality_profile: "java-backend-v5"
  quality_gate: "new-code-gate-v2"
  new_code_definition: "reference-branch-main"
  metrics:
    open_issues: 1200
    overall_coverage: 58.0
    duplication_density: 11.0
~~~

Values are illustrative only. Do not use this manifest as a schema for any specific product. In real systems, store links to underlying reports and raw data rather than just a few summary numbers.

### 2.4. The Baseline Should Remain Immutable During a Comparison Window

If a team shifts the baseline mid-period without recording it, trends lose meaning. Keep the baseline stable during the chosen cycle and change it only for approved reasons, such as moving to a new release baseline or correcting a serious source-scope discrepancy.

Every baseline change should record:
- Old and new reference points.
- Rationale.
- Affected scope.
- Approver.
- Effective date.
- Metrics potentially affected by reclassification.
- Before/after reports explaining differences.

## 3. Distinguishing New Code Baseline from Technical Debt Snapshot

Both are often loosely called "baselines," yet they serve different purposes.

A **New Code baseline** helps the tool determine which code counts as new in a PR, branch, or time window. It may rely on a target branch, previous version, specific analysis, or day count depending on product configuration.

A **Legacy inventory snapshot** captures existing issues and metrics at capture time to manage backlog and track debt remediation progress.

| Attribute | New Code Baseline | Legacy Inventory Snapshot |
|---|---|---|
| Purpose | Classify new code and evaluate PRs | Capture technical debt status |
| Scope | New portion per tool definition | Entire analyzed scope at snapshot |
| Typically changes when | Target branch, release, or New Code config changes | Snapshot taken on schedule or milestone |
| Output | New Code metrics/issues | Issue inventory and Overall metrics |
| Used for | PR gates, branch quality | Backlog, trends, and remediation planning |

Do not use a custom issue-snapshot file to override the scanner's official New Code logic if the product provides built-in baseline tracking. Conversely, do not use a PR diff as a proxy for the full legacy inventory.

## 4. Choosing an Appropriate New Code Definition

Inspection tools may support several ways of defining New Code. The choice depends on development workflow and control objectives.

### 4.1. Compare Against Target Branch

For PRs, comparing the source branch against the target branch is typically appropriate because reviewers want to know if PR changes introduce new problems.

Ensure:
- Target branch is accurate.
- SCM history is deep enough to locate the merge base.
- Scanner receives correct branch/PR metadata.
- PR analysis runs on the current revision.
- Base branch updates are handled per policy.

### 4.2. Compare Against Previous Version

Some platforms support previous version or release milestones. This fits tracking quality of work added since the last release.

Update the milestone after releases per process. If the old milestone is never updated, New Code scope widens endlessly and ceases to reflect the current cycle.

### 4.3. Time Period

Some tools define New Code by a rolling number of days. This suits dashboards or teams shipping continuously.

However, a day-based window can reclassify the exact same commit depending on when analysis runs. For PR gates, a target branch or release baseline is easier to explain when supported.

### 4.4. Do Not Change the Definition Just to Pass the Gate

If New Code coverage is low, shifting the baseline or lengthening the window alters which code gets evaluated. That is a policy change, not a fix for coverage.

Every New Code definition change must:
- Have a technical rationale.
- Be reviewed.
- Record before/after state.
- Be applied consistently.
- Never aim to hide unfavorable findings or metrics from scope.

## 5. Classifying and Managing Existing Issues

After capturing the baseline, the team needs to know what kinds of problems make up the backlog. Do not treat every issue as equal in severity or remediation approach.

### 5.1. Classify by Finding Type

Group by:
- Bug: potentially wrong behavior or defect.
- Vulnerability: security weakness.
- Security hotspot: location needing contextual security review.
- Code smell: structural or maintainability issue.
- Duplication: repeated code blocks.
- Complexity: hard-to-control functions or modules.
- Coverage gap: untested code.
- Reliability/maintainability issue per tool taxonomy.

Names and taxonomies depend on the platform. When aggregating, retain original categories or publish explicit mappings.

### 5.2. Classify by Risk Level

Scanner severity is one signal. Add system context:
- Impact on users or data.
- Exploitability or likelihood of triggering.
- Exposure level.
- Change frequency of the code area.
- Incident history.
- Business criticality.
- Remediation cost and difficulty.

A low-severity code smell in a rarely modified module ranks behind a medium-severity reliability issue inside a frequently edited payment flow.

### 5.3. Classify by Age and Status

The issue inventory should distinguish:
- Open: currently exists and unaddressed.
- Confirmed: verified as a real issue.
- False positive: invalid in the checked context.
- Accepted risk: organization accepts risk under governance.
- Resolved/Fixed: fixed and verified.
- Reopened: recurred or reopened.
- Unknown/Untriaged: not yet evaluated by an accountable owner.

Never use Accepted Risk as a substitute for Fixed. Open issue counts falling due to risk acceptance does not mean risk disappeared.

### 5.4. Assign Owners to the Backlog

Each issue or issue group should carry:
- Module or component.
- Team/owner.
- Priority.
- Ticket or remediation item.
- Due date or review cycle.
- Status.
- Exception rationale if any.

You can assign owners by module rather than per individual issue when backlogs are large, while retaining drill-down to specific findings.

## 6. Setting Up Quality Profile and Quality Gate for New Code

A Quality Profile defines which rules apply and how they behave. A Quality Gate defines conditions for evaluating analysis metrics.

When adopting on legacy code, standardize the rule profile before capturing the baseline. Modifying many rules after capturing the baseline alters the issue inventory due to changing measurement criteria.

### 6.1. Lock the Rule Profile Before Baseline

Workflow:
1. Choose languages and analyzers.
2. Select rules delivering value for the codebase.
3. Define severities and parameters.
4. Trial on representative modules.
5. Review false positives and noise.
6. Lock the profile version.
7. Run full analysis and capture baseline.

If the rule profile changes significantly afterward, re-evaluate the baseline or annotate the rule change. Do not compare before/after issue counts as if the rule set remained static.

### 6.2. Gate for New Code

Conditions may include:
- Zero new bugs or vulnerabilities at policy-defined severity.
- New Code coverage meets threshold.
- New Code duplication stays below limit.
- No new issues from prohibited rule groups.
- Security review completed for new hotspots.
- Required reports generated and analysis completed.

Exact thresholds must reflect measurability, risk, and project baseline. Do not copy identical thresholds across modules with different characteristics.

### 6.3. Retain Overall Metrics to Track Legacy Debt

While PR gates focus on New Code, dashboards continue tracking:
- Overall open issues.
- Overall coverage.
- Overall duplication.
- Complexity hotspots.
- Issue aging.
- Technical debt by module.

If the organization enforces Overall conditions for regulatory or safety compliance, keep them in a dedicated gate. Distinguish New Code policy from whole-codebase policy and explain why.

### 6.4. Example Two-Track Policy

~~~text
PR / New Code gate
- Required build and tests: Passed
- New critical issues: 0
- New Code coverage: >= agreed threshold
- New duplication: <= agreed threshold
- Required analysis inputs: complete
- Analysis revision: current PR head

Legacy remediation tracking
- Open issue inventory: measured every release
- Critical legacy findings: assigned owner and due date
- Overall coverage: trend by module
- Duplication hotspots: prioritized backlog
- Accepted risks: owner, rationale and expiry/review date
~~~

This is a conceptual example. Actual configurations must align with scanner and CI provider capabilities.

## 7. Preventing New Issues in PRs and CI

A baseline only works if the pipeline inspects every necessary change and publishes results against the right revision.

### 7.1. PR Workflow

A common flow:

1. Check out the exact head and target branches.
2. Determine merge base or New Code reference.
3. Build and run required tests.
4. Generate coverage and static analysis reports.
5. Run the scanner with PR metadata.
6. Wait for server analysis completion.
7. Evaluate New Code Quality Gate.
8. Publish check status for the exact commit.
9. Block merge if a required check Failed or lacks results.

Do not equate successful scanner upload with Quality Gate Passed. Read the final analysis result for the exact PR revision.

### 7.2. Ensure Every PR Has a Stable Check

If a workflow is skipped due to path filters or branch filters, required checks may never appear. Configure an aggregator check or proper trigger rules so every PR receives a clear result.

Distinguish statuses:
- Passed: valid data and conditions met.
- Failed: valid data yet quality conditions failed.
- Pending: analysis incomplete.
- Missing: required report or check absent.
- Invalid: malformed report or wrong revision.
- Skipped: job did not run per condition.
- Not applicable: policy basis confirms inapplicability.

Never turn Missing, Skipped, or Pending into Passed.

### 7.3. Coverage Reports Must Match the Exact Commit

Coverage must be generated from tests and class files of the analyzed revision. In multi-job CI, tag artifacts with pipeline run ID and commit SHA. Never pull the branch's "latest" report, which may belong to an earlier commit.

### 7.4. Review Changes to Quality Configuration

A PR might edit:
- Quality profile mappings.
- Scanner properties.
- Source exclusions.
- Coverage exclusions.
- Gate thresholds.
- Baseline references.
- CI workflows.
- Build plugins or analyzer versions.

Such edits alter measurement policy and require separate review. Never allow a code PR to quietly relax a gate or exclude packages from scope.

## 8. Handling PRs That Touch Legacy Code

A New Code policy does not grant blanket immunity to old lines. When a PR edits a legacy area, apply rules that prevent new issues and encourage improvements within change scope.

### 8.1. Fix Issues in Modified Scope

If a developer modifies a legacy function and the scanner detects a new issue in the edited code, address it under New Code policy. Do not cite file age to ignore a new finding.

### 8.2. Do Not Demand Refactoring the Entire File

A large file can contain dozens of legacy issues. If a PR changes one small branch, demanding cleanup of the entire file inflates scope and regression risk.

Apply these principles:
- Require fixing new issues within modified lines.
- When directly touching an old issue, prioritize fixing it if risk and cost are reasonable.
- Avoid expanding into whole-file refactoring unless required for the PR goal.
- Log remaining legacy items in the backlog.

### 8.3. Controlled Boy Scout Rule

Leaving code cleaner than you found it helps when applied proportionally. For example, while updating a fee function, a developer can add tests for the modified branch and extract one confusing condition.

However, do not turn this principle into unbounded refactoring demands. Bound work by:
- Business scope.
- Testability.
- Change risk.
- Review time.
- Clear completion criteria.

### 8.4. Pre-Existing Findings Appearing on Edited Lines

How tools classify issues as New Code depends on baseline and fingerprinting. An old finding can be reclassified if lines move, methods are renamed, or source diffs shift. When this happens:
- Cross-check issue key/fingerprint.
- Inspect finding history.
- Determine if it is genuinely new or a re-detected legacy issue.
- Do not auto-suppress.
- If reclassifying, record rationale and evidence.

### 8.5. Technical Debt PRs Can Cause Sharp Metric Shifts

A major refactoring PR can cause:
- Many legacy issues to close.
- Findings to relocate or change fingerprints.
- Coverage to jump from added tests.
- Duplication to drop.
- Complexity to redistribute.

Reports should separate genuine changes from scope or attribution shifts. Clarify whether issues were fixed, accepted, suppressed, or simply fell out of scope.

## 9. Distinguishing Legacy Issue Resolution, Exceptions, and Exclusions

Not every old finding can be fixed immediately, yet each disposition must be recorded distinctly.

### 9.1. Fixing the Issue

An issue counts as fixed when:
- Code is modified.
- Suitable tests or checks verify behavior.
- The scanner re-analyzes and no longer reports the finding, or marks it resolved.
- No more severe defect is introduced.

Never close tickets merely because a finding temporarily disappeared from an incomplete report.

### 9.2. False Positive

A false positive does not reflect a real problem in the checked context. Requires:
- Documenting technical rationale.
- Naming exact finding and rule.
- Reviewer confirmation.
- Using the platform's supported false-positive/suppression mechanism.
- Re-evaluating if code or rules change.

Never mark an issue false positive merely because fixing it takes time.

### 9.3. Accepted Risk

Accepted risk is risk formally accepted after evaluation. Requires:
- Risk description.
- Rationale for acceptance.
- Authorized owner.
- Mitigating controls.
- Expiry or review date.
- Triggers forcing re-evaluation.

Serious vulnerabilities or safety issues may require dedicated approval workflows.

### 9.4. Exclusion

An exclusion omits files, packages, or scopes from analysis or metrics. It can be valid for generated code, vendor code, or components outside repository ownership.

Exclusions must have:
- Narrow patterns.
- Rationale.
- Owner.
- Review.
- Review date.
- Reflection in versioned source scope.

Never exclude entire modules simply to force coverage or duplication past a threshold.

### 9.5. Time-Bound Waiver or Exception

A waiver is a temporary exception for a condition or finding. Define:
- Specific scope.
- Exempted condition.
- Approver.
- Rationale.
- Expiration date.
- Remediation ticket.
- Dashboard visibility.

Upon expiry, the pipeline or review workflow must return the finding to active status. Never permit ownerless, indefinite waivers.

## 10. Planning Legacy Technical Debt Reduction

A baseline produces an inventory. Turning that inventory into improvement requires prioritizing by risk and capacity.

### 10.1. Prioritize by Risk and Change Frequency

Consider:
- Severity/impact.
- Exposure or triggerability.
- Module criticality.
- Change frequency.
- Defect/incident history.
- Coverage.
- Complexity.
- Duplication.
- Remediation cost.

A module with high-count issues that barely changes may rank below a module with moderate issues edited weekly and prone to defects.

### 10.2. Structure Backlog by Hotspot

Instead of one giant "fix all code smells" ticket, group by:
- Module.
- Business capability.
- Issue category.
- Hotspot or package.
- Root-cause family.
- Remediation wave.

Each ticket needs clear scope and completion criteria. One controlled refactor can resolve an entire group of issues sharing a root cause.

### 10.3. Set Cycle-Based Goals

Example goals:
- Resolve all high-risk legacy vulnerabilities within the cycle.
- Reduce open critical issues per module.
- Raise coverage in selected core business flows.
- Refactor frequently modified complexity hotspots.
- Eliminate duplication in areas prone to inconsistent bug fixes.

Goals should be measurable without incentivizing metric gaming via scope manipulation.

### 10.4. Do Not Track Open Issue Counts Alone

Track:
- Newly introduced issues.
- Fixed issues.
- Closed issues.
- Reopened issues.
- Accepted/suppressed issues.
- Issue aging.
- Debt ratio or remediation effort if supported by the tool.
- Module-level coverage/duplication/complexity metrics.

Open counts dropping because issues were fixed represents real improvement. Open counts dropping because rules or exclusions changed is a measurement shift and must be reported separately.

## 11. Tracking Trends Without Distorting the Baseline

### 11.1. Compare Under Equal Conditions

To compare two snapshots, strive to keep constant:
- Project and branch.
- Source scope.
- Exclusions.
- Scanner/analyzer versions.
- Quality profile.
- Issue status filters.
- Metric definitions.
- Baseline definition.

If anything changes, annotate it and avoid attributing the entire shift to code edits.

### 11.2. Distinguish Stock and Flow

- **Stock:** open issues at snapshot time.
- **Flow:** issues created, processed, or closed during a period.

For example:
- Start of quarter: 1,200 open issues.
- Newly introduced: 35 issues.
- Fixed: 110 issues.
- End of quarter: 1,125 open issues, assuming unchanged classification and scope.

Reports should show both inflow and outflow. Showing only ending stock can conceal that New Code keeps introducing fresh defects.

### 11.3. Measure Debt Remediation Velocity

Track:
- Issues resolved per sprint.
- Share of legacy issues still open.
- Median issue age.
- Share of issues with assigned owners.
- Expired exceptions count.
- Reopen rate.
- Time from detection to remediation.

Never use a single metric to judge individual performance. These metrics support risk management and engineering prioritization.

### 11.4. Annotate Events That Shift Metrics

Record:
- Baseline changes.
- Added or removed modules.
- Analyzer upgrades.
- Quality profile changes.
- Exclusion updates.
- Source mapping fixes.
- Metric formula changes.

Display these annotations on dashboards or release reports so readers understand shifts.

## 12. When Is Rebaselining Necessary?

Rebaselining creates or moves to a new reference point. It is a high-impact action because it alters how New Code is classified and how technical debt is compared.

Rebaselining may be warranted when:
- A project advances to a new release baseline per process.
- Repositories split/merge or module layouts undergo major restructuring.
- Initial source scope was wrong and corrected with approval.
- Scanner/analyzer upgrades make historical metrics non-comparable.
- Main branch or branching strategy changes.
- Initial baseline lacked data or targeted the wrong revision.

### 12.1. Do Not Rebaseline Just to Erase Issues

Never rebaseline simply because:
- The gate is failing.
- New Code coverage is low.
- Many new issues appeared.
- Legacy backlog feels uncomfortable.
- A PR needs to merge urgently.

Those call for fixing code, adding tests, adjusting policy via review, or issuing time-bound exceptions. Rebaselining is not remediation.

### 12.2. Rebaselining Procedure

1. Record current baseline and analysis ID.
2. State the reason for changing.
3. Identify affected projects, branches, modules, and metrics.
4. Verify updated source scope and rule profile.
5. Run full analysis on the selected revision.
6. Compare before/after results.
7. Explain reclassified issues or metrics.
8. Review and approve.
9. Store the new baseline with provenance.
10. Announce effective date and update dashboards.

### 12.3. Preserve Baseline History

Never delete old snapshots. Retaining history supports:
- Auditing past decisions.
- Explaining trends.
- Comparing eras.
- Auditing exceptions.
- Reverting if a new baseline turns out flawed.

## 13. End-to-End Example: Applying a Gate to a Refund Service

A refund service has:
- 420 open legacy issues.
- 61% Overall coverage.
- 8.7% duplication density.
- 12 methods exceeding internal complexity thresholds.

The team selects a main-branch commit as baseline. After verifying modules, reports, and scanner analysis, the team saves issue inventory, metrics, profile version, exclusions, and analysis ID.

The new Quality Gate requires:
- Required builds and tests Passed.
- Zero new critical vulnerabilities.
- New Code coverage meets agreed threshold.
- New duplication within policy limit.
- Complete analysis and reports on the exact commit.

### 13.1. First PR

A PR adds refund-amount cap validation:
- Unit tests cover valid amounts.
- Tests cover disputed transactions.
- New Code coverage reaches 91%.
- Zero new critical issues.
- Quality Gate Passed.

The PR merges even though the service still holds 420 legacy issues and 61% Overall coverage. This confirms the PR meets policy on modified code; old backlog stays visible and tracked.

### 13.2. Second PR Modifies a Legacy Method

A developer edits an old fee-calculation function:
- Scanner detects one new issue in the edited section.
- An older issue in the same method outside edited lines remains.
- New Code Gate Fails due to the new issue.
- Overall issue count barely moves.

The developer fixes the new issue and adds tests for the modified branch. On re-run, New Code Gate Passes. The remaining legacy issue stays in the backlog with an owner and priority.

### 13.3. Remediation Sprint

During an engineering sprint, the team:
- Fixes high-risk issues.
- Adds tests to the refund module.
- Refactors a high-complexity hotspot.
- Consolidates duplication across two services sharing the same fee rule.
- Closes findings once confirmed by analysis.

At sprint end, Overall coverage and issue inventory are compared against the baseline snapshot. The report notes any source-scope or profile adjustments.

## 14. Designing Dashboards for Baseline and Legacy Adoption

Dashboards should visualize both tracks.

### 14.1. New Code Section

Display:
- PR Quality Gate.
- New issues by severity/category.
- New Code coverage.
- New Code duplication.
- Analysis status and commit SHA.
- Associated PR or owner.

Objective: catch and fix problems inside active changes.

### 14.2. Legacy Inventory Section

Display:
- Overall open issues.
- Severity/category breakdown.
- Issue aging.
- Overall coverage.
- Duplication hotspots.
- Complexity hotspots.
- Owned vs. unowned issues.
- Accepted risks and expiring waivers.
- Trend relative to baseline.

Objective: coordinate remediation and govern remaining risk.

### 14.3. Surface Measurement-Method Shifts

Dashboards should separate:
- Improvements from code fixes.
- Shifts from source scope.
- Shifts from rule profiles.
- Shifts from scanner versions.
- Shifts from baseline resets.
- Shifts from issue classifications.

Do not merge these causes into one unannotated trend line.

## 15. Anti-Patterns to Avoid

1. **Treating baseline as permanent exemption:** legacy issues go unmanaged.
2. **Capturing baseline from incomplete analysis:** corrupts reference point.
3. **Shifting baseline to turn a gate green:** conceals new problems.
4. **Silently altering exclusions:** fabricates better metrics.
5. **Tracking New Code only:** neglects overall technical debt.
6. **Tracking Overall only:** lets new PRs steadily inject issues.
7. **Requiring full legacy-file rewrites in every PR:** inflates scope and risk uncontrollably.
8. **Equating Accepted Risk with Fixed:** risk still exists.
9. **Marking hard-to-fix issues as False Positive:** misclassifies defects.
10. **Ownerless or non-expiring waivers:** exceptions linger forever.
11. **Changing Quality Profile post-baseline without annotation:** destroys issue comparability.
12. **Equating scanner upload with gate Passed:** server analysis may still be unfinished.
13. **Using reports from prior commits:** decides against the wrong revision.
14. **Counting only open issues:** obscures inflow and remediation speed.
15. **Applying one coverage threshold across all modules:** ignores baselines and module traits.
16. **Disabling rules to shrink backlogs:** weakens defect detection.
17. **Skipping periodic full analyses:** misses issues or incremental drift.

## 16. Checklist for Establishing a Baseline and Preventing New Issues

Before enabling a New Code Gate, check:

- [ ] Stable commit/release selected as baseline anchor.
- [ ] Baseline records project, branch, commit SHA, and analysis ID.
- [ ] Source scope, module list, and exclusions documented.
- [ ] Scanner/analyzer versions pinned or logged.
- [ ] Quality Profile and rule parameters locked.
- [ ] Quality Gate configuration versioned.
- [ ] Baseline analysis completed with full data.
- [ ] Issue inventory tracks status, severity, category, and owner.
- [ ] New Code definition fits PR/release workflow.
- [ ] PR metadata and SCM history passed accurately.
- [ ] Required build, tests, and reports verified.
- [ ] New Code Gate evaluates only supported metrics with valid data.
- [ ] Missing, Invalid, Pending, and N/A are never treated as Passed.
- [ ] Legacy edits are handled proportionally by scope and risk.
- [ ] Existing issues have backlog entries and remediation owners.
- [ ] Accepted risks and waivers have rationale, owners, and expirations.
- [ ] Exclusions are narrowly scoped and reviewed.
- [ ] Overall metrics remain tracked.
- [ ] Trends annotate baseline, scope, and rule profile changes.
- [ ] Rebaselining requires approval and preserves history.
- [ ] Periodic full analyses verify results.

## Conclusion

Establishing a baseline lets teams apply continuous inspection to long-lived codebases while keeping control over new changes. Baselines must anchor to revision, source scope, exclusions, scanner version, quality profile, and analysis ID for reproducibility. A New Code Gate stops PRs from introducing fresh problems per baseline definition, while Overall metrics and issue inventories track existing technical debt. Legacy issues must be classified, assigned owners, prioritized, and resolved systematically; exceptions need rationale and expiration dates. When modifying legacy code, address new issues within the change and improve adjacent old code proportionally. Rebaseline only for approved measurement or project shifts, never to dodge a failing gate. By tracking New Code and remediation tracks side by side, teams prevent quality erosion while steadily reducing technical debt with evidence.
