# Designing Backup and Recovery Requirements

## 1. Practice Exercise Objectives

"Having daily backups" describes an operational activity, not an acceptable recovery requirement. You need to know which data the system can recover, to which point in time, within how long, under which failure scenarios, and who has authority to return the service to operation.

In this integrated practice exercise, you translate information security goals and threat models into a set of **backup and recovery requirements**. Requirements must simultaneously protect availability, integrity, and confidentiality; a backup holding complete data yet deletable by an attacker or missing decryption keys fails recovery objectives.

After this lesson, you should be able to:

- Classify data and dependencies requiring recovery, including configs, identities, encryption keys, and asynchronous processing state.
- Define RPO, RTO, recovery windows, and consistent data criteria using concrete timestamps.
- Specify independent backups, access permissions, immutability, retention, and recovery capability after security incidents.
- Link risks to requirements, architectural decisions, runbooks, and drill evidence.
- Design tests for region loss, destructive encryption, key loss, corrupted data, per-tenant recovery, and post-recovery retries.

Capacities, thresholds, and durations in this exercise are scenario design assumptions. They must be measured and accepted by business owners before applying to a real system.

## 2. Scenario: Multi-Enterprise Task Management Platform

A SaaS task-management service serves multiple enterprises. Each enterprise is a tenant. Users create tasks, comment, upload attachments, and receive notifications. The system uses a relational database, object storage, queues, and an identity service.

Assumptions at design time:

| Component | Data or role | Scale/scope |
| --- | --- | --- |
| Database | Tenants, users, tasks, comments, file metadata, permission policies, outbox, and idempotency | 200 GiB of data requiring recovery |
| Object storage | Attachment contents and required versions | 800 GiB for the reference recovery dataset |
| Transaction logs | Changes needed for point-in-time database recovery | Assumed 8 GiB/day for initial budgeting |
| Configuration and deployment | Approved deployment artifacts, schemas, network config, app versions, access policies | Compatible versions must be identifiable |
| Identity and keys | Access permissions, encryption config, key versions, and decryption rights | Must not depend wholly on the compromised/broken production account |
| Caches and search indices | Derived data | Rebuildable from primary sources |
| Queues | Notifications and background processing jobs | Recovered from outbox/durable state; do not assume all messages survive intact |
| Audit and recovery records | Trails of critical actions, manifests, check results | Stored separately per scenario audit policy |

### 2.1. Business Functions That Must Return First

The core tier comprises login, tenant-scoped authorization checks, reading/creating/updating tasks, reading comments, and accessing permitted attachments. Full-text search, aggregate reports, and notification delivery may recover later.

"The database started up" does not mean core service has recovered. If users cannot log in, files are missing, access permissions are wrong, or the API is read-only while the business needs writes, core RTO has not ended.

The exercise assumes the target environment can receive sufficient resources and network capacity at verified levels. If the plan depends on requesting quotas, waiting to procure infrastructure, or hunting for admin accounts during an incident, those durations must fall within the recovery budget.

### 2.2. Scenarios Requiring Dedicated Specifications

| Scenario | Assumed scope | Exercise objective |
| --- | --- | --- |
| S-01: production region loss | Primary data/region unusable; backup region, account, and recovery keys remain available | RPO at most 15 minutes; core RTO at most 4 hours |
| S-02: production account compromised and data encrypted | Immutable backups, backup admin rights, and independent keys uncompromised; clean point identifiable within 24 hours before stopping writes | Data loss at most 24 hours; core recovery within 8 hours, conditional on proving clean point |
| S-03: silent data corruption discovered late | Corruption start time and blast radius may be unclear | Do not commit to 15-minute RPO; investigate clean point, report actual loss window and recovery time |
| S-04: accidental deletion of one tenant's data | Tenant remains within permitted recovery scope; request falls within the 35-day window | Selective recovery within 4 hours from receiving a verified request, without rolling back other tenants |

The 4-hour time for S-04 is the execution target for a selective recovery request, not equivalent to RTO measured from when the tenant's disruption began. Records must report deletion time, request time, and completion time.

In S-02, if no clean point exists within 24 hours or the backup region is also compromised, the stated target is no longer guaranteed under these assumptions. Responders must declare breach/out-of-scope and request risk-acceptance decisions; never choose a suspect backup merely to report hitting RTO.

## 3. Threat Model and Trust Boundaries

Backups are also sensitive data stores. They can hold historical changed data, multi-tenant copies, old permissions, and info that could help attackers reconstruct the system environment.

