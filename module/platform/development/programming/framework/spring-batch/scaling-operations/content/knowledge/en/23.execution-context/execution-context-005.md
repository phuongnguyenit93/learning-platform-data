# Persisting State Between Chunks Using ExecutionContext in Spring Batch

A Spring Batch job can process millions of records over hours. If a worker fails on the 800,001st item, the system should neither blindly restart from the first item nor skip data that was not successfully written. **Progress recovery** requires state persisted durably at a **valid commit boundary**. In Spring Batch, the central mechanism for this is `ExecutionContext` paired with the `ItemStream` contract and `JobRepository`.

This lesson belongs to the **ExecutionContext** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The module focuses on scaling Spring Batch for large data workloads using multi-threaded steps, parallel steps, partitioning, and distributed models, while measuring bottlenecks, ensuring thread safety, handling retry/restart, and operating jobs within real resource constraints.

**Direct topic:** *Persisting state between chunks* — explaining what data is stored, when it is persisted, what happens upon rollback or crash, and why correct checkpointing also depends on transactions, readers, writers, input stability, and parallel execution configuration.

After this lesson, you will be able to:

- Distinguish Step-level and Job-level `ExecutionContext` from `JobParameters` and `StepExecution` counters.
- Explain the `ItemStream.open()`, `read()`, `update()`, and `close()` lifecycle inside a chunk-oriented Step.
- Understand checkpoint persistence timing relative to transaction commits and analyze failure windows.
- Build a stateful reader capable of recovering after restart, or configure a standard reader with `saveState(true)`.
- Avoid missing or duplicate records in multi-threaded Steps, local/remote partitioning, and remote chunking.
- Design tests for rollback, stop, crash, and output data reconciliation.

## 1. What is ExecutionContext?

`ExecutionContext` is a key–value store managed by Spring Batch to hold **persistable and recoverable execution state**. It is neither a distributed cache for entire datasets nor a message queue. Instead of storing individual items, you typically store minimal metadata, such as:

```text
reader.orders.current.count = 1200
reader.orders.last.id       = 83500
range.startId               = 80001
range.endId                 = 100001
input.snapshotId            = B2026-11
```

The keys above are application examples; actual reader keys set by Spring Batch or specific implementations may differ. Once progress is persisted through `JobRepository`, a restart can use the context to open the reader at the corresponding position.

**Distinguishing in-RAM data from durable data:**

- Calling `executionContext.putLong("lastId", 83500)` only **modifies the context object currently in memory** and marks it as dirty.
- For state to survive a JVM crash, `JobRepository` must **persist** the context according to the Batch lifecycle.
- In a standard chunk Step, Spring Batch invokes `ItemStream.update(...)` and saves the Step `ExecutionContext` at managed commit points.
- If an application keeps a `lastSeenId` variable on its own without feeding it into the proper `ItemStream`/metadata lifecycle, that variable **does not become a checkpoint**.

**Core principle:** *Read* does not mean *completely processed*, and *having executed a SQL statement* does not mean *committed*. A checkpoint must represent a recoverable progress boundary, not the highest number ever seen.

## 2. Two Different ExecutionContexts

| Scope | Retrieved From | Typical Contents | Typical Persistence Timing |
| --- | --- | --- | --- |
| **StepExecutionContext** | `stepExecution.getExecutionContext()` | Reader cursor/page/offset, checkpoint keys, partition bounds, writer state | At chunk commit points and framework-managed Step lifecycle milestones |
| **JobExecutionContext** | `jobExecution.getExecutionContext()` | Data shared across Steps, global version/snapshot, references to prior Step results | When the framework updates JobExecution metadata, typically at Step boundaries |
| **JobParameters** | `jobExecution.getJobParameters()` | Launch inputs such as `batchId`, date, job type, identifying parameters | Parameters for the run/`JobInstance`; not meant for continuous checkpoint updates |

Pay special attention: **never use JobExecutionContext to update progress after every item**. Reader checkpoints belong to **StepExecution** state; in partitioning, each worker `StepExecution` has its own context.

### Data Structure Example

```mermaid
flowchart TB
    JI["JobInstance\nbatchId=B2026-11"] --> JE["JobExecution"]
    JE --> JCTX["JobExecutionContext\nsnapshotVersion=v3"]
    JE --> S1["StepExecution: extract"]
    JE --> S2["StepExecution: transform"]
    S1 --> E1["StepExecutionContext\nfile position / reader state"]
    S2 --> E2["StepExecutionContext\nrange / page / cursor state"]
    S1 --> REPO[("JobRepository")]
    S2 --> REPO
    JCTX --> REPO
```

With partitioning, the manager creates multiple worker `StepExecution`s; each worker gets an `ExecutionContext` containing its own slice of work. Partition names must remain stable so the restart mechanism can reattach persisted contexts to **the exact same logical work**, not an arbitrary worker thread.

## 3. Lifecycle of a Chunk and When State Is Saved

A chunk-oriented Step follows a simplified cycle like this:

```mermaid
sequenceDiagram
    participant STEP as Chunk Step
    participant TX as TransactionManager
    participant READER as ItemStreamReader
    participant WRITER as ItemWriter
    participant STREAM as ItemStream.update
    participant JR as JobRepository
    participant DB as Target Database
    STEP->>READER: open(stepExecutionContext) before processing
    loop Each chunk
        STEP->>TX: Begin chunk transaction
        loop Until commit interval or EOF
            STEP->>READER: read()
            READER-->>STEP: item or null
        end
        STEP->>WRITER: write(Chunk)
        WRITER->>DB: DML inside transaction if resource matches
        STEP->>STREAM: update(stepExecutionContext)
        STREAM-->>STEP: Write checkpoint into in-RAM context
        STEP->>JR: Persist StepExecution/ExecutionContext per lifecycle
        STEP->>TX: Commit chunk transaction
    end
    STEP->>READER: close()
```

