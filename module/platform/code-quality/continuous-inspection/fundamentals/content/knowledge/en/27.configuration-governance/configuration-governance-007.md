# Recording Change Rationale and Effective Time

Continuous inspection configuration determines which code is analyzed, which rules are enabled, which metrics are calculated, and which conditions cause a quality gate to pass or fail. A small change—such as relaxing a threshold, adding an exclusion, switching a quality profile, or moving a baseline—can make results differ between two scans. If history stores only the new configuration values without recording why the change was made and when it took effect, teams struggle to explain trends, trace a gate decision, or tell whether a finding appeared because of source code or policy.

Every configuration change needs a record answering two questions: **what is the rationale for the change** and **when does it take effect**. The record should also indicate who proposed it, who approved it, what scope is affected, before/after values, how it was verified, and how to roll it back. This turns configuration from a loose set of values into an auditable history of decisions.

In continuous inspection, it is particularly important to distinguish when a change is recorded, approved, deployed, and actually takes effect. Those four timestamps can differ. For example, a PR altering a quality gate may be merged today while the server configuration is only updated at the start of the next sprint. If reports record only the merge date, readers may mistakenly believe the new gate governed analyses executed prior to deployment.

## 1. Why Record Rationale and Effective Time?

Configuration does more than steer the scanner. It affects CI decisions, how teams interpret findings, and quality comparability over time.

Comprehensive records help:

- Explain why findings or metrics shifted even when source code did not change.
- Identify which policy applied to a specific commit or analysis.
- Distinguish policy changes from tool, data, and source code changes.
- Know who owns the decision and who approved it.
- Identify affected repositories/modules.
- Plan phased rollouts and avoid unexpected disruptions.
- Investigate gate incidents, false positives, or lost source scope.
- Roll back safely while preserving audit history.
- Prove an exception or threshold had valid, time-bound approval.

For example, new-code coverage drops from 84% to 76%. If the team simultaneously changed how executable lines are counted, added generated source to scope, and updated the test suite, one cannot conclude from the dashboard alone that code quality dropped eight points. Change records clarify which configuration changes took effect and starting from which analysis.

## 2. Distinguishing Timestamps in the Change Lifecycle

A configuration change passes through multiple states. Do not collapse them into a single date field.

| Timestamp | Meaning | Appropriate evidence |
| --- | --- | --- |
| Proposed at | When the change was proposed. | Created pull request, ticket, or change request. |
| Reviewed at | When reviewers completed evaluation. | Review record or approval event. |
| Approved at | When an authorized approver granted sign-off. | Approval log and approver identity. |
| Merged/committed at | When the change entered the repository or config branch. | Commit SHA and merge record. |
| Deployed/applied at | When configuration was deployed to the environment or scanner server. | Deployment log, API response, or active config revision. |
| Effective from | When the new policy began governing targets in scope. | Effective timestamp in the change record and enforcement evidence. |
| Superseded at | When the change was replaced by a subsequent version. | Subsequent change record. |
| Expired at | When a temporary configuration or exception ceased to apply. | Expiry field and expiration status. |

In a simple workflow, approved at, merged at, and effective from may be close together. In systems with multiple environments, multiple scanner servers, or cohort rollouts, these timestamps commonly differ.

### 2.1. Recorded Time vs. Effective Time

Keep these two concepts separate:

- **Recorded time** is when the system logs the change event or record.
- **Effective time** is when the new value is considered active for quality evaluation.

A record may be entered retroactively with an effective time in the past. For example, an administrator backfills a change ticket after an incident and notes the configuration applied at 09:00. The recorded time shows the entry was created at 11:30; the effective time shows the configuration began impacting runs at 09:00. Never backdate recorded time to make history look as though it was logged earlier.

### 2.2. Effective Start and End Times

For time-bound configurations, use an effective window:

- `valid from`: start timestamp.
- `valid until`: end timestamp, if applicable.

A permanent configuration may omit `valid until`, yet still link to the next version that supersedes it. A temporary exception or threshold requires an explicit expiration date so it does not stay active longer than intended.

### 2.3. Time Zones and Time Formats

