# Failback Drills and Closing the Emergency State

## Learning Objectives

After this lesson, learners will be able to:

- Distinguish failover, failback, and closing the emergency state in a disaster recovery workflow.
- Determine the conditions for returning workloads from the recovery environment back to the primary environment.
- Plan reverse data synchronization, write-source fencing, and controlled ownership transfer.
- Verify consistency, transactions generated during DR, and discrepancies needing reconciliation before cutover.
- Design stop points, rollback criteria, and stability safeguards if failback fails.
- Drill traffic shifting, verify SLIs/SLOs and RTO/RPO, and collect incident-closure evidence.
- Close the emergency state once service, data, operations, and controls return to an approved state.

## 1. Failover, failback, and closing the emergency state

During a major incident, a service may be moved from its primary environment to a recovery environment (DR site, secondary region, or recovery cluster). Moving to the standby environment is called **failover**. Once the primary environment is repaired and qualified to host workloads again, the organization may shift the service back. This process is called **failback**.

Failback is not simply turning old servers back on or switching DNS back to the original address. During DR, users and dependent systems may have created new data in the recovery environment. The primary environment may be outdated, missing transactions, differently configured, or still running old processes capable of writing. Shifting traffic too early can lose new data, overwrite records, or let both environments write simultaneously, causing split-brain.

Three concepts must be kept distinct:

- **Failover:** moving service off a failed environment onto an operable environment.
- **Failback:** transferring serving and write authority from the DR environment back to the original target environment or restored primary environment.
- **Closing the emergency state:** confirming operational, data, security, staffing, and process conditions are stable enough to close incident/DR mode and return to normal governance.

Technical failback can succeed while conditions to close the emergency state remain unmet. For instance, traffic returned to the primary environment, yet reconciliation still holds unknown-outcome transactions, alerts have not recovered, or break-glass access has not been revoked. Conversely, an organization may continue running stably at the DR site for a period and close the emergency response phase without immediate failback, if policy and architecture allow.

## 2. Why failback requires its own plan

After failover, the DR environment typically serves as the authoritative write location for some duration. The primary environment may be repaired, yet its data is usually older. Some systems may also have been rebuilt, upgraded, or reconfigured during recovery.

Common risks during failback:

- **Loss of new data:** transactions generated in DR are not reverse-synchronized before switching back to the primary environment.
- **Split-brain:** old primary and DR both accept writes because fencing or routing was inconclusive.
- **Wrong-direction replication:** replication configuration still points in the old direction or runs bidirectionally unexpectedly.
- **Data overwrite:** an older copy is promoted or synchronized in a way that clobbers newer data.
- **Schema/config mismatch:** the primary environment runs incompatible application, database, or schema versions.
- **Duplicate side effects:** events, jobs, webhooks, payments, or messages replay while both environments process concurrently.
- **Traffic returning too fast:** DNS, connection pools, client caches, or sessions still point to old endpoints.
- **Unclear rollback capability:** no safe return point if cutover fails after writes begin at the primary environment.

Therefore, failback must be planned as a high-risk change with clear owners, prerequisites, execution window, verification steps, go/no-go decision, and stop plan.

## 3. Identifying the failback model and authoritative data source

Before scheduling, identify the architecture in use:

| Model | Characteristics | Key failback considerations |
| --- | --- | --- |
| Active-passive | One site serves writes; the other stands by. | Post-failover, DR is typically sole writer. New data must reverse-sync to the primary site before switching writers. |
| Pilot light / warm standby | Part of DR infrastructure stays ready; capacity scales when needed. | Verify capacity, versions, and configuration before returning workloads to the primary site. |
| Active-active | Multiple sites serve traffic or write by partition together. | Requires conflict resolution semantics, partition ownership, and clear cutover rules; never assume a single write source. |
| Backup/restore site | Environment rebuilt from backups during an incident. | May require restoring/copying data backward and verifying backup chains, keys, and consistency points. |

### 3.1 Explicitly record the current writer

Throughout DR, know exactly which components hold write authority:

- Database primary/leader or shard owners.
- Object storage buckets/regions accepting writes.
- Active message broker producers and consumers.
- Schedulers, cron jobs, workflow workers, and batch processes.
- External services that can produce side effects such as payments, emails, or webhooks.

