# Re-running Analysis to Confirm Post-Fix Results

After fixing a code quality alert, the team must re-run appropriate checks to confirm the issue has been addressed and the change introduced no new problems. Editing code or closing a ticket is not enough to prove the outcome. An alert should only be considered resolved when fresh evidence is tied to the exact code revision, analysis completes under the expected configuration, and results are reviewed in the context of the change.

In continuous inspection workflows across commits, pull requests (PRs), and CI, post-fix verification connects remediation with rules, quality profiles, quality gates, and metrics such as coverage, duplication, and complexity. The team needs to know whether the new analysis truly ran on the commit containing the fix, whether the old alert disappeared or was reclassified, and whether the change introduced new bugs or warnings.

## 1. Why Re-run Analysis After Fixing?

A change may look reasonable when reading a diff yet still fail to address the true cause. For instance, a developer might rename a variable so a warning vanishes while faulty logic stays intact, or fix one conditional branch while accidentally breaking another. Re-analysis tests the modified code against the same criteria and produces traceable evidence.

Re-running checks serves three goals:

- **Confirm the old issue:** the previously triggered rule no longer reports on the fixed code, or the finding's status updated accurately.
- **Detect new issues:** the change introduces no additional bugs, security alerts, duplication, complexity, or other rule violations.
- **Confirm acceptance criteria:** tests, coverage, and the quality gate meet the requirements for the current commit or PR.

These three goals complement one another. A disappearing alert does not prove the entire change is safe. A passing quality gate does not guarantee all business requirements were tested. Combine static analysis results, tests, and code review.

### Brief Example

A rule warns that a method fails to handle empty input. A developer adds a `null` check, but the new branch returns a default value violating the API contract. Re-running the scanner may clear the original alert; only behavioral tests and contract review catch the wrong output. Post-fix verification must examine both findings and behavior.

## 2. Preparing Before Re-running

Before triggering analysis, identify precisely which fix is being checked and which baseline results serve as comparison.

### Lock Down the Code Version

Record the repository, branch, PR, and full commit SHA containing the fix. If the PR was updated or rebased after the prior analysis, use the latest commit intended for review. Branch names or PR numbers alone do not uniquely identify a version because they move over time.

For PR analysis, record both the source commit and the base commit or baseline used to determine new code. If the base commit shifts, diff scope changes and new-code analysis results may differ.

### Record the Initial Finding

Before fixing or re-running, capture details of the finding to verify:

- Finding identifier or issue key supplied by the tool.
- Rule ID, description, and issue type.
- Severity, file path, and line number in the pre-fix version.
- Pre-fix status and analyzed code scope.
- Link to the PR, commit, or CI run that produced the alert.

Line positions can shift after edits. Rule identifiers and issue descriptions help correlate findings, yet you should still re-read the code to confirm it refers to the same problem.

### Check Analysis Configuration

For a meaningful before-and-after comparison, verify that the following did not change unexpectedly:

- Scanner, analyzer, and language plugin versions.
- Quality profile and enabled rules.
- Quality gate and evaluation conditions.
- File scope, exclusion directories, and new-code calculation method.
- Runtime, dependency versions, and build configuration affecting analysis.
- Test and coverage collection configuration.

If configuration had to change, record both old and new versions. Before-and-after results may not be strictly comparable; interpret differences in light of the configuration change.

## 3. Post-Fix Re-Analysis Workflow

A workflow adaptable across many CI platforms includes these steps:

1. **Finalize the fix:** inspect the diff, ensure edits are saved, and confirm no uncommitted or unintended edits remain.
2. **Run fast checks:** run formatters, linters, unit tests, or local checks to catch issues early.
3. **Commit or update the PR:** pin the commit SHA containing the fix and the target base commit.
4. **Re-run analysis:** run the scanner on the exact commit with the defined tool version, rules, and quality profile.
5. **Run tests and collect coverage:** use the identical code revision; save reports and test statuses.
6. **Evaluate the quality gate:** inspect gate status and individual condition details, especially on new code.
7. **Reconcile findings:** determine whether old alerts are fixed, still open, confirmed false positives, or transitioned per workflow.
8. **Review changes and results:** inspect behavior, new warnings, metrics, and linked evidence before closing the finding.

