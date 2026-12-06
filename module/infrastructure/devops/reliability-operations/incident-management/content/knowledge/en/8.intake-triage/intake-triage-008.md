# Prioritizing Data Protection Actions When Integrity Loss Is Suspected

An API returning HTTP 200 does not prove data was written correctly. Nor does a request timeout prove a transaction failed to commit. When mismatched balances, duplicate orders, disappearing records, altered access permissions, or queues replaying an event multiple times are detected, the response team must treat this as a **data integrity** risk and act to stop ongoing harm before trying to restore service.

**Prioritizing data protection actions when integrity loss is suspected** is the skill of recognizing signs that data may be wrong, assessing scope and risk severity, choosing safe containment measures, preserving evidence, and bringing the right specialists into Incident Command. The initial goal is to protect data state that may still be accurate, stop further wrong/duplicate/overwriting writes, preserve investigation and recovery capabilities, and avoid hasty actions that corrupt data or destroy evidence.

Not every anomaly is corruption; it may be sync lag, stale caches, un-updated projections, or a report using the wrong denominator. Yet when credible signs appear of data loss, incorrect edits, duplicates, misordering, unauthorized mutation, or uncertain transaction states, escalate per policy and apply authorized protective measures. **Do not wait for root cause or a full count of affected records before beginning containment.**

This lesson belongs to the **Intake and Triage** chapter of module `DEVOPS_INCIDENT_MANAGEMENT`. The module builds service incident management capabilities from detection, impact classification, and Incident Command organization through investigation, mitigation, recovery verification, emergency communications, blameless postmortems, runbook improvement, and drills. This content focuses on prioritizing data protection decisions during intake/triage; it does not replace specialized procedures from Security, Privacy, Database, Payment, Legal, or Data Governance.

## Learning Objectives

After completing this lesson, learners can:

1. Recognize signs of suspected integrity loss: missing, wrong, duplicate, stale, out-of-order, unauthorized mutation, and uncertain state.
2. Distinguish data integrity issues from availability, latency, replication lag, and cache inconsistency.
3. Assess impact by data class, business object, tenant, operation, time, and spread potential.
4. Prioritize containment to stop ongoing bad writes, duplicate-inducing retries/replays, or state-overwriting automation.
5. Coordinate with proper authority before pausing writers, quarantining, disabling features, isolating credentials, or failing over.
6. Preserve logs, audit trails, snapshots, backups, and metadata for investigation/recovery.
7. Distinguish containment, evidence preservation, repair, restore, reconciliation, and recovery verification.
8. Record facts, hypotheses, unknowns, actions, owners, and next updates in incident handoffs.
9. Verify recovery using business invariants and reconciliation, not just health checks or API success.

## 1. What Is Data Integrity in Incident Response?

Data integrity is the degree to which data remains accurate, complete, consistent, traceable, and modified only by authorized operations throughout its lifecycle. Depending on the system, key properties may include:

- **Accuracy:** values faithfully reflect the underlying event/business action.
- **Completeness:** no required records, events, fields, or relationships are missing.
- **Consistency:** replicas, tables, services, and ledgers obey the same rules.
- **Uniqueness:** no duplicates created outside permitted semantics.
- **Ordering:** events/state transitions occur in the right sequence.
- **Validity:** data satisfies schemas, constraints, and business invariants.
- **Authorization/provenance:** changes are performed by valid actors/processes with audit trails.

An incident can violate one property while preserving others. For example:

- A record has all fields populated yet the wrong amount (accuracy).
- An event is published yet missed by a consumer (completeness).
- Two systems hold differing states (consistency).
- Retries create two orders for one logical operation (uniqueness).
- Events transition to refunded before captured, or closed before created (ordering).
- An unauthorized role modifies an owner field (authorization).

### 1.1. Why Integrity Is Often More Dangerous Than a Display Bug

A UI glitch may vanish on reload; bad data can persist long after services turn green. A timeout can trigger client retries after the original transaction already committed. A replay job can overwrite newer state with old data. Replica lag can make users read stale data and make wrong decisions.

Therefore, data integrity response must answer two questions in parallel:

1. **How do we stop additional bad data or loss of good state?**
2. **How do we retain enough evidence to scope and repair what is already affected?**

## 2. Recognizing Signals of Suspected Integrity Issues

You do not need confirmed corruption before escalating. Evaluate these signals against policy and business context:

| Signal Group | Examples | First Questions |
|---|---|---|
| Missing data | Order/payment/event missing where expected | Has the record not arrived yet, was it deleted, or just not projected? |
| Incorrect value | Wrong amount, owner, status, or timestamp | Which authoritative source confirms the right value? |
| Duplicate | Two orders/payments/events for one operation | Is this a valid retry or a duplicate side effect? |
| Unauthorized mutation | Actor/role edits data outside permissions | Is immediate Security/Privacy escalation required? |
| Invalid transition | Refunded before captured or closed before created | Which state machine/invariant was violated? |
| Partial write | Header exists without line items | What happened along the transaction boundary/commit path? |
| Cross-system mismatch | Ledger disagrees with order DB or reports | Which system is the system of record? |
| Unexpected deletion | Records/partitions/files disappeared | Was there a TTL, retention rule, lifecycle job, or delete event? |
| Stale data | UI/reports display old status | Cache/replica lag, or is the authoritative source also wrong? |
| Corrupt artifact | Backup/export/file checksum mismatch | Is there an independent verifiable copy? |
| Audit gap | Missing required actor/change record | Was logging delayed, dropped, or tampered with? |
| Schema/encoding issue | Truncation, bad parsing, wrong timezone/currency conversion | What raw data and transform caused the drift? |

### 2.1. Signals from Business Invariants

A business invariant is a rule that must always hold in the domain. Examples:

- Allocated amounts equal total transaction amount under the same currency and rounding rules.
- One logical order has only one valid terminal state.
- Total debits and credits balance per ledger rules.
- An event ID is applied at most once in consumers with business-level exactly-once semantics.
- Every child record references a valid parent.
- Inventory cannot go negative unless the business model permits it.
- A user/tenant cannot read or modify objects outside their authorized boundary.

When an invariant breaks, record the invariant name, verification source, scope, time, and sample count. Never write merely "data looks wrong."

### 2.2. Signals from Multiple Independent Sources

A dashboard may pull from the very projection that is broken. Cross-check against appropriate independent sources:

- Primary ledger and provider settlement.
- Source database and downstream projections.
- Producer event log and consumer offsets.
- Audit log and business object history.
- Snapshots/checksums and backup catalog.
- Customer reports and server-side traces.

Never treat two dashboards reading the same table as two independent sources.

## 3. Distinguishing Integrity Issues from Unsynchronized State

Some symptoms look like corruption yet stem from consistency lag. This does not reduce protection requirements when potential consequences are high; it simply guides proper verification.

| Symptom | Could Be | How to Distinguish |
|---|---|---|
| Report missing recent records | Projection lag | Compare source commits, consumer lag, and freshness contracts |
| UI shows old status | Stale cache | Cross-check system of record and cache invalidation |
| Replica lacks recent writes | Replication lag | Check replication position/LSN/GTID and consistency guarantees |
| Request timeout, no response | Unknown commit outcome | Look up transaction/ledger/idempotency records before retrying |
| Two identical events | Valid at-least-once delivery | Check event ID, deduplication keys, and side effects |
| Records deleted on schedule | Retention/lifecycle policy | Check policy, actor, and audit events |
| Totals disagree | Window/currency/rounding mismatch | Align time range, timezone, units, and calculation rules |

### 3.1. Unknown Commit Outcome

This is critical in payments and orders:

1. Client submits operation.
2. Service commits transaction successfully.
3. Response drops or times out.
4. Client does not know whether the operation committed.
5. Retrying without idempotency creates a second side effect.

Therefore, state must stay **pending/unknown** until checked by idempotency key, transaction ID, or ledger. Never convert timeouts into definitive failures and never advise blind retries.

### 3.2. At-Least-Once Delivery Does Not Equal Corruption

Queues can redeliver messages after crashes or timeouts. That is normal semantics in many systems. Integrity issues arise when consumers create duplicate side effects due to missing idempotency/deduplication or flawed state transitions.

Check:

- Message ID and logical operation ID.
- Delivery count, redelivery reason, and consumer offset.
- Idempotency keys/unique constraints.
- Whether the side effect already committed.
- Whether deduplication records remain within retention.

## 4. Classifying Risk and Prioritizing Protection

Priority does not depend solely on record counts. A wrong modification on one ledger or one tenant can carry far greater consequences than many minor display glitches.

Evaluate by:

- **Data class:** financial ledger, identity/access, personal data, health/safety, configuration, analytics, cache.
- **Business criticality:** transactions, entitlements, fulfillment, regulatory reporting, audits.
- **Integrity property:** wrong value, missing, duplicate, unauthorized, misordered, untraceable.
- **Scope:** tenant, account, region, object, partition, time window.
- **Propagation:** downstream systems, exports, notifications, external partners.
- **Reversibility:** whether data can be reconstructed from a system of record.
- **Time sensitivity:** are bad writes still ongoing? Are backups/retention about to overwrite or expire?
- **Confidence:** which sources confirm it, and what remains unknown?

### 4.1. Situations Requiring Immediate Escalation

Per policy, engage the IC and domain owners immediately when signs appear of:

- Unauthorized access or unauthorized mutation.
- Unclear financial ledger/payment/order state or duplicates.
- Mass or ongoing deletion/modification of data.
- Loss of audit trails, backups, or recoverability.
- A job/consumer continuing to write bad data across partitions/tenants.
- Potential export or external sharing of bad data.
- Potentially inaccurate safety-critical or regulatory records.
- Primary and replicas/backups potentially impacted together.

Do not wait to finish impact counts. Escalate first, quantify concurrently.

### 4.2. Assessing Severity Under Current Policy

Handoffs should state impact, data class, violated business invariant, scope, propagation, reversibility, and confidence. The IC alongside Security/Data/Payment/Privacy owners sets severity per policy. This lesson does not set SEV thresholds or replace legal/industry regulations.

## 5. Priority Principle: Protect First, Repair Later

When integrity is suspected, a helpful order of thinking is:

1. **Stop further harm:** block operations likely to continue writing bad data, deleting, duplicating, or propagating.
2. **Protect known-good state:** safeguard data sources, backups, replicas, and checkpoints that may still be clean.
3. **Preserve evidence:** retain audits, logs, offsets, snapshots, job states, and metadata.
4. **Bound the scope:** identify objects/tenants/partitions/time ranges and downstream propagation.
5. **Choose a safe repair path:** controlled reconciliation, replay, restore, or compensation.
6. **Verify invariants:** prove data and business outcomes returned to valid states.

It is not always a rigid sequence. A security incident may require immediate containment; a database owner may need to freeze state before an operation wipes evidence. The IC and domain owners coordinate sequence based on actual risk.

## 6. Containment: Stopping Further Bad Data

Containment limits damage during investigation. It may temporarily reduce availability or throughput; trade-offs must be evaluated and communicated by the IC/owners.

### 6.1. Common Containment Measures

| Measure | Purpose | What Must Be Verified |
|---|---|---|
| Pause/stop writer or consumer | Stop bad writes from continuing | Scope, queue retention, in-flight side effects |
| Quarantine tenant/partition/object | Isolate suspected data/cohort | Impact on other tenants or shared partitions |
| Disable feature/automation | Block mutating code path | Flag propagation and runtime state |
| Disable destructive job | Stop ongoing delete/overwrite/backfill | Job scheduler, in-flight tasks, and owner |
| Restrict write permissions | Block suspected actor/path | Break-glass rights, service accounts, recovery access |
| Rate limit or shed load | Relieve pressure on data systems | Critical operation priority, retry behavior |
| Isolate external integration | Stop bad events/commands spreading outward | Callbacks, reconciliation, and external state |
| Freeze risky migration | Halt ongoing schema/data changes | Transaction/lock state and compatibility |