An architecture diagram might state “DR site is writer” while an old worker in the primary site is still running. Verify via runtime state, network policies, database roles, leases/fencing tokens, and audit logs—not solely from documentation.

### 3.2 Selecting the failback target

The failback target need not be the original hardware or region. If the old environment remains unstable or obsolete, a newly rebuilt primary environment can be selected. Decisions must factor in capacity, failure domains, operability, and recovery objectives.

Explicitly record:

- Current serving and write-accepting source.
- Intended target to receive traffic and write authority.
- Application, database, and schema versions on both sides.
- Replication direction before, during, and after cutover.
- Components needing separate transfer such as objects, brokers, schedulers, and secrets.

## 4. Prerequisites before starting failback

Do not start merely because the primary site is “online.” Verify the following condition groups.

### 4.1 Target environment health and capacity

- Original incident root cause has been resolved or isolated so it will not recur.
- Compute, network, storage, DNS, KMS, IAM, and monitoring work.
- Database/cluster can receive synchronized data and has adequate capacity.
- Application, schema, migration, and extension versions are compatible with the serving source.
- Backups, snapshots, and recovery paths on both sides are accessible.
- Security policies, certificates, secrets, and service identities remain valid.
- Capacity suffices for projected traffic, including bursts and background workloads.

### 4.2 Data and replication

- Identify which data changed during DR.
- Check replication direction, lag, errors, and resume capability.
- Determine consistency points or watermarks at each source.
- Have a plan to synchronize databases, object storage, messages/events, and metadata.
- Have mechanisms to reconcile confirmed transactions and unknown operations.
- Have rules for handling concurrent writes or conflicts in multi-writer models.

### 4.3 Operations and governance

- An incident/recovery commander or authorized decision-maker is designated for go/no-go.
- Owners for database, application, network, security, and business validation are ready.
- Runbooks, communication channels, and escalation paths are updated.
- Maintenance/cutover window is communicated per procedure.
- Break-glass access and write privileges are managed, audited, and revoked on time.
- Rollback criteria and authorized trigger personnel exist.

## 5. Fencing: ensuring only the authorized writer exists

Fencing is the measure that prevents an old environment or process from continuing to write after ownership moves away. It is essential to prevent split-brain.

Fencing methods may include:

- Shutting down or revoking write privileges on the old database primary.
- Network policies/firewalls blocking the old writer from reaching storage or databases.
- Revoking leases and issuing new fencing tokens/generations.
- Stopping schedulers, consumers, and background workers at the site no longer writing.
- Using cluster quorum/leader election with monotonically increasing epochs or terms.
- Rotating write credentials or roles under controlled procedures.

Do not rely solely on DNS for fencing. Clients can cache DNS, hold long-lived connection pools, or hit endpoints directly. Fencing must be enforced at a layer capable of actually rejecting writes, such as database roles, storage policies, or fencing tokens checked where mutations occur.

### 5.1 Verifying fencing before and after cutover

Before switching writers:

1. Identify all potential write sources in DR and the primary site.
2. Stop or drain workers no longer permitted to write.
3. Revoke old writer privileges or invalidate old fencing tokens.
4. Send a controlled write probe to the non-writer source and confirm rejection.
5. Confirm the sole current writer via database role/epoch and audit.

After switching writers, repeat the check against the old side. A newly restarted old node must never self-promote as writer from locally stored state.

## 6. Reverse-synchronizing data to the primary environment

### 6.1 Reverse replication

In active-passive failover, replication normally flows from primary site to DR before an incident. Post-failover, data direction must reverse: DR is the new source, and the primary site is the target catching up.

General procedure:

1. Confirm DR is the current authoritative data source.
2. Prepare the primary site as replica/target, disallowing business writes.
3. Verify schema, database version, replication slots/log retention, and networking.
4. Establish replication from DR back to the primary site per supported procedures.
5. Monitor lag, throughput, errors, and log retention.
6. Bring data up to the chosen consistency point.
7. Pause or throttle writes during the cutover window if needed for final sync.
8. Verify watermarks and reconcile data before transferring write authority.

