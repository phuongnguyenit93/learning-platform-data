# Reconciling Restored State Against Acknowledged Data

## Learning Objectives

After completing this lesson, learners will be able to:

- Identify the set of transactions and events acknowledged by the system prior to an incident as a baseline for post-restore reconciliation.
- Distinguish committed and acknowledged data from newly sent requests, requests with unknown outcomes, and data existing only on asynchronous replicas.
- Build watermarks, transaction ledgers, and reconciliation queries to identify missing, extra, duplicate, or out-of-order data.
- Measure actual RPO using evidence from recording timestamps and restored state.
- Verify consistency across databases, object storage, message brokers, and related services.
- Verify post-restore data before opening traffic, replaying events, or resuming business processing.

## 1. Why Reconcile Against Acknowledged Data

A restore procedure can complete while the recovered data still lacks transactions acknowledged before the incident. The database may start normally with all tables and indexes present, yet the newest records were never written to backups or transaction logs. Checking only service health or table counts can overlook data loss that directly affects users.

To evaluate recoverability, an independent set of evidence is required detailing what the system acknowledged prior to the incident. Post-restore, compare that dataset against the restored state to answer:

- Which transactions were acknowledged yet are absent from the recovered system?
- Which transactions appear multiple times or were applied out of order?
- Which requests were sent yet lacked final confirmation at the time of the incident?
- Do database records still match objects, events, and state in dependent services?
- Does the actual recovery point fall within the committed RPO?

A critical point is defining "acknowledged" precisely. A request sent to a server is not necessarily committed. A server returning HTTP `200` does not guarantee durable persistence if the API contract only confirms receipt or queuing of the request. Conversely, a transaction may have committed while the response was lost on the network, leaving the client unaware of the outcome.

Reconciliation must therefore rely on each business flow's acknowledgment contract, commit or durable acknowledgment evidence, and traceable transaction identifiers.

## 2. Defining the Acknowledged Dataset

### 2.1 Distinguishing Request States

Before building a reconciliation list, describe the request lifecycle. For an order-creation operation, for example:

```text
CLIENT SENDS REQUEST
        |
        v
SERVER RECEIVES REQUEST
        |
        v
VALIDATION / BUSINESS PROCESSING
        |
        v
DATABASE COMMIT OR DURABLE ACCEPTANCE
        |
        v
SERVER RETURNS ACKNOWLEDGMENT
        |
        v
CLIENT RECORDS SUCCESS
```

Actual steps may differ. The service contract must specify at which step acknowledgment is sent. If an API returns `202 Accepted` upon enqueuing a message, that confirms acceptance rather than business completion. If the API returns success only after durable database commit, that acknowledgment serves as stronger evidence of an acknowledged transaction.

Classify requests into groups:

| Group | Meaning at Incident Time | Handling During Reconciliation |
| --- | --- | --- |
| Confirmed / durable | Evidence shows the system committed or durably persisted per contract and confirmed success. | Must appear in restored state, except loss permitted by RPO and explicitly reported. |
| Accepted / pending | System received the request or message, though business work is incomplete. | Check queues, outboxes, checkpoints, and continuation rules. |
| In-flight / unknown | Request was processing or commit result did not reach the client. | Reconcile by transaction ID/idempotency key before retrying or concluding failure. |
| Rejected / failed | System rejected or confirmed failure per contract. | Must not appear as a successful transaction; verify side effects were compensated. |
| Unacknowledged write | Data may have been written without sending client acknowledgment. | Do not automatically delete or count as lost; verify commit status and business rules. |

### 2.2 Evidence Sources for Acknowledged Transactions

Do not rely on a single source if that source could also be lost in the same incident. Combine:

- Client receipts or responses recorded in the test harness.
- Independent transaction ledgers or audit logs.
- Database commit records, transaction log positions, WAL/binlog, or corresponding LSNs.
- Message broker acknowledgments, producer sequences, partitions/offsets, and consumer checkpoints.
- Outbox records alongside publish statuses.
- Event logs or third-party reconciliation systems.
- Correlation IDs, transaction IDs, idempotency keys, and timestamps with known time sources.