### 6.2. Choose the Narrowest Effective Containment

Prefer containment bounded to the failure domain backed by evidence:

- One tenant affected: consider quarantining that tenant per policy.
- One consumer group creating duplicates: pause that group if safe, rather than stopping the entire broker by default.
- One batch job overwriting data: stop that job/partition after checking in-flight work.
- One feature flag opening a bad code path: disable the target cohort after IC/change owner approval.

If scope is unclear and mutations are spreading, broader containment may be needed. Record rationale, availability impact, and lift conditions.

### 6.3. Pausing Does Not Automatically Make Data Safe

When stopping a writer:

- In-flight transactions may still commit.
- Other workers may keep writing.
- Queues may keep accepting messages.
- External providers may have already executed side effects.
- Scheduled jobs or retry queues may run again.
- Replicas may keep applying logs.

Verify all related write paths and in-flight states; never assume stopping one process stops all writes.

## 7. Authority and Coordination Before Data-Protection Actions

Actions like pausing writers, revoking credentials, promoting replicas, restoring backups, disabling integrations, or quarantining tenants carry major consequences. Follow organizational authority and emergency procedures.

| Role | Responsibility |
|---|---|
| Incident Commander | Coordinates, prioritizes, classifies, and decides per authority/policy |
| Database/Data Platform Owner | Evaluates transactions, consistency, backups, replication, and recovery |
| Service Technical Lead | Identifies code paths, writers, consumers, retries, and in-flight work |
| Data Owner/Steward | Identifies systems of record, invariants, data classes, and semantics |
| Payment/Finance Owner | Verifies ledgers, settlements, duplicates, and reconciliation |
| Security/Privacy | Investigates unauthorized access/mutation, preserves evidence, handles containment |
| SRE/Platform | Supports infrastructure, snapshots, storage, access, and runtime controls |
| Scribe | Records timelines, actions, approvals, evidence, and ownership |
| Comms/Support | Communicates verified scope and approved messaging |

### 7.1. Questions Before Stopping a Writer or Consumer

- Which exact writer/consumer/job is generating mutations?
- Are transactions in flight or batches currently running?
- Will pausing drop messages, time out transactions, or break ordering?
- Is queue retention/TTL long enough to wait out the pause?
- Are there other downstream writers or manual processes?
- Who approves, who executes, and who verifies?
- What are the stop conditions and safe resume procedure?

### 7.2. Questions Before Changing Permissions/Credentials

- Which actor/credential is suspected and what evidence supports it?
- Which services/tenants share that credential?
- Is there a safe, audited break-glass path?
- Could rotation/revocation cause unintended outages for other services?
- Has the Security/Privacy owner been notified per procedure?

Never put secrets into incident channels. Use secret managers and audited access workflows.

## 8. Preserving Evidence and Data State

Containment must not destroy the ability to determine what happened. Evidence preservation is its own workstream, coordinated with Data/Security owners.

### 8.1. Evidence Types to Consider

- Database transaction/audit logs and change history.
- Application logs, traces, request/correlation IDs.
- Queue offsets, message IDs, delivery counts, consumer checkpoints.
- Job scheduler histories, run IDs, input/output manifests.
- Backup catalogs, snapshot IDs, restore points, and retention metadata.
- Replication positions/lag and replica topology.
- Schema/migration versions, constraints, and index states.
- IAM/access audits, actor identities, and permission changes.
- Checksums, row counts, object version IDs, and manifests.
- Provider receipts, settlement files, and webhook/callback histories.

### 8.2. Record Metadata Instead of Copying Sensitive Data

Incident records should contain:

- Evidence ID and access-controlled storage location.
- Capture timestamp and timezone.
- Source, system, cluster, tenant/partition.
- Snapshot/backup/checkpoint identifier.
- Hash/checksum and generation method if applicable.
- Collector, verifier, and chain-of-custody per policy.
- Limitations, retention, and access status.

Never paste raw PII, payment credentials, private keys, or secrets into unauthorized chats/tickets. Reference only approved evidence stores.

### 8.3. A Snapshot Is Not Automatically a Recoverable Backup

A snapshot may:

- Be inconsistent if not coordinated with transaction/log state.
- Exclude object stores, queues, or external systems.
- Have broken access permissions or missing encryption keys.
- Already contain bad data prior to capture time.
- Have short retention or share a failure domain with primary.

Verify snapshot type, consistency guarantees, restore procedures, key access, and independence. Never claim "we have a safe backup" just because the catalog lists a snapshot.

## 9. Protecting Backups, Replicas, and Potentially Clean Copies

When integrity is suspected, backups and replicas can also be endangered by replication or retention.

### 9.1. Replicas Are Not Always Clean Copies

- Synchronous replicas may have already received the exact same bad writes.
- Asynchronous replicas may lag yet hold pre-mutation state.
- A replica may have already applied bad deletes/updates.
- Failover may promote a node missing logs or already carrying corruption.

Before promoting or failing over, the Data Platform Owner must verify replication position, consistency, write history, and policy.

### 9.2. Protecting Restore Points

Check:

- Backups/snapshots taken prior to the earliest suspected time.
- Immutable/WORM retention if supported by the organization.
- Backup catalog and delete/modify permissions.
- Encryption keys and decryption capability.
- Offsite/cross-account/cross-region copies.
- Latest restore tests and known limitations.

Never delete, overwrite, rotate, or expire copies potentially needed for investigation. If credential compromise is suspected, coordinate with Security/Storage owners to protect backup accounts and audits.

### 9.3. Choosing Data Checkpoints to Retain

Explicitly record:

- Earliest plausible corruption time.
- Latest known-good checkpoint.
- First known-bad observation.
- Backup/snapshot/replica positions around those times.
- Log/CDC/queue retention that might expire before investigation finishes.

When onset is unclear, retain multiple plausible restore points per policy rather than picking one timestamp on guesswork.

## 10. Defining the Scope of Affected Data

Scope must be concrete down to data objects and propagation paths.

### 10.1. Scope Dimensions

| Dimension | Examples |
|---|---|
| System of record | Ledger, order DB, identity store |
| Data object | Account, order, payment, inventory item, report |
| Tenant/customer | Tenant ID, account cohort |
| Region/shard/partition | DB shard, queue partition, object prefix |
| Operation | Create/update/delete/transfer/refund/replay |
| Actor/path | Service account, user role, job, API, integration |
| Time | Event time, commit time, first bad, last known good |
| Downstream | Exports, analytics, caches, notifications, partners |
| Data class | Financial, personal, operational, configuration |

### 10.2. Status Classification

- **Confirmed affected:** direct evidence that invariants or objects are wrong/missing/duplicate/unauthorized.
- **Likely affected:** belongs to a suspected cohort/path with strong evidence, pending per-object check.
- **Checked unaffected:** verified via suitable sources in a specific scope and window.
- **Unknown/unobserved:** missing telemetry, retention, access, or authoritative definition.
- **Recovered/reconciled:** repaired or reconciled and meeting recovery criteria.

Never use "unaffected" when alerts are merely absent. Never call "recovered" after merely replaying or restoring without checking invariants.

### 10.3. Quantifying Without Adding Risk

Prefer read-only queries, snapshots, or safe aggregates. Avoid load-inducing full-table scans during an incident unless approved by the DB owner. Record:

- Inspected object count and denominator.
- Time window and timezone.
- Filters/partitions/tenants.
- Query version and consistency level.
- Sampling/limits and false-negative risk.
- Whether counts reflect unique logical objects or raw events/attempts.

Example:

> Confirmed 42/12,400 payment ledger entries in shard A have invalid state transitions during 08:00–09:00 UTC. Shards B/C not yet checked; do not extrapolate the same rate system-wide.

## 11. Identifying the System of Record and Business Invariants

When two systems disagree, identify which source is authoritative for each attribute.

Examples:

- Payment provider confirms capture; internal ledger records financial postings.
- Order service manages order lifecycle; search index is a projection.
- Identity provider is source of tokens; application database stores profiles.
- Inventory ledger manages stock movements; dashboard is an aggregate.

No single system of record owns every field. Record:

- Object/attribute under inspection.
- Authoritative source for that attribute.
- Event/transaction IDs linking systems.
- Time, currency, rounding, and timezone rules.
- Invariants and valid states.
- Owner confirming semantics.

### 11.1. Example: Order and Payment States Disagree

Order shows PENDING, provider returns CAPTURED, ledger has no posting. You cannot just update the order to PAID based on one isolated response. The Payment Owner must reconcile provider reference, ledger, idempotency key, and settlement semantics before repairing.

### 11.2. Example: Report Wrong While Source Is Correct

A report projection misses events due to consumer lag, while source ledger and event log are intact. This may be a processing/reconciliation issue rather than source data loss. Containment may mean pausing report distribution/exports, protecting event retention, and safely catching up consumers.

## 12. Controlling Retries, Replays, and Automation

Retries/replays can rescue missed data, yet can also duplicate side effects or overwrite valid states.

### 12.1. Before Retrying

- Do we know whether the original operation committed?
- Is there a stable idempotency key?
- Is that key retained across the entire retry window?
- Are unique constraints/deduplication functioning?
- Does the operation have side effects outside the DB?
- Could retries execute in parallel or out of order?
- Can current state be queried before retrying?

### 12.2. Before Replaying Queues/Events

- Identify event range, offsets, and partitions.
- Preserve current checkpoints/offsets.
- Check consumer idempotency and schema compatibility.
- Identify side effects already executed.
- Consider replaying into an isolated target/staging first if available.
- Cap batch size/rate and monitor duplicates/errors.
- Set stop conditions and an accountable owner.

Never replay an entire production queue just to "see if the errors clear."

### 12.3. Controlling Scheduled Jobs and Backfills

When suspecting a job wrote bad data:

- Identify scheduler, run ID, input manifest, and output range.
- Hold subsequent runs or stop the job per authority.
- Check in-flight tasks/partitions.
- Retain logs, checkpoints, and output artifacts.
- Do not rerun the job before confirming idempotency and write semantics.
- Build a repair/rebuild plan with dry-runs and review.

## 13. Choosing Repair, Reconciliation, Restore, or Compensation

These paths differ significantly and require domain owners.

| Approach | When to Use | Key Conditions |
|---|---|---|
| Reconciliation | Two systems drifted yet an authoritative source exists | Authoritative source, matching keys, rules, and exception handling |
| Targeted repair | Scope of bad objects is bounded and identified | Reviewed mapping, before/after, audit, and dry-run |
| Replay/reprocess | Events/jobs were not processed properly | Idempotency, ordering, deduplication, and bounded range |
| Restore | Source data lost/corrupted and valid restore point exists | Consistent backup, PITR/logs, dependency coordination |
| Compensation | Side effect already occurred and cannot directly roll back | Business approval, ledger trail, and idempotent compensation |
| Rebuild projection | System of record is valid; downstream projection is wrong | Reproducible inputs, versioned logic, and validation |

### 13.1. Never Edit Directly Before Confirming Semantics

A quick SQL update might make a dashboard look right while breaking ledgers, audits, or downstream events. Repairs require:

- Business owner confirming intended values.
- Data/DB owner confirming execution method.
- Scope and queries identifying target objects.
- Dry-run/counts and expected outcomes.
- Approval/change record per policy.
- Appropriate backups/snapshots/evidence.
- Before/after audits and verification.
- Stop/rollback/compensation plan if results diverge.