Do not start reverse replication by copying live data directories or flipping config directions without understanding database semantics. Use supported tools and procedures for the specific engine and version.

### 6.2 Data outside the database

Failback usually requires more than database replication:

- Object storage and file versions.
- Message brokers, topics, partition offsets, and consumer checkpoints.
- Search indexes or materialized views.
- Workflow state, schedulers, job cursors, and outbox tables.
- Secrets, certificates, key references, and policies.
- Runtime configuration, feature flags, and service discovery.

For rebuildable data, identify the source and rebuild duration. For non-rebuildable data, copy/reconcile explicitly. Do not assume database and object storage synchronize atomically unless the architecture provides that guarantee.

### 6.3 Controlling replication lag

Replication lag must be measured using true system semantics: bytes, transaction count, log position, time, or offsets. A metric showing “lag = 0” might just be stale or reflect only one partition.

Before cutover, verify:

- Last watermark sent and applied.
- Errors/gaps in transaction logs or replication streams.
- Number of in-flight transactions.
- Unsynchronized events and objects.
- RPO impact if writes must pause for final sync.

If the consistency point cannot be reached in the expected window, halt cutover and re-evaluate. Never switch writers just to stick to a schedule if data completeness is unproven.

## 7. Reconciliation and conflict handling

### 7.1 Reconciling DR-period transactions

Before failback, build a list of confirmed transactions at DR and compare with target data. Use:

- Transaction IDs, idempotency keys, and business keys.
- Database LSN/WAL/binlog positions.
- Event IDs, partitions/offsets, and outbox sequences.
- Object keys/versions/checksums.
- Payment references or external system identifiers.
- Workflow and consumer checkpoints.

Classify records as present once, missing, duplicate, state mismatch, and unknown/in-flight. Unknown transactions must be reconciled against authoritative sources before retrying or replaying.

### 7.2 Conflicts in multi-writer environments

If both sites accepted writes for a period, do not mechanically pick the record with the largest timestamp. Clock skew, network delay, and commit ordering can prevent timestamps from reflecting causality.

Conflict rules must be grounded in business semantics:

- Authoritative version/sequence.
- Writer fencing token or epoch.
- Transaction log/commit order in the data source.
- Idempotency keys and deduplication.
- Defined merge or compensation procedures.

If the correct result cannot be determined, keep the record in an investigation state rather than auto-overwriting. For payment, inventory, access permissions, or order data, reconcile against authoritative systems and check side effects.

### 7.3 Verifying business invariants

Examples for a commerce service:

- No `CONFIRMED` order without an existing payment.
- No duplicate payment charges for the same idempotency key.
- Inventory is not deducted twice during event replay.
- Every order references a valid invoice object.
- Outbox events were emitted or remain pending in a resumable state.

Checking row counts or aggregate checksums alone is insufficient. Reconcile IDs, states, relationships, and critical invariants.

## 8. Planning traffic cutover back to the primary environment

### 8.1 Cutover preparation

Before shifting traffic:

1. Lock the cutover window and decision-maker.
2. Record baseline SLIs/SLOs, traffic, queues, replication lag, and errors in DR.
3. Confirm the primary site received complete data and passed reconciliation.
4. Confirm fencing and current writer authority.
5. Inspect DNS, load balancers, service discovery, certificates, and routing.
6. Define how to drain active connections, sessions, and in-flight requests.
7. Prepare canary/traffic ramp and stop thresholds.
8. Take a snapshot or record a watermark prior to switch if required by the runbook.

### 8.2 Quiesce and final sync

To achieve a clean synchronization point, it may be necessary to:

- Temporarily pause new writes or route writes into a durable queue.
- Drain active requests and in-flight transactions.
- Wait for open transactions to commit/roll back.
- Wait for outbox, messages, and replication to reach the chosen watermark.
- Record a final consistency marker.
- Confirm no old writers or background jobs can write.

Quiesce duration must be accounted for in RTO/cutover windows per agreed definitions. If writes cannot be paused, the architecture must provide strong enough replication/consistency mechanisms to switch without losing transactions.

### 8.3 Switching writer authority and traffic

A reference sequence for active-passive:

1. Quiesce writes in DR or place DR in read-only/maintenance mode.
2. Wait for final replication and verify watermark.
3. Fence the DR writer.
4. Promote the primary-site database and issue a new epoch/fencing token.
5. Verify only the primary site holds write authority.
6. Run smoke tests and synthetic transactions in an isolated scope.
7. Route a small portion of traffic back to the primary site.
8. Monitor SLIs/SLOs, data correctness, and dependencies.
9. Ramp traffic in steps if guardrails hold.
10. Only after stability is confirmed, move 100% traffic and re-enable workers/schedulers in order.

Exact sequencing depends on database, broker, and routing architecture. Do not re-enable all consumers, schedulers, and webhooks simultaneously if doing so causes bursts or duplicate side effects.

### 8.4 DNS and connection draining

Low DNS TTLs do not guarantee all clients switch endpoints immediately. Resolvers, JVM DNS caches, proxies, and connection pools can retain old addresses or sockets longer. Actions:

- Update routing/load balancers according to plan.
- Drain existing connections or recycle pools under control.
- Monitor requests still arriving at DR endpoints.
- Verify certificates/SANs and trust chains for the new endpoint.
- Keep DR endpoints barred from accepting writes post-cutover.

Do not shut down DR immediately after traffic moves. Maintain observability and rollback capability for a defined stabilization window, while never letting both sides write.

## 9. Go/no-go and rollback criteria

### 9.1 Go criteria

Proceed only when all critical conditions pass:

- Target site repaired, health-checked, and has capacity.
- Replication/recovery reached agreed consistency point.
- Transaction ledger and reconciliation have no unresolved discrepancies in critical flows.
- Fencing guarantees only one permitted writer.
- Backup/rollback point and recovery path ready.
- Synthetic transactions and business validation succeed.
- SLIs/SLOs remain within guardrails during canary.
- Technical owners, business owners, and incident commander sign off.

### 9.2 No-go criteria

Halt or defer failback if:

- Unexplained replication lag/gaps exist.
- Authoritative data source cannot be determined.
- An old writer remains unfenced.
- Confirmed transactions are missing, duplicated, or have unresolved state mismatches.
- Target site lacks capacity or original root cause remains unresolved.
- KMS, credentials, certificates, or backup catalog are inaccessible.
- Canary breaches error rate, latency, queue age, or business correctness thresholds.
- No authorized decision-maker or rollback plan exists.

### 9.3 Rollback after cutover starts

Rollback is not simply pointing traffic back to DR. Once the primary site has accepted new writes, data diverges again. If reverting to DR is required:

1. Stop or quiesce writes at the primary site.
2. Record watermark and identify post-cutover transactions.
3. Fence the primary-site writer.
4. Synchronize new transactions back to DR or resolve per recovery plan.
5. Verify consistency and single-writer authority at DR.
6. Shift traffic under control.
7. Reconcile data and document impact.

Before cutover, clearly define the rollback window and the point beyond which reverting requires a fresh recovery procedure. Never auto-roll back via DNS if doing so risks dropping confirmed writes.

## 10. Closing the emergency state

Closing an incident or DR emergency is an operational decision, not merely a technical state. Before closing, confirm:

### 10.1 Service and data

- Critical user journeys operate accurately and stably across an observation window.
- SLIs/SLOs return within thresholds or an approved error-budget recovery plan exists.
- Databases, caches, object storage, brokers, and workflows have converged.
- Queues/backlogs, retries, and dead-letters are resolved or have clear owners and plans.
- Unknown, missing, duplicate, and state-mismatch transactions are reconciled.
- New backups and recovery points post-failback are verified.

### 10.2 Infrastructure and security

- Monitoring, alerts, logs, traces, and dashboards operate at the serving site.
- DNS, certificates, secrets, KMS, and IAM policies match the active environment.
- Old writers are fenced; no out-of-scope schedulers or consumers remain active.
- Break-glass access is revoked or reduced to normal operational levels per procedure.
- Temporary drill snapshots, artifacts, and test data are handled per retention policy.
- Capacity, autoscaling, and redundancy meet targets.

### 10.3 Operations and governance