This diagram models **typical chunk processing**; it does not prescribe the exact internal ordering of every listener/reader, nor guarantee that all JDBC resources share a single transaction. Certain fault-tolerance behaviors, buffering, transaction queues, and metadata updates vary by configuration.

### Checkpoint Point vs. Commit

In a normal chunk, `ItemStream.update(...)` is called by the framework **before commit** to capture state to save, and metadata is updated within the appropriate transaction/repository flow. If target data and metadata participate in **one genuine DB transaction**, their atomicity can be protected on commit.

However, if `JobRepository` uses DB-A while the writer writes to DB-B in two independent local transactions, there is **no automatic atomic guarantee between metadata and output**. Scenarios to handle:

- DB-B commits output, yet checkpoint persistence in DB-A fails: a restart may re-read/re-write items.
- Checkpoint is persisted asynchronously or out of sync with output: risk of skipping data if logic/transactions are misconfigured.
- Network error during commit: the client may not know whether the DB committed or not.

Therefore, **`ExecutionContext` cannot replace an idempotent writer and data reconciliation**. Checkpointing and transactions work together; checkpointing is not an insurance policy independent of data design.

## 4. Concrete Example: Reading 1,000 Items, Chunk Size 100

Suppose a job processes inputs with IDs 1–1,000, where each input produces exactly one output. With chunk size 100:

| Event | Reader Has Read Up To | Chunks Committed | Expected Checkpoint After Commit |
| --- | ---: | --- | ---: |
| Job starts fresh | 0 | None | 0 |
| Chunk 1 completes | 100 | 1–100 | 100 |
| Chunk 2 completes | 200 | 101–200 | 200 |
| Chunk 3 reads to 300 but writer fails | 300 | Chunk 3 rolls back | **200** if metadata aligns with boundary |
| Job stops after error | In-memory state may be 300 | Output 1–200 remains committed | Last durable state is 200 |
| Job restarts | Reader opens from prior checkpoint | Reprocesses 201–300 then continues | Advances on commit |

This table is a **position-based checkpoint model** assuming stable input and a properly designed reader. It does not mean the reader automatically “rewinds its RAM position” whenever SQL rolls back. Within the same Step attempt, Spring Batch's buffering/retry/rollback machinery may retain or replay items depending on reader type and fault-tolerant policy; upon **restarting the StepExecution**, `open(...)` uses the persisted checkpoint.

### Why Is `lastSeenId` Dangerous?

If a processor saves `lastSeenId = 300` as soon as it sees item 300 while chunk 3 has not committed yet, and the process restarts and reads from 301, the entire range 201–300 risks **being skipped**. A checkpoint is not defined by “seen”, but by **completed at a recoverable commit point**.

Conversely, if the checkpoint remains 200 while part of 201–300 already committed to another resource, a restart will re-read those items. That is why the writer must handle replays without corrupting business state.

## 5. The ItemStream Contract: open, update, close

Spring Batch uses the `ItemStream` interface for stateful components, exposing these methods:

```java
public interface ItemStream {
    void open(ExecutionContext executionContext)
            throws ItemStreamException;

    void update(ExecutionContext executionContext)
            throws ItemStreamException;

    void close() throws ItemStreamException;
}
```

This shows the API shape to explain the contract; in a real project, import types from `org.springframework.batch.item` matching your Spring Batch version.

- **`open(context)`:** initializes resources and restores persisted state, or starts from the initial position when the key is absent from the context.
- **`read()`:** returns the next item; may mutate **in-RAM** state (offset, line number, cursor).
- **`update(context)`:** places checkpoint state into the framework-managed context. This is not the place to invoke `JobRepository` manually at arbitrary times.
- **`close()`:** releases file handles, cursors, or resources when the lifecycle ends. It does not replace a commit.

If a stateful reader/writer only implements `ItemReader`/`ItemWriter`, the framework **has no way to know it must call `open/update/close`** for that state. Use `ItemStreamReader<T>` or `ItemStreamWriter<T>` whenever both item handling and state lifecycle are required.

**Register components properly:** a reader/writer passed directly to the Step builder that implements `ItemStream` is normally auto-detected; if a delegate is hidden inside an adapter/composite or a bean proxy hides the interface, you may need explicit `.stream(...)` registration or a sufficiently specific return type. Otherwise, your code has `update()` implemented yet the lifecycle never runs, causing restarts to read from the beginning.

## 6. Writing a Checkpointed Reader to See How It Works

The following example uses an **immutable, finalized** list of items to focus on state persistence. This is a pedagogical example, **not a production reader for large datasets**.

### 6.1. Simple Reader with a Position Pointer

```java
import java.util.List;
import java.util.Objects;

import org.springframework.batch.item.ExecutionContext;
import org.springframework.batch.item.ItemStreamReader;

public final class ListCheckpointReader<T>
        implements ItemStreamReader<T> {

    private final List<T> snapshot;
    private final String positionKey;
    private int nextIndex;

    public ListCheckpointReader(
            String name, List<T> snapshot) {
        Objects.requireNonNull(name);
        this.snapshot = List.copyOf(snapshot);
        this.positionKey = name + ".nextIndex";
    }

    @Override
    public void open(ExecutionContext context) {
        nextIndex = context.getInt(positionKey, 0);
        if (nextIndex < 0 || nextIndex > snapshot.size()) {
            throw new IllegalStateException(
                    "Invalid checkpoint: " + nextIndex);
        }
    }

    @Override
    public T read() {
        if (nextIndex >= snapshot.size()) {
            return null;
        }
        return snapshot.get(nextIndex++);
    }

    @Override
    public void update(ExecutionContext context) {
        context.putInt(positionKey, nextIndex);
    }

    @Override
    public void close() {
        // Demo keeps List in RAM; no file/cursor to close.
    }
}
```

