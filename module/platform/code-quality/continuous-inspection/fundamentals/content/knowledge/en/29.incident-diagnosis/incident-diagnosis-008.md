# Old Findings Reappearing After Rename, Refactor, or Identifier Change

A finding that was fixed and closed can reappear in the next continuous inspection run. This does not always mean the old bug returned. The finding may be re-identified by the scanner because a file was renamed, code was moved, structural refactoring altered its fingerprint, a rule or analyzer was upgraded, project/module identifiers changed, or issue statuses were not synchronized across branches.

Conversely, a finding appearing at a new location can also be a genuine recurrence: the same logic flaw rewritten elsewhere, a fix reverted, a branch missing the fix, or a refactor accidentally restoring an unsafe code path. Therefore, do not rely solely on issue key, file path, or line number to conclude whether a finding is old or new.

Accurate diagnosis combines finding identity, rule, code context, commit history, lifecycle state, and before/after analysis evidence. The goal is to establish the relationship between the current finding and the historical finding, preserve the audit trail, and choose the right action: confirm resolved, reopen, link as duplicate, record recurrence, or create a new finding.

## 1. Understanding Cases Where Findings Reappear

Before investigating, align on definitions. The same warning seen on a dashboard can belong to several distinct scenarios.

| Case | Meaning | Example |
| --- | --- | --- |
| Reopened finding | Old finding reopened because the underlying issue still exists or the fix is no longer effective. | An issue was marked resolved, yet a new scan confirms the same code path still violates the rule. |
| Recurrence/regression | Issue was genuinely fixed, then returned due to a new change. | A subsequent commit reverted the fix or reintroduced the buggy snippet. |
| Duplicate finding | Two scanner records describe the same logical problem or same root cause. | One issue appears across two branches or two mirror projects. |
| New finding | A distinct new issue, even if sharing the same rule and warning type as an old issue. | Another method added the same null-handling flaw. |
| Re-identified finding | Scanner failed to link the old identity due to rename/refactor/migration and minted a new key for what may be the old issue. | A file moved directories and path-based fingerprinting changed. |
| Stale finding | Old record no longer reflects current source state. | Dashboard still holds issues from a deleted branch or old analysis. |
| False reopen | Issue reopened due to faulty mapping, merge, rule, or data state while code is actually fixed. | An old issue was matched to a different finding after a rule key change. |

These concepts are not always built-in scanner states. They are triage classifications helping teams act consistently.

### 1.1. Distinguishing "Same Finding" from "Same Problem Type"

Two findings with the same rule ID are not necessarily the same finding. They may live in different methods, files, or data paths. Conversely, an old finding may change file path, line numbers, and issue key after refactoring while still representing the same logical defect.

Distinguish:

- **Issue type:** category such as bug, vulnerability, or code smell.
- **Rule identity:** rule/analyzer producing the finding.
- **Finding identity:** identity of one specific instance in source code.
- **Root cause:** deeper technical cause that can generate multiple findings.
- **Lifecycle identity:** state sequence and history of a finding over time.

Do not merge every finding sharing a rule into one issue. Nor should you treat every differing issue key as a brand-new problem.

## 2. Changes That Break Historical Finding Links

Finding tracking depends on how the scanner computes fingerprints, identifies components, maps sources, and persists states. A change at any layer can make an old issue register as a different record.

### 2.1. Renaming Files or Moving Directories

Some tools incorporate path or component identity into the finding key. When a file is renamed or moved:

- The path in the new finding differs from the old path.
- The scanner may no longer find the old file.
- Issue tracking may generate a new key.
- The dashboard may show a new issue even though code context barely changed.

Example:

~~~text
Before:
src/main/java/com/acme/legacy/PaymentUtil.java

After:
src/main/java/com/acme/payment/PaymentCalculator.java
~~~

If the offending method and snippet moved mostly intact, check rename history and diffs before classifying it as a new finding.

### 2.2. Refactoring Methods, Classes, or Packages

Refactoring can:

