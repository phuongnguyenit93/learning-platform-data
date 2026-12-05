# Anti-pattern: Holding a Transaction Open Across Network Calls in Spring Batch

A reconciliation job processes millions of transactions with Spring Batch. Inside every chunk, the application updates the database, calls an HTTP API to confirm the transaction, waits for the API response, and only then commits. When the API is healthy, the job looks fine. When the network slows down or the external service degrades, held database connections pile up, locks linger, chunks time out, retries loop, and parallel steps start blocking on each other. Adding threads or workers at that point can make the system worse.

This is the anti-pattern of **holding a transaction across network calls**: opening a local transaction, executing network I/O with latency or uncertain outcome while the transaction stays open, and expecting database commit/rollback to govern actions in an external system.

This lesson belongs to the **Anti-pattern** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, focusing on scaling Spring Batch with multi-threaded steps, parallel steps, partitioning, and distributed processing. Learners will recognize this pattern, measure its impact on throughput/locks/pools, understand retry/restart failure windows, and apply short transactions, outbox, inbox, idempotency, and proper stage separation.

## 1. A Local Transaction Does Not Span the Network

A **database transaction** manages commit/rollback for operations belonging to its own transactional resource. HTTP calls, broker message publishes, or operations on external services have their own lifecycles. Unless they participate in a genuinely supported distributed transaction protocol, a database rollback **cannot undo** side effects that already happened in an external service.

For example:

1. The step begins a transaction on database A.
2. The writer updates the transaction status in database A.
3. The writer calls the HTTP API of payment system B.
4. B processes the request and returns `200 OK`.
5. Database A fails on commit and rolls back.
6. Spring Batch retries the chunk. The call to B executes again, risking double payment.

The reverse scenario also happens: B processed the request, but the response is lost on the network; the client hits a timeout without knowing the real outcome. Retrying "just to be safe" without idempotency can create duplicate records.

| Layer | Can Roll Back With Local DB Transaction? | What Must Be Designed |
|---|---|---|
| SQL using the same `DataSource` and matching `PlatformTransactionManager` | Usually yes | Transaction boundaries, isolation, locks, checkpoints |
| SQL on a different database / transaction manager | Not by default | Coordination or eventual consistency, duplicate prevention |
| HTTP/REST/gRPC to an external system | No | Idempotency keys, timeouts, reconciliation, compensation when needed |
| Publishing/consuming broker messages | Not by default | Outbox/inbox, delivery/ack semantics, correlation |
| Remote worker/partition running on another JVM | No | Worker-local transactions, work identity, checkpoints/restarts |

Key message: **when to open a transaction, when to make network calls, and when to commit must be designed deliberately**. Slapping `@Transactional` onto an entire method does not create atomicity across systems.

## 2. Where Does This Anti-pattern Appear in Spring Batch?

In a chunk-oriented step, each chunk normally executes inside a transaction. If a reader, processor, or writer calls a network service synchronously **inside the chunk's transaction scope**, network wait time stretches that transaction.

```mermaid
sequenceDiagram
    participant B as Spring Batch Step
    participant DB as Database A
    participant API as HTTP API B
    B->>DB: BEGIN transaction
    B->>DB: UPDATE business data
    DB-->>B: Written inside transaction
    B->>API: POST /confirm
    Note over B,API: Waiting on network; transaction A stays open
    API-->>B: 200 OK
    B->>DB: COMMIT
    Note over DB,API: A's commit does not control B's outcome
```

In live systems, connections and locks may remain held depending on SQL order, isolation level, and JDBC implementation. Not every open transaction holds a row lock, yet **a transaction that has already modified rows and then waits on network I/O** is a very frequent source of lock contention.

Common places it appears:

- `ItemProcessor` calls a REST API to enrich each record inside the chunk.
- `ItemWriter` updates the DB and then sends emails, calls a payment API, or publishes messages before commit.
- A listener or callback performs network I/O on the same thread as the chunk's commit/rollback.
- A `Tasklet` wrapped in a transaction holds locks while waiting for another system.
- A remote chunking or remote partitioning manager waits on workers while holding a broad business transaction open.
- A `@Transactional` service method combining DB and HTTP calls is invoked by a Step for multiple items.

