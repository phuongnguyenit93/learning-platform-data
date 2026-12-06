# Monitoring Backup Failures, Overdue Copies, and Remediation Ownership

A system may show a backup job status of `Success` yet still lack a usable copy for recovery. A job may have backed up only part of the data, the copy may not have transferred to the standby region, an incremental chain may miss a link, or decryption keys may no longer be reachable. Conversely, a failed job does not necessarily eliminate recoverability if a prior restore point still falls within RPO limits. Operations teams must track actual recoverability, copy age, and remediation ownership whenever a backup policy is no longer satisfied.

Within the `DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS` module, monitoring backup failures and overdue copies is part of proving a service can recover from data loss, infrastructure faults, or operator errors. Every workload needs an owner, RPO/RTO policies, backup schedules, data scope, retention periods, validity criteria, alerts, and runbooks. Operational Readiness Review (ORR) must inspect evidence from jobs, restore points, stored copies, and restore drills—and confirm who receives alerts, who fixes issues, and who accepts risk when targets cannot be met.

## 1. Monitoring Backups to Guarantee Recoverability

Backup monitoring goes beyond counting successful jobs. It must answer operational questions:

- Which workloads must be backed up and what data sits in scope?
- When was the latest usable restore point created?
- Are copies complete, consistent, encrypted, and stored in the right location?
- Is the full/incremental/log backup chain continuous?
- Have copies transferred to an independent region or account per policy?
- Did the latest restore succeed and meet RTO/RPO?
- When a job fails or a copy goes overdue, who receives the alert and what is the SLA to resolve?

A successful backup job is merely one event in the data protection chain. Recoverability also depends on data integrity, metadata, catalogs, encryption keys, access permissions, compatible software, and restore procedures.

### 1.1. Distinguishing Statuses

| Status | Meaning | Operational Interpretation |
|---|---|---|
| Job succeeded | Tool reports the backup operation finished | Still verify scope, size, location, and restore point validity |
| Job failed | Job terminated with an error | Check whether a prior restore point still meets RPO and whether retry is safe |
| Partial success | Only part of resources or data was backed up | Do not treat the whole workload as protected; identify missing portions |
| Skipped | Job did not run due to schedule, conditions, or config | Confirm whether this was approved behavior or an unexpected miss |
| Delayed/running too long | Job has not finished within normal duration | Monitor progress, throughput, locks, quotas, and workload impact |
| Replication pending | Copy has not arrived at the standby destination | Local copy may exist yet off-site/cross-account requirement is unmet |
| Validation failed | Copy exists yet integrity or catalog checks failed | Do not count as a verified restore point |
| Restore test failed | Trial restore failed or missed criteria | Open remediation action; assess readiness impact |
| Overdue/stale | No valid new restore point within defined limits | Assess RPO breach severity and escalate by criticality |

Exact status names vary by tool. Organizations must map statuses from each platform into a unified model so dashboards, alerts, and ORR reports do not diverge across workloads.

### 1.2. Job Success and Recoverable Restore Points Are Different Concepts

A job can complete yet produce a copy that fails recovery objectives, for example:

- A critical database or volume was omitted from selection.
- Snapshot completed yet application-consistent hooks failed to run.
- Incremental backup references a deleted or expired full backup.
- Transaction log backups were interrupted, blocking recovery to the desired timestamp.
- The copy has not yet transferred to an independent region.
- Catalogs or metadata needed to locate and assemble backup parts are missing.
- Encryption keys or credentials are unreachable inside the recovery environment.
- The copy suffered corruption not yet caught by integrity checks or restore tests.

Therefore, dashboards should display job status, restore-point status, replication status, and restore-validation status separately. A workload has healthy backups only when a valid restore point exists within retention, resides in required locations, and has all components needed for restoration.

## 2. Defining Policies and Objectives to Monitor

You cannot alert on overdue copies without knowing what threshold is acceptable. Backup policies must start from business requirements and data classification.

### 2.1. RPO and RTO

**Recovery Point Objective (RPO)** is the maximum acceptable data loss, typically expressed as time prior to an incident. If RPO is 4 hours, protection workflows must preserve a recoverable restore point so data at risk of loss never exceeds 4 hours as defined for the workload.

**Recovery Time Objective (RTO)** is the target duration to restore the service to a defined operational level. RTO is not just restore command runtime; it can include detection, approvals, infrastructure provisioning, backup retrieval, data restoration, consistency checks, traffic shifting, and business validation.

RPO/RTO must be confirmed by the Service Owner and Data Owner based on business impact. Never set targets solely around what the backup tool happens to offer.

