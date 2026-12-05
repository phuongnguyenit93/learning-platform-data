# Unsafe Writers Under Multiple Threads in Spring Batch

When a Spring Batch job moves from sequential execution to a **multi-threaded step**, multiple chunks can invoke the same `ItemWriter` at overlapping times. A writer that behaves correctly on a single thread is not guaranteed to work properly when multiple threads write concurrently: lines get dropped, files get corrupted, counters drift, updates duplicate, or checkpoint state stops matching written data.

This lesson belongs to the **Thread Safety** chapter of the `SPRING_BATCH_SCALING_OPERATIONS` module. To scale large workloads using multi-threaded steps, parallel steps, partitioning, or distributed workers, we must distinguish **thread safety**, **transaction correctness**, **idempotency**, and **restartability**, and measure real bottlenecks before choosing a fix and concurrency level.

## 1. When Does the Problem Appear?

`ItemWriter<T>` receives a `Chunk<? extends T>` and performs write operations. In Spring Batch 5.x, the primary method has the signature:

```java
void write(Chunk<? extends T> chunk) throws Exception;
```

In a sequential step, typically only one chunk is written at a time. With a **multi-threaded step**, the executor can process multiple chunks concurrently within **a single `StepExecution`**. If the step uses a single writer instance, `write(...)` calls can overlap.

```mermaid
flowchart TD
    S["Multi-threaded step (1 StepExecution)"] --> T1["Thread A: chunk 1"]
    S --> T2["Thread B: chunk 2"]
    S --> T3["Thread C: chunk 3"]
    T1 --> W["Same ItemWriter instance"]
    T2 --> W
    T3 --> W
    W --> O["Target File / Database / API"]
```

**Important distinction:** in **local partitioning**, the manager creates multiple worker `StepExecution`s, each partition having its own `ExecutionContext`. When a writer is defined with `@StepScope`, each worker `StepExecution` receives its own instance. By contrast, `@StepScope` on an **unpartitioned multi-threaded step** creates only one instance **for the entire step execution**, not one writer per thread.

| Model | Unit of work distribution | When can the writer be shared? |
| --- | --- | --- |
| Sequential step | One chunk at a time | Typically no concurrent writes within the same step |
| Multi-threaded step | Multiple chunks inside one `StepExecution` | Threads invoke the same writer concurrently |
| Parallel steps | Multiple independent steps | If steps reference the same singleton writer or target resource |
| Local partitioning | Each partition is a `StepExecution` | If using a singleton writer, or multiple instances writing to the same file/record |
| Remote partitioning | Workers across processes/machines | Do not share Java objects, yet still contend on the same DB, file, or API |

Therefore, asking "is the writer thread-safe?" requires checking **both the in-JVM instance and the shared target resource**.

## 2. Three Failure Modes That Are Often Confused

| Issue | Root nature | Symptoms |
| --- | --- | --- |
| **Java thread safety** | Multiple threads access mutable state without synchronization | Lost updates, corrupted buffers, race conditions |
| **Transaction/concurrency correctness** | DB transactions or external operations are not coordinated | Lost updates, lock conflicts, partial writes, out-of-order effects |
| **Restart and idempotency** | The same record/side effect can be executed more than once | Duplicate events, duplicate file rows, double payments |

A **thread-safe** writer can still produce duplicate side effects if a message is sent before a DB transaction rolls back. Conversely, an idempotent `UPDATE` statement does not make a shared `ArrayList` thread-safe. Each layer must be verified independently.

## 3. Unsafe Writer Example: Shared Counter and List

Suppose we want to record a business log in chunk arrival order:

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.batch.item.Chunk;
import org.springframework.batch.item.ItemWriter;

record Invoice(long id, long amount) {}

public final class UnsafeAuditWriter implements ItemWriter<Invoice> {

    private final List<String> writtenLines = new ArrayList<>();
    private long nextSequence = 0;

    @Override
    public void write(Chunk<? extends Invoice> chunk) {
        for (Invoice invoice : chunk) {
            long sequence = ++nextSequence;
            writtenLines.add(sequence + "," + invoice.id());
        }
    }

