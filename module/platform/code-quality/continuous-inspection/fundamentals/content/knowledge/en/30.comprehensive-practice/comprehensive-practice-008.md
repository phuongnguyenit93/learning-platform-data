# Applying a Baseline for Legacy Code and Blocking New Violations

When introducing continuous code quality inspection to a long-lived codebase, teams often encounter an obstacle: the analyzer may report hundreds or thousands of accumulated issues from past years. Enabling a quality gate that blocks all findings immediately could reject almost every new change due to old technical debt. Disabling the gate to keep the pipeline moving lets new issues slip into the main branch.

A practical approach is establishing a baseline for existing issues, then enforcing the quality gate on new code or newly introduced violations. This allows teams to start governing quality immediately without resolving the entire backlog upfront. However, a baseline requires clear scope, timing, data, and governance. Creating baselines arbitrarily or updating them to make findings vanish destroys the ability to tell genuine improvement apart from measurement changes.

This hands-on guide explains how to inventory legacy code, create a traceable baseline, define "new" accurately, configure a gate to block new violations, handle PRs and exceptions, and pay down the legacy backlog on plan. The goal is to protect the quality of every new change while systematically reducing legacy debt.

## 1. Implementation Objectives and Principles

Suppose a system has multiple modules and years of history. Initial analysis reveals:

- Several potential bugs in data processing flows.
- Numerous null-handling and resource-management warnings.
- Several high-complexity methods.
- Duplicated code snippets across modules.
- Low coverage in older areas.
- Several security findings requiring verification.

The team wants to stop future PRs from worsening the situation, yet cannot fix all old issues in one pass.

Implementation objectives:

1. Capture the codebase's initial quality state.
2. Distinguish pre-existing findings from findings introduced after the baseline.
3. Block merges when new changes violate agreed policy.
4. Never use the baseline to exempt new bugs simply because they sit inside an old file.
5. Manage the legacy backlog by severity, age, module, and owner.
6. Preserve history proving whether findings were fixed or recurred.
7. Ensure infrastructure, configuration, or incomplete-analysis errors are never mistaken for a gate pass.

Three principles to uphold:

- **A baseline is a controlled comparison reference**, not a blanket allowlist to ignore future defects.
- **A new-code gate is a guardrail against debt growth**, not a replacement for backlog remediation planning.
- **Every conclusion must tie to commit, analysis scope, analyzer version, and configuration**, so the team can explain why a finding is considered new or legacy.

## 2. Understanding Baselines and Related Concepts

Baselines in code quality inspection can be represented differently across tools. Before configuring, confirm which exact concepts your product uses.

### Source Code Baseline

A source code baseline is the revision chosen as a comparison anchor, typically a commit SHA, release tag, or reference branch. Changes after this anchor define the new-code scope.

For example, a team chooses commit `9f2a...` on `main` as the initial anchor. A PR is compared against the merge base of its target branch and the PR's current commit.

### Finding Baseline

A finding baseline is the set of issues recorded when the policy took effect. Findings in this set are classified as pre-existing prior to enforcing the "block new violations" rule.

The finding set should include issue keys or fingerprints, rule IDs, locations, severities, project/module, detection timestamp, and status. Do not save only a raw total like "640 issues," as totals cannot track issues that move, close, or reopen.

### New Code Definition

The New Code Definition determines which scope counts as new during an analysis run. Depending on the tool, scope can be based on:

- Pull request diff relative to the target branch.
- A reference branch.
- A release version or start date.
- A rolling window of recent days.
- A selected commit or revision.

No single definition fits all systems. Verify which mechanism your tool uses for PRs, branch analyses, and the main branch, and ensure the baseline does not shift unexpectedly.

### Quality Gate

A quality gate is the set of conditions determining whether analysis results meet quality policy. In this model, the gate focuses on new findings and new metrics, such as:

- Zero new severe findings per policy.
- Zero new confirmed severe security vulnerabilities.
- New-code coverage meets threshold.
- New duplication stays within limit.
- Analysis completed with all mandatory data present.

The gate must distinguish a completed analysis failing policy from an inconclusive analysis state.

### A Baseline Is Not Suppression