- Incident timeline and go/no-go decisions archived.
- Action item owners and due dates assigned.
- Providers or dependent teams notified of status where required.
- Runbooks, topology diagrams, and recovery contacts updated.
- Emergency state transitioned back to normal operations per approval.
- Post-incident review and next drill scheduled.

If one condition is unmet yet the service can operate safely, transition to a heightened watch/monitoring state with an owner, guardrails, and review deadline. Do not fully close an incident without documenting residual risks.

## 11. Designing failback drills

### 11.1 Scope and hypothesis

Example hypothesis:

> After the primary site is restored, data generated in DR can be fully reverse-synchronized; the DR writer is fenced; the primary site receives sole write authority; traffic shifts back without losing confirmed transactions or creating duplicate side effects; and SLIs/SLOs recover within target duration.

Explicitly record:

- Environment and failure domains.
- Application/database and schema versions.
- Data/transaction ledger and watermarks.
- Replication and consistency model.
- Duration, load, and test user scope.
- Stop thresholds and rollback conditions.
- Associated RTO/RPO or cutover objectives.

### 11.2 Scenarios to test

| Scenario | Purpose | Required evidence |
|---|---|---|
| Planned failback while DR is healthy | Verify baseline runbook and writer switch | Timeline, final watermark, fencing, synthetic transactions |
| High replication lag | Verify no-go when data has not caught up | Lag metrics, stop threshold, and deferral decision |
| Unconverged cache/broker | Verify dependencies outside database | Versions/offsets, queue age, and reconciliation |
| Old worker still running | Verify scheduler/consumer fencing | Worker state, write rejections, and audit |
| DNS/clients still hitting DR | Verify connection draining and endpoint migration | Traffic by endpoint, stale connections, and error rate |
| Post-canary failure | Verify rollback preserves new writes | Pre-rollback watermark, transaction ledger, and writer epoch |
| Unknown transactions | Verify reconciliation before retrying | Transaction IDs, idempotency keys, and authoritative states |
| Remaining break-glass privileges | Verify emergency closure follows procedure | IAM audit and post-incident permission state |

### 11.3 Drill sequence

1. Confirm DR site is sole writer and serving traffic.
2. Prepare primary site; confirm old incident root cause is fixed.
3. Enable reverse replication and monitor toward watermark.
4. Perform data reconciliation and verify consistency.
5. Confirm go/no-go with authorized personnel.
6. Quiesce writes, perform final sync, and fence DR writer.
7. Promote primary site, issue new epoch/token, and confirm sole writer.
8. Run synthetic transactions, canary, and step-up traffic ramp.
9. Monitor SLIs/SLOs, queues, data correctness, and residual traffic to DR.
10. Verify new backups/recovery paths, revoke emergency privileges, and close emergency state when criteria pass.
11. Archive timeline, logs, metrics, reconciliation, and action items.

## 12. Example: failing back an ordering service from a DR region

Suppose the primary database in region A failed. The service failed over to region B and kept taking orders. Once region A is repaired, operations want to move the service back to A.

**Pre-failback state:**

- Region B is currently the writer.
- Region A has been rebuilt but holds older data.
- Order DB, object storage, and broker hold distinct watermarks.
- Several payment requests during the incident remain in unknown state needing reconciliation.

**Plan:**

1. Inspect A for network, storage, KMS, database version, and capacity.
2. Keep A barred from business writes.
3. Synchronize database from B to A; track WAL/LSN close to current watermark.
4. Synchronize object versions and broker/events per respective procedures.
5. Reconcile orders, payments, inventory, events, and attachments by transaction ID.
6. Resolve unknown payments via provider references; never send new charges merely because old responses timed out.
7. Lock cutover window, quiesce writes in B, and wait for final sync.
8. Fence B's writer, promote A, and confirm B no longer holds write privileges.
9. Run synthetic orders in safe mode; confirm no unintended real side effects.
10. Shift canary traffic to A; monitor error rate, p99, queue age, and consistency.
11. Ramp traffic gradually; keep B in non-writing standby mode.
12. Verify new backups in A, validate recovery path, and close emergency state upon approval.

If A fails to catch up or unexplained payment/order mismatches appear, defer failback and continue serving from B. The goal is keeping data and service accurate; the schedule to return to the primary site never overrides integrity.