**Distinguish two different bugs:** holding a transaction open while waiting on the network causes lock/pool/timeout issues; sending a request before commit creates an **inconsistency window between the DB and external service**. Moving HTTP outside the transaction reduces the first issue, but **does not automatically solve** the second.

## 3. Buggy Code Example: Calling HTTP Directly Inside a Chunk Writer

The example below shows a writer invoked inside the Step's transaction:

```java
import org.springframework.batch.item.Chunk;
import org.springframework.batch.item.ItemWriter;

public class DangerousPaymentWriter implements ItemWriter<Payment> {
    private final PaymentRepository repository;
    private final PaymentGatewayClient gateway;

    public DangerousPaymentWriter(
            PaymentRepository repository, PaymentGatewayClient gateway) {
        this.repository = repository;
        this.gateway = gateway;
    }

    @Override
    public void write(Chunk<? extends Payment> chunk) {
        for (Payment payment : chunk) {
            repository.markProcessing(payment.id());
            // BUG: waits on external API while chunk transaction remains open.
            gateway.capture(payment.id(), payment.amount());
            repository.markCaptured(payment.id());
        }
    }
}
```

Suppose `chunkSize` is 100 and each API call takes 300 ms; HTTP alone can consume roughly **30 seconds per chunk** when executed sequentially. The transaction stays open even longer due to reads, processing, locks, commit, and retries. If the API takes 5 seconds on some items, transaction duration fluctuates wildly.

Resulting problems:

1. **Resource hoarding:** connections, locks, or snapshots stay open longer; other transactions wait.
2. **Large rollbacks:** one item failing near the end of a chunk forces DB work for many items to redo.
3. **Cannot roll back the API:** the gateway already captured funds and keeps that state even when the DB rolls back.
4. **Duplicate retries:** Spring Batch retrying the method/chunk or Kubernetes restarting a Pod can call the gateway again.
5. **Hard to stop/restart:** the Step cannot reach a checkpoint while blocked on HTTP.
6. **Sublinear scaling:** adding threads multiplies both transactions waiting on the API and required connections.

Setting HTTP timeouts is essential, yet **a timeout only caps wait duration; it does not make an HTTP call part of the local DB transaction**.

### Variant With `@Transactional`

```java
@Transactional
public void settle(Payment payment) {
    repository.updateLedger(payment);
    gateway.capture(payment.id(), payment.amount()); // network
    repository.markSettled(payment.id());
}
```

If this annotation is genuinely applied through a Spring proxy with the matching transaction manager, the method suffers from the exact same anti-pattern. Moreover, `@Transactional` may **fail to open a new transaction** on self-invocation within the same bean under standard proxy mode; always confirm real transaction boundaries through logs, traces, and configuration rather than guessing from annotations.

## 4. What Happens When You Add Threads or Partitions?

Suppose the system runs 8 concurrent worker threads. Each chunk only needs **80 ms of database work** yet waits **2 seconds on HTTP** inside the same transaction.

```text
Transaction hold time per chunk (rough example)
= 0.08 s DB + 2.00 s HTTP
= 2.08 s

8 concurrent transactions hold 8 connections across that wait.
Throughput capped by 8 workers and 2.08 s duration
≈ 8 / 2.08 = 3.85 chunks/sec (under simplifying assumptions).
```

Moving HTTP outside the transaction can shrink connection hold time down near the actual SQL duration. That **frees DB capacity**, though final business throughput still depends on HTTP latency, concurrent request limits, and gateway quotas. Never assume separating the transaction automatically makes HTTP faster.

| Unmeasured Change | Possible Consequence |
|---|---|
| Raising `throttle/concurrency` from 8 to 32 | 32 transactions wait on HTTP simultaneously; pool or DB runs out of connections |
| Increasing chunk size | Long transactions, costly rollbacks, sparse checkpoints |
| Scaling remote partitions from 4 to 16 workers | Locks, connections, and API rate limits multiply cluster-wide |
| Retrying inline inside the transaction | Same transaction holds resources across multiple backoffs |
| Increasing DB timeout to silence errors | Locks held longer and Job fails to respond promptly to stop requests |

