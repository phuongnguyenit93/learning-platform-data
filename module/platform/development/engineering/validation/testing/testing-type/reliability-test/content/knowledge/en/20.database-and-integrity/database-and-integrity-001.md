# Connection Loss, Database Restart, and In-Flight Transactions

*Chapter: Database and Integrity*

A transaction may be reading, writing, or waiting to commit at the exact moment the application loses its connection to the database. The incident may stem from a network interruption, a database process restart, a node failover, a connection pool holding stale connections, a proxy closing the socket, or a client timeout. The most dangerous aspect is usually not the connection error itself, but that **the application does not know whether the transaction has committed or not**. If it retries blindly, an operation may be executed twice; if it treats every error as a rollback, the application may report failure when the data has already been written; if an old connection continues to be used, errors can spread across multiple requests.

This lesson guides you in designing tests for scenarios where the database loses connection or restarts while a transaction is running. The focus is on determining which phase the transaction is in, distinguishing confirmed rollbacks from unknown outcomes, verifying data after recovery/failover, managing the connection pool, retrying safely, and collecting evidence against RTO/RPO and SLI/SLO.

Within the scope of VALIDATION_TESTING_TYPE_RELIABILITY_TEST, a qualifying scenario must be able to answer: which operations committed, which rolled back, and which remain indeterminate; whether the final data preserves invariants; whether the application reconnects to the right node and role; whether requests were duplicated; and whether the service recovered within the defined targets.

## 1. Understanding Failure Points in the Transaction Lifecycle

A transaction typically passes through stages: acquiring a connection, starting the transaction, reading data, performing writes, checking constraints, sending the commit command, the database writing a durable log, confirming the commit, and the application returning a response to the caller. Losing a connection at each stage has different implications.

| Failure Point | What May Have Happened | Initial Classification |
|---|---|---|
| Before sending BEGIN | Database has not received the transaction | Not started; may retry per policy |
| After BEGIN, before write statements | Session has an open transaction | May roll back when the session closes |
| After one or more writes, before COMMIT | Writes may still be within an uncommitted transaction | Must verify rollback |
| While sending COMMIT | Database may not have received, may be processing, or may have committed | Outcome unknown |
| After durable commit, before ACK to client | Data may have committed, but the client does not know | Outcome unknown from the caller's perspective |
| After commit ACK, before API response | Database confirmed commit; application response may be lost | Retry must return the same result |
| After successful response | Caller received the result | Verify durability across restart/failover |

**Do not infer transaction rollback solely from the client receiving a timeout or connection reset.** When an error occurs during COMMIT, the database may have already committed while the ACK was lost in transit. The application only knows it did not receive confirmation; the actual state must be looked up via transaction reference, operation ID, or idempotency key.

### 1.1. Distinguishing Connection Errors from Transaction Errors

Connection errors are transport/session errors: closed socket, timeout, connection reset, DNS/network failure, or the server no longer accepting connections. Transaction errors are outcomes of database logic: deadlock victim, serialization failure, constraint violation, statement timeout, or explicit rollback.

The two groups have different retry semantics. A deadlock victim usually has a clear rollback outcome for the transaction chosen as the victim and can retry the entire transaction within limits. A connection loss during COMMIT can leave an unknown outcome. A constraint violation is usually a business or data error and should not be retried as-is indefinitely.

Record the SQLSTATE/vendor error code if provided by the driver, exception class, transaction phase, connection identity, database endpoint/role, and correlation ID. Do not lump all errors under a single “database unavailable” label.

### 1.2. Transaction Atomicity and External Boundaries

In a database supporting ACID transactions, changes within the same transaction are committed as a unit or rolled back as a unit according to the engine's semantics. That does not automatically include emails sent, messages published to a broker, payment provider requests, or files written to object storage.

If the application performs external side effects between statements and the database transaction subsequently rolls back, the system can fall into an inconsistent state. Use transactional outbox, saga, idempotent consumer, or compensation to manage steps outside the transaction.

## 2. What Happens When the Database Loses Connection

### 2.1. Network Interruption While a Transaction Is Open

When a TCP connection is severed, the database may detect it immediately or only after a timeout/keepalive. Session termination usually causes uncommitted transactions to roll back, but the timing of lock release and disconnect detection depends on the engine, network, and timeout configuration.

