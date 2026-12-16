# Pre-Commit Failures, Post-Commit Failures, and Ambiguous Commit Responses

## Objectives

A transaction can fail at various points in time. A process may stop before sending the commit command; the database may commit successfully while the connection drops before the client receives a response; or the client may time out while the database is still deciding the outcome. These three cases have different consequences. If the application treats every timeout as a rollback and resends an operation with side effects, it may create duplicate transactions. If the application treats every timeout as a success, it may report results that were never persisted.

The difficulty is that the state observed by the client does not always reflect the transaction state in the database. A closed connection only indicates that the client did not receive a response over that connection. It neither proves the server rolled back nor proves the commit is durable. When the commit outcome is ambiguous, the system needs a way to query the status and safely retry using the same logical operation identity.

This lesson belongs to the **Database and Integrity** chapter of the **VALIDATION_TESTING_TYPE_RELIABILITY_TEST** module. It guides you through analyzing pre-commit, during-commit, and post-commit failure windows; distinguishing transaction outcomes from client acknowledgements; handling ambiguous commits; designing idempotency keys and operation ledgers; reconciling data after restart/failover; and building fault injection to prove no business effects are lost or duplicated. The goal is for the application to determine outcomes, retry, and recover faithfully according to the transaction contract.

## 1. Three Failure Windows Around Commit

The lifecycle of a write operation can be divided into three critical regions:

1. **Pre-commit failure:** the transaction has not been committed. If the database confirms a rollback or the transaction has not been accepted for commit, changes in the transaction do not become committed state.
2. **Post-commit failure:** the database has committed according to configured durability semantics, but the client or subsequent step may not have received the result.
3. **Ambiguous commit response:** the client does not know whether the server committed, rolled back, or is still processing. This is an ambiguous state requiring lookup or reconciliation.

~~~text
Client                         Database
  |                                |
  | BEGIN                          |
  |------------------------------->|
  | UPDATE / INSERT                |
  |------------------------------->|
  |                                |
  |     [Failure before COMMIT]    |
  |                                |
  | COMMIT                         |
  |------------------------------->|
  |                                |
  |      Commit decision / WAL     |
  |                                |
  |<-------------------------------|
  | COMMIT response                |
  |                                |
  | [Failure after commit]         |
  | response may be lost           |
~~~

The diagram illustrates conceptual points. Details of the commit point, write-ahead log, replication acknowledgement, and durability depend on the actual database, transaction mode, and configuration.

### Do Not Conflate the Three States

- Transaction rolled back: changes in the transaction were not committed.
- Transaction committed: the database accepted the commit according to its semantics.
- Client outcome unknown: the client lacks sufficient evidence to know the final state.

Outcome unknown is a state of client knowledge, not a new transaction state that the database necessarily stores. The application must handle it explicitly.

## 2. Transaction Lifecycle and Commit Point

A transaction typically goes through these stages:
- Connection/session is established.
- Transaction begins.
- Read/write statements are executed.
- Constraints, locks, and validations are checked.
- Client sends the commit command.
- Database decides to commit or roll back.
- Changes are written according to the durability policy.
- Database sends an acknowledgement.
- Client updates operation state and returns the result to the caller.

The commit point is the point at which the database considers the transaction committed under its transaction semantics. Not all databases have the same representation or durability configuration. Some systems may confirm commit after the log is flushed locally; synchronous replication configurations may require additional acknowledgements from replicas; asynchronous replication configurations may have a data-loss window during failover.

### Precisely Define the Contract

- When does the database return COMMIT success?
- Does success mean the log has been flushed to storage or only buffered?
- Are replica acknowledgements required?
- Can failover promote a replica missing recently acknowledged commits?
- How does the client driver handle connection loss during commit?
- Are transaction timeouts enforced at the client, server, or both?
- Can a commit response be re-sent or processed repeatedly?
- Are reads after commit routed to stale replicas?

Do not infer durability from the name of a commit function alone. Read the semantics of the database and configuration in use, then test them with corresponding failure scenarios.

## 3. Pre-Commit Failures

Pre-commit failures occur when the transaction has not been confirmed committed. Examples:
- Validation fails.
- Unique constraint or foreign key constraint is violated.
- Deadlock causes the database to abort a transaction.
- Application process crashes before sending COMMIT.
- Connection closes before the server receives the commit command.
- Database rejects the transaction due to a serialization conflict.
- Storage or database process fails before the commit decision.

