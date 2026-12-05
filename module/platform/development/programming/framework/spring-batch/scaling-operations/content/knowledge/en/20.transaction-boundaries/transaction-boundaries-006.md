# Never Hold a Transaction Across a Network Call in Spring Batch

A Spring Batch job reads orders from PostgreSQL, makes an HTTP call to fetch shipping rates, and writes the results. In testing, each HTTP call took about 150 ms and the job seemed fine. When deployed with eight worker threads, the partner service started responding slowly at p99, the connection pool continuously queued waiting requests, chunks rolled back, and batch runtime surged. Notably, the database used little CPU, yet JDBC connections and row locks could still remain held while the application **waited on a system over the network**.

This lesson **“Never Hold a Transaction Across a Network Call”** belongs to the **Transaction boundary** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The module focuses on scaling Spring Batch for large data workloads using multi-threaded steps, parallel steps, partitioning, and distributed processing models while measuring bottlenecks, ensuring thread safety, handling retries/restarts, and operating within real resource limits.

Key principle to remember: **keep database transactions short and deterministic, wrapping only the data operations that require atomicity; never hold an open transaction while waiting on HTTP/gRPC, a broker, or an external API**. However, separating a network call from a transaction also creates a **failure gap between two systems**. Therefore, idempotency, intermediate states, retries, and reconciliation must be designed together.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Identify the default transaction boundary of a chunk-oriented step and why network calls inside `ItemProcessor` can prolong a transaction.
2. Distinguish between a **logical transaction**, an actually borrowed JDBC connection, DB locks, broker acknowledgements, and external side effects.
3. Explain the impact of HTTP timeouts, p95/p99 latency, and retries on connection hold time, throughput, and the Hikari pool.
4. Recognize anti-patterns that invoke APIs inside `@Transactional`, `ItemWriter`, tasklets, or chunk workers.
5. Design a **short claim → out-of-transaction network call → short result-persistence transaction** workflow.
6. Use leases, fencing tokens, and business idempotency to recover crashed workers or duplicate requests.
7. Apply transactional outbox/inbox when emitting messages or triggering side effects after DB commit.
8. Understand the difference between remote chunking/remote partitioning and per-worker business API calls.
9. Calculate concurrency limits based on HTTP latency, DB connection budget, CPU, and SLAs.
10. Test failures on both commit and network sides, measure durations accurately, and reconcile data before publishing.

## 2. How Dangerous Is a Transaction “Across a Network Call”?

A **transaction boundary** is the unit of work whose commit or rollback is coordinated by the transaction manager across one or more participating resources. With standard Spring JDBC/JPA, `@Transactional` or `TransactionTemplate` begins a database transaction; the database may allocate a connection and retain row locks and snapshot/undo/WAL resources until the transaction ends.

If code inside that transaction also calls an HTTP endpoint, the logical transaction remains open while waiting for the response.

~~~java
@Service
public class OrderService {

    private final JdbcTemplate jdbc;
    private final ShippingClient shippingClient;

    // ANTI-PATTERN: network call sits between DB operations
    @Transactional
    public void enrichOrder(long orderId) {
        jdbc.update("""
            UPDATE orders
            SET status = 'PROCESSING'
            WHERE order_id = ?
            """, orderId);

        ShippingQuote quote = shippingClient.fetchQuote(orderId);
        // Endpoint may time out after 5-30 seconds.

        jdbc.update("""
            UPDATE orders
            SET shipping_fee = ?, status = 'READY'
            WHERE order_id = ?
            """, quote.fee(), orderId);
    }
}
~~~

In this example, the DB transaction already modified the `orders` row before sending the request. Depending on isolation/driver, the row lock and connection may remain held until the method returns or throws an exception.

~~~mermaid
sequenceDiagram
    participant W as Worker JVM
    participant D as Database
    participant A as HTTP API
    W->>D: BEGIN + UPDATE status
    Note over D: Transaction/lock remains open
    W->>A: GET/POST request
    Note over W,A: Wait for network p99 / retry / timeout
    A-->>W: Response or error
    W->>D: UPDATE result
    W->>D: COMMIT / ROLLBACK
    Note over D: Only now does the transaction end
~~~

Observable consequences:

- **Long connection hold times:** connections do not return to the pool to serve other transactions.
- **Row/table lock contention:** other workers wait on locks, driving up p95/p99 transaction latency.
- **Deadlocks/lock timeouts:** multiple workers hold different locks during network calls and then need additional locks.
- **Transaction log/snapshot pressure:** the DB must retain open transaction resources; exact impact depends on engine/isolation.
- **Large rollback scope:** the API returned a result, yet the DB rolls back due to an error at the end of the chunk.
- **Retry load amplification:** a single HTTP timeout triggers rollback and reprocessing of the entire chunk, potentially calling the API multiple times.
- **Unstable throughput and SLAs:** batch execution becomes dominated by tail latency and rate limits of the network service.

### 2.1. Is a Connection Held the Instant `@Transactional` Is Entered?

Not unconditionally. With Spring transaction management, when an actual JDBC connection is acquired depends on `PlatformTransactionManager`, `DataSource`, `LazyConnectionDataSourceProxy`, JPA, and DB accesses. A logical transaction may begin before a physical connection is borrowed; however, **if DB work or locking already occurred before the network call**, the transaction has not committed and resources may still be held.

What must be avoided is not just “holding a connection”, but **creating a long atomicity boundary dependent on another system's latency and availability**. Never rely on lazy acquisition to justify an uncontrolled, long-running transaction design.

### 2.2. HTTP Timeouts and Database Transaction Timeouts Differ

| Timeout | What does it protect? | What does it NOT guarantee? |
| --- | --- | --- |
| HTTP connect timeout | Limits time to establish TCP/TLS connection | Does not bound the full request lifecycle |
| HTTP read/response timeout | Limits wait phase for data per client settings | Not necessarily the total timeout across retries |
| Overall request deadline | Total time budget for the call, including retries if client supports it | Does not roll back side effects on external service |
| Spring transaction timeout | Limits transaction time per manager/driver | Does not forcibly abort a blocking HTTP call immediately |
| JDBC statement/query timeout | Limits SQL statement execution time | Does not monitor HTTP calls outside the DB |
| Hikari `connectionTimeout` | Limits time **waiting to borrow** a connection from the pool | Not how long a transaction may hold a connection |

Setting `@Transactional(timeout = 5)` does not automatically cancel a network call after five seconds. Every layer needs explicit timeouts/deadlines and tested cancellation behavior.

## 3. Where Do Spring Batch Chunk Transactions Sit?

In a typical chunk-oriented step:

~~~java
return new StepBuilder("importStep", jobRepository)
        .<OrderRow, OrderResult>chunk(200, transactionManager)
        .reader(orderReader)
        .processor(orderProcessor)
        .writer(orderWriter)
        .build();
~~~

The framework executes chunk-oriented processing with **a transaction boundary per chunk**. In the standard default setup, reading, processing, writing, and corresponding checkpoint updates occur within the chunk transaction cycle coordinated by `TaskletStep`. Thus, an HTTP call inside `ItemProcessor.process(...)` or `ItemWriter.write(...)` usually sits **on the critical execution path of the chunk transaction**.

~~~mermaid
flowchart TD
    B["BEGIN chunk transaction"] --> R["read() up to K items"]
    R --> P["process(item)"]
    P --> H{"Processor calls HTTP?"}
    H -->|Yes| N["Network call may block/timeout"]
    N --> W["write(Chunk)"]
    H -->|No| W
    W --> C["Checkpoint / COMMIT"]
    C --> E["Continue next chunk"]
    N -.-> X["On error: rollback, retry/skip per policy"]