Store timestamps in a consistent format, preferring ISO 8601 with time zone offsets or UTC. For example:

~~~text
2026-12-15T02:00:00Z
2026-12-15T09:00:00+07:00
~~~

Both values represent the exact same instant. When displaying to users, you can convert to local time zones, but underlying data must preserve the offset or UTC to prevent confusion when teams and CI runners span regions.

Never store strings like `15/12/2026 9:00` without a time zone. Do not assume developer machines, CI runners, and scanner servers share synchronized clocks. Systems should use synchronized clocks and record timestamps from an authoritative source.

## 3. Which Configuration Types Require a Change Record?

Not every change carries equal risk, yet changes affecting analysis outcomes or gate decisions require documentation.

| Configuration group | Example changes | Impact to assess |
| --- | --- | --- |
| Rules | Enabling/disabling rules, changing severity or parameters. | New findings, false positives, control coverage. |
| Quality profiles | Adding/removing rules, changing default profile or inheritance. | Analysis outcomes across projects/modules. |
| Quality gates | Changing thresholds, conditions, or blocking behavior. | Merge/release decisions. |
| Source scope | Adding source roots, test roots, or exclusions. | File/LOC counts and analyzed code sets. |
| New-code definition | Changing baseline, reference branch, or start date. | Classification of new/existing findings and metrics. |
| Coverage | Changing report paths, denominators, or counted source types. | Coverage percentage and gate conditions. |
| Duplication | Changing minimum block size or file filters. | Duplication metrics and detected issues. |
| Complexity | Changing metrics, thresholds, or counted function types. | Warning counts and maintainability trends. |
| Branch/PR analysis | Changing branch mappings or PR parameters. | Revisions and comparison scope. |
| Scanner integration | Changing scanner/analyzer versions or plugins. | Rule semantics, report format, and processing behavior. |
| Exceptions/suppressions | Adding, modifying, or expiring exceptions. | Which findings are ignored and for what duration. |
| CI enforcement | Changing required checks, timeouts, or fail-closed conditions. | Merge flow and evidence trustworthiness. |

Documentation edits that do not change behavior can use a lighter workflow. However, if documentation states a threshold or behavior differing from running config, update and record it to prevent misleading guidance.

## 4. What Should a Change Record Contain?

A change record is a structured entry for one change or a related group of changes. It must contain enough context for someone else to understand intent, review impact, and reconstruct configuration at any point in time.

### 4.1. Core Fields

| Field | Required content |
| --- | --- |
| Change ID | Unique identifier of the change request. |
| Title | Short descriptive name. |
| Reason/rationale | Problem or objective making the change necessary. |
| Evidence | Metrics, findings, incidents, requirements, or decisions justifying it. |
| Scope | Affected projects, repositories, branches, modules, environments, and analysis types. |
| Configuration area | Rule, profile, gate, source scope, baseline, or integration. |
| Before/after | Previous and new values or corresponding diff. |
| Risk/impact | Risks and impact on findings, metrics, CI, and users. |
| Proposed by | Person or group proposing the change. |
| Reviewed/approved by | Reviewers and authorized approvers. |
| Effective from/until | Active time window of the configuration. |
| Applied evidence | Commit, deployment ID, server config revision, or confirmation logs. |
| Validation | Pre/post checks and outcomes. |
| Rollback plan | How to restore if the change causes errors. |
| Status | Draft, approved, scheduled, applied, rejected, superseded, or rolled back. |

### 4.2. Writing Specific Rationales

Rationales should describe the underlying problem and desired outcome. Phrases like "improve quality", "optimize scanner", or "per team request" are insufficient for future evaluation.

A strong rationale states:

- Which finding/rule generates false positives and triage evidence.
- How many cycles PR analysis p95 exceeded its SLO.
- That coverage reports mistakenly count generated source.
- Why the current threshold fails to match new-code policy goals.
- That a new framework is not yet included in the source model.
- That an exception expired or no longer matches the codebase.
- That a policy change is mandated by internal standards or a referenced decision.

Record both intent and boundaries. Example: "Exclude `generated/client` from duplication scope because files are auto-generated and not directly edited by the team; keep generated source in compilation and required security checks." This is far clearer than "add generated exclusion."

