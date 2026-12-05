# Testing remote chunking in Spring Batch: verifying concurrency, message delivery, and restart

## 1. Context and learning objectives

In the **Testing concurrency** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, running faster via **multi-threaded steps, parallel steps, partitioning**, and **remote chunking** only has value when results remain accurate even if workers run concurrently, messages are redelivered, or a process dies mid-transaction.

The topic **Test remote chunking** focuses on **testing distributed behavior**, not merely testing that an `ItemProcessor` returns the right DTO.

A remote chunking pipeline can pass the happy path and still harbor severe bugs:

- A worker writes data successfully and dies before sending a reply; the chunk is reassigned and **written twice**.
- The manager waits for a lost reply while the worker is actually still committing; restarting too early creates two overlapping attempts.
- Two consumers receive work on a misconfigured queue, or one message is processed twice after redelivery.
- A worker throws an exception, and the broker has already acked before the business transaction committed, causing items to be **permanently lost**.
- Replies arrive on the wrong queue/job, lack correlation, or are duplicated, causing the manager to track progress inaccurately.
- Queue **ready = 0** yet there are still `unacked` messages, `in-flight` chunks at the manager, or unresolved DLQ messages.
- Tests running with `DirectChannel` in the same JVM stay green, yet production fails due to **serialization, network, broker acknowledgment**, or container crashes.

After this lesson, you can:

1. Explain manager-reader/worker-processor-writer and request/reply in Spring Batch 5.2.x.
2. Distinguish remote chunking from remote partitioning to avoid testing the wrong unit of work.
3. Design a **test pyramid**: unit → in-memory integration → broker+database integration → multi-process fault injection.
4. Verify worker concurrency with barriers/latches instead of relying on `Thread.sleep`.
5. Design unique business keys, idempotent writers, and test duplicates/redelivery.
6. Inject faults **before commit**, **after commit before reply/ack**, **lost replies**, **late replies**, and **manager/worker crashes**.
7. Verify the same `JobInstance` on restart, reader checkpoints, and completeness of business outputs.
8. Measure queue depth, `unacked`, in-flight chunks, retry counts, p95 commit latency, and throughput.
9. Avoid confusing in-memory tests with durability guarantees of RabbitMQ/JMS/Kafka.
10. Build a pass/fail criteria set suitable for CI and production runbooks.

> **Version scope:** Java 17+, **Spring Batch 5.2.x**, Spring Batch Integration, Spring Integration, JUnit 5, and PostgreSQL; the broker section uses RabbitMQ as an architectural example. Java snippets are reference configurations/fixtures requiring matching imports, Spring context, migrations, adapters, broker, and lifecycle to become a runnable project. Do not substitute Spring Batch 6 builder names or default behaviors for 5.2 APIs.

## 2. How does remote chunking actually run?

```mermaid
flowchart LR
    S[("Immutable source<br/>payment_snapshot")] --> M["Manager StepExecution<br/>ItemReader + chunk"]
    M --> O["ChunkMessageChannelItemWriter<br/>dispatch ChunkRequest"]
    O --> Q[("Request queue / broker")]
    Q --> W1["Worker 1<br/>processor + writer"]
    Q --> W2["Worker 2<br/>processor + writer"]
    Q --> W3["Worker N<br/>processor + writer"]
    W1 --> D[("Business DB")]
    W2 --> D
    W3 --> D
    W1 --> R[("Reply queue")]
    W2 --> R
    W3 --> R
    R --> M
```

The **Manager** in remote chunking holds the `ItemReader`, builds chunks, and dispatches requests to middleware. **Workers** execute `ItemProcessor` and `ItemWriter` and return replies. The manager tracks progress via requests/replies and `JobRepository` metadata.

Key API classes in Spring Batch 5.2:

- `RemoteChunkingManagerStepBuilder<I,O>` or `RemoteChunkingManagerStepBuilderFactory` builds the manager step.
- `ChunkMessageChannelItemWriter` is the request-sending writer configured by the manager builder, not the worker's business writer.
- `ChunkRequest<T>` carries a chunk, sequence, job identifier, and `StepContribution`.
- `RemoteChunkingWorkerBuilder<I,O>` creates the `IntegrationFlow` on the worker side.
- `ChunkProcessorChunkHandler` executes the processor/writer and produces a `ChunkResponse`.
- `ChunkResponse` transmits status/contributions back to the manager.

**Do not confuse with remote partitioning:** remote partitioning dispatches an entire **worker StepExecution**, and workers typically read their own input partition. Remote chunking dispatches **chunks already read at the manager**, and does not by default create a separate worker `StepExecution` per chunk. If a test looks for `paymentWorker:partition-000` in the `JobRepository` of a remote chunking job, it is likely **testing the wrong architecture**.

### Responsibilities by boundary

| Component | Must do | Must not assume |
| --- | --- | --- |
| Manager reader | Read items, maintain checkpoint/stream state | Do not assume read = worker committed |
| Manager chunk writer | Send requests and track replies/contributions | Not the worker's business writer |
| Broker | Store/deliver messages per delivery/ack config | Does not provide exactly-once across DB by default |
| Worker processor | Apply business rules | Must not hold non-thread-safe mutable state |
| Worker writer | Write to business sink safely | Not in the same transaction as manager by default |
| Reply channel | Route responses back to the right manager | Late/duplicate replies are not automatically harmless |
| JobRepository | Store `JobExecution`/`StepExecution`/context | Does not prove all external side effects committed |
| Business sink | Store results/reconciliation | Row count alone does not prove no source items were missed |

## 3. Why concurrency tests must check more than output counts?

Suppose the manager sends 4 chunks of 3 payments each:

```text
Chunk #0: IDs [1, 2, 3]
Chunk #1: IDs [4, 5, 6]
Chunk #2: IDs [7, 8, 9]
Chunk #3: IDs [10, 11, 12]
```

Worker #2 may finish chunk #1 before worker #1 finishes chunk #0. This is normal if the output contract does not require commit ordering.

Results must satisfy:

```text
EXPECTED KEYS = {1,2,3,4,5,6,7,8,9,10,11,12}
ACTUAL KEYS   = {1,2,3,4,5,6,7,8,9,10,11,12}

And for every key:
  payload/ruleVersion matches the snapshot.
  No extra rows, no duplicate side effects.
```

**`COUNT(*) = 12` alone is insufficient**: payment 3 could be missing while payment 99 is extra; or payment 5 could exist with the wrong amount. Therefore, perform **set equality + payload/value comparison**, not just row counts or `BatchStatus.COMPLETED`.

### A test that can pass while still broken

```java
assertEquals(BatchStatus.COMPLETED, execution.getStatus());
assertEquals(12L, outputRepository.count());
```

Those two assertions fail to verify:

- Did duplicate messages/processing attempts trigger an external API call twice?
- Did commit ordering violate business semantics?
- Do returned rows carry the right ID/payload/version?
- What if a worker finished processing yet the reply never reached the manager?
- Are there chunks sitting in DLQ/in-flight when the job is declared done?
- Did restart create a new `JobInstance` or preserve the prior execution's checkpoint?

**Principle:** Verify **business correctness** first, then **protocol correctness**, and finally evaluate throughput.

## 4. Test pyramid for remote chunking

```mermaid
flowchart TB
    U["Unit tests<br/>pure transform, idempotency keys,<br/>message contract helpers"] --> I["In-memory integration<br/>real manager builder + worker builder<br/>ExecutorChannel / QueueChannel"]
    I --> B["Broker integration<br/>real broker, DB, adapters,<br/>ack, retry, serializer"]
    B --> P["Multi-process fault injection<br/>kill worker/manager, network failure,<br/>restart and reconciliation"]
```

| Tier | Goal | Cannot prove |
| --- | --- | --- |
| **Unit** | Business transformations, sort/key invariants, permanent errors | Broker ack, process crash |
| **In-memory Spring Integration** | Manager→worker→reply wiring, concurrency, status aggregation | Durable delivery, network, serialization |
| **Broker + PostgreSQL Testcontainers** | Routing, ack/requeue/DLQ, transactions, serializers | Every kill/redeploy scenario in Kubernetes |
| **Multi-process/system** | Process crashes, late replies, ownership, restart, quotas | Correctness across arbitrary environments/configs |
| **Load/soak** | Saturation, retry storms, memory/queue behavior | Correctness without semantic assertions |

Run the tiers in order. In-memory tests should be fast and deterministic; broker tests must use production-matching middleware; process-kill tests must run in a properly isolated environment with tight timeouts.

## 5. Test dataset contract

Define a small fixture with stable identity:

```text
runKey       = remote-chunking-test-v1
snapshotId   = snapshot-test-v1
paymentIds   = 1..12
chunkSize    = 3
expected     = 4 chunks and 12 unique business outputs
ruleVersion  = v1
```

Source data **must not change between two `JobExecution`s of the same `JobInstance`**. If the source mutates after failure, the old reader checkpoint can point to a shifted item set.

### Minimal PostgreSQL schema

```sql
CREATE TABLE payment_snapshot (
    snapshot_id varchar(100) NOT NULL,
    payment_id  bigint NOT NULL,
    amount      numeric(20,2) NOT NULL,
    PRIMARY KEY (snapshot_id, payment_id)
);

CREATE TABLE payment_result (
    run_key      varchar(160) NOT NULL,
    payment_id   bigint NOT NULL,
    amount       numeric(20,2) NOT NULL,
    rule_version varchar(40) NOT NULL,
    PRIMARY KEY (run_key, payment_id)
);
```

Fixture:

```sql
INSERT INTO payment_snapshot (snapshot_id, payment_id, amount)
SELECT 'snapshot-test-v1',
       id,
       (id * 10)::numeric(20,2)
FROM generate_series(1, 12) AS id;
```

PostgreSQL `generate_series` is only used to seed the fixture, not as a Spring Batch statement. The unique key on `payment_result` guarantees one row per logical payment within a run, yet **cannot prevent calling an external non-DB API twice**.

### Pre- and post-test reconciliation