## 13. Metrics and evidence to retain

| Category | Metrics/evidence | Meaning |
| --- | --- | --- |
| Replication | Lag, applied position, log gaps, throughput, errors | Has the target site received complete data? |
| Writer/fencing | Database role, epoch, fencing token, write rejections | Is there strictly one writer? |
| Data integrity | Missing/duplicate/state mismatch, checksums, reconciliation | Is data consistent post-sync? |
| Traffic | Requests by region/endpoint, DNS, connection pools, drain status | Did traffic shift properly? |
| Service health | Error rate, p95/p99, availability, dependency latency | Is the service stable post-cutover? |
| Queues/workers | Backlog, oldest age, consumer offsets, scheduler state | Do workers and jobs run exactly once? |
| Security | IAM changes, KMS access, certificates, break-glass audits | Are emergency permissions controlled? |
| Recovery readiness | Backup IDs, restore tests, replication direction, runbooks | Can the system recover from the next incident? |
| Incident closure | Timeline, decision logs, owners/action items | Is there enough basis to close emergency state? |

Metrics must be tagged appropriately by site/region, service, and instance. Logs and traces should carry correlation IDs, transaction IDs, and UTC timestamps; never use raw timestamps alone to infer commit ordering across machines.

## 14. Common mistakes during failback

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Failing back as soon as primary comes online | Data and dependencies not ready | Use go/no-go checklist and verify consistency pre-cutover |
| Not identifying authoritative writer | Split-brain or overwritten data | Record writer, fencing, and epoch per phase |
| Reversing replication without inspection | Wrong-direction sync or destroys new data | Confirm topology, log lineage, and supported procedures |
| Synchronizing only the database | Objects, events, payments, or checkpoints mismatch | Inventory all data sources and reconcile cross-system |
| Using timestamps to resolve conflicts | Clock skew picks the wrong record | Use transaction IDs, versions, sequences, and business rules |
| Using DNS as sole fencing | Old clients/connections keep writing to old site | Fence at database/storage and stop old workers |
| Shifting 100% traffic at once | Failures or overload hard to isolate | Canary, traffic ramp, and guardrails |
| Enabling schedulers/consumers together | Jobs or events double-processed, creating bursts | Open group by group per dependencies and watermarks |
| Rolling back solely via routing change | Loses writes created post-cutover | Sync/fence and reconcile before reverting |
| Closing incident right after cutover | Leaves backlogs, emergency permissions, or unverified backups | Maintain emergency exit criteria separate from traffic switch |

## 15. Pre-emergency-closure checklist

- [ ] Target site checked for incident root cause and capacity.
- [ ] DR and primary environments have compatible versions/configs/schemas.
- [ ] Authoritative data source and replication direction identified.
- [ ] Reverse replication reached watermark with no unexplained log gaps.
- [ ] Databases, objects, brokers, workflows, and side effects reconciled.
- [ ] Unknown/in-flight transactions resolved via idempotency and authoritative sources.
- [ ] Old writer fenced; strictly one writer permitted to accept writes.
- [ ] Final sync and cutover have timeline, owner, and go/no-go approval.
- [ ] Canary and traffic ramp pass SLIs/SLOs with zero data discrepancies.
- [ ] DNS, connection pools, workers, schedulers, and consumers point to the right site.
- [ ] New backups and recovery paths post-failback verified.
- [ ] Monitoring, alerts, logs, traces, and runbooks active.
- [ ] Break-glass access and emergency privileges revoked or adjusted.
- [ ] Action items, incident timeline, and post-incident lessons assigned to owners.
- [ ] Authorized personnel sign off on closing emergency or entering heightened watch.

## Conclusion

Failback is the process of transferring serving and write authority from the DR environment to a target environment after proving data, infrastructure, and operations are ready. It requires identifying the authoritative writer, reverse-synchronizing to a consistency point, reconciling transactions, fencing the old source, stepping traffic gradually, and keeping a controlled rollback plan. Closing the emergency state further demands stable SLIs/SLOs, converged data, ready backups/recovery, resolved emergency privileges, and assigned action items. Close the emergency only when these conditions have evidence and sign-off from authorized personnel.
