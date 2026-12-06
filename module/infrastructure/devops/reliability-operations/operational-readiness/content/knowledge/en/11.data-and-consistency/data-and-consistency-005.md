# Managing Data Lifecycle, Retention Periods, and Deletion

Data lifecycle management defines how data is created, used, stored, transitioned to infrequent access, retained for a defined duration, and deleted once no valid purpose remains. An operationally ready service must demonstrate that data is kept long enough for business needs, can be recovered when necessary, and is purged on schedule per approved policies.

Data lifecycles do not occur solely inside primary databases. A single record can exist in replicas, caches, search indexes, message queues, data lakes, exports, logs, backups, user devices, or vendor systems. Deleting only from the source table without addressing copies and other data paths leaves deletion incomplete. Conversely, deleting too early can break transactions, auditing, recoverability, or established retention obligations.

In Operational Readiness, teams must turn retention and deletion requirements into verifiable processes: knowing where data resides, who owns it, when the retention clock starts, how systems enforce expiration, when holds must pause deletion, and what evidence confirms completion. This topic belongs to the `DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS` module, linking data consistency with security, backup/restore, runbooks, incident handling, and production handover.

## Why Is Data Lifecycle an Operational Requirement?

Data accumulating over time increases storage, backup, query, replication, observability, and incident-response costs. Old data no longer needed by the business still poses risks if it contains sensitive information, has overly broad access, or sits in unmanaged copies. On the other hand, deleting data prematurely can leave systems unable to reconcile, resolve disputes, recover transactions, or meet audit requirements.

A clear lifecycle policy helps:

- Retain data for the duration required for defined purposes.
- Limit stored sensitive data and reduce blast radius during incidents.
- Control storage, indexing, backup, and data transfer costs.
- Maintain performance by partitioning, archiving, or purging expired data.
- Ensure consistent deletion across all relevant systems.
- Preserve evidence of retention decisions, holds, and deletion outcomes.
- Equip operators to handle deletion requests, legal holds, recovery, and lifecycle job failures.

Retention and deletion must be considered from the design phase. If systems lack metadata tracking origin, owner, creation timestamp, purpose, and record relationships, identifying data for deletion later can become very difficult or impossible to execute accurately.

## Distinguishing Timelines and Concepts

A retention period is the duration data is permitted or required to be kept based on purpose and policy. Expiration is the milestone when data becomes eligible for the next lifecycle action. Deletion is the process of removing data from systems within the required scope. Archiving moves data to another storage method—typically for less frequent access—where data still exists and remains subject to policy.

| Concept | Meaning | Questions to answer |
|---|---|---|
| Data lifecycle | States from creation, use, storage, archiving to expiration and deletion | Which states does data pass through and who manages them? |
| Retention period | Duration data is kept based on purpose or obligation | Does the clock start at creation, transaction completion, account closure, or another milestone? |
| Expiration | Milestone when data becomes eligible for archiving or deletion | How does the system calculate deadlines and identify expired data? |
| Archive | Moving data to another repository or storage tier | Is data still accessible, who has access, and how long is it kept there? |
| Deletion | Removing data from the defined system scope | Which copies, indexes, caches, exports, and backups are processed? |
| Legal hold / retention hold | Pausing deletion per an authorized decision | Who places holds, what scope is affected, and when are they lifted? |
| Data minimization | Collecting and keeping only data needed for defined purposes | Which data can be omitted, truncated, or anonymized? |
| Data lineage | Tracking origin and where data is copied or transformed | Can a record be traced from source to every copy? |
| Secure disposal | Removing data using methods suited to storage type and sensitivity | How is unintended recovery prevented or mitigated? |

Never equate archiving with deletion. Moving a table to object storage, compressing files, or setting `archived=true` does not delete the data. Similarly, setting a TTL in a cache or database does not prove data has been removed from backups, replicas, logs, and downstream systems.

## Identifying Data and Owners Before Setting Retention Periods

Retention cannot be managed without knowing what data exists. Before designing retention schedules, teams must build an inventory and understand the paths each dataset takes.