**How to read the code:**

1. `positionKey` is namespaced by the reader name, avoiding collisions with other streams.
2. `open(...)` restores `nextIndex` from the context; if the key is missing, it starts at 0.
3. `read()` mutates in-RAM state to advance to the next item.
4. `update(...)` writes the current position into the context at the **checkpoint boundary** invoked by the framework.
5. `close()` has no resources to release in this demo.
6. **`snapshot` must be immutable** across restarts: if items are inserted/deleted/reordered in the list, `nextIndex=200` will point to different items.
7. **Not thread-safe:** if multiple chunk threads call `read()`/`update()` concurrently on the same reader, updates to `nextIndex` will race. Do not use this reader in a multi-threaded chunk Step without redesigning concurrency and checkpointing.

Likewise, simply adding `synchronized read()` does not prove restarts are safe when **chunk commit order differs from read order**. A single pointer only reports “how far reading got”, not which items belong to uncommitted chunks.

### 6.2. Unit Test for Restoring from Context

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.batch.item.ExecutionContext;

class ListCheckpointReaderTest {

    @Test
    void restoresPositionFromCheckpoint() {
        var context = new ExecutionContext();
        var first = new ListCheckpointReader<>(
                "ordersReader", List.of("A", "B", "C"));

        first.open(context);
        assertEquals("A", first.read());
        assertEquals("B", first.read());
        first.update(context);
        first.close();

        var restarted = new ListCheckpointReader<>(
                "ordersReader", List.of("A", "B", "C"));
        restarted.open(context);

        assertEquals("C", restarted.read());
        assertNull(restarted.read());
        restarted.close();
    }
}
```

This test proves `open/update` can restore **from the same in-memory context object**. **It does not prove `JobRepository` persisted the context to a database**, does not verify rollbacks, and does not simulate crashes. You need an integration test running a real Job against a durable repository.

### 6.3. Wiring the Reader into a Step

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemWriter;
import org.springframework.context.annotation.Bean;
import org.springframework.transaction.PlatformTransactionManager;

@Bean
public Step demoCheckpointStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ListCheckpointReader<String> demoReader,
        ItemProcessor<String, String> processor,
        ItemWriter<String> writer) {

    return new StepBuilder("demoCheckpointStep", jobRepository)
            .<String, String>chunk(100, transactionManager)
            .reader(demoReader)
            .processor(processor)
            .writer(writer)
            .build();
}
```

`demoReader`, `processor`, and `writer` are application-supplied beans; this snippet does not include full standalone project configuration. Note that Step/reader names **must remain stable** across restarts; renaming components can prevent old checkpoint keys from being recognized.

## 7. Using Built-in Readers: saveState, name, and Stable Ordering

In production, prefer battle-tested Spring Batch readers such as `FlatFileItemReader`, `JdbcCursorItemReader`, or `JdbcPagingItemReader`, depending on source characteristics. Stateful readers generally expose configuration APIs for `name` and `saveState`.

### JdbcPagingItemReader Example

```java
import javax.sql.DataSource;
import java.util.Map;

import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.database.JdbcPagingItemReader;
import org.springframework.batch.item.database.builder.JdbcPagingItemReaderBuilder;
import org.springframework.batch.item.database.support.PostgresPagingQueryProvider;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;

@Bean
@StepScope
public JdbcPagingItemReader<OrderRow> ordersPagingReader(
        DataSource dataSource,
        @Value("#{jobParameters['batchId']}") String batchId) {

    if (batchId == null || batchId.isBlank()) {
        throw new IllegalArgumentException("Missing batchId");
    }

    var query = new PostgresPagingQueryProvider();
    query.setSelectClause("SELECT id, gross_amount");
    query.setFromClause("FROM staging_orders");
    query.setWhereClause("WHERE batch_id = :batchId");
    query.setSortKeys(Map.of("id",
            org.springframework.batch.item.database.Order.ASCENDING));

    return new JdbcPagingItemReaderBuilder<OrderRow>()
            .name("ordersPagingReader")
            .dataSource(dataSource)
            .queryProvider(query)
            .parameterValues(Map.of("batchId", batchId))
            .pageSize(200)
            .rowMapper((rs, rowNum) -> new OrderRow(
                    rs.getLong("id"),
                    rs.getBigDecimal("gross_amount")))
            .saveState(true)
            .build();
}
```

`OrderRow` is an application-provided domain record/class. For a paging reader, the sort key must be **unique and stable** across the dataset being read; here `id` is assumed unique within each `batchId`. If not, use a composite sort key with sufficient tie-breakers. You also need an appropriate index (typically `(batch_id, id)`), a sound query plan, and a stable data snapshot.

### Distinguishing Configuration Options

| Setting | Purpose | Warning |
| --- | --- | --- |
| `name("ordersPagingReader")` | Namespace for the reader's state keys | Renaming on restart can lose checkpoints |
| `saveState(true)` | Allows the reader to save state into `ExecutionContext` | Framework must actually invoke `ItemStream.update` and persist context |
| `saveState(false)` | Does not persist reader position into context | May be needed in some concurrent designs, but **loses reader-position restartability** |
| `pageSize(200)` | SQL rows per page | **Different from** `chunk(200)`; they do not have to match |
| `@StepScope` | Binds JobParameters/StepExecutionContext when the worker Step starts | Scoped per **StepExecution**, not per thread |

**Do not disable `saveState` merely to mask a concurrency bug and assume the job remains just as restartable.** When disabled, the system must provide an alternative recovery strategy: re-reading the snapshot from the start with an idempotent writer, partitioning by fixed keys, or using a persistent work queue table.

### With FlatFileItemReader

