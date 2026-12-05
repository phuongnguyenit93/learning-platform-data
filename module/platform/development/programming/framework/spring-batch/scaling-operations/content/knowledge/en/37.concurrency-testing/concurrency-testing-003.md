# Test local partitioning

In Spring Batch, **local partitioning** splits a data processing step into multiple **worker StepExecutions** running on different threads **within the same JVM**. The manager step creates the partition list, a `PartitionHandler` distributes work via a `TaskExecutor`, and each worker step receives its own `ExecutionContext` to read/write its assigned data slice. This model helps utilize multiple CPUs, overlap I/O time, and process large sources; at the same time, it introduces risks of **overlapping or missing partitions, improperly shared bean state, database contention, unpredictable retry/restart, and tests that stay "green" even when execution is actually sequential**.

This lesson belongs to the **Testing concurrency** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The module aims to scale Spring Batch for large data workloads through multi-threaded steps, parallel steps, partitioning, and suitable distributed models; measuring bottlenecks, ensuring thread safety, retry/restart, job operations, and selecting architectures based on real resources. The content focuses on **evidence-based local partitioning testing**: from partition ranges, actual concurrency, `ExecutionContext` isolation, JDBC transactions, and output to fault injection, restart, and load testing.

> **Principle:** a `JobExecution` with `BatchStatus.COMPLETED` **does not by itself prove** that every record was processed exactly once, that partitions do not overlap, or that multiple workers actually ran simultaneously. Concurrency testing must separate **data correctness**, **actual parallelism**, and **recoverability**; all three require dedicated assertions.

## 1. Learning objectives

After this lesson, you can:

1. Explain the roles of `PartitionStep`, `Partitioner`, `TaskExecutorPartitionHandler`, `TaskExecutor`, worker `StepExecution`, and `ExecutionContext`.
2. Build data fixtures and partition using **half-open** key ranges `[startInclusive, endExclusive)` with stable identifiers.
3. Verify partitions have **no overlap**, **no gaps**, match the right tenant/batch scope, and work with empty/sparse inputs.
4. Distinguish `gridSize`/partition count from **actual concurrent thread count**; use `CountDownLatch`/`CyclicBarrier` to prove concurrency.
5. Create `@StepScope` worker readers, avoiding sharing `ItemStream` instances with mutable cursors across partitions.
6. Verify `JobRepository` records the right number of `StepExecution`s, counts, statuses, and restart capability.
7. Use idempotent writers, unique business keys, and verify data by **key set and values**, not just `COUNT(*)`.
8. Inject faults precisely in one partition, a chunk transaction, or before/after commit to test rollback/restart.
9. Measure lock contention, connection pools, executor queues, throughput, skew, and the effect of increasing `gridSize`.
10. Distinguish local partitioning tests from multi-threaded step, parallel flows, and remote partitioning tests.

**Running scenario:** a job imports 40,000 transactions for `batchKey=daily-settlement-2026-11-26` from an immutable staging table. The manager creates four partitions by `record_id` and uses four threads. Workers read data within their assigned range, normalize amounts, and write to PostgreSQL. The test suite must prove **every valid record belongs to exactly one partition, all outputs are accurate, and restarting a failed partition does not duplicate business effects**.

## 2. Local partitioning architecture under test

~~~mermaid
flowchart TB
    J["JobExecution"] --> M["Manager PartitionStep"]
    M --> P["Partitioner / ExecutionContext ranges"]
    M --> H["TaskExecutorPartitionHandler"]
    H --> E["TaskExecutor: bounded threads"]
    E --> W0["workerStep:partition0"]
    E --> W1["workerStep:partition1"]
    E --> W2["workerStep:partition2"]
    E --> W3["workerStep:partition3"]
    W0 --> DB[("Business database")]
    W1 --> DB
    W2 --> DB
    W3 --> DB
    W0 -. "StepExecution metadata" .-> JR[("JobRepository")]
    W1 -. "StepExecution metadata" .-> JR
    W2 -. "StepExecution metadata" .-> JR
    W3 -. "StepExecution metadata" .-> JR
    M -. "Manager metadata" .-> JR
~~~

In local partitioning:

- **Manager step** orchestrates; it does not necessarily read individual business items directly.
- **Partitioner** returns `Map<String, ExecutionContext>`. Each key identifies a partition, and each context holds the data range the worker will receive.
- **PartitionHandler** runs the worker steps; `TaskExecutorPartitionHandler` uses a local executor to invoke worker steps within the **same JVM**.
- **Worker step** is still a regular Spring Batch step with reader, processor, writer, transaction/chunk, listeners, skip/retry, and metadata.
- **JobRepository** manages both manager and worker `StepExecution`s, statuses, and counters to support operations and restart.

**Do not call this model remote partitioning:** local requires no broker or separate worker JVMs. Remote partitioning additionally requires testing transport, request/reply correlation, leases, and node crashes. In local partitioning, thread safety, shared datasources, executors, and process crashes are the primary focus.

## 3. Distinguishing concurrency types so you don't test the wrong thing

| Model | Unit of parallelism | Where is the reader? | Typical tests |
| --- | --- | --- | --- |
| **Multi-threaded step** | Multiple chunks of **one StepExecution** | May be a single reader called from multiple threads | Shared reader/processor/writer thread safety, chunk ordering |
| **Local partitioning** | Multiple **worker StepExecutions** | Each partition has its own reader/state by design | Partition boundaries, `ExecutionContext`, concurrency, per-worker restart |
| **Parallel steps/flows** | Different steps/flows | Per step | Branch ordering, dependencies, data races across flows |
| **Remote partitioning** | Worker steps across multiple JVMs/nodes | Worker JVM | Broker, failover, correlation, duplicate dispatch |
| **Remote chunking** | Chunks dispatched over middleware | Manager holds reader; workers process/write | Request/reply, ACK, duplicate chunks, and remote workers |

In local partitioning, `Step` can be a **shared configuration bean**, yet each worker executes a distinct `StepExecution`. A singleton reader with a mutable cursor **does not become thread-safe simply because it is used in a partitioned step**. Use `@StepScope` or a factory creating a separate reader per worker execution, and verify the exact instance count and lifecycle in integration tests.

## 4. Three mandatory layers of evidence

| Layer | Required assertions | Insufficient assertions |
| --- | --- | --- |
| **Partition correctness** | Union of ranges = entire source snapshot; no overlap/gaps; right tenant/version | `partitioner.partition(4).size() == 4` |
| **Actual concurrency** | At least 2 workers present together at a barrier; appropriate thread IDs/names and max active | Executor has `corePoolSize=4` or `gridSize=4` |
| **Business correctness** | Expected key set/values = output; no duplicates/extras; valid statuses/counts | Job `COMPLETED` or output `COUNT(*)` matches |
| **Recovery correctness** | After fault/restart: no lost work, no duplicated effects, failed partitions have proper outcome | Second job run throws no exception |
| **Resource safety** | DB pool, executor queue, locks, latency stay within limits | High CPU or a one-time throughput bump |

Every test must make clear **what it proves and what it does not prove**. For example, a `CountDownLatch` test confirming concurrency **does not** replace SQL reconciliation; SQL reconciliation confirming final output **does not** prove parallel execution.

## 5. Preparing immutable fixtures and expected outcomes

Assume the source is PostgreSQL staging:

~~~sql
CREATE TABLE staged_payment (
    batch_key    VARCHAR(120) NOT NULL,
    record_id    BIGINT NOT NULL,
    tenant_id    VARCHAR(100) NOT NULL,
    amount       NUMERIC(18,2) NOT NULL,
    PRIMARY KEY (batch_key, record_id)
);

CREATE TABLE normalized_payment (
    batch_key    VARCHAR(120) NOT NULL,
    record_id    BIGINT NOT NULL,
    tenant_id    VARCHAR(100) NOT NULL,
    net_amount   NUMERIC(18,2) NOT NULL,
    PRIMARY KEY (batch_key, record_id)
);

CREATE INDEX idx_staged_payment_range
    ON staged_payment (batch_key, record_id);
~~~

**The data fixture should include diverse distributions:**

1. **Contiguous sequence**: 0..39,999 to clearly inspect unions and boundaries.
2. **Gapped sequence**: IDs 1, 2, 9, 100, 10,000 to prove range queries do not require contiguous IDs.
3. **Empty source** and single-record source.
4. **Boundary points**: IDs equal to `startInclusive`, right before `endExclusive`, and equal to `endExclusive`.
5. **Two tenants/batches** sharing the same record IDs to catch missing batch/tenant predicates.
6. **Immutable input**: the `batch_key` snapshot must not be appended to or mutated between the test and restart.
7. **Verifiable values**: expected net amounts should be computed independently from the processor so the test does not merely replicate the same bug.

**Do not use unfixed random seeds in correctness tests**. When running stress/probabilistic tests, save the seed and fixture manifest to reproduce failures. Each test should clean up by its own `batchKey`, never executing a global `DELETE FROM output` when multiple tests run concurrently.

## 6. Using half-open ranges for partitions

An easily verifiable split is `[startInclusive, endExclusive)`:

~~~text
Source IDs: 0 ... 19
gridSize = 4

partition0: [0, 5)    -> 0..4
partition1: [5, 10)   -> 5..9
partition2: [10, 15)  -> 10..14
partition3: [15, 20)  -> 15..19
~~~