### Building a Data Catalog

For each data group, record at least:

- Dataset, table, collection, topic, bucket, index, or file type name.
- Business purpose and dependent functions.
- Originating source, recording system, and systems receiving copies.
- Business owner (data owner) and technical manager (data custodian).
- Data classification, sensitivity level, and access requirements.
- Storage location, region, environment, and relevant vendors.
- Retention clock start trigger and terminating event.
- Retention duration, expiration action, and permitted exceptions.
- Archiving, deletion, verification, and backup-handling methods.
- Links to schemas, data flows, contracts, or policy decisions.

The catalog should include primary data, derived data, copies, analytics datasets, exports, caches, search indexes, telemetry containing business information, and vendor-processed data. Do not inventory databases alone; unstructured copies and temporary files are often the hardest to govern.

### Role Responsibilities

| Role | Typical responsibilities |
|---|---|
| Data owner | Defines purpose, classification, retention duration, and authorized viewers; approves exceptions within authority |
| Service owner | Ensures the service enforces data policies with operational budget and response procedures |
| Data custodian / Platform team | Operates storage, archives, backups, access controls, deletion jobs, and technical evidence |
| Security / Privacy / Legal | Advises on and approves domain-specific requirements, legal holds, and exception handling |
| Application team | Implements metadata, TTLs, deletion workflows, idempotency, and testing across data paths |
| Operations / SRE | Monitors jobs, alerts on failures, operates runbooks, tests backup/restore, and verifies status |
| Vendor owner | Confirms vendor-processed data scope, retention terms, and deletion evidence per contract |

Small teams may combine roles, but must explicitly state who decides retention periods and who executes deletions. Never let a job infer retention periods from table names or let an engineer unilaterally delete business data without an approved policy.

## Building a Retention Policy

Retention durations must stem from purpose, business need, contractual requirements, applicable regulations, and risk. No single retention period fits all data types. Responsible teams must confirm requirements with authorized organizational roles and document the rationale.

### Choosing the Retention Clock Start

Retention clocks can start from different events:

- Record creation timestamp.
- Transaction completion or contract termination timestamp.
- End date of a business or accounting period.
- Account closure or termination of service use.
- Time data is replaced, superseded, or no longer needed for its primary purpose.
- Conclusion of a support case or workflow.

Start triggers must be explicitly defined and computable from system data. For example, "keep 24 months" is incomplete without stating whether the 24 months run from record creation or contract end. For hierarchical data with child records, specify whether retention follows each child record or the parent record, and how referenced records are handled.

### Defining Minimum and Maximum Periods

Some data must be retained for at least a minimum period for business or defined obligations. Simultaneously, maximum limits prevent indefinite storage. Policies should distinguish both bounds:

- **Minimum retention:** period during which data must not be deleted early, absent another valid decision.
- **Maximum retention:** deadline to evaluate archiving or deletion once purpose ends and no valid hold remains.
- **Review date:** date for owners to reassess when retention depends on changing contracts or requirements.

If a dataset faces both minimum retention requirements and purpose-based deletion obligations, resolve conflicts with authorized stakeholders. Never default to "keep longer just to be safe," as over-retention creates risk and policy violations.

### Categorizing by Purpose and Sensitivity

Examples of common data categories:

| Data group | Potential purposes | Considerations when setting retention |
|---|---|---|
| Account profiles | Service delivery, access management, user support | Closure conditions, remaining transactions, or obligations |
| Transactions and invoices | Reconciliation, support, accounting, dispute resolution | Completion milestones, business cycles, integrity, confirmed retention rules |
| Sessions and tokens | Authentication and session continuity | Short lifespans, revocation, expiry, removal from caches or stores |
| Audit logs | Tracing access and administrative actions | Immutability, read permissions, duration, handling sensitive info in logs |
| Application logs | Diagnostics and service monitoring | Limiting personal data, short purpose-fit retention, controlled archiving |
| Telemetry | Measuring SLIs/SLOs, performance, system behavior | Cardinality, identifying fields, sampling, aggregation, raw data retention |
| Messages and events | Async communication, retries, integration | TTL, processing time, replay window, DLQ, downstream ingestion |
| Caches and search indexes | Accelerating access and search | Rebuildability, invalidation, TTL, removal lag after source deletion |
| Backups and snapshots | Failure or disaster recovery | Backup schedules, copy lifecycles, restore testing, post-restore deletions |
| Exports and temp files | Reporting, exchange, intermediate processing | Storage location, link expiry, file cleanup, downloaded copies |