Suppression excludes or marks a specific finding via a tool mechanism. A baseline is a classification and comparison anchor. Using bulk suppression to make dashboards look clean erases issue history and can hide new defects in the same region.

| Concept | Question Answered | Role |
|---|---|---|
| Baseline revision | Which version are we comparing against? | Source anchor |
| Baseline finding set | Which issues already existed? | Legacy debt anchor |
| New Code Definition | What counts as new? | Change scope |
| Quality profile | Which rules run? | Inspection standard |
| Quality gate | Which conditions must pass? | Merge decision |
| Suppression/exclusion | Which findings or files are excluded from analysis? | Controlled exceptions |

## 3. Inventorying the Codebase Before Creating a Baseline

Do not create a baseline immediately upon installing a scanner without verifying the project and scope. If the first analysis misses modules, lacks binaries, or omits coverage imports, the baseline captures an incomplete picture.

### Preparing the First Analysis

- Choose a stable commit on the main branch.
- Confirm full required Git history is checked out.
- Build the right modules and generate binaries/generated sources if needed by the analyzer.
- Run tests and generate fresh coverage reports.
- Verify source/test paths and exclusions.
- Pin scanner, analyzer, runtime, and plugin versions.
- Select a quality profile matching the language and project.
- Verify upload credentials, project mapping, and server URL.
- Save source SHA, scanner version, profile revision, and analysis timestamp.

### Verifying Analysis Coverage

Read the scanner summary and cross-check against the repository:

- Number of recognized modules.
- Number of analyzed source files.
- Number of skipped files and reasons.
- Number of recognized test files.
- Whether coverage reports were imported.
- Whether analyzers completed cleanly.
- Any warnings for missing SCM metadata, binaries, or dependency graphs.

If the scanner analyzed only part of the source, fix configuration before taking the baseline. A technically successful run that skips modules is not a trustworthy baseline.

## 4. Capturing and Storing a Traceable Baseline

Once analysis scope is verified, run a full analysis on the selected revision. Save a snapshot or export findings as supported by the platform.

Minimum baseline information should include:

| Field | Contents |
|---|---|
| Baseline ID | Snapshot identifier |
| Project/repository | Applicable project |
| Source revision | Selected commit SHA or tag |
| Branch | Analyzed branch |
| Created at | Capture timestamp |
| Analyzer version | Scanner/engine version |
| Quality profile | Profile name and revision |
| Scope | Modules, source paths, exclusions |
| Finding identity | Issue key/fingerprint |
| Rule and severity | Rule ID, severity level |
| Location | File/module and line location |
| Status | Open, confirmed, accepted risk, or equivalent |
| Evidence reference | Analysis ID, report artifact, or internal link |

If the platform does not support full export, save all retrievable metadata and document limitations. Never fabricate a custom snapshot file and treat it as official data if the tool has no reconciliation mechanism.

### Freezing the Initial Anchor

Once approved, the initial baseline should be treated as an immutable historical record. If changes are needed because missing scope or bad mappings are discovered, create a new baseline revision with rationale, approver, and comparison against the old anchor. Never silently overwrite a snapshot.

You can store an illustrative manifest in the repository:

~~~yaml
baseline:
  id: legacy-quality-baseline-2026-12
  project: order-service
  source_revision: 9f2a1c7
  branch: main
  analyzer_version: pinned-version
  quality_profile_revision: profile-r12
  scope:
    source: src/main
    tests: src/test
  created_at: 2026-12-13
  approved_by: quality-owners
~~~

This is a team-managed illustrative structure, not a universal schema across platforms. Record only verified metadata. If the tool offers native baseline IDs or official export formats, prefer those mechanisms.

## 5. Choosing How to Define New Code

This is the most consequential decision because it directly governs which findings the gate blocks.

### PR Diff

For PRs, new-code scope usually relies on changes relative to the target branch. This provides fast pre-merge feedback.

Ensure:

- Target branch is accurate.
- Valid merge base exists.
- Source SHA is the exact PR commit under inspection.
- Scanner receives required PR keys and metadata.
- Git history depth is sufficient.
- Rebases or force pushes trigger re-analysis.