    public List<String> snapshot() {
        return List.copyOf(writtenLines);
    }
}
```

This code has at least three bugs under concurrency:

1. `++nextSequence` is a read–modify–write operation, **not atomic**. Two threads can read the same value and emit duplicate sequence numbers.
2. `ArrayList` does not support concurrent `add` calls from multiple threads without synchronization. Data can be lost or its internal structure corrupted.
3. Calling `snapshot()` while the writer is modifying the list also risks reading an inconsistent state.

Even if `nextSequence` is replaced with `AtomicLong` and the list with a concurrent collection, the order of collected lines **still depends on thread scheduling**, not necessarily the input `id` order. If business rules require globally ascending order, the output organization must be redesigned.

A realistic equivalent is a writer holding a `StringBuilder`, `BufferedWriter`, file pointer, batch buffer, or shared counter in fields; multiple threads calling `write` mutate those fields concurrently.

## 4. Which Writers Require Extra Caution?

You cannot conclude a writer is thread-safe from its class name alone. You must read the implementation's public contract, see which fields are mutable, which lifecycle hooks hold state, and which delegates lie underneath.

| Writer type | Main risk when shared | How to check/handle |
| --- | --- | --- |
| `FlatFileItemWriter` | Buffer, file position, restart state, shared file resource | Treat as stateful; prefer one file per partition or synchronize writes and test restarts |
| Custom writer with `List`, `Map`, counter, buffer | Races when updating state | Eliminate shared mutable state, synchronize at the right scope, or use isolated instances |
| `JdbcBatchItemWriter` | Implementation designed to be thread-safe after configuration; SQL/DB risks remain | Do not mutate configuration at runtime; verify locking, idempotency, and transactions |
| Writer calling REST/message broker | HTTP client may be thread-safe, yet side effects may not be idempotent | Idempotency keys, retry/backoff, concurrency caps, outbox if appropriate |
| `CompositeItemWriter` | Depends on delegates and the resources they access | Audit every delegate; composite does not fix races inside delegates |
| Writer implementing `ItemStream` | `open/update/close` and `ExecutionContext` carry checkpoint state | Clarify who owns state and how restarts work; test failures |

**Key distinction:** `JdbcBatchItemWriter` can generally be called by multiple threads **after full configuration**, but that does not mean two transactions updating the same DB row are always business-safe. Java object thread safety and SQL contention correctness are two separate things.

## 5. Signs That a Writer Has a Race Condition

Concurrency bugs often stay hidden in single-threaded tests. When scaling from 1 to 4 or 8 threads, you may observe:

- Output files have fewer lines than the input or lines get interleaved/concatenated.
- Duplicate or missing IDs/sequences even though `JobExecution` still reports `COMPLETED`.
- Non-deterministic outputs: re-running the same dataset produces different hashes, counts, or orderings.
- `NullPointerException`, `ConcurrentModificationException`, or random I/O errors.
- Spring Batch's `WRITE_COUNT` does not match the business records actually committed at the destination.
- Restarts generate duplicate rows or overwrite a completed file from another partition.
- Writes to external APIs are sent multiple times after rollbacks, timeouts, or retries.

**Not every symptom proves a Java race condition.** DB triggers, isolation levels, mutating source data, duplicate chunk reads, transaction rollbacks, and wrong partition routing can produce similar symptoms. Use data invariant checks and per-`StepExecution` observability to isolate the root cause.

## 6. Approach 1: Use a Writer Designed for Concurrent Calls

For database updates, `JdbcBatchItemWriter` is a common choice. Once the bean is built, avoid mutating its configuration while the job runs; let each chunk execute inside the transaction managed by Spring Batch.

Spring Batch 5.x example with `Invoice` carrying `id` and a `processed` column in the `invoices` table:

```java
import javax.sql.DataSource;

import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;

@Configuration
class InvoiceWriterConfiguration {

