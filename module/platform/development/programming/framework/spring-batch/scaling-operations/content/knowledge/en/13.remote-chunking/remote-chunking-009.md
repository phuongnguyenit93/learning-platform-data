# Ensuring Workers Use Standard Components in Remote Chunking

In **Spring Batch remote chunking**, the manager reads and splits data into chunks and dispatches requests over middleware; workers in separate processes use **Spring Batch's chunk processing components** to invoke `ItemProcessor` and `ItemWriter`, then return results to the manager. If a worker is merely a custom consumer that decodes messages on its own and writes to the database without following the chunk request/reply protocol, the system may write partial data while the manager never learns whether chunks succeeded or failed—causing jobs to hang, time out, or restart unsafely.

This lesson belongs to the **Remote Chunking** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, focusing on how to **ensure workers use standard components** consistently across manager and workers. Scope includes Java Spring Batch 5.x configuration, the messaging exchange protocol, error handling, safety under concurrent consumers, target transactions, retry/restart, and verification under high-volume workloads.

## 1. What Does "Standard Components" Mean on the Worker?

A worker must not merely "receive a message"—it must **properly understand a Spring Batch `ChunkRequest`**, process items with chunk processor semantics, and **reply according to the protocol expected by the manager**.

A properly implemented worker guarantees:

1. Accurate ingestion of chunk payloads and coordination metadata emitted by the manager.
2. Passing each item through `ItemProcessor` (if configured), including *item filtering* semantics when the processor returns `null`.
3. Passing valid items to the worker's `ItemWriter` with clear transaction and error semantics.
4. Returning a matching response for each request so the manager aggregates progress and decides step status.
5. Never inventing a "different protocol" that drops sequence info, execution correlation, item counts, errors, or chunk management metadata.

In Spring Batch Integration, the recommended path is typically **`RemoteChunkingWorkerBuilder<I, O>`** to create a request/reply `IntegrationFlow`; the builder wires Spring Batch's chunk processor/handler with `ItemProcessor<I, O>` and `ItemWriter<O>`. Lower-level classes like `ChunkProcessorChunkHandler` and `ChunkProcessor` are part of that execution machinery, **not an invitation to rewrite from scratch** unless truly required.

| Group | Typical Component | Role |
| --- | --- | --- |
| Manager | `RemoteChunkingManagerStepBuilder`, `ItemReader` | Builds the step that reads data and dispatches chunks |
| Request message | `ChunkRequest<I>` | Carries items and metadata identifying the chunk request |
| Worker builder | `RemoteChunkingWorkerBuilder<I, O>` | Assembles the flow to consume requests, process, and send replies |
| Chunk engine | `ChunkProcessor`, `ChunkProcessorChunkHandler` | Applies chunk processing semantics and turns outcomes into replies |
| Business logic | `ItemProcessor<I, O>`, `ItemWriter<O>` | Transforms/filters items and persists results |
| Reply message | `ChunkResponse` | Delivers outcomes used by the manager to aggregate results |
| Transport | Spring Integration channels/adapters + broker | Transports messages between two JVMs; does not define business logic |

Exact class names, channel types, and method overloads may vary by version. All examples below follow Spring Batch **5.2.x** with Java 17; on Spring Batch 6.x, check the actual Javadoc and dependencies before applying.

## 2. Responsibility Boundaries: Manager – Broker – Worker

```mermaid
sequenceDiagram
    autonumber
    participant M as Manager Step (reader)
    participant Q as Request broker
    participant W as Standard worker flow
    participant DB as Target DB/API
    participant R as Reply broker
    M->>M: Read items, assemble Chunk
    M->>Q: ChunkRequest + correlation metadata
    Q-->>W: Adapter delivers request
    W->>W: ChunkProcessor: process / filter
    W->>DB: ItemWriter: persist results
    DB-->>W: Commit / failure outcome
    W->>R: Matching ChunkResponse
    R-->>M: Adapter returns response
    M->>M: Record outcome and continue step lifecycle
```

The diagram shows the **logical lifecycle of one chunk**. The manager can dispatch multiple chunks while workers process earlier ones; completion order need not match dispatch order.

Key takeaways about "standard":

- **The manager is the input data reader** in standard remote chunking. Workers receive **item payloads**, not ID ranges to open their own `ItemReader` and scan the source as in remote partitioning.
- **Workers do not decide when `JobExecution` ends.** The manager retains orchestration, metadata, and step status aggregation for the remote chunking step.
- **Transport is not a business contract.** A broker ACK may confirm only message receipt/delivery; processing and writing might still be unfinished.
- **`ChunkResponse` is not an arbitrary "OK".** Simply sending `"DONE"` or HTTP 200 will not replace the typed reply expected by the manager.

## 3. Why Should You Not Build a Worker as a Simple Custom Listener?

A common pitfall looks like this:

```java
// ANTI-PATTERN: shown solely to illustrate a design mistake.
@JmsListener(destination = "batch.chunks")
public void consume(String json) {
    OrderInput order = mapper.readValue(json, OrderInput.class);
    repository.save(toEntity(order));
    // Missing standard ChunkRequest/ChunkResponse for the manager.
}
```