### 4.3. Recording Evidence Rather Than Opinions

Evidence can include:

- Links to issues/tickets or incidents.
- Analysis IDs and commit SHAs.
- Dashboard snapshots with measurement time windows.
- Triaged finding IDs.
- Coverage/duplication reports.
- Fixture or conformance test results.
- CI/server logs proving timing and scope.
- Review records from domain owners.

You do not need to copy entire reports into the change record. Store stable references, access permissions, and creation timestamps so auditors can retrieve the exact evidence.

## 5. Recording Before and After Values

A change record with a rationale but no diff makes it hard to tell precisely what changed.

For each configuration item, record:

- Setting name or control ID.
- Pre-change value.
- Post-change value.
- Value units and semantics.
- Applicability scope.
- Configuration source (repository, server, CI variable, or policy registry).
- Relevant tool version.

Example:

| Attribute | Before | After |
| --- | --- | --- |
| Control | REL-COVERAGE-NEW | REL-COVERAGE-NEW |
| Metric | Line coverage | Line coverage |
| Threshold | 75% | 80% |
| Scope | Production new code | Production new code |
| Generated source | Excluded | Excluded |
| Gate action | Warning | Blocking |

This example shows only threshold and gate action changed. If scope or metric formulas changed simultaneously, record them separately because the impact is no longer purely a threshold increase.

### 5.1. Diffs Must Be Reconstructible

When configuration is managed as code, commit diffs are vital evidence, though they do not replace a change record. Diffs show which lines changed; change records explain why, which scope is impacted, and when they took effect.

If configuration is stored on a server or admin UI, export before/after snapshots if supported by the platform. Store config revisions or hashes to pinpoint exact applied content.

### 5.2. Never Overwrite History

For subsequent changes, create a new change record and link it to the previous one. Never edit old records to reflect current state. If a past record was wrong, add a correction event or superseding record noting reason, actor, and timestamp.

## 6. Separating Approval, Deployment, and Effective Times

A workflow can share a timestamp for merge and effective from when deployment is automated, immediate, and verified. For server configurations, cohort rollouts, or maintenance windows, represent them separately.

Example:

| Event | Timestamp |
| --- | --- |
| Change proposed | 2026-12-14 10:00 +07:00 |
| Security owner approved | 2026-12-14 14:00 +07:00 |
| Config commit merged | 2026-12-14 16:00 +07:00 |
| Scanner server updated | 2026-12-15 08:30 +07:00 |
| New gate begins enforcement | 2026-12-15 09:00 +07:00 |

An analysis run at 08:45 must still be interpreted under the old gate if the system had not yet activated the new gate. Never attribute a policy solely based on merge date.

### 6.1. Effective Time Can Be Scheduled in the Future

A change may be approved today but take effect at the start of a sprint or after all repositories finish rolling out. The change record must store both planned and actual timestamps.

If deployment happens later than planned, update applied/effective status with a new event. Do not silently leave the planned date in place as if rollout occurred on schedule.

### 6.2. Cohort-Based Effective Timing

If a new policy rolls out to multiple repositories in waves, one change ID can have multiple application records:

| Cohort | Applied at | Effective from | Config revision |
| --- | --- | --- | --- |
| Pilot repositories | 15/12 09:00 | 15/12 09:00 | cfg-104 |
| Wave 1 | 17/12 10:00 | 17/12 10:30 | cfg-107 |
| Wave 2 | 20/12 08:00 | 20/12 09:00 | cfg-112 |

This is an illustrative example. Per-cohort tracking identifies exactly which repositories used the new policy when a given analysis ran.

## 7. Controlled Change Process

A typical process includes the following steps:

~~~text
Identify need and evidence
            |
            v
Create change record
            |
            v
Analyze scope and impact
            |
            v
Technical/domain review
            |
            v
Approve and set effective time
            |
            v
Deploy by cohort or environment
            |
            v
Verify actual configuration
            |
            v
Monitor post-change results
            |
            v
Close change / supersede / roll back
~~~

### Step 1: Identify Need