### 2.2. Measuring Restore-Point Freshness

A useful metric is the age of the most recent valid restore point:

\[
BackupAge = Now - Timestamp(LastValidatedRecoverablePoint)
\]

`LastValidatedRecoverablePoint` must be a recovery point satisfying data scope, dependency chains, integrity checks, and storage location rules. Never use the timestamp of the latest job start or succeeded job if that restore point has not been verified.

You can also track:

- **Backup completion lag:** delay from expected schedule until job completion.
- **Replication lag:** delay between source copy and copy at the standby location.
- **Log backup gap:** gaps between transaction log or journal backups.
- **Restore validation age:** time elapsed since the last successful restore test.
- **Retention coverage:** actual historical window of data still restorable.
- **Recovery test duration:** actual time required to complete a trial recovery.

A workload with jobs running regularly yet severely stale validation still carries risk. Similarly, a fresh local copy may exist while the independent-account copy has not finished transferring.

### 2.3. Setting Thresholds from RPO and Backup Schedules

Suppose a workload has a 4-hour RPO and hourly scheduled backups. Alert thresholds must account for job duration, copy time, validation, and safety margin before restore point age exceeds RPO. Do not wait until backup age hits 4 hours to alert, because insufficient time may remain to remediate.

A reference model:

| Level | Example Condition | Action |
|---|---|---|
| Healthy | Valid restore point is newer than early warning threshold | Normal monitoring |
| Warning | Job delayed or backup age approaches internal threshold | Create ticket, notify owner, inspect root cause |
| Critical | Backup age or log gap threatens or exceeds RPO | Page on-call, evaluate incident, and restore backup pipeline |
| Unprotected | No valid restore point or critical chain/key missing | Trigger emergency handling, notify Service Owner and authorized leads |
| Recovery unverified | Copies exist yet restore validation is overdue or failed | Treat recoverability as unproven; prioritize restore test and remediation |

Thresholds must derive from job cadence, worst-case runtime, replication duration, and criticality. For workloads requiring near-zero RPO, periodic backups may not suffice; combine replication, log shipping, or continuous protection and still test recovery.

## 3. Building an Inventory and Assigning Owners per Workload

A backup system may protect hundreds of databases, volumes, object stores, and applications. If the inventory is incomplete, a green dashboard reflects only what the tool knows about; unregistered workloads may go completely unmonitored.

### 3.1. Minimum Information Fields

Every workload or dataset needs a record containing:

- Service name, environment, account/subscription, region, and resource identifier.
- Service Owner, Data Owner, technical owner, and on-call support team.
- Data classification, criticality, and retention requirements.
- RPO, RTO, backup schedule, and expected completion duration.
- Backup method: full, incremental, differential, snapshot, log/journal, or continuous protection.
- Protected scope and approved exclusions.
- Backup repository, storage region, independent account, and replication status.
- Encryption keys, catalogs, credentials, and dependencies needed for restore.
- Immutability/retention lock policies if applicable.
- Restore runbook, latest restore test, and outcome.
- Alert route, escalation contact, and ticket queue.

Inventories can be managed in a CMDB, backup catalog, or asset management system. Keep synchronized with service ownership and detect newly created resources not yet bound to a backup policy.

### 3.2. Avoiding Orphan Workloads

Orphan workloads are resources lacking a clear owner or unlinked from any backup policy. They frequently appear after migrations, service renames, temporary environments, or team handovers.

Detect them by reconciling:

- Active resource inventory against backup policy lists.
- Owner/environment/service tags against the backup catalog.
- Newly provisioned databases, volumes, and storage against registered lists.
- Resources with backups yet no remaining service owner.
- Services listed in the catalog with no recent restore points.

Resources without an owner must escalate to the platform management team or service catalog owner. Never ignore an alert simply because no recipient could be found.

### 3.3. Tiering by Criticality

Not all data requires the same backup schedule. You can tier workloads:

| Reference Tier | Examples | Protection Typically Needed |
|---|---|---|
| Tier 0 / Critical | Ledgers, identity, core transactional data | Tight RPO/RTO, multi-layer protection, independent copies, frequent restore tests |
| Tier 1 / High | Primary business databases, production config | Periodic backups, suitable log backups/replication, immutable/off-site copies |
| Tier 2 / Standard | Reference data, reports, business files | Schedule and retention per approved recovery needs |
| Tier 3 / Rebuildable | Rebuildable caches, artifacts with canonical sources | May not need traditional backup; must prove rebuild capability |