### Rule for Summing Total Resources

In a multi-threaded Pod, the connection pool is shared across Steps using the same `DataSource`. In remote partitioning, each Pod may have its own connection pool while all connect to a single database.

For example, **8 Pods × 12 connections/pool = 96 configured max connections**, excluding the manager, monitoring, and other apps. Actual usage depends on whether pools open all connections. If the DB only allows 80 connections total, scaling this way can choke the system before throughput improves.

Also check CPU limits, memory, connection quotas, API rate limits, and transaction timeouts; a large `gridSize` or `TaskExecutor` means nothing if downstream becomes the bottleneck.

## 5. Error Windows: Why Retries Can Corrupt Data

Consider two common execution orders.

**Order A — DB first, network second (network still inside transaction):**

```text
BEGIN DB
UPDATE payment=PROCESSING
POST /capture -> remote service ALREADY captured successfully
COMMIT DB -> fails/rolls back
Retry chunk -> POST /capture again
```

**Order B — DB commits first, network second (no outbox):**

```text
BEGIN DB
UPDATE payment=READY
COMMIT DB -> succeeds
JVM crashes BEFORE POST /capture
No durable task records that POST /capture is needed
```

Order A can **send duplicate side effects**; Order B can **drop side effects**. Thus "moving HTTP calls outside the transaction" helps cut DB connection hold time, but when the external operation matters, you need durable work persistence.

These failure windows exist even with Spring Batch retries disabled: network timeouts leave the client unsure whether remote execution succeeded; Kubernetes restarts containers; manager/worker connections drop; message brokers redeliver. In all those cases, **idempotency, checkpoints, and outcome reconciliation** determine correctness far more than retry counts.

## 6. Alternative Design: Short Transactions + Transactional Outbox

When you must update the DB and emit a request to an external system, the **transactional outbox** is a standard pattern:

1. Inside a short transaction, update business data and write an **outbox** record in **the exact same database and real transaction**.
2. Commit the transaction. Spring Batch writes checkpoints aligned with committed work.
3. An independent dispatcher claims outbox events, closes its claim transaction, and then **makes network calls outside any transaction**.
4. Once the external system confirms success, the dispatcher marks the event delivered in another short transaction.
5. On failures or crashes mid-flight, events can be re-sent; the receiving system uses an **idempotency key** so business effects never apply twice.

```mermaid
sequenceDiagram
    participant S as Spring Batch writer
    participant DB as Business DB + Outbox
    participant D as Dispatcher
    participant API as External API
    S->>DB: BEGIN
    S->>DB: Upsert business row
    S->>DB: Insert outbox event
    S->>DB: COMMIT
    D->>DB: Claim event (short transaction)
    DB-->>D: Event ID + payload
    Note over D,API: Do not hold DB transaction during network call
    D->>API: POST with idempotency key = event ID
    API-->>D: Reconcilable result / status
    D->>DB: Mark delivered (short transaction)
```

### Sample Outbox Table Design

PostgreSQL example (simplified for learning):

```sql
CREATE TABLE payment_outbox (
    event_id           VARCHAR(120) PRIMARY KEY,
    payment_id         VARCHAR(80) NOT NULL,
    event_type         VARCHAR(60) NOT NULL,
    payload_json       JSONB NOT NULL,
    status             VARCHAR(20) NOT NULL DEFAULT 'NEW',
    attempt_count      INTEGER NOT NULL DEFAULT 0,
    lease_owner        VARCHAR(100),
    lease_token        VARCHAR(100),
    lease_until        TIMESTAMPTZ,
    created_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    delivered_at       TIMESTAMPTZ
);

CREATE INDEX payment_outbox_ready_idx
    ON payment_outbox (status, lease_until, created_at);
```

Inside the transaction processing a payment, update the business row and insert into the outbox:

```sql
BEGIN;

-- Update business ledger with an appropriate unique key.
UPDATE payment_ledger
SET local_status = 'CAPTURE_REQUESTED'
WHERE payment_id = :payment_id;

INSERT INTO payment_outbox (
    event_id, payment_id, event_type, payload_json, status
)
VALUES (
    :deterministic_event_id,
    :payment_id,
    'CAPTURE_PAYMENT',
    CAST(:payload_json AS jsonb),
    'NEW'
)
ON CONFLICT (event_id) DO NOTHING;

COMMIT;
```

`:payment_id`, `:deterministic_event_id`, and `:payload_json` are SQL client bind parameters, not standalone `psql` syntax. IDs must be derived **from business identity** so replays of the same operation produce the same key on chunk retry while distinct valid operations get distinct keys.

**Critical prerequisite:** the outbox and business data must participate in **the exact same real local transaction**. If Spring Batch metadata/`JobRepository` and the business database sit on two separate `DataSource`s, the writer transaction does not automatically become atomic with checkpoints. Design restarts and idempotency so outputs remain accurate if a checkpoint replays; never claim an outbox makes all three systems (business DB, `JobRepository`, API) globally atomic.

### Example `ItemWriter` Writing Only DB + Outbox

```java
import org.springframework.batch.item.Chunk;
import org.springframework.batch.item.ItemWriter;

public class OutboxPaymentWriter implements ItemWriter<Payment> {
    private final PaymentRepository payments;
    private final OutboxRepository outbox;

    public OutboxPaymentWriter(
            PaymentRepository payments, OutboxRepository outbox) {
        this.payments = payments;
        this.outbox = outbox;
    }

    @Override
    public void write(Chunk<? extends Payment> chunk) {
        for (Payment payment : chunk) {
            payments.upsertCaptureRequested(payment);
            outbox.insertIfAbsent(
                "capture:" + payment.id(),
                payment.id(),
                payment.toCapturePayload()
            );
        }
        // Do not call HTTP or wait on a broker here.
        // Both repositories must share the same transaction manager/DB.
    }
}
```

This shows the core writer logic; `Payment` and both repositories are application-defined types, not a standalone runnable program. In a transactional chunk-oriented step, DB writes commit at the framework's chunk boundary. If `upsertCaptureRequested` and `insertIfAbsent` run in separate transactions, the outbox **loses atomicity**.

### Dispatcher: Durable Claim, Send Outside Transactions

A minimal dispatcher can work as follows:

```java
public void dispatchOne() {
    // Short transaction: claim with lease/token to prevent duplicate worker pickup.
    ClaimedEvent event = transactionTemplate.execute(tx ->
        outbox.claimOne(workerId, clock.instant().plusSeconds(60))
    );
    if (event == null) {
        return;
    }

    // Do not hold a DB transaction during network I/O.
    remoteGateway.capture(
        event.payload(),
        event.eventId(),      // Idempotency-Key
        Duration.ofSeconds(5)
    );

    // Another short transaction: confirm delivery matching active claim token.
    transactionTemplate.executeWithoutResult(tx ->
        outbox.markDelivered(event.eventId(), event.claimToken())
    );
}
```

This illustrates transaction boundaries, assuming `TransactionTemplate`, `outbox`, `remoteGateway`, `clock`, `workerId`, and related types exist. Production implementations also need:

- **Atomic claiming** with locks/leases—such as updating status + token in one transaction or using PostgreSQL `SELECT ... FOR UPDATE SKIP LOCKED`. Never read `NEW` and send before claiming.
- **Aligned lease duration and timeouts**; if a lease expires before HTTP returns, another worker may resend, making remote idempotency mandatory.
- **Fencing tokens** or checking `lease_token` when marking delivered so a stalled old worker cannot overwrite state owned by a newer worker.
- **Bounded retries and backoff**, separating retryable timeouts/5xx from 4xx business errors, moving anomalous events to an investigation state.
- **Remote status lookup** when the client times out yet the remote operation may have succeeded. Re-sends must keep the same idempotency key.
- **Backlog and event-age observability**, alerting when dispatchers stall or events move to poison/dead-letter states.