The application may still hold a connection object in the pool even though the underlying socket is dead. The next request borrowing that connection may fail immediately upon sending a statement. The pool must discard the broken connection, not return it to a reusable idle state, and create new connections with bounded backoff.

### 2.2. Database Process Restart

When the database process stops, open sessions become invalid. Uncommitted transactions are not considered completed. When the database restarts, the engine performs crash recovery according to its log mechanism: applying committed changes not yet fully checkpointed and discarding or rolling back uncommitted changes per its implementation.

The application must wait for the database to report readiness for workload, verify the endpoint/role, and only then open new connections. The process being up does not necessarily mean recovery has completed, replicas have caught up, or all dependencies are ready.

### 2.3. Primary Failover

In an HA system, a replica can be promoted to primary when the old node fails. Clients need to connect to the endpoint with the appropriate write role. Open connections to the old primary should not be reused after failover.

Failover requires fencing or an equivalent mechanism to prevent the old primary from continuing to accept writes once the new primary is active. If two nodes accept writes simultaneously due to split brain, data can diverge or lose consistency.

With asynchronous replication, transactions already acknowledged by the old primary may not yet exist on the promoted replica. In that case, RPO may be greater than 0, and a caller may have received success for a write that no longer appears on the new primary. Tests must verify the actual semantics of the system rather than assuming every commit ACK is synchronously replicated.

### 2.4. Proxies, Load Balancers, and Connection Pools

A proxy or load balancer may close idle connections, reset connections during failover, or keep routing to the old target for a period of time. A connection pool may hand out a stale connection to multiple requests over time.

Monitor pool size, active/idle counts, pending acquires, validation failures, connection lifetime, idle timeout, reconnect rate, and pool wait time. Verify that the pool evicts broken connections, refreshes DNS/endpoints in a supported manner, and avoids causing a reconnect storm when the database recovers.

## 3. Determining Transaction Outcome: Committed, Rolled Back, or Unknown

This is the most critical decision in the test.

- **Committed:** there is reliable evidence that the transaction committed according to the database or operation ledger.
- **Rolled back:** there is evidence that the transaction did not commit and all internal writes belonging to the transaction were discarded.
- **Outcome unknown:** the client did not receive sufficient evidence to determine either state.

Do not turn OUTCOME_UNKNOWN into FAILED or ROLLED_BACK merely because a timeout expired. Nor should you report SUCCEEDED merely because the application sent the COMMIT command.

### 3.1. Why a COMMIT Timeout Creates an Unknown Outcome

A typical sequence:
1. The application sends COMMIT.
2. The database durably writes the commit record.
3. The database sends an ACK.
4. The network disconnects before the ACK reaches the application.
5. The application receives a connection reset or timeout.

The database may have already committed. If the application resends the transaction with a new operation ID, side effects may be duplicated. If the application marks the request as failed without allowing a lookup, the caller may resend the operation unsafely.

### 3.2. How to Verify the Outcome

Use a stable business operation ID or idempotency key stored alongside the business record in the transaction. After reconnecting, the application queries the operation record:
- If the record is completed and has a result reference, return the previous result.
- If the record does not exist and there is evidence the old transaction can no longer commit, allow a retry.
- If the state is still pending or the system lacks sufficient consistency to conclude, continue reconciliation.
- If data is replicated asynchronously, wait for the replica/new primary to stabilize per contract before concluding the record does not exist.

A “record not found” query right after failover does not always prove the transaction did not commit; the record may not have replicated yet, or the query may be hitting a lagging replica.

### 3.3. Operation Ledger and Idempotency

An operation ledger table can store the operation ID, idempotency key, request fingerprint, state, result, start/end timestamps, attempt number, and business reference. Create a unique constraint on the idempotency key or operation ID within the business scope.

The same key with the same fingerprint must return the existing state/result. The same key with a different payload must be rejected or return a conflict per the API contract. Idempotency records must live longer than the retry window, queue retention, and post-outage reconciliation window.

## 4. Designing Disconnect-Safe Transactions

### 4.1. Keep Transactions Short

Long transactions hold locks and connections for extended periods, increasing the probability of encountering failures during a restart/failover. Read required data, check invariants, and write changes within a short, clear transaction. Do not hold a transaction open while waiting for user input, calling external services, or performing long-running tasks.

### 4.2. Bind an Operation ID to Business Changes