- Rename symbols.
- Split one method into smaller methods.
- Merge multiple methods into an abstraction.
- Move logic to another class/service.
- Change packages or namespaces.
- Swap APIs or wrappers around a call.

Fingerprints based on location, symbols, or code fragments may shift. An old issue might move to a new location or split into multiple findings. Alternatively, an old finding might truly be eliminated while a new finding arises from new logic.

### 2.3. Changing Project/Module/Branch Identifiers

The following changes can sever issue history links:

- Project key renamed.
- Repository transferred to another organization.
- Module ID or build coordinates changed.
- Branch renamed or reference branch changed.
- Project split or merged.
- Scanner server migrated.
- Issue database or project binding restored from snapshot.

When identifiers change, check old/new mappings and history migration policies. Never assume two similarly named projects are the same project.

### 2.4. Changing Rules, Profiles, or Analyzers

Findings can reappear because:

- Rule key changed after an upgrade.
- An old rule was split into multiple rules.
- Multiple rules were merged.
- Parameters or severity changed.
- Analyzer added new framework models or sources/sinks.
- Fingerprint calculation changed.
- A new profile re-enabled a previously disabled rule.

If a rule key changed, compare rule descriptions, semantics, parameters, and mapping versions. Identical display names are not enough to prove two rules are equivalent.

### 2.5. Changing Baseline or Lifecycle

A finding can be treated as new when:

- New-code baseline shifted.
- Reference branch changed.
- Issue history was reset.
- Branch analysis lacked prior data.
- Findings were merged from another branch with different statuses.
- Scanner failed to receive prior resolved statuses.

Before inspecting code, check baseline, branch mapping, and analysis history.

## 3. How Scanners Identify Findings

No single fingerprinting algorithm applies to all scanners. However, systems usually combine multiple signals to track issues across analyses.

Signals may include:

- Project/component key.
- Rule key and analyzer version.
- File path or source component.
- Symbol/method/class.
- Line numbers or code regions.
- Code fragment or fingerprint.
- Data-flow/source-sink path for certain security findings.
- SCM metadata and commit history.
- Server-assigned issue key.

### 3.1. Line Numbers Are Not Stable Identities

Adding an import or comment at the top of a file shifts every line number below it. Relying purely on file path and line number makes the same finding look different. Similarly, two distinct issues can land on the same line after code is merged.

Line numbers help navigate to current source, but should never be sole proof of identity.

### 3.2. Fingerprints Can Change

A fingerprint is typically a value derived from finding attributes. It helps scanners recognize issues across scans, yet is not always resilient across major refactors or rule semantics changes.

If a fingerprint changes, examine:

- Did the fingerprint algorithm or version change?
- Did the rule key change?
- Did the source component change?
- Was the code fragment moved or transformed?
- Does the finding share the same data-flow or logic condition?

Do not invent replacement fingerprints by concatenating file and line without understanding the tool's semantics.

### 3.3. Server Issue Keys and Finding Fingerprints Are Distinct

An issue key may be a server-side database record identifier. A fingerprint may be a matching signal used to correlate findings between analyses. These two concepts are related but not identical.

When the server generates a new issue key, that does not prove the source has a new defect. When an old issue key persists, that does not prove the finding remains unfixed. Read the source and lifecycle evidence.

## 4. Investigation Process for Reappearing Findings

Use a standardized workflow to avoid mis-closing, mis-suppressing, or creating duplicates.

~~~text
Finding reappears
        |
        v
Verify current analysis
        |
        v
Cross-check project / branch / revision
        |
        v
Compare rule and analyzer versions
        |
        v
Trace file rename / refactor / commits
        |
        v
Compare code context and root cause
        |
        v
Classify:
reopen / recurrence / duplicate / new / stale / false reopen
        |
        v
Update lifecycle and link evidence
        |
        v
Rescan and verify final status
~~~

### Step 1: Verify Current Analysis

Check:

- Did analysis complete?
- Are project key, branch, and commit SHA accurate?
- Did source scope or exclusions change?
- Which scanner/analyzer/profile versions ran?
- Does the finding belong to the latest analysis?
- Is the dashboard showing stale data?