File readers typically require a `name`, a stable file path, and a consistent parser. Line/position-based checkpoints are only meaningful when the file **never changes content, order, or encoding** between restarts. Appending or editing lines near the top of a file can cause line-number checkpoints to point to the wrong records.

## 8. When Does the Framework Persist Step ExecutionContext?

This is the core difference between *updating an object* and *persisting state*.

```java
ExecutionContext context =
        stepExecution.getExecutionContext();

context.putLong("lastCommittedId", 5000L);
```

This code only modifies the in-memory context. `ExecutionContext` tracks a dirty flag when mutated, which lets the repository layer know persistence is required, yet **calling `put` does not equal committing to the database**. Spring Batch must execute the `StepExecution`/`ExecutionContext` update according to the proper lifecycle.

In a properly configured chunk-oriented Step, `ItemStream` readers/writers use `update(...)` at framework-controlled checkpoint points. With custom code writing state into the context inside a listener or service, you must know clearly:

- Is the callback invoked **before or after** the transaction commits?
- Will the new field actually be persisted on the next metadata update?
- If the callback throws an exception, what state gets saved?
- If using the Job-level context instead of Step-level, persistence timing may not align with per-chunk checkpoints.
- If the metadata repository uses a different transaction than the writer, are context and output updates atomic?

**Do not call `JobRepository.updateExecutionContext(...)` manually after every item** “just to be safe”: it increases I/O, induces lock contention, and can persist state before the corresponding business data commits. Let the framework manage commit points or design custom checkpointing with explicit transaction boundaries.

## 9. What State Should Go into ExecutionContext?

| Should Store | Should Not Store | Reason |
| --- | --- | --- |
| Reader position, last committed key per contract | Millions of full input items | Context is metadata, not a data lake |
| File name/URI and checksum/snapshot version | `InputStream`, JDBC `Connection`, `ResultSet` | Open resources cannot safely resume after process restart |
| Partition `startId`/`endId`/`bucketId` | Spring beans, threads, executors, lock objects | Non-persistent / incompatible with serializers |
| Locked source timestamp/watermark | `LocalDateTime.now()` changing on every run as a checkpoint | Values must be reproducible |
| A few carefully managed checkpoint counters | Unsynchronized mutable singleton counters | Shared state causes races under concurrency |
| Strings/numbers/serializer-supported types | Credentials, access tokens, sensitive data | Security exposure and metadata bloat |

`ExecutionContext` can hold objects supported by the configured serializer, yet **never assume any custom class is serializable, upgrade-compatible, or safe across every JobRepository**. In Spring Batch 5.x, serializer choices and storage formats may differ from earlier versions; prefer primitives, Strings, and simple structures with explicit schema/versioning if custom objects are used.

### Key Naming and Collisions

Two readers both writing `position` into **the same StepExecutionContext** can overwrite each other:

```java
// Prone to collision if multiple streams share the same context:
context.putInt("position", nextIndex);

// Better: namespace by a stable component name:
context.putInt("ordersReader.nextIndex", nextIndex);
context.putInt("customersReader.nextIndex", customerIndex);
```

Namespace names must remain stable across restarts and distinct between streams in the same Step. Built-in readers typically use their `name` to prefix state keys; when using multiple readers or delegates, verify the actual contract.

**Never store uncommitted state under a key and use it as a checkpoint on restart.** Calling a key `lastCommittedId` when it actually holds `lastSeenId` does not fix the underlying design flaw.

## 10. State and JobRepository Transactions

Consider a Step using `DataSourceTransactionManager` for its writer alongside a JDBC `JobRepository`.

### Same Database, Resources Participating in the Same Transaction

When the chunk transaction wraps both output DML and checkpoint updates in a single DB transaction, a successful commit keeps output data and progress metadata consistent at commit time. When the transaction rolls back, both sets of changes roll back together.

This is one reason the chunk transaction model works cleanly in single-database deployments. **Never blindly assume every JDBC bean shares one transaction**, however: connections, datasources, and transaction managers must actually align; callbacks or services annotated with `REQUIRES_NEW` can break that assumption.

### Different Databases, Resources, or Message Queues

```mermaid
flowchart TB
    C["Chunk #12"] --> W["Writer writes to DB-B"]
    C --> JR["JobRepository persists context in DB-A"]
    W --> COMMITB["DB-B commits"]
    JR --> COMMITA["DB-A commits"]
    COMMITB --> RISK["Two local transactions\nare not automatically atomic"]
    COMMITA --> RISK
    RISK --> REC["Idempotent writer +\nreconciliation + retry/restart"]
```

If DB-B commits while DB-A fails to save the checkpoint, a restart may re-write the chunk. Conversely, if a custom design persists a checkpoint before output is truly durable, a restart may skip items. No simple tweak to `ExecutionContext` solves atomicity across two separate local transactions.

XA/JTA can be considered when architecture and infrastructure allow, though operational complexity and overhead are higher. In many pipelines, **at-least-once processing with idempotent output** and reconciliation is the pragmatic strategy.

### Uncertain State at Commit Time

A connection failure occurring right during commit can leave the client unsure whether the DB server committed or not. Never assume every `SQLException` at commit means a guaranteed rollback; inspect the DB by business key and metadata before deciding on a safe restart.

## 11. Running the Same StepExecution on Multiple Threads: Risk of Corrupt Checkpoints

In a **multi-threaded Step**, multiple chunk tasks run concurrently while sharing **one StepExecution** and typically **one StepExecutionContext**. Many readers hold mutable cursors/offsets and do not support concurrent access.

Hypothetical failure scenario:

```text
Worker A: reads items 1..100, processes slowly, not yet committed
Worker B: reads items 101..200, processes fast, COMMIT succeeds
Single checkpoint: position=200
Worker A: ROLLS BACK then JVM crashes
Restart: starting from position=200 -> items 1..100 are skipped
```