Verification flow diagram:

```mermaid
flowchart TD
    A[Receive finding and save initial evidence] --> B[Fix code and inspect diff]
    B --> C[Run fast checks and tests]
    C --> D{Fast checks pass?}
    D -->|No| E[Investigate errors and adjust fix]
    E --> C
    D -->|Yes| F[Pin commit SHA and configuration]
    F --> G[Re-run quality analysis]
    G --> H[Compare old and new findings]
    H --> I[Check coverage and quality gate]
    I --> J{Evidence meets criteria?}
    J -->|No| K[Analyze cause and continue handling]
    K --> B
    J -->|Yes| L[Review, update status, and store evidence]
```

If a CI job fails before the scanner finishes, never treat that run as evidence the finding is gone. Distinguish pipeline failure, incomplete analysis, and completed analysis with a failing gate.

## 4. Reconciling Old Findings Against New Results

Once analysis finishes, review each previously recorded finding to determine its current status. Status names vary across tools; align terminology within your team workflow.

| Post-analysis status | Meaning | Next action |
|---|---|---|
| Fixed / Resolved | Finding is no longer detected in the analyzed scope and version | Verify the root cause was addressed and relevant tests pass |
| Still Open / Unresolved | Rule still flags the issue or the fix was incomplete | Check the new location, investigate root cause, and continue fixing |
| Reopened / Regression | Finding previously considered handled has reappeared | Locate the commit or change that reintroduced the issue |
| Removed / Out of scope | File, rule, or scope changed so the finding is no longer evaluated the same way | Check the reason and ensure it was not excluded unintentionally |
| Confirmed false positive | Alert does not reflect a real issue in the reviewed context | Record evidence, verifier, and policy-compliant exception |
| Undetermined | Analysis errored, data is missing, or correlation is uncertain | Do not close the finding; gather evidence and re-run as needed |

A finding missing from a report is not guaranteed to be fixed. It may disappear because the file was excluded, the rule was disabled, the quality profile changed, or the analyzer failed to scan the file. Before marking Fixed, confirm analysis scope and configuration still cover the relevant code.

### Correlate by Root Cause, Not Just Line Numbers

After refactoring, a finding may move to another line or receive a new tool identifier. Reviewers should compare:

- Rule content and underlying risk.
- Pre-fix and post-fix code snippets.
- Conditions or paths that previously triggered the issue.
- Tests proving the case is handled.
- Whether new findings with the same root cause appeared elsewhere.

If an old warning disappears while the same logic error persists in another method, closing the original finding does not mean the system-level issue is solved.

## 5. Confirming with Tests and Coverage

Static analysis and testing answer different questions. Scanners find risky code patterns by rule; tests check runtime behavior with concrete inputs. Both are required to confirm a fix.

### Choosing Tests Matching the Finding

Match checks to the issue type:

- **Conditions and branches:** test valid inputs, invalid inputs, boundary values, and previously missed branches.
- **Error handling:** test exceptions, timeouts, missing inputs, unavailable dependencies, and recovery behavior.
- **Null or invalid data:** test empty values, missing fields, malformed formats, and data limits.
- **Duplication:** test all callers sharing the rule so refactoring does not skew behavior.
- **Complexity:** test key paths, condition precedence, and meaningful business combinations.
- **Security or authorization:** test allowed and denied access, cross-user data isolation, and indirect call paths.

Not every finding requires a brand-new test. If reliable tests already cover the behavior, reuse those results—while verifying they truly exercise the finding condition and contain strong assertions.

### Reading Coverage Properly