Never investigate from an issue list whose revision has not been verified.

### Step 2: Capture Old and New Finding Records

Save these fields:

- Issue key/finding ID.
- Project/component key.
- Rule key and rule description.
- Severity/type/status.
- File path, symbol, and line range.
- Fingerprint if provided by the scanner.
- First seen, last seen, and resolved dates.
- Analysis ID and commit SHA.
- Link to original reports.

Preserve before/after snapshots for comparison. Do not rely solely on screenshots of the current state.

### Step 3: Cross-Check Project, Branch, and Revision

Verify whether both findings share the same repository lineage. If the project was split/merged or branches renamed, locate change records or migration mappings. Check commit ancestry to see whether the old fix exists in the current branch.

### Step 4: Compare Rule Semantics

Inspect rule keys, descriptions, parameters, severities, and analyzer versions. If rules changed, determine old/new mappings. A new rule may detect an extra case the old rule did not check.

### Step 5: Trace Files and Symbols

Use SCM history to inspect:

- Was the file renamed or moved?
- Was the method/class renamed?
- Was the code block moved to another file?
- Was old logic split or merged?
- Which commit made the change?

Git rename detection is similarity-heuristic; verify results with diffs and file content, especially when files are split or merged.

### Step 6: Compare Semantics and Root Cause

Ask:

- Does the same fault condition still exist?
- Are the source/sink or data flows identical?
- Did the earlier fix truly remove the cause?
- Did new code recreate the same behavior elsewhere?
- Does the new finding share the same root cause yet represent an independent instance?

### Step 7: Choose Classification and Update Lifecycle

Select reopened, recurrence, duplicate, new, or stale only after gathering evidence. Record reasoning, triager, and links to historical issues.

### Step 8: Verify with a New Analysis

After fixing or adjusting mappings, run analysis on the right revision. Check issue status, source scope, and gate result. A closed ticket does not replace scanner verification confirming the finding is resolved.

## 5. Distinguishing Reopen, Recurrence, Duplicate, and New Finding

This is the most critical triage decision. The table below is a guide, not a replacement for scanner-specific lifecycle rules.

| Check | Reopen | Recurrence | Duplicate | New finding |
| --- | --- | --- | --- | --- |
| Was old finding resolved? | Possibly | Yes | Possibly | Unrelated |
| Does corresponding code issue still exist? | Yes, fix did not truly remove issue or status was wrong | Issue disappeared then returned | Same issue already has another record | New independent issue |
| Was there a change creating the issue? | Possibly due to scan/status correction | Usually a new commit, revert, or refactor | Not necessarily | New change |
| Location | Same or shifted | Same or different | Usually overlaps/semantically equivalent | Independent location/instance |
| Action | Reopen old issue, preserve history | Link to original issue as recurrence/regression per policy | Merge or link duplicate, keep canonical issue | Create new issue |

### 5.1. When to Reopen

Reopen is appropriate when:

- Old finding was marked resolved yet corresponding code remains unfixed.
- Earlier fix only masked the symptom while root cause remained.
- Earlier analysis lacked full scope and the issue closed erroneously.
- Current finding clearly maps to the exact same instance and lifecycle.

Reopening preserves history and issue age. Do not open a new issue solely because line numbers or paths changed if the exact same instance is confirmed.

### 5.2. When to Record Recurrence/Regression

Recurrence applies when an issue was genuinely fixed and confirmed resolved, and a later change reintroduced the problem. Examples:

- A commit reverted the fix.
- A refactor reintroduced unsafe logic.
- Another implementation recreated the same flaw.
- Merging a branch without the fix onto a fixed branch.

Link the new finding to the original finding for regression root-cause analysis. Do not erase the earlier resolved state.

### 5.3. When to Mark Duplicate

Duplicate applies when two records represent the exact same instance or single issue needing one remediation stream. Designate a canonical issue, retain links, and preserve evidence from the secondary record.