    @Bean
    JdbcBatchItemWriter<Invoice> invoiceJdbcWriter(DataSource dataSource) {
        return new JdbcBatchItemWriterBuilder<Invoice>()
                .dataSource(dataSource)
                .sql("""
                     UPDATE invoices
                        SET processed = TRUE
                      WHERE id = :id AND processed = FALSE
                     """)
                .itemSqlParameterSourceProvider(
                        item -> new MapSqlParameterSource("id", item.id()))
                // Re-updating an already-processed record may affect 0 rows.
                .assertUpdates(false)
                .build();
    }
}
```

For the example above to run, the database needs an `invoices(id, processed, ...)` table; `Invoice` is the record defined in Section 3. The `processed = FALSE` predicate helps make updates safe to re-run, yet **`assertUpdates(false)` must not be used to mask all zero-row failures in production**. If business rules require every command to update exactly one record, clearly define when 0 rows is valid and alert on discrepancies.

A thread-safe JDBC writer **does not eliminate** the following problems:

- Two chunks selecting/writing the same ID due to a faulty reader or overlapping partition ranges.
- Transaction deadlocks or lock waits when contending on tables/indexes.
- Side effects outside the database being replayed after retries or crashes.
- Loss of global write ordering when chunks commit out of read order.

Therefore, SQL statements, uniqueness constraints, transactions, and idempotency must be designed alongside Java thread safety.

## 7. Approach 2: Synchronize Write Calls with `SynchronizedItemStreamWriter`

When reusing an existing writer that is not thread-safe (such as stateful file writers), Spring Batch provides `SynchronizedItemStreamWriter` to **serialize `write(...)` calls** on its delegate.

Example configuring a CSV writer in Spring Batch 5.x:

```java
import org.springframework.batch.item.file.FlatFileItemWriter;
import org.springframework.batch.item.file.builder.FlatFileItemWriterBuilder;
import org.springframework.batch.item.support.SynchronizedItemStreamWriter;
import org.springframework.batch.item.support.builder.SynchronizedItemStreamWriterBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.FileSystemResource;

@Configuration
class InvoiceCsvExportConfiguration {

    @Bean("invoiceCsvDelegate")
    FlatFileItemWriter<Invoice> invoiceCsvDelegate() {
        return new FlatFileItemWriterBuilder<Invoice>()
                .name("invoiceCsvDelegate")
                .resource(new FileSystemResource("output/invoices.csv"))
                .lineAggregator(item -> item.id() + "," + item.amount())
                .build();
    }

    @Bean
    SynchronizedItemStreamWriter<Invoice> invoiceCsvWriter(
            @Qualifier("invoiceCsvDelegate") FlatFileItemWriter<Invoice> delegate) {
        return new SynchronizedItemStreamWriterBuilder<Invoice>()
                .delegate(delegate)
                .build();
    }
}
```

When configuring the step, pass `invoiceCsvWriter` to `.writer(...)`; **do not pass both the delegate and the wrapper to parallel steps** if they write to the same file. The `output` directory must already exist or be prepared beforehand, and two independent job instances must not write to the same path simultaneously.

### Limitations of Wrapping with a Synchronized Writer

The wrapper solves a narrow problem: **preventing two `write(...)` calls on the same wrapper from executing concurrently**. It has important limitations:

1. `write(...)` is called sequentially, so if writing is the bottleneck there is **no speedup with more workers**. Reader/processor may still run concurrently, but threads will queue at the writer.
2. The wrapper does not combine the writer or external side effects into a single shared transaction with a DB, message broker, or filesystem.
3. For stateful writers with `ItemStream.open/update/close` and checkpointing, the full **lifecycle and restart** behavior must be checked. Serializing `write` alone does not prove state updates, chunk commits, and restarts are consistent.
4. Output can still follow the order of chunks that **finish first**, differing from input record order. `synchronized` does not sort data.
5. If the shared reader is also not thread-safe, wrapping the writer does not fix reader-side bugs.

This approach fits when protecting an unsafe writer for controlled execution or when reader/processor cost dominates while writing is very fast. If writing files accounts for most of the runtime, switch to a **one file per partition** design.

## 8. Approach 3: Dedicated Writer per Partition

With **partitioning**, each partition owns a separate `StepExecution` and `ExecutionContext`. Use `@StepScope` to instantiate a writer per `StepExecution`, and assign **non-overlapping** output resources.

For example, the manager places an `outputFile` entry in each context:

```java
// Inside Partitioner: each key is bound to an isolated and stable path.
ExecutionContext context = new ExecutionContext();
context.putString("outputFile", "output/run-42/invoices-p003.csv");
partitions.put("p003", context);
```

The writer bean reads the path from the context:

```java
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.file.FlatFileItemWriter;
import org.springframework.batch.item.file.builder.FlatFileItemWriterBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.FileSystemResource;

@Configuration
class InvoicePartitionWriterConfiguration {

