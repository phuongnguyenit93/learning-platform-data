# Verifying Recoverability Through Practical Exercises

A backup is only valuable when an organization can locate, access, decrypt, and restore data within a timeframe that fits business needs. A successful backup job or an object appearing in a bucket does not prove the service can return to operation. Recoverability must be verified by executing a restore, validating the data, starting dependent components, and measuring the duration from start until the service satisfies critical user journeys.

A recovery exercise is a planned activity to test whether people, processes, tools, and infrastructure can restore data or a service under a defined failure scenario. Exercises can start with a tabletop review of decisions, progress to restoring a backup in an isolated environment, and expand to multi-component recovery tests or disaster recovery drills. Scope and impact must match the criticality of the service.

In Operational Readiness, teams must prove with concrete evidence that RTO/RPO can be achieved, runbooks can be followed, required permissions and keys are available, recovery order is defined, and responsible owners know their roles. Within the DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS module, this topic connects backup, restore, data consistency, capacity, security, incident response, and production handover decisions.

## Why Run Recovery Exercises?

Backups can fail in ways that job statuses do not fully reveal: corrupted files, inconsistent snapshots, inaccessible encryption keys, missing catalog metadata, changed restore permissions, incompatible database versions, or runbooks depending on an engineer no longer on the team. A backup may exist yet take hours to locate the right copy, download data, decrypt, restore schemas, and verify business logic.

Practical exercises answer questions that backup reports alone cannot:

- Can the right backup copy and target data timestamp be identified?
- Is the backup readable, decryptable, and intact?
- Are sufficient permissions, secrets, certificates, encryption keys, networking, and tools available for restore?
- Can data be restored within RTO while keeping data loss within RPO?
- Does the application work with the restored data, including schemas, indexes, sequences, transactions, and dependencies?
- Can components be restored in the right order to avoid writing bad data or creating split-brain?
- Can on-call responders execute the runbook when the author is unavailable?
- Can recovery proceed safely after ransomware or a security breach without reintroducing malware or compromised data into a clean environment?

Exercises also expose time spent on steps outside the restore command itself—such as access approvals, infrastructure provisioning, key retrieval, DNS, certificates, integrity validation, and sign-off from business owners. These steps often determine actual recovery time.

## Distinguishing Backup Success, Restore Success, and Service Recovery

These three states are not equivalent.

| State | What Has Been Proven | What Cannot Yet Be Concluded |
|---|---|---|
| Backup job succeeded | The job completed per the tool's status; data or snapshot was written per procedure | Whether the backup can be decrypted, used by the app, or meets RTO/RPO |
| Backup integrity checked | Checksums/manifests can be read or verified per tool capability | Whether the full application and dependencies work after restore |
| Restore succeeded | Data was restored to the target and is accessible per checks performed | Whether the service satisfies business journeys, recovers within RTO, or meets RPO |
| Service recovered | Required components operate, data is verified, and business journeys pass acceptance criteria | Does not automatically prove every other disaster scenario is also tested |

Restoring a single table proves the procedure for reading a backup and loading that table. It does not prove the full database can recover, the application is schema-compatible, or traffic can shift safely. Conclusions must match the exercise scope.

## Defining Recovery Objectives Before the Exercise

Exercises require measurable objectives. Without defining RTO, RPO, and service recovery criteria beforehand, teams struggle to evaluate outcomes objectively.

### Recovery Time Objective (RTO)

RTO is the target duration to restore a service or defined function after an incident. RTO must specify its start and end points. For example, RTO may start when an incident is declared or when the service loses availability, and end when a critical business journey operates within acceptance criteria.

Do not measure RTO solely as restore command execution time. Actual recovery time can include detection, decision, coordination, infrastructure provisioning, backup retrieval, decryption, restore, log replay, data checks, application startup, traffic cutover, and business confirmation.

### Recovery Point Objective (RPO)

RPO is the maximum acceptable data loss, typically expressed as the time between the most recent recoverable data point and incident onset. If RPO is 15 minutes, the backup/replication design must permit recovering data to a point no older than that limit in the scenario considered.

RPO is not synonymous with backup frequency. Running backups every 15 minutes may still miss a 15-minute RPO if jobs run long, copies are not durably persisted, transactions are inconsistent, or the backup fails to restore. For databases supporting point-in-time recovery, account for base backups, transaction logs/WAL/binlogs, and gaps in the log chain.