Every retryable write should be associated with a stable operation ID. For example, create an order, ledger entry, or reservation with a unique key per operation. Thus, if the client does not know whether the commit occurred, a retried request can detect the prior side effect.

### 4.3. Atomically Commit Business State and Operation Result

Whenever possible, persist the business effect and operation state within the same database transaction:

~~~sql
BEGIN;

INSERT INTO operation_ledger (
    operation_id,
    idempotency_key,
    request_fingerprint,
    state
)
VALUES (
    :operation_id,
    :idempotency_key,
    :request_fingerprint,
    'PROCESSING'
)
ON CONFLICT (idempotency_key) DO NOTHING;

-- Read the existing operation and verify its request fingerprint.
-- If the key already has a completed result, return that result.

INSERT INTO business_records (
    business_id,
    operation_id,
    amount
)
VALUES (
    :business_id,
    :operation_id,
    :amount
)
ON CONFLICT (operation_id) DO NOTHING;

UPDATE operation_ledger
SET state = 'COMPLETED',
    result_reference = :business_id,
    completed_at = CURRENT_TIMESTAMP
WHERE operation_id = :operation_id
  AND state = 'PROCESSING';

COMMIT;
~~~

This is pseudocode; adjust syntax, isolation level, locking, and conflict handling to the database engine. If the final step does not update exactly one operation, the transaction must roll back or re-read state per protocol. Do not rely solely on an application-level “check then insert” because two requests can both pass the check before either writes.

### 4.4. Avoid Holding Transactions Across Network Calls

Do not open a transaction, hold row locks, and then call a payment provider or another service over the network while waiting for a response. If the network is slow, locks and connections are held for a long time; if the database restarts after the provider finishes, the local transaction may roll back while the external side effect remains.

Instead, durably record the intent, commit, call the provider using an idempotency key, and then record the result in a subsequent transaction. Use an outbox to publish events after commit and reconciliation to resolve unknown outcomes.

## 5. Connection Pool and Reconnect Behavior

### 5.1. Evicting Broken Connections

After a transport or server error that invalidates the session, the connection must be marked unusable and removed from the pool. Do not simply catch the exception and return the connection to the pool. The driver/pool may provide a dedicated API to invalidate a connection; use the library's exact contract.

### 5.2. Validation and Lifetime

The pool can validate connections before checkout, use keepalive, limit idle lifetime, or set a maximum lifetime shorter than network middlebox timeouts. Validation queries also have overhead and can create bursts; configuration must be based on environment behavior.

### 5.3. Exponential Backoff and Jitter

When the database restarts, hundreds of instances reconnecting simultaneously can cause a connection storm. Use exponential backoff, jitter, attempt limits, reconnect concurrency limits, and an appropriate circuit breaker or readiness gate. Do not retry every millisecond or allow the request queue to grow unbounded.

### 5.4. Readiness Differs from Liveness

A database or application process may be alive yet not ready to serve workload. Readiness should reflect connection state, primary/replica role, recovery status, and the ability to perform minimal operations as designed. Liveness only answers whether the process is running; do not use liveness to force continuous restarts while the database is undergoing normal recovery.

### 5.5. Stale Connections After Failover

After failover, connections may point to the old node, a read-only node, or an outdated endpoint. Verify that the endpoint resolves after failover, the node has the right role for the operation, old connections are invalidated, write requests are not misrouted to a read-only replica, DNS/cache refreshes do not route back to the old primary, and the pool does not create too many connections simultaneously.

## 6. Safe Retry After a Database Outage

Retries must be based on error classification and the certainty of the transaction outcome.

| Situation | Handling Approach |
|---|---|
| Connection error before transaction begins | May retry the full operation within budget |
| Deadlock or serialization failure with confirmed rollback | Retry the entire transaction with backoff |
| Statement timeout while transaction remains open | Roll back/close transaction per driver contract before retrying |
| Connection loss before writes, rollback verified | Retry operation per idempotency policy |
| Connection loss during COMMIT | Mark outcome unknown and reconcile |
| Commit ACK received but API response lost | Return the result by operation ID |
| Constraint/validation failure | Do not retry as-is if data has not changed |
| Primary failover, commit status unclear | Wait for role stabilization and reconcile before retrying |

### 6.1. Retry the Entire Transaction