A failure after the API succeeds yet before `markDelivered` causes the event to be sent again. That is expected behavior under **at-least-once delivery**; the goal is *business effectively-once* via idempotency and reconciliation, not pretending the network delivers exactly once.

## 7. Matching Variants: Staging, Inbox, and Orchestration

Outbox is not the only structure. Choose based on data flow and business requirements:

| Pattern | When It Fits | Safety Conditions |
|---|---|---|
| **Staging + Separate Step** | Read/transform data first, then a later Step calls external APIs | Persist keys and state durably; restarts neither drop nor duplicate |
| **Outbox + dispatcher** | DB mutates and external events/requests must be emitted | Insert outbox in same DB transaction; idempotent receiver |
| **Consumer inbox/dedup** | Broker may redeliver requests | Persist message ID/outcome inside appropriate transaction |
| **Saga/compensation** | Multiple systems coordinate steps without a shared transaction | Explicit compensation, durable orchestration state |
| **Remote partitioning** | Split data ranges across independent workers | Local worker transactions, stable partition keys, accurate checkpoints |
| **Manual approval/reconciliation** | Irreversible high-risk side effects | Keyed audit trail, bounded automatic retries |

### Two-Stage Staging

Instead of calling HTTP per item during write transactions, Step A writes requests into a staging table with status `PENDING`; Step B or a dispatcher reads staging, calls the API outside transactions, and writes results back in separate short transactions.

This keeps every transaction short and makes pending requests observable. However, if Step B fails after remote execution but before saving the outcome, idempotency or a status-lookup API is still needed to resume accurately.

### Receiver-Side Inbox

When you control the receiving worker, you can record `message_id` alongside business effects in **one local transaction**:

```sql
-- SQL pseudocode: single transaction in the consumer's database
BEGIN;
INSERT INTO processed_message (message_id)
VALUES (:message_id)
ON CONFLICT (message_id) DO NOTHING;
-- Apply business updates ONLY if the insert above actually created a new row.
COMMIT;
```

In real code, inspect the insert row count **within the same transaction** before applying business changes. Using `ON CONFLICT DO NOTHING` while still running updates unconditionally **will not prevent duplicates**. If the consumer must also call another API, that API layer still needs its own idempotency mechanism.

### Are Distributed Transactions / XA a Shortcut?

XA/two-phase commit fits only when **every resource genuinely supports transactional coordination** and the system accepts the added complexity, timeouts, and in-doubt transaction handling. A standard HTTP API does not become an XA participant via `@Transactional`, and many brokers or cloud services do not provide the cross-database atomicity you might expect.

For large distributed batch workloads, short local transactions + durable events + idempotency/compensation are usually preferable to holding distributed locks across nodes. If you do choose XA, plan for testing coordinator crashes, recovery logs, and real throughput limits.

## 8. Retry, Skip, Restart: Preserving Spring Batch Semantics

Spring Batch provides retry/skip/rollback per Step and transaction policy. Those features **do not turn HTTP into a rollback-capable operation**.

### Retrying Inside a Transaction Is a Trap

If an API call fails or times out, retrying inline inside the chunk extends DB connection hold time, lock duration, and the number of ambiguous in-flight remote calls. When retries are required:

- Bound connect, read, and total request deadlines.
- Retry with **backoff and a max attempt cap**, avoiding retry storms against an overloaded API.
- Retry only explicitly recoverable errors; separate business errors from transient operational faults.
- Preserve **the same idempotency key** across attempts of the same operation.
- Use circuit breakers/rate limiters where appropriate, without mistaking them for transactions.
- Prefer retrying in an **external dispatcher outside business transactions**, with durable retry state.

### Skip Does Not Undo Side Effects

If a writer calls the gateway successfully for an item and then hits a DB error, `skip(Exception.class)` lets the Step continue and hides the fact that the remote call already executed. Use skip only per clear business rules with reconciliation. Never treat a `"skipped 1 item"` log as proof that no external effect occurred.

### Restarts Must Account for Checkpoints and Side Effects

