# Tracking Security Requirement Changes

## 1. Lesson Objectives

Security requirements keep evolving as products add features, threat models update, architectures shift, or tests expose invalid assumptions. If teams merely overwrite phrasing in current documents, implementers and assessors cannot tell what changed, why it changed, or which releases satisfy it.

**Tracking security requirement changes** means maintaining a traceable history from old requirements to new ones, alongside rationale, impacts, approval decisions, implementation work, and matching verification evidence.

In the Security Requirements module, this process keeps authentication, authorization, data, logging, and recovery requirements linked to risks, architecture, and test criteria across the development lifecycle.

After finishing this lesson, you can:

- Manage requirement identifiers, versions, and effective scopes.
- Distinguish editorial edits from changes in protective meaning.
- Build change records and analyze impact on related components.
- Determine which evidence stays valid and which needs adding or re-running.
- Reconcile approved requirements against live releases.
- Handle scope changes, splits/merges, deployment rollbacks, and emergency changes while preserving history.

Identifiers, statuses, deadlines, and record structures in this lesson are internal examples. Organizations must define suitable conventions rather than treating them as a mandatory standard.

## 2. Why Storing Only the Latest Version Is Insufficient

Suppose an initial requirement states:

> Users holding export permission may create data export jobs for their own tenant.

Later, the team discovers users can lose permission while a job stays queued. The requirement is expanded so the worker checks permissions at execution time and the system checks permissions when starting file downloads.

If you simply replace the old paragraph with the new one:

- The API team might think checking at job creation still suffices.
- The worker team might not know they need changes.
- Old test results stay green despite never testing permission revocation.
- Running releases are indistinguishable from releases intended to meet the new requirement.
- Approvers lose sight of which risk drove the change.

A useful history must connect this chain:

```text
Change source / new finding
             |
             v
Affected risks and assumptions
             |
             v
Old requirement -> diff -> new requirement
             |
             v
Design + implementation tasks + tests
             |
             v
Versioned evidence + release decisions
             |
             v
Actual status across environments
```

Change tracking is not just knowing "who edited this line." It must establish the security meaning of the edit and what follow-up work is required.

## 3. Which Artifacts Need Version Management?

### 3.1. Requirement Identifiers and Requirement Revisions

A requirement needs a stable ID, such as `SEC-REQ-017`. Its content can have multiple revisions: `rev-1`, `rev-2`, `rev-3`.

- **Identifier** answers: which requirement are we referring to?
- **Revision** answers: which exact requirement content at which point in time?
- **Effective scope** answers: which components, environments, and milestones does that content apply to?

Never reuse a retired requirement's ID for another purpose. Doing so risks mis-linking old test results or past decisions.

Using software semantic-versioning schemes is optional. What matters is clear conventions, no silent edits to approved content, and retrievable historical revisions.

### 3.2. Distinguishing Version Types

| Artifact | Example | Meaning |
| --- | --- | --- |
| Requirement revision | SEC-REQ-017 rev-2 | Concrete content of a single requirement. |
| Approved requirement baseline | REQ-BASE-2026-11-A | Exact list of requirements and revisions selected for a scope. |
| Design revision | DEC-AUTHZ-08 rev-3 | Architectural decision used to fulfill requirements. |
| Software build or release | build-218, release-12 | Concrete deployable software unit. |
| Verification run | VERIFY-017-06 | Testing or review activity across a defined scope. |
| Environment configuration | prod-config-42 | Configuration affecting runtime control effectiveness. |

A commit containing doc edits does not prove the app deployed the new behavior. A build containing code fixes also does not prove target configs and all access paths comply.

In this lesson, an **approved requirement baseline** is a snapshot of requirements and revisions at a point in time for a specific scope. This differs from a **control baseline**, which is a foundational control set used as input to select and specify requirements.

### 3.3. Current Documents vs. Decision History

You can provide a current-state view for easy lookup. Still, preserve access to:

- Content of every approved revision.
- Meaningful diffs across revisions.
- Change reasons and sources.
- Proposers, reviewers, and decision-makers.
- Effective milestones and exception cases.
- Revision-matched verification evidence.

Do not force readers to reconstruct entire decisions from hundreds of punctuation commits.