Tier names are examples only. Map every tier to concrete RPO/RTO, retention, restore test cadence, and alert levels. Never assume caches or rebuildable data need no management; maintain evidence that canonical sources and rebuild procedures actually exist.

## 4. Monitoring Backup Schedules and Detecting Job Failures

Backup jobs fail in multiple ways and for many reasons. Monitoring must catch explicit job failures as well as jobs that never ran, ran too long, or finished only partially.

### 4.1. Common Failure Categories

| Failure Category | Example Causes | Signals to Collect |
|---|---|---|
| Scheduler | Schedule did not trigger, wrong timezone, job disabled | Expected start, actual start, missed-run count |
| Authentication/authorization | Expired credential, revoked role, changed policy | Auth errors, principal, resource scope |
| Capacity/quota | Full repository, API quota, concurrency limit | Free capacity, quota usage, queue time |
| Network | Timeouts, DNS, routes, or firewalls | Connection errors, retries, transfer rate |
| Source workload | Database locks, snapshot hook failure, busy workload | Snapshot status, lock waits, application hook results |
| Data/integrity | Corrupted blocks, checksum mismatch, catalog error | Validation results, checksums, catalog status |
| Dependency | KMS, storage, backup coordinator, or agent errors | Dependency health, service status, versions |
| Retention/replication | Delayed copy, wrong lifecycle purge, object lock not applied | Destination status, replication lag, retention metadata |
| Configuration | Wrong selection, bad exclusions, wrong schedule or retention | Policy version, resource coverage, config diff |

Categorizing causes helps route tickets to the right team. For example, backup repository permission errors may belong to Platform/Security; application-consistent snapshot failures may need the Database Owner; destination capacity may belong to Storage/Backup Operations.

### 4.2. Tracking Expected vs. Actual Jobs

Receiving failure events alone is insufficient. If the scheduler fails to fire, no job event will emit an error. For each policy, monitoring must know:

- When the next run is scheduled.
- The window within which the job must start.
- Normal runtime and maximum runtime limit.
- When a job is considered missed or stuck.
- When jobs retry and maximum retry attempts.
- The deadline by which a restore point must be ready to preserve RPO.

A watchdog can compare expected schedules against heartbeats or job execution records. If no corresponding run appears within the allowed window, raise a missed-backup alert.

### 4.3. Checking Partial Backups

For workloads spanning multiple databases, volumes, or components, an overall job may report success even when one resource failed. Track at the resource or dataset level:

- Expected resource count versus protected resource count.
- Count of successfully created snapshots/backup points.
- Components skipped or excluded.
- Data size and abnormal fluctuations.
- Consistency hook and validation outcomes.

If a critical database is skipped, the overall workload status must reflect missing protection. Never average success rates to mask a critical component failure.

### 4.4. Verifying Backup Chains

For incremental, differential, or transaction log backups, verify dependency chains. A restore point may require a base full backup, several incrementals, and continuous logs up to the target timestamp.

Monitor:

- Base full backup still exists and sits within retention.
- Incrementals/differentials reference the right chain with no missing segments.
- Transaction logs/journals have no gaps exceeding policy.
- Metadata/catalogs can locate and assemble all components.
- Copies have transferred to required destinations.
- Tools and versions needed for restoration remain available.

Never mark a chain healthy simply because each individual job is green. Verify that a restore point can actually be assembled at the target time.

## 5. Identifying Overdue Copies and Insufficient Protection

“Overdue copy” must be defined against policy and recovery objectives. An older backup file is not inherently an error if retention requires keeping long history; what requires alerting is lacking a fresh restore point within RPO limits or lacking copies in required locations.

### 5.1. Types of Stale/Overdue Conditions

- **Freshness overdue:** latest valid restore point is too old relative to workload thresholds.
- **Schedule overdue:** one or more scheduled backup cycles were missed.
- **Log-chain gap:** discontinuous log backups reducing recoverable timestamps.
- **Off-site overdue:** local copy is fresh yet independent/cross-region copy lags behind.
- **Validation overdue:** restore points have not passed integrity or restore tests within required intervals.
- **Retention gap:** historical copies were deleted early or lack required days/versions per policy.
- **Key/catalog overdue:** keys, metadata, or tools needed for restoration are no longer ready.

Dashboards should distinguish these types. A single “last backup age” metric cannot express total recoverability.

### 5.2. Calculating Recoverable Backup Age

For example, a database has a 4-hour RPO. Full backups run daily, transaction log backups run every 15 minutes, and log copies replicate to a separate recovery account. The latest valid restore point may depend on the latest full backup plus the entire subsequent log chain. If log copying stalls for 90 minutes, restore point age increases even though yesterday's full backup still exists.

