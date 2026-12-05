# Read Count and Write Count in Spring Batch

> **Chapter:** Metrics
>
> **Module:** SPRING_BATCH_SCALING_OPERATIONS — Scaling Spring Batch for large data workloads through multi-threaded steps, parallel steps, partitioning, and appropriate distributed processing. This lesson focuses on two foundational metrics for measuring progress, finding bottlenecks, reconciling data, and operating jobs safely with retries/restarts.

## Learning Objectives

After this lesson, you will be able to:

1. Explain the exact meaning of `readCount` and `writeCount` in a `StepExecution`.
2. Distinguish between items read/passed to the writer and database rows actually inserted, updated, or sent to external systems.
3. Use `filterCount`, skip counters, `commitCount`, and `rollbackCount` to explain read/write differences.
4. Read counters via the Java API and `JobRepository` metadata; calculate throughput in context.
5. Interpret numbers accurately when a step runs multi-threaded, partitioned, retried, or restarted, avoiding double-counting across executions.

## 1. What Do Read Count and Write Count Measure?

In Spring Batch, counters are statistical data about **a single step execution** (`StepExecution`). The two most common metrics are:

| Counter | Primary meaning | Should NOT be interpreted as |
| --- | --- | --- |
| `readCount` | Number of items successfully received by the step's read phase from `ItemReader.read()`, typically non-`null` results recorded in step statistics | Number of SQL rows scanned, number of `read()` calls, total records in the source |
| `writeCount` | Number of output items successfully processed by the step's write phase through `ItemWriter` and recorded in step statistics | Number of database rows actually inserted/updated, number of requests successfully processed by the receiver |

By the `ItemReader` contract, `read()` returns an item or `null` to signal end of data; `null` is **not** a read item. With chunk-oriented processing, the framework collects statistics across the chunk lifecycle and persists state via `JobRepository`. Final counts must be interpreted alongside `BatchStatus`, commit/rollback status, and the specific execution being inspected.

~~~mermaid
flowchart TD
    A["ItemReader.read()"] --> B{"Returns an item?"}
    B -- "null: end of data" --> Z["Reading ends"]
    B -- "Yes" --> C["readCount increments when item<br/>is recorded by the step"]
    C --> D["ItemProcessor"]
    D --> E{"Result?"}
    E -- "null" --> F["filterCount"]
    E -- "Output item" --> G["ItemWriter.write(Chunk)"]
    G --> H["writeCount: output items<br/>successfully written"]
    E -- "Skipped exception" --> I["processSkipCount"]
    G -- "Skipped exception" --> J["writeSkipCount"]
~~~

The diagram above illustrates the **normal logical flow**, not the exact retry branches, rollback branches, or counter-update ordering in source code. In a fault-tolerant step, an item may be retried, and numbers should only be evaluated against the actual `StepExecution` state.

### A Tiny Example

The reader reads four orders: `A, B, C, D`. The processor returns `A, C, D` but returns `null` for `B` because the order is ineligible. The writer successfully writes three items:

| Counter | Result |
| --- | ---: |
| `readCount` | 4 |
| `filterCount` | 1 |
| `writeCount` | 3 |

There is **no error** in this scenario. `readCount > writeCount` is normal when business logic intentionally filters out items.

## 2. Why Can Read Count Differ from Write Count?

In a step with a processor and fault tolerance, differences typically involve:

- **Filter:** `ItemProcessor.process()` returns `null`; the item is read but not passed to the writer; recorded under `filterCount`.
- **Process skip:** The processor throws an exception permitted by the skip policy; counted in `processSkipCount`.
- **Write skip:** The writer encounters an item error permitted by the skip policy; the item is skipped during writing and counted in `writeSkipCount`.
- **Reader skip:** The reader throws an exception allowed to be skipped; increments `readSkipCount`, while a read error does not produce a corresponding successfully read item.
- **Retry/rollback:** The same item may be retried, and statistical contributions and commit states may change depending on transactions and fault-tolerance mechanisms.

Suppose 10,000 items are successfully read from input. The processor filters 300 items, skips 20 failing items, and the writer skips 5 more items; there is no one-to-many expansion at the Batch level, and all remaining chunks finish:

| Metric | Assumed value | Interpretation |
| --- | ---: | --- |
| `readCount` | 10,000 | Items successfully returned by the reader |
| `filterCount` | 300 | Items intentionally filtered out |
| `processSkipCount` | 20 | Failing items skipped in the processor |
| `writeSkipCount` | 5 | Failing items skipped in the writer |
| `writeCount` | 9,675 | Remaining output items successfully written |
| `readSkipCount` | 7 | Seven read errors skipped, **separate** from the 10,000 successfully read items |

In this **simple example under the stated assumptions**, a useful sanity check is:

~~~text
10,000 - 300 - 20 - 5 = 9,675

readCount - writeCount
    ≈ filterCount + processSkipCount + writeSkipCount
~~~

This is a **conditional reconciliation**, not an invariant that holds for every configuration. When a writer performs aggregation, changes item cardinality, writes to multiple tables per item, or the step rolls back/stops mid-way, do not assert that the equation above always holds. Likewise, do not add `readSkipCount` to `readCount` to infer how many source rows were actually traversed: retries and parse failures can produce multiple attempts for a single unit of data.

### Distinguishing Filter from Skip

| Scenario | Symptom | Related counter |
| --- | --- | --- |
| Order is out of processing scope | Processor returns `null` per business rules | `filterCount` |
| Invalid value causes parser to throw and is skipped | Reader throws, skip policy accepts | `readSkipCount` |
| Processor throws on a skippable failing item | No output for that item | `processSkipCount` |
| Writer throws on a skippable failing item | Failing item is not written after fault-tolerance handling | `writeSkipCount` |
| Transient DB error is retried and succeeds | Item is eventually written | May increment separate retry metrics; **not equivalent to** a write skip |

Do not conflate "not written" with "failed to write". Filtering is a business choice; skipping is an error-handling decision.

## 3. Write Count Is Not Necessarily the Number of Rows Actually Changed

`ItemWriter` receives **Spring Batch items**, whereas one item may map to 0, 1, or many side effects at the destination.

| Writer behavior | What `writeCount` reflects | Actual rows/effects |
| --- | --- | --- |
| Inserts each item as a new row | Items successfully processed by the writer | Usually equals inserted rows, if no conflicts and commit succeeds |
| PostgreSQL `ON CONFLICT DO NOTHING` | Items validly passing through the writer, including accepted duplicates | May result in **0 new inserted rows** for duplicate items |
| `UPDATE ... WHERE` matches no rows | If the writer treats 0 affected rows as valid, the item may still be counted | 0 rows updated |
| One item writes two tables or multiple rows | Batch output items | Multiple rows may change from a single item |
| Calls HTTP/API or publishes events | Items passing through the writer without throwing at that moment | Final delivery or downstream side effects must be reconciled separately |

For example, a writer receives 1,000 events, of which 100 already exist. With the PostgreSQL statement:

~~~sql
INSERT INTO imported_events(source_system, event_id, payload)
VALUES (:sourceSystem, :eventId, :payload)
ON CONFLICT (source_system, event_id) DO NOTHING;
~~~

If the writer accepts conflicts as a normal outcome, the write step may report `writeCount = 1,000` while only **900 new rows** appear. Therefore:

- `writeCount` measures **output work accepted by Batch**.
- Actual inserted/updated row counts must be measured via appropriate write results or querying target data.
- **Unique business events** must be reconciled using business keys and idempotency policies.

When designing a dashboard, separate `itemsWritten`, `rowsInserted`, `rowsUpdated`, `duplicateNoops`, and `conflictingPayloads` if the business needs that visibility. `writeCount` alone does not prove target data is complete or accurate.

## 4. Reading Counters via the Spring Batch API

These values belong to `StepExecution`. Commonly used APIs include:

~~~java
long readCount = stepExecution.getReadCount();
long writeCount = stepExecution.getWriteCount();
long filterCount = stepExecution.getFilterCount();

long readSkipCount = stepExecution.getReadSkipCount();
long processSkipCount = stepExecution.getProcessSkipCount();
long writeSkipCount = stepExecution.getWriteSkipCount();

long commitCount = stepExecution.getCommitCount();
long rollbackCount = stepExecution.getRollbackCount();
~~~

Example of a `StepExecutionListener` that logs a summary when a step ends. Sample code for **Spring Batch 5.x** with SLF4J:

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.batch.core.ExitStatus;
import org.springframework.batch.core.StepExecution;
import org.springframework.batch.core.StepExecutionListener;
import org.springframework.stereotype.Component;

@Component
public class StepCountLogger implements StepExecutionListener {