A PR may edit an old file. New findings introduced inside modified code must still be caught per tool semantics. Never assume every finding inside an existing file is a legacy finding.

### Reference Branch Comparison

Some tools compare a feature branch against `main` or a designated branch. Clarify when branches sync and how the tool handles merged commits. If the reference branch advances, classification results can shift even when the source branch is unchanged.

### Version or Time Anchors

Some platforms define new code starting from a release version or date window. This helps track main-branch progress, though measurement periods and anchor updates must be clearly documented.

### Scope Selection Table

| Need | Usually Appropriate Definition | Key Items to Check |
|---|---|---|
| Block violations pre-merge | PR diff | Merge base, PR metadata, changed lines |
| Track long-lived feature branch | Reference branch | Branch synchronization and baseline |
| Track post-release improvement | Version/tag baseline | Tags and release rules |
| Track changes within a period | Date-based period | Time boundaries and timezones |
| Govern entire main branch | Project baseline or New Code Definition | Whether revisions are controlled |

Pick one definition per goal and document it. Never compare numbers between a PR diff and a date-based period as if they shared the same denominator.

## 6. Defining Policy: Block New Violations, Manage Legacy Debt Separately

Once the baseline and new-code scope are clear, define the gate.

An initial policy might include:

- Zero new blocker/critical findings per agreed taxonomy.
- Zero new confirmed severe security vulnerabilities.
- New-code coverage meets project target when valid reports exist.
- New duplication stays within agreed limits.
- Incomplete analyses cannot be treated as passed.
- Legacy backlog is tracked via dedicated dashboards and plans.

Specific conditions must align with analyzer and platform capabilities. Not all tools classify severity identically or support gating on every new metric.

### Avoiding Overly Broad Gates

If the gate blocks every finding across the entire project, the baseline solves nothing. Check whether the gate actually evaluates New Code or Overall Code. Some platforms display both sets while gate conditions check only one.

### Avoiding Overly Weak Gates

If the gate checks only total issue counts, new severe findings can hide behind large legacy totals. Gates need dedicated conditions for new risks while preserving mandatory build/test checks.

## 7. Designing a Quality Gate for New Code

A quality gate should be easy to explain and verifiable. Start with a small set of conditions backed by reliable data.

Illustrative policy example:

| Condition | Example Target | Rationale |
|---|---|---|
| New severe-group findings | 0 | Prevent major risks from entering `main` |
| New confirmed high vulnerabilities | 0 | Protect flows and data |
| Coverage on new code | Minimum 80% | Encourage tests for new logic |
| Duplication on new code | Maximum 3% | Limit logic copy-pasting |
| Analysis completeness | Completed | Reject conclusions lacking data |

The 80% and 3% thresholds are illustrative examples of writing policy. Projects must select thresholds based on language, product type, measurement method, risk level, and current capacity. Never include a metric in a gate before the pipeline can produce stable data for it.

### Separating Analysis Errors from Gate Failures

There are three outcomes:

- **Passed:** scanner and server completed, data is valid, and all gate conditions pass.
- **Failed:** analysis completed, yet one or more quality conditions failed.
- **Incomplete/Unknown:** scanner, upload, or server processing did not finish; data is missing or undetermined.

Incomplete must never count as passed. Under branch protection policy, required checks should block merging until a valid result arrives.

## 8. Applying the Baseline on Main Branch and PRs

A rollout workflow typically has two flows.

### Initial Run on Main

1. Check out the commit selected as the baseline.
2. Run full build and tests.
3. Run the analyzer with the agreed profile.
4. Verify scope and reports.
5. Save finding snapshot and metadata.
6. Approve the baseline.
7. Configure New Code Definition or baseline reference.
8. Enable the quality gate in observation mode if supported.
9. Confirm the dashboard classifies legacy findings properly.

### Each Subsequent PR

1. Check out exact source commit and target branch.
2. Verify merge base and PR metadata.
3. Run build/tests and produce fresh reports.
4. Run the analyzer with the same pinned profile/version.
5. Compare findings against the baseline per tool semantics.
6. Display new findings on the diff.
7. Evaluate the gate for new code.
8. If failed, developer fixes or submits a justified exception request.
9. Post-merge, update main branch analysis status.