```sql
-- Valid input missing output
SELECT s.payment_id
FROM payment_snapshot s
LEFT JOIN payment_result r
  ON r.run_key = :runKey
 AND r.payment_id = s.payment_id
WHERE s.snapshot_id = :snapshotId
  AND r.payment_id IS NULL;

-- Output absent from snapshot
SELECT r.payment_id
FROM payment_result r
LEFT JOIN payment_snapshot s
  ON s.snapshot_id = :snapshotId
 AND s.payment_id = r.payment_id
WHERE r.run_key = :runKey
  AND s.payment_id IS NULL;
```

On the happy path, both query results must be **empty**. If approved filtering/skipping exists, compute the expected set after applying business rules/quarantine.

## 6. DTOs sent in requests must carry stable business identity

A worker input can be:

```java
public record PaymentInput(
        String runKey,
        long paymentId,
        BigDecimal amount) implements Serializable {}

public record PaymentResult(
        String runKey,
        long paymentId,
        BigDecimal amount,
        String ruleVersion) implements Serializable {}
```

`Serializable` records only support demos or certain message converters; **Java native serialization is not recommended for production brokers**. For RabbitMQ/JMS, configure a JSON/Avro/Protobuf converter with schema/versioning, type allowlists, and compatibility tests.

**Why carry `runKey` in the payload?** A remote chunking worker does not by default have a worker `StepExecutionContext` holding `jobParameters['runKey']`. If the processor/writer needs business identity, pass it via the DTO or a verified message metadata contract rather than relying on a nonexistent thread-local Spring Batch context.

Never use `JobExecutionId` or `ChunkRequest.sequence` as the sole **business item** deduplication key: execution IDs and sequences carry protocol/attempt semantics and can differ across restarts.

## 7. Manager reader with checkpointing and stable sort key

A snapshot-backed reader enables verifying restart:

```java
@Bean("paymentReader")
@StepScope
JdbcPagingItemReader<PaymentInput> paymentReader(
        DataSource dataSource,
        @Value("#{jobParameters['runKey']}") String runKey,
        @Value("#{jobParameters['snapshotId']}") String snapshotId) {

    return new JdbcPagingItemReaderBuilder<PaymentInput>()
            .name("paymentReader")
            .dataSource(dataSource)
            .selectClause("SELECT payment_id, amount")
            .fromClause("FROM payment_snapshot")
            .whereClause("WHERE snapshot_id = :snapshotId")
            .parameterValues(Map.of("snapshotId", snapshotId))
            .sortKeys(Map.of("payment_id", Order.ASCENDING))
            .pageSize(3)
            .rowMapper((rs, n) -> new PaymentInput(
                    runKey,
                    rs.getLong("payment_id"),
                    rs.getBigDecimal("amount")))
            .saveState(true)
            .build();
}
```

**Conditions for meaningful checkpoints:**

- `payment_id` is unique in the snapshot and deterministically ordered.
- The input snapshot is immutable across attempts.
- The `@StepScope` reader's cursor is not shared across concurrent chunk threads of the same `StepExecution`.
- `name("paymentReader")` is stable for restoring `ExecutionContext`.
- Source table, sort keys, and ordering do not change during restart.

`pageSize(3)` is a test choice and does **not** mean the broker queue sends exactly three messages. `chunk(3)` on the manager governs the commit interval and maximum items per `ChunkRequest` in the typical case.

## 8. Manager step builder in Spring Batch 5.2

Spring Batch 5.2 provides a factory via `@EnableBatchIntegration`:

```java
@Configuration
@EnableBatchProcessing
@EnableBatchIntegration
public class ManagerBatchConfig {

    @Bean("remotePaymentManager")
    TaskletStep remotePaymentManager(
            RemoteChunkingManagerStepBuilderFactory managerFactory,
            @Qualifier("paymentReader")
            ItemStreamReader<PaymentInput> reader,
            @Qualifier("managerRequests") MessageChannel requests,
            @Qualifier("managerReplies") PollableChannel replies) {

        return managerFactory
                .<PaymentInput, PaymentResult>get("remotePaymentManager")
                .chunk(3)
                .reader(reader)
                .outputChannel(requests)
                .inputChannel(replies)
                .throttleLimit(4)
                .maxWaitTimeouts(10)
                .build();
    }

    @Bean("remotePaymentJob")
    Job remotePaymentJob(
            JobRepository repository,
            @Qualifier("remotePaymentManager") Step manager) {

        return new JobBuilder("remotePaymentJob", repository)
                .start(manager)
                .build();
    }
}
```

This configuration reflects a **real manager**; it assumes an appropriate `DataSource`, `JobRepository`, transaction manager, channels, and imports are present. `@EnableBatchProcessing` + `@EnableBatchIntegration` in tests can conflict with Spring Boot auto-configuration if configured differently; pick one consistent configuration strategy.

**What not to do:**

```java
// DO NOT attach a business writer to the remote manager:
managerFactory.<PaymentInput, PaymentResult>
        get("remotePaymentManager")
        .writer(businessWriter); // Unsupported.
```

In Spring Batch 5.2, the manager builder sets up `ChunkMessageChannelItemWriter` itself. Calling `writer(...)` on this builder throws `UnsupportedOperationException`.

### `throttleLimit` and `maxWaitTimeouts` are not the same parameter

| Setting | Meaning on 5.2 manager builder | Must not be misinterpreted as |
| --- | --- | --- |
| `throttleLimit(4)` | Limits pending chunk-processing requests at the manager | Fixed number of consumer processes |
| `maxWaitTimeouts(10)` | Limit on wait timeouts without receiving a reply at end of step | Exact 10-second global deadline |
| Reply receive timeout | Wait duration for a single receive on the associated messaging gateway/template | Guarantee that a worker died after timeout |
| `chunk(3)` | Commit interval / max input items per chunk | Prefetch=3 or 3 total messages in the job |

`maxWaitTimeouts` interacts with **the receive timeout of the underlying receive mechanism** per the JavaDoc, so tests must configure both receive timeout and wait count for bounded failure times. Never assume `maxWaitTimeouts(10)` kills every worker after 10 seconds.

## 9. Worker flow handling requests and returning replies

`RemoteChunkingWorkerBuilder<I,O>` builds an `IntegrationFlow` on the worker side. Example:

```java
@Configuration
public class WorkerBatchConfig {

    @Bean("paymentWorkerFlow")
    IntegrationFlow paymentWorkerFlow(
            @Qualifier("workerRequests") MessageChannel requests,
            @Qualifier("workerReplies") MessageChannel replies,
            @Qualifier("paymentProcessor")
            ItemProcessor<PaymentInput, PaymentResult> processor,
            @Qualifier("paymentWriter")
            ItemWriter<PaymentResult> writer) {

        return new RemoteChunkingWorkerBuilder<
                PaymentInput, PaymentResult>()
                .itemProcessor(processor)
                .itemWriter(writer)
                .inputChannel(requests)
                .outputChannel(replies)
                .build();
    }
}
```

The worker builder creates a flow that processes `ChunkRequest` and emits `ChunkResponse`. In standard remote chunking, **workers do not read the source via an `ItemReader`**; inputs are sent by the manager.

**Important on transactions:** The worker builder in the example **does not accept a dedicated transaction manager**. Never assume that because the manager step has a transaction, a business writer on another process joins the same transaction. Design transaction/ack boundaries explicitly on the worker or writer/adapter.

### Processor should be deterministic and stateless

```java
@Bean("paymentProcessor")
ItemProcessor<PaymentInput, PaymentResult> paymentProcessor() {

    return item -> {
        if (item.amount() == null || item.amount().signum() < 0) {
            throw new IllegalArgumentException(
                    "Invalid payment amount");
        }

        return new PaymentResult(
                item.runKey(),
                item.paymentId(),
                item.amount().setScale(
                        2, RoundingMode.HALF_EVEN),
                "v1");
    };
}
```

Do not keep a mutable `lastPaymentId` field in a singleton processor to coordinate ordering. Multiple workers or messages can execute concurrently; if business logic requires ordering, design per-key serialization or an ordered downstream stage rather than relying on thread arrival order.

## 10. Idempotent worker writer and explicit transaction boundary

A **correctness-first** pattern uses `TransactionTemplate` with `JdbcTemplate`. The example intentionally validates the payload after `INSERT ... ON CONFLICT DO NOTHING` so mismatches are not masked:

```java
@Bean("paymentWriter")
ItemWriter<PaymentResult> paymentWriter(
        JdbcTemplate jdbc,
        @Qualifier("businessTransactionManager")
        PlatformTransactionManager txManager) {

    TransactionTemplate tx = new TransactionTemplate(txManager);

    return chunk -> tx.executeWithoutResult(status -> {
        for (PaymentResult item : chunk.getItems()) {

            jdbc.update("""
                INSERT INTO payment_result
                    (run_key, payment_id, amount, rule_version)
                VALUES (?, ?, ?, ?)
                ON CONFLICT (run_key, payment_id) DO NOTHING
                """,
                item.runKey(),
                item.paymentId(),
                item.amount(),
                item.ruleVersion());

            PaymentResult stored = jdbc.queryForObject("""
                SELECT run_key, payment_id, amount, rule_version
                FROM payment_result
                WHERE run_key = ? AND payment_id = ?
                """,
                (rs, n) -> new PaymentResult(
                        rs.getString("run_key"),
                        rs.getLong("payment_id"),
                        rs.getBigDecimal("amount"),
                        rs.getString("rule_version")),
                item.runKey(), item.paymentId());

            if (stored == null
                    || stored.amount().compareTo(item.amount()) != 0
                    || !stored.ruleVersion().equals(item.ruleVersion())) {
                throw new IllegalStateException(
                    "Conflicting replay for payment "
                    + item.paymentId());
            }
        }
    });
}
```

**Why isn't this example optimized for raw speed?** It checks each row inside the transaction so tests clearly demonstrate idempotency and payload mismatch detection. Production can use `JdbcBatchItemWriter`, `INSERT ... RETURNING`, staging hashes, or bulk verification for higher efficiency without sacrificing business correctness.

