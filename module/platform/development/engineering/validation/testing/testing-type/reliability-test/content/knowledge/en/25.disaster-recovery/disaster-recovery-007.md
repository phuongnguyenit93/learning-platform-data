# Data Reconciliation and Handling Uncertainty Windows

After a severe incident, bringing servers back or reopening traffic does not prove that data is complete and consistent. A transaction may have committed in the old system while the response never reached the client; a record may have replicated to the standby region while the corresponding event was not forwarded; or the restored copy may lack changes beyond the chosen recovery point. When neither side holds sufficient evidence to conclude whether an operation completed, the system has an **uncertainty window** that must be managed and reconciled in a controlled manner.

This lesson belongs to the **Disaster Recovery** chapter in the **VALIDATION_TESTING_TYPE_RELIABILITY_TEST** module. The module focuses on reliability testing through SLIs/SLOs, soak runs, fault injection, failover, and post-incident recovery; learners must design scenarios measuring dependency failures, overload, data consistency, and recovery evidence verification against RTO/RPO. This topic guides how to identify confirmed data, missing or duplicated parts, and inconclusive operations after failover or restore.

After this lesson, learners will be able to:

- Explain why lost responses or recovery points not covering all operations create uncertain states.
- Identify committed data boundaries, recovery points, watermarks, and reconciliation scope.
- Classify records as confirmed, missing, duplicated, conflicting, or unknown outcome.
- Design reconciliation procedures based on stable identifiers, transaction logs, and business invariants.
- Resolve unknown operations via lookup, idempotent replay, or controlled compensating actions.
- Collect evidence proving data integrity and RTO/RPO targets.

## 1. How uncertainty windows form

In a distributed system, clients, business services, databases, message brokers, and standby regions do not necessarily observe an operation simultaneously. One component may durably persist a change while another has not received acknowledgement. If a failure strikes at that moment, recovery may bring the system to a state where some operations were recorded, some were not, and some cannot be determined from initial responses alone.

For example, a client sends an order creation request. The service writes the order and commits the transaction, then loses connectivity before returning the response. The client sees a timeout and does not know whether the order was created. Meanwhile, the standby region may have received the order record without receiving the inventory deduction event. If the client resends the request as a new order, the system risks creating a duplicate order. If operations conclude the order failed merely because the client timed out, post-recovery reconciliation may overlook a committed transaction.

An uncertainty window also arises when:

- The primary loses connectivity after writing data but before replication or acknowledgement completes.
- Failover occurs while some requests are still in flight or awaiting commit.
- Backups or snapshots were taken at a different time from transaction logs, event streams, or dependent data copies.
- Restore rolls the database back prior to some operations already acknowledged on the application side.
- The message broker received a message before the consumer committed business changes, or the consumer committed but the ACK was lost.
- Two regions both accepted writes during a split-brain window before fencing stopped the old region.

### Actual state vs. observed state

Distinguish what happened from what the system has evidence to conclude:

| Perspective | Example | Limitation |
| --- | --- | --- |
| Business state | Order committed in the database | May not yet be processed by other services |
| Client state | Client receives a timeout | Does not prove the operation failed |
| Replication state | Replica received logs up to a specific position | Does not automatically prove all external side effects completed |
| Message broker state | Broker persisted the message | Does not prove the consumer committed its effect |
| Backup/restore state | Database restored to a recovery point | May lack changes made after that point |

Do not use a single signal such as an HTTP timeout, broker ACK, health check, or record count to conclude an entire workflow completed. Link evidence using operation IDs, transaction IDs, event IDs, sequence numbers, or appropriate log positions.

## 2. Defining recovery boundaries and reconciliation scope

Before reconciling, the recovery team must identify which data was protected and which data may lie outside the recovery point. For databases with write-ahead logs, log sequence numbers or equivalent log positions can be used. For event systems, partition offsets or sequence numbers can be used. For business services, transaction IDs or operation IDs can be used. Each data type may have its own boundary.