Therefore, compute the timestamp of the point that can genuinely be reconstructed, not just the latest file timestamp. Some platforms expose `latest_recoverable_time`; otherwise, synthesize it from chain and validation state.

### 5.3. Distinguishing Overdue Copies from Expired-Retention Copies

These are two distinct concepts:

- **Overdue:** failing to create a new restore point on schedule or within freshness limits.
- **Expired/retention removed:** old copies deleted per lifecycle policy.

Purging old copies is normal when coverage remains sufficient. Yet if a retention policy or lifecycle rule mistakenly deletes a base full backup while incrementals remain, the restore chain breaks. Monitor retention coverage and dependencies rather than merely object counts.

### 5.4. Monitoring Independent and Immutable Copies

For critical workloads, copies may need storage in an account, subscription, region, or system with separated permission boundaries. Track separately:

- Copy/replication completion and destination timestamps.
- Whether delete or modify permissions are restricted per policy.
- Whether immutability, retention locks, or anti-tamper controls are active.
- Whether copies remain reachable if the production account is locked or compromised.
- Whether decryption keys and recovery permissions can operate independently.
- Whether copies were unexpectedly purged by lifecycle rules or admins.

A copy in the same account with the same admin permissions may fail to protect against full-account compromise. Evaluate actual failure domains and threat models.

## 6. Verifying Integrity and Restore Capability

Backups hold value only when they restore accurate data. Verification should span multiple layers because each layer catches different failure modes.

### 6.1. Integrity Checks

Integrity checks can include checksums, manifests, metadata validation, catalog consistency, or provider verify tools. They detect corruption or missing parts, though they do not prove the post-restore application works properly.

Record timestamp, restore point ID, data scope, tool/version, outcome, and errors. If integrity checks cover only a data subset, clearly document the scope.

### 6.2. Restore Tests

Restore tests bring data into an isolated environment and confirm it can be read or started successfully. A good test should:

- Pick restore points per policy plus occasional irregular or random points.
- Restore all dependent components.
- Verify checksums, row counts, schemas, object counts, or business reconciliations.
- Verify permissions, encryption keys, catalogs, and restore tools.
- Time each stage against RTO.
- Verify restored data timestamps against RPO.
- Record errors, workarounds, and remediation actions.

Never restore over production for routine testing. Use controlled sandboxes or recovery environments with restricted permissions and appropriate data controls.

### 6.3. Restore Tests Do Not Replace DR Exercises

Restoring one database verifies one slice of the workflow. Disaster recovery exercises may need to restore networking, identity, secrets, application runtimes, DNS, dependencies, and traffic routing. ORR must distinguish component restore test evidence from end-to-end service recovery evidence.

### 6.4. Post-Restore Verification

Technical checks include opening the database, validating schemas, reading objects, and finishing transaction log replay. Business checks include reconciling monetary totals, order counts, transaction states, or data continuity rules confirmed by the Data Owner.

For data requiring cross-system consistency, check referential links and recovery order. Restoring the orders database without restoring or reconciling the payment ledger can leave inconsistent state even though both backups restored cleanly on their own.

## 7. Designing Backup Health Dashboards and Metrics

Dashboards should present status by service, workload, environment, policy, and criticality. Avoid displaying only a single organization-wide count of succeeded jobs.

### 7.1. Metrics to Track

| Category | Metrics | Meaning |
|---|---|---|
| Coverage | Protected workload ratio, unprotected resource count | How many inventoried workloads have valid policies |
| Execution | Job success/failure/partial/missed counts, duration | Are jobs running and finishing on schedule |
| Freshness | Age of latest validated recoverable point | How fresh is the newest usable restore point |
| Chain | Log gaps, missing segments, chain validation | Can the required recovery point be assembled |
| Replication | Destination lag, copy failures, off-site point age | Are independent copies keeping up |
| Retention | Recovery coverage days, expired/early-deleted points | Is required historical coverage intact |
| Integrity | Checksum/verification failures | Are backup copies showing corruption |
| Restore | Restore test pass rate, restore duration, last test age | Is recoverability practically proven |
| Capacity | Repository free space, growth, quotas, throughput | Does backup infrastructure have headroom to keep running |
| Security | Encryption status, immutable copy status, access audits | Are copies protected per policy |

Label metrics with workload/service and criticality without placing sensitive data or credentials in labels. Dashboards should permit drilling down from overall status to jobs, restore points, resources, and exact errors.

### 7.2. Tracking Trends Rather Than Instantaneous State Alone

A succeeded job today does not erase the risk of three prior failures if the latest valid restore point remains too old. Track time series:

- Consecutive backup failures.
- Backup age and log gaps across windows.
- Repository growth rate and days until full.
- Replication lag and average copy duration.
- Restore test age and failure rate by workload.
- Percentage of workloads missing owners or policies.

Abnormal repository growth can slow jobs down until they eventually miss backup windows and fail. Tracking capacity trends lets teams act before windows breach.

### 7.3. Defining Backup SLIs/SLOs

You can define SLIs for:

- Share of critical workloads holding a valid restore point within RPO.
- Share of jobs completing within the backup window.
- Share of restore tests passing criteria in the period.
- Share of off-site/immutable copies completing within deadline.
- Share of workloads with complete owners and runbooks.

For example, an internal SLO might require that on 99% of days in a month, every Tier 1 workload holds at least one valid restore point younger than its approved RPO. Denominators, maintenance days, new-workload onboarding, and exceptions must be clearly defined. Never use an aggregate SLO to hide a failing critical workload.

## 8. Designing Alerts, Tickets, and Escalation

Alerts must tell recipients what is at risk, which workload is impacted, and the first action to take. Generic alerts like “backup failed” do not enable effective triage.

### 8.1. Alerting Principles

An alert should contain:

- Service/workload, environment, resource ID, and backup policy.
- Failure type: job failed, missed, partial, chain gap, replication lag, stale point, or restore validation failed.
- Relevant RPO/RTO and current backup age.
- Latest valid restore point and expected next run time.
- Expected impact if unresolved before deadline.
- Owner, on-call route, ticket queue, and runbook link.
- Job/run ID, error code, and secure log link.

Never include passwords, tokens, encryption keys, or sensitive data in alert payloads. Alerts should provide identifiers and links to access-controlled systems.

### 8.2. Alert Severity Levels

| Level | Reference Situation | Recipients and Actions |
|---|---|---|
| Info | Job completed and restore point verified | Record status, update dashboard |
| Warning | Job delayed one cycle yet a restore point remains within RPO | Ticket to Backup Operations and workload owner |
| High | Repeated failures, replication lag, or freshness nearing RPO breach | On-call handles within priority SLA; notify Service Owner |
| Critical | No valid restore point within RPO or mandatory independent copy missing | Trigger incident; coordinate Platform/Storage/Data Owner and risk management |
| Recovery blocked | Restore test failed, missing keys/catalog, or RTO missed | Escalate to incident/recovery lead; prioritize restoring recoverability |

Exact levels must align with organizational incident processes. A backup failure can warrant an incident even without a live product outage because data recoverability is degraded.

### 8.3. Avoiding Alert Fatigue

Group retries belonging to the same job, yet never collapse distinct workloads or independent RPO breaches. Deduplicate by workload/policy/run ID; auto-resolve alerts only when a new valid restore point is verified, not merely when a new job reports success.

If a fault persists, re-notify or escalate over time. Never auto-resolve upon retry success if chains, replication, or validation still fail.

### 8.4. Tickets Require Clear Closure Criteria

Backup incident tickets should record:

- Impacted workloads and restore points.
- Identified root cause or active hypotheses.
- Extent of RPO/retention/replication breach.
- Remediation steps and executor.
- New job outcomes, integrity checks, and restore-point validation.
- Whether an extra restore test is needed.
- Residual risk, accepting owner, and deadline.

Never close a ticket simply because a rerun succeeded. Prove that protection status returned to full policy compliance.

## 9. Procedure for Handling Backup Failures and Overdue Copies

Runbooks must give responders a sequence that restores protection without accidentally breaking chains or deleting still-needed copies.

### Step 1: Identify Scope and Impact

Identify workload, dataset, tier, RPO/RTO, policy, job ID, and timestamp of the latest valid restore point. Check whether the error affects one resource, an entire policy, a repository, or shared backup infrastructure.

### Step 2: Check Remaining Usable Recovery Chains

Verify full/incremental/log chains, catalogs, integrity, encryption keys, destination copies, and retention. Record the latest reconstructable recovery point. Avoid deleting, overwriting, or reinitializing chains before understanding impact.

### Step 3: Classify Root Cause

Check schedulers, agents, credentials, permissions, networking, quotas, storage capacity, source workloads, consistency hooks, KMS, catalogs, and recent config changes. Use error codes and logs from the exact job/run; never guess solely from summary statuses.

### Step 4: Restore the Pipeline Safely

Depending on root cause, fix credentials, restore permissions, free capacity per policy, raise quotas, repair networking, restart agents, or adjust backup windows. When rerunning, verify the job can retry safely without corrupting chains or overloading production.

