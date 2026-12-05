# Testing duplicate messages

## 1. Why must duplicate message delivery be tested?

In the **Testing concurrency** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, we explore how to verify a Spring Batch system processing large datasets using *multi-threaded steps*, *parallel steps*, *partitioning*, remote partitioning, and remote chunking. Beyond throughput, thread safety, and restartability, the system must withstand a fundamental characteristic of distributed communication: **a single logical message can be delivered to workers multiple times**.

Imagine the manager sends a chunk containing 100 invoices to a worker through a broker:

1. The worker receives the chunk, finishes processing, and commits the results.
2. Before the worker can send the reply or ACK, the connection drops.
3. The broker lacks confirmation of completed delivery and redelivers the message.
4. Another worker picks up the chunk and may re-execute business operations that already committed.

If the writer executes `UPDATE balance = balance + amount` without a deduplication mechanism, the balance can be credited twice. If you only check `JobExecution.STATUS=COMPLETED`, this bug can go completely unnoticed.

**Duplicate message testing** must prove that multiple deliveries of the same logical work do not corrupt the final outcome, even when:

- Two deliveries arrive **concurrently**, not merely sequentially.
- Rollbacks, retries, process crashes, and worker replacements occur.
- Messages carry different transport IDs yet share the same business effect.
- A message carries a conflicting payload for the same business key.
- Replies, ACKs, or `JobRepository` updates are lost after the business commit.
- The manager or broker redelivers an entire chunk/partition, not just a single item.

> **Core invariant:** Multiple deliveries and multiple execution attempts may occur, yet a single **business effect** may be persisted to the target **at most once**, and every valid effect must eventually be processed or clearly recorded as pending/failed/quarantined per policy. This is **exactly-once effect at the business boundary**, not a guarantee that the broker delivers every message strictly once.

### Learning objectives

After this lesson, you can:

1. Distinguish duplicate delivery, duplicate message ID, duplicate logical request, replay, and duplicate business effect.
2. Explain why at-least-once delivery requires idempotent consumers and does not automatically imply an exactly-once effect.
3. Define stable business idempotency keys across retries, restarts, redeliveries, and worker replacements.
4. Design a PostgreSQL ledger + unique constraint + business update inside **the same transaction**.
5. Write JUnit integration tests for sequential duplicates, concurrent duplicates, payload conflicts, and rollbacks.
6. Organize Testcontainers/broker tests to verify **real redelivery**, correlation, and post-commit ACK.
7. Inject faults at **pre-commit**, **post-commit pre-reply/ACK**, and **manager timeout** boundaries.
8. Understand the differences across remote chunking, remote partitioning, and Spring Batch step retries.
9. Reconcile `JobRepository`, target data, ledger, message deliveries, and retry metrics.
10. Design load tests, CI gates, and runbooks to detect duplicated effects in distributed environments.

## 2. Exact definitions: "duplicate" of what?

| Phenomenon | Example | Is it necessarily a bug? |
| --- | --- | --- |
| **Transport redelivery** | Broker redelivers the same message due to missing ACK | No; normal semantics of at-least-once |
| **Duplicate transport message** | Producer publishes two messages with different IDs and identical payload | Requires deduplication by logical key; do not trust message IDs |
| **Duplicate logical work** | Two requests both process invoice #42 of snapshot S7 | May be valid if two attempts belong to recovery; must be guarded |
| **Duplicate processing attempt** | Processor is invoked again after rollback | Common with retries; must not tie every call to a new effect |
| **Duplicate business effect** | One charge is executed twice | Critical bug if the contract permits only one effect |
| **Intentional repeated event** | Two distinct 100,000 VND deposits | Must **not** be deduplicated into one just because payloads match |
| **Conflicting replay** | Same effect key with different amount/account | Must report conflict, never silent no-op |

### 2.1. Hierarchy of message ID, chunk ID, and business key

One logical effect can carry multiple identifiers:

```text
JobInstance (business workload):
    settlement|tenant-A|businessDate=2026-11-26|snapshot=S7

Logical partition:
    range:00010000-00019999|snapshot=S7

Remote request:
    ChunkRequest(seq=42) or StepExecutionRequest(...)

Transport delivery:
    brokerMessageId=...; deliveryTag=...; redelivered=true/false

Business effect:
    tenant-A|sourceEventId=EVT-912|operation=APPLY_BALANCE_V1
```

In tests and production, **effect keys must be derived from the true business unit**, never from a `UUID.randomUUID()` generated per delivery, `deliveryTag`, `JobExecutionId`, or `StepExecutionId` treated as business identity. Execution and transport IDs can change on restart or republish.

### 2.2. Duplicate effect vs. duplicate payload

Two events with identical amount, account, and timestamp can still be two **genuinely distinct** transactions. If you deduplicate by `hash(payload)` without a source event ID or operation identity, the system can **drop valid transactions**.

Conversely, the same `effect_key` with a changed payload is a **data conflict**. A good ledger stores a canonical payload hash to detect changes rather than silently ignoring them with `ON CONFLICT DO NOTHING`.

## 3. Failure windows that produce duplicate messages

```mermaid
sequenceDiagram
    participant M as Manager
    participant MQ as Broker
    participant W as Worker
    participant DB as Business DB
    M->>MQ: Publish logical request K
    MQ->>W: Delivery #1
    W->>DB: Begin transaction
    W->>DB: Apply effect K + ledger K
    DB-->>W: COMMIT OK
    Note over W,MQ: Crash/disconnect after commit
    MQ->>W: Delivery #2 (same logical K)
    W->>DB: Detect already applied K
    DB-->>W: No-op / previously applied
    W-->>MQ: ACK / reply per protocol
```

This scenario is called **commit-before-ack/reply**. It is the most important testing window because:

- If a crash occurs **before DB commit**, retry must apply the effect so no data is lost.
- If a crash occurs **after DB commit before broker ACK**, retry must **not apply the effect a second time**.
- If the broker ACKs before DB commit and the worker crashes, the message can be lost with the effect never applied.
- If the manager receives a reply before the business effect is durable, the manager may think the chunk is finished even though the worker has not committed.

No automatic ACID rollback spans arbitrary APIs, DBs, and brokers simply by using Spring Batch. Across separate transactional systems, you need idempotency, outbox/inbox patterns, or corresponding reconciliation protocols.

### 3.1. Failure window matrix

| Failure timing | DB effect | Broker delivery | Consumer requirement |
| --- | --- | --- | --- |
| Before processing | None yet | May redeliver | Must apply effect once |
| After ledger insert, before commit | Transaction rolls back | Redeliver | Retry must be able to win and apply |
| After effect, before commit | Rolls back if same DB TX | Redeliver | Must not lose effect |
| After DB commit, before reply | Effect exists | May redeliver | No-op or return previous result |
| After reply, before ACK | Effect exists | May redeliver | Do not duplicate effect/reply bookkeeping |
| ACK before commit | Effect may be missing | Broker thinks handled | **Design flaw to eliminate**, cannot be fixed by dedup alone |
| Manager timeout, worker still running | May be committing | Manager might retry work | Ownership/fencing and idempotency |
| Two consumers receive same logical key concurrently | One or both TXs contend | Concurrent deliveries | At most one effect committed |

**Note:** ACK/reply timing depends on the Spring Integration protocol and broker; applications should not manually ACK inside a callback if doing so breaks Spring Batch remote handler semantics. When testing, know **where the real commit boundary lies** and **when the transport considers the request resolved**.

## 4. Spring Batch concurrency and where duplicates arise

### 4.1. Multi-threaded step

A multi-threaded chunk step processes multiple chunks via an executor within the **same `StepExecution`**. A chunk rollback can cause the processor/writer to reprocess some items. If the writer performs side effects outside the chunk transaction (HTTP POST, file publish), replay can produce duplicate effects.

**Do not infer** that `@StepScope` creates a separate bean per chunk thread: the scope is per `StepExecution`, so mutable reader/writer state still requires thread safety. Duplicate tests must cover replaying the same item **within the same `JobExecution`**, not only broker messages.

### 4.2. Parallel steps

Two branches of a `split` can touch the same business key if source ownership is poorly designed. Parallel execution does not prevent `stepA` and `stepB` from both emitting events updating the same account. If they might share an effect key, enforce partition/routing invariants and unique constraints at the sink.

### 4.3. Local partitioning

`Partitioner` divides input into an `ExecutionContext` per worker `StepExecution`. If partition ranges overlap, a source item can be processed by two partitions **on the very first run**, without any broker failure. You must:

1. Test manifests/partition ranges for non-overlap when business logic requires exclusive partitions.
2. Verify each source business key appears the expected number of times.
3. Keep the sink idempotent to limit replay damage, while **never substituting deduplication for partition-plan validation**.

### 4.4. Remote partitioning

The manager typically sends `StepExecutionRequest`, and workers execute a repository-backed `StepExecution`. Message redelivery, reply timeouts, or manager recovery can cause the same logical partition to be dispatched again. Requests for a `StepExecution` already in `STARTED` are not inherently safe to dispatch to two owners.

**`JobRepository` does not replace business idempotency.** Metadata uses optimistic locking and manages restarts, yet **does not participate in an atomic transaction across external HTTP/file/database systems**; if an effect committed in another system before `StepExecution` metadata checkpointed, replay can occur.

### 4.5. Remote chunking

The manager reads items and dispatches `ChunkRequest`; workers process/write and emit `ChunkResponse`. A chunk contains **multiple business items**, not a separate `StepExecution` by default. If a reply is lost, the broker can redeliver a chunk containing already-written items.

Tests must reconcile by **item-level effect key** within the chunk, rather than only counting `ChunkProcessor` invocations or `ChunkRequest` sequences. Even if a chunk request keeps a stable correlation ID, that alone is insufficient to protect side effects across multiple items if retries reconstruct or transmit requests differently.

### 4.6. Message delivery and Job restart are two separate layers

A `retryLimit(3)` on a fault-tolerant step does not bound broker message redeliveries, and the broker's redelivery policy does not bound HTTP SDK retries inside a worker. Hence:

```text
Item retry (Spring Batch)
   × SDK HTTP retry
   × Broker redelivery
   × Job restart
   = potential amplification of physical attempts
```

Multiplication is only a **worst-case model when layers genuinely nest**, not a rigid formula for every Spring Batch architecture. Tests should count **physical attempts** and **unique committed effects** for the same logical key.

## 5. Defining the idempotency contract before writing tests

A test without clear invariants can only prove "the method ran twice", without knowing whether the result is right or wrong.

### 5.1. Business example

The system receives an event:

```json
{
  "eventId": "EVT-1024",
  "tenantId": "tenant-A",
  "accountId": "ACC-05",
  "delta": "150.00",
  "operationVersion": "BALANCE_APPLY_V1",
  "sourceSnapshot": "S7"
}
```

Contract:

- `eventId` identifies **a single source event** within `tenantId` and the appropriate snapshot/operation scope.
- A valid business event may add `delta` **at most once**, whether delivered 1, 2, or 100 times.
- Another event with the same `delta` but a different `eventId` is applied separately.
- The same `eventId` with a different `accountId`/`delta`/operation must be detected as a **conflict**.
- On transaction rollback, the event is not treated as applied, and subsequent deliveries may retry.
- Once committed, retries return `ALREADY_APPLIED` or an equivalent outcome without adding again.
- If per-account ordering is required, add an **explicit sequence guard**; idempotency alone does not enforce arrival order.

### 5.2. A measurable set of invariants