Each source carries different reliability. For instance, application logs might record "success" before commit if logging is misplaced in code. A broker acknowledgment might confirm message receipt only under specific durability settings. Verify acknowledgment semantics from the database, broker, and API before using them as evidence.

### 2.3 Using Transaction IDs and Idempotency Keys

Every business operation needs an identifier traceable across components. A transaction ID identifies a single transaction; an idempotency key recognizes retries of the same logical request. Correlation IDs link logs/traces across services.

Do not use timestamps as unique identifiers, since multiple transactions can share the same timestamp, node clocks drift, and timestamps may be generated before or after commit. Use unique keys or sequences with clear semantics; timestamps serve as supporting attributes.

## 3. Establishing a Reconciliation Baseline Before Recovery Testing

### 3.1 Transaction Ledger or Receipt List

In tests, create an independent ledger recording every acknowledged transaction. The ledger can live in the test harness or a separate observability store, provided it does not depend entirely on the same database being tested for recovery.

A reconciliation record may include:

| Field | Purpose |
| --- | --- |
| `transaction_id` | Unique transaction identifier. |
| `idempotency_key` | Identifies retries of the same logical operation. |
| `business_key` | Business key such as order ID or payment reference. |
| `ack_status` | Distinguishes durable success, accepted, rejected, and unknown. |
| `acknowledged_at` | Timestamp acknowledgment was received, with timezone/time source. |
| `commit_position` | LSN, WAL position, sequence, or offset if provided by the system. |
| `payload_hash` | Canonicalized business data hash for content comparison. |
| `expected_side_effects` | Records, events, or objects expected after the transaction. |
| `source` | Receipt generator source and test tool version. |

Do not store unnecessary sensitive data in the ledger. Store a hash of a canonicalized payload instead of full content; fix the canonicalization rules so pre- and post-restore hashes are comparable.

### 3.2 Watermarks and Consistency Points

A watermark marks how far data has been processed or acknowledged. Depending on the system, a watermark may be:

- Database LSN or transaction log position.
- Monotonically increasing sequence number within a partition.
- Committed broker offset.
- Commit timestamp paired with transaction ID.
- Batch or stream processor checkpoint.

Not all watermarks are directly comparable. Offsets across two different partitions do not form a global total order. Timestamps across two databases do not guarantee synchronized clocks. In distributed systems, keep watermarks per source/partition and link them using correlation IDs or transaction boundaries.

Before taking backups or simulating incidents, record:

1. Backup start and end timestamps.
2. Corresponding snapshot consistency point or transaction log position.
3. List of transactions acknowledged before the incident point.
4. In-flight or unknown-outcome transactions.
5. Event offsets, outbox sequences, and checkpoints of related consumers.

Snapshot marks and receipt lists must share the same semantics. A receipt created pre-commit or a snapshot inconsistent with transaction logs can skew reconciliation results.

## 4. Reconciling Data After Restore

### 4.1 Comparison by Identifier

For every acknowledged transaction, search for the corresponding record in restored state by transaction ID or business key. Classify:

- **Present once:** appears exactly once with matching state.
- **Missing:** acknowledged record not found.
- **Duplicate:** appears more than once or produces multiple side effects for the same idempotency key.
- **State mismatch:** record exists, but status, amount, quantity, or relationships mismatch.
- **Out of order:** events or states applied out of business sequence.
- **Uncertain:** insufficient evidence to decide; query authoritative sources or external reconciliation.

A reconciliation report needs counts per category plus ID lists for traceability. Do not report aggregate percentages alone; a single lost payment transaction can be severe even if overall discrepancy percentage is tiny.

### 4.2 Hashes, Counts, and Business Control Totals

Combine multiple checks:

- Count transactions by sequence range or time interval.
- Compute hashes of canonicalized payloads.
- Compare total amounts, quantities, or balances by group.
- Check foreign keys and record relationships.
- Compare event counts, offsets, outbox sequences, and consumer states.
- Verify object existence, versions, and checksums.

Matching counts do not prove matching contents. Matching total values can also mask offsetting discrepancies. Whole-dataset hashing can help, though partitioning or grouping is required to pinpoint discrepancies. Select complementary checks and keep transaction ID lists for detailed inspection.

### 4.3 Illustrative Reconciliation Queries

Conceptual SQL example to find acknowledged transactions absent from the restored database:

```sql
SELECT l.transaction_id
FROM recovery_ledger AS l
LEFT JOIN restored_orders AS r
  ON r.transaction_id = l.transaction_id
WHERE l.ack_status = 'DURABLE_SUCCESS'
  AND r.transaction_id IS NULL;
```

Find duplicate transactions by idempotency key:

```sql
SELECT idempotency_key, COUNT(*) AS row_count
FROM restored_orders
GROUP BY idempotency_key
HAVING COUNT(*) > 1;
```

Queries illustrate the concept only. Table names, statuses, schemas, and soft-delete handling must match the actual system. If the ledger lives inside the database being restored, reconciliation is not independent; fetch the ledger from the test harness or an isolated audit store.

## 5. Measuring Actual RPO from Acknowledged Data

RPO is the maximum acceptable data loss, typically expressed as time. To verify it, do not merely compare backup timestamps against incident timestamps. Identify the most recent acknowledged transaction surviving after restore and the most recent acknowledged transaction prior to the incident.

A practical measurement method:

1. Record incident timestamp or write-halt point on a synchronized clock.
2. Identify the set of transactions acknowledged before the incident from ledger/audit evidence.
3. Post-restore, find the newest acknowledged transaction still present and valid.
4. Calculate the time span between the last lost acknowledged data point and the supported recovery point.
5. Reconcile missing transaction counts/sequences against transaction log positions and committed RPO.

For example, an incident is simulated at 10:00. The newest transaction acknowledged before the incident committed at 09:59:58, yet restored state contains consistent data only up to 09:57:30. Lost acknowledged data spans roughly 2 minutes 28 seconds. Under a 5-minute RPO, this falls within the time limit, though the specific missing transaction count must still be reported and business impact verified.

Never compute RPO using the timestamp of the newest record if that timestamp could have been generated prior to commit or on unsynchronized clocks. Prefer commit positions or sequences with clear semantics, then map them to timestamps for reporting.

Time-based RPO also does not always reflect total data loss. Under burst workloads, 30 seconds can hold thousands of transactions; under low traffic, 5 minutes might hold just one transaction. Reports should state both the time span and the count/IDs of missing acknowledged transactions.

## 6. Handling In-Flight Transactions and Unknown Outcomes

An incident can occur between commit and response. The client times out, yet the database may have committed. If a subsequent restore lacks the transaction, timeout alone does not imply the transaction failed.

Apply a classification workflow:

1. Search for the transaction ID or idempotency key in the restored database.
2. Inspect transaction logs/audit records and state at authoritative dependencies.
3. Check related outbox/events or payment references.
4. If committed, recover or replay side effects under idempotency rules.
5. If confirmed uncommitted, allow retry per contract.
6. If evidence is insufficient, hold in unknown/pending state and continue reconciliation; never force to success or failure arbitrarily.

Never blindly retry operations with side effects such as charging payments, granting permissions, shipping goods, or issuing invoices. Retries require the same idempotency key or a deduplication mechanism. Otherwise, an uncertain-outcome transaction becomes a duplicate transaction.

## 7. Multi-System Reconciliation and Business Consistency

A single business workflow often spans multiple components. For example, creating an order writes to the order database, reserves inventory, calls a payment provider, emits events, and creates an invoice object. Restoring components to different timestamps can produce inconsistent state.

Define invariants and relationships for each flow:

| Flow | What to Reconcile | Discrepancies to Detect |
| --- | --- | --- |
| Orders and payments | Order ID, payment reference, amount, and final status | Order is `PAID` with no payment transaction; or charge succeeded while order is lost. |
| Orders and inventory | Reserved/sold quantities, reservation ID, and order state | Order lost while inventory remains reserved; or duplicate order deducts stock twice. |
| Database and object storage | Object keys, versions, checksums, and referencing records | Record exists while file is missing; file exists with no referencing record. |
| Database and event broker | Outbox ID, event ID, partition/offset, and consumer checkpoint | Lost events, duplicate emissions, or consumer checkpointed prior to persisting business outcome. |
| Users and authorization | User ID, roles, policies, and account state | Users lose valid access or gain unintended permissions post-restore. |
| Workflows and schedulers | Job ID, checkpoint, step status, and execution time | Skipped jobs, duplicated runs, or out-of-order state transitions. |

