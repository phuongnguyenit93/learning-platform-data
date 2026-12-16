# Crashing Before, During, or After Persisting State

A process can stop at any moment: before starting a write, mid-way through updating multiple pieces of data, immediately after saving successfully, or after saving but before sending a response to the caller. These timings produce very different outcomes. In some cases, the operation has not occurred; in some cases, data is only partially written; in other cases, data is durable, but the client does not know and retries the request.

Reliability testing must verify that the system preserves data invariants across every crash window. What must be proven is which states are allowed to exist after the process restarts, which operations must be resumed or retried, and how to prevent losing or duplicating business effects. A process restarting successfully is not enough to conclude that the data is correct.

## 1. A Write Operation Has Multiple Critical Boundaries

Consider an operation that updates order status. The client sends a payment confirmation command; the application validates conditions, updates the database, writes an event to a queue, and returns the result to the client. The overall flow has multiple milestones:

1. The application receives the request.
2. Validates permissions, current state, and business conditions.
3. Starts a transaction or prepares write data.
4. Writes data into memory, buffers, or transaction logs.
5. Commits the transaction or confirms that data is saved per durability guarantees.
6. Writes a checkpoint or emits an event to the next component.
7. Sends the response back to the client.

A crash at each milestone can leave a different state behind. Therefore, test scenarios must clearly identify where the operation begins, where the commit point is, when data is considered durable, and when the caller is notified of success.

Not every system follows the same step order. One application may write to the database first and then emit a message; another uses a transactional outbox; an event-sourced system may treat the event log as the primary source of truth. Describe the actual write path of the architecture under test before choosing crash injection points.

## 2. Three Fundamental Crash Windows

### 2.1. Crash Before Persisting State

In this window, the process has received or prepared to handle the request but has not persisted the business change. After the process stops, durable state may still be the old state.

For example, an order is in `PENDING` state. The application receives a payment confirmation request, validates it, and crashes before the transaction commits. Upon restart, the order must still be `PENDING`; the system must not display it as paid without commit evidence.

Testing questions:

- Can a request that was received but not committed be safely retried by the client?
- Did the system persist an intermediate state that leaves the order stuck?
- Was a message or job marked complete before the business change was saved?
- After restart, is the task re-queued or reprocessed via the appropriate mechanism?
- Could retries run concurrently on two instances and create two side effects?

The expected result is typically that an uncommitted operation creates no partial business change. However, if the application executes an external step outside the database—such as calling a payment gateway, sending an email, or publishing a message before commit—that side effect must be tested separately. Database rollback cannot automatically undo a transaction that already occurred in an external system.

### 2.2. Crash During Persisting State

This is the highest-risk window when an operation involves multiple writes or multiple storage components. The process may stop after writing part of the data but before completing the full change.

For example, a money transfer operation includes:

- Deduct 100,000 VND from account A.
- Add 100,000 VND to account B.
- Record transaction history.
- Update transaction status to COMPLETED.

If these steps are not inside the same atomic transaction, a crash after deducting from A can leave account A reduced while account B has not increased. If updating status to COMPLETED happens too early, the system may report the transaction complete despite incomplete data.

Risks to distinguish:

- **Partial write:** only some fields or records are updated.
- **Torn write:** a write unit is split and only part reaches storage, depending on the system and device assumptions.
- **Write reordering:** the write order observed after failure differs from the order issued by the program, if storage or cache layers do not guarantee the ordering assumed by the application.
- **Uncommitted transaction:** changes are not confirmed and require rollback or recovery per database mechanisms.
- **Dual-write inconsistency:** the database updated but the message was not emitted, or the message was emitted but the database did not commit.
- **Checkpoint mismatch:** the process marks processing up to position N even though corresponding data has not been durably saved.

If changes belong to the same business unit, there should be a transaction boundary or a clear coordination protocol. After a crash, the system must recover to a state satisfying invariants: for example, total balance is conserved, a transaction is not recorded as completed twice, and every emitted message has a corresponding business state.

### 2.3. Crash After Persisting State but Before Confirmation

In this window, data may have committed successfully, but the process stops before sending the response or acknowledgment. The client only observes a timeout or closed connection, so it does not know whether the operation succeeded.

This is a common situation leading to duplicate retries. The client resends the same command; if the server treats it as a new transaction, the system may charge twice, create a second order, or emit the same event multiple times.

Example:

1. Client sends an order creation request with request key K.
2. Server saves the order and commits successfully.
3. Server crashes before returning the HTTP response.
4. Client times out and resends request K.
5. Server must recognize that K was already processed and return the stored result instead of creating a new order.