**For truly accurate transactions:**

- `businessTransactionManager` must manage the **exact `DataSource`** used by `jdbc`.
- Runtime exceptions inside the template must roll back the transaction.
- The business transaction commits before the flow treats the worker as succeeded or sends a reply.
- Listener/transport acknowledgment must align with business commit; `TransactionTemplate` **does not automatically unify the DB transaction with the broker ack**.
- If manager and worker use separate datasources, transactions do not propagate across processes.
- If the sink is an external API rather than a DB, use idempotency keys, outbox/inbox patterns, or appropriate compensation.

Tests must deliberately trigger both **same-payload** replays and **different-payload** replays for the same business key to verify the policy never hides corruption.

## 11. Designing two separate request/reply channels

Manager and worker require a bidirectional contract:

```text
managerRequests (manager output)
      -> middleware -> workerRequests (worker input)

workerReplies (worker output)
      -> middleware -> managerReplies (manager input)
```

For a **single-JVM test harness**, both ends of each pair can point to the same channel instance to bypass the network/broker while still exercising the real builders and `IntegrationFlow`.

### In-memory channels with worker concurrency

```java
@Bean("testWorkerExecutor")
ThreadPoolTaskExecutor testWorkerExecutor() {
    ThreadPoolTaskExecutor pool = new ThreadPoolTaskExecutor();
    pool.setCorePoolSize(2);
    pool.setMaxPoolSize(2);
    pool.setQueueCapacity(8);
    pool.setThreadNamePrefix("remote-test-worker-");
    pool.initialize();
    return pool;
}

@Bean("managerRequests")
MessageChannel managerRequests(
        @Qualifier("testWorkerExecutor") TaskExecutor executor) {
    return new ExecutorChannel(executor);
}

@Bean("workerRequests")
MessageChannel workerRequests(
        @Qualifier("managerRequests") MessageChannel managerRequests) {
    return managerRequests;
}

@Bean("managerReplies")
PollableChannel managerReplies() {
    return new QueueChannel();
}

@Bean("workerReplies")
MessageChannel workerReplies(
        @Qualifier("managerReplies") PollableChannel managerReplies) {
    return (MessageChannel) managerReplies;
}
```

**This configuration is for in-memory integration tests, not multi-process deployment.** An `ExecutorChannel` dispatches messages to subscribers asynchronously on a thread pool; `QueueChannel` holds replies for manager polling. `TaskExecutor` needs enough threads for concurrency testing.

In a real project, avoid having two `@Bean` names return the same channel instance if bean lifecycles/proxying become complex; inject the channel objects directly into the test's manager/worker configs instead. The essential point is that **manager output and worker input connect to the same request stream**, and similarly for replies.

### Do not use `DirectChannel` to "prove parallel execution"

`DirectChannel` normally dispatches to the subscriber on the **sender's thread**. Thus a passing test using `DirectChannel` may simply be executing the worker synchronously on the manager thread. To test concurrency, use `ExecutorChannel` or a concurrent broker consumer setup, then verify **two requests are inside the worker simultaneously**.

**Never** use `ExecutorChannel` to simulate message durability: all in-RAM state vanishes on JVM crash.

## 12. Broker integration architecture with RabbitMQ

When moving from in-memory to a broker, configure explicit transport adapters:

```mermaid
flowchart LR
    MC["Manager Batch Step"] --> MO["Spring Integration<br/>AMQP outbound"]
    MO --> RQ[("RabbitMQ durable<br/>requests queue")]
    RQ --> WI["Worker AMQP inbound<br/>consumer container"]
    WI --> WF["Worker IntegrationFlow<br/>process + commit"]
    WF --> WO["AMQP outbound reply"]
    WO --> PQ[("RabbitMQ durable<br/>replies queue")]
    PQ --> MI["Manager AMQP inbound<br/>pollable reply channel"]
    MI --> MC
```

`managerRequests`/`managerReplies` beans are **Spring Integration channels**, not raw `RabbitTemplate`s or queue name strings. Adapters bridge between channels and the Rabbit broker.

### Topology checks required

| Area | Test condition |
| --- | --- |
| Request exchange/queue | Durable with exact routing keys/bindings |
| Worker consumers | One logical request is not mistakenly fanned out to every worker |
| Ack policy | Never ack prior to the durable processing commitment boundary |
| Reply queue | Manager receives expected responses; isolate concurrent jobs if needed |
| Message converter | Proper `ChunkRequest`/`ChunkResponse` types, valid schema/version |
| Prefetch | Bounded, not holding excessive unacked messages on one worker |
| Redelivery/DLQ | Bounded retries, audited poison-message handling |
| Publisher confirms | Confirms broker accepted publish, never equated with worker completion |
| TLS/auth/ACL | Test/prod brokers enforce matching policies |
| Queue retention/TTL | Business work is not lost during extended worker downtime |
| Correlation | Replies link to the exact `JobExecution`/step/chunk |
| Shutdown | Consumers drain cleanly without premature acks or dropped in-flight work |

**Never** claim `durable=true` alone provides end-to-end guaranteed delivery. Verify publisher confirms, persistent messages, consumer acknowledgments, broker recovery, and error paths for your broker/queue type.

## 13. Correlation: which request/reply belongs to which chunk?

Spring Batch 5.2's `ChunkRequest<T>` carries identifying/state fields such as:

```text
ChunkRequest:
  getSequence()
  getJobId()
  getItems()
  getStepContribution()

ChunkResponse:
  sequence/job identifier
  success/failure + contribution/status
```

**Do not craft a fake `ChunkResponse` matching only the sequence to mark work complete**. The protocol relies on contributions and other fields; tests altering only a single field fail to match real conditions.

### Correlation tests to check

- Requests from manager run A never receive replies from run B.
- Chunks #0 and #1 process concurrently, and reply #1 can arrive before #0.
- Duplicate replies do not double-increment business output/`StepContribution`.
- Replies from an old execution arriving after restart follow protocol rather than corrupting the new execution.
- Workers reject input DTOs missing `runKey`/business identity.
- Invalid/malformed requests are rejected/DLQ'd with audit logs, never written to the business sink.

### Never use raw sequence as an idempotency key

`sequence=3` can appear across multiple jobs or attempts. If the application builds its own request ledger, scope identities explicitly—such as `(runKey, logicalChunkId, schemaVersion)`—and handle cases where chunk boundaries shift on restart.

**Per-item business keys** like `(runKey,paymentId)` provide an independent deduplication layer and are typically more durable than per-chunk sequences.

## 14. Unit testing the pure business processor

```java
@Test
void processorProducesStableValueForSameInput() throws Exception {
    ItemProcessor<PaymentInput, PaymentResult> processor =
            paymentProcessor();

    PaymentInput input = new PaymentInput(
            "remote-chunking-test-v1",
            7L,
            new BigDecimal("70.000"));

    PaymentResult a = processor.process(input);
    PaymentResult b = processor.process(input);

    assertNotNull(a);
    assertEquals(a, b);
    assertEquals(7L, a.paymentId());
    assertEquals("v1", a.ruleVersion());
    assertEquals(new BigDecimal("70.00"), a.amount());
}
```

**This test involves no concurrency**; it serves as a baseline to eliminate non-determinism in business transformations. If the processor calls external APIs, use controlled fakes/mocks; test network errors and retries at the integration tier rather than mixing them arbitrarily into unit tests.

### Invariants to verify as well

- Non-negative amounts; currency/scale/rounding per rules.
- Business keys do not depend on `JobExecutionId`.
- Two distinct inputs never collide on the same key if policy forbids it.
- Duplicate replayed inputs yield identical outputs.
- Rule version is locked for the run and does not change across restarts.

## 15. Database integration test: replaying the writer twice

With a PostgreSQL test datasource and writer wired:

```java
@Test
void writingSameChunkTwiceKeepsOneRowPerBusinessKey()
        throws Exception {

    ItemWriter<PaymentResult> writer = paymentWriter;

    Chunk<PaymentResult> items = new Chunk<>(List.of(
            new PaymentResult(
                    "remote-chunking-test-v1", 1L,
                    new BigDecimal("10.00"), "v1"),
            new PaymentResult(
                    "remote-chunking-test-v1", 2L,
                    new BigDecimal("20.00"), "v1")
    ));

    writer.write(items);
    writer.write(items); // Simulate redelivery with identical payload.

    Long rows = jdbcTemplate.queryForObject("""
        SELECT COUNT(*) FROM payment_result
        WHERE run_key = ?
        """,
        Long.class,
        "remote-chunking-test-v1");

    assertEquals(2L, rows);
}
```

Assumes `paymentWriter`/`jdbcTemplate` are injected fixtures and tables are migrated/cleanly seeded. This is a **DB integration test**, not a broker test; it proves data-level replay idempotency for identical business keys.

### Replay with the same key and different payload must fail

```java
@Test
void conflictingReplayIsNotSilentlyAccepted()
        throws Exception {

    paymentWriter.write(new Chunk<>(List.of(
            new PaymentResult(
                    "remote-chunking-test-v1", 1L,
                    new BigDecimal("10.00"), "v1"))));

    assertThrows(IllegalStateException.class, () ->
            paymentWriter.write(new Chunk<>(List.of(
                    new PaymentResult(
                            "remote-chunking-test-v1", 1L,
                            new BigDecimal("999.00"), "v1")))));
}
```

If the writer merely executes `ON CONFLICT DO NOTHING` without mismatch validation, the second test may falsely pass or fail to throw—meaning it is **masking data corruption**.

**Test isolation:** Each test must use its own `runKey` or controlled schema/fixture resets. Never accidentally wipe `JobRepository` or output tables between **two attempts of the same restart test**.

## 16. In-memory end-to-end test: real manager, real worker

At this tier, the test application uses:

- `RemoteChunkingManagerStepBuilderFactory` and a real `JobRepository`.
- `RemoteChunkingWorkerBuilder` and a real `IntegrationFlow`.
- `ExecutorChannel` for requests so workers run asynchronously.
- `QueueChannel` for replies; no broker.
- Snapshot-backed `JdbcPagingItemReader`.
- `TransactionTemplate` + PostgreSQL writer on the worker.

**Purpose:** Verify that the Spring Batch manager/writer protocol coordinates properly with the worker flow and produces accurate final results when requests finish out of order. Does not test RabbitMQ durability or acks.

### JUnit Spring Batch Test skeleton

```java
@SpringBatchTest
@SpringBootTest(
        classes = RemoteChunkTestApplication.class,
        properties = {"spring.batch.job.enabled=false"})
class InMemoryRemoteChunkingIntegrationTest {

    @Autowired JobLauncherTestUtils jobLauncherTestUtils;
    @Autowired JdbcTemplate jdbcTemplate;

    private JobParameters parameters(String runKey) {
        return new JobParametersBuilder()
                .addString("runKey", runKey, true)
                .addString("snapshotId", "snapshot-test-v1", true)
                .toJobParameters();
    }

    @Test
    void managerAndWorkersCompleteAllChunks() throws Exception {
        String runKey = "remote-inmemory-001";

        JobExecution execution = jobLauncherTestUtils.launchJob(
                parameters(runKey));

        assertEquals(BatchStatus.COMPLETED,
                     execution.getStatus());

        Long rows = jdbcTemplate.queryForObject("""
                SELECT COUNT(*) FROM payment_result
                WHERE run_key = ?
                """, Long.class, runKey);

        assertEquals(12L, rows);
    }
}
```

This is a **skeleton**, requiring `RemoteChunkTestApplication`, imported configs, proper `@EnableBatchProcessing`/`@EnableBatchIntegration`, auto-started `IntegrationFlow`s, and migrations/fixtures. `JobLauncherTestUtils` must select the target `remotePaymentJob` if the context contains multiple jobs.

**Mandatory additions:** SQL assertions for missing/extra keys and `amount`/`ruleVersion` across all 12 items; inspection of manager `StepExecution`; prior unit/DB tests do not replace these assertions.

### Do not use `Thread.sleep(200)` to "guarantee concurrency"

Thread scheduling and CI load make sleep flaky: tests can run sequentially and still pass, or time out depending on the host. To prove two chunks enter workers simultaneously, place a latch/barrier at a **controlled point**.

## 17. Proving two chunks actually process concurrently with a latch

A test processor wrapper blocking only **payment 1** of the first chunk and **payment 4** of the second chunk:

```java
public final class ConcurrentChunkProbe
        implements ItemProcessor<PaymentInput, PaymentResult> {

    private final ItemProcessor<PaymentInput, PaymentResult> delegate;
    private final CountDownLatch bothEntered = new CountDownLatch(2);
    private final Set<String> threads =
            ConcurrentHashMap.newKeySet();

    public ConcurrentChunkProbe(
            ItemProcessor<PaymentInput, PaymentResult> delegate) {
        this.delegate = delegate;
    }

    @Override
    public PaymentResult process(PaymentInput item) throws Exception {
        if (item.paymentId() == 1L || item.paymentId() == 4L) {
            threads.add(Thread.currentThread().getName());
            bothEntered.countDown();

            if (!bothEntered.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                        "Second chunk did not enter concurrently");
            }
        }

        return delegate.process(item);
    }

    public int distinctThreads() {
        return threads.size();
    }
}
```

If two chunks are dispatched to two worker threads and both pass through the probe, the latch releases. If there is only one worker thread, the first chunk waits until timeout so the test FAILS instead of reporting a false positive.

### Usage in a test

```java
@Test
void twoRemoteChunksCanRunAtSameTime() throws Exception {
    // Test profile wires the worker processor as ConcurrentChunkProbe.
    JobExecution execution = jobLauncherTestUtils.launchJob(
            parameters("remote-concurrent-001"));

    assertEquals(BatchStatus.COMPLETED,
                 execution.getStatus());
    assertTrue(concurrentChunkProbe.distinctThreads() >= 2);

    // Pair with reconciling all business keys after job completion.
    assertAllPaymentsPresent("remote-concurrent-001");
}
```

The `concurrentChunkProbe` field, `assertAllPaymentsPresent`, and test-profile wiring must be implemented. **Never** instantiate `ConcurrentChunkProbe` outside `IntegrationFlow` and inspect an unused object.

**Note:** This test proves concurrency within a **single-JVM asynchronous test harness**. It does not prove two physical machines or separate processes ran simultaneously. To prove true multi-process concurrency, log/trace process identities and worker IDs alongside broker evidence.

## 18. Testing out-of-order replies: completion order is not source order

Suppose chunk #0 waits for a long time while chunk #1 returns quickly:

```mermaid
sequenceDiagram
    participant M as Manager
    participant B as Broker/channel
    participant W1 as Worker A
    participant W2 as Worker B
    M->>B: Chunk #0 [1,2,3]
    M->>B: Chunk #1 [4,5,6]
    B->>W1: #0
    B->>W2: #1
    W1->>W1: await latch / slow API
    W2->>W2: commit #1
    W2-->>M: reply #1 arrives first
    W1->>W1: commit #0
    W1-->>M: reply #0 arrives later
    Note over M: Must aggregate both accurately; do not rely on reply order
```

In the test:

- Block chunk #0 with a latch in the test processor/writer while letting chunk #1 complete.
- Record reply timestamps/sequences at a **test observation channel/interceptor**.
- Assert the manager does not transition `JobExecution` to `COMPLETED` until all required chunks are terminal.
- Once chunk #0 is allowed to finish, `JobExecution` ends `COMPLETED` with the complete business key set.
- **Do not require output rows to be committed in ascending `payment_id` order**, unless a dedicated ordered merge stage exists.

**Do not mutate `ChunkResponse` fields manually to fake completion** without understanding the protocol. Instead, vary **worker processing times** or real reply transport and let the framework generate responses normally.

## 19. Fault-injection test matrix: where to place faults?

| Fault injection point | Scenario to simulate | What must be verified |
| --- | --- | --- |
| Manager reader before dispatch | Parse exception, missing snapshot | No spurious chunks dispatched, `JobExecution` fails cleanly |
| Request publisher before broker confirm | Publish failure | Chunk is not treated as broker-accepted |
| Broker accepted, before worker delivery | Worker down | Request remains durable and is processed when worker returns |
| Worker receives request before DB transaction | Consumer crash | Redelivery per ack policy |
| Worker writer **before DB commit** | Runtime throw, rollback | No partial chunk output when sharing one transaction |
| Worker DB commit done, **before reply** | Crash/exception | Replay produces no duplicates or mismatches |
| Worker reply succeeded, before broker ack | Redelivery / duplicate reply | Manager does not double-count contributions |
| Worker commits but reply is dropped | Manager timeout / UNKNOWN | Never treat timeout as "uncommitted" |
| Reply from old attempt arrives after restart | Late reply | Does not corrupt current `JobExecution` |
| Broker retry/DLQ | Poison message | Bounded attempts, audit preserved |
| Manager crashes while workers are in-flight | `JobRepository` `STARTED` | Does not overlap work before reconciliation |
| DB pool saturated | Slow consumers/backlog | Backpressure, timeouts, committed throughput |
| Worker OOMKilled | Dies without Java stacktrace | Recovery loses/duplicates no business items |
| Incompatible serializer | Schema/class allowlist error | DLQ/quarantine, no corrupted data written |
| Output publication fails | Business DB committed, downstream unnotified | Reconciliation + idempotent publish |

**Important:** Specific `JobExecution` expectations (`FAILED` vs. `STOPPED`) must align with tested timeouts/adapters/configs; a test dropping replies without a finite timeout can **hang indefinitely** and must not pass.

## 20. Worker failing before commit: rollback must match the boundary

A writer simulating failure **before calling its delegate**:

```java
public final class FailBeforeWriteOnce
        implements ItemWriter<PaymentResult> {

    private final ItemWriter<PaymentResult> delegate;
    private final AtomicBoolean once = new AtomicBoolean(true);

    public FailBeforeWriteOnce(
            ItemWriter<PaymentResult> delegate) {
        this.delegate = delegate;
    }

    @Override
    public void write(Chunk<? extends PaymentResult> chunk)
            throws Exception {

        boolean target = chunk.getItems().stream()
                .anyMatch(row -> row.paymentId() == 5L);

        if (target && once.compareAndSet(true, false)) {
            throw new IllegalStateException(
                    "Injected failure before write");
        }

        delegate.write(chunk);
    }
}
```

With chunk size 3, input ID 5 falls into chunk `[4,5,6]`. The first processing attempt for this chunk fails before the business write, while other chunks may commit depending on scheduling.

### Required assertions

- The failing chunk leaves **no partially committed rows** in the DB when writer/transaction are configured atomically.
- Clear error/delivery state is recorded; never acked as success.
- Retries/redeliveries are **bounded**, no infinite busy loop.
- After correction/recovery, output contains all 12 keys.
- Tests preserve the same input snapshot and business run identity.

Do not lean on `skip(Exception.class)` to turn tests green—it can hide infrastructure failures as missing business records.

## 21. Worker commits then fails before reply: the most critical case

A classic failure window:

```text
1) Worker receives chunk [4,5,6]
2) Business DB commits IDs 4,5,6
3) Worker crashes BEFORE reply/ack reaches manager
4) Broker redelivers request
5) Another worker processes [4,5,6] again
```

If the writer merely runs `INSERT` without a unique key, output duplicates. If the sink is a money-transfer API, replay can trigger **dangerous duplicate side effects**.

### Post-transaction-commit fault injector