### Rebases and Target Updates

When a PR is rebased or the target branch receives new commits, re-run analysis. Older results may no longer reflect the new diff. Never retain a prior commit's gate pass once the source SHA changes.

## 9. Never Exempt New Defects Just Because a File Is Old

This is a common deployment mistake: teams baseline a legacy codebase and then exclude all old files from analysis. That can hide new defects introduced directly inside those files.

Distinguish:

- Files existing before the baseline.
- Unchanged lines of code.
- Lines modified in the PR.
- Findings existing before the baseline.
- New findings arising from changes.

An old file can contain newly added code. An old method can be edited and introduce a new bug. Conversely, a legacy finding might remain inside an edited file without originating from the change. How tools classify these cases varies; inspect documentation and test on representative PRs.

### Policy When Editing Old Files

Apply principles such as:

- New findings in the diff: must be resolved before merge per gate.
- Legacy findings outside the diff: remain in the backlog.
- Legacy findings adjacent to or inside changed regions: review to verify they were not worsened or broadened in impact.
- Fixed findings that reappear: treat as regressions/reopened or link to the prior issue.
- Files removed from scope: require separate rationale and approval.

Never rely solely on file timestamps or file paths to decide whether an issue is legacy or new.

## 10. Managing Legacy Backlog After Enabling the Gate

A baseline does not make the backlog disappear. It simply lets the team manage legacy debt separately while blocking new debt.

Classify the backlog by:

- Severity and risk category.
- Finding age.
- Module/component.
- Owner/team.
- Production exposure.
- Fix cost and risk.
- Relevance to actively changing code paths.
- False positive or accepted risk status.

Use priority tiers:

1. Fix immediately: severe issues or issues likely to impact releases.
2. Fix in current PR: legacy findings sitting in edited code that can be fixed safely.
3. Schedule in sprint: significant issues requiring planning.
4. Time-bound monitoring: intentionally accepted risks.
5. Close with evidence: false positives or no longer applicable.

### Backlog Reduction Targets

For example, a team sets a target to reduce overdue high-severity findings in the payment module from 24 to 12 over four sprints while introducing zero new severe findings. Targets need owners, deadlines, and data sources. Avoid goals based solely on total issue count, which can be gamed via exclusions or status changes.

## 11. Handling False Positives, Accepted Risk, and Gate Exceptions

A large baseline typically contains findings requiring verification. However, never use a baseline to implicitly accept every issue.

### False Positives

Mark false positives only with evidence that the rule does not apply or the analyzer misread the code path. Record rationale, verifier, and issue identity. If the tool supports scoped suppression, use the narrowest scope and confirm suppression does not affect new findings.

### Accepted Risk

A finding may be accepted temporarily due to high fix cost or required architectural changes. Acceptance requires:

- Risk and impact description.
- Code/project scope.
- Authorized approver.
- Mitigations if any.
- Expiration or review date.
- Conditions triggering revocation.

### Gate Exceptions

If a PR must bypass the gate in extraordinary cases, require an audited approval workflow. Never adjust global thresholds to accommodate a single PR. Exceptions must bind to a specific finding or PR, carry an expiration, and be recorded.

Never grant exceptions for severe new findings simply because the initial baseline had many issues. A baseline does not reduce the risk of a new vulnerability.

## 12. Tracking Baseline Changes and Preventing Baseline Drift

Baselines can shift due to project migrations, scanner changes, profile changes, or source scope adjustments. Uncontrolled shifts cause teams to lose comparability over time.

### When Is a New Baseline Revision Warranted?

- A project is split/merged or modules move.
- An analyzer alters how issue identities are generated.
- A profile undergoes major changes requiring backlog re-evaluation.
- The old baseline is found to miss modules or misconfigure scope.
- Main branch or release strategy shifts, invalidating the current anchor.
- Platform migration requires re-mapping issues.

### Process for Changing a Baseline