Coverage measures which code executed during tests according to the tool's instrumentation. Line coverage and branch coverage provide distinct perspectives. After fixing, inspect coverage across modified code and relevant branches.

Rising coverage does not prove a fix is right. Tests can execute new lines without asserting outputs. Conversely, overall coverage may dip slightly due to scope or measured-file changes even when tests for critical behavior improved. Read detailed reports, test cases, and assertions rather than staring at percentages alone.

### Running Tests on the Exact Same Code Version

Tests and static analysis must describe the same state of code. If coverage came from a pre-fix commit while the scanner ran on the new commit, never combine them to claim the fix is verified. Record the commit SHA and CI run for each artifact; if they differ, re-run the missing piece on the right commit.

## 6. Checking Quality Metrics After Fixing

A fix may clear the original finding while shifting structure in ways that affect other metrics. Inspect metrics tied to the modified area.

### Duplication

If the fix extracted shared logic, verify copies of the same rule were consolidated and boundaries fit properly. Falling duplication is generally positive, yet confirm it was not caused by excluding files or merging snippets with different business semantics.

### Complexity

If the fix split methods or altered conditional structure, check cyclomatic complexity, cognitive complexity, and responsibilities of new methods. Lowering one method's score by dumping incomprehensible logic into a helper is rarely an improvement.

### Coverage

Compare line/branch coverage on relevant code and ensure tests assert expected behavior. If tools changed calculation rules or scope, note those changes before comparing numbers.

### Rule Violations and Quality Gate

Check new alerts by severity, issue type, and location. Evaluate the quality gate against its configured criteria. If the gate fails, inspect which condition failed; if the gate passes, still review significant findings and business risks outside rule coverage.

| Metric or outcome | Post-fix question |
|---|---|
| Original finding | Was the root cause addressed or was the alert merely silenced? |
| New findings | Did the fix introduce issues elsewhere? |
| Coverage | Are relevant behaviors and branches verified by assertions? |
| Duplication | Were duplicated rules handled sensibly? |
| Complexity | Is the new flow easier to understand with clearer responsibilities? |
| Quality gate | Which conditions passed or failed on the exact commit? |

## 7. Distinguishing Resolved Fixes from False Positives and Exceptions

Do not use a single status to represent every case where a finding stops being worked on. Distinguish reasons to keep history trustworthy.

### Fixed

Mark fixed when post-fix code no longer exhibits the rule-described problem within analyzed scope, relevant tests pass, and a reviewer checks the evidence. Even if the tool auto-transitions status, verify configuration and the corresponding commit.

### False Positive

A false positive is an alert that does not reflect an actual issue in the specific context. Before confirming, inspect the rule, code snippet, contract, and operational or test evidence. Record the rationale, verifier, and scope. If one rule misfires repeatedly due to shared configuration, review the quality profile or rule—controlling and logging all changes.

### Accepted Risk or Won't Fix

Sometimes a finding is valid yet the team decides not to fix it immediately or accepts the risk by policy. This is not fixed. Document rationale, impact, owner, approver, and review conditions. For serious risks, follow formal approval workflows; an accepted state does not erase the risk.

### Out of Scope

If files were excluded, code moved to another module, or a rule no longer applies, record why and confirm the scope shift was intentional. Never treat a finding as Fixed merely because the scanner stopped seeing the file.

## 8. Causes of Unreliable Re-Analysis

Several operational issues can prevent post-fix results from accurately reflecting recent edits:

- **Analyzing the wrong commit:** scanner or test jobs pulled the branch tip instead of the pinned commit.
- **Silent configuration drift:** profiles, rules, gates, or exclusion flags changed since the prior run.
- **Stale caches:** reused analysis data or artifacts do not match the new commit.
- **Incomplete analysis:** job was canceled, timed out, or errored before generating final reports.
- **Mismatched artifacts:** coverage and scanner reports came from different commits or incompatible runs.
- **Excluded files:** warnings vanished due to scan-scope edits rather than an actual fix.
- **Assertionless tests:** tests executed code without verifying expected results or side effects.
- **Baseline mismatch:** target base branch or new-code definition shifted, skewing before/after comparisons.