| ID | Invariant | Verification |
| --- | --- | --- |
| I01 | At most one committed ledger row per `(consumer, effect_key)` | Unique constraint and SQL count |
| I02 | A valid effect changes balance once | Compare balance against sum of distinct events |
| I03 | Same-payload duplicates do not re-apply | `APPLIED=1`, `ALREADY_APPLIED=N-1` |
| I04 | Different-payload duplicates must fail | Conflict exception, balance unchanged |
| I05 | Crash/exception before commit leaves no ledger/effect | Query ledger and balance after rollback |
| I06 | Replay after rollback eventually applies once | Retry succeeds, ledger has one row |
| I07 | Two concurrent deliveries do not double-commit | Start barrier + concurrent TXs |
| I08 | Distinct business keys can still apply | Do not mistakenly dedup matching payloads |
| I09 | Broker redelivery is genuinely observed | Broker metric/delivery record/test hook |
| I10 | After commit before ACK crash, output has one effect | Process kill + durable DB query |
| I11 | Job restart uses the same source identity | Same identifying parameters/snapshot |
| I12 | No valid business events are lost | Compare manifest/source to committed ledger |
| I13 | Queue/reply correlation is preserved | One logical outcome for the right request context |
| I14 | Poison payloads do not loop forever | Bounded retries, audited DLQ/quarantine |
| I15 | Metrics distinguish deliveries from effects | Scoped counts per layer |
| I16 | No two worker owners write against fencing | Lease/generation/side-effect guard where applicable |

**Do not merely assert `balance=150` and conclude everything is right**: a bug could credit twice and subtract once, or emit two external HTTP requests. Critical tests must inspect the ledger, output, event IDs, transaction boundaries, and external side effects independently.

## 6. PostgreSQL schema: ledger and business effect in the same database

The test example uses PostgreSQL. Its goal is verifying two workers concurrently processing **the same account event** while at most one transaction actually mutates the balance.

```sql
CREATE TABLE account_balance (
    tenant_id   VARCHAR(80) NOT NULL,
    account_id  VARCHAR(120) NOT NULL,
    balance     NUMERIC(20, 2) NOT NULL DEFAULT 0,
    PRIMARY KEY (tenant_id, account_id)
);

CREATE TABLE applied_business_effect (
    consumer_name VARCHAR(120) NOT NULL,
    effect_key    VARCHAR(300) NOT NULL,
    payload_hash  CHAR(64) NOT NULL,
    tenant_id     VARCHAR(80) NOT NULL,
    account_id    VARCHAR(120) NOT NULL,
    delta         NUMERIC(20, 2) NOT NULL,
    committed_at  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, effect_key)
);

CREATE INDEX idx_effect_tenant_account
    ON applied_business_effect(tenant_id, account_id);

INSERT INTO account_balance(tenant_id, account_id, balance)
VALUES ('tenant-A', 'ACC-05', 0);
```

**These two tables are the lesson's business schema**, not `BATCH_*` metadata managed by Spring Batch. In production, the unique key can use separate columns `(tenant_id, source_event_id, operation_version)` instead of string concatenation; the sample concatenates for brevity and must validate namespaces/encoding.

### 6.1. Why is the unique constraint essential?

Checking only in Java:

```java
if (!alreadyProcessed(eventId)) {
    applyBusinessEffect();
    markProcessed(eventId);
}
```

**is unsafe when two workers run concurrently**. Both A and B can observe "not yet processed" and then update the balance. A `ConcurrentHashMap` protects only within a single JVM, not across 10 pods or process crashes/restarts.

A unique constraint on the **database responsible for committing** is the durable synchronization point. When two transactions INSERT the same primary key, PostgreSQL arbitrates the conflict; with `INSERT ... ON CONFLICT DO NOTHING`, one transaction may wait until the competing transaction decides to commit or roll back. Testing under real load verifies this behavior.

### 6.2. Mandatory condition: atomic ledger and business update

```text
BEGIN TRANSACTION
  INSERT ledger(effect_key)
  IF INSERT succeeded:
      UPDATE account balance
  ELSE:
      verify stored payload hash and return ALREADY_APPLIED
COMMIT
```

Never commit the ledger in transaction A and update the balance in transaction B. If the worker dies between the two transactions, retries see the ledger entry and can **skip an effect that never happened**.

Similarly, updating the balance first and recording the ledger **outside the same transaction** can create a double effect if the process dies between the two steps.

### 6.3. One database transaction does not span HTTP/JMS/S3

If a worker both writes to a database and sends an HTTP POST, a local database ledger does not guarantee the POST executes only once. You need:

- A server-side idempotency key accepted and enforced by the API; or
- A transactional outbox (recording the message intent in the same business DB transaction) + an idempotent downstream consumer; or
- Status lookup, reconciliation, and domain compensation workflows.

**Never claim "exactly-once delivery" solely from a single database's unique constraint**; the guarantee here is **effect protection within that specific database**.

## 7. Java 17: business message and stable idempotency key

For observability in tests, each message carries:

- Source event, tenant, snapshot, and operation identities.
- Account update data.
- A canonical payload hash to detect conflicting replays.

```java
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.Objects;

public record EffectMessage(
        String tenantId,
        String eventId,
        String snapshotVersion,
        String operationVersion,
        String accountId,
        BigDecimal delta) {

    public EffectMessage {
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(eventId);
        Objects.requireNonNull(snapshotVersion);
        Objects.requireNonNull(operationVersion);
        Objects.requireNonNull(accountId);
        Objects.requireNonNull(delta);
        if (tenantId.isBlank() || eventId.isBlank()
                || snapshotVersion.isBlank()
                || operationVersion.isBlank()
                || accountId.isBlank()) {
            throw new IllegalArgumentException("Blank business identity");
        }
        delta = delta.setScale(2, java.math.RoundingMode.UNNECESSARY);
    }

    public String effectKey() {
        return tenantId + "|" + snapshotVersion + "|"
            + operationVersion + "|" + eventId;
    }

    public String payloadHash() {
        String canonical = "EFFECT_V1|" + tenantId + "|"
            + snapshotVersion + "|" + operationVersion
            + "|" + eventId + "|" + accountId + "|"
            + delta.toPlainString();
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(canonical.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(digest);
        } catch (NoSuchAlgorithmException impossibleOnJava17) {
            throw new IllegalStateException(
                "SHA-256 unavailable", impossibleOnJava17);
        }
    }
}
```

**The example uses `|` to illustrate canonicalization**. Production must use canonical encoding with **length-prefixes, escaping, or a versioned canonical format** so two distinct field sets cannot serialize to the same string before hashing. Enforce length/format bounds on business IDs so `effectKey` fits the column and avoids delimiter collisions.

**Do not use the payload hash as the effect key**: two transactions with matching amount and account can share identical payloads while being two independent events. `effectKey` is built from **source event identity** and operation scope; the hash verifies **payload consistency** for that same identity.

### 7.1. Sample identity test cases

| Input | Effect key | Expected |
| --- | --- | --- |
| Same event, same snapshot, redelivered | Unchanged | Duplicate no-op |
| Same event, new transport message ID | Unchanged | Duplicate no-op |
| Same event, new worker/job execution | Unchanged | Duplicate no-op |
| Different event ID, same amount | Different | Two legitimate effects |
| Same event ID, different amount | Same key, different hash | Conflict |
| Same event ID, different operation version | Different per contract | May be a distinct effect; requires domain approval |
| New snapshot representing a correction | Key per operation/snapshot policy | Do not treat as the same effect if domain differs |

Including `snapshotVersion` in the effect key is an **illustrative contract choice**: if business rules require a source event to be applied at most once **across all snapshots**, either **omit snapshot from the key** or enforce cross-snapshot business deduplication. Never copy a pattern mechanically.

## 8. Java 17 + Spring JDBC: transactional idempotent processing

This is the core business-effect logic; it **does not depend directly on a broker listener**, allowing transaction tests before testing JMS/AMQP. `TransactionTemplate` starts a new transaction per `apply` call when the caller has not opened one. In a real application, verify transaction propagation against Spring Batch chunk transactions and the actual datasource.

### 8.1. Result contract and fault hook

```java
enum ApplyResult {
    APPLIED,
    ALREADY_APPLIED
}

@FunctionalInterface
interface AfterLedgerInsertHook {
    void afterInsert(EffectMessage message);

    static AfterLedgerInsertHook none() {
        return ignored -> { };
    }
}
```

`AfterLedgerInsertHook` is a **test seam**: tests can throw after inserting into the ledger but before updating the business effect. Production uses `none()` or removes the hook completely. Never put external side effects inside the hook that tests falsely assume JDBC will roll back.

### 8.2. Service applying the effect

```java
import java.util.List;
import java.util.Objects;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

public final class IdempotentEffectService {
    private static final String CONSUMER = "balance-writer-v1";

    private final JdbcTemplate jdbc;
    private final TransactionTemplate transactions;
    private final AfterLedgerInsertHook hook;

    public IdempotentEffectService(
            JdbcTemplate jdbc,
            PlatformTransactionManager transactionManager,
            AfterLedgerInsertHook hook) {
        this.jdbc = Objects.requireNonNull(jdbc);
        this.transactions =
            new TransactionTemplate(transactionManager);
        this.hook = Objects.requireNonNull(hook);
    }

    public ApplyResult apply(EffectMessage message) {
        Objects.requireNonNull(message);

        return Objects.requireNonNull(
            transactions.execute(status -> {
                int inserted = jdbc.update("""
                    INSERT INTO applied_business_effect (
                        consumer_name, effect_key, payload_hash,
                        tenant_id, account_id, delta
                    )
                    VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT (consumer_name, effect_key)
                    DO NOTHING
                    """,
                    CONSUMER,
                    message.effectKey(),
                    message.payloadHash(),
                    message.tenantId(),
                    message.accountId(),
                    message.delta());

                if (inserted == 0) {
                    List<String> hashes = jdbc.query("""
                        SELECT payload_hash
                        FROM applied_business_effect
                        WHERE consumer_name = ?
                          AND effect_key = ?
                        """,
                        (rs, rowNum) ->
                            rs.getString("payload_hash").trim(),
                        CONSUMER, message.effectKey());

                    if (hashes.size() != 1) {
                        throw new IllegalStateException(
                            "Ledger conflict not visible; retry whole TX");
                    }
                    if (!hashes.get(0).equals(message.payloadHash())) {
                        throw new IllegalArgumentException(
                            "Conflicting payload for business effect key");
                    }
                    return ApplyResult.ALREADY_APPLIED;
                }

                // Fault injection within the same transaction.
                hook.afterInsert(message);

                int changed = jdbc.update("""
                    UPDATE account_balance
                    SET balance = balance + ?
                    WHERE tenant_id = ? AND account_id = ?
                    """,
                    message.delta(),
                    message.tenantId(),
                    message.accountId());

                if (changed != 1) {
                    // Exception rolls back the ledger INSERT as well.
                    throw new IllegalStateException(
                        "Account not found or ambiguous");
                }
                return ApplyResult.APPLIED;
            })
        );
    }
}
```

**Transactional properties of this code:**

1. `INSERT ... ON CONFLICT DO NOTHING` is the primary contention point by effect key.
2. If INSERT succeeds, the code updates balance **in the same DB transaction**.
3. If UPDATE fails or modifies 0 rows, the exception rolls back **both ledger and balance**.
4. If the same key is already committed, it compares hashes: match → no-op; mismatch → conflict.
5. When two threads submit the same key, PostgreSQL's unique constraint resolves the race without Java `synchronized`.

**Limitations to verify:** The example assumes PostgreSQL `READ COMMITTED` isolation and that ledger and business tables share **the same DataSource/transaction manager**. Under other isolation levels—such as `REPEATABLE READ` during concurrent conflicts—the query immediately following `ON CONFLICT DO NOTHING` may not see the competing row as expected; in that case, retry the **entire transaction** per policy. Ambiguous commit errors, deadlocks, and serialization failures must be classified and handled with bounded retries rather than blanket `retry(Exception.class)`.

### 8.3. Do not rely on `@Transactional` on self-invoked internal methods

An alternative implementation might place `@Transactional` on a Spring bean:

```java
@org.springframework.transaction.annotation.Transactional
public ApplyResult applyMessage(EffectMessage msg) {
    // business JDBC operations
    return ApplyResult.APPLIED;
}
```

Calling `this.applyMessage(...)` from another method in the same bean can **bypass** proxy-based Spring transactions. In concurrency tests, invoke through the real bean proxy or use `TransactionTemplate` explicitly as shown above. Never let a test PASS merely because the test framework opened an outer transaction that masked the consumer's real boundary.

## 9. Reliable assertion pattern: final effects, not just callback counts

A test suite should track separately:

```text
logical_requests_total      = 1
transport_deliveries_total  = 3
handler_invocations_total   = 3
business_effect_applied     = 1
business_effect_duplicate   = 2
ledger_rows_for_effect      = 1
balance_delta               = +150.00
```

When duplicates run concurrently, the completion order of three callbacks is non-deterministic. **Do not assert that a specific worker always wins**; assert that exactly one returns `APPLIED` and the rest return `ALREADY_APPLIED` or retry cleanly after rollback.

### 9.1. Counters are incomplete evidence

If code deduplicates using a `ConcurrentHashMap`, a single-JVM test may PASS while a two-JVM run double-applies effects. Conversely, asserting only `applied=1` from a metric fails to detect cases where a process crash lost the metric after DB commit. **Durable targets (unique ledger + business state) must remain the source of truth for correctness tests**.

### 9.2. Unique effect count must match the input manifest

With 100 source events, 10 intentionally filtered events, and 3 audited quarantined events, the expected output is 87 **successful logical effects**. Never infer record counts from broker `message count` because one chunk holds multiple items; never add manager `StepExecution` counters to worker counters, double-counting them.

## 10. Testcontainers PostgreSQL: integration test environment

Unit tests using `ConcurrentHashMap` or mocked `JdbcTemplate` cannot prove real PostgreSQL unique constraints, transaction visibility, row locking, and rollbacks. For duplicate messages, **in-database concurrency properties** must be verified via integration tests.

Example stack:

- Java 17+ and JUnit Jupiter 5.
- Testcontainers PostgreSQL.
- Spring JDBC, `DataSourceTransactionManager`, and `TransactionTemplate`.
- PostgreSQL JDBC driver.

You do not need to boot the entire Spring Boot application to test the JDBC service; end-to-end broker/Batch behavior is tested separately.

### 10.1. Base test fixture

```java
import java.math.BigDecimal;

import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.datasource.DriverManagerDataSource;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.transaction.PlatformTransactionManager;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
class DuplicateMessageJdbcIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("batch_test")
            .withUsername("batch_test")
            .withPassword("batch_test");

    static JdbcTemplate jdbc;
    static PlatformTransactionManager transactionManager;
    static IdempotentEffectService service;

    @BeforeAll
    static void prepareSchema() {
        DriverManagerDataSource dataSource =
            new DriverManagerDataSource();
        dataSource.setDriverClassName("org.postgresql.Driver");
        dataSource.setUrl(postgres.getJdbcUrl());
        dataSource.setUsername(postgres.getUsername());
        dataSource.setPassword(postgres.getPassword());

        jdbc = new JdbcTemplate(dataSource);
        transactionManager =
            new DataSourceTransactionManager(dataSource);
        service = new IdempotentEffectService(
            jdbc, transactionManager, AfterLedgerInsertHook.none());

        jdbc.execute("""
            CREATE TABLE account_balance (
                tenant_id VARCHAR(80) NOT NULL,
                account_id VARCHAR(120) NOT NULL,
                balance NUMERIC(20,2) NOT NULL DEFAULT 0,
                PRIMARY KEY (tenant_id, account_id)
            )
            """);
        jdbc.execute("""
            CREATE TABLE applied_business_effect (
                consumer_name VARCHAR(120) NOT NULL,
                effect_key VARCHAR(300) NOT NULL,
                payload_hash CHAR(64) NOT NULL,
                tenant_id VARCHAR(80) NOT NULL,
                account_id VARCHAR(120) NOT NULL,
                delta NUMERIC(20,2) NOT NULL,
                committed_at TIMESTAMPTZ NOT NULL
                    DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (consumer_name, effect_key)
            )
            """);
        jdbc.update("""
            INSERT INTO account_balance
                (tenant_id, account_id, balance)
            VALUES ('tenant-A', 'ACC-05', 0)
            """);
    }

    @BeforeEach
    void resetBusinessState() {
        jdbc.update("DELETE FROM applied_business_effect");
        jdbc.update("""
            UPDATE account_balance SET balance = 0
            WHERE tenant_id = 'tenant-A'
              AND account_id = 'ACC-05'
            """);
    }

    static EffectMessage event() {
        return new EffectMessage(
            "tenant-A", "EVT-1024", "S7",
            "BALANCE_APPLY_V1", "ACC-05",
            new BigDecimal("150.00"));
    }

    long ledgerRows() {
        return jdbc.queryForObject("""
            SELECT COUNT(*) FROM applied_business_effect
            WHERE consumer_name = 'balance-writer-v1'
            """, Long.class);
    }

    BigDecimal balance() {
        return jdbc.queryForObject("""
            SELECT balance FROM account_balance
            WHERE tenant_id = 'tenant-A'
              AND account_id = 'ACC-05'
            """, BigDecimal.class);
    }

    void assertBalance(String expected) {
        assertEquals(0, balance().compareTo(
            new BigDecimal(expected)));
    }

    // The @Test methods below belong inside this fixture class.
}
```

**This is an illustrative fixture; no extra SQL file is needed to follow the lesson.** Production should manage schemas via migrations (Flyway/Liquibase), and tests should verify the real migration version. `DriverManagerDataSource` opens a new connection per request, suitable for demonstrating transaction behavior in a small test; production requires a bounded connection pool, connection timeouts, and telemetry.

The `@Test` snippets in the next sections **belong inside `DuplicateMessageJdbcIT`**, not as top-level Java declarations. Likewise, `EffectMessage`, `IdempotentEffectService`, `ApplyResult`, and `AfterLedgerInsertHook` belong to their corresponding source classes.

## 11. Testing sequential duplicates and two valid events with matching payloads

### 11.1. D01: same message processed twice

```java
@Test
void sequentialDuplicateAppliesEffectOnlyOnce() {
    EffectMessage original = event();

    ApplyResult first = service.apply(original);
    ApplyResult second = service.apply(original);

    assertEquals(ApplyResult.APPLIED, first);
    assertEquals(ApplyResult.ALREADY_APPLIED, second);
    assertEquals(1L, ledgerRows());
    assertBalance("150.00");
}
```

This test verifies both states:

- **Ledger has 1 row:** ensures a key is recorded at most once.
- **Balance increased by exactly 150:** ensures the business effect is not doubled.

Do not merely assert the service returns `ALREADY_APPLIED`: a buggy implementation could still UPDATE the balance a second time and then return `ALREADY_APPLIED`.

### 11.2. D02: two distinct business events with the same amount

```java
@Test
void distinctEventIdsAreBothAppliedEvenWithSamePayloadAmount() {
    EffectMessage first = event();
    EffectMessage second = new EffectMessage(
        "tenant-A", "EVT-1025", "S7",
        "BALANCE_APPLY_V1", "ACC-05",
        new BigDecimal("150.00"));

    assertEquals(ApplyResult.APPLIED, service.apply(first));
    assertEquals(ApplyResult.APPLIED, service.apply(second));
    assertEquals(2L, ledgerRows());
    assertBalance("300.00");
}
```

Both events increase the balance by 150, yet carry different `eventId`s. If the system deduplicates on the entire serialized payload while ignoring event identity, it can **lose the second effect**. This test protects the distinction between **duplicate delivery** and **two valid events with identical values**.

### 11.3. D03: same effect key with different payload

```java
@Test
void conflictingDuplicateIsRejectedWithoutSecondEffect() {
    service.apply(event());

    EffectMessage conflicting = new EffectMessage(
        "tenant-A", "EVT-1024", "S7",
        "BALANCE_APPLY_V1", "ACC-05",
        new BigDecimal("999.00"));

    IllegalArgumentException failure = assertThrows(
        IllegalArgumentException.class,
        () -> service.apply(conflicting));

    assertTrue(failure.getMessage().contains(
        "Conflicting payload"));
    assertEquals(1L, ledgerRows());
    assertBalance("150.00");
}
```

This is a **data contract** error, not a transient HTTP failure. Never retry this message infinitely. Route it to DLQ/quarantine and alert the producer; capture effect key, old/new hashes, source snapshot, and security-safe diagnostics.

## 12. Testing concurrent duplicates on the same database

Sequential tests do not expose `check-then-act` races. You must make **multiple transactions start nearly simultaneously** on the same effect key.

### 12.1. D04: 16 threads applying one event concurrently

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