These are inventory categories, not recommended retention periods. Each organization must set durations according to purpose and applicable policy. Never deduce universal day/month counts for logs, transactions, or accounts from examples alone.

### Policies Must Define Expiration Actions

Expiration does not always mean immediate deletion. Depending on data type, actions can include:

1. Secure deletion once no purpose or retention obligation remains.
2. Archiving to a colder storage tier with its own permissions and retention period.
3. Anonymization or aggregation if only statistical figures remain needed and the method satisfies requirements.
4. Retaining under an approved legal hold or retention hold.
5. Queuing for pending action when dependencies or safety checks are not yet satisfied.

Policies must state which actions are permitted, who decides, and how missed deadlines are handled. Pending states require an owner, reason, and review date; they must never become indefinite data dumps.

## Stages of the Data Lifecycle

A reference lifecycle may consist of these states:

```mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Active: Used for defined purpose
    Active --> Restricted: Frequent access no longer needed
    Restricted --> Archived: Moved to archive storage
    Active --> Expired: Expiration milestone reached
    Restricted --> Expired: Expiration milestone reached
    Archived --> Expired: Archive period ended
    Expired --> Hold: Valid hold exists
    Hold --> Expired: Hold lifted and re-evaluated
    Expired --> Deleting: Deletion authorized
    Deleting --> Deleted: Verified deleted across scope
    Deleting --> DeletionFailed: A deletion step failed
    DeletionFailed --> Deleting: Controlled retry
    Deleted --> [*]
```

States must have clear meanings and transition permissions. `Expired` only indicates data is due for processing; `Deleted` must only be used once deletion steps within scope are verified. If data is on hold, state must clearly record the reason, approver, and release conditions.

### Active and Restricted

`Active` is data currently serving functionality. `Restricted` is data no longer needing regular access or awaiting processing, so permissions may be narrowed, access logged, and usage restricted. `Restricted` does not mean data has been deleted or anonymized.

### Archive

Archiving moves data to another storage class or repository to cut costs or meet long-term retention needs. Before archiving, define format, encryption, metadata, searchability, retrieval time, access controls, and retrieval cost. Test that archived data can be read and decrypted via approved procedures.

Archives need their own retention policy. Never dump data into a "cold" bucket and forget its lifecycle. If archived data contains sensitive information, access controls, audits, key management, and deletion request handling still apply.

### Expired and Deletion Pending

Upon expiration, the system marks data eligible for processing. Before deleting, check legal holds, disputes, dependencies, transaction status, and retention policies. If a hold applies, skip held scope; otherwise, create a deletion task with explicit identifiers and scope.

Never run sweeping delete statements solely based on `created_at < now - interval` when exceptions, parent-child links, or varying retention rules exist. Query eligible records, verify counts, sample or dry-run, and execute in bounded batches.

## Designing Data Deletion Workflows

Deletion workflows must identify targets, scope, states, and copies. A typical workflow includes:

1. **Receive trigger or expiration event:** from retention jobs, valid requests, account closures, contract endings, or approved decisions.
2. **Identify identity and scope:** dataset, subject, record, tenant, copies, and downstream systems.
3. **Check preconditions:** minimum retention, legal holds, transaction status, retention obligations, and execution authority.
4. **Plan deletion:** define ordering, batch sizes, rate limits, dependencies, retries, and error recovery.
5. **Execute:** delete or revoke access per system, recording step-level progress.
6. **Sync copies:** replicas, caches, search indexes, queues, exports, analytics stores, and vendors per policy scope.
7. **Handle backups:** apply backup lifecycle, crypto-erasure plans, or post-restore re-deletion per policy.
8. **Verify:** check queries, indexes, downstream states, and in-scope stores.
9. **Audit and notify:** record metadata proving execution without retaining deleted data in audit logs.