Key concepts to align:

- **Recovery point:** the timestamp or logical position to which data is restored. It may be expressed by timestamp, LSN, offset, snapshot ID, or a matching set of markers.
- **Replication lag:** the distance between data position generated at the source and position applied at the replica. Measurement units and sources must be specified.
- **Watermark:** a marker indicating how far data or events have been processed along a specific stream.
- **Durable commit:** a change durably persisted according to the storage system's guarantee.
- **Cutover point:** the point at which the organization shifts traffic or write authority to the recovery system.
- **Reconciliation window:** the span of data and operations needing reconciliation, usually surrounding the time of fault, failover, restore, and cutover.

Timestamps are not always reliable boundaries, especially if an incident involves clock issues. Prefer transaction identifiers, sequence numbers, LSNs, offsets, and clearly ordered commit logs. When timestamps must be used, record clock sources, known skew, and accuracy bounds.

### Building a recovery timeline

A useful timeline may include:

1. Last timestamp or position confirmed on the primary.
2. Last marker received and applied by the replica.
3. Time of incident detection and start of isolating the failed system.
4. Recovery point selected for restore or failover.
5. Last log or event marker replayed.
6. Time the recovery region opened for testing or live traffic.
7. Completion marker for reconciliation and verification of business invariants.

The timeline must tie to each data source. A database snapshot and an event stream may have different watermarks; never treat them as synchronized merely because their timestamps are close.

## 3. Classifying data and operations before handling

Do not start replaying everything or directly mutating data as soon as discrepancies appear. First, classify each operation or record group based on available evidence.

| Category | Indicator | Initial handling |
| --- | --- | --- |
| Confirmed complete | Commit record or durable evidence exists and related invariants hold | Keep as-is; record reconciliation result |
| Not received | Authoritative source evidence confirms the request was never recorded | May be resubmitted per business contract |
| Received and in progress | Operation record is in running state or has unfinished steps | Continue tracking under the same operation identity |
| Unknown outcome | Lacks evidence to confirm commit or rollback; response may be lost | Hold in pending/unknown state and look up further |
| Missing post-recovery | Evidence shows commit at source, but absent in recovery target | Inspect logs, replication, and replay within safe boundaries |
| Duplicated | Multiple records or side effects represent the same business intent | Deduplicate by identifier and business rules |
| Conflicting | Two sides hold different values for the same entity or version | Arbitrate using data ownership rules and version history |
| Obsolete / invalid | Operation expired or was validly canceled | Apply skip, cancel, or compensation rules |

UNKNOWN is not a final failure outcome. It indicates current evidence is insufficient. This state requires an owner or owning process, a resolution deadline, data to look up, and transition rules to reach a terminal state. Allowing unknown states to linger indefinitely builds up a reconciliation backlog and skews operational metrics.

## 4. Choosing authoritative sources and reliable evidence

When two copies disagree, know which system owns the data and which rules decide the valid version. The old primary is not always authoritative after an incident: it may have been isolated, continued accepting writes, or held unprotected data. The recovery region may also lack logs or hold a copy consistent only up to an earlier watermark.

Define the authoritative source for each data type:

- A transaction ledger or commit table may be authoritative for payment state.
- The order-owning service may be authoritative for order status.
- An event log proves an event was emitted, but additional evidence is needed to show consumers applied it.
- An operation registry can show the state of asynchronous requests.
- WAL/transaction logs can determine which changes committed within storage boundaries.
- Audit logs can show who or which component modified configuration and data.

An authoritative source must have clear semantics: durability mechanism, commit definition, retention scope, and mutation authority. If no authoritative source can be determined, do not blindly pick the record with the newest timestamp as valid. Hold conflicting cases for arbitration per business rules.

### Identifiers that link evidence