This is a counterexample to the claim **“making the reader synchronized guarantees safe restarts”**:

- A mutex around `read()` prevents two threads from grabbing the same item at read time.
- It **does not make commit order match read order**.
- A single cursor checkpoint cannot represent which items committed when chunks finish out of order.
- `@StepScope` does not create a separate reader per thread within the same `StepExecution`.

Some implementations/adapters restrict concurrency or add specialized safeguards, so always verify the contract of the actual reader, Step builder, and Spring Batch version rather than trusting a “thread-safe” label.

### Safer Strategies

1. **Sequential Chunk Step:** when the reader cursor is stateful and strong restartability is required, this is the easiest baseline to prove correct.
2. **Partitioning by key/range/hash:** creates independent worker `StepExecution`s, each with its own reader and checkpoint.
3. **Stateful durable work queue:** e.g., a work-items table with unique keys and transactional leases to hand out items, rather than checkpointing via a single shared offset.
4. **Stateless/idempotent reread:** disable position saving, re-read the snapshot on every restart, and rely on business keys to skip already-written outputs, accepting the extra I/O.
5. **Verified commit-order tracking:** if multi-threaded chunks are strictly required, implement a proven progress/dedup algorithm under concurrent commits rather than just scaling up `TaskExecutor`.

## 12. Partitioning: Each Worker Gets Its Own ExecutionContext

Partitioning generally isolates progress far more cleanly than sharing one stateful reader across a multi-threaded Step.

```mermaid
flowchart TD
    M["Manager PartitionStep"] --> P["Partitioner"]
    P --> A["workerStep:range-000\nExecutionContext: [1,2501)"]
    P --> B["workerStep:range-001\nExecutionContext: [2501,5001)"]
    P --> C["workerStep:range-002\nExecutionContext: [5001,7501)"]
    A --> A1["Reader A separate checkpoint"]
    B --> B1["Reader B separate checkpoint"]
    C --> C1["Reader C separate checkpoint"]
    A1 --> D["Target DB"]
    B1 --> D
    C1 --> D
```

The **Manager `Partitioner`** builds `Map<String, ExecutionContext>`; keys are work unit names and values carry input slice metadata. Spring Batch binds each context to its corresponding worker `StepExecution`. Each worker's `ItemStream` saves its own reader state into its context at commit points.

Conditions for accurate restarts:

- Partition names remain stable across the same `JobInstance`.
- Partition name → data range mapping **never changes arbitrarily** on restart.
- Input snapshot and bucketing/range algorithm are locked down.
- The `@StepScope` reader uses the **worker StepExecution's** context, not the manager's context.
- Each worker processes chunks sequentially if its stateful reader does not support concurrency.
- The writer is idempotent and partitions never write overlapping business keys.

### Example Partitioner Populating Contexts

```java
import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;

public final class OrdersRangePartitioner implements Partitioner {

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        Map<String, ExecutionContext> result = new LinkedHashMap<>();

        var p0 = new ExecutionContext();
        p0.putLong("startId", 1L);
        p0.putLong("endId", 2501L);
        result.put("range-000", p0);

        var p1 = new ExecutionContext();
        p1.putLong("startId", 2501L);
        p1.putLong("endId", 5001L);
        result.put("range-001", p1);

        return result;
    }
}
```

This example hardcodes two ranges **to illustrate the context mechanism**; `gridSize` is unused here, so it is not a general-purpose `Partitioner` for arbitrary datasets. In production, generate the plan from a snapshot, guarantee full disjoint coverage, and keep the plan stable across restarts.

Late-bound worker reader:

```java
@Bean
@StepScope
public JdbcPagingItemReader<OrderRow> partitionReader(
        DataSource dataSource,
        @Value("#{jobParameters['batchId']}") String batchId,
        @Value("#{stepExecutionContext['startId']}") Long startId,
        @Value("#{stepExecutionContext['endId']}") Long endId) {

    // Validate startId/endId and build a range query with a unique sort key.
    // Each worker StepExecution receives its own stateful bean.
    return createReaderForRange(dataSource, batchId, startId, endId);
}
```

This snippet is an **illustrative skeleton**; `createReaderForRange` is an application-implemented helper that must return a reader obeying the `ItemStream` contract. It is not a standalone runnable snippet. What matters is how `StepExecutionContext` values enter the reader: scoped per `StepExecution`, not per thread.

## 13. Remote Partitioning and Remote Chunking: Where Does Context Live?

| Pattern | Reader and Checkpoint | Critical `ExecutionContext` | Common Mistake |
| --- | --- | --- | --- |
| Sequential Chunk Step | Reader in Step; checkpoint on commit | That Step's `StepExecutionContext` | Input mutates, or custom `ItemStream` not registered |
| Multi-threaded Step | Multiple chunk threads may share reader | One shared `StepExecutionContext` | Races and out-of-order commits |
| Local partitioning | Reader in worker Step in same JVM | **One context per partition `StepExecution`** | Partition mapping changes between restarts |
| Remote partitioning | Reader in worker JVM | Worker `StepExecutionContext`, `JobRepository` per architecture | Context/file/path not resolvable on worker |
| **Remote chunking** | **Manager reads and splits chunks** | Manager `StepExecutionContext` holds reader state | Assuming chunk worker has its own reader/`StepExecutionContext` |

In typical remote chunking, workers receive a `ChunkRequest` containing items and run the processor/writer; they do not inherently own a source-reading `StepExecution` like a remote partition worker. Therefore, **the reader's checkpoint lives on the manager**. Workers must handle redelivered requests idempotently because DB commits and broker replies/acks are not automatically atomic.

### Message Redelivery Is Not a Checkpoint

