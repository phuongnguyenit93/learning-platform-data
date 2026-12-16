# Checking Expired Exceptions or Exceptions No Longer Matching the Code

In continuous inspection, teams sometimes need exceptions to handle a finding that cannot be fixed right away, mark an alert inapplicable in a specific context, or maintain a baseline for pre-existing issues. Exceptions keep development workflows moving under control, yet they remain valid only while still matching the finding, source code, configuration, and approved conditions.

Over time, code may be fixed, moved, deleted, or change behavior; rules and scanners can also be updated. A once-reasonable exception can expire, point to a nonexistent location, or accidentally mask a new finding. Therefore, teams must conduct both scheduled and event-driven reviews to identify which exceptions remain valid, which require approved renewal, and which must be revoked.

## 1. How Do Exceptions and Baselines Differ?

An **exception** is a decision allowing a specific finding or scope to be handled differently from standard policy. Examples: accepting risk for a period, confirming a false positive, or temporarily waiving a condition upon approval.

A **baseline** is a milestone or known issue set used to compare current analysis results. A baseline helps distinguish pre-existing findings from new ones, or preserves an initial state to track progress. A baseline does not prove old findings are safe, nor does it replace a risk acceptance decision.

| Mechanism | Purpose | What to check |
| --- | --- | --- |
| False-positive decision | Confirm a finding does not apply in the evaluated context. | Evidence still holds for current code path, revision, and conditions. |
| Accepted-risk exception | Accept remaining risk within scope and deadline. | Risk, mitigations, approver, and deadline remain valid. |
| Suppression | Ignore findings by configured rule, location, or scope. | Suppression scope remains narrow and does not mask new code. |
| Baseline/existing issue set | Record pre-existing issues to compare against new results. | Reference milestone, issue set, and new/existing classification remain accurate. |
| Temporary waiver | Waive a condition for a specific period or situation. | Exit criteria, owner, and automatic expiry mechanism. |

Naming and enforcement capabilities vary across scanners. Some tools store false positive or accepted states on the server; others use annotations, config files, ignore patterns, or baseline reports. Teams must identify the actual mechanism and where decisions are stored.

## 2. Why Can Exceptions Become Stale?

An exception is created at a point in time based on evidence from that moment. When an underlying factor changes, the old conclusion may no longer hold.

Common causes:

- **Code changed:** the finding was fixed, the method rewritten, or the data path changed.
- **Code moved:** files or symbols were renamed, line positions shifted; location-based exceptions no longer point to the right target.
- **Code deleted:** the original finding no longer exists, yet the suppression or waiver remains.
- **Behavior changed:** validation, access permissions, configuration, or API calls changed, altering risk conditions.
- **Rule changed:** rule ID, detection logic, severity, or supported scope was updated.
- **Scanner changed:** a newer engine detects additional paths or regenerates findings under different identifiers.
- **Dependency changed:** packages, versions, dependency paths, or artifacts were updated.
- **Baseline changed:** reference branch, merge base, or new-code definition no longer matches when the exception was created.
- **Mitigation disappeared:** an endpoint was reopened, permissions expanded, or protective configuration removed.
- **Deadline passed:** the expiration date or review date arrived without a new decision.

An old exception should not automatically apply to every finding appearing on the same line or in the same file. A new change can introduce a different issue at the exact old location.

## 3. Dimensions to Verify When Reviewing Exceptions

An exception remains valid when the original decision still applies to the exact target, conditions, and timeframe. Reviews should check multiple dimensions, not just the expiration date.

