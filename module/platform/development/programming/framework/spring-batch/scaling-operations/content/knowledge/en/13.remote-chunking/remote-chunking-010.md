# Remote Chunking vs. Partitioning in Spring Batch

**Remote chunking** and **partitioning** both enable Spring Batch to process large workloads across parallel units of work, yet they **split work at two different boundaries**. Remote chunking keeps the `ItemReader` on the manager and ships **already-read item data** to workers to process and write. Partitioning splits the **data range** into multiple `StepExecution`s; each worker executes a full step over its own slice and typically **reads** that slice itself.

This is more than a difference in thread or machine counts. It determines where the read bottleneck sits, message sizes crossing the broker, how metadata is persisted, transaction boundaries, retry/restart mechanics, and how the system scales when sources or targets saturate.

This lesson belongs to the **Remote Chunking** chapter in the **SPRING_BATCH_SCALING_OPERATIONS** module, supporting Spring Batch scaling across multi-threaded steps, parallel steps, local/remote partitioning, and distributed execution. After this lesson, you will be able to select a pattern based on **throughput measurements, source/target limits, restart correctness, and operational cost**, rather than assuming "remote" automatically means faster.

## 1. Distinguish Them in One Sentence

- **Remote chunking:** *Manager reads items → assembles chunks → sends the items themselves to workers → workers process/write → return `ChunkResponse`.*
- **Partitioning:** *Manager creates partitions and `StepExecution`s → workers execute the full step over their assigned ranges → workers run their own reader/processor/writer → return `StepExecution` status or update the repository for manager aggregation.*
- **Local partitioning:** Partition workers run on separate threads **inside the same JVM**, typically coordinated by `TaskExecutorPartitionHandler`.
- **Remote partitioning:** Partition workers run on **separate JVMs/hosts**, typically via Spring Batch Integration and middleware or appropriate repository tracking.

When saying "remote chunking vs. partitioning," compare at **two levels**: remote chunking against *partitioning in general* and against **remote partitioning** (the closest distributed alternative).

| Criterion | Remote Chunking | Local Partitioning | Remote Partitioning |
| --- | --- | --- | --- |
| Unit of work distribution | A chunk of **already-read items** | A `StepExecution` over a data range | A `StepExecution` over a data range |
| Where reading happens | Manager | Worker step inside same JVM | Worker step on separate JVM |
| Where processing/writing happens | Remote workers | Local worker threads | Remote worker JVMs |
| Data sent over broker | Requests carrying **multiple items** and chunk metadata | No broker required | Typically **partition execution requests**, not all items |
| Repository | Manager owns step and read checkpoint | Separate `StepExecution` per partition | Separate `StepExecution` per partition, typically via shared repository |
| Speeds up reading | Not automatically: manager reader remains shared | Potentially, with independent range readers | Potentially, if source supports multiple independent readers |
| Speeds up processing/writing | Yes | Yes | Yes |
| Scale limits | Manager reader, broker, workers, and target | CPU, heap, threads, and DB on one JVM/host | Multi-worker capacity, source/target, and coordination |
| Restart concerns | In-flight chunks, replies, manager checkpoint, target idempotency | Per-`StepExecution` state/checkpoints | Per-partition state/checkpoints and request/reply protocol |

**Terminology warning:** Some documentation uses "partitioning" to refer to both local and remote forms. Thus, saying "partitioning uses no broker" is wrong when referring to **remote partitioning**; conversely, saying "partitioning always needs a message broker" is also wrong because **local partitioning** can use just a `TaskExecutor`.

## 2. Two Diagrams: Where Does the Data Flow?

### Remote Chunking — Item Payloads Flow Through Manager and Broker

```mermaid
flowchart LR
    SOURCE["Data source"] --> MR["Manager: ItemReader"]
    MR --> CH["Manager: assemble chunk"]
    CH --> RQ["Broker: ChunkRequest with items"]
    RQ --> W1["Worker A: process/write"]
    RQ --> W2["Worker B: process/write"]
    RQ --> W3["Worker C: process/write"]
    W1 --> DEST["Target DB / API"]
    W2 --> DEST
    W3 --> DEST
    W1 --> REP["Broker: ChunkResponse"]
    W2 --> REP
    W3 --> REP
    REP --> AGG["Manager: correlate replies"]
```

The manager typically hosts **one stateful reading stream** for the step; it is responsible for supplying items to every worker. Running more workers increases consumption capacity only if the manager feeds enough items.

### Remote Partitioning — Each Worker Reads Its Own Data Range

```mermaid
flowchart LR
    M["Manager: Partitioner + StepExecutionSplitter"] --> REQ["Broker: StepExecutionRequest"]
    REQ --> A["Worker A: Step for range A"]
    REQ --> B["Worker B: Step for range B"]
    REQ --> C["Worker C: Step for range C"]
    SRC["Data source"] --> A
    SRC --> B
    SRC --> C
    A --> OUT["Target DB / API"]
    B --> OUT
    C --> OUT
    A --> REPO["Shared JobRepository"]
    B --> REPO
    C --> REPO
    A --> RES["Reply StepExecution / status"]
    B --> RES
    C --> RES
    RES --> JOIN["Manager aggregates partitions"]
```

In remote partitioning, the broker typically carries **assignment metadata**, such as `StepExecution` identifiers and step names; bulk item data does not traverse the manager's reader. Workers may need remote access to the source, repository, and target system. Depending on the implementation, the manager aggregates via reply messages or polls `JobRepository`; not every deployment shares the same reply topology.