### Recovery Time Actual and Recovery Point Actual

During an exercise, record actual recovery time and actual recoverable data point, then compare them with targets:

| Metric | How to Determine in an Exercise |
|---|---|
| RTO target | Time target approved by the business owner |
| Recovery time actual | Elapsed time from the agreed start point until service recovery criteria are met |
| RPO target | Maximum acceptable data loss |
| Recovery point actual | Gap between simulated incident time and the latest verified data point |
| Data integrity result | Results of post-restore integrity and business consistency checks |
| Exercise scope | Components, data, regions, dependencies, and journeys tested |

RTO/RPO may vary by service tier or data group. Do not apply a single number across the whole system if payment journeys, reporting, and analytics data have different criticality. Objectives must derive from business impact, architecture, applicable obligations, and implementation cost.

## Selecting the Appropriate Exercise Type

Not every exercise needs to restore all of production. You can progressively escalate from process walkthroughs to technical execution and environment failover.

| Exercise Type | Execution Method | Primary Verification | Limitations |
|---|---|---|---|
| Tabletop exercise | Team walks through scenario, roles, decisions, and escalation without modifying systems | Runbook clarity, decision authority, contacts, and action order | Does not prove backups restore or infrastructure has sufficient capacity |
| Backup integrity check | Inspect manifests, checksums, catalogs, encryption status, and sample readability | Backups exist and are readable/verifiable at the tool level | Does not prove the application functions after restore |
| File/object restore | Restore a set of files or objects into an isolated zone | Access permissions, decryption, metadata, versions, and integrity | Does not represent database or multi-component service recovery |
| Database restore | Restore snapshot/base backup and logs into a new database | Backup chains, transaction logs, schemas, consistency, and queryability | Does not by itself prove the application and dependencies recover |
| Application recovery | Restore database, configs, secrets, application, and dependencies per runbook | Business journeys, RTO/RPO, and recovery order | Scope may cover only one region or one failure scenario |
| Failover exercise | Switch to a replica, standby node, zone, or standby site | Failover mechanism, replication lag, routing, and target operability | Failover does not necessarily verify restoration from backup |
| Disaster recovery simulation | Simulate site or region loss; recover essential components within approved scope | Cross-team coordination, standby capacity, dependencies, and end-to-end recovery targets | Requires strict risk and blast-radius controls |
| Cyber recovery exercise | Recover in a clean environment from a backup point confirmed safe | Recovery capability after ransomware/intrusion, data cleanliness, and access permissions | Requires Security/Incident Response coordination; never bring suspect data into production |

A mature program combines multiple exercise types. Tabletops can run frequently to test coordination; technical restores run on a risk-based cadence; larger failover or disaster recovery drills run based on criticality and organizational capability.

## Preparing a Controlled Exercise

A good exercise starts with clear scope and criteria. Before changing any environment, identify accountable owners, target systems, backup sources, data used, blast-radius limits, and stop conditions.

### 1. Define Scenario and Scope

Scenarios should describe a plausible event and why it needs verification. For example:

- Primary database suffers logic corruption or storage failure.
- A cloud region becomes unreachable.
- A release corrupts data requiring rollback to a point before the change.
- An operator accidentally deletes data or objects.
- Ransomware encrypts production data and some online backups.
- A critical dependency loses availability.
- The latest backup is corrupted and the team must fall back to an earlier copy.

Explicitly list in-scope components, components assumed still operational, data to restore, target region, and journeys used for verification. Do not claim a “total system loss” scenario if the exercise only tests restoring one database; scope must match the desired conclusion.

### 2. Select Backup and Recovery Point

Choose the backup based on timestamp, backup type, log chain, encryption state, integrity, and RPO target. Clarify whether the backup was created before or after the simulated event, whether point-in-time recovery is needed, and up to what point continuous logs exist.

For databases, verify the base backup and continuous transaction log chain. For object storage, identify version IDs, manifests, and metadata restoration methods. For distributed systems, define how to select a mutually consistent recovery point across databases, objects, queues, and other components.

Do not cherry-pick a “known good” backup just because you know it will restore. If the goal is testing real operational procedures, select according to operational rules and record the rationale. You can add a separate scenario where the latest backup is unusable.

### 3. Prepare a Safe Target Environment

