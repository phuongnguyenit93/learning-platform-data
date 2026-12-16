# Retention, History, and Evidence Traceability

Code quality reports only retain long-term value when teams can retrieve them, understand their exact context, and prove which code version generated them. A live dashboard shows the latest status, yet rarely suffices to explain why an earlier pull request (PR) failed its Quality Gate, which rule produced a finding, what scope coverage measured, or who approved an exception.

Therefore, a continuous inspection system needs an evidence retention and history policy. The policy must define what data is stored, how long it is kept, who can access it, how reports link to commits and configurations, how to retrieve evidence during reviews or audits, and when data must be deleted. Keeping everything forever drives up cost and data risk; deleting too soon strips teams of the ability to investigate and justify decisions. The goal is preserving enough evidence for a duration aligned with technical, operational, and organizational policies.

## Why Are Retention and History Needed?

A single analysis run can produce many data types: findings, metrics, Quality Gates, test reports, coverage reports, scanner logs, artifacts, rule/profile configurations, and CI run metadata. These serve different purposes:

- Developers need results for a commit or PR to fix findings.
- Reviewers need gate conditions at the time of approval.
- Module owners need trends for bugs, code smells, coverage, duplication, and complexity.
- Security teams need to trace vulnerabilities, triage decisions, and accepted exceptions.
- Platform teams need to investigate scanner failures, toolchain changes, or missing reports.
- Engineering leadership needs evidence of quality trends by repository, release, or period.
- Auditors or incident responders may need proof of who changed a policy and which results informed a decision.

If only the current state is kept, a closed finding can vanish from dashboards with no trace of when it was detected, how it was handled, or who verified it. If report files are stored without commit SHA, tool version, or Quality Profile, later readers cannot tell which conditions the report reflects.

### Policy Questions to Answer

1. Which types of reports and evidence must be stored?
2. Is retention measured from creation, last access, merge time, or release time?
3. Must items be kept longer for releases, incidents, vulnerabilities, or exception decisions?
4. Which data resides in the analysis platform, artifact store, CI provider, or long-term archive?
5. Who has permission to view, download, edit metadata, or delete data?
6. How do you prove a report belongs to the right repository, commit, PR, run, and configuration?
7. How do you retrieve evidence after branches are deleted, projects move, or scanners upgrade?
8. Upon expiration, is data deleted, hidden from the UI, or moved to cold storage?
9. How are backups, replicas, exports, and legal holds handled?

A solid policy answers these questions with concrete processes and configurations rather than setting a single generic day count across all data.

## Distinguishing Types of Data to Retain

Do not treat everything emitted by scanners as one generic report type. Each data type differs in value, size, and required retention.

| Data Type | Contents | Typical Retention Need |
|---|---|---|
| **Analysis snapshot** | Findings and metrics at a commit/branch. | Trend history, before/after comparison, and change investigation. |
| **Finding history** | Findings created, updated, confirmed, closed, reopened, or accepted. | Tracing triage, remediation, and decisions. |
| **Quality Gate result** | Gate conditions, metric values, pass/fail, and evaluation timestamp. | Proving merge/release conditions at that moment. |
| **Test execution report** | Executed tests, pass/fail, skipped, and duration. | Investigating test regressions and verifying test scope. |
| **Coverage report** | Line/branch coverage and related data. | Analyzing coverage by commit, module, or release. |
| **Scanner/build log** | Tool versions, errors, warnings, and execution flow. | Debugging CI and reproducing results. |
| **Rule/Profile/Gate configuration** | Enabled/disabled rules, parameters, severities, and gate conditions. | Explaining why identical code produces different results at two points in time. |
| **CI metadata** | Repository, PR, branch, commit SHA, run ID, and trigger. | Linking reports to their originating runs. |
| **Artifact/SBOM/provenance** | Packages, images, dependency lists, and build evidence. | Release traceability and supply-chain risk investigation. |
| **Exception/approval record** | Rationale, approver, scope, and exception expiry. | Reviewing risk-acceptance decisions. |

Some platforms keep snapshots and finding histories in databases; CI providers store logs; artifact stores keep file-based reports; SCM tracks PR statuses. Policies must pinpoint the system of record for each item and how they link together. Never assume a single dashboard retains every piece of evidence.

## Designing Retention Periods by Purpose

Retention periods should match usage purpose, sensitivity, cost, and internal requirements. Categories can include:

- **Short-term operational:** detailed job logs, temporary files, and reports supporting near-term debugging.
- **Technical history:** snapshots, findings, metrics, and gate results used for trend tracking.
- **Release evidence:** analysis, test, coverage, SBOM, and provenance results bound to released versions.
- **Security/exception evidence:** severe findings, risk-acceptance decisions, and incident records.
- **Governance data:** change history for Quality Profiles, Quality Gates, branch policies, and access controls.

Illustrative policy example:

| Data Group | Example Retention | Rationale and Handling |
|---|---:|---|
| Detailed CI logs of routine PRs | 30-90 days | Supports investigating recent failures; delete or retain minimal metadata afterward. |
| PR test/coverage reports | 90-180 days | Supports reviews and comparisons across several development cycles. |
| Main-branch quality snapshots | 1-3 years or per trend needs | Tracks quality across releases and config changes. |
| Release evidence | Product support lifecycle | Linked to released artifacts and release sign-off decisions. |
| Security findings and exceptions | Per security/incident policy | Preserves verification, remediation, and risk-acceptance history. |
| Permission/policy change audit logs | Per governance policy | Traces who changed what and when. |

These durations are illustrative examples for discussion—not mandatory standards or legal advice. Organizations must determine real retention periods based on contracts, data policies, applicable legal obligations, product support windows, and storage capacity. Sector-specific requirements must be confirmed by authorized teams.

### Determining When the Retention Clock Starts

Retention can start from multiple milestones:

- Report creation timestamp.
- CI run completion timestamp.
- PR merge or close timestamp.
- Release publish timestamp.
- Finding closure or exception expiry timestamp.
- Time since data was last accessed.

Pick a milestone aligned with purpose. For example, CI log retention typically starts when the run finishes; release evidence may count from release date or end-of-support; exceptions have dedicated deadlines from approval date. Documenting the start milestone prevents differing interpretations across teams.

### Hot, Cold Storage, and Deletion

Not all data needs fast query storage for its entire retention period. Storage can be tiered:

1. **Hot storage:** recent data accessed frequently needing fast queries.
2. **Warm storage:** older history accessed rarely yet needing reasonable retrieval times.
3. **Cold/archive storage:** long-term evidence accessed infrequently, allowing slower retrieval.
4. **Deletion:** data past its retention purpose without special holds is purged per procedure.

When moving tiers, retain enough metadata and retrieval instructions so users know where reports reside, how to restore them, and expected lead times. If archived reports must be unpacked or re-imported into the analysis platform, verify readability before considering archiving complete.

## Preserving Change History, Not Just the Latest State

Current snapshots show where the system stands. History shows how it got there. Explaining quality shifts requires preserving events or snapshots over time.

For instance, a module had 82% coverage in the previous release and 76% in the current release. Two numbers alone do not explain why. You need to know:

- Which commits or PRs altered the measured code scope.
- Which tests were added, removed, or skipped.
- Whether coverage tools or scanner versions changed.
- Whether generated code or exclusion patterns were adjusted.
- Whether baselines/new-code references changed.
- Whether reports missed modules or failed import.

Configuration and report history separate genuine regressions from measurement changes. Whenever rules/profiles change, store timestamp, author, diff, and affected scope.

### Event Model for Findings

A finding can pass through states such as:

```text
Detected
   |
   v
Triaged -----> Accepted / False positive
   |
   v
In progress
   |
   v
Fixed -----> Verified closed
   |
   +--------> Reopened (if it reappears)
```

This is a conceptual model; actual states depend on the tool. History should record every transition, actor, timestamp, rationale, and link to related commits/PRs. Never keep only the final state, as you lose who confirmed the finding or why it closed.

### Distinguishing Finding Identity from Finding Instance

A finding can be recognized via rule, file, location, content, or fingerprint. When code moves, fingerprints may change or tools may match new detections to old issues. Reporting systems should preserve identities as stably as possible and log re-identification events where supported.

Do not treat two findings with the same rule and file as one issue if their locations or code snippets differ. Conversely, a fixed finding reappearing at the same spot may need linking to prior history. Understand how the tool builds fingerprints before aggregating backlog metrics.

## Tying Evidence to the Right Commit and Run

Every report needs enough metadata to answer "where did this report come from and under what conditions?" A minimum metadata set may include:

| Field | Purpose |
|---|---|
| Repository/project key | Identifies code source. |
| Branch/tag and PR ID | Identifies change context. |
| Commit SHA | Pinpoints exact source snapshot. |
| Base/target SHA or merge base | Explains PR diff/new-code scope. |
| CI provider, workflow, run ID, and job ID | Traces execution run. |
| Trigger and timestamp | Identifies push, PR, merge, release, or schedule. |
| Scanner/analyzer version | Identifies engine producing findings. |
| Quality Profile/rule version | Explains which rules applied. |
| Quality Gate version/config | Explains pass/fail conditions. |
| Build toolchain and dependency lock | Reproduces builds or explains analysis environment. |
| Test/coverage report identity | Identifies which input reports were ingested. |
| Artifact/report digest | Verifies evidence files were not altered. |
| Actor or workload identity | Traces origin and related actions. |

Branch names alone cannot identify reports because branches get force-pushed or deleted. Timestamps alone are insufficient because multiple runs can overlap. Commit SHA, run ID, and project key must be stored together.

### Binding Quality Gates to Evaluation-Time Conditions

Quality Gate results must preserve:

- Final status: pass, fail, error, pending, or equivalent.
- Evaluated conditions.
- Actual metric values and corresponding thresholds.
- New-code or overall-code scope.
- Findings that failed the gate.
- Quality Gate/profile version and evaluation timestamp.
- Commit SHA and analysis/task ID.

If a coverage threshold rises from 70% to 80%, historical reports must keep the 70% threshold active at that time. Never open an old report and display its status against the new gate without distinction. Re-evaluating history against current policies can be offered, yet must be clearly marked as a recalculation—not the original decision made at the time.

## Evidence Traceability

Good traceability means authorized users can locate needed reports and understand them without guessing filenames or asking the creator.

Design search across dimensions:

- Repository/project and module.
- Commit SHA, branch, tag, PR ID, or release version.
- CI run ID, workflow, job, and time window.
- Finding key/fingerprint, rule ID, severity, and status.
- Quality Gate status and failed conditions.
- Metrics like coverage, duplication, complexity, and code smells.
- Assignee, owner, or team.
- Scanner, profile, and policy versions.

### Example Evidence Lookup

A common investigative question: "Why was PR 248 merged when coverage at that time was below today's threshold?" Answering requires retrieving:

1. PR 248 and the merged commit SHA.
2. The CI run that produced the status check for that commit.
3. The coverage report ingested during that run.
4. The Quality Gate version and coverage threshold active at evaluation time.
5. The original gate outcome and any approved exceptions.
6. The approver and related audit events.

With only a live dashboard, reconstructing historical conditions may be impossible. Therefore, store policy snapshots or immutable references to configuration versions.

### APIs and Exports

If the platform offers APIs, use them to retrieve findings, metrics, gate results, and metadata for internal reporting:

- Use stable API versions and record endpoint versions.
- Paginate fully so findings are not truncated.
- Handle rate limits, retries, and access errors.
- Record query timestamps and applied filters.
- Never treat an API export as a complete historical snapshot if the API returns only live state.
- Protect API tokens and scope read permissions per project.

CSV/JSON/PDF exports can aid reporting, yet exported files must carry source metadata, generation time, and filters. A CSV table lacking commit SHA or metric definitions misleads when shared out of context.

## Preserving Evidence After Branches or PRs Are Deleted

Feature branches are routinely deleted after merging. PRs get closed, and repositories get archived or migrated. If reports bind only to current branch names, traceability breaks once refs disappear.

For data you need to retain, store:

- Commit SHA and repository identity.
- PR ID and target branch at review time.
- Merge commit or commit landed on the main branch.
- Run ID and matching status check.
- Snapshots of findings/metrics and gate results.
- Profile/policy versions and related exceptions.

If a platform stores reports per branch, understand its behavior when branches are deleted or renamed. For critical releases, keep immutable tags or export evidence to long-term archives per policy. Avoid keeping all feature branches alive solely to retain reports if reliable metadata and snapshot storage exist.

## Protecting History Integrity

Evidence is only useful when readers trust it has not been quietly altered. For critical data, enforce controls:

- **Access control:** developers can view reports; permission to edit/delete history must be restricted.
- **Audit logs:** record who changed policies, finding statuses, exceptions, or retention rules.
- **Append-only/event history:** store change events rather than overwriting only the latest state when tools allow.
- **Checksums/digests:** verify integrity of exported reports/artifacts.
- **Signatures or immutable storage:** apply to high-risk release/incident evidence.
- **Backup/restore:** maintain recovery capability and test periodically.
- **Clock/time consistency:** store timestamps with explicit timezones and synchronized system clocks.

Not every CI log needs digital signatures or immutable vaults. Scale integrity protections to the impact of tampering or loss. Release sign-offs, security exceptions, and incident evidence typically demand stricter integrity than routine debug logs.