| Review dimension | Question to answer | Signal requiring action |
| --- | --- | --- |
| Finding identity | Is the current finding the exact exempted finding? | Different rule or issue key; new finding at same location. |
| Code identity | Do the file, symbol, method, or dependency still correspond? | File deleted/renamed, method replaced, or package version changed. |
| Code behavior | Are execution conditions and paths still as evaluated? | Validation, permissions, source/sink, or configuration changed. |
| Scope | Is the exception still bounded to the right module, branch, environment, and revision? | Pattern wider than intended or inherited onto other branches. |
| Evidence | Is supporting evidence still fresh and complete? | Outdated tests, code paths, advisories, or documentation. |
| Mitigation | Are mitigations still deployed and monitored? | Control disabled, expired, or no longer covering risk path. |
| Approval | Does the approver still hold authority and does the decision align with policy? | Missing approval, changed risk owner, or policy shift. |
| Time | Is the exception still within its deadline? | Expiry/review date reached or approaching. |
| Baseline | Are the comparison milestone and new/existing classification still accurate? | Base branch, merge base, or baseline snapshot changed. |

Review outcomes should be clearly recorded as active, renewal needed, investigation needed, resolved, or to be revoked. "Not yet reviewed" should never be treated as "renewed".

## 4. Verifying That an Exception Still Corresponds to Current Code

This is a critical step to prevent an old exception from masking a new finding or persisting after the original code vanished.

### 4.1. Prefer Stable Finding Identifiers

If the scanner provides a stable issue key or finding ID across analysis runs, use that identifier to locate the current target. However, not every tool preserves IDs when rules, project keys, or code structures change. IDs must be cross-checked against additional metadata.

A cross-check dataset can include:

- Project/module and repository.
- Rule ID, issue type, and rule version.
- File path and related symbol/method.
- Flagged location or code snippet.
- Commit introducing the finding and latest verified commit.
- Code flow or dependency path.
- Scanner-provided finding fingerprint, if any.

### 4.2. Do Not Rely Solely on Line Numbers

Line numbers are weak identifiers because they shift when comments are added, formatting runs, or code moves. If an exception only records `PaymentService.java:120`, a refactor can point it to a completely different statement.

To identify the right target, combine:

1. Rule ID and finding key.
2. File path and symbol/method.
3. Relevant code snippet or AST structure.
4. Approved commit or revision.
5. Source/sink or dependency path if the finding is data-flow based.

Some platforms compute fingerprints automatically; understand how the platform computes fingerprints and its limitations. Do not invent a simple hash and treat it as canonical without verifying how it handles formatting changes, refactors, or code generation.

### 4.3. Checking Moved or Rewritten Code

If a file or method was renamed, determine whether the finding moved with the code to the new location. Git history, symbol search, diffs, and call graphs can trace this. Then re-read the rule condition on current code.

Do not automatically transfer an exception to a new location just because a code block looks similar. Behavior may have changed, or the new location may have different callers and exposure levels. Transferring an exception requires fresh verification and a new audit trail.

### 4.4. Checking Dependency Findings

For dependency-related exceptions, reconcile:

- Package identity (ecosystem, namespace, name, and canonical identifier if any).
- Actual version in lockfile or artifact.
- Direct/transitive dependency path.
- Advisory ID and affected version range.
- Runtime/build scope and reachability of the affected functionality.

If the package was upgraded to a patched version, the exception may no longer be needed. If the package remains affected yet the dependency path changed, re-evaluate risk conditions instead of simply deleting the exception by package name.

## 5. Checking Deadlines and Expiration Statuses

Every temporary exception should carry an expiration date or review date. These two dates mean different things:

- **Expiry date:** after this time, the exception is no longer considered active under policy.
- **Review date:** the date by which the owner must re-evaluate; the exception might remain active pending review if policy permits.

Do not overload a single date field for both meanings if the system needs to distinguish them.

### 5.1. Time-Based Statuses

| Status | Meaning | Action |
| --- | --- | --- |
| Active | Exception is within term and approved. | Monitor conditions and mitigations. |
| Due soon | Approaching review or expiry date. | Remind owner to prepare evidence and next decision. |
| Review overdue | Past review date with no evaluation outcome. | Escalate to owner/risk owner; do not auto-renew. |
| Expired | Past expiry date under policy. | Revoke waiver or reapply default policy. |
| Renewed | Re-evaluated and approved for a new term. | Save decision, evidence, and new expiry. |
| Revoked | Exception terminated early due to changed conditions or higher risk. | Restore check and handle finding per policy. |
| Obsolete | Original finding or target no longer exists. | Remove/close exception with audit trail. |