If the engine returns an error requiring a transaction retry, re-execute the entire unit of work from the start. Do not resume midway through a rolled-back transaction. Each attempt must use the same operation ID/idempotency key and check the current outcome before producing side effects.

### 6.2. Retry Budget and Deadline

Limit the number of attempts, total retry time, and reconciliation duration. Each attempt should use a timeout appropriate to the operation deadline. Backoff should increase progressively and include jitter to reduce synchronized reconnects. When the budget is exhausted, return a pending/manual review state or an explainable error; do not retry indefinitely.

### 6.3. Do Not Treat All Errors Equally on Retry

Classify errors as transient, permanent, conflict, authentication/configuration, and unknown outcome. Expired credentials or schema mismatches cannot be fixed by repeated retries. Connection refused during restart may be transient; a unique constraint conflict may be a duplicate already processed or a business error requiring analysis.

### 6.4. Do Not Retry with a New Idempotency Key

If a payment, order, or reservation is not yet known to have committed, a new key may create a second side effect. Keep the key bound to the original business intent. If the caller genuinely wants a new operation, a new operation ID must be generated only after confirming the old operation has terminated.

## 7. Isolation Levels, Locks, and Open Transactions

Isolation levels affect how concurrent transactions observe data, but they do not eliminate uncertainty when a connection drops.

- **Read committed:** each statement may see a new snapshot per engine semantics; a transaction can read different values between statements.
- **Repeatable read/snapshot isolation:** the transaction holds a snapshot per engine semantics; write conflicts may appear at commit time.
- **Serializable:** the engine may reject a transaction to preserve serializability; the application must retry the entire transaction per engine guidance.
- **Explicit locking:** row/table/advisory locks may hold resources until commit/rollback or session end.

When a session dies, the engine typically releases locks after determining the session has terminated and processing the rollback. However, dead connection detection time can be long if a network partition is not detected immediately.

Tests must measure the time from disconnect until the database detects the session is dead, the transaction rolls back, locks are released, the connection pool evicts the connection, waiting requests are unblocked or fail, and the system returns to a stable state.

Do not check only response errors. An abandoned transaction or long-held lock can cause other requests to hang after the initial connection error has ended.

## 8. Crash Recovery and Database Restart

### 8.1. Planned Restart

A planned restart typically allows draining connections, rejecting new workload, completing or aborting running transactions, and then stopping the database. Tests must verify that readiness transitions appropriately, new requests receive backpressure, existing transactions finish per contract, and clients reconnect once the node is ready.

### 8.2. Crash or Process Kill

An unexpected crash has no drain phase. Open transactions may lose their sessions. Upon restart, the engine performs recovery based on logs and checkpoints. Verify that transactions committed prior to the crash persist per the durability contract, and uncommitted transactions leave no partial business effects.

Do not use kill or crash operations in production. Run them in an approved test environment with snapshots/backups and a recovery plan.

### 8.3. Recovery Time

Measure distinct milestones:
- T0: fault is triggered.
- T1: application/database detects the error.
- T2: database begins restart or failover.
- T3: recovery completes.
- T4: endpoint/role is ready.
- T5: application obtains valid connections.
- T6: operation probe succeeds.
- T7: backlog is drained and latency returns to steady thresholds.

RTO should be measured from the agreed start of service disruption until critical workload can be served again. Do not rely solely on the timestamp when the process reports “started”.

### 8.4. Durability and RPO

RPO is the maximum amount of data loss permissible under recovery objectives. Measure it using transactions acknowledged before the incident that do not appear after recovery/failover, within the exact replication and durability contract.

Use monotonically increasing sequences or ledger IDs, commit timestamps, and acknowledgement records to identify any data loss window. Do not infer RPO from restart duration. If ACKed transactions are lost after replica promotion, record this as durability/failover behavior and compare against the published RPO.

## 9. Failover, Replication, and Split Brain

### 9.1. Synchronous vs. Asynchronous

Synchronous replication may require replica confirmation before the primary ACKs a commit, depending on configuration and semantics. This generally reduces the risk of losing acknowledged transactions but can increase commit latency and reduce availability when replicas are unavailable.

Asynchronous replication allows the primary to ACK before replicas receive the log. Failing over to a lagging replica may lose some recent transactions. Tests must record replication mode, lag, acknowledgement policy, and failover promotion policy.

