# Batch Reading to Bound Memory and Resource Hold Time

Batch reading splits a large dataset into multiple bounded queries. Each query fetches a group of rows, the application processes that group, and then continues from a known checkpoint.

In MyBatis, this limits the number of objects held simultaneously and avoids keeping a `ResultSet`, connection, or read transaction open for the entire job duration. Achieving those benefits requires designing the SQL, `SqlSession` lifecycle, result processing, and failure resumption together.

## 1. How does "batch reading" differ from other mechanisms?

| Mechanism | What is partitioned | Characteristics |
|---|---|---|
| Batch reading across multiple queries | The business dataset | Each query returns one slice; resources can be closed between slices |
| JDBC `fetchSize` | How the driver fetches more rows of one ResultSet | Can still be a single query and one long-held connection |
| MyBatis `Cursor` | How the application traverses one result set | Reduces List accumulation but requires holding resources while traversing |
| `ExecutorType.BATCH` | How write operations are grouped | Not a mode that splits a large read query into multiple batches |

For example, one million rows are split into batches of 500 rows. The application never has to receive a `List` of one million objects, and it can finish the read transaction after each batch instead of after processing all one million rows.

Do not simply loop over an already-loaded full list with `for` and call it batch reading. At that point, the cost of reading and holding all data has already been paid before the loop begins.

## 2. Designing a batch lifecycle

A flow suited for many export or background processing tasks:

```text
Determine work scope
    |
    +-- open short read transaction/session
    +-- read up to N rows after current marker
    +-- complete and release read resources
    |
    +-- process the read batch
    +-- persist completion marker if needed
    |
    +-- drop references no longer needed
    +-- read next batch
```

If the processing step calls another service or writes to a slow destination, separating it from the read transaction avoids holding the read connection throughout destination wait times.

In exchange, batches no longer automatically share a single transactional snapshot. Evaluate the task's consistency requirements before choosing this boundary.

## 3. Choosing an advancement marker using a stable key

For scanning large datasets, keyset pagination is usually preferable to incrementing `OFFSET` repeatedly. For example, using a unique, immutable ID increasing in scan order:

```sql
SELECT id, order_code, total_amount
FROM purchase_order
WHERE id > :afterId
ORDER BY id ASC
LIMIT :batchSize;
```

After processing a batch, take the largest ID read as the next marker. Do not add `batchSize` to the ID because ID sequences can have gaps.

```text
Batch 1: id > 0       --> receives 4, 8, 15       --> new marker 15
Batch 2: id > 15      --> receives 20, 21, 30     --> new marker 30
Batch 3: id > 30      --> continues...
```

The example assumes positive IDs. If keys can be negative, strings, or composite columns, choose an appropriate initial marker and comparison predicates rather than defaulting to zero.

If sorting by a timestamp that can repeat, the cursor must include both the timestamp and a tie-breaker key. A timestamp-only marker can skip remaining rows in the same timestamp group.

## 4. Fixing an upper bound so the task has an end point

If new rows are continuously inserted into the table, a loop using only `id > afterId` could keep chasing new data. An upper bound can be captured when the task starts:

```sql
SELECT COALESCE(MAX(id), 0)
FROM purchase_order;
```

Then each batch uses:

```sql
WHERE id > :afterId
  AND id <= :upperBound
ORDER BY id ASC
LIMIT :batchSize;
```

With monotonically allocated keys under an appropriate model, new IDs greater than the upper bound do not enter the current run. The task gains a clearer finite scope.

However, an upper bound is not a full snapshot. Another transaction may have allocated an ID smaller than the upper bound and committed only after the job passed that range. Existing rows may also be modified or deleted between batches.

If an exact point-in-time record set or content must be fixed, a database snapshot, a job table storing the key set, or an appropriate capture mechanism may be required. `MAX(id)` addresses only part of the scoping requirement.

## 5. Mapper for reading batches

Example using a dialect supporting `LIMIT`:

```java
package example.export;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface OrderExportMapper {
    long currentUpperBound();

    List<OrderExportRow> findBatch(@Param("afterId") long afterId,
                                   @Param("upperBound") long upperBound,
                                   @Param("limit") int limit);
}
```

`OrderExportRow` is a flat model holding `id`, `orderCode`, and `totalAmount` with matching accessors. It contains no lazy properties that would need database access after the read session closes.