Exact statuses depend on the tool and internal procedures. If a scanner lacks these statuses, track them in an issue tracker or exception management system, while ensuring CI still knows which decision applies.

### 5.2. What Happens Upon Expiration?

Expiration does not mean the finding vanished or was fixed. When an exception expires:

1. The system marks the exception invalid or requires review.
2. The finding returns to normal handling under policy.
3. The quality gate evaluates the finding under active configuration.
4. The owner must fix it, request renewal with fresh approval, or provide new evidence.
5. Exception history and old decisions remain preserved for audit.

Do not automatically convert expired exceptions into false positives, indefinite accepted risks, or resolved status. If policy allows a grace period, explicitly define its length, who can approve it, and how CI behaves during that window.

### 5.3. Renewal Must Be a New Decision

Renewal must not merely change the date. The owner must confirm:

- The finding still exists and remains the exact target.
- The reason for not fixing remains valid.
- Exposure, impact, and exploitability have not grown beyond accepted levels.
- Mitigations remain active.
- Concrete progress or a plan exists to resolve it.
- The approver still holds authority.

If conditions changed significantly, create a fresh assessment rather than copying old text verbatim.

## 6. Detecting Exceptions That No Longer Match the Code

Reviews can run on a schedule and on events. Scheduled reviews catch forgotten exceptions; event-driven reviews detect early when code or policy shifts.

### 6.1. Events That Should Trigger a Review

- A pull request modifies or deletes a file/symbol containing a finding.
- Refactoring moves a method or changes code flow.
- Changes to validation, authorization, sanitizers, or sinks.
- Upgrading/downgrading dependencies or changing lockfiles.
- Changing source scope, exclusions, or baseline.
- Upgrading the scanner, rule engine, or quality profile.
- Changing deployment environment or exposure.
- Removing or replacing mitigations.
- Reaching a review or expiry date.

### 6.2. Comparing Before and After Changes

When a pull request touches a location with an exception, the pipeline or reviewer can:

1. Retrieve the list of exceptions linked to that file, symbol, dependency, or rule.
2. Check whether the target still exists in the new revision.
3. Compare finding fingerprints or before/after code context.
4. Inspect whether code paths and risk conditions changed.
5. Flag the exception for review if it cannot be verified automatically.

This is a detection and prompting mechanism; do not automatically revoke or transfer an exception solely because a file changed. Editing a comment does not remove risk; changing a validator can eliminate risk or create new risk. Inspect the semantics of the diff.

### 6.3. Detecting Orphaned Exceptions

An orphaned exception is a record whose corresponding finding or code target can no longer be found. Causes may be that the finding was fixed, the file was deleted, the rule was removed, or the scanner changed identification.

Before deleting the record, determine:

- Was the finding genuinely resolved?
- Was an equivalent finding recreated under a new ID?
- Was the rule disabled or source scope narrowed?
- Was the target moved to another file/module?
- Does exception history need to be retained for audit?

If the finding was fixed, close the exception with links to the commit and confirming scan results. If merely unfound due to mapping or rule changes, keep it in an investigation-needed state until resolved.

## 7. Baseline Drift and Its Impact on Exceptions

Baseline drift occurs when the milestone or issue set used for comparison shifts over time. A finding once treated as existing may become new under a new baseline; a finding once in new code may turn into existing after the baseline advances.

Baseline changes may include:

- Changing the reference branch.
- Changing merge base or Git history available in CI.
- Switching from a release baseline to a pull request diff.
- Changing the start date of the new-code period.
- Re-analyzing history with a new scanner/profile.
- Changing source scope or exclusions.

### 7.1. A Baseline Is Not a Permanent Exemption List