### Logical vs. Physical Deletion

**Logical deletion (soft delete)** flags records as inactive or hidden from business flows. Useful for recovering accidental actions, async synchronization, or distributed tombstones, yet data remains in storage and may remain readable by queries or lower-privileged roles unless restricted.

**Physical deletion (hard delete)** removes records or objects from storage per system capability. However, pages, segments, snapshots, replicas, backups, or media may retain copies for some time. Thus, hard deletion in one database does not automatically prove removal from every copy.

**Cryptographic erasure** disables or destroys encryption keys scoped specifically to a dataset, rendering remaining ciphertext unreadable by the destroyed key. This works only when data is genuinely encrypted with properly scoped and managed keys, all key copies are handled, and no plaintext or out-of-scope exports remain. Destroying a shared key can wipe unrelated data; key hierarchies and destruction workflows must be designed upfront.

**Anonymization** transforms data so individuals can no longer be identified per evaluated criteria. Masking or pseudonymization may still allow re-linking via auxiliary data and therefore should not automatically be treated as deletion or full anonymization. Assess re-identification risk and remaining usage purpose.

### Batched Deletion and Load Control

Large-scale deletion jobs can place heavy load on databases, indexes, replication, and storage. Use batching, concurrency limits, and timeouts while monitoring locks, replication lag, I/O, queue depth, and completion times. Partition drops or object-storage lifecycle policies can help when appropriate, provided behavior with copies and holds is verified.

Never delete massive production datasets in one long-running transaction if it risks table locks or excessive WAL/transaction log growth. Favor checkpointed processes, small batches, and safe resumability. Define pause triggers during high load or incidents.

### Idempotency and Retries in Deletion Jobs

Deletion workflows can fail mid-flight. One step may delete a record before the worker disconnects and fails to record completion. On rerun, operations must behave safely if the target no longer exists.

Designs should include:

- Stable deletion request IDs for the same logical request.
- Idempotent operations at each target system.
- Per-step status tracking and durable checkpoints.
- Bounded retries with backoff, jitter, and deadlines.
- Dead-letter or intervention states for persistent failures.
- Resumability without skipping unverified steps.
- Reconciliation to catch lingering copies.

Never mark a request `Deleted` merely because a message was queued. Status must reflect per-target outcomes and actual verification depth.

## Handling Copies, Replicas, Caches, and Downstream Systems

In distributed systems, records commonly have multiple copies serving reads, search, analytics, and integrations. Data lineage helps trace paths and verify deletion propagation.

| Where data may exist | Handling to consider | Potential evidence |
|---|---|---|
| Primary database | Delete records, partitions, or encrypted data per policy | Query results and operation audit |
| Read replicas | Verify replication applied changes or tombstones | Replica lag and post-sync verification queries |
| Cache | Invalidate keys, namespaces, or wait out TTL per policy | Cache check results and invalidation status |
| Search index | Delete documents by ID and verify index refresh/compaction | Search queries after refresh completes |
| Message broker | Locate messages in queues, retry topics, or DLQs; handle per broker capability | Queue scans, retention, and message handling results |
| Data warehouse/lake | Delete or rebuild partitions/files and handle derived datasets | Job logs, manifests, and verification queries |
| Exports/file shares | Revoke links, delete objects, and handle managed copies | Object inventories, access logs, deletion results |
| SaaS/vendor | Execute contractual workflows, APIs, or vendor confirmations | Tickets, API responses, or agreed certificates/confirmations |
| Devices/clients | Revoke access, wipe synced data, or expire local cache as capable | Sync state and documented limitations |

Not every system supports instant individual deletions. If a queue cannot delete single messages, designs may store references in messages so consumers check tombstones before processing, or encrypt payloads with scoped keys revocable per scope. Evaluate methods upfront and ensure deleted data is not exposed after source removal.

### Tombstones and Propagation

