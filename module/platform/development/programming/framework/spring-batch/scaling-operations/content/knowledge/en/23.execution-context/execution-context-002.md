# Step ExecutionContext in Spring Batch

> **Chapter:** ExecutionContext
>
> **Module:** SPRING_BATCH_SCALING_OPERATIONS — Scaling Spring Batch for large data workloads with multi-threaded steps, parallel steps, partitioning, and distributed processing; while ensuring thread safety, retry/restart, and resource-aware operations. This lesson dives deep into **`ExecutionContext` belonging to `StepExecution`**: where work-scope parameters, checkpoints, and recovery state are stored.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **Step ExecutionContext** from **Job ExecutionContext**, `JobParameters`, and temporary Java memory.
2. Read/write `StepExecution.getExecutionContext()` and understand when the framework persists the context to `JobRepository`.
3. Combine `@StepScope`, `stepExecutionContext`, and `ItemStream` to pass data boundaries and checkpoints to each worker.
4. Explain why isolated contexts in partitioning support restart, but do not automatically provide thread safety or exactly-once side effects.
5. Design compact, serializable, version-stable context data and test recovery after failure.

## 1. What is Step ExecutionContext?

In Spring Batch, `ExecutionContext` is a **persistable key–value** collection attached to an execution lifecycle. A `StepExecution` has **its own ExecutionContext**, used to store values such as:

- Assigned data boundaries: `minIdInclusive`, `maxIdExclusive`, `fileId`, or `tenantId`.
- Processed position for restart: line number, index, reader or writer checkpoint.
- Small state for a processing step: watermark, state needed for recovery, input version.
- Useful technical metadata that can be recorded via `JobRepository`.

Example of a worker partition having:

~~~text
StepExecution: ordersWorkerStep:range-0002
ExecutionContext:
  minIdInclusive = 50001
  maxIdExclusive = 75001
  sourceVersion = "orders-snapshot-v4"
  ordersReader.read.count = 12000   (illustrative key name)
~~~

Here, the first three keys describe **the work to be done**, while the last key illustrates **persisted progress**. Actual checkpoint key names are determined by the reader/`ItemStream` and library version; you should not build business logic around internal key names if you do not control the implementation.

### Four Easily Confused Types of Information

| Object | Scope | Typically Contains | Is it the Step's checkpoint store? |
| --- | --- | --- | --- |
| `JobParameters` | Identifies and configures a single launch; identifying parameters define `JobInstance` | Processing date, source code, input version | **No**; input parameters are not mutable state updated during processing |
| `JobExecution.getExecutionContext()` | A single `JobExecution` at the job level | Values to pass between steps, small intermediate results | Not an individual worker's checkpoint |
| `StepExecution.getExecutionContext()` | **One specific `StepExecution`** | Partition range, reader/writer checkpoint | **Yes**, typically where step restart state is stored |
| Java fields / `ThreadLocal` | Current instance or thread | Temporary variables while the program runs | **No**; can be lost when the process terminates |

`ExecutionContext` is not a business database, a distributed cache, or a message queue. It primarily serves **lifecycle, recovery, and execution coordination** in Spring Batch.

## 2. How Does Each StepExecution Have Its Own Context?

A job can consist of multiple sequential steps, two parallel steps, or multiple partitions of a worker step. Each execution has its own context, even though the workers share the same `Step` definition:

~~~mermaid
flowchart TB
    J["JobExecution"] --> M["Manager StepExecution"]
    M --> PM["Manager ExecutionContext"]
    M --> A["Worker StepExecution A"]
    M --> B["Worker StepExecution B"]
    M --> C["Worker StepExecution C"]
    A --> CA["ExecutionContext A<br/>range A + checkpoint A"]
    B --> CB["ExecutionContext B<br/>range B + checkpoint B"]
    C --> CC["ExecutionContext C<br/>range C + checkpoint C"]
    CA --> R[("JobRepository")]
    CB --> R
    CC --> R
    PM --> R
~~~

Do not confuse **a worker `Step` bean** with **a `StepExecution`**. In partitioning, the framework can execute the same worker definition multiple times, each with a different partition name and context:

| Worker execution | Partition key | Input context |
| --- | --- | --- |
| `importWorker:range-0000` | `range-0000` | `[1, 25001)` |
| `importWorker:range-0001` | `range-0001` | `[25001, 50001)` |
| `importWorker:range-0002` | `range-0002` | `[50001, 75001)` |

Having separate contexts allows worker A to restart from A's checkpoint without accidentally reading B's checkpoint, **as long as** partition names, input ranges, and checkpoint persistence are kept consistent.

### ExecutionContext vs. StepContext

`StepExecution.getExecutionContext()` returns the `ExecutionContext` object holding the data. Meanwhile, expressions like `#{stepExecutionContext['key']}` are resolved inside Spring Batch's **step scope**. Do not confuse `StepContext` (the object supporting scope binding/coordination) with `ExecutionContext` (the state data persisted in the repository).

## 3. Reading and Writing Step ExecutionContext

From a `StepExecution` provided by the framework:

~~~java
import org.springframework.batch.core.StepExecution;
import org.springframework.batch.item.ExecutionContext;

void inspectStep(StepExecution stepExecution) {
    ExecutionContext ctx = stepExecution.getExecutionContext();

    long minId = ctx.getLong("minIdInclusive");
    long maxId = ctx.getLong("maxIdExclusive");

    // Store a small progress value belonging exclusively to this StepExecution.
    ctx.putLong("lastValidatedId", minId);

    System.out.printf("step=%s range=[%d, %d)%n",
            stepExecution.getStepName(), minId, maxId);
}
~~~

Commonly used APIs:

| API | Role |
| --- | --- |
| `getString(key)`, `getLong(key)`, `getInt(key)`, `getDouble(key)` | Read a value with its corresponding type |
| `putString(key, value)`, `putLong(...)`, `putInt(...)` | Store a value with an explicit type |
| `containsKey(key)` | Check key existence before reading |
| `remove(key)` | Remove state when truly necessary; consider restart impact |
| `isDirty()` | Indicates whether the context has been modified through its API |
| `clearDirtyFlag()` | Manages the dirty flag; normally left to the framework |

**Do not arbitrarily update progress on every item and assume it is committed.** If state needs to be safe across restarts, let an `ItemStream` write checkpoints via `update(ExecutionContext)` in the chunk lifecycle or design an update mechanism aligned with transactions.

### Be Careful When Writing Mutable Values

An error-prone case:

~~~java
// Do not retrieve a mutable List from the context, add items to it, and
// assume deep mutations are always detected by the framework.
List<String> ids = (List<String>) ctx.get("ids");
ids.add("A-123");
~~~

If you mutate an object's contents **without calling `put(...)` again**, the dirty flag may not be marked as expected. Furthermore, storing an ever-growing list causes the serialized context to bloat. Store a **small position/checkpoint** (e.g., last committed sequence) or write business data to an appropriate table/destination instead of accumulating millions of items in `ExecutionContext`.

## 4. When Is ExecutionContext Persisted?

With a relational-database `JobRepository`, Spring Batch persists step metadata and the serialized context according to the execution lifecycle. In a **chunk-oriented step**, `ItemStream.update(...)` and step context persistence are typically coordinated at **chunk commit boundaries**; uncommitted state should not be considered a durable checkpoint.

~~~mermaid
sequenceDiagram
    participant R as ItemReader / ItemStream
    participant W as ItemWriter
    participant S as StepExecution
    participant J as JobRepository
    R->>R: open(ExecutionContext) at start
    loop Chunk processing
        R->>R: read() multiple items
        R->>W: write(chunk)
        R->>S: update(ExecutionContext)
        S->>J: Save context/counters at commit boundary
        Note over J: Metadata durable after successful commit
    end
    R->>R: close()
    S->>J: Save final step state
~~~

This diagram is a **conceptual model**. The exact update sequence, transaction start timing, and level of atomicity depend on `TaskletStep`, the transaction manager, reader/writer, repository, and infrastructure configuration.

### Checkpoint Example

A job processes IDs `[1, 1001)` with chunk size 100:

~~~text
Chunk 1: process 1..100    -> commit -> checkpoint "nextId = 101"
Chunk 2: process 101..200  -> commit -> checkpoint "nextId = 201"
Chunk 3: read 201..300     -> error, transaction rollback