~~~

This diagram illustrates standard conceptual behavior; callback order and transaction participation can change with transactional queue readers, async processors, custom tasklets, nested transactions, or resource setups. **Do not treat this diagram as a universal contract for every Spring Batch extension.**

### 3.1. A Processor That Looks Like a Pure Function Yet Makes Network Calls

~~~java
@Bean
public ItemProcessor<OrderRow, OrderResult> orderProcessor(
        PricingClient pricingClient) {

    // Avoid putting HTTP directly inside a chunk transaction
    // when latency/retries cannot be tightly controlled.
    return order -> {
        PriceInfo price = pricingClient.lookup(order.sku());
        return new OrderResult(order.id(), price.amount());
    };
}
~~~

When a 200-item chunk makes 200 HTTP calls sequentially at 100 ms average each, network wait alone takes about **20 seconds per chunk**, excluding reads/writes, retries, and tail latency. If the transaction holds DB resources, that is an unreasonably long transaction for a multi-worker batch workload.

Even with a nonblocking HTTP client, if the pipeline **waits for results before committing the chunk**, the transaction may still stay open until network operations finish. Never infer “async API” means the transaction closes early.

### 3.2. Tasklets Are Not Automatically Outside Transactions

Another anti-pattern:

~~~java
return new StepBuilder("callApiStep", jobRepository)
        .tasklet((contribution, chunkContext) -> {
            remoteClient.callExternalSystem();
            return RepeatStatus.FINISHED;
        }, transactionManager)
        .build();
~~~

In a normal `TaskletStep`, `Tasklet.execute(...)` runs inside a step-managed transaction. Moving an HTTP call from `ItemProcessor` to a tasklet **does not automatically remove it from the transaction**. To keep network calls completely outside DB transactions, design **a separate execution boundary** or verified transaction setup rather than just moving code across classes/methods.

## 4. Not All Resources Share One Transaction

A JDBC transaction generally guarantees atomicity only for work on that datasource/transaction manager. HTTP servers, Kafka brokers, RabbitMQ, payment gateways, and another database **do not automatically** join that transaction.

| Task | Inside the same local JDBC transaction? | What else is needed to prevent duplicates? |
| --- | --- | --- |
| `JdbcTemplate.update` on same datasource/manager | Typically yes, if properly enlisted | Unique keys, business-appropriate SQL/locks |
| JDBC on another datasource | Not by default | Transaction coordination or eventual consistency |
| HTTP GET | No | Snapshot/version, timeouts, and valid caching |
| HTTP POST creating a charge | No | Target-side idempotency key, reconciliation |
| Publish message to broker | Not atomic with DB by default | Transactional outbox or verified coordination |
| Write file/object storage | Does not roll back with DB | Temporary/versioned object, commit marker, cleanup |
| Send email/SMS | No | Dedupe key, outbox, audit trail |

**Never label a multi-system workflow “exactly once” merely because a Java method has `@Transactional`.** Even when JTA/XA supports certain resources, external HTTP APIs typically cannot join a global transaction; XA also adds operational complexity and does not replace target-side idempotency.

## 5. Quantifying the Cost of Holding a Transaction During HTTP Waits

Suppose each request processed by a worker takes:

- 25 ms of DB operations.
- 400 ms waiting on HTTP.
- 16 requests processed concurrently.
- Requests are sufficiently independent and downstream is not yet saturated.

If the connection is already held prior to HTTP, hold time is roughly:

\[
T_{\mathrm{hold}} \approx 25 + 400 = 425\ \text{ms}.
\]

With 16 workers constantly busy, roughly **16** connections may stay held. Ideal ceiling throughput per worker is around `1 / 0.425 ≈ 2.35` requests/s, or roughly **37.6 requests/s** system-wide before overhead.