A tombstone marks a record as deleted so deletion state propagates across replicas or synchronization pipelines. Retain tombstones long enough for slow consumers and replicas to observe the deletion. If compacted too early, lagging replicas or offline copies might resurrect deleted data.

Define tombstone retention, sync watermarks, and procedures when consumers stay offline longer than tombstone retention—requiring fresh snapshots, full resyncs, or blocking stale consumers before rejoining. Do not retain tombstones indefinitely as business data; they also need lifecycles and access controls.

### Derived and Aggregated Data

An analytical dataset may combine multiple sources. When a source is deleted, determine which derived datasets can still identify or re-link the subject. Truly aggregated data that cannot be traced back to individuals may be handled differently per policy, whereas pseudonymous IDs or feature stores may retain linkability.

Data lineage should record generating pipelines, join keys, refresh schedules, and deletion propagation methods. For aggregated datasets, owners must determine whether aggregation sufficiently strips identifiers or whether datasets must be rebuilt.

## Backups, Restores, and Deletion Requests

Backups pose a unique challenge: copies are retained for defined windows to meet RPO/RTO and disaster recovery needs. A deletion completed in production may not immediately purge data from immutable backups created earlier.

Policies must state clearly:

- Which backups contain that data type and each copy's expiration deadline.
- Whether individual records can be purged inside backups or only expire with the backup lifecycle.
- Whether backup data is encrypted with scoped keys.
- If using cryptographic erasure, which keys are destroyed, how key copies are handled, and what evidence confirms destruction.
- When restoring old backups, how deletions occurring after the backup timestamp are reapplied.
- Who is responsible for verifying restores do not resurrect deleted data.

### Deletion Ledger and Post-Restore Replay

A deletion ledger can store deletion request IDs, protected subject/record references, timestamps, system scopes, statuses, and policy versions. The ledger needs enough detail to reapply deletions after restore, yet must be designed not to become a redundant store of personal data. Use hashed identifiers or controlled internal tokens where aligned with security models.

After restoring a backup, the workflow can:

1. Restore data into an isolated environment or keep the service offline from live traffic.
2. Load the deletion ledger and retention/hold updates occurring after the backup timestamp.
3. Reapply deletions/tombstones for in-scope targets.
4. Synchronize replicas, caches, indexes, and downstream systems per procedure.
5. Verify counts, states, and deleted subjects.
6. Open live traffic only after required controls pass recovery criteria.

Never open production traffic immediately after a restore if the backup could resurrect deleted data or revoked access permissions. Include this step in recovery runbooks and test it realistically.

## Legal Holds and Retention Exceptions

A legal hold or retention hold is a valid directive pausing deletion within a defined scope. Holds can apply to an entity, account, set of transactions, timeframe, or dataset. Procedures must record requester, approver, basis, scope, start date, release conditions, and review schedule.

Operational principles:

- Record holds in an authoritative register and propagate them to relevant archive/delete jobs.
- Jobs must check holds close to execution time, avoiding stale status caches.
- Scope holds narrowly enough to avoid locking deletion of unrelated data.
- Once a hold is lifted, re-evaluate data under current retention policy; never extend indefinitely by default.
- Audit and control permissions for hold modifications.
- If holds cannot sync to a dependent system, halt risky deletion steps and escalate.

Never let developers or operators place ad-hoc holds outside the process. Conversely, never ignore holds simply because a job reached its schedule or storage is running low. When deletion requests conflict with retention obligations, escalate to the authorized role per organizational policy.

## Security and Access Control Across the Entire Lifecycle

Long retention increases the window during which data can be accessed or exposed. Archives must not be treated as needing less protection than production. Apply controls by data classification:

- Encryption in transit and at rest, including archives and backups.
- Key management, rotation, usage permissions, and scoped key destruction.
- Least privilege for retention, deletion, restore jobs, and archive access.
- Separation of duties between requesting, approving, and executing deletions when risk warrants.
- Auditing of read, export, hold, archive, restore, and delete operations.
- Minimizing sensitive data in logs, metrics, traces, and error messages.
- Ensuring secrets, credentials, and temp exports do not persist longer than needed.
- Removing data from test environments once purpose ends and applying matching classification controls.