Compared to closed intervals, half-open ranges prevent a boundary record from appearing in two partitions when one person writes `BETWEEN start AND end` while another uses `start=end+1`.

The read predicate **must match** the partition contract:

~~~sql
SELECT record_id, tenant_id, amount
FROM staged_payment
WHERE batch_key = :batchKey
  AND record_id >= :startInclusive
  AND record_id <  :endExclusive
ORDER BY record_id;
~~~

Do not accidentally use `BETWEEN :startInclusive AND :endExclusive`: PostgreSQL `BETWEEN` is inclusive on both ends, causing overlaps. If tenant isolation is required, add `tenant_id=:tenantId` or ensure `batchKey` is already a validated namespace; tests must prove records from other tenants do not leak into the output.

## 7. Range-based Partitioner example in Spring Batch 5.x

Java 17+ example with bounds locked from an **immutable source snapshot**:

~~~java
import java.util.LinkedHashMap;
import java.util.Map;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;

final class HalfOpenRangePartitioner implements Partitioner {
    private final long minInclusive;
    private final long maxExclusive;
    private final String batchKey;

    HalfOpenRangePartitioner(long minInclusive,
                             long maxExclusive,
                             String batchKey) {
        if (minInclusive > maxExclusive) {
            throw new IllegalArgumentException("Invalid bounds");
        }
        this.minInclusive = minInclusive;
        this.maxExclusive = maxExclusive;
        this.batchKey = batchKey;
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        if (gridSize <= 0) {
            throw new IllegalArgumentException("gridSize must be > 0");
        }
        long total = Math.subtractExact(maxExclusive, minInclusive);
        if (total == 0) {
            // Test contract: do not create empty partitions.
            // Manager workflow must handle empty input explicitly.
            return Map.of();
        }

        int count = (int) Math.min((long) gridSize, total);
        long base = total / count;
        long remainder = total % count;
        Map<String, ExecutionContext> result = new LinkedHashMap<>();
        long start = minInclusive;

        for (int i = 0; i < count; i++) {
            long size = base + (i < remainder ? 1 : 0);
            long end = Math.addExact(start, size);
            ExecutionContext ctx = new ExecutionContext();
            ctx.putString("batchKey", batchKey);
            ctx.putLong("startInclusive", start);
            ctx.putLong("endExclusive", end);
            result.put("partition" + i, ctx);
            start = end;
        }

        if (start != maxExclusive) {
            throw new IllegalStateException("Partition coverage mismatch");
        }
        return result;
    }
}
~~~

**Conditions:**

- `maxExclusive` is an **exclusive** bound and must be taken accurately from the snapshot. For example, if the source's highest ID is `39_999`, then `maxExclusive=40_000`, with overflow checking.
- `Math.subtractExact`/`Math.addExact` help detect arithmetic overflow; for very large ID domains or `Long.MAX_VALUE`, a strategy is needed to avoid `max+1` overflow.
- `gridSize` is a **splitting hint/budget**, not necessarily the exact number of partitions returned. When the range only has 2 units and `gridSize=8`, the example returns 2 partitions.
- Map keys `partition0`, `partition1`... must remain **stable across restarts** of the same `JobInstance` and input snapshot. Do not use UUIDs or the current timestamp as partition keys.
- With **sparse IDs**, some partitions may contain **0 records** even though the ID range is non-empty; this is valid for range partitioning, though it affects load balancing.
- Returning `Map.of()` for an empty source is **this example's policy**, not a guarantee that the framework will automatically produce a `COMPLETED` step as desired; you must have an empty-work integration test or choose an explicit no-op flow.

## 8. Unit testing partitioner invariants

Verify at least four properties:

1. Each range is valid: `start < end`.
2. Sorted by start, ranges are adjacent: `end(i) == start(i+1)`.
3. Start/end boundaries: `start(0)==min` and `end(last)==maxExclusive`.
4. The sum of range lengths equals `maxExclusive-minInclusive`; results are independent of thread scheduling.

~~~java
@Test
void partitionRangesAreDisjointAndCoverWholeDomain() {
    Map<String, ExecutionContext> partitions =
            new HalfOpenRangePartitioner(0, 23, "batch-A")
                    .partition(4);

    List<ExecutionContext> ordered = partitions.values().stream()
            .sorted(Comparator.comparingLong(
                    c -> c.getLong("startInclusive")))
            .toList();

    assertEquals(4, ordered.size());
    assertEquals(0, ordered.get(0).getLong("startInclusive"));
    assertEquals(23, ordered.get(3).getLong("endExclusive"));

    long sum = 0;
    long previousEnd = 0;
    for (ExecutionContext ctx : ordered) {
        long start = ctx.getLong("startInclusive");
        long end = ctx.getLong("endExclusive");
        assertEquals(previousEnd, start);
        assertTrue(start < end);
        sum += end - start;
        previousEnd = end;
        assertEquals("batch-A", ctx.getString("batchKey"));
    }
    assertEquals(23, sum);
}
~~~

### Edge case matrix

| Input | `gridSize` | Expected |
| --- | ---: | --- |
| `[0,20)` | 4 | 4 non-overlapping ranges, covering all 20 IDs |
| `[0,23)` | 4 | Evenly split 6,6,6,5; no lost remainder IDs |
| `[10,11)` | 8 | 1 non-empty range |
| `[10,10)` | 4 | Clear empty-work policy, no crash |
| `[100,150)` | 1 | Single range, does not prove concurrency |
| `[0,100)` | 0 | Rejects invalid configuration |
| Sparse IDs [1,9,100] | 4 | Complete range union; reader selects only existing IDs |
| IDs near long limit | 4 | No overflow when computing exclusive bound |
| Two tenants with same IDs | 4 | Predicate does not cross tenants |

If using **file-list partitioning** instead of ranges, replace range coverage with **each immutable file identity appearing exactly once**, no files outside the manifest, and no duplicate file across two `ExecutionContext`s. There is no need to assume every partition contains the exact same number of files.

## 9. Property-based testing to uncover subtle boundary bugs

Write a generator producing valid `minInclusive`, `maxExclusive`, and `gridSize`, then check `start/end/coverage` invariants across hundreds of configurations. For small domains, you can construct an **expected ID set** to verify independently rather than merely summing sizes:

~~~text
Expected = { min, min+1, ..., maxExclusive-1 }
Actual = union(IDs of all partitions)

Assert Actual == Expected.
Assert each ID has frequency == 1.
~~~

For example, seed 42, domain from -50 to 150, `gridSize` from 1 to 32. Ensure the generator avoids `Long` overflow before passing bounds to the partitioner. **Partitioner property tests do not replace reader query integration tests**, because SQL could mistakenly use inclusive bounds or omit a batch predicate even when the partitioner itself is correct.

## 10. Building a test model with an independent expected output

Suppose a simple business rule: `netAmount = amount * 0.95` rounded to 2 decimal places using `HALF_UP`, but expected values are computed from **independent fixtures/SQL** in the test to avoid copy/pasting processor logic.

~~~text
Staging:
 (batch-A, id=0, tenant=A, amount=100.00)
 (batch-A, id=1, tenant=A, amount=200.00)
 (batch-A, id=9, tenant=B, amount=300.00)
 (batch-B, id=1, tenant=X, amount=999.00)

Expected output for batch-A only:
 id 0 = 95.00
 id 1 = 190.00
 id 9 = 285.00

No id 1 from batch-B in batch-A output.
~~~

When running concurrency tests, do not compare **partition commit order** against ID order. Workers may finish in arbitrary schedules; only require **the right set/key/value**. If real business logic requires ordering, design a dedicated serialization/ordering contract rather than forcing it falsely onto local partitioning.

## 11. Worker readers must be isolated per StepExecution

With ID-range partitioning, a `@StepScope` reader receives bounds from `stepExecutionContext` and maintains per-worker cursor/state.

~~~java
record PaymentRow(
        String batchKey,
        long recordId,
        String tenantId,
        BigDecimal amount) {}

record PaymentResult(
        String batchKey,
        long recordId,
        String tenantId,
        BigDecimal netAmount) {}

@Bean
@StepScope
JdbcCursorItemReader<PaymentRow> paymentReader(
        DataSource dataSource,
        @Value("#{stepExecutionContext['batchKey']}") String batchKey,
        @Value("#{stepExecutionContext['startInclusive']}") Long start,
        @Value("#{stepExecutionContext['endExclusive']}") Long end) {

    return new JdbcCursorItemReaderBuilder<PaymentRow>()
            .name("paymentReader")
            .dataSource(dataSource)
            .sql("""
                    SELECT batch_key, record_id, tenant_id, amount
                    FROM staged_payment
                    WHERE batch_key = ?
                      AND record_id >= ?
                      AND record_id < ?
                    ORDER BY record_id
                    """)
            .preparedStatementSetter(ps -> {
                ps.setString(1, batchKey);
                ps.setLong(2, start);
                ps.setLong(3, end);
            })
            .rowMapper((rs, rowNum) -> new PaymentRow(
                    rs.getString("batch_key"),
                    rs.getLong("record_id"),
                    rs.getString("tenant_id"),
                    rs.getBigDecimal("amount")))
            .saveState(true)
            .build();
}
~~~

**How to read this pattern:**