If the database confirms a rollback, the client can treat it as an unsuccessful transaction. However, the client must still distinguish errors guaranteed to be rollbacks from connection errors where it is unknown whether the server received the commit command.

### Signs of Pre-Commit Failure

- The database returns a specific transaction error and confirms the transaction was rolled back.
- Transaction logs/diagnostics show the transaction was aborted.
- The client receives a validation error before sending commit.
- Connection is lost before the commit command is sent, and the protocol/driver allows confirming this.

If the client only knows the socket closed after starting to send COMMIT, do not automatically conclude this is a pre-commit failure. The command may have already reached the server.

### Expected Behavior

- No partial business updates are visible as committed.
- No external non-database side effects are executed before the transaction has a clear outcome, unless compensation mechanisms exist.
- The operation is marked failed/retryable according to error classification.
- Retries use the same logical operation identity if it is the same request.
- Constraints and invariants remain valid after rollback.
- Connection/transaction resources are released.

## 4. Failures During Commit

The interval from when the client sends COMMIT until it receives a response is a high-risk zone. Possible occurrences:
- Client times out while the database is flushing the log.
- Network resets after the database receives COMMIT.
- Database process crashes while writing the commit record.
- Failover occurs while the commit decision is being replicated.
- Client driver loses connection before receiving the result.
- Proxy/load balancer closes the connection while the database continues processing.

Depending on the failure point, the transaction may roll back or commit. Clients usually cannot deduce the outcome solely from exceptions like connection reset or timeout.

### Classification by Evidence

| Client-Side Observation | What Can Be Concluded | What Cannot Be Concluded |
|---|---|---|
| Validation error before COMMIT | Operation failed validation | External side effects may still exist if code called them earlier |
| Database returns serialization/deadlock abort | That transaction was aborted per reported error | Retries may still require idempotency |
| Connection lost before sending COMMIT | Transaction likely was not requested to commit | Need to know if driver/protocol sent a partial request |
| Timeout after sending COMMIT | Outcome is unknown | Cannot conclude rollback |
| Full COMMIT success response received | Database confirmed commit per contract | Durability across failover depends on configuration |
| Server log records commit but client timed out | Transaction committed on server per log | Caller may still not know the result |

A client-side log containing an exception does not replace database-side evidence. Whenever possible, correlation IDs and transaction/operation IDs must link application logs to database audit trails or transaction metadata.

## 5. Post-Commit Failures

Post-commit failures can occur when the database has committed, but a subsequent step has not completed.

Examples:
- Database commits an order; process crashes before returning the HTTP response.
- Database commits and the connection is reset before the client receives COMMIT success.
- Order record committed, but the event has not been published yet.
- Payment result saved, but notification has not been sent.
- Caller times out and resends the request.
- Read request immediately after commit is routed to a replica that has not received the data.

A post-commit failure does not automatically roll back an already committed transaction. The system must resume from the durable state, return the previous result, or complete the remaining steps per workflow.

### Separating Commit from Caller Acknowledgement

There are at least three distinct acknowledgements:
- Database acknowledgement: database reports transaction commit.
- Application acknowledgement: service returns the result to the caller.
- Business completion acknowledgement: the entire workflow reaches its terminal state.

These three milestones can be separated in time. If the database committed but the HTTP response was lost, the caller does not know the outcome; the service must look up the operation to return the same result rather than creating a new one.

## 6. What Is an Ambiguous Commit?

An ambiguous commit is a situation where the client cannot determine whether a transaction committed or rolled back. A typical scenario is:
1. Client sends COMMIT.
2. Database commits successfully.
3. Response is lost.
4. Client times out and receives an exception.
5. Caller does not know whether to retry.

Another scenario is the client timing out while the database has not yet reached a final decision. The outcome may still be processing or eventually roll back. Therefore, ambiguous does not mean committed; nor does it mean rolled back.

### Why Blind Retries Are Dangerous

Suppose the operation is deducting 100 units from a balance:
- The first attempt may have committed.
- The response was lost.
- The client retries as a new transaction.
- The database executes the deduction a second time.

If the first attempt did not commit, a retry may be necessary. If the first attempt did commit, a new retry creates a duplicate effect. The client needs a stable operation identity so the database recognizes both requests as the same logical operation.

### Handling Rules

- Mark the outcome as UNKNOWN/PENDING; do not arbitrarily assign success or failure.
- Look up by operation ID or idempotency key.
- Use an authoritative data source with appropriate consistency.
- If already committed, return the stored result.
- If definitely not committed, allow retry per policy.
- If still indeterminate, keep unresolved and reconcile; do not create a new operation.
- Maintain an audit trail for every lookup and retry.