    @Bean
    @StepScope
    FlatFileItemWriter<Invoice> invoicePartitionFileWriter(
            @Value("#{stepExecutionContext['outputFile']}") String outputFile) {
        return new FlatFileItemWriterBuilder<Invoice>()
                .name("invoicePartitionFileWriter")
                .resource(new FileSystemResource(outputFile))
                .lineAggregator(item -> item.id() + "," + item.amount())
                .build();
    }
}
```

Suppose there are `p000`, `p001`, `p002`, and `p003`; each context must specify a distinct path:

```text
output/run-42/invoices-p000.csv
output/run-42/invoices-p001.csv
output/run-42/invoices-p002.csv
output/run-42/invoices-p003.csv
```

**Why is this safer?** Each partition has its own writer instance and file, so threads never contend on the same buffer or file pointer. Once all workers finish, a separate aggregation step can merge the files in deterministic order; avoid having multiple partitions append directly to a single shared file.

Deployment requirements:

- Filenames must be **unique across partitions and across concurrently running job instances**, while remaining **stable when restarting the same job instance**.
- Ensure directories exist and have write permissions before opening files.
- Never rely on `Thread.currentThread().getName()` to name files: threads can be reused or differ after restart.
- Never generate a random filename on every `write`/restart without a durable mapping back to the original partition.
- `@StepScope` only isolates instances per `StepExecution`. If **a single partition step** itself runs multiple threads concurrently, that scoped writer can still receive concurrent writes.
- If workers run on different hosts, file paths must suit shared storage and remain accessible to the aggregation step.

Note: file writes do not automatically roll back when a DB transaction rolls back. Even with per-partition files, compatibility with `FlatFileItemWriter` checkpoints and mid-run worker failures must still be tested.

## 9. Approach 4: Redesign to Reduce Shared Mutable State

If a custom writer keeps stateful fields across chunks, consider:

1. **Making state local to `write(...)`** when it does not need to persist across calls; data formatting/transformation should be pure without shared buffers.
2. **Using writers with independent resources per partition** and deterministic contexts; prefer this when input/output domains can be partitioned.
3. **Using concurrency APIs with clear contracts** (such as `AtomicLong` for counters or concurrent queues) if shared state is genuinely needed; ordering, transactions, and checkpoints must still be proven right.
4. **Serializing inherently sequential write sections** when a shared resource cannot be removed; measure contention before adding more workers.
5. **Using durable mechanisms for non-DB side effects** such as transactional outbox, idempotency keys, unique business keys, and retries with backoff.

Example of a single-row update with an idempotent condition:

```sql
UPDATE invoices
SET processed = TRUE
WHERE id = :id
  AND processed = FALSE;
```

If multiple workers can encounter the same `id`, the conditional update prevents flipping the flag multiple times, but does not by itself stop two emails, two files, or two payments outside the transaction. Those cases require idempotency bound to a durable business identifier.

## 10. Why `synchronized` and `@StepScope` Are Not Silver Bullets

Different mechanisms address different boundaries:

| Mechanism | Primary guarantee | What it does not guarantee |
| --- | --- | --- |
| `synchronized` around `write` | One critical section of the writer at a time within the same JVM/object | Business ordering, DB rollback, deduplicated external side effects |
| `@StepScope` | Separate instance per `StepExecution` | Separate instance per thread within the same step execution |
| Non-overlapping partition ranges | Two partitions are not assigned the same source records by design | No conflicts on other DB tables, indexes, files, or APIs |
| Thread-safe JDBC writer | Java implementation can be called from multiple threads per class contract | Transaction isolation and business correctness under concurrency |
| Unique constraint/idempotency key | Limits certain duplicate effects at the target system | Thread-safe readers or file buffers |

A simple decision flow:

```mermaid
flowchart TD
    A["Writer running in a multi-threaded environment?"] --> B{"Mutable state / shared resource?"}
    B -- No --> C["Verify thread-safety contract and business logic"]
    B -- Yes --> D{"Can output be split per partition?"}
    D -- Yes --> E["StepScope + isolated writer/output"]
    D -- No --> F{"Does synchronized writing meet throughput?"}
    F -- Yes --> G["Synchronized writer + restart testing"]
    F -- No --> H["Redesign output, staging/outbox, or fan-in step"]
    C --> I["Stress test correctness + retry/restart"]
    E --> I
    G --> I
    H --> I