If restructured into a **short 25 ms DB transaction** and an **out-of-transaction 400 ms HTTP call**, at the same 37.6 requests/s throughput, average busy DB connections (estimated via Little's law) are roughly:

\[
L_{\mathrm{DB}}
\approx37.6\times0.025
\approx0.94\ \text{connections}.
\]

This is a **hypothetical illustration** contrasting *in-flight workers* with *connection hold time*. It omits multiple DB transactions, queue waits, locks, peak bursts, connection pool implementation details, and polling/claim overhead. Real numbers will differ, yet the principle is clear: **reducing connection hold time increases pool reuse**.

### 5.1. Why More Threads Cannot Fix Long Transactions

If eight workers hold all eight connections waiting on HTTP, adding 16 worker threads adds zero DB capacity. They block in `DataSource.getConnection()`, raising `Hikari pending` and causing timeouts. Raising the Hikari pool to 32 may relieve immediate waits but worsen DB lock contention and online traffic.

The right optimization is asking: **“How long must a transaction actually hold locks/connections just to perform its DB work?”** before adding threads.

## 6. Anti-Patterns to Eliminate

### 6.1. `@Transactional` Wrapping External I/O

~~~java
@Transactional
public void settlePayment(Order order) {
    markOrderProcessing(order.id());       // DB write
    paymentGateway.charge(order);          // HTTP side effect
    markOrderPaid(order.id());             // DB write
}
~~~

If the HTTP charge succeeds yet `markOrderPaid` fails, the database rollback **does not refund the payment gateway**. After retry, the same order could be charged twice. This is both a **long transaction** and a **dual-write consistency problem**.

### 6.2. `REQUIRES_NEW` Does Not Cure a Long Transaction

~~~java
@Transactional
public void process() {
    updateA();
    isolatedService.writeBInNewTransaction(); // REQUIRES_NEW
    remoteApi.call();                         // Outer transaction remains open
}
~~~

`Propagation.REQUIRES_NEW` opens another transaction for the inner call, yet **the outer transaction still remains active**, potentially holding resources/locks while waiting on both the inner transaction and HTTP. In some cases it even increases connection demand because the inner transaction borrows an extra connection.

Never use `REQUIRES_NEW` as a “shortcut to hold a transaction” while an outer method still makes network calls. It is suitable only for an independent transaction goal whose commit/rollback consequences have been thoroughly analyzed.

### 6.3. `NOT_SUPPORTED` Suspends Without Guaranteed Release

~~~java
@Transactional
public void outer() {
    writeBeforeNetwork();
    nonTransactionalHelper.callApi(); // @Transactional(NOT_SUPPORTED)
    writeAfterNetwork();
}
~~~

`NOT_SUPPORTED` can **suspend the current transaction** while the helper runs if properly intercepted by a Spring proxy. However, the outer transaction has not committed, and previously acquired connections/locks **are not necessarily released**; they may remain held during suspension.

In particular, **self-invocation** (methods inside the same bean calling each other directly) bypasses the Spring AOP proxy, rendering the annotation ineffective. To keep HTTP out of transactions, ensure **the prior transaction has already committed**, not merely been suspended mid-flight.

### 6.4. Unbounded Retries Inside a Transaction

~~~java
// Conceptual anti-pattern
while (true) {
    try {
        remoteClient.call();
        break;
    } catch (Exception e) {
        Thread.sleep(10_000L); // May be holding a transaction/connection
    }
}
~~~

If each retry sleeps 10 seconds while the transaction stays open, connection hold time grows with every failure. In Spring Batch fault tolerance, retry/skip also carry specific rollback/replay semantics; place retries at the **right layer**, with a finite budget and without holding DB locks during backoff.

### 6.5. Async Does Not Automatically Escape the Transaction

~~~java
@Transactional
public void updateAndDispatch() {
    jdbc.update("UPDATE ...");
    CompletableFuture<?> future = client.callAsync();
    future.join(); // Still waits before commit
}
~~~

`future.join()` inside a transactional method still keeps the execution path uncommitted. Conversely, “fire-and-forget” before commit can **lose events** if the process dies before the request is durably sent. The proper solution for reliable dispatch is usually an **outbox**, not merely removing `join()`.

## 7. Design Rule: Separate Short Transactions from Network I/O

A practical pattern for distributed data processing is:

1. **Claim/reserve** a work item in a short DB transaction; commit and release locks.
2. **Make the network call** outside any open DB transaction; enforce deadlines and idempotency keys where required.
3. **Persist response/status** in a short DB transaction, verifying the worker still owns the item.
4. Run the subsequent chunk processing/writing step over staged data, or emit events via an outbox.
5. Retry/recover from durable state, never from a `boolean` variable on the JVM heap.

~~~mermaid
flowchart TD
    A[("Work table: PENDING")] --> B["BEGIN TX 1<br/>Claim + lease token"]
    B --> C["COMMIT TX 1"]
    C --> D["HTTP/gRPC call<br/>NO DB transaction"]
    D --> E{"Response?"}
    E -->|Success| F["BEGIN TX 2<br/>Persist + check lease token"]
    F --> G["COMMIT TX 2<br/>READY"]
    E -->|Transient failure| H["BEGIN TX 3<br/>Schedule retry/backoff"]
    H --> I["COMMIT TX 3<br/>PENDING/RETRY"]
    E -->|Permanent failure| J["BEGIN TX 4<br/>Mark FAILED / review"]
    J --> K["COMMIT TX 4"]
    G --> L["Spring Batch reads READY snapshot<br/>runs short DB chunks"]
~~~

**Note:** a network call **sitting between two committed transactions** cannot atomically roll back side effects across all three steps. Hence this design exhibits **eventual consistency** and requires a state machine, timeouts/leases, idempotency, reconciliation, and a runbook.

### 7.1. Where Should API Calls Live in the Application?

Several options exist, each with clear execution boundaries:

| Option | DB transaction open during HTTP call? | When appropriate |
| --- | --- | --- |
| Independent external enrichment worker/service | **No**, if the worker does not wrap externally with `@Transactional` | Need to scale HTTP separately and retry independently |
| Scheduled poller using short claim transactions | **No**, if the poller is non-transactional and repository methods commit before calling | DB-backed work queue, moderate to large volume |
| Two jobs/phases: fetch/stage then batch transform | **No** in the fetch service; subsequent batch reads only staged snapshot | Want clear snapshots, restarts, and auditability |
| Transactional outbox dispatcher | **No** when dispatcher publishes/calls externally after outbox commit | Reliable messaging or external side effects |
| HTTP directly in default chunk step `ItemProcessor` | **Usually yes** (active chunk transaction) | Simple to write, risky when calls are slow |
| HTTP directly in typical `TaskletStep` | **Usually yes** (tasklet transaction) | Moving to tasklet alone does not escape transactions |

If you want Spring Batch to orchestrate the whole flow, use a **separate job or phase** to prepare network data outside chunk transactions and then signal readiness; **never assume every tasklet in that job is non-transactional**. Verify adapter/worker contracts with integration tests.

## 8. Durable State Model for a Network-Enrichment Task

Example customer data enrichment workflow. A DB table stores input IDs, processing status, and API results.

~~~sql
-- PostgreSQL, illustrative schema
CREATE TABLE enrichment_work (
    work_id        BIGINT PRIMARY KEY,
    customer_id    BIGINT NOT NULL,
    status         VARCHAR(20) NOT NULL,
    lease_token    UUID,
    leased_until   TIMESTAMPTZ,
    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    attempt_count  INTEGER NOT NULL DEFAULT 0,
    response_json  JSONB,
    source_version BIGINT,
    updated_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (status IN ('PENDING','IN_PROGRESS','READY','FAILED'))
);

CREATE INDEX ix_enrichment_work_ready_to_claim
    ON enrichment_work(status, next_attempt_at, work_id);
~~~

This table tracks **pending work**, not the final output of the Spring Batch job. For large workloads, consider indexing `leased_until`, table partitioning/retention, and update churn; the schema is illustrative.

### 8.1. State Invariants

~~~text
PENDING --[claim]--> IN_PROGRESS
IN_PROGRESS --[HTTP success + persisted]--> READY
IN_PROGRESS --[transient failure]--> PENDING (future next_attempt_at)
IN_PROGRESS --[permanent failure]--> FAILED
IN_PROGRESS --[lease expires]--> eligible for re-claim
READY --> materialized immutable snapshot --> Spring Batch downstream
~~~

Conditions to preserve:

- A work item has at most **one valid lease** at any time according to the database.
- A worker writes results only if `lease_token` still matches and the lease has not expired.
- After a crash, lease expiration allows another worker to reclaim the item.
- Never allow a stale worker's response to overwrite a newer response.
- Retry budget is finite; on permanent failure, mark `FAILED` and alert operations.
- Once an input snapshot is materialized for the downstream Batch step, that snapshot must be immutable.

**Lease tokens do not replace external API idempotency.** A slow worker holding a stale lease can still trigger an HTTP side effect before its DB write is fenced off; the external service must recognize duplicate requests or support idempotency keys.

## 9. Java: Short Claim, Out-of-Transaction HTTP, Short Persist

Illustrative example using Spring Framework/Spring Boot 3.x, Java 17+, PostgreSQL, and Spring Batch 5.2.x for the downstream step. This snippet intentionally places the network worker **outside a Spring Batch chunk/tasklet transaction**. It is an independent service/poller runnable by a scheduler, after which Spring Batch processes the `READY` snapshot.

### 9.1. Record and Repository

~~~java
import java.util.List;
import java.util.Optional;
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;

public record ClaimedWork(
        long workId, long customerId, UUID leaseToken) {}

@Repository
public class EnrichmentClaimRepository {

    private final JdbcTemplate jdbc;

    public EnrichmentClaimRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public Optional<ClaimedWork> claimOne() {
        UUID token = UUID.randomUUID();

        List<ClaimedWork> rows = jdbc.query("""
            WITH candidate AS (
                SELECT work_id
                FROM enrichment_work
                WHERE (status = 'PENDING' AND next_attempt_at <= now())
                   OR (status = 'IN_PROGRESS' AND leased_until < now())
                ORDER BY work_id
                LIMIT 1
                FOR UPDATE SKIP LOCKED
            )
            UPDATE enrichment_work AS w
            SET status = 'IN_PROGRESS',
                lease_token = ?,
                leased_until = now() + INTERVAL '90 seconds',
                attempt_count = attempt_count + 1,
                updated_at = now()
            FROM candidate
            WHERE w.work_id = candidate.work_id
            RETURNING w.work_id, w.customer_id, w.lease_token
            """,
            (rs, rowNum) -> new ClaimedWork(
                    rs.getLong("work_id"),
                    rs.getLong("customer_id"),
                    rs.getObject("lease_token", UUID.class)),
            token);

        return rows.stream().findFirst();
    }

    @Transactional
    public boolean markReady(
            ClaimedWork work, String json, long sourceVersion) {

        int updated = jdbc.update("""
            UPDATE enrichment_work
            SET status = 'READY',
                response_json = CAST(? AS jsonb),
                source_version = ?,
                lease_token = NULL,
                leased_until = NULL,
                updated_at = now()
            WHERE work_id = ?
              AND status = 'IN_PROGRESS'
              AND lease_token = ?
              AND leased_until > now()
            """,
            json, sourceVersion, work.workId(), work.leaseToken());

        return updated == 1;
    }

    @Transactional
    public void scheduleRetry(ClaimedWork work) {
        jdbc.update("""
            UPDATE enrichment_work
            SET status = CASE
                    WHEN attempt_count >= 5 THEN 'FAILED'
                    ELSE 'PENDING'
                END,
                next_attempt_at = now() + INTERVAL '30 seconds',
                lease_token = NULL,
                leased_until = NULL,
                updated_at = now()
            WHERE work_id = ?
              AND status = 'IN_PROGRESS'
              AND lease_token = ?
            """,
            work.workId(), work.leaseToken());
    }
}
~~~

**Key points in this code:**

- `claimOne()` uses a short transaction with PostgreSQL `FOR UPDATE SKIP LOCKED` so multiple pollers avoid contending on the same locked row.
- The transaction commits when the repository method returns **provided it is called through a Spring proxy with no outer transaction**.
- `lease_token` is a fresh UUID per claim; stale results can write only while the token remains valid.
- `markReady` checks both matching token and `leased_until > now()`; slow stale workers are rejected.
- `scheduleRetry` caps attempt counts illustratively; in production, store error category, API `Retry-After`, exponential backoff, and jitter instead of a fixed 30 seconds.
- Using database `now()` avoids clock skew across different JVM clocks.
- On a crash after claim, `leased_until` lets another worker reclaim the item.
- Indexing and fairness of `ORDER BY work_id` must be measured; if head-of-line items fail repeatedly, consider bounded retry scheduling/priorities.

This is an **implementation skeleton**, not a complete library: you need specific HTTP error handling, telemetry, transaction manager wired to the right datasource, JSON validation, and stale-lease policies. For millions of rows, benchmark the claim query under realistic concurrent pollers.

### 9.2. Non-Transactional Poller

~~~java
import java.util.Optional;

import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Service;

@Service
public class EnrichmentPoller {

    private final EnrichmentClaimRepository claims;
    private final CustomerApiClient client;

    public EnrichmentPoller(
            EnrichmentClaimRepository claims,
            CustomerApiClient client) {
        this.claims = claims;
        this.client = client;
    }

    // NO @Transactional on this class or method.
    // Never call from a TaskletStep holding an outer transaction.
    @Scheduled(fixedDelayString = "${enrichment.poll.delay-ms:500}")
    public void processOne() {
        Optional<ClaimedWork> candidate = claims.claimOne();
        if (candidate.isEmpty()) {
            return;
        }

        ClaimedWork work = candidate.get();
        try {
            // Claim transaction already COMMITTED before entering here.
            // Client must enforce finite connect/read/overall deadlines.
            CustomerResponse response = client.fetch(
                    work.customerId(), "enrichment-" + work.workId());

            boolean persisted = claims.markReady(
                    work, response.json(), response.sourceVersion());

            if (!persisted) {
                // Lease expired or another worker reclaimed it.
                // Do not overwrite newer response; record metric and reconcile.
                reportLostOwnership(work.workId());
            }
        } catch (TransientCustomerApiException e) {
            claims.scheduleRetry(work);
        } catch (PermanentCustomerApiException e) {
            // Production: provide markFailed(work, error) with fencing.
            recordPermanentFailure(work, e);
        }
    }

    private void reportLostOwnership(long workId) {
        // Metrics/logger keyed by workId (do not log PII).
    }

    private void recordPermanentFailure(
            ClaimedWork work, Exception exception) {
        // Illustrative code: implement FAILED state with lease fencing.
        // Never leave items stuck in IN_PROGRESS by swallowing errors.
        claims.scheduleRetry(work);
    }
}
~~~

`CustomerApiClient`, `CustomerResponse`, and the exceptions are application-supplied interfaces/types; add `@EnableScheduling` or an appropriate scheduler. This snippet is a **transaction flow template**, not copy-paste production code.

**Most critical point:** `client.fetch(...)` runs **between two committed repository calls**, and `EnrichmentPoller` has no enclosing outer `@Transactional`. If you embed this poller inside `TaskletStep.execute(...)` of a step with an active transaction, `claims.claimOne()` may join that outer transaction, breaking the design. Verify with real transaction instrumentation rather than just glancing at annotations on the poller.

### 9.3. Limits of Leases and Fencing

A 90-second lease works only when total network deadlines and retry budgets are **shorter than that duration** with headroom; if calls can take several minutes, use a longer lease or controlled short-transaction heartbeats.

Fencing in `markReady` prevents a stale worker from writing to **`enrichment_work`**; however, if the client performs a **side-effecting HTTP POST**, a DB token cannot stop an old request that already reached the partner. Pass a **stable business idempotency key** supported by the partner, such as `enrichment:<work_id>:<operation_version>`, and verify the partner's contract.

If the API is a read-only GET, retries are usually safer, yet **data versioning** still matters: two GET calls may return different data. Record `sourceVersion`/ETag or snapshot/cutoff and define how to handle responses when underlying data changes.

### 9.4. Why `@Transactional` on the Repository Still Makes Sense

This lesson is not saying **never use transactions**. The goal is **keeping transactions very short around operations that require atomicity**:

~~~text
TX claim:
  SELECT/UPDATE claim under lock -> COMMIT

No DB TX:
  call API + backoff/retry (with deadline)

TX persist:
  UPDATE result if ownership still valid -> COMMIT
~~~

Size concurrency so claim/persist DB transactions sustain enough throughput, and decouple API call limits from DB connection counts. This reduces lock/connection cost while keeping state durable.

## 10. Safely Feeding Network Results into a Spring Batch Chunk Step

Once data is fetched, place it into an **immutable ready snapshot** that Spring Batch reads and processes in short transactions without HTTP calls inside chunks.

Illustrative layout:

~~~sql
CREATE TABLE ready_enrichment_snapshot (
    snapshot_id VARCHAR(100) NOT NULL,
    work_id BIGINT NOT NULL,
    response_json JSONB NOT NULL,
    source_version BIGINT NOT NULL,
    PRIMARY KEY (snapshot_id, work_id)
);

CREATE TABLE normalized_enrichment (
    work_id BIGINT PRIMARY KEY,
    response_json JSONB NOT NULL,
    source_version BIGINT NOT NULL
);
~~~

Before starting the job, an orchestration phase must:

1. Confirm **every work item in the cutoff** is `READY`, or follow an explicit error exclusion policy.
2. Freeze `snapshotId` along with the list of work IDs/source versions.
3. Materialize rows into `ready_enrichment_snapshot` and ensure they are not modified during job execution/restarts.
4. Only after the steps above complete, launch the `JobInstance` with identifying `snapshotId`.

Avoid running a paging reader query over a table whose filter column (`WHERE status='READY'`) is mutated by the job itself without planning: offset paging over a shrinking set can **skip items**. Separating an immutable snapshot makes checkpoints and readers deterministic.

### 10.1. Example `StepBuilder` with a Reader Over Staged Data

~~~java
import javax.sql.DataSource;

import org.springframework.batch.core.Step;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.transaction.PlatformTransactionManager;

public record ReadyEnrichment(
        long workId, String responseJson, long sourceVersion) {}

@Bean
@StepScope
public JdbcCursorItemReader<ReadyEnrichment> readyReader(
        DataSource dataSource,
        @Value("#{jobParameters['snapshotId']}") String snapshotId) {

    return new JdbcCursorItemReaderBuilder<ReadyEnrichment>()
            .name("readyReader")
            .dataSource(dataSource)
            .sql("""
                SELECT work_id, response_json, source_version
                FROM ready_enrichment_snapshot
                WHERE snapshot_id = ?
                ORDER BY work_id
                """)
            .preparedStatementSetter(ps -> ps.setString(1, snapshotId))
            .rowMapper((rs, rowNum) -> new ReadyEnrichment(
                    rs.getLong("work_id"),
                    rs.getString("response_json"),
                    rs.getLong("source_version")))
            .fetchSize(500)
            .saveState(true)
            .build();
}

@Bean
public JdbcBatchItemWriter<ReadyEnrichment> readyWriter(
        DataSource dataSource) {

    return new JdbcBatchItemWriterBuilder<ReadyEnrichment>()
            .dataSource(dataSource)
            .sql("""
                INSERT INTO normalized_enrichment(
                    work_id, response_json, source_version)
                VALUES (:workId, CAST(:responseJson AS jsonb), :sourceVersion)
                ON CONFLICT (work_id)
                DO UPDATE SET
                    response_json = EXCLUDED.response_json,
                    source_version = EXCLUDED.source_version
                WHERE normalized_enrichment.source_version
                        < EXCLUDED.source_version
                """)
            .itemSqlParameterSourceProvider(item ->
                    new MapSqlParameterSource()
                            .addValue("workId", item.workId())
                            .addValue("responseJson", item.responseJson())
                            .addValue("sourceVersion", item.sourceVersion()))
            .assertUpdates(false)
            .build();
}

@Bean
public Step normalizeReadyStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        JdbcCursorItemReader<ReadyEnrichment> readyReader,
        JdbcBatchItemWriter<ReadyEnrichment> readyWriter) {

    return new StepBuilder("normalizeReadyStep", jobRepository)
            .<ReadyEnrichment, ReadyEnrichment>chunk(500, transactionManager)
            .reader(readyReader)
            .writer(readyWriter)
            .build();
}
~~~