Describe the problem using data or traceable requirements. Classify the change as configuration bugfix, policy adjustment, tool upgrade, scope change, or exception.

### Step 2: Create Change Record

Assign Change ID, owner, scope, rationale, evidence, before/after values, risks, and planned effective time. Link to the ticket or pull request holding the diff.

### Step 3: Analyze Impact

Evaluate:

- Which rules/findings may appear or disappear?
- Which metrics may shift and will comparability hold?
- Which repositories/modules are impacted?
- How many more or fewer changes might the gate block?
- Does it affect source scope, coverage, or new-code baselines?
- Do docs, test fixtures, or CI templates need updates?
- Should dual analysis or canary testing run?

### Step 4: Review and Approval

Reviewers check semantics, scope, evidence, and rollback plans. Gate/security changes require authorized owners. Implementers should not self-approve high-risk changes where policy mandates separation of duties.

### Step 5: Determine Effective Time

Pick the effective timestamp, time zone, cohort, and activation condition. If activation depends on successful deployment, record that dependency rather than treating planned dates as actual dates.

### Step 6: Deploy

Execute via approved mechanisms: merging config-as-code, administrative APIs, deployment pipelines, or scanner server updates. Record deployment ID, config revision, and implementer.

### Step 7: Verify

Read back actual configuration from the authoritative source. Run fixtures or test analyses on a representative revision. Check gate, source scope, rule states, and timestamps. If configuration is wrong, do not mark it as applied.

### Step 8: Monitor and Close Change

Evaluate post-change metrics, log incidents or expected deltas, link the change to the initial analyses using the new policy, and close the record once sufficient evidence exists.

## 8. YAML Change Record Example

A structured format supports querying and automation. Actual schemas must be standardized organization-wide.

~~~yaml
change:
  id: CFG-2026-0142
  title: Increase new-code coverage threshold
  category: quality-gate
  status: applied

  rationale:
    summary: >
      Raise new-code coverage requirement after pilot proved
      test pipelines and report mappings are stable.
    evidence:
      - type: dashboard
        ref: quality-dashboard-snapshot-2026-W50
      - type: analysis
        ref: analysis-8f31
      - type: decision
        ref: architecture-review-221

  scope:
    projects:
      - billing-service
      - identity-service
    branches:
      - pull-request
      - main
    code: production-new-code

  configuration:
    control_id: REL-COVERAGE-NEW
    before:
      threshold_percent: 75
      gate_action: warning
    after:
      threshold_percent: 80
      gate_action: blocking

  approval:
    proposed_by: team-quality
    approved_by:
      - engineering-owner
      - qa-owner
    approved_at: 2026-12-14T14:00:00+07:00

  timing:
    recorded_at: 2026-12-14T10:00:00+07:00
    planned_effective_at: 2026-12-15T09:00:00+07:00
    applied_at: 2026-12-15T08:30:00+07:00
    effective_from: 2026-12-15T09:00:00+07:00

  implementation:
    config_revision: cfg-104
    deployment_id: deploy-551
    commit: 4e92a1b

  validation:
    status: passed
    checks:
      - config-readback
      - coverage-fixture
      - gate-condition

  rollback:
    change_ref: CFG-2026-0143
    trigger: unexpected gate failures above agreed threshold
~~~

This example only illustrates data organization. Do not use example names, IDs, or timestamps as real data. Actual change records must link to organizational identity systems and real evidence.

### 8.1. Separating Planned Time and Actual Time

In the example, planned effective time is 09:00. Configuration was deployed at 08:30, yet the gate began enforcement at 09:00. If deployment failed and only succeeded at 09:20, actual effective time must be updated to 09:20 with evidence; do not keep 09:00 merely because it was originally scheduled.

### 8.2. Never Store Secrets in Change Records

Do not write tokens, passwords, private keys, or credential values into records. Reference only secret names or secret management systems when needed. Change records must carry full audit context without becoming stores for sensitive data.

## 9. Recording Changes by Configuration Category

Different change types require different evidence and impact checks.

### 9.1. Rule or Quality Profile Changes

Record:

- Rule ID and analyzer version.
- Before/after profiles.
- Before/after parameters.
- Language/framework and source scope.
- Rationale for enabling/disabling or modifying the rule.
- Fixtures or sample findings used for verification.
- Expected impact on finding counts, severities, and runtime.

If a rule is disabled due to false positives, save triaged findings and rationale. If a rule is replaced by a new rule, document the mapping between old and new rules so history remains intact.

### 9.2. Quality Gate Changes

Record:

- Before/after gate conditions.
- Metrics and metric definitions.
- Thresholds, operators, and units.
- Scope (new code or whole branch).
- Failure action: warning, block merge, or block release.
- Approvers and effective time.
- Simulation results across representative PRs/analyses.

Gate changes must be announced prior to taking effect if they can impact merge workflows. Do not alter gates mid-release without a plan and accountable owner.

### 9.3. Source Scope and Exclusion Changes

Record added/removed patterns, purpose, affected files/modules, and before/after counts. Broad exclusions can reduce finding counts without improving code. Check the actual list of excluded files and obtain owner approval.

### 9.4. New-Code Baseline Changes

Record:

- Old and new baselines.
- Reference branch, version, or date.
- Rationale for change.
- Commit/analysis serving as the milestone.
- Which findings/metrics are reclassified.
- Impact on quality gates.

Never shift baselines just to move hard-to-fix findings out of the new-code period. If changed due to release/versioning or branching models, explicitly state the logic and effective date.

### 9.5. Scanner or Analyzer Upgrades

Record old/new versions, compatibility changes, plugins, rule behavior, report formats, runtime requirements, and benchmark results. Run fixture/conformance tests and compare on the same revision when possible. If semantics change, mark a transition point in trends.

### 9.6. Exception or Suppression Changes

Record the relevant finding/control, rationale, exception type, scope, approver, mitigation, review date, and expiry. Upon renewal, create a new decision or renewal event with justification; never extend expiry without review.

## 10. Linking Change Records to Each Analysis

To explain a scan result, you must know the exact configuration set applied to that analysis.

Each analysis should store or reference:

- Analysis ID.
- Project, branch, and commit SHA.
- Scanner/analyzer version.
- Quality profile and rule set revision.
- Quality gate revision.
- Source scope/exclusion revision.
- New-code baseline ID.
- Coverage/metric definition version.
- Change IDs active at the time of analysis.
- Analysis start and completion timestamps.

A linked record might look like:

~~~yaml
analysis:
  id: analysis-8f31
  revision: 4e92a1b
  analyzed_at: 2026-12-15T09:12:00+07:00
  configuration:
    policy_version: 7
    profile_revision: profile-22
    gate_revision: gate-104
    scope_revision: scope-18
    baseline_id: baseline-release-2026-12
  changes_effective:
    - CFG-2026-0142
~~~

Illustrative example only. If multiple change records are active simultaneously, store the complete list of relevant IDs or an immutable config bundle revision traceable back to those changes.

### 10.1. Do Not Store Only Profile Names

A profile name can stay unchanged while internal rules or parameters change. Store revisions, versions, or snapshots/hashes of the actual configuration. Likewise, a quality gate named "Default" can have different conditions over time.

### 10.2. Linking to Findings and Dashboards

When a finding appears or disappears after a change, triagers can inspect:

1. Before and after analyses.
2. Corresponding commit SHAs.
3. Active change records.
4. Rule/profile/gate diffs.
5. Rationale and approval evidence.

This clarifies whether findings changed due to code, rules, scope, or baselines.

## 11. Controlling Emergency Changes

Sometimes immediate changes are needed to resolve incidents—for instance, a scanner blocking all PRs due to a config bug or a new rule producing widespread false positives. Emergency procedures can be streamlined without erasing audit trails.

An emergency change record still requires:

- Rationale and related incident.
- Minimal change scope.
- Implementer and approver per emergency policy.
- Start time and planned end time.
- Mitigations during the active window.
- Recovery or replacement plan.
- Post-hoc review and supplemental approval if required by process.

For example, temporarily switching a misbehaving blocking rule to warning in one repository can limit blast radius. Record the repository, rule, short expiry, owner, and re-verification plan. Do not turn off the entire quality gate if only one rule is malfunctioning.