```

## 11. Checkpoints, Restarts, and Data Ordering

### 11.1. A Successful Write Is Not Necessarily Checkpointed

In chunk-oriented processing, Spring Batch manages transactions and saves reader/writer state (when implementing `ItemStream`) into `ExecutionContext`. An external side effect can happen before metadata commits. When a worker crashes and restarts, the same chunk can be executed again.

Example:

```text
Chunk C reads 100 records
  -> Writer sends 100 messages to broker outside transaction
  -> Sending finishes, DB transaction rolls back
  -> Restart re-reads chunk C
  -> 100 messages may be sent again
```

Even with a single-threaded writer, this scenario can happen. Solve it with consumer idempotency or an outbox/transactional mechanism matching required delivery guarantees.

### 11.2. Do Not Confuse Thread Safety with Order Preservation

Suppose chunks contain IDs:

```text
Chunk A: 1..100
Chunk B: 101..200
Chunk C: 201..300
```

In a multi-threaded step, `Chunk C` can finish processing before `Chunk A`. A synchronized writer writes one chunk at a time, **but chunk write order depends on when each reaches the lock**. If the file must be sorted ascending by ID, partition and merge files in order, sort after export, or use sequential processing on the order-sensitive stage.

### 11.3. Improper Writer State Saving Can Cause Data Loss

`FlatFileItemWriter` tracks output state for restarts; when multiple threads write or update checkpoints within one `StepExecution`, consistency between file position and committed chunks must be verified. Do not blindly set `saveState(false)` just to silence synchronization warnings: doing so can make the job **unable to restart accurately** from prior checkpoints.

With file-based partitioning, keep output paths, partition keys, and input snapshots stable within the same `JobInstance`. On restart, already-completed partitions are typically skipped under default policy, while failed partitions can re-execute.

## 12. Verifying Thread Safety: Measure Actual Outputs, Not Just Logs

A concise yet effective testing process:

1. **Prepare a fixed dataset** with N unique records; store the reference list of PKs/IDs.
2. Run a baseline with **1 worker** and capture output/verify exact record counts.
3. Repeat the same workload with **2, 4, and 8 workers**, across multiple runs and sufficient data/load to encourage overlapping `write` calls.
4. Check business invariants: row count, distinct ID count, uniqueness, checksums where applicable, and zero corrupted files or missing/duplicate records.
5. Intentionally inject slowdowns in the writer/DB or varying chunk processing times to expose races and order inversions. Never rely on a single green run.
6. Trigger errors/rollbacks/crashes at controlled points, restart **the same `JobInstance`**, and verify final output.
7. Collect `StepExecution` status, `READ_COUNT`/`WRITE_COUNT`, `ROLLBACK_COUNT`, throughput, connection wait times, lock contention, and writer lock wait times.

When outputs go to a table with business key `invoice_id`, you can reconcile with:

```sql
-- Records that actually have output (does not replace input verification).
SELECT COUNT(*) AS total_rows,
       COUNT(DISTINCT invoice_id) AS unique_invoices
FROM invoice_export_result
WHERE run_id = :runId;