`JobRepository`/`ExecutionContext` tells Spring Batch which Steps/chunks committed per framework checkpoints. After a crash, some external operations may have completed even if the checkpoint was not saved. Therefore:

1. Assign stable identifiers to records, partitions, and external operations.
2. Make writer upserts and outbox inserts resilient to chunk replays.
3. Never generate a fresh `run.id` just to bypass `JobExecutionAlreadyRunningException`; a new instance can re-read the entire dataset.
4. For leftover `STARTED` metadata after OOM/SIGKILL, verify no old worker is still alive before recovering; never blindly edit repository tables.
5. Test killing workers right at commit, after commit before ack, during HTTP timeouts, and while sibling partitions keep running.

Outbox shrinks the window of losing external work after DB commit, yet does not remove the need for **reader/writer thread safety** or **stable partition identifiers**.

## 9. Impact Across Scaling Strategies

### Multi-Threaded Step

One JVM can process multiple chunks concurrently. If each chunk holds a transaction across HTTP, active connections and locks grow roughly with active threads. Stateful readers/writers also risk race conditions, inconsistent checkpoints, or reprocessed data.

Adjustments to apply together:

- Estimate aggregate active transactions/connections, timeouts, and API concurrency.
- Ensure `ItemReader`/`ItemWriter` are thread-safe or properly state-scoped.
- Never enlarge the thread pool if the DB pool or API is already saturated.
- Measure transaction time separately from network time, not just total Job duration.

### Parallel Steps

Two different Steps may share the same DB and business tables. If Step A holds locks across HTTP, Step B stalls and the entire Job looks stuck. Decouple dependent steps via staging/outbox or clear update boundaries, and define ordering/transitions in the Job flow.

### Local/Remote Partitioning

Each partition needs its own **work identity**, local transactions, and checkpoints. Increasing partitions increases API/DB request volume; holding network calls inside each partition's transaction can cause cluster-wide lock contention.

In remote partitioning, **the manager cannot roll back a worker's transaction just because a reply was lost on the broker**. The worker may have committed while the manager never received the reply. That requires stable partition identities, idempotent outputs, and explicit confirmation/recovery protocols.

### Remote Chunking

Remote chunking exchanges chunks over a broker; manager and workers have distinct transaction responsibilities. Sending requests, waiting for replies, and committing results can fail at any boundary; **never assume a single DB transaction spans broker, manager, and workers**.

If the broker redelivers because a consumer crashed after commit before ACK, the worker needs idempotency or deduplication. If a reply is lost, the manager must not assume the worker failed to process. Synchronize state using message IDs/correlation, durable outcomes, and reconciliation.

```mermaid
flowchart TD
    A[Manager dispatches work] --> B[Broker or queue]
    B --> C[Worker receives request]
    C --> D[Local transaction: DB and outbox]
    D --> E[COMMIT]
    E --> F[Dispatcher sends HTTP outside transaction]
    F --> G[Remote handles idempotently]
    G --> H[Persist outcome]
    H --> I[Reply / checkpoint / progress]
    C -. duplicate message .-> J[Deduplicate by workId]
    J --> H
```

This diagram shows a **recommended architecture**, not the default internals of every Spring Batch remote chunking flow. ACK/reply/checkpoint ordering must match your exact broker and storage; avoid sending a `COMPLETED` reply before the business operation actually reaches its chosen completion point.

## 10. Diagnosing the Anti-pattern in Production

When a Job slows down or hangs, separate network bottlenecks from DB locks and GC. Collect simultaneously:

| Metric | Suspicious Signal | How to Verify |
|---|---|---|
| Transaction duration p95/p99 | Climbs alongside HTTP latency | Correlate request/step traces with transaction begin/commit times |
| DB connection pool active/pending | Active near max, threads waiting | HikariCP metrics, thread dumps |
| Database lock waits and transaction age | Long-lived open transactions, rising lock blocking | DB activity/lock views, identify blocking owners |
| HTTP latency, timeouts, rate limits | Slow API or rising 429/5xx | Client metrics, correlation IDs, retry counts |
| Chunk duration and commit interval | Sparse checkpoints, stretched chunks | `StepExecution` counters + latency history |
| Broker lag / in-flight / redeliveries | Workers not ACKing, lost replies | Broker console/metrics, DLQ |
| CPU throttling / GC / memory | Threads slow even when API is healthy | Container and JVM GC metrics |
| Duplicate/missing data | Side effects disagree with metadata | Reconcile by business key and operation ID |