A common architectural mistake is picking remote chunking simply because you have "multiple servers," when the actual bottleneck is a **sequential reader** that remote chunking never distributes to workers.

## 3. Fundamental Difference: Chunk vs. Partition

A **Chunk** is the batching unit for processing, writing, and transaction commits inside a step. Chunk size is typically expressed as an item count. With 2,400,000 items and chunk size 200, the manager dispatches roughly:

\[
M_{\text{chunks}}\approx
\left\lceil\frac{2,400,000}{200}\right\rceil
=12,000 \text{ chunks}
\]

Each chunk can hold many serialized item DTOs. Chunks from a single remote chunking step are distributed to workers through the broker, with responses tracked by the manager.

A **Partition** is an **independent step execution in metadata**, with its own name and `ExecutionContext`. For example, partitioning by ID range:

| Partition | `minId` | `maxId` | Worker |
| --- | ---: | ---: | --- |
| `partition0` | 1 | 300,000 | Worker A |
| `partition1` | 300,001 | 600,000 | Worker B |
| `partition2` | 600,001 | 900,000 | Worker C |
| `partition3` | 900,001 | 1,200,000 | Worker D |

Each partition can **still split work into internal chunks**: partitioning and chunk-oriented steps are **not mutually exclusive**. A partition handling 300,000 items with a commit interval of 200 executes many chunk commits and checkpoints inside its own `StepExecution`.

| Question | Remote Chunking | Partitioning |
| --- | --- | --- |
| What does "Chunk size = 200" mean? | Manager builds requests containing up to ~200 items | Each worker chunk step commits ~200 items at a time |
| What does "Grid size = 8" mean? | Not the primary reader-splitting knob for remote chunking | Hint to the `Partitioner` to create roughly 8 partitions |
| Primary metadata units | One manager step + tracking of in-flight chunks | Multiple partition `StepExecution`s |
| What does a worker finish? | One chunk message | One partition step composed of many chunks |
| Can reading be split across workers? | Not in standard remote chunking | Yes, with proper `Partitioner` and context-driven reader |

The `gridSize` parameter is only a **hint** to `Partitioner.partition(gridSize)`; the actual partition count depends on your partitioner implementation. Never treat `gridSize` as a hard definition of worker JVM count.

## 4. Comparing `JobRepository`, State, and Checkpoint Scope

This is the decisive difference for retry and restart behavior:

| Aspect | Remote Chunking | Partitioning |
| --- | --- | --- |
| Primary metadata objects | Manager `StepExecution` for the remote-chunking step | Manager step plus one `StepExecution` per partition |
| Reading and checkpoints | Manager reader, persisting state per step | Per-partition reader, state in partition `ExecutionContext` |
| Detailed progress tracking | Manager counters + requests/replies/in-flight; worker logs | Dedicated counters/status/`ExecutionContext` per partition |
| When one unit fails | Chunk may need retry/replay; inspect replies and target commits | Partition may become `FAILED`; restart by partition state/checkpoint |
| When a worker JVM dies | Request/response flow may be disrupted | Worker's partition `StepExecution` may stay `STARTED`/`FAILED`, needing recovery |
| Proof writes finished | Valid reply **and** writer/transaction semantics | Partition metadata **and** business data reconciliation |

In remote chunking, the manager **does not get a separate `StepExecution` per chunk**. Per-chunk progress is tracked via requests/replies and manager step metadata. Avoid applying a "each chunk is a partition" mental model when debugging.

In partitioning, every `StepExecution` maintains its own `readCount`, `writeCount`, `commitCount`, `rollbackCount`, and checkpoint, making it straightforward to pinpoint **which partition is slow or failing**.

Still, **metadata never replaces business data verification**. A worker can commit to the target system and then lose connectivity to the repository or broker; idempotency reconciliation may be needed before restarting. Never manually edit repository status via SQL just to "make the job runnable again."

## 5. When Does Remote Chunking Fit?

Remote chunking is generally a strong candidate when:

1. **Manager reads quickly and steadily:** the source reader feeds data faster than aggregate target processing/writing capacity.
2. **Processor or writer is heavy:** CPU computation, enrichment, validation, API calls, or complex multi-step writes.
3. **Item payloads are moderate:** serialization and chunk transport neither dominate runtime nor exceed message caps.
4. **Chunks are independent:** outcomes do not depend on completion order across workers.
5. **Target handles concurrency:** DB, APIs, and rate limits have headroom as workers scale.
6. **System tolerates redelivery:** writer is idempotent or backed by business keys/compensation when chunks replay.
7. **Broker/workers are operationally ready:** request/reply correlation, timeouts, retries, DLQs, backlog monitoring, and schema/versioning are configured.

Example: the manager reads 8,000 items/second from a well-indexed table; each worker processes 300 items/second due to heavy algorithms; broker and target sustain over 2,000 items/second combined. Adding workers can shrink the batch window.

**Not suitable merely because item count is high.** If each item is a 10 MB JSON document taking 2 ms for a worker to process, shipping items through a broker costs far more than processing locally.

## 6. When Does Partitioning Fit?

Prefer evaluating partitioning if:

1. **Reading also needs scaling:** a single manager reader cannot hit target read rates.
2. **Data splits into independent slices:** by ID, tenant, file, business date, or key range.
3. **Workers have access and capacity to read the source:** worker readers can fetch their exact assigned slice.
4. **Data is too bulky for the broker:** sending range metadata keeps request payloads tiny.
5. **Per-slice metadata is needed:** each partition gets independent checkpoints, statuses, counters, and restart paths.
6. **Data is skewed:** you can create more small partitions than workers to smooth tail latency, balancing overhead.
7. **Resources permit:** the source tolerates concurrent readers with sufficient DB connection pool and I/O headroom.

**Choose local partitioning** when a single JVM/host still has CPU, heap, and I/O headroom and you want to avoid broker complexity. **Choose remote partitioning** when one host hits its ceiling and workers must span multiple machines while the source still serves parallel readers reliably.

If the source database is already I/O-saturated, turning 1 manager reader into 20 worker readers can actually **make things slower** due to locks, cache misses, contention, or connection exhaustion. Measure total source read capacity first.

## 7. Throughput Formulas: Why the Read Boundary Matters Most

### 7.1. Remote Chunking

Let:

- `R_m`: manager item read rate, items/s.
- `R_send`: manager serialize/send rate, converted to items/s.
- `R_msg`: broker request/reply capacity.
- `R_w`: aggregate worker process/write rate, items/s.
- `R_dest`: sustainable target capacity.

In an overlapping pipeline:

\[
R_{\mathrm{remoteChunk}}\ \lesssim\
\min(R_m,R_{\mathrm{send}},R_{\mathrm{msg}},R_w,R_{\mathrm{dest}})
\]

Increasing `R_w` raises throughput zero amount when `R_m` is the smallest term.

### 7.2. Partitioning

Each worker/partition reads independently. With `P_active` partitions running concurrently, total read throughput can scale:

\[
R_{\mathrm{read,total}}\ \lesssim\
\min\left(\sum_{i=1}^{P_{\mathrm{active}}}r_{\mathrm{read},i},\
R_{\mathrm{source,max}}\right)
\]

End-to-end speed remains bounded by worker processing/writing and the target system:

\[
R_{\mathrm{partition}}\ \lesssim\
\min(R_{\mathrm{read,total}},R_{\mathrm{process,total}},R_{\mathrm{dest}})
\]

These formulas are **planning models**, not laws promising linear speedup. Real runtimes also include startup, chunk overhead, data skew, message latency, retries, checkpoints, and GC.

### 7.3. Computing SLA Targets

For `N` items within a deadline of `D` seconds:

\[
R_{\mathrm{required}}=\frac{N}{D}
\]

To keep 20% capacity headroom (80% design utilization), target throughput is:

\[
R_{\mathrm{target}}=\frac{R_{\mathrm{required}}}{0.8}
\]

**Example:** `N = 2,400,000` items, `D = 20 × 60 = 1,200` seconds → requires **2,000 items/second**, or a **2,500 items/second** design target with 20% headroom.

This is the first step in model selection; next, measure reader, workers, broker, and source/target directly.

## 8. Case Study: Same Workload, Two Architectural Choices

Suppose a project processes **2,400,000 invoices** in 20 minutes. Data splits cleanly by ID, and the source DB has indexes supporting parallel range scans.

### Option A: Remote Chunking

- Manager reader measured at **700 items/second**.
- 8 workers, each achieving **400 items/second** on representative data.
- Broker and target DB sustain over **3,000 items/second**.
- Small item payloads with acceptable serialization cost.

Ideal aggregate worker capacity:

\[
R_{\mathrm{workers}}=8\times400=3,200\text{ items/s}
\]

Yet the pipeline is reader-capped at **700 items/s**:

\[
T_{\mathrm{best}}\geq\frac{2,400,000}{700}
\approx3,429\text{ seconds}\approx57.1\text{ minutes}
\]

Scaling to 16 workers still cannot get a 700 items/s reader to meet a 20-minute SLA.

### Option B: Remote Partitioning

Suppose 16 balanced partitions run across 8 concurrent workers. **Empirical measurements** on source and target show:

- Each worker sustains **read + process + write** at roughly **300 items/s** concurrently.
- Source DB sustains up to **2,800 items/s** aggregate.
- Target DB sustains up to **2,500 items/s**.
- Metadata/reply coordination is not a bottleneck at this load.

Then:

\[
R_{\mathrm{partition}}\approx
\min(8\times300,2,800,2,500)
=\min(2,400,2,800,2,500)
=2,400\text{ items/s}
\]

Ideal payload processing duration:

\[
T_{\mathrm{payload}}\approx
\frac{2,400,000}{2,400}=1,000\text{ seconds}
\approx16.7\text{ minutes}
\]

Option B **has a realistic chance** of meeting the SLA provided startup, skew, tail partition, retries, and aggregation combined stay under ~3.3 minutes. Confirm with a full job benchmark before committing.

**Lesson:** Partitioning is not universally "faster than remote chunking." It overcame the **centralized reader** limit in this case because workers read independently and the source supported parallel reads.

### When Neither Meets the SLA

If the source DB handles only 800 items/s total even with multiple readers, remote partitioning cannot clear that hurdle either. At that point, optimize indexes/SQL, upgrade IOPS, reduce read volume, adopt incremental loads or materialized snapshots, or widen the batch window before changing worker counts.

## 9. Message Volume: Ship Items or Ship Ranges?

A major difference for networking and brokers:

### Remote Chunking

For `N` items with average serialized size `S` bytes and chunk size `C`:

\[
\text{Request payload bytes}\approx N\times S
\]

\[
\text{Request messages}\approx\left\lceil\frac{N}{C}\right\rceil
\]