Restart:
  - last durable state may be nextId = 201
  - re-read 201..300 (do not treat the failed chunk as completed)
~~~

If a reader is stateful without saving checkpoints, a restart may re-read from the beginning or require custom recovery logic. If the input changes during downtime, a **position-based** checkpoint may no longer point to the same data. That is why snapshots, manifests, watermarks, or stable sort keys are needed when strict consistency is required.

### Transactions Between Metadata and Data Destination

Never assume `JobRepository` and the target system always share **the same transaction**:

- If metadata and business writes participate in the same properly atomic transaction, a chunk rollback can revert both progress and uncommitted data to the previous state.
- If the worker writes to a **different datasource** outside the same transaction, the checkpoint can diverge from business write state when an error occurs.
- If the writer makes HTTP calls, sends messages, or sends emails, side effects on the receiving side usually do **not** roll back with the Batch database transaction.

Therefore, **Step ExecutionContext does not automatically provide exactly-once processing/effects**. Unique business keys, idempotency keys, transactions/outbox, or reconciliation are still required depending on requirements.

## 5. Example: Using ItemStream to Save Checkpoints in Step Context

When writing a custom stateful reader, the standard approach is to implement `ItemStream` so the framework knows **open/update/close**. The simple example below creates a reader that returns ascending IDs within a range to clearly illustrate checkpointing; it does not query a database.

~~~java
import org.springframework.batch.item.ExecutionContext;
import org.springframework.batch.item.ItemStreamReader;

public final class RangeIdReader implements ItemStreamReader<Long> {
    private static final String NEXT_ID_KEY = "rangeIdReader.nextId";

    private final long startInclusive;
    private final long endExclusive;
    private long nextId;

    public RangeIdReader(long startInclusive, long endExclusive) {
        if (startInclusive >= endExclusive) {
            throw new IllegalArgumentException("ID range must be non-empty");
        }
        this.startInclusive = startInclusive;
        this.endExclusive = endExclusive;
    }

    @Override
    public void open(ExecutionContext context) {
        nextId = context.containsKey(NEXT_ID_KEY)
                ? context.getLong(NEXT_ID_KEY)
                : startInclusive;
        if (nextId < startInclusive || nextId > endExclusive) {
            throw new IllegalStateException("Checkpoint is out of range");
        }
    }

    @Override
    public Long read() {
        if (nextId >= endExclusive) {
            return null; // End of data per ItemReader contract.
        }
        return nextId++;
    }

    @Override
    public void update(ExecutionContext context) {
        context.putLong(NEXT_ID_KEY, nextId);
    }

    @Override
    public void close() {
        // No resources to close in this example.
    }
}
~~~

Lifecycle to understand:

1. `open()` reads the saved checkpoint or starts from `startInclusive`.
2. `read()` returns items and updates the position **in the reader instance's RAM**.
3. `update()` copies the position into `ExecutionContext`; the framework persists the state aligned with the commit cycle.
4. When a chunk rolls back and the worker must restart, the last durable position serves as the recovery point.

**Constraints of this pattern:** When multiple `RangeIdReader` instances coexist in **the same StepExecution**, they must use different checkpoint key names to avoid overwriting each other's state. When running **each partition as a separate StepExecution**, the same `NEXT_ID_KEY` can exist in separate contexts. A stateful reader like the one above is **not thread-safe** if multiple threads concurrently call `read()` on the *same instance*.

For real databases or files, prefer Spring Batch's built-in readers such as `JdbcPagingItemReader` or `FlatFileItemReader`, and verify each implementation's checkpoint/`saveState` options. Custom code only illustrates the `ItemStream` contract.

## 6. Retrieving Step Context Values with @StepScope

`@StepScope` creates a **target bean per `StepExecution`**. When the manager creates worker partitions, each worker can be given different `minIdInclusive`/`maxIdExclusive` values while sharing **the same reader configuration**.

Spring Batch 5.x example with a range-bound JDBC reader:

~~~java
import java.util.Map;
import javax.sql.DataSource;

import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.database.JdbcPagingItemReader;
import org.springframework.batch.item.database.Order;
import org.springframework.batch.item.database.builder.JdbcPagingItemReaderBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;