When suspecting stale caches or artifacts, inspect metadata and logs. Run a clean analysis or clear caches per tool guidance only when evidence shows cache corruption; avoid arbitrary environment tweaks that harm reproducibility.

## 9. Tying Post-Fix Results to Commits and CI Runs

Each verification pass should record which finding was addressed, what evidence confirms it, and which code version produced the result. Store this in the finding tracker, PR, ticket, or CI manifest.

Minimum recommended details:

- Repository and fix commit SHA.
- Related PR or ticket.
- Finding ID, rule ID, and pre-fix status.
- CI run ID and re-analysis timestamp.
- Scanner, analyzer, quality profile, and quality gate versions.
- Test, coverage, and related artifact results.
- Post-analysis finding status and rationale if not Fixed.
- Reviewer or exception approver when applicable.

Illustrative manifest example:

```json
{
  "repository": "order-service",
  "pull_request": 247,
  "commit_sha": "a18c42f9d2e765b104567890abcdef0123456789",
  "ci_run_id": "quality-9182",
  "analysis": {
    "scanner_version": "5.4.0",
    "quality_profile_revision": "profile-v8",
    "quality_gate_revision": "gate-v3",
    "status": "completed"
  },
  "finding": {
    "id": "ISSUE-731",
    "rule_id": "example-null-check",
    "before": "open",
    "after": "fixed"
  },
  "tests": {
    "status": "passed",
    "coverage_report": "artifacts/coverage.xml"
  }
}
```

Values above are illustrative. In practice, use system-generated SHAs, IDs, versions, and artifact paths. Never record `fixed` if analysis did not complete or the finding vanished solely due to scope changes.

## 10. Handling Findings That Persist After Fixing

If re-running still reports the finding, do not close the ticket or repeat the same edit blindly. Instead:

1. Confirm the scanner analyzed the right new commit and file.
2. Re-read the rule description and current finding location.
3. Compare with pre-fix code to see what actually changed.
4. Check whether the fix addressed the root cause or only one symptom.
5. Check whether tests cover the trigger condition with accurate assertions.
6. Inspect rule configuration, profiles, and tool detection limits.
7. If the finding is valid, revise the fix; if it is a false positive, prepare evidence and follow the exception workflow.
8. Re-run tests and analysis after the follow-up fix.

If a finding reappears after previously being confirmed Fixed, pinpoint which commit reintroduced it. Use PR history, commits, and finding timelines to trace the regression source. The fix should include regression tests to prevent recurrence.

## 11. Post-Fix Verification Checklist

- [ ] Initial finding, rule ID, severity, and pre-fix location were recorded.
- [ ] Fix is saved under an explicit commit SHA.
- [ ] Base commit, baseline, and analysis scope are identified.
- [ ] Scanner, analyzer, quality profile, and quality gate match expected versions.
- [ ] Analysis completed successfully on the exact commit.
- [ ] Old findings are reconciled by root cause and status, not merely absence from reports.
- [ ] Relevant tests pass with assertions for expected behavior.
- [ ] Coverage is reviewed across relevant code and branches.
- [ ] Duplication, complexity, and new findings have been checked where applicable.
- [ ] Quality gate is evaluated against actual conditions.
- [ ] False positives, accepted risks, or scope changes have rationale and accountable owners.
- [ ] Results, artifacts, and review decisions are linked to the CI run and commit SHA.

Re-running analysis after a fix is an evidence-verification step that tells the team whether a finding was genuinely resolved and whether changes introduced new risks. Pairing the exact commit, stable configuration, meaningful tests, quality gate outcomes, and human review allows teams to close findings reliably and continuously improve code quality across every commit and pull request.