Assume 2.4 million items at **8 KB** serialized each, chunk size **200**:

- Minimum request payload is roughly **19.2 GB** (decimal units).
- Roughly **12,000 request messages**, plus corresponding responses.
- Average request-path bandwidth over 20 minutes is roughly **16 MB/s**, excluding broker replication, headers, retries, replies, and network framing.

Larger chunk sizes reduce message count but do not shrink total item bytes transferred. With large objects or BLOBs, payloads can exceed single-message caps.

### Remote Partitioning

If 16 partitions send only ID ranges, step names, and metadata, the broker carries mainly **assignment requests + responses**—dramatically smaller request payloads than item data.

**In exchange**, every worker reads the source directly. Business bytes still travel over the network from source to workers if the source lives on another host; the traffic **does not vanish**, it simply takes a different path. That affects network topology, access control, connection counts, and data locality.

For large files, videos, or images, remote partitioning or having workers read object storage by versioned object keys usually beats pushing raw bytes through a broker. Conversely, if security policies forbid workers from accessing the source DB and DTOs are tiny, remote chunking offers cleaner access boundaries.

## 10. What Does the Manager Do in Each Pattern?

| Manager Responsibility | Remote Chunking | Partitioning |
| --- | --- | --- |
| Select data scope | Reader reads step items | `Partitioner` creates ranges/files/tenants per partition |
| Read items | **Yes**, primary responsibility | **Does not read all items**; assigns ranges to workers |
| Dispatch work | Sends chunks containing items | Sends `StepExecution` requests/coordination |
| Wait for outcomes | Tracks `ChunkResponse` | Aggregates `StepExecution` statuses/counters |
| Checkpoints | Manager reader state and step metadata | Checkpoints live inside each partition step |
| When a worker is slow | Request queue may grow; in-flight chunks/timeouts | Some partitions remain `STARTED` long; manager awaits stragglers |
| When manager CPU saturates | Serialization/publishing/chunk coordination stalls | Partitioning/splitting and metadata coordination stall, typically with less payload |

This explains why remote chunking fits **light reads, heavy processing**, while partitioning appeals when **reading is also heavy** or you want source work split up front.

A common misconception is offloading the processor to remote workers and expecting manager reading speed to rise. If the reader relies on a blocked sequential SQL cursor, remote workers cannot speed up that cursor.

## 11. Java Configuration: Remote Chunking Manager and Worker in Spring Batch 5.x

The snippets below illustrate **Spring Batch Integration 5.2.x** usage rather than a complete application. `OrderInput`, `OrderOutput`, reader, processor/writer, message channels, broker adapters, `JobRepository`, and transaction managers must be supplied by your project.

### 11.1. Manager Reads and Dispatches Chunks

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
public Step chunkManagerStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<OrderInput> orderReader,
        @Qualifier("requestsOut") MessageChannel requestsOut,
        @Qualifier("repliesIn") PollableChannel repliesIn) {

    return new RemoteChunkingManagerStepBuilder<OrderInput, OrderInput>(
            "chunkManagerStep", jobRepository)
        .chunk(200)
        .reader(orderReader)
        .outputChannel(requestsOut)
        .inputChannel(repliesIn)
        .transactionManager(transactionManager)
        .build();
}
```

Key detail: `orderReader` is **the sole reader used by this manager step**, while `requestsOut` ships chunked item payloads. The builder handles wiring the chunk-sending writer; do not attach a separate business writer on the manager.

### 11.2. Worker Processes Items Received Over Middleware

```java
import org.springframework.batch.integration.chunk.RemoteChunkingWorkerBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemWriter;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.integration.dsl.IntegrationFlow;
import org.springframework.messaging.MessageChannel;

@Bean
public IntegrationFlow chunkWorkerFlow(
        @Qualifier("requestsIn") MessageChannel requestsIn,
        @Qualifier("repliesOut") MessageChannel repliesOut,
        ItemProcessor<OrderInput, OrderOutput> processor,
        ItemWriter<OrderOutput> writer) {

    return new RemoteChunkingWorkerBuilder<OrderInput, OrderOutput>()
        .inputChannel(requestsIn)
        .outputChannel(repliesOut)
        .itemProcessor(processor)
        .itemWriter(writer)
        .build();
}
```

This is a **chunk-message-processing** worker, not a worker step with its own reader. Spring Integration adapters are required to bridge `requestsOut → broker → requestsIn` and `repliesOut → broker → repliesIn`; two JVMs do not share a single `MessageChannel` object.

**Version note:** APIs can differ across Spring Batch Integration versions, especially between 5.x and 6.x. These examples follow the Spring Batch 5.2.x builder style; check Javadoc for your exact dependency and middleware transaction/ACK configuration before deploying.

## 12. Java Configuration: Partitioner and Worker Reading Its Own Slice

In partitioning, the core pipeline is **`Partitioner` → `ExecutionContext` → Worker Reader**.

Example creating disjoint ID range partitions:

```java
import java.util.LinkedHashMap;
import java.util.Map;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;

public final class OrderRangePartitioner implements Partitioner {

    private final long firstId;
    private final long lastId;

