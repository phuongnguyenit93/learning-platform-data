# Workers Receiving Chunks via Middleware

In Spring Batch **remote chunking**, the **manager** is responsible for reading source data, splitting it into **chunks**, and sending them across an intermediary system (middleware/message broker). **Workers** in other JVMs or machines receive chunk messages, execute the `ItemProcessor` and `ItemWriter`, and then send **result replies** back to the manager. This model differs from remote partitioning: one distributes **already-read chunks**, while the other distributes **data ranges** for workers to read themselves.

This lesson belongs to the **Worker Design** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The module focuses on scaling Spring Batch for large data workloads using multi-threaded steps, parallel steps, partitioning, and distributed models—while measuring bottlenecks, ensuring thread safety, handling retry/restart, operating jobs, and choosing architectures based on real resources. The topic **“Workers Receiving Chunks via Middleware”** dives deep into message contracts, how workers receive and process chunks, transaction boundaries, completion acknowledgements, duplicate-processing prevention, error handling, and operating multiple workers.

**Central thesis:** receiving a message **does not mean** the write succeeded; sending a reply **does not mean** the manager received it; a broker ACK **does not mean** business data was committed. To run reliably, you must distinguish these milestones and protect outcomes when messages may be redelivered.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the roles of **manager, middleware, worker, request channel, and reply channel** in remote chunking.
2. Distinguish remote chunking from **multi-threaded steps**, **local partitioning**, and **remote partitioning**.
3. Design chunk payloads with clear identity, schema versioning, and serializer/transport compatibility.
4. Build workers that are **stateless or have controlled state**, process chunks within proper transactions, and send replies after successful processing.
5. Explain retry, redelivery, ACK, timeout, correlation, and why end-to-end exactly-once cannot be assumed.
6. Apply **business keys, unique constraints, idempotency**, and transient/permanent error classification strategies.
7. Configure a Spring Batch Integration 5.x skeleton, wire request/reply channels to a broker, and bound concurrency.
8. Test killed workers, DB errors, duplicate messages, lost replies, poison messages, and restarts of the same JobInstance.
9. Measure throughput, latency, and backlog to select chunk size, consumer count, DB pool capacity, and the right architecture.

**Running scenario:** the system reads roughly three million transactions from a pinned source dataset. The manager reads sequentially fast enough, but calculations and output writes are slow. The team wants to offload processing/writing to four workers using a broker that supports durable messages. Every transaction has a stable `batchKey` and `transactionId`, and results must not be duplicated even if a worker commits and its reply is lost.

## 2. Architecture of a Chunk Flowing Through Middleware

~~~mermaid
sequenceDiagram
    participant R as Reader at Manager
    participant M as Manager Step
    participant Q as Request Queue
    participant W as Worker
    participant D as Business DB
    participant P as Reply Queue
    R->>M: Read chunk items
    M->>Q: ChunkRequest (items, sequence/correlation)
    Q->>W: Deliver request message
    W->>W: ItemProcessor
    W->>D: ItemWriter inside transaction
    D-->>W: Commit or rollback
    W->>P: ChunkResponse (success/failure)
    P->>M: Reply matching chunk
    M->>M: Aggregate StepExecution status
~~~

This diagram illustrates the **logical data path**. The exact ordering of broker ACKs, confirms, commit timing, error replies, serialization, and redelivery depends on the chosen adapter, broker, and transaction configuration. Do not infer that these arrows fall inside a single ACID transaction.

**Components:**

| Component | Primary Responsibility | Critical Boundary |
| --- | --- | --- |
| Manager step | Read from `ItemReader`, build chunks, send requests, collect replies, manage step status | Usually owns reader state and JobRepository |
| Request middleware | Transport and buffer/store chunk messages to workers | Durability, ACK, redelivery, ordering, message TTL |
| Worker | Receive chunk, `ItemProcessor`, `ItemWriter`, handle errors, reply | Must not assume it owns its own reader or StepExecution |
| Business DB/API | Persist processing results | Business-level transactions and idempotency |
| Reply middleware | Transport results back to manager | Replies can be delayed, duplicated, or lost |
| JobRepository | Store JobExecution/StepExecution metadata and checkpoints | Does not replace business-level deduplication |

**A remote-chunk worker is not necessarily a separate partitioned StepExecution.** In typical remote chunking, the manager owns the reading step, while workers process `ChunkRequest`s through an integration flow. Therefore, do not automatically apply the “each worker has its own `StepExecution`” assumption from **remote partitioning**.

## 3. Comparing Models to Avoid Choosing the Wrong One

| Model | Who reads the data? | Unit of distribution | Best suited for | Common bottlenecks |
| --- | --- | --- | --- | --- |
| Multi-threaded step | Same step, via shared or synchronized reader | Chunks across threads in one JVM | Single-machine runs where reader/writer support concurrency | Reader state, thread safety, DB |
| Local partitioning | Each worker step has its own reader | Partitions by ID/file/tenant | Source can be split into stable ranges | Range skew, JobRepository, DB |
| Remote partitioning | **Workers** read their assigned ranges | Partition `ExecutionContext` | Need to distribute reading, processing, and writing costs | Input/metadata distribution, worker failure |
| **Remote chunking** | **Manager** reads and dispatches items | **Chunks containing pre-read items** | Centralized reading is fast enough; processing/writing needs multiple machines | Manager reader, network/broker, payload, reply latency |

If the reader itself is very slow and cannot saturate or scale on one machine, remote chunking **will not solve** the bottleneck because the manager still reads all data. When the reader can be split by primary key, file, or tenant so multiple workers read independently, remote partitioning is usually worth considering.

Conversely, when the source is hard to split yet the reader is fast, and you need more CPU for processors or distributed writers, remote chunking can be a sound choice.