@Test
void concurrentDuplicateDeliveriesCommitExactlyOneEffect()
        throws Exception {

    int attempts = 16;
    CountDownLatch ready = new CountDownLatch(attempts);
    CountDownLatch start = new CountDownLatch(1);
    ExecutorService pool = Executors.newFixedThreadPool(attempts);
    List<Future<ApplyResult>> futures = new ArrayList<>();

    try {
        for (int i = 0; i < attempts; i++) {
            futures.add(pool.submit(() -> {
                ready.countDown();
                if (!start.await(10, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("Start gate timeout");
                }
                return service.apply(event());
            }));
        }

        boolean allReady = ready.await(10, TimeUnit.SECONDS);
        start.countDown(); // Always open the gate before asserting.
        assertTrue(allReady, "Threads did not reach test barrier");

        int applied = 0;
        int alreadyApplied = 0;
        for (Future<ApplyResult> future : futures) {
            ApplyResult result =
                future.get(30, TimeUnit.SECONDS);
            if (result == ApplyResult.APPLIED) {
                applied++;
            } else if (result == ApplyResult.ALREADY_APPLIED) {
                alreadyApplied++;
            }
        }

        assertEquals(1, applied);
        assertEquals(15, alreadyApplied);
        assertEquals(1L, ledgerRows());
        assertBalance("150.00");
    } finally {
        start.countDown();
        pool.shutdownNow();
        assertTrue(pool.awaitTermination(10, TimeUnit.SECONDS),
            "Executor did not stop; inspect blocked JDBC calls");
    }
}
```

**Why use `CountDownLatch`:** You cannot prove concurrent handling by calling a method 16 times in a loop. The latch forces all threads to the starting gate together, maximizing contention at the unique constraint.

**Do not assume this test forces one fixed transaction winner order.** Threads remain subject to JVM/OS and PostgreSQL scheduling; the test must assert the **final invariants**, not "thread #0 always wins".

**Test stability notes:**

- 16 concurrent JDBC connections may exceed a small HikariCP pool; size the test pool appropriately or lower `attempts` while documenting the limit.
- Future timeouts let the test fail within bounds; they do not immediately interrupt every blocking I/O call.
- If `awaitTermination` fails, investigate DB locks/waits rather than ignoring it to keep CI green.
- This test involves no HTTP or broker because its target is **atomic DB effects**. Those layers require separate tests.

### 12.2. Why Java locks are not a solution for remote workers?

If you write:

```java
private final java.util.Set<String> seen =
    java.util.concurrent.ConcurrentHashMap.newKeySet();

if (seen.add(effectKey)) {
    updateBalance();
}
```

A 16-thread test in one JVM may PASS. Yet:

- Worker JVM B has a separate `seen` set.
- Process restarts wipe memory.
- A crash **after `seen.add` but before DB commit** leaves state inconsistent on retry.
- Cache eviction can let an already-processed key re-enter.

Therefore, a **concurrent set is a single-process optimization**, never a substitute for a durable unique ledger at the business sink.

## 13. Testing transaction rollback and accurate retry after failure

A consumer must also handle the case where **the ledger row was inserted but the transaction has not committed**. If the design marks an event "already processed" prematurely, retries can drop the effect.

### 13.1. D05: exception after ledger INSERT, before business UPDATE

```java
@Test
void rolledBackLedgerDoesNotBurnTheBusinessKey() {
    IdempotentEffectService failing =
        new IdempotentEffectService(
            jdbc, transactionManager,
            message -> {
                throw new IllegalStateException(
                    "Injected after ledger insert");
            });

    assertThrows(IllegalStateException.class,
        () -> failing.apply(event()));

    // Neither ledger row nor effect exists after rollback.
    assertEquals(0L, ledgerRows());
    assertBalance("0.00");

    // Subsequent delivery must execute instead of being treated as duplicate.
    assertEquals(ApplyResult.APPLIED, service.apply(event()));
    assertEquals(1L, ledgerRows());
    assertBalance("150.00");
}
```

This test uses a **fault hook inside the JDBC transaction**. It verifies rollback logic, not a post-commit process crash. Never cite D05 as proof that broker redelivery was tested.

### 13.2. D06: exception after UPDATE but before COMMIT

To test this window, add another hook **immediately after the business UPDATE but before transaction commit**:

```text
BEGIN
  insert ledger
  update account_balance
  testHook.afterBusinessUpdate -> throw
ROLLBACK

expected:
  ledger count = 0
  balance unchanged
  next delivery APPLIED once
```

A test can inject a hook into the test-scoped service or use a faulting `TransactionSynchronization` with proper understanding of commit callbacks. **Do not throw after the transaction has already committed and expect the DB to roll back**.

### 13.3. D07: first transaction rolls back while second waits on the same key

To test unique-index coordination under concurrency:

1. Transaction A inserts the ledger row for key K and pauses at a barrier **before UPDATE/COMMIT**.
2. Transaction B begins the same `INSERT ... ON CONFLICT` and may wait for A to decide.
3. A rolls back due to an injected failure.
4. B proceeds, inserts successfully, and updates balance/commits.
5. Assert balance increased once, ledger has one row, and no blocked transactions remain.

Note that **B is not guaranteed to have reached PostgreSQL lock wait** simply via `Thread.sleep`; to prove real contention, use barriers/hooks, database activity views, or timestamped test logs. Never embed `Thread.sleep(500)` in production services to "reduce races".

### 13.4. D08: failure at database commit

A JDBC commit can fail in different ways:

- The transaction genuinely rolled back.
- The client lost connection **after server commit** before receiving the commit ACK; outcome is uncertain.

Never automatically conclude from a `SQLException` during commit that the business effect did not happen. With a stable effect key, the caller can retry/reconcile: if the ledger committed, it gets `ALREADY_APPLIED`; if not, it can get `APPLIED`. Testing network drops at the commit boundary via a fault proxy or process control is an advanced test separate from exceptions thrown **before commit**.

## 14. Three non-interchangeable levels of testing

A duplicate-message testing program can be structured across clear tiers:

```mermaid
flowchart TD
    U["Unit / pure policy tests<br/>same logical key, conflict classification"] --> I["DB integration tests<br/>PostgreSQL concurrency + rollback"]
    I --> B["Broker integration tests<br/>real redelivery, ACK/reply correlation"]
    B --> E["End-to-end Spring Batch<br/>remote chunk/partition restart"]
    E --> C["Process crash / chaos tests<br/>after commit before ACK"]
```

| Test tier | What it proves | What it **does not** prove |
| --- | --- | --- |
| Pure unit | Key/canonical hash, retry classification | DB unique constraint or broker semantics |
| PostgreSQL/Testcontainers | Atomic ledger, concurrency, rollback | Real broker redeliveries or ACK timing |
| Broker + listener | Real redelivery, ACK/nack, transport headers | Spring Batch remote protocol lifecycle |
| Spring Batch integration | `JobRepository`, `StepExecution`, chunk/restart | Post-commit `SIGKILL` unless actually injected |
| Multi-process chaos | Crash/recovery, pending messages, duplicate effects | Every broker/environment config behaves identically |

### 14.1. "Calling the handler twice" is useful yet insufficient

```java
service.apply(event());
service.apply(event());
```

This snippet tests core idempotency. It **does not verify** that when a worker dies, the broker actually redelivers the message; nor does it verify the consumer configured acknowledgments properly. Avoid naming a test `brokerRedeliversAfterCrash` if it merely calls a method twice.

### 14.2. Tests require transport observability

Depending on middleware, record:

- Logical request/correlation key.
- Broker message ID and delivery attempt metadata where available.
- Consumer instance/worker ID.
- ACK/nack or transaction completion evidence.
- Handler start/end and business commit marker.
- Reply/correlation ID accepted by the manager.

**Never use a transport "redelivered" flag as an idempotency mechanism**. A producer can publish a duplicate logical message with a new broker ID and `redelivered=false`, yet the effect key must still deduplicate it.

## 15. Broker integration: testing a consumer with manual ACK

Illustrative example using RabbitMQ/Spring AMQP. The goal is clarifying the **business commit before ACK** path, not replacing Spring Batch remote chunking's internal worker handler.

### 15.1. Sample listener for a standalone business event

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.stereotype.Component;

@Component
final class BalanceEventListener {
    private final IdempotentEffectService service;

    BalanceEventListener(IdempotentEffectService service) {
        this.service = service;
    }

    @RabbitListener(
        queues = "${app.balance.queue}",
        ackMode = "MANUAL"
    )
    public void onMessage(
            EffectMessage message,
            Channel channel,
            @Header(AmqpHeaders.DELIVERY_TAG) long tag)
            throws IOException {

        // TransactionTemplate inside the service completes before
        // apply() returns, PROVIDED no outer TX is active.
        service.apply(message);

        // ACK after durable effect. If ACK is lost and the broker
        // redelivers, the unique ledger makes the retry a no-op.
        channel.basicAck(tag, false);
    }
}
```

**Integration requirements for this snippet to run in an application:**

- Spring AMQP listener container, queue, converter deserializing `EffectMessage`, `ConnectionFactory`, and broker must be configured.
- `IdempotentEffectService` must be a Spring bean or wired with the right datasource/transaction manager.
- `@RabbitListener` must be enabled per your Spring Boot/Spring AMQP configuration.
- Message format, authentication, retry/DLQ policies, and consumer concurrency must be versioned and tested.
- In the sample code, `TransactionTemplate` must **actually own the commit boundary**; if an outer transaction already exists, `apply()` may merely join it and **not have committed upon return**. Never ACK before the real transaction commits.
- For messages with permanent conflict outcomes, the listener needs a **reject/quarantine** policy instead of throwing and causing infinite broker requeues.

**Important for Spring Batch:** This is a **consumer for standalone business events**, not a pattern for directly replacing `ChunkProcessorChunkHandler`/`StepExecutionRequestHandler` with `EffectMessage`. Remote chunking/partitioning has its own wire protocol; tests must use the builders/handlers/message contracts of your actual Spring Batch Integration version.

### 15.2. Testing manual ACK with real RabbitMQ

Run RabbitMQ in a test container with a manual-ACK queue and bounded consumer prefetch:

1. Publish logical event K with immutable content.
2. Consumer #1 receives K and `service.apply(K)` commits.
3. Inject a fault at a test hook **after commit but before `basicAck`** (such as closing the channel/JVM).
4. Verify the broker has not confirmed delivery, and the message is **redelivered** to consumer #2.
5. Consumer #2 calls `apply(K)` and gets `ALREADY_APPLIED`.
6. #2 ACKs cleanly per protocol.
7. Assert ledger count = 1, balance incremented once, queue eventually resolved, and redelivery was **observed**.

If the test environment merely calls one receiver twice manually, **do not** mark D09/D10 as "verified broker redelivery".

### 15.3. RabbitMQ Testcontainers: reference configuration

```java
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class RabbitDuplicateDeliveryIT {

    @Container
    static final RabbitMQContainer rabbit =
        new RabbitMQContainer(
            "rabbitmq:3.13-management");

    // When using Spring Boot:
    // @DynamicPropertySource sets spring.rabbitmq.host/port,
    // username/password from the container.
    //
    // Requires real queues/bindings, publisher, and listener container,
    // plus latches/metrics to await ACK and redelivery with a bounded timeout.
    //
    // Tests must never simply invoke listener.onMessage(...) manually.
}
```

This is a **skeleton**, not a complete runnable test; select compatible Spring Boot/Spring AMQP versions, wire listener/publisher beans, and even separate processes if truly killing a worker. For JMS, use a matching broker container and test `CLIENT_ACKNOWLEDGE`/transacted sessions per contract. Different brokers support duplicate redelivery differently, so **never copy RabbitMQ assumptions blindly onto JMS or Kafka**.

### 15.4. Lost ACK and duplicate reply scenario

A message may be **processed and replied to successfully**, yet the ACK never reaches the broker. On redelivery, a worker can emit a **second reply** for the same logical request. The manager must rely on correlation/protocol:

```text
request K
  delivery 1 -> worker commit K -> reply OK (received)
  ACK lost
  delivery 2 -> worker no-op K -> reply OK again

Manager:
  accept one logical completion of K
  ignore/log duplicate completion according to protocol
  do not aggregate READ/WRITE/business effects twice
```

The business ledger protects outputs, yet **does not automatically deduplicate replies** inside the manager queue. Tests must exercise the actual handler/correlation in Spring Batch Integration or your orchestrating application.

### 15.5. Never ACK "success" before output is durable

An anti-pattern:

```text
receive(K)
ACK(K)                 <-- too early
startDatabaseWrite(K)
worker crashes
=> broker does not redeliver, effect K may be lost
```

Safe options depend on the protocol:

- ACK after the business effect commits; or
- Ensure message/session transactions and business transactions have verified coordination; or
- Use transactional inbox/outbox + reconciler.

Never assume an **AMQP channel transaction** and a JDBC transaction automatically form a **distributed ACID transaction** simply because both live inside one Spring bean.

## 16. Remote chunking: duplicating a chunk differs from duplicating an item

Suppose the manager reads 5,000 invoices with chunk size = 100 and dispatches 50 `ChunkRequest`s. Each request carries many items. When a chunk is redelivered:

```mermaid
sequenceDiagram
    participant M as Manager
    participant MQ as Message broker
    participant A as Worker A
    participant B as Worker B
    participant DB as Business DB
    M->>MQ: ChunkRequest seq=7 (100 items)
    MQ->>A: Delivery #1 of seq=7
    A->>DB: Commit effects for items 601..700
    Note over A,MQ: Worker crashes before reply/ACK
    MQ->>B: Redelivery of seq=7
    B->>DB: Re-evaluate effects 601..700
    Note over DB: Ledger skips effects already applied
    B-->>M: ChunkResponse correlated to seq=7
```

**Sequence numbers are illustrative**, not necessarily the exact IDs/offsets assigned by your installed Spring Batch version. Use real protocol correlation rather than manually tampering with internal headers/payloads.

### 16.1. D09: lost reply after committing an entire chunk

Test:

1. Manager publishes a chunk containing known business source IDs.
2. Worker A processes/writes and commits fully to PostgreSQL.
3. Block or drop the reply after commit (or kill the worker before replying).
4. Broker/transport redelivers the exact logical chunk; observe the second delivery.
5. Worker B reprocesses the request.
6. Verify **each item effect key** has at most one committed ledger row.
7. Manager receives one valid logical result for the chunk without double-incrementing business write counts/aggregates.
8. Checkpoints/restarts do not skip subsequent chunks.

If the manager already committed a checkpoint, broker redelivery may occur without necessarily creating the same worker execution as before. **Never assume specific manager sequencing without inspecting your transport/handler configuration**.

### 16.2. D10: worker commits partial effects outside the chunk transaction

Within a chunk, if a worker calls an API outside the database transaction and 40/100 HTTP POSTs succeed before the worker crashes, redelivering the chunk can resend those 40 POSTs.

The right solution is not merely `chunk size=100`:

- Every POST carries a stable idempotency key, and the API server prevents double effects.
- Or the worker writes a durable outbox/ledger and an idempotent publisher emits the effects.
- Non-idempotent external calls require reconciliation/compensation.
- Tests must verify the **HTTP target** (server side), not just the worker's DB.

### 16.3. D11: two redeliveries of the same chunk running concurrently

A broker/consumer topology or duplicate producer publish can cause two handlers to receive logical chunk K simultaneously (even with distinct broker delivery IDs). Test A and B processing the same 100 items concurrently:

- Zero duplicate business effects for any item.
- Zero corruption of writer state or shared reader buffers.
- Zero threads concurrently appending to a single unprotected output file.
- If the manager receives duplicate `ChunkResponse`s, only one logical completion is counted.

**Never use `@StepScope` to claim automatic thread safety.** Within the same worker `StepExecution` or singleton writer, mutable state can still be shared.

### 16.4. D12: one poison record in a chunk

If one item violates schema, the worker must not redeliver the entire chunk forever. Test:

- Classify validation exceptions as permanent.
- Do not retry all 100 items unboundedly.
- Move the item/request to quarantine or fail the step per business rules.
- Preserve audited source identity and reason for intentional replay after fixing.
- Never treat ACKing/dropping the chunk as success when the remaining 99 items are not durable.

## 17. Remote partitioning: duplicate requests and the dual-worker-owner problem

In remote partitioning, the manager sends a `StepExecutionRequest` to a worker. The worker loads the repository-backed `StepExecution` and runs the worker `Step`. A partition can run for minutes and commit many chunks, unlike a single short-transaction business message.

### 17.1. D13: duplicate `StepExecutionRequest` while the old worker is still alive

```mermaid
sequenceDiagram
    participant M as Manager
    participant MQ as Broker
    participant A as Worker A
    participant B as Worker B
    participant JR as JobRepository
    participant DB as Business DB
    M->>MQ: StepExecutionRequest for partition P
    MQ->>A: Delivery #1
    A->>JR: Load StepExecution P
    A->>DB: Commit chunks 1..5
    Note over M,A: Heartbeat/reply delayed
    M->>MQ: Duplicate/retry request P
    MQ->>B: Delivery #2
    B->>JR: Tries to load/run same logical P
    A->>DB: Worker A may still be writing
    Note over A,B: Risk of two active owners
```

Tests must answer **who is allowed to persist business effects**, not merely whether two handlers throw `OptimisticLockingFailureException`. Repository optimistic locking catches competing metadata updates, yet **side effects in another database/API may have already committed before a metadata conflict is detected**.

**Testing rules:**

1. Use the same partition identity/`StepExecution` per your real protocol version.
2. Pause worker A at a hook **after it commits several chunks** but before finishing the partition.
3. Redeliver the request or simulate a manager timeout so worker B picks it up.
4. Inspect repository statuses/versions and worker ownership.
5. If both workers keep running, the sink must enforce idempotency/fencing; otherwise, the test must **FAIL or flag intervention required**, never PASS.
6. After valid failover/restart, every source item in the partition has the exact expected business effect.

### 17.2. D14: fencing a stale worker

For ordered state or side effects prohibiting concurrent duplicate writes, a per-effect-key ledger alone may not stop an **old-generation worker A** from writing after B takes ownership. An ownership protocol can use a `generation`:

```text
partitionKey = snapshot-S7|range-1000-1999
owner A      = generation 8
owner B      = generation 9

Business sink accepts write only if
  currentOwnerGeneration == suppliedGeneration
and
  business effect key not yet committed.
```

For *fencing* to mean anything, the generation check must occur at the **exact atomic boundary** as the business mutation (or the external sink must enforce fencing tokens). Checking a lease only at the start of `ItemProcessor` and calling HTTP five minutes later leaves a race window open: ownership can change mid-call.

### 17.3. Never treat lease expiry as a kill signal

A worker that loses network connectivity to the coordinator may fail to renew its lease while still reaching the business DB. If the manager times out and spawns B:

```text
T0: A generation 8 is writing to DB
T1: A loses heartbeat
T2: Lease expires
T3: Manager assigns B generation 9
T4: A keeps writing if sink does not check fencing
```

Tests must verify at least one guarantee:

- A is confirmed stopped before B starts work; or
- The sink rejects any write carrying a stale generation; or
- Business side effects are proven idempotent/commutative under concurrent execution.

If none can be proven, recovery should stop at **REVIEW/manual intervention** rather than automatic redispatch.

### 17.4. D15: two partitions accidentally overlap on the source

To test concurrency comprehensively, build a partition plan intentionally assigning item ID 1500 to two ranges:

```text
partitionA: source_id 1000..1500
partitionB: source_id 1500..2000
```

Item 1500 can be read twice **without any broker redelivery**. The test should:

1. Fail the manifest validator on overlap if the business contract demands disjoint partitions.
2. If allowed to reach the sink test, verify the ledger prevents double effects.
3. Separate the `partition_overlap_violation` metric from `broker_redelivery_total` for accurate root-cause analysis.

**Idempotency is the last line of defense**, never an excuse to skip partition and snapshot validation.

## 18. Real process crash after commit but before ACK/reply

A very common mistake is placing a test hook **before database commit** and calling it a "post-commit crash". Such a test fails to prove the consumer is safe when a transaction is already durable while transport remains unaware of the outcome.

### 18.1. Choosing the exact boundary

```text
Worker process:
  receive(message K)
  result = service.apply(K) // returns AFTER COMMIT if service owns TX
  signal test harness: AFTER_DB_COMMIT_BEFORE_ACK
  block at test-only barrier
  broker.ack(K)

Test controller:
  wait for signal with deadline
  independently query ledger K from another DB connection
  assert ledger K durable
  forcibly kill worker process
  start replacement worker
  wait for broker redelivery of K
  query ledger and business state again
```

**If `service.apply` participates in an externally opened transaction**, `apply` returning does not prove commit occurred. For a Spring Batch chunk step, understand the worker's transaction lifecycle and place the fault hook **after actual commit of the protected resource**; you may coordinate a test-only `TransactionSynchronization.afterCommit`, without confusing that hook with automatic broker ACK. Verify against your specific adapter code/config version.

### 18.2. D16: test controller killing the process

Pseudo harness (illustrative guide for turning into an integration test in your project):

```java
// In the test process (NOT the same JVM as the worker):
Process worker = startRealWorkerProcessWithTestHook();

publishBusinessMessage(event());
awaitSignal("AFTER_DB_COMMIT_BEFORE_ACK", 20_000);
assertEquals(1L, queryDurableLedgerFromSeparateConnection());

worker.destroyForcibly();  // equivalent to hard kill for fault testing
assertTrue(worker.waitFor(10, TimeUnit.SECONDS));

Process replacement = startRealWorkerProcess();
awaitBrokerDeliveryCountAtLeast(2, 30_000);
awaitMessageAcknowledgedByReplacement(30_000);

assertEquals(1L, queryDurableLedgerFromSeparateConnection());
assertBalance("150.00");
assertNoUnresolvedMessageOrDuplicateEffect();
```

`startRealWorkerProcessWithTestHook`, `publishBusinessMessage`, `awaitSignal`, and `awaitBrokerDeliveryCountAtLeast` are **test harness placeholders**, not built-in Java/Spring Batch APIs. Do not treat the snippet as an executable JUnit test without implementing the process launcher, broker probing, cleanup, and timeout handling.

This is a **true process-level test**, not an in-transaction exception test. Run it only in an isolated, controlled environment—never kill production workers processing real data.

### 18.3. Do not trust status solely from the process being killed

If the worker emits "COMMITTED" over a socket before the DB transaction is truly durable, the controller may kill too early. Therefore:

1. Emit the hook **only after true commit**.
2. Have the test process read the ledger over a **new connection/transaction**.
3. Confirm the durable row is visible from the DB, not an in-worker cache.
4. Only then kill at the barrier before ACK/reply.

The test must also verify ACK **had not happened** before the kill. If the listener container auto-ACKed or the channel committed, the broker may not redeliver, and the test must **FAIL/INCONCLUSIVE** rather than pretending duplicate delivery was proven.

### 18.4. Restarting does not mean every piece of work is auto-claimed

With remote partitioning, after a manager/worker crash, `JobRepository` may still show `STARTED` or `UNKNOWN`; restart handling must follow the valid lifecycle and confirm the old worker has stopped. Never edit `BATCH_STEP_EXECUTION.STATUS` directly just to make a test pass.

For a standalone business consumer, the broker can redeliver after process disconnect. The two cases must be tested with **the exact topology used in production**, never treating a standalone `@RabbitListener` consumer test as proof for all Spring Batch remote handlers.

## 19. Restarting the same JobInstance after duplicate delivery

Spring Batch keys `JobInstance` by job name and identifying `JobParameters`. Restarting a failed job creates a new `JobExecution` for the **same `JobInstance`**, while business effect keys remain stable.

### 19.1. D17: restart creates no new duplicate effects

Example:

```text
Job name:       settlementImportJob
tenantId:       tenant-A           (identifying)
businessDate:   2026-11-26        (identifying)
snapshot:       S7                (identifying)
run.id:         omitted

JobExecution #501:
    worker partition 1 COMPLETED
    worker partition 2 FAILED after 17 chunks committed

JobExecution #502:
    restart SAME JobInstance
    partition 2 resumes/replays as required

Expected:
    same source business effect keys
    no duplicate balance effects
    all valid input event IDs reconciled
```

**Do not do this:**

```java
new org.springframework.batch.core.JobParametersBuilder()
    .addLong("run.id", System.currentTimeMillis())
    .toJobParameters();
```

If `run.id` is identifying (the default for this overload), it creates a different `JobInstance` and can re-read/re-write the entire source. For an intentional business rerun, define the snapshot/version and idempotency contract explicitly.

### 19.2. Testing checkpoints requires more than ledger counts

On restart:

1. `ItemStream.open/update/close` and `ExecutionContext` must be used properly in readers/writers.
2. Input snapshot and partition plan remain unchanged for the same `JobInstance`.
3. Already-`COMPLETED` worker `StepExecution`s are not re-run contrary to policy.
4. Chunks with ambiguous commit/rollback states are replayed safely.
5. Outputs across all partitions are reconciled against the source manifest.
6. Never call `JobOperator.stop` and assume remote workers are immediately dead; stop is cooperative.

`StepExecution` provides `READ_COUNT`, `WRITE_COUNT`, and `ROLLBACK_COUNT`, yet **has no standard `duplicate_message_count` column** in metadata. To know exact redeliveries and physical effects, add dedicated instrumentation.

### 19.3. D18: crash before JobRepository saves checkpoint

If the business database and `JobRepository` do not share a transaction/resource, this can happen:

```text
business effect K: COMMITTED
JobRepository checkpoint for K: not yet durable
worker crashes
restart reader re-emits K
ledger detects K already applied
```

Tests must target the exact window after business commit and before metadata checkpoint (or simulate with two datasources and a failure hook) and verify zero double effects. Never claim Spring Batch commits two resources atomically by default.

### 19.4. D19: duplicates from two different JobInstances

A scheduler might accidentally launch the same dataset twice under two different sets of identifying parameters. If the business contract allows an effect **at most once across both `JobInstance`s**, the effect key must not depend on `JobExecutionId` or `run.id`. Tests should run two different `JobInstance`s over the same source events and inspect committed effects.

Conversely, if each snapshot represents a fresh computation updating a separate versioned projection, design the sink/key contract accordingly. You cannot decide "dedup across all `JobInstance`s" from framework defaults alone.

## 20. Spring Batch integration tests: inspecting Job, Step, and business effects together

After testing the JDBC service, run the application's actual **job/step topology**. If you replace remote message workers with mocks, the test fails to check:

- How `JobRepository` creates/restarts `JobExecution` and `StepExecution`.
- Chunk commit/retry/skip policies during broker redelivery.
- `ExecutionContext`/reader checkpoints.
- Worker concurrency and transaction managers.
- `PartitionHandler`, message correlation, reply timeouts, and worker ownership.

### 20.1. `@SpringBatchTest` and test utilities

With Spring Batch Test 5.x, `@SpringBatchTest` provides utilities for testing jobs/steps once the Spring context is properly configured. Skeleton example using Spring Boot 3.x:

```java
import org.junit.jupiter.api.Test;
import org.springframework.batch.core.BatchStatus;
import org.springframework.batch.core.JobExecution;
import org.springframework.batch.core.JobParameters;
import org.springframework.batch.core.JobParametersBuilder;
import org.springframework.batch.test.JobLauncherTestUtils;
import org.springframework.batch.test.context.SpringBatchTest;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import static org.junit.jupiter.api.Assertions.*;

@SpringBatchTest
@SpringBootTest(properties = {
    "spring.batch.job.enabled=false"
})
class RemoteChunkingJobIT {
    @Autowired JobLauncherTestUtils launcherTestUtils;

    @Test
    void jobReconcilesDuplicateChunkDelivery() throws Exception {
        // Arrange: real test broker, worker listener(s), DB fixtures,
        // immutable source manifest, fault-injection hook.
        // Inject duplicate/lost reply at the chosen commit boundary.

        JobParameters parameters = new JobParametersBuilder()
            .addString("tenantId", "tenant-A", true)
            .addString("businessDate", "2026-11-26", true)
            .addString("snapshotVersion", "S7", true)
            .toJobParameters();

        JobExecution execution =
            launcherTestUtils.launchJob(parameters);

        assertEquals(BatchStatus.COMPLETED,
            execution.getStatus());

        // Assert ledger + business output + broker redeliveries,
        // not just the JobExecution status.
    }
}
```

**This is a test architecture skeleton**, not a complete integration test: declare a single `Job` bean or call `JobLauncherTestUtils.setJob`, and configure datasource/`JobRepository`, broker, remote workers, source fixtures, and fault hooks. `@SpringBatchTest` **does not spawn worker JVMs** or generate duplicate deliveries on its own.

If a test runs within a single Spring application context, it can miss worker isolation, broker network failures, and cross-process startup/failover. At least one test tier must run a broker alongside real worker processes or equivalent containers.

### 20.2. Scoping test counts properly

In partitioning, the manager `StepExecution` may aggregate worker counters; **never add manager counts + all worker counts** to infer unique business items. In remote chunking, one chunk request does not map to its own `StepExecution`. Execution counters provide observability, while **the ledger + source manifest** determine effect correctness.

### 20.3. Testing reader checkpoints and retries

A restart test must:

1. Seed an immutable input snapshot with known IDs.
2. Run the job until several chunks commit.
3. Inject a failure (read/process/write or kill worker) at the exact boundary.
4. Inspect `BATCH_STEP_EXECUTION_CONTEXT`/`ExecutionContext` and worker statuses via safe APIs.
5. Restart with the same identifying parameters after valid recovery.
6. Compare output source IDs and business effects against the manifest.

**Do not modify source files, query ordering, or partition plans** between attempts and then blame any mismatch on a "duplicate message" bug. Unstable source inputs are a separate failure mode requiring dedicated tests.

## 21. Comprehensive duplicate-message testing matrix

Cases D01–D19 were covered in detail; this section expands the scenarios required before scaling across multiple JVMs.

| ID | Duplicate/fault type | Initial condition | Must assert |
| --- | --- | --- | --- |
| D01 | Sequential duplicate | Same event twice | `APPLIED` once; accurate balance |
| D02 | Two legitimate events, same amount | Distinct event IDs | Both applied |
| D03 | Same key, conflicting payload | Changed amount | Conflict; zero double effect |
| D04 | 16 concurrent duplicates | Multi-transaction start barrier | One winner, rest no-op |
| D05 | Exception after ledger INSERT | Rollback before business update | Ledger does not "burn" key |
| D06 | Exception after business UPDATE | Rollback before commit | Ledger and effect both roll back |
| D07 | Transaction A rolls back while B waits on unique key | Competing transactions | B wins cleanly; one effect |
| D08 | Ambiguous DB commit outcome | Network drop at commit boundary | Reconcile, zero double effect |
| D09 | Remote chunk reply lost after commit | Redeliver chunk | One effect per item |
| D10 | Side effect outside chunk transaction | 40/100 POSTs succeeded | Server-side key/outbox prevents duplicates |
| D11 | Concurrent duplicate chunks | Two workers handle same chunk | Zero double effects |
| D12 | Poison item | Invalid item in chunk | Bounded retry/quarantine |
| D13 | Duplicate `StepExecutionRequest` | Worker A still active | Safe ownership/repo/sink |
| D14 | Zombie worker stale generation | Worker B takes over | Stale writes rejected |
| D15 | Overlapping ranges | Two partitions share an item | Plan validator fails; sink protects |
| D16 | `SIGKILL` after DB commit before ACK | Real worker process | Real broker redelivery, one effect |
| D17 | Restart `JobInstance` | Failure after several chunks | Complete data, same identity |
| D18 | Business effect committed, checkpoint not | Two resources | Replay does not multiply effects |
| D19 | Two `JobInstance`s on same source | Different parameters | Domain-level duplicate policy honored |
| D20 | Broker ACK before DB commit | Misconfigured consumer | Test catches lost effect; fails |
| D21 | ACK/reply sent twice | Duplicate delivery | One logical completion at manager |
| D22 | High broker consumer prefetch | Many in-flight messages | Capacity bounded, no storm |
| D23 | Multiple worker pods restart simultaneously | Recovery surge | Rate/concurrency caps hold |
| D24 | DLQ replay after data fix | Same source event ID | One effect; no lost event |
| D25 | Different message IDs, same event key | Producer republish | Deduplicated by business key |
| D26 | Same broker ID, new business key | Bad producer/transport test | Does not wrongly dedup valid work |
| D27 | Backpressure & retry saturation | Downstream HTTP 503 | Physical calls bounded |
| D28 | Manager disconnects while worker lives | Ongoing remote step | No uncontrolled dual owners |
| D29 | Single output file writer | Two duplicate workers | No interleaved writes to same file |
| D30 | Quota coordinator down | Distributed permits | Does not bypass hard limits against policy |

### 21.1. D20: deliberately introducing the premature-ACK anti-pattern so tests catch it

A negative test can configure the consumer to ACK before the business transaction commits, then kill the worker before the DB write. If the message disappears and the ledger stays empty, the test proves the implementation is **unsafe**. This negative test must **deliberately FAIL the quality gate**, not expect "everything still succeeds".

### 21.2. D21: duplicate replies

Deliver two `ChunkResponse`s or equivalent responses with the same logical correlation (in a manner valid for the protocol/framework) and verify the manager:

- Does not count the completed chunk twice.
- Does not increment business totals twice.
- Does not transition `JobExecution` to a wrong terminal state due to an old reply.
- Emits logs/metrics to investigate duplicate replies.

Do not manually tamper with an internal Spring Batch Integration sequence field just to fake duplicates without validating the message contract; use real message replay or a version-matched test adapter.

### 21.3. D22/D27: preventing retry storms on duplicates

If duplicate messages replay while an HTTP API returns 503, workers may retry inside listeners while the broker keeps redelivering. Configure:

```text
HTTP SDK max attempts:       1
Spring Batch transient retry: bounded, e.g. 3 attempts
Broker redeliveries:        bounded + DLQ policy
Global HTTP RPS:            must remain within service quota
Concurrent worker requests: bounded
Retry delay:                exponential with jitter
```

These numbers are examples, not automatic configurations. Count physical HTTP calls and queue age: **seeing many deliveries never justifies increasing concurrency unboundedly**. Retry layers must coordinate deadlines/`Retry-After` and error classification; poison payloads never heal through retries.

## 22. Post-test reconciliation SQL: never measure by intuition

### 22.1. Counting effects per account

```sql
SELECT
    tenant_id,
    account_id,
    COUNT(*) AS unique_effects,
    COALESCE(SUM(delta), 0) AS sum_effect_delta
FROM applied_business_effect
GROUP BY tenant_id, account_id
ORDER BY tenant_id, account_id;
```

Because the primary key `(consumer_name, effect_key)` prevents duplicate ledger rows, `COUNT(*)` reflects **committed effect keys** in this table, not listener invocation counts. Always compare against the source manifest and actual balances.

### 22.2. Reconciling balances against the ledger

For the lesson fixture where **initial balance = 0**, all account mutations went through the ledger, and no manual adjustments exist:

```sql
SELECT
    a.tenant_id,
    a.account_id,
    a.balance,
    COALESCE(SUM(e.delta), 0) AS expected_from_ledger,
    a.balance - COALESCE(SUM(e.delta), 0) AS difference
FROM account_balance a
LEFT JOIN applied_business_effect e
  ON e.tenant_id = a.tenant_id
 AND e.account_id = a.account_id
GROUP BY a.tenant_id, a.account_id, a.balance
HAVING a.balance <> COALESCE(SUM(e.delta), 0);
```

Expect **0 rows**. For systems with non-zero initial balances or multiple operation types, adapt the formula to **actual business reconciliation**; never assume every balance equals the ledger sum if other mutation sources exist.

### 22.3. Finding source events missing committed effects

Assuming the project maintains an immutable manifest table:

```sql
-- source_effect_manifest is an illustrative application table;
-- not included in the minimal schema in section 6.
SELECT
    m.effect_key,
    m.tenant_id,
    m.event_id
FROM source_effect_manifest m
LEFT JOIN applied_business_effect e
  ON e.consumer_name = m.consumer_name
 AND e.effect_key = m.effect_key
WHERE m.run_key = :runKey
  AND m.expected_action = 'APPLY'
  AND e.effect_key IS NULL;
```

Without a durable source manifest, it is difficult to prove **zero data loss** across many retries. `COUNT(*)` source = `COUNT(*)` ledger is insufficient if one source ID applied twice while another was skipped (even when the ledger primary key guards distinct effect keys, compare the full key set).

### 22.4. Detecting same-key republishes with differing payloads

A single unique ledger row does not expose failed duplicate attempts. Record a safe conflict audit—for example, an `effect_conflict_audit` table/stream storing:

```text
consumerName
effectKey (may be redacted/hashed in logs)
storedPayloadHash
incomingPayloadHash
workerId / JobExecution context
firstSeenAt / conflictAt
broker correlation
resolution state
```

Never dump raw payment/customer payloads containing PII or secrets into logs just to debug duplicates; enforce access control and retention.

### 22.5. Querying JobRepository

```sql
SELECT
    STEP_EXECUTION_ID,
    JOB_EXECUTION_ID,
    STEP_NAME,
    STATUS,
    READ_COUNT,
    WRITE_COUNT,
    FILTER_COUNT,
    COMMIT_COUNT,
    ROLLBACK_COUNT,
    READ_SKIP_COUNT,
    PROCESS_SKIP_COUNT,
    WRITE_SKIP_COUNT,
    START_TIME,
    END_TIME,
    LAST_UPDATED
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = ?
ORDER BY STEP_EXECUTION_ID;
```

**There is no standard `DUPLICATE_MESSAGE_COUNT` column** here. A rollback does not correspond 1:1 with message redeliveries or HTTP retries. When partitioning uses manager summary counters, never sum manager summaries with worker counters to count unique items.

`LAST_UPDATED` is not an exact periodic heartbeat; a worker waiting on a slow API may not update the repository. To tell whether a worker is alive, use independent liveness/progress metrics.

## 23. Metrics and tracing for duplicate messages

| Metric | Scope | Used to detect |
| --- | --- | --- |
| `broker_deliveries_total` | Queue/consumer | Total physical deliveries |
| `broker_redeliveries_total` | Queue/reason | Redeliveries from ACK/requeue/crash |
| `handler_invocations_total` | Worker/operation | How many times handler ran |
| `business_effect_applied_total` | Operation | Newly committed effects |
| `business_effect_duplicate_total` | Operation | Effects matching existing hash |
| `business_effect_conflict_total` | Operation | Same key, differing payload |
| `business_effect_rollback_total` | DB/operation | TX rollbacks before commit |
| `broker_unacked_messages` | Queue | In-flight unacknowledged messages |
| `broker_oldest_message_age` | Queue | Poison loops or backpressure |
| `retry_attempts_total` | Exception/downstream | Retry storms |
| `job_restart_total` | Job class/reason | High replay rate |
| `worker_stale_generation_reject_total` | Partition pool | Whether fencing is working |
| `db_unique_conflict_wait_seconds` | Data source | Hot-key contention |
| `checkpoint_lag_seconds` | Step group | Stalled progress |
| `reconciliation_missing_effects` | Snapshot | Unprocessed inputs |

### 23.1. Do not equate duplicate ratio with error ratio

A healthy at-least-once system can experience 1% redeliveries with **0 duplicate effects**. The key indicators are:

\[
\text{physicalAmplification} =
\frac{\text{physical handler attempts}}
     {\text{distinct logical effects}},
\]

and:

\[
\text{businessDuplicateViolationCount}=0.
\]

Over short windows, denominator and numerator may diverge because effects start earlier or commit later; use proper correlation and dataset scopes rather than firing false alerts on a single one-minute ratio.

### 23.2. Distinguishing "saw duplicate" from "no-op correctly"

A redelivered message may be:

- Rejected by the framework because the worker `StepExecution` already completed.
- Identified by the business ledger as `ALREADY_APPLIED`.
- Dropped due to a validation failure.
- Sent to DLQ by the broker before processing.
- Triggering a real duplicate effect (bug).

Never lump all cases into an unclassified `duplicate_total` metric. When debugging, knowing **which layer** prevented reprocessing is critical.

### 23.3. Cardinality and sensitive data

Never use `effectKey`, `sourceEventId`, `JobExecutionId`, message ID, or `invoiceId` as high-cardinality labels in Prometheus/Micrometer. Use bounded tags like `operation`, `workerPool`, `statusClass`, `outcome`, and `reason`. Correlation IDs belong in structured logs/traces governed by access control and sampling policies.

## 24. DLQ, backpressure, and bounding duplicate retries

An unprocessable message may be redelivered repeatedly by the broker, yet **not every error deserves a retry**. Duplicate-message tests will create massive load if permanent exceptions immediately requeue.

### 24.1. Error classification by recoverability

| Error | Retry? | Condition/action |
| --- | --- | --- |
| Transient HTTP 503/502 | Yes, bounded | Jittered backoff, deadline, global quota |
| HTTP 429 | Conditionally | Honor `Retry-After` and rate limits |
| JDBC deadlock/serialization failure | Possible | Retry the **entire transaction** after rollback |
| DB connection pool exhausted | Carefully | May indicate internal saturation; reduce concurrency |
| Duplicate same key, same payload | Do not retry effect | No-op, ACK/reply per protocol |
| Duplicate same key, different hash | Not by default | Conflict/quarantine/alert |
| Validation/schema error | Not by default | DLQ, quarantine, fix source/code |
| HTTP POST committed, response lost | Never retry blindly | Stable server idempotency key or status lookup |
| Worker crash before ACK | Broker may redeliver | Consumer must be idempotent |
| Manager timeout, worker alive | Never redispatch blindly | Ownership/repository reconciliation |
| Unknown DB commit outcome | Reconcile | Query ledger/business state before concluding |

### 24.2. Duplicate amplification across stacked retry layers

Illustrative example:

```text
Spring Batch fault-tolerant retry: 3 attempts
HTTP client retry internally:    2 attempts
Broker redelivery:               4 deliveries

Potential nested amplification:
    3 * 2 * 4 = 24 physical HTTP requests
    for one logical effect under matching failure path.
```

This is an **illustrative upper bound**, since brokers redeliver chunks (containing multiple items) and each layer has its own policies/cancellation. Never multiply 24 directly by `requests/s` to estimate QPS; measure timings, concurrency, and backoff.

### 24.3. Consumer backpressure and bounded retries

- Cap worker concurrency, broker prefetch, and outstanding chunk requests.
- Enforce `retryLimit`/elapsed-time deadlines at the layer owning the error; never let the HTTP SDK, Batch, broker, and scheduler all retry silently without bounds.
- When downstream is overloaded, **never ACK/drop non-durable work** just to shrink queue depth.
- Use retry topics/dead-letter routing or delayed recovery when supported by the broker, avoiding immediate requeue hot loops.
- Every DLQ message must carry source identity, correlation, attempt history, and reason; replaying after a fix preserves the **same business key**.
- During prolonged downstream outages, fail/defer the Job per SLA rather than endlessly spawning new `JobInstance`s with random `run.id`s.

### 24.4. Manual replay from DLQ must remain safe

Investigating a DLQ message, fixing configuration, and replaying:

```text
delivery #1: worker committed K but reply lost
delivery #2: handler failed after reading K
DLQ contains logical request K
operator replays K after fix
delivery #3: consumer sees ledger K -> ALREADY_APPLIED
```

If an operator changes `eventId` or generates a new idempotency key during replay, it can be treated as a **new effect**, causing a double charge/balance credit. Manual replay tests must enforce preserving the stable source identity.

## 25. Planning CI, staging, and chaos testing

### 25.1. Three test groups with different cadences

| Group | Where it runs | Duration/scenarios | Goal |
| --- | --- | --- | --- |
| **Fast tests** | Every pull request | Pure key/hash/exception policies | Catch common logic bugs |
| **Database integration** | Main CI | PostgreSQL Testcontainers, 16 concurrent threads | Unique constraints/transactions |
| **Broker integration** | Extended CI/staging | RabbitMQ/JMS + real listeners | ACK/redelivery/correlation |
| **Process crash** | Staging/nightly chaos | `SIGKILL`, network faults, broker restarts | Ambiguous commits/failover |
| **Scale/load** | Pre-release/performance | 1/2/8/16/32 workers, large inputs | Contention and retry storms |

Separating fast tests from chaos keeps pull requests free of sleeps and minutes-long outage simulations. That **does not mean skipping chaos at release gates** if production relies on at-least-once delivery.

### 25.2. Test timeouts must never hang CI

Every wait:

- `CountDownLatch.await(timeout)`
- `Future.get(timeout)`
- Waiting for message redelivery
- Waiting for `StepExecution` terminal state
- Waiting for process exit
- Waiting for queue ACK/empty

...must carry a **deadline and diagnostics**. On expiry, dump metrics/queue depths/worker liveness, fail the test, and clean up processes/containers. Never use untimeouted `while(true)` polling or fixed `Thread.sleep(60_000)` instead of observable conditions.

### 25.3. Use deterministic synchronization rather than luck

**Good:** Test hooks at commit boundaries, `CountDownLatch`, durable markers, queries from a fresh connection, control channels, barriers.

**Insufficient:** "Run 10,000 times and hope the race triggers." Stress testing adds value but never replaces deterministic race tests forced at the exact window.

A pattern:

```text
Worker A:
  begin transaction -> insert ledger
  signal AFTER_INSERT
  wait releaseA

Worker B:
  attempt same insert -> may block on unique key

Controller:
  wait AFTER_INSERT
  start B and verify it reached DB path
  release A to commit or rollback
  await both outcomes
  assert final ledger + balance
```

### 25.4. Fixture isolation

If two CI tests share the same tenant/event ID against a shared PostgreSQL instance concurrently, they can interfere:

- Test A already inserted ledger K, so Test B mistakes its first delivery for a duplicate.
- Test B truncates tables while Test A is still running.
- Broker queues hold leftover messages from a prior test.

Solutions:

1. Each test suite gets its own database/schema/vhost/queue or unique run namespace.
2. Clean up only after all workers stop and pending deliveries resolve.
3. Never place `@Transactional` on a JUnit test expecting worker threads to share the test thread's transaction: they **do not share it automatically**.
4. Never inspect the final ledger before tasks, ACKs, and replies have completed.
5. Even when DB namespaces vary by run, idempotency keys must remain stable **within the same scenario** across redeliveries.

### 25.5. Performance testing with varying duplicate rates

Run:

| Scenario | Workers | Duplicate logical requests | What to measure |
| --- | ---: | ---: | --- |
| Baseline | 1 | 0% | Useful throughput and latency |
| Low duplicate | 4 | 1% | Ledger conflicts / DB waits |
| Medium duplicate | 8 | 10% | Contention, retry/backoff |
| High duplicate | 16 | 50% | Hot-key bottlenecks, quotas |
| Poison burst | 16 | 10% conflicting payloads | DLQ and alert accuracy |
| Crash recovery | 8 | Redelivery after process kill | Time-to-recovery, zero double effects |

If the unique ledger contends on a hot key, throughput may drop as workers increase; that is the **cost of correctness and real contention**, not a reason to conclude "increase `threadPoolSize`". Measure DB lock waits, broker age, and unique effect throughput rather than handler invocations/s alone.

## 26. Runbook: when duplicate messages or double effects are detected

### Phase 1 — Identify the actual failure

1. Determine whether it is **normal redelivery** or a **double business effect**. Duplicate delivery with a single business effect may be expected behavior.
2. Gather tenant, logical effect key, event ID, source snapshot, operation version, and worker/partition/correlation context.
3. Inspect the ledger, business state, and source manifest—not merely a "processed twice" log line.
4. Check broker delivered/unacked/redelivered counts, queue age, DLQ, and reply timeouts.
5. Reconcile `JobExecution`/`StepExecution`/`ExecutionContext` for the right `JobInstance`.

### Phase 2 — Isolate the broken boundary

6. If the ledger has one row while the balance increased twice, check whether the writer has an update path **outside the ledger transaction**.
7. If the ledger is empty while the broker ACKed, check for premature ACK or dropped source messages.
8. If the same effect key carries differing payloads, investigate producer/schema/snapshot—**never keep retrying blindly**.
9. If the manager timed out while the worker still runs, halt auto-reassignment until ownership/fencing is clear.
10. If multiple `JobInstance`s processed the same dataset, inspect identifying parameters, cron overlap, and scheduler retries.

### Phase 3 — Shed load without losing work

11. Throttle new dispatches/consumer concurrency during active retry storms.
12. Never purge broker queues or bulk-ACK unprocessed messages just to clear backlogs.
13. Route poison messages to DLQ/quarantine per tested policy.
14. Enable rate limiters/backoff/circuit breakers for struggling downstreams.
15. For actively committing workers, use cooperative stop if supported; never blindly kill/take over without verifying side effects.

### Phase 4 — Recover and reconcile

16. Once the root cause is fixed, replay DLQ/failed valid work using the **same logical identity**.
17. Restart the `JobInstance` with exact identifying params and frozen input/partition plan.
18. If a real double effect occurred, fix it with audited **business compensation/reconciliation**, never by deleting ledger rows and rerunning.
19. Reconcile source manifest IDs against committed ledger IDs, and check business counts/amounts/trailers.
20. Publish/mark final success only once coverage, duplicate violations, and quality gates pass.

### Phase 5 — Prevent recurrence

21. Add D04 concurrent, D05 rollback, D16 post-commit process kill, and D17 restart tests to release gates.
22. Update ACK/reply contracts, idempotency scope/version, crash hooks, and retry ownership.
23. Base alerts on **`businessDuplicateViolationCount`** rather than redelivery ratio alone.
24. Document guarantee boundaries: which DB is atomic, which external systems support idempotency, and when manual reconciliation applies.

**Never manually edit `BATCH_JOB_EXECUTION.STATUS` or `BATCH_STEP_EXECUTION.VERSION` just to "let retries run again"**. A transaction committed outside the repository may not yet be reflected in metadata; recovery must honor lifecycle, ownership, and business state.

## 27. Common misconceptions

| Misconception | Why it is wrong | What to do instead |
| --- | --- | --- |
| "Broker has at-least-once, so it won't deliver duplicates." | At-least-once **permits** redelivery | Design idempotent consumers |
| "Exactly-once messaging means JDBC effects happen once." | Broker protocols are not ACID across external DBs | Ledger/sink semantics |
| "Calling the handler twice proved broker redelivery." | Bypassed broker ACK/requeue | Broker integration/chaos tests |
| "Message ID is the best idempotency key." | Republishing can change message IDs | Stable source business key |
| "`JobExecutionId` is stable across restarts." | Restart creates a new `JobExecution` | Identifying source/operation key |
| "Identical payload hashes mean one business event." | Two valid events can share identical values | Independent event identity |
| "`ON CONFLICT DO NOTHING` is always enough." | Conflicting payloads can be swallowed | Compare canonical payload hash |
| "Unique constraint protects external HTTP POSTs." | HTTP effects sit outside the JDBC TX | Server keys / outbox |
| "Committing ledger first, business write later is fine." | Crash in between loses the effect | Atomic transaction |
| "Java `synchronized` protects multiple worker JVMs." | Locks only apply within one process | DB unique constraints / fencing |
| "`@StepScope` gives every chunk thread its own bean." | Scope is per `StepExecution` | Thread safety and partition plans |
| "Worker didn't ACK means DB didn't commit." | DB commit can precede ACK | Query durable state |
| "Manager timeout means the old worker died." | Worker may still be writing | Ownership/repo reconciliation |
| "`retryLimit(3)` caps all message deliveries." | Broker and SDK retries have separate scopes | Cross-layer retry budgets |
| "`ROLLBACK_COUNT` equals broker redeliveries." | No 1:1 correspondence | Dedicated transport metrics |
| "One ledger row proves no data is missing." | Other effect keys may be missing | Source manifest set reconciliation |
| "Throwing an exception in-TX is enough for crash tests." | Skips the post-commit window | Separate process-kill tests |
| "Adding workers speeds up duplicates." | Hot keys/DB locks can bottleneck | Benchmark contention |
| "DLQ replay may change the event ID." | Can trigger unintended new effects | Preserve business identity |
| "Job `COMPLETED` means business output is right." | Skips, filters, external duplicates may exist | Quality gates + ledger |
| "Checking `redelivered=true` is enough to dedup." | Fresh publishes lack that flag | Business key checks |
| "All post-duplicate errors are retriable." | Payload conflicts/validation are permanent | Taxonomy + quarantine |

## 28. Capstone exercise: testing duplicate messages in distributed Spring Batch

**Scenario:** A job processes 3.2 million balance-changing events. Input resides in immutable snapshot `S7`, split into 32 partitions. The system has 8 worker JVMs (up to 4 worker threads each), PostgreSQL `JobRepository`, PostgreSQL business DB, an AMQP or JMS broker, and an auxiliary API. The manager may use remote partitioning; another pipeline step uses remote chunking. The contract is:

> Every valid source event applies **at most one business effect** by its defined identity regardless of attempt count; unprocessable events receive an explicit failed/quarantined status and never silently disappear.

### Part A — Designing the data contract

1. Choose `tenantId, eventId, snapshotVersion, operationVersion` as the logical key and justify why each field belongs in or out of the namespace.
2. Create two events with identical payload/amount but distinct `eventId`s; prove they are not wrongly deduplicated.
3. Create the same `eventId` with a different `delta`; define the conflict exception and quarantine policy.
4. Define a versioned canonical payload hash with escaping/length-prefixes; test Unicode and delimiter characters.
5. Define the meaning of replay after **`JobInstance` restart** vs. replay under a new snapshot.
6. Document which side effects sit inside the JDBC transaction and which sit outside (HTTP/broker/files).

### Part B — Implementing the idempotent consumer

7. Create PostgreSQL tables `account_balance` and `applied_business_effect` with unique keys.
8. Write a `TransactionTemplate` service performing ledger insert + balance update in **one transaction**.
9. If the ledger row already exists, compare stored payload hash: match → `ALREADY_APPLIED`, mismatch → conflict.
10. Never rely on `ConcurrentHashMap` as the sole durable deduplication store.
11. Never ACK messages before the real transaction completes.
12. If an HTTP POST is required, enforce idempotency on the API server or use an outbox; never treat a local DB ledger as sufficient.

### Part C — Unit and JDBC integration tests

13. Test D01 sequential duplicate: one applied, one no-op.
14. Test D02 two legitimate events with matching amounts: both applied.
15. Test D03 payload conflict: not reapplied, never silently skipped.
16. Test D04 16 threads through a barrier submitting one key: one applied, 15 no-ops.
17. Test D05 exception after ledger INSERT: transaction rolls back, next attempt applies.
18. Test D06 fault after balance UPDATE before commit: both ledger and balance roll back.
19. Test D07 transaction A rolls back while B waits on unique index: single final effect.
20. Test ambiguous commit via a fault proxy if controllable; reconciler determines final state.
21. Compare source IDs against ledger keys, not just `COUNT(*)`.

### Part D — Broker/remote messaging tests

22. Run a real broker in Testcontainers with manual ACK listeners or the project's transaction policy.
23. Publish K, commit, block ACK, and close the channel; await **real redelivery** and verify the effect still ran once.
24. Have two consumers process the same logical key concurrently via republish or a controlled delivery race.
25. For remote chunking, simulate a lost `ChunkResponse` after worker commit and verify all item keys in the chunk.
26. For remote partitioning, force a manager timeout while worker A is alive; check owner/`StepExecution`/fencing before dispatching B.
27. Inject poison payloads and verify bounded retries, DLQ/quarantine, and never ACKing/dropping remaining items improperly.
28. Replay from DLQ after fixing using the **same business key**, verifying zero duplicate effects.

### Part E — Real crashes and restarts

29. Run a worker in a separate JVM process with a post-DB-commit pre-ACK test hook.
30. Have the test controller wait for the durable marker / read the ledger on a new connection before issuing `SIGKILL` to the worker.
31. Start a new worker and observe redelivery; assert a single unique effect, broker resolution, and no orphaned work.
32. Crash a worker after several chunks/partitions and restart the **same `JobInstance`** against the immutable snapshot.
33. Never edit `JobRepository` metadata directly to force restart; handle lifecycle/recovery cleanly.
34. Launch a different `JobInstance` on the same source to verify business deduplication **across `JobInstance`s** when required by contract.
35. Run health/recovery tests when the broker restarts and when workers lose DB connectivity.

### Part F — Performance, SLOs, and reporting

36. Run 1/2/8/16/32 worker threads with 0/1/10/50% duplicate rates.
37. Measure `broker_redeliveries`, `handler_invocations`, `unique_committed_effects`, DB lock waits, and queue age.
38. Compute physical amplification rather than treating Spring Batch `ROLLBACK_COUNT` as redelivery count.
39. Simulate HTTP API 503 with bounded retry/backoff/jitter to confirm no retry storm emerges.
40. Prove **zero duplicate business effects**, zero missing source IDs, and zero unexplained pending messages after tests.
41. Write a runbook distinguishing normal duplicate deliveries from double charges/double balances.
42. Document real guarantee boundaries: transaction scopes, broker semantics, API idempotency, file outputs, and multi-JVM worker fencing.

### Acceptance criteria

| Criterion | PASS when |
| --- | --- |
| Uniqueness | Each source business effect has at most one committed effect key |
| Completeness | Expected IDs = successful IDs + audited quarantined/failed IDs per policy |
| Atomicity | Ledger and balance roll back/commit together in PostgreSQL |
| Concurrent duplicates | Zero double effects even with 16 threads starting simultaneously |
| Broker behavior | Real broker redelivery/ACK observed, not merely handler mocks |
| Crash boundary | Worker killed **after DB commit before ACK/reply** in a verifiable manner |
| Restart | Same `JobInstance`/manifest, no mis-replays or multiplied effects |
| Conflicts | Same key, differing payload detected and escalated |
| Capacity | Retries/redeliveries stay within policy budgets; queues do not loop infinitely |
| Observability | Sufficient correlation/metrics/audits exist to explain final outcomes |

## 29. Self-check questions

1. How does at-least-once delivery differ from an exactly-once business effect?
2. Why can a broker redeliver a message even after a worker committed to the database?
3. How can you distinguish a "duplicate transport ID" from a "duplicate business event"?
4. Why shouldn't `JobExecutionId` be used as a business idempotency key?
5. Should two events with identical amounts be deduplicated into one? Based on which field?
6. Should the same effect key with a differing hash return `ALREADY_APPLIED` or conflict?
7. Why is Java `check-then-act` unsafe across multiple worker JVMs?
8. How does a PostgreSQL unique constraint arbitrate concurrency per key?
9. If the ledger commits before the business update, what problem does a process crash cause?
10. What does a rollback test after ledger INSERT prove, and what does it **not** prove?
11. Why test concurrent duplicates instead of calling the service sequentially twice?
12. What does `CountDownLatch` help test? Why doesn't it guarantee a fixed thread schedule?
13. Under DB isolation levels other than `READ COMMITTED`, what extra checks are needed?
14. When JDBC commit returns a connection error, is the transaction guaranteed to have rolled back?
15. Why doesn't a DB ledger directly protect an external HTTP POST on another system?
16. In remote chunking, does one `ChunkRequest` correspond to one item or multiple items?
17. Why check item-level effect keys when a chunk is redelivered?
18. When can remote partitioning end up with two owners? Does a timeout prove the old worker died?
19. Is `StepExecution` optimistic locking enough to prevent double external effects?
20. At which boundary must a fencing token be verified to remain meaningful?
21. Is calling a handler twice enough to prove RabbitMQ redelivery?
22. Why verify ACK has not occurred before killing a worker?
23. Is an in-transaction fault hook equivalent to a post-commit crash?
24. How does the test controller confirm a database effect is durable from another connection?
25. If a reply is sent twice for one `ChunkRequest`, what must the manager guard against?
26. Why doesn't `@StepScope` guarantee every chunk thread gets its own reader/writer?
27. If a message lands in the DLQ, which identity fields must be preserved on replay?
28. Why doesn't `retryLimit(3)` cap broker redeliveries?
29. When a `JobInstance` is `COMPLETED`, do you still need to reconcile business effects?
30. Can `BATCH_STEP_EXECUTION.ROLLBACK_COUNT` be treated as a duplicate delivery count?
31. To prove "no lost effects", why compare the full set of source IDs rather than total counts alone?
32. If the broker ACKs before commit, what failure cannot be saved by idempotency?
33. If redelivery did not occur in a test, may you mark "after-commit crash handled" as PASS?
34. Why does CI need real PostgreSQL rather than mocked DAOs alone?
35. When should you run a test with workers in separate JVMs?
36. How do you distinguish a retry storm from normal duplicate deliveries on a dashboard?
37. When should you fail/quarantine instead of repeatedly redelivering a message?
38. If the `JobRepository` datasource differs from the business database, at which boundary can replays occur?
39. Which performance test proves uniqueness still holds when scaling worker concurrency?
40. When business state has been updated twice, why shouldn't you simply delete the ledger row and rerun?

## 30. References

- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html).
- [Spring Batch 5.2 — Chunk-oriented Processing](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing.html).
- [Spring Batch 5.2 — Configuring Retry Logic](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/retry-logic.html).
- [Spring Batch 5.2 — Spring Batch Integration](https://docs.spring.io/spring-batch/reference/5.2/spring-batch-integration.html).
- [Spring Batch 5.2 — Externalizing Batch Process Execution](https://docs.spring.io/spring-batch/reference/5.2/spring-batch-integration/externalizing-execution.html).
- [Spring Batch 5.2 — JobRepository](https://docs.spring.io/spring-batch/reference/5.2/job/configuring-repository.html).
- [Spring Batch 5.2 — Batch Metadata Schema](https://docs.spring.io/spring-batch/reference/5.2/schema-appendix.html).
- [Spring Batch 5.2 — ItemStream and ExecutionContext](https://docs.spring.io/spring-batch/reference/5.2/readers-and-writers/item-stream.html).
- [Spring Batch 5.2 — Step Scope](https://docs.spring.io/spring-batch/reference/5.2/step/late-binding.html).
- [Spring Integration — Message Channels](https://docs.spring.io/spring-integration/reference/channel.html).
- [Spring Integration — AMQP Support](https://docs.spring.io/spring-integration/reference/amqp.html).
- [Spring Integration — JMS Support](https://docs.spring.io/spring-integration/reference/jms.html).
- [Spring AMQP — RabbitListener and Listener Container](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html).
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms).
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx).
- [PostgreSQL — INSERT ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html).
- [PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html).
- [PostgreSQL — Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html).
- [Testcontainers Java — PostgreSQL Module](https://java.testcontainers.org/modules/databases/postgres/).
- [Testcontainers Java — RabbitMQ Module](https://java.testcontainers.org/modules/rabbitmq/).
- [JUnit Jupiter — User Guide](https://junit.org/junit5/docs/current/user-guide/).
- [Micrometer — Metrics](https://docs.micrometer.io/micrometer/reference/).

**Remember:** In distributed Spring Batch, duplicate messages are a condition **to anticipate and test**, not merely a broker fluke. Identify business effects from immutable source data, record the ledger and business mutation **within the same transaction**, detect conflicting payloads, and genuinely exercise **pre-commit rollbacks**, **post-commit lost ACK/replies**, **two concurrent workers**, **`JobInstance` restarts**, and **remote owner failover**. Judge outcomes by **the source manifest, durable ledger, business state, and broker correlation**—not solely by callback counts, `COMPLETED`, or `ROLLBACK_COUNT`. A passing test suite must prove **complete business effects, zero duplication, zero silent work loss, and an explainable end-to-end recovery path**.