### Never Overwrite Original Evidence

When re-generating a report, create a new snapshot or export version. Never overwrite an existing file under the same identifier when history must be kept. If bad metadata must be corrected, record an audit event noting old value, new value, editor, and reason.

If a finding is marked false positive and later confirmed as a real issue, history must show both decision changes. Never erase prior status traces merely to tidy up the current dashboard.

## Access Control and Protecting Report Data

Quality reports can contain source snippets, internal paths, system names, dependencies, vulnerability details, and architectural information. Therefore, report permissions must match data sensitivity.

An access control model may look like:

| Role | Typical Permissions |
|---|---|
| Developer | View findings/reports for authorized repositories; update finding statuses per workflow. |
| Reviewer/Code Owner | View PR reports and gate evidence needed for review. |
| Module owner | View module history, trends, and backlogs. |
| Security team | View vulnerabilities/hotspots, exceptions, and verification history within scope. |
| Platform administrator | Manage integrations, retention, backups, and system config. |
| Auditor/read-only reviewer | Read evidence and audit logs within approved scope. |

Never grant admin access merely to download reports. Use SSO/RBAC where supported, scope API tokens per project, and review access periodically. For exports containing source snippets or vulnerability details, restrict storage locations and recipients.

### Minimizing Unnecessary Data

Store only fields serving a defined purpose. Keep tokens, secrets, customer data, and sensitive test payloads out of logs/reports. Redact sensitive information before exporting or sharing externally.

If reports contain source snippets, assess whether snippets must stay for the full retention window or if finding key, rule, location, and metadata suffice. Balance investigation speed against minimizing source-code copies outside the repository.

## Data Deletion and Handling Expiration

Retention policies must define behavior upon expiration: immediate purge, archival move, hiding from regular queries, or keeping minimal metadata. Distinguish "no longer visible in the dashboard" from "erased everywhere."

Deletion workflows must cover:

- Primary records in the analysis platform.
- Logs and artifacts in the CI provider.
- Exports in object storage or report vaults.
- Caches, temporary copies, and data synced to ticketing systems.
- Backups and recovery snapshots.
- User-downloaded copies where organizational policy governs them.
- Data held under legal holds or incident investigations.

Backups may have independent expiration cycles. When purging data from primary systems, copies inside backups might expire only when the backup lifecycle ends; policies should explain when and how expired data is handled if an older backup is restored.

### Legal Holds and Retention Exceptions

If data relates to an incident, dispute, or special retention mandate, deletion may need pausing under an approved workflow. Legal holds need an owner, scope, rationale, start date, and end condition. Once lifted, data resumes its standard retention lifecycle unless another hold applies.

Never place ad-hoc holds or extend retention indefinitely just because a report "might come in handy later." Holds must be authorized by designated roles with an audit trail.

## Backups, Recovery, and Re-Readability Testing

Backups protect against database, object storage, or configuration loss. Yet an untested backup does not prove data is recoverable.

Backup policies should define:

- Covered components: databases, report stores, object storage, configs, and audit logs.
- Backup frequency and schedule.
- Recovery Time Objective (RTO) and Recovery Point Objective (RPO) if defined by the organization.
- Backup encryption and access controls.
- Backup retention duration.
- Integrity checks and restore drills.
- Handling expired data when restoring old backups.

After restoring, re-apply retention policies or run deletion/hold reconciliation so purged data does not resurface improperly. Verify that links across snapshots, finding histories, report files, and metadata remain intact.

## Example: Retrieving Evidence for a Release

A service released version `2.8.0`. Months later, the team investigates why a major code smell existed in the release despite the Quality Gate passing at the time.

To answer, the team retrieves:

1. Release tag and commit SHA for `2.8.0`.
2. CI run that built artifacts and reports for that commit.
3. Scanner version, Quality Profile, and relevant rule ID.
4. Findings snapshot at analysis time.
5. Quality Gate result with thresholds and metric values evaluated then.
6. Finding history showing classification, handler, and any exceptions.
7. Audit log of rule/profile/gate changes around the release window.

The team discovers the rule had been disabled in the profile before release to curb false positives, approved in a separate configuration PR. Because reports and profile history were preserved with metadata, they can explain that the gate pass resulted from the active policy at the time. They subsequently re-enable the rule, surface the finding on current code, and schedule remediation.

This example shows historical reports serve more than audits—they clarify past engineering decisions, expose policy gaps, and improve processes.

## Example Retention Config by Data Group

The snippet below is illustrative pseudocode for expressing policy, not syntax for any specific product:

```yaml
quality_evidence_retention:
  ci_logs:
    retention_days: 60
    start_from: run_completed_at
    storage_tier: hot_then_delete

  pull_request_reports:
    retention_days: 180
    start_from: pr_closed_at
    storage_tier: hot_then_archive

  main_branch_snapshots:
    retention_days: 1095
    start_from: analysis_created_at
    storage_tier: warm

  release_evidence:
    retention: product_support_lifecycle
    required_metadata:
      - repository
      - commit_sha
      - run_id
      - scanner_version
      - quality_profile_version
      - quality_gate_result
      - artifact_digest

  exceptions:
    retention: until_expiry_plus_policy_period
    require_audit: true
```

These numbers only illustrate separating policies. Before deploying, the organization must select real retention durations, define storage tiers, align backup retention, specify legal hold workflows, and assign accountable owners. Systems must handle timezones and timestamps consistently.

## Measuring Retention Policy Effectiveness

Retention is not merely about storage cost. Evaluate whether evidence can be found and used when needed.

Useful metrics:

- Percentage of critical reports containing commit SHA, run ID, and tool/profile metadata.
- Average time to retrieve evidence for a PR or release.
- Query/export success rate within authorized scopes.
- Missing reports caused by overly short retention or failed job uploads.
- Unreadable reports due to obsolete formats/tools.
- Hot/warm/cold storage costs by data group.
- Expired data not yet purged per policy.
- Open retention exceptions/legal holds and their owners.
- Restore drill and backup integrity outcomes.
- Audit findings of missing policy history or finding transitions.

If locating a report takes hours, the bottleneck may be metadata or indexing rather than retention length. If costs climb rapidly, assess which data needs full raw files versus snapshots/metadata. Never shorten retention of critical release evidence purely to cut costs without assessing impact.

## Process for Establishing and Maintaining Retention

1. **Inventory data sources:** list scanner platforms, CI, SCM, artifact stores, ticketing, and exports.
2. **Classify evidence:** separate logs, snapshots, findings, metrics, gate results, config history, release evidence, and exceptions.
3. **Define purpose:** document who uses the data, for which decisions, and required retrieval depth.
4. **Select retention windows:** specify start milestones, durations, archive/deletion rules, and exceptions.
5. **Design metadata:** ensure every report carries repository, commit, run, tool/profile, and policy identities.
6. **Configure access:** enforce RBAC, audit logs, least-privilege tokens, and export rules.
7. **Configure storage lifecycles:** set up hot/warm/cold tiers, backups, and purging.
8. **Test retrieval:** pick an old PR/release and confirm reports, gates, configs, and artifacts can all be retrieved.
9. **Test deletion/restore:** verify expired data is purged and backup restores do not resurrect purged records improperly.
10. **Review periodically:** adjust for product lifecycles, costs, risks, and organizational policy.

## Retention, History, and Traceability Checklist

- [ ] Reports, snapshots, finding histories, gate results, logs, configs, and artifacts are classified.
- [ ] Each data group has a clear purpose, owner, and retention period.
- [ ] Retention start milestones are explicitly defined.
- [ ] Illustrative durations have been replaced with real, approved policy values.
- [ ] Release data, security findings, and exceptions have dedicated rules where needed.
- [ ] Finding histories and rule/profile/gate changes are kept long enough to explain decisions.
- [ ] Reports bind to repository, commit SHA, PR, run ID, and timestamp.
- [ ] Metadata covers scanner, rule/profile, gate, build toolchain, and report identity.
- [ ] Lookup works by project, commit, PR, release, finding, severity, and run.
- [ ] Exports include source metadata, timestamp, and filters.
- [ ] View, edit, export, and delete permissions are separated.
- [ ] Reports do not store secrets or unnecessary sensitive data.
- [ ] Critical evidence has appropriate integrity and audit controls.
- [ ] Archives have restore procedures and readability checks.
- [ ] Deletion covers primary systems, exports, copies, and backups per policy.
- [ ] Legal holds have owners, scopes, deadlines, and audit trails.
- [ ] Backups are restore-tested and retention is re-applied post-restore.
- [ ] Metrics track retrievability, costs, and expired data cleanup.

Retention, history, and evidence traceability turn quality reports into explainable, verifiable records. Classify data by purpose, set appropriate retention windows, preserve finding and policy histories, and bind every result to the exact repository, commit, run, and configuration. Combine access control, auditing, backups, archiving, and controlled deletion so authorized people can recover evidence within permitted windows while the organization manages cost and data risk.