Prefer restoring into an isolated account, project, subscription, cluster, or network. The target environment needs sufficient storage, compute, I/O, networking, and compatible versions. Verify that the restored application cannot send unintended live emails, payments, webhooks, or messages to real systems.

Key controls:

- Use dedicated exercise identities and permissions following least privilege.
- Isolate networks or use sandbox endpoints for dependencies with side effects.
- Block or restrict outbound traffic to external users and systems.
- Protect restored data with encryption and appropriate access controls.
- Prepare secrets, certificates, and key management per approved procedures.
- Define how exercise data will be deleted upon completion.
- Set quotas and budget caps to prevent uncontrolled resource creation.

Never restore sensitive data into an environment less protected than production merely for convenience. If production data is required for representativeness, obtain approved justification, permissions, access controls, encryption, retention, and cleanup procedures.

### 4. Assign Roles and Decision Authority

Designate the exercise lead, technical coordinator, database/storage owner, application owner, SRE/operations, Security, business validator, and timeline scribe. State who has authority to start, halt, expand, or roll back the exercise. Operations that could affect production require approvals and change windows per organizational process.

### 5. Define Success Criteria and Stop Conditions

Success criteria should be measurable, for example:

- Backups are accurately identified, readable, and successfully decrypted.
- Data is restored to the chosen point and meets RPO.
- Integrity, relational, and business constraint checks pass.
- Service starts and critical journeys complete.
- Recovery duration does not exceed the agreed RTO.
- Zero unintended outbound side effects occur outside exercise scope.
- Logs, metrics, audits, and evidence are stored in the right location.

Stop conditions may include: target environment impacting production, risk of overwriting live data, budget overrun, missing permissions/keys, discovery of unsafe data, or source system degradation. The exercise lead must know how to halt safely and who decides whether to proceed.

## End-to-End Restore Exercise Workflow

```mermaid
flowchart TD
    A[Define scenario, RTO/RPO, and scope] --> B[Select backup and recovery point]
    B --> C[Prepare isolated environment and permissions]
    C --> D[Execute restore per runbook]
    D --> E[Verify data and dependencies]
    E --> F[Start application and run business tests]
    F --> G{Criteria met within RTO/RPO?}
    G -- Yes --> H[Save evidence and close exercise]
    G -- No --> I[Record gaps, preserve state, and escalate]
    I --> J[Action owner creates remediation plan]
    H --> K[Review, update runbook and exercise schedule]
    J --> K
```

### Step 1: Record Initial State

Record start time, application version, configuration, backup ID, recovery point, target environment, and dependency states. Synchronize clocks across participating systems so timelines can be compared. Record data size, record counts, or checksums/manifests usable as baselines.

### Step 2: Retrieve and Verify Backup

Locate the backup in the catalog or storage by identifier, timestamp, and type. Confirm access permissions, encryption state, key version, checksums, or manifests. If encrypted, verify the key retrieval procedure without writing secrets into exercise logs or documents.

Verify the required backup chain. For point-in-time recovery, identify the base backup and continuous logs up to the target point. If a log segment is missing, the latest recoverable point may fail RPO even though the base backup exists.

### Step 3: Provision Resources and Restore

Provision the target environment following the runbook. Verify storage capacity, database version, extensions, storage, networking, identities, and permissions. Execute the restore using tested tools and sequence. Record start/end times for each step, throughput, errors, retries, and manual actions.

If the restore fails, do not retry blindly or wipe current state. Record the error, determine whether to resume from a checkpoint or build a clean environment, then decide per the runbook. A failed restore is also valuable evidence for improving recoverability.

### Step 4: Recover Transaction Logs or Point in Time

For databases supporting point-in-time recovery, apply logs sequentially up to the target point. Verify the timezone and time format expected by the restore command. When using timestamps, understand clock behavior and tool interpretation; use exact transaction log sequences or LSNs when supported by the tool.

Do not select a recovery point solely from one machine's timestamp if clock skew exists. Cross-check against transaction IDs, sequences, checkpoints, or verifiable business milestones.

### Step 5: Verify Data and Consistency

Check the storage/database layer first: the database opens, catalogs are valid, indexes rebuild or remain queryable, constraints are intact, and logs show no corruption. Next check business logic: record counts, monetary totals, parent-child relationships, transaction states, sequences, foreign keys, idempotency records, and key invariants.