```java
public final class FailAfterCommittedWriteOnce
        implements ItemWriter<PaymentResult> {

    private final ItemWriter<PaymentResult> committedDelegate;
    private final AtomicBoolean once = new AtomicBoolean(true);

    public FailAfterCommittedWriteOnce(
            ItemWriter<PaymentResult> committedDelegate) {
        this.committedDelegate = committedDelegate;
    }

    @Override
    public void write(Chunk<? extends PaymentResult> chunk)
            throws Exception {

        committedDelegate.write(chunk);

        boolean target = chunk.getItems().stream()
                .anyMatch(row -> row.paymentId() == 5L);

        if (target && once.compareAndSet(true, false)) {
            throw new IllegalStateException(
                    "Injected after delegate committed");
        }
    }
}
```

This snippet **only creates the intended failure window** when `committedDelegate` actually **commits its transaction before returning**, such as the `TransactionTemplate` writer in section 10. If the delegate joins a broader container-managed transaction and **has not committed upon return**, throwing rolls it back—making it a **pre-commit failure**, not a post-commit failure.

**Do not assume throwing an exception automatically causes broker redelivery**; verify the adapter's ack/requeue transaction mode and middleware redelivery policy. For a more realistic test, kill the worker process after observing the DB commit but before reply publication.

### Test expectations

- The business DB still holds IDs 4–6 after the worker fails.
- Broker/adapter requeues the request per policy.
- The writer handles replay safely, keeping **one row per `(runKey,paymentId)`**.
- Payload mismatches are detected rather than silently ignored via `DO NOTHING`.
- The manager eventually receives a valid terminal result without double counting.
- `JobExecution` is never published as `COMPLETED` before reconciliation passes.

## 22. Lost replies and late replies: why timeout is not rollback?

Sequence:

```mermaid
sequenceDiagram
    participant M as Manager
    participant Q as Broker
    participant W as Worker
    participant D as Business DB
    M->>Q: Request chunk #2
    Q->>W: Deliver #2
    W->>D: Commit chunk #2
    D-->>W: COMMIT success
    W--xQ: Reply lost / link down
    M->>M: Timeout waiting for reply
    Note over M,D: Chunk may have COMMITted even though manager does not know
```

**Never** automatically replay the same business operation after a timeout without idempotency and reconciliation. In tests:

1. Use a test adapter/proxy/interceptor to **block the reply** for the target chunk without blocking the DB commit.
2. Verify the business output actually committed.
3. Wait until the **finite timeout** configured for the test expires.
4. Inspect manager response/status and in-flight messages.
5. Restore replies or trigger redelivery per policy.
6. Verify no duplicate business output and no miscounted contributions.
7. Reconcile `JobRepository` against the business sink.

### Timeout tests need an explicit budget

Hypothetical example:

```text
replyReceiveTimeout = 500 ms
maxWaitTimeouts = 3
testRunnerFuture.get(10, SECONDS)
```

`maxWaitTimeouts` only governs end-of-step wait iterations and the gateway/template receive timeout; reality also includes processing, scheduling, transport, and DB timeouts. **Never** treat `500 ms × 3` as an exact end-to-end deadline. Wrap the test harness in an outer deadline so CI cannot hang.

### Duplicate/late replies

Some transports/adapters may resend responses upon reconnect. When testing duplicate replies, **replay the real captured response** through the broker adapter in the test environment rather than fabricating an incomplete `ChunkResponse` missing contributions. Verify manager contributions and business outputs do not double, and correlation never confuses a new `JobExecution`.

## 23. Manager crashes while workers are still running

The manager process can die right after dispatching several chunks:

```text
Manager:
  chunk #0 published
  chunk #1 published
  chunk #2 published
  JVM killed

Workers:
  #0 committed
  #1 currently processing
  #2 waiting in broker
```

`JobRepository` may still read `STARTED` because the manager died before updating status. Immediately starting a new `JobExecution` with the same run key while worker #1 is still active can create **two overlapping write attempts**.

### Safe system test

- Launch manager and workers in **separate processes/containers**.
- Wait for confirmation that requests hit the broker and at least one worker started.
- Kill the **manager process** (not merely a graceful job stop).
- Record which workers remain in-flight, broker ready/unacked counts, and committed business rows.
- Prevent schedulers from launching another `JobInstance` with the same `runKey`.
- Drain/stop old workers per policy; monitor late replies and DB activity.
- Resolve `STARTED/UNKNOWN` state via verified runbook/framework controls; **never run ad-hoc `UPDATE JobRepository` SQL**.
- Restart the same `JobInstance` cleanly once safe; reconcile all input/output.

**Expected outcome:** No lost items and no duplicate side effects under the business contract; `JobRepository` accurately reflects attempts; old workers can no longer write after final results are published.

## 24. Using the same JobInstance when testing restart

A `JobInstance` is identified by **job name + identifying `JobParameters`**.

```java
private JobParameters parameters(String runKey) {
    return new JobParametersBuilder()
            .addString("runKey", runKey, true)
            .addString("snapshotId", "snapshot-test-v1", true)
            .toJobParameters();
}
```

A restart integration test should keep the **same parameters**, including `runKey` and `snapshotId`:

```java
@Test
void failedManagerCanRestartSameJobInstance() throws Exception {
    JobParameters parameters =
            parameters("remote-restart-001");

    // Test profile: inject fault once and finite reply timeout.
    JobExecution first =
            jobLauncherTestUtils.launchJob(parameters);

    assertEquals(BatchStatus.FAILED,
                 first.getStatus());

    // Resolve in-flight workers and fault condition before retry.
    JobExecution resumed =
            jobLauncherTestUtils.launchJob(parameters);

    assertEquals(BatchStatus.COMPLETED,
                 resumed.getStatus());

    assertEquals(
            first.getJobInstance().getInstanceId(),
            resumed.getJobInstance().getInstanceId());
    assertNotEquals(first.getId(), resumed.getId());

    assertAllPaymentsPresent("remote-restart-001");
}
```

**Conditional skeleton**: The first run only ends `FAILED` if the fault injector/adapter causes the manager to fail per config and timeout; tests must genuinely wire the fault. If a failed message hits the DLQ and a reply is missing, the manager may time out rather than immediately receiving `FAILED`. Never fake a `FAILED` scenario using `@DirtiesContext` or deleting metadata.

**Never** add a new identifying `run.id`/timestamp to force a second launch to succeed; that creates a different `JobInstance` and fails to test restart/checkpointing. Nor should you wipe `BATCH_*` tables between attempts.

### Using `JobOperator`

```java
long newExecutionId =
        jobOperator.restart(failedJobExecutionId);
```

`failedJobExecutionId` must be the ID of a `JobExecution` that ended in a restartable status, not a `JobInstance` ID. A valid restart creates a new `JobExecution` under the **same `JobInstance`**.

## 25. Remote chunking workers differ from partitioning workers in metadata

With remote partitioning, you commonly see worker `StepExecution`s like:

```text
paymentWorker:partition-000
paymentWorker:partition-001
...
```

Remote chunking, however, **does not create a separate worker `StepExecution` per chunk** by default; the manager step owns the chunk lifecycle and metadata. Therefore, SQL test assertions must not expect `paymentWorker:partition-*` rows simply because multiple worker processes exist.

### Inspecting manager StepExecution history

```sql
SELECT je.JOB_INSTANCE_ID,
       je.JOB_EXECUTION_ID,
       je.STATUS AS job_status,
       se.STEP_EXECUTION_ID,
       se.STEP_NAME,
       se.STATUS AS step_status,
       se.READ_COUNT,
       se.WRITE_COUNT,
       se.COMMIT_COUNT,
       se.ROLLBACK_COUNT,
       se.READ_SKIP_COUNT,
       se.PROCESS_SKIP_COUNT,
       se.WRITE_SKIP_COUNT
FROM BATCH_JOB_EXECUTION je
JOIN BATCH_STEP_EXECUTION se
  ON se.JOB_EXECUTION_ID = je.JOB_EXECUTION_ID
WHERE je.JOB_INSTANCE_ID = :jobInstanceId
  AND se.STEP_NAME = 'remotePaymentManager'
ORDER BY je.JOB_EXECUTION_ID, se.STEP_EXECUTION_ID;
```

**Do not infer from `WRITE_COUNT = 12` that 12 new database rows were INSERTed**: the manager sends chunks and aggregates contributions; retries/replays, filters/skips, and idempotent DB inserts have different semantics. The business sink remains the source of truth for unique committed items.

### Manager reader checkpoint

```sql
SELECT se.JOB_EXECUTION_ID,
       se.STEP_EXECUTION_ID,
       se.STEP_NAME,
       ec.SHORT_CONTEXT
FROM BATCH_STEP_EXECUTION se
JOIN BATCH_STEP_EXECUTION_CONTEXT ec
  ON ec.STEP_EXECUTION_ID = se.STEP_EXECUTION_ID
WHERE se.JOB_EXECUTION_ID = :jobExecutionId
  AND se.STEP_NAME = 'remotePaymentManager';
```

`SHORT_CONTEXT` can be truncated or serializer-dependent. **Never edit it manually** to skip reader positions after a crash; verify `ItemStream`/`ExecutionContext` and restart behavior through integration tests.

## 26. Testing redelivery with a real broker instead of calling the writer twice

Calling `writer.write(chunk)` twice is a good idempotency check, yet it **does not test**:

- Broker requeues the right request after a consumer crash.
- Ack mode aligns with the transaction boundary.
- Consumers receive a `ChunkRequest` whose payload went through serialization/deserialization.
- Duplicate replies or replies routed to the wrong manager.
- Dead-letter routing and retry policies.
- Prefetch/channel/connection recovery.

### RabbitMQ/Testcontainers scenario

1. Start pinned-version RabbitMQ and PostgreSQL containers.
2. Declare request/reply queues, exchanges, and bindings matching the production test topology.
3. Start the manager and **at least two worker consumers**.
4. Launch job `remote-broker-001` and wait for the target chunk to reach a worker.
5. Inject a fault/crash the worker before ack (matching the adapter mode).
6. Verify broker redelivery; do not merely `await queue.ready=0`.
7. Resume the worker or let the other worker process the request.
8. Wait for `JobExecution` to reach a terminal state within a finite timeout.
9. Run SQL checks for all 12 business keys with zero duplicates/mismatches.
10. Inspect retries, DLQ, and late replies after terminal state.