| Identifier | Role in reconciliation |
| --- | --- |
| Operation ID | Links client request with service processing state |
| Idempotency key | Identifies retries belonging to the same business intent |
| Transaction ID | Links changes belonging to the same storage or business transaction |
| Event ID | Identifies messages and prevents consumers from applying duplicates |
| Sequence number / offset | Identifies position and order in a log or partition |
| LSN / commit position | Identifies database write and replay progress |
| Trace ID | Correlates logs and spans of a request flow across services |

Do not reuse one identifier for multiple distinct business intents. Idempotency keys must have clear scope and retention lifetimes; event IDs must remain stable across retries; operation IDs should be retained long enough for lookup and reconciliation.

## 5. Data reconciliation methods

Reconciliation must combine multiple levels. Comparing total record counts can detect discrepancies without showing which records are wrong. Checksums can detect differing contents without explaining business meaning. Detailed reconciliation by identifier and business invariants enables handling decisions.

### Level 1: Comparing watermarks and data ranges

First, record snapshot IDs, LSNs, offsets, watermarks, partitions, and copy creation times. Compare protected data ranges between source and target. If the source holds data up to offset 900 while the replica only applied up to 870, range 871–900 must be classified as unapplied, intentionally dropped, or unrecoverable.

### Level 2: Comparing counts and groupings

Compare record counts by time window, tenant, transaction type, or status. Counts are only an initial indicator: two systems can have identical row counts while holding different transactions. Group records to narrow the investigation area.

### Level 3: Comparing identifiers and versions

Find IDs present only in source, only in target, or appearing multiple times. For records existing on both sides, compare versions, transaction IDs, event sequences, and key business fields. Apply authoritative versioning or commit ordering rules rather than simply picking the largest timestamp.

### Level 4: Checking business invariants

Examples:

- Sum of ledger entries must match ledger balance per accounting rules.
- A confirmed order must not deduct inventory twice for the same line item.
- A payment must be linked to a single capture intent per idempotency key.
- Every event confirmed applied must have a corresponding consumer state or business record.
- Reserved, sold, and available quantities must satisfy inventory rules.
- Multi-step workflow state must align with completed steps and compensating actions.

### Level 5: Cross-system reconciliation

For flows spanning databases, brokers, and dependent services, inspect every boundary. An outbox record proves the service persisted intent to emit an event atomically with the transaction; an event ID in the broker proves the message was received; an inbox or consumer state proves the event was applied. If a link is missing, classify that exact step as uncertain rather than marking the whole flow complete.

Example summary query to find differing IDs across two datasets:

    SELECT COALESCE(p.operation_id, r.operation_id) AS operation_id,
           CASE
             WHEN p.operation_id IS NULL THEN 'ONLY_IN_RECOVERY'
             WHEN r.operation_id IS NULL THEN 'ONLY_IN_PRIMARY'
             WHEN p.version <> r.version THEN 'VERSION_MISMATCH'
             ELSE 'MATCH'
           END AS reconciliation_state
    FROM primary_operations p
    FULL OUTER JOIN recovery_operations r
      ON p.operation_id = r.operation_id;

This is illustrative SQL; syntax and NULL handling must be adjusted to the database engine. The query only detects ID and version differences. It does not determine which record is right, nor does it replace checking commit logs and business invariants.

## 6. Resolving unknown-outcome operations

An operation should transition out of UNKNOWN only with strong enough evidence. The handling workflow can proceed in order:

1. Look up the operation ID or idempotency key in the business-owning service.
2. Check commit records, transaction logs, or durable state in the authoritative source.
3. Check event IDs, outbox/inbox, and consumer states if the operation emits events.
4. Compare data before and after the recovery point, including versions and sequence numbers.
5. If confirmed complete, record the outcome and create no new side effects.
6. If confirmed not received or uncommitted, resubmit per retry contract using the same idempotency key where appropriate.
7. If partially committed, resume the workflow from a safe step or run a designed compensating action.
8. If still inconclusive, keep pending/unknown status, route to an investigation queue, and block new operations from creating duplicate effects.