If multiple independent instances across different methods share a root cause, do not automatically collapse them as duplicates. You may create a parent/root-cause ticket while keeping each finding as a child issue.

### 5.4. When to Create a New Finding

Create a new finding when:

- Code location and behavior are independent.
- Root cause differs.
- Same rule yet distinct instance.
- Old finding stayed fixed and the current issue stems from a separate new change.
- Mapping fails to prove shared identity and evidence indicates a distinct issue.

Never force a new finding into an old issue just to keep backlog counts down.

## 6. Using Git History to Trace Renames and Refactors

Source control provides evidence of file/symbol relationships across commits.

### 6.1. Checking File Renames or Moves

Common Git commands:

~~~bash
git log --follow -- path/to/current/File.java
git log --find-renames --summary -- path/to/current/File.java
git diff --find-renames <old-revision> <new-revision> -- path/
~~~

These commands help trace history and rename candidates. Git does not store explicit rename events; it infers them via similarity. When files are both renamed and heavily refactored, inspect parent commits, trees, and contents manually.

### 6.2. Checking Symbol and Code Movement

If a method moved between files:

- Compare method signature and body.
- Inspect the commit containing the move/refactor.
- Find call sites and data flow.
- Check for semantic changes in that commit.
- Verify whether the old finding still applies to the new code.

Do not rely solely on matching method names. Two methods with the same name may handle different data and access controls.

### 6.3. Using Blame Properly

SCM blame helps locate the last commit touching each line, but does not fully identify who caused the root problem. Lines can be copied, moved, or edited by multiple people. Blame also shifts after renames/refactors.

Use blame as a starting point for investigation, not for automated individual attribution.

## 7. Checking Rule and Analyzer Migrations

When the scanner upgrades, old findings can be regenerated because semantics or identifiers changed.

### 7.1. Mapping Old and New Rules

A mapping should record:

- Old rule key and tool version.
- New rule key and tool version.
- Rule description and intent.
- Before/after parameters.
- Severity mapping.
- Supported languages/frameworks.
- Mapping status: exact, partial, approximate, or no equivalent.
- Fixture/conformance evidence.

Do not treat a new rule with the same name as equivalent if detection logic differs.

### 7.2. Comparing on the Same Revision

Where possible, run the old and new analyzers on the same commit with identical source scope. Classify:

- Findings appearing in both.
- Findings appearing only in the old analyzer.
- Findings appearing only in the new analyzer.
- Corresponding findings with different rule/severity/location.
- Metrics changing due to formulas or denominators.

This separates scanner upgrade impact from source code changes.

### 7.3. Never Erase History When Changing Rules

Keep links between old and new findings when equivalence evidence exists. If uncertain, record a migration relation with confidence level and flag for review. Never assume issue history carries over automatically across all upgrades.

## 8. Checking Project, Module, and Branch Identities

When changing project keys or splitting/merging repositories, establish clear lineage.

### 8.1. Project Rename

If only the display name changes while the key stays fixed, issue identity may remain intact. If the project key changes, the server may treat it as a brand-new project. Check the tool's official rename/migration mechanism and preserve old-key/new-key mappings.

### 8.2. Repository Split or Merge

When splitting one repository into multiple repositories:

- Determine which findings follow which modules/files.
- Record old project key and new project keys.
- Preserve commit ancestry if history is retained.
- Avoid copying one issue into multiple projects without marking relationships.

When merging multiple repositories, avoid collapsing issues merely because paths collide. Verify project lineage and component identity.

### 8.3. Branches and Pull Requests

Findings on a feature branch may differ in status from the main branch. When a branch is rebased or merged:

- Confirm base and head commits.
- Check whether the finding already exists on the target branch.
- Distinguish findings introduced by the PR from pre-existing findings.
- Check reference branch and new-code definition.
- Never close a project-wide issue just because a PR branch stops displaying the finding.

Branch analysis and main analysis may follow different lifecycles. Know which data source is authoritative for final state.

## 9. Root Cause and Multiple Related Findings

One root cause can spawn multiple findings. For instance, an API wrapper missing access checks may be called from multiple endpoints.