Putting an issue in a baseline only indicates it existed at the reference milestone under the tool's classification. It does not mean the issue is approved as accepted, needs no fix, or cannot cause risk.

A solid baseline must store:

- Reference revision or timestamp.
- Project and source scope.
- Scanner/rule/profile versions.
- Original finding set or report.
- How new and existing are distinguished.
- Creation timestamp and accountable person.

When the baseline changes, assess its impact on issue classification and quality gates. Never use a new baseline to quietly convert a critical finding into a historical issue without review.

### 7.2. When Both a Baseline and an Exception Apply

A finding can simultaneously reside in baseline existing issues and carry an accepted-risk exception. Track these two mechanisms independently:

- The baseline states whether the finding is old or new.
- The exception states the handling or exemption decision for that finding.

If the exception expires while the finding remains in the baseline, the finding is still existing; however, the exception is no longer valid. Policy might not block every old issue, yet dedicated security or operational requirements may still demand remediation.

## 8. Periodic Review Process

A review cycle can proceed in these steps:

### Step 1: Compile the Exception Inventory

Export or query active, expiring soon, overdue, and unreviewed exceptions. Pull exceptions stored in scanners, repository configs, annotations, and risk management systems if present.

### Step 2: Group by Owner and Risk Level

Group by module, rule, severity, risk owner, and expiry date. Handle critical or soon-to-expire exceptions first. Ownerless exceptions must be assigned an accountable person.

### Step 3: Check Finding Identity and Code Correspondence

Reconcile issue key, fingerprint, rule, path, symbol, revision, and dependency identity. Verify the current target is still the approved target.

### Step 4: Verify Conditions and Evidence

Re-read code flows, tests, configs, advisories, and mitigations. Confirm original assumptions still hold in the current deployment environment.

### Step 5: Choose the Review Outcome

Options include:

- Keep exception within its current term.
- Renew after re-evaluation and fresh approval.
- Revoke because risk conditions changed.
- Close exception because finding was fixed.
- Mark obsolete/orphaned after verifying target is gone.
- Route to investigation if evidence is missing.

### Step 6: Update CI and Tracking Systems

Ensure the new decision is reflected wherever CI actually reads from. If exceptions live in config files, changes must be reviewed and merged. If stored on a server, save the audit trail and verify sync state.

### Step 7: Record Results and Next Actions

Record reviewer, date, evidence, rationale, new status, and remediation ticket if any. Create reminders for renewed exceptions or findings requiring action.

## 9. Reviewable Exception Data Model

An exception record should hold enough metadata to relocate the target and evaluate the decision. Conceptual example:

~~~yaml
exception:
  id: EXC-1042
  project: billing-service
  finding:
    issue_key: ISSUE-778
    rule_id: example-security-rule
    fingerprint: scanner-generated-fingerprint
    file: src/main/java/PaymentService.java
    symbol: PaymentService.executePayment
    dependency: null
  code_context:
    approved_revision: commit-sha
    verified_revision: commit-sha
    scope: "method executePayment"
  decision:
    type: accepted-risk
    rationale: "Dependency cannot yet be upgraded during compatibility window."
    evidence_ref: "security-review-record"
    mitigation_ref: "control-record"
  governance:
    owner: team-billing
    approver: risk-owner
    approved_at: 2026-12-01
    review_by: 2027-01-15
    expires_at: 2027-01-31
    status: active
~~~

This is an illustrative structure, not a standard scanner schema. Do not store secrets, tokens, or personal data in exception metadata. Use references to access-controlled management systems if source evidence contains sensitive information.

The `approved_revision` and `verified_revision` fields separate the revision originally approved from the most recent revision verified. When code changes after `verified_revision`, the system can require re-review instead of assuming the exception still applies.

## 10. Automating Exception Checks in CI

CI can inspect metadata and detect cases needing review. Automation works best on clear conditions like expiry dates, missing finding IDs, or deleted files/symbols. Semantic judgments like whether a code path remains safe or a mitigation remains effective usually require human verification.