A broker can redeliver a message that a worker already processed after committing to the DB but before sending an ack or reply. The manager's `ExecutionContext` may not have recorded chunk completion yet. That is why **business keys and idempotent outputs** are mandatory; never rely solely on message IDs or `JobExecutionId` to prevent duplicates across restarts.

## 14. Relationship Between Retry, Skip, Rollback, and State

Four distinct mechanisms:

| Mechanism | What Framework / App Does | Impact on Checkpoint |
| --- | --- | --- |
| **Rollback** | Reverts DML participating in the current transaction | Uncommitted state must not be treated as durable progress |
| **Retry** | Re-attempts a failed operation within limits | Items/callbacks may run multiple times before commit |
| **Skip** | Drops a bad item per configured fault-tolerant policy | Checkpoints of recovered chunks must align with skip policy |
| **Filter** | `ItemProcessor` returns `null` | Item is not written, yet counts as validly read/processed |
| **Restart** | Restores from persisted `JobRepository`/`ExecutionContext` | Valid only if reader, snapshot, and writer obey the contract |

On writer failures, the fault-tolerant framework may roll back and re-scan items individually to isolate skippable ones; never assume skips skip rollbacks. During retries or rollbacks, `ItemReader.read()` may be invoked again or buffered items replayed depending on configuration. Therefore, **never track reader state based on listener invocation counts**; follow the `ItemStream` contract and test with your exact fault-tolerance settings.

### When a Processor Has Side Effects

If a processor calls an email API for 100 items, then the DB writer fails and the chunk rolls back, a retry can send the emails a second time. Even an `ExecutionContext` with an exact checkpoint **cannot unsend emails**. Use outboxes, idempotency keys, or compensating patterns; keep processors free of side effects wherever possible.

## 15. When Is State Promoted from Step to Job?

When a small result from Step A is needed by Step B, use `ExecutionContextPromotionListener` or controlled Job-context updates.

For example, Step A completes and stores:

```java
ExecutionContext stepContext =
        stepExecution.getExecutionContext();
stepContext.putString("outputManifest", "s3://bucket/batch-42/manifest.json");
```

After Step A, a promotion listener is configured to copy key `outputManifest` to `JobExecutionContext` so Step B can late-bind it via:

```java
@Value("#{jobExecutionContext['outputManifest']}")
String manifestPath
```

This pattern **shares results between Steps**; it is not meant for saving reader positions after **every chunk**. `ExecutionContextPromotionListener` follows lifecycle and status rules; promotion runs at the appropriate Step boundary. When multiple Steps run in parallel, writing to the shared Job context must be synchronized to prevent races and key collisions.

**Never put a worker partition's mutable checkpoint into a shared Job-context key** updated concurrently by multiple workers; it creates contention and destroys per-partition recovery boundaries.

## 16. State Persistence Policy: Durability, Cost, and Size

Persisting state every chunk adds metadata overhead while bounding how much work must be replayed. For large workloads, weigh the trade-offs:

| Decision | Benefit | Cost / Risk |
| --- | --- | --- |
| Small chunk size | Bounds items replayed after failure | More frequent commits and `JobRepository` updates |
| Large chunk size | Fewer transactions/metadata updates, better JDBC batching | Longer lock/RAM hold, larger chunk replay on failure |
| Compact context | Fast serialization, low DB I/O | Must design keys/snapshots sufficient to reconstruct work |
| Context with large objects | Seems convenient for passing data | Metadata bloat, serializer failures, hard upgrades, data exposure |
| `saveState(true)` | Reader keeps checkpoints | Requires stable inputs and proper `ItemStream` lifecycle |
| `saveState(false)` | Lower reader state overhead, avoids some concurrency pitfalls | Cannot resume mid-input; requires full replay/idempotency strategy |
| Partitioning | Isolated checkpoints per worker | More `StepExecution`s, orchestration overhead, load balancing |

### Replay Estimation Example

A job processes 10 million items in chunks of 1,000. If it crashes right before committing the active chunk, at most roughly **one in-flight chunk** needs to be replayed under a **sequential single-Step model with stable input and proper checkpointing**.

Never apply a “maximum 1,000 replayed items” rule to a multi-threaded Step or remote chunking merely because `chunk` size is 1,000. When multiple chunks are in flight, or across multiple workers, queues, message redeliveries, or non-atomic metadata/outputs, the number of reprocessed items can be **significantly larger** and depends on the state of each unit of work.

## 17. Metrics to Observe to Prove Checkpointing Is Healthy

| Metric / Indicator | Used to Detect |
| --- | --- |
| `readCount`, `writeCount`, `filterCount` | Logical progress within `StepExecution` |
| `commitCount`, `rollbackCount` | Commit cadence and failing transactions |
| `readSkipCount`, `processSkipCount`, `writeSkipCount` | Validly skipped item counts |
| Distance from checkpoint to latest input | Amount of work exposed to replay |
| Serialized `ExecutionContext` size | Metadata bloat or oversized objects |
| `JobRepository` update latency | Metadata/lock bottlenecks |
| Reader latency, SQL cursor/page latency | Slow input I/O or missing indexes |
| Writer latency, DB pool wait, lock wait | Saturated target database |
| `StepExecution` duration and status per partition | Data skew, slow workers, repeated restarts |
| Missing/duplicate items, checksums/totals | End-to-end correctness after retries/restarts |

**A high `readCount` does not mean outputs were committed completely.** The reader may filter/skip; callbacks may replay; the writer may target another resource. Monitor both framework progress and business data reconciliation.

### Tuning Chunk Size

Test the same snapshot with `chunk(100)`, `chunk(500)`, and `chunk(2_000)`, measuring:

- Wall-clock time and committed-item throughput.
- DB commit latency, lock waits, and connection pool usage.
- `JobRepository` write latency and serialized context size.
- Number of replayed items after an injected failure.
- CPU/GC/memory and post-restart reconciliation results.