**Adding Testcontainers annotations alone does not configure Spring Integration AMQP flows.** You must wire inbound/outbound adapters and converters, including **replies feeding into the `PollableChannel`** used by the manager builder.

### Separating testability across layers

| What to prove | Appropriate test |
| --- | --- |
| Processor accuracy | Unit |
| Idempotent writer replay | PostgreSQL integration |
| Manager/worker channel wiring | In-memory integration |
| Two chunks processed concurrently | In-memory `ExecutorChannel` + latch |
| Rabbit serialization/converters | Rabbit broker integration |
| Rabbit ack/requeue/DLQ | Rabbit broker integration |
| Worker JVM death mid-request | Multi-process/container fault test |
| Manager death / `JobRepository` `STARTED` | Multi-process recovery test |
| SLA/throughput under backlog | Load/soak test with broker & DB |

## 27. Illustrative Testcontainers fixture

For Spring Boot integrated with Testcontainers:

```java
@Testcontainers
@SpringBootTest(
    classes = RemoteChunkBrokerTestApplication.class,
    properties = {"spring.batch.job.enabled=false"})
@SpringBatchTest
class RemoteChunkBrokerIntegrationTest {

    @Container
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Container
    static RabbitMQContainer rabbit =
            new RabbitMQContainer("rabbitmq:3.13-management");

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url",
                postgres::getJdbcUrl);
        registry.add("spring.datasource.username",
                postgres::getUsername);
        registry.add("spring.datasource.password",
                postgres::getPassword);
        registry.add("spring.rabbitmq.host",
                rabbit::getHost);
        registry.add("spring.rabbitmq.port",
                rabbit::getAmqpPort);
    }

    // @BeforeEach: seed snapshot, clear test run data;
    // @Test: launch, fault injection, Awaitility assertions.
}
```

**Limitations:** This is only a test-container wiring skeleton. You still need `org.testcontainers:postgresql`, `org.testcontainers:rabbitmq`, JDBC driver, Spring AMQP/Spring Integration AMQP dependencies, DB migrations, exchange/queue bindings, message converters, and manager/worker configurations.

If broker user/password values differ from the container's configured defaults, bind credentials explicitly. Align Spring Boot auto-configuration and Spring Batch versions; never assume `RabbitMQContainer` automatically creates message topologies or consumer callbacks.

### Test isolation

- Use a unique `runKey` per test.
- Clean business rows by `runKey` **before the test**, never between `FAILED` and restart attempts.
- Give each test its own request/reply queues or guarantee draining/namespace isolation.
- Prevent replies from a prior test from leaking into the next test.
- Base startup readiness on broker/consumer health, not just `sleep(1000)`.
- Use explicit timeouts and close consumers/containers after tests.

## 28. Awaitility or polling with a deadline

In asynchronous systems, asserting immediately after publishing may execute before workers commit:

```java
// Wrong timing:
publishRequest();
assertEquals(12, paymentResultCount());
```

Wait for a **meaningful condition**, such as complete business output and a terminal `JobExecution`:

```java
await()
        .atMost(Duration.ofSeconds(20))
        .pollInterval(Duration.ofMillis(100))
        .untilAsserted(() -> {
            assertEquals(12L,
                    committedRows("remote-broker-001"));
        });
```

`await()` illustrates the Awaitility API, a test dependency **that must be added**. It is bounded polling, not a substitute for transaction/ack semantics.

### Do not stop the test too early

If you assert `count = 12` while a worker is still in-flight, a late redelivery can trigger a duplicate API call after the assertion. To PASS a system test:

1. Wait for the manager `JobExecution` to reach a terminal state.
2. Reconcile the business sink.
3. Wait for request/reply lifecycle resolution (queues/in-flight/DLQ) within a bounded observation window.
4. Confirm zero late side effects or duplicates.
5. Only then clean up test resources.

**Never** wait for broker queue `ready=0` as the sole condition: `unacked` messages, delayed retries, and manager pending chunks may still exist.

## 29. Verifying backpressure and slow consumers

In remote chunking, the manager can bound pending requests while awaiting responses. A slow consumer does not necessarily grow broker `ready` indefinitely: the manager may throttle itself via `throttleLimit` or reply waits.

### Key metrics

| Layer | Metric/observation | Purpose |
| --- | --- | --- |
| Manager | Items read/s, chunks sent/s | Producer pressure |
| Manager | Pending chunk requests | In-flight non-terminal work |
| Manager | Reply timeout/age | Slow workers or lost replies |
| Broker | Ready/unacked/redelivery | Work location and delivery health |
| Worker | Active consumers/threads, process p95 | Consumer capacity |
| DB | Pool pending, lock waits, commit p95 | Downstream bottleneck |
| JobRepository | Read/write/commit/rollback/skip counts | Batch execution metadata |
| Business sink | Unique committed items/s, duplicates | Correctness and throughput |
| DLQ/quarantine | Unresolved business item count | Do not treat an empty queue as success |

### Test scenario

```text
Manager arrival rate:      10 chunks/s
Actual worker completion:   6 chunks/s

If manager dispatches unboundedly:
  backlog grows roughly 4 chunks/s.

If throttleLimit caps in-flight:
  manager slows dispatch rate;
  broker ready may stay low while the job is still bottlenecked.
```

Measure `end-to-end committed throughput` and oldest work age alongside queue depth; do not inspect `ready` alone.

## 30. Load testing multiple consumers: beyond adding threads

A small benchmark holding **the same input snapshot, chunk size, and DB schema**:

| Run | Worker consumers | Prefetch | Chunk size | Verification |
| --- | ---: | ---: | ---: | --- |
| B0 | 1 | 4 | 3 | Baseline correctness |
| B1 | 2 | 4 | 3 | Concurrency / order-independence |
| B2 | 4 | 8 | 3 | DB pool and reply latency |
| B3 | 8 | 32 | 3 | Redelivery/unacked and lock contention |
| B4 | 4 | 8 | 10 | Commit/retry/memory cost |
| B5 | 4 | 8 | 3 | Worker fail-before-commit |
| B6 | 4 | 8 | 3 | Worker fail-after-commit-before-reply |
| B7 | 4 | 8 | 3 | Manager crash/restart |

These numbers are **experimental suggestions**, not production configurations. On a 12-item fixture, a load test lacks statistical throughput significance; use a larger snapshot while keeping expected keys and payloads deterministic.

**An easy-to-miss detail:** Increasing consumers from 4 to 8 may **not** improve committed/s if the DB only has 4 connections or too many workers update the same hot key. Measure DB waits and retry rates before scaling out.

### Metrics to report

```text
business_committed_items_per_second
chunk_requests_sent_total
chunk_replies_terminal_total
chunk_reply_latency_p95_seconds
worker_processing_p95_seconds
worker_db_commit_p95_seconds
rabbit_ready_messages
rabbit_unacked_messages
rabbit_redelivery_total
manager_inflight_chunks
worker_active_threads
db_pool_pending
job_restarts_total
duplicate_business_keys_detected
missing_business_keys
payload_mismatches
```

These names are **logical/example metrics**, not emitted automatically under these exact names by Spring Batch or Spring AMQP.

## 31. Thread safety when multiple worker requests run concurrently

Remote chunking can scale across multiple worker JVMs. Common thread-safety mistakes:

| Anti-pattern | What happens? | Test that exposes it |
| --- | --- | --- |
| Singleton processor holding mutable `lastId` | Races/mixed items under concurrent messages | 2-chunk latch + many repeated runs |
| Shared mutable result `List` on worker | Missing/duplicated items | Parallel load + set equality |
| Writer sharing an unsynchronized buffer | Interleaved/corrupted batches | Concurrent append / DB constraints |
| Converter using unsafe mutable serializer state | Random payload corruption | Real broker serialization stress |
| Worker acks before commit | Crash loses work | Kill after ack before DB commit |
| Deduplicating by unscoped sequence | Two jobs collide on sequences | Concurrent `runKey` tests |
| Every worker reads the entire source | Doubles input / wrong architecture | Topology contract assertions |
| Tests share DB state without isolation | Flaky / false passes | Unique `runKey`, clean fixtures |
| Tests rely on sleep | Non-deterministic races | Latch/barrier/outer deadline |
| Duplicate side effects unguarded | Replays write twice | Fail-after-commit integration |
| Infinite retries on poison chunks | Backlogs, timeouts, CI hangs | Attempt caps + DLQ assertions |

**Not every shared bean is wrong:** `JdbcTemplate` is designed to be shared when the datasource is configured properly; by contrast, a writer storing mutable batch state per instance may not be thread-safe. Focus tests on **state that is genuinely shared**.

## 32. Choosing the right retry and skip policies

Remote chunking has distinct error classes:

- **Read/parse error at manager:** Can apply skips per the `ItemReader` contract if business rules permit.
- **Domain-invalid item at worker:** Worker can return a failure; enforce an explicit quarantine/skip and contribution policy rather than assuming manager `skipLimit` mirrors every remote exception identically to local steps.
- **Transient DB failure at worker:** Transaction rolls back and broker redelivers/retries per adapter policy; never retry infinitely.
- **Broker publish/receive failure:** Transport-layer error, distinct from item validation.
- **Reply timeout:** Insufficient to tell whether the worker committed.
- **Poison chunk:** Contains an item that always fails; route to DLQ/manual intervention or fix input/reprocess version rather than immediately redelivering endlessly.

### Testing a poison item

1. Pick payment ID 5 so it always throws `InvalidPaymentException`.
2. Let a worker receive the chunk containing it.
3. Verify attempt count hits the configured limit without an infinite loop.
4. Inspect DLQ/quarantine for correlation and business key without logging raw PII.
5. The job must honor its contract: `FAILED` or `COMPLETED` with approved skips—never treating DLQ routing alone as success.
6. After resolution, repair/reprocess according to version and idempotency policies.