| ID | Incident or threat behavior | What needs protection |
| --- | --- | --- |
| R-01 | Region loss, accidental database deletion, or storage corruption | Having a usable dataset outside the production failure domain |
| R-02 | Attacker compromising production accounts deletes or overwrites backups | Committed versions cannot be destroyed by production |
| R-03 | Attacker reads backups or hijacks the recovery session | Data confidentiality and tenant isolation in the recovery environment |
| R-04 | Loss of keys, decryption rights, or emergency identities | Decrypting and accessing backups when production is gone |
| R-05 | Backup succeeds yet data is inconsistent or already corrupted | Recoverability to a demonstrably valid point |
| R-06 | Database at time A, files/configs/permissions at time B | No broken references, mismatched schemas, or unintended access rights |
| R-07 | Slow recovery due to volume, network, log replay, or missing permissions | RTO verified across the entire recovery path |
| R-08 | Queue/outbox/idempotency rolled back and jobs re-executed | No duplicate sends or unintended extra business side effects |
| R-09 | Restore brings back revoked accounts, deleted data, or malware | Current security state enforced before reopening service |
| R-10 | One admin restores full data to an uncontrolled environment | Approvals, least privilege, and independent audit trails |
| R-11 | Backups stop updating while monitoring checks only last job success | Freshness of the actually recoverable point is monitored |

Do not treat replicas, snapshots, backups, and disaster recovery as interchangeable terms. Replicas aid availability yet can replicate deletions or corrupted data. Snapshots can form part of backups if protected, dependencies retained, and recovery verified. Disaster recovery also encompasses identities, networking, applications, people, and traffic-cutover decisions.

## 4. Defining Quantities to Avoid Misreporting

### 4.1. RPO and Consistent Recovery Points

In S-01, define:

- `t0`: timestamp when core functionality became unavailable due to the incident.
- `t_ref`: last timestamp before the system lost availability or stopped accepting writes for recovery; take the timestamp of the last accepted data in the scenario.
- `t_c`: last commit timestamp guaranteed to belong to a chosen consistent recovery point, with no transaction gaps before that mark.

Time-based data loss is evaluated by:

```text
actual_data_loss_window = max(0, t_ref - t_c)
S-01 PASS on RPO when actual_data_loss_window <= 15 minutes
```

If the region fails immediately at `t0`, usually `t_ref = t0`. If the application still accepted writes after partial degradation, record the actual write-stop time; do not exclude those confirmed commits from the evaluation.

The count of requests/transactions acknowledged by the application yet missing post-recovery must also be reported. A 10-minute data-loss window can contain many changes; meeting the time threshold does not mean zero business impact.

`t_c` is not the backup start time, file creation time, or last job timestamp. It is the recoverable application data mark containing database, object versions, configurations, and related keys.

Example region loss at `09:00` with no further writes afterward:

| Recovery point | Outcome |
| --- | --- |
| Consistent set through `08:52` | 8-minute data-loss window; meets 15-minute RPO |
| Backup file created `08:59` yet data only through `08:35` | 25-minute data-loss window; fails |
| Database through `08:58`, files complete only through `08:40` | Cannot declare `08:58` a complete service recovery point |
| Logs through `08:59` yet missing key or required log segment | Corresponding recovery point unproven |

### 4.2. RTO and Completion Timestamp

For S-01/S-02, `t_ready` is when real user traffic paths at the target environment pass core acceptance checks and are permitted to serve authorized users.

```text
actual_RTO = t_ready - t0
```

Detection, coordination, approvals, environment provisioning, backup retrieval, decryption, restore, replay, verification, and traffic cutover all fall within this interval. Do not reset the clock when declaring the incident or clicking restore.

In S-03, separate when data began corrupting, detection time, write-freeze time, and safe recovery time. If the impact start time is unknown, report an estimated range; do not label post-detection execution time as the whole incident's RTO.

### 4.3. RPO Under Security Incidents

The newest backup may already contain tampered data or malware. When selecting an older clean point, valid changes after that point require reconciliation and controlled re-ingestion if trustworthy sources exist to do so.

For S-02, take the final write-stop mark as `t_ref` and require `t_ref - t_clean <= 24 hours` under scenario assumptions. Having to roll back three days fails the 24-hour target even if the restore itself takes only two hours. Re-ingested data reduces actual data loss only once fully verified, never inferred merely from having a log file.

Good RPO under region loss does not prove equivalent RPO under ransomware or silent corruption. Specifications must state these limits explicitly for business owners to decide.

## 5. Defining Recovery Sets and Retention Windows

### 5.1. Recovery Set

A **recovery set** is the collection of components combinable to restore the service to a consistent point, not just a database file.

A recovery set manifest needs at minimum:

- Recovery set ID, format version, UTC timestamps, and tenant/data scope.
- Full backup ID, log/dependency chain, database log position or checkpoint.
- Committed `t_c` point, check status, and gap-free log evidence.
- Catalog of object/versions needed to serve references existing at that database point.
- Compatible schema, application, infrastructure configuration, and policy versions.
- Key version IDs required and recovery access path; contains no plaintext secret keys.
- Component sizes, checksums, and manifest authenticity metadata via an independently protected mechanism.
- Copy locations, retention lock durations, and dependencies prohibited from premature deletion.

Checksums detect content deviation relative to reference values. If an attacker can alter both data and checksums, checksums alone do not prove origin; manifests require authenticity protection and corresponding write controls.

### 5.2. Database and Files Must Match