## 7. Idempotency Keys and the Operation Ledger

An idempotency key is a stable identifier for a logical operation. The caller generates or receives the key before the first submission and preserves the same key across retries of the same request.

The operation ledger stores the state and result of operations:
- Operation ID/idempotency key.
- Caller/tenant scope.
- Normalized request fingerprint or payload hash.
- Status: RECEIVED, IN_PROGRESS, COMMITTED, FAILED, or UNKNOWN.
- Business record reference.
- Result returned to the caller.
- Creation/update timestamps.
- Request version/schema.
- Correlation ID.

### Unique Constraints Preventing Duplicates

A unique constraint can be placed on the tenant and idempotency key pair so two concurrent requests do not create two operation records. If the key already exists:
- Compare the request fingerprint.
- If it is the same logical request, return the stored status/result.
- If the same key has a different payload, report a conflict.
- If the operation is IN_PROGRESS, return pending or allow caller polling per contract.
- If the operation is UNKNOWN, run status lookup/reconciliation before retrying effects.

Do not use an idempotency key as a short-lived cache if business effects can be retried or replayed beyond the cache TTL. Retention must cover the retry horizon and reconciliation requirements.

## 8. Placing Idempotency Records and Business Updates in the Same Transaction

If the operation ledger and business data reside in the same database, write them in a single transaction to avoid diverging states.

~~~text
BEGIN

INSERT operation_ledger(tenant, idempotency_key, request_hash, status)
  -- unique constraint protects the key

If key is new:
    perform business update
    save business reference and response
    set status = COMMITTED

If key already exists:
    verify request_hash
    read existing status and response

COMMIT

Return stored result to caller
~~~

If the transaction rolls back, both the business update and the new operation record roll back together. If the transaction commits but the response is lost, a retried request will find the committed ledger record and return the old result.

Pseudocode must be adjusted for the specific database, isolation level, and unique conflict handling. Never allow two workers to both see the key as absent and create two effects.

### Caution with the IN_PROGRESS State

If IN_PROGRESS is written in a separate transaction and the business effect is executed in another transaction, a crash can leave the operation stuck. You need a lease/owner, timeout, recovery policy, and a way to distinguish stale workers. For simple operations within one database, a single atomic transaction may suffice. For long-running workflows, use a durable state machine and step-level idempotency.

## 9. Checking Status Using an Authoritative Source

When a commit response is lost, status lookup must use a source capable of determining the outcome. Reading from an eventually consistent replica may return “not found” even though the primary committed.

### Lookup Sources

- Primary database or a read path with appropriate consistency.
- Operation ledger with unique key.
- Business record containing the operation reference.
- Transaction log/commit metadata if accessible and supported.
- External provider status API for external side effects.
- Audited reconciliation records.

### Avoiding False Conclusions from Read Replicas

If a lookup hits a stale replica:
- It may see the record as absent and retry, creating duplicates.
- It may see an old state like PENDING while the primary is already COMMITTED.
- It may miss the final update of a workflow.

Specify read-after-write consistency or route status lookups to an authoritative source. If still unconfirmed, return UNKNOWN/PENDING and retry the lookup with backoff; do not infer a rollback.

## 10. Retry Policy by Error Type and Outcome

Retries must be based on outcome classification, not exception class alone.

| Situation | Outcome | Behavior |
|---|---|---|
| Validation rejected before commit | Confirmed Failed | Do not retry same payload; fix input |
| Confirmed deadlock/serialization abort | Rolled back | May retry same logical operation with backoff |
| Connection lost before sending COMMIT is confirmed | Possibly uncommitted | Verify per protocol; use same idempotency key |
| Timeout after sending COMMIT | Unknown | Look up first; do not retry blindly |
| Full COMMIT success received | Committed | Return stored result |
| Commit success but API response lost | Committed at service, caller unknown | Caller retries same key; service returns old result |
| Database failover while commit is processing | Possibly unknown | Look up after recovery and reconcile |
| External API timeout after side effect | External unknown | Query provider/idempotency key before retrying |

### Retry Backoff

- Exponential backoff with jitter.
- Bounded retry budget per operation and dependency.
- Overall journey deadline.
- Do not retry validation/permanent errors.
- Do not blindly retry ambiguous side effects.
- Preserve the idempotency key and request identity.
- Record attempt number and outcome of each attempt.