### 13.2. Restoring Can Fix This Fault While Losing Other Valid Writes

A point-in-time restore prior to corruption can discard valid transactions committed afterward. Determine:

- Restore scope: entire cluster, database, table, tenant, or object.
- Valid writes occurring after the restore point.
- How valid writes will be captured and replayed.
- External side effects outside the database.
- Cross-system consistency and ordering.
- Maintenance window and user impact.

Never restore an entire production database based solely on a hypothesis or a single backup timestamp.

## 14. Recovery Verification: Proving Data Is Right Again

Green service health is not a sufficient recovery gate for data integrity.

### 14.1. Verification Layers

1. **Technical:** writers/consumers running cleanly, error rates and replication states stable.
2. **Structural:** schemas, constraints, references, checksums, and object counts valid.
3. **Business:** invariants, ledger totals, state transitions, and reconciliations pass.
4. **Scope:** all affected tenants/partitions/regions verified.
5. **Downstream:** caches, projections, exports, notifications, and partner systems updated.
6. **Durability:** post-repair backups/checkpoints taken and verified per policy.
7. **Monitoring:** guardrails watching for recurrence over an appropriate window.

### 14.2. Recovery Criteria Must Be Concrete

Examples:

- No unauthorized writers remain; access audits reviewed.
- Every payment operation in scope has a reconciled final state.
- Duplicate logical orders classified and compensated per policy.
- Ledger invariants balance across involved partitions.
- Queue backlog drained, no unexpected TTL expirations.
- Downstream projections meet freshness contracts.
- Post-repair snapshots/backups readable/restorable per procedure.

### 14.3. Recovery Can Progress by Cohort

Region A may be clean while region B is still replaying; tenant X may be reconciled while tenant Y stays unknown. Track recovery by cohort and keep the incident/monitoring open per policy until required gates pass.

## 15. Coordinating Incident Command and Communications

### 15.1. Handoff to the IC

An update packet needs:

> **Data integrity concern:** [object/invariant]. **Confirmed facts:** [sources and scope]. **Suspected scope:** [tenant/partition/time]. **Current risk:** [mutation/propagation/retry]. **Containment:** [proposed/approved/applied/effective]. **Evidence preserved:** [IDs]. **Unknowns:** [owner]. **Decision needed:** [pause/quarantine/permission/restore]. **Next update:** [time/trigger].

### 15.2. Assigning Workstreams

- Containment: stop mutations/propagation.
- Evidence: retain logs, snapshots, audits, checkpoints.
- Scope: quantify objects/tenants/time.
- Data semantics: systems of record and invariants.
- Recovery: repair/replay/restore/reconciliation plan.
- Security/Privacy: access/actor/data exposure.
- Communications: stakeholder/customer updates.

One IC can coordinate multiple workstreams; each workstream still needs an owner and concrete deliverables.

### 15.3. Cautious Communications

Never say:

- "No data was lost" before reconciliation finishes.
- "All transactions are safe" while pending/unknown items exist.
- "Recovered" just because the API returns 200.
- "No unauthorized access" before audits are reviewed.

You can say:

> "We are investigating an inconsistency in [data type/journey] states within [verified scope]. A subset of operations are being held for reconciliation. The team has applied [confirmed containment] to prevent further impact and is verifying integrity before confirming completion. Next update: [milestone]."

Public statements, notification obligations, and legal wording must be approved by authorized roles.

## 16. Practice Example: Payment Timeouts and Uncertain State

**Hypothetical context:** Checkout sends payment requests. Several time out after the provider receives them. Internal orders stay PENDING; the provider may have captured. Clients retry automatically.

### 16.1. Risks

- Duplicate captures if retries lack idempotency.
- Order and ledger out of sync.
- Customers charged without seeing orders.
- Late or duplicate callbacks.
- Support advising retries increases duplicates.

### 16.2. Priority Actions

1. Escalate to IC and Payment Owner per policy.
2. Record pending/unknown state rather than classifying definitively failed.
3. Pause automatic retries or bound duplicate-prone paths only per authority and system design.
4. Preserve request IDs, idempotency key references, provider references, callback logs, and ledger evidence in an appropriate store.
5. Reconcile per logical operation against provider/ledger.
6. Determine whether each transaction captured, declined, never arrived, or remains unclear.
7. Execute compensation/refunds or finalize orders per business/payment policy.
8. Verify every logical operation has a single valid outcome and full audit trail.

### 16.3. Sample Handoff

> "Production Checkout has 70 logical payment operations pending/unknown in the 09:15 UTC snapshot following timeouts to the provider. Unconfirmed whether provider captured; blind retries must not be advised. Payment Owner is reconciling via provider references and ledger. Retry automation is under review for containment per IC. Evidence IDs: [restricted refs]. Need IC to coordinate Payment/Checkout and decide on bounding retries."

## 17. Practice Example: Backfill Job Writing Bad Data

**Hypothetical context:** A backfill running on tenant cohort X applies the wrong timezone and overwrites `effective_at` on records. The job is still running.

### 17.1. Priorities

- Identify job/run ID, code/config version, and input range.
- Page IC, Data Owner, and Database Owner.
- Hold subsequent runs or stop the job per authority; check in-flight partitions.
- Preserve input manifests, logs, checkpoints, outputs, and audits.
- Identify written, unwritten, and potentially rewritable record ranges.
- Protect backups/restore points prior to the earliest possible bad write.
- Do not rerun the backfill with fixed code before finalizing a repair plan.

### 17.2. Controlled Repair

- Confirm timezone semantics and authoritative source.
- Run read-only queries to count scope.
- Build a dry-run mapping old → new intended values.
- Review representative samples across tenants/timezones.
- Approve the change/repair.
- Execute in small batches with checkpoints and stop conditions.
- Verify invariants and samples after each batch.
- Update projections/downstream once the source is valid.

## 18. Practice Example: Unauthorized Mutation