**Technical notes:**

- The reader reads only `ready_enrichment_snapshot`, making zero HTTP calls in `read()`/`process()`/`write()`.
- `chunk(500, transactionManager)` establishes short transaction boundaries for the worker step's JDBC operations.
- `@StepScope` late-binds `snapshotId` from the `JobInstance`; the snapshot must remain immutable across restarts.
- The writer uses a version-guarded PostgreSQL upsert; `assertUpdates(false)` is essential because the conditional upsert may affect **0 rows** when replaying the same or older version. Keeping default update-count assertions could fail the writer on an already up-to-date item.
- `JobRepository`, `DataSource`, transaction manager beans, and Boot/Spring Batch infrastructure setup are omitted from this snippet; verify the datasource used by the writer matches the transaction manager.
- The example uses JSON strings; production needs schema validation and source-version conflict rules, especially if payloads differ at the same version.
- This is an example of **a post-enrichment phase**, not a trick to call APIs inside chunks while keeping transactions short.

### 10.2. What If Materializing the Entire Snapshot Is Not Possible?

You can organize smaller batch windows by `snapshotId`/time partition, or stage immutable shards and launch worker steps per completed shard. When multiple `StepExecution`s run concurrently, ensure:

- Non-overlapping, stable manifests/ID ranges.
- Per-partition checkpoints.
- Never feed `IN_PROGRESS` items to the reader before external responses are durably persisted.
- Idempotent writers, with DB/API quotas budgeted across the whole worker cluster.
- Final reconciliation before declaring a processing run complete.