## 4. Chunk Contract: Clear Identity and Work Scope

Spring Batch Integration provides message types and infrastructure for remote chunking, where **`ChunkRequest`** represents a request to process a batch of items and **`ChunkResponse`** carries the reply. When using the framework's builders/flows, **do not arbitrarily swap the payload for custom JSON** unless both ends implement a compatible protocol and serializer.

At the design level, a chunk should carry these attributes:

- **Item list** or references to durably stored payloads, within message size limits.
- **Work identification**: corresponding job/step, logical chunk identifier, sequence, or correlation required by the framework.
- **Schema version** and business rule version if both sides can deploy independently.
- **Immutable data identifiers**: `batchKey`, `transactionId`, `sourceSnapshotId` inside items or validated metadata.
- **Reply routing info**: reply channel/queue address and correlation so the manager matches the right outcome.

An **illustrative business JSON shape** (**not the official Spring Batch wire format**):

~~~json
{
  "schemaVersion": 1,
  "batchKey": "settlement-2026-11-26",
  "logicalChunkKey": "step-A/chunk-000042",
  "items": [
    {
      "transactionId": "tx-1001",
      "grossAmount": "100.00"
    },
    {
      "transactionId": "tx-1002",
      "grossAmount": "250.75"
    }
  ],
  "replyCorrelation": "corr-42"
}
~~~

This is solely a conceptual payload to discuss data contracts. **Spring Batch Integration builders generate and expect their own protocol metadata**; production code must use a format compatible between manager and workers. Never send only a `transactionId` string if the worker cannot fetch the exact item snapshot at processing time.

### Critical Identification Rules

1. **Chunk ID** tracks and correlates a work unit. It may vary across send attempts or restarts depending on framework and design.
2. **Broker Message ID** can change when the same work is republished; never use a broker message ID as a unique business key.
3. **Business record ID** must remain stable across retries/redeliveries, such as `(batchKey, transactionId)`.
4. If one record produces multiple outputs, the deduplication key must include the **output type** or **operation ID**, not just `transactionId`.
5. Payloads with sensitive data require authentication/authorization between workers and broker, encryption in transit/at rest if policy requires, and PII suppression in logs.

## 5. Lifecycle of a Chunk and Easily Confused Moments

~~~text
1. Manager reads items from source
2. Manager sends ChunkRequest
3. Broker confirms publish receipt (if publisher confirms are enabled)
4. Worker receives delivery
5. Worker processes and writes results
6. DB commit succeeds
7. Worker sends ChunkResponse
8. Broker receives ACK for the request delivery
9. Manager receives and correlates reply
10. Manager updates status/checkpoints per Spring Batch mechanics
~~~

This list outlines **logical milestones to examine**, not an atomic order or exact guarantee across every adapter. Some steps can swap order depending on listener, transaction, acknowledgment, or reply adapter configurations. What matters is that **there is no default distributed transaction spanning the database, request broker, reply broker, and JobRepository**.

Failure examples:

- Worker **commits the DB** at step 6 but crashes before the broker receives the ACK or before the reply arrives: the same chunk may be redelivered.
- Broker receives the ACK **before** DB commit and then the worker dies: if configured that way, the request may be lost without results. Always inspect actual listener acknowledgment and transaction behavior.
- Manager **sends a request** and crashes before receiving the reply: whether the worker committed is unknown to the manager; restart may require replay/reconciliation.
- Reply reaches manager **twice**: correlation is required so one chunk's contribution is not counted as two independent results.

**Conclusion:** aim for *at-least-once processing* paired with **idempotent business effects**, or an explicit transactional contract if your infrastructure supports and proves it. Never claim end-to-end exactly-once solely from enabling durable queues.

## 6. Designing Workers to Receive and Process Chunks

In a well-designed worker, the business pipeline should follow these stages:

~~~mermaid
flowchart TD
    Q["Inbound request channel"] --> V["Validate protocol/version"]
    V --> A{"Valid chunk?"}
    A -- "No" --> F["Failure reply / DLQ per policy"]
    A -- "Yes" --> P["ItemProcessor per item"]
    P --> W["ItemWriter writes one chunk"]
    W --> T{"DB transaction succeeded?"}
    T -- "No" --> R["Rollback / classify error"]
    T -- "Yes" --> S["Success and reply"]
    R --> F
~~~

**Preferred simple design principles:**

- Workers **do not query additional external data** outside the received chunk, unless the protocol explicitly passes snapshot references.
- Processors are **stateless and deterministic**: identical inputs, snapshots, and rules yield identical outputs.
- Writers use transactions, business keys, and replay-safe write mechanics.
- Never keep `currentChunk`, `currentTenant`, or `currentJobExecutionId` in mutable singleton fields; multiple consumers may share the bean.
- Never send emails, charge money, or publish non-idempotent events directly inside the processor.
- Never report success before confirming the required business operations succeeded per contract.
- Never manually ACK/NACK messages arbitrarily when the framework or integration adapter manages acknowledgments; keep configuration consistent.

### Stateless Processor Example

~~~java
record SaleTask(
        String batchKey,
        String transactionId,
        BigDecimal grossAmount) {}

record SaleResult(
        String batchKey,
        String transactionId,
        BigDecimal netAmount) {}

@Bean
ItemProcessor<SaleTask, SaleResult> saleProcessor() {
    return item -> {
        if (item.batchKey() == null || item.batchKey().isBlank()
                || item.transactionId() == null
                || item.transactionId().isBlank()
                || item.grossAmount() == null
                || item.grossAmount().signum() < 0) {
            throw new IllegalArgumentException("Invalid sale task");
        }

        BigDecimal net = item.grossAmount()
                .setScale(2, RoundingMode.HALF_UP);

        return new SaleResult(
                item.batchKey(),
                item.transactionId(),
                net);
    };
}
~~~

`record` types and `BigDecimal` are used here as immutable data. However, if a processor calls a service with an unsynchronized mutable cache or reads live time-varying exchange rates, redelivering the same item can still produce a different output. Pin rule versions and reference data by `batchKey`/snapshot.

## 7. Idempotent Writers to Survive Redelivery

In PostgreSQL, a composite key `(batch_key, transaction_id)` ensures each transaction in a batch produces at most one result row:

~~~sql
CREATE TABLE normalized_sale (
    batch_key       VARCHAR(100) NOT NULL,
    transaction_id  VARCHAR(100) NOT NULL,
    net_amount      NUMERIC(18, 2) NOT NULL,
    processed_at    TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (batch_key, transaction_id)
);
~~~

Sample writer keyed by item business key:

~~~java
@Bean
JdbcBatchItemWriter<SaleResult> saleWriter(DataSource dataSource) {
    return new JdbcBatchItemWriterBuilder<SaleResult>()
            .dataSource(dataSource)
            .sql("""
                    INSERT INTO normalized_sale(
                        batch_key, transaction_id, net_amount)
                    VALUES (:batchKey, :transactionId, :netAmount)
                    ON CONFLICT (batch_key, transaction_id)
                    DO UPDATE SET net_amount = EXCLUDED.net_amount
                    """)
            .itemSqlParameterSourceProvider(item ->
                    new MapSqlParameterSource()
                            .addValue("batchKey", item.batchKey())
                            .addValue("transactionId", item.transactionId())
                            .addValue("netAmount", item.netAmount()))
            .build();
}
~~~

With identical `batchKey`, `transactionId`, and `netAmount`, re-running creates no extra rows. However, **UPSERT does not guarantee identical outcomes if inputs change**: a replay could overwrite with a different amount. In such cases, store `input_hash` or `rule_version` in the table and **reject conflicts with mismatched values** instead of overwriting blindly.

### When the Writer Calls an External System

Suppose the worker must issue a payment capture command:

~~~text
Transaction ID = tx-1001
Operation       = capture-payment
Idempotency key = settlement-2026-11-26/tx-1001/capture-payment
~~~

The receiving system must **natively support idempotency keys** or maintain a deduplication table so the same operation is never applied twice. If you need both a DB write and an event emission, consider the **transactional outbox** pattern: write business data and the outbox row in the same DB transaction, then have an independent publisher emit events alongside consumer-side deduplication.

**Never substitute `ChunkRequest.sequence` uniqueness for record-level idempotency**: chunks may be regenerated with different boundaries after a restart or deployment, and a single business record may appear across multiple attempts.

## 8. Transaction Boundaries: Worker and Manager Are Independent Sides

On the worker side, `ItemWriter` can write under a transaction governed by Spring Batch Integration infrastructure and the configured transaction manager. On the manager side, reading the source, sending requests, receiving replies, and updating status involve separate transactions and checkpoint points.

~~~text
Manager JVM                         Worker JVM
---------------------------------   ---------------------------------
Reader / JobRepository              Receive ChunkRequest
Send request -> broker               Processor / Writer
Wait/correlate reply                  DB transaction COMMIT/ROLLBACK
Update StepExecution                 Reply -> broker

Never assume a single ACID transaction spans both JVMs.
~~~

**Important distinctions around ACK:**

- **Publisher confirm**: the broker accepted the publish per broker contract; does not prove a worker processed it.
- **Consumer ACK**: the broker knows the delivery was handled per listener policy; not enough by itself to prove both DB commit and reply succeeded without a coordinated protocol.
- **ChunkResponse success**: the worker reports that chunk processing succeeded; the manager still must receive it and update metadata.
- **DB commit**: business results are persisted within that transaction scope; does not guarantee the reply or ACK reached its destination.

In production configurations, specify exactly **who controls the DB transaction, when ACKs occur, whether publisher confirms/replies are durable, and how timeouts are handled**. Testing failure points directly is far more reliable than inferring behavior from broker property names.

### Should You Wrap Everything in XA/2PC?

Distributed transactions may be considered in certain environments, but they typically add complexity, latency, lock risk, and specialized resource requirements. Many systems favor **at-least-once delivery + idempotent writers + outbox/dedup** over trying to span a single transaction across broker and DB. Choose based on correctness requirements, broker/DB capabilities, and operational cost—not as a Spring Batch default.

## 9. Spring Batch Integration 5.x Skeleton for Manager and Worker

Spring Batch Integration provides builders to assemble a **remote chunking manager step** and a **worker integration flow**. The code below is an **illustrative configuration skeleton** for Spring Batch 5.x/Spring Integration; add Spring Batch Integration dependencies, broker adapters, infrastructure beans, imports, and verify exact API signatures against your project version before compiling.

### 9.1. Manager Sends Chunks and Receives Replies

~~~java
@Bean
MessageChannel managerRequests() {
    return new DirectChannel();
}

@Bean
MessageChannel managerReplies() {
    return new DirectChannel();
}

@Bean
Step remoteChunkManagerStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<SaleTask> saleReader,
        @Qualifier("managerRequests") MessageChannel requests,
        @Qualifier("managerReplies") MessageChannel replies) {

    return new RemoteChunkingManagerStepBuilder<SaleTask, SaleResult>(
                    "remoteChunkManagerStep", jobRepository)
            .chunk(200, transactionManager)
            .reader(saleReader)
            .outputChannel(requests)
            .inputChannel(replies)
            .build();
}
~~~

`managerRequests` and `managerReplies` are strictly **internal channels inside the manager application**. Both channels must be bridged by Spring Integration flows to the broker's **request queue** and from its **reply queue**. They **do not create remote networking on their own**.

### 9.2. Worker Receives and Processes ChunkRequest

~~~java
@Bean
MessageChannel workerRequests() {
    return new DirectChannel();
}

@Bean
MessageChannel workerReplies() {
    return new DirectChannel();
}

@Bean
IntegrationFlow remoteChunkWorkerFlow(
        @Qualifier("workerRequests") MessageChannel requests,
        @Qualifier("workerReplies") MessageChannel replies,
        ItemProcessor<SaleTask, SaleResult> saleProcessor,
        ItemWriter<SaleResult> saleWriter) {

    return new RemoteChunkingWorkerBuilder<SaleTask, SaleResult>()
            .itemProcessor(saleProcessor)
            .itemWriter(saleWriter)
            .inputChannel(requests)
            .outputChannel(replies)
            .build();
}
~~~

Here the worker **has no ItemReader**: it receives `ChunkRequest`s carrying `SaleTask`s already read by the manager. One deployment can run multiple consumers scaled to processing capacity and resources. If the worker integration flow is configured for concurrent execution, shared processors, writers, and services must be audited for thread safety. Do not assume `@StepScope` on the worker provides full `StepExecution` context as it does in a partitioned worker step.

**Note on builder generics:** exact signatures of `RemoteChunkingManagerStepBuilder` and `RemoteChunkingWorkerBuilder` can differ across Spring Batch Integration branches, especially between Spring Batch 4 and 5. The snippet above illustrates the manager/worker relationship; when implementing, verify exact artifacts and APIs locked in your project. Never deploy incompatible serialization versions on the two sides without compatibility tests.

### 9.3. Bridging Requests and Replies via Middleware

~~~text
MANAGER APP
  managerRequests
      -> Spring Integration outbound adapter
      -> broker exchange/topic/request queue

WORKER APP
  broker request queue
      -> Spring Integration inbound adapter
      -> workerRequests
      -> RemoteChunkingWorkerBuilder flow
      -> workerReplies
      -> Spring Integration outbound adapter
      -> broker reply queue

MANAGER APP
  broker reply queue
      -> Spring Integration inbound adapter
      -> managerReplies
      -> RemoteChunkingManagerStepBuilder
~~~

With RabbitMQ/AMQP, JMS, or other middleware, adapters and acknowledgment/transaction configurations differ. Connectors must **preserve payloads, correlation headers, and serialization formats** per the Spring Batch Integration protocol. Mismatched message converters on the two sides can cause requests to arrive un-deserializable at workers or replies to fail correlation.

### 9.4. Infrastructure Assumptions

| Assumption | What Must Be Verified |
| --- | --- |
| Manager and workers use compatible serializers/schemas | Test end-to-end request and reply after deployment |
| Broker has correct queues/exchanges/routing keys | No misrouting to other workers or jobs |
| Replies return to the waiting manager | Accurate correlation and reply addressing |
| Requests/replies require durability | Persistent messages + durable topology where supported; crash test |
| Workers have DB permissions | Least-privilege credentials, tenant/snapshot routing if needed |
| Workers can scale horizontally | Multiple consumers share the queue within concurrency limits |
| Manager stays alive to aggregate | Clear timeouts, monitoring, and restart policy |

**In real deployments, separate manager and worker configurations** into distinct applications/roles; avoid loading the source reader and job manager into every worker unnecessarily.

## 10. Worker Adapter Mechanics: Ordering, Prefetch, and Concurrency

Middleware typically allows competing consumers on the same request queue. The same queue can deliver chunk A to worker 1 and chunk B to worker 2, with chunk B finishing and committing faster than chunk A.

~~~text
Manager sends chunks 1, 2, 3
Worker A receives chunk 1 -> takes 9 seconds
Worker B receives chunk 2 -> takes 2 seconds -> replies first
Worker C receives chunk 3 -> takes 4 seconds -> replies next
Worker A replies last
~~~

**Never design business logic assuming reply order or commit order matches chunk order.** The manager must match replies via correlation/protocol metadata. If global ordering is required by the output, pick a different architecture: business keys, key-based partitioning, an ordered sink, or a downstream sort/merge step.

Common tuning knobs:

- **Consumer concurrency** on the inbound adapter/listener: how many chunks a worker can process simultaneously.
- **Broker prefetch**: how many un-ACKed deliveries can sit on the consumer side; too high lets one worker hoard requests it cannot process quickly.
- **Manager chunk size**: number of items per request.
- **Broker message size/TTL**: payload and lifetime limits; oversized payloads cause rejections or heap pressure.
- **Outbound publish/reply throughput**: can become a bottleneck even when processors are fast.
- **DB connection pool**: concurrent transactions must fit database capacity.

Do not equate `prefetch=50` with “50 chunks writing to the DB simultaneously.” Prefetch bounds **outstanding deliveries** at the consumer, whereas actual concurrent processing depends on listener threads/concurrency and implementation.

## 11. Backpressure: Do Not Flood the Broker from the Manager

Remote chunking has a **centralized chunk producer**. If the manager reads and publishes faster than combined worker throughput, the request backlog grows:

~~~text
Manager: 300 chunks/minute
Total workers: 180 chunks/minute
Backlog grows by ~120 chunks/minute (without throttling).
~~~

Large queues can absorb short bursts, but cannot cure **sustained overload**. Consequences include rising latency, growing broker disk usage, message expiration, retry storms, and unpredictable job runtimes.

Remedies:

1. **Measure** publish-to-worker-start latency, worker processing duration, and reply latency—not just queue depth.
2. **Cap in-flight chunks** awaiting replies at the manager using Spring Batch Integration/transport controls or a verified throttle; do not assume partitioning's `gridSize` limits remote-chunk backlog.
3. **Add workers when real resources allow**, rather than merely enlarging queues.
4. **Tune chunk size**: overly small chunks multiply messages, ACKs, and transactions; overly large chunks inflate payloads, rollback costs, and per-request duration.
5. **Cap prefetch/concurrency** so workers do not pull more requests than DB/API capacity can sustain.
6. **Alert** on backlog, message age, redeliveries, reply timeouts, and DLQ growth.

Note: some Spring Batch Integration remote chunking manager versions/designs enforce **outstanding request limits** or reply-wait throttling. Verify actual limits and behavior via metrics rather than assuming the manager always reads unboundedly or always auto-throttles.

## 12. Retry, Redelivery, and Poison Messages

Worker errors must be classified before deciding whether to retry:

| Error Type | Examples | Handling Strategy |
| --- | --- | --- |
| **Transient** | Brief DB connection timeout, temporary broker hiccup | Bounded retry with backoff/jitter; track attempt count |
| **Permanent data** | Missing key, invalid schema payload, forbidden negative amount | Error reply or DLQ/quarantine per job contract; never retry indefinitely |
| **Permanent config** | Missing DB privileges, worker serializer mismatch with manager | Halt processing, fix config/deployment; never swallow errors |
| **Ambiguous outcome** | DB committed but reply/ACK lost | Redelivery may occur; rely on idempotency and reconciliation |
| **Overload** | DB pool exhausted, API 429 | Backoff, cap consumer concurrency; prevent retry storms |

### One Chunk Holds Many Items—What If One Item Fails?

If a worker writes a chunk inside a single transaction and one item throws an exception, the system may roll back the transaction's writes; fault-tolerance policies may retry or skip depending on configuration and integration flow mechanics. **Never assume a failing item will automatically be skipped in a remote worker** just because the manager step configures skip rules for local chunks.

Your policy must clearly define:

- Can **individual items be skipped**, or must the entire chunk fail?
- Does retry happen inside the worker, via broker redelivery, or at the manager? Layered retries can **multiply attempt counts** unexpectedly if stacked.
- After exhausting retries, does the worker send a failure reply or does the broker route the message to a **dead-letter queue (DLQ)**?
- Will the manager know the job is **incomplete** if a message moves to the DLQ without sending a reply?
- Who fixes poison messages, and how are they replayed without duplicating prior results?

**Never use a DLQ as a silent trash bin.** A chunk diverted to a DLQ while the manager awaits its reply needs monitoring, timeouts, and explicit failure reporting. Never ACK a poison message and return success unless business policy explicitly authorizes dropping that data.

### Risk of Retry Storms

With 10 workers, each immediately retrying a DB error 100 times adds load that keeps the DB from recovering. Use **bounded retries, exponential backoff with jitter**, worker caps, and circuit breakers where appropriate. Sum retries across Spring Retry, listener containers, and broker TTL/DLQ—never inspect just a single setting.

## 13. Four Critical Failure-Injection Scenarios

### Scenario A — Worker Dies Before Writing

~~~text
Manager -> request chunk#42
Broker -> Worker A
Worker A dies before DB commit
Broker may redeliver according to ACK/transaction config
Worker B picks it up
Worker B writes and replies
~~~

If the broker/adapter uses durable delivery and well-timed ACKs, the chunk can be redelivered. However, **you must test the real configuration**: premature auto-ACK or non-durable messages can lose the chunk silently.

### Scenario B — Worker Commits, Then Reply Is Lost

~~~text
Worker A: DB COMMIT succeeds
Worker A: crashes or reply fails to reach manager
Manager: timeout/unknown outcome
Chunk is replayed or redelivered
Worker B: encounters the same (batchKey, transactionId)
Idempotent writer -> does not write extra invalid effects
~~~

This is why **you cannot trust reply status alone**. If a writer runs `balance = balance + amount`, replay could double-credit funds; you need operation keys and transaction deduplication.

### Scenario C — Manager Dies While Chunks Are In Flight

Some workers may have committed; some messages remain queued in the broker; some replies have not arrived or arrived before the manager updated metadata. After the manager restarts, **restart the same JobInstance against a stable data source**, reconcile states, and rely on idempotency during replay. Never purge the request queue “to clean up,” as doing so can discard work not yet recorded by StepExecution.

### Scenario D — Reply Duplicated or Routed to Wrong Job

If two jobs share a reply queue, stripped correlation headers in an adapter can prevent the manager from matching replies to requests. Preserve framework correlation/sequence headers, isolate routing per contract, and never fabricate a synthetic reply containing only `status=SUCCESS` without correlation metadata.

| Failure Point | Possible DB State | Possible Broker State | Primary Safeguard |
| --- | --- | --- | --- |
| Before DB write | Uncommitted | Request may still be redelivered | Durable delivery + retry |
| Mid-transaction | Rolled back or unknown on disconnect | Delivery awaiting ACK | Transaction + idempotency |
| After commit, before ACK | **Results persisted** | May redeliver | Unique business key/dedup |
| After ACK, before reply | Results persisted, manager unaware | Request may not return | Reply reliability + timeout/reconciliation |
| After reply publish, before manager receive | Results persisted | Reply may be delayed/lost/duplicated | Correlation + durable replies if needed |
| Manager restart | Mixed outcome states | In-flight/queued requests | JobRepository + snapshot + replay safety |

## 14. Restart: Protecting Reader, Chunks, and Business Effects

In remote chunking, **the manager typically owns the reader and StepExecution metadata**. When restarting a failed JobInstance:

1. Keep **identifying JobParameters** and the pinned input snapshot unchanged.
2. Ensure the reader has checkpoints consistent with immutable source data; never manually edit read offsets to “skip past” chunks with unknown outcomes.
3. Check request/reply queues for leftover messages from prior runs; establish a policy for **stale messages** and JobExecution correlation.
4. Confirm old workers have stopped or are fenced against concurrent conflicting writes.
5. Protect outputs with **business-key idempotency** even if the framework replays an item inside a newly formed chunk.
6. Reconcile outputs against the source snapshot before downstream consumers proceed.

**A `COMPLETED` StepExecution or a lone broker ACK does not prove all external side effects are accurate.** JobRepository reflects the batch contract; target databases and external services require independent verification.

### Operational Decision Matrix

| Situation | Recommended Action |
| --- | --- |
| Worker reports permanent data error | Identify record and chunk; fail job or quarantine cleanly; never retry endlessly |
| Worker temporarily disconnected | Allow bounded retry/redelivery; monitor backlog and timeouts |
| Manager times out but DB has output | Verify business keys/idempotency before replaying |
| Stale messages from a prior JobExecution exist | Filter via correlation/protocol; never apply blindly to a new job |
| Broker delivers duplicate requests | Deduplicate business effects; log attempt and chunk identity |
| Job finished but DLQ still holds messages for that job | Investigate correlation and reconcile; never assume those items were validly skipped |

## 15. Thread Safety When One Worker Processes Multiple Chunks

A single worker process may run multiple consumer threads; the same `ItemProcessor`, `ItemWriter`, cache, or HTTP client bean gets invoked concurrently. Distinguish between:

- **Intra-JVM thread safety:** mutable fields in processors, `ArrayList`, formatters, maps/caches, `ThreadLocal`.
- **Cross-worker correctness:** two separate JVM processes receiving the same item; Java `synchronized` inside one JVM **does not protect** data in the other process.
- **Database correctness:** unique constraints, transaction isolation, conditional updates, deadlock retries, and idempotency.
- **Tenant isolation:** if payloads carry `tenantId`, workers must validate permissions/routing and writers must include tenant in keys. Never store `currentTenant` in a singleton field.

Incorrect example:

~~~java
@Component
class UnsafeWorkerProcessor implements ItemProcessor<SaleTask, SaleResult> {
    private long processed = 0;  // Shared mutable counter

    @Override
    public SaleResult process(SaleTask item) {
        processed++;
        return new SaleResult(
                item.batchKey(), item.transactionId(),
                item.grossAmount().add(BigDecimal.valueOf(processed)));
    }
}
~~~

`processed++` is both non-thread-safe and makes outputs **depend on chunk delivery order**, breaking determinism across restarts. Switching to `AtomicLong` fixes only the counter race—it **does not** fix business correctness, retries, or multiple worker JVMs.

Prefer pure per-item processors and immutable configuration. If you need telemetry, use thread-safe metrics; **never equate processor invocation counts with committed record counts**, since rollbacks and retries invoke the processor again.

## 16. Managing Payloads, Serialization, and Versioning

A single request containing 1,000 items with many fields or nested JSON can exceed broker message limits or spend more time serializing and transferring over the network than executing business logic.

| Concern | Decision Needed | Risk if Ignored |
| --- | --- | --- |
| Chunk size | Number of items per request | Too large inflates payloads/rollbacks; too small increases message overhead |
| Message size | Broker and converter byte limits | Publish rejections, memory spikes |
| Serializer | JSON/Java serialization/Avro/Protobuf per framework support | Deserialization failures, RCE risk with untrusted Java deserialization |
| Schema version | Independent manager/worker deployments | Old workers fail to parse new fields |
| Correlation headers | Preserved across outbound/inbound adapters | Unmatched replies, manager timeouts |
| Sensitive data | Encryption/masking per policy and log redaction | PII exposed in broker snapshots, DLQs, or logs |
| Retention / TTL | Message lifetime | Premature expiration or stale requests executing too late |

If using **Java native serialization**, strictly control allowed classes and trust boundaries. Never deserialize objects from untrusted sources into arbitrary JVMs. Prefer explicit-schema/allowlisted serializers and test compatibility. **Never change DTOs, `serialVersionUID`, or mapper configurations between manager and workers without testing actual round-trip serialization.**

### Should You Send References Instead of Full Items?

If item payloads are huge, you can send a `snapshotId` plus a list of record IDs or immutable object references. However, once workers fetch payloads themselves, the model introduces **worker-side read I/O**; you must evaluate access permissions, snapshot consistency, and the boundary with remote partitioning. Never merely relocate storage while ignoring missing-source or version-mismatch hazards during replay.

## 17. End-to-End Observability and Tracing

Logs and metrics across manager, workers, and broker must connect a chunk from dispatch through completion:

- `jobName`, `jobInstanceId`/`jobExecutionId`, and `stepExecutionId` if provided by the protocol and safe to log.
- `chunkSequence` or logical correlation key, request ID, and delivery attempt count.
- `batchKey`, snapshot version, and **item count in the chunk**.
- Worker node/instance, start/end timestamps, processing duration, and DB commit duration.
- Broker publish timestamp, request queue wait time, redelivery count, and reply round-trip time.
- Items written, retried/skipped/errored, and records deduplicated at the sink.

| Metric | Operational Question | Suggested Alert Threshold |
| --- | --- | --- |
| Requests published/s | How fast is the manager dispatching work? | Sudden drop while reader still has data |
| Consumer processing chunks/s | Are workers keeping up? | Sustained lag below publish rate |
| Request queue depth and oldest age | Is the backlog aging? | Age exceeds SLA, not just depth |
| In-flight chunks | How many requests lack resolved outcomes? | Stuck near admission limit |
| Reply success/error/timeout | Is the manager receiving replies? | Rising timeouts or missing replies |
| Redelivery and retry counts | Are loops or storms occurring? | Sudden spike |
| DLQ depth and message age | Are poison/unrecoverable messages waiting? | Any new DLQ message warrants investigation |
| DB active/waiting connections | Are workers exhausting the pool? | High wait counts and rising commit latency |
| Item result dedup/conflicts | Are duplicate business keys being written? | Conflicting values should fail loudly |
| CPU/heap/GC/serialization time | Are payloads or processing bottlenecking JVMs? | Rising GC pauses or memory growth |

Never attach per-record `transactionId` values as high-cardinality metric tags. Use aggregated metrics by job, worker, and error category; keep per-chunk details in logs/traces with appropriate retention and access controls.

## 18. Testing from Pure Workers to Real Middleware

Run a layered test suite with increasing realism:

### 18.1. Unit Testing Processor/Writer

- Identical inputs and rule versions must produce identical outputs.
- Invalid data throws classifiable exceptions rather than fabricating output.
- Writing the same `(batchKey, transactionId)` twice produces one valid result.
- If two writes share a key with conflicting values, the system **detects** it per policy.
- Concurrent workers writing the same key do not corrupt unique constraints or duplicate side effects.

Unit test example for monetary calculation:

~~~java
@Test
void processingIsDeterministicAcrossRetries() throws Exception {
    ItemProcessor<SaleTask, SaleResult> processor = saleProcessor();
    SaleTask task = new SaleTask(
            "batch-1", "tx-1001", new BigDecimal("123.456"));

    SaleResult first = processor.process(task);
    SaleResult replay = processor.process(task);

    assertEquals(new BigDecimal("123.46"), first.netAmount());
    assertEquals(first, replay);
}
~~~

### 18.2. Request/Reply Protocol Integration Testing

With manager, workers, and middleware running in a test environment:

1. Run a small job split into multiple chunks.
2. Verify requests reach the broker, workers process them, and replies **correlate accurately** to each chunk.
3. Run multiple consumers and deliberately slow down an earlier chunk to confirm the manager does not depend on reply order.
4. Verify `JobExecution`/`StepExecution` status along with all output keys and values.
5. Alter the DTO schema on the worker side only in a dedicated test; the system must surface incompatibility explicitly rather than succeeding silently.

**Testing with `DirectChannel` alone proves nothing about broker durability or redelivery.** Run integration tests against a **real broker or Testcontainers equivalent** using production publish/consume/reply adapters.

### 18.3. Using CountDownLatch to Inject Failures Precisely

Avoid `Thread.sleep` to guess crash timing. Place deterministic barriers in tests:

~~~java
final class WorkerFailureProbe {
    final CountDownLatch beforeWrite = new CountDownLatch(1);
    final CountDownLatch allowWrite = new CountDownLatch(1);
    final AtomicInteger received = new AtomicInteger();

    void pauseBeforeWrite() throws InterruptedException {
        received.incrementAndGet();
        beforeWrite.countDown();
        if (!allowWrite.await(30, TimeUnit.SECONDS)) {
            throw new IllegalStateException("Test timed out");
        }
    }
}
~~~

The test runner waits on `beforeWrite`, closes the consumer/session or triggers a controlled fault, and releases `allowWrite` inside a `finally` block so the test never hangs. Verify that the broker redelivers per config, the writer produces no duplicates, and the manager never marks the step `COMPLETED` until all replies arrive.

Note: **killing a real process** behaves differently from throwing an exception in a callback. Also test terminating worker JVMs/containers in staging to verify ACKs, transactions, and redelivery at real boundaries.

### 18.4. Failure Integration Test Matrix

| Injection | Expected Outcome to Verify |
| --- | --- |
| Worker crash before DB commit | Transaction leaves no partial outputs; request replays under durable delivery contract |
| Worker crash after DB commit, before ACK/reply | Redelivery/replay does not duplicate business effects |
| Manager restart with requests still in flight | No lost records and no double-counted contributions |
| Broker outage during publish | Job fails/waits/retries per clear policy; never drops chunks silently |
| Lost or duplicated replies | Accurate correlation; manager timeout/reconciliation kicks in when needed |
| Poison item inside a chunk | Bounded retries, DLQ/failure policy, and job never reports false success |
| Two consumers receive same operation via replay | Unique business key/dedup protects across both JVMs |
| High queue backlog | Backpressure/alerts engage without causing OOM |
| Manager/worker schema mismatch | Clear serialization failure; rolling upgrade path verified |

## 19. Performance: Tuning Chunk Size and Worker Concurrency

Remote chunking adds overhead for **request serialization, broker transport, worker deserialization, reply delivery, and correlation**. Adding workers will not push total throughput past the manager reader or broker bottleneck.

A qualitative upper-bound estimate:

~~~text
System throughput <= min(
    manager read rate,
    broker publish/consume rate,
    combined worker processing/writing capacity,
    business DB/downstream capacity
)
~~~

| Experiment | Chunk size | Worker concurrency | What to Measure |
| --- | ---: | ---: | --- |
| A | 100 | 1 | Read, CPU, round-trip, and DB baseline |
| B | 100 | 4 | Does throughput scale or does broker bottleneck? |
| C | 500 | 4 | Fewer messages, larger payloads/rollbacks |
| D | 1,000 | 4 | Do payloads exceed broker/frame/memory limits? |
| E | 500 | 8 | Can DB pool and writer sustain more workers? |
| F | 500 | 4, low prefetch | Work distribution balance and reply latency |

**Example:** if the processor is CPU-heavy while manager reading is fast and the network is healthy, scaling from 1 to 4 workers yields noticeable gains. If the manager reads at most 5,000 items/sec, scaling to 20 workers still cannot exceed 5,000 items/sec when all input flows through that single reader.

For **chunk size**, benchmark multiple values on the same snapshot and track mean duration, p95/p99, payload size, request/reply counts, GC, and rollback latency. For very large individual items, size chunks by **actual byte footprint**, not solely item count.

If message rates are huge and per-item processing is trivial, middleware overhead can dominate. In that case, re-evaluate **local partitioning**, multi-threaded steps, or partitioning so workers read data directly instead of remote chunking.

## 20. Runbook When Workers Stop Receiving or Replying to Chunks

Suppose the manager is `RUNNING` with zero forward progress:

1. **Identify JobExecution and step**: timestamp of last sent chunk, outstanding request count, JobRepository status, and timeouts.
2. **Inspect the broker**: verify queue existence and routing keys; check depth/oldest message age, unacked messages, redeliveries, and DLQ.
3. **Inspect consumers**: verify worker connections to the broker, deserialization health, and current concurrency/prefetch settings.
4. **Inspect DB and downstream**: check if workers are blocked on connection waits, DB locks, API timeouts, or oversized chunks.
5. **Inspect the reply path**: are replies published? Is the reply queue backed up? Did a converter strip correlation headers?
6. **Classify outcomes**: distinguish unprocessed chunks, committed-but-unacknowledged chunks, and unknown states; never blindly purge queues.
7. **Controlled recovery**: handle poison/DLQ messages per policy, ensure old workers are stopped or fenced, and restart against the same snapshot/JobInstance when appropriate.
8. **Reconcile**: compare business keys, amounts, side effects, skips, and retries before declaring the job complete and releasing downstream jobs.

### Symptoms and First Checks

| Symptom | First Check | Typical Remediation |
| --- | --- | --- |
| Request queue grows while workers sit idle | Routing/bindings, consumer connections, converters | Fix routes/consumers; re-test end-to-end |
| Workers process chunks yet manager stalls | Reply queue, correlation headers, reply adapter | Fix reply path; never emit fake success |
| Continuous worker redelivery loops | DB/ACK timing, poison messages, exceptions | Add backoff, controlled DLQ, and idempotency |
| Job reports success yet outputs are missing | Reply protocol, SQL writer, skip policy | Reconcile data; audit commit/ACK timing |
| Duplicate outputs after a crash | Missing dedup key or non-idempotent writer | Enforce business-key constraints and transactions |
| Adding workers slows the job | Manager reader, broker, DB pool, network | Profile bottlenecks and consider partitioning |
| OOM under high load | Oversized chunk payloads, excessive queue/prefetch | Shrink chunks/in-flight limits; profile heap |
| Cross-tenant data leak in worker | Payload/routing missing tenant, mutable context | Validate tenant and DB permissions; guard writer |
| Failures appear only on new deployments | Incompatible DTO serializer/schema | Version contracts and test rolling upgrades |

## 21. Lab Exercise and Pre-Production Checklist

**Lab exercise:** build a manager reading a pinned CSV or staging DB table into chunks of 100–500 items; run two workers sharing a request queue and writing to PostgreSQL keyed by `(batch_key, transaction_id)`. Use an appropriate broker (e.g., RabbitMQ) with Spring Batch Integration request/reply flows.

Requirements:

1. **Baseline flow:** manager sends multiple chunks, two workers process them, all outputs match without depending on reply order.
2. **Concurrency:** scale from 1 to 2 and 4 workers; measure throughput, queue wait, DB pool, and reply latency.
3. **Crash before commit:** stop a worker before writing; verify redelivery or explicit failure per contract.
4. **Crash after commit:** drop an ACK or reply in test; verify business keys are not duplicated upon replay.
5. **Poison item:** inject a schema/rule-violating payload; verify bounded retry, DLQ/quarantine, and job status.
6. **Manager restart:** interrupt the manager while chunks are in flight; restart with the same identifying `JobParameters`/snapshot and reconcile all outputs.
7. **Security:** verify workers cannot process unauthorized tenants/sources and sensitive contents are omitted from logs.
8. **Performance:** vary chunk sizes and consumer counts; identify bottlenecks and confirm architectural fit.

Checklist:

- [ ] **Remote chunking** is justified: manager reads fast enough and worker processing/writing is the scaling target.
- [ ] Manager and workers use compatible protocols/serializers; request/reply channels traverse a real broker.
- [ ] Requests carry or reference an immutable input snapshot; every record has a stable business key.
- [ ] Replies correlate cleanly to chunks, with timeouts and missing/duplicate reply handling.
- [ ] Publisher confirms, consumer ACKs, DB commits, and manager StepExecution updates are clearly separated.
- [ ] Writers are idempotent with no unsafe non-replayable side effects; outbox/dedup used where needed.
- [ ] Bounded retries, backoff, poison-message/DLQ policy, and alerting are in place.
- [ ] Consumer concurrency, prefetch, chunk size, and in-flight limits are sized to available resources.
- [ ] Crash before/after commit, lost replies, manager restarts, duplicate messages, and schema mismatches have been tested.
- [ ] Dashboards track queue depth/age, redeliveries, reply latency, StepExecution, DB pools, and business reconciliation.
- [ ] Runbook covers stale-message protection and reconciliation before marking jobs business-complete.

**Remember:** when workers receive chunks over middleware, **successful message delivery does not guarantee business transaction success**. A resilient design combines **request/reply correlation, properly scoped transactions, stable input snapshots, stateless workers, idempotent writers, bounded retries, and end-to-end observability across broker, manager, and workers**. Remote chunking improves performance only when the manager reader is not the bottleneck and worker counts match actual CPU, network, middleware, and DB capacity.