### Step 5: Verify the New Restore Point

Once the job finishes, check scope, timestamps, chains, checksums/validation, and replication destinations. If required by policy, run a restore test in the recovery environment. Mark the workload healthy only after criteria pass.

### Step 6: Assess Residual Risk and Notify

If RPO was breached or independent copies remain missing, notify the Service Owner, Data Owner, and authorized decision makers. Document the window of data at risk, interim protections, and expected return to healthy status.

### Step 7: Prevent Recurrence

Create root-cause actions: missed-job alerts, capacity planning, credential lifecycles, policy validation, automation, or runbook edits. Track actions until verified closed.

```mermaid
flowchart TD
    A[Backup alert or overdue] --> B[Identify workload, RPO, and latest restore point]
    B --> C[Check chain, catalog, keys, and destination]
    C --> D[Classify root cause]
    D --> E[Fix scheduler, permissions, network, quota, or storage]
    E --> F[Run controlled backup or retry]
    F --> G[Validate integrity, chain, and replication]
    G --> H{Restore point meets policy?}
    H -->|No| I[Escalate incident and continue recovery]
    H -->|Yes| J[Run restore test if required by policy]
    J --> K[Update dashboard, ticket, and owner]
    I --> L[Communicate risk and track actions]
    K --> L
```

## 10. Responsibility Assignment and Decision Authority

Backups are a cross-team responsibility. Backup Operations may own the platform and job schedulers, yet the Service Owner remains accountable for service recovery requirements; the Data Owner decides data protection and retention requirements; Platform/Storage/Security manage corresponding foundational components.

### 10.1. Common Roles

| Role | Primary Responsibilities |
|---|---|
| Service Owner | Confirm criticality, RPO/RTO, accept risk, and coordinate across teams |
| Data Owner | Define data scope, retention, consistency, and post-restore validation criteria |
| Backup Operations | Manage policies/jobs, monitor execution, fix platform errors, and maintain dashboards |
| Platform/Infrastructure Owner | Ensure storage, networking, accounts, compute, and permissions for backup/restore |
| Database/Application Owner | Set up application-consistent backups, validate data, and fix workload-side issues |
| Security/IAM/KMS Owner | Manage permissions, encryption keys, immutable policies, and auditing |
| Operations/SRE On-call | Receive alerts, coordinate triage, update incidents, and verify service health |
| Recovery Lead | Coordinate restore/DR exercises when recovering critical services or data |

### 10.2. Reference RACI Matrix

`R` is Responsible, `A` is Accountable, `C` is Consulted, and `I` is Informed. Assign a single `A` for each activity.

| Activity | Service Owner | Data Owner | Backup Ops | Platform | Security/KMS | Operations |
|---|---:|---:|---:|---:|---:|---:|
| Define RPO/RTO | A | C | C | C | I | C |
| Register workloads & data scope | A | R | R | C | C | I |
| Design backup policies | C | A | R | C | C | I |
| Operate schedulers & jobs | I | I | A/R | C | C | R |
| Resolve storage/network faults | I | I | R | A/R | C | C |
| Resolve permission or key faults | I | C | R | C | A/R | C |
| Verify data post-restore | C | A/R | C | C | C | R |
| Run restore/DR exercises | A | R | R | R | C | R |
| Accept RPO breach risk | A | C | C | C | C | I |
| Update runbooks & actions | A | C | R | R | C | R |

Adapt the matrix to organizational structure. Never let the “backup team” become the default owner of all business data decisions or risk acceptance. When `A` is unclear, escalate to the Service Owner or service catalog manager for assignment.

### 10.3. Handling SLAs and Escalation

Each tier requires different response and resolution deadlines. For instance, a Tier 0 workload lacking a valid restore point within RPO needs immediate escalation; a Tier 3 workload may use standard support queues if a proven rebuild path exists.

Internal SLAs should define:

- Alert acknowledgment time.
- Investigation start time and status update cadence.
- Triggers for promoting a ticket to an incident.
- Who holds authority to approve emergency changes or restores.
- Notification deadlines for Service Owner/Data Owner.
- Conditions for interim risk acceptance and mandatory remediation deadlines.

Never apply one SLA across every workload. Priority must reflect RPO/RTO, affected data, remaining restore points, and backup platform failure domains.

## 11. Managing Retention and Repository Capacity

Backup monitoring must catch both inability to create new copies and risks that old copies are wrongly purged or lack space to sustain schedules.

### 11.1. Tracking Retention Coverage

Retention policies may specify days, versions, daily/weekly/monthly schedules, or extended retention per data policy. Track:

- Remaining restore points per workload.
- Recoverable historical time span.
- Base full backups and dependent incrementals/logs.
- Immutable copies and lock expiration timestamps.
- Lifecycle deletion schedules and approved exceptions.
- Legal hold status or special preservation rules.

Never manually delete copies to free space without evaluating dependencies and retention. An old full backup may anchor multiple incrementals; deleting it can destroy several recovery points.

### 11.2. Capacity Planning

A full repository can cause multiple workloads to fail simultaneously. Capacity forecasts must account for:

- Source size and data growth rate.
- Block/object churn rate between backups.
- Actual compression and deduplication ratios.
- Counts of full, incremental, log, and destination copies.
- Retention, immutable locks, and migration overlap windows.
- Workload growth, backup windows, and network throughput.

Track free capacity, growth rate, throughput, days remaining until full, and quotas. Early warnings must allow enough lead time to expand storage or adjust schedules with approval.

### 11.3. Controlled Retention Changes

Shortening retention can destroy the ability to recover to a needed historical point; extending retention raises cost and sensitive data exposure. Every change needs rationale, an owner, approval, legal/security review if relevant, and chain impact checks.

When policies change, dashboards must display policy version and effective date. Never evaluate a workload against an old retention rule after a new policy takes effect.

## 12. Example: Handling an Overdue Checkout Database Backup

Suppose the checkout database is Tier 1, with a 4-hour RPO and 2-hour RTO. Full backups run daily, transaction log backups run every 15 minutes, and copies replicate to a dedicated recovery account. Monitoring detects transaction log backups have failed to copy to the destination for 75 minutes.

**Detection:** Dashboard shows source log jobs still succeed while replication lag climbs. Recoverable points in the recovery account grow stale; a High alert fires to Backup Operations and the Database Owner prior to hitting the RPO threshold.

**Investigation:** Backup Operations inspects job IDs, destination errors, and throughput. Platform identifies the replication role credential expired following an IAM change. Security/IAM verifies the principal and re-issues scoped permissions per workflow. The team inspects the base full backup, log chain, and catalog to ensure no segments were lost.

**Remediation:** Once permissions are fixed, replication resumes copying missing segments in sequence. The team monitors lag until the destination holds complete logs and tooling reports a latest recoverable point within RPO. They avoid deleting or reinitializing the chain before checking existing segments.

**Verification:** Backup Operations runs integrity checks; Database Owner and Operations execute a policy-compliant restore test in the recovery environment, timing restoration and reconciling data. The Service Owner reviews results and confirms risk returned to acceptable levels.

**Prevention:** IAM Owner adds expiring credential/permission alerts; Backup Operations adds replication heartbeat and overdue checks; the runbook documents post-interruption chain verification. The ticket closes only after destination copies and restore points are verified, not merely when the replication job flips to success.

This example demonstrates that job success at the source does not prove recovery copies are ready. Monitoring must cover the full chain from backup creation to copy, validation, and restoration.

### Sample Monitoring Configuration

```yaml
backup_monitoring:
  workload: checkout-database
  tier: 1
  owner:
    service: checkout-service-owner
    data: checkout-data-owner
    operations: backup-operations-oncall
  objectives:
    rpo_minutes: 240
    rto_minutes: 120
  policy:
    full_backup_interval_hours: 24
    transaction_log_interval_minutes: 15
    offsite_replication_required: true
    immutable_copy_required: true
    retention_days: 35
  health_checks:
    - latest_recoverable_point_age
    - transaction_log_chain_continuity
    - destination_replication_lag
    - integrity_validation
    - restore_test_age
  alerts:
    warning_age_minutes: 150
    critical_age_minutes: 210
    replication_lag_warning_minutes: 45
    route: backup-operations-oncall
    escalate_to: checkout-service-owner
  ticket_close_conditions:
    - "Recoverable point is within approved RPO"
    - "Required destination copy is validated"
    - "Chain and catalog checks pass"
    - "Restore test passes when required by policy"
```

This is an illustrative configuration, not a schema for a specific product. Thresholds of 150 and 210 minutes must be derived from actual job duration, copy time, validation time, and remediation lead time to maintain safety margin ahead of the 240-minute RPO. For other workloads, apply approved policies.

## 13. Backup Evidence in Operational Readiness Review

ORR must evaluate whether the service can recover per committed objectives and whether monitoring detects degradation early when protection slips.