1. Document rationale and change scope.
2. Snapshot the old baseline or export pre-change data.
3. Run a fresh analysis on a fixed commit.
4. Compare old/new findings, issue identities, and metrics.
5. Classify retained, closed, merged, or newly detected issues.
6. Review with quality owner and project team.
7. Approve the new revision.
8. Record effective date and mapping from the old baseline.
9. Monitor the gate after transition.

Never update a baseline just to lower new finding counts or force a gate pass. If a tool advances anchors automatically over time, document the rule and verify dashboards reflect accurate measurement windows.

## 13. Keeping Analyzers and Configurations Stable

Baseline and gate outcomes depend on rules, analyzers, and scope. If these change, findings can rise or fall even when source stays identical.

Manage:

- Scanner/analyzer versions.
- Quality profile revisions.
- Rule activations and severity mappings.
- Source/test scopes and exclusions.
- Compiler/JDK and build metadata.
- Coverage report formats and paths.
- PR/base branch metadata.
- Baseline ID and New Code Definition.
- Server edition or analysis-affecting features where relevant.

When upgrading analyzers or enabling new rules, run a trial on the same before/after commit. Attribute newly surfaced findings to improved detection capability rather than blaming developers for introducing bugs.

If the tool cannot keep profiles/versions immutable, store snapshots or metadata as supported and document limitations. Never assume two dashboards sharing a profile name have identical profile rules.

## 14. Practice Example: Applying a Baseline to a Legacy Java Service

Suppose `order-service` uses Java and Gradle. Initial analysis on `main` reports:

- 42 high/medium findings.
- 130 low findings.
- 54% overall coverage.
- 7% duplication.
- 18 methods exceeding internal complexity thresholds.

These are hypothetical illustrative figures. The team decides to anchor a baseline at commit `9f2a1c7` and block new violations on PRs.

### Step A: Prepare Baseline

1. Pin Gradle wrapper, JDK, and analyzer plugin.
2. Run tests on commit `9f2a1c7`.
3. Generate a fresh JaCoCo XML report.
4. Run the scanner across all selected modules.
5. Confirm source/test scope and exclusions.
6. Save analysis ID, commit SHA, profile revision, and finding list.
7. Review snapshot with the quality owner.
8. Configure baseline/New Code Definition per platform capability.

### Step B: Define Gate

Trial policy:

- Zero new blocker/critical findings.
- Zero new confirmed high vulnerabilities.
- Minimum 80% coverage on new code.
- Maximum 3% duplication on new code.
- Analysis must complete and required reports must import.

Thresholds 80% and 3% are examples. Teams must inspect how the platform computes coverage/duplication and tune to project traits.

### Step C: Inspect a Compliant PR

PR 245 adds 120 lines of order-status handling logic. The analyzer returns:

| Result | Value | Interpretation |
|---|---:|---|
| Open legacy findings | 172 | Belongs to baseline/backlog |
| New severe findings | 0 | Meets condition |
| New low findings | 1 | Check whether policy blocks or warns |
| New-code coverage | 84% | Meets illustrative target |
| New-code duplication | 1.2% | Meets illustrative target |
| Analysis completeness | Completed | Gate can be evaluated |

If policy blocks only severe findings and metrics pass, the PR clears the gate even though 172 legacy findings remain. The low finding still requires recording and handling under team review rules.

### Step D: Inspect a PR with a New Violation

PR 246 edits a legacy file and adds a null-handling branch. The analyzer detects a new null dereference in the modified code. Although the file existed before the baseline, this finding must be treated as new under the tool's PR diff definition. The gate fails and requires a fix or approved exception.

Verify whether the tool genuinely classifies by changed code rather than file age. If it lacks needed semantics, adjust integration or add supplementary checks. Never infer status from file names alone.

### Step E: Remediate Backlog

The team assigns the 42 high/medium findings to module owners, prioritized by exposure and severity. Low findings are triaged by age and cost. Every sprint, dashboards report fixed counts, accepted risks, false positives, and reopened issues.

After one month, the team confirms the baseline remained an immutable historical anchor; backlog dropped through verified fixes. Never shift the baseline to manufacture artificial reductions.

## 15. Conceptual Pipeline Example

A pipeline can be structured into steps like this:

~~~yaml
jobs:
  quality:
    steps:
      - name: Checkout source and target history
        uses: checkout-action

      - name: Build and test
        run: ./gradlew test jacocoTestReport

      - name: Run analysis
        env:
          ANALYSIS_TOKEN: injected-from-ci-secret-store
        run: ./gradlew qualityScan

      - name: Verify analysis result
        run: ./scripts/verify-analysis-result

      - name: Publish reports
        uses: artifact-upload-action
        with:
          path: |
            build/reports/tests/
            build/reports/jacoco/
            build/reports/analysis/
~~~

This is a structural example, not a drop-in pipeline for every CI provider. Replace actions, tasks, secret references, and checks with real implementations. The scanner must receive proper PR metadata, source/base commits, and baseline per product. Store tokens in a secret store; never commit secrets.

The verify step should check:

- Did the scanner finish?
- Did the server receive the report?
- Do commit SHA and PR key match?
- Are Baseline/New Code Definition accurate?
- Do required reports exist and belong to the current run?
- Has the quality gate reached a terminal result?

Do not treat the upload command's exit code as sole proof that the gate was evaluated. Some scanners upload successfully while the server processes asynchronously.

## 16. Testing Correctness of Baseline and Gate

Before turning on mandatory gates organization-wide, construct test scenarios with expected outcomes.

| Test Case | Expected Outcome |
|---|---|
| Commit with zero code changes and zero new findings | Zero new findings generated |
| PR introducing a reproducible severe defect | Gate fails |
| PR introducing a non-blocking low finding | Gate follows policy; finding still reported |
| PR fixing a legacy finding verified gone by analyzer | Backlog shrinks once status updates |
| PR introducing a new bug inside an old file | Gate flags as new finding if within new-code scope |
| PR modifying an excluded file | Scope change flagged/reviewed; not silently treated as analyzed |
| Scanner missing coverage report | Analysis incomplete or data check fails; do not use 0% as real coverage |
| Token lacks upload permission | Analysis incomplete/failed; gate does not pass |
| Analyzer/profile version changes | Impact check and revision metadata recorded |
| Fixed legacy finding reappears | Marked reopened/regression or linked to prior issue |

### Testing for False Passes

Create a test change containing a violation guaranteed to trigger a rule. Confirm the scanner catches it and the gate blocks it. Then intentionally drop a report or break scanner upload; confirm status does not turn into pass.

### Testing for False Fails

Create a PR modifying unrelated code without introducing findings. Confirm the baseline prevents the legacy backlog from blocking the PR. If the gate fails due to legacy findings, verify the gate is not mistakenly applied to Overall Code.

Enable mandatory branch protection only after confirming both directions: new bugs are blocked and legacy debt does not break unrelated PRs outside policy.

## 17. Phased Rollout Roadmap

### Phase 1: Observation and Data Standardization

- Select representative projects.
- Pin analyzers/profiles and verify scope.
- Run initial baseline.
- Triage findings and assign backlog owners.
- Monitor results without blocking merges while data calibrates.

### Phase 2: Enforce Gate on New Code

- Define New Code Definition for PR/main.
- Enable blocking on new severe findings.
- Add coverage/duplication checks once reports stabilize.
- Pilot with a few repositories or teams.
- Measure false positives, false fails, and pipeline duration.

### Phase 3: Scale and Govern Exceptions

- Standardize profiles/gates per language.
- Use CODEOWNERS or approval workflows for policy changes.
- Establish exception expiry and auditing.
- Ensure runner, scanner, and server capacity.
- Gradually expand branch protection.

### Phase 4: Reduce Legacy Backlog

- Prioritize by risk, age, and exposure.
- Pull backlog targets into sprints.
- Monitor fix lead time and recurrence.
- Re-evaluate false positives and exclusions.
- Create new baseline revisions only with explicit technical justification.

You do not need a zero backlog before blocking new violations. Both tracks run in parallel: gates protect current changes while engineering plans pay down accumulated issues.

## 18. Common Implementation Mistakes

### Taking a Baseline Before Full Scanner Coverage

Consequence: missed findings appear as new issues in later runs, or initial metrics misrepresent the project. Fix by verifying source scope, reports, and analyzer completeness prior to approving the baseline.