Increasing chunk size is only one tuning lever. If the reader executes an unindexed query or the target DB is already lock-contended, reducing context-update frequency will not necessarily speed up the whole Job.

## 18. Test Matrix for Persisting State Between Chunks

Use a persistent metadata database (do not substitute an in-memory repository) and a fixed input snapshot. Test routinely with the exact reader and transaction manager used in production.

| Scenario | Fault Injection | What to Verify |
| --- | --- | --- |
| Fresh job, no prior context | Run from start | Reader opens at initial position; context saved after commit |
| Stop after two chunks | Stop at commit boundary | Restart reads only remaining items; no invalid output duplicates |
| Writer fails mid-chunk three | Throw exception after some DML | In-transaction DML rolls back; checkpoint never passes committed work |
| Processor retry succeeds | Transient exception once | No duplicate side effects or outputs |
| Valid processor skip | Invalid business item | Checkpoint remains accurate; `skipCount` and output set match |
| Flip `saveState(false)` | Restart halfway through input | Observe full-reread behavior; idempotent writer handles duplicates |
| Rename reader | Restart after checkpoint | Detect that legacy state key is no longer matched |
| Source file modified | Prepend lines then restart | Test catches non-immutable snapshot |
| Non-unique paging sort key | Multiple rows tie on sort key | Catch missing/duplicate rows after restart |
| Multi-threaded Step | Let later chunk commit before earlier chunk | Verify single-pointer checkpoint can drop items |
| Partition worker failure | One worker commits, another rolls back | Separate checkpoints; only failed partition restarts |
| Remote manager/worker crash | Kill at request/reply boundary | Redelivery + idempotency with zero duplicate effects |
| Output DB differs from repo DB | Crash at commit boundary | Replay possible, reconciliation and idempotent writer succeed |
| Non-serializable object in context | Invoke update/persist | Failure surfaced loudly; never reports false completion |
| Concurrent Steps write Job context | Two Steps update same key | No lost updates / clear ownership defined |
| Restart after upgrade | Test changing serializer/class version | Old context remains readable or migration path works |

### Scenario-Based Integration Test Template

1. Prepare 1,000 input items with deterministic keys and snapshot.
2. Run the Job the first time, injecting a writer failure on an item in the third chunk.
3. Verify `BatchStatus`/`ExitStatus` of the Step and persisted context metadata after failure; verify the output DB contains only committed chunks.
4. Remove the fault, restart **the same `JobInstance`** via the supported API, keeping identifying parameters intact.
5. Verify all 1,000 valid items (excluding explicitly configured filters/skips) appear with exact expected counts and semantics in the DB.
6. Verify the final checkpoint and confirm reprocessed chunk counts stay within architectural bounds.
7. Repeat tests with JVM kills, DB commit timeouts, and a separate `JobRepository` database if production uses that topology.

### Illustrative SQL Reconciliation

```sql
-- Check for inputs missing outputs in the same batch.
-- Directly applicable only if each input must produce one output.
SELECT s.id
FROM staging_orders s
LEFT JOIN processed_orders p
  ON p.batch_id = s.batch_id
 AND p.order_id = s.id
WHERE s.batch_id = :batchId
  AND p.order_id IS NULL;

-- Find outputs absent from the input snapshot.
SELECT p.order_id
FROM processed_orders p
LEFT JOIN staging_orders s
  ON s.batch_id = p.batch_id
 AND s.id = p.order_id
WHERE p.batch_id = :batchId
  AND s.id IS NULL;

-- Verify row counts and total monetary amounts.
SELECT COUNT(*) AS output_count,
       SUM(amount) AS total_amount
FROM processed_orders
WHERE batch_id = :batchId;
```

If processors filter/skip or one input fans out into multiple outputs, adjust queries to reflect business rules. Unique constraints prevent duplicate keys but **do not prove amounts are right**; an upsert can overwrite with a stale or wrong value. Compare against a well-defined baseline/snapshot or checksum.

## 19. Anti-Patterns That Make Checkpoints Unreliable

| Anti-pattern | Consequence | Better Design |
| --- | --- | --- |
| Using a `lastSeenId` variable in processor as checkpoint | Marks uncommitted items as finished | `ItemStream.update` aligned with commit boundaries |
| Writing context after every `read()` and persisting separately | State outruns output; huge metadata I/O | Framework-managed checkpoints on commit |
| Storing all workers under one `JobExecutionContext` key | Races; clobbers other workers' progress | Dedicated `StepExecutionContext` per worker |
| Sharing a stateful singleton reader in a multi-threaded Step | Cursor races and out-of-order commits | Partitioning with isolated readers |
| Adding `synchronized read()` and assuming restarts are safe | Sequential reads still commit out of order | Prove checkpointing or change execution model |
| Disabling `saveState` without a replay strategy | Rereads from start causing duplicate side effects | Idempotent reread or alternative checkpointing |
| Renaming reader or Step across restarts | State keys no longer found | Stable naming or planned migration |
| Modifying file/snapshot inside a `JobInstance` | Offsets point to different items | Immutable inputs/versions/checksums |
| Storing JDBC connections or huge objects in context | Serializer errors; unrecoverable state | Store keys/URIs and reopen resources at runtime |
| Treating `context.put` as already persisted | Crashes lose uncommitted state | Respect `JobRepository` persistence lifecycle |
| Treating writer return as a committed transaction | Wrong checkpoint when commit fails | Verify commit/reconciliation |
| Separate repo and writer DBs treated as atomic | Possible replays or skips | Idempotency + reconciliation |
| Sending messages/API calls in processor expecting rollback | Duplicate external side effects | Outbox / idempotency |
| Manually editing `BATCH_STEP_EXECUTION_CONTEXT` rows | Breaks invariants and restarts | Use supported Spring Batch APIs/flows |