| Item | Evidence to Inspect | Readiness Question |
|---|---|---|
| Inventory & ownership | Workload list, owners, tiers, and data scope | Are any production workloads unregistered or ownerless? |
| RPO/RTO | Requirements approved by Service Owner/Data Owner | Do targets align with business impact? |
| Backup policy | Schedules, backup types, retention, exclusions, and policy versions | Is required data fully protected? |
| Job monitoring | Job history, missed-run detectors, partial statuses, and error routing | Are failed or skipped jobs detected? |
| Restore-point freshness | Latest validated recoverable point and log gaps | Do restore points stay within RPO? |
| Destination protection | Replication, account/region isolation, immutability | Do copies survive outside production's failure domain? |
| Integrity | Checksums, catalog validation, and chain checks | Is there evidence copies are not missing or corrupted? |
| Restore tests | Restore outcomes, data validation, timings, and latest test date | Can recovery actually succeed within RTO/RPO? |
| Alerts & escalation | Alert payloads, on-call routes, tickets, and SLAs | Who receives alerts and who decides on RPO breaches? |
| Runbooks | Guides for job failures, overdue copies, chain gaps, KMS, and restores | Can on-call staff resolve faults without corrupting copies? |
| Capacity/retention | Repository trends, free space, retention coverage | Are capacity and history sufficient per policy? |
| Action tracking | Tickets, owners, deadlines, and closure evidence | Were past backup issues resolved and prevented from recurring? |

### Readiness Checklist

- [ ] All critical production workloads are inventoried and have assigned owners.
- [ ] RPO/RTO and retention are approved by the Service Owner/Data Owner.
- [ ] Backup schedules, data scope, and exclusions are reviewed.
- [ ] Monitoring detects failed, partial, missed, stuck jobs, and delayed replication.
- [ ] Restore-point freshness derives from valid recovery points, not solely job success.
- [ ] Full/incremental/log chains, catalogs, and encryption keys are accessible.
- [ ] Off-site/cross-account and immutable copies satisfy failure-domain requirements.
- [ ] Integrity checks and restore tests execute at defined intervals.
- [ ] Dashboards show coverage, age, chains, replication, retention, and restore test age.
- [ ] Alerts include owners, severities, runbooks, tickets, and escalation routes.
- [ ] Tickets close only after new restore points are verified.
- [ ] Repositories maintain adequate capacity headroom and retention coverage.
- [ ] Workflows for RPO breach risk handling and exception acceptance are clear.
- [ ] Restore/DR exercise evidence matches service criticality.

If any criterion fails, record the workload, data at risk, affected RPO window, owner, and remediation deadline. Without valid restore points or proven restore capability, readiness status must reflect that risk so authorized owners can decide on deployment, limit rollout, or add safeguards.

## 14. Common Mistakes

- **Monitoring only job success:** misses partial copies, chain gaps, replication lag, or unreachable keys. Track valid restore points and validation separately.
- **Not detecting jobs that never ran:** broken schedulers may emit zero failure events. Use expected-run watchdogs or heartbeats.
- **Using job timestamps instead of restore-point age:** a new job may not produce a fresh recoverable point. Compute age from the recoverable point.
- **Not monitoring per resource:** a critical volume or database may be skipped inside an aggregate job. Track coverage at workload/resource granularity.
- **Treating local copies as independent:** account outages or compromises can wipe both source data and backups. Verify isolation and immutability.
- **Not validating incremental/log chains:** individual jobs look green while chains cannot assemble. Validate dependencies and log continuity.
- **Letting retention blindly delete base backups:** lifecycle rules can orphan dependent recovery points. Check chains and retention coverage before deletion.
- **Never testing restores:** backups may be corrupted or lack keys/catalogs undetected. Run periodic restore tests.
- **Excluding handling time from alert thresholds:** alerts fire after RPO is already breached. Set early warnings with safety margin.
- **Blaming Backup Operations for all failures:** causes may lie in workloads, IAM, KMS, networking, or storage. Route by error category and assign owners.
- **Closing tickets when a retry succeeds:** destination, chain, or validation state may still fail. Require restore-point-based closure criteria.
- **Ignoring capacity trends:** full repositories trigger mass failures. Forecast growth and expand ahead of backup windows.
- **No designated risk acceptor:** lingering RPO breaches persist without prioritization decisions. Service Owner and Data Owner must participate per authority.

Monitoring backup failures and overdue copies is effective when inventory, policies, restore points, backup chains, destinations, and remediation ownership connect seamlessly. When alerts fire ahead of RPO breaches, tickets carry clear owners and closure criteria, and restore tests prove data usability, operations teams can catch risks early and sustain recoverability. That evidence enables ORR to assess readiness based on verified recovery capability rather than merely a backup job's green status.