After the incident, run a post-change review: was the scope appropriate, were any controls lost, what was the actual effective duration, and what root cause needs fixing?

## 12. Rollback Is Also a Change With History

Rollbacks must never delete or edit prior change records. A rollback is a new event linked to the reverted change.

A rollback record needs:

- Rolled-back Change ID.
- Rationale and evidence triggering the rollback.
- Configuration to restore.
- Approval timestamp and actual restoration timestamp.
- Implementer.
- Post-rollback verification results.
- Analyses impacted while the faulty configuration was active.
- Follow-up actions to prevent recurrence.

### 12.1. Restoring Values Does Not Erase History

If a gate threshold moved from 75% to 80% and was then rolled back to 75%, history must show three phases:

1. 75% gate active prior to the change.
2. 80% gate active during the recorded window.
3. 75% gate active again after rollback.

Never rewrite the old record to say "75% was always active." Doing so destroys the ability to explain PRs evaluated under the 80% gate.

### 12.2. Reviewing Analyses During the Change Window

If the new configuration was defective, identify analyses that used it. You may need to re-run analysis on relevant revisions once fixed. Clearly mark which results are superseded and which remain historical evidence.

## 13. Storing Audit Trails and Ensuring Integrity

An audit trail must show who did what, when, in what scope, and with what outcome.

Store:

- Change ID and parent/superseding/rollback links.
- Proposer, reviewer, approver, and implementer.
- Recorded, approved, applied, and effective timestamps.
- Before/after diffs or config snapshots.
- Evidence references.
- Commit/deployment/config revisions.
- Validation results.
- Status transitions and reasons.

### 13.1. Edit Permissions

Not everyone with code commit rights should be able to alter quality gates or organization-wide policies. Partition permissions by risk:

- Module owners can propose module scope changes.
- Policy owners approve controls and thresholds.
- Security owners approve security control changes or accepted risks.
- Platform owners deploy scanner/server configurations.
- Auditors or authorized roles can read history and evidence.

### 13.2. Immutable or Traceable History

Use version control, audit logs, or change management systems with history. If a platform allows editing records, preserve prior versions and log who edited, when, and why. Never rely solely on a current config file to reconstruct overwritten history.

### 13.3. Retention and Accessibility

Retain change records and evidence at least as long as required by audit/engineering policy. Links to dashboards or artifacts must have matching retention. If artifacts expire, keep essential metadata or snapshots to still explain past decisions.

Keep secrets, personal data, or sensitive source snippets out of audit records unless necessary. Use access-controlled references.

## 14. Detecting Configuration Changes Without Change Records

A common risk is server configuration being edited directly outside the repository. This creates drift and obscures who made the change.

Detect it by:

- Periodically exporting actual configuration and comparing against policy/config-as-code.
- Comparing profile/gate revisions against approved versions.
- Monitoring scanner server audit events.
- Alerting when rules, parameters, or exclusions change outside deployment pipelines.
- Checking config hashes at analysis time.
- Reconciling active change IDs against deployment records.

When an unrecorded change is detected:

1. Capture the current snapshot and detection timestamp.
2. Identify the actor via audit logs if available.
3. Assess affected scope and analyses.
4. Create a corrective change record explicitly noting post-hoc discovery.
5. Restore approved configuration or approve the change through proper channels.
6. Add controls to prevent out-of-band edits.

Never fabricate a rationale or backdate approvals. If the exact actor or time cannot be determined, mark it `unknown` and document investigation limits.

## 15. Reporting Impact of Changes Over Time

Quality dashboards should support marking configuration milestones so viewers understand trends.

Example:

| Time | Change | Impact to interpret |
| --- | --- | --- |
| 01/12 | Enabled extra security rules | Security findings may rise due to broader rule coverage. |
| 05/12 | Modified source exclusions | LOC and total findings may shift due to scope. |
| 10/12 | Changed new-code baseline | New/existing classification shifted. |
| 15/12 | Coverage threshold raised 75% to 80% | Gate pass rate may fall even if actual coverage stays flat. |
| 20/12 | Upgraded analyzer version | Findings and processing time may change. |