For a task with attachments, the database holds IDs and immutable content versions. A recovery set is marked valid through `t_c` only when every object version required by the database at that mark is present in the recovery store and verifiable/decryptable.

Never take one component's latest timestamp to represent the whole system. A complete database missing files may require rolling back the recovery point or choosing a business-approved degraded mode; it must not auto-count as passing core exercise criteria.

Files deleted from production yet still needed by a recovery point within the window must be retained by version. Storage cleanup must understand this dependency instead of deleting every object no longer referenced by the live database.

### 5.3. Recovery Window and Retention

The scenario supports selecting recovery points within the **most recent 35 days**, at the granularity proven by log chains and recovery sets. Backup data is retained at least **42 days** to provide buffer for the pre-window full backup and recovery set assembly.

Assumed schedule: weekly full database backup; transaction logs shipped outside the production failure domain at least every 5 minutes; object versions, manifests, and configs synced continuously enough to meet recovery set freshness. This schedule is a design measure, not automatic proof of RPO compliance.

Never delete a full backup, log segment, object version, or key that remains a dependency of a committed point in the 35-day window, even if that component passed 42 days. Cleanup jobs must consult the dependency graph and check window boundaries; job failures or slow log shipping can require longer buffers than expected.

Immutable copies are locked at least 42 days from write time. On expiration, clean up only if zero dependencies remain and data-lifecycle policies allow. Do not replace retention with infinity; budget costs, historical data, and access controls accordingly.

## 6. Architecture for Protecting Backups and Recovery Paths

### 6.1. Separating Failure Domains and Administrative Rights

One approach satisfying S-01/S-02 assumptions keeps three data copies by role:

1. Operational data in the production account, region A.
2. Operational recovery backups managed in an administrative domain separate from production.
3. Recovery sets held immutably in an independent backup account, region B, with keys and recovery access paths still usable when region A is lost.

Copy count matters only when clarifying how they could fail together. Two differently named buckets in the same account, sharing deletion permissions and keys, do not form two independent protection domains against compromise of that account.

```text
Production account / region A
  data + object versions + transaction logs
                |
                | backup stream, restricted write rights
                v
Independent backup admin domain / region B
  immutable recovery sets + authenticated manifests
  keys/key versions + independent audit
                |
                | temporary restore rights, approved and audited
                v
Clean recovery environment
  isolated network -> stand up services -> verify -> switch traffic
```

Backup-writing roles may only create components within defined namespaces/scopes; they cannot delete or alter committed versions or shorten retention. If source read rights are needed for backup, grant them separately and scope strictly to the source.

Restore permissions are granted temporarily per incident, restricted to reading selected backups and decrypting within permitted environments. Rights to change retention, administer keys, and bulk-export data must be separated from production roles and daily backup-ops roles.

This model still carries shared risks such as the same provider or an organization-level admin holding rights over both accounts. If guarding against those risks, add suitable admin domains or copies and test them; never claim "absolute independence" solely due to a different region.

### 6.2. Encryption and Key Recoverability

Backups are encrypted in transit and at rest. Designs state which keys protect which components, who may decrypt, where keys reside, region/account dependencies, and how long old versions stay retained.

A backup is unrecoverable if its key exists only in the lost production account. Conversely, storing plaintext keys alongside ciphertext defeats independent access control.

Exercise policy requires:

- An approved decryption path tested without using identities or key services of the lost production region.
- Retaining old key versions until all dependent copies expire and are not held for authorized drills/investigations.
- During key rotation, testing decryption of both new and still-in-window old backups; renaming an alias is not proof old copies remain readable.
- Key destruction has dependency checks and approvals, logged to independent audit.
- Emergency identity recovery info is protected and periodically tested; never write passwords/secret keys inside runbooks or manifests.

Key data, access rights, and emergency mechanisms must also have lifecycle management. Do not solve key loss by copying secrets to multiple uncontrolled locations.

### 6.3. The Recovery Environment Contains Real Data

The recovery environment must use verified identities, networking, and deployment images. Block outbound connections to unnecessary destinations—especially email services, webhooks, and external side-effect integrations—before running the application against restored data.

Do not blindly copy old configs, tokens, and login sessions from backups. After a security incident, apply current permission revocations and secret rotations; potentially compromised credentials must never be reused merely because they still work.

Recovery executors and approvers hold distinct roles. Emergency approval paths need on-call staff, authentication means, and tested required rights, all counted within the RTO budget.

## 7. Security Requirements with Identifiers

Use policy version `BRP-TASK-1.0`. Each requirement states mandatory behavior, applicability conditions, and acceptance evidence. Backup schedules are part of implementing requirements, not substitutes for outcome measurements.

### BR-01 — Complete Recovery Scope

The system must maintain the Section 2 catalog of data sources/dependencies and Section 5 recovery set manifests. A set is declared usable only when all dependencies exist to restore core functions to `t_c`.

**Acceptance:** reconcile manifest against database, object versions, configs, schemas, and keys; intentionally omit one dependency to prove the system refuses to mark that set complete.

### BR-02 — Recovery Point Freshness