**Hypothetical context:** Audit logs show a service account modifying owner fields on objects outside its authorized tenant.

### 18.1. Initial Actions

1. Trigger Security/Privacy incident procedures and notify the IC per policy.
2. Preserve audit/access logs, actor IDs, sessions/references, and object IDs in a restricted store.
3. Coordinate with Security to revoke/isolate credentials or policies; do not revoke shared credentials unilaterally and cause unintended outages.
4. Determine time window, tenant boundaries, object scope, and downstream access/exports.
5. Stop further mutations via approved plan.
6. Preserve evidence and chain-of-custody.
7. Assess data disclosure, access, and notification obligations with specialized roles.

### 18.2. What to Avoid

- Deleting logs or editing records to "hide" abnormal state.
- Posting raw PII/tokens in general incident channels.
- Revoking a shared credential without assessing blast radius/authority.
- Concluding no exfiltration occurred simply because no download event appeared yet.
- Communicating externally before authorized roles approve wording.

## 19. Data Protection Decision Runbook Flow

```mermaid
flowchart TD
    A["Suspected integrity signal"] --> B["Record object, invariant, source, and as-of"]
    B --> C{"Ongoing or spreading risk?"}
    C -->|Yes| D["Escalate to IC and domain owner immediately"]
    C -->|Unclear| D
    D --> E["Assess writers, consumers, jobs, retries, and external side effects"]
    E --> F{"Safe containment decided by authority?"}
    F -->|Yes| G["Apply bounded containment; verify effective state"]
    F -->|Not yet| H["Maintain safe status quo; request decision"]
    G --> I["Preserve logs, audits, snapshots, backups, checkpoints"]
    H --> I
    I --> J["Bound scope and identify system of record/invariants"]
    J --> K["Select reconciliation, repair, replay, restore, or compensation"]
    K --> L["Review, dry-run, approval, and controlled execution"]
    L --> M["Verify invariants, downstream state, and durability"]
    M --> N["Monitor recurrence, update scope, and communicate"]
```

## 20. YAML Template for Data Integrity Incident Intake

The template below is an illustrative framework, not a production schema. Values explain structure only; replace with your real incident system and policies.

```yaml
incident:
  id: "INC-DATA-EXAMPLE-008"
  service: "checkout"
  environment: "production"
  opened_at: "2026-12-01T09:20:00Z"
  snapshot_as_of: "2026-12-01T09:20:00Z"
  severity: "PENDING_IC_ASSESSMENT"

integrity_signal:
  data_class: "PAYMENT_AND_ORDER_STATE"
  object_type: "logical-payment-operation"
  invariant: "One logical operation must have one reconciled final outcome"
  symptom:
    - "Client request timed out after provider submission"
    - "Internal order remains pending"
  suspected_properties:
    - "COMPLETENESS"
    - "CONSISTENCY"
    - "UNIQUENESS"
  facts:
    - "70 logical operations are pending/unknown in the current snapshot"
  hypotheses:
    - "Provider may have committed operations whose response was lost"
  unknowns:
    - "Final provider state for each operation"
    - "Whether retry created duplicate side effects"

scope:
  confirmed:
    - "Checkout / region-a / 09:10-09:15 UTC"
  likely:
    - "Payment operations sharing the same provider path"
  checked_unaffected: []
  unknown:
    - "Other regions"
    - "Unique customer count"
  magnitude:
    unit: "logical operations"
    started: 1000
    pending_unknown: 70
    time_window: "2026-12-01T09:10:00Z..09:15:00Z"

containment:
  risk_of_further_mutation: "RETRY_MAY_DUPLICATE_SIDE_EFFECT"
  proposed:
    - "Review and bound automatic retry path"
  approved_by: "PENDING_IC_AND_PAYMENT_OWNER"
  applied: []
  effective_state: "NOT_YET_VERIFIED"
  stop_condition: "Any evidence of new duplicate capture or reconciliation mismatch"

evidence:
  - id: "EVD-REQUEST-01"
    type: "TRACE_OR_REQUEST_REFERENCE"
    location: "Restricted evidence store"
    captured_at: "2026-12-01T09:20:00Z"
  - id: "EVD-LEDGER-01"
    type: "PAYMENT_LEDGER"
    location: "Restricted ledger reference"
    captured_at: "2026-12-01T09:20:00Z"
  - id: "EVD-PROVIDER-01"
    type: "PROVIDER_RECONCILIATION"
    location: "Restricted provider reference"
    captured_at: "PENDING"

preservation:
  audit_logs_preserved: "PENDING"
  database_snapshot_reference: "PENDING"
  backup_restore_point_review: "PENDING"
  queue_offsets_or_checkpoints: "NOT_APPLICABLE_OR_UNKNOWN"
  evidence_owner: "Data/Security Owner"

coordination:
  incident_commander: "PENDING"
  service_owner: "Checkout Owner"
  data_owner: "PENDING"
  payment_owner: "Payment On-call"
  security_privacy_owner: "PENDING_IF_TRIGGERED"

recovery:
  chosen_method: "NOT_SELECTED"
  approval: "PENDING"
  dry_run_reference: "PENDING"
  invariants:
    - "One reconciled final state per logical operation"
    - "Ledger/provider/order references agree under defined semantics"
  downstream_verification: "PENDING"
  backup_after_repair: "PENDING"

audit:
  version: 1
  prepared_by: "Triage Responder"
  next_update: "Next IC update or reconciliation result"
```

Never place credentials, raw payment details, or PII into YAML files if the storage location is unapproved. Use references to an evidence store.

## 21. Example Read-Only Queries for Detecting Anomalies

The following examples are pseudocode. Adjust to match real schemas, database engines, access permissions, and semantics. Run only authorized read-only queries; heavy queries require DB owner approval.

### 21.1. SQL: Checking Duplicate Logical Operations