## 4. Classifying Changes Before Impact Analysis

### 4.1. Editorial Changes

Fixing typos, standardizing terminology, or formatting tweaks may leave requirement meaning unchanged.

Example:

> "administator account" → "administrator account".

History is still needed, yet review and verification can be lighter if reviewers confirm required behavior did not shift.

### 4.2. Changes in Meaning or Protection Scope

The following edits can directly affect implementation and evidence:

- Changing "should" to "must."
- Adding or dropping a user group, endpoint, worker, or environment.
- Altering session lifetimes, revocation latency, or data retention periods.
- Changing trusted identity sources.
- Adding mandatory behavior when dependencies fail.
- Changing acceptance criteria or proof methods.
- Adding or removing an exception.
- Shifting assumptions about where controls execute.

For example, editing "all APIs" to "all public APIs" can shrink protection scope. Do not treat that as clarifying prose if internal APIs remain reachable by untrusted actors.

### 4.3. Technical Changes Keeping Requirements Intact

A service migrating from one authorization enforcement mechanism to another may keep the same mandatory behavior. Even if requirement wording stays unchanged, the team must still re-assess design, integration, and evidence.

Conversely, revised requirement text does not always force code changes if current implementation already satisfies it. That conclusion requires evidence for the new scope.

Therefore distinguish:

- **Requirement change:** what the system must meet changes.
- **Fulfillment change:** design, code, or config changes.
- **Assessment basis change:** risk info or evidence changes.

All three can trigger reviewing traceability links.

## 5. Minimum Change Record

A change record should let someone absent from meetings understand the decision:

| Field | Content to Record |
| --- | --- |
| Change ID | Unique identifier, e.g., CR-042. |
| Target and revisions | Related requirement, baseline, or design. |
| Before and after | Meaningful delta, not just filenames. |
| Source and rationale | Threat modeling, incident, business request, test, or confirmed obligation. |
| Related risks | Which scenarios appear, rise, drop, or stay unaddressed. |
| Scope | Services, data flows, subject groups, environments, and releases. |
| Impact analysis | Architecture, data, code, config, operations, tests, and evidence. |
| Decision | Approved, changes requested, rejected, or superseded by alternative. |
| Accountability | Change owner, implementers, verifiers, and risk decision-maker if needed. |
| Effective conditions | Target milestone, migration plan, exceptions, and release gates. |
| Execution links | Tasks, design decisions, tests, evidence, and deployments. |
| Closure conditions | Outcomes required before concluding the change is complete. |

"Customer wants better security" is too broad a reason. Record specifically that the feature opened to multiple tenants, permissions can revoke while jobs wait, and the old mechanism missed execution time.

If driven by an external obligation, have the owner confirm content, scope, and effective dates. Never assume a "compliance" label carries identical meaning across every system.

## 6. Impact Analysis Along the Traceability Chain

Impact analysis starts from changed behavior and scope, then walks linked artifacts. Do not just grep for requirement IDs and assume places omitting the ID are unaffected.

### 6.1. Questions to Answer

1. Which assets, subjects, and threat scenarios change?
2. Which trust boundaries or architectural assumptions no longer hold?
3. Which components enforce controls and which could bypass them?
4. Are existing data, sessions, tokens, jobs, or files affected?
5. Do shared controls and suppliers support the new behavior?
6. Which tests stay valid, which need edits, and which must be added?
7. Which evidence stays valid for the old scope and which is insufficient for the new scope?
8. Do migration and rollback create unprotected windows?
9. Who needs to know, approve, or implement the change?

### 6.2. Illustrative Impact Matrix

| Changed Requirement Domain | Artifacts Often Needing Inspection |
| --- | --- |
| Authentication | Identity providers, token types, verification keys, active sessions, account recovery flows, and fallback logins. |
| Authorization | Permission matrices, tenant sources, permission caches, APIs, workers, queued jobs, exports, and download paths. |
| Data | Transit paths, databases, file stores, snapshots, backups, temp data, key usage rights, and deletion lifecycles. |
| Logging | Event emitters, event schemas, collectors, read rights, retention periods, investigative queries, and alerts. |
| Recovery | Backup frequency, copy usability, keys and configs to restore, service dependencies, drill scenarios, and metrics. |