For PostgreSQL, a read-only query helps spot old open transactions and blocked sessions:

```sql
SELECT
    pid,
    application_name,
    state,
    wait_event_type,
    wait_event,
    now() - xact_start AS transaction_age,
    pg_blocking_pids(pid) AS blocking_pids,
    left(query, 240) AS sql_sample
FROM pg_stat_activity
WHERE datname = current_database()
  AND xact_start IS NOT NULL
ORDER BY xact_start;
```

Correlate results with logs and traces: a transaction's current SQL does not prove whether a thread is waiting on HTTP. Long-lived `idle in transaction` connections are a major clue; thread dumps and distributed tracing pinpoint where threads are waiting. Never kill production DB backends solely based on transaction age, as you might roll back valid work.

### Verifying With Distributed Tracing

Attach correlation keys such as `jobExecutionId`, `stepExecutionId`, `partitionKey`, and `chunkId`/business key where appropriate. Observe the sequence:

```text
transaction.begin  t = 00:00:00.000
db.update          t = 00:00:00.015
http.request       t = 00:00:00.040
http.response      t = 00:00:05.040
transaction.commit t = 00:00:05.060
```

If transaction duration tracks HTTP latency closely, network I/O is likely inside the boundary. After refactoring, the desired trace looks like:

```text
transaction.begin  t = 00:00:00.000
db.update+outbox   t = 00:00:00.020
transaction.commit t = 00:00:00.045
dispatcher.claim   t = 00:00:00.080  (short transaction)
http.request       t = 00:00:00.100  (no DB transaction open)
http.response      t = 00:00:05.100
dispatcher.mark    t = 00:00:05.130  (short transaction)
```

Timestamps are **illustrative**. Watch security when tracing: never put passwords, tokens, payment card payloads, or sensitive PII into spans.

## 11. Real-World Scenario: 10 Million Records and a Reconciliation API

A nightly system processes 10 million items across 8 workers, each using a pool capped at 12 connections. Chunk size is 200. Legacy code updates 200 ledger rows and then calls a reconciliation API per item before committing. Normally the API takes 100 ms, but at peak hours it degrades to 1 second/item.

**Symptoms:** When the API slows down, a single chunk can wait roughly 200 seconds on sequential HTTP alone. All 8 workers hold open transactions and locks. The job crawls, pool pending climbs, `STOPPING` Steps hang waiting for chunks to finish, and retries add extra API pressure. Scaling workers to 16 piles more load onto the DB and API without fixing the root cause.

**Redesign:**

1. The Step reads and normalizes items; in a local transaction, the writer persists the ledger along with an outbox event carrying a stable `event_id` for each reconciliation request.
2. Commit the chunk. Step status reflects **durable preparation of reconciliation requests**, not external API completion yet.
3. An independent dispatcher claims outbox rows in small batches and sends API calls under bounded concurrency and rate limits, holding zero DB transactions across network I/O.
4. The API supports an idempotency key; on timeout, the dispatcher queries status by key if supported or retries with the same key.
5. The dispatcher records results, routes unrecoverable events needing intervention to a dead-letter state, and emits backlog metrics.
6. Job orchestration determines when data is **actually reconciled** (e.g., a downstream Step verifies every request reached terminal status) rather than treating outbox preparation as business `COMPLETED`.

With 10 million outbox events, you do not load them all into RAM. The dispatcher pages/claims sequentially using proper indexes, monitors backlog/retention/cleanup, and ensures consumer scaling never exceeds the API rate limit. Size capacity from measured dispatcher and downstream throughput—not idle Batch manager CPU.

### Evaluating Two Separate Goals