A conceptual check flow:

~~~text
CI begins analyzing new revision
          |
          v
Load exception registry and baseline version
          |
          v
Check expiry/review dates
          |
          v
Reconcile finding key, rule, and code identity
          |
          v
Verify file/symbol/dependency still exist
          |
          v
Mark status:
  active / due / expired / orphaned / review-required
          |
          v
Apply active policy for quality gate
          |
          v
Publish report and create review requests
~~~

Pseudocode example:

~~~python
for exception in exception_registry:
    if today > exception.expires_at:
        state = "expired"
    elif not finding_exists(exception.finding_key):
        state = "orphaned"
    elif code_context_changed(exception):
        state = "review_required"
    elif mitigation_is_inactive(exception):
        state = "review_required"
    else:
        state = "active"

    publish_exception_state(exception.id, state)
~~~

This is illustrative logic only. `finding_exists`, `code_context_changed`, and `mitigation_is_inactive` must use reliable data from the scanner, SCM, and control systems. Do not auto-revoke an exception merely because a fingerprint shifted after formatting; route to review if uncertain.

### 10.1. Quality Gate Enforcement Rules

Policy can specify:

- Active, approved exceptions apply within their exact scope.
- Expired exceptions do not exempt findings.
- Review-overdue exceptions warn or block based on risk level.
- Orphaned exceptions must be closed after verification.
- Exceptions without an owner/approver are not automatically valid.
- New findings must not inherit old exceptions just by sharing a rule or file.

CI should clearly report which exceptions altered gate results, why, and their deadlines—not merely return a generic fail status.

## 11. Handling Common Scenarios

| Situation | How to assess | Proper action |
| --- | --- | --- |
| Exception expired, finding remains | Old decision invalid due to expiry. | Restore default policy; fix or request renewal with fresh approval. |
| Finding fixed yet exception remains | Original target gone in new analysis. | Confirm via commit and scan; close exception, keep history. |
| File deleted or renamed | Either obsolete or finding moved. | Inspect Git diff, symbol, and equivalent finding before closing/moving. |
| New finding on same line | Same location does not prove same issue. | Compare rule, fingerprint, code context, and revision; do not auto-inherit. |
| Rule updated | Conditions or severity may change. | Read new rule and re-evaluate exception on current finding. |
| Dependency upgraded | Risk may be eliminated or altered. | Check lockfile, artifact, and advisory; re-scan then close/renew by evidence. |
| Mitigation removed | Risk acceptance assumption no longer holds. | Revoke or re-evaluate immediately without waiting for expiry. |
| Baseline changed reference branch | New/existing classification may shift. | Verify new baseline and recalculate gate impact. |
| Finding missing due to scanner failure | Cannot conclude fixed. | Keep review pending; fix pipeline/mapping and re-run. |
| Missing owner or approver | No clear accountability for decision. | Escalate to manager/risk owner to assign; do not auto-renew. |

## 12. Example: Reviewing an Aged Exception

A security finding in `PaymentService.executePayment` had been conditionally accepted because a related dependency was incompatible with the current framework version. The exception had an owner, approver, mitigation, and review date.

During the next review, the team discovers:

1. The framework was upgraded in a recent release.
2. The lockfile now uses a newer dependency version.
3. The dependency scanner no longer reports the advisory on the resolved version.
4. The code path of `executePayment` was also refactored.
5. The exception registry still marks it active and exempts the old finding.

The team must verify the finding is truly absent from the new analysis and inspect the dependency graph and related tests. If evidence confirms the risk was eliminated, close the exception linking the commit, lockfile, and new analysis. If the scanner generates a new finding with a different rule or fingerprint, triage the new finding independently; do not automatically carry over the old decision.

Another case: the dependency was not yet upgraded, yet the endpoint was opened to external partners. Even though expiry is in the future, exposure changed since approval. The team must review immediately, re-assess mitigations, and potentially revoke the exception early.