Do not rely solely on row counts. Two tables can have exact row counts while relationships or transaction states are inconsistent. Run representative verification queries and compare against baselines or expected results approved by the business owner.

### Step 6: Restore Dependencies and Application

Restore configuration, secrets, certificates, service identities, schemas, migration state, queues/topics, caches, and required components in order. Distinguish rebuildable components from those needing separate backups. Never put stale caches or search indexes back into service if they may conflict with the restored database; rebuild or invalidate them instead.

Start the application in the isolated environment, checking startup/readiness, database connectivity, message brokers, and sandbox dependencies. Verify zero side effects to production. Execute smoke tests and critical business journeys.

### Step 7: Measure RTO/RPO and Confirm Results

Record actual durations for each phase and the latest restored data point. Mark the RTO end point according to service recovery criteria, not merely when the database port opens. Verify RPO by confirming the latest transaction or event present in restored data compared against simulated incident time.

If objectives are missed, document the shortfall, root causes, conditions differing from production, and remediation actions. Never alter measurement rules post-exercise to turn a failure into a pass.

### Step 8: Clean Up and Close the Exercise

Once evidence is saved, delete temporary resources, revoke temporary permissions, handle exercise data per retention policy, and verify outbound integrations are inactive. Document updates that must be retained—such as revised runbooks or scripts—along with approvers.

## Checking Consistency During Multi-Component Recovery

A service commonly stores data across multiple systems: databases, object storage, message brokers, caches, search indexes, and data warehouses. If each component is restored to a different point in time, the application can observe incompatible states.

### Identifying Recovery Consistency Points

Before the exercise, map relationships across data and events. For example, the database may record an order and emit an event to a broker; object storage holds attachments; a search index updates asynchronously. If the database restores to 10:00 while the object store restores to 10:30, references to missing files or orphan files can arise.

Coordination options include:

- Selecting snapshots or checkpoints with compatible timestamps/sequences across components.
- Pausing or quiescing new writes during a controlled window before capturing a consistent backup.
- Using transaction logs, event logs, or outbox tables to replay changes after the recovery point.
- Rebuilding derived data like caches and search indexes from canonical sources.
- Reconciling incomplete events and processing idempotently post-restore.

Never assume individual snapshots of separate services form a system-wide consistent point. Verify whether tools support application-consistent snapshots, quiescing, transaction coordination, or only crash-consistent snapshots.

### Crash-Consistent vs. Application-Consistent Backups

A crash-consistent snapshot resembles the state after sudden machine shutdown: the filesystem or storage may guarantee block-level consistency, while the application may require recovery log replay to complete transactions. An application-consistent backup coordinates with the application or database to flush data, freeze I/O, or create a checkpoint using supported mechanisms.

The consistency level must fit the workload. For databases with write-ahead logs, crash recovery can be a normal part of restoration. For multiple volumes or related databases, verify snapshots are taken simultaneously or via coordinated procedures. Never label a snapshot application-consistent without evidence from both the tool and the application.

### Queues, Events, and Message Replay

When restoring a database while a broker retains messages newer than the recovery point, consumers may re-apply events or create inconsistent state. Conversely, if a queue is restored to an older point than the database, events already processed may be missing.

The exercise must determine:

- Consumer offsets/sequences at the backup timestamp.
- Which messages were committed, acked, or processed but unrecorded in another system.
- Whether events can be replayed in order using idempotency keys.
- Whether producers/consumers must pause during recovery.
- How to handle duplicate messages, lost messages, and poison messages.
- Conditions for resuming consumers and replay throttling to avoid overloading the service.

### Derived Data and Caches

Caches, search indexes, materialized views, and warehouses can be rebuilt from canonical sources. When safe to rebuild, this approach is sometimes simpler than restoring stale snapshots. However, rebuild duration and generated load must be factored into RTO, and non-rebuildable data still needs its own backup.

## Ransomware and Intrusion Recovery Exercises

Cyber recovery must verify that the organization can restore data and services from a point confirmed safe. The mere existence of a backup does not mean it is clean: attackers may have accessed backup credentials, deleted snapshots, encrypted repositories, or persisted in the system prior to the backup timestamp.

A cyber recovery exercise requires coordination with Security and Incident Response, examining:

- Do backups have immutability/WORM or anti-tamper/anti-deletion controls?
- Are backup identities and credentials separated from production?
- Are offline, cross-account, or cross-region copies maintained per threat model?
- Can the intrusion timestamp be identified to choose a recovery point prior to compromise?
- Is there a procedure to scan and verify the recovery environment is clean?
- From what trusted sources are images, IaC, secrets, and admin tools obtained?
- Can encryption keys and access permissions be recovered without using compromised credentials?
- Can the recovery environment remain isolated until production reconnection is authorized?

A reference workflow builds a clean room, provisions infrastructure from verified sources, restores identity and key management in a safe order, restores data from an approved point, scans and verifies integrity, and only then reconnects dependencies one by one. Never connect a restored environment directly to the production network without approval from the incident commander.

Cyber recovery RTO may be longer than ordinary infrastructure failure recovery because it requires investigating compromise scope, rotating credentials, sanitizing images, and confirming safe backup points. Maintain dedicated objectives and scenarios rather than assuming a routine database restore proves ransomware resilience.

## Measuring and Recording Exercise Evidence

Evidence must enable an independent reviewer to understand what was tested, whether criteria passed, and what limitations remain. A report stating only “restore succeeded” cannot be audited.

### Timeline and Measurement Milestones

Record timestamps for major events:

- Exercise declared / start time.
- Decision selecting recovery point and backup ID.
- Time access permissions, keys, and target environment became ready.
- Restore start, completion, and log replay steps.
- Database/data integrity checks start and completion.
- Application startup, readiness achieved, and smoke tests completed.
- Business journeys verified.
- Time service recovery criteria were met.

If multiple teams participate, synchronize clocks and use one shared timeline source. Record wait times for approvals or vendors, as these form part of actual recovery time.

### Report Contents

| Field | Details to Record |
|---|---|
| Exercise ID | Identifier, date, and exercise type |
| Service/scope | Service, components, regions, datasets, and journeys tested |
| Scenario | Simulated scenario and assumptions |
| RTO/RPO target | Targets approved prior to the exercise |
| Backup/recovery point | Backup ID, type, timestamp, log range, and source |
| Environment | Target environment, specs, versions, and isolation level |
| Participants | Attendees, roles, and decision makers |
| Timeline | Start/end timestamps per step and total elapsed time |
| Integrity result | Technical and business checks, counts, checksums, or invariants |
| Service validation | Smoke tests and business journeys executed |
| Actual RTO/RPO | Measured results and calculation method |
| Findings | Failures, manual steps, dependencies, or limitations discovered |
| Actions | Owner, due date, priority, and closure criteria |
| Decision | Pass, Pass with gaps, or Fail; scope of conclusion |

Never include secrets, private keys, tokens, or sensitive payloads in reports. Link to controlled evidence repositories, checksums, sanitized logs, and backup identifiers.

### Result Classification

| Result | Meaning | Next Action |
|---|---|---|
| Pass | Defined scope and criteria all met; RTO/RPO within targets | Store evidence, update last-tested date, and maintain schedule |
| Pass with gaps | Service recovers, yet manual steps, limitations, or minor criteria remain unmet | Log risks, owners, due dates, and interim operating conditions |
| Fail | Unable to restore, inconsistent data, journeys fail, or RTO/RPO exceeds target | Escalate, perform root cause analysis, and remediate before accepting readiness |
| Inconclusive | Exercise lacked conditions to conclude, e.g., wrong target environment or missing test data | Identify cause and reschedule with proper scope |

A Pass result applies strictly to the tested scope. Restoring one database in one region does not prove whole-system recovery after a regional loss. Reports must clearly distinguish what was proven from what remains assumed.

## Scheduling Periodic Exercises and Managing Findings

Exercise cadence depends on criticality, rate of change, complexity, data sensitivity, recovery requirements, and prior results. No fixed schedule fits all services. Services with short RTOs, continuously changing data, or complex dependency graphs generally require deeper verification.

Events that should trigger an exercise or re-evaluation:

- Changes to database engine, storage, backup tool, encryption keys, or storage architecture.
- Changes to region, cloud account, networking, identity, or backup vendor.
- Changes to schemas, migrations, queues, event flows, or critical dependencies.
- Changes to RTO/RPO, SLOs, criticality, or business requirements.
- After a data incident, failed restore, deleted backup, or security vulnerability discovery.
- After major changes to on-call teams, access permissions, runbooks, or escalation processes.
- When backup retention, catalog, or immutability policies change.