- `@StepScope` creates a reader per worker `StepExecution`, avoiding sharing a mutable cursor across workers.
- Bounds come from **distinct** `ExecutionContext`s per partition, not from a static variable or mutable singleton.
- The reader persists state into metadata when the framework opens/updates `ItemStream`; reader names must not collide on state keys **within the same StepExecution**. Worker `StepExecution`s have isolated contexts, so using a consistent reader name is normally appropriate.
- `ORDER BY record_id` keeps ordering stable **within a partition** given an immutable snapshot; it does not enforce completion order across partitions.
- `JdbcCursorItemReader` holds a JDBC cursor/connection for its lifecycle, so pool sizing and connection lifetime must be measured. If the datasource cannot hold many long-lived cursors, consider a paging reader with a unique sort key, while still ensuring snapshot consistency.
- Null or invalid bounds in the context must **fail fast**, never defaulting to `start=0`/`end=MAX` which would cause multiple workers to scan the entire table.

**Warning:** `@StepScope` does not automatically protect a stateful singleton writer or other mutable services. It only manages bean scope; races can still occur in processors, caches, counters, non-thread-safe formatters, and downstream systems.

## 12. Pure processor and replay-safe writer

In the example below, the processor holds no mutable state across items:

~~~java
@Bean
ItemProcessor<PaymentRow, PaymentResult> normalizePayment() {
    return row -> new PaymentResult(
            row.batchKey(),
            row.recordId(),
            row.tenantId(),
            row.amount()
                    .multiply(new BigDecimal("0.95"))
                    .setScale(2, RoundingMode.HALF_UP));
}
~~~

The writer uses a **business key** `(batch_key, record_id)`, allowing replay without creating two rows:

~~~java
@Bean
JdbcBatchItemWriter<PaymentResult> paymentWriter(DataSource ds) {
    return new JdbcBatchItemWriterBuilder<PaymentResult>()
            .dataSource(ds)
            .sql("""
                    INSERT INTO normalized_payment(
                        batch_key, record_id, tenant_id, net_amount)
                    VALUES (:batchKey, :recordId, :tenantId, :netAmount)
                    ON CONFLICT (batch_key, record_id) DO NOTHING
                    """)
            .itemSqlParameterSourceProvider(item ->
                    new MapSqlParameterSource()
                            .addValue("batchKey", item.batchKey())
                            .addValue("recordId", item.recordId())
                            .addValue("tenantId", item.tenantId())
                            .addValue("netAmount", item.netAmount()))
            .assertUpdates(false)
            .build();
}
~~~

**Important limitation:** `ON CONFLICT DO NOTHING` only prevents creating **duplicate rows**; it does not detect the same key carrying a different `net_amount`. Production must verify value/tenant/rule version on conflict, or use an **idempotency ledger** with a payload hash and fail-on-mismatch policy. If business logic uses `balance = balance + delta`, a unique output row does not automatically prevent double-addition; record the operation ledger and its effect in the **same transaction**.

Tests must verify **source key set, output key set, and netAmount**. When the writer deduplicates, two overlapping partitions can still yield the right output `COUNT(*)` — so add a **read/processor visit audit in non-retry happy-path tests** to catch overlaps.

## 13. Worker StepBuilder configuration in Spring Batch 5.x

Example of a chunk-oriented worker step using `JobRepository` and a business transaction manager:

~~~java
@Bean
Step workerStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<PaymentRow> paymentReader,
        ItemProcessor<PaymentRow, PaymentResult> processor,
        ItemWriter<PaymentResult> writer) {

    return new StepBuilder("workerStep", jobRepository)
            .<PaymentRow, PaymentResult>chunk(200, transactionManager)
            .reader(paymentReader)
            .processor(processor)
            .writer(writer)
            .build();
}
~~~

In real Java config, `paymentReader` is typically a **scoped proxy** managed by Spring, while the actual reader instance is created inside the worker execution. Imports, datasource, Boot/Spring Batch configuration, and transaction manager must match the version used.

**Do not enable `.taskExecutor(...)` on the worker step itself by default** when your goal is testing **local partitioning**. Doing so introduces a second level of multi-threaded chunk processing inside each partition, complicating concurrency calculations, reader thread safety, and transaction ordering. Test **a sequential worker step inside each partition** first, with multiple worker `StepExecution`s running on different threads.

## 14. ThreadPoolTaskExecutor and TaskExecutorPartitionHandler

`gridSize` indicates the number of partitions requested/created by the partitioner; `corePoolSize` and `maxPoolSize` determine concurrent execution capacity. You cannot conclude four workers run in parallel simply because `gridSize(4)` is set.

~~~java
@Bean
ThreadPoolTaskExecutor localPartitionExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(4);
    executor.setThreadNamePrefix("local-partition-");
    executor.initialize();
    return executor;
}

@Bean
TaskExecutorPartitionHandler localPartitionHandler(
        @Qualifier("workerStep") Step worker,
        @Qualifier("localPartitionExecutor") TaskExecutor executor) {

    TaskExecutorPartitionHandler handler =
            new TaskExecutorPartitionHandler();
    handler.setStep(worker);
    handler.setTaskExecutor(executor);
    handler.setGridSize(4);
    return handler;
}
~~~

With more worker steps than thread pool capacity, some partitions will **queue** rather than disappear. `TaskExecutorPartitionHandler` uses a local executor; when submitted tasks exceed thread and queue limits, submissions may be **rejected** per the executor's policy. Tests must measure rejections and failure statuses rather than assuming every partition always starts.

### Manager PartitionStep

~~~java
@Bean
Step managerStep(
        JobRepository jobRepository,
        Partitioner immutableRangePartitioner,
        TaskExecutorPartitionHandler localPartitionHandler) {

    return new StepBuilder("managerStep", jobRepository)
            .partitioner("workerStep", immutableRangePartitioner)
            .partitionHandler(localPartitionHandler)
            .build();
}

@Bean
Job localPartitionJob(JobRepository repository,
                      @Qualifier("managerStep") Step manager) {
    return new JobBuilder("localPartitionJob", repository)
            .start(manager)
            .build();
}
~~~

`immutableRangePartitioner` must be configured with **locked snapshot bounds and batchKey**, not by recomputing `MIN/MAX` arbitrarily from a mutating table on restart. `@JobScope` can be used to receive `JobParameters` or a snapshot manifest, but verify scoping in the manager flow and ensure partition names/contexts remain **stable**.

**These code blocks are a skeleton for learning/testing Spring Batch 5.x, not a complete copy-paste project**: source beans, imports, wiring, transaction manager, packages, dependencies, and test fixtures must be explicitly provided in the application.

## 15. Verifying worker StepExecution status and metadata

When the job finishes, verify:

1. `JobExecution.getStatus()==BatchStatus.COMPLETED` and valid `ExitStatus`.
2. Exactly the worker `StepExecution`s created by the partitioner exist; not just the manager `StepExecution`.
3. Worker step names contain the right partition identity, e.g., `workerStep:partition0`.
4. Each worker `StepExecution` has an `ExecutionContext` containing the expected `batchKey/startInclusive/endExclusive`.
5. `readCount`, `writeCount`, `filterCount`, `readSkipCount/processSkipCount/writeSkipCount` are consistent per partition and for the overall job.
6. Actual input/output by key matches; no records outside the snapshot/tenant.
7. Every worker has the expected status after a normal run; during fault injection, the failed partition appears in metadata/diagnostics.

**Do not take the manager `StepExecution.readCount` and compare it to 40,000**. The manager is an orchestration step; business read/write counts live on the **worker StepExecutions**. Total counts must be aggregated properly across workers by name/partition while accounting for retry/skip/filter semantics.

### Example verifying worker metadata in an integration test

~~~java
List<StepExecution> workerExecutions = jobExecution
        .getStepExecutions()
        .stream()
        .filter(s -> s.getStepName().startsWith("workerStep:"))
        .toList();

assertEquals(4, workerExecutions.size());
assertTrue(workerExecutions.stream()
        .allMatch(s -> s.getStatus() == BatchStatus.COMPLETED));

long totalRead = workerExecutions.stream()
        .mapToLong(StepExecution::getReadCount)
        .sum();
assertEquals(40_000L, totalRead);
~~~

**Fixture dependency:** this assumes the batch has exactly 40,000 valid records and each partition reader does not re-read from the start in the happy path. If IDs are sparse, or filtering/skipping or failure/restart occurs, `readCount` and `writeCount` may reflect other totals; tests must describe semantics rather than forcing `gridSize*chunkSize`.

## 16. @SpringBatchTest integration test: from job to database

An example test using `spring-batch-test`, JUnit 5, and a Spring Boot/Spring Batch application with a target `Job` bean:

~~~java
@SpringBatchTest
@SpringBootTest
class LocalPartitioningIntegrationTest {

    @Autowired
    private JobLauncherTestUtils jobs;

    @Autowired
    private JdbcTemplate jdbc;

    @Test
    void allPartitionsCommitExpectedOutput() throws Exception {
        // Isolated fixture: 40,000 staged_payment rows for this batchKey.
        String batchKey = "it-local-partition-001";
        insertImmutableFixture(batchKey);

        JobParameters params = new JobParametersBuilder()
                .addString("batchKey", batchKey)
                .addLong("snapshotVersion", 1L)
                .toJobParameters();

        JobExecution execution = jobs.launchJob(params);
        assertEquals(BatchStatus.COMPLETED, execution.getStatus());

        List<StepExecution> workers = execution
                .getStepExecutions().stream()
                .filter(s -> s.getStepName().startsWith("workerStep:"))
                .toList();
        assertEquals(4, workers.size());
        assertTrue(workers.stream().allMatch(
                s -> s.getStatus() == BatchStatus.COMPLETED));

        long outputCount = jdbc.queryForObject("""
                SELECT COUNT(*) FROM normalized_payment
                WHERE batch_key = ?
                """, Long.class, batchKey);
        assertEquals(40_000L, outputCount);

        assertExactBusinessKeyAndValueCoverage(batchKey);
    }
}
~~~