    private static final Logger log =
            LoggerFactory.getLogger(StepCountLogger.class);

    @Override
    public ExitStatus afterStep(StepExecution step) {
        log.info(
            "jobExecutionId={} stepExecutionId={} step={} status={} " +
            "read={} write={} filter={} readSkip={} processSkip={} " +
            "writeSkip={} commit={} rollback={}",
            step.getJobExecution().getId(),
            step.getId(),
            step.getStepName(),
            step.getStatus(),
            step.getReadCount(),
            step.getWriteCount(),
            step.getFilterCount(),
            step.getReadSkipCount(),
            step.getProcessSkipCount(),
            step.getWriteSkipCount(),
            step.getCommitCount(),
            step.getRollbackCount()
        );

        return null; // Keep the current ExitStatus without modifying the step result.
    }
}
~~~

Register the listener on the step you want to observe:

~~~java
@Bean
Step importStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<InputItem> reader,
        ItemProcessor<InputItem, OutputItem> processor,
        ItemWriter<OutputItem> writer,
        StepCountLogger stepCountLogger) {

    return new StepBuilder("importStep", jobRepository)
            .<InputItem, OutputItem>chunk(200, transactionManager)
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .listener(stepCountLogger)
            .build();
}
~~~

`InputItem` and `OutputItem` in the example are application-defined business data types; `reader`, `processor`, and `writer` are provided by their respective beans. `afterStep` is suitable for **logging a final summary snapshot**, whereas to monitor throughput continuously in a multi-hour job, take periodic window snapshots or use a dedicated metrics system.

### Reading Data from JobRepository

In Spring Batch's default metadata schema, the `BATCH_STEP_EXECUTION` table contains these columns:

~~~sql
SELECT
    STEP_EXECUTION_ID,
    JOB_EXECUTION_ID,
    STEP_NAME,
    STATUS,
    READ_COUNT,
    WRITE_COUNT,
    FILTER_COUNT,
    READ_SKIP_COUNT,
    PROCESS_SKIP_COUNT,
    WRITE_SKIP_COUNT,
    COMMIT_COUNT,
    ROLLBACK_COUNT
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
ORDER BY STEP_EXECUTION_ID;
~~~

The table and column names here follow the **default schema**; table names may differ if the system configures a custom prefix. Within an application, `JobExplorer` is the appropriate API for accessing `JobExecution`/`StepExecution` history without coupling code to metadata SQL.

Values stored in the repository are updated according to transaction boundaries and the step lifecycle. While a job is running, a snapshot may not yet reflect uncommitted chunks. Therefore, always record the **JobExecution/StepExecution IDs, status, and snapshot timestamp** together rather than storing a standalone count.

## 5. Measuring Processing Rate from readCount and writeCount

`readCount` and `writeCount` are **cumulative counters for a StepExecution**; to find the rate, compute the change over time.

~~~text
readThroughput  = (readCount(t2)  - readCount(t1))  / (t2 - t1)
writeThroughput = (writeCount(t2) - writeCount(t1)) / (t2 - t1)

Unit: items/second, with (t2 - t1) measured in seconds.
~~~

For example, a step has `writeCount = 50,000` at 10:00:00 and `writeCount = 65,000` at 10:00:30:

~~~text
writeThroughput = (65,000 - 50,000) / 30
                = 500 items/second
~~~

This is the **Batch output item rate**, not necessarily 500 new rows/second. If chunks are rolling back/retrying or the writer uses `DO NOTHING` deduplication, also observe the actual written row rate and target system latency.

### Diagnostic Ratios

~~~text
filterRate = filterCount / readCount

processSkipRate = processSkipCount / readCount

readToWriteRatio = writeCount / readCount
~~~

Only compute these ratios when the denominator is non-zero; clearly define the time interval, the same `StepExecution`, and processing-flow assumptions. `readToWriteRatio` is not a standalone quality measure: when business logic legitimately filters out 80% of data, a 20% ratio is **normal**. `readSkipCount` needs an appropriate denominator for read attempts, which usually cannot be derived accurately from `readCount` alone when retries occur.