Not every change impacts all artifacts. For unaffected items, record clear rationale so reviewers see why.

### 6.3. Watching Pre-Existing State

A new requirement can work properly for newly created requests while leaving old paths open through existing state:

- Sessions issued before policy change still grant access.
- Workers process queued jobs using stale permission snapshots.
- Already-issued download links keep working outside new check paths.
- Older backups fail newly required data-protection mechanisms.
- New log rules do not scrub sensitive data logged previously.

Change records must decide whether to retain, migrate, revoke, or purge each existing state type. Never assume deploying new code handles all live data and existing access rights.

## 7. End-to-End Change Tracking Workflow

### Step 1: Intake and Identify

Create change ID, link discovery source, and assign owner. Record current requirement revision before editing.

### Step 2: Describe Diff and Classify

Write clear before/after behavior. Classify as editorial, meaning change, scope change, or fulfillment change. Classification informs review rigor, not a shortcut to skip checks.

### Step 3: Analyze Impact and Risk

Walk from assets, threats, and requirements through design, implementation, testing, and operations. Record unknowns; run time-boxed spikes before committing approaches when needed.

### Step 4: Decide and Set Effective Milestones

Authorized persons decide new content, scope, migration rules, and residual risk. Approved content does not mean all environments comply yet.

### Step 5: Create Revision and Update Links

Save new requirement revision and update design–test–release links. Preserve old revisions for lookup. If a release baseline was locked, create a new baseline or log a controlled change per convention.

### Step 6: Implement and Verify

Apply changes across code, configs, and procedures. Verify new behavior, alternate paths, and regression on preserved behaviors.

### Step 7: Reconcile Against Actual Deployment State

Record which builds deployed, which configs are active, and which scopes still run old mechanisms. During partial rollouts, never merge all environments into a single "done" state.

### Step 8: Close per Defined Conditions

Close only when target outcomes in change scope are proven, remaining items have owners and valid decisions, and linked records are updated.

Rejected or superseded changes still keep history and reasons. Never delete records merely because they did not deploy.

## 8. Running Example: Permission Revocation for Data Export

### 8.1. Initial Requirement and New Finding

A profile service has a job-creation API, queue-processing worker, and file download path.

Revision `SEC-REQ-017 rev-1` specifies:

> Only users holding profile export permission within their tenant may create export jobs.

Old tests proved the condition at job creation. Later, threat modeling adds a scenario:

> A user creates a job while authorized, loses permission while queued, yet the worker still exports data using permissions captured at job creation. The user keeps downloading files via the issued link.

Change source is recorded as `RISK-REVOKE-04`, with change proposal `CR-042`.

Key point: old evidence is not necessarily wrong. It proved a narrower scope than what the system now needs to protect.

### 8.2. New Revision Content

Revision `SEC-REQ-017 rev-2` adds:

1. Check permissions by subject, action, tenant, and resource at job creation.
2. Worker checks requester's permissions before reading data to export and before publishing results.
3. Each download start must check permissions per applied policy.
4. Permission decisions must reflect revocation within at most 60 seconds from successful recording of the revocation event at the authoritative permission source.
5. Absent valid permitting grounds per policy, the operation must be denied.
6. Maintain no alternate download path permitting bypassing the committed revocation limit.

The 60-second limit is an example design assumption to evaluate against sync latency, cache, and download mechanisms. It does not mean instant revocation everywhere.

Scope here covers decisions for new operations at stated check points, including starting a download. The requirement does not claim recalling already-transferred data or instantly cutting an already-started valid download stream. If needed, specify that scope and mechanism separately.

Clarifying bounds avoids claiming broader protection than architecture can prove.

### 8.3. Security-Significant Differences

| Aspect | rev-1 | rev-2 |
| --- | --- | --- |
| Check timing | At job creation | Job creation, worker pre-read and pre-publish, download start. |
| Permissions used | Permissions at job creation | Permissions reflecting revocation within defined limit. |
| Queued job state | Not fully specified | Do not trust permission snapshots over mandatory checks. |
| Download path | Not clearly covered | No bypass paths exceeding revocation limit. |
| Test focus | Valid and denied job creation | Adds revocation, caches, old jobs, and download paths. |