Every exercise finding requires an owner, priority, due date, interim mitigation, and closure criteria. For instance, if the restore succeeds yet infrastructure provisioning takes too long, the action may be automating provisioning and re-measuring. If RPO fails due to broken log backups, fix the log pipeline and retest the recovery point.

Do not close a finding simply because a runbook was updated. If a finding involves technical capability, re-run the affected step to verify the change resolved the issue.

## Example: Recovery Exercise for a Transaction API Service

Suppose an API service comprises a transactional database, object storage holding receipts, a message broker publishing events, and workers updating downstream systems. Owners have established RTO and RPO targets for creating and querying transactions. Target values must come from actual business decisions for the live system; this section only illustrates how to organize the exercise.

### Scenario

The exercise simulates primary database corruption after a specific point in time. The team must restore the database from a base backup and transaction logs to the chosen recovery point, verify related objects, restore message flows, and confirm the API can create and query transactions in an isolated environment.

### Execution

1. The exercise lead announces the scenario, logs start time, and confirms participants and scope.
2. The database owner selects the base backup, log range, and recovery point; verifies checksums and decryption capability.
3. The platform team provisions a new database in an isolated network and applies exercise-scoped permissions and secrets.
4. The database owner restores the base backup, replays transaction logs, and logs step durations.
5. The application team checks schemas, indexes, sequences, constraints, and transaction invariants.
6. The object storage owner restores or verifies receipt versions aligned to a compatible recovery point.
7. The messaging team identifies offsets and processed messages; consumers remain paused until database and broker states are reconciled.
8. The application starts against sandbox endpoints and runs smoke tests and representative business journeys.
9. The business validator compares transaction counts, states, and receipt references against a prepared baseline.
10. The exercise lead computes actual RTO/RPO, records findings, and confirms safe cleanup of the exercise environment.

### Assessment

If the database restore finishes within target yet object storage lacks receipts, the service fails end-to-end criteria if receipts are essential to the journey. If the API works yet message backlog remains unreconciled, the team must specify which functions remain unready and the preconditions for reopening consumers. Never conclude the entire service recovered merely because the database accepts connections.

After the exercise, the team may discover actual RTO is dominated by infrastructure provisioning and key verification rather than restore speed. Remediation actions should assign owners, automate provisioning or streamline approved key/permission workflows, and re-run the exercise to measure improvement.

## Sample Exercise Plan and Result Record

The following YAML illustrates an exercise management structure. It is not a mandatory schema for any specific tool; adapt fields to organizational processes.

```yaml
exercise:
  id: DR-EX-001
  service: example-transaction-api
  type: application-recovery
  scenario: "Primary database failure"
  scope:
    components:
      - primary-database
      - object-storage
      - message-broker
      - transaction-api
    environment: isolated-recovery
  objectives:
    rto_target: "approved-target"
    rpo_target: "approved-target"
    success_criteria:
      - "Database restored and integrity checks pass"
      - "Critical user journey completes"
      - "No unintended production side effects"
  recovery_point:
    backup_id: "backup-reference"
    base_backup_time: "YYYY-MM-DDTHH:MM:SSZ"
    target_time: "YYYY-MM-DDTHH:MM:SSZ"
    log_range: "log-or-lsn-range"
  controls:
    isolated_network: true
    production_outbound_blocked: true
    temporary_access_expiry: "YYYY-MM-DDTHH:MM:SSZ"
  roles:
    exercise_lead: "person-or-role"
    data_owner: "person-or-role"
    technical_owners:
      - "database-owner"
      - "platform-owner"
      - "application-owner"
    business_validator: "person-or-role"
  result:
    status: planned
    actual_rto: null
    actual_rpo: null
    integrity_check: pending
    evidence: []
    findings: []
```

Identifiers, dates, and targets in the example are placeholders. Do not use `approved-target` as a live target; link to approved RTO/RPO decisions and populate actual results post-exercise.

## Integrating Recovery Exercises into Operational Readiness Review

ORR must inspect recovery evidence commensurate with the service's criticality and architecture. Reviewers should verify:

1. Are RTO/RPO approved by the business owner with clear measurement milestone definitions?
2. Do backups have verifiable catalogs, checksums/manifests, encryption, and access controls?
3. Can keys, secrets, certificates, and restore tools be accessed if production identity or control planes fail?
4. Does the runbook describe recovery order, dependencies, decision points, and stop conditions?
5. Did the latest exercise perform an actual restore rather than merely checking backup status?
6. Was restored data verified technically and at the business level?
7. Do related components share a consistent recovery point or have replay/rebuild procedures?
8. Did actual RTO/RPO meet targets with supporting timeline evidence?
9. Were regional loss, ransomware, or access failure scenarios evaluated according to risk?
10. Are on-call responders, owners, and business validation roles designated?
11. Have findings from the previous exercise been closed with evidence?
12. Is there a plan to re-exercise after architecture or backup tool changes?

Evidence can include backup catalogs, checksum reports, restore logs, database integrity checks, smoke tests, business validation, timelines, actual RTO/RPO, tabletop minutes, and action registers. Evidence must tie to the environment, versions, recovery point, tools, and tested scope.

If critical data has never been restored, keys cannot be accessed when needed, or dependency recovery order is unknown, that constitutes a readiness gap. An exception may be granted only by proper authority with clear mitigations, release scope, and verification deadlines.

## Recoverability Verification Checklist

- [ ] RTO/RPO are defined per service and data group with owner approval.
- [ ] RTO start/end milestones and RPO measurement method are clearly specified.
- [ ] Backup catalogs, identifiers, manifests/checksums, and key access have been verified.
- [ ] Backups can be retrieved and restored inside an isolated target environment.
- [ ] Tool, database, extension, schema, and configuration versions are compatible.
- [ ] Base backup and transaction log/WAL/binlog chains are continuous up to the recovery point.
- [ ] Restored data is checked for checksums, constraints, relationships, and business invariants.
- [ ] Objects, queues, caches, search indexes, and dependencies are restored/rebuilt/reconciled in order.
- [ ] The application starts, readiness passes, and critical business journeys are confirmed.
- [ ] Actual RTO/RPO are measured from the timeline and compared against approved targets.
- [ ] Outbound side effects and production access are isolated during exercises.
- [ ] Runbooks include owners, permissions, keys, execution steps, stop conditions, and escalation.
- [ ] Ransomware backup/restore considers clean rooms, immutable copies, and independent credentials when appropriate.
- [ ] Findings have owners, priorities, due dates, and verification criteria.
- [ ] Next exercise schedule and re-evaluation triggers are established.

Items marked not applicable require justification. Passing items require evidence; never substitute backup job success status for a restore test. Conclusions cover only the rehearsed scope and do not automatically prove all disaster scenarios are covered.

## Common Mistakes

- **Monitoring only backup jobs:** green jobs do not prove copies are restorable. Execute restores and verify data.
- **Measuring RTO by restore command duration:** ignores approvals, infrastructure provisioning, keys, validation, and business confirmation. Measure from start milestone until service recovery criteria are met.
- **Treating backup schedule as RPO:** periodic backups can fail, lag, or lack consistency. Verify actual recovery points and log chains.
- **Checking only record counts:** misses relationships, transaction states, sequences, and business invariants. Use multi-layered validation.
- **Restoring into non-isolated environments:** the application may send live transactions or webhooks. Block outbound traffic and use sandbox dependencies.
- **Ignoring keys and permissions:** backups exist yet cannot be decrypted when production identity is lost. Rehearse independent key access and restore permissions.
- **Ignoring dependencies and recovery order:** the database runs while queues, objects, or identities are incompatible. Build a recovery map and test end-to-end.
- **Excluding backup/restore from cost and capacity:** restores can run out of I/O, storage, or quota right during a disaster. Test on representative infrastructure.
- **Never exercising with anyone other than the runbook author:** procedures rely on tribal knowledge. Have appropriate on-call responders execute and flag unclear steps.
- **Skipping ransomware testing:** online backups can be compromised alongside production. Consider immutable/offline copies, clean rooms, and independent credentials.
- **Closing findings once docs are edited:** changes remain unproven. Re-run the affected test step.
- **Claiming full-system recovery from a narrow test:** conclusions overreach the evidence. Explicitly state scope and limitations.

Recoverability is proven only when data is actually restored, integrity is confirmed, required dependencies operate, and business journeys pass criteria within agreed time limits. Controlled exercises turn backup/restore plans into measurable operational capability, helping teams uncover gaps before production incidents occur and make evidence-based readiness decisions.