Retrying at multiple layers can multiply request counts. Determine which layer owns retries and the total retry budget across the journey.

## 11. Database Transactions Do Not Cover External Side Effects

A database transaction does not automatically roll back a sent email, a charged payment provider, or a message published to an external broker.

Examples:
1. Service calls the payment provider.
2. Provider charges successfully.
3. Service writes payment reference to the database.
4. Database transaction rolls back.
5. The system has a charge with no corresponding internal record.

Or:
1. Database commits an order.
2. Service crashes before publishing the event.
3. The order exists, but downstream services do not know.

### Transactional Outbox

Write business data and the outbox event in the same transaction:
- Business update.
- Outbox record with a stable event ID.
- Commit.

The publisher sends the event after commit. If publishing succeeds but the process crashes before marking it published, the event may be resent. Consumers need an inbox/deduplication mechanism.

### Saga and Compensation

For multi-service workflows:
- Each step has its own state and operation ID.
- Side effects have idempotency keys.
- Unknown outcomes are looked up.
- Compensation is defined for reversible steps.
- Workflows have states like pending/failed/compensating/compensated/completed.
- Reconciliation handles cases where compensation also times out.

Do not call compensation a database rollback. Compensation is a new business action that can fail and requires retry/reconciliation.

## 12. Durability, WAL, and Failover

Commit success is closely tied to the database's durability semantics. In many engines, a write-ahead log (WAL) or transaction log records changes to recover after a crash. However, the level of guarantee depends on:
- Synchronous/asynchronous log flush.
- Durability settings.
- Replication mode.
- Commit acknowledgement policy.
- Storage guarantees.
- Failover/promotion policy.
- Backup/snapshot consistency.
- Database version and recovery procedure.

### Local Commit vs. Replicated Commit

A database may confirm a transaction after the log is durably saved on the primary, while replicas have not yet received the log. If the primary is lost immediately afterward and a stale replica is promoted, an acknowledged transaction may not appear on the new primary if the replication mode permits data loss.

Therefore, separate:
- Commit acknowledged on the primary.
- Commit replicated to replicas.
- Commit durable under the failure model.
- Commit surviving failover/restore.

Do not assume “COMMIT success” means “survives every kind of disaster.” Document the durability contract by failure domain and replication configuration.

## 13. Isolation Levels and Concurrency Errors Around Commit

The isolation level determines how transactions view other transactions' data and how the database handles conflicts. When retrying after a deadlock or serialization failure, ensure the entire transaction logic is re-run from the beginning per contract, not just the last statement.

Related issues:
- Lost update.
- Write skew.
- Non-repeatable read.
- Phantom read.
- Deadlock.
- Serialization failure.
- Unique constraint race.
- Lock timeout.

### Retrying Transactions Properly

If the database determines a transaction rolled back due to a serialization conflict:
- Roll back the entire transaction.
- Start a new transaction.
- Re-read state.
- Recalculate decisions based on fresh data.
- Write the operation with the same logical identity.
- Commit and handle the acknowledgement.

Do not reuse values read before the rolled-back transaction if they could be stale. Do not retry a single statement when invariants depend on the whole transaction.

## 14. Classifying Operation States After Failure

An operation state machine can use:

~~~text
RECEIVED
   |
   v
IN_PROGRESS
   |
   +------> COMMITTED ------> RESPONSE_DELIVERED
   |
   +------> ROLLED_BACK ----> RETRYABLE / FAILED
   |
   +------> UNKNOWN
                |
                v
          RECONCILING
             /   \
            v     v
       COMMITTED  NOT_COMMITTED
            |         |
            v         v
        RETURN      RETRY SAME
        RESULT      OPERATION KEY
~~~

The UNKNOWN state should not persist indefinitely. Require:
- A reconciliation deadline.
- Status lookup retries.
- An owner/queue for unresolved operations.
- Alerts based on oldest unresolved age.
- A manual handling procedure if the source of truth cannot determine the outcome.
- Audits for every final decision.

If neither commit nor rollback can be proven, do not arbitrarily flip it to FAILED just to close the workflow. Keep it unresolved until evidence or an authoritative handling decision exists.

## 15. Observability and Correlation Around Commit

To investigate commit failures, components must use linkable identities.

### Recommended IDs

- Request ID.
- Journey/Correlation ID.
- Logical Operation ID.
- Idempotency Key.
- Database transaction ID if retrievable.
- Outbox/Event ID.
- External provider reference.
- Retry attempt ID.
- Experiment/Run/Fault ID.