**Never slap `skip(Exception.class)` or `retry(Exception.class)` everywhere** just to make tests green: it can mask DB outages and data loss.

## 33. The difference between ack and reply

In an acknowledging broker:

```text
Consumer broker ACK:
  confirms delivery per broker protocol.

ChunkResponse:
  reports chunk processing result back to manager.

Business COMMIT:
  transaction at the sink actually completes.

Manager StepExecution update:
  batch metadata records the chunk's outcome.
```

These are **four distinct events**. A worker can ack the broker before the reply reaches the manager; it can commit the DB while the broker message remains unacked. Tests must observe each boundary rather than substituting one state for all four.

### Premature ack bug

```text
Worker receives chunk
  -> broker ACK
  -> worker crashes before business COMMIT
```

The request may never be redelivered: this is one way **work is permanently lost**. This test matters especially if adapters use auto-ack, consumer prefetch, or custom acknowledgment callbacks.

### Reply-before-commit bug

```text
Worker creates success ChunkResponse
  -> sends reply
  -> DB transaction later rolls back
```

The manager may record completion even though business data never committed. Design worker processing/transactions so **success replies represent committed transactions**, then verify with fault injection.

Do not assume JTA/XA across broker + DB unless explicitly implemented and verified; idempotency and reconciliation remain vital.

## 34. Testing serialization and schema evolution

The Spring Batch chunk protocol passes objects via Spring Integration. Within one JVM, DTOs are not serialized; therefore, in-memory tests miss:

- Renamed JSON properties.
- Altered `BigDecimal` scale/precision.
- Unknown fields / older worker versions.
- Invalid class allowlists / native serialization security failures.
- Message size limits.
- Large nested DTOs causing OOM/GC pressure.
- Custom headers/correlation dropped by converters.
- Different charsets/binary encodings between manager and workers.

### Suggested contract tests

| Case | Input | Expected |
| --- | --- | --- |
| Current manager / current worker | DTO schema v1 | Deserializes and processes accurately |
| New manager / old worker | Contains new optional field | Compatibility per policy |
| Old manager / new worker | Missing optional field | Defaulted or fails clearly |
| Invalid numeric precision | Amount exceeds schema | Reject/quarantine |
| Oversized chunk | Payload exceeds limit | Fails controllably, no OOM |
| Missing `runKey` | Lacks business identity | Rejected before side effects |
| Wrong reply correlation | Response from another job | Never accepted as completion |
| Duplicate serialized request | Same logical work | Idempotent output |
| Tampered/unknown type | Abnormal payload | Does not deserialize arbitrary classes |

Never use **Java native serialization** on untrusted broker messages without allowlists/controls; with JSON, configure trusted packages/type mappings carefully.

## 35. Multi-process fault testing: real kill vs. throwing an exception

To verify recovery when a worker process dies, a test that merely throws `IllegalStateException` inside a running JVM **is not enough**. Exceptions can be caught by interceptors/error handlers and acked per policy, whereas `SIGKILL`/OOMKill strikes without running cleanup hooks.

### Realistic workflow

1. Start broker + DB containers.
2. Start the manager process and at least two separate worker processes.
3. Place an observable test gate around a chunk's **business DB commit**.
4. Intentionally kill the process/container after DB commit but before sending the reply.
5. Wait for the broker to detect consumer disconnect/redelivery.
6. The surviving worker picks up the chunk.
7. Verify unique business keys and payloads.
8. Manager/`JobExecution` reaches terminal status per policy within the deadline.
9. Check ready/unacked/DLQ queues and late replies.
10. Clean up after collecting full evidence.

**Never kill production containers**, and never alter real shared brokers with fault injection. Run tests in isolated environments with resource quotas and cleanup.

### Proof at the exact boundary

To prove a crash occurred **after commit**, a log reading "writer started" is insufficient. You can use:

- A durable DB audit row/transaction marker queryable from the test process.
- A post-commit test-only endpoint/event.
- A proxy/callback killing the process after transaction completion.
- Container logs + DB state combined with a deterministic barrier.

If the kill happens before commit, you are testing a different failure; never report it as verified post-commit replay.

## 36. Testing simultaneous JobInstances and reply isolation

Two jobs A and B may run concurrently over the same broker:

```text
runKey A: payments [1..12], manager execution A
runKey B: payments [1..12], manager execution B
```

Because business IDs overlap, the writer needs key `(runKey,paymentId)`, not a global `paymentId` alone. Replies must reach the right manager/job per protocol. A shared reply queue may require message routing/correlation ownership; never assume manager A automatically ignores a reply adapter B consumed first.

### Assertions

- Job A `COMPLETED` with 12 rows belonging exclusively to run A.
- Job B `COMPLETED` with 12 rows belonging exclusively to run B.
- Zero rows of A carry B's amounts/`ruleVersion` or vice versa.
- Each manager receives only replies for its own work.
- Broker request/reply queues hold no stuck foreign messages.
- Restarting run A alone does not alter run B.

**Assigning unique `runKey`s** in tests is easier than using `JobExecutionId` as a business key, since `JobExecutionId` changes on restart. To test same-`JobInstance` restart, preserve that run's identifying `runKey`.

## 37. Testing shutdown, backpressure, and draining

Remote workers are frequently deployed/restarted via rolling updates. When stopping a consumer mid-chunk:

- Do not ack before DB commit.
- Stop accepting new requests while draining.
- Allow in-flight chunks to commit/reply or return to a redeliverable state.
- Manager must enforce timeouts/reconciliation when replies are uncertain.
- Never let an old worker and a new worker execute unguarded side effects simultaneously.

### Graceful shutdown test

1. Have at least two chunks actively processed by workers.
2. Stop one consumer container **gracefully** and observe in-flight work.
3. Verify it accepts no new requests.
4. Wait for in-flight chunks to finish/roll back within budget.
5. Restart the consumer or launch a new worker.
6. Reconcile all payment keys and queue/reply states.
7. Repeat using a **forced kill** to demonstrate the difference from graceful stop.

### Large backlog test

- Cap prefetch and concurrency.
- Slow workers using a controllable stub/latch.
- Measure manager pending count, broker ready/unacked, and p95 reply age.
- Verify the manager does not dispatch unboundedly beyond its in-flight budget.
- If the broker fills up or producer publishing is rejected, work stays safely in the durable source rather than silently dropping.

## 38. Claims you must never make after a test

| Observation | Wrong conclusion | Accurate interpretation |
| --- | --- | --- |
| `JobExecution COMPLETED` | Every external side effect ran exactly once | Requires business reconciliation and idempotency |
| `readCount=12` | 12 rows definitely committed | Manager read != worker DB commit |
| `writeCount=12` | 12 new INSERTs occurred | Framework counts may not match inserts |
| Request queue ready=0 | No outstanding work remains | May still have unacked/in-flight/retries |
| Reply count=4 | Four unique chunks finished | May contain duplicate/late replies |
| Writer called once in test | Broker guarantees exactly-once | Test did not induce redelivery |
| `DirectChannel` test passes | Remote topology is verified | Network, broker, converters untested |
| Different worker thread names | Two separate processes | May be two threads in one JVM |
| `AtomicBoolean failOnce` reset | True checkpoint restart verified | Must check `JobInstanceId` and metadata |
| DB row count matches | No missing/wrong payloads | Must compare keys and values |
| Timeout occurred | Worker never committed | Timeout only means confirmation is missing |
| Test didn't hit timeout | System is correct | Timeouts may have been swallowed/dropped |

## 39. Pass/fail criteria for a valuable test suite

A **happy path** only PASSES when:

- Manager `StepExecution` and `JobExecution` are `COMPLETED`.
- Every expected input business key has a corresponding output.
- Zero extra business keys exist.
- Payloads/`ruleVersion` match.
- Transport requests/replies resolved per protocol.
- Zero unresolved errors/poison items/DLQ entries if the contract requires full success.

A **replay/restart test** only PASSES when:

- The test genuinely triggered the failure in the exact **failure window**.
- Output committed prior to failure remains intact.
- Replay/restart produces no duplicate business effects.
- The same `JobInstance` is used on restart.
- Old workers/processes stopped or ownership was resolved.
- Late replies/duplicate messages do not corrupt manager updates.
- Final output is complete with accurate payloads.

A **concurrency test** only PASSES when:

- Evidence confirms at least two requests/chunks processed simultaneously.
- All shared mutable state is protected or eliminated.
- No assumptions depend on reply arrival order.
- Business output is accurate across multiple runs with varying schedules.
- Throughput/latency is measured after correctness, never vice versa.

## 40. Test confidence matrix

| Layer | Baseline | Critical race | Recovery | Evidence |
| --- | --- | --- | --- | --- |
| Pure unit | Deterministic processor | Concurrent calls if stateful | N/A | Same input → same output |
| DB integration | Idempotent writer | 2 threads writing same key | Replay payload mismatch | Unique keys/values |
| In-memory manager/worker | End-to-end 4 chunks | Out-of-order reply/latch | Fail-once | `JobRepository` + DB |
| Rabbit broker integration | Durable request/reply | Prefetch/concurrent consumers | Redelivery/late reply | Ack/DLQ/DB |
| Multi-process | Separate manager/workers | In-flight work during rolling deploy | Kill after commit | Correlation + DB audit |
| Load/soak | Baseline throughput | Backpressure/lock contention | Retry storm | Committed/s + zero missing |
| Restart | `FAILED` → `COMPLETED` | Old worker still alive | Same `JobInstance` | `JobExecution` IDs + output |

**Not every test needs to run on every commit**: unit/in-memory tests can run frequently; broker integration and kill tests can belong to dedicated CI stages. Before deploying changes to transport/ack/transactions, however, run all relevant tests in a representative environment.

## 41. Runbook when remote chunking tests hang