-- Invoices written more than once.
SELECT invoice_id, COUNT(*) AS occurrences
FROM invoice_export_result
WHERE run_id = :runId
GROUP BY invoice_id
HAVING COUNT(*) > 1;
```

These queries are only example checks if your system has such a result table. To detect **missing** records, you must also diff the expected input ID set against the output ID set, not merely compare `COUNT(*)`. If the target table has a unique constraint, duplicate inserts may be rejected; logs and retry counts are crucial signals in that case.

Never treat `JobExecution=COMPLETED` or `WRITE_COUNT=N` as sufficient proof: counters may reflect items passed to the writer while non-transactional side effects lack durability or uniqueness guarantees.

## 13. Balancing Thread Safety and Performance

A writer locking the entire `write` method may protect its internal buffers while turning writing into a bottleneck. Measure **writer lock wait time** before and after wrapping with synchronization.

| Observation | Possible explanation | Adjustment |
| --- | --- | --- |
| Adding threads does not raise throughput; writer lock wait is high | Writer is serializing every chunk | Split files/outputs by partition, optimize writes, or reduce threads |
| Writer lock wait is low; DB CPU and lock wait are high | Bottleneck is in SQL/DB | Tune indexes/queries/transactions, reduce contention, and size pools |
| App CPU saturated while writer is idle | Reader/processor is CPU-bound | Optimize computation, align worker count with effective CPU |
| All outputs present but out of order | Chunks complete out of input order | Ordered fan-in or sequential processing for order-sensitive stages |
| Normal runs succeed; restarts create duplicates | Non-idempotent side effects or broken checkpoints | Outbox/idempotency, audit `ItemStream` and commit boundaries |
| Each partition has its own writer yet files still corrupt | Multiple partitions target the same resource | Fix output path generation and isolate per partition |

For large workloads, **parallelizing reader/processor while keeping the write stage sequential** can make sense when processing is heavy and writing is lightweight. Conversely, if the writer dominates total runtime, split outputs by partition or change the storage architecture; simply adding threads will not bypass a shared write bottleneck.

## 14. Practical Scenarios

### Scenario A: Exporting Millions of Records to One CSV

A singleton `FlatFileItemWriter` receives data from multiple threads. After enabling an executor, rows occasionally go missing and the file is unordered. Simply adding `synchronized` avoids overlapping `write` calls, yet still fails to guarantee data ordering or clean file recovery.

**Implementation direction:** switch to partitioning; create a `@StepScope` writer per partition writing to a stable per-partition filename. At the end of the job, run an explicit, ordered merge step and publish the final file only after verifying all partitions completed.

### Scenario B: Updating Status of Millions of Invoices

The writer uses `JdbcBatchItemWriter` with an update SQL keyed by PK. The bean can be called concurrently, yet if two workers receive overlapping ranges, their updates are not independent. Beyond Java thread safety, you must verify non-overlapping partitions and apply appropriate DB constraints/idempotency.

**Implementation direction:** split non-overlapping primary key ranges, check transactions/DB locks, use consistent SQL, and tune concurrency to match the JDBC pool and DB capacity.

### Scenario C: Sending Payment Requests or Notifications via API

An HTTP client can be shared across threads, yet timeouts leave the client uncertain whether the server processed the request. Retries can send the same command again.

**Implementation direction:** attach a deterministic idempotency key per business command, require the target server to handle repeated requests safely, add circuit breakers/backoff, and monitor retries. Do not use in-JVM `synchronized` as a cross-machine or post-restart deduplication mechanism.

## 15. Self-Check

**Question 1.** A multi-threaded step uses a `@StepScope FlatFileItemWriter`. Why can't we conclude there is one writer per thread?

**Answer:** `@StepScope` creates one instance per `StepExecution`. A multi-threaded step still has a single `StepExecution` shared across chunk worker threads, so that instance can be shared.

**Question 2.** Does wrapping with `SynchronizedItemStreamWriter` guarantee the CSV file is sorted by PK?

**Answer:** No. It serializes `write`, but chunks can reach the writer in a different order from read order. A sorting mechanism or deterministic ordered merge is required.

**Question 3.** If `JdbcBatchItemWriter` is designed to be thread-safe, do we still need to check partition overlap, DB locks, and retries?

**Answer:** Yes. Java thread safety does not replace transaction correctness, idempotency, and proper work partitioning.

**Question 4.** When restarting a job that sends messages outside the DB, recipients observe duplicate messages even though the writer uses only one thread. Is this necessarily a thread-safety bug?

**Answer:** No. It can happen between sending the side effect and committing/checkpointing. Idempotency or an appropriate guaranteed-delivery mechanism is required.

## 16. References

- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): multi-threaded step, parallel step, and partitioning architectures.
- [Spring Batch Reference — Readers and Writers](https://docs.spring.io/spring-batch/reference/readers-and-writers.html): `ItemReader`/`ItemWriter` implementations.
- [Spring Batch API — ItemWriter](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/item/ItemWriter.html): `write(Chunk<? extends T>)` contract.
- [Spring Batch API — SynchronizedItemStreamWriter](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/item/support/SynchronizedItemStreamWriter.html): synchronized write wrapper.
- [Spring Batch API — JdbcBatchItemWriter](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/item/database/JdbcBatchItemWriter.html): JDBC writer and post-configuration thread-safety conditions.
- [Spring Batch API — FlatFileItemWriter](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/item/file/FlatFileItemWriter.html): file writer and output state for restarts.

> **Takeaway:** before increasing thread counts, verify whether your writer holds mutable state or shares a resource. Pick a writer that satisfies the concurrency contract, isolate instances/resources per partition, or synchronize the write boundary only when justified; then verify **data completeness, zero duplicate side effects, accurate restarts, and measured throughput**. Thread safety is necessary for scaling Spring Batch safely, but it must go hand in hand with transaction and operational design.