    public OrderRangePartitioner(long firstId, long lastId) {
        if (firstId < 1 || lastId < firstId) {
            throw new IllegalArgumentException("Invalid ID bounds");
        }
        this.firstId = firstId;
        this.lastId = lastId;
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        if (gridSize < 1) {
            throw new IllegalArgumentException("gridSize must be positive");
        }

        // Example assumes bounded IDs without causing long arithmetic overflow.
        long total = lastId - firstId + 1;
        long width = (total + gridSize - 1L) / gridSize;
        Map<String, ExecutionContext> result = new LinkedHashMap<>();

        int index = 0;
        for (long from = firstId; from <= lastId; from += width) {
            long to = Math.min(lastId, from + width - 1);
            ExecutionContext context = new ExecutionContext();
            context.putLong("minId", from);
            context.putLong("maxId", to);
            result.put("partition" + index++, context);
        }
        return result;
    }
}
```

With IDs from 1 to 1,000,000 and `gridSize = 4`, each partition spans roughly 250,000 IDs. **Actual row counts** per slice can vary significantly due to ID gaps, data skew, or business filter conditions.

The worker reader consumes the exact range from `ExecutionContext`:

```java
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.ItemReader;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;

@Bean
@StepScope
public ItemReader<OrderInput> partitionReader(
        @Value("#{stepExecutionContext['minId']}") Long minId,
        @Value("#{stepExecutionContext['maxId']}") Long maxId) {

    // Application-implemented factory applying WHERE id BETWEEN minId AND maxId,
    // deterministic sort key, and proper checkpointing for restart.
    return createReaderForRange(minId, maxId);
}
```

`createReaderForRange(...)` is an **illustrative** factory, not a complete implementation. Projects may use `JdbcPagingItemReader`, cursor readers, or file readers driven by context. Use `@StepScope` to isolate reader state per `StepExecution`; never share a mutable cursor across partitions.

### Local Partitioning with `TaskExecutor`

Typical builder usage in Spring Batch 5.x:

```java
@Bean
public Step localManagerStep(
        JobRepository repository,
        @Qualifier("orderWorkerStep") Step workerStep,
        OrderRangePartitioner partitioner,
        @Qualifier("partitionExecutor") TaskExecutor taskExecutor) {

    return new StepBuilder("localManagerStep", repository)
        .partitioner("orderWorkerStep", partitioner)
        .step(workerStep)
        .gridSize(8)
        .taskExecutor(taskExecutor)
        .build();
}
```

This snippet requires importing `JobRepository`, `Step`, `StepBuilder`, `TaskExecutor`, and corresponding annotations. In **remote partitioning**, assignment replaces local `TaskExecutorPartitionHandler` (which runs worker steps inside the same JVM) with remote partition manager/worker builders and request/reply channels. **The `Partitioner` and passing ranges via `ExecutionContext` remain the same core idea**, changing only coordination and where workers execute.

### Architectural Illustration of Remote Partitioning Wiring

```text
Manager JVM:
  Partitioner.partition(gridSize)
    -> StepExecutionSplitter / JobRepository
    -> RemotePartitioningManagerStepBuilder
    -> StepExecutionRequest over broker

Worker JVM:
  RemotePartitioningWorkerStepBuilder / compatible listener
    -> load StepExecution + ExecutionContext
    -> ItemReader(minId, maxId)
    -> ItemProcessor
    -> ItemWriter
    -> update JobRepository + StepExecution reply/status

Manager:
  aggregates partition StepExecutions and decides step/job status