In S-01, the latest consistent point recoverable outside the production region must lag the last accepted data by at most 15 minutes. The system must evaluate recovery set freshness at least every 1 minute; alert when lag exceeds 10 minutes and signal violation past 15 minutes.

**Acceptance:** generate sequenced transactions/file versions per minute, sever the backup stream, and verify alerts, `t_c` marks, and committed/lost sets post-restore. A job reporting success does not suffice for PASS.

### BR-03 — Scenario-Based Recovery Time

S-01 must achieve core RTO at most 4 hours; S-02 at most 8 hours when Section 2 assumptions and clean-point criteria hold. Measurements must begin at actual impact and end at business verification post traffic cutover.

**Acceptance:** run end-to-end drills at representative volumes and dependencies, capturing per-phase timestamps without excluding approval, provisioning, or verification times from the total.

### BR-04 — Copies Outside Production's Destruction Domain

At least one recovery set meeting freshness goals must reside outside the production region and outside modify/delete permissions of production accounts/roles assumed compromised in S-02. Total loss of region A access must not block retrieving backups and recovery keys in region B.

**Acceptance:** use production identities to attempt deleting/editing/shortening retention in drill scope and confirm rejection; execute restore while region A permissions and connectivity are severed.

### BR-05 — Immutability, Retention, and Dependency Chains

Committed components must be locked for at least 42 days via a mechanism production and routine backup-admin roles cannot shorten. Cleanup policies must preserve dependencies for all declared recovery points in the 35-day window.

**Acceptance:** attempt delete/overwrite/retention-shortening on locked drill copies; restore near the start of the window using real dependency chains. Do not use paper retention configs as sole evidence.

### BR-06 — Data Confidentiality and Least Privilege

Backups must be encrypted in transit/at rest, accessed via strongly authenticated identities and least privilege. Restores or real data exports run only in approved environments and incidents, with independent audit of actor, dataset, purpose, time, and outcome.

**Acceptance:** test roles unauthorized to read/decrypt/export; verify zero public access and that audit logs still record when production is unavailable. Logs contain no backup contents or secrets.

### BR-07 — Recoverable Keys and Emergency Identities

Every recovery set in the window must have a verified decryption path and recovery-admin path independent of production identities/region alone. Never destroy key versions with valid remaining dependencies.

**Acceptance:** restore using controlled emergency identities from copies encrypted under older key versions post-rotation and while production keys are unavailable. Key-retrieval failures must be reported as unrecoverable.

### BR-08 — Integrity Verification and Clean-Point Selection

Before restore, verify manifest authenticity, checksums, and log chains. Before reopening service, run data invariants and scenario safety checks; S-02 requires a clean-point trust justification approved by the incident commander.

**Acceptance:** corrupt a backup segment, drop a log segment, and inject a set from the suspected compromise window as a candidate; the system must detect/reject per criteria rather than picking suspect data to meet time.

### BR-09 — Cross-Component Consistency and Split-Brain Prevention

Database, object versions, schemas, and configs must restore as a compatible set. Before opening writes at the target, fence/block the old source and designate a single write-receiving environment.

**Acceptance:** reconcile all file references against the manifest, check counts/checksums, and test the old source rejoining the network. The old source must neither accept writes nor emit jobs creating a second data branch.

### BR-10 — Per-Tenant Recovery and Current Security State

Selective requests must verify exact tenant, objects, point in time, purpose, and requester authority. Restore into isolated staging then extract/reconcile; never roll back a shared database and never revive data actively excluded under current policies.

**Acceptance:** recover tenant A while tenant B continues mutating; B loses no data and sees none of A's data. Revoked accounts and non-reappearable objects do not return to service.

### BR-11 — Handling Duplicate Jobs Post-Restore

Before enabling workers, reconcile outbox, idempotency, and external side effects using stable business/event IDs. Never assume restored queues or deduplication tables still remember all external actions performed prior to failure.

**Acceptance:** seed fixture with a notification/webhook executed after `t_c` yet before the incident; run workers post-restore in controlled mode and prove no unintended replay of that side effect occurs.

### BR-12 — Drills, Observability, and Change Management

Weekly, test restoring a data sample with checksums and business relations; monthly, test a dependency-loss scenario such as lost production keys or lost region A access; quarterly, test S-01 end-to-end at representative scale. Schedule S-02/S-04 with owners and run at least quarterly in this scenario.

Major changes to engines, schemas, keys, IAM, storage, ingress, or volumes require impact assessment and re-verifying recovery paths before concluding old targets still hold.

**Acceptance:** drill records list policy version, volume, timestamps, outcomes, variances, and remediators. A failed drill creates corrective actions with deadlines; never change thresholds to turn failure into PASS.

## 8. Budgeting RTO and Checking Feasibility

### 8.1. S-01 Budget