This alters meaning and scope, so it cannot be treated as terminology cleanup.

### 8.4. Impact Analysis

| Component or State | Work to Consider |
| --- | --- |
| Job creation API | Retain existing checks; bind identity, tenant, and data scope in job payload. |
| Queue and worker | Do not rely solely on roles stored in job; add check points and handle denied jobs. |
| Permission source and cache | Prove revocation propagation meets 60-second limit; check disconnects or stale data. |
| File store and download path | Block direct downloads skipping checks; evaluate all capability-bearing links. |
| Queued jobs | Define re-checking at execution and how denied results are logged. |
| Existing files, issued links | Block old access paths or plan migration before claiming rev-2 compliance. |
| Audit | Correlate revocation events, permission decisions, and jobs without logging tokens or secret links. |
| Testing | Add timing checks, stale-state checks, multi-enforcement-point tests, and fault cases. |

A capability-bearing download link can keep working without re-querying the permission system. Shortening link TTL alone does not prove the 60-second limit; check actual TTLs, issuance timing, and alternative paths.

Likewise, hiding the export button or halting new job creation does not invalidate existing files and links.

### 8.5. New Test Criteria

Add cases:

- **TC-017-01:** Valid subject creates and completes a job in the right tenant.
- **TC-017-02:** Subject swapping resource ID to another tenant is denied.
- **TC-017-03:** Permission revoked before worker starts; once past revocation limit, worker reads no data for that job.
- **TC-017-04:** Permission revoked mid-processing; at result-publishing past revocation limit, results are not published to the unauthorized subject.
- **TC-017-05:** New download started more than 60 seconds post-revocation must be denied.
- **TC-017-06:** Jobs created under old revision still pass mandatory checks when processed under rev-2 scope.
- **TC-017-07:** Direct download paths and old links cannot bypass new policy after cutover is declared complete.
- **TC-017-08:** Absent a valid permission decision, operations must not silently allow via stale snapshots.

Measurements must correlate revocation timestamps at the permission source with decision timestamps at components. When spanning clocks across systems, account for clock skew and suitable measurement methods.

These cases feed the verification plan; they are not yet passing evidence.

### 8.6. Compact Change Record

This structure illustrates documentation content, not live system config:

```yaml
change_id: CR-042
requirement_id: SEC-REQ-017
from_revision: rev-1
to_revision: rev-2
change_type: SECURITY_SEMANTICS_AND_SCOPE
source:
  risk_id: RISK-REVOKE-04
  activity: Export flow threat modeling
reason: Permissions can revoke while jobs and download links still exist
affected_scope:
  - Job creation API
  - Export worker
  - File download service
  - Permission cache
  - Existing jobs and links
target_release: release-11
verification_refs:
  - TC-017-01
  - TC-017-02
  - TC-017-03
  - TC-017-04
  - TC-017-05
  - TC-017-06
  - TC-017-07
  - TC-017-08
decision_state: APPROVED
delivery_state: IMPLEMENTING
evidence_state: PENDING
```

APPROVED means only that the change content is accepted. IMPLEMENTING and PENDING show the system is not yet confirmed compliant with the new revision.

## 9. Managing Evidence When Requirements Change

### 9.1. Evidence Must Be Interpreted in Exact Context

A verification result must show:

- Requirement and revision evaluated.
- Software build or design document inspected.
- Environment, configuration, and relevant dependencies.
- Method, test cases, and test data.
- Timestamp, outcomes, limits, and executor or reviewer.

Never attach a single file named "security-test-pass" to every requirement revision.

### 9.2. Deciding to Keep, Supplement, or Redo

| Evidence Type | How to Review After Change |
| --- | --- |
| rev-1 evidence checking job-creation permissions | Keep as history for tested scope; do not use alone to prove rev-2. |
| Unchanged permission model table | Reusable if impact analysis confirms still valid; log rationale and extra checks needed. |
| Tests on old build | Valid for that build; using for new builds requires identifying invariants and acceptance basis. |
| Worker tests lacking revocation cases | Must add suitable cases, not just relabel revision on old report. |
| Changed cache config | Re-examine revocation latency and failure behavior evidence. |
| Recovery drills | Re-evaluate when targets, data, keys, or recovery architecture change. |