`insertImmutableFixture` and `assertExactBusinessKeyAndValueCoverage` are **test helpers you must implement yourself**: fixtures should be seeded via independent SQL/CSV, tests should clean up by `batchKey`, and coverage assertions must check **keys + values + tenant**, not just `COUNT`. If the project has multiple `Job` beans, explicitly configure the `Job` on `JobLauncherTestUtils` (e.g., `setJob(...)`); do not rely on ambiguous auto-selection.

**Do not reuse JobParameters that already have status COMPLETED to re-run the same JobInstance expecting it to reprocess**: Spring Batch normally rejects rerunning a completed job instance under its restart contract. Different tests need distinct identifying `batchKey`/snapshot version values; **restart tests** must intentionally reuse the identifying parameters of an incomplete `JobInstance`.

## 17. Data assertions: comparing key sets and values

PostgreSQL example checking input **missing output**:

~~~sql
SELECT s.record_id
FROM staged_payment s
LEFT JOIN normalized_payment o
  ON o.batch_key = s.batch_key
 AND o.record_id = s.record_id
WHERE s.batch_key = :batchKey
  AND o.record_id IS NULL;
~~~

And output **not belonging to input**:

~~~sql
SELECT o.record_id
FROM normalized_payment o
LEFT JOIN staged_payment s
  ON s.batch_key = o.batch_key
 AND s.record_id = o.record_id
WHERE o.batch_key = :batchKey
  AND s.record_id IS NULL;
~~~

For values:

~~~sql
SELECT s.record_id, s.tenant_id, o.tenant_id, s.amount, o.net_amount
FROM staged_payment s
JOIN normalized_payment o
  ON o.batch_key = s.batch_key
 AND o.record_id = s.record_id
WHERE s.batch_key = :batchKey
  AND (
       o.tenant_id <> s.tenant_id
       OR o.net_amount <> ROUND(s.amount * 0.95, 2)
  );
~~~

**Expected:** all three queries return **zero rows** for an all-valid-records fixture. If the policy includes filtering/skipping, incorporate the **approved filtered/quarantined** sets into reconciliation; do not treat a record absent from output as a bug when it was excluded by policy.

**Why isn't `COUNT(*)` enough?** Two workers could both read `id=100` and skip `id=101`; if the writer enforces a unique key, the output count only drops by one, and another bug could mask that count. Assertions on **ID/tenant/value sets** catch gaps and overlaps that raw counts miss.

## 18. Proving multiple workers truly run concurrently

Declaring four worker threads **does not guarantee** at least two threads execute simultaneously: the executor may be misconfigured, queueing may mask sequential runs, or the partitioner may emit only one partition. A **barrier inside the worker StepExecution** causes the test to fail clearly when concurrency is absent.