That code may work for **a general-purpose event consumer**, but not as a Spring Batch-compatible remote chunking worker: the manager's request holds **a chunk** plus tracking metadata, not a single JSON order by default. Such a listener also produces no matching response, fails to handle filtering/counters properly, and gives the manager no way to distinguish success, failure, or retry.

Common consequences:

| Symptom | Likely Root Cause |
| --- | --- |
| Worker writes DB, manager hangs forever | Missing `ChunkResponse`, or reply fails to reach the right channel |
| Reply exists yet goes unrecognized | Broken payload/header correlation or incompatible converter |
| Manager step reports failure despite DB rows written | Worker failed after commit or emitted an error response |
| Retries duplicate data | Redelivery after writer commit when reply/ACK was lost |
| Read/write counts misrepresent outcomes | Bypassing chunk processing semantics or fabricating counts |
| Worker handles 1-item chunk then fails multi-item chunk | Consumer treats each chunk as a single item |
| Bugs appear only after adding consumers | Processing bean holds shared mutable state, non-thread-safe |

**Rule:** Once you choose Spring Batch remote chunking, start from standard builders and interfaces. Build custom low-level handlers/protocols only when justified by explicit requirements, clear design documentation, and a full compatibility test suite.

## 4. Required Spring Batch Integration Components

Components typically come from these Spring Batch and Spring Integration modules:

| Dependency / Block | Purpose |
| --- | --- |
| `spring-batch-core` | `ItemProcessor`, `ItemWriter`, `Chunk`, and metadata |
| `spring-batch-integration` | Remote chunking manager/worker builders and chunk message handling |
| `spring-integration-core` | `IntegrationFlow`, message channels, endpoints/adapters |
| Adapters for JMS/AMQP or chosen broker | Cross-process request/reply wiring via inbound/outbound adapters |
| JDBC/HTTP client or target connector | Executes worker writes |
| Tracing/metrics/logging | Correlates request–worker–reply end-to-end |

Architecturally there are **two independent JVMs**, each with its own channel beans; giving beans identical names does not link them across processes. You must wire an outbound adapter from manager to broker, an inbound adapter on workers, the reverse reply path, and accurate routing.

Never mix mismatched Spring Batch, Spring Integration, and Jackson versions merely because the code compiles. Serialization contracts and message structures must align at runtime—including DTOs, headers, type mappings, and numeric/enum fields.

### Illustrative Deployment Layout

```text
manager-service/
  Job + RemoteChunkingManagerStepBuilder
  ItemReader<OrderInput>
  requestsOut --> outbound broker adapter
  repliesIn   <-- inbound broker adapter

broker/
  remote-chunking.requests
  remote-chunking.replies
  DLQ/quarantine (per policy)

worker-service/
  requestsIn <-- inbound broker adapter
  RemoteChunkingWorkerBuilder<OrderInput, OrderResult>
  ItemProcessor<OrderInput, OrderResult>
  ItemWriter<OrderResult>
  repliesOut --> outbound broker adapter
```

This layout is a responsibility map, not literal files to create. Queue/channel names are illustrative; actual infrastructure can use JMS, AMQP, or any transport supported by Spring Integration.

## 5. Recommended Worker Configuration in Spring Batch 5.2.x

Below is the **core configuration snippet**. Bean `requestsIn` is the channel receiving broker requests via an inbound adapter; `repliesOut` is the channel sending responses back to the broker.

```java
import org.springframework.batch.integration.chunk.RemoteChunkingWorkerBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemWriter;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.integration.dsl.IntegrationFlow;
import org.springframework.messaging.MessageChannel;

@Configuration
public class OrderChunkWorkerConfiguration {

    @Bean
    public IntegrationFlow orderChunkWorkerFlow(
            @Qualifier("requestsIn") MessageChannel requestsIn,
            @Qualifier("repliesOut") MessageChannel repliesOut,
            ItemProcessor<OrderInput, OrderResult> orderProcessor,
            ItemWriter<OrderResult> orderWriter) {

        return new RemoteChunkingWorkerBuilder<OrderInput, OrderResult>()
                .inputChannel(requestsIn)
                .outputChannel(repliesOut)
                .itemProcessor(orderProcessor)
                .itemWriter(orderWriter)
                .build();
    }
}
```

**Meaning:**

1. `RemoteChunkingWorkerBuilder` builds a request-handling pipeline adhering to Spring Batch's chunk protocol.
2. `ItemProcessor` can transform or filter items; `ItemWriter` persists target data.
3. `inputChannel`/`outputChannel` hook into the transport layer; both directions must still be wired to broker infrastructure.
4. Workers never call `JobLauncher.run(...)` per message and never create a `JobExecution` per chunk.
5. Workers never swap the standard payload for a single DTO and drop chunk metadata.