```xml
<mapper namespace="example.export.OrderExportMapper">

    <resultMap id="exportRowMap" type="example.export.OrderExportRow">
        <id property="id" column="id"/>
        <result property="orderCode" column="order_code"/>
        <result property="totalAmount" column="total_amount"/>
    </resultMap>

    <select id="currentUpperBound" resultType="long" useCache="false">
        SELECT COALESCE(MAX(id), 0)
        FROM purchase_order
    </select>

    <select id="findBatch" resultMap="exportRowMap" useCache="false">
        SELECT id, order_code, total_amount
        FROM purchase_order
        WHERE id &gt; #{afterId}
          AND id &lt;= #{upperBound}
        ORDER BY id ASC
        LIMIT #{limit}
    </select>

</mapper>
```

Actual XML needs full declarations per the project's MyBatis format. For SQL Server or Oracle, replace the row-limiting clause with appropriate syntax while keeping the key predicates and ordering.

`useCache="false"` avoids populating the second-level cache with marker-based slices typically processed once. It does not disable the local cache itself, though short per-batch read sessions in the design below avoid retaining masses of first-level entries across the entire task.

## 6. Service reading one batch in a short transaction

```java
@Service
public class OrderBatchReader {
    private final OrderExportMapper mapper;

    public OrderBatchReader(OrderExportMapper mapper) {
        this.mapper = mapper;
    }

    @Transactional(readOnly = true)
    public long readUpperBound() {
        return mapper.currentUpperBound();
    }

    @Transactional(readOnly = true)
    public List<OrderExportRow> readBatch(long afterId,
                                         long upperBound,
                                         int limit) {
        if (limit < 1 || limit > 2000) {
            throw new IllegalArgumentException("Invalid batch size");
        }
        return mapper.findBatch(afterId, upperBound, limit);
    }
}
```

The example assumes a Spring-managed service invoked through a proxy, with no enclosing transaction merging all batches into one long transaction, and the manager sharing the Mapper's data source.

Once `readBatch` returns across this boundary, the list is fully mapped and the read transaction can complete. Downstream processing works with values in the flat model without keeping a cursor open.

The cap of 2,000 is an illustrative policy. Choose actual sizes based on row size, mapping complexity, query duration, and available memory.

## 7. Coordinator does not retain lists from all batches

```java
@Service
public class OrderExportJob {
    private final OrderBatchReader reader;

    public OrderExportJob(OrderBatchReader reader) {
        this.reader = reader;
    }

    public void run(Consumer<List<OrderExportRow>> sink) {
        int batchSize = 500;
        long upperBound = reader.readUpperBound();
        long afterId = 0L;

        while (afterId < upperBound) {
            List<OrderExportRow> batch =
                    reader.readBatch(afterId, upperBound, batchSize);

            if (batch.isEmpty()) {
                break;
            }

            sink.accept(batch);

            long nextAfterId = batch.get(batch.size() - 1).getId();
            if (nextAfterId <= afterId) {
                throw new IllegalStateException("Read marker did not advance");
            }
            afterId = nextAfterId;
        }
    }
}
```

`Consumer` belongs to `java.util.function`. The snippet illustrates sequential reading and processing; it does not yet implement durable checkpointing or crash recovery.

Crucially, there is no `allRows.addAll(batch)`. Once the application drops references to older batches, GC can reclaim those objects. You neither need nor should call `System.gc()` after each batch to simulate memory reclamation.

`sink` must have a clear contract: finish processing before returning, or forward data only into a bounded queue with appropriate backpressure. If it stores every batch in a global collection or spawns unbounded async tasks, memory can still grow with the full dataset.

## 8. Do not accidentally retain an outer transaction

If `@Transactional` is placed on the entire `OrderExportJob.run`, reader calls using default `REQUIRED` propagation will join that single transaction. Splitting into separate methods then fails to release resources after each batch as intended.

```text
Single transaction spanning the whole job
    --> read batch 1
    --> process batch 1
    --> read batch 2
    --> process batch 2
    --> ...
    --> completes only at the end of the job
```

Identify transactions at the real entry points, not solely on the reader class. If the coordinator must be protected from accidental calls inside an enclosing transaction, consider an appropriate propagation policy like `NEVER` per application design.

`REQUIRES_NEW` on the reader creates a fresh read transaction, yet if an outer transaction exists, the outer transaction's resources may stay held while suspended. That does not automatically eliminate the cost of a long-running job transaction.

Watch out for self-invocation too: calling a `@Transactional` method directly on `this` under standard proxies does not establish the same boundary as calling through a separate bean proxy.

## 9. Memory is bounded by the entire pipeline

A practical estimate:

```text
memory used by read flow
    ≈ current batch data
    + driver/MyBatis buffers
    + data held by processing step
    + queued or concurrently processed batches
```

A batch size of 500 does not guarantee only 500 objects. A row with large collections, binary payloads, or many strings can form a substantial object graph.

Practical ways to keep bounds explicit include selecting only needed columns, using flat models for exports, avoiding per-row secondary queries where possible, and capping pending batches.

If processing 8 batches in parallel, budget memory for all batches currently being read, processed, and queued—not just a single batch size.

## 10. Checkpoints must represent completed work

For long tasks, persist state so processing can resume after a process stop. A checkpoint can include:

| Field | Meaning |
|---|---|
| Job ID | Distinguishes the run and input contract |
| Upper bound | Preserves the same scope when resuming the job |
| Last completed marker | Final key of the portion processed per contract |
| Filters / task version | Prevents resuming with different criteria |
| Status and update timestamp | Supports coordination, observability, and error handling |

Do not arbitrarily recompute the upper bound on retry if the goal is resuming the exact prior scope. If filters change, an old key checkpoint may no longer describe what was already done.

Typically, advance the checkpoint only after the batch processing step succeeds. Advancing the marker right after reading but before processing can cause a crash to skip unprocessed data on resume.

### 10.1. Failure window between processing and persisting the marker

Consider the sequence:

```text
Read batch --> write results to sink --> process crashes --> checkpoint not yet saved
```

On restart, the batch may be read and processed again. Hence, batch reading plus checkpointing does not automatically provide exactly-once processing guarantees.

Design the sink to be idempotent—for instance, keyed by job ID plus record ID—or coordinate results and checkpoints under a transactional mechanism meeting requirements. When the sink is an external system, do not assume a MyBatis read transaction covers its side effects.

If an error happens mid-batch after several rows were processed, do not advance the marker past the incomplete portion merely to avoid re-reading. Retry rules must handle rows that succeeded before the error.

## 11. Consistency when each batch uses its own transaction

Each batch can observe a different database state. Phenomena to evaluate include:

- Rows deleted before their turn to be read.
- An attribute updated after an earlier batch read.
- Rows moving into or out of the filter criteria.
- Another transaction committing late with a key below the already-passed marker.

For near-real-time analytics, some drift may be acceptable. For exports that must reflect an exact point in time, a multi-short-transaction model needs an additional way to pin data or key sets.

Holding one long transaction may offer snapshot properties depending on the database and isolation level, at the cost of holding resources longer. This tradeoff must be chosen deliberately; no batch size resolves both requirements automatically.

If using a job table holding IDs, also determine whether content itself must be frozen or only the record list. Reading content later can still observe updated data.

## 12. Choosing batch size through measurement

Batches that are too small trigger excessive queries and transaction start/end overhead. Batches that are too large increase heap usage and per-batch completion time, increasing the amount of work re-read after an error.

Measure all of the following together:

- Query duration per batch.
- Sink processing time.
- Peak memory and GC time.
- Connection hold duration and pool wait times.
- Completed batches and checkpoint advancement rate.
- Work requiring replay when a batch fails.

When the sink is slow, increasing batch size does not necessarily raise throughput. It may only hold more pending data in memory. If queries slow down progressively as the marker advances, check execution plans, filters, and indexes instead of merely tweaking batch size.

## 13. Verifying boundaries and failure scenarios

| Scenario | What to verify |
|---|---|
| No data | Job finishes cleanly without an infinite loop |
| Fewer rows than one batch | All rows processed and marker advances properly |
| Row count is an exact multiple of batch size | Termination check does not re-read the final batch |
| Gaps in IDs | Does not skip data due to arithmetic increments on IDs |
| Failure in processing step | Checkpoint does not advance past incomplete work |
| Crash after sink write before checkpoint | Replay does not produce invalid side effects |
| Concurrent inserts during execution | Upper bound and consistency policy are respected |
| Calling job from an enclosing transaction | Detects lifecycle difference relative to design |
| Slow sink | Memory and queues remain bounded |

Test on large enough datasets to observe connection hold time and heap usage. A test with only a handful of rows verifies marker logic, not whether resources stay bounded at production job scale.

## 14. Implementation principles

Choose a stable advancement key, bound each query at the SQL level, and scope read transactions strictly as intended. Process batches without accumulating the entire result set, while bounding downstream queues and async steps.

For resumable tasks, design checkpointing and idempotency together. Batch reading succeeds only when SQL, MyBatis sessions, transactions, memory, and completion contracts all have clear boundaries.