If continuous streaming is needed instead of snapshot batches, an event-driven pipeline with outbox/inbox or suitable message transport is often a better fit than a chunk step waiting on HTTP inside transactions.

## 11. Transactional Outbox: Publish After Commit Without Losing Events

A common variation is needing to **emit a message** after DB chunk writes so downstream services act. Wrong pattern:

~~~java
@Transactional
public void writeAndPublish(Order order) {
    jdbc.update("UPDATE orders ...");
    kafkaTemplate.send("orders-ready", order); // sent before DB commits
}
~~~

If the message reaches a consumer and the DB transaction later rolls back, downstream sees an event for a state that never existed. If the DB commit succeeds yet the process dies before sending the message, downstream may **never be notified**.

**Transactional outbox** solves this dual-write problem by writing **business state + outbox event in a single DB transaction**:

~~~sql
-- Same database transaction as the business change:
BEGIN;

UPDATE orders
SET status = 'READY'
WHERE order_id = :orderId;

INSERT INTO outbox_event(
    event_id, aggregate_id, event_type, payload, status)
VALUES (
    :eventId, :orderId, 'ORDER_READY',
    CAST(:payload AS jsonb), 'NEW'
);

COMMIT;
~~~

After commit, an **independent dispatcher** reads outbox rows and publishes to the broker/API **outside the committed DB transaction**. The dispatcher updates the sent status in a short transaction with retries. If publishing succeeds yet the dispatcher crashes before marking sent, the event may be redelivered.

~~~mermaid
sequenceDiagram
    participant B as Spring Batch Writer
    participant D as Database
    participant X as Outbox Dispatcher
    participant Q as Broker / External API
    B->>D: BEGIN
    B->>D: UPDATE business state
    B->>D: INSERT outbox event
    B->>D: COMMIT
    X->>D: Claim outbox event, COMMIT
    X->>Q: Publish / network call (no DB TX)
    Q-->>X: Confirm / response
    X->>D: Mark SENT in short TX
    Note over X,Q: Publish may repeat if crash happens after send before marking SENT
~~~

**An outbox does not guarantee once-only delivery by itself.** When properly implemented, it prevents **lost events in the gap between DB commit and publish**; consumers need an **inbox/deduplication by event ID** or business-key idempotency. For side-effecting partner HTTP calls, include a partner-supported idempotency key.

### 11.1. Receiver-Side Inbox/Deduplication

~~~sql
CREATE TABLE processed_message (
    consumer_name VARCHAR(100) NOT NULL,
    message_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY(consumer_name, message_id)
);
~~~

Upon receiving a message, the consumer attempts to insert the dedupe key and perform business DB writes **in the same transaction**. If the key already exists, it can ACK success without duplicating effects. If the handler calls another API, add idempotency/outbox coordination at the next tier.

Never store the `processed_message` record **in a separate transaction** from the DB effect it guards, because a crash in between yields “already processed” without the write, or vice versa.

## 12. Do Remote Chunking and Remote Partitioning Automatically Solve This?

No. Moving processors/writers to other JVMs can increase total throughput and distribute load, yet **workers still have chunk/step transactions**.

### 12.1. Remote Chunking

The manager reads items and sends `ChunkRequest` over middleware. Workers receive chunks, process/write, and return `ChunkResponse`. If a worker `ItemProcessor` calls an API inside the transaction/handler scope managing DB work, the long-transaction issue still persists on the worker.

Distributed failure modes also apply:

- Worker commits DB yet reply is lost.
- Broker redelivers a request.
- Manager times out while worker is still running.
- DB writer reprocesses a chunk after a worker crash.

Defend against duplicates using business idempotency and correlation rather than assuming broker ACKs mean “exactly once”. Decoupling API enrichment from DB transactions remains valuable, backed by staging, durable work state, or an outbox.

### 12.2. Remote Partitioning

The manager partitions inputs into worker `StepExecution`s; each remote worker **reads its shard**, processes, and writes. Per-partition `ExecutionContext` enables shard-level restarts, yet an HTTP call inside a worker chunk can still prolong that shard's transaction.

By separating the enrichment phase, workers can read an already-enriched manifest or process only `READY` records instead of holding a JDBC transaction open during network calls. Control snapshots and worker generations on restart so two workers never process the same partition if the manager loses contact.

### 12.3. Parallel Steps Also Need Boundaries

One flow may run remote enrichment while another writes to the DB. **Running in parallel** does not establish dependency ordering automatically: the DB-writing step must consume **committed/staged** data from the enrichment step with clear guarantees on when it is allowed to start. When dependent steps must run sequentially, model the job flow and completion gates properly.

## 13. HTTP Timeouts, Retries, and Rate Limits Belong Outside Transactions

A healthy network-call strategy includes:

- **Connect timeout** matched to network/deployment characteristics.
- **Finite response deadline**, accounting for client retries/redirects.
- **Retries only for classified transient errors** (timeouts, 429, 503, select 5xx).
- **Exponential backoff with jitter**, avoiding synchronized retry waves.
- **Retry budget** per item/job, preventing retry storms from blowing past SLAs.
- **Rate limiting/bulkhead** to stay within partner quotas.
- **Circuit breaker** during upstream/downstream outages where appropriate.
- **Business idempotency key** whenever requests cause external side effects.
- **Distributed tracing** to diagnose lost callbacks or slow responses.
- **Durable state** so retries survive JVM/pod restarts.

### 13.1. Not All HTTP Methods Retry the Same Way

| Request type | Example | Retry handling |
| --- | --- | --- |
| GET querying versioned snapshot | Reading exchange rate from a fixed snapshot | Safe to retry if timestamp/version is fixed and no side effects exist |
| GET live data | Fetching “current” price | Retry may return a different version; needs cutoff/ETag rules |
| POST creating a charge | Charging a customer | Safe to retry only when partner supports idempotency keys or reconciliation exists |
| POST sending email | Sending outbound email | Dedupe key in email system/outbox |
| PUT idempotent by resource | Writing deterministic state by version | Verify idempotency contract and optimistic locking |
| API returns 429 | Rate limited | Respect `Retry-After` if present, rate-limit, and back off |
| API returns 400/schema error | Permanent data error | Do not retry indefinitely; route to `FAILED`/manual review |

Never assume “GET is always safe semantically” when source data is unversioned or servers have non-standard side effects. Likewise, the method name `POST` alone does not prove whether the target system supports idempotency; read the real contract.

### 13.2. A Timeout Does Not Prove the Remote Side Never Processed It

A request can time out after the remote server received and succeeded, while the response was lost in transit. Retrying the same request **must not create a second charge/order/email**. For idempotent APIs, reuse the stable key for the same logical operation across every attempt. Never generate a new UUID on each retry and treat it as the same operation.

If the partner does not support idempotency, build a **transaction-status query** or reconciliation step before retrying an irreversible side effect.

## 14. Managing Concurrency and Network Latency Without Starving the JDBC Pool

Suppose a job must process one million items in one hour. Target throughput during the processing window:

\[
R=\frac{1,000,000}{3600}
\approx278\ \text{items/s}.
\]

If each item requires an HTTP request averaging 0.4 seconds, Little's law gives average in-flight requests at the API:

\[
L_{\mathrm{API}}\approx278\times0.4\approx111.2.
\]

If the partner allows at most **20 in-flight requests**, the 278 items/s goal **is infeasible** under the assumptions of one request per item, 0.4 s latency, and unchanged quota. Adding JVMs or JDBC connections cannot bypass this API limit.

Options to consider:

1. Batch multiple items per API call if the partner supports batch endpoints.
2. Caching/version reuse for identical keys where business rules allow.
3. Reducing latency via data locality, connection reuse, or endpoint optimization.
4. Requesting a higher quota with explicit bounds.
5. Splitting the workload across multiple windows or adjusting the SLA.
6. Reducing API-bound items through valid filtering/deduplication.

Do not throw more threads inside transactions to hide API latency while the Hikari pool starves. Splitting transactions frees DB capacity, yet throughput remains bounded by **the minimum of reader, API, broker, workers, and writer**.

### 14.1. Separating Pools and Budgets

| Pool/limit | What to monitor | Design |
| --- | --- | --- |
| HTTP client in-flight | Active requests, p95/p99 latency, 429s | Semaphore/rate limiter and deadlines |
| JDBC/HikariCP | Active/idle/pending, connection acquire time | Short transactions, connection budget |
| Worker executor | ActiveCount, queue depth, rejected tasks | Bounded concurrency and backpressure |
| Broker consumers | Ready/unacked, redeliveries, DLQ | ACK/commit/replay policy |
| Database | Locks, deadlocks, WAL/redo, IOPS | Tuned SQL/indexes/transactions |
| Spring Batch | Chunk duration, read/write/commit/rollback counts | Proper checkpoints/restarts |
| JVM | CPU, heap, thread stacks, GC | Avoid spawning excessive runnable/blocking threads |

Total JDBC pool capacity across **all worker pods and the manager** must fit within the database budget alongside online workloads—never size for a single pod in isolation.

### 14.2. Never Hold a JDBC Transaction Waiting for Queue Space

A common pressure point is opening a transaction, updating status, and then blocking to enqueue a message when the broker slows down. Whenever possible, write an outbox event inside the short DB transaction, commit, and let a dispatcher handle broker retries outside the transaction. When updating queue state, use short transactions with leases.

## 15. Which Metrics Prove Transactions Are Actually Short?

Do not inspect HTTP latency alone. Break down the timings:

~~~text
T_claim_TX        = DB claim transaction duration
T_http            = network call + retry/backoff duration
T_persist_TX      = response persistence transaction duration
T_chunk_TX        = Spring Batch DB chunk transaction duration
T_connection_hold = actual borrowed/held JDBC connection time
T_lock_wait       = lock wait time
T_pool_wait       = wait time to borrow a JDBC connection
T_end_to_end      = total time from PENDING to valid output
~~~

**Goal:** `T_http` may be long due to the network, yet `T_claim_TX` and `T_persist_TX` must not stretch alongside `T_http`. If Hikari connection hold p99 still tracks HTTP p99, transaction or resource lifetimes were likely not separated as intended.

### 15.1. Minimum Metric Set

| Group | Metric | Used to detect |
| --- | --- | --- |
| Transaction | p50/p95/p99 duration, rollback rate, lock waits | Long transactions and contention |
| HikariCP | active, pending, acquire latency, timeout count | Pool exhaustion |
| HTTP | success/timeout/429/5xx, deadline hits, retries, in-flight | Upstream bottlenecks/retry storms |
| Work state | `PENDING` age, `IN_PROGRESS` lease age, `READY` rate, `FAILED` count | Stuck work/recovery lag |
| Spring Batch | `StepExecution`, read/write/commit/rollback/skip counts | Committed progress and restarts |
| Worker | concurrent calls, claim rate, stale lease rejections | Oversubscription/ownership issues |
| Outbox | `NEW`/`SENT` age, publish failures, duplicate rate | Message dispatch lag |
| Data correctness | unique business IDs, source versions, aggregate totals | Missing/duplicated data |
| SLA | estimated completion, recovery headroom | Risk of missing deadlines |

Exact metric names depend on Spring Boot, Micrometer, JDBC driver, HikariCP, and enabled instrumentation; never assume every metric exists out of the box. Traces can tag `jobExecutionId`, `stepExecutionId`, `workId`, lease ID (watch cardinality), and partner request ID; **never log PII or sensitive payloads**.

### 15.2. Connection Hold Time Differs from Logical Transaction Duration

A long logical transaction might not borrow a connection right away due to lazy acquisition; conversely, a JDBC cursor connection may remain open longer under the reader's contract. Therefore measure:

- Transaction begin/commit via Spring instrumentation.
- JDBC connection acquire/release via datasource metrics/proxies where valid.
- SQL/lock duration from the database itself.
- HTTP timing from client metrics and distributed traces.

When timestamps do not align, inspect the exact implementation rather than assuming “`@Transactional` always holds a connection at all times”.

## 16. Testing Failures at Each Transaction/Network Window