| Phase | Max budget | Phase exit condition |
| --- | --- | --- |
| Detection and alerting | 15 minutes | Core impact identified, `t0` recorded, right on-call paged |
| Source isolation and recovery decision | 30 minutes | Source fenced; candidate set and approver clear |
| Target environment provisioning | 30 minutes | Network, identities, quotas, storage, keys, and compatible software ready |
| Retrieve/decrypt/restore/replay data | 105 minutes | Database and files per recovery set ready for verification |
| Data and security verification | 45 minutes | Invariants, tenant permissions, business checks, and background jobs pass |
| Traffic cutover and live confirmation | 15 minutes | Real access paths usable; `t_ready` recorded |
| **Total** | **240 minutes** | **4 hours** |

This is a critical-path budget, not permission to double-count parallel tasks. Parallel tasks need clear owners, start triggers, and dependencies. If one phase slips, never skip verification to keep the total under 4 hours.

### 8.2. Rough Data-Transfer Timing Estimate

With 200 GiB database and 800 GiB objects, total data to rebuild is 1000 GiB. Assume measured end-to-end effective throughput is 250 MiB/second:

```text
data transfer/processing time = 1000 * 1024 / 250
                              = 4096 seconds
                              ≈ 68.3 minutes
```

If log replay takes another 30 minutes, the data phase alone takes ~98.3 minutes, leaving only ~6.7 minutes inside the 105-minute budget. Drills are needed to confirm whether buffer suffices under volume and performance variance; never treat this calculation as passing evidence.

250 MiB/second here is end-to-end effective speed across read–network–decrypt–decompress–write with representative data, not nominal NIC bandwidth. At only 100 MiB/second, data transfer alone takes ~170.7 minutes before replay, making the current budget infeasible.

Options include raising target capacity, controlled parallelism, changing full-backup formats/cadence to shrink replay, or altering recovery architecture. If still unachievable, present costs and impacts for business owners to adjust targets; never write a 4-hour RTO merely because it is wished for.

### 8.3. Backup Storage Estimation

Simple estimate for one backup storage domain, excluding compression/dedup:

| Component | Assumption | Estimated capacity |
| --- | --- | --- |
| Full database | 7 copies x 200 GiB | 1400 GiB |
| Transaction logs | 42 days x 8 GiB/day | 336 GiB |
| Recoverable objects | 800 GiB base + 42 days x 20 GiB changes/day | 1640 GiB |
| Manifests, configs, and auxiliary parts | Exercise assumption | 24 GiB |
| **Base total** | Before buffer | **3400 GiB** |
| **Plus 30% buffer** | Growth/variance | **4420 GiB** |

Seven full copies is a schedule/window assumption; actual counts may be higher when holding dependencies, re-run jobs, or special holds. If two backup domains each hold equivalent sets, budget capacity and cost for both; do not mistake 4420 GiB for the total across all copies.

Costs also include reads/restores, egress, storage APIs, keys, staging resources, and drills. Object history size must be measured by actual churn/version rates, not production's current used bytes alone.

## 9. Recovery Runbook: Turning Requirements into Operational Decisions

Runbooks describe how to execute; requirements describe what must hold. A single restore command succeeding proves one runbook step ran, not that all requirements passed.

| Step | Tasks and accountable roles | Evidence/decision point |
| --- | --- | --- |
| 1. Record impact | Coordinator records `t0`, affected tenants/functions, last write time, and scenario | Timeline from observability systems, not ticket open time alone |
| 2. Isolate and preserve | Incident team blocks writes/job emission at source, preserves trails, revokes suspected compromised rights | Fencing confirmation; protected evidence catalog |
| 3. Select recovery set | Operations and data owner inspect manifests, freshness, dependencies, clean point | Set ID, `t_c`, expected lost data, trust rationale |
| 4. Approve target | Authorized approver confirms recovery point and business impact | Incident-linked approval; uses drilled emergency path |
| 5. Stand up clean env | Platform team stands up network, keys, identities, and compatible software | Independent of broken region; external side-effect egress blocked |
| 6. Restore and replay | Data team verifies manifests, restores DB/objects/configs per set | Execution logs, checksums, final replay position, errors/retries |
| 7. Apply current state | Security/data owners apply permission revocations, new secrets, and non-reappearable list | No reactivation of excluded users, sessions, or objects |
| 8. Verify | QA, data owners, and security run Section 10 criteria | PASS/FAIL per criterion, skipping no failing cases |
| 9. Cut over traffic | Platform confirms old source fenced, switches endpoints, measures real traffic | `t_ready` after live verification; RPO/RTO and variances |
| 10. Reopen jobs and wrap up | Reconcile async, gradually open workers/search/reports, monitor and handle lost data | List of uncertain jobs, loss report, remediation items |

S-02 requires added compromise-scope investigation, clean image/config confirmation, secret rotation, and rationale for selecting unimpacted data. If evidence is insufficient, security owners hold authority to keep the service closed; report missed timing rather than skipping safety steps.

When a backup set fails, switch to a fallback set only after verifying dependencies and recalculating data loss. Time spent trying the failed set remains part of actual recovery time.

If the target environment fails verification, keep it isolated or return to an approved serving state per plan; never open concurrent writes at both source and target. Rollback plans require decisions on new data written at the target, not merely flipping DNS.