1. Inspect manager `JobExecution`/`StepExecution` statuses and the stack trace of the reply-waiting thread.
2. Check manager `maxWaitTimeouts` and **actual receive timeout**.
3. Verify worker `IntegrationFlow`s are started and subscribed.
4. Check request queue ready/unacked, reply queue ready/unacked, and DLQ.
5. Verify broker routing keys, queue bindings, exchange names, and consumer permissions.
6. Check serializer/converter errors; were messages rejected before reaching the processor?
7. Check active workers and DB transaction/connection pool pending counts.
8. If workers committed yet replies never returned, reconcile the DB before re-dispatching.
9. If messages were acked without committing, investigate as suspected data loss.
10. Enforce a test-runner timeout so CI never hangs; save logs/`JobRepository`/broker stats for analysis.
11. Never manually `UPDATE BATCH_JOB_EXECUTION.STATUS` to "unlock" a `STARTED` `JobExecution`.
12. After resolving in-flight work, retry in an isolated test with the root cause fixed.

## 42. Runbook when tests return duplicate or missing data

1. Verify the expected input set and `runKey`/snapshot/`ruleVersion`.
2. Trace duplicate source keys, duplicate message deliveries, and retry counts.
3. Inspect writer unique constraints and idempotency behavior.
4. Check whether broker ack occurs before or after DB commit.
5. Verify the worker's transaction manager manages the right datasource.
6. Check for lost/late replies triggering re-dispatch.
7. Check DLQ, TTL/overflow, and dead-letter policies.
8. Check for outputs matching row count while holding wrong payloads/versions.
9. Compare `JobRepository` manager checkpoints against business output; never treat raw `readCount` as sufficient proof.
10. Evaluate whether an old worker kept writing after restart.
11. Add a regression test targeting the exact failure window uncovered.
12. Declare a job successful only once every business invariant passes.

## 43. Implementation checklist

- [ ] Confirmed we are testing **remote chunking**, not confusing it with remote partitioning.
- [ ] Manager holds `ItemReader` and `ChunkMessageChannelItemWriter`; workers hold processor/writer.
- [ ] APIs/builders match Spring Batch 5.2.x.
- [ ] Bidirectional request/reply channels and broker adapters are defined.
- [ ] Immutable snapshot, stable identifying `runKey`, and deterministic reader order are in place.
- [ ] DTO payload/schema version/correlation and serializer contract are defined.
- [ ] Does not rely on a nonexistent default worker `StepExecutionContext`.
- [ ] Worker business writes have an explicit independent transaction boundary.
- [ ] Broker ack never occurs earlier than the durable success policy allows.
- [ ] Writer is idempotent by stable business key and detects replay mismatches.
- [ ] Baseline unit tests exist for processor and DB writer replay.
- [ ] In-memory integration uses real builders, async channels, and a pollable reply channel.
- [ ] Concurrency tests use latches/barriers, not sleep alone.
- [ ] Tests cover out-of-order replies without assuming completion order.
- [ ] Broker integration uses real RabbitMQ/JMS/Kafka adapters when deployed with them.
- [ ] Tested serialization, queue bindings, consumer concurrency, and prefetch.
- [ ] Fault injection covers pre-commit and post-commit/pre-reply windows.
- [ ] Tested lost/late/duplicate replies and finite timeouts.
- [ ] Tested killing workers/manager in separate processes.
- [ ] Separated ack, reply, business commit, and `JobRepository` status checks.
- [ ] Retry attempt caps, backoff, DLQ/quarantine, and auditing are in place.
- [ ] Tested same-`JobInstance` restart without wiping metadata between attempts.
- [ ] Handled in-flight/`STARTED`/`UNKNOWN` workers prior to restart.
- [ ] Reconciled expected vs. actual business keys, payloads, and versions.
- [ ] Monitored ready/unacked/in-flight/committed throughput/DB pools and late replies.
- [ ] Benchmarked consumer scaling only after correctness tests pass.
- [ ] CI enforces deadlines, resource cleanup, test isolation, and failure evidence capture.
- [ ] No exposed test brokers/credentials or logged raw payment data.
- [ ] Runbooks exist for hangs, duplicates, missing items, and restart failures.

## 44. Self-check questions

**1. Do remote chunking workers get their own `ItemReader` and `StepExecution` per chunk?** Not by default. The manager reads input and owns the manager `StepExecution`; workers process chunks sent over middleware.

**2. Why doesn't an in-memory `DirectChannel` test prove concurrency?** Because it typically invokes the subscriber on the sender's thread. Testing overlap requires async channels/worker threads and a latch.

**3. Why does a `COMPLETED` `JobExecution` still require reconciling the business sink?** Because DB/API side effects, the broker, and `JobRepository` do not share an automatic end-to-end distributed transaction.

**4. What happens if a worker commits and then crashes before replying?** The manager may not know it committed; the broker may redeliver, causing a replay that requires idempotency.

**5. Does a successful broker ack mean the business transaction committed?** No. It is a separate delivery-confirmation protocol; acking too early can lose work.

**6. Does `maxWaitTimeouts(3)` mean the whole test times out after three seconds?** No. It is the number of end-of-step wait iterations, depending on receive timeouts and other components.

**7. Why not use `ChunkRequest.sequence` alone as a business deduplication key?** Sequence belongs to protocol/attempts; multiple jobs/runs can collide. Use a stable `runKey` + business item key.

**8. Should a duplicate reply increment `writeCount` a second time?** It should not be treated as a new completion. Test manager contribution/correlation and business output.

**9. Why doesn't a worker transaction automatically join the manager transaction?** Two processes/resources have separate boundaries. Workers need their own transaction strategy and idempotency across message delivery.

**10. If input has 12 rows and output also has 12 rows, is that sufficient?** No. One key may be missing while another is extra, or payloads may be wrong. Check set/value equality.

**11. When must chunk retries stop?** When reaching the attempt budget, hitting a permanent business error, or encountering operational conditions requiring DLQ/quarantine per policy; never retry infinitely.

**12. Why must a lost-reply test query the DB?** Because a missing reply does not prove the worker never committed.

**13. How do you prove a test genuinely crashed after commit?** Use a durable DB marker/audit and kill at a gate after transaction completion; never rely solely on sleeps or "write started" logs.

**14. Why not delete `JobRepository` between a `FAILED` run and restart?** Doing so destroys `JobInstance`/`StepExecution` history, failing to test real restart and checkpointing.

**15. Does remote chunking enforce global output ordering?** Not by default. Chunk completion order can differ from source order; if business logic requires ordered output, add a dedicated staging/sort/merge step.

**16. Does Testcontainers starting the broker/DB automatically configure request/reply `IntegrationFlow`s?** No. You must wire adapters, bindings, converters, and consumer lifecycles yourself.

**17. Why does queue `ready = 0` not mean the job is done?** Unacked messages, in-flight work, delayed retries, DLQ items, and late replies may remain.

**18. Does a test with two worker threads prove two worker JVMs ran?** No. That requires a multi-process test with distinct worker/container identities.

**19. When the manager crashes while workers are still writing, should you restart immediately?** No. Drain, fence, and reconcile ownership first to avoid overlapping side effects.

**20. Which throughput metric matters most when tuning remote chunking?** The rate of **accurately committed unique business items** alongside SLAs, retry/restart correctness, and resource usage—not raw message receives or attempts/s.

## References

- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): remote chunking, partitioning models, and middleware requirements.
- [Spring Batch 5.2 — Spring Batch Integration](https://docs.spring.io/spring-batch/reference/5.2/spring-batch-integration.html): manager/worker configuration and message channels.
- [Spring Batch 5.2 API — RemoteChunkingManagerStepBuilder](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/chunk/RemoteChunkingManagerStepBuilder.html): `inputChannel`, `outputChannel`, `throttleLimit`, `maxWaitTimeouts`, and manager writer.
- [Spring Batch 5.2 API — RemoteChunkingWorkerBuilder](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/chunk/RemoteChunkingWorkerBuilder.html): worker `IntegrationFlow`.
- [Spring Batch 5.2 API — EnableBatchIntegration](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/config/annotation/EnableBatchIntegration.html): bean factories and integration enablement.
- [Spring Batch 5.2 API — ChunkRequest](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/chunk/ChunkRequest.html): request structure, sequence, job ID, items, and contribution.
- [Spring Batch 5.2 API — ChunkResponse](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/chunk/ChunkResponse.html): response and status/contribution.
- [Spring Batch 5.2 — Chunk-oriented Processing](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing.html): transactions, writers, commit intervals.
- [Spring Batch 5.2 — ItemStream](https://docs.spring.io/spring-batch/reference/5.2/readers-and-writers/item-stream.html): checkpoints and `ExecutionContext`.
- [Spring Batch 5.2 — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/restart.html): restart and status semantics.
- [Spring Batch 5.2 — Testing](https://docs.spring.io/spring-batch/reference/5.2/testing.html): `@SpringBatchTest`, `JobLauncherTestUtils`, and integration tests.
- [Spring Integration — Message Channels](https://docs.spring.io/spring-integration/reference/channel.html): `DirectChannel`, `ExecutorChannel`, `QueueChannel`.
- [Spring Integration — AMQP](https://docs.spring.io/spring-integration/reference/amqp.html): broker adapters, inbound/outbound flows.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): distinguishing acks and publisher confirms.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): QoS, unacked/in-flight.
- [Testcontainers — RabbitMQ Module](https://java.testcontainers.org/modules/rabbitmq/): RabbitMQ container tests.
- [Testcontainers — PostgreSQL Module](https://java.testcontainers.org/modules/databases/postgres/): database integration tests.

**Key takeaway:** **Testing remote chunking must verify both business correctness and the request/reply protocol across failure windows.** The manager reads and dispatches chunks; workers process and commit across a different boundary. Passing on `DirectChannel` or with a single worker **does not prove** durability, acknowledgments, concurrency, or recovery on a real broker. A solid test suite uses **latches to prove parallel processing, a real broker to test redelivery, DB unique keys to block duplicates, post-commit pre-reply fault injection, the same `JobInstance` to verify restart, and business reconciliation to lock down final accuracy**. Only with all of that evidence can you safely scale up workers without risking data integrity.