Prepare a snapshot of 50,000 work items, a real PostgreSQL environment, a controllable fake HTTP service for latency/status injection, and bounded worker JVMs or threads.

| Scenario | How to simulate | Invariant to satisfy |
| --- | --- | --- |
| Slow HTTP p99 | Delay select requests by 10 seconds | DB transaction hold does not stretch with HTTP |
| API timeout before side effect | Drop connection before server acts | Bounded retry, no lost work |
| API timeout after side effect | Server succeeds yet drops response | Retry with stable idempotency key causes no second charge/email |
| Worker crashes after claim | Kill before HTTP call | Lease expires, work is reclaimed |
| Worker crashes during network call | Kill waiting process | DB holds no open locks/transactions across network |
| Worker crashes after API success | Kill before `markReady` | Claim/replay recovers without repeating remote effect |
| Worker crashes after persist | Kill after `markReady` commit | `READY` is not reprocessed improperly |
| Lease timeout | Stall worker A, worker B reclaims | A cannot overwrite B thanks to lease fencing |
| DB pool exhausted | Lower pool size, raise workers | Backpressure/alerts, no retry storm |
| 429/503 | Fake API rate limits or fails transiently | Backoff/jitter, max attempts, DLQ/`FAILED` |
| 400/schema error | Invalid response | Mark `FAILED`/manual review, no infinite retry |
| Snapshot drift | Mutate data between two `JobExecution`s | Prevent bad resume or require reprocessing |
| Batch chunk rollback | Fail writer before commit | Idempotent DB write, accurate checkpoint |
| Duplicate broker message | Redeliver same outbox event | Inbox/dedupe produces no duplicate effects |
| Concurrent jobs | Run two jobs simultaneously | Combined DB/API pool budget stays within SLA |
| Process kill/restart | Kill manager/worker then restart `JobInstance` | Final output matches clean run, no missing/duplicate rows |

### 16.1. Measuring DB Connection Hold Time Under Slow HTTP

A high-value integration test:

1. Configure a small Hikari pool, e.g., max 4 in the test environment.
2. Make the fake HTTP service block responses for 5 seconds.
3. Run multiple workers using the **anti-pattern** in an isolated test; measure active connections and locks.
4. Re-run the same workload using **short claim transaction → HTTP → short persist transaction**.
5. Compare p99 connection hold, Hikari pending, DB lock waits, and output correctness.
6. Inject crashes between steps and verify leases/idempotency/restarts.

A massive batch is unnecessary to prove the principle; however, production acceptance testing must repeat with realistic volume, latency distributions, and infrastructure.

### 16.2. Acceptance Invariants

~~~text
Every expected work item reaches READY or an explicitly handled FAILED state.
No item is silently lost because a worker crashed after claim.
Lease fencing rejects stale worker writes to the DB.
External side effect is idempotent or reconciled before replay.
No long DB transaction spans the HTTP request lifecycle.
Batch output business keys and source versions match approved snapshot.
Final output after crash/restart == output after a clean run.
End-to-end SLA includes retry, validation, publish and recovery buffer.
~~~

`BatchStatus.COMPLETED` does not replace reconciliation. You could have two missing items and two duplicates while `writeCount` still equals the expected count; verify unique keys, versions, totals/checksums, and audit trails.

## 17. Handling Practical Situations

### 17.1. Cannot Remove HTTP from the Current Step Immediately

If a legacy system has many processors calling HTTP inside chunks and cannot be re-architected right away:

- Measure current transaction hold times and HTTP p99.
- Enforce hard timeouts and retry budgets; never wait indefinitely.
- Reduce worker concurrency if DB locks/Hikari pending are already saturated.
- Retry only safe/idempotent HTTP actions.
- Consider offloading high-latency API calls first into a prefetch/staging phase.
- Never assume `@Transactional(NOT_SUPPORTED)` inside a processor solves all long-lived transaction issues.
- Maintain a clear migration backlog rather than “fixing performance” by raising the JDBC pool indefinitely.

These are transitional mitigations, **not substitutes** for properly designed transaction boundaries.

### 17.2. Must Persist to DB Before Calling the Partner

Some workflows require recording `PENDING_EXTERNAL` before calling an API:

~~~text
TX 1:
  INSERT business request(status=PENDING_EXTERNAL, operation_key)
  COMMIT

Network:
  call partner using operation_key as idempotency key
  no open DB transaction

TX 2:
  UPDATE business request(status=SUCCESS/FAILED, response_version)
  COMMIT
~~~

This is a **durable state machine**, not a single atomic transaction spanning the entire request end-to-end. If a crash happens between TX1 and TX2, a reclaimer detects and recovers pending work while `operation_key` prevents duplicate side effects on the partner side.

### 17.3. DB Writer Needs to Call a Confirmation API After Commit

Never call a confirmation API inside `ItemWriter.write(...)` assuming the DB transaction already committed; in chunk-oriented steps, the writer typically runs **before commit**. Instead:

- Write business state + outbox event within the same writer transaction.
- Let a dispatcher send the confirmation after commit.
- Have the consumer/partner deduplicate by event ID.
- Retry unsent events rather than rolling back and re-running the entire DB chunk due to post-commit network failures.

### 17.4. Short-Lived API Results

If quotes or tokens expire within seconds, prefetching the entire dataset before writing can cause responses to expire. Use **micro-batches/small snapshot windows**: fetch small groups outside transactions, persist versions/expiries in short transactions, and immediately process/commit ready groups. Define validity at **business commit time**, and retry expired items rather than consuming stale responses.

### 17.5. API Allows Strictly One Invocation

If the partner lacks idempotency support and the action is irreversible, “exactly once” via retries cannot be proven using local DB transactions alone. You need status-query protocols, callbacks with stable IDs, manual reconciliation, or partner contract updates. Never blindly retry a charge simply because an HTTP timeout occurred.

## 18. Runbook When Hikari Pool Saturates and Jobs Miss SLA

When `Hikari pending` climbs and the batch slows down, follow these steps in order:

1. Check **how many `JobExecution`s, `StepExecution`s, and worker pods** are running concurrently.
2. Measure Hikari active/idle/pending, connection acquire p95/p99, lock waits, and query durations.
3. Correlate traces between transaction begin/commit and HTTP call start/end; pinpoint where transactions wrap network calls.
4. Audit `@Transactional` on services/readers/processors/writers/tasklets and outer callers; check AOP proxies/self-invocation.
5. Inspect timeouts/retries/backoff: is an HTTP timeout holding a connection while retrying inside a transaction?
6. During an active incident, lower concurrency/admission per runbook to protect the DB instead of blindly increasing pool size.
7. Determine which external side effects may have already succeeded before retrying; check idempotency/correlation.
8. Fix boundaries toward short transactions + durable state/outbox or a separate enrichment phase.
9. Run fault injection after fixing: slow APIs, dropped responses, process crashes, and restarts.
10. Reconcile business outputs before resuming publish/downstream flows, then benchmark under peak load.

Never edit `BATCH_STEP_EXECUTION.STATUS` directly to `COMPLETED` to bypass rollbacks or inconsistent metadata; that hides bugs instead of resolving side effects.

## 19. Common Misconceptions