Do not discard all old evidence after every typo fix. Equally, never assume evidence stays sufficient merely because the requirement ID stayed constant.

Re-verification scope must follow impacts and dependencies. In shared permission libraries, a small change can affect many flows, prohibiting testing only the just-edited endpoint.

### 9.3. Evidence Status as a Separate Dimension

Statuses can include:

- Valid for revision and scope under review.
- Insufficient for new requirement parts.
- Needs re-evaluation due to dependency changes.
- Superseded for current assessment while keeping history.
- Failing.

An old PASS is never rewritten to FAIL just because a new revision added criteria. Keep historical results and note they do not prove new criteria. If old evidence is found genuinely wrong or misgenerated, log a correction and reason rather than silently altering it.

## 10. Reconciling Requirements Against Releases and Environments

At any point, multiple software versions may run concurrently. Change tracking must represent that reality.

| Scope | Reconciled Requirement Revision | Status to Display |
| --- | --- | --- |
| Production release-10 pre-cutover | SEC-REQ-017 rev-1 | Old evidence covers only rev-1; new risk logged with handling decision. |
| Staging release-11 | SEC-REQ-017 rev-2 | Verifying new criteria and migration states. |
| Production post-successful cutover | SEC-REQ-017 rev-2 | Bound to actual build and config evidence, not just staging results. |
| Unmigrated components | Actual version and limits | Record gaps, locked scope, or active exceptions. |

When a new requirement must take effect is a distinct decision based on risk and applicable constraints. Never mark all running builds non-compliant the instant a draft opens; nor use future release dates to delay a risk needing earlier mitigation.

If temporarily disabling exports on release-10, check job intake, worker, and existing links. If old links still read data, disabling the feature alone has not eliminated the risk.

### 10.1. Partial Rollouts

When API and worker update at different times, verify:

- New components stay compatible with old state or messages.
- Old components do not ignore new fields or rules.
- Whether any window leaves an access path unchecked.
- Required deployment order, data migrations, or feature locks.
- When sufficient evidence exists to declare the whole flow compliant.

"Deployed to 80% of instances" does not tell whether the remaining 20% handle sensitive traffic or jobs.

### 10.2. Deployment Rollbacks

Rolling back code does not roll back security requirement decisions.

If the new release introduced a mandatory gate the old code lacks, rollback plans need protective measures: locking affected features, maintaining independent control layers, or using other properly authorized measures.

Never delete a new requirement revision to make a rolled-back build look compliant. Records must accurately show state, rationale, and residual risk.

## 11. Separating Status Dimensions to Avoid Misreporting

A single "Done" label easily hides distinct steps.

| Status Dimension | Examples | Question Answered |
| --- | --- | --- |
| Change decision | Proposed, Approved, Rejected, Superseded | Do we agree with the proposed content? |
| Implementation | Planned, Implementing, Deployed | How far along is technical work? |
| Verification | Pending, Passed, Failed, Partial | Does sufficient evidence exist for scope? |
| Applicability | Future scope, Effective, Retired | To which scope and milestone does it apply? |
| Exceptions | None, Active, Expired | Are unmet parts accepted under conditions? |

Status names may differ, but definitions and transition rules must be clear.

For example, a change might be Approved, Deployed to staging, Partially Passed, and not yet Effective in production. Collapsing all into "Done" misleads operations into thinking production is protected.

Change-record closure conditions must state scope. Closing only the specification portion requires saying so while linking open implementation tasks—never report the entire security change complete.

## 12. Splitting, Merging, Superseding, and Retiring Requirements

### 12.1. Splitting an Overly Broad Requirement

Suppose SEC-REQ-030 asks to "log audit events for all sensitive operations," which is too broad to build and test. The team splits it into:

- SEC-REQ-031: audit permission changes.
- SEC-REQ-032: audit data exports.
- SEC-REQ-033: audit security config changes.

Preserve links from each new requirement back to the original, while remapping risks, designs, tests, and evidence. Do not merely mark the original superseded and abandon old trace links.