### 9.2. Fencing the Old Primary

When a new primary is promoted, the system must prevent the old primary from continuing to accept writes. Fencing can rely on quorum, lease/epoch, storage-level fencing, or database HA mechanisms. Verify that writes to the old primary are rejected or the old node is isolated before the new node accepts writes.

### 9.3. Read-After-Failover

After promotion, read replicas or caches may return stale data. Verify the consistency contract: read-after-write, monotonic reads, or eventual convergence. If clients are routed to replicas, read-your-writes tokens, sticky routing, or querying the primary may be required for operations needing strong consistency.

### 9.4. Split Brain and Dual Writers

Create controlled tests to verify that two nodes are not simultaneously treated as primary. Check epoch/term, role, write rejection, and data after cluster convergence. Do not rely solely on a dashboard showing one primary; collect evidence from the database side and write path.

## 10. Fault Injection for Database Connections and Transactions

Faults must be placed at well-defined points in the transaction lifecycle. Record the fault ID, trigger, start/end time, target connection/node, and operation ID.

Methods in a test environment:
- Proxy/network faults to drop, delay, or reset traffic between app and database.
- Terminate a specific test session/connection.
- Restart the database service per test procedure.
- Stop a database node to trigger failover.
- Block connections to the old primary during promotion.
- Inject latency into connection acquisition or database responses.
- Interrupt the ACK path after the server processes commit to simulate an unknown outcome.
- Constrain pool or dependency connections to test backpressure.

Do not inject faults across multiple layers simultaneously if the goal is to isolate the cause of a single variable. Run individual faults first before combining complex outage scenarios.

### 10.1. Fault Injection Point Matrix

| ID | Fault Injection Point | Expected Outcome to Verify |
|---|---|---|
| DB-01 | Before acquiring connection | Request fails/retries in a controlled manner |
| DB-02 | After acquiring connection, before BEGIN | Connection is evicted if broken |
| DB-03 | After BEGIN, before write | Transaction rolls back when session dies |
| DB-04 | After write, before COMMIT | No partial business effects |
| DB-05 | While sending COMMIT | Unknown outcome is reconciled |
| DB-06 | After durable commit, before ACK | Retry does not create duplicate transactions |
| DB-07 | After ACK, before API response | Caller receives the same result |
| DB-08 | Database restart while transaction is open | Recovery and lock cleanup are correct |
| DB-09 | Primary failover with multiple requests running | New role is valid; requests recover |
| DB-10 | Connection pool contains stale connections | Broken connections are evicted; pool recovers |
| DB-11 | Replica lag during failover | RPO and read consistency are verified |
| DB-12 | Network partition with old primary | Fencing prevents dual writers |
| DB-13 | Reconnect storm after recovery | Backoff/jitter and pool avoid overload |
| DB-14 | Long-running transaction holding locks | Timeout/rollback releases locks |
| DB-15 | Pending queue/outbox publish | Events are neither lost nor duplicated beyond contract |

### 10.2. Barriers and Deterministic Timing

Use test hooks, barriers, latches, or controllable proxies to pause a worker right before COMMIT, after sending COMMIT, or after receiving ACK. Avoid fixed sleeps to guess whether a transaction is at the right point.

A fake dependency can record whether statements were received, whether commit occurred, and whether an ACK was sent. With a real database, use transaction markers and audit queries to cross-check. Save the trace timeline to reconstruct event ordering.

## 11. Detailed Test Scenarios

### 11.1. Disconnect Before Any Write

1. Client starts an operation with idempotency key K.
2. Service acquires a connection.
3. Inject a connection reset before BEGIN or before the first statement.
4. Verify the connection is invalidated.
5. Retry with the same K per policy.
6. Verify one operation and at most one business effect.

### 11.2. Disconnect After Write but Before COMMIT

1. Open a transaction and write the business record along with the operation marker.
2. Pause the worker before COMMIT.
3. Terminate the connection or database session.
4. Wait for the server to confirm session termination.
5. Query from a new connection.
6. Verify the transaction rolled back completely and locks are released.
7. Retry with the same operation ID if policy allows.
8. Reconcile that there are no partial writes or duplicates.

### 11.3. ACK Loss During COMMIT

