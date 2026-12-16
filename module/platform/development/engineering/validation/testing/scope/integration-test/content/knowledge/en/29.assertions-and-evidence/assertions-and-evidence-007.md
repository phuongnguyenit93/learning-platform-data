# Snapshotting Database or Resource State for Diagnostics

## 1. When an Assertion Fails, What Actually Happened?

Consider an order confirmation integration test: the HTTP API returns `202 Accepted`, PostgreSQL stores the order as `PENDING` alongside an outbox row, Kafka delivers the event, the consumer handles inventory/payment, updates the order to `CONFIRMED`, and writes the Redis projection. The test waits 12 seconds and fails:

~~~text
ConditionTimeoutException:
Expected order.status = CONFIRMED
but was PENDING after 12 seconds.
~~~

This message tells us the **expectation** and the **last observed state**, yet leaves key questions unanswered: did the order commit, did the outbox dispatch, was the listener assigned, did the consumer roll back, did the payment simulator return 503, or is Redis stale? A test failure can be obscured further when `@AfterEach` wipes fixtures before a developer inspects them.

A **diagnostic snapshot** is a structured set of observations about the database and integrated resources at a relevant test moment, helping distinguish root causes without guessing from a single assertion line. The goal is neither dumping entire datasets nor replacing assertions with logs: snapshots serve to **diagnose why an assertion failed**.

This lesson belongs to the **Assertions and Evidence** chapter in the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module: learn to design integration tests verifying real interactions across APIs, services, databases, messaging, and external dependencies; practice JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build stable CI suites.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish assertions, observations, evidence snapshots, and diagnoses.
2. Select authoritative and projection sources to snapshot for each invariant.
3. Specify correlation IDs, snapshot windows, sources, consistency guarantees, and tenant scope.
4. Write read-only SQL/JDBC probes scoped by exact keys without dumping `SELECT *`.
5. Capture evidence on Awaitility timeouts, terminal failures, and before cleanup.
6. Distinguish absent data, stale data, and unavailable sources while preserving the original exception.
7. Read meaningful metadata from Kafka, Redis, RabbitMQ, object storage, and HTTP stubs.
8. Enforce time/row/byte budgets, redaction, and retention for CI artifacts.
9. Reconstruct timelines that diagnose retries, idempotency, concurrency, and transaction commits.
10. Recognize what a snapshot **cannot prove** about the full distributed history.

## 2. Running Example and Evidence Source Map

~~~mermaid
flowchart LR
    T[JUnit test] --> A[Order API]
    A --> DB[(PostgreSQL order + outbox)]
    DB --> R[Outbox relay]
    R --> K[(Kafka)]
    K --> C[Order consumer]
    C --> I[Inventory]
    C --> P[Payment HTTP stub]
    C --> DB
    C --> V[(Redis projection)]
    T --> E[Read-only evidence collector]
    E -.-> DB
    E -.-> K
    E -.-> P
    E -.-> I
    E -.-> V
~~~

Each test assigns distinct IDs:

~~~text
testRunId = it-X9
tenantId = T
requestId = K
orderId = O
eventId = E
paymentIntentId = P
sku = SKU-O
kafkaTopic = it.order.X9
consumerGroup = it.handler.X9
expected = CONFIRMED
~~~

A timeout snapshot might contain:

~~~text
order: O status=RESERVED version=2
outbox: E dispatchedAt=present retries=1
consumer: E lastError=PAYMENT_503 attempts=2
inventory: reservation=ACTIVE quantity=2
payment: intent P successfulCharges=0 requestAttempts=2
redis: O status=PENDING version=0
~~~

This points to a bottleneck in payment retries, yet **does not prove** Kafka processed end-to-end: outbox dispatched does not equal consumer business commit.

### 2.1. Which Test Needs Which Sources Snapshotted?

| Invariant/test | Observation sources | Question |
| --- | --- | --- |
| Durable HTTP acceptance | Response + PostgreSQL | Did the job/order/outbox commit? |
| Transaction rollback | Authoritative PostgreSQL | Does a row that should have rolled back exist? |
| Consumer idempotency | Consumer ledger + business DB | How many times was the event tried vs. effect applied? |
| No-double-charge | Stateful HTTP provider simulator | How many successful charges exist for intent P? |
| Inventory compensation | Reservation ledger/counter | Was stock genuinely released? |
| Cache convergence | Primary DB + Redis/read API | Where does the projection version stand? |
| Scheduled trigger | Job table | Are there duplicates per schedule occurrence? |
| Export artifact | Job row + object storage | Does SUCCEEDED have a readable file? |
| Authorization | Auth context + scoped business rows | Any cross-tenant side effects? |
| Cleanup | Owned DB rows/keys/topics | Any late writes or orphaned resources? |

**Collect only evidence answering the hypothesis under test**; never dump the whole system on every failure by default.

## 3. Assertions Differ from Observations and Root-Cause Conclusions

| Concept | Example | How used |
| --- | --- | --- |
| Assertion | `status == CONFIRMED` | Pass/fail criterion |
| Observation | One read returned `RESERVED` | Data at one point in time |
| Snapshot | Order + outbox + payment + timestamps | Collection of related observations |
| Diagnosis | "Payment retries may be stuck" | Hypothesis to cross-check |

A snapshot:

~~~json
{
  "scenario": "OrderConfirmationIT",
  "expected": "CONFIRMED",
  "order": {"id": "O", "status": "RESERVED", "version": 2},
  "payment": {"intent": "P", "successfulCharges": 0, "lastHttpStatus": 503}
}
~~~

does not know on its own whether `RESERVED` is wrong. If payment is retrying within its deadline, that state may be valid; if the business SLA expired without recovery, it may be a liveness failure.

### 3.1. Absent Rows Differ from Unreadable Rows

~~~text
ABSENT             query succeeded, 0 rows for exact key
PRESENT(...)       query succeeded, row read
ERROR(42P01)       SQL/migration error, table does not exist
UNAVAILABLE        datasource/network timeout
NOT_CAPTURED       snapshot policy skips this source
TRUNCATED          more rows existed beyond size cap
~~~

Never catch every `Exception` and return `Optional.empty()`, because that turns a connection failure into "order does not exist".

### 3.2. Snapshots Do Not Prove Full History

`PENDING → CONFIRMED → RESERVED` can happen rapidly between two reads. A final snapshot sees only `RESERVED`. Proving monotonicity or business effect counts requires audits/state-transition ledgers, database constraints, or fault-injection tests—not polling every 1 ms assuming you catch every state.

### 3.3. Distributed Snapshots Are Not Atomic

PostgreSQL is read at `t1`, Redis at `t2`, and the payment stub at `t3`. Workers may keep running between reads. Collectors must record the capture window and per-source timestamps; never claim it is an **atomic distributed transaction snapshot**.

## 4. Choosing Capture Timing During a Test Run

A multi-stage workflow passes through checkpoints:

~~~text
PREPARED       fixtures committed; dependencies ready
TRIGGERED      POST response/idempotency/orderId
ACCEPTED       job/order/outbox exists in committed DB
PROCESSING     last lightweight state from Awaitility
FAILED         terminal wrong state or bounded timeout
CAPTURED       detailed snapshots before cleanup
CLEANED        owned background work stopped, resources removed
~~~

Useful capture moments:

- **Before trigger:** fixtures and readiness to distinguish setup failures.
- **Right after accepted:** keep response headers, job/event IDs, minimal committed rows.
- **During polling:** retain the last immutable observation without querying ten systems every 100 ms.
- **On assertion failure:** snapshot relevant sources before cleanup.
- **After cleanup (when needed):** verify no test-owned rows/keys/tasks remain, kept separate from the original failure evidence.

### 4.1. Snapshot on Failure, Not on Every Poll

~~~text
Awaitility every 200ms:
    SELECT status, version WHERE tenant_id=T AND id=O
    save lastOrderSnapshot

On timeout:
    read order + outbox + processed events
    read payment provider journal
    read Redis projection
    optionally read Kafka broker/consumer diagnostics
~~~

Running 15 SQL queries and 5 admin calls on every poll makes the observer slow down the system and trigger timeouts through diagnostics themselves.

### 4.2. Snapshot Before Cleanup

If `@AfterEach` deletes tables/Redis keys before `TestWatcher` runs, vital evidence vanishes. Capture in a conditional catch/finally right before cleanup, or design explicit JUnit extension/lifecycle ordering. Never assume every extension callback runs before `@AfterEach`.

### 4.3. Timeout Does Not Stop Workers

Awaitility timing out does not stop the Kafka consumer. State can still mutate mid-capture; if a test-owned worker has a checkpoint pause for stable snapshots, mark the snapshot as **captured after intervention**. Never stop shared Spring contexts or brokers used by parallel tests.

## 5. Standards for a Useful Evidence Snapshot

A snapshot must provide:

- **Scope:** exact `tenantId + orderId/jobId/eventId`, avoiding whole-table reads.
- **Provenance:** source name, database/schema, primary/replica, broker/consumer group.
- **Capture window:** start/end UTC and elapsed test deadline; never call it an atomic point in time.
- **Read-only:** never mutate, ack messages, enqueue, flush caches, or resend.
- **Consistency:** explicit transaction isolation and cross-resource caveats.
- **Bounded cost:** SQL timeouts, max rows/bytes, and total collector budget.
- **Deterministic order:** `ORDER BY` and normalized timestamps/NULLs.
- **Redaction:** allowlisted fields; never emit raw payloads, secrets, or PII.
- **Causal linkage:** correlation IDs across HTTP, DB, broker, and providers.
- **Fault tolerance:** report unavailable sources explicitly without masking the root failure.
- **Retention:** test-only diagnostics governed by CI artifact policies.

Example envelope:

~~~json
{
  "schemaVersion": 1,
  "testRunId": "it-X9",
  "condition": "order O becomes CONFIRMED",
  "capturedAtStartUtc": "2026-12-12T04:00:01Z",
  "capturedAtEndUtc": "2026-12-12T04:00:02Z",
  "sources": {
    "postgres.orders": {"state": "OK", "rows": 1},
    "postgres.outbox": {"state": "OK", "rows": 1},
    "redis.projection": {"state": "UNAVAILABLE", "code": "READ_TIMEOUT"},
    "kafka.consumer": {"state": "NOT_CAPTURED"}
  }
}
~~~

Missing sources report `NOT_CAPTURED` instead of guessed values. A collector stays useful when Redis fails while PostgreSQL remains readable.

## 6. Schema and Focused SQL Probes by Business Key

Illustrative PostgreSQL schema (not a universal migration):

~~~sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    request_id UUID NOT NULL,
    status VARCHAR(24) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (tenant_id, request_id)
);

CREATE TABLE order_outbox (
    event_id UUID PRIMARY KEY,
    aggregate_id UUID NOT NULL REFERENCES orders(id),
    tenant_id UUID NOT NULL,
    event_type VARCHAR(80) NOT NULL,
    dispatched_at TIMESTAMPTZ,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    last_error_code VARCHAR(80),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id UUID NOT NULL,
    order_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (consumer_name, event_id)
);
~~~

### 6.1. Order Row and Version

~~~sql
SELECT id, tenant_id, status, version, updated_at
FROM orders
WHERE tenant_id = :tenantId
  AND id = :orderId;
~~~

`version` catches stale reads; `updated_at` shows the last application update, though it is **not** a reliable PostgreSQL commit timestamp in every architecture.

### 6.2. Outbox Pending/Dispatched/Retries

~~~sql
SELECT event_id, event_type, dispatched_at,
       attempt_count, last_error_code, created_at
FROM order_outbox
WHERE tenant_id = :tenantId
  AND aggregate_id = :orderId
ORDER BY created_at, event_id
LIMIT 20;
~~~

`dispatched_at` usually only marks when the relay sent per implementation, **not** that the consumer processed the event. Record total count or `truncated=true` when limiting results so extra events aren't silently dropped.

### 6.3. Consumer Processing Ledger

~~~sql
SELECT consumer_name, event_id, order_id, processed_at
FROM processed_events
WHERE order_id = :orderId
  AND event_id = :eventId
ORDER BY consumer_name
LIMIT 20;
~~~

A ledger row does not prove an external charge occurred once if the side effect lives outside the ledger transaction. A missing ledger row also does not prove the consumer never read the record (it might have crashed before commit).

### 6.4. Duplicates by Idempotency Key

~~~sql
SELECT COUNT(*) AS order_count
FROM orders
WHERE tenant_id = :tenantId
  AND request_id = :requestId;
~~~

Counting by request key catches duplicate orders carrying different `orderId`s, which querying only the first returned `orderId` would miss. Use indexes and exact keys; never run database-wide `COUNT(*)`.

### 6.5. Never Use `SELECT *` or Raw Event Payloads

Columns containing emails, tokens, customer addresses, payment details, signed URLs, or raw JSON may appear in `SELECT *`. Evidence collectors should enforce an **allowlist**: status, version, error codes, attempt counts, safe IDs, and payload length/schema version/hash if needed (noting hashes are not absolute anonymization for guessable inputs).

## 7. Single Read Transaction Across Multiple PostgreSQL Tables

When inspecting `orders`, `order_outbox`, and `processed_events` in **one consistent state within the same PostgreSQL database**, use a `REPEATABLE READ READ ONLY` transaction:

~~~sql
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY;
SET LOCAL statement_timeout = '1000ms';

SELECT id, status, version, updated_at
FROM orders
WHERE id = :orderId AND tenant_id = :tenantId;

SELECT event_id, dispatched_at, attempt_count, last_error_code
FROM order_outbox
WHERE aggregate_id = :orderId AND tenant_id = :tenantId
ORDER BY created_at, event_id
LIMIT 20;

SELECT consumer_name, processed_at
FROM processed_events
WHERE order_id = :orderId AND event_id = :eventId
ORDER BY consumer_name
LIMIT 20;

COMMIT;
~~~

In PostgreSQL, queries within one `REPEATABLE READ` transaction see the same MVCC snapshot once established; later commits do not leak between SELECTs. This prevents observing order version 3 while the outbox query reads committed version 4 and misleading investigators.

### 7.1. Read-Only Does Not Freeze the System

This transaction does not lock all writers or freeze Kafka/Redis/payment providers. Other workers can still commit changes after the snapshot. Record `source=postgres-primary`, `isolation=REPEATABLE_READ`, `readOnly=true`, and `capturedAt`; never call it a distributed snapshot.

### 7.2. Do Not Hold Transactions Open Too Long

Long-running transactions hold MVCC snapshots, delaying dead-tuple cleanup, tying up connection pools, creating contention, or blocking DDL. Snapshot probes need tight budgets, indexed filters, row limits, and quick completion. `READ ONLY` does not make a massive `SELECT` or bad join lightweight.

### 7.3. Use Connections/Transactions Independent of the Test

A test method annotated `@Transactional` can hold uncommitted fixtures. If the collector shares that transaction/session, it sees uncommitted rows invisible to workers on other threads. For background integration tests, query committed state via a separate connection/transaction—e.g., `TransactionTemplate` with `REQUIRES_NEW` propagation when appropriate and read-only `JdbcTemplate` queries.

### 7.4. Spring `readOnly` Flag Is Not an Absolute Guarantee

`@Transactional(readOnly=true)` or `TransactionTemplate.setReadOnly(true)` serves as a hint/optimization that drivers/transaction managers may pass to the database; enforcement varies by stack. For strict read-only diagnostics, use a SELECT-only database role or verified `READ ONLY` transactions paired with query allowlists. Never rely solely on an annotation name to guarantee the collector cannot mutate.

## 8. JDBC Snapshots: Immutable Data and SQL Parameter Binding

Probes should return **small, immutable DTOs**, never managed JPA entities. Example:

~~~java
public record OrderDbSnapshot(
    UUID tenantId,
    UUID orderId,
    String status,
    long version,
    Instant updatedAt
) {}

public record OutboxDbSnapshot(
    UUID eventId,
    String eventType,
    boolean dispatched,
    int attempts,
    String lastErrorCode
) {}
~~~

Read-only repository:

~~~java
public final class OrderEvidenceDao {
    private final JdbcTemplate jdbc;

    public OrderEvidenceDao(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public Optional<OrderDbSnapshot> order(
            UUID tenantId, UUID orderId) {

        List<OrderDbSnapshot> rows = jdbc.query("""
            SELECT tenant_id, id, status, version, updated_at
            FROM orders
            WHERE tenant_id = ? AND id = ?
            """,
            (rs, n) -> new OrderDbSnapshot(
                rs.getObject("tenant_id", UUID.class),
                rs.getObject("id", UUID.class),
                rs.getString("status"),
                rs.getLong("version"),
                rs.getTimestamp("updated_at").toInstant()),
            tenantId, orderId);

        return rows.stream().findFirst();
    }
}
~~~

This is a Java/JDBC lesson fragment requiring imports, a datasource bean, and schema migrations. `?` parameter binding prevents SQL concatenation of raw user inputs. For `List` results where invariants forbid duplicates, never hide duplicates with `findFirst()`; check cardinality explicitly by business key.

### 8.1. Why Avoid JPA `entity.toString()`?

An entity can:

- Lazy-load relationships during formatting.
- Contain password hashes, emails, payment details, or signed URLs.
- Mutate via dirty tracking/mutable fields.
- Throw `LazyInitializationException` when detached.
- Cause circular references during stringification/serialization.

Snapshot DTOs hold only safe diagnostic fields with clear semantics. When relationships are needed, write explicit queries for them by exact ID.

### 8.2. Ensure Deterministic Result Ordering

~~~sql
SELECT event_id, event_type, created_at, dispatched_at
FROM order_outbox
WHERE aggregate_id = :orderId
ORDER BY created_at, event_id
LIMIT 25;
~~~

`ORDER BY created_at, event_id` gives snapshots stable ordering even when timestamps collide. Without `ORDER BY`, databases return rows in shifting physical order, creating noisy diffs. `LIMIT 25` is a sample; when more rows exist, emit `truncated=true` or `totalCount` if the count query is cheap.

### 8.3. Why Separate Read Errors from `ABSENT`?

A collector doing:

~~~java
try {
    return Optional.of(jdbc.queryForObject(sql, mapper, id));
} catch (Exception ignored) {
    return Optional.empty(); // WRONG
}
~~~

turns `BadSqlGrammarException`, `CannotGetJdbcConnectionException`, and `DataAccessResourceFailureException` into "no order exists". A better design returns typed outcomes such as `PRESENT/ABSENT/UNAVAILABLE/ERROR` with sanitized `errorCode`. `EmptyResultDataAccessException` can map to `ABSENT` on single-row queries; **other exceptions must never be treated as absence**.

## 9. Snapshotting Multiple Sources Over a Time Window

A collector may read sequentially:

~~~text
capture start = t0 UTC
  PostgreSQL: orders/outbox/processed ledger at t1
  HTTP payment simulator ledger at t2
  Redis projection version at t3
  Broker group metadata at t4
capture end = t5 UTC
~~~

Without a global transaction, each source needs:

- Non-sensitive `sourceName` and endpoint alias.
- `capturedAtUtc` or probe start/end interval.
- `status=OK/ABSENT/UNAVAILABLE/ERROR/NOT_CAPTURED`.
- A bounded/redacted `value`.
- `elapsedMs` and safe error type/code.
- `truncated`/sample limit if applicable.

### 9.1. Non-Simultaneous Data Must Be Described Accurately

At `t1` the order is PENDING, at `t2` payment SUCCEEDED, at `t3` the order is CONFIRMED. Printing `order=PENDING` and `payment=SUCCEEDED` in one table does not necessarily indicate permanent inconsistency: a worker simply progressed between probes. Reports must support **timeline interpretation** rather than stamping one timestamp over every field.

### 9.2. Do Not Let One Failing Resource Block Small Evidence from Others

If Redis is down, the Redis probe may time out. The collector must not discard already-gathered PostgreSQL evidence. Configure per-source timeouts/circuit breakers, collect best-effort within a small overall budget, and report partial status:

~~~text
postgres.orders=OK(CONFIRMED,v3)
postgres.outbox=OK(dispatched=1)
redis.projection=UNAVAILABLE(READ_TIMEOUT)
payment.stub=OK(successfulCharges=1)
broker.group=NOT_CAPTURED
~~~

The Redis error might explain why the API returned stale reads, while unavailable evidence stays marked unavailable rather than guessed.

### 9.3. Separate Human-Readable Summaries from Machine-Readable Output

A standardized JSON record supports CI diffing/summarization; a short text summary helps developers read immediately. Generate both from the same sanitized DTO rather than letting two reporters pick different fields and emit conflicting conclusions.

## 10. Awaitility: Keep Last Observation, Snapshot on Timeout

Do not snapshot every source on every poll. JUnit 5 example:

~~~java
AtomicReference<OrderDbSnapshot> last =
    new AtomicReference<>();
AtomicInteger observations = new AtomicInteger();

try {
    await("order O becomes CONFIRMED")
        .atMost(Duration.ofSeconds(12))
        .pollInterval(Duration.ofMillis(200))
        .untilAsserted(() -> {
            OrderDbSnapshot current =
                evidenceDao.order(tenantId, orderId)
                    .orElse(null);

            last.set(current);
            observations.incrementAndGet();

            assertThat(current).isNotNull();
            assertThat(current.status())
                .isEqualTo("CONFIRMED");
        });
} catch (ConditionTimeoutException timeout) {
    EvidenceSnapshot captured =
        collector.captureBestEffort(
            tenantId, orderId, eventId);

    throw new AssertionError(
        formatter.safeSummary(
            "CONFIRMED", last.get(),
            observations.get(), captured),
        timeout);
}
~~~

`collector`, `formatter`, and `EvidenceSnapshot` are test-app classes to implement, not built into Awaitility. Capture requires per-source and overall diagnostic deadlines. Skip `collector.capture()` on happy paths when unnecessary.

### 10.1. `AtomicReference` for Cross-Thread Visibility

Awaitility can evaluate conditions on another thread depending on configuration/version. `AtomicReference` and `AtomicInteger` ensure the test thread safely reads the last observation after timeout. Hold only immutable DTOs, never mutable/lazy entity references.

### 10.2. Fail Fast on Wrong Terminal States

If a job transitions to `FAILED` or an order becomes `CANCELLED` unexpectedly, `untilAsserted` checking `status == SUCCEEDED` would keep retrying until the deadline despite being terminal. Throw a dedicated fail-fast exception or use your Awaitility version's `failFast` support. Preserve the error code instead of emitting a generic timeout.

### 10.3. Same-Transaction Polling Can Read Stale State

If a JUnit test method holds a long transaction or repeatable-read persistence context, polling a repository can repeatedly return the same `PENDING` row. Meanwhile a collector on another transaction sees `CONFIRMED`—that **contradiction indicates the test observer is flawed**, not necessarily the worker. Record transaction scope/source in diagnostics to catch this.

## 11. Preserve the Original Assertion Error If the Collector Fails

Collectors can hit connection refused, pool exhaustion, Kafka admin timeouts, or credential errors. **Never let evidence-collection errors replace the primary failure.**

Lightweight pattern:

~~~java
static void attachEvidence(
        Throwable original,
        Supplier<String> safeCapture) {

    try {
        String summary = safeCapture.get();
        original.addSuppressed(
            new EvidenceNoteException(summary));
    } catch (Exception probeFailure) {
        original.addSuppressed(
            new EvidenceNoteException(
                "Evidence unavailable: " +
                probeFailure.getClass().getSimpleName()));
    }
}
~~~

`EvidenceNoteException` can be an internal secret-free exception; JUnit reporters render suppressed exceptions differently, so some suites also need dedicated logs/attachments. Never swallow `Throwable` carelessly or run unbounded diagnostic probes.

### 11.1. Snapshots Explain Failures; They Never Flip Results

If Awaitility times out and the collector sees `CONFIRMED` milliseconds later, the test **still timed out**. Evidence notes the state converged past the deadline so latency/sampling can be investigated—never flip it to PASS.

### 11.2. Failure Snapshots Are Not Fault Injection

Seeing 2 successful charges in an HTTP provider stub is crucial evidence. Yet proving a lost-response bug caused the double charge requires a separate test actively injecting a fault point and logging attempt history. Collectors must never send extra requests to "re-check" and risk creating new side effects.

### 11.3. Do Not Lose Diagnostics When Cleanup Fails

If `@AfterEach` cleanup also throws, preserve the original assertion cause and record the cleanup failure as a suppressed exception or separate log; never let cleanup exceptions bury the entire evidence snapshot. Snapshot before cleanup, and never hide cleanup errors since subsequent tests may inherit dirty data.

## 12. JUnit Lifecycle: Capture at the Right Moment Instead of Relying Solely on `TestWatcher`

One option is a `try/catch` right around the assertion:

~~~java
@Test
void orderIsEventuallyConfirmed() {
    UUID orderId = submitOnce();
    try {
        awaitBusinessState(orderId);
    } catch (AssertionError failure) {
        attachEvidence(failure,
            () -> collector.captureSafe(orderId));
        throw failure;
    } finally {
        stopOwnedBackgroundWork();
        cleanupOwnedFixture(orderId);
    }
}
~~~

This is a **skeleton**: real test code should guard non-`AssertionError` exceptions when needed, isolate/catch cleanup errors in `finally` so they don't mask primary failures, and ensure `stop/cleanup` produce no business side effects. The example emphasizes capturing **before** resource teardown.

### 12.1. When to Use JUnit Extensions

Reusable extensions can automate evidence capture on test failures, provided you understand `BeforeEach/AfterEach/AfterTestExecution/TestWatcher` callback ordering and extension registration in your JUnit version. A `TestWatcher` may execute after `@AfterEach` has already cleaned up, so never rely on it alone assuming DB fixtures remain intact. `AfterTestExecutionCallback` or explicit catches near awaits capture before `@AfterEach` depending on extension ordering. Never assume exceptions thrown inside `TestWatcher` automatically fail tests.

### 12.2. Capture Paths When Tests Do Not Use Awaitility

If a `MockMvc` assertion, SQL unique constraint, Kafka future, or object storage HEAD fails, you still need a capture hook. Use a reusable `withEvidence(scope, operation)` wrapper preserving the original exception, or a pre-cleanup extension—never force every failure to flow through Awaitility timeouts just to be recorded.

### 12.3. Do Not Blindly Wrap Setup in the Same Heavy Capture

If the container never started or Flyway migrations failed, querying 20 tables will only add noise. **Environment readiness** failures need different evidence (container state, migration errors, datasource URL alias) from **business assertion** failures (rows, versions, outbox, consumer ledgers).

## 13. PostgreSQL Locks, Blocking, and Timeouts: Capture When Transactions Are Suspected

If an order stays unchanged for 12 seconds, a worker may be blocked on a database lock. Useful evidence includes:

- Last business status/version.
- Consumer wait/timeout exceptions.
- Transaction/connection pool metrics.
- PostgreSQL wait events or backend activity if the test role has privileges.
- Lock metadata scoped to relevant backends/connections (never dump every session).

Selective read-only query example (subject to PostgreSQL privileges/version):

~~~sql
SELECT pid, state, wait_event_type, wait_event,
       backend_type, xact_start
FROM pg_stat_activity
WHERE datname = current_database()
  AND pid <> pg_backend_pid()
ORDER BY xact_start NULLS LAST, pid
LIMIT 30;
~~~

Exclude the raw `query` column because SQL text can expose literals/PII, and do not claim completeness if stats permissions are restricted. Because `pg_stat_activity` spans the whole database, enforce strict scoping rules in shared multi-tenant setups; **skip capturing it** if it risks exposing other tests' activity.

### 13.1. Connection Pool Exhaustion Differs from Application Deadlock

If the collector cannot acquire a connection because the pool is exhausted, `pg_stat_activity` queries will fail too. Capture HikariCP active/idle/pending metrics or existing datasource health instead of endlessly opening connections to "debug". If using a small test-only diagnostic datasource, ensure it can never accidentally point to production.

### 13.2. Lock Snapshots Are Instantaneous

Seeing `wait_event=Lock` at capture time does not prove a permanent deadlock; the transaction might proceed immediately afterward. Diagnosing stuck workers requires combining duration, repeated safe samples, DB timeouts/error codes, and transaction traces. Never write a test oracle claiming "lock seen = fail" when locking is expected concurrency behavior.

## 14. Kafka: Broker State Does Not Equal Business Completion

When a Kafka integration test times out, separate three milestones:

~~~text
Producer send future completed
  != Consumer received event
  != Consumer DB transaction committed
~~~

A snapshot might record:

~~~text
topic=it.order.X9
partition=0
recordOffset=42       (producer ACK metadata)
group=it.handler.X9
consumerAssigned=true
committedOffset=43    (broker-reported)
endOffset=44
consumerLedger(E)=PRESENT
businessState(O)=RESERVED
~~~

`committedOffset`/lag alone does not prove the handler committed the business DB: a consumer committing offsets before DB writes is a classic bug to catch. Conversely, if DB committed before offset commit, the event may replay. Verify business effects in DB/provider ledgers.

### 14.1. Capturing Broker Metadata via `AdminClient`

Use `AdminClient` with bounded timeouts to read topic existence, partitions, consumer group members/assignments, and committed offsets. Scope strictly to test-owned topics/groups; avoid listing all topics/groups across a shared cluster.

Never spin up an observer `KafkaConsumer` with the **same group ID** as the service handler: it triggers rebalances and steals partition assignments. When inspecting raw broker records, use a distinct group and explicit offset policy; when only business outcomes matter, querying the DB event ledger is more meaningful and less intrusive.

### 14.2. Kafka ACK and Outbox Dispatched Still Do Not Mean DONE

Producer ACK means the broker accepted the send per config. `dispatched_at` in the outbox means the relay recorded its send checkpoint per implementation. Neither implies consumer business commit. If E was sent yet `processed_events` is empty and the order remains PENDING, inspect listener readiness, deserialization, transaction rollbacks, and retries/DLT.

### 14.3. Broker Logs Are Not Payload Dumps

Never capture raw Kafka event payloads containing emails, addresses, access tokens, or payment details. Typically you only need `eventId`, `eventType`, `schemaVersion`, partition/offset, and safe error codes. Payload fingerprints/hashes can still leak data on small input domains; treat them as sensitive per policy.

### 14.4. Kafka Producer Failures Must Be Classified Properly

If `kafkaTemplate.send(...).get(...)` fails, that is a transport/trigger failure, not a slow consumer. Capture the exception class, sanitized topic name, correlation ID, and Testcontainers broker readiness. Do not poll downstream business outcomes as if the record definitely sent.

## 15. RabbitMQ: Observe Queues Without Stealing Deliveries

A RabbitMQ snapshot might contain:

~~~text
queue=it.orders.X9
messagesReady=0
messagesUnacked=1
consumers=1
deadLetterCount=0
lastHandlerError=DB_CONFLICT
~~~

`messagesReady=0` does not mean business finished: messages may be unacked, dead-lettered, or misrouted. `consumerCount=1` does not prove handlers committed.

### 15.1. Never Use `basicGet` on a Service Queue

~~~java
GetResponse msg =
    channel.basicGet("orders-consumer-queue", false);
~~~

This is a **consuming action**. Even without ACK, the message is delivered to the observer instead of the service listener, and requeueing alters timing. Snapshot using read-only RabbitMQ management metrics/APIs, DB business state, or app-owned completion probes.

### 15.2. Retries/DLT by Event ID

To check whether E landed in a DLT, read retry/audit tables or scoped management metrics; never destructively consume from a shared DLT. If a test owns a private queue and consumes after workers finish, document it explicitly as an **inspection test action**, not a passive read-only snapshot.

## 16. Redis: Value, Version, TTL, and Absent vs. Unavailable

For a test-owned cache key:

~~~text
order-view:{tenantId}:{orderId}
~~~

A probe might read:

~~~redis
TYPE order-view:{T}:{O}
GET order-view:{T}:{O}
PTTL order-view:{T}:{O}
~~~

`GET` applies only to string keys; if the app uses HASH/JSON/custom serializers, use the matching read command. Never print raw values containing customer data; decode status/version safely.

| `PTTL` | Interpretation |
| --- | --- |
| Non-negative number | Approximate remaining milliseconds |
| `-1` | Key exists with no expiry |
| `-2` | Key does not exist |
| ERROR/UNAVAILABLE | Command or connection error; not absent |

A key can expire between `GET` and `PTTL`, so two separate reads do not form an atomic snapshot. When simultaneous observation on one Redis server is required, use an audited read-only Lua script or suitable protocol—never claim sequential pipelines are atomic transactions.

### 16.1. Never Use `KEYS *` or `FLUSHDB`

`KEYS *` scans the entire keyspace and can block/overload Redis. `FLUSHDB` wipes data and has no place in a collector. Read exact fixture-owned keys only. Bounded `SCAN` still does not create an atomic keyspace snapshot and should not run on every poll.

### 16.2. DB Right, Redis Stale

~~~text
Primary PostgreSQL: order=CONFIRMED version=3
Redis:             order=RESERVED version=2 ttl=15000ms
HTTP read API:     order=RESERVED version=2
~~~

This evidence supports a projection/cache-lag hypothesis, though whether it is a defect depends on eventual consistency, read-your-writes, or monotonic-read SLAs. If APIs read replicas, understand routing and replication lag.

### 16.3. Cache Serialization Errors Differ from Missing Keys

If `GET` returns bytes that fail to decode, record `PRESENT_UNREADABLE`/`ERROR(DESERIALIZATION)`, serializer version, and safe payload size. Never probe other tenants' keys when missing, and never map deserialization errors to `ABSENT`.

## 17. HTTP Provider Simulators: Attempts Differ from Business Effects

A payment intent may be called twice after a client timeout yet charge only once:

~~~text
paymentIntent=P
httpRequestAttempts=2
successfulCharges=1
providerChargeReference=CR-1
firstAttempt=charge-committed-response-lost
secondAttempt=existing-charge-returned
~~~

Snapshot a stateful simulator ledger by `paymentIntentId`/idempotency key rather than only running Mockito verify on request counts. If local PostgreSQL records 1 charge while the simulator records 2, the business invariant broke.

### 17.1. Read-Only Inspection API

~~~java
public record PaymentEvidence(
    UUID intentId,
    int requestAttempts,
    int successfulCharges,
    String lastSafeOutcome
) {}

PaymentEvidence snapshot =
    paymentSimulator.snapshot(intentId);
~~~

`snapshot` is a project-built test-only API, not a built-in WireMock method. The simulator must perform atomic state reads/copies if requests may still be concurrent, avoiding internally inconsistent counts.

### 17.2. Never Drain Request Journals Destructively

`MockWebServer.takeRequest()` blocks and removes items from the recorded queue; if a collector calls it, assertions can miss items or block. Capture using a non-destructive test-owned recorder or controlled snapshot API. WireMock request journals can be filtered by correlation header while respecting size caps, retention, and sanitization.

### 17.3. Never Call `POST /charges` to "Check"

Collectors should only call `GET status/by-intent` if allowed by contract, or inspect the stub journal. Repeating `POST /charges` risks creating new side effects. A gateway timeout never proves whether the provider charged: rely on an authoritative simulated provider ledger or reconciliation semantics.

## 18. Object Storage: Job `SUCCEEDED`, Yet Does the File Exist?

An export job returns `SUCCEEDED` with an object key. The snapshot cross-checks DB and storage:

~~~text
jobId=J status=SUCCEEDED
resultKey=reports/T/J/result.csv
objectHEAD.exists=false
~~~

If the contract says `SUCCEEDED` means a downloadable file exists, this is clear evidence of inconsistency. Use MinIO Testcontainers, an S3-compatible emulator, or a stateful local storage stub.

### 18.1. `HEAD`/Bounded Reads, Never Full Downloads

Probes should use the exact object key to read existence, size, content type, and contracted ETag/checksum; if sampling file contents, enforce byte ranges and redaction. Never list whole buckets or pull gigabyte files into CI logs. `ETag` is not always the content MD5 under multipart/encryption, so check checksums only when provider/app semantics are clear.

### 18.2. Object Existence Does Not Prove Business Correctness

A CSV artifact may exist yet contain another tenant's data. Metadata snapshots verify readiness; business content and authorization assertions remain separately required. `HEAD` never substitutes for download security tests.

### 18.3. Upload Succeeded While DB Still Marked Failed/Running

When upload finished before DB recorded the result reference, snapshots see an orphaned/temporary object alongside `RUNNING`. That can be a valid recovery window if retries/reconcilers clean or link it; do not assume a permanent bug from a single instant. Snapshot attempts, result state, and object key to diagnose.

## 19. Testcontainers: Container Running Differs from Dependency Ready

When a Testcontainers integration test fails, capture health/readiness of **test-owned** resources—never deduce protocol readiness from `container.isRunning()` alone:

~~~text
postgres:
  containerRunning=true
  JDBC healthy=true
  Flyway migrationsApplied=true
kafka:
  containerRunning=true
  topicPresent=true
  listenerAssigned=false
redis:
  containerRunning=true
  ping=OK
paymentStub:
  endpointListening=true
  providerJournalEntries=2
~~~

If the Kafka process runs while the listener lacks partition assignments, that is a readiness/ordering issue rather than necessarily a consumer business-logic bug. Capturing container lifecycle alongside app readiness separates them.

### 19.1. Bounded Logs

`container.getLogs()` can return massive output and embed secrets. Attach a test-owned bounded log collector/ring buffer from container start, retaining only recent relevant safe lines. When pulling tail logs post-failure, enforce time, byte, and line limits plus redaction. Never turn failure handlers into jobs downloading hundreds of MBs of Docker logs.

### 19.2. Do Not Treat "Processed" Logs as DB Commits

A consumer can log "processed E" before committing, then roll back. Committed DB ledger/row snapshots remain the proof of outcome. Logs reveal stack traces, thread names, retries, and deserialization errors, not oracle truth.

### 19.3. Credentials and Endpoint Aliases

Never print JDBC URLs containing passwords or sensitive query parameters; use `postgres-testcontainer` aliases, sanitized database/schema names, and container image/version tags (where permitted by policy). Never copy keystores or secret files out of containers. Diagnostic commands must be read-only with timeouts; never let helpers execute arbitrary shells on production-like infrastructure.

### 19.4. Context Cache and Stale Ports

If a static JUnit `@Container` stops after a class while Spring TestContext reuses a cached `ApplicationContext` pointing at old ports, subsequent tests fail with connection refused. Snapshots should record dependency endpoint aliases, container running states, context identity, and source errors. Fix container/context lifetimes rather than bumping timeouts as a workaround.

## 20. Read APIs: Reconciling HTTP Responses with Databases/Projections

A DB snapshot might show the source is right while the test still fails due to Spring MVC filters, caches, or authorization:

~~~text
GET /api/tenants/T/orders/O
expected: HTTP 200 CONFIRMED v3
actual:   HTTP 200 RESERVED v2
primaryDB: CONFIRMED v3
Redis:     RESERVED v2
~~~

Useful HTTP evidence:

- Route template and sanitized path parameters.
- Status code and safe response fields `status/version/orderId`.
- Correlation/trace ID.
- Descriptive expected tenant/actor role, never raw JWTs.
- Cache/ETag/version headers when contracted.
- Response exception class/error code on 4xx/5xx.
- Read-source hint (primary/replica/cache) if instrumented.

### 20.1. GET Probes Must Be Truly Read-Only

A status GET might unintentionally trigger refresh jobs or payment retries. If a read endpoint has side effects, repeated probes distort the workload under investigation. Pick a dedicated read-only diagnostic query, or test API refresh side effects separately. Never use an HTTP POST as a "probe".

### 20.2. 404 Does Not Mean Database `ABSENT`

If an API reads an eventual projection, HTTP 404 can occur prior to materialization. Primary DB having the row while Redis lacks the key and the API returns 404 is a clear snapshot; contract deadlines decide pass/fail. On 403, never blindly retry for 30 seconds as if eventual when the actor should already have permission; capture safe authorization context and fail fast.

### 20.3. Cross-Tenant Evidence Is a Security Risk

Even when a test role holds global DB privileges, collectors must query strictly by the fixture's `tenantId`. Never dump the whole database to "hunt for the order ID" in multi-tenant setups. A thorough error report exposing another tenant's PII is a data breach.

## 21. Snapshotting State When a Concurrency Test Fails

Suppose two HTTP requests with the same `tenantId + idempotencyKey` run concurrently through a barrier. Expect one committed order. On failure:

~~~text
testRun=X9 tenant=T idempotencyKey=K
POST attempts=2 (barrier synchronized)
ordersByKey=2        // Cardinality violation
orderIds=[O1,O2]
outboxEventsByKey=2
paymentSuccessfulCharges=1
~~~

For concurrency failures, **counts + bounded samples** are usually far more informative than method-call logs.

### 21.1. Snapshot After Actors Settle

If transaction B hasn't committed yet, DB `count=1` mid-race proves nothing about invariant safety. Wait for all futures/transactions to complete or explicitly tag `capturePhase=DURING_RACE`. Mid-race snapshots help debug locks, but must never be interpreted as final business outcomes.

### 21.2. Use Authoritative Sources for Counters and Ledgers

No-oversell checks must reconcile reserved counters against `SUM(quantity)` of `ACTIVE` reservations. Within one PostgreSQL instance, snapshot both in the same read-only transaction. Across services, record separate capture timestamps. Reading only `counter=1` misses a ledger containing two reservations if a counter update was skipped.

### 21.3. Never Snapshot with `SELECT ... FOR UPDATE`

A diagnostic `SELECT ... FOR UPDATE` locks rows and alters race execution order, hiding the bug or introducing deadlocks. Use MVCC read-only queries; when stable checkpoints are needed, coordinate test-owned workers with latches/barriers and record `paused=true` in metadata.

### 21.4. Committed State Differs from Uncommitted Attempts

If the second concurrent request inserts and then rolls back on a unique constraint, final DB `count=1` while logs show two insert attempts. That is often correct behavior. Snapshots should distinguish `attempt_count` from `committed_row_count` rather than claiming double-creation merely because a repository method ran twice.

## 22. Before/After Snapshots: Diffing by Invariant

Take a baseline after seeding fixtures (before triggering) and another after outcome or failure:

| Fact | Before | After | Meaning |
| --- | --- | --- | --- |
| Orders for request K | 0 | 1 | One committed order |
| Outbox events for order O | 0 | 1 | One durable intent created |
| Processed ledger E | 0 | 1 | Consumer ledger committed |
| Inventory ACTIVE qty for O | 0 | 2 | 2 units reserved |
| Provider successful charges P | 0 | 1 | One business charge |
| Projection version | ABSENT | 3 | Read model at v3 |

### 22.1. Baselines Must Share the Exact Same Definition/Scope

Comparing a global before-count against a tenant-scoped after-count makes diffs meaningless. Every field needs the same source, query semantics, filters, and units. Capture the baseline **after fixtures commit** so fixture setup isn't counted as a trigger side effect.

### 22.2. Diffing Two Points Does Not Prove "Never Bad"

Before `charge=0`, after `charge=1` cannot rule out two charges followed by a refund/rollback in another system. For no-double-charge invariants, inspect the provider's immutable charge ledger or audit history. Snapshots compare state; history/safety invariants require stronger evidence.

### 22.3. Strip Noise Without Stripping Causality

Timestamps, ephemeral member IDs, and connection-pool thread names legitimately vary across runs. In automated diffs, normalize ordering and focus on meaningful fields while keeping safe timestamps/trace IDs for human debugging. Never treat differing `updated_at` values as regressions by default.

## 23. Building a Timeline and Distinguishing Checkpoints

A readable CI failure timeline:

~~~text
T+000ms POST accepted: 202 orderId=O
T+012ms primary DB: order PENDING v0, outbox E pending
T+095ms outbox relay: E marked dispatched
T+123ms Kafka producer ACK: partition=0 offset=24
T+290ms consumer ledger E: not yet committed
T+450ms provider stub: attempt 1 responded 503
T+800ms primary DB: order RESERVED v2
T+12s   Awaitility timeout: expected CONFIRMED, actual RESERVED
T+12.1s evidence snapshot: payment attempts=2, successfulCharges=0
~~~

`T+...` offsets come from a monotonic test-harness timer wherever possible; DB/broker clocks skew, so never sort all events solely by local wall time across machines.

### 23.1. Name Checkpoints Accurately

- `HTTP_202` = API returned accepted per contract.
- `ORDER_COMMITTED` = row visible from another transaction/read.
- `OUTBOX_DISPATCH_MARKED` = relay recorded dispatch status.
- `BROKER_ACK` = producer received acknowledgment.
- `CONSUMER_LEDGER_COMMITTED` = ledger write visible after commit.
- `PAYMENT_PROVIDER_EFFECT` = real charge in simulator ledger.
- `PROJECTION_VISIBLE` = Redis/read API reflects state/version.

A generic `done=true` flag erases critical distinctions across boundaries.

### 23.2. Generate Correlation IDs Before Triggering

If `eventId` is generated only during diagnostic capture, it cannot match already-sent messages or outbox rows. Create `requestId`, `orderId`, and `eventId` in the workflow, store them in test scope, and propagate them via headers/events/DB per contract. Keep PII out of correlation IDs.

### 23.3. One Event Can Appear Twice in Logs

At-least-once delivery produces duplicate attempts. Timelines should record event identity alongside attempt/generation numbers to separate one replayed business event from two distinct events. Never conclude double-effect solely because the same `eventId` appeared twice in consumer logs.

## 24. Layout of Diagnostic Artifacts in CI

Produce two outputs from the same sanitized DTO:

1. **Concise summary in JUnit failures:** condition, expected, last observed, source errors, correlation IDs, diagnostic hint.
2. **Structured artifact** when supported by CI/reporting tools: JSON/text snapshot, bounded SQL row samples, sanitized timeline, recent logs.

Illustrative envelope:

~~~json
{
  "schemaVersion": 1,
  "testName": "OrderConfirmationIT",
  "runId": "it-X9",
  "outcome": "TIMEOUT",
  "expected": {"orderStatus": "CONFIRMED"},
  "observed": {"orderStatus": "RESERVED", "orderVersion": 2},
  "sourceErrors": [{"source": "redis", "code": "READ_TIMEOUT"}],
  "capture": {"partial": true, "truncated": false},
  "diagnosticHint": "Check payment retry journal"
}
~~~

This is purely a data sample inside this Markdown lesson; workers do not create separate artifact files. In real test runtimes, CI artifact directories need safe test-owned paths, retention policies, and organizational access controls.

### 24.1. Safe Filenames and `testRunId`

Build artifact filenames from sanitized test class/method + unique run ID, avoiding user inputs and path traversal:

~~~text
evidence/OrderConfirmationIT-confirmed-it-X9.json
evidence/OrderConfirmationIT-confirmed-it-X9.txt
~~~

Never put raw emails, OAuth tokens, or arbitrary request parameters in file paths. Unique names prevent parallel tests from overwriting each other.

### 24.2. Byte and Row Limits

Example policy:

~~~text
Per source timeout = 750ms
Total diagnostic collection = 3s
Max rows per SQL probe = 25
Max safe text per source = 4KiB
Max artifact total = 128KiB
Always emit truncated=true when cap applies
~~~

Values are illustrative; tune to CI capacity and observability needs. Never slice a JSON string mid-UTF-8 byte producing invalid JSON: truncate at object/field boundaries before serializing valid JSON.

### 24.3. Reporters Can Fail Too

If CI artifact upload/attachment fails, preserve the textual summary and original assertion. Never mark a test green simply because the reporter failed; if evidence retention is a compliance requirement, raise a separate issue without altering the observed business outcome.

## 25. Security: Evidence Artifacts Are Managed Data

CI logs and attachments may be readable by many users, outlive Testcontainers databases, and get downloaded to developer laptops. Over-collecting turns diagnostics into **a bigger security risk than debugging benefit**.

### 25.1. Basic Threat Model

| Source | Potential sensitive data | Safety policy |
| --- | --- | --- |
| PostgreSQL orders | Email, address, payment data | Allowlist columns, filter by tenant |
| Outbox payload | Tokens, phones, business objects | Event metadata only; no raw payloads |
| HTTP headers | Authorization, cookies, API keys | Redact all secret headers |
| Kafka records | PII in message bodies | Event ID/type/version, offset |
| Redis | Session tokens, cached identities | Exact business key, safe DTO |
| HTTP stub journal | Full request bodies/credentials | Sanitized attempt counts, status codes |
| Object storage | Customer CSV/PDF contents | HEAD/metadata, bounded safe samples |
| Testcontainers logs | DB URLs/passwords | Redacted bounded tails |
| Exception messages | SQL literals/raw bodies | Safe codes/classes, controlled stack details |
| Artifact file paths | Emails/raw user inputs | Test-generated IDs, normalized filenames |

Even tests using synthetic data should enforce redaction policies, because one day a staging fixture may hold real data or a test could misconfigure an endpoint outside its sandbox.

### 25.2. Field Allowlists Beat Denylists

Denylisting `password`/`token` misses variants like `secretKey`, `authorization`, `clientSecret`, `set-cookie`, or sensitive values nested inside `payload`. Explicitly list **the exact fields allowed in snapshots**: status, state, version, attempt count, error code, safe UUIDs, timestamps, booleans. Do not capture full request/response bodies by default.

### 25.3. Never Rely on Hashing as the Sole Security Layer

Hashes of emails or small-domain SKUs succumb to dictionary attacks. When correlation is needed without exposing real IDs, use per-run random aliases or HMACs with properly managed keys never printed to artifacts. Test-generated PII-free UUIDs are usually far simpler.

### 25.4. Multi-Tenant Boundaries Apply to Diagnostic Roles Too

Even if a test datasource uses a superuser to seed fixtures, collectors should use a read-only/scoped role where feasible. Never allow `SELECT * FROM orders` database-wide just because tests are "supposedly local". When querying tenant-owned rows, require `tenantId` in prepared statements and never drop the filter when 0 rows return.

### 25.5. Retention and Artifact Viewing Permissions

Set diagnostic expiration per pipeline policy, avoiding unnecessary hoarding. Never upload logs/artifacts to public services; use access-controlled CI attachments, pre-serialization redaction, and restricted download permissions. Disable artifact capture outside isolated environments if sanitization cannot be guaranteed.

## 26. Fault-Tolerant Collectors: Time Budgets, Fallbacks, and Avoiding New Deadlocks

Evidence collectors often run precisely when infrastructure is stressed. Give them a **failure budget** smaller than the overall CI deadline:

~~~text
Business assertion timeout = 12s
PostgreSQL read timeout    = 800ms
Redis read timeout         = 500ms
Provider journal read      = 400ms
Kafka AdminClient timeout  = 700ms
Total collector budget     = 3s
JUnit/CI outer budget      = test + capture + cleanup headroom
~~~

Numbers are illustrative. If per-source timeouts sum beyond the total budget, the collector must skip lower-priority probes or use bounded concurrency rather than blocking sequentially forever.

### 26.1. Secondary Source Errors Must Not Hide the Test Failure

If `captureRedis()` throws a connection timeout, output should look like:

~~~text
orderAssertion=FAILED(expected=CONFIRMED,last=RESERVED)
postgres=OK(...)
redis=UNAVAILABLE(READ_TIMEOUT)
payment=OK(...)
evidencePartial=true
~~~

Never overwrite the primary failure with `RedisConnectionFailureException` and lose the last order state. Catch narrowly per source on a best-effort basis, keeping the root cause and recording the failing source's status.

### 26.2. Do Not Retry Endlessly When the Pool Is Exhausted

If the Hikari connection pool is exhausted, an evidence JDBC probe sharing that datasource can block waiting for a connection and hang the test further. Use finite connection-acquisition timeouts, limit diagnostic concurrency, and fall back to safe pool metrics. Never spawn unbounded threads "to collect faster in parallel".

### 26.3. Reporters Must Not Be Unawaited Background Jobs

If a failure hook spawns a background capture thread and the test/CI process exits, artifacts vanish or write corruptly. Finish reporting within the bounded budget **before cleanup**, or enforce explicit lifecycle/attachment completion—never fire-and-forget diagnostics.

### 26.4. Label Late Captures Honestly

If the PostgreSQL query took 600 ms and Redis took 900 ms, state may have changed in between. Report start/end UTC and per-source observation times; if the collector paused workers, tag `captureMode=QUIESCED`. Never backdate the failure timestamp onto rows read later.

### 26.5. Every Fallback Has an Explicit Status

If a provider stub lacks a snapshot API, report `NOT_CAPTURED(unsupported)`. If object storage `HEAD` returns 403, report `ERROR(FORBIDDEN)`, not `ABSENT`. If evidence was truncated, set the flag and record dropped count if known. An honest partial collector beats one that always prints tidy, misleading values.

## 27. JUnit 5 Integration Pattern: Separating Business Failures from Evidence Capture

A straightforward approach needing no custom extensions:

~~~java
@Test
void orderMustBeConfirmed() throws Exception {
    UUID tenantId = UUID.randomUUID();
    UUID requestId = UUID.randomUUID();
    UUID eventId = UUID.randomUUID();
    UUID orderId = commandApi.submit(tenantId, requestId, eventId);

    Throwable primary = null;

    try {
        await("order " + orderId + " confirmed")
            .atMost(Duration.ofSeconds(12))
            .pollInterval(Duration.ofMillis(200))
            .untilAsserted(() -> {
                OrderDbSnapshot state = evidenceDao.order(
                    tenantId, orderId).orElse(null);

                assertThat(state).isNotNull();
                assertThat(state.status()).isEqualTo("CONFIRMED");
            });
    } catch (AssertionError | ConditionTimeoutException failure) {
        primary = failure;
        throw failure;
    } finally {
        if (primary != null) {
            try {
                EvidenceSnapshot e = collector.captureBestEffort(
                    tenantId, orderId, eventId);
                primary.addSuppressed(
                    new EvidenceNoteException(e.safeSummary()));
            } catch (Exception diagError) {
                primary.addSuppressed(
                    new EvidenceNoteException(
                        "Evidence unavailable: " +
                        diagError.getClass().getSimpleName()));
            }
        }

        stopOwnedWorkers();
        cleanupOwnedFixtures(tenantId, orderId);
    }
}
~~~

**This is a skeleton, not a production-ready test class.** It catches `AssertionError` and `ConditionTimeoutException`; other errors like HTTP/DB runtime exceptions before or outside Awaitility may need an extra wrapper/capture path. Never swallow fatal JVM errors carelessly. `stopOwnedWorkers` or `cleanupOwnedFixtures` can also throw and mask the primary error, so real helpers catch cleanup failures separately and attach them as suppressed on `primary` (or throw the cleanup exception if no primary error existed).

### 27.1. A Better Wrapper Protects Both Cause and Teardown

Separate the two duties into two layers:

- **Observation wrapper:** runs the business assertion, captures before cleanup on failure, and preserves the root cause.
- **Resource owner:** stops/quiesces owned listeners/producers, awaits completion, cleans up exact IDs in `finally`, and records cleanup errors separately.

Order between capture and stop depends on the goal: to snapshot "live" failure state, capture before stopping; for quiescent snapshots, pause/stop test-owned actors first, capture, and label clearly. Never disrupt shared resources.

### 27.2. When to Use `TestWatcher`/`AfterTestExecutionCallback`

JUnit 5 extensions automate capture, provided callback order with `@AfterEach` and extension lifecycles are verified. `TestWatcher` is unsafe if cleanup already erased data before it runs. `AfterTestExecutionCallback` or explicit catches near assertions run before teardown; you still need to know which IDs the test created and whether the context is ready.

### 27.3. Failures Before an `orderId` Exists

If `commandApi.submit` fails before returning `orderId`, you cannot query by the missing ID. Preserve `tenantId/requestId` plus the HTTP response/error; the collector can query by idempotency key if schema supports it, or record `orderId=UNKNOWN`. Never grab an arbitrary order from the database and claim it belongs to this test.

### 27.4. Using a Test-Owned Evidence Scope

~~~java
public record EvidenceScope(
    String testRunId,
    UUID tenantId,
    UUID requestId,
    UUID orderId,
    UUID eventId,
    String topic,
    String consumerGroup
) {}
~~~

This holds known IDs, not automatic authorization. Collectors must validate non-null keys before running exact-key probes; if an ID is missing, skip the probe or fall back to a safe alternate key per policy. Never fall back to `WHERE 1=1`.

## 28. Symptom-Driven Diagnosis: Choosing the Next Probe

| Symptom | Minimum snapshot | Next discriminating check |
| --- | --- | --- |
| 202 yet order row missing | HTTP + DB query by request key | Commit failure vs. wrong tenant? |
| Order PENDING, outbox pending | DB order/outbox | Relay hasn't run vs. claim failure? |
| Outbox dispatched, order PENDING | Outbox + consumer ledger | Broker/assignment/deserialization/rollback? |
| Kafka ACK, ledger missing | Kafka topic/group + DB | Consumer unassigned vs. business rollback? |
| Ledger present, wrong status | Ledger + DB transaction/state | Non-atomic write vs. invalid transition? |
| Payment attempts > 1 | Provider ledger | One charge vs. double-charge? |
| Order CONFIRMED, Redis RESERVED | DB + Redis + HTTP | Projection lag vs. cache invalidation bug? |
| Job SUCCEEDED, HEAD 404 | DB job + storage | Status marked before upload? |
| Two orders for same key | DB count/sample + HTTP attempts | Missing UNIQUE constraint vs. wrong scope? |
| Inventory reserved over capacity | Stock counter + active ledger | Missing concurrent guarded UPDATE? |
| API 403 yet DB looks right | Safe HTTP auth metadata | Wrong actor/tenant/role/routing? |
| PG query timeout | DB metrics + safe activity | Pool starvation vs. row lock? |
| Fails only in suite runs | Context/container health + IDs | Shared state vs. late cleanup write? |
| Cleanup fails | Owned resource inventory | Worker writing after teardown? |

### 28.1. Do Not Infer Status Across Boundaries from One Source

A non-null outbox `dispatched_at` does not prove payment succeeded. Rabbit queue `ready=0` does not prove consumer commit. A Redis cache miss does not prove an order doesn't exist. Provider HTTP 503 proves neither charged nor uncharged. Every leap from observation to diagnosis needs a contract or corroborating evidence.

### 28.2. Observation Timing Shapes Interpretation

If the payment simulator journal shows a charge succeeded after Awaitility timed out, the test still timed out against its deadline; evidence shows the effect arrived late. Under strict business SLAs, that may be a liveness regression; if the test deadline was too tight, measure latency distributions and revise policy. Never flip fail to pass based on a late snapshot.

### 28.3. When to Stop Investigating Further

If the API immediately returned 401 due to a misconfigured test principal, skip Kafka/AdminClient/Redis snapshots. If PostgreSQL migrations failed, report SQLSTATE/migration logs rather than running 20 business queries. If the order already hit terminal FAILED with a clear error code, snapshot order/attempt/provider per domain and stop early. Evidence strategies need **branching and limits**, not running every probe every time.

## 29. Common Snapshot Anti-Patterns

| Anti-pattern | Why it harms | Better design |
| --- | --- | --- |
| Printing only "expected X, got Y" | Hides where the workflow stalled | Last state + checkpoint + correlation |
| Dumping whole DB with `SELECT *` | Heavy, risks leaking PII | Allowlists and exact keys |
| Querying without `tenantId` | Risks exposing other tenants' data | Tenant-scoped SQL |
| Catching all exceptions as `ABSENT` | Network/schema errors look like missing rows | `PRESENT`/`ABSENT`/`ERROR`/`UNAVAILABLE` |
| Capturing after `@AfterEach` cleanup | Destroys the crime scene | Capture before cleanup |
| Polling ten sources every 100 ms | Collector slows down CI | Lightweight last state; full capture on failure |
| Using an old JPA transaction | Sees stale/dirty entities | Independent committed-state observer |
| Treating DB + Redis as one transaction | No atomic distributed snapshot exists | Per-source timestamps and caveats |
| Omitting `ORDER BY` on sample rows | Noisy diffs, hard comparisons | Stable ordering, `LIMIT`, and `truncated` flag |
| `container.isRunning()` == ready | Broker topics/listeners may not be ready | Dedicated readiness checkpoints |
| `Kafka producer ACK` == completed | Consumer may not have COMMITted | Business ledger/DB outcome |
| `outbox.dispatched_at` == processed | Relay marker doesn't guarantee handler effect | Event processing evidence |
| Kafka observer sharing handler group | Steals partitions from listener | DB probe or separate group |
| RabbitMQ `basicGet` to snapshot | Steals deliveries from workers | Management metrics/read-only probes |
| Redis `FLUSHDB` inside collector | Destroys data and timing | Zero write commands |
| Redis `PTTL=-2` == connection error | Confuses absent key with unavailable | Separate command result from error |
| HTTP `POST` to check provider | Creates new business effects | `GET` status/stub snapshot |
| Counting HTTP requests as charges | Valid retries call multiple times | Stateful successful-charge ledger |
| Querying only local payment DB | Remote charged while local write failed | Provider-owned journal |
| Job `SUCCEEDED` without `HEAD` on artifact | File may be missing | Storage metadata + DB |
| Logging raw requests/responses | Leaks tokens/PII to CI | Safe DTOs + redaction |
| Hashing everything and calling it anonymous | Small-domain hashes are guessable | Safe aliases / managed HMACs |
| Capturing full Kafka payloads | Sensitive, bloats artifacts | Event metadata/schema/length |
| Concluding from a single snapshot | Lacks full history/causal proof | Timelines + ledgers + invariant tests |
| 60-second collector timeout | Hides primary failure, stalls CI | Per-source and total budgets |
| Probing with `SELECT FOR UPDATE` | Locks alter concurrency behavior | MVCC read-only |
| Collector error replaces test error | Loses assertion root cause | Suppressed evidence errors |
| Cleanup error replaces business failure | Obscures what broke first | Attach cleanup failure, keep root cause |
| Late post-deadline evidence flips to PASS | Breaks deadline semantics | Keep FAIL, record late observation |
| User input in artifact filenames | Path traversal / PII | Sanitized run IDs |
| Rerunning tests until green | Leaves flakiness unexplained | Preserve first-failure evidence |

### 29.1. Verifying a Collector Is Truly Passive

A sound capture never causes:

- Outbox `attempt_count` to rise from calling a retry endpoint.
- Kafka group rebalances from joining the handler group.
- Rabbit deliveries to be stolen by an inspection consumer.
- Redis keys to be deleted/expired by side-effecting probes.
- Jobs to transition `RUNNING` → `SUCCEEDED` because a status GET triggered work.
- Inventory reserved counts to change while reading.
- Logs/metrics to vanish from original listeners due to destructive journal draining.

You can write dedicated integration tests for the collector itself: record key counters before probing, run capture, and assert zero business mutations afterward.

## 30. Hands-On Exercises

### Exercise 1 — Timeout Stuck on `PENDING` Without Cause

An `OrderConfirmationIT` test times out reporting only last status `PENDING`.

**Task:** select four minimal evidence sources/metrics in causal order.

**Hint:** primary order row, outbox E, `processed_events` E, payment stub/consumer error; Kafka group metadata if needed.

### Exercise 2 — `SELECT *` Data Leak

A collector dumps `orders` including emails, addresses, and payment metadata to public CI logs.

**Task:** design an allowlisted query/DTO and retention policy.

**Hint:** exact tenant/order, status/version/timestamps/error codes; omit raw PII and JWTs.

### Exercise 3 — Zero Rows vs. Datasource Down

`jdbc.queryForObject` throws an exception; the collector catches all and prints `order absent`.

**Task:** separate evidence states.

**Hint:** `ABSENT` (query succeeded), `ERROR(sqlstate)`, `UNAVAILABLE(connection)`; preserve original failure.

### Exercise 4 — Skewed Two-Table Snapshot

Query reads order version 3; mid-capture a worker commits version 4; outbox query sees version 4.

**Task:** capture consistently within PostgreSQL.

**Hint:** bounded `REPEATABLE READ READ ONLY` transaction with exact keys; still excludes Kafka/Redis.

### Exercise 5 — Stale JPA Entity

A worker commits `CONFIRMED`, yet the collector repeats `findById` on a stale persistence context and sees `PENDING`.

**Task:** fix the observer.

**Hint:** new transaction, clear/refresh, or independent `JdbcTemplate`.

### Exercise 6 — Kafka ACK Followed by Lost Event

Producer future succeeds while the consumer group wasn't assigned when the record arrived; ledger stays empty.

**Task:** identify evidence and setup bug.

**Hint:** topic/group assignment, offsets, readiness; avoid consumer observers in the same group.

### Exercise 7 — Rabbit Queue `ready=0`

A test concludes the consumer committed because `messagesReady=0`, yet business rows never changed.

**Task:** add probes.

**Hint:** unacked/DLT, processed ledger, DB transaction outcome; never `basicGet`.

### Exercise 8 — Redis Absent While DB Has Row

`PTTL=-2`, primary DB version 3, read API returns 404.

**Task:** distinguish valid cache miss, projection lag, and routing error.

**Hint:** eventual visibility contract, API identity/tenant, Redis serializer/key namespace.

### Exercise 9 — Doubled Payment Request Count

The HTTP stub received 2 requests after a timeout, yet the ledger shows `successfulCharges=1`.

**Task:** report the right invariant.

**Hint:** separate request attempts from committed charges; use idempotency keys.

### Exercise 10 — Job `SUCCEEDED`, Storage `HEAD` 404

The worker wrote `SUCCEEDED` to DB before completing the object upload.

**Task:** design diagnostic evidence and fix the protocol.

**Hint:** job/result reference/status + object `HEAD`; durably upload before committing terminal status.

### Exercise 11 — Duplicate Orders Under Concurrency

Two threads share a request key and the test fails.

**Task:** snapshot cardinality and state at which milestone?

**Hint:** wait for both futures to settle, count by `requestId` + sample order IDs + outbox effects.

### Exercise 12 — Snapshot Taken Too Late

`@AfterEach` cleans PostgreSQL before `TestWatcher` runs.

**Task:** pick the right lifecycle/extension hook.

**Hint:** capture in catch right beside the assertion or via a pre-cleanup callback; check JUnit callback order.

### Exercise 13 — Collector Hangs When DB Is Dead

Business timeout is 12 seconds; evidence JDBC waits 30 seconds for a connection and stalls CI.

**Task:** design budgets and fallbacks.

**Hint:** per-call timeouts, total collector deadline, partial snapshots, preserve root cause.

### Exercise 14 — Before/After Diff With Mismatched Scope

Baseline counts the whole database; after counts orders for tenant T.

**Task:** fix diff semantics.

**Hint:** identical source/filter/key, baseline after fixture commit, deterministic ordering.

### Exercise 15 — Post-Deadline Snapshot Sees Success

Awaitility times out at 12s; collector reads `CONFIRMED` at 12.4s.

**Task:** can the test be flipped to PASS?

**Hint:** no; keep the timeout failure, attach late-success evidence, and analyze SLA/CI load.

### Exercise 16 — Capturing Authorization Failures

API returns 403, yet an internal superuser DB query finds an order belonging to another tenant.

**Task:** state the security boundary and valid conclusions.

**Hint:** user role/tenant scope, no forbidden side effects; never expose the other tenant's data in evidence.

### Exercise 17 — PostgreSQL Lock Snapshot

A worker blocks on a long transaction and the collector queries `pg_stat_activity`.

**Task:** avoid leaking SQL text and separate normal locking from deadlocks.

**Hint:** wait events/transaction duration/errors, restricted permissions, bounded sampling.

### Exercise 18 — Test Has Only Logs, No Committed Evidence

Consumer logs "handled event E" yet DB rolled back.

**Task:** which oracle suffices?

**Hint:** processed ledger + business state readable from a committed transaction; logs are supplementary.

### Exercise 19 — Collector Causes Additional Failure

While debugging a Kafka consumer, the collector spawns a `KafkaConsumer` with the same group, causing a rebalance and business timeout.

**Task:** design a read-only broker probe.

**Hint:** `AdminClient`, separate observer group, or DB ledger.

### Exercise 20 — Designing CI Artifacts

A pipeline runs 200 parallel integration tests, each capturing up to 100 KB on failure.

**Task:** design filenames, retention, byte/row caps, redaction, and collision rules.

**Hint:** sanitized `testName`/`runId`, per-source caps, `truncated` metadata, test-owned artifact directories.

## 31. Evidence Capture Review Checklist

- [ ] Stated assertion/invariant and authoritative sources to capture.
- [ ] Exact `testRunId`, `tenantId`, `requestId`, and `orderId`/`jobId`/`eventId` included.
- [ ] Trigger/commit, producer ACK, consumer processing, and read projection distinguished.
- [ ] Capture runs before cleanup so `TestWatcher` doesn't lose fixtures.
- [ ] Last observation in Awaitility is an immutable safe DTO.
- [ ] Terminal failures fail fast and capture prior to timeout.
- [ ] Collector issues zero new business commands/retries.
- [ ] SQL selects strictly scoped by exact keys using bind parameters.
- [ ] No `SELECT *` on tables containing PII/secret fields.
- [ ] Multi-table snapshots within one DB define isolation/snapshot semantics.
- [ ] Collector uses a committed-state observer, not the test's stale transaction.
- [ ] Read-only mode/role verified rather than trusting annotation names alone.
- [ ] Query timeouts, row `LIMIT`s, byte caps, and total budgets bounded.
- [ ] Deterministic `ORDER BY` on bounded samples; truncation flagged.
- [ ] `ABSENT` distinguished from `ERROR`/`UNAVAILABLE`/`NOT_CAPTURED`.
- [ ] Source, capture time window, environment alias, and schema version recorded.
- [ ] Cross-source snapshots never advertised as atomic.
- [ ] Kafka diagnostics never join the handler's consumer group.
- [ ] Kafka ACKs/offsets/lag never equated with business commits.
- [ ] RabbitMQ diagnostics never call `basicGet` on service queues.
- [ ] Redis uses exact keys and serializer-appropriate `TYPE`/`GET`/`PTTL`, never `KEYS *`/`FLUSHDB`.
- [ ] Cache data decoded/sanitized; `PTTL -2` distinguished from connection errors.
- [ ] Stateful payment journals count successful effects separately from HTTP attempts.
- [ ] Object storage uses `HEAD`/checksum metadata instead of downloading full artifacts.
- [ ] Testcontainers logs bounded/redacted; running distinguished from ready.
- [ ] HTTP evidence retains status/version/safe headers, never raw JWTs.
- [ ] Concurrency evidence tagged as `DURING_RACE` vs. `AFTER_SETTLED`.
- [ ] Before/after diffs use identical business key/filter/source semantics.
- [ ] Safety histories rely on ledgers/audits, not just two snapshots.
- [ ] Root assertion/timeout cause preserved if the collector fails.
- [ ] Unavailable diagnostics report explicit status instead of guessing data.
- [ ] Cleanup errors never mask primary failures.
- [ ] Logs/attachments omit tokens, PII, signed URLs, and raw payloads.
- [ ] Files include unique `testRunId`s with retention and access policies.
- [ ] CI avoids running expensive probes on every happy-path poll.
- [ ] Fixtures and correlation IDs isolated to avoid misreading parallel tests.
- [ ] Only test-owned resources mutated or snapshotted.
- [ ] Tests and reporters have dedicated checks verifying "read-only" behavior.
- [ ] Conclusions claim strictly what snapshots prove without inventing causes.

## 32. Summary

**A good diagnostic snapshot does not need massive data; it needs the right data, right scope, right timing, and right semantics.** When an integration test fails, distinguish what the assertion tried to prove, which source is authoritative, what committed, which events were only ACKed, which resources were unavailable, and the collector's capture window.

With PostgreSQL, prefer read-only queries by business ID, immutable DTOs, short transactions/snapshots, and committed-state milestones. With Kafka/RabbitMQ, collect metadata without competing with consumers; with Redis, separate absent, stale, and unavailable; with payment simulators, inspect business effects instead of request counts; with object storage, verify real artifacts before declaring jobs `SUCCEEDED`. Link everything with correlation IDs and a bounded timeline.

Across JUnit, Spring TestContext, Awaitility, and Testcontainers, evidence collection must be **best-effort yet honest**: capture before cleanup on failure, report missing data as missing, never let collector errors bury the root failure, protect sensitive data, and avoid overloading CI with oversized artifacts.

Following these principles turns test failures from a lone red line into **cross-checkable evidence pinpointing the exact transaction, worker, message, or resource to investigate**, without altering the behavior of the system under test.