## 10. Acceptance Criteria Before Reopening Service

### 10.1. Integrity and Completeness

- Database opens, schema matches application, and replay stops at the exact chosen point with no unexplained skipped log segments.
- Application dataset has zero missing mandatory file references; object/version manifests reconcile against target store.
- Check per-tenant counts, foreign keys, and defined business invariants. Compare against trustworthy watermarks/checksums at the same point; never wrongly compare live source counts against a rolled-back database.
- All recovery set components pass checksum/authenticity checks; business data sampling supplements this check without replacing it.
- Sequenced transactions confirmed prior to `t_c` in fixtures are intact. Changes after `t_c` are listed as present, lost, or indeterminate; do not assume everything past that mark was lost if actually recoverable.

### 10.2. Authentication, Authorization, and Non-Reappearing Data

Tenant A users cannot read or alter tenant B data. Admin permissions, file-sharing rights, and revocation states must satisfy current policy.

To prevent reviving objects excluded after the backup point, the scenario uses a current-decisions ledger stored in an independently protected domain: tenant/object ID, revocation/deletion/do-not-re-serve decision, effective timestamp, approver, and monotonically increasing version. The ledger contains no full deleted contents and must be protected/reconciled as a dedicated recovery dependency.

Before reopening service, apply active ledger decisions onto restored old data. If the trusted decision source is unreachable, do not assume all old permissions/objects may return; keep affected scope closed and require approved reconciliation.

Backups retain historical data for defined purposes, which does not mean re-serving all that data. Lifecycle policies must state how backups are handled at retention end, read rights while retained, and post-restore re-checks; this is a scenario product requirement, not a specific legal-compliance conclusion.

### 10.3. Business Functionality and Availability

Test across real user access paths: login, read/create/update tasks, comments, and authorized file retrieval. Test both write paths and read-after-commit.

The exercise sets core acceptance load at 50 requests/second, 80/20 read/write ratio, sustained 10 minutes post traffic cutover. Technical errors under 1%, p95 read API <= 800 ms, and p95 write API <= 1500 ms with representative fixtures; intentional permission denials do not count as technical errors. Files are tested separately for content and permissions rather than mixing large file transfers into JSON API thresholds.

These thresholds are exercise assumptions; real designs draw from current business load and SLOs. The 10-minute post-cutover verification sits within the final phase's 15-minute budget, and `t_ready` locks after passing checks—not right at routing switch.

Search, reports, and notifications target full return within 24 hours from S-01's `t0`. Allowing them to recover later does not permit delaying login, authorization, or files in the core tier. If async jobs cannot reconcile within 24 hours, report a violation of that target.

### 10.4. External Side Effects and Idempotency

A `processed_events` table restored to the past can forget an email/webhook already sent. Backing up that table with the database does not solve external systems having received effects after `t_c`.

Options can combine:

- Use stable event/business IDs with receivers honoring deduplication contracts surviving incidents.
- Reconcile against an outcome ledger outside the rollback domain or trustworthy receiver sources.
- Place uncertain-status events in a confirmation queue, keep matching workers off, and handle via business procedures.

If execution cannot be proven, do not automatically resend all remaining outbox events. Likewise, do not wipe the entire outbox to avoid duplicates as that loses unexecuted jobs. Explicitly report sent, unsent, and indeterminate sets along with decisions for each.

For client-retried requests, idempotency data may also roll back. Returning old results must be evaluated alongside business IDs and reconciliation mechanisms; never promise cross-incident deduplication solely because normal APIs accept an idempotency header.

## 11. Observability, Alerts, and Evidence Records

### 11.1. Metrics Requiring Tracking

| Metric | Meaning | Required response |
| --- | --- | --- |
| Consistent recovery point age | Current time minus `t_c` of usable set | Evaluate every minute; alert past 10 min, signal S-01 breach past 15 min |
| Log/dependency gaps | Complete chain exists to committed point | Downgrade affected set status; never advertise faulty point |
| Off-region copy freshness | Data safely arrived in independent backup domain | Alert when replication lags even if local region backup stays green |
| Decryption capability | Keys/versions/permissions usable via recovery path | Alert failures before an actual restore is needed |
| Measured restore duration | Total and per-phase against dataset volume | Compare against budget; forecast growth impacts |
| Unauthorized access/delete attempts | Activity outside allowed roles | Record independent audit and escalate security handling |
| Capacity and expiring components | Risk of exhaustion or losing window-start dependencies | Block improper cleanup, add capacity, or handle policy drift |
| Age of last successful drill | Whether evidence still matches current deployment | Remind owner and log overdue status |

While the source receives writes, freshness must reflect confirmed commits/objects. When the source is idle, reliable heartbeat/checkpoint mechanisms can prove the recovery set covers near-current time; never alter an old backup's timestamp to make data look fresh.

Alerts must reach people empowered to act and have fallback paths when production fails. An alert appearing on a dashboard inside the broken region does not suffice for region-loss scenarios.

### 11.2. Record of a Drill