1. Send a transaction with idempotency key K.
2. Allow the database to execute COMMIT.
3. Drop the ACK on the return path to the client after database processing.
4. Client records OUTCOME_UNKNOWN.
5. Client queries the operation ledger using K.
6. If committed, return the previous result reference.
7. If confirmed rolled back, retry per policy.
8. Verify only one business effect exists.

This scenario must distinguish server state from client state. Do not force the outcome to be a rollback merely because the test harness dropped the ACK.

### 11.4. Database Restart During an Open Transaction

1. Generate background workload with operation IDs and sequences.
2. Open a test transaction and perform several uncommitted writes.
3. Trigger a restart/crash in an authorized environment.
4. Record outage detection, restart, recovery, and readiness timestamps.
5. Once the database is ready, open new connections.
6. Verify uncommitted transactions left no partial data.
7. Verify transactions committed before the fault still exist per the durability contract.
8. Verify locks, sessions, and the connection pool have been cleaned up.
9. Continue running workload and measure recovery time.

### 11.5. Primary Failover

1. Record current primary, replica roles, and replication lag.
2. Execute transactions with monotonically increasing markers.
3. Trigger failover using the test environment's mechanism.
4. Verify the new node is promoted and the old primary is fenced.
5. Verify the application pool evicts old connections.
6. Verify writes reach the new primary properly.
7. Reconcile transactions ACKed before the fault against post-promotion data.
8. Measure RPO, RTO, backlog, and consistency convergence.
9. Verify there are no dual writers or duplicate operations.

### 11.6. Reconnect Storm

1. Use multiple app instances with fixed pool sizes.
2. Make the database unavailable for a bounded duration.
3. Restore the database.
4. Observe reconnect rate, pending acquires, and connection creations.
5. Verify backoff/jitter distributes connection attempts.
6. Verify the database is not overloaded by reconnects.
7. Measure time until the pool and workload return to normal.

## 12. Checking Data Integrity After Recovery

Do not verify only that the database can accept queries. Check business state after in-flight transactions are interrupted.

Sample invariants:
- Each operation ID creates at most one business record.
- Total debits and credits in the ledger balance per business rules.
- Balances recalculated from the ledger do not diverge from materialized balances beyond published tolerances/latencies.
- Reservations do not exceed capacity.
- No operation has state COMPLETED while missing its business effect.
- No business effect is committed while its operation ledger remains PROCESSING indefinitely without reconciliation.
- No sequence/version moves backward or duplicates.
- Outbox events corresponding to business transactions are fully committed.
- Consumers deduplicate events by key/version.
- No open transactions or locks persist beyond limits after recovery.

Use independent queries or reconciliation jobs to cross-check against authoritative data sources. If the system has eventual consistency, wait for the exact convergence window before evaluating; record the observation timestamp and wait limit.

### 12.1. Checking Partial Commits

If a business operation writes to multiple tables within the same transaction, verify all changes either exist together or are absent together per atomicity. Do not check only the main table. For example, order, order items, inventory reservation, and operation ledger must align according to the designed transaction boundary.

### 12.2. Checking Sequence Gaps

Sequence IDs may legitimately have gaps due to non-transactional sequence generators or rollbacks. Do not conclude corruption solely because IDs skip. Instead, use the operation ledger or business markers to determine which operations were received, committed, and completed.

### 12.3. Reconciling Outbox and Broker

If a transaction commits business state and an outbox row together, the publisher may deliver the event at least once. Consumers need deduplication. After a restart, verify unpublished outbox rows are still sent; events sent with lost ACKs may be resent without creating duplicate business effects.

## 13. Observability and SLI/SLO

Attach operation ID, attempt ID, transaction reference, connection pool name, database endpoint/role, node/epoch, SQLSTATE/error class, transaction phase, retry number, fault ID, and trace ID to logs/traces. Do not log credentials, connection strings, or sensitive data.

Useful metrics:

| Metric | Meaning |
|---|---|
| db_connection_acquire_seconds | Wait time to acquire a connection |
| db_pool_active / db_pool_idle | Pool utilization |
| db_pool_pending | Number of requests waiting for a connection |
| db_connection_invalidated_total | Connections evicted due to errors |
| db_reconnect_attempts_total | Number of reconnect attempts |
| db_transaction_started_total | Transactions started |
| db_transaction_committed_total | Confirmed committed transactions |
| db_transaction_rolled_back_total | Confirmed rolled-back transactions |
| db_transaction_outcome_unknown | Transactions requiring reconciliation |
| db_transaction_duration_seconds | Transaction duration |
| db_lock_wait_seconds | Lock wait time |
| db_deadlock_total | Deadlock count |
| db_failover_total | Failover count |
| db_replication_lag_seconds | Replication lag |
| db_recovery_duration_seconds | Database recovery duration |
| db_readiness_duration_seconds | Time to readiness |
| db_reconnect_queue_depth | Requests waiting for reconnect |
| business_duplicate_suppressed_total | Duplicates prevented by idempotency |
| business_invariant_violation_total | Data invariant violations |

Avoid using operation ID or transaction ID as metric labels due to high cardinality; store them in logs/traces.

SLIs can measure the ratio of transactions with a determined outcome within deadline, the ratio of business operations completing without duplicates, reconnect time, the ratio of requests recovering after an outage, lock cleanup time, and backlog drain time. SLOs must clearly define the scope of critical transactions, measurement window, and denominator. Do not count OUTCOME_UNKNOWN as a successful rollback.

### 13.1. RTO

Define the start of disruption and the moment the service resumes serving critical operations. Include database recovery, failover, endpoint/role updates, connection pool refresh, and backlog drain if required by business objectives.

### 13.2. RPO

Use transaction markers that received ACKs prior to the incident and compare against data remaining after recovery/failover. Explicitly state replication mode, commit acknowledgement semantics, and evidence capture timestamps. Do not rely solely on a replica lag metric to conclude actual RPO.

### 13.3. Alerts

Alerts can be based on prolonged pool pending counts, reconnect storms, unknown outcomes exceeding deadlines, replication lag above thresholds, recovery exceeding RTO, missing acknowledged transactions after failover, unreleased locks, or business invariant violations. Each alert should include the run/fault ID in test environments for timeline correlation.

## 14. Database Failure Experiment Specification Template

~~~yaml
experiment:
  run_id: "<unique-run-id>"
  service: "VALIDATION_TESTING_TYPE_RELIABILITY_TEST"
  scenario: "database-disconnect-during-transaction"
  environment: "<approved-test-environment>"
  build: "<commit-or-image-digest>"

database:
  engine_version: "<engine-and-version>"
  topology: "<single-node-or-ha>"
  primary_reference: "<node-reference>"
  replication_mode: "<sync-or-async>"
  connection_pool_size: "<count>"
  isolation_level: "<level>"
  recovery_configuration: "<config-reference>"

workload:
  operation_id_prefix: "<run-scoped-prefix>"
  idempotency_key_strategy: "stable-per-logical-operation"
  operation_mix: "<profile-reference>"
  arrival_rate: "<rate>"
  concurrency: "<count>"
  transaction_duration_profile: "<profile-reference>"
  background_jobs: "<enabled-jobs>"

fault:
  fault_id: "<unique-fault-id>"
  type: "<connection-reset-db-restart-primary-failover-ack-drop>"
  target: "<connection-or-node-reference>"
  injection_point: "<before-begin-after-write-during-commit-after-ack>"
  start_time_utc: "<timestamp>"
  end_time_utc: "<timestamp-or-not-applicable>"

expected:
  unknown_outcome_reconciliation_deadline: "<duration>"
  rto_target: "<duration>"
  rpo_target: "<duration-or-zero>"
  max_duplicate_business_effects: 0
  partial_transaction_effects: 0
  stale_primary_writes: 0
  lock_cleanup_deadline: "<duration>"

evidence:
  application_traces: "<artifact-reference>"
  database_logs: "<artifact-reference>"
  transaction_markers: "<query-or-export-reference>"
  pool_metrics: "<dashboard-reference>"
  replication_status: "<artifact-reference>"
  failover_timeline: "<artifact-reference>"
  reconciliation_report: "<artifact-reference>"

assessment:
  result: "pass | fail | inconclusive"
  committed_operations: "<count>"
  rolled_back_operations: "<count>"
  unknown_operations: "<count>"
  observed_rto: "<duration>"
  observed_rpo: "<duration>"
  limitations: ["<evidence-gap>"]
~~~

Placeholders must be replaced with actual values or references. Do not include credentials, passwords, or connection strings in manifests or logs. If evidence is insufficient to distinguish commit from rollback, the result must be inconclusive.