### Retries and idempotency

Post-failover retries must use the same logical operation identity. If every attempt generates a new idempotency key, the system may treat it as a new request and create duplicate side effects. Services should store keys, payload fingerprints, operation IDs, statuses, and results so appropriate responses can be replayed.

When the same key arrives with a different payload, the service should report a conflict instead of returning the result of an unrelated request. When two requests with the same key arrive concurrently, key lookup and operation record creation must be protected by unique constraints or equivalent synchronization.

Idempotency protects only within the system enforcing it. If an operation calls an external service, pass a stable reference ID when supported, or run a reconciliation step before resending. Never assume a network call executes exactly once just because the client sent one request.

### Compensating actions

For multi-service workflows, not every operation can roll back like a single database transaction. Sagas can use compensating actions to return business state to an acceptable condition. For example, if inventory reservation succeeded while final payment failed, the system can release the reservation. Compensating actions need their own identifiers, states, retry policies, and duplicate protection.

Do not compensate automatically while the outcome of the prior step remains unknown. If payment might already have been captured, canceling an order or issuing a refund could create a new discrepancy. Look up the original transaction first and establish authoritative status.

## 7. Preventing split-brain and concurrent dual-region writes

A hazardous situation arises when the old primary loses communication with orchestration yet still accepts requests from some clients, while the standby region has been promoted and starts accepting writes. Both sides can then produce divergent data for the same entity.

Failover requires fencing mechanisms to prevent the old primary from continuing writes after ownership transfers. Mechanisms may rely on leases with epochs, generation numbers, fencing tokens, or write authority granted by an authoritative coordinator. Write operations must be validated against the current epoch if the architecture requires it.

After isolating the old region:

- Record the epoch, ownership, and role-switch timestamp.
- Verify no write paths remain from clients or workers to the old primary.
- Reconcile records created on both sides during the transition window.
- Determine which side is authoritative per consistency rules and commit history.
- Merge, discard, or compensate conflicting data per approved procedure.
- Allow the old region to rejoin as a replica only after synchronizing from the authoritative source and stripping independent write authority.

Do not reconnect two regions and let replication resolve conflicts automatically unless the system has safe merge rules. Some changes cannot be auto-merged, such as double charges or contradictory business decisions.

## 8. Testing reconciliation in disaster recovery drills

A drill must create conditions where part of the data or acknowledgements go missing, then prove the procedure detects and resolves them accurately. Before running, define test data, fault scope, stop conditions, expected recovery point, RTO/RPO, and pass criteria.

Recommended procedure:

1. Create a dataset with stable identifiers and record initial state.
2. Generate transactions, events, duplicate requests, and long-running operations; record operation IDs, transaction IDs, event IDs, and watermarks.
3. Inject controlled faults, such as lost post-commit responses, severed replication, stopped consumers, or isolated primary.
4. Record the last confirmed marker on each data source.
5. Execute failover or restore per runbook and record the actual recovery point.
6. Keep the old primary's write authority fenced; confirm the recovery region is the sole permitted writer.
7. Run reconciliation by watermark, counts, IDs, versions, and business invariants.
8. Classify operations as missing, duplicate, conflicting, or unknown.
9. Perform lookup, idempotent replay, or compensation by group; record results and owning people/processes.
10. Run business tests post-reconciliation, then test failover again if within drill scope.
11. Measure recovery time, time to resolve all unknown states, and remaining data gaps against targets.
12. Archive evidence bundles and unresolved exceptions.

### Fault injection matrix