Do not generate a new request ID per retry if you need to identify the same logical operation. You may have a distinct request attempt ID, but you must keep the operation ID stable.

### Log Timeline

Record milestones:
- Request accepted.
- Transaction begin.
- Business update attempted.
- Commit request sent.
- Commit response received or timed out.
- Database transaction outcome if evidenced.
- Operation ledger state.
- HTTP/API response sent.
- Caller retry.
- Status lookup.
- Reconciliation result.

Record both event time and ingestion time if delay analysis is needed. Do not use wall-clock timestamps as an absolute ordering when clock skew exists; prefer sequence/transaction metadata where available.

### Metrics

- Commit latency.
- Commit error/timeout rate.
- Ambiguous outcome count.
- Rollback/deadlock/serialization failure rate.
- Idempotency hit/conflict count.
- Operation UNKNOWN/PENDING count and oldest age.
- Duplicate side effect count.
- Reconciliation success/failure.
- Outbox lag and oldest event age.
- Acknowledged transactions missing after recovery.
- Failover data gap by sequence.

Do not put high-cardinality operation IDs or idempotency keys in metric labels. Use logs/traces or ledger lookups for detailed investigation.

## 16. Fault Injection Matrix Around Commit

Fault injection must target boundaries capable of changing the outcome.

| Scenario | Fault Point | Expected Outcome to Verify |
|---|---|---|
| Crash before BEGIN | Before transaction | No business effects |
| Crash after BEGIN, before write | Open transaction | Proper rollback/cleanup |
| Crash after write, before COMMIT | Before commit request | No partial committed state |
| Constraint failure | Within transaction | Clear rollback, invariants preserved |
| Deadlock | During lock conflict | Transaction aborted and safely retried |
| Connection loss before COMMIT | Before sending commit | Outcome classified by evidence |
| Connection loss right after sending COMMIT | Commit processing | Client marks UNKNOWN, does not retry blindly |
| Database crash before commit record | During commit | Recovery yields deterministic state per database semantics |
| Database crash after durable commit, before response | Post-commit | Operation exists; retry returns old result |
| Response packet dropped | After commit acknowledgement on server | Client outcome unknown; lookup finds commit |
| App crash after COMMIT, before HTTP response | Post-commit | Caller retry with same key creates no new effect |
| Failover during commit | Primary switch | Reconcile acknowledged and unresolved operations |
| Read replica lag | Status lookup | Do not conclude not found from a stale replica |
| Concurrent retries | Multiple requests with same key | Unique key/transaction prevents duplicates |
| External provider timeout | After external DB side effect | Provider lookup and idempotency prevent double charge |
| Outbox publish then crash | After publish, before mark | Redelivery deduplicated by consumer |
| Restore from backup | Post-recovery | Operation ledger and business data are consistent |

### Sample Test Case: Commit Succeeds but Response Is Lost

**ID:** DB-COMMIT-AMBIGUOUS-01

**Objective:** prove the client does not create duplicate business effects when the database commits successfully but the acknowledgement fails to reach the client.

**Preconditions:**
- Stable operation ID/idempotency key exists.
- Operation ledger and business update are within the same transaction.
- Capability to drop responses after commit.
- Status lookup reads from an authoritative source.
- Queries exist for business records and side effects.
- Log correlation links request, transaction, and operation.

**Execution:**
1. Client sends an operation with idempotency key K.
2. Service begins a transaction.
3. Service writes the operation ledger and business update.
4. Database commits successfully.
5. Fault controller drops the COMMIT response or HTTP response.
6. Client observes a timeout and marks the outcome UNKNOWN.
7. Client retries the same operation with key K.
8. Service looks up the operation ledger.
9. Service verifies the request fingerprint matches.
10. Service returns the stored result without re-running the business update.
11. Reconcile business effect count, ledger records, and transaction IDs.

**Pass Criteria:**
- Exactly one business effect exists for logical operation K.
- Operation ledger and business update coexist after commit.
- Retries with the same key return the same result.
- No new request with a different key is automatically created for the same logical intent.
- UNKNOWN is resolved using evidence.
- Logs show the commit response was lost and the retry was deduplicated.

## 17. Pass/Fail Criteria