```sql
-- Pseudocode: read-only, using normalized logical operation key.
SELECT
    tenant_id,
    logical_operation_id,
    COUNT(*) AS record_count,
    COUNT(DISTINCT final_state) AS distinct_final_states
FROM payment_operation_summary
WHERE committed_at >= TIMESTAMP '2026-12-01 08:00:00 UTC'
  AND committed_at <  TIMESTAMP '2026-12-01 10:00:00 UTC'
GROUP BY tenant_id, logical_operation_id
HAVING COUNT(*) > 1
    OR COUNT(DISTINCT final_state) > 1
ORDER BY record_count DESC;
```

Duplicate rows do not automatically prove duplicate financial side effects. Cross-check provider references, ledger postings, and idempotency records.

### 21.2. SQL: Detecting Invalid State Transitions

```sql
-- Pseudocode: transition_rules is an approved rule table from Data/Business Owner.
SELECT
    e.tenant_id,
    e.object_id,
    e.previous_state,
    e.new_state,
    e.event_time,
    e.actor_reference
FROM object_state_events e
LEFT JOIN transition_rules r
  ON r.from_state = e.previous_state
 AND r.to_state = e.new_state
WHERE e.event_time >= TIMESTAMP '2026-12-01 08:00:00 UTC'
  AND e.event_time <  TIMESTAMP '2026-12-01 10:00:00 UTC'
  AND r.from_state IS NULL;
```

Use only when event streams carry reliable `previous_state` and rule sets match the right version. Some state machines allow special/compensating transitions; verify semantics before labeling corruption.

### 21.3. SQL: Reconciling Two Sources

```sql
-- Pseudocode: comparing operation sets sharing the same business key.
SELECT
    COALESCE(l.logical_operation_id, p.logical_operation_id) AS operation_id,
    l.ledger_state,
    p.provider_state,
    CASE
      WHEN l.logical_operation_id IS NULL THEN 'MISSING_LEDGER'
      WHEN p.logical_operation_id IS NULL THEN 'MISSING_PROVIDER_RECORD'
      WHEN l.ledger_state <> p.provider_state THEN 'STATE_MISMATCH'
      ELSE 'MATCH'
    END AS reconciliation_result
FROM internal_ledger_summary l
FULL OUTER JOIN provider_operation_summary p
  ON p.logical_operation_id = l.logical_operation_id
WHERE COALESCE(l.last_updated_at, p.last_updated_at)
      >= TIMESTAMP '2026-12-01 08:00:00 UTC'
  AND COALESCE(l.last_updated_at, p.last_updated_at)
      <  TIMESTAMP '2026-12-01 10:00:00 UTC';
```

This example must account for timezones, late-arriving records, provider state mappings, currency/amounts, partial settlements, and duplicate keys. Never modify data directly from this query's output.

## 22. Pseudocode for Checking Invariants on a Snapshot

The Python snippet below illustrates reporting duplicate logical IDs and missing states on a safely exported dataset. It does not connect to production, modify data, or replace business checks.

```python
from collections import Counter, defaultdict


def inspect_operations(rows):
    """
    rows: iterable of reviewed, non-sensitive dictionaries.
    Expected keys: logical_id, state.
    """
    counts = Counter()
    states_by_id = defaultdict(set)

    for row in rows:
        logical_id = row.get("logical_id")
        state = row.get("state")
        if logical_id is None:
            continue
        counts[logical_id] += 1
        if state is not None:
            states_by_id[logical_id].add(state)

    duplicates = [
        key for key, count in counts.items()
        if count > 1
    ]
    conflicting_states = [
        key for key, states in states_by_id.items()
        if len(states) > 1
    ]
    unknown_state = [
        key for key, states in states_by_id.items()
        if not states
    ]

    return {
        "rows_inspected": sum(counts.values()),
        "logical_ids": len(counts),
        "duplicate_ids": duplicates,
        "conflicting_state_ids": conflicting_states,
        "unknown_state_ids": unknown_state,
        "requires_domain_reconciliation": True,
    }


sample = [
    {"logical_id": "op-1", "state": "CAPTURED"},
    {"logical_id": "op-2", "state": "PENDING"},
    {"logical_id": "op-2", "state": "CAPTURED"},
    {"logical_id": "op-3", "state": None},
]
print(inspect_operations(sample))
```

### Limitations

- Duplicate IDs may be valid in an event history if rows are events rather than current-state records.
- Multiple states may reflect lifecycle history rather than conflict.
- Missing states may stem from export/schema mappings.
- Results depend on logical keys and semantics confirmed by the domain owner.
- Do not run on raw PII/payment data without proper authorization and environment.

## 23. Dangerous Mistakes When Handling Suspected Integrity Issues

| Mistake | Risk | Better Practice |
|---|---|---|
| Waiting for root cause before stopping mutations | Corruption keeps spreading | Escalate and apply authorized containment early |
| Calling timeouts failed | Retries create duplicates | Keep pending/unknown and reconcile |
| Replaying the entire queue immediately | Duplicate/out-of-order side effects | Preserve offsets, bounded replay, idempotency |
| Restoring the latest backup timestamp | Restores corrupted data or loses valid writes | Verify restore point and plan for valid writes |
| Promoting a replica without checking | Promotes bad data or missing logs | Data owner verifies consistency/replication position |
| Fixing directly with quick SQL | Breaks audits/invariants/downstream | Dry-run, review, approval, and repair log |
| Stopping one process and assuming writes halted | Other writers/in-flight transactions keep running | Inventory all mutation paths |
| Deleting bad logs/data | Destroys evidence | Preserve evidence, restrict access |
| Treating dashboards as authoritative | Projections may be the broken part | Identify system of record per attribute |
| Calling replica lag data loss | Wrong containment/restore chosen | Compare replication position and source commits |
| Calling duplicate delivery duplicate transactions | Miscounts impact | Cross-check logical operation and side effects |
| Ignoring downstream exports | Bad data keeps spreading outward | Map propagation and containment paths |
| Forgetting backups share a failure domain | Loses recoverability | Verify immutable/offsite/cross-account copies |
| Announcing "no data loss" too early | Erodes trust, breaches obligations | Phrase using facts and unknowns |
| Equating containment with recovery | Closes incident before reconciliation | Gate recovery on invariants and scope |