If using a transactional outbox, verify database records and outbox records share the same transaction boundary. If using sagas, inspect step states and completed or pending compensations. Never assume distributed transactions are atomic unless the architecture provides that guarantee.

## 8. Post-Restore Replay and Reconciliation

After determining the recovery point, replaying transaction logs, events, or messages may be needed to bring the system to the desired state. Replays must be bounded and controlled:

- Clearly define starting offset/sequence and ending watermark.
- Use appropriate consumer groups or an isolated environment.
- Ensure handlers are idempotent or have deduplication keys.
- Suppress real external side effects during testing unless authorized.
- Track counts of events read, processed, skipped, retried, and dead-lettered.
- Re-run reconciliation post-replay to detect missing, duplicate, or mismatched states.

Do not replay from the beginning merely because checkpoints are unknown. First establish the authoritative source and range of unapplied events. Overly broad replays can resend emails, double-charge payments, generate duplicate shipments, or re-trigger webhooks.

## 9. Reconciliation Procedure in a Restore Drill

A workflow can follow these steps:

1. **Prepare ledger:** generate test data with unique IDs, independently recording receipts and confirmation states.
2. **Generate representative load:** run read/write transactions and capture commit positions or offsets where available.
3. **Capture pre-incident marks:** save per-source watermarks, latest transaction IDs, and in-flight transaction sets.
4. **Simulate incident:** halt writes or inject faults as planned; record timestamps and impact scope.
5. **Restore:** restore backups/logs to the chosen point and keep the system isolated.
6. **Reconcile:** run missing/duplicate/state-mismatch queries, check hashes, counts, business totals, and cross-system links.
7. **Handle unknowns:** inspect transaction logs, audits, and authoritative dependencies; decide whether to replay, retry, or hold pending.
8. **Measure RPO:** compute missing acknowledged data by sequence/commit position and duration.
9. **Measure RTO:** record when critical business flows complete accurately after restore and reconciliation.
10. **Open traffic safely:** cut over to serving only when invariants, data, and dependencies pass criteria; monitor SLIs post-cutover.
11. **Retain evidence:** save ledgers, manifests, query results, checksums, logs, traces, timings, and conclusions.

## 10. Example: Reconciling Orders After PITR

Suppose a drill generates 1,000 orders between 09:00 and 10:00. Each order has an `order_id`, `idempotency_key`, status, and receipt saved independently by the test harness when the API returns durable success. An incident is simulated at 10:00 and the database is restored to an earlier PITR point.

Post-restore, reconcile per `order_id`:

- Count acknowledged orders in the ledger.
- Count matching orders in the restored database.
- Find missing IDs, IDs appearing multiple times, and status mismatches.
- Reconcile payment references and inventory reservations.
- Check event IDs in outbox/broker and consumer checkpoints.
- Reconcile the newest surviving transaction against the database commit position.

Illustrative report example:

| Outcome | Count | Handling |
| --- | ---: | --- |
| Confirmed and present once | 970 | Passes baseline reconciliation; still inspect side effects. |
| Confirmed yet missing | 20 | Determine RPO, check WAL/backup point, and recover or log loss. |
| Duplicate | 3 | Inspect retries/replays and idempotency. |
| State mismatch | 4 | Reconcile payment/inventory and repair per business procedure. |
| Unknown/in-flight | 3 | Query audits and authoritative sources before retrying. |

Numbers are illustrative only. Do not sum categories in ways that double-count: one transaction might be missing in the order DB while holding an external payment record. Reports should categorize by primary transaction ID and list discrepancies per system separately.

If all 20 missing transactions fall within the latest window right before the PITR point, sequence/commit timestamps can determine actual RPO. However, if older transactions are missing due to corruption or broken backup chains, that is not simple data loss within the RPO window; report it separately as a data integrity failure.

## 11. Conditions for Reopening Traffic

Never reopen traffic merely because the database came online. Before cutover, confirm:

- Acknowledged transactions are accounted for or explicitly classified under RPO and business decisions.
- No unresolved duplicates or state mismatches remain in critical paths.
- Unknown transactions are reconciled or safely blocked in a safe state.
- Database, object storage, broker, checkpoints, and schemas are compatible.
- Consumers do not replay past watermarks and do not emit duplicate side effects.
- Keys, credentials, certificates, and endpoints in the recovery environment function properly.
- Synthetic transactions complete accurately and key SLIs remain within thresholds.
- Cutover, old-source fencing, and rollback plans are ready if discrepancies emerge post-cutover.

Fencing is vital when the old system might still accept writes while the recovery environment is brought up. Prevent two sources from accepting writes to the same data scope unless the architecture supports controlled multi-writer operation. Otherwise, new writes diverge and reconciliation becomes far harder.

## 12. Evidence and Result Reporting

An auditable recovery report must retain:

- Recovery point, backup ID, transaction log range, and incident timestamp.
- Ledger or receipts of acknowledged transactions, along with the evidence generator source.
- Pre-incident and post-restore watermarks/sequences per source.
- Lists of missing, duplicate, state-mismatched, out-of-order, and unknown transactions.
- Checksum, count, business total, and cross-system reconciliation results.
- Restore start/end timestamps, first successful transaction timestamp, and actual RTO.
- Actual RPO in time and count of missing acknowledged transactions.
- Executed replays/retries, event counts, and idempotency results.
- Operator, application/config versions, and measurement limitations.

Conclusions should explicitly state pass, fail, or inconclusive. Pass applies only when acknowledged data reconciles per contract, discrepancies lie within acceptable limits, business invariants hold, and critical journeys recover within RTO. Without an independent ledger or clear acknowledgment semantics, reports must state evidence limitations rather than claiming zero data loss.

## 13. Common Mistakes

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Treating sent requests as proof of transaction success | Miscounts uncommitted requests as lost data. | Use durable acknowledgments, commit evidence, and business states. |
| Comparing row counts alone | Misses wrong contents, offsetting duplicates, or broken relationships. | Compare IDs, hashes, business totals, and cross-system relationships. |
| Relying on unsynchronized timestamps | Miscalculates watermarks and RPO. | Use sequences/commit positions; record timezones and time sources. |
| Storing the ledger in the same database being restored | Reconciliation evidence can be lost with the data. | Use a test harness or an independent audit source. |
| Retrying every unfound transaction | Creates duplicates when commit occurred but response was lost. | Classify unknowns; enforce idempotency and reconciliation. |
| Replaying all events from the beginning | Resends side effects or processes out of order. | Replay by offset/watermark with idempotent handlers and side-effect controls. |
| Checking only that the database is online | Misses missing objects, broken events, or unusable credentials. | Run end-to-end checks and multi-system reconciliation. |
| Opening traffic before fencing the old source | Two environments write concurrently and split data. | Block old writers and confirm exclusive write ownership before cutover. |

## 14. Checklist Before Accepting Restored State

- [ ] "Acknowledged" contract is clearly defined for each business flow.
- [ ] Independent ledger/receipts record transaction IDs, idempotency keys, and acknowledgment statuses.
- [ ] Pre-incident watermarks, commit positions, offsets, and timestamps are captured.
- [ ] In-flight/unknown transactions are classified separately.
- [ ] Post-restore data is reconciled by ID, hash, count, and business totals.
- [ ] Missing, duplicate, state-mismatched, and out-of-order items are listed and resolved.
- [ ] Databases, objects, events, payments, inventory, and checkpoints are reconciled per business relationships.
- [ ] RPO is measured by missing acknowledged data, not backup timestamps alone.
- [ ] RTO ends when critical business flows operate accurately.
- [ ] Replays/retries are bounded, idempotent, and emit no unintended side effects.
- [ ] Old write sources are fenced prior to cutover.
- [ ] Evidence, measurement limits, and traffic-opening decisions are retained.

## Conclusion

Reconciling restored state against acknowledged data proves data was genuinely preserved across backup/restore. It requires an independent ledger or receipts, watermarks with clear semantics, and end-to-end transaction identifiers. Post-restore, inspect for missing, duplicate, mismatched, and out-of-order data; reconcile databases alongside objects, events, and related services; then measure RPO by missing acknowledged transactions and RTO by when business flows work accurately. Reopen traffic only once data, invariants, and write ownership are verified.