Superseding may apply only to new requirement sets. Older releases still keep links to the SEC-REQ-030 revision they were evaluated against.

### 12.2. Merging Duplicate Requirements

When merging, check easily lost differences:

- Scope and target subjects.
- Numeric thresholds or deadlines.
- Failure behavior.
- Obligation sources and accountable owners.
- Test criteria.

Two requirements both mentioning "strong authentication" are not duplicates if one covers administrators and the other covers machine accounts.

Keep old IDs as references to the superseding requirement. Do not transfer all evidence to the merged requirement without assessing coverage.

### 12.3. Retiring Requirements

A requirement ceases applying when the related feature or asset genuinely leaves scope. Grounds, milestones, and evidence are needed.

For instance, retiring the data-export UI does not retire file-protection requirements if storage still holds downloadable files. Likewise, dropping a primary database does not erase requirements on retained backups and archived data.

Retiring for current scope does not mean erasing history. If the feature reopens, determine applicable requirement versions before permitting operation.

## 13. Emergency Changes and Post-Incident Recording

During an incident or active exploit, teams may need to lock endpoints, revoke sessions, or block an access path before finishing full paperwork.

Emergency change workflows should allow swift action under defined authority while capturing at minimum:

- Timestamp, executor, and action scope.
- Risk or event driving the action.
- Code, config, or access permissions altered.
- How containment effect was verified.
- Business impact, limits, and next steps.

Once stabilized, complete impact analysis, requirement revisions, regression testing, and long-term decisions. Temporary measures must never silently become official design.

For example, temporarily disabling exports stops new jobs, yet existing download links need separate assessment. Containment evidence must reflect exact controlled portions.

Never fabricate history as though an emergency change were fully pre-reviewed. Record true sequence of events, decision-makers, and subsequent post-hoc review.

## 14. Tooling Support and Protecting History Integrity

Version control, issue trackers, test management tools, and release records can work together. Everything does not have to sit inside one tool.

### 14.1. Linking Conventions

A helpful structure:

```text
CR-042
  -> SEC-REQ-017 rev-2
  -> RISK-REVOKE-04
  -> DEC-AUTHZ-08 rev-3
  -> WORK-API-18 / WORK-WORKER-09 / WORK-DOWNLOAD-12
  -> TC-017-01 ... TC-017-08
  -> VERIFY-017-06
  -> release-11 + corresponding deployment config
```

IDs are illustrative. Value lies in traversing bidirectionally from one artifact to related ones.

Links must point to concrete revisions whenever artifacts evolve. A link always opening "latest" cannot establish what was approved at an earlier milestone.

### 14.2. Useful Automated Checks

Automation can catch:

- Approved requirements missing owners or revisions.
- Meaning changes lacking decision records.
- Test links pointing to nonexistent requirements.
- Releases missing reconciled requirement sets and configs.
- Changes in shared components lacking impact assessments.
- Expired exceptions or missing closure evidence.
- Superseded requirements still having active implementation tasks against old text.

These checks spot missing records. They do not prove requirement content is right or the system is secure.

If alerting when code edits touch authorization regions, alerts should trigger impact reviews. Do not assume every edit in that region invalidates all evidence automatically.

### 14.3. Edit Permissions and Decision History

Control who can propose, approve, and edit decision records. For major changes, separate execution and review roles per process and risk level.

Approved history must be protected against arbitrary edits or deletion. On errors, add a linked erratum citing old version, reason, and author; never overwrite silently so readers miss the change.

Records can contain sensitive info on architecture or weaknesses. Store only needed data, control access permissions, and enforce proper retention. Never paste passwords, tokens, secret keys, or live customer data into diffs or evidence absent genuine need and proper handling.

The goal is trustworthy, usable history—not storing every detail indefinitely.

## 15. Evaluating Change-Tracking Quality

Useful indicators to watch:

- Approved changes lacking full-scope impact analysis.
- New requirements unlinked to designs and verification plans.
- Running releases lacking identified applicable requirement sets.
- Evidence reused for a new revision without suitability decisions.
- Shared components modified without reviewing dependent systems.
- Records closed while implementation or verification items stay open without decisions.
- Retired requirements whose related state, files, or access rights persist.