## 24. Practice Scenarios

**Scenario A — Payment timed out while provider may have captured.** Clients retry and some orders remain pending.

*Suggestion:* Escalate to Payment/IC, keep unknown, bound retries per authority, preserve provider references/ledger, and reconcile before finalizing.

**Scenario B — A job accidentally deletes records.** The job is still running across other partitions.

*Suggestion:* Identify job/run/partition, stop future runs per authority, check in-flight tasks, preserve logs/checkpoints and backup points.

**Scenario C — Replica lag mistaken for data loss.** Primary has the record, yet read replicas do not display it yet.

*Suggestion:* Check commit position/replication lag and consistency guarantees. Never restore or promote merely because a replica lags.

**Scenario D — Unauthorized mutation.** A service account modifies objects outside its tenant.

*Suggestion:* Security/Privacy escalation, preserve access/audit evidence, scope propagation, and contain credentials per authority.

**Scenario E — Queue redelivery.** A consumer processes messages multiple times after restarting.

*Suggestion:* Separate delivery count from side effects; check idempotency, deduplication, transaction boundaries, and logical IDs.

**Scenario F — Report wrong while ledger is right.** Consumer lag leaves projections missing events.

*Suggestion:* Identify system of record, pause exports if needed, preserve offsets, and reprocess safely after verifying idempotency.

**Scenario G — Backups may contain corruption.** Bad mutations started yesterday, while the latest backup ran this morning.

*Suggestion:* Find earliest plausible corruption, last known-good point, logs/PITR, and independent backups; never assume the newest copy is clean.

**Scenario H — Repair could overwrite valid writes.** Restoring the DB before the fault would wipe many valid transactions committed afterward.

*Suggestion:* Plan capture/replay of valid writes, cross-system consistency, and approvals before restoring.

**Scenario I — Duplicate orders while payment captured only once.**

*Suggestion:* Classify duplicate objects separately from financial side effects; pick canonical order and compensate per business owner.

**Scenario J — One tenant has wrong timezone.** Backfill overwrote timestamps across a cohort.

*Suggestion:* Quarantine job/cohort, verify timezone semantics, build dry-run old→new, and review samples before repairing.

**Scenario K — Cache stale after source repaired.**

*Suggestion:* Verify system of record first, then handle cache invalidation/projections; never re-edit the source just to make dashboards update.

**Scenario L — Missing audit logs.** Unclear which actor performed mutations.

*Suggestion:* Preserve independent sources such as IAM, DB audits, job histories, and access logs; trigger Security if applicable and record attribution as unknown.

**Scenario M — Queue TTL nearing expiry.** Consumer paused to protect data, yet messages risk expiring past retention.

*Suggestion:* Engage IC/Data owner to decide priority; preserve exports/checkpoints if supported, and never replay carelessly.

**Scenario N — API green while invariants fail.** Error rate is normal, yet ledger totals still do not balance.

*Suggestion:* Keep integrity workstream/incident open per policy; API health does not replace business recovery gates.

**Scenario O — Backup account shows signs of unauthorized access.**

*Suggestion:* Security/Storage escalation; preserve access audits, protect immutable/offsite copies and key access per procedure.

**Scenario P — An external partner received a bad file.**

*Suggestion:* Identify file/version/recipient/time range, block further sends, preserve manifests/checksums, and route to Comms/Legal/Privacy/Business owners per policy before notifying.

## 25. Checklist for Prioritizing Data Protection

**Identification and Escalation**

- [ ] Potentially violated objects/data classes and invariants are described.
- [ ] Facts, hypotheses, unknowns, and pending states are separated.
- [ ] Financial, privacy, security, safety, and regulatory risks are assessed.
- [ ] IC and Data/DB/Payment/Security owners are paged per triggers without waiting for root cause.

**Containment**

- [ ] All related writers, consumers, jobs, retries, and external mutation paths are identified.
- [ ] Containment has authority, owner, scope, stop conditions, and verification.
- [ ] In-flight transactions, queue retention, side effects, and shared dependencies are reviewed.
- [ ] No unauthorized replays, restores, replica promotions, SQL edits, or shared credential revocations.

**Evidence and Backups**

- [ ] Audit/log/trace/offset/checkpoint/snapshot metadata are preserved.
- [ ] Evidence IDs, capture times, owners, and restricted locations are recorded.
- [ ] Backups/replicas are evaluated for consistency, restore points, keys, and failure domains.
- [ ] Potentially needed evidence or copies are never deleted or overwritten.
- [ ] Secrets/PII/payment data are kept out of inappropriate channels.

**Scope and Recovery**

- [ ] Scope is recorded by tenant/object/partition/operation/time and downstream impact.
- [ ] System of record and business invariants are confirmed by owners.
- [ ] Repair/replay/restore/reconciliation has dry-run, review, approval, and audit.
- [ ] Recovery checks technical, structural, business, downstream, and durability layers.
- [ ] Unknowns have owners and next updates; residual risks are stated clearly.

## Key Takeaways

**When integrity loss is suspected, prioritize stopping new bad data from being written and protecting state that may still be clean.** Escalate early per policy; identify writers/consumers/jobs/retries and external side effects; apply authorized containment; preserve audits, logs, checkpoints, snapshots, and backups; and only then select reconciliation, repair, replay, restore, or compensation.

Never treat timeouts as definitive failures, replica lag as data loss, green APIs as accurate data, or the latest backup as clean. Identify systems of record, business invariants, scope, and downstream propagation; execute controlled repairs and verify through reconciliation. An incident is recovered only when data and business outcome criteria within scope are proven—not simply when the service starts answering requests again.