### Gate Still Evaluating Overall Code

Consequence: new PRs are blocked by hundreds of old issues. Inspect gate conditions, New Code Definition, and New Code vs. Overall Code dashboards.

### Excluding All Old Files

Consequence: new bugs in existing files go undetected. Use changed-code semantics or equivalent mechanisms, verified by testing a PR that injects a bug into an old file.

### Shifting the Baseline to Lower Issue Counts

Consequence: history is lost and backlog progress cannot be proved. Protect baseline revisions, require approvals, and preserve old snapshots.

### Changing Profile Simultaneously with Baseline

Consequence: impossible to tell whether finding changes came from source, rules, or baseline. Separate changes or run comparisons on the same commit.

### Treating Missing Data as Zero

Consequence: coverage or findings appear artificially clean. Separate missing reports, incomplete analyses, and valid zero results.

### Using Bulk Suppression Instead of Debt Management

Consequence: new findings can be hidden and traceability vanishes. Use suppression only with rationale, narrow scope, and expiration.

### Neglecting Rebases and Branch Metadata

Consequence: PR gates evaluate stale diffs or misclassify findings. Fetch sufficient history and re-run when source/target SHAs change.

## 19. Monitoring Effectiveness After Enabling the Gate

Post-rollout, teams must monitor both new-debt prevention and legacy-debt burndown.

Metrics to track:

| Metric | Question to Answer |
|---|---|
| New issues per PR | How many issues does each change introduce? |
| New critical issues | Are any new severe violations slipping through? |
| Gate pass/fail rate | Is policy well-calibrated or causing excessive false fails? |
| Analysis incomplete rate | Is the pipeline stable with complete data? |
| Backlog count by severity | In which risk tiers is legacy debt shrinking? |
| Backlog age | Are old findings being neglected? |
| Resolved issues | How many findings are fixed and verified? |
| Reopened issues | Are fixes durable? |
| New-code coverage | Is new logic protected by tests? |
| New-code duplication | Are changes introducing repeated blocks? |
| Exception count/age | Are exceptions growing or overdue? |

Examine multi-period trends while holding metric definitions constant. Mark dashboard milestones whenever profiles, baselines, or analyzers change so trends are not misinterpreted.

Never treat gate pass rate as a standalone KPI. High pass rates can reflect strong code, or weak rules, incomplete scope, or improper baseline resets. Verify data quality and run gate validation tests.

## 20. Checklist for Baselining Legacy Code and Blocking New Violations

- [ ] Goal defined: protect new code while managing legacy backlog.
- [ ] Scanner/analyzer versions and quality profile pinned.
- [ ] Full source/test scope, exclusions, and reports verified.
- [ ] Baseline captured on a concrete commit SHA with completed analysis.
- [ ] Finding snapshot includes issue identity, rule, severity, location, and status.
- [ ] Baseline has owner, creation date, approval, and configuration metadata.
- [ ] New Code Definition selected and documented for PR/main branch.
- [ ] Verified how the tool classifies findings inside modified legacy files.
- [ ] Quality gate accurately targets new-code scope.
- [ ] Gate defines explicit conditions for severe findings and new metrics.
- [ ] Incomplete analyses cannot pass.
- [ ] Legacy backlog has dedicated owners, priorities, and remediation targets.
- [ ] False positives, accepted risks, and exceptions have rationale, approvers, and expiries.
- [ ] Baseline revisions are protected and changed only via governed workflow.
- [ ] Tested false pass, false fail, missing report, and PR rebase scenarios.
- [ ] Verified new findings inside old files are still caught.
- [ ] Dashboards track new issues, backlog, resolved, and reopened items.
- [ ] Rollout, rollback, and post-enforcement monitoring plans exist.

Applying a baseline to legacy code and blocking new violations lets teams govern quality change-by-change without solving all technical debt upfront. Success depends on a traceable baseline, an accurate new-code definition, a properly scoped gate, and complete analysis data. When legacy backlogs follow dedicated plans, exceptions expire, and baselines change only via approval, teams prevent quality decay while improving the codebase with evidence.