This snippet is core instructional configuration, **not a standalone runnable app**: you still need channel beans, inbound/outbound adapters, `OrderInput`/`OrderResult` types, processor/writer implementations, message converters, database setup, security, and worker transactions. If your project uses a different API version, check the Javadoc for your exact Spring Batch Integration release.

### Compatible Manager on the Other Side

Core manager example using the Spring Batch 5.2.x builder:

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.integration.chunk.RemoteChunkingManagerStepBuilder;
import org.springframework.batch.item.ItemReader;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.messaging.MessageChannel;
import org.springframework.messaging.PollableChannel;
import org.springframework.transaction.PlatformTransactionManager;

@Bean
public Step orderRemoteManagerStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<OrderInput> orderReader,
        @Qualifier("requestsOut") MessageChannel requestsOut,
        @Qualifier("repliesIn") PollableChannel repliesIn) {

    return new RemoteChunkingManagerStepBuilder<OrderInput, OrderInput>(
            "orderRemoteManagerStep", jobRepository)
            .chunk(200)
            .reader(orderReader)
            .outputChannel(requestsOut)
            .inputChannel(repliesIn)
            .transactionManager(transactionManager)
            .build();
}
```

The manager specifies the reader, chunk size, outbound requests, and inbound replies. **Do not define another business writer on the manager** once the builder configures the remote chunk message writer. What connects `requestsOut` to `requestsIn` is the broker/adapters, not a shared JVM object reference.

In real projects, verify builder APIs against your version and define the manager's transaction manager. A manager-side transaction **does not span** data writes inside worker JVMs.

## 6. Understanding `ChunkRequest`, `ChunkProcessor`, and `ChunkResponse`

Standard components enforce steps that ad-hoc consumers frequently omit.

| Concept | Responsibility | Why It Is Needed |
| --- | --- | --- |
| `ChunkRequest<I>` | Request carrying chunk items and coordination info | Lets workers know this is a batch chunk request, not a standalone event |
| `ChunkProcessor<I>` | Chunk processing mechanism applying processor then writer | Standardizes filter/process/write semantics per chunk |
| `ChunkProcessorChunkHandler` | Receives chunk requests, calls processor, builds reply | Bridges the messaging protocol with the chunk engine |
| `ChunkResponse` | Contract reply carrying outcomes, counters, and errors | Lets the manager track progress, outcomes, and step lifecycle |
| `ItemProcessor<I, O>` | Transforms or filters one item | Reusable, testable business logic |
| `ItemWriter<O>` | Writes a `Chunk<? extends O>` | Manages chunk-level target updates and error policies |

Never assume you can substitute `ChunkResponse` with `{"success":true}`. Manager and workers must speak **the exact same contract**. Nor should you manually alter metadata like sequence or step execution IDs to "match" another request: doing so can attribute chunk A's outcome to chunk B.

Although lower-level classes exist, Spring Batch's builders prevent assembly mistakes. When customization is needed (e.g., tracing, validation, metrics), wrap the processor/writer or attach interceptors/advice rather than rewriting the protocol.

### Filtering Is Part of Processor Semantics

`ItemProcessor.process(item)` can return `null` to filter an item out. This is **not an error**, and filtered items are withheld from the writer.

For example, 200 items enter a chunk, 20 are filtered, and 180 are written. Workers must use chunk processor semantics to track filtered counts and write outcomes properly. A custom consumer that silently drops items without reporting accurate counts leaves operational metadata inconsistent.

## 7. Standard `ItemProcessor` Pattern: Stateless and Clear Business Intent

This example uses Java 17 records as internal DTOs; payloads crossing a broker must configure compatible converters/type mappings rather than assuming every broker supports records natively.

```java
import java.math.BigDecimal;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

record OrderInput(long orderId, BigDecimal amount, String currency) {}

record OrderResult(
        long orderId, String ruleVersion, BigDecimal calculatedAmount) {}

@Configuration
public class OrderBusinessConfiguration {
    @Bean
    public ItemProcessor<OrderInput, OrderResult> orderProcessor() {
        return input -> {
            if (input.amount() == null || input.amount().signum() <= 0) {
                return null; // Filters items not meeting illustrative criteria.
            }

            // Illustrative formula; replace with actual business rules.
            BigDecimal normalized = input.amount().setScale(
                    2, java.math.RoundingMode.HALF_UP);

            return new OrderResult(input.orderId(), "rules-v1", normalized);
        };
    }
}
```

Good properties of the processor above:

- Holds no read cursor, mutable buffer, or shared state across messages.
- Depends purely on input and rule version; identical valid inputs yield identical outputs.
- Returns `null` for filtered items per the `ItemProcessor` contract.
- Easy to unit test and safer under multi-worker/concurrent consumer execution.

Real processors may call APIs, query lookups, or use caches. That requires timeouts, circuit breakers/rate limits, idempotency if side effects occur, and thread-safe caching. **Never send emails or debit funds directly inside a processor** without a recovery plan: a worker can retry an entire chunk after side effects already fired.

## 8. Standard `ItemWriter` Pattern and Worker Transactions

In Spring Batch 5.x, `ItemWriter<T>` accepts `Chunk<? extends T>`. Avoid the legacy `write(List<? extends T>)` signature once upgraded to 5.x unless an explicit adapter bridges it.

PostgreSQL example with a unique key `(order_id, rule_version)`:

```sql
CREATE TABLE processed_orders (
    order_id          BIGINT NOT NULL,
    rule_version      VARCHAR(40) NOT NULL,
    calculated_amount NUMERIC(18, 2) NOT NULL,
    PRIMARY KEY (order_id, rule_version)
);
```

The worker writer uses `TransactionTemplate` to persist **the entire chunk within one local database transaction**. This example does not attempt a distributed transaction spanning manager, broker, and worker.

```java
import org.springframework.batch.item.ItemWriter;
import org.springframework.context.annotation.Bean;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