These are illustrative examples. Dashboards should place markers linked to Change IDs, effective times, and config revisions. Readers can filter trends before/after changes and open records to see rationale.

### 15.1. Do Not Attribute Every Fluctuation to Source Code

When finding counts rise, check:

- Source diffs and commits.
- Rule/profile changes.
- Scope/exclusion changes.
- Scanner/analyzer upgrades.
- Baseline/new-code definitions.
- Issue lifecycle and deduplication.

When metrics rise or fall, check formulas, denominators, report mappings, and source scope. If semantics changed, mark a discontinuity instead of plotting incomparable data as one continuous trend.

### 15.2. Controlled Before/After Comparisons

To evaluate a change, pick an appropriate revision or cohort and hold other factors steady when possible. For instance, to measure a new threshold's impact, replay representative analyses using old and new gates on identical input findings/metrics. Do not alter thresholds, source scope, and analyzers at the same time if the goal is isolating threshold impact.

## 16. Common Mistakes

**Recording only merge dates:** configuration may deploy and take effect later. Record approved, applied, and effective times separately.

**Writing vague rationales:** readers cannot understand what problem drove the change. Link specific findings, incidents, metrics, or decisions.

**Not storing before/after values:** hard to tell exactly what changed. Keep diffs or versioned snapshots.

**Backdating records to match deployment dates:** corrupts audit trails. Keep true recorded time and actual effective time as distinct fields.

**Using timestamps without time zones:** teams disagree on when changes took effect. Use ISO 8601 with offsets or UTC.

**Treating approval as deployment:** sign-off does not prove configuration was applied. Save deployment/config revisions and readbacks.

**Changing gates without simulating impact:** can block PRs en masse unexpectedly. Test on representative analyses and announce ahead of time.

**Adding exclusions without counting dropped files:** can accidentally exclude an entire source tree. Check scope and file counts before/after.

**Changing baselines without recording rationale:** findings get reclassified and trends lose meaning. Save old/new baselines, commits, and effective times.

**Rolling back by deleting commits/change records:** erases history for analyses that used that config. Create a rollback event linked to the original change.

**Editing servers directly out-of-band:** policy-as-code and actual configuration diverge. Monitor drift and audit events.

**Not linking changes to analyses:** impossible to know which policy governed a PR. Store config revisions/change IDs in analysis metadata.

## 17. Checklist for Every Configuration Change

- [ ] Has a unique Change ID and clear descriptive title.
- [ ] Rationale states the problem, goal, and concrete evidence.
- [ ] Scope clearly specifies project, repository, branch, module, and analysis type.
- [ ] Configuration area identified: rule, profile, gate, scope, baseline, scanner, or exception.
- [ ] Before/after values and diffs are traceable.
- [ ] Impact on findings, metrics, CI, and merge flow assessed.
- [ ] Appropriate proposer, reviewer, approver, and implementer assigned.
- [ ] Recorded time, approved time, applied time, and effective time distinguished.
- [ ] Timestamps include time zones or are stored in UTC.
- [ ] Effective from/until defined if the change is time-bound.
- [ ] Rollouts by environment/cohort have separate application records.
- [ ] Appropriate validation, fixtures, or test analyses executed.
- [ ] Deployment ID, commit SHA, or config revision saved.
- [ ] New analyses link to active policy/profile/gate/scope revisions.
- [ ] Dashboards include markers to interpret before/after trends.
- [ ] Exceptions specify owner, approver, mitigation, and expiry.
- [ ] Rollbacks create new change records and preserve original history.
- [ ] Actual configuration reconciled against authoritative sources.
- [ ] Out-of-band edits detected and addressed.
- [ ] Change records and evidence have appropriate retention and access controls.

Recording change rationale and effective time enables teams to explain accurately why continuous inspection results changed and which policy applied to each analysis. When change records capture before/after states, evidence, approvers, timestamps, scope, and config revisions, configuration history becomes part of quality evidence. That supports audits, incident investigation, metric comparisons, and rollbacks without losing track of past decisions.