## 15. Common Pitfalls

- **Treating timeouts as rollbacks:** COMMIT may have succeeded while the ACK was lost. Reconcile using the operation ID.
- **Retrying with a new idempotency key:** may create duplicate transactions. Keep the logical operation's key.
- **Returning broken connections to the pool:** subsequent requests receive stale sockets and continue failing. Invalidate connections.
- **Reconnecting all instances simultaneously:** causes a connection storm. Use backoff, jitter, and concurrency limits.
- **Checking only that the database process is running:** the process may still be recovering or not ready as primary. Check readiness and role.
- **Holding transactions across network calls:** increases lock duration and creates non-atomic side effects. Use outbox/saga.
- **Failing to distinguish error classes:** retrying permanent errors or ignoring deadlock/serialization semantics. Classify errors.
- **Checking only one table:** misses partial writes across multiple tables. Reconcile all invariants.
- **Assuming failover loses no acknowledged writes:** asynchronous replication may have RPO greater than 0. Measure with transaction markers.
- **Not fencing the old primary:** risks split brain/dual writers. Check epoch and write rejection.
- **Reading a lagging replica to determine rollback:** the record may not have replicated yet. Verify against an authoritative source.
- **Not measuring lock cleanup:** failed transactions can leave other requests waiting long. Measure lock release time.
- **Evaluating RTO from process start:** ignores endpoint, pool, and workload recovery. Measure until operation probes succeed.
- **Ignoring outbox redelivery:** events can be lost or replayed causing duplicates. Check durable publishing and consumer deduplication.
- **Running only planned restarts:** misses crash recovery and unknown outcomes. Maintain separate restart and fault scenarios.
- **Not checking the generator:** mistaking load generator limits for database capacity. Measure the load source as well.

## 16. Verification Checklist

- [ ] YAML title is used verbatim as the topic.
- [ ] Transaction phases and failure points are identified.
- [ ] Connection errors are distinguished from transaction/business errors.
- [ ] Unknown outcomes are handled separately from rollbacks and commits.
- [ ] Operation IDs/idempotency keys remain stable across retries.
- [ ] Business state and operation results have appropriate atomicity.
- [ ] Broken connections are invalidated from the pool.
- [ ] Reconnects use backoff, jitter, and concurrency limits.
- [ ] Readiness checks recovery and database role.
- [ ] Uncommitted transactions leave no partial effects.
- [ ] Confirmed commits are verified across restarts per the durability contract.
- [ ] Failover includes fencing and has no dual writers.
- [ ] Replication lag and acknowledgement semantics are recorded.
- [ ] Locks/sessions are released within the deadline.
- [ ] Full transactions are retried per proper error semantics.
- [ ] Outbox/events are safely republished and deduplicated by consumers.
- [ ] RTO/RPO are measured using transaction markers and timelines.
- [ ] Business invariants are reconciled after recovery.
- [ ] Metrics, traces, logs, and fault IDs can be correlated.
- [ ] Stop conditions and test environments are defined.
- [ ] PASS/FAIL/INCONCLUSIVE verdicts are based on evidence, not HTTP status alone.

## 17. Conclusion Criteria

An experiment passes when the system determines which transactions committed, which rolled back, and which require reconciliation; creates no duplicate business effects on retry; leaves no partial transactions; the connection pool evicts broken sessions and recovers in a controlled manner; the database returns to its proper role after restart/failover; acknowledged data loss stays within the published RPO; the service recovers within RTO; and all data invariants are verified with evidence.

- **PASS:** transaction outcomes are determined within deadline; data is consistent per contract; retries produce no duplicates; connection pool and database recover; RTO/RPO targets are met.
- **FAIL:** acknowledged transactions are lost beyond RPO; duplicate or partial effects appear; the old primary continues writing; locks/sessions are not cleaned up; SLO/RTO/RPO are violated.
- **INCONCLUSIVE:** insufficient evidence to determine commit outcomes, replica consistency, or fault injection point; generator/telemetry failure; or unplanned environmental changes.

Connection loss and database restarts during in-flight transactions test the database, application, connection pool, retry protocol, and business ledger together. Only when the team controls the fault injection point, classifies outcomes clearly, maintains idempotency across retries, and reconciles transaction markers after recovery can the results prove the system's recovery capability and data integrity.