### 9.1. Finding Instances and Root-Cause Issues

Maintain two levels:

- Finding instance: exact location and condition detected by the scanner.
- Root-cause issue: shared cause needing a single fix or architectural decision.

A root-cause ticket can link multiple finding instances. Once the root cause is fixed, rescan all linked instances to verify.

### 9.2. Avoid Over-Grouping

Do not group every finding of the same rule into a single root cause. For example, multiple null dereferences may stem from unrelated APIs and invariants. Require evidence of a shared cause before grouping.

### 9.3. Avoid Artificial Splitting

Conversely, a single finding recreated on shifted lines by refactoring should not spawn multiple independent tickets when only one fix is needed. Use canonical issues and relations to keep metrics clean.

## 10. Data and Historical Linking Model

A useful data model retains original identity, canonical relations, and state over time.

Illustrative example:

~~~yaml
finding:
  canonical_id: FIND-CANON-2048
  source:
    tool: static-analyzer
    tool_version: 5.4
    project_key: billing-service
    native_issue_key: ISSUE-7781
    rule_key: SEC-INPUT-17
    fingerprint: "native-fingerprint-value"
  location:
    path: src/main/java/com/acme/payment/PaymentHandler.java
    symbol: PaymentHandler.submit
    line: 84
  revision:
    first_seen: abc123
    last_seen: def456
  lifecycle:
    status: reopened
    first_detected_at: 2026-10-01
    resolved_at: 2026-10-18
    reopened_at: 2026-12-12
  relations:
    previous_finding: FIND-CANON-1902
    relation_type: reidentified-after-refactor
    confidence: high
    evidence:
      - git-rename-diff-882
      - analysis-2026-12-12
~~~

This is a conceptual schema, not a mandatory scanner format. Do not fabricate fingerprints or native issue keys. Source values must come from reports/tools; canonical IDs and relations are managed by the issue workflow.

### 10.1. Retaining State History

Store more than just the current status. Record events:

- Created.
- Confirmed.
- Assigned.
- Resolved.
- Reopened.
- Marked duplicate.
- Accepted risk.
- Suppressed.
- Superseded.

Each event carries actor, timestamp, reason, and evidence reference. History shows when an issue closed and why it returned.

### 10.2. Recording Link Confidence

When a new finding is matched to an old finding after refactoring, record a confidence level:

- High: identical code context/logic, clear rename history, and equivalent rule semantics.
- Medium: likely shared root cause, yet code changed significantly.
- Low: matching rule or similar path only, insufficient evidence.

Confidence prioritizes review rather than replacing triage judgment. For critical security findings, require confirmation by a qualified reviewer.

## 11. Handling Findings After Classification

### 11.1. Reopen

- Keep the canonical finding ID if supported by scanner/workflow.
- Update status and reopen reason.
- Record analysis/revision proving the issue remains.
- Assign current owner and priority.
- Preserve the earlier resolved event.

### 11.2. Recurrence

- Create or keep the new finding instance per lifecycle policy.
- Link to the original finding.
- Record the regressing commit or revert.
- Identify why prior tests/reviews did not prevent regression.
- Add tests or controls to prevent repeat regressions.

### 11.3. Duplicate

- Select the canonical issue.
- Link duplicates to the canonical record.
- Retain source issue keys and evidence.
- Do not delete original records if needed for auditing.
- Check related branches/projects.

### 11.4. New Finding

- Create a separate record.
- Record source rule, location, revision, and evidence.
- Classify severity/priority.
- Assign an appropriate owner.
- Do not attach to an old issue merely due to matching rule.

### 11.5. False Reopen or Stale

- Check project/branch/analysis identity.
- Verify rule mapping and lifecycle sync.
- Restore appropriate status per workflow.
- Record clear reasoning and verifier.
- Never suppress a genuine finding just to clean the dashboard.

## 12. Diagnostic Examples

### Scenario A: File Renamed, Finding Gets a New Issue Key

Before:

~~~text
PaymentUtil.java, line 120
Rule: SEC-INPUT-17
Issue: ISSUE-100
Status: Resolved
~~~

After:

~~~text
PaymentHandler.java, line 84
Rule: SEC-INPUT-17
Issue: ISSUE-908
Status: Open
~~~

Investigation:

1. Git history confirms the file was renamed.
2. Diff shows method submit moved mostly unchanged.
3. Rule and analyzer version did not change.
4. Code path has the same input and sink.
5. New analysis confirms the same condition still exists.

Conclusion: likely a re-identified/reopened finding. Link ISSUE-908 to ISSUE-100 and retain history. Do not treat a new issue key as proof of a brand-new bug.

### Scenario B: Refactor Removed Old Bug, New Bug Appears in New Method

Before:

~~~text
LegacyParser.parse()
Rule: BUG-NULL-04
Status: Resolved
~~~

After refactor:

~~~text
RequestMapper.map()
Rule: BUG-NULL-04
Status: Open
~~~

Investigation shows the old code was removed, yet the new method has an independent null-handling branch. This is likely a new finding, despite sharing the rule. If both originate from an undefined invariant, link them under a root-cause ticket while preserving two instances.

### Scenario C: New Analyzer Produces Additional Findings

After upgrading the analyzer, a security rule adds models for an internal framework. Multiple findings appear on the same old commit.

Investigation:

- Compare tool versions and rule mappings.
- Run old/new analyzers on the same revision.
- Check positive/negative fixtures.
- Verify findings are real in code.
- Record a change record and annotate trend inflection points.

If findings are real, create/track issues per active policy. Do not label everything a regression introduced by recent developers.

### Scenario D: Finding Disappears on PR Yet Remains on Main

Investigation:

- Did PR analysis use the right base branch?
- Has the fix merged to main?
- Did main analysis run after merge?
- Was the branch rebased or force-pushed?
- Are finding statuses synced from PR to main?

Never close a project-wide issue solely because the PR check stops displaying it. Require analysis results on the authoritative branch.

## 13. Preventing Findings from Reappearing

Good diagnosis resolves the current incident. Prevention improves identity tracking, tests, migrations, and lifecycle workflows.

### 13.1. Preserving SCM History

When changing repositories or projects:

- Retain commit history where possible.
- Use rename/move rather than deleting and recreating files.
- Document old/new path and old/new project mappings.
- Save commit SHA and analysis metadata before migration.
- Check official project rename or issue migration tooling.

Not every scanner uses SCM history to match issues, yet history remains vital investigative evidence.

### 13.2. Using Canonical Finding Relations

If the organization runs multiple scanners/projects/branches, maintain a relation registry with:

- Canonical finding ID.
- Native issue keys by tool/project.
- Rule mapping.
- Source location history.
- Commit/revision lineage.
- Relation type and confidence.
- Lifecycle events.

Registries require owners and update rules. Do not build a complex deduplication layer if a single scanner's native tracking suffices.

### 13.3. Guarding Fixes with Tests

When findings recur due to regressions, add tests targeting the violated behavior or invariant:

- Unit tests for local logic.
- Integration tests for data paths or APIs.
- Security regression tests for sources/sinks.
- Contract tests for interface bugs.
- Boundary and exception-path tests.

Tests must verify behavior, not merely execute lines to boost coverage.

### 13.4. Verifying Finding Lifecycles After Migration

Before changing project keys, scanners, or rule profiles:

1. Export a snapshot of current findings.
2. Save analysis ID, revision, and issue states.
3. Build rule/project/path mappings.
4. Dry-run on the same revision.
5. Compare issue identities and statuses.
6. Handle unmatched findings.
7. Approve migration mappings and record the effective date.

## 14. Metrics for Tracking Finding Recurrence and Tracking Quality

Do not track total reopened findings alone. Classify by cause and denominator.