| Observation | Possibilities to check | Additional data |
| --- | --- | --- |
| `readCount` grows quickly, `writeCount` grows slowly | Heavy processor filtering, slow processing, writer bottleneck, or many in-flight chunks | Filter/skip counts, CPU, processor/write latency, connection pool |
| Both counts are stationary | Reader stuck, source exhausted, threads blocked, step making no progress | Step status, logs, thread dump, DB wait, queues |
| High `writeCount` but target rows barely increase | Conflict/no-op, 0-row updates, writer transforms items, other transactions | Update counts, unique keys, DB rows inserted/updated |
| `rollbackCount` rises continuously | Deadlocks, timeouts, processing or writer errors | Retry logs, exceptions, DB lock wait, transaction latency |
| More threads do not improve write throughput | Reader/DB I/O/locks became the bottleneck | CPU, DB pool, disk/network, per-partition throughput |

For large workloads, test different concurrency levels under comparable conditions: same dataset, chunk size, source/target connections, infrastructure, and error thresholds. Higher thread counts do not automatically yield more items/second.

## 6. Reading Counts Across Scaling Models

### 6.1. Multi-threaded Step

Multiple threads process chunks of the **same StepExecution**. `readCount` and `writeCount` are **aggregated step metrics**, not per-thread counters. Chunks may finish **out of read order**; do not use differences between snapshots as proof that every source item at the beginning has committed in order.

If a non-thread-safe reader is shared across multiple threads, counters can still increase and look plausible even though actual data is duplicated or dropped. ID-based reconciliation between source and target remains mandatory.

### 6.2. Parallel Steps

Each step has its own `StepExecution` and set of counters. If two steps process **two different business entity types**, summing their `writeCount` values may be meaningless. Only sum them when steps are designed with the same item unit and non-overlapping data domains.

### 6.3. Partitioning

Each worker partition has an independent `StepExecution`. A dashboard should display:

- `partitionName` or worker step name, `StepExecutionId`, and status.
- Items read/written, throughput, and errors/rollbacks per partition.
- Aggregations across partitions confirmed to be **non-overlapping** within **one clearly selected processing attempt**.

For example, three partitions succeed on the first run processing 20,000, 30,000, and 50,000 items respectively. If each item produces one output item with no filtering or skipping, total `writeCount` can be 100,000. However, if the second partition fails after committing several chunks and is then restarted, **multiple StepExecutions may belong to the same logical partition**. In that case, summing all raw counters without considering execution attempt, commit state, and replay easily causes confusion.

~~~mermaid
flowchart TB
    M["Manager step / partitioner"]
    M --> P1["Worker A<br/>StepExecution A"]
    M --> P2["Worker B<br/>StepExecution B"]
    M --> P3["Worker C<br/>StepExecution C"]
    P1 --> K["Dashboard: ID, status,<br/>read/write/skip/rollback"]
    P2 --> K
    P3 --> K
    K --> V["Reconcile business keys at target<br/>before concluding data is complete"]
~~~

### 6.4. Retry and Restart

Distinguish between:

| Scope | Meaning |
| --- | --- |
| `JobInstance` | Job with the same identifying `JobParameters`; may have multiple executions on restart |
| `JobExecution` | A single execution/run attempt of a job, with its own status |
| `StepExecution` | A single execution of a specific step, with its own counters |
| Business record/event ID | Business identifier used to reconcile against duplicates or missing items |

A restart can create a new `JobExecution` and a new `StepExecution` for the remaining work. **Do not use `readCount` from only the restart attempt to infer the total job result**, nor blindly sum every `StepExecution` across retries/re-runs to count **unique items**. You must define whether you are measuring **total work processed across runs** or **final unique business outcomes**. Those two quantities are different.

Some chunks may have invoked the writer, rolled back, and retried. Counters and function invocation counts—especially when non-DB side effects exist—must be kept distinct. If a writer sends events/HTTP calls, downstream outcomes cannot be inferred from `writeCount` alone; you need idempotency keys, acknowledgements, and confirmation data from the target system.

## 7. An Operational Case Study

**Context:** A nightly job ingests 2 million transactions, split into 8 partitions reading by key range. Each partition writes to PostgreSQL using an upsert, and some transactions are older records that get skipped. On the latest run, the dashboard shows `readCount = 2,000,000` and `writeCount = 1,990,000` upon completion.

Operators should not immediately conclude "10,000 transactions are missing." Investigate in sequence:

1. Check whether all `StepExecution`s are `COMPLETED` or if any are `FAILED`, `STOPPED`, running, or restarted; group by the right partition set and execution attempt.
2. Check `filterCount`, `processSkipCount`, and `writeSkipCount` per partition. If 10,000 items in total were filtered according to business rules, the difference is normal.
3. Verify whether the upsert performs no-ops or updates, and separate items accepted by the writer from **new** rows in the database.
4. Reconcile the 2 million transactions by business key against the target table; investigate duplicate keys, invalid records, overlapping partition ranges, or source changes during the run.
5. Inspect `commitCount`, `rollbackCount`, and retry logs to see if errors caused chunks to reprocess. Check timeouts, lock waits, and connection pools if throughput dropped.
6. Compare per-partition speed. An unusually slow partition may point to skewed data distribution, poor queries/indexes, or lock contention.

If all 8 partitions completed and 10,000 items were legitimately filtered, a `writeCount` lower than `readCount` is **not an error**. Yet even when both counts match, the job must still reconcile to catch duplicate items, writer no-ops, or unconfirmed side effects.

## 8. Testing and Dashboard Practices

### Suggested Test Scenarios

| Scenario | Expected behavior to verify |
| --- | --- |
| Read all 100 records, writer writes all 100 | `readCount` and `writeCount` are both 100 when step finishes with no filter/skip |
| Processor returns `null` for 10/100 items | `filterCount = 10`; `writeCount = 90` in a simple flow |
| Reader fails to parse and skips validly | `readSkipCount` increments; do not confuse read errors with successfully read items |
| Writer hits deadlock, retry succeeds | `rollbackCount`/retry logs may increase; target results remain complete with no duplicates |
| Writer uses `ON CONFLICT DO NOTHING` | `writeCount` may exceed newly inserted rows; dashboard distinguishes the two metrics |
| Stop and restart mid-job | Dashboard does not double-count unique items just because multiple `StepExecution`s exist |
| Scale 1 → 4 → 8 threads | Compare delta writeCount/sec, CPU/DB/IO, rollbacks, duplicates, and job duration |

### Minimal Dashboard Template

| Group | Recommended fields |
| --- | --- |
| Identity and status | Job name, JobInstance/JobExecution/StepExecution IDs, step/partition name, status, start/end time |
| Throughput | `ΔreadCount/s`, `ΔwriteCount/s` over fixed time windows |
| Stream quality | `filterCount`, read/process/write skip counts, rates with clear definitions |
| Transactions and errors | `commitCount`, `rollbackCount`, retries/timeouts, exception types |
| Actual outcome | Rows inserted/updated/no-op, unique business keys, checksum/amount reconciliation where applicable |
| Resources | CPU, heap/GC, thread pool, datasource pool, query/writer latency, disk, and network |

Micrometer/Spring Batch observations can supply timing and operational metrics, but **do not assume** a timer/histogram corresponds to `StepExecution.readCount` or created database rows. If exporting to Prometheus/Grafana, choose appropriate metric types and control label cardinality: per-execution IDs are very helpful in logs/tracing, but should not arbitrarily become labels on long-lived time series.

### Self-Check Question

A job reads 50,000 events. The processor filters 5,000 items; the writer receives 45,000 items and uses `INSERT ... ON CONFLICT DO NOTHING`. After finishing, the table grows by only 30,000 rows. If the job reports `COMPLETED`, do these numbers contradict each other or prove data loss?

**Answer guidance:** Data loss cannot be concluded yet. `readCount = 50,000`, `filterCount = 5,000`, and `writeCount = 45,000` can be completely consistent; 15,000 items received by the writer may already have existed and became SQL no-ops. Reconcile business keys, conflict rules, and source/target data to distinguish valid duplicates from dropped items.

## References

- [Spring Batch Reference — Configuring a Step](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing.html): chunk lifecycle, transactions, and step statistics.
- [Spring Batch API — StepExecution](https://docs.spring.io/spring-batch/docs/current/api/org/springframework/batch/core/StepExecution.html): `getReadCount()`, `getWriteCount()`, and related counter getters.
- [Spring Batch Reference — Metadata Schema](https://docs.spring.io/spring-batch/reference/schema-appendix.html): metadata tables tracking `JobExecution` and `StepExecution`.
- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): multi-threaded steps, parallel steps, and partitioning.

> **Key takeaway:** `readCount` and `writeCount` tell you how many **items Spring Batch processed within a single StepExecution**. Read them alongside filters/skips, transactions, step status, throughput over time, and **target-side reconciliation** before concluding a job is correct or faster.