Read indicators alongside risk and scope. High counts of change records do not prove strong management; they may reflect task-splitting habits or document churn.

A practical spot check is picking a random production requirement and answering:

> Which revision currently applies, why was it chosen, which components enforce it, and what evidence shows the current deployment complies?

If assembling history requires asking multiple people or only the latest doc is findable, the trace chain has gaps.

## 16. Common Mistakes

| Mistake | Consequence | Correction |
| --- | --- | --- |
| Saving only current version | Cannot reconstruct old decisions and scopes | Keep approved revisions, diffs, and change sources. |
| Treating all edits as editorial | Semantic changes skip impact analysis | Compare before/after behavior, targets, thresholds, and fault cases. |
| Using commits as entire history | Has text diffs but lacks rationale and risk decisions | Link commits to change records and requirements. |
| Testing only just-edited component | Misses bypass paths and shared dependencies | Analyze across data flows and control enforcement points. |
| Relabeling old reports to new revisions | Evidence fails to cover new criteria | Re-assess suitability and supplement verification. |
| Collapsing Approved, Deployed, and Passed | Readers mistakenly think system complies | Separate decision, implementation, verification, and effective statuses. |
| Ignoring existing jobs, sessions, and links | New controls bypassed via live state | Plan migration, revocation, or blocking properly. |
| Deleting new requirements on rollback | Hides unmet risk | Keep requirements and log protective decisions during rollback. |
| Deleting superseded requirements | Breaks links to old releases and evidence | Keep superseding references and historical scope. |
| Closing records without checking target env | Doc outcomes diverge from live operations | Reconcile builds, configs, and real evidence. |

## 17. Practice Exercise: Changing Recovery Objectives

A service applies SEC-REQ-040 rev-1:

> In a primary database loss scenario, the recovery data point is at most 24 hours prior to the incident timestamp.

The service has daily backups and a drill report from an old release. Following business changes, an authorized person approves a new goal: 1-hour RPO for defined data scope, effective at a planned cutover milestone.

RPO is the acceptable data-loss target expressed in time. Changing from 24 hours to 1 hour alters protective meaning and parameters, not mere wording.

Perform the following:

1. Create a change ID and clearly describe before/after content.
2. List decision sources, scoped data, effective milestone, and assumptions needing confirmation.
3. Analyze impact on backup mechanisms, completion times, failed backups, copy access rights, and key usability during recovery.
4. Determine what old evidence still proves and what fails to prove the new goal.
5. Propose verification criteria for 1-hour RPO, including how to measure recovery data points and test scenarios.
6. Plan cutover, link to deployments, and define closure conditions.
7. Suppose backup schedules change to hourly yet one backup fails: explain why goal attainment cannot be concluded.
8. Suppose a config rollback is required: record real state, risks, and decisions needed before continuing operations.

### Evaluation Hints

- Retain SEC-REQ-040 rev-1 with historical evidence; create a new revision for edited content.
- Hourly backup schedules do not prove 1-hour RPO: latency, failures, and backup usability all affect recovery points.
- Old drill evidence aids understanding the workflow yet cannot prove new targets on new builds and configs.
- Verify real recovered data, not just "backup succeeded" statuses.
- Data scope, keys, and dependencies must match what the system needs to restore.
- Before declaring cutover complete, obtain evidence matching the goal, deployment build, and environment.
- If rollback breaks compliance with effective goals, it cannot be solved by flipping versions back on paper.

## 18. Self-Check Questions

1. How does a requirement identifier differ from a requirement revision?
2. How does an approved requirement baseline differ from a software release version?
3. When can changing one word alter security meaning?
4. Why can architectural changes demand re-verification even when requirement wording stays unchanged?
5. Why can PASS evidence from an old revision remain accurate yet insufficient for a new revision?
6. Which existing states need attention when updating a permission-revocation requirement?
7. How do you represent staging passing while production has not yet cut over?
8. Which links must stay intact when splitting or merging requirements?
9. Why does a deployment rollback not roll back an effective requirement?
10. How must change-record closure conditions differ from content approval conditions?