| Category | Pass Condition | Fail Condition |
|---|---|---|
| Pre-commit failure | Transaction rolls back leaving no partial business state | Partial data treated as committed |
| Post-commit failure | Commit is durable per contract and lookupable | Acknowledged result disappears outside failure model |
| Ambiguous commit | UNKNOWN is looked up/reconciled before retrying effect | Timeout treated as rollback by default |
| Idempotency | Retries with same key create no duplicates | One logical operation creates multiple effects |
| Operation ledger | Ledger and business state are consistent | Ledger reports committed while business update is missing |
| Status lookup | Uses an authoritative source | Stale replica causes false conclusions |
| External side effect | Has provider lookup/idempotency/compensation | Duplicate or untraceable side effects |
| Durability | Commits survive failure scenarios in contract | Failover loses committed data beyond RPO |
| Observability | Full timeline and operation identity | Cannot distinguish commit, response, and retry |
| Recovery | Unresolved operations handled within deadline | UNKNOWN persists indefinitely or is mislabeled |

A test can pass even if the client receives a timeout, provided the system safely preserves UNKNOWN, recovers the result, and creates no duplicates. A test fails if the API returns success without durable data, or if a retry creates a second side effect.

## 18. Common Pitfalls

**Treating timeouts as rollbacks.** The database may have committed. Mark UNKNOWN and look it up.

**Treating timeouts as success.** Callers may receive unpersisted results. Confirm only per commit contract.

**Retrying with a new operation ID.** The system treats it as a different transaction and creates duplicates. Keep the same idempotency key.

**Placing idempotency records outside the transaction.** Markers and business updates can diverge on crash. Combine them in the transaction when sharing a datastore.

**Looking up from a stale replica.** Existing commits may be missed. Use a source with appropriate consistency.

**Logging exceptions only on the client.** Cannot know if the server committed. Correlate with transaction/database evidence.

**Assuming commit success survives every failover.** Durability depends on replication and storage semantics. Test the exact failure model.

**Calling external APIs inside a transaction expecting rollback to undo side effects.** Database rollback does not revert external providers. Use saga/idempotency/reconciliation.

**Retrying a single statement after a serialization failure.** May use stale state. Retry the entire transaction and re-read.

**Marking UNKNOWN as FAILED after a long timeout.** The operation may have committed. Require reconciliation and audit.

**Deleting the operation ledger too early.** Late retries/replays can recreate effects. Retain according to retry horizon and business requirements.

**Not testing response loss after commit.** This window frequently causes duplicates when callers retry. Inject faults right after commit.

## 19. Design and Testing Checklist

### Transaction Contract

- [ ] Commit point and durability semantics are explicitly documented.
- [ ] Failure model covers process, network, database, and failover.
- [ ] Pre-commit, during-commit, and post-commit failures are distinguished.
- [ ] Database acknowledgement and caller acknowledgement are measured separately.
- [ ] Read-after-write/status lookup has appropriate consistency.
- [ ] Transaction isolation and retryable errors are defined.

### Idempotency and Recovery

- [ ] Logical operations have stable IDs.
- [ ] Request fingerprint detects key reuse with different payloads.
- [ ] Operation ledger has a unique constraint per scope.
- [ ] Ledger and business updates share a transaction where possible.
- [ ] UNKNOWN/PENDING have a reconciliation policy and deadline.
- [ ] Retries use the same idempotency key.
- [ ] External side effects have idempotency/status lookup/compensation.
- [ ] Outbox/inbox protect publishing and consumption.
- [ ] Retention covers retry, replay, and audit horizons.

### Fault Injection and Evidence

- [ ] Crashes before write and before commit.
- [ ] Connection loss immediately after sending COMMIT.
- [ ] Database crashes before/after durable commit.
- [ ] Lost commit responses and HTTP responses.
- [ ] Failover occurring while transactions are in flight.
- [ ] Concurrent retries with the same idempotency key.
- [ ] Replica lag and status lookups tested.
- [ ] External provider timeouts after side effects tested.
- [ ] Transaction/operation IDs link logs, ledger, and business records.
- [ ] Missing, duplicate, committed, rolled back, and unresolved states reconciled.
- [ ] RPO/durability verified against the committed failure model.

Pre-commit failures, post-commit failures, and ambiguous commit responses are three distinct situations, even though the caller may sometimes see only a timeout or connection reset. When transaction outcomes are classified with evidence, logical operations maintain stable identities, idempotency records are protected alongside business updates, status lookups use authoritative sources, and unresolved operations are reconciled, the system can retry safely without turning communication errors into data loss or duplication.