Audit logs for deletions must prove who executed them, when, in what scope, with what outcome, and under which policy. Never log entire deleted payloads in audit logs, as doing so defeats deletion goals. Use reference IDs, hashes, counts, and minimal policy metadata.

## Testing and Verifying Deletion Workflows

A deletion workflow cannot be verified merely by checking that a job ran or primary table row counts dropped. Test eligibility conditions, copies, partial failures, backups, and reruns.

| Scenario | How to test | Expected outcome |
|---|---|---|
| Record reaches expiration | Create test data with known expiration milestones | Exact eligible records selected; non-expired records untouched |
| Active legal hold | Place valid hold on a subset of records | Job skips held scope and logs explanatory status |
| Hold lifted | Remove hold and rerun retention evaluation | Data is re-evaluated per policy rather than kept indefinitely |
| Partial deletion failure | Force a downstream system timeout mid-workflow | Status shows incomplete; retry resumes safely |
| Repeated job execution | Submit the same deletion request multiple times | No erroneous side effects; final state consistent |
| Slow replica | Inject replication lag or take consumer offline | Does not report completion before propagation criteria are met |
| Cache and index | Delete source while intentionally delaying invalidation in test | Detection mechanism catches lingering copies and resolves per SLA |
| Queue/DLQ | Leave related messages in retry queue or DLQ | Expired payloads are not reprocessed; consumer checks tombstones or policy |
| Old backup | Restore backup containing records deleted after backup time | Deletion ledger is reapplied before opening traffic |
| Archive | Attempt access and deletion of archive objects | Permissions, deadlines, and handling evidence meet policy |
| Vendor | Execute deletion flow in sandbox or per vendor confirmation | Status, scope, and evidence obtained per agreement |
| High load | Run deletion job under representative system load | Batching and concurrency do not degrade SLOs past thresholds |

### Completion Criteria

A deletion request should be marked complete only when:

- Scope and authorization basis are confirmed.
- No unresolved valid holds apply.
- In-scope source systems and copies report passing results.
- Caches, indexes, queues, archives, and vendors are handled per policy.
- Backups are handled per published lifecycle; if still retained until expiry, that status is accurately stated with access controls.
- Sufficient evidence exists for verification without re-storing deleted data.
- Incomplete steps retain individual owners, deadlines, and statuses rather than being masked by an overall status.

If immutable backups still retain data until expiry, do not claim "immediately deleted from all copies." State clearly that data is no longer used in production, backups are access-restricted, list expiry schedules, and note post-restore re-deletion procedures. Status descriptions must match reality and approved policies.

## Observability, Alerting, and Runbooks

Retention/deletion jobs are production workloads and require monitoring like any other service. Useful signals include:

- Counts of eligible records or objects per policy.
- Counts archived, deleted, held, pending, and failed.
- Age of the oldest incomplete deletion request.
- Batch success rates, retries, DLQ counts, and processing times.
- Replication lag, consumer lag, and cache/index propagation delays.
- Data volume by storage tier and growth rates.
- Active holds, holds approaching review, or unreviewed holds.
- Backups containing deleted-requested data and expected lifecycle expiry dates.
- Permission errors, key management errors, and archive/vendor access errors.

Alerts should fire when scheduled jobs miss runs, backlogs grow, overdue unprocessed data breaches thresholds, propagation misses targets, holds fail to apply, or deletion workflows fail repeatedly. Avoid putting personal identifiers or data contents in metric labels; use controlled internal IDs linking to appropriate lookup systems.

Runbooks must specify:

1. How to identify affected policy, owner, and data scope.
2. How to inspect jobs, checkpoints, batches, and each target system's status.
3. How to verify legal holds before rerunning.
4. How to pause jobs if accidental deletion or SLO impact is suspected.
5. How to retry or resume from checkpoints without skipping verification steps.
6. How to handle failed replicas, caches, indexes, queues, archives, and vendors.
7. How to apply the deletion ledger after a restore.
8. How to escalate missing permissions, conflicting policies, or unclear holds.
9. How to record audit trails and report outcomes per policy.