To handle this, systems typically need an idempotency key or unique business key, store the operation's result within the same transaction, and clearly define behavior when receiving duplicate requests. For message brokers, examine acknowledgments, redelivery, consumer offsets, and idempotent consumers. Never assume messages are delivered strictly once.

## 3. Distinguishing Memory Writes, Commits, and Durable Data

A write call returning success at one layer does not necessarily mean data is durable against all failure types. Understand the confirmation boundary of each component.

| Boundary | Meaning | What to Verify |
|---|---|---|
| Assigning value in memory | Process state changed | Does a process crash lose unsaved changes? |
| Writing to application or OS buffer | Data moved into a buffer | Does a process or machine failure lose the buffer? |
| Database reports commit | Transaction met commit conditions per DB config | Do durability guarantees match replication and flush settings? |
| Storage acknowledges write | Storage layer confirmed the operation | Does confirmation include required durable flush? |
| Replica acknowledges | One or more replicas received data | Can quorum, consistency, and failover policies lose an acknowledged commit? |
| Client receives acknowledgment | Caller knows the result | If the response is lost after commit, is retry safe? |

The semantics of APIs such as `flush` or `fsync` depend on the OS, filesystem, device, and configuration. Database transactions also have multiple durability and replication modes. Therefore, do not rely solely on function names or HTTP 200 to conclude data survives power loss or node loss. Identify the actual storage guarantees of the system and test the failure modes within that guarantee scope.

For state files updated by writing a temporary file and renaming it, the rename operation may provide filename atomicity under certain filesystem conditions, but atomicity does not automatically imply that file data and metadata are durable across power loss. Check flush rules for the file, parent directory, and specific filesystem. Do not generalize one environment's behavior to all OSes or devices.

## 4. Defining Invariants Before Injecting a Crash

A crash scenario can only be evaluated pass/fail with clear data criteria. Write invariants in a form that can be verified automatically.

Examples:

- Each business key has at most one active order.
- A payment operation can only be recorded as successful once.
- Total amount in a transfer transaction is conserved.
- `COMPLETED` status exists only when all mandatory data has committed.
- Checkpoints never advance past the last durably processed record.
- Every emitted message can be linked to a valid business change.
- A retried request with the same idempotency key returns the same business result.
- After recovery, data is within the defined RPO limit and the service meets RTO criteria again.

Separate two types of criteria:

1. **Safety:** what must never happen, such as losing money, writing duplicates, or skipping states.
2. **Liveness:** what must eventually happen, such as incomplete requests being retried, backlogs being processed, and the service returning to serve.

A system can preserve safety by refusing to process any further requests, but that fails liveness. Conversely, reprocessing quickly while creating duplicate records fails safety. Reliability testing must verify both.

## 5. Building a Crash Point Matrix

Instead of only killing processes randomly, identify meaningful points along the write path. For each point, document the pre-crash state, possible durable states, expected post-recovery outcome, and verification checks.

| Crash Point | Possible Remaining State | Expected Outcome |
|---|---|---|
| Before starting transaction | Old data | Request can be retried; no partial changes |
| After reading data, before writing | Old data | No side effects generated |
| After one write, before commit | Incomplete transaction | Rollback or recovery per transaction; no half-baked state exposed |
| While writing multiple files/records | Part of the data may have reached storage | Recovers to valid state or completes per designed protocol |
| After commit, before checkpoint | Business data committed, old offset/checkpoint | Can reprocess without duplicating effects |
| After commit, before emitting message | Database updated, message not emitted | Outbox or equivalent mechanism can replay emission |
| After emitting message, before acknowledgment | Consumer or broker may redeliver | Consumer handles idempotently without duplicating effects |
| After commit, before response | Data saved, client unaware | Retry returns stored result using idempotency key |
| After response | Client received result | State remains durable per contract across restart or failover |

Adapt the matrix to the architecture. If the application uses a single database transaction, some points inside the transaction may be protected by the database. If writing to both a database and a broker, test the windows between the two systems. If state resides in files, test write ordering, flush, rename, and recovery.

## 6. Designing Fault Injection for Crash Testing

### 6.1. Creating Controlled Stop Points

To test each window, you can add test hooks in the test environment or use fault injection mechanisms at process boundaries. For example, the application emits a test-only signal after:

- Receiving the request but before starting the transaction.
- Writing the first record but before committing.
- Committing successfully but before emitting the message.
- Emitting the message but before writing the checkpoint.
- Finishing the commit but before sending the response.

Test hooks should exist only in test builds or test configurations, be explicitly triggered by request ID, and auto-disable after use. Never leave crash-triggering endpoints callable in production. When hooks cannot be added, control the process via a supervisor or test harness, but prove that the stop timing genuinely coincides with the target window.

### 6.2. Distinguishing Failure Types

Not every process termination method tests the same assumption:

- **Graceful shutdown:** the application gets a chance to receive a signal, stop accepting new work, finish or cancel in-flight work, and flush data as designed.
- **Forced process termination:** the process is stopped immediately without running cleanup handlers.
- **Process crash:** the process fails or the runtime aborts unexpectedly.
- **Container/node restart:** the runtime environment is replaced or the node loses serving capability.
- **Power loss/storage failure:** tests durability at the machine and storage layers, with a different scope than killing a single process.

SIGTERM generally allows a process to perform shutdown handling if the application catches and handles the signal. SIGKILL gives the process no opportunity to run cleanup. However, killing a process does not fully simulate power loss or storage device failure: the machine's kernel and caches may still continue operating. Reports must name the exact fault injected.

### 6.3. Procedure for Each Crash Point

1. Create known initial data and record business keys.
2. Send the write operation with a fixed request ID or idempotency key.
3. Trigger the test hook at the selected crash point.
4. Confirm the process actually stopped and record the timestamp and exit reason.
5. Restart according to normal operational procedures.
6. Wait for recovery, replay, or reconciliation to complete per defined criteria.
7. Read state from the authoritative data source.
8. Resend the request if the scenario calls for retry; verify no duplicate side effects.
9. Check messages, checkpoints, logs, and related records.
10. Record results against safety/liveness invariants.

Run each point multiple times with equivalent data and conditions. One successful run does not prove every interleaving is safe. Add trials with concurrent load, multiple requests, retries, and dependency state changes if those are realistic risks.

## 7. Recovery: Rollback, Replay, Checkpoints, and Idempotency

### 7.1. Transactions and Write-Ahead Logs

Databases may use a write-ahead log (WAL) or similar mechanism to recover transactions after a crash. The general idea is to write required recovery information before considering the corresponding changes committed. After restart, the database can redo committed changes and undo or ignore uncommitted transactions according to engine rules.

Testing must verify:

- Uncommitted transactions leave no half-completed business state.
- Committed transactions are retained according to the durability contract.
- Recovery completes before the application accepts traffic needing to read/write that data.
- No records or indexes are skewed after recovery.
- Logs are replayed in order and checkpoints do not skip unprocessed sections.

Details of WAL, redo/undo, and checkpointing vary by database. Rely on the documentation and configuration of the engine in use; do not assume every database follows the exact same procedure.

### 7.2. Idempotency for Requests and Consumers

Idempotency ensures that the same command sent multiple times produces only one business effect. A common implementation stores the idempotency key, processing status, and result in the same transaction as the business data.

Simple flow:

1. Client sends request with key K.
2. Server looks up K in the idempotency table.
3. If K is already completed, return the stored result.
4. If K does not exist, create an in-progress record and perform business changes inside a transaction.
5. Store the final result and commit.
6. If the client retries after timeout, the server returns the result for K.

Define key retention duration, uniqueness scope, and how two concurrent requests with the same key are handled. If keys expire too early, late retries may create new effects. If the key is not committed alongside business changes, a crash window that causes duplicates remains.

### 7.3. Transactional Outbox and Inbox

Dual-writing between a database and a message broker easily creates mismatched states. A transactional outbox writes business changes and the event record to emit within the same database transaction. A publisher reads the outbox and sends messages afterward. If the publisher crashes after sending but before marking as sent, the message may be sent again; consumers still need to be idempotent or use an inbox/deduplication mechanism.

Test these windows:

- Crash before the outbox-writing transaction commits: no business changes and no event.
- Crash after commit but before the publisher sends: outbox remains and the event is sent after recovery.
- Crash after the broker receives the event but before the publisher marks completion: event may be re-sent, consumer does not duplicate effects.
- Consumer crash after writing data but before acknowledgment: message is redelivered, consumer recognizes it as already processed.

Outbox reduces the risk of losing events between database and broker, but it does not automatically guarantee end-to-end exactly-once delivery across the system. Test deduplication and idempotency at every boundary.

### 7.4. Checkpoints and Replay

For streams or batches, a checkpoint indicates the completed processing position. If the checkpoint is written before the data, a crash can cause the system to skip unsaved records. If data is written before the checkpoint, a crash can cause records to be reprocessed. The second case is usually safer when tasks are idempotent.

Define the commit order of data and checkpoints, checkpoint scope, replay behavior, and duplicate handling rules. After a crash, verify there is no gap between the confirmed position and actual data.

## 8. Example: Crash During Order Confirmation

Suppose a service receives an order confirmation request with idempotency key K. The database transaction updates the order from PENDING to PAID, writes an internal payment record, and adds an `OrderPaid` event to the outbox. After commit, the publisher sends the event to the broker. The client receives the response when the server completes the synchronous processing steps.