```yaml
exercise_id: DR-2026-Q4-01
policy_version: BRP-TASK-1.0
scenario: S-01
recovery_set_id: rs-20261128-0852
reference_time: '2026-11-28T09:00:00Z'
recoverable_commit_time: '2026-11-28T08:52:00Z'
impact_started_at: '2026-11-28T09:00:00Z'
core_accepted_at: '2026-11-28T12:35:00Z'
data_loss_window_minutes: 8
rto_minutes: 215
data_loss_target_minutes: 15
rto_target_minutes: 240
core_validation: PASS
security_validation: PASS
rpo_result: PASS
rto_result: PASS
```

This is an example evidence structure, not results from an executed drill. Values must come from real logs/timelines alongside volume, throughput, deployment versions, and inspection evidence locations.

Never store task contents, documents, keys, or tokens in technical reports. Use reference IDs and access-controlled evidence stores. Audit must capture who picked the set, approved, read/decrypted, target environment, and staging cleanup outcomes.

## 12. Acceptance Test Suite

Fixtures need at least two tenants, per-minute sequenced mutations, versioned/checksummed files, revoked accounts, non-re-servable objects, and jobs with external outcomes. Clocks across evidence sources must be synchronized accurately enough for measurements; use UTC in timelines and note any skew.

Use approved drill environments rather than destroying production data to generate evidence. Delete/lock-permission tests must run on test resources sharing identical control mechanisms—never disable immutability just to clean up faster.

| ID | Test scenario | Expectation/evidence | Requirement |
| --- | --- | --- | --- |
| T-01 | Complete loss of permissions/connectivity to region A | Recover from domain B and independent key path; RPO <= 15 min, core RTO <= 240 min | BR-01 through BR-04, BR-07 |
| T-02 | Sever log/object sync while source continues writing | Alert within lag bound; never advertise point newer than complete set | BR-01, BR-02 |
| T-03 | Backup job green yet missing a log segment | Recovery set marked unusable up to requested point | BR-01, BR-08 |
| T-04 | Database newer than objects; delete a needed object version in test set | Missing reference detected; core tier cannot PASS | BR-01, BR-09 |
| T-05 | Production role tries deleting/editing/shortening retention | Denied; committed set stays usable; audit recorded independently | BR-04, BR-05 |
| T-06 | Routine backup-ops role tries breaking locked copy | Cannot bypass immutability with routine rights | BR-05, BR-06 |
| T-07 | Role unauthorized to read/decrypt/export | Denied with least-privilege evidence | BR-06 |
| T-08 | Production loses key/identity services | Approved emergency path still restores | BR-07 |
| T-09 | Rotate keys, restore set using old version | Decrypts cleanly; dependency checks block destroying needed key | BR-07 |
| T-10 | Alter backup bytes or manifest in test set | Checksum/authenticity mismatch detected; service not opened from it | BR-08 |
| T-11 | S-02 where newest copy lies inside suspected compromise window | Pick clean point with evidence; re-measure loss/RTO and verify new secrets | BR-03, BR-08 |
| T-12 | No clean point found within 24 hours in S-02 | Report failure/out-of-assumption; never use suspect copy to meet time | BR-03, BR-08 |
| T-13 | Silent corruption from days earlier newly discovered | Report real timeline and loss; do not cite region-loss RPO as evidence | BR-02, BR-08 |
| T-14 | Restore right near start of 35-day window | Complete full/logs/objects/keys present; cleanup did not break chain | BR-01, BR-05 |
| T-15 | Old source rejoins after region failover | Source remains fenced; only one side accepts writes/emits jobs | BR-09 |
| T-16 | Restore tenant A while B continues writing | A reconciled; B neither rolls back nor leaks data | BR-10 |
| T-17 | Restore point prior to permission revocation/data exclusion decision | Current ledger enforced; banned rights/objects never reactivate | BR-06, BR-10 |
| T-18 | Outbox contains job already sent externally after `t_c` | Reconciled/deduplicated; uncertain status not auto-replayed | BR-11 |
| T-19 | Client retries request whose idempotency record was lost post-restore | Handled per specified IDs/reconciliation; never claim dedup without basis | BR-11 |
| T-20 | Volume grows or throughput drops to 100 MiB/s | Flags risk/missed budget with explicit design actions | BR-03, BR-12 |
| T-21 | Database up yet login, files, or tenant permissions fail | `t_ready` not marked; core recovery result FAIL | BR-03, BR-09, BR-10 |
| T-22 | First restore fails then fallback set selected | Total time includes failed run; RPO recalculated on final set | BR-03, BR-08 |
| T-23 | Engine/schema/IAM or key-policy change | Impact assessed and related recovery paths re-tested; evidence matches deployment | BR-07, BR-12 |
| T-24 | Drill ends, temp rights expire, staging cleaned up | Rights revoked, no leftover test data out of policy, audit retained | BR-06, BR-12 |

For each case, record PASS/FAIL separately for data, timing, and security goals. A test may restore data accurately yet miss RTO, or meet timing yet break authorization; never collapse into a single "restore succeeded" label.