```

This conceptual sketch prevents assuming remote builder APIs mirror local builders identically. Concrete request/reply paths, worker steps, and `JobRepository` wiring must match your **exact Spring Batch Integration version**. With remote partitioning, instances need a consistent view of metadata—typically a shared durable `JobRepository`.

## 13. Thread Safety and State: Different Risk Locations in the Two Models

| Concern | Remote Chunking | Partitioning |
| --- | --- | --- |
| Reader state | Centralized on manager; may be one sequential reader | Isolated per `StepExecution` on workers |
| Processor/writer state | Workers handle multiple requests; singletons shared across consumers | Worker step beans may serve multiple partitions; requires step scope |
| Business-key contention | Multiple chunks may update the same key | Multiple partitions can also hit the same key if sliced poorly |
| `ExecutionContext` | Reader state/checkpoint on manager; workers lack separate `StepExecution` by default | Per-partition context, ideal for late binding |
| Concurrency | Worker/consumer count and target capacity | Partition threads/workers, source, and target |
| Ordering | Chunks may finish out of dispatch order | Partitions may finish out of assignment order |

**Remote chunking:** Do not blindly put `@StepScope` on worker beans expecting a `StepExecution` to be spun up automatically per chunk. A standard worker is a request-handling integration flow; scoping and transactions must match the actual worker runtime. Keep processors stateless and writers idempotent and concurrency-safe.

**Partitioning:** `@StepScope` helps because each partition owns a dedicated `StepExecution`. Yet if a worker step also runs **multi-threaded chunks** inside a partition, multiple threads share one `StepExecution`, so `@StepScope` alone is **insufficient** to make readers/writers thread-safe at that level.

In both models, never share DB connections, sessions, or mutable buffers improperly across threads. Adding workers never substitutes for sound data design.

## 14. Transaction Boundaries: No Single Global Transaction

### Remote Chunking

The manager reads and dispatches requests; workers process/write and return replies. Usually there is **no default ACID transaction spanning**:

1. Manager read checkpoints.
2. Broker message receipt/delivery.
3. Worker commits to target DB/APIs.
4. Manager reply ingestion and metadata updates.

A failure can happen after **step 3** and before **step 4**. When the request is redelivered, workers can rewrite already-committed data. Thus writers require **idempotency**, deduplication, or compensating logic.

### Partitioning

Each worker step runs its own chunk transactions, commits, and checkpoints inside its `StepExecution`. If Partition A succeeds while Partition B fails, Spring Batch does not automatically roll back transactions already committed by A.

With **remote partitioning**, a worker's `JobRepository` and target datastore may live in separate databases; consistency gaps can still arise between data commits and metadata updates. Per-partition checkpointing does not automatically mean every side effect is exactly-once.

| Failure Event | Remote Chunking | Remote Partitioning |
| --- | --- | --- |
| Worker dies before write | Chunk may need redelivery/retry | Partition needs recovery via metadata and worker state |
| Worker writes then reply is lost | Already-committed chunk may replay | Manager may miss reply despite `StepExecution` update; reconcile |
| Manager dies mid-flight | In-flight chunks and checkpoints need inspection | Partitions may still run on workers; avoid overlapping runs |
| Target DB times out after commit | Risk of duplicate writes | Same risk; reconcile side effects |
| Source data mutates during run | Manager reader needs snapshot/watermark | Every partition reader must share consistent snapshot/watermark |
| Retries add extra load | Request replays raise broker and target load | Partition retries/restarts raise source and target load |

**Crucial point:** Partitioning provides finer-grained metadata, yet both patterns still require **business operation identifiers** and safe idempotent writes. Never treat `BatchStatus.COMPLETED` alone as absolute proof the target system has zero duplicates.

## 15. Restarts: When Must the Partitioning Strategy Stay Fixed?

In partitioning, restarts are matched by `JobInstance`, step name, and individual partition metadata. If you change `gridSize`, partition names, or range-splitting logic between restarts, `partition2` may no longer represent the same original slice of data.

For safe restarts:

- Keep partition names stable within the same `JobInstance`.
- Keep slice boundaries and snapshots/watermarks consistent.
- Rely on per-`StepExecution` reader checkpoints and avoid skipping partially committed slices.
- Never start a new run with different identifying `JobParameters` and treat it as a restart.
- When changing split logic is unavoidable, plan a backfill/reprocess or a clean `JobInstance` with data reconciliation.

In remote chunking, individual chunks have no partition names, yet the manager must restore its reader/checkpoint and resolve dispatched chunks lacking consistent replies or metadata. **Never assume a missing reply means the writer never ran.**

### Two Universal Data Rules

1. **Non-overlapping splits** when each business key must run once: partition by half-open intervals `[from, to)` or disjoint inclusive ID ranges.
2. **Idempotent writes:** e.g. `UNIQUE(job_business_id, operation_version)` or conditional updates stable across retries; for webhooks/emails, use idempotency keys or an outbox.

Commit ordering and broker ACKs must be understood for your specific adapter and broker; Spring Batch does not turn request/reply into an automatic distributed transaction.

## 16. Operational Costs: Broker, Repository, and Access Permissions

A well-run distributed architecture needs an operational pipeline beyond worker code.

| Area | Remote Chunking | Remote Partitioning |
| --- | --- | --- |
| Broker load | **Many chunk-level requests/replies** carrying item payloads | Typically **fewer partition-level requests/replies**, tiny payloads |
| Network | Items flow manager → workers | Source items → workers directly; requests carry metadata only |
| Manager CPU/heap | Read/serialize/assemble chunks, track in-flight work | Split partitions, persist metadata, aggregate |
| Worker permissions | May require no direct source-DB read access | Typically requires source read access |
| `JobRepository` | Manager metadata and reader state | Many `StepExecution`/`ExecutionContext` rows; workers update state |
| Security | Protect item payloads in broker/queues, TLS/ACLs | Protect metadata + DB credentials on workers |
| Monitoring | Item/chunk rates, request/reply queues, correlation | Partition statuses, skew, worker health, repo load |
| Backpressure | In-flight requests, queue depth, reply waits, worker concurrency | Active partitions, task queues/rejections, broker/workers |
| Recovery paths | Chunk replay, lost replies, idempotency | Retry/restart `StepExecution`, stragglers, stale executions |

If running a broker is costly or sensitive item payloads should not sit in message queues, local partitioning reduces operational complexity whenever a single host has headroom. Conversely, if workers are barred from accessing the source DB by security policy, remote chunking aligns better with access boundaries than remote partitioning.

**Never overlook compliance:** when shipping full items through a broker, evaluate PII exposure, retention/DLQs, encryption, logging, converter trusted types, and worker access controls.

## 17. Measuring Bottlenecks Before Choosing a Pattern

Metrics to collect for both options:

| Metric | Remote Chunking | Partitioning |
| --- | --- | --- |
| Read throughput | Manager `ItemReader`; items/s | Sum of `readCount`/s across `StepExecution`s and source DB |
| Request throughput | Chunk messages/s, bytes/s, P95 payload | Partition dispatches/s, `StepExecution` creation latency |
| Worker duration | Chunk duration P95/P99 | Partition duration P95/P99, tail latency |
| Backlog | Request/reply queue depth and oldest age | Queued/running partitions, task queue or worker availability |
| Errors | Chunk failures/redeliveries/lost replies | Failed partitions, retries/restarts, stale `StepExecution`s |
| `JobRepository` | Manager counters/step status | Per-partition counters and statuses |
| Source DB | Query P95, pool pending, CPU, IOPS | Combined impact of concurrent readers: indexes, locks, I/O |
| Target DB | Writer throughput, lock waits, API 429s | Per-partition writer throughput, lock waits, API 429s |
| End-to-end | Job duration, completed business keys | Job duration, completed business keys |

A common measurement mistake: counting only chunks workers reported as successful while ignoring read counts and DB output—or counting `COMPLETED` partitions without reconciling actual target rows. Always measure **business output**, missing/duplicate items, and failure recovery time.

### SQL to Inspect Partition Status (Default Metadata Schema)

```sql
SELECT
    STEP_EXECUTION_ID,
    STEP_NAME,
    STATUS,
    READ_COUNT,
    WRITE_COUNT,
    COMMIT_COUNT,
    ROLLBACK_COUNT,
    START_TIME,
    END_TIME,
    LAST_UPDATED
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
ORDER BY STEP_EXECUTION_ID;
```

This query is handy for inspecting individual partitions in a job; partitioned step names typically carry suffixes. In remote chunking you generally see only the manager step—**not one `StepExecution` per chunk request**—so this SQL cannot count in-flight chunks; check messaging metrics and correlation too.

**Never treat `LAST_UPDATED` as a real-time heartbeat** for every worker. A long chunk or transaction may delay metadata updates, while a crashed worker leaves stale timestamps behind; combine logs, thread dumps, broker metrics, and DB checks.

## 18. Architecture Decision Questionnaire

Use this workflow during design reviews:

```mermaid
flowchart TD
    A["Workload needs scaling?"] --> B{"Can one reader thread meet the SLA?"}
    B -->|"No"| C{"Splittable into independent ranges/files?"}
    C -->|"Yes"| D["Benchmark partitioning, local or remote"]
    C -->|"No"| E["Optimize reads, snapshots, indexes, or reduce workload"]
    B -->|"Yes"| F{"Is processor/writer much heavier than messaging cost?"}
    F -->|"Yes"| G{"Compact payloads and enough broker/target capacity?"}
    G -->|"Yes"| H["Benchmark remote chunking"]
    G -->|"No"| I["Try local/remote partitioning or reference messages"]
    F -->|"No"| J["Try simple chunk step or local execution"]
    D --> K["Choose by throughput, restartability, and cost"]
    E --> K
    H --> K
    I --> K
    J --> K