If accidental deletion by a job is suspected, immediately pause or throttle the job per runbook, preserve evidence, scope the impact, and assess backup recovery options. Never restore data into production before confirming deletion request statuses and obtaining authorization. A restore can resurrect legally deleted data.

## Example: Managing Data Lifecycle for a Transactional Service

Suppose a service stores account profiles, transactions, sessions, audit logs, and analytics data. Each group has a distinct purpose and retention period. Specific numbers are omitted below because they must derive from actual policies and applicable requirements.

The team follows these steps:

1. Data owner and service owner classify each dataset and define retention clock start triggers.
2. Engineering maps lineage from databases to replicas, caches, search indexes, events, warehouses, exports, and backups.
3. Policy states which datasets are archived, which are deleted on expiry, and which can be held.
4. Application team adds metadata for expiration timestamps, policy versions, and deletion references; retention jobs run in bounded batches.
5. Upon account closure, a workflow determines which data must be deleted versus what remains tied to transactions or holds, creating distinct deletion tasks.
6. Downstream consumers receive tombstones or deletion events, purge indexes/caches, and acknowledge results. If a consumer fails, the task stays pending rather than reporting complete.
7. Backups continue on published schedules; a deletion ledger ensures deleted data does not reappear after restore.
8. Dashboards display open tasks, backlog age, propagation errors, holds, and backups still within lifecycle.
9. ORR inspects end-to-end deletion evidence, operational permissions, runbooks, restore tests, and exception owners.

If a deletion request is blocked by a legal hold, the workflow retains only data within hold scope and records the approver and review date. Data outside hold scope proceeds per retention policy. Once the hold is lifted, the system re-evaluates and resumes the workflow without needing untraceable manual workarounds.

## Sample Retention and Deletion Policy

The YAML below illustrates profile structure. This is not a mandatory standard schema; fields must map to your organization's data management tools.

```yaml
dataset: transaction-records
owner:
  business: "transaction-data-owner"
  technical: "service-platform-team"
classification: "confidential"
purpose:
  - "transaction-fulfillment"
  - "reconciliation"
retention:
  start_event: "transaction_completed_at"
  period: "defined-by-approved-policy"
  minimum_period: "defined-if-applicable"
  maximum_period: "defined-by-approved-policy"
  expiry_action: "archive_then_delete"
  policy_version: "2026-01"
legal_hold:
  supported: true
  source_of_truth: "approved-hold-register"
  owner: "authorized-policy-owner"
deletion:
  workflow: "transaction-data-deletion"
  idempotency_key: "deletion-request-id"
  targets:
    - "primary-database"
    - "read-replicas"
    - "search-index"
    - "analytics-store"
    - "object-exports"
  backup_strategy: "expire-by-backup-lifecycle-and-reapply-deletion-on-restore"
verification:
  required_targets: "all-in-scope-targets"
  audit_reference: "deletion-ledger-id"
  owner: "service-operations"
```

Values such as `defined-by-approved-policy` and sample identifiers are placeholders, not actual durations. Real records must link to approved decisions, target system lists, and accessible evidence.

## Integrating Data Lifecycle into Operational Readiness Review

In ORR, the team must prove data has clear owners, purposes, and deadlines; archive/delete jobs work; and backup/restore preserves deletion outcomes. Reviewers should verify:

1. Does the inventory cover databases, replicas, caches, indexes, queues, warehouses, exports, logs, backups, and vendors?
2. Are data owner, service owner, and custodian assigned?
3. Are purpose, classification, clock start, and minimum/maximum periods approved?
4. Do retention jobs support dry runs, batch limits, checkpoints, retries, and pause controls?
5. Are legal holds checked close to deletion time and audited?
6. Are deletion workflows idempotent and resilient to partial failures?
7. Have tombstones, cache invalidation, index refreshes, and downstream propagation been verified?
8. Do backups have expiration schedules and post-restore deletion reapplication procedures?
9. Have archives been tested for encryption, permissions, auditing, and retrievability?
10. Do dashboards monitor backlogs, overdue items, errors, and propagation times?
11. Do runbooks cover pausing, retrying, holds, restores, and accidental deletion?
12. Do exceptions or unsupported systems have owners, mitigations, and deadlines?