## 20. Runbook When a Job Restarts at the Wrong Position

1. **Preserve evidence:** capture `JobInstanceId`, `JobExecutionId`, `StepExecutionId`, `JobParameters`, Step name, partition name, and failure timestamp.
2. **Inspect `JobRepository` metadata:** check Step `BatchStatus`, persisted `ExecutionContext`, and `read/write/commit/rollback` counts; never manually edit metadata tables.
3. **Verify the input snapshot:** file checksum, SQL data version, range/bucket bounds, and sort order.
4. **Verify `ItemStream` lifecycle:** do reader/writer implement `open/update/close`, are they registered with the Step, and do they have the right bean scope?
5. **Audit transaction topology:** does target DB share a transaction with `JobRepository`, or are there `REQUIRES_NEW` or external side effects?
6. **Separate RAM state from durable state:** a logged `lastSeenId` is not a post-commit checkpoint.
7. **Reconcile output DB:** missing/duplicate keys, checksums/totals, and external side effects.
8. **Fix root cause:** key collisions, mutating inputs, flawed custom checkpoints, excessive concurrency, or non-thread-safe beans.
9. **Restart safely** through Spring Batch mechanisms when the contract permits; if a full replay is necessary, ensure idempotent writers and a clear operational plan.
10. **Reconcile again after recovery** and publish downstream only once data checks pass.

A Job reporting `COMPLETED` with missing outputs is not evidence that `ExecutionContext` “fixed itself”; look for logic bugs, mutating source snapshots, input/output mapping mismatches, or broken checkpoints.

## 21. Production Checklist: Persisting State Between Chunks

- [ ] Clearly separated `JobParameters`, `JobExecutionContext`, and `StepExecutionContext`.
- [ ] Reader checkpoints are managed via `ItemStream.open/update/close` and Spring Batch's commit lifecycle.
- [ ] Stateful readers/writers are declared/registered so the framework actually invokes their lifecycle.
- [ ] Component names and key namespaces are stable and collision-free within the same `StepExecutionContext`.
- [ ] `saveState(true)` is enabled when position-based restarts are required and supported by the reader.
- [ ] If `saveState(false)` is used, an explicit replay/idempotency strategy is in place.
- [ ] Input snapshots, sort ordering, file contents, and partition mappings remain immutable across restarts.
- [ ] Confirmed which transaction managers/resources back the writer, reader, and `JobRepository`.
- [ ] Never equate `put(...)` with persisted state, and never force checkpoints ahead of commit.
- [ ] Processors are free of non-idempotent side effects.
- [ ] Writers safely handle replays when checkpoints and outputs use separate resources or commits are uncertain.
- [ ] No large payloads, credentials, connections, threads, or serializer-incompatible objects stored in context.
- [ ] Never assume `@StepScope` equals thread scope.
- [ ] Multi-threaded Steps either use a provably sound out-of-order checkpoint design or switch to partitioning.
- [ ] Partition workers have isolated `StepExecutionContext`s, non-overlapping ranges/buckets, and stable names.
- [ ] Remote chunking keeps reader checkpoints on the manager and workers handle message redelivery idempotently.
- [ ] Measured `JobRepository` update latency, context size, transaction/DB locks, and throughput.
- [ ] Tested read/process/write/commit failures, JVM kills, retries, skips, stops, and restarts.
- [ ] Verified outputs via key sets, totals, and checksums—not just `BatchStatus`.
- [ ] Maintained a runbook for checkpoint recovery and handling data committed prior to failures.

## 22. Questions and Applied Exercises

1. Does calling `executionContext.putInt("position", 500)` guarantee state is persisted to `JobRepository`? Why or why not?
2. How does `ItemStream.update(...)`'s responsibility differ from `ItemStream.open(...)`?
3. A Step with chunk size 100 committed two chunks. The third chunk read 100 more items and then rolled back. Where should the ideal durable state sit?
4. If `JobRepository` and the output DB are two resources without an atomic transaction, in what scenario can the checkpoint disagree with written data?
5. Why does adding `synchronized` to `read()` not automatically guarantee safe restarts in a multi-threaded Step?
6. Does `@StepScope` instantiate beans per `StepExecution` or per worker thread?
7. In remote chunking, does the reader checkpoint primarily live on the manager or on the remote chunk handler? How does this differ from remote partitioning?
8. If `saveState(false)` is set, what conditions are required to re-run safely?
9. A `FlatFileItemReader` restarts by line number, yet new lines were prepended to the top of the file. What can go wrong?
10. Two streams in the same Step both use the key `position`. What bug can happen and how do you fix it?
11. After an SQL writer returns successfully, the transaction commit hits a network error. Can you conclude the data was not committed? What should you do?
12. Design an integration test where one partition commits, another rolls back, and then restart and reconcile the outputs.
13. Why is `ExecutionContextPromotionListener` suitable for passing metadata between Steps, yet unsuitable for replacing `StepExecutionContext` per-chunk checkpoints?
14. If `JobRepository` update time spikes when shrinking chunk size, what additional bottlenecks should you measure before tuning?

## Conclusion

**Persisting state between chunks is not about saving the “last item seen”; it is about saving recoverable progress at valid commit boundaries.** Spring Batch coordinates `ExecutionContext`, `ItemStream.open/update/close`, and `JobRepository` to make this work. Yet whenever inputs mutate, chunks commit out of order, workers/brokers redeliver work, or metadata and outputs span separate resources, a checkpoint alone cannot guarantee correctness. To scale workloads safely, lock down input snapshots, use stable state keys, preserve thread safety, build idempotent writers, and **verify crash/restart recovery with end-to-end data reconciliation**.