@Bean
@StepScope
JdbcPagingItemReader<OrderRow> ordersReader(
        DataSource dataSource,
        @Value("#{stepExecutionContext['minIdInclusive']}") Long minId,
        @Value("#{stepExecutionContext['maxIdExclusive']}") Long maxId) {

    return new JdbcPagingItemReaderBuilder<OrderRow>()
            .name("ordersReader")
            .dataSource(dataSource)
            .selectClause("SELECT id, order_code")
            .fromClause("FROM orders")
            .whereClause("WHERE id >= :minId AND id < :maxId")
            .parameterValues(Map.of("minId", minId, "maxId", maxId))
            .sortKeys(Map.of("id", Order.ASCENDING))
            .rowMapper((rs, rowNum) ->
                    new OrderRow(
                            rs.getLong("id"),
                            rs.getString("order_code")))
            .pageSize(500)
            .saveState(true)
            .build();
}
~~~

`OrderRow` is an application domain record/POJO; declare/import it accordingly. `orders.id` is assumed to be a **unique, stable sort key** so paging and restarts remain meaningful. The SQL query and column names are illustrative examples, not Batch metadata tables.

**Key points:**

- `stepExecutionContext['minIdInclusive']` and `['maxIdExclusive']` are resolved when the **worker's step scope** is active.
- The reader does not rely on a singleton `currentMinId` field that could be overwritten by another worker.
- The reader name `ordersReader` can be identical across workers because each `StepExecution` has a separate `ExecutionContext`.
- Returning the concrete type `JdbcPagingItemReader<OrderRow>` allows the scoped proxy to expose all required interfaces, including the `ItemStream` lifecycle.
- `saveState(true)` lets the reader save state properly. You must test restarts, not just first-run success.

### Step Scope Is Not Thread Scope

If you attach a `TaskExecutor` to **the worker chunk step itself** so multiple threads process chunks within the same `StepExecution`, those threads may share **one `@StepScope` target** and **one ExecutionContext**. Do not assume having a scope makes a stateful reader automatically thread-safe. For multi-threaded steps, you must evaluate reader/writer concurrency and design checkpointing carefully.

## 7. ExecutionContext in Partitioning

In the partitioning model, `Partitioner.partition(gridSize)` returns a `Map<String, ExecutionContext>`. Each entry identifies a unit of work and supplies its input context.

~~~java
import java.util.LinkedHashMap;
import java.util.Locale;
import java.util.Map;

import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;

public class OrderPartitioner implements Partitioner {

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        Map<String, ExecutionContext> result = new LinkedHashMap<>();

        // Fixed plan for example: 4 partitions, IDs from 1 to 100000.
        for (int index = 0; index < 4; index++) {
            long min = 1L + index * 25_000L;
            long maxExclusive = min + 25_000L;

            String key = String.format(Locale.ROOT, "range-%04d", index);
            ExecutionContext context = new ExecutionContext();
            context.putLong("minIdInclusive", min);
            context.putLong("maxIdExclusive", maxExclusive);
            context.putString("sourceVersion", "snapshot-2026-11-26");

            if (result.putIfAbsent(key, context) != null) {
                throw new IllegalStateException("Duplicate partition key: " + key);
            }
        }
        return result;
    }
}
~~~

The code hardcodes boundaries to focus on how contexts are assigned. In production, you must create and **persist a stable partition plan** per `JobInstance`; never remap an existing key to a different range on restart.

| Component | Responsibility Toward Context |
| --- | --- |
| `Partitioner` | Creates the **initial** context for each partition |
| `StepExecutionSplitter` | Creates/selects worker executions based on the plan and repository history |
| `PartitionHandler` | Coordinates workers locally or remotely; does not alter partition data itself |
| Worker `ItemStream` | Reads saved checkpoints and updates state prior to commit |
| `JobRepository` | Persists execution metadata and serialized context for restart |

### Two Crucial Invariants

**One: non-overlapping and complete data ranges.** Different partition names `range-0000` and `range-0001` are not enough if both readers execute `SELECT * FROM orders`. Readers must apply the exact predicate `id >= :minId AND id < :maxId`.