| Metric | Suggested definition | Purpose |
| --- | --- | --- |
| Reopen rate | Reopened findings / resolved findings in period | Track verification quality and fix durability. |
| Recurrence rate | Findings recurring via new changes / tracked resolved findings | Detect regressions. |
| Duplicate rate | Duplicate findings / total triaged findings | Evaluate tracking/deduplication. |
| Re-identification rate | Findings with new keys linked to history / newly triaged findings | Measure rename/refactor/migration impact. |
| Unmatched rate | Unlinked new findings / findings needing correlation | Identify tracking gaps. |
| Reopen confirmation time | Time from reopen to verification | Measure triage speed. |
| Fix verification rate | Resolved findings with confirmatory scan / findings marked resolved | Measure lifecycle completeness. |

View metrics at project/module/rule level over time. Never use reopen rate to rank developers. High rates may stem from missing tests, weak issue tracking, scanner upgrades, or large refactors.

### 14.1. Breakdown by Root Cause

Categorize recurrences/reopens by:

- Reverted fix.
- Incomplete fix.
- Refactor/move altering fingerprint.
- Rule/analyzer upgrade.
- Project/branch migration.
- Baseline/lifecycle sync.
- Duplicate or mapping error.
- Unknown requiring investigation.

An aggregate rate does not point to action. Teams must know which cause dominates to pick the right fix.

## 15. Handling Mistakes to Avoid

**Treating a new issue key as a new finding:** keys can change after renames/refactors or migrations. Cross-check code context and history.

**Treating the same rule as the same issue:** one rule can trigger multiple independent instances. Inspect location and root cause.

**Using line numbers as identity:** lines shift after minor edits. Use multiple signals and source history.

**Merging all issues sharing a root cause:** hides independent instances and impairs fix tracking. Keep finding instances with parent relations.

**Closing issues just because they vanish from a PR:** the main branch may still hold the finding. Verify analysis on the authoritative branch.

**Suppressing a finding because it keeps reappearing:** repetition may be a real regression. Verify the cause before granting exemptions.

**Upgrading analyzers without recording versions:** new findings get blamed on recent commits. Record tool/rule versions and compare on the same revision.

**Migrating projects without saving snapshots:** makes post-key-change issue history impossible to reconcile. Export evidence and mappings before migrating.

**Auto-attributing blame to line authors:** renames, copies, and pair programming make attribution unreliable. Use SCM for investigation, never automated ranking.

**Closing tickets without confirmatory scans:** ticket state diverges from code state. Require verification evidence.

## 16. Reappearing Finding Diagnostic Checklist

- [ ] Current analysis completed and belongs to the exact project, branch, and commit SHA.
- [ ] Source scope, exclusions, baseline, and profile verified.
- [ ] Old and new finding snapshots captured with analysis references.
- [ ] Rule key, description, parameters, and analyzer version compared.
- [ ] Project key, module ID, and branch mapping checked.
- [ ] File renames/moves traced via SCM history and diffs.
- [ ] Symbol/method movements and code context compared.
- [ ] Line number not used as sole identity.
- [ ] Finding identity distinguished from issue type and root cause.
- [ ] Finding classified as reopen, recurrence, duplicate, new, stale, or false reopen.
- [ ] If linked old/new, relation type, confidence, and evidence recorded.
- [ ] Duplicates retain canonical issue without deleting original history.
- [ ] Reopens/recurrences have owner, priority, and root cause.
- [ ] Fix verified by analysis on the current revision.
- [ ] Significant regressions have behavior-protecting tests.
- [ ] Project/rule migrations have snapshots, mappings, and effective dates.
- [ ] Lifecycle events logged rather than overwriting states.
- [ ] Trend charts annotated when scanners, rules, scope, or baselines change.
- [ ] Finding recurrence or SCM blame not used for individual ranking.

A reappearing old finding should be treated as a signal to investigate, not a foregone conclusion that a developer wrote a new bug or broke a past fix. By comparing identity, rule semantics, code context, SCM lineage, project/branch mappings, and lifecycle evidence, teams can distinguish reopens, recurrences, duplicates, and new findings. Recording links across records alongside verification evidence keeps dashboards historically accurate, guides remediation, and prevents double-counting or hiding regressions.