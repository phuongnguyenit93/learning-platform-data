# Workload Conditions Suitable for Remote Chunking in Spring Batch

**Remote chunking** is a Spring Batch scaling pattern in which **the manager reads items, splits them into chunks, and sends each chunk over middleware, while workers in separate processes process and write the data**, then return processing outcomes to the manager. This model boosts processing/writing capacity when those phases take significantly longer than reading, but it is effective only if the manager, network, broker, and target system have sufficient headroom.

This lesson belongs to the **Remote Chunking** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. Its goal is to identify **the workload conditions truly suited for remote chunking** in large-scale data processing: measuring bottlenecks, weighing thread safety, retry/restart mechanisms, operating jobs safely, and choosing among multi-threaded steps, parallel steps, local/remote partitioning, and remote chunking based on real resources. There is no threshold like "above N million records, you must use remote chunking": the decision depends on read time, processing cost, message size, downstream capacity, and correctness requirements.

## 1. Understanding the Execution Flow and Where Resources Are Spent

In typical Spring Batch 5.x remote chunking, the manager owns the `ItemReader` and step metadata, reading and assembling items into chunks. The manager's `ItemWriter` is replaced with a messaging writer (such as `ChunkMessageChannelItemWriter`); workers receive chunks, optionally apply an `ItemProcessor`, write via an `ItemWriter`, and send back a `ChunkResponse`.

```mermaid
sequenceDiagram
    autonumber
    participant M as Manager Step
    participant S as JobRepository
    participant Q as Request Queue/Broker
    participant W as Worker
    participant D as Data Target
    participant R as Reply Queue/Broker
    M->>S: Create JobExecution / StepExecution
    loop Each data chunk
        M->>M: ItemReader reads and assembles items
        M->>Q: ChunkRequest with items + coordination metadata
        Q-->>W: Deliver chunk to worker
        W->>W: ItemProcessor (if present)
        W->>D: ItemWriter writes results
        W->>R: ChunkResponse (processing outcome)
        R-->>M: Reply matching chunk
    end
    M->>S: Aggregate results and update status
```

The diagram shows the logical sequence for one chunk; **multiple chunks can be in transit and processing concurrently**, without the manager necessarily waiting for the previous chunk's reply before reading the next chunk. Sending, waiting, and reply aggregation depend on the builder, channels, and messaging infrastructure configuration.

| Component | Primary Work | Potential Bottlenecks |
| --- | --- | --- |
| **Manager** | Reading, chunking, serializing/sending requests, tracking outcomes | Slow read queries, single-reader limits, serialization CPU, heap |
| **Broker/adapters** | Transporting requests and replies, buffering/dispatching to consumers | Large message payloads, network throughput, quotas, backlog |
| **Workers** | Processing/validating/enriching, calling services, writing results | CPU, API latency, business logic, writer contention |
| **Data source** | Supplying items to the manager | Indexes, IOPS, query latency, connection limits |
| **Data target** | Receiving worker side effects | Transaction throughput, locks, rate limits, quotas |
| **JobRepository** | Storing metadata for manager steps and jobs | Metadata I/O, checkpointing, retry/restart |

An essential difference from **remote partitioning**: remote chunking transmits **actual item data** over the broker; remote partitioning typically dispatches **partition execution requests** and `StepExecution` identifiers so each worker reads its own data slice. Thus, remote chunking pays item-transport overhead while avoiding requiring every worker to connect a reader to the source.

## 2. The Most Important Condition: The Manager Must Not Be the Bottleneck

Spring Batch documentation explicitly states that remote chunking works best when **worker processing takes longer than manager reading**. Consider an example:

- The manager reader reads **8,000 items/second**.
- Each worker processes and writes an average of **400 items/second** under representative load.
- Six independent workers run while downstream is not yet saturated.

Ideal worker-side throughput is `6 × 400 = 2,400 items/second`. An 8,000 items/second reader easily feeds them, so adding workers *can* improve speed as long as the broker and target do not saturate.

Conversely, if the reader reads only **500 items/second**, scaling from six to twenty workers cannot push end-to-end throughput meaningfully beyond 500 items/second while the single reader remains the sole feeder.

**Measure separately** the rates of the reader, processor/writer, broker, and target system before choosing an architecture. Measuring only total duration of a sequential job fails to distinguish which stage consumes the time.

### 2.1. Input Measurements to Gather

| Measurement | How to Observe | Question to Answer |
| --- | --- | --- |
| `R_read`: manager read rate | Benchmark reader + source query alone on representative data | Can the reader supply enough items/sec for the SLA? |
| `t_process`: processing time/item | CPU timers/APM, P50/P95 distributions | Is worker computation heavy enough to outweigh messaging overhead? |
| `R_write`: actual target write throughput | Measure worker writer, locks, DB/API metrics | Does target throughput rise when adding workers? |
| `S_item`: serialized item size | Measure actual payload after converter | How many bytes traverse the broker per cycle? |
| `L_message`: request/reply latency | Distributed tracing by chunk/correlation | How long do send, process, and ACK take? |
| `R_broker`: bandwidth and message rate | Broker metrics/queue depth | Will the broker bottleneck as workers scale? |
| `N_run`: item count per run | Source count + `readCount` in `StepExecution` | What items/sec rate is required inside the batch window? |
| `R_retry`: retry/redelivery rate | Logs, broker DLQ, repository | Is capacity lost or are duplicates created on failures? |

When calling external APIs, also measure account/tenant quotas and wait times. One fast worker running alone does not prove aggregate throughput scales linearly.

## 3. Which Workloads Are Typically Suitable?

Remote chunking fits when **reading data is relatively cheap**, while **processing or writing is expensive**, work splits into independent chunks, and items fit cleanly into moderately sized messages.

| Scenario | Why It May Fit | What Must Be Verified |
| --- | --- | --- |
| CPU-heavy normalization and enrichment per transaction | Manager reads fast; multiple workers share computation | Worker CPU is truly the bottleneck; no shared mutable state |
| Per-item external API calls for address/customer verification | High processor latency; workers add concurrency | API rate limits, timeouts, idempotency, and retry costs |
| Writing to independent shards/targets | Writers execute concurrently across workers | No hot-key contention; target handles connection count |
| Rendering, format conversion, or analyzing compact records | Transform cost is high relative to item payload size | Worker heap, per-item time, payload limits |
| Centralized source DB read where workers shouldn't access source | Reader is isolated on manager; workers receive read payloads | Manager has enough throughput and broker carries the data |
| Independent items without global output ordering | Chunks finish at different times without breaking business rules | Output writes have unique keys and tolerate redelivery |

A good example: one million small records where the reader reads very quickly, yet each record requires CPU-intensive computation and workers can run across multiple machines. If outputs are written by unique keys with tested recovery, remote chunking is worth benchmarking.

**Note:** "Lots of items" alone is not enough. If per-item processing is trivial arithmetic while reading from the DB is very slow, networking and the broker will likely make the distributed setup slower.

## 4. Which Workloads Are Unsuitable or Need Another Pattern?

| Workload / Symptom | Why Remote Chunking Struggles | Pattern to Evaluate Instead |
| --- | --- | --- |
| Reader is the biggest bottleneck | Manager still reads every item sequentially | Optimize SQL/indexes, split source via local/remote partitioning |
| Very large items (MB-scale BLOBs/images/JSON) | Serialization, network, and broker storage costs are too high | Ship object keys/partition metadata; workers read directly from storage |
| Trivial processor and very fast writer | Messaging + distribution overhead may exceed processing cost | Sequential chunk step, or version-appropriate local chunking/partitioning |
| Strict global processing order required | Chunks can arrive and complete out of order | Sequential processing, or key-based partitioning with ordering logic |
| Many items update the same hot record/key | Concurrent workers trigger lost updates, locks, and deadlocks | Serialize by business key, atomic updates, or redesign data model |
| Target enforces a low global rate limit | Adding workers cannot raise downstream ceiling | Rate limiters, batching, API improvements, or schedule adjustments |
| Workers must scan huge source data by range | Passing data through manager/broker adds a costly hop | Remote partitioning so workers read directly |
| Lack of reliable request/reply messaging | Difficult to handle lost/replayed messages, replies, and restarts | Start with local partitioning, or build reliable messaging first |
| Non-retryable, non-idempotent output | Redelivery and network errors risk duplicate side effects | Design idempotency keys/outbox/compensation before scaling out |

A practical rule of thumb: if **read + serialize + send** on the manager already dominates batch runtime, moving the processor to remote workers rarely fixes the primary bottleneck.

## 5. Capacity Model: Find Barriers Before Scaling Workers

In an overlapping pipeline, end-to-end throughput cannot exceed its slowest stage. A rough model:

\[
R_{\mathrm{end-to-end}}\ \lesssim\
\min\left(
R_{\mathrm{reader}},
R_{\mathrm{manager-send}},
R_{\mathrm{broker-items}},
R_{\mathrm{workers}},
R_{\mathrm{destination}}
\right)
\]

All terms should be converted to **items/second** on an equivalent workload. For instance, if the broker sustains `B_broker` bytes/second and average item payload is `S_item` bytes/item:

\[
R_{\mathrm{broker-items}}\approx\frac{B_{\mathrm{broker}}}{S_{\mathrm{item}}}
\]

Account for headers, envelopes, compression, serialization, replication, and the reply path. The formula estimates request bandwidth only; the bottleneck may still be **messages/second** even when bytes/second has headroom.

Bottleneck-bounded minimum runtime:

\[
T_{\mathrm{lower-bound}}\approx
\frac{N_{\mathrm{run}}}{R_{\mathrm{end-to-end}}}
\]

Real job duration also includes startup, pipeline warm-up, in-flight chunks, tail latency on the last chunk, checkpointing, and reply aggregation.

### Example That Scales Well

A job with `N_run = 2,400,000` items and a 20-minute SLA:

\[
R_{\mathrm{required}}=\frac{2,400,000}{20\times60}
=2,000\ \text{items/second}
\]

Measured baselines:

- Manager reader: `6,000 items/second`.
- Each worker processes/writes: `350 items/second` solo.
- Assumed multi-instance worker efficiency: `75%`.
- Broker and target measured to sustain at least `2,500 items/second`.

Estimated minimum workers needed:

\[
W_{\mathrm{minimum}}=
\left\lceil\frac{2,000}{350\times0.75}\right\rceil
=\lceil7.62\rceil=8
\]

With eight workers, expected rate is `8 × 350 × 0.75 = 2,100 items/second`, leaving very slim headroom. To cover retries and data spikes, benchmark higher worker counts and verify target limits. **Never treat the number eight as an SLA guarantee** from arithmetic alone.

### Example Where the Manager Is the Bottleneck

Keeping the same workload and workers, suppose the reader achieves only `900 items/second`. Even with 20 workers, end-to-end speed remains reader-capped around 900 items/second:

\[
T_{\mathrm{best}}\gtrsim
\frac{2,400,000}{900}
\approx2,667\text{ seconds}\approx44.4\text{ minutes}
\]

In this case, optimize the read path or evaluate **remote partitioning** so multiple workers read independent slices—provided the source handles concurrent reads.

## 6. Processing Cost vs. Transport Cost Ratio

For each chunk of `k` items, define:

- `t_read(k)`: time for the manager to read/assemble the chunk.
- `t_encode(k)`: time to serialize, frame, and publish the message.
- `t_transport(k)`: request transit to worker plus reply transit back (excluding processing).
- `t_worker(k)`: time for processor/writer execution on the chunk.
- `t_coord(k)`: orchestration, reply tracking, and metadata overhead.

Remote chunking is generally worthwhile when `t_worker(k)` is large compared to `t_encode(k)+t_transport(k)+t_coord(k)` and the reader can still keep up. This is a qualitative criterion to **measure**, not a rigid mathematical threshold with a fixed ratio.

| Test Profile | Chunk Read/Serialize | Worker Process/Write | Initial Assessment |
| --- | ---: | ---: | --- |
| A | 5 ms | 800 ms | Worth testing remote chunking if target/broker are healthy |
| B | 120 ms | 150 ms | Needs careful benchmarking; overhead may be significant |
| C | 500 ms | 40 ms | Manager likely becomes the bottleneck; little benefit |
| D | 30 ms | 700 ms, yet all workers contend on one DB lock | May fail to scale despite "expensive" worker time |

These numbers merely illustrate profiles, not official Spring Batch benchmarks or thresholds.

**Beware target I/O contention:** if workers spend 800 ms solely waiting on locks in the same table, adding workers can lengthen each chunk's duration and invalidate load-sharing assumptions.

## 7. Item Size Governs Remote Chunking Transport Cost

Remote chunking ships **already-read items** inside request messages. With large payloads, bandwidth and broker limits can erase distributed processing gains.

Assume 2.4 million items, excluding header overhead:

| Avg Serialized Item | Total Request Payload | Avg Bandwidth Needed Over 20 Min |
| --- | ---: | ---: |
| 500 B | 1.2 GB | 1 MB/s |
| 8 KB | 19.2 GB | 16 MB/s |
| 64 KB | 153.6 GB | 128 MB/s |

The table uses decimal units (1 KB = 1,000 B, 1 MB = 1,000,000 B). Numbers represent **minimum averages** on the request path only; retries, serialization overhead, broker replication, concurrent batch jobs, and replies increase real traffic. Payloads may include object structures and metadata differing from raw DB row bytes.

For large BLOBs or files, consider shipping only **versioned object references** (e.g., object key + checksum) so workers read directly from object storage. That changes the cost and correctness model: workers need read access, objects must remain immutable during the run, and reference lifetimes must be managed. If workers must read source data by partition anyway, **remote partitioning** may be cleaner.

### Look Beyond Byte Counts

- Brokers enforce **per-message** size caps alongside memory/disk quotas.
- Serializers can emit bloated object graphs; unused fields inflate payloads.
- Compression saves network bytes at the expense of CPU and potential latency.
- A single unusually large item can push a chunk over the size limit even when the average is small.
- Sensitive data sent over a broker requires access control, TLS, and appropriate retention policies.

Measure P95/P99 serialized item sizes and actual chunk sizes, not just database `avgRowBytes`.

## 8. Choosing Chunk Size for Latency, Throughput, and Safety

Chunk size (items per request) determines message count and batching granularity.

Given `N` items and chunk size `k`:

\[
M_{\mathrm{requests}}\approx\left\lceil\frac{N}{k}\right\rceil
\]

Example for 2.4 million items:

| Chunk Size | Approx. Requests | Typical Impact |
| ---: | ---: | --- |
| 10 | 240,000 | High message/ACK count, heavy overhead |
| 100 | 24,000 | Balanced starting point for benchmarking |
| 1,000 | 2,400 | Fewer messages, but larger payloads and retries |
| 10,000 | 240 | Few messages; risks oversized chunks, tail latency, costly retries |

Neither `chunkSize=100` nor `=1,000` is universally "right." Tune against these constraints:

1. **Message limits:** `k × P95(item payload)` plus metadata must stay safely below broker limits; use the real distribution, not just the mean.
2. **Chunk duration:** oversized chunks stretch transactions and reply waits; worker death forces more items to be reworked.
3. **Request/reply overhead:** tiny chunks multiply messages, routing, deserialization, per-chunk transactions, and coordination.
4. **Load balance:** plenty of moderately sized chunks let idle workers pick up work; very few huge chunks create a "long tail."
5. **Memory:** the manager may retain multiple in-flight chunks; workers must deserialize and hold working state.
6. **Correctness:** there is no default distributed transaction spanning manager reading, messaging, and worker commits.

Base timeouts on P95/P99 chunk processing duration plus broker/queue latency; never equate an unreplied message with an uncommitted worker write.

## 9. True Concurrency Depends on Workers and Downstream

Remote chunking spreads work across worker instances, yet throughput does not equal "pods × single-pod speed" when pods share a DB, API, or broker.

Suppose one worker achieves 300 items/second solo:

| Worker Instances | Ideal Linear | When Target DB Saturates at 900 items/s |
| ---: | ---: | ---: |
| 1 | 300 | Close to 300 |
| 2 | 600 | Close to 600 |
| 4 | 1,200 | Actual total cannot exceed sustainable target rate |
| 8 | 2,400 | Adding workers may only worsen locks and timeouts |

When workers call an API capped at 1,000 requests/second, apply concurrency/rate limiting **across the entire worker fleet**, not per instance alone. If one item triggers multiple API calls, convert to requests/s accurately.

Optimize step by step:

- Measure reader throughput and worker throughput independently.
- Estimate worker count required for the batch window.
- Re-measure at 2, 4, and 8 workers against the same source/target and representative data.
- Monitor DB connection pools, lock waits, CPU, GC, request latency, backlogs, and retries.
- Stop adding workers when throughput flattens while latency, backlog, or error rates climb.

Never treat queued item counts as a proxy for successfully processed items.

## 10. Spring Batch 5.x Configuration Example: Manager Reads, Worker Processes

The snippet below illustrates **Spring Batch 5.2.x** builders. It highlights role separation rather than providing a standalone app with broker adapters, `DataSource`, and business logic.

### Manager: Reader and Request/Reply Channels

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
public Step remoteChunkManagerStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<OrderInput> orderReader,
        @Qualifier("requestsOut") MessageChannel requestsOut,
        @Qualifier("repliesIn") PollableChannel repliesIn) {

    return new RemoteChunkingManagerStepBuilder<OrderInput, OrderInput>(
            "remoteChunkManagerStep", jobRepository)
        .chunk(100)
        .reader(orderReader)
        .outputChannel(requestsOut) // manager -> broker -> worker
        .inputChannel(repliesIn)    // worker -> broker -> manager
        .transactionManager(transactionManager)
        .build();
}
```

The builder constructs the message-sending chunk writer automatically, so **do not call `.writer(...)`** to override it. `OrderInput` is an application DTO that must be serializable with your message converter. The manager's `ItemReader` needs proper restart/checkpoint configuration; configuring a transaction manager on the manager does not replace worker write transactions.

### Worker: Processor, Writer, and Integration Flow

```java
import org.springframework.batch.integration.chunk.RemoteChunkingWorkerBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemWriter;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.integration.dsl.IntegrationFlow;
import org.springframework.messaging.MessageChannel;

@Bean
public IntegrationFlow remoteChunkWorkerFlow(
        @Qualifier("requestsIn") MessageChannel requestsIn,
        @Qualifier("repliesOut") MessageChannel repliesOut,
        ItemProcessor<OrderInput, OrderResult> processor,
        ItemWriter<OrderResult> writer) {

    return new RemoteChunkingWorkerBuilder<OrderInput, OrderResult>()
        .inputChannel(requestsIn)
        .outputChannel(repliesOut)
        .itemProcessor(processor)
        .itemWriter(writer)
        .build();
}
```

The `OrderInput` and `OrderResult` types, reader/processor/writer beans, and JMS/AMQP/RabbitMQ adapters must be implemented concretely. The worker builder sets up the flow to receive chunks, process them, and return replies. In standard remote chunking, workers **do not necessarily need access to the manager's `JobRepository`**; the manager owns lifecycle and metadata. Do not carry that assumption into **remote partitioning**, where workers typically require shared repository access to load their `StepExecution`.

### Two-Way Middleware Connectivity

```text
Manager JVM                                          Worker JVM(s)
------------                                         -------------
ItemReader -> requestsOut -> broker.requests -> requestsIn
repliesIn  <- broker.replies  <- repliesOut <- ItemProcessor/ItemWriter
          \__________ correlation/response __________/
```

`MessageChannel` is an in-process logical channel. Two JVMs **do not share the same channel bean**; Spring Integration inbound/outbound adapters and an actual broker are required in between. You must manage message converters, correlation headers, reply routing, consumer concurrency, and security. The diagram above is not a complete broker configuration.

**Version compatibility:** Several APIs and reply channel types changed in Spring Batch 6.x; current documentation may show different builders than Spring Batch 5.2. Verify the Javadoc for your **exact dependency version**. The code above targets 5.2.x builder usage, where the manager consumes replies via a `PollableChannel`.

## 11. Item Independence and Processing Order

Remote chunking fits best when each chunk can be processed **without waiting for another chunk's outcome**.

Desirable characteristics:

- Clear business key on every item.
- Parallelizable across workers without mutating shared state.
- No ordering dependency between chunk A and chunk B completion.
- If per-customer or per-account ordering is required, enforce key-based grouping/serialization downstream or choose a different architecture.
- Outcomes can be reconciled independently before confirming job completion.

For example, validating independent address records scales cleanly across workers. Conversely, "debit → refund → balance adjustment" events for the same account require strict ordering or atomic updates. Dispatching them across arbitrary consumers and awaiting replies will not preserve business invariants automatically.

Never assume **request dispatch order = result commit order**. Brokers can redeliver, workers experience varying latency, and an earlier chunk can finish after a later one.

## 12. Conditions for Safe Retry and Restart

In remote chunking, message delivery, worker transactions, and manager metadata updates do not form an atomic cross-process transaction by default.

Distinguish three events:

1. The manager sent `ChunkRequest`.
2. The worker processed and committed target side effects.
3. The manager received `ChunkResponse` and recorded the outcome.

A failure can happen **between any two of these events**. For instance, if the worker commits data and the reply is lost, the manager cannot conclude the worker never ran. If the broker redelivers the request, the writer may execute again.

| Failure Scenario | Risk | Mitigation |
| --- | --- | --- |
| Worker dies before commit | Chunk unfinished; may be redelivered | Verify retries, transactions, and max delivery limits |
| Worker commits then reply is lost | Manager thinks work is pending while data is written | Idempotent writer, correlation, target reconciliation |
| Broker redelivers request | Same chunk processed twice by workers | Unique business key, appropriate idempotency token |
| Reply arrives late or miscorrelated | Manager waits long, times out, or aggregates wrongly | Preserve headers and reply routing |
| Manager crashes with in-flight chunks | Metadata and broker state diverge visibly | Design restarts, reconcile checkpoints and target data |
| Writer calls non-transactional API | Side effect succeeded but worker timed out and errored | API idempotency keys or compensating actions |
| Large chunk contains one poison item | Retrying whole chunk is costly and can stall | Classify errors, dead-letter/skip per policy, cap retries |

**Never promise end-to-end exactly-once simply because the broker has ACKs or Spring Batch has `JobRepository`.** Correctness must come from business design and target resources:

- Upsert by natural key + version, unique constraints, or conditional updates.
- Idempotency tokens tied stably to the **business operation**, not solely to attempt/message IDs that may change on restart.
- Proper transaction scoping around worker writes, paired with an outbox if emitting notifications after DB commit.
- Bounded retries, backoff, and DLQ handling for permanent errors.
- Target data and watermark/checkpoint reconciliation before resuming a failed job.

Carefully verify queue semantics, ACK modes, transaction boundaries, and metadata persistence for your exact messaging framework version. Having failed requests land in a DLQ does not automatically update the manager's `BatchStatus`.

## 13. Thread Safety and State Management in Workers

Each worker JVM has its own Spring beans. However, **multiple consumer threads inside one worker JVM** can invoke singleton processors/writers concurrently, and multiple workers can update the same target data concurrently.

| Area | Risk | Design Approach |
| --- | --- | --- |
| Stateful `ItemProcessor` | Mutable counters/caches race across consumer threads | Keep stateless or isolate/synchronize per message |
| Buffered `ItemWriter` | Data mixes across concurrent chunks | Stateless/thread-safe or per-consumer isolated state |
| Entity/session/connection | Unsafe session sharing | Bind transaction/resource lifecycle per invocation |
| External services | Rate limits, timeouts, duplicate side effects | Cap concurrency and attach idempotency keys |
| Ordered outputs | Chunks complete asynchronously | Versioning, per-business-key sequencing, or sequential flow |
| In-memory caches | Workers hold inconsistent cache views | Versioned immutable caches or authoritative lookups |

In remote chunking, do not assume `@StepScope` behaves just like a local or partitioned worker step: workers typically run an integration flow handling requests rather than instantiating a full `StepExecution` scope per chunk. Design processors/writers for the actual worker runtime and check Spring Integration consumer container concurrency settings.

## 14. Operability: Manager, Broker, Workers, and Target Must Be Observed Together

To verify whether remote chunking truly fits and stays healthy, observe four layers:

| Layer | Metrics | What It Indicates |
| --- | --- | --- |
| Manager | `readCount`, read rate, serialize/send duration, in-flight chunks | Is the reader fast enough or creating a bottleneck? |
| Broker | Request queue depth, oldest message age, throughput, message size, retry/DLQ | Are workers pulling fast enough and is the broker healthy? |
| Worker | Active consumers, CPU, heap/GC, P95 chunk latency, errors/rollbacks | Does processing scale with worker count? |
| Downstream | DB locks, connection waits, API 429s, write throughput, latency | Is the target saturating before workers do? |
| Reply/metadata | Chunk responses received, correlation, timeouts, manager `JobExecution` state | Is the manager aggregating results cleanly? |

For example, when the request queue grows steadily:

- If the manager reads fast and worker CPU is near 100%, evaluate adding workers if the target has headroom.
- If worker CPU is low yet DB connection waits are high, the DB/pool is the bottleneck—adding workers can make things worse.
- If workers finish chunks yet the reply queue grows, inspect reply consumers, correlation/header mapping, and the manager.
- If there is no backlog yet manager read throughput is low, optimize the reader or change to a distributed-read architecture.

An alert firing merely on "`JobExecution` STARTED > 30 minutes" conflates larger data volumes, one slow worker, and middleware failures. Set thresholds based on SLAs, historical P95 durations, and backlog levels.

### Sample Log Correlation Schema

A log record (illustrative, not a default framework schema) might look like:

```json
{
  "jobExecutionId": 901,
  "stepExecutionId": 912,
  "chunkSequence": 42,
  "messageCorrelationId": "chunk-run-901-42",
  "workerInstance": "chunk-worker-3",
  "payloadItems": 100,
  "processingMs": 780,
  "status": "COMPLETED"
}
```

Actual fields and correlation ID generation depend on your configuration. Logs must be sufficient to trace request–worker–reply and diagnose duplicates/redeliveries. Avoid logging full payloads containing customer data or attaching high-cardinality IDs as labels on every metric.

## 15. Comparing Remote Chunking with Other Scaling Models

| Model | What Runs in Parallel | Cross-Process Data Movement | Best Suited When |
| --- | --- | --- | --- |
| Sequential chunk step | None or minimal concurrency | No messaging needed | Small volume; simple logic, easy restarts |
| Multi-threaded/local chunking | Chunks inside one JVM | No broker needed | Single machine has headroom; components are thread-safe |
| Parallel steps | Independent steps/flows | Usually no messaging needed | Multiple data-independent pipelines |
| Local partitioning | Multiple `StepExecution`s on threads in one JVM | Items not shipped over broker | Reads split by range/file; scales well on one host |
| **Remote chunking** | Processor/writer across worker JVMs; manager reads and ships items | **`ChunkRequest`** with item payloads and **`ChunkResponse`** | Fast reader, heavy processing/writing, compact items, reasonable messaging overhead |
| Remote partitioning | Partition steps running across worker JVMs | Assignment requests + metadata; workers read data | Reader also needs scaling; large data/unsuitable to ship through manager |

**Version note:** Local chunking terminology and APIs evolve across Spring Batch versions (e.g., 6.x adds dedicated local chunking support). When comparing architectural options, verify the exact capabilities of the Spring Batch 5.x/6.x line your project runs.

Because remote partitioning lets workers read directly, it excels when each worker can access its assigned slice directly; remote chunking fits better when reading must remain centralized on the manager or read cost is small compared to processing.

## 16. Analyzing Three Concrete Workloads

### Case A — Customer Enrichment via External Service

- 1,000,000 small customer records, 700 B each serialized.
- PostgreSQL reader measured at 10,000 items/second.
- One worker calling API/transform achieves 120 items/second.
- API allows scaling across workers up to 1,500 requests/second with idempotency keys.

**Assessment:** Strong candidate for remote chunking: fast reader, compact payloads, expensive worker processing. Reaching 1,200 items/second ideally takes roughly 10 workers, though rate limits, request latency, retries, and backlogs must be benchmarked. If the API actually enforces an account-wide quota of 300 requests/second, adding workers past that limit will not help.

### Case B — Large Image ETL

- 200,000 images, 4 MB each.
- Manager currently reads images from object storage.
- Workers compress/resize and write destination images.

Shipping full images over the broker requires theoretical request payload of:

\[
200,000 \times 4\text{ MB}=800\text{ GB}
\]

That excludes retries, replication, and framing overhead; many brokers even enforce per-message limits smaller than one image. **Consider sending versioned object keys + hashes to workers**, or using remote partitioning by object ranges so workers read straight from storage. Measure object-storage bandwidth and reference correctness.

### Case C — Updating a Heavily Contended Table

- Fast reader at 20,000 items/second.
- Every worker updates the same cluster of rows in one relational table.
- Adding workers increases lock waits and deadlocks while total commits/sec flatline.

**Assessment:** Fast reading alone does not justify remote chunking. Writers are contending on the target rows; adding workers over a broker will not eliminate locks. Redesign business keys/partitioning, reduce hot-row contention, optimize SQL/transactions, or apply concurrency controls before distributing.

## 17. Experimental Process for Architectural Decisions

### Step 1 — Define SLAs and Hard Constraints

Record `N_run`, batch window, peak workload, late-arriving data, downtime tolerance, and idempotency requirements. Separate initial ingestion counts from retry/backfill volume.

### Step 2 — Measure a Sequential Baseline

Run an equivalent chunk step, measuring reader, processor, writer, commit, I/O, DB connections, CPU/GC, and item size separately. Record P95/P99 distributions, not just averages.

### Step 3 — Test Message Transport Independently

Measure serialized item size, encoded chunk size, request/reply RTT, broker bytes/s, and messages/s. Verify schema evolution, header correlation, and message caps. With oversized payloads, revisit the architecture before deploying workers.

### Step 4 — Scale Workers in Controlled Increments

Test 1, 2, 4, 8 workers (or appropriate steps) with identical datasets, chunk sizes, and DB configurations. Record end-to-end throughput, queue depth, idle/busy ratios, DB locks, and error counts. Track **actual speedup**, rather than extrapolating from instance counts.

### Step 5 — Inject Failures and Verify Correctness

Test worker crashes before commit, crashes after commit before reply, broker redelivery, late replies, manager restarts, and target outages. Reconcile outputs by business key and verify zero lost or duplicated side effects beyond acceptable tolerances.

### Step 6 — Compare Alternatives

If the reader is the bottleneck, test remote partitioning or optimize the source; if a single host has spare capacity, test local partitioning; if stages are independent, test parallel steps. Finalize the architecture based on throughput, complexity, and operational cost.

### Experiment Result Matrix

| Experiment | Workers | Chunk Size | Throughput (items/s) | P95 Chunk Latency | Broker Backlog | DB/API Errors | Restart Result |
| --- | ---: | ---: | --- | --- | --- | --- | --- |
| Baseline | 1 | 100 | Measured | Measured | Measured | Measured | Evaluated |
| Scale-out 1 | 2 | 100 | Measured | Measured | Measured | Measured | Evaluated |
| Scale-out 2 | 4 | 100 | Measured | Measured | Measured | Measured | Evaluated |
| Chunk tune | 4 | 500 | Measured | Measured | Measured | Measured | Evaluated |

This table is a data-collection template, **not completed benchmark results**. Test chunk size changes separately after establishing a baseline worker count, since changing two variables at once obscures root causes.

## 18. Workload Selection Checklist for Remote Chunking

- [ ] Manager reads fast enough to meet the SLA and does not bottleneck as workers scale.
- [ ] Measured processing/writing time significantly exceeds reading/serialization/messaging overhead.
- [ ] Item/chunk payloads fit within broker limits, bandwidth, and memory; P95/P99 payloads measured.
- [ ] Chunks execute in parallel without relying on completion order across consumers.
- [ ] Worker processor/writer are concurrency-safe with no uncontrolled shared mutable state.
- [ ] Target datastore/APIs tolerate higher concurrency with CPU/IO/connection/rate-limit headroom.
- [ ] Request and reply paths are monitored; correlation headers survive all adapters.
- [ ] Timeout, retry/redelivery, DLQ, and backlog alerting policies are in place.
- [ ] Writer handles duplicates idempotently with a post-failure reconciliation procedure.
- [ ] Reader/checkpoint/`JobRepository` configuration supports restart under the active framework version.
- [ ] End-to-end benchmarks run on representative data alongside worker/broker/manager crash tests.
- [ ] Compared against local/remote partitioning based on actual bottlenecks and operational overhead.

A decision is **not ready for production** if you only counted workers without knowing reader throughput, message sizes, redelivery behavior, and target saturation limits.

## 19. Practice Exercise: Should You Use Remote Chunking?

A nightly job processes 3,600,000 items within a 30-minute window.

- Manager reader: **5,000 items/second**.
- Each worker: **250 items/second** solo.
- Multi-worker efficiency expected: **80%**.
- Serialized item size: **1,500 B**.
- Target system sustains up to **2,500 items/second**.
- Broker sustains **20 MB/s** request payload (excluding overhead); per-message size limit requires confirmation.

**Questions:**

1. What minimum throughput in items/second is required?
2. Given estimated worker efficiency, what is the minimum worker count needed?
3. What average payload bandwidth is needed at that minimum throughput?
4. Is the target system the bottleneck here?
5. If each item grows from 1,500 B to 15,000 B, does the broker still have headroom at the same throughput?
6. If the reader drops to 1,200 items/second, should you keep adding workers?

**Solution hints:**

- Requirement: `3,600,000 / (30 × 60) = 2,000 items/second`.
- Effective per-worker rate `250 × 0.8 = 200 items/second` → theoretically **10 workers** hit the bare minimum with **zero headroom**.
- Request payload bandwidth at 2,000 items/second is `2,000 × 1,500 = 3 MB/s`, well below 20 MB/s in a model ignoring overhead/retries.
- Target at 2,500 items/second leaves slim headroom; benchmark realistically and account for startup/tail latency.
- At 15,000 B/item, bandwidth hits **30 MB/s** → exceeds the 20 MB/s capacity, making the broker the bottleneck before hitting SLA regardless of worker count.
- If the reader drops to 1,200 items/second, the setup misses the SLA; adding workers will not help. Optimize the reader or switch to worker-driven reading (remote partitioning) if data is splittable.

These figures are **mathematical estimates** for hypothetical inputs. Real deployments must also account for request/reply envelopes, replication, retries, timeouts, and data skew.

## 20. Common Selection Mistakes

1. **Choosing remote chunking solely because data volume is large:** failing to verify the manager reader can feed work fast enough.
2. **Assuming more workers always raises throughput:** forgetting the broker, DB/APIs, and network bandwidth.
3. **Shipping huge objects instead of stable references:** serialization/network overwhelms processing time.
4. **Picking a tiny chunk size:** inflating message rates, ACKs, and metadata overhead.
5. **Picking an oversized chunk size:** hitting message limits, long transactions, expensive retries, and high tail latency.
6. **Dropping correlation headers on the reply path:** manager cannot aggregate outcomes even though workers ran.
7. **Trusting ACKs as business commits:** transport ACKs do not guarantee target side effects committed.
8. **Lacking idempotency:** worker commits successfully, reply is lost, and redelivery causes duplicate writes.
9. **Not measuring read throughput separately:** the manager becomes an invisible bottleneck after scaling workers.
10. **Confusing remote chunking with remote partitioning:** remote chunking workers receive items, whereas remote partitioning workers receive assignments and read sources themselves.
11. **Ignoring ordering:** chunk outcomes may commit out of business order.
12. **Skipping restart tests with in-flight chunks:** leading to uncontrolled reprocessing or skipped records.
13. **Counting queued items as completed items:** backlog represents pending work, not committed output.
14. **Overlooking broker/worker operational complexity:** underestimating monitoring, scaling, network failures, and schema evolution.

## 21. References

- [Spring Batch Reference – Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): outlines manager non-bottleneck conditions and worker processing exceeding read cost.
- [Spring Batch Reference – Externalizing Batch Process Execution](https://docs.spring.io/spring-batch/reference/spring-batch-integration/externalizing-execution.html): request/reply flows and middleware integration for remote chunking.
- [Spring Batch 5.2 – RemoteChunkingManagerStepBuilder API](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/chunk/RemoteChunkingManagerStepBuilder.html): manager reader, output/input channels, chunk size, and reply waiting.
- [Spring Batch 5.2 – RemoteChunkingWorkerBuilder API](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/chunk/RemoteChunkingWorkerBuilder.html): worker processor/writer and integration flow.
- [Spring Batch 5.2 – ChunkRequest and ChunkResponse](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/chunk/package-summary.html): chunk coordination message types.
- [Spring Integration Reference](https://docs.spring.io/spring-integration/reference/): channels, adapters, message routing, header mapping, and messaging middleware.
- [Spring Batch Reference – JobRepository](https://docs.spring.io/spring-batch/reference/job/configuring-repository.html): job/step state and metadata recovery.

> **Key takeaway:** Remote chunking works best when **the manager reads quickly, workers process or write slowly, chunks are compact enough to transport efficiently, work is independent, and the target tolerates concurrent workers**. Validate the choice by benchmarking all four layers—manager, broker, worker, and downstream—alongside retry/restart tests and output reconciliation. If the reader or data transport is the bottleneck, optimize the source or evaluate remote partitioning before adding workers.