```

Quick decision table:

| Question | Favors Remote Chunking | Favors Partitioning |
| --- | --- | --- |
| Is a single reader thread fast enough? | Yes | No, or multiple readers needed |
| Are processor/writer heavier than reader? | Clearly yes | Both reader and processor may be heavy |
| Can workers read the source directly? | Not required | Required for remote partitioning |
| Are item payloads large? | Less attractive | Usually better when shipping only metadata |
| Does data split cleanly by range/file? | Not required on manager | Recommended |
| Need per-slice checkpoints/metrics? | Not its main strength | Yes |
| Does source DB handle concurrent queries? | Less reliant on multiple readers | Critical prerequisite |
| Want minimal distributed infrastructure? | No | Local partitioning can be simpler |
| Able to operate a request/reply broker? | Required | Remote partitioning usually needs one; local does not |

Attach **measured evidence** beside each choice. Saying "partitioning has 10 workers so it must be faster" is insufficient for architectural sign-off.

## 19. Common Pattern-Selection Mistakes

1. **Manager reader is choked yet scaling remote chunk workers:** request queue starves and workers sit idle.
2. **Switching to remote partitioning when source DB is already saturated:** concurrent readers fight over I/O and indexes, dropping throughput.
3. **Confusing chunk size with grid size:** chunk size batches items; grid size hints partition count.
4. **Shipping huge BLOBs inside `ChunkRequest`:** broker, network, and heap bottleneck immediately.
5. **Writing a custom chunk consumer without standard `ChunkResponse`:** manager cannot aggregate outcomes.
6. **Using `TaskExecutorPartitionHandler` expecting remote workers:** that handler runs partitions inside the same JVM.
7. **Treating every chunk request as a `StepExecution`:** misjudging checkpoints and restart state.
8. **Forgetting each partition has its own reader:** accidentally sharing a mutable singleton reader, duplicating or dropping items.
9. **Splitting ID ranges equally despite heavy skew:** one partition drags out the entire job.
10. **Treating broker ACK as proof of DB commit:** replays trigger duplicate side effects.
11. **Changing partition names/ranges on restart:** old checkpoints no longer match slices.
12. **Skipping lost-reply and worker-crash tests:** misjudging data consistency.
13. **Never comparing local vs. remote:** adding a broker and worker JVMs when one host still had headroom.
14. **Measuring only processor throughput:** ignoring source DB, writer, `JobRepository`, tail latency, and startup.
15. **Unbounded concurrency:** exhausting connection pools and API quotas while spiking rollbacks.

## 20. Practice Exercise: Choosing Between Remote Chunking and Partitioning

A job has **3,600,000 items** with a **30-minute** deadline. Rows have an ID key supporting disjoint range splits.

Measured figures under representative load:

| Component | Measured Result |
| --- | ---: |
| Single reader on manager | 1,000 items/s |
| Solo worker process/write | 250 items/s/worker |
| Source DB aggregate with multiple readers | 2,700 items/s sustained |
| Target database | 2,500 items/s sustained |
| Broker remote chunk request capacity | ~4,000 items/s equiv. |
| 10 partition workers doing read+process+write concurrently | 220 items/s/worker |
| Serialized item size | 6 KB/item |
| Planned remote chunking chunk size | 200 items |

**Q1.** What is the minimum required throughput?

\[
R_{\mathrm{required}}=
\frac{3,600,000}{30\times60}=2,000\text{ items/s}
\]

**Q2.** Will remote chunking with 10 workers meet the SLA?

Ideal worker capacity is `10 × 250 = 2,500 items/s`, yet the manager reader caps at **1,000 items/s**, making minimum payload duration:

\[
3,600,000 / 1,000 = 3,600\text{ seconds} = 60\text{ minutes}
\]

Misses the SLA. Scaling workers from 10 to 20 cannot overcome the manager read limit.

**Q3.** Is partitioning with 10 concurrent workers viable?

Measured model:

\[
R_{\mathrm{partition}}=
\min(10\times220,2,700,2,500)
=2,200\text{ items/s}
\]

Ideal payload duration:

\[
3,600,000 / 2,200 \approx 1,636\text{ seconds}
\approx 27.3\text{ minutes}
\]

Potentially meets 30 minutes, leaving only ~**2.7 minutes** for startup/metadata, skew, retries, and tail latency. Must benchmark end-to-end and verify headroom before committing.

**Q4.** Total remote chunk request payload for 3.6 million 6 KB items?

\[
3,600,000 \times 6,000 = 21.6\text{ GB}
\]

Roughly `3,600,000 / 200 = 18,000` request chunks before replies and overhead; partitioning ships range metadata instead of full item payloads over the broker.

**Q5.** What if source DB capacity drops to 1,400 items/s due to another concurrent system?

Remote partitioning may also miss the SLA because aggregate reader throughput is insufficient. Optimize the source, adjust schedules, add caching/snapshots, adopt incremental loads, or increase source capacity.

**Q6.** If a worker finishes writing and the reply is lost, do either patterns guarantee zero duplicate writes?

No. You must review protocols/metadata and writer idempotency, preserve business keys/versions, and test failure windows before production.

## 21. Safe and Accurate Implementation Checklist

- [ ] Clearly distinguished whether comparing remote chunking against **local** or **remote partitioning**.
- [ ] Identified where `ItemReader` runs and where `ExecutionContext` is created in the chosen model.
- [ ] Measured reader throughput, CPU/DB I/O, worker throughput, message payloads, broker, and target.
- [ ] Calculated SLA-required throughput with headroom for retries and backlogs.
- [ ] Kept `gridSize` (partition count hint) distinct from `chunkSize` (items per commit/request).
- [ ] Shipped item payloads through the broker only when size, latency, and cost are acceptable.
- [ ] Configured disjoint ranges/files/tenants in partitioning with `StepExecution`-context readers.
- [ ] Enforced snapshots/watermarks, deterministic sort keys, and late-arrival handling on source data.
- [ ] Isolated or ensured thread safety for readers, processors, and writers under actual concurrency.
- [ ] Designed writer invariants/idempotency for retries, redeliveries, post-commit crashes, and lost replies.
- [ ] Collected `JobRepository`, broker, worker, and source/target metrics sufficient to verify state.
- [ ] Tested restarting the same `JobInstance` while keeping partition names and ranges stable.
- [ ] Benchmarked local vs. remote on identical workloads and load conditions.
- [ ] Never manually mutated metadata statuses to bypass recovery diagnostics.
- [ ] Tested worker crashes, manager crashes, broker outages, and source DB throttling.

## 22. References

- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): multi-threaded steps, parallel steps, remote chunking, and partitioning patterns.
- [Spring Batch Reference — Externalizing Batch Process Execution](https://docs.spring.io/spring-batch/reference/spring-batch-integration/externalizing-execution.html): request/reply in Spring Batch Integration.
- [Spring Batch Reference — Partitioning](https://docs.spring.io/spring-batch/reference/scalability.html#partitioning): manager/worker, `Partitioner`, `StepExecution`, and partition handlers.
- [Spring Batch API — Partitioner](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/partition/support/Partitioner.html): `partition(int gridSize)` contract.
- [Spring Batch 5.2 API — RemoteChunkingManagerStepBuilder](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/chunk/RemoteChunkingManagerStepBuilder.html): manager reading, chunking, and sending.
- [Spring Batch 5.2 API — RemoteChunkingWorkerBuilder](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/chunk/RemoteChunkingWorkerBuilder.html): worker processing/writing and replies.
- [Spring Batch 5.2 API — RemotePartitioningManagerStepBuilder](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/partition/RemotePartitioningManagerStepBuilder.html): manager dispatching partition execution requests.
- [Spring Batch Reference — Late Binding of Job and Step Attributes](https://docs.spring.io/spring-batch/reference/step/late-binding.html): `@StepScope` and `ExecutionContext`.
- [Spring Batch Reference — JobRepository](https://docs.spring.io/spring-batch/reference/job/configuring-repository.html): metadata, execution state, and restarts.
- [Spring Integration Reference](https://docs.spring.io/spring-integration/reference/): adapters, brokers, routing, request/reply, and message handling.

> **Key takeaway:** **Remote chunking distributes the processing/writing of manager-read items; partitioning distributes step executions themselves and can also scale reading.** To pick the right option, locate the true bottleneck: reader, broker/network, processor, writer, or source/target DB. Choose remote chunking when the manager reads fast and payloads are compact; choose local or remote partitioning when data splits into independent ranges and multiple readers/`StepExecution`s are needed. Both are safe only once transactions, thread safety, checkpoints, retry/restart, and idempotency are verified against realistic workloads.