| Scenario | Potential impact created | What to verify |
| --- | --- | --- |
| Lost response after commit | Client does not know whether transaction completed | Lookup with same operation ID returns committed outcome; retry creates no second side effect |
| Sever replication before applying tail logs | Replica lacks part of recent changes | Watermark pinpoints missing range; replay neither drops nor double-applies |
| Broker receives event but ACK lost | Producer may resend event | Stable event ID and consumer deduplicates properly |
| Consumer commits but ACK misses broker | Broker redelivers message | Inbox or processing state prevents duplicate side effects |
| Restore to older recovery point | Some confirmed transactions may be absent in restore | Range outside recovery point identified and reconciled from other log sources |
| Failover during in-flight requests | Requests may continue in old region or drop mid-flight | Fencing prevents dual writes; request status looked up and classified |
| Simulated split-brain | Two regions may accept differing writes | Conflicts detected, authoritative source chosen, no erroneous auto-merge |
| Replay same batch twice | Risk of duplicating data | Idempotency/deduplication keeps business outcome unchanged |
| Late-arriving data after cutover | Old events arrive after new region is active | Sequence/version rules handle late events safely |
| Overload during reconciliation | Backlog grows and business requests slow down | Replay rate limiting, priority flows protected, SLOs stay within bounds |

A test is valid only if the fault was created and observed. If fault injection failed to induce the expected condition, the result cannot be used as evidence that the system handles that scenario well.

## 9. Measuring SLIs/SLOs, RTO, and RPO

Endpoint availability does not fully reflect data integrity. A system may accept requests after failover while still missing transactions, holding unprocessed events, or containing unknown states. Therefore, monitor technical and business metrics together.

| SLI | How to measure | Meaning |
| --- | --- | --- |
| Reconciled record ratio | Records with deterministic outcome / total records in scope | Measures reconciliation completion |
| Unknown operation count | Operations remaining UNKNOWN/PENDING over time | Measures investigation backlog |
| Missing or duplicate record rate | Missing/duplicate IDs over total test set | Measures data discrepancy |
| Conflict rate | Entities with version or content conflicts | Measures arbitration scope |
| Reconciliation resolution time | From recovery start until data groups reach final outcomes | Measures business recovery completion capability |
| Replication lag / replay lag | Distance between source and target by LSN, offset, or watermark | Measures delay and data at risk |
| Duplicate side-effect rate | Detected duplicate business effects | Measures idempotency and deduplication effectiveness |
| Request success rate and latency | Outcome and latency of business flows post-cutover | Measures post-recovery service quality |

SLOs must state measurement windows, data scope, denominator definitions, and accepted exceptions. For example, a team may require all critical transactions in the reconciliation window to be classified and resolved within an agreed deadline, with zero duplicate side effects outside policy. Specific values must derive from business requirements, architecture, and operational capacity.

RTO measures the time to bring a service back to an acceptable operating level. RPO defines acceptable data loss per recovery target. For drills:

- Record timestamps of incident detection, failover start, recovery region opening, SLO return, and reconciliation completion.
- Identify the actual recovery point by LSN, offset, snapshot ID, or suitable commit marker.
- Compare durably confirmed changes against post-restore/failover data.
- Use transaction IDs, sequence numbers, and event IDs to detect missing data even when timestamps are unreliable.
- Report separately data outside RPO, inconclusive data, and data reconstructed from logs or authoritative sources.

Do not declare RPO met merely because post-restore record counts roughly match pre-incident counts. Prove critical transactions within committed scope are present or have acceptable resolved outcomes. Likewise, do not stop RTO when endpoints pass health checks if primary business flows still cannot complete.

## 10. Evidence bundle and reconciliation exit criteria

A recovery report should let readers reconstruct which data was protected, which data was missing, which sources drove arbitration decisions, and what residual impact remains.