| Goal | Before Refactor | After Refactor |
|---|---|---|
| Short DB transactions | Fails because of HTTP waits | Achieved by writing only ledger/outbox |
| Faster external API | Not automatic | Not automatic; needs right concurrency/rate limits |
| Zero lost requests after DB commit | Risky under naive network ordering | Outbox persisted in same DB transaction |
| Zero duplicate side effects on replay | Not guaranteed | Achievable per business semantics with idempotent API |
| Safe restarts | Hard as checkpoints and HTTP diverge | Easier to reconcile via durable IDs and state |
| Job status reflects true completion | Easily misunderstood | Must distinguish `prepared` vs. `delivered` clearly |

## 12. How to Test and Prove the Anti-pattern Is Gone

A benchmark merely saying "the Job ran faster" is insufficient; test correctness and durability across failure points:

1. **Slow network:** simulate API latencies of 50 ms, 500 ms, and 5 seconds; measure transaction age, pool pending, and throughput.
2. **Timeout with unknown outcome:** API succeeds while response is deliberately dropped. Dispatcher must retry or query by the same operation ID without creating a second side effect.
3. **Crash after DB commit, before dispatch:** restart and confirm outbox events remain and get delivered.
4. **Crash after remote success, before `markDelivered`:** event is re-sent; remote deduplication/idempotency produces a single business outcome.
5. **Two competing dispatchers:** both try claiming events; claim tokens/leases must prevent double delivery, verified via business keys.
6. **Chunk retry / partition restart:** replay chunks at arbitrary positions; business rows and outbox entries must not duplicate.
7. **Scale 1 → 4 → 8 → 16 workers:** observe real TPS, DB connections, lock waits, retries, API 429/5xx, and backlog.
8. **Graceful shutdown:** stop workers/dispatchers mid-network-wait; no overly long transactions remain open and unfinished work resumes cleanly.

**Sample PASS Criteria:**

| Check | Target |
|---|---|
| Transaction age p99 | Close to SQL time; does not grow linearly with HTTP latency |
| DB connection pool | Never saturated by threads waiting on external APIs |
| Business outcomes | Exactly one logical effect per valid operation ID |
| Outbox backlog | Drains after crash/restart; alerts fire on aging threshold |
| Worker/partition restarts | No missing or logically duplicated business processing |
| Timeouts/retries | Bounded, with backoff and full reconciliation trail |
| Auditability | Traceable across Job/Step/partition/event/remote operation ID |

Never claim "exactly-once" from a zero-error test sending one request. Tests must include **remote success with lost confirmation**, because that is where real idempotency is proven.

## 13. Pre-Production Code Review Checklist

1. Identify every HTTP/gRPC/JMS/Kafka call or secondary database touched inside readers, processors, writers, listeners, and `Tasklet`s.
2. Trace where transactions begin and commit; measure actual open duration rather than assuming from `@Transactional`.
3. Never perform unbounded network waits while holding a business transaction or DB lock.
4. Decouple critical external side effects using a durable outbox/staging table or an explicit stateful workflow.
5. With an outbox, verify business writes and event inserts genuinely share the same local transaction.
6. Assign unique IDs to operations, events, and work partitions, enforcing deduplication at the receiver or business target.
7. Configure timeouts, retry/backoff, rate limits, and circuit breakers matching downstream characteristics.
8. Size chunk size, thread pools, connection pools, and Pod counts from measurements; check aggregate DB/API load.
9. Test crashes before/after DB commit, after remote success, before broker ack, and around checkpoints.
10. Confirm `JobRepository`, `StepExecution`, and `ExecutionContext` recover cleanly while preserving `JobInstance` identity on restart.
11. Separate **request prepared** from **external action completed** in metrics, dashboards, and SLAs.
12. Maintain an investigation runbook for stuck outbox backlogs, stalled partitions, or unknown remote outcomes.

**Conclusion:** Keeping a database transaction open across network I/O inflates connection/lock hold times, reduces throughput, and amplifies failures as Spring Batch scales concurrently. Switching to **short local transactions + durable work handoff + idempotency/reconciliation** separates data bottlenecks from network bottlenecks while preserving Job restartability across container, broker, or external service failures.