**Two: partition name → data range stability across restarts.** A worker that checkpointed at ID 39,000 for `range-0001` cannot safely resume if on the next run that same key represents `[40001, 80001)`.

## 8. Step Context and Restarting the Same JobInstance

Consider a job with 4 partitions, where A and C are `COMPLETED`; B is `FAILED` after committing partially, and D is `STOPPED`.

~~~mermaid
sequenceDiagram
    participant M as Manager/PartitionHandler
    participant S as StepExecutionSplitter
    participant J as JobRepository
    participant W as Worker partition B
    M->>S: Restart same JobInstance
    S->>J: Read worker history / ExecutionContext
    J-->>S: A,C COMPLETED; B FAILED; D STOPPED
    S-->>M: Worker executions to run
    M->>W: Re-execute B when selected
    W->>J: open(B's checkpoint)
    W->>W: Resume or replay per reader
    W->>J: update(context) and status
~~~

On restart, `JobExecution` and worker `StepExecution` instances are newly created as needed; **the execution IDs may differ**, while the partition keys and logical inputs must remain consistent. Spring Batch typically skips partitions already `COMPLETED` under standard restart policy while evaluating incomplete partitions. Exact behavior depends on `BatchStatus`, `allowStartIfComplete`, and job configuration.

**Do not confuse a restart with a new JobInstance:** If you change identifying `JobParameters`, Spring Batch typically creates a different `JobInstance`. Context/checkpoints from the old job are not automatically reused as a restart, even if the input source overlaps. If reprocessing is intended, you need an idempotency/reconciliation policy.

### Why Shouldn't You Arbitrarily Store “last processed ID”?

If a reader reads records out of ascending ID order, yet the worker writes `lastProcessedId` to the context based on the **most recently processed item**, a chunk can finish out-of-order, especially when multiple threads are used. Using the highest ID to restart via `WHERE id > lastProcessedId` without commit-order guarantees can **skip items**.

Design checkpoints only in a provably sound way:

- Stable data ordering with a unique sort key.
- Saved position corresponds to **committed work**, not merely items read into RAM.
- Retry/skip/filter are handled strictly per the reader contract.
- Reader and checkpoint align with the actual single-thread or multi-thread model.

## 9. Step ExecutionContext Metadata in JobRepository

In Spring Batch's **default** database schema:

| Table | Contents |
| --- | --- |
| `BATCH_JOB_INSTANCE` | Identifies `JobInstance` |
| `BATCH_JOB_EXECUTION` | Job runs/restarts |
| `BATCH_STEP_EXECUTION` | Each manager/worker `StepExecution`: ID, status, read/write/skip/rollback counters |
| `BATCH_STEP_EXECUTION_CONTEXT` | Serialized `ExecutionContext` **keyed by `STEP_EXECUTION_ID`** |
| `BATCH_JOB_EXECUTION_CONTEXT` | Job-level context, not individual worker contexts |

Query metadata for a `JobExecution`:

~~~sql
SELECT
    se.STEP_EXECUTION_ID,
    se.STEP_NAME,
    se.STATUS,
    se.READ_COUNT,
    se.WRITE_COUNT,
    se.ROLLBACK_COUNT,
    ec.SHORT_CONTEXT
FROM BATCH_STEP_EXECUTION se
JOIN BATCH_STEP_EXECUTION_CONTEXT ec
  ON ec.STEP_EXECUTION_ID = se.STEP_EXECUTION_ID
WHERE se.JOB_EXECUTION_ID = :jobExecutionId
ORDER BY se.STEP_EXECUTION_ID;
~~~

Notes:

- Table names depend on the table prefix; defaults apply only if the repository uses the default schema.
- `SHORT_CONTEXT` and `SERIALIZED_CONTEXT` are produced by the **repository's serializer**. Do not assume these columns are always plain JSON or safely editable by hand.
- The query also returns the manager execution if present in the `JobExecution`; do not mix it up with worker executions.
- `JobExplorer` is the recommended read-only API when applications want to inspect history/metadata without coupling directly to SQL schemas.

**Avoid editing `ExecutionContext`/`STATUS` directly via SQL to “force” a job to continue.** Doing so can break versioning, checkpoint consistency, and restart mechanics. If you change the serializer/schema or upgrade Spring Batch, test reading metadata of incomplete jobs before rollout.

## 10. Job Context and Step Context: Passing Data Between Steps

For example, a job has step 1 determine a watermark and step 2 import data up to that watermark. If a small value needs to pass from an earlier step to a later step, you can use `ExecutionContextPromotionListener` or move it to the job context via a controlled mechanism.

~~~java
// Illustration: configuring a listener to promote a key to JobExecutionContext.
@Bean
ExecutionContextPromotionListener watermarkPromotionListener() {
    ExecutionContextPromotionListener listener =
            new ExecutionContextPromotionListener();
    listener.setKeys(new String[]{"acceptedWatermark"});
    return listener;
}
~~~

The listener is registered on the **step that produces the value**, and the subsequent step can bind `#{jobExecutionContext['acceptedWatermark']}`. The value should be written to Step ExecutionContext before promotion runs, and promotion behavior by `ExitStatus`/policy must be verified on a real job.

**Do not promote the same key indiscriminately from multiple partitions.** If workers A and B both hold `acceptedWatermark` with different values, pushing them up to **a shared job context** risks data conflicts, especially when workers finish in unpredictable order. Instead of letting every worker overwrite the same job-level key, the manager should **deterministically aggregate results** (e.g., choosing a safe min/max watermark per business rules) after all worker executions finish.

## 11. Designing Safe and Efficient Context Data

### What to Store?

| Should Store | Should Not Store |
| --- | --- |
| File/partition ID, range ID, snapshot version | Entire file contents or a list of millions of items |
| Small, strongly typed offset/index/checkpoint | `DataSource`, cursor, HTTP client, socket, open stream |
| Watermark and state sufficient for recovery | Passwords, tokens, unnecessary sensitive data |
| Small counters/accumulators truly needed for restart | Unpartitioned shared mutable caches |
| Values compatible with the application serializer | Complex objects unstable across deployment versions |

**Key naming pattern:** use namespaced names such as `ordersReader.nextId` or `invoiceWriter.lastBatchId` to prevent collisions with other components in the same step. Each key should have a clear purpose, stable semantics, and controlled changes during upgrades.

### Serialization and Version Compatibility

`JobRepository` stores contexts using its configured serializer. Therefore:

1. Prefer primitives/strings and small values; if storing custom objects, understand the format and deserialization behavior thoroughly.
2. Never assume a newer class/serializer version can read state written by an older version.
3. Preserve restartability of in-flight jobs in your upgrade plan; test migration before changing data types or keys.
4. Bound context size: large contexts increase metadata update overhead across many chunks/partitions.
5. Do not dump entire contexts to logs or dashboards if they contain internal data requiring protection.

## 12. Concurrency: Separate Contexts Alone Do Not Guarantee Thread Safety

### Partitioning: One Context per Worker

When the manager splits data into multiple worker `StepExecution`s, each worker gets its own context. A `@StepScope` reader receiving its own range reduces the risk of **cross-talk** when workers run in the same JVM.

However:

- A **singleton processor** with a mutable `currentTenant` field can still be overwritten concurrently by multiple workers.
- Two workers with separate contexts but overlapping SQL predicates will still read the same data.
- Writers from multiple workers can still contend on the same table/aggregate/unique constraint.

### Multi-Threaded Step: Multiple Threads Sharing One StepExecution

In a **multi-threaded step** (multiple chunk threads within **one** `StepExecution`), threads typically share `ExecutionContext` and the `@StepScope` target. `ExecutionContext` is not designed as a general concurrent counter for uncoordinated `putLong` calls from multiple threads. If two threads read–modify–write the same key, updates can be lost; ordered checkpointing is not safely preserved.

Do not work around races by having each thread store “last item seen” into the same key. Choose a consistent architecture (partitioning to isolate `StepExecution`s; thread-safe/synchronized readers where genuinely appropriate; or a supported checkpointing strategy).

### Remote Partitioning: Different JVMs

Remote workers typically share a `JobRepository` to read/update their respective metadata. Each worker processes the context belonging to its assigned `StepExecution`. However, if a broker redelivers a request or an old worker has not fully stopped, **two processes may attempt to execute the same partition**; separate contexts are neither a distributed lock nor proof that side effects have not yet occurred.

You must control worker/ack/retry lifecycles and enforce idempotency at the target system, especially for APIs or messages outside the metadata transaction.

## 13. Testing Step ExecutionContext

### 13.1. Unit Testing the ItemStream Lifecycle

For `RangeIdReader` from section 5, no database is needed to test checkpointing:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.batch.item.ExecutionContext;

class RangeIdReaderTest {

    @Test
    void tiepTucTuCheckpointDaLuu() throws Exception {
        ExecutionContext saved = new ExecutionContext();
        RangeIdReader first = new RangeIdReader(1, 6);
        first.open(saved);

        assertEquals(Long.valueOf(1L), first.read());
        assertEquals(Long.valueOf(2L), first.read());
        first.update(saved); // Simulate state persisted at commit boundary.
        first.close();

        RangeIdReader restarted = new RangeIdReader(1, 6);
        restarted.open(saved);
        assertEquals(Long.valueOf(3L), restarted.read());
        restarted.close();
    }
}
~~~

In this test, `saved` simulates a persisted context; it is **not yet** a transaction/`JobRepository` integration test. Beyond the happy path, test missing keys, out-of-range checkpoints, mutated inputs, and recreating the reader under a different name.

### 13.2. Testing Late Binding per StepExecution

With Spring Batch Test, `StepScopeTestUtils.doInStepScope(...)` lets you invoke logic under a simulated `StepExecution`:

~~~java
JobExecution job = new JobExecution(42L);

StepExecution workerA =
        new StepExecution("ordersWorker:range-0000", job, 101L);
workerA.getExecutionContext().putLong("minIdInclusive", 1L);
workerA.getExecutionContext().putLong("maxIdExclusive", 101L);

StepExecution workerB =
        new StepExecution("ordersWorker:range-0001", job, 102L);
workerB.getExecutionContext().putLong("minIdInclusive", 101L);
workerB.getExecutionContext().putLong("maxIdExclusive", 201L);

// Assume workerScopedProbe is a @StepScope bean in the Spring test context,
// injected as a scoped proxy.
Long aStart = StepScopeTestUtils.doInStepScope(
        workerA, () -> workerScopedProbe.getMinId());
Long bStart = StepScopeTestUtils.doInStepScope(
        workerB, () -> workerScopedProbe.getMinId());

assertEquals(1L, aStart);
assertEquals(101L, bStart);
~~~

This snippet is an **integration fragment against an existing bean**, not a standalone runnable class; it requires JUnit, `spring-batch-test`, and an appropriate `@StepScope` probe. Its goal is to verify that the bean receives the right context per worker without relying on mutable singletons.

### 13.3. Restart Integration Tests on a Real JobRepository

| Scenario | Expected Outcome to Verify |
| --- | --- |
| A worker fails after several chunk commits | Context persists a valid checkpoint; the failed chunk can be reprocessed |
| Two workers have different keys | Contexts/checkpoints do not overwrite each other |
| Restart of the same JobInstance | `COMPLETED` partitions normally do not re-run; failed partitions are handled per policy |
| Changing partition key/range | Test must catch the mismatched plan and avoid reusing a wrong checkpoint |
| Reader/writer uses non-transactional resources | Dedupe/idempotency prevents duplicate side effects even if checkpoint wasn't saved |
| Multiple threads within the same step | No lost updates/races on context; or unsafe checkpointing strategies are avoided |
| Changing serializer after an upgrade | Old context can still be read or migration is handled intentionally |
| Queue/broker redelivers a remote request | No duplicate side effects or uncontrolled overlapping workers |

Integration tests require a real `JobRepository` and real transactions—or close production equivalents—rather than just mocked maps. Beyond asserting `BatchStatus`, reconcile **input/output business keys** and actual row counts changed.

## 14. Runbook When Suspecting Corrupted Step Context

If a partition restarts at the wrong position or a job reports `COMPLETED` with missing data:

1. **Establish identity:** Record `JobInstance`, `JobExecution`, `StepExecutionId`, step/partition name, identifying parameters, and input snapshot/version.
2. **Inspect metadata history:** Check `BATCH_STEP_EXECUTION` and `BATCH_STEP_EXECUTION_CONTEXT` or use `JobExplorer`; do not manually edit serialized contexts.
3. **Verify the partition plan:** Does key → range/file still match the initial run? Did `gridSize`, sort key, or the SQL query change?
4. **Inspect ItemStream:** Does the reader implement `open/update/close` and `saveState` properly? Could checkpoint keys collide with another reader?
5. **Inspect transactions:** Do metadata and destination data commit/rollback under an aligned mechanism? Are there out-of-transaction side effects?
6. **Inspect concurrency:** Does the reader/processor have a mutable singleton, shared cursor, uncleaned `ThreadLocal`, or multiple chunk threads writing the same key?
7. **Reconcile business data:** Compare source–target business key sets, duplicates/no-ops, skips/filters, and totals/checksums as needed.
8. **Recover safely:** Use supported restart APIs/policies while preserving partition identity and source plan; if reprocessing is necessary, create a new plan and guarantee idempotency.

### Recommended Metrics and Alerts

| Metric / Observation | Goal |
| --- | --- |
| `readCount`, `writeCount`, skip/rollback per worker | Monitor progress and detect errors, though not a substitute for reconciliation |
| Commit / context persistence duration | Locate bottlenecks in the repository or transactions |
| Count of `FAILED` / `STOPPED` / `COMPLETED` partitions | Determine restart scope |
| Serialized context size, metadata save latency | Prevent oversized contexts and metadata DB saturation |
| Partition key, input range, checkpoint version in controlled logs | Investigate mis-scoped restarts |
| Unique business key count and target duplicates/no-ops | Catch missing/duplicate data even when counters look normal |

## 15. Self-Check Questions

**Scenario:** A job imports 1 million orders using 8 partitions. Worker `range-0003` has context `minId=375001`, `maxIdExclusive=500001` and checkpoints up to ID 410,000 after several committed chunks. The job fails due to a database timeout. Upon restart, an engineer changes `gridSize` from 8 to 4 while keeping the name `range-0003`; meanwhile, the writer calls an API without an idempotency key.

Answer the following:

1. Why is `range-0003`'s checkpoint at risk of becoming invalid?
2. Does `@StepScope` by itself guarantee no duplicate data?
3. If the API call succeeded but the worker rolled back before saving the checkpoint, what happens on retry?
4. How should you test and operate this job to ensure safe recovery?

**Answer guidance:** When the key → input mapping changes, an old checkpoint may point into a different data slice and cause missing or duplicate items. `@StepScope` only isolates target beans per `StepExecution`; it does not guarantee non-overlapping ranges or exactly-once side effects. A non-idempotent API can receive duplicate requests on retry/replay. You must preserve the partition plan/snapshot per JobInstance, verify transactions and checkpoints, enforce idempotency keys at the destination, and reconcile business keys after restart.

## References

- [Spring Batch Reference — ExecutionContext](https://docs.spring.io/spring-batch/reference/domain.html#executioncontext): role of state and Step/Job context lifecycle.
- [Spring Batch API — ExecutionContext](https://docs.spring.io/spring-batch/docs/current/api/org/springframework/batch/item/ExecutionContext.html): key–value API and dirty flag.
- [Spring Batch API — ItemStream](https://docs.spring.io/spring-batch/docs/current/api/org/springframework/batch/item/ItemStream.html): `open`, `update`, `close`, and checkpointing.
- [Spring Batch Reference — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/restart.html): restart and persistent state.
- [Spring Batch Reference — Late Binding of Job and Step Attributes](https://docs.spring.io/spring-batch/reference/step/late-binding.html): `@StepScope`, `stepExecutionContext`, and `@Value`.
- [Spring Batch Reference — Metadata Schema](https://docs.spring.io/spring-batch/reference/schema-appendix.html): `BATCH_STEP_EXECUTION_CONTEXT` and related tables.
- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): partitioning, concurrency, remote workers.

> **Remember:** Step `ExecutionContext` is **persistent state for a single `StepExecution`**, not a singleton variable or business datastore. In partitioning, it holds boundaries and checkpoints **isolated per worker**; accurate restarts still require stable identity, proper transactions/`ItemStream`, thread safety, and idempotent writes.