| Evidence | Contents to record |
| --- | --- |
| Recovery point | Snapshot ID, LSN, offset, watermark, and associated timestamps |
| Data scope | Tables, partitions, tenants, transaction types, and reconciliation window |
| Operation identity | Operation IDs, transaction IDs, idempotency keys, event IDs |
| Comparison results | Counts, missing/duplicate IDs, version mismatches, checksums, and invariants |
| Authoritative source | Data-owning systems, commit logs, and arbitration rules |
| Remediation actions | Replay, deduplication, retry, compensation, skip, or investigation escalation |
| Fencing and cutover | Epoch, write-authorized region, role-switch timestamps |
| Recovery metrics | RTO, RPO, replication/replay lag, backlog, and resolution time |
| Remaining exceptions | Unknown states, conflicts, data outside RPO, and owners |

Reconciliation ends only when:

- All records in scope have been classified per defined rules.
- Critical operations do not remain in unknown states above allowed thresholds.
- Missing or duplicate records have been recovered, deduplicated, or handled under controlled decisions.
- Conflicts have decisions grounded in authoritative sources and audit trails.
- Business invariants are verified on post-recovery data.
- The old region holds no independent write authority and the recovery region operates stably.
- RTO/RPO report and remaining exceptions are documented.

If uncertain states remain, explicitly report count, business value, reason, next lookup steps, and owner. Do not lump them into success or failure just to close the drill.

## 11. Common mistakes

- **Treating timeouts as failures:** can recreate committed transactions. Look up via operation ID or idempotency key.
- **Using timestamps as sole evidence:** clock skew corrupts ordering. Use LSNs, offsets, sequence numbers, and commit records.
- **Comparing total row counts and concluding data matches:** identical counts can still contain differing IDs or values. Reconcile identifiers and invariants.
- **Replaying entire logs without watermarks:** events can be applied twice or out of order. Lock the recovery point and replay starting position.
- **Reopening the old primary to writes:** can cause split-brain. Fence, resynchronize from the authoritative source, and only then assign appropriate roles.
- **Blindly picking the record with the newest timestamp:** may pick a non-authoritative side. Apply ownership rules and commit history.
- **Compensating before original outcome is clear:** may refund or cancel operations that had already failed. Verify status before compensating.
- **Ignoring events and consumer state:** the database may be right while dependent systems remain outdated. Reconcile outbox, broker, and inbox/consumers.
- **Closing reconciliation while UNKNOWNs remain:** pushes risk into post-drill operations. Keep a backlog with owners and resolution deadlines.

## 12. Applied exercise

An ordering service runs in region A and replicates data to region B. When region A loses connectivity, clients of several requests receive timeouts. Region B is promoted from a replica with a lower watermark than source A. After reopening traffic, the team discovers several orders present in A's old logs that are absent in B; several events appeared twice in the broker; and several clients resent requests with old idempotency keys.

Design a reconciliation plan and answer:

1. Which markers must be recorded to establish the actual recovery point and reconciliation window?
2. What evidence confirms an order committed in A despite the client receiving a timeout?
3. How do you distinguish a duplicated broker event from a new business intent?
4. Before replaying missing orders, which systems and invariants must be checked to avoid creating orders or deducting inventory twice?
5. How do you prevent region A from continuing to accept writes after B is promoted? What fencing evidence is required?
6. When can an UNKNOWN operation be marked succeeded, failed, or needing compensation?
7. Which metrics and evidence prove RTO/RPO met targets and critical data was reconciled?

A strong plan combines watermarks, commit logs, stable identifiers, authoritative sources, business invariants, and fencing mechanisms. Unknown operations stay in reconciliation until evidence is strong enough; every replay or compensation must be duplicate-safe and leave an audit trail.

## Conclusion

Disaster recovery completes only when the system can prove data and business behavior have returned to an acceptable state. Uncertainty windows must be bounded by recovery points and watermarks, classified by evidence, and resolved via lookup, idempotent replay, or controlled compensating actions. Reconciliation must progress from counts to identifiers, versions, commit logs, and business invariants while preventing split-brain through fencing. Finally, SLIs/SLOs, RTO/RPO, and evidence bundles must reflect both recovery duration and time spent resolving all missing, duplicate, conflicting, and unknown-outcome data.