Both examples show exception checking must rely on both time and correspondence with current code and conditions.

## 13. Exception and Baseline Health Reporting

For systematic management, teams can track:

- Total active exceptions.
- Counts of expiring-soon, overdue, and review-dateless exceptions.
- Exceptions missing an owner or approver.
- Orphaned exceptions or those needing code-context verification.
- Exceptions renewed, revoked, and closed in the period.
- Average age and lifetime of exceptions.
- New findings affected by suppressions or exception patterns.
- Baseline version, creation date, and new/existing finding counts.

Interpret these metrics carefully. Falling exception counts may result from fixed findings, yet also from disabled rules or changed scope. Rising counts may stem from new discoveries or better recording discipline. Cross-check against config history and finding statuses.

A review report should provide an action list, not just charts:

| Group | Management question |
| --- | --- |
| Expiring soon | Which owners need a decision before which date? |
| Overdue | Which exceptions are operating past term? |
| Orphaned | Which findings vanished and need verification to close? |
| Code drift | Which exceptions need review because files/symbols/logic changed? |
| Mitigation drift | Which controls are no longer operating as approved? |
| Baseline drift | Which baseline changes altered new/existing classification? |

## 14. Common Mistakes in Managing Exceptions

**Checking only the expiry date:** an unexpired exception can still be wrong if code path, exposure, or mitigation changed. Combine time checks with code correspondence.

**Relying on line numbers:** lines shift after formatting or refactoring. Use finding key, rule, symbol, fingerprint, and revision.

**Auto-inheriting exceptions for new findings:** same file or same rule does not mean same issue. Verify finding identity and evidence.

**Renewing by changing the date:** old decisions may rest on stale assumptions. Re-evaluate risk, mitigations, and approver.

**Deleting orphaned exceptions as soon as the scanner misses the finding:** scanners can error or mappings change. Verify completed scan, scope, and rule before closing.

**Treating baselines as accepted risk:** baselines only classify issues relative to a reference milestone. Risks still need evaluation and handling per policy.

**Not checking mitigations:** controls may have been removed or no longer cover the endpoint. Verify configurations and operational evidence.

**Not retaining history:** deleting exceptions erases past rationales and decisions. Close or revoke with an audit trail rather than deleting traces.

**Ignoring baseline drift:** findings can be misclassified or slip past gates. Version and review impact on every baseline change.

**Looking only at summary dashboards:** aggregate numbers do not tell which exceptions require action. Track each exception ID, owner, date, and status.

## 15. Checklist for Reviewing Exceptions and Baselines

- [ ] Exception has clear finding ID/rule ID and project.
- [ ] Current finding still corresponds to the approved code, symbol, or dependency.
- [ ] Checked latest revision, code path, and risk conditions.
- [ ] Not relying solely on file path or line number to identify the target.
- [ ] Original evidence remains valid and traceable.
- [ ] Mitigations remain deployed, monitored, and effective.
- [ ] Owner and approver are identified and remain compliant with policy.
- [ ] Review date and expiry date are clearly distinguished.
- [ ] Expiring-soon or overdue exceptions are handled per policy.
- [ ] Renewals have fresh evaluation and approval, not just date bumps.
- [ ] Orphaned exceptions are verified before closing.
- [ ] New findings do not inherit old exceptions solely by sharing location or rule.
- [ ] Baseline version, reference revision, and source scope are recorded.
- [ ] Baselines are not used in place of accepted-risk decisions.
- [ ] CI enforces exception statuses accurately and reports quality gate impact clearly.
- [ ] Creation, renewal, revocation, and closure history is preserved for audit.

Exceptions should exist only while still matching the evaluated target and conditions. Time-based reviews remove forgotten decisions; event-driven reviews catch code drift and baseline drift right when they occur. When finding identity, evidence, owners, approvals, and expirations are managed together, continuous inspection can sustain controlled exceptions without letting them mask new risks.