Evidence can include data inventories, lineage diagrams, retention decisions, lifecycle configs, dry-run reports, deletion test results, audit references, backup policies, restore exercises, and dashboards. Evidence must tie to service version, policy version, environment, and test timestamp.

If the team cannot locate where data lives, does not know who authorizes deletion, or cannot prevent deleted data from reappearing after restore, these are readiness gaps to address by risk level. Never pass readiness merely because a primary table cleanup job succeeded.

## Verification Checklist

- [ ] Data inventory and data lineage cover all relevant storage systems.
- [ ] Each dataset has a purpose, classification, owner, and custodian.
- [ ] Retention defines start trigger, period, expiration action, and approval basis.
- [ ] Minimum/maximum retention and review dates are defined where applicable.
- [ ] Archives have access controls, encryption, recoverability, and separate retention periods.
- [ ] Deletion workflows clearly define scope and copies to process.
- [ ] Legal holds are checked and have audits, owners, scopes, and release conditions.
- [ ] Deletion jobs support dry runs, batch limits, checkpoints, idempotency, and bounded retries.
- [ ] Replicas, caches, search indexes, queues, analytics, exports, and vendors are handled per policy.
- [ ] Tombstones are retained long enough so slow replicas/consumers do not resurrect data.
- [ ] Backups have lifecycles and post-restore deletion reapplication workflows.
- [ ] Cryptographic erasure or anonymization is used only when technical conditions are proven.
- [ ] Audits record outcomes without re-storing deleted payloads.
- [ ] Dashboards and alerts monitor backlogs, overdue items, errors, and propagation delays.
- [ ] Runbooks cover pausing, retrying, escalation, and accidental deletion response.
- [ ] End-to-end deletion, legal hold, partial failure, backup restore, and high-load tests passed.

Mark non-applicable items with reasons. Passed items require matching evidence; pending states or exceptions need owners and deadlines. Never use a generic `Deleted` status to hide unverified target systems.

## Common Pitfalls

- **Deleting only from the primary database:** data can still persist in replicas, caches, indexes, queues, exports, warehouses, or vendors. Use lineage and verify per target.
- **Equating soft delete with complete deletion:** records remain in storage and backups. Explicitly distinguish state and subsequent physical deletion steps.
- **Failing to define retention clock start:** teams interpret periods differently and jobs select wrong records. Anchor durations to measurable business events.
- **Keeping data indefinitely "just in case":** increases risk and cost. Require justification, owner, and review date for every exception.
- **Archiving and forgetting deletion:** data still exists and requires permissions, encryption, auditing, and its own retention. Manage archives as systems in the inventory.
- **Non-idempotent deletion jobs:** post-error retries can skip items or corrupt state. Use request IDs, checkpoints, and step-by-step verification.
- **Ignoring legal holds:** data could be deleted while a hold directive is active. Check the authoritative hold register before executing.
- **Overlooking backups:** data can reappear after restores. Use deletion ledgers, valid crypto-erasure, or post-restore reapplication workflows.
- **Deleting too fast without load control:** jobs cause locks, replication lag, or SLO degradation. Batch work, cap concurrency, and implement pause conditions.
- **Treating pseudonymization as anonymization:** data can still be re-linked. Evaluate re-identification risk before applying different policies.
- **Writing full deleted data into audit logs:** audit logs inadvertently become copies retaining the data. Store minimal metadata and secure references only.
- **Reporting complete when merely queuing messages:** downstream systems may still fail or lag. Track per-target results and close only when criteria pass.

Good data lifecycle management combines approved policies with observable, verifiable technical mechanisms. When teams know where data resides, why it is retained, in what sequence it is deleted, and how to recover without resurrecting purged records, services achieve a more reliable operational foundation and can prove readiness with end-to-end evidence.