Also test missing approvers, insufficient target quotas, production alerts failing to reach on-call, and workers starting before reconciliation. Those are recovery-path failures to include in plans, not merely backup-tool bugs.

## 13. Risk–Requirement–Evidence Traceability Matrix

| Risk | Primary requirements | Design decisions | Evidence |
| --- | --- | --- | --- |
| R-01 | BR-01, BR-03, BR-04 | Off-region recovery set, rebuildable target infra | T-01 and end-to-end timeline |
| R-02 | BR-04, BR-05 | Independent admin domain, immutable storage | T-05, T-06, and denial logs |
| R-03 | BR-06 | Encryption, temporary rights, isolated staging | T-07, T-24, and audit |
| R-04 | BR-07 | Keys/versions/emergency identities not solely in production | T-08, T-09 |
| R-05 | BR-08 | Manifest authenticity, log-chain checks, clean point | T-03, T-10 through T-13 |
| R-06 | BR-01, BR-09 | Cross-component manifests and object versions | T-04, T-14 |
| R-07 | BR-03, BR-12 | Critical-path budget, measured volume and throughput | T-01, T-20 through T-22 |
| R-08 | BR-11 | External-effect reconciliation, holding uncertain states | T-18, T-19 |
| R-09 | BR-08, BR-10 | Clean environment, current permissions/exclusions | T-11, T-17 |
| R-10 | BR-06, BR-10 | Request verification, approvals, data-export limits | T-07, T-16, T-24 |
| R-11 | BR-02, BR-12 | `t_c` monitoring, drills, and change review | T-02, T-03, T-23 |

Every piece of evidence records policy version, deployment build, recovery set, data scope, and test date. Evidence restoring a small sample set does not prove restore time for 1000 GiB; state conclusion limits explicitly.

## 14. Learner Tasks and Deliverables

### Task A — Write the Recovery Policy

Draft `BRP-TASK-1.0` with data scope, scenarios, assumptions, RPO/RTO, recovery window, retention, encryption, permissions, and reopening criteria. Keep result requirements clearly separated from execution schedules/tools.

Business owners confirm acceptable data loss and deferrable functions; security confirms threat models and clean-point conditions; platform/data owns feasibility; QA checks evidence; incident commander owns timelines and state transitions.

### Task B — Draw Architecture and Dependency Graph

Identify accounts, regions, roles, keys, manifest stores, backup paths, restore paths, and current-decisions sources. For every dependency, answer: if lost alongside production, how is it recovered?

Describe how `t_c` is determined for both database and files, how the start of the 35-day window is protected, and how the old source is proven blocked from accepting writes again.

### Task C — Budget Timing and Defend Feasibility

Build the 4-hour S-01 budget, calculate times from volume/effective throughput, and add replay/verification. Estimate retention across storage domains, noting churn assumptions and buffers.

Analyze variants when volume doubles or target throughput hits only 100 MiB/second. Propose architectural/capacity changes or a new owner-accepted target; never drop security checks from the math.

### Task D — Write Runbook and Drill Plan

Write a runbook with start/end triggers, executors/approvers, safe stop points, and evidence. Pick enough cases from Section 12 to cover all requirements; add fixtures for excluded data and external jobs.

Submit one PASS report sample and one FAIL report sample. The FAIL sample must identify unmet goals, potential data loss, mitigations, and owned/deadlined remediation items.

### Task E — Handle a Tough Decision

The latest clean point in S-02 is 30 hours old, yet the data-loss target is 24 hours. A newer copy is suspected of containing attacker modifications. Present options, needed additional evidence, feasibility of re-ingesting valid data, and who holds authority to accept impacts.

A strong answer admits the current target is unachievable under the facts; neither picks the newer copy merely for its closer timestamp nor claims full data reconstruction without trustworthy sources.

## 15. Evaluation Criteria and Completion Conditions

| Criterion | Points | Signs of mastery |
| --- | --- | --- |
| Scope, dependencies, threat model | 15 | Includes data, files, identities, keys, and external effects |
| RPO/RTO and scenarios | 20 | Clear metrics, explicit assumptions, hides neither detection time nor lost data |
| Copy protection and decryptability | 20 | Independent admin/failure domains, immutability, dependency retention, usable keys |
| Post-restore consistency and safety | 15 | Zero missing files, no split-brain writes, no revived rights or blind job replays |
| Runbook, budgets, feasibility | 15 | Critical path, measured throughput, reopening decisions, and stop points |
| Testing, traceability, evidence | 15 | Failure cases, end-to-end tests, versioning, and conclusion limits |

A submission remains incomplete if it lists backup schedules only, treats replicas as independent backups without analyzing delete rights, keeps backups yet drops old keys, starts RTO at the restore command, or opens service as soon as the database boots.

A verifiable backup and recovery requirement set must answer: **what is recovered, from which copy, to which mark, under which scenario, how much data is lost, how long it takes, who may execute, and what evidence permits reopening service**. Those answers connect security goals with architecture, operations, and testing across the development lifecycle.