@Bean
public ItemWriter<OrderResult> orderWriter(
        JdbcTemplate jdbc,
        PlatformTransactionManager workerTxManager) {

    TransactionTemplate tx = new TransactionTemplate(workerTxManager);

    return chunk -> tx.executeWithoutResult(status -> {
        for (OrderResult order : chunk) {
            jdbc.update(
                """
                INSERT INTO processed_orders
                    (order_id, rule_version, calculated_amount)
                VALUES (?, ?, ?)
                ON CONFLICT (order_id, rule_version)
                DO UPDATE SET
                    calculated_amount = EXCLUDED.calculated_amount
                """,
                order.orderId(),
                order.ruleVersion(),
                order.calculatedAmount());
        }
    });
}
```

This assumes `workerTxManager` matches the `DataSource` used by `JdbcTemplate`. It illustrates a **database write transaction**; it does not cover JMS or AMQP adapter transactions/ACKs. Production setups should consider batch updates, timeouts, chunk size caps, and lock contention.

**Why is idempotency still required?** If the writer commits and `ChunkResponse` is lost, the request can be redelivered. Upserting by a stable key preserves final state for identical input and `ruleVersion`. Still, an `UPSERT` alone is not safe for every domain:

- If another version of an input shares a key, overwriting may be an error; enforce versioning, fencing, or conditional checks.
- If the operation adds money, increments counters, or emits notifications, "running twice" corrupts outcomes; use idempotent transaction keys or an outbox.
- A database unique constraint guards only its table/key scope, not external system side effects.

**Note:** the worker processor can execute before the writer opens its local transaction. If a processor triggers non-DB side effects on its own, the writer's transaction cannot roll them back. Keep processors pure transformations and confine controlled side effects to the writer.

## 9. Never Confuse Broker ACKs with `ChunkResponse` Outcomes

Distinguish at least four events:

1. The broker accepts the request from the manager.
2. A worker consumer receives and begins processing the request.
3. The worker commits data writes within its transaction boundary.
4. The manager receives a valid `ChunkResponse` and updates step status.

An ACK at event 1 or 2 **does not prove** events 3 and 4 occurred. ACK, redelivery, and transaction mechanics differ across JMS, AMQP, and adapters.

| Scenario | What Can Happen | Risk |
| --- | --- | --- |
| Message ACKed by broker before successful processing | Adapter/consumer confirms delivery per its own policy | Manager waits indefinitely or until timeout |
| Worker finishes DB write, crashes before sending reply | Data exists yet manager has not recorded completion | Redelivery duplicates writes if writer isn't idempotent |
| Worker sends reply yet manager misses it | Reply routed to wrong queue, converter error, or lost correlation | Chunk appears missing a result |
| Worker throws exception, adapter swallows error and ACKs | Neither standard error response nor managed retry occurs | Silent failure, hung job |
| Request delivered twice | Two consumers process the same business key | Overlapping transactions or duplicate side effects |

**Warning:** You cannot guarantee cross-process "exactly once" merely by enabling Spring Batch transactions or persistent broker queues. You must combine message contracts, idempotent writers, retry policies, deduplication, and output reconciliation.

## 10. Preserving Request–Response Correlation

A manager can have multiple chunks in flight simultaneously. Every reply must correlate back to the exact request and execution.

Elements to preserve end-to-end:

- Standard `JobExecution`/`StepExecution` identifiers.
- Chunk sequence or framework-assigned chunk identifiers.
- Message headers supporting correlation/reply routing across adapters/brokers.
- `ChunkResponse` payload type and required fields.
- Error conventions when a worker fails to finish processing.

Across transports, some headers may not propagate automatically or may change names/types in converters. **Do not guess framework-internal header names and hardcode string mappings** without checking your actual versions and adapters. Write integration tests confirming requests flow from manager to worker and replies return cleanly to the manager.

### Sample Correlation Log (Operations-Defined Schema)

```json
{
  "jobExecutionId": 1201,
  "stepExecutionId": 1208,
  "chunkSequence": 53,
  "workerId": "worker-03",
  "messageId": "broker-msg-7a92",
  "itemsInRequest": 200,
  "itemsWritten": 197,
  "durationMs": 1850,
  "result": "SUCCESS"
}
```

These fields are **observability logs**, not the definition of `ChunkRequest`/`ChunkResponse`. Never replace the Spring Batch protocol with this JSON log. Never log raw items containing customer PII or secrets.

If the manager reports sending 1,000 chunks yet receiving only 999 replies, logs must identify which request is missing, which worker handled it, whether the DB committed, and whether the broker still holds messages or retries. Aggregate sent/received totals alone are insufficient.

## 11. Compatibility Between Manager and Workers

A worker "using standard classes" can still fail compatibility if the two sides drift in contracts.

| Area | What Must Align | Failure Symptom |
| --- | --- | --- |
| Spring Batch version | Core/integration modules, message contracts, and builders | Class-cast, deserialization, or chunk handler exceptions |
| Item DTO | Types, field names, versions, timezones, enums | Mis-mapping, dropped fields, serializer errors |
| Message converter | Jackson/Java serialization/type headers, trusted types | Cannot deserialize `ChunkRequest` |
| Request/reply channels | Queue names, adapters, routing, consumer bindings | Manager sends yet workers never receive, or replies misroute |
| Correlation metadata | Headers and identifiers surviving adapters | Worker succeeds yet manager rejects/ignores reply |
| Broker security | Producer/consumer permissions, TLS, topic ACLs | Unauthorized publish/consume, timeouts |
| Transaction/retry | ACK policy, error channel, redelivery, DLQ | Duplicate writes or silent loss |
| Business rule version | Shared input/transform conventions for reproducibility | Restarts produce different output for same `JobInstance` |

When deploying multiple worker versions during a rolling upgrade, verify whether **an older request can be processed by a newer worker**. If DTO or rule versions are incompatible, drain queues, version message contracts, or route by version. Never deploy breaking code changes over queued backlog messages.

Simply naming classes identically across two JVMs is not enough: messages are serialized to bytes/JSON and reconstructed by potentially different converters. Test both byte-level serialization and semantic field mapping.

## 12. Do Workers Need `JobRepository` or `@StepScope`?

In **standard remote chunking**, the manager owns step logic and the primary repository; workers process chunks through an integration flow. Workers **do not create a new `StepExecution` per request** and do not launch a Spring Batch Job per chunk.

Consequently:

- Do not automatically annotate worker processors/writers with `@StepScope` the way you would in a local chunk step, because a remote chunking worker may lack a regular step's `StepExecution`/scope lifecycle.
- If a processor/writer holds state, scope it to **request execution**, use stateless beans, or isolate explicitly; check actual consumer concurrency.
- Do not read or write the manager's `ExecutionContext` directly from workers unless explicitly supported by architecture and framework; payloads should carry needed data.
- Workers can still use **business** repositories, databases, transaction managers, and metrics. That does not mean they need access to the manager's `JobRepository`.

This contrasts with **remote partitioning**, where workers execute a partition step and typically access the shared `JobRepository` to load and update their `StepExecution`. Never copy partitioning worker configuration into chunking workers merely because both share the word "remote."

## 13. Thread Safety When Scaling Workers and Consumers

Adding worker instances increases processes, while raising consumer concurrency inside one instance increases concurrent requests across threads in the same JVM. If processors/writers are singletons holding mutable state, multiple requests execute against the same object simultaneously.

| Component | Risk | Design Guideline |
| --- | --- | --- |
| Mutable processor cache | Races or version mixing across chunks | Stateless, versioned immutable cache, or deliberate synchronization |
| Writer buffer | Items from two requests interleave | No shared buffers; per-request or thread-safe writers |
| JDBC session/connection | Unsafe connection sharing | Scope transaction and resource lifecycle per task |
| `RestClient`/HTTP auth | Token refresh races, rate limits | Thread-safe clients, explicit pools and quotas |
| Custom counters | Lost increments across threads | Thread-safe metrics; avoid shared `int` fields |
| File writer | Two chunks writing the same file | Partition/key-scoped files, append protocol, or single writer |
| Shared business key | Lost updates or deadlocks | Unique/idempotent updates, key-level locking/serialization if needed |

**Never assume** using `RemoteChunkingWorkerBuilder` automatically makes business code thread-safe. The builder supplies the standard chunk coordination framework; reader, processor, writer, and downstream safety remain application responsibilities.

With 8 workers running 4 consumers each, concurrency reaches roughly **32 simultaneous chunk requests** (if broker and handler allow). Size DB/API connections, CPU, memory, and rate quotas for the **fleet total**, not a single process.

## 14. Retry, Skip, and Chunk-Level Error Handling

Distinguish four failure classes:

1. **Transient business/infra errors:** connection resets, 429s, deadlocks—can retry with bounds and backoff.
2. **Permanent data errors:** invalid fields—can be filtered, skipped, or quarantined per business policy.
3. **Transport errors:** lost/redelivered requests or replies, converter failures, broker disconnects.
4. **`JobRepository`/manager errors:** metadata/checkpoints lagging behind committed worker outcomes.

A worker running inside an integration flow **does not automatically inherit all skip/retry policies of a local `.faultTolerant()` chunk-oriented step**. Enabling retry on the manager does not mean a remote writer retries identically to a local writer. Verify the actual capabilities of the worker builder, interceptors, and integration/transport retry advice in use.

**Error-handling principles:**

- Propagate exceptions properly; never catch everything and emit a fake success `ChunkResponse`.
- Configure bounded retries, separating transient from permanent failures.
- Prevent infinite loops between broker redelivery and worker retries.
- DLQs/quarantine are for **investigation and remediation**, never a signal allowing the manager to mark the chunk completed.
- If one bad item fails an entire chunk, classify errors or size chunks sensibly; never silently drop items to "hit the SLA."
- Before replaying any chunk, reconcile target data and verify idempotency.

### Error and Action Matrix

| Situation | What to Verify | Safe Action |
| --- | --- | --- |
| Exception in `ItemProcessor` | Which item, transient vs. permanent, any side effects? | Fix data or apply intentional retry/skip |
| Exception in `ItemWriter` | Did the transaction commit partially or roll back? | Verify DB transaction, idempotency, bounded retries |
| Request deserialization fails | DTO/converter/trusted-type mismatch? | Quarantine request, fix compatibility before redelivery |
| Reply never arrives | Did the worker commit? Are correlation/queues right? | Inspect broker and DB; avoid blind replay |
| Worker crashes mid-chunk | Is request still queued/in-flight? | Reconcile and recover per broker policy |
| Failure after DB commit | Reply/ACK failed though data persisted | Idempotent write, dedup, or reconciliation before reprocessing |

## 15. Worker Side Effects Do Not Equal Manager State

For a given chunk, you might observe:

```text
T0 Manager reads 200 items and sends ChunkRequest #53
T1 Worker receives ChunkRequest #53
T2 Worker writes 200 items, DB commit succeeds
T3 Worker crashes before sending ChunkResponse
T4 Broker redelivers ChunkRequest #53
T5 Another worker receives #53 again
T6 Writer runs again with the same business keys
T7 Manager receives only one response after retry
```

If the writer executes `balance = balance + amount` without an idempotency key, amounts are doubled. Even "protocol-compliant" processing still requires **safely retryable write logic**.

Illustrative solution:

- Assign an immutable `operation_id` per business operation.
- Record it in the result table with `UNIQUE(operation_id)` transactionally.
- For side effects on external systems, use idempotency keys or an outbox plus reconciliation.
- Never rely solely on broker message IDs as idempotency keys, as IDs can change across replays.
- When a worker receives the same chunk again, reprocessing must converge on a **valid final state** without duplicating side effects.

Never assume "every writer is naturally exactly-once"; define business invariants, design so at-least-once delivery still produces accurate data, and test failure windows explicitly.

## 16. Verifying `ItemProcessor`/`ItemWriter` with Unit Tests

Using standard interfaces lets you test business logic without spinning up a broker.

Processor test example:

```java
import static org.assertj.core.api.Assertions.assertThat;
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;
import org.springframework.batch.item.ItemProcessor;

class OrderProcessorTest {

    private final ItemProcessor<OrderInput, OrderResult> processor =
            new OrderBusinessConfiguration().orderProcessor();

    @Test
    void filtersInvalidAmounts() throws Exception {
        OrderResult result =
                processor.process(new OrderInput(42L, BigDecimal.ZERO, "VND"));
        assertThat(result).isNull();
    }

    @Test
    void mapsValidOrder() throws Exception {
        OrderResult result = processor.process(
                new OrderInput(43L, new BigDecimal("100.00"), "VND"));
        assertThat(result).isNotNull();
        assertThat(result.orderId()).isEqualTo(43L);
    }
}
```

This **illustrative unit test** calls the `OrderBusinessConfiguration` factory from section 7 directly with no broker required. Place DTOs, config classes, and tests in appropriate packages/source sets, add matching JUnit/AssertJ dependencies, and ensure tests exercise the exact processor bean injected into workers.

Writer tests should run against a test DB with real schema and transactions:

- Write one `Chunk<OrderResult>` successfully.
- Re-send **the exact same chunk** and assert invariants are not duplicated.
- Trigger an exception mid-chunk and verify full transaction rollback.
- Write two chunks concurrently touching overlapping and disjoint business keys to verify locking and unique constraints.
- Verify validation errors cause the worker to fail rather than silently dropping records.

Do not merely assert how many times `ItemWriter.write(...)` was invoked: that never proves target data integrity after crashes or retries.

## 17. Integration Tests Must Prove Both Request and Reply Directions

Compatibility tests must run a manager and at least one worker **through adapters matching production**, rather than calling worker Java methods directly and assuming messaging works.

### Mandatory Test Scenarios

| Test | How to Execute | Pass Criteria |
| --- | --- | --- |
| Happy path | Manager reads 250 items, chunk size 100 | Workers process three chunks; manager receives all responses and finishes cleanly |
| Filtering | Processor returns `null` for invalid items | Output contains only valid items; counts match business logic |
| Serialization | Items with Unicode, nulls, large decimals, versioned types | Request/reply round trip preserves all data and headers |
| Multi-worker | Two workers handle chunks of varying durations | Manager never confuses replies when completion order reverses |
| Writer exception | Worker throws during chunk write | Manager never records false success |
| Lost reply | Worker commits yet test drops/blocks reply | Replay creates zero duplicates; missing chunk is identifiable |
| Redelivery | Broker redelivers same request | Idempotent writer; bounded exceptions/retries |
| Worker crash | Kill worker between DB write and ACK | System recovers cleanly with zero silent loss |
| Manager crash | Kill manager with in-flight chunks | `JobRepository` and target data reconcile cleanly after restart |
| Mixed deployment | Two compatible versions running together | Converters/message contracts verified before rollout |

**Important:** Test assertions must verify both **business data accuracy** and the manager's **`BatchStatus`/exit code**. If the manager finishes `COMPLETED` while the target DB misses items, the test fails. If the DB has all rows yet the manager remains `STARTED` forever due to missing replies, the test also fails.

### Failure Space Between Commit and Reply

```mermaid
flowchart TD
    A["Worker receives ChunkRequest"] --> B["Processor / Writer"]
    B --> C{"Target write committed?"}
    C -->|"No"| D["Error/rollback and recovery"]
    C -->|"Yes"| E["Build/send ChunkResponse"]
    E --> F{"Manager receives valid reply?"}
    F -->|"Yes"| G["Aggregate results and continue"]
    F -->|"No"| H["Inspect broker, correlation, and idempotency"]
    H --> I["Redelivery or reconciliation procedure"]
    I --> B