| Claim | Correction |
| --- | --- |
| “HTTP calls in `ItemProcessor` are unrelated to transactions.” | In standard chunk-oriented steps, the processor runs inside the chunk transaction cycle. |
| “Switching the processor to a tasklet removes the transaction.” | `TaskletStep.execute` is also normally wrapped by the transaction manager. |
| “`@Transactional` only affects SQL; HTTP is fine.” | HTTP delays commit; already-acquired DB resources can remain held. |
| “Spring transaction timeout cancels all HTTP calls.” | Does not automatically abort sockets/blocking calls. |
| “`NOT_SUPPORTED` always releases outer locks.” | Suspension does not commit the outer transaction or guarantee releasing resources. |
| “`REQUIRES_NEW` finishes the outer transaction.” | The outer transaction remains open and may even require another connection. |
| “Moving to remote chunking eliminates long transactions.” | Workers still have chunk transactions and can still make HTTP calls inside them. |
| “HTTP 200 means the local DB definitely committed.” | Remote success and local DB commit are two separate events. |
| “HTTP timeout means the partner did not process it.” | The response may have been lost after the side effect already occurred. |
| “An outbox gives exactly-once delivery on the broker.” | Outboxes usually require at-least-once publishing and consumer deduplication. |
| “Lease tokens prevent all duplicate POSTs.” | Tokens only fence local DB updates; they do not stop already-sent external side effects. |
| “Increasing Hikari pool fixes every bottleneck.” | Can worsen DB lock/IOPS contention; reduce transaction hold time first. |
| “`@Async` always puts HTTP outside DB transactions.” | If the caller awaits the result before commit or async effects are non-durable, issues remain. |
| “One long transaction is more consistent than many short ones.” | Across systems, DB transactions do not cover HTTP/APIs; use saga/outbox/idempotency. |
| “`COMPLETED` job proves zero duplicates.” | Reconcile by business keys and versions. |

## 20. Pre-Production Design Checklist

- [ ] Identified every reader/processor/writer/tasklet or service performing network I/O.
- [ ] No open DB transaction waits on HTTP/gRPC/broker latency.
- [ ] Measured transaction duration, JDBC connection hold time, and HTTP p95/p99 **separately**.
- [ ] HTTP connect/read/overall deadlines are finite; retries cover only suitable errors within a budget.
- [ ] External side effects use stable idempotency keys or a reconciliation plan.
- [ ] Claim/persist/outbox transactions are short with explicit error handling.
- [ ] Lease/fencing protects against stale workers; crash recovery and timeouts are tested.
- [ ] Non-transactional pollers are never invoked from an outer chunk/tasklet transaction.
- [ ] An immutable `READY`/snapshot source feeds downstream Spring Batch steps.
- [ ] Chunk reader/writer preserve checkpoints and transactions matched to datasources.
- [ ] `PENDING`/`IN_PROGRESS`/`READY`/`FAILED` states are separated, with tooling for stuck items.
- [ ] Transactional outbox + inbox/dedupe used when publishing messages after DB commit.
- [ ] DB/API connection pools and worker concurrency are budgeted across **the entire cluster**.
- [ ] Never use `REQUIRES_NEW`/`NOT_SUPPORTED` as band-aids for long outer transactions.
- [ ] Tested HTTP timeouts **both before and after remote side effects occur**.
- [ ] Tested worker crashes between claim/call/persist, lost leases, and stale results.
- [ ] Tested broker duplicates, `JobInstance` restarts, and output reconciliation.
- [ ] SLA includes processing, retries, validation/publish, and recovery headroom.

## 21. Self-Check Questions

1. Why is calling HTTP inside `ItemProcessor.process()` of a chunk-oriented step usually an anti-pattern when the API is slow?
2. Does `@Transactional(timeout=10)` automatically abort a blocking HTTP call at exactly 10 seconds?
3. What duration does Hikari `connectionTimeout` bound, and does it bound transaction lifetime?
4. If an outer transaction has already updated a row and then calls a `NOT_SUPPORTED` method to wait on HTTP, have the row locks been released?
5. Why does `REQUIRES_NEW` in a helper not end the outer transaction?
6. With 16 workers, each holding a JDBC connection for 25 ms DB + 400 ms HTTP, why can the DB show 16 busy connections despite low CPU?
7. An HTTP response times out after the partner already succeeded in charging. Should you retry the POST with a new request ID?
8. In the claim/call/persist model, where does the network call occur relative to the two transactions?
9. Why are a lease token and `WHERE lease_token = ?` needed when persisting responses?
10. Does a lease token guarantee a side-effecting API is never called twice?
11. Why is Spring Batch `ItemWriter` usually not the right place to publish “after commit” messages?
12. What does transactional outbox guarantee, and where is deduplication still needed?
13. When moving to remote partitioning, do HTTP calls inside a worker step automatically fall outside transactions?
14. What issue can occur with offset paging on a reader querying `WHERE status='READY'` while statuses change continuously?
15. At 1,000,000 items/hour and 0.4 s API latency, roughly how many average in-flight requests are needed per Little's law?
16. If API quota allows only 20 in-flight requests, can simply raising thread count achieve that throughput?
17. Which metrics indicate transactions are truly separated from HTTP waits?
18. Why is `JobExecution` `COMPLETED` insufficient to conclude business effects occurred exactly once?

**Answer hints:** (1) Processors usually execute inside chunk transactions, so API waits prolong transactions/locks/pool holds. (2) No; configure HTTP client timeouts/deadlines. (3) Time spent waiting to borrow a connection from the pool, not transaction lifetime. (4) Not necessarily; the outer transaction has not committed. (5) It only starts an independent transaction while the outer one stays open. (6) Connections can remain held across the network wait. (7) No; use a stable idempotency key or query transaction status. (8) After the claim commit and before starting the persist TX. (9) Prevents a stale worker from writing responses after another worker takes the lease. (10) No; remote side effects require idempotency. (11) Writers normally execute before chunk commit. (12) Business state + outbox are atomic in DB; broker delivery can repeat, so consumers need inbox/idempotency. (13) No, workers still have chunk transactions. (14) Paging result sets shrink/shift and can skip items. (15) Roughly 111–112. (16) No, under one request per item and fixed latency/quota. (17) Transaction/pool hold p99 does not track HTTP p99. (18) Must reconcile business IDs, versions, sums, and side effects.

## References

- [Spring Batch Reference — Chunk-oriented Processing](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing.html): reader, processor, writer, and commit interval.
- [Spring Batch Reference — Transaction Attributes](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/transaction-attributes.html): step transaction attributes.
- [Spring Batch Reference — Retry and Skip Logic](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/retry-logic.html): fault tolerance and retry in chunk-oriented steps.
- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): multi-threaded steps, partitioning, and remote models.
- [Spring Batch Reference — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/restart.html): `ItemStream`, checkpoints, and restarts.
- [Spring Framework Reference — Declarative Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html): `@Transactional`, propagation, and proxy boundaries.
- [Spring Framework Reference — Transaction Propagation](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-propagation.html): `REQUIRES_NEW`, `NOT_SUPPORTED`, and physical vs. logical transactions.
- [PostgreSQL Documentation — SELECT](https://www.postgresql.org/docs/current/sql-select.html): `FOR UPDATE SKIP LOCKED` and row locking.
- [HikariCP — About Pool Sizing](https://github.com/brettwooldridge/HikariCP/wiki/About-Pool-Sizing): why adding JDBC connections does not guarantee higher throughput.

**Key takeaway:** Never allow a database transaction **to stay open merely waiting on an unanswered HTTP/gRPC/broker call**. In Spring Batch, typical chunks/tasklets carry transaction boundaries, so network calls in readers/processors/writers can prolong DB resource holds and amplify retries. A safe design is **short DB transaction → out-of-transaction network call → short DB transaction**, reinforced with leases/fencing, idempotency, and snapshots/staging; for post-commit publishing, use **transactional outbox + inbox/dedupe**. Scale thread pools or JDBC pools only after clearly measuring bottlenecks, and always validate with fault injection and business reconciliation.