Test points:

| Stop Point | Expected State After Restart | Verification Check |
|---|---|---|
| Before transaction | Order remains PENDING | Resend K; only one confirmation is created |
| Inside transaction, before commit | Transaction rolled back or recovered per engine | No partial PAID state |
| After commit, before response | Order PAID, outbox contains event | Resend K; receives same result, no second payment created |
| After commit, before publish | Order PAID, event still in outbox | Publisher sends event after recovery |
| After publish, before marking outbox sent | Broker may have received event | Consumer deduplicates by event ID |
| Consumer wrote result, before ack | Consumer-side data updated | Redelivery produces no second side effect |

After each trial, reconcile order counts, payment record counts, outbox state, event counts, consumer state, and retry responses. Do not check only the logs of the restarted service.

Suppose the server commits the order as PAID but crashes before responding. The client times out and resends key K. If the server creates a second payment record, the test fails even though the order ultimately remains PAID. A check looking only at order status would miss the bug; reconcile all side effects as well.

## 9. Relation to RTO, RPO, and SLIs/SLOs

Crash tests usually focus on data correctness, but they must also verify recovery time and service quality:

- **RTO:** measured from the agreed interruption milestone until the service genuinely meets serving criteria again. Starting the process or opening a network port is not enough if recovery/replay is still running and requests cannot be handled safely yet.
- **RPO:** identify the latest recoverable data point and compare against operations acknowledged before the failure. Explicitly record which operations were lost, replayed, or had to be reprocessed.
- **SLI:** track request success rate, latency, throughput, errors, and backlog before, during, and after the crash.
- **SLO/error budget:** evaluate failure impact over the defined measurement window; do not extrapolate long-term SLOs from a single successful restart.

For crashes after commit but before response, a request may be considered failed by the client while the data was already saved. Client-side SLIs and database state can therefore diverge. Reports must state both perspectives and the retry handling policy.

## 10. Crash Test Design and Evaluation Checklist

| Group | Question to Verify |
|---|---|
| Write path | Have request receipt, transaction, commit, publish/checkpoint, and acknowledgment steps been described? |
| Durability boundary | Is it known which layer confirms data and which failure types that guarantee covers? |
| Crash points | Have before, during, and after commit; before and after response; and inter-system windows been tested? |
| Safety invariant | Are data loss, duplicate writes, half-baked states, and out-of-order writes checked? |
| Liveness invariant | Do requests, jobs, messages, and backlogs resume processing after recovery? |
| Retry/idempotency | Do retries with the same key return the old result and avoid duplicate side effects? |
| Transaction/recovery | Are uncommitted transactions rolled back and committed transactions preserved per contract? |
| Outbox/inbox | Are events replayed after crash and deduplicated by consumers? |
| Checkpoint/replay | Do checkpoints align with durably processed data? |
| Recovery | Are RTO, RPO, SLIs, and backlog return-to-normal times measured? |
| Evidence | Are request IDs, business keys, event IDs, timestamps, exit reasons, and reconciliation results captured? |
| Fault scope | Are process kills, crashes, node restarts, and power/storage failures distinguished? |

## 11. Single Crash Trial Report Template

**Objective:** [data invariant or recovery behavior to verify].

**Write path:** [steps from request to commit, publish/checkpoint, and response].

**Crash point:** [specific milestone, fault type, trigger method, and confirmation evidence].

**Pre-crash state:** [business keys, transactions, checkpoints, events, and related data].

**Post-recovery state:** [records, messages, checkpoints, retries, and reconciliation results].

**SLI and recovery:** [error rate, latency, backlog, RTO, RPO, and timestamp when criteria were met again].

**Conclusion:** [invariants passed/failed, duplicate or lost side effects, limitations, and scenarios to add].

Conclusions must accurately name the crash point and failure type. "Killing the process after commit" does not prove data survives power loss; "server returned HTTP 200" does not prove the client received the response; "job succeeded" does not prove there are no duplicate records. State accurately what was tested and which data was reconciled.

## 12. Key Takeaways

Crashing before writing typically tests retryability and avoiding unintended changes. Crashing during writing tests atomicity, rollback, recovery, and avoiding partial states. Crashing after writing but before acknowledgment tests idempotency and handling uncertain outcomes on the client side.

For reliability testing, build a crash point matrix aligned with the actual write path, define safety and liveness invariants, inject controlled faults, restart per operational procedures, and reconcile data from authoritative sources. Transactions, WAL, outbox, inbox, checkpoints, and replay are mechanisms that can assist recovery, but they must be tested at their exact boundaries. Only when final data is accurate, side effects are not duplicated, and the service returns to meeting SLIs/SLOs within recovery targets do we have reliable evidence for the tested scenario.