```

This diagram shows states that must be tested; it does not mean the system should blindly replay immediately whenever a reply goes missing.

## 18. Monitoring Workers via Logs and Metrics

To confirm workers are running standard components properly, monitor all four layers:

| Layer | Metrics | Purpose |
| --- | --- | --- |
| Manager | Chunk requests sent, items read, replies received, in-flight/timeouts | Are responses missing or is the manager blocked? |
| Broker | Request queue depth/age, delivered/redelivered, reply queue depth, DLQ | Are messages flowing both ways on schedule? |
| Worker | Active consumers, P50/P95 chunk duration, processed/written/filtered, errors | Are workers processing chunks accurately? |
| Target DB/API | Commit latency, locks, pending connections, duplicate-key conflicts, throughput | Are writes durable and handling concurrency? |
| JobRepository | `JobExecution`/`StepExecution` statuses and counters | Is the manager aggregating lifecycle outcomes properly? |

A very common mistake is seeing an empty request queue and assuming workers are healthy while **the reply queue piles up** and the manager receives nothing. Monitor both directions and response correlation.

If worker CPU is low while the request queue grows, inspect consumer containers, message converters, broker permissions, and adapter bindings before adding workers. If worker CPU is high yet DB write rates stay low, look for bottlenecks in transactions, pools, or locks. If workers commit cleanly yet the manager stalls, investigate reply converters and correlation first.

Never put `jobExecutionId` or `chunkSequence` into every metric label if it explodes cardinality. Use structured logs/traces for granular IDs, aggregate metrics by worker type/job name, and strictly avoid logging payloads containing personal data.

## 19. Runbook When Suspecting Non-Standard Worker Behavior

**Step 1 — Verify topology.** Confirm the manager runs the remote chunking manager builder, workers build an `IntegrationFlow` via the remote chunking worker builder, and both request/reply paths use real adapters.

**Step 2 — Inspect a live request.** In an authorized environment, inspect payload type/schema, item count, chunk metadata, headers, and serializer. Never expose sensitive business data in logs.

**Step 3 — Inspect a live response.** Confirm the response matches the protocol expected by the manager, routes back to the right queue/channel, and correlates to the right request. Do not look only at broker ACKs.

**Step 4 — Inspect processor/writer.** Verify filtering semantics, input/output DTOs, write transactions, proper exception propagation, and absence of shared mutable state.

**Step 5 — Reconcile target data.** Using business keys in the chunk, check whether rows committed, whether duplicates exist, and whether values match the expected rule version.

**Step 6 — Inspect retry/redelivery.** Determine why messages return, whether old worker versions are still active, check error channels/DLQs, and inspect manager state. Replay only after verifying idempotency.

**Step 7 — Roll out verified fixes.** Run integration tests through a real or equivalent broker, verify rolling deployment and job restart, then restore full traffic.

**Do not:** manually edit `BATCH_JOB_EXECUTION.STATUS` to "unstick" jobs, purge DLQs without reconciliation, or skip reply handling just because "the DB already committed."

## 20. Practice Scenario: Workers Commit Successfully Yet Manager Never Finishes

A job reads 600,000 items and dispatches 6,000 chunks of 100 items each. Six worker JVMs consume requests concurrently. After 15 minutes:

- Worker logs report 6,000 requests processed with zero JDBC errors.
- Target DB holds 600,000 distinct business keys.
- The request queue is empty, yet 74 messages sit in the reply queue.
- The manager step remains `STARTED`; manager logs show only 5,926 replies received.
- One group of workers runs a newly deployed adapter version that changed header mapping.

**Questions:**

1. Will scaling from 6 to 12 workers help the manager finish faster?
2. Which signals suggest **processing/writing** is likely not the bottleneck?
3. Which protocol details must be verified between request and reply?
4. Should you immediately replay those 74 requests to "fill in" the missing responses?
5. After fixing the adapter, what must you verify before marking the job complete?

**Hints:**

- Adding workers cannot fix the **reply path** once requests are already consumed.
- 600,000 written business keys and an empty request queue indicate worker writes likely finished, though data correctness/errors still require reconciliation.
- Check `ChunkResponse`, correlation/headers, converters, reply routing, the manager's reply consumer, and exception logs.
- Never replay blindly; workers may already have committed all 74 chunks. Verify idempotency, broker state, and whether valid replies can still be ingested.
- After fixing, prove the manager ingests valid responses, metadata/`BatchStatus` transitions cleanly per workflow, and output has no duplicates or gaps; rehearse failure/restart in test before applying production procedures.

**Extension exercise:** Among the 74 replies, 10 messages fail deserialization due to a new DTO version. Propose a versioning/rolling-deployment strategy to prevent this recurrence when manager and workers run two versions concurrently during rollout.

## 21. Evaluation Checklist: "Worker Uses Standard Components"

- [ ] Worker uses `RemoteChunkingWorkerBuilder` or an officially compatible chunk processor/handler for the framework version.
- [ ] Inbound requests use the `ChunkRequest` protocol rather than arbitrary JSON events missing metadata.
- [ ] Business logic implements Spring Batch 5.x `ItemProcessor`/`ItemWriter` interfaces and contracts properly.
- [ ] Processor honors filtering (`null` return) and exception contracts without swallowing errors.
- [ ] Writer enforces transactions suited to target systems, business invariants, and idempotency.
- [ ] Standard replies route to the proper queue/channel with accurate request/step/chunk correlation.
- [ ] Serializers, trusted classes, DTO schemas, and version compatibility verified between manager and workers.
- [ ] Workers never spawn a `JobExecution` per chunk and never confuse remote partitioning semantics.
- [ ] Code does not rely on `@StepScope` or mutable singletons holding uninitialized state inside an integration flow.
- [ ] Consumer concurrency, DB connection pools, API quotas, and thread safety tested under realistic load.
- [ ] Retry/backoff/DLQ policies are coordinated cleanly without infinite loops or silent drops.
- [ ] Tested lost replies, duplicate requests, worker crashes, manager restarts, and mixed-version deployments.
- [ ] Metrics/logs cover requests, worker execution, replies, `JobRepository`, and target data.
- [ ] Confirmed manager completes successfully **only when** all required chunks are recorded properly and business data is reconciled.

## 22. References

- [Spring Batch Reference – Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): Remote Chunking section, manager–worker roles, and messaging's role.
- [Spring Batch Reference – Externalizing Batch Process Execution](https://docs.spring.io/spring-batch/reference/spring-batch-integration/externalizing-execution.html): designing and configuring remote chunking with Spring Integration.
- [Spring Batch 5.2 API – RemoteChunkingWorkerBuilder](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/chunk/RemoteChunkingWorkerBuilder.html): worker builder API.
- [Spring Batch 5.2 API – RemoteChunkingManagerStepBuilder](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/chunk/RemoteChunkingManagerStepBuilder.html): manager builder API.
- [Spring Batch 5.2 API – Integration Chunk Package](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/chunk/package-summary.html): `ChunkRequest`, `ChunkResponse`, and related types.
- [Spring Batch Reference – Item Processing](https://docs.spring.io/spring-batch/reference/processor.html): `ItemProcessor` contract and filtering.
- [Spring Batch Reference – ItemWriter](https://docs.spring.io/spring-batch/reference/readers-and-writers/item-writer.html): writers and chunk-based semantics.
- [Spring Integration Reference](https://docs.spring.io/spring-integration/reference/): message channels, inbound/outbound adapters, header mapping, and messaging errors.
- [Spring Batch Reference – JobRepository](https://docs.spring.io/spring-batch/reference/job/configuring-repository.html): metadata and recovery state.

> **Key takeaway:** A "standard" remote chunking worker does more than process records: it ingests `ChunkRequest`, runs `ItemProcessor`/`ItemWriter` through Spring Batch's chunk mechanics, and emits contract-compliant `ChunkResponse` messages so the manager can aggregate state. Standard builders eliminate protocol mistakes; transactions, thread safety, idempotency, error handling, and broker configuration remain application design responsibilities. Only after verifying both request/reply flows and target data across failure and restart tests is the architecture ready to scale safely.