~~~java
final class ConcurrentWorkerStartProbe
        implements StepExecutionListener {
    private final CountDownLatch firstTwoStarted =
            new CountDownLatch(2);
    private final Set<String> threadNames =
            ConcurrentHashMap.newKeySet();
    private final AtomicInteger active = new AtomicInteger();
    private final AtomicInteger maxActive = new AtomicInteger();

    @Override
    public void beforeStep(StepExecution stepExecution) {
        threadNames.add(Thread.currentThread().getName());
        int now = active.incrementAndGet();
        maxActive.accumulateAndGet(now, Math::max);
        firstTwoStarted.countDown();
        try {
            if (!firstTwoStarted.await(10, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                        "Expected two concurrent worker steps");
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(
                    "Worker start interrupted", e);
        }
    }

    @Override
    public ExitStatus afterStep(StepExecution stepExecution) {
        active.decrementAndGet();
        return stepExecution.getExitStatus();
    }

    int maxActive() {
        return maxActive.get();
    }

    int distinctThreads() {
        return threadNames.size();
    }
}
~~~

Attach the listener **to the worker step**, not the manager step:

~~~java
return new StepBuilder("workerStep", jobRepository)
        .<PaymentRow, PaymentResult>chunk(200, transactionManager)
        .reader(paymentReader)
        .processor(processor)
        .writer(writer)
        .listener(concurrentWorkerStartProbe)
        .build();
~~~

After the job:

~~~java
assertEquals(BatchStatus.COMPLETED, execution.getStatus());
assertTrue(probe.distinctThreads() >= 2);
assertTrue(probe.maxActive() >= 2);
~~~

**Meaning of the barrier:** the first worker **waits** for the second worker to enter `beforeStep`. If the executor has only one thread, the second worker never reaches the barrier within the timeout, so the test fails. This is far stronger than asserting `gridSize=4` or spotting thread names in logs.

**Limitations:** the probe is **test-only, thread-safe singleton**, so reset or instantiate a fresh one per test so latches do not carry over prior run state. `beforeStep`/`afterStep` checks worker step entry, not yet proving **two DB transactions commit concurrently** or throughput gains; for that, place probes inside processor/write/transaction hooks and collect dedicated latency metrics. If `beforeStep` throws, manage test instrumentation so other tests are unaffected; each test should have its own context/fixture.

## 19. Using controlled barriers without deadlocking your tests

A `CountDownLatch(4)` on **every item** can hang the test if:

- The partitioner only creates three workers due to small input.
- The executor only has two active threads, leaving two tasks queued.
- A partition has zero records, so the processor is never called.
- One partition fails before reaching the barrier.

**Better approach:** place the barrier at a point guaranteed to have enough participants, such as `beforeStep` with `CountDownLatch(2)` when at least two worker tasks and two active threads are configured. If four participants are strictly required, configure a pool of at least four threads, create four non-empty partitions, and set explicit timeouts.

### Testing concurrent writes must differ from testing startup

To test locking/throughput during writes, build a test harness:

~~~text
Worker A enters transaction and updates output table.
Barrier A signals arrival before COMMIT.
Worker B enters another transaction simultaneously.
Test runner confirms both are active.
Allow A and B to commit or roll back in a specified order.
Assert outputs and locks cause no lost update or deadlock.
~~~

To prove transaction A actually **COMMIT**ted, do not just observe `writer.write()` returning: writer callbacks typically execute **inside the transaction**, and data can still be rolled back afterward. Use transaction synchronization hooks or a separate DB session to verify the exact commit point.

## 20. Verifying state isolation of worker beans

In local partitioning, multiple worker threads share the Spring `ApplicationContext`. The following state **must not be accidentally shared**:

- Reader cursors, current item/line numbers, paging state, `ItemStream`.
- A static non-thread-safe `SimpleDateFormat` (replace with immutable `DateTimeFormatter`).
- Counters like `int processed++` on a singleton.
- Mutable `List`, `HashMap`, or internal caches without a concurrency policy.
- `ExecutionContext` references retained outside their scope.
- Improperly shared HTTP clients/sessions, writer buffers, or file handles.

### A test checking per-worker source ranges

Add a test-only `ItemProcessListener` or processor decorator that records visits:

~~~java
final class SourceVisitAudit {
    private final ConcurrentMap<Long, AtomicInteger> visits =
            new ConcurrentHashMap<>();

    void seen(long id) {
        visits.computeIfAbsent(id, ignored -> new AtomicInteger())
              .incrementAndGet();
    }

    int visitCount(long id) {
        AtomicInteger n = visits.get(id);
        return n == null ? 0 : n.get();
    }
}
~~~

In a **happy-path run without retries/rollbacks**, the processor decorator calls `audit.seen(row.recordId())` and asserts every expected ID has `visitCount==1`. This evidence catches overlaps **masked by writer deduplication**.

**Do not apply `visitCount==1` to retry/restart tests**: an item can legitimately be passed to the processor multiple times due to retry/rollback. In recovery tests, the right criteria are the **final logical business effect**, source coverage, and counts/statuses—not an exact Java invocation count.

## 21. Testing transaction boundaries when partitions commit independently

Each worker step processes chunks in its own transactions. **There is no global DB transaction** by default spanning all partitions from manager start until every worker finishes.

~~~mermaid
sequenceDiagram
    participant M as Manager PartitionStep
    participant A as Worker partition0
    participant B as Worker partition1
    participant D as Business DB
    M->>A: StepExecution + range A
    M->>B: StepExecution + range B
    A->>D: Chunk A1 COMMIT
    B->>D: Chunk B1 COMMIT
    A->>D: Chunk A2 COMMIT
    B--xD: Chunk B2 ROLLBACK
    Note over A,B: Partition B FAILED; A may have committed several chunks
    M-->>M: Manager/Job status follows aggregated outcome
~~~

**Assertion scenario:**

1. Let partitions 0/1 process validly.
2. Inject a permanent failure into partition 2 after other partitions have committed several chunks.
3. Verify partition 2, manager, and job fail per policy, **while committed chunks from other partitions are not automatically rolled back**.
4. On restart, records from already-committed chunks do not apply their business effect a second time.
5. Transition the batch to `PUBLISHED` only after all partitions succeed and data is reconciled, never after the first partition finishes.

### Testing with two databases

If the business writer and `JobRepository` use separate datasources/transaction managers, business commits and metadata checkpoints can **diverge in timing**. Write a test where the business DB commit succeeds while metadata update/execution context save fails, followed by restart/replay. **Sink idempotency** must keep data accurate even when reader checkpoints lag behind.

Do not assume adding `@Transactional` to a processor gives the business DB, `JobRepository`, and files/brokers a single shared ACID transaction.

## 22. Do not let all four partitions contend on the same hot row

Correct read partitioning does not prevent writers from contending on an **aggregate row**. For example, if every record across different partitions updates a single `daily_total` row:

~~~sql
UPDATE daily_total
SET total_amount = total_amount + :amount
WHERE batch_key = :batchKey;
~~~

**Risks:**

- The DB serializes transactions via row locks, preventing throughput gains even with four active workers.
- Retries after deadlocks/timeouts can **double-add** if business operation IDs are not checked.
- Patterns like `SELECT total; UPDATE total=newTotal` across two transactions can cause lost updates if isolation/locking is insufficient.

**Alternative architecture/test:** have each partition write **its own per-partition/batch/record result**, followed by a deterministic reduce/aggregate step in a dedicated transaction; or use a sufficiently idempotent operation ledger/atomic upsert.

~~~sql
CREATE TABLE partition_totals (
    batch_key     VARCHAR(120) NOT NULL,
    partition_id  VARCHAR(100) NOT NULL,
    sum_amount    NUMERIC(20,2) NOT NULL,
    PRIMARY KEY (batch_key, partition_id)
);

SELECT SUM(sum_amount)
FROM partition_totals
WHERE batch_key = :batchKey;
~~~

If each partition writes one keyed final total, the aggregator may publish only when **all partitions have completed validly**. A retried partition must not add its old total onto the new one; partition result writes must be replay-safe and scoped to the source version.

## 23. Connection pools, cursors, and executors form shared bottlenecks

Local partitioning can spawn N worker threads, yet they still share:

- The `DataSource` connection pool.
- The PostgreSQL/MySQL database server and its locks/indexes.
- `JobRepository` connections and metadata update capacity.
- CPU/memory/GC of a **single JVM**.
- Disk I/O or network bandwidth of the input source.

Example configuration:

~~~text
Partitions returned:         16
Executor max active threads:  4
Hikari maximumPoolSize:       3
Cursor reader:                1 connection/active worker (depending on setup)
Writer/metadata:              requires extra connections depending on transaction config

=> Workers may wait for connections, throughput drops,
   or timeouts occur if the pool is undersized for actual concurrency.
~~~

**Do not rely on a rigid formula `poolSize=gridSize`**. Cursor readers, writer transactions, `JobRepository`, coordinators, validation, and other services have different connection needs. **Measure active/pending connections**, determine how long readers hold connections, and size the pool with headroom within DB limits.

### Connection load resilience testing

| Scenario | Variation | Assertion |
| --- | --- | --- |
| Sufficient pool for workload | 4 active workers, pool sized from measurements | Job succeeds, reasonable wait times, accurate output |
| Insufficient pool | Intentionally shrink pool | Clear timeout/failure, no indefinite deadlock |
| Full executor queue | Many partitions, small queue | Rejection policy handles it, no silent work loss |
| Slow reader | Add controlled I/O latency | Backpressure/monitoring takes effect |
| Hot DB row | Multiple partitions update the same key | Measure lock wait, no lost updates/duplicate effects |
| Vary chunk size | 50/200/1,000 | Compare throughput, latency, rollback cost, and memory |
| Sparse/skewed data | One range has 80% of records | Identify tail latency, design appropriate partitioning |

**The optimization metric is job completion time and correctness**, not maximum thread count. If the DB is the bottleneck, increasing `gridSize` can make runs slower due to locks, context switches, and pool contention.

## 24. Testing executor queues and actually running partitions

Suppose the partitioner returns 12 partitions, but the executor only has 3 workers and a queue of 3 tasks. All partitions may **eventually** run, yet at most 3 execute concurrently.

~~~text
gridSize                 = 12
partitioner output size  = 12
corePoolSize             = 3
maxPoolSize              = 3
queueCapacity            = 3

Do not infer 12 workers run simultaneously.
If 12 tasks are submitted faster than they drain, the queue can fill up.
~~~

`ThreadPoolTaskExecutor` may reject tasks when the pool and queue are full depending on configuration. In a Spring Batch environment, rejections must surface as **explicit failures**, never marking a worker `StepExecution` successful when its task never ran. Tests must:

1. Intentionally configure a large partition count and small queue.
2. Slow workers in a controlled manner so the queue fills.
3. Verify the outcome: which tasks ran, which were rejected, manager/job status, whether all `StepExecution`s and business outputs exist.
4. Adjust pool/queue or dispatch rate to measured capacity and re-run.
5. Do not use overly short timeouts and blame the scheduler; separate **expected overload tests** from regular correctness tests.

**If `CallerRunsPolicy` is used**, tasks may execute on the caller thread, altering the concurrency model and affecting the manager's orchestration. Never apply that policy simply to mask rejections without testing context propagation and throughput.

## 25. Fault injection: failing exactly one partition

A straightforward way to test this is to place a **fault switch** in a test-controlled processor for a record belonging to a specific partition:

~~~java
final class FaultSwitch {
    private final AtomicBoolean enabled = new AtomicBoolean();

    void enable() {
        enabled.set(true);
    }

    void disable() {
        enabled.set(false);
    }

    boolean isEnabled() {
        return enabled.get();
    }
}

final class InjectedFailureProcessor
        implements ItemProcessor<PaymentRow, PaymentResult> {

    private final FaultSwitch fault;
    private final long failingId;

    InjectedFailureProcessor(FaultSwitch fault, long failingId) {
        this.fault = fault;
        this.failingId = failingId;
    }

    @Override
    public PaymentResult process(PaymentRow row) {
        if (fault.isEnabled() && row.recordId() == failingId) {
            throw new IllegalStateException(
                    "Injected permanent partition failure");
        }
        return new PaymentResult(
                row.batchKey(), row.recordId(), row.tenantId(),
                row.amount().multiply(new BigDecimal("0.95"))
                        .setScale(2, RoundingMode.HALF_UP));
    }
}
~~~

**Test configuration:** the test processor can replace the production bean via `@TestConfiguration`/test profile. Do not configure `skip(IllegalStateException.class)` or infinite retry for this exception, because the goal is a **`FAILED` partition**. `FaultSwitch` must be test-controlled and never enabled accidentally in production.

### Test workflow

~~~text
1. Build input snapshot and place failingId in partition2.
2. fault.enable().
3. Run JobInstance attempt 1 -> FAILED due to partition2.
4. Verify successful partitions/chunks have committed outputs.
5. fault.disable().
6. Restart the SAME JobInstance / identifying JobParameters.
7. Verify Job COMPLETED, complete output keys, no duplicate effects.
8. Inspect StepExecutions: the failed partition has a subsequent attempt,
   previously completed partitions did not corrupt output.
~~~

An `AtomicBoolean` living in the JVM controls faults **between two executions in the same test process**; it does not simulate a fault toggled across a **whole-JVM crash** because the switch resets when a new JVM starts. Process-crash tests need **external persistent fault configuration** or a phased script harness.

## 26. Restart: same JobInstance, same partition identity

Spring Batch binds `JobInstance` to identifying `JobParameters`. When a job fails, restarting normally creates a **new JobExecution** for the same `JobInstance`; valid prior worker `StepExecution`s help the framework determine what finished and what needs re-execution per the `PartitionStep` contract.

**Mandatory rules for tests:**

- Reuse the same identifying parameters during **restart**; do not add a new `run.id` and call it restarting the same `JobInstance`.
- Do not alter the source snapshot, `batchKey`, partition names, or range-splitting logic between runs.
- Never use `Math.random()`, current timestamps, or worker hostnames as partition names in a `Partitioner`.
- `ExecutionContext` stores simple/serializable values—never JDBC connections, streams, or service objects.
- Worker reader checkpoints can be used by the framework on step restart; the business writer must remain idempotent when checkpoints lag behind DB commits.
- Never manually update `JobRepository` to `COMPLETED` if a partition has not finished or has an unclear outcome.

**Distinguish restart from running a new batch:** if you need to process a snapshot that changed after a failure, that may be a **correction/new batch** per policy—not blindly restarting the old `JobInstance` against different data.

## 27. Testing real restarts with @SpringBatchTest

An integration test skeleton:

~~~java
@Test
void restartAfterOnePartitionFailsKeepsBusinessEffectsCorrect()
        throws Exception {
    String batchKey = "it-restart-partition-002";
    insertImmutableFixture(batchKey);

    JobParameters params = new JobParametersBuilder()
            .addString("batchKey", batchKey)
            .addLong("snapshotVersion", 1L)
            .toJobParameters();

    faultSwitch.enable();
    JobExecution first = jobs.launchJob(params);
    assertEquals(BatchStatus.FAILED, first.getStatus());

    // Checkpoint/output/failed partition assertions here.
    assertPartitionFailureIsVisible(first);

    faultSwitch.disable();
    JobExecution restart = jobs.launchJob(params);
    assertEquals(BatchStatus.COMPLETED, restart.getStatus());

    assertEquals(first.getJobInstance().getInstanceId(),
                 restart.getJobInstance().getInstanceId());
    assertExactBusinessKeyAndValueCoverage(batchKey);
}
~~~

This is a **skeleton** requiring fixtures, a `FaultSwitch` bean, test profiles, and assertion helpers. The second `jobs.launchJob(params)` performs a restart **if the previous JobInstance is in a restartable state and the Job/config allows it**. If a `JobExecution` remains `STARTED/UNKNOWN` after a process crash, do not assume the call runs immediately; handle metadata/liveness/recovery per the framework contract.

### Tests must not assert only COMPLETED

After restart, verify:

1. `JobInstance ID` remains unchanged.
2. `JobExecution ID` changes (a new execution).
3. Partition names and source ranges remain unchanged.
4. Business operations committed before failure are not doubled.
5. Remaining missing records are processed properly.
6. Total output and values match the source snapshot.
7. Final metadata is consistent, with no unresolved failed partitions remaining.

## 28. Whole-JVM crash vs. single worker thread failure

**Local partitioning runs inside a single JVM.** When one worker throws an exception, other worker threads may still commit or keep processing depending on lifecycle and configuration. However, when the **JVM process is killed**, **all worker threads and the manager in that process die simultaneously**.

Therefore, **two separate test layers** are needed:

| Layer | How failure is triggered | What it proves |
| --- | --- | --- |
| Worker-level fault | Processor/writer throws exception in partition2 | Step failure aggregation, transaction rollback, partition restart |
| Whole-JVM fault | Kill the process running manager + workers | `JobRepository` crash recovery, partially committed data, restart on a new JVM |

**Do not call it "worker node failover" in local partitioning** when only one thread throws an exception in the same JVM. A node/process crash affects all local partitions simultaneously.

### Whole-JVM crash test harness

~~~text
1. Spawn a child JVM running the Spring Batch job against a persistent DB.
2. Wait for a test hook signaling workers have committed >= N chunks.
3. Kill the child JVM (without graceful shutdown).
4. Test runner uses an independent connection to reconcile output.
5. Start a new JVM with the same JobInstance/snapshot.
6. Apply valid recovery for abnormal metadata states.
7. Verify final output is accurate and JobRepository is not falsely marked.
~~~

**Note:** Spring Batch does not guarantee that every `STARTED` `JobExecution` left behind after a kill can immediately restart without handling stale metadata; apply the recovery procedure appropriate for your framework version and avoid launching concurrent runs on a `JobInstance` with an unclear owner.

## 29. Testing retry/skip without breaking business correctness

In local partitioning, each worker `StepExecution` can use `faultTolerant()`, `retry()`, and `skip()`. Distinguish:

- **Transient DB deadlock/timeout:** bounded retry with backoff if appropriate; do not skip valid items by default.
- **Record-specific validation exception:** skip only when business policy allows, with durable quarantine and reconciliation.
- **Configuration/serialization/SQL errors:** fail, never swallow under `skip(Exception.class)`.

Example worker step allowing transient retries (illustrative only; idempotency must be verified):

~~~java
return new StepBuilder("workerStep", jobRepository)
        .<PaymentRow, PaymentResult>chunk(200, transactionManager)
        .reader(paymentReader)
        .processor(processor)
        .writer(writer)
        .faultTolerant()
        .retry(TransientDataAccessException.class)
        .retryLimit(3)
        .build();
~~~

**Tests:** inject a single transient failure and recover, verifying the item is not skipped and final output is accurate. Inject a permanent failure until retries are exhausted, verifying the partition/job fails **or** follows an explicit policy—never completing with missing data. When rollbacks occur, the processor may be invoked multiple times; asserting `processCallCount==sourceRowCount` is no longer valid.

### Skip budget across multiple partitions

`skipLimit(10)` applies to a single worker `StepExecution`, and does not automatically enforce a **10-record limit across the entire JobExecution** when there are 20 partitions. If the SLA allows at most 10 errors across the whole batch, add a **quality gate** after worker completion and aggregate totals accurately. Tests should include a scenario where each partition skips only a few records while the job total exceeds policy, verifying the batch is **not `PUBLISHED`**.

## 30. Races and deadlocks with writes occurring in different orders

Some bugs only surface when two workers contend for multiple DB rows in opposite orders:

~~~text
Partition A:
  lock account_1 -> lock account_2

Partition B:
  lock account_2 -> lock account_1

The two transactions can deadlock.
~~~

Mitigations:

- Maintain **consistent lock ordering** in the writer (for instance, updating accounts in ascending ID order) when business logic permits.
- Keep chunk transactions short enough.
- Index accurately on partition keys; reduce full-table scans that trigger lock contention.
- Retry deadlocks under a bounded policy while ensuring business idempotency.
- Run integration tests against a real DB, because H2/in-memory DBs can differ in transaction/locking semantics from PostgreSQL/MySQL/Oracle.

**Assertions:** tests do not hang indefinitely, deadlock errors are reported/handled per policy, and there are no lost updates or double-applies after retry. Never blindly raise the isolation level if doing so degrades throughput or introduces more deadlocks.

## 31. Snapshot changing between runs: a critical negative test

Partition ranges are only valid when built from a **deterministic source snapshot**. A subtle bug occurs when the manager computes `MIN(record_id)` and `MAX(record_id)` on the first run, and then recomputes them on restart from a staging table **where records were added or deleted**.

~~~text
Run 1:
  snapshot=batch-A-v1, IDs 0..9999
  partition0=[0,2500), partition1=[2500,5000), ...
  75% of chunks committed, then job failed.

Before restart:
  upstream inserts ID 10000 or modifies record 2000.

Run 2 recomputes partition ranges and reader queries mutable table:
  records may be skipped, reprocessed, or have mismatched values.
~~~

**Negative test:** intentionally modify input while the job is `FAILED`, then restart. The system must **detect the `sourceVersion`/snapshot mismatch and fail/quarantine**, or follow a defined versioned snapshot protocol. It must never silently continue with new data and claim the old `JobInstance` recovered cleanly.

**Better approach:** stage data into an immutable set locked by `batchKey`, high-water mark, or snapshot ID before the manager creates partitions. For files, a manifest stores `fileId/sourceVersion/checksum`; for database sources, use an ingestion-locked staging table or persisted snapshot keys. `ORDER BY record_id` alone does not prevent the source from changing between transactions.

## 32. Partition skew: equal range width does not mean equal workload

If IDs are unevenly distributed:

~~~text
partition0: [0,2500)      50 records
partition1: [2500,5000)   200 records
partition2: [5000,7500)   37,000 records
partition3: [7500,10000)  2,750 records
~~~

Job duration is almost completely dominated by partition 2; the other three threads finish early and sit idle. **The correctness test suite can pass completely**, yet scalability is poor.

Partitioning strategies:

- **Item-count ranges** based on a sorted key snapshot, rather than numeric width.
- **File/object partitioning** if each file has an estimated record count.
- **Hash/modulo partitioning** such as `MOD(record_id, N)` when queries/indexes and restart mapping allow.
- **Pre-sharding** files or staging logical record IDs for balance.
- **Dynamic work queues** when file counts are very large and skew is severe; manage claims/leases/recovery separately.

**Tests should not inspect only partition count**: measure `readCount`, duration per partition, CPU/I/O, idle time, and end-to-end elapsed time. For a simple test, build a 95/5 skewed fixture, run `gridSize` 1/2/4/8, and observe the tail; do not add threads without changing the partitioning strategy when skew is the bottleneck.

## 33. Stress testing: repeated runs to surface races

A single functional test does not prove code is race-free. Concurrency tests are **nondeterministic** as thread scheduling, GC, database latency, and CI hosts vary.

Stress strategy:

1. Run multiple iterations with **unique `batchKey`s and a fixed input seed**.
2. Vary executor pool 1/2/4/8 and `gridSize` 1/2/4/8/16.
3. Inject controlled jitter/pauses in the processor or writer, without relying on them as proof of overlap.
4. Maintain processor/reader/writer state isolation and record test audits to catch duplicate visits on the happy path.
5. On every iteration, verify set differences, business values, no out-of-snapshot output, and valid metadata.
6. Watch for hung tests, pending connections, deadlocks, repeated `StepExecution`s, and queue rejections.
7. When a failure occurs, capture **seed, `JobParameters`, partition ranges, thread dumps/logs, and DB snapshot** sufficient to reproduce it.

### Do not treat randomness as a solution

Adding `Thread.sleep(randomDelay)` to code may make races more or less frequent, but **cannot guarantee** hitting the exact race window. Use `CountDownLatch`/barriers with timeouts to create the **desired happens-before/overlap**, and use randomized stress as a **complementary layer**.

### Test harness thread safety must also be right

Do not let the test itself contain races that cause false reports:

~~~java
// Wrong: shared ArrayList modified by multiple worker threads.
List<Long> visited = new ArrayList<>();

// Better for concurrent auditing:
ConcurrentMap<Long, AtomicInteger> visited =
        new ConcurrentHashMap<>();
~~~

When using `AtomicInteger` for counters, distinguish **processor invocation count** from **committed logical effects**. Processor visits incremented before commit can exceed committed DB rows after a rollback; that is not necessarily a bug.

## 34. Measurement: speedup, efficiency, and correctness

A minimal scaling measurement:

| `gridSize` | Executor active max | Job wall time | Throughput | DB wait | Outcome |
| ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 1 | Measured | Measured | Measured | Reconcile PASS/FAIL |
| 2 | 2 | Measured | Measured | Measured | Reconcile PASS/FAIL |
| 4 | 4 | Measured | Measured | Measured | Reconcile PASS/FAIL |
| 8 | 8 | Measured | Measured | Measured | Reconcile PASS/FAIL |

Compute:

\[
\text{Speedup}(N) = \frac{T_1}{T_N},\qquad
\text{Efficiency}(N) = \frac{\text{Speedup}(N)}{N}
\]

Where `T1` is duration with one worker and `TN` is duration on the same workload/DB/storage with N active workers. **Do not compare two different fixtures**, or environments with different cache warmth without noting it; run warm-ups and multiple repetitions for reliable measurements.

### What to watch beyond throughput

- **CPU usage**: is high CPU on the manager JVM or the DB server?
- **DB connection pending**: are threads waiting on the pool?
- **Lock waits/deadlocks**: writer hot rows, index contention.
- **Disk/network IOPS**: multiple readers hitting the same storage.
- **GC pauses and heap**: each reader holds its own buffers/state.
- **Thread count and executor queue**: does `gridSize` have many partitions while active workers are few?
- **JobRepository update latency**: is metadata persistence bottlenecking?
- **Retry/rollback rate**: does reported throughput look high while substantial work is being redone?
- **Correctness**: every run must PASS; high throughput with duplicate or missing records has no value.

**Local partitioning scales within the resources of a single JVM/host**, rather than automatically scaling horizontally across nodes. If a single machine's CPU/heap/I/O is the limit, remote partitioning may be necessary, bringing added messaging, failover, and consistency costs.

## 35. Test scenarios to include in a test suite

| Test | Input / fault point | Expected outcome |
| --- | --- | --- |
| T01. Coverage | 40,000 IDs, 4 partitions | Complete ranges, no overlap/gaps |
| T02. Sparse IDs | 1,2,9,100,10,000 | Reads actual rows accurately, no contiguous-ID assumption |
| T03. Edge boundaries | IDs at start/end | `start` included, `end` excluded |
| T04. Empty input | 0 records | Explicit no-op path, no corrupted metadata |
| T05. Grid larger than domain | 1 record, grid=8 | No overlap or uncontrolled empty tasks |
| T06. Isolation | Two batches/tenants with same IDs | No cross-batch/cross-tenant output |
| T07. Actual parallelism | 4 partitions, pool 4, barrier 2 | At least 2 workers start concurrently |
| T08. Thread safety | Shared processor/writer + scoped readers | No races or shared mutable cursor across partitions |
| T09. Idempotent sink | Duplicate logical record | Side effect not applied twice |
| T10. Business reconciliation | SQL set/value checks | No missing, duplicate, extra, or wrong amount/tenant |
| T11. One worker fails | Inject exception in partition2 | Job/manager fails clearly; partial commits recorded |
| T12. Restart | Disable fault, same JobInstance | Completes after replay, no duplicate effects |
| T13. JVM kill | Kill process after chunk commits | Restart/recover per metadata, accurate output |
| T14. Pool exhaustion | Pool intentionally undersized | Clear timeout/alert, no permanent hang |
| T15. Queue rejection | Many partitions, small queue | Worker/job does not falsely report `COMPLETED` |
| T16. DB deadlock | Two workers lock in inverse order | Retries/fails per policy, no lost update |
| T17. Source mutation | Mutate input snapshot before restart | Detects mismatch, fails/reconciles |
| T18. Skip budget | Multiple partitions skip under local limit | Global policy blocks publishing when exceeded |
| T19. Skew | One partition holds 80–95% of records | Measure tail latency and identify bottleneck |
| T20. Repeat stress | Multiple iterations varying pool/grid | No races/data corruption, stable results |

**Not every test needs to run on every unit-test commit**. You can tier **fast deterministic tests → DB integration tests → destructive crash/chaos tests → performance benchmarks**; however, critical correctness and restart tests must run regularly in a production-like environment.

## 36. Organizing the test suite in CI

A suggested tiering:

**Tier A — Unit, seconds**

- Partitioner coverage/property tests, grid edge cases.
- Pure processor and validation logic.
- `ExecutionContext` serialization containing only simple values.
- Fail-fast config checks when `batchKey`/range is missing or snapshot mismatches.

**Tier B — DB Integration with Spring Batch**

- `@SpringBatchTest`, `JobLauncherTestUtils`, `JobRepository`, and PostgreSQL test container/schema.
- 4 real workers, bounded executor, `@StepScope` reader, output writer.
- Barriers/latches, `StepExecution`s, SQL reconciliation.
- Fault injection in one partition, restart of the same `JobInstance`.
- Isolation, transactional/idempotent SQL, and connection pool constraints.

**Tier C — Process-level crash/chaos**

- Spawn a child JVM, trigger a commit hook, then terminate the process.
- DB/`JobRepository` persistence survives process restart.
- Handle stale metadata/partial commits per recovery protocol.
- For file sources, verify source version/checksum and partition mapping stability.

**Tier D — Load/performance**

- Sufficiently large dataset, pool/grid/chunk size matrix, skewed ranges.
- Compare throughput, resource utilization, oldest partition age, rollback/retry rate.
- Verify data correctness after every benchmark, not just wall time.

### Keeping test environments independent

- Each test has its own `batchKey`/schema or properly scoped fixture cleanup.
- Never share old `JobRepository` state across tests uncontrollably, as identifying parameters can collide with an already-`COMPLETED` `JobInstance`.
- Never reset/truncate an entire production-like database while tests run in parallel.
- Concurrency tests use reasonable clocks/timeouts and clean up executors/threads/DB connections.
- Capture `gridSize`, pool sizes, DB version, Java/Spring Batch versions, and failed seeds for investigation.

**A flaky test should never be fixed by indefinitely increasing `Thread.sleep`.** Find the setup race condition and use barriers where needed; if it is merely performance variance, separate SLA performance tests from deterministic correctness tests.

## 37. Telemetry to collect in integration tests

Instead of printing a single "thread started" log, collect signals that distinguish scheduling, DB, and business data failures:

| Metric/signal | Meaning | When abnormal |
| --- | --- | --- |
| `partitions_created` | How many partitions did the Partitioner create? | Differs from expected manifest/snapshot |
| `worker_step_executions` | Which worker steps does JobRepository see? | Missing/duplicate partition identities |
| `executor_active_threads` | How many threads are actually running? | Lower than desired concurrency |
| `executor_queue_size` | Queued tasks waiting? | Growing backlog; grid too large |
| `partition_read_count` | Input distribution per partition | Abnormal skew/holes |
| `partition_commit_count` | Number of chunk commits | Worker hung or excessive rollbacks |
| `partition_rollback_count` | Rolled-back chunks | Retry loops, SQL contention |
| `db_pool_active/pending` | Waiting for connections? | Pool exhausted or cursors holding connections |
| `db_lock_wait_seconds` | DB lock bottleneck | Hot keys, deadlocks |
| `job_repository_latency` | Is metadata persistence slow? | Too many `StepExecution`s/commits |
| `worker_failure_total` | Which partition failed / error type? | Permanent source bug or infrastructure issue |
| `input_output_mismatch_total` | Missing/duplicate/wrong data? | Do not publish |
| `job_restart_lag` | Recovery time after crash | Exceeds SLA |

**Do not use `recordId`/`transactionId` across millions of records as metric labels** due to high cardinality; authorized logs/tracing can carry IDs for investigation, while metrics should aggregate by job, step, partition class, worker pool, and failure code.

### Principles for measuring contention

~~~text
gridSize       = number of partitions requested/returned by Partitioner
poolSize       = actual executor capacity
activeThreads  = threads executing at the moment of measurement
inFlightChunks = chunks with incomplete transactions
DB connections = active/idle/pending connections in the pool
~~~

These numbers are **not equivalent**. A thread may be blocked on the DB, a reader cursor may hold a connection for a long time, and an uncommitted chunk cannot be counted as successful simply because the processor returned.

## 38. What logging and trace context should be preserved?

When multiple worker threads interleave logs, identify:

~~~text
jobInstanceId
jobExecutionId
managerStepExecutionId
workerStepExecutionId
partitionName
batchKey/sourceVersion
rangeStart/rangeEnd
threadName
chunkCommitOutcome
retryAttempt / failureCode
~~~

Do not rely solely on `Thread.currentThread().getName()` as business identity: executor threads are reused, and one thread can run multiple partitions. **Partition name + `StepExecution` ID + `JobExecution` ID** distinguish logical work from runtime attempts much more clearly.

Example of an incident trace:

~~~text
09:12:01 managerStep partitioner produced partition2=[20000,30000)
09:12:02 workerStep:partition2 id=882 started thread=local-partition-3
09:12:04 workerStep:partition2 chunk commit records=200
09:12:05 workerStep:partition2 transient DB deadlock, retry=1
09:12:06 workerStep:partition2 chunk rollback
09:12:08 workerStep:partition2 retry succeeded, chunk commit
09:12:19 workerStep:partition2 status=COMPLETED
~~~

**Do not log "COMMIT OK" from `ItemWriter.write` before the transaction actually commits**. In tests, instrument transaction synchronization `afterCommit` on the Spring transaction manager to distinguish write-method return from commit outcome.

## 39. Runbook when a local partitioning test fails

When a job is `FAILED`, hangs, or is `COMPLETED` with missing output:

1. **Scope:** `JobInstance`/`JobExecution`, identifying params, source snapshot, manager step, partition count/ranges.
2. **Verify partitions:** are there overlaps/gaps, wrong inclusive/exclusive bounds, or partition names changing across restarts?
3. **Verify worker metadata:** each worker `StepExecution`'s status, `ExecutionContext`, read/write/filter/skip counts, and failure exceptions.
4. **Inspect executor:** core/max pool, queue capacity, rejected submissions, actual active threads, lingering tasks.
5. **Inspect DB resources:** connections, cursor lifetimes, lock waits, deadlocks, transaction timeouts, `JobRepository` latency.
6. **Check input:** are `batchKey`/tenant/`sourceVersion` still immutable, or was staging modified after partitions were created?
7. **Reconcile business data:** expected source key set vs. output/filter/quarantine, values, and side effects.
8. **Classify failure:** worker-level exception, DB transaction, manager aggregation, whole-JVM crash, or stuck metadata state.
9. **Choose valid recovery:** retry/restart the same `JobInstance` if status permits, keeping partition mapping and source intact; handle stale `STARTED`/`UNKNOWN` states per protocol.
10. **Prevent dangerous replay:** ensure writers are idempotent and external side effects are not triggered twice; never blindly wipe all output.
11. **Re-measure after fix:** run correctness/integration tests first, then performance; preserve seeds, thread dumps, and SQL evidence.
12. **Close incident:** document root cause, affected partitions, commit boundaries, recovery time, and newly added tests.

### Typical bug: test only has one thread

~~~text
Test expected: 4 concurrent workers.
Actual:
  partitioner returned 4 contexts.
  TaskExecutor configured as SyncTaskExecutor (or pool=1).
  Worker steps ran sequentially.
  Job still COMPLETED, output completely accurate.

Barriers in beforeStep catch the missing second worker,
whereas tests asserting only COMPLETED miss it.
~~~

### Another typical bug: overlap masked by the writer

~~~text
partition0=[0,101)
partition1=[100,200)
Record 100 was read in both partitions.
ON CONFLICT DO NOTHING left only 1 row for ID=100 in output.
Job still COMPLETED.

Range unit tests + happy-path visit audit catch that record 100
was passed to the processor twice.
~~~

**Never manually edit `BATCH_STEP_EXECUTION` to `COMPLETED` just to turn dashboards green.** If a job has an unclear outcome, perform evidence-based reconciliation/recovery along transaction boundaries instead of hiding data correctness bugs.

## 40. Anti-patterns in the test suite

| Anti-pattern | Why it is dangerous | Replace with |
| --- | --- | --- |
| Asserting only `BatchStatus.COMPLETED` | Misses missing/duplicate business effects | Full key/value reconciliation |
| Asserting only `gridSize=4` | May still run sequentially | Barrier + actual active thread evidence |
| `Thread.sleep` to "force a race" | Non-deterministic, flaky | `CountDownLatch`/barrier and explicit failpoints |
| Shared `ArrayList` in test audit | Test harness itself has a data race | Concurrent structures/atomic counters |
| Mutable singleton reader | Cursor/state leaks across partitions | `@StepScope` or dedicated factory |
| SQL using `BETWEEN start AND end` | Inclusive end causes overlap | `>= start AND < endExclusive` |
| Partition names generated with UUID | Mapping changes across restarts | Stable partition names/contexts |
| Rerunning with a new `run.id` and calling it restart | New `JobInstance`, does not test checkpoint | Same identifying params/job instance |
| Using H2 as proof of all DB locking | Isolation/SQL differs from production | PostgreSQL/Testcontainers or matching real DB |
| Assuming step counts equal committed DB rows | Retry/skip/conflict counts differ | Query business DB + metadata |
| Using `ON CONFLICT DO NOTHING` and stopping there | Hides duplicates with different payloads | Verify existing values/hash |
| Expecting processor called once during restart | Retry/rollback can re-invoke it | Assert logical business effect |
| Creating too many partitions for small data | Metadata/queue overhead, empty tasks | Bounded partitioning, measured grid |
| Reading mutating data | Restart hits wrong source snapshot | Immutable input/manifest |
| Assuming global `skipLimit` exists out of the box | Per `StepExecution` does not equal whole job | Aggregate quality gate |
| Crash test only throwing exception in one worker | Does not simulate killing the JVM | Dedicated process-level test |
| Measuring throughput without correctness | Scaling hides data corruption | Every benchmark paired with reconciliation |

## 41. Capstone exercise

**Requirement:** implement a Spring Batch local partitioning job with `HalfOpenRangePartitioner`, `TaskExecutorPartitionHandler`, `@StepScope` JDBC reader, and an idempotent writer. Simulated data consists of 100,000 records for one `batchKey`, including sparse IDs, two tenants, and a group of records sharing an aggregate account to create controlled contention.

**Part A — Unit and correctness**

1. Split `[0,100_000)` with `gridSize=1,2,4,8` and assert full union/no overlap.
2. Test `start/end` boundaries, empty domain, single record, and sparse IDs.
3. Add another batch/tenant with overlapping IDs to verify predicate and business output isolation.
4. Build an independent expected key/value set rather than asserting counts alone.

**Part B — Concurrency and resources**

5. Use pool 4, `gridSize` 4; attach `ConcurrentWorkerStartProbe` and assert at least two concurrent workers.
6. Run a pool-1 negative control to confirm the barrier test fails as intended.
7. Measure worker `StepExecution` count, thread names, `ExecutionContext`, and max active threads.
8. Intentionally shrink the DB pool and observe connection waits/timeouts and clear failures.
9. Introduce skew/hot keys to measure lock contention and tail latency.

**Part C — Fail/restart**

10. Inject a fault in partition 2 after other partitions have committed several chunks.
11. Verify `JobExecution` failed, partial business data remains, and metadata is accurate.
12. Disable the fault and restart the **same JobInstance**, preserving snapshot and partition names.
13. Verify final output has every logical business key with accurate values.
14. Kill the whole JVM after a few chunk commits in a process-level test; recover based on `JobRepository` status.
15. Intentionally mutate the source snapshot before restart; the test must reject the source mismatch.

**Part D — Scaling**

16. Repeat with grids 1/2/4/8, corresponding concurrency budgets, and chunk sizes 50/200/1,000.
17. Report throughput, wall time, DB pool wait, lock waits, GC, metadata latency, and data correctness.
18. Recommend grid/pool/chunk sizes based on measured bottlenecks rather than blindly picking CPU count.

**Acceptance criteria:** partitions have no overlaps/gaps, at least two workers genuinely run in parallel in controlled tests, output covers every key/value, fault injection surfaces proper `FAILED` state, restart does not duplicate business effects, and performance measurements include bottleneck explanations.

## 42. Pre-production checklist

- [ ] Distinguished local partitioning from multi-threaded steps, parallel flows, and remote partitioning.
- [ ] Partition names and `ExecutionContext` are stable across restarts of the same `JobInstance`/snapshot.
- [ ] Unit/property tests cover range boundaries, empty/sparse input, and tenant isolation.
- [ ] Reader SQL matches `[startInclusive,endExclusive)`, avoiding `BETWEEN` overlap.
- [ ] `ItemReader/ItemStream` state is isolated per worker (`@StepScope` or appropriate factory).
- [ ] Shared processors/writers/listeners are verified for thread safety and resource lifecycle.
- [ ] Tests prove **actual concurrency** with barriers/latches, not just grid/pool configuration.
- [ ] Each worker `StepExecution` is checked for status, context, counts, and failure exceptions.
- [ ] Immutable source snapshot is used and source version is checked before restart.
- [ ] Writer is idempotent by business key and detects payload-mismatched duplicates.
- [ ] Source/output reconciliation checks key sets and values; not just `COUNT(*)`.
- [ ] Fault injection in one partition tests rollback and partial commits.
- [ ] Restart tests use the same `JobInstance`, preserving identifying params and partition mapping.
- [ ] Separate process-level crash test exists because local partitions share one JVM.
- [ ] Recovery plan exists for `StepExecution/JobExecution` stuck in `STARTED/UNKNOWN` after a kill.
- [ ] Retry/skip policy classifies errors properly, with a global quality gate if needed.
- [ ] Measured DB pool, executor queue, connection wait, lock contention, and metadata overhead.
- [ ] Tested skew, repeated stress, pool exhaustion, and queue rejection.
- [ ] Tests do not assume stable commit/worker completion order across runs.
- [ ] Speedup/efficiency benchmarks are always paired with business correctness assertions.
- [ ] Logs/metrics include partition/`StepExecution` identity while avoiding high-cardinality metric tags.
- [ ] CI tiers deterministic unit, DB integration, destructive crash, and performance suites.
- [ ] Runbook exists for handling failed/unknown partitions without blindly editing metadata.

**Remember:** testing local partitioning does not stop at `job.getStatus() == COMPLETED`. A properly scaled Spring Batch system requires **deterministic partitioning with no overlaps/gaps, genuinely concurrent worker execution, isolated reader state, idempotent writers, consistent `JobRepository` metadata, and safe recovery on transaction failure**. Combine **Partitioner unit/property tests, real-DB integration tests with barriers, same-JobInstance fault/restart tests, whole-JVM crash tests, and load measurements** to prove both **data correctness and real scaling benefits**.
