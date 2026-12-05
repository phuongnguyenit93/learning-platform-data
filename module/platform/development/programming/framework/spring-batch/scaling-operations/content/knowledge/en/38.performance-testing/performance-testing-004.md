# Benchmarking gridSize

In Spring Batch partitioning, raising `gridSize` from 4 to 16 sounds like it should make a job four times faster. In reality, **gridSize does not automatically mean 16 worker threads, 16 JVMs, 16 DB connections, or a 4× speedup**. A `Partitioner` might return a different number of partitions; `TaskExecutorPartitionHandler` might only have four active threads; some work sits in a queue; the database might contend on the same index or summary table; and too many tiny partitions cause coordination and `JobRepository` update overhead to outweigh parallel gains.

**Benchmarking gridSize** is a controlled measurement experiment to determine the right partition count and distribution for **your actual data, architecture, and resources**, while also validating business results, restarts, and tail latency. The goal is not to pick the largest number or apply a fixed "gridSize per CPU" formula, but to identify the configuration zone with **high useful throughput, low makespan, low resource waste, sufficient headroom, and reliable recoverability**.

This lesson belongs to the **Performance testing** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The module focuses on scaling Spring Batch for large-data workloads using multi-threaded steps, parallel steps, partitioning, and appropriate distributed processing models; learning to measure bottlenecks, ensure thread safety, handle retries/restarts, operate jobs, and choose architectures based on real resources. Examples use **Spring Batch 5.x / Java 17+** with local partitioning and extend to remote partitioning; for other versions, verify APIs, configuration, and metric interpretation against your runtime stack.

> **Benchmarking principle:** vary `gridSize` within a clear experimental design, while **measuring actual partitioning results, effective concurrency, business commits, latency, resources, and data correctness**. A `COMPLETED` JobExecution with a shorter runtime is insufficient if records are duplicated, missing, or merely re-hitting outputs left behind by an earlier benchmark run.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the role of `gridSize` with respect to `Partitioner`, `PartitionStep`, and `PartitionHandler`, distinguishing it from actual partition count, thread pool size, worker nodes, and DB connections.
2. Identify independent and controlled variables in benchmarks: grid, pool, chunk, dataset, snapshot, broker, datasource, and JobRepository.
3. Design immutable, half-open, non-overlapping partition ranges and inspect record distribution, byte volume, and processing cost.
4. Establish a `gridSize=1` baseline and sweep `1/2/4/8/16/32` across a clearly identified workload.
5. Measure **job makespan**, committed logical records/s, speedup, parallel efficiency, p95/p99 partition duration, skew, and tail latency.
6. Collect `StepExecution` counters, executor metrics, Hikari pool stats, DB locks/CPU, JobRepository updates, and broker backlogs when running remotely.
7. Recognize CPU, I/O, SQL/index, connection pool, serialization, and worker startup/metadata overhead bottlenecks.
8. Distinguish **strong scaling** (fixed record count) from **weak scaling** (workload grows with capacity).
9. Verify fault injection, retry/restart, immutable data sources, idempotency, and data correctness after each benchmark.
10. Recommend a `gridSize` based on **throughput–latency–cost curves** and SLAs with headroom, rather than extrapolating from one fastest run.

**Running scenario:** the system ingests 8 million transactions from a PostgreSQL staging table within an immutable snapshot, applies a pure transformation to each record, and writes results keyed by a unique business key. The local manager uses `TaskExecutorPartitionHandler` with an initial four-thread pool and one shared business database. We compare `gridSize=1,2,4,8,16,32`, holding **the total 8 million records**, chunk size, and resources fixed in the initial phase. Only afterward do we vary thread budgets and partition strategies to observe causal relationships.

## 2. What Does gridSize Actually Control?

In Spring Batch partitioning, the manager creates worker `StepExecution` instances based on the partitions returned by a `Partitioner`. Depending on builder/handler topology, `gridSize` is passed as a **partition count hint** to `partition(int gridSize)`. A `Partitioner` may return **fewer, equal, or different counts** depending on its implementation contract.

~~~mermaid
flowchart TD
    M["Manager PartitionStep"] --> P["Partitioner.partition(gridSize)"]
    P --> X["Map: partitionName → ExecutionContext"]
    X --> H["PartitionHandler"]
    H --> E["TaskExecutor / remote dispatch"]
    E --> W1["workerStep:partition0"]
    E --> W2["workerStep:partition1"]
    E --> W3["workerStep:partitionN"]
    W1 --> DB[("Business DB")]
    W2 --> DB
    W3 --> DB
    M -. "manager + worker metadata" .-> J[("JobRepository")]
~~~

**Four numbers to report separately:**

| Property | Example | Meaning |
| --- | ---: | --- |
| `requestedGridSize` | 16 | Work-splitting hint/target |
| `partitionsReturned` | 16 | Actual `ExecutionContext`/partitions created |
| `maxConcurrentWorkerSteps` | 4 | Worker StepExecutions running concurrently |
| `effectiveDBOperations` | Varies | SQL/transactions actually executing and committing concurrently |

**Example:** `gridSize=16`, the partitioner returns 16 ranges, and executor `maxPoolSize=4` → at most about four worker tasks run at once; the rest wait in the queue or await dispatch. With `JdbcCursorItemReader` holding long-lived connections, active SQL writers may be even lower if the DB pool queues up.

### gridSize Is Not "throttleLimit"

Different Spring Batch APIs and configurations expose their own concurrency-limiting parameters. When benchmarking partitioning, identify **which handler is in use** and where `gridSize` is applied rather than treating a multi-threaded step parameter as equivalent. Specifically, never assume changing `gridSize` alters `ThreadPoolTaskExecutor.corePoolSize`: they are **two separate settings**.

## 3. Local and Remote Partitioning Require Different Measurements

| Architecture | Practical Meaning of gridSize | Capacity Limit | Dominant Overhead |
| --- | --- | --- | --- |
| **Local partitioning** | Partition hint for the local manager | Thread pool, CPU/JVM, DB pool/locks | Scheduling, StepExecution/checkpoint metadata |
| **Remote partitioning** | Logical partitions the manager can dispatch | Worker JVMs/consumer concurrency, network, DB | Serialization, broker, worker scheduling, and JobRepository |
| **Multi-threaded step** | Does not use partition maps with the same semantics | Chunk concurrency / shared reader | Thread safety / checkpointing |
| **Parallel flows** | Flow branches in the job, not `Partitioner` ranges | Flow executor and dependencies | Join/barrier and shared resources |
| **Remote chunking** | Parallel unit is chunk requests, not partitioner gridSize | Manager reader, broker, worker processing | Payload size / in-flight / reply correlation |

**Do not benchmark `gridSize` by varying remote chunking worker count and calling them the same variable.** You can study throughput across both, provided you name the variables and state models accurately.

## 4. Set Benchmark Goals Before Running

A good benchmark answers **actionable decision questions**:

- Does the 8-million-record job need to finish within **20 minutes**, including validation and publication?
- Does the database cap batch usage at **12 active application connections**?
- What CPU/memory budget do worker pods/JVMs have, and must they share resources with other services?
- After a worker crash, what is the maximum allowed restart/completion time?
- Are outputs independent per record, or do they update a hot aggregate row requiring serialization?
- Is the priority **minimizing job makespan** or **lowering p99 time-to-visible** for trailing records?

Example illustrative targets:

~~~text
Source input:      8,000,000 immutable logical records
Deadline:          <= 20 minutes wall clock
Throughput target: >= ~6,667 source records covered / second
DB application cap: 12 active connections (assumed)
Correctness:       no missing/extra/wrong business effects
Restart:           same snapshot, no duplicate effects
Resource headroom: no sustained pool starvation/queue explosion
~~~

`8,000,000 / 1,200 ≈ 6,667 records/s` is only the average throughput needed for 20 minutes **if all 20 minutes go into record processing**. If validation and publication take 3 minutes, actual ingestion needs `8,000,000 / 1,020 ≈ 7,843 records/s`. State explicitly whether you measure **inputs covered** or **new business rows committed** when filters, skips, or deduplication apply.

## 5. Metric Definitions: Throughput, Makespan, and Tail

**Job makespan:** `JobExecution.endTime - startTime` using valid timestamps, or wall-clock elapsed time measured by a monotonic timer in the benchmark runner for one run; includes startup, worker scheduling, chunks, and real flow steps.

**Committed logical throughput:**

\[
X_{\text{business}} =
\frac{\text{new/valid logical outcomes committed}}
{\text{benchmark duration in seconds}}
\]

Do not call `readCount/s`, `ItemProcessor invocation/s`, or `broker ACK/s` business throughput: retries, skips, filters, and duplicate requests make them diverge.

**Speedup** and **parallel efficiency** under strong scaling:

\[
S(G)=\frac{T_{\text{baseline}}}{T_G},\qquad
E(G)=\frac{S(G)}{G}
\]

Where `T_G` is the median makespan of `gridSize=G` and the `gridSize=1` baseline **on the exact same workload**. `E(G)` is meaningful only as efficiency **per requested partition**, and does not accurately reflect efficiency **per active worker** if the thread pool or node count stays fixed. When pool=4 and G=16, also report `S(G)/maxConcurrentWorkers` per your measurement definition rather than assuming 16 CPU workers.

**Tail metrics:** p95/p99 worker/partition duration, oldest pending age, p99 chunk commit, and job-to-publish latency; each describes a **different** distribution. A job finishes after its slowest partition, not its average partition.

## 6. Why the Baseline Must Match the Compared Workload

Benchmarks comparing `gridSize=1` and `gridSize=8` must share:

1. Identical input snapshot/version, logical record count, size distribution, and business rules.
2. Identical schema/indexes, appropriate query plans, transaction isolation, and DB server capacity.
3. Identical chunk size, skip/retry policies, writer, JobRepository, and output correctness gate.
4. Identical worker JVMs/resources when studying **`gridSize` in isolation**.
5. Identical warm-cache/initial data state policy and start/end timestamp boundaries.
6. Identical background load or an isolated environment (or explicitly documented noise).

**Common mistake:** `gridSize=1` inserts into an empty table, while `gridSize=8` reuses the same `batchKey` so the writer merely runs `ON CONFLICT DO NOTHING`. The second run looks dramatically faster while **not performing the same business effects**. Use distinct `batchKey`/target datasets or reset data via a controlled procedure while maintaining fair statistics and index states.

### Do Not Reuse a COMPLETED JobInstance

Spring Batch does not allow arbitrarily re-running an already completed `JobInstance`. Each independent benchmark run must use **distinct identifying `JobParameters`**, such as `benchmarkRunId`, while pointing to the same **business source snapshot and isolated output dataset variant**. Conversely, **restart tests** must reuse the exact identifying parameters of a restartable `JobInstance`: these are two distinct test modes.

## 7. Strong Scaling vs. Weak Scaling

**Strong scaling:** hold input fixed at 8 million records while increasing parallelism; goal is reducing `T_job`.

**Weak scaling:** scale both capacity and input proportionally—for instance, 2 million records / 2 workers, 4 million / 4 workers, 8 million / 8 workers; goal is keeping duration roughly flat or scaling throughput with capacity.

~~~text
Strong scaling:
G=1   → 8,000,000 records
G=2   → 8,000,000 records
G=4   → 8,000,000 records
G=8   → 8,000,000 records

Weak scaling:
G=1   → 1,000,000 records
G=2   → 2,000,000 records
G=4   → 4,000,000 records
G=8   → 8,000,000 records
~~~

**Do not mix both modes** into one speedup curve without labeling. Initial **`gridSize` benchmarks** should use strong scaling; extend to weak scaling later for data/node growth capacity planning.

## 8. Amdahl's Law for the Non-Parallelizable Portion

Suppose 15% of baseline duration sits in non-parallelizable setup, manager coordination, validation, or publication. Ideal speedup:

\[
S(N) = \frac{1}{s + (1-s)/N}
\]

With `s=0.15`:

| Active Workers N | Ideal Amdahl Speedup | Notes |
| ---: | ---: | --- |
| 1 | 1.00× | Baseline |
| 2 | ~1.74× | Substantial gain |
| 4 | ~2.76× | Diminishing returns |
| 8 | ~3.90× | Even with 8 workers |
| 16 | ~4.92× | Approaching ceiling |
| Infinite | ~6.67× | Capped by 15% serial work |

This is an **idealized** model assuming the parallelizable portion splits evenly with zero contention or metadata overhead; real benchmarks are usually lower, or occasionally differ due to cache effects. Do not use Amdahl's Law to deduce optimal `gridSize` when **`gridSize` differs from worker count** or data is skewed.

## 9. More Partitions Do Not Guarantee Balanced Load

Suppose the partitioner splits by numerical ID width:

~~~text
P0: [0, 2M)      10,000 records
P1: [2M, 4M)     20,000 records
P2: [4M, 6M)  7,500,000 records
P3: [6M, 8M)    470,000 records
~~~

Despite `gridSize=4`, most work sits in P2. Three workers finish early and sit idle while P2 dictates **makespan**. Raising `gridSize` to 8 may **or may not** help if P2's dense subrange still traps most items.

**Benchmarks must measure per-partition distribution:** actual records, bytes, average processing cost, chunk commits, read/write counts, durations, and errors. **Range width**, file count, or planner item estimates do not necessarily match execution cost.

## 10. Workload Architecture and Measurement Boundaries

~~~mermaid
flowchart LR
    S[("Immutable staging snapshot")] --> P["Partitioner/gridSize"]
    P --> H["TaskExecutorPartitionHandler"]
    H --> W["Worker StepExecutions"]
    W --> D[("Business DB")]
    W --> R[("JobRepository")]
    D --> V["Reconciliation + publication gate"]
    H -. "active/queued tasks" .-> M["Benchmark metrics"]
    W -. "per-step durations/counts" .-> M
    R -. "metadata latency" .-> M
    D -. "pool/locks/WAL" .-> M
    V -. "end-to-end makespan" .-> M
~~~

**Separate three measurement scopes:**

- `T_manager`: manager partition step start → manager step end (includes worker scheduling/aggregation per implementation).
- `T_worker`: each worker `StepExecution` start → end; used to analyze skew/slowest partition, never summed across workers to get job elapsed time.
- `T_job_e2e`: `JobExecution` start → validation/publication completion; critical when consumers only read results after the entire batch finishes.

**Summing durations of 16 worker steps does not equal wall-clock time** because they overlap. Conversely, one 5-minute slow worker drags out the entire job even if the other 15 workers take 10 seconds each.

## 11. Reproducible Data Fixtures

A minimal PostgreSQL schema:

~~~sql
CREATE TABLE staged_payment (
    batch_key     VARCHAR(120) NOT NULL,
    record_id     BIGINT NOT NULL,
    tenant_id     VARCHAR(80) NOT NULL,
    amount        NUMERIC(18,2) NOT NULL,
    input_version VARCHAR(100) NOT NULL,
    PRIMARY KEY (batch_key, record_id)
);

CREATE TABLE normalized_payment (
    batch_key   VARCHAR(120) NOT NULL,
    record_id   BIGINT NOT NULL,
    tenant_id   VARCHAR(80) NOT NULL,
    net_amount  NUMERIC(18,2) NOT NULL,
    source_hash VARCHAR(128) NOT NULL,
    PRIMARY KEY (batch_key, record_id)
);

-- PRIMARY KEY (batch_key, record_id) already creates a B-tree index
-- serving this range predicate in PostgreSQL;
-- do not create redundant duplicate indexes solely for benchmarking.
~~~

**Prepare at least three fixtures sharing the same business rule but different distributions:**

| Dataset | Distribution | Purpose |
| --- | --- | --- |
| **Uniform** | 8 million contiguous or evenly spaced IDs/records | Measure scaling under balanced partitions |
| **Sparse** | IDs with gaps, clustered in a few ranges | Catch high gridSize creating empty partitions |
| **Skewed cost** | Similar row counts, but 5% of records cost 20× CPU/DB I/O | Catch **cost** skew, not only row-count skew |

Include small edge cases (`0,1,3` records), identical record IDs across two `batchKey`/tenants, and varying source versions. For sensitive data, use **synthetic data**—never copy raw customer records into tests or benchmark reports.

### Snapshots Must Remain Immutable Throughout a Run and Restart

Never insert records into the same `batchKey` while the job is running. If the source can mutate, snapshot into an immutable staging table/version or manifest; persist `sourceVersion` in `JobParameters`/`ExecutionContext` and verify it in the reader. **A "faster" benchmark that misses rows because the source shifted mid-split is invalid.**

## 12. Half-Open Range Partitioner

For numeric keys, `[startInclusive,endExclusive)` intervals avoid boundary overlap. An illustrative partitioner:

~~~java
import java.util.LinkedHashMap;
import java.util.Map;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;

final class BenchmarkRangePartitioner implements Partitioner {
    private final long minInclusive;
    private final long maxExclusive;
    private final String batchKey;
    private final String inputVersion;

    BenchmarkRangePartitioner(long minInclusive, long maxExclusive,
                              String batchKey, String inputVersion) {
        if (minInclusive > maxExclusive) {
            throw new IllegalArgumentException("Invalid range");
        }
        this.minInclusive = minInclusive;
        this.maxExclusive = maxExclusive;
        this.batchKey = batchKey;
        this.inputVersion = inputVersion;
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        if (gridSize < 1) {
            throw new IllegalArgumentException("gridSize must be positive");
        }

        long domain = Math.subtractExact(maxExclusive, minInclusive);
        if (domain == 0) {
            // Empty-work policy requires a separate integration test.
            return Map.of();
        }

        int partitions = (int) Math.min((long) gridSize, domain);
        long base = domain / partitions;
        long remainder = domain % partitions;
        long cursor = minInclusive;
        Map<String, ExecutionContext> results = new LinkedHashMap<>();

        for (int i = 0; i < partitions; i++) {
            long rangeSize = base + (i < remainder ? 1L : 0L);
            long end = Math.addExact(cursor, rangeSize);
            ExecutionContext ctx = new ExecutionContext();
            ctx.putString("batchKey", batchKey);
            ctx.putString("inputVersion", inputVersion);
            ctx.putLong("startInclusive", cursor);
            ctx.putLong("endExclusive", end);
            results.put("partition" + i, ctx);
            cursor = end;
        }
        if (cursor != maxExclusive) {
            throw new IllegalStateException("Coverage mismatch");
        }
        return results;
    }
}
~~~

**Conditions of this example:** `min/max` come from an immutable snapshot, never recomputed from a mutable table across restarts. If `Long.MAX_VALUE` is the highest ID, never compute `maxExclusive=maxId+1` because of overflow; use a controlled bound representation or key-list partitioning. Sparse data can yield non-empty ranges whose query returns **0 rows**, so `partitionsReturned=8` still does not guarantee eight workers carry equal work.

**Stable naming:** `partition0`, `partition1`, ... are meaningful within a fixed `JobInstance`/source mapping. Changing `gridSize` when **restarting the same `JobInstance`** can shift partition ranges/identities and make checkpoints/replays unsafe. **Benchmark different grids on independent `JobInstances`**, never using restart as a way to switch grids.

## 13. Unit-Test the Partitioner Before Measuring Performance

Overlapping partitions cause benchmarks to count work twice; gaps make jobs artificially fast. Verify invariants first:

~~~java
@Test
void partitionsCoverDomainWithoutOverlap() {
    Map<String, ExecutionContext> result =
            new BenchmarkRangePartitioner(
                    0L, 101L, "bench-snapshot", "v1").partition(8);

    List<ExecutionContext> ranges = result.values().stream()
            .sorted(Comparator.comparingLong(
                    x -> x.getLong("startInclusive")))
            .toList();

    assertEquals(8, ranges.size());
    long cursor = 0L;
    long sum = 0L;
    for (ExecutionContext ctx : ranges) {
        long start = ctx.getLong("startInclusive");
        long end = ctx.getLong("endExclusive");
        assertEquals(cursor, start);
        assertTrue(end > start);
        sum += end - start;
        cursor = end;
        assertEquals("v1", ctx.getString("inputVersion"));
    }
    assertEquals(101L, cursor);
    assertEquals(101L, sum);
}
~~~

**Additional tests:** `gridSize=0` rejected; empty domain; single record with grid=8; remainder division; negative IDs; `long` overflow; reader SQL using `>= start` and `< end` rather than `BETWEEN start AND endExclusive`. For file-based inputs, test that each immutable file belongs to **exactly one partition** instead of assuming numeric range invariants.

## 14. Worker Readers Must Be Dedicated per StepExecution

In partitioning, the reader should pull bounds from the **worker `ExecutionContext`** and hold isolated state:

~~~java
record PaymentInput(
        String batchKey, long recordId,
        String tenantId, BigDecimal amount) {}

@Bean
@StepScope
JdbcCursorItemReader<PaymentInput> partitionReader(
        DataSource dataSource,
        @Value("#{stepExecutionContext['batchKey']}") String batchKey,
        @Value("#{stepExecutionContext['inputVersion']}") String inputVersion,
        @Value("#{stepExecutionContext['startInclusive']}") Long start,
        @Value("#{stepExecutionContext['endExclusive']}") Long end) {

    return new JdbcCursorItemReaderBuilder<PaymentInput>()
            .name("paymentReader")
            .dataSource(dataSource)
            .sql("""
                SELECT batch_key, record_id, tenant_id, amount
                FROM staged_payment
                WHERE batch_key = ?
                  AND input_version = ?
                  AND record_id >= ?
                  AND record_id < ?
                ORDER BY record_id
                """)
            .preparedStatementSetter(ps -> {
                ps.setString(1, batchKey);
                ps.setString(2, inputVersion);
                ps.setLong(3, start);
                ps.setLong(4, end);
            })
            .rowMapper((rs, index) -> new PaymentInput(
                    rs.getString("batch_key"),
                    rs.getLong("record_id"),
                    rs.getString("tenant_id"),
                    rs.getBigDecimal("amount")))
            .saveState(true)
            .build();
}
~~~

**Note:** `@StepScope` creates a reader aligned to each worker `StepExecution` lifecycle; mutable cursor/state `ItemReader/ItemStream` beans must never be accidentally shared as singletons across StepExecutions. `ORDER BY record_id` stabilizes ordering **within a partition**, without promising completion order across partitions.

Benchmarking reader performance also requires watching how `JdbcCursorItemReader` holds long-lived JDBC connections/cursors. If testing `JdbcPagingItemReader`, use a unique sort key and **the same stable snapshot**, and never swap reader strategies between two grid runs and blame the entire difference on gridSize.

## 15. Worker Step and Transaction Boundaries

~~~java
@Bean
Step workerStep(
        JobRepository repository,
        PlatformTransactionManager transactionManager,
        ItemReader<PaymentInput> reader,
        ItemProcessor<PaymentInput, PaymentOutput> processor,
        ItemWriter<PaymentOutput> writer) {
    return new StepBuilder("workerStep", repository)
            .<PaymentInput, PaymentOutput>chunk(200, transactionManager)
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .build();
}
~~~

`PaymentOutput` and supporting beans are application-defined. Each worker processes chunks in **independent transactions**; when one partition fails, already committed chunks in other partitions are not rolled back globally. **Benchmarks must not wipe away evidence of partial commits**, and writers must be replay-safe.

**During the `gridSize` benchmark phase**, hold `chunk(200)` fixed to isolate partitioning impact. Only sweep chunk size after identifying a good grid range; changing both chunk and grid simultaneously obscures what drove throughput changes.

## 16. TaskExecutorPartitionHandler for Sweeping gridSize

Example reading `bench.grid-size` per run or container:

~~~java
@Bean
ThreadPoolTaskExecutor benchmarkExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(64);
    executor.setThreadNamePrefix("bench-partition-");
    executor.initialize();
    return executor;
}

@Bean
TaskExecutorPartitionHandler benchmarkPartitionHandler(
        @Qualifier("workerStep") Step workerStep,
        @Qualifier("benchmarkExecutor") TaskExecutor executor,
        @Value("${bench.grid-size:4}") int gridSize) {

    TaskExecutorPartitionHandler handler =
            new TaskExecutorPartitionHandler();
    handler.setStep(workerStep);
    handler.setTaskExecutor(executor);
    handler.setGridSize(gridSize);
    return handler;
}

@Bean
Step managerStep(
        JobRepository repository,
        Partitioner snapshotPartitioner,
        TaskExecutorPartitionHandler benchmarkPartitionHandler) {

    return new StepBuilder("managerStep", repository)
            .partitioner("workerStep", snapshotPartitioner)
            .partitionHandler(benchmarkPartitionHandler)
            .build();
}
~~~

Here, `gridSize=8` with `maxPoolSize=4` is an **intentional experiment separating partition count from thread count**. This is a configuration skeleton, not a standalone runnable project: the app still needs a `Job`, source snapshot manifest, datasource, processors/writers, imports, metrics, and test beans.

**Never call `handler.setGridSize` on a running Job or a restarting `JobInstance`.** Each grid configuration in a benchmark must be set before launching an independent `JobInstance`/context. With `gridSize=32`, queue capacity 64 holds tasks in this experiment, but does not mean every production job fits in every workload; under concurrent jobs, executor capacity and rejections must still be measured.

## 17. Phase 1: Sweeping Grid with Fixed Executor

**Hold `poolSize=4`, DB/schema, `chunkSize=200`, and input fixed** while testing:

~~~text
G ∈ {1, 2, 4, 8, 16, 32}
Executor core=max=4
Max active worker steps <=4
Benchmark 8,000,000 logical input rows per run
~~~

Meaning:

- G=1 → one partition, three executor threads sit idle; this is the baseline.
- G=2 → at most two partitions run concurrently.
- G=4 → capable of utilizing all four workers.
- G=8/16/32 → partition count grows while **active thread capacity stays four**; remaining partitions queue up.
- If `G>4` improves noticeably, it may stem from **mitigating stragglers/partition skew**, better scheduling flexibility, or lower per-partition overhead—never conclude "16 threads are running."
- If `G>4` slows down, it may stem from StepExecution/reader startup, DB scans, JobRepository writes, and queue/scheduling overhead.

**Always report actual `partitionsReturned`**, not just `G`, because the partitioner may yield fewer partitions than requested (e.g., 3 immutable files yield at most 3 partitions even at G=32).

## 18. Phase 2: Separating gridSize from Worker Capacity

Phase 1 only answers "how many partitions when pool=4?" Phase 2 tests **concurrency**:

| gridSize | Executor Threads | Research Question |
| ---: | ---: | --- |
| 4 | 4 | Matched baseline |
| 8 | 4 | Does over-partitioning help load balancing? |
| 8 | 8 | Does raising worker capacity boost throughput? |
| 16 | 8 | Do more queued tasks trim tail latency? |
| 16 | 16 | Can the DB sustain 16 active partitions? |
| 32 | 16 | Partition overhead vs. scheduling flexibility |

**Hold all other factors constant** and measure DB pool/CPU/GC/locks. Each configuration should record at least `requestedGridSize`, `partitionsReturned`, `activeWorkersMax`, `executorQueuedMax`, and `dbConnectionsPendingMax`.

**Never assume splitting into 8 partitions and running 8 remote worker pods creates exactly 8 DB connections.** Cursor readers, writers, JobRepository metadata, manager, and validation have different connection needs. Measure the lifecycle of each resource directly.

## 19. Phase 3: Comparing Partition Strategies, Not Just Numbers

When changing `gridSize` hits a throughput plateau or leaves a long tail, test **partitioning strategies**:

| Strategy | Strength | Risk / Benchmark Check |
| --- | --- | --- |
| Numeric ID ranges | Fast to generate, uses indexed key queries | Sparse or skewed data |
| Equal-count key ranges | Similar row counts per partition | Cost of computing quantiles/bounds; per-row cost can still skew |
| Hash/modulo | Spreads keys evenly by hash | Can break locality/index/ordering and cause DB scans |
| File/object ranges | Fits immutable files | Varying file sizes and read rates |
| Tenant/region partitions | Isolation or locality | One tenant may hold 90% of work |
| Pre-sharded work manifests | Controls workload size and restarts | Manifest generation overhead, stable identities |

**Never switch strategies during restart of the same `JobInstance`** if old `ExecutionContext`/checkpoints are still used. Benchmark each strategy as **an independent variant** and verify coverage and source integrity before comparing performance.

## 20. Accounting for Partition Metadata Overhead

Every worker `StepExecution` needs metadata (status, counters, context, lifecycle) and the manager coordinates and aggregates results. Splitting 8 million records into 8 partitions keeps overhead minor; splitting into **80,000 partitions** (~100 records each) can turn creating/persisting `StepExecutions` and reader lifecycles into the bottleneck.

~~~text
Total items             = 8,000,000
gridSize 8              = ~1,000,000 items per partition
gridSize 80             = ~100,000 items per partition
gridSize 8,000          = ~1,000 items per partition
gridSize 80,000         = ~100 items per partition

Assumes an illustrative partitioner splitting evenly by record count.
~~~

**Do not measure `ItemProcessor` time alone and ignore manager overhead.** A complete benchmark reveals time spent building `Map/ExecutionContext`, persisting `StepExecutions`, executor queuing, opening readers/writers, chunk commits, and manager aggregation. In remote setups, add serialization, broker dispatch/reply, worker startup, and shared `JobRepository` contention.

## 21. What Metrics to Collect in Every Run

A benchmark record should capture:

| Group | Metric | Question Answered |
| --- | --- | --- |
| **Input** | `snapshotId`, expected items, bytes, distribution | Do two runs share the exact workload? |
| **Partition** | Requested grid, actual count, non-empty count | Did the partitioner honor the hint? |
| **Concurrency** | Active workers max/mean, executor queue max | Were workers actually running concurrently? |
| **Job** | End-to-end wall time, manager duration, validation time | Was the batch deadline met? |
| **Worker** | Per-partition read/write/filter/skip, duration | Is there skew or dropped work? |
| **DB** | Active/pending connections, SQL latency, locks, WAL | Is the DB the bottleneck? |
| **CPU/JVM** | CPU core usage, heap, GC pauses, allocation | CPU or memory bottleneck? |
| **Metadata** | JobRepository update latency, failed/retried steps | Is over-partitioning getting expensive? |
| **Remote** | Queue oldest age, unacked, dispatch/reply latency | Is the broker backing up? |
| **Correctness** | Missing/extra/value mismatches, idempotency conflicts | Is the throughput actually useful? |
| **Recovery** | Restart duration, work replay, unknown outcomes | Does over-partitioning slow restarts? |

**Never use `JobExecution.COMPLETED` as the sole metric.** A job can reach `COMPLETED` even if business rules allowed excessive skips; a run heavy on `ON CONFLICT DO NOTHING` can look fast without producing new output. Use **business data reconciliation** to gate "passing results."

## 22. Reading StepExecution Metadata at the Right Scope

After the job finishes, extract **worker `StepExecutions`** from `JobRepository`/`JobExecution` per your runtime version. Skeleton example:

~~~java
Collection<StepExecution> executions =
        jobExecution.getStepExecutions();

List<StepExecution> workerSteps = executions.stream()
        .filter(step -> step.getStepName().startsWith("workerStep:"))
        .toList();

long totalRead = workerSteps.stream()
        .mapToLong(StepExecution::getReadCount).sum();
long totalWritten = workerSteps.stream()
        .mapToLong(StepExecution::getWriteCount).sum();
long totalSkipped = workerSteps.stream()
        .mapToLong(step -> step.getReadSkipCount()
                + step.getProcessSkipCount()
                + step.getWriteSkipCount())
        .sum();

System.out.printf(
        "workers=%d read=%d write=%d skip=%d%n",
        workerSteps.size(), totalRead, totalWritten, totalSkipped);
~~~

**Notes:**

- The manager `StepExecution` may not directly read or write all 8 million records; do not treat manager counts as total job work.
- `writeCount` follows Spring Batch semantics and **does not automatically equal new logical rows** in the business DB, especially with deduplicating/UPSERT writers or external side effects.
- When retries or restarts occur, tie counts to **a specific `JobExecution`** and explain them per attempt; never blindly sum old and new `StepExecutions` and call that unique input.
- `StepExecution` `startTime/endTime` are metadata lifecycle timestamps; when comparing durations **across remote JVMs**, watch clock synchronization and delayed metadata updates.

### Per-Partition Reports Are More Useful Than Worker Totals

~~~text
partitionName  readCount  writeCount  skipCount  durationMs  status
partition0       900,000     900,000          0      34,100  COMPLETED
partition1     1,060,000   1,060,000          0      39,400  COMPLETED
partition2     3,900,000   3,900,000          0     142,200  COMPLETED
partition3     2,140,000   2,140,000          0      77,600  COMPLETED
~~~

These numbers are **illustrative**, summing to 8 million; `partition2` is the straggler. Do not just look at overall elapsed time and bump `gridSize`; first diagnose why P2 carries more records or cost.

## 23. Measuring Worker Time with the Right Clock

Within a **single JVM**, `System.nanoTime()` suits elapsed interval measurement. However, monotonic timestamps **must not be persisted as checkpoints across JVM restarts**. A test-only probe:

~~~java
final class WorkerDurationProbe implements StepExecutionListener {
    private final ConcurrentMap<Long, Long> starts =
            new ConcurrentHashMap<>();
    private final ConcurrentMap<Long, Long> durations =
            new ConcurrentHashMap<>();

    @Override
    public void beforeStep(StepExecution execution) {
        if (execution.getId() != null) {
            starts.put(execution.getId(), System.nanoTime());
        }
    }

    @Override
    public ExitStatus afterStep(StepExecution execution) {
        Long id = execution.getId();
        Long start = id == null ? null : starts.remove(id);
        if (start != null) {
            durations.put(id,
                    Math.max(0L, System.nanoTime() - start));
        }
        return execution.getExitStatus();
    }

    Map<Long, Long> nanosecondsByStepExecution() {
        return Map.copyOf(durations);
    }
}
~~~

**Limitations:**

1. This probe measures `beforeStep → afterStep` and **does not** guarantee `JobRepository` persisted final status, business validation, or publication.
2. If the JVM is killed before `afterStep`, no duration is recorded; use `JobRepository`/heartbeats/timeouts to investigate.
3. The probe is a test-only thread-safe singleton that must be reset/replaced between runs; in production, prefer built-in Micrometer Observation/Timer instrumentation rather than duplicating metrics.
4. For **remote partitioning**, measure each worker with the monotonic clock on that worker JVM and publish duration metrics; **never subtract `nanoTime` values across two machines**.
5. `execution.getId()` must exist and be unique within the `JobRepository` namespace; if multiple repositories exist, include namespace when aggregating.

## 24. Spring Batch and Micrometer Measurements

If Micrometer/Observation is enabled for Spring Batch, leverage **existing version-appropriate timers and counters**. Add custom probes only for milestones default instrumentation omits:

~~~text
batch.job.wall_time
batch.manager.partition.plan_time
batch.manager.partition.dispatch_time
batch.worker.step.duration
batch.worker.chunk.process_time
batch.worker.chunk.commit_outcome
batch.worker.restart.replay_time
batch.reconciliation.duration
~~~

These are **suggested application metric names**, not claims that all exist out-of-the-box in Spring Batch. Define explicit **start/end** boundaries for every timer. In particular, `ItemWriteListener.afterWrite` can execute **before the DB transaction commits**; never name a timer in that callback `db.commit.duration`. To measure commit outcomes, instrument the transaction manager/`TransactionSynchronization.afterCommit` and appropriate resource metrics.

**Never use `partitionName`, `requestId`, or `StepExecution` ID as high-cardinality metric tags** when running tens of thousands of partitions; keep them in structured logs/traces/`JobRepository`, and aggregate metrics by low-cardinality labels like job, worker role, grid bucket, or status/reason.

## 25. Tracking Actual Executor Activity Instead of Guessing from Grid

With `ThreadPoolTaskExecutor`, you can inspect:

~~~java
int active = executor.getActiveCount();
int poolSize = executor.getPoolSize();
int queued = executor.getThreadPoolExecutor()
        .getQueue().size();
~~~

These are **point-in-time snapshots**; to observe `maxActive` or queue p95 over time, sample or instrument at appropriate intervals, keeping in mind short spikes may fall between samples. `getActiveCount` does not prove CPU is busy: threads may be blocked on DB connections or locks.

### Proving at Least Two Workers Run Concurrently

In a correctness integration test, place a `CountDownLatch(2)` in a **worker `StepExecution` start hook** guaranteed to have two participants, with a finite timeout. The first worker waits for the second to reach the hook; if the executor really has only one thread, the test fails instead of mistaking `gridSize=4` for 4 active workers.

**Never set a 16-participant barrier** when the pool has only 4 active threads or empty partitions never reach the processor; the test will deadlock itself. Throughput benchmarks should **never leave blocking barriers on the hot path**, as that distorts timing; verify concurrent execution in a dedicated test.

## 26. HikariCP and DB Connections Share One Budget

Example resource picture:

~~~text
gridSize requested          = 16
partitioner actual          = 16
executor active max         = 8
Hikari maximumPoolSize      = 6
JDBC cursor readers         = may hold 1 connection/active worker
Business writers            = transaction connections per datasource setup
JobRepository               = metadata connections / dedicated or shared pool

=> Workers may block waiting for connections even while CPU is idle.
~~~

**Never apply a rigid `poolSize=gridSize` formula.** Cursor readers, JDBC writers, `StepExecution` metadata, manager, and validation may all request connections; some transactions reuse connections or target separate datasources. Measure **active, idle, pending, acquisition latency, timeouts**, and server-side connection caps. Enlarging the connection pool blindly can simply shift the bottleneck to DB CPU or locks without helping.

### Pool Exhaustion Testing

Test G=16, executor=8, and an intentionally small pool with explicit timeouts:

- The job may slow down or `FAIL` per policy, but **must never hang indefinitely**.
- Rising connection waits/timeouts must surface in metrics and logs.
- After failure, reconcile partial output, restart cleanly, and confirm zero duplicate business effects.
- Whenever raising pool size, monitor the **DB server** simultaneously: shorter thread waits do not guarantee higher commits/s if the DB is already saturated.

## 27. Database Bottlenecks and Lock Contention

Suppose all worker steps update a single `daily_total` row:

~~~sql
UPDATE daily_total
SET total_amount = total_amount + :delta
WHERE batch_key = :batchKey;
~~~

Multiple partitions updating the same key can force the DB to serialize transactions via row locks. At grid=16, workers wait longer on locks and p99 chunk duration climbs while committed throughput **stays flat**.

**Diagnostic checklist:**

1. Query plans: does reader SQL use the `(batch_key, record_id)` index or fall back to full scans?
2. Lock wait/deadlock metrics: is contention on output rows/indexes or `JobRepository` tables?
3. Transaction duration: are oversized chunks holding locks too long?
4. Unique constraints: do heavy writer deduplications burn index operations without adding rows?
5. WAL/checkpoints/disk: do commit latency spikes stem from log I/O?
6. Source read locality: are many parallel range scans thrashing sequential I/O or OS caches?

**Design option:** have workers write idempotent record-level outputs or per-partition totals, then run a reducer once all partitions are validated. When business rules mandate immediate aggregate updates, adopt an appropriate concurrency/locking contract and test deadlocks/retries.

## 28. JobRepository Has Limits Too

Every worker `StepExecution` updates status metadata, counters, and `ExecutionContext` according to commit/checkpoint policies. As `G` grows, metadata row updates and manager aggregation increase.

| Symptom | Likely Cause | How to Check |
| --- | --- | --- |
| Higher G lengthens manager duration | Creating/persisting too many StepExecutions | Partition creation / metadata SQL timing |
| Business SQL is fast yet job is slow | Metadata/commit overhead | JobRepository DB pool/locks/timers |
| Restarts slow down as G increases | Many worker statuses/checkpoints to reconcile | Restart run duration |
| DB pool pending climbs while business CPU is low | Metadata and readers sharing one pool | Separate datasource metrics |
| Batch metadata tables bloat across runs | Benchmarks minting many JobInstances | Controlled cleanup/retention per policy |

**Never truncate `JobRepository` to "keep benchmarks clean" when other jobs share it.** Use an isolated test repository/schema; if cleaning job metadata, follow defined APIs/policies and only within authorized test environments.

## 29. Little's Law: More In-Flight Work Can Simply Mean Longer Waits

In steady state:

\[
L = \lambda W
\]

`L` is average in-flight requests/chunks, `λ` is average completion rate in the same units, and `W` is time from entry to completion. If an executor/broker holds 160 in-flight chunks at a steady 80 chunks/s throughput, average time inside that boundary is roughly:

\[
W = 160/80 = 2\text{ seconds/chunk}
\]

When `G` rises from 16 to 64 while pool and DB capacity stay fixed, `L` can climb while `λ` stays flat, driving latency up. **Little's Law applies to averages over consistent measurement boundaries**; it does not directly predict p99 and should not be applied mechanically when backlogs grow unboundedly or work units vary wildly.

**For bounded batches**, queueing and makespan differ from continuous-arrival systems: partitions can sit queued before running, especially when `partitionsReturned ≫ activeWorkers`. Report **per-partition queue wait** whenever instrumented.

## 30. Noise-Resistant Experimental Design

Run each configuration **multiple times** rather than just once. Recommended plan:

1. **Define one test snapshot** with immutable source, cardinality, checksum, and rule version.
2. **Isolate outputs per run** or perform controlled cleanup; count unique logical effects post-run.
3. **Warm up** JVM, connection pools, and SQL plans if targeting steady state; measure startup separately if SLAs cover cold starts.
4. **Shuffle/randomize grid run order**, rather than always running 1→2→4→8→16 while JVM/DB caches warm progressively.
5. **Hold pool/config fixed** in Phase 1; run Phase 2 separately when exploring concurrency.
6. **Repeat at least several runs** and keep raw samples; choose iteration count based on noise and desired confidence.
7. **Log background load**, DB disk/WAL checkpoints, GC, software versions, hardware allocations, and broker state.
8. **Reconcile business data** after every run; if it fails, **disqualify the run from valid performance results** and investigate rather than deleting outliers to boost medians.
9. **Enforce identical measurement boundaries** and report min/median/p95 or spread/intervals with sufficient samples.
10. **Re-verify finalists** under skew, failures, short bursts, and degraded capacity before production.

**Never claim a 2% difference is significant when run-to-run variance is 10%**, and never treat the p99 of five job runs as a stable estimate. For p99, gather enough observations at worker/chunk granularity, and clarify whether percentiles cover **partition durations or job executions**.

## 31. Hypothetical Results Table: Picking the Knee Point

**These numbers are illustrative**, not actual experimental results or default Spring Batch recommendations. Assume strong scaling on **8 million logical input records**, fixed executor=4 threads, chunk=200, unchanged DB/fixture, all runs passing the correctness gate:

| Requested Grid G | Actual Partitions | Max Active Workers | Median Job Elapsed | Logical Throughput | Speedup vs G=1 | DB Wait/Tail |
| ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 1 | 1 | 1,900 s | ~4,211 records/s | 1.00× | Low |
| 2 | 2 | 2 | 1,020 s | ~7,843 records/s | 1.86× | Low |
| 4 | 4 | 4 | 570 s | ~14,035 records/s | 3.33× | Moderate |
| 8 | 8 | 4 | 540 s | ~14,815 records/s | 3.52× | Moderate |
| 16 | 16 | 4 | 550 s | ~14,545 records/s | 3.45× | Rising |
| 32 | 32 | 4 | 620 s | ~12,903 records/s | 3.06× | Rising sharply |

**Correct interpretation:**

- `G=1→4`: more actual workers run concurrently; speedup climbs sharply.
- `G=4→8`: active workers remain four; the modest improvement likely comes from better **partition balancing/scheduling**, not extra CPU threads.
- `G=8→16`: throughput plateaus while overhead grows; check run-to-run variance before claiming 8 truly beats 16.
- `G=32`: extra worker lifecycle/metadata tasks plus queue/DB contention can slow the job down.
- Do not automatically pick `G=8` if `G=4` has lower variance, faster recovery, less overhead, or meets all SLAs with better headroom.

### Curve Illustration

~~~text
Committed throughput (k records/s)
16 |              * G8   * G16
14 |         * G4                  * G32
12 |
10 |
 8 |    * G2
 6 |
 4 | * G1
   +-----------------------------------
      1    2    4     8    16    32
                   requested gridSize

Illustrative curve, not a plot from measured benchmark runs.
~~~

The **knee point** is where adding concurrency/partitions starts yielding minimal throughput gains relative to latency, resource, or recovery costs. In this table, G4/G8 merit deeper repeated testing and skewed-workload runs; never decide from a single row.

## 32. Why High Speed at Large G Can Be Illusory

Scenarios where reported records/s **look high while real work differs**:

1. Run 1 inserts 8 million rows; Run 2 hits `ON CONFLICT DO NOTHING` and barely modifies the DB.
2. The reader/processor filters or skips hundreds of thousands of errors while throughput counts input reads.
3. Overlapping partition ranges cause two workers to read the same IDs while skipping others.
4. Source snapshots differ in size, network locality, or process timing.
5. `JobExecution` has not finished, yet the timer stops after manager dispatch.
6. A remote manager reports publishing 8 million items while broker queues hold backlog and workers haven't committed.
7. Benchmarks omit validation/archiving/publication while production SLAs include them.
8. Output tables have different triggers, indexes, or constraints across runs.

**How to prevent this:** pass every run through a **reconciliation gate** checking expected input keys/values, policy-filtered/quarantined items, zero extra/duplicate logical effects, and unknown states; only passing runs enter performance comparisons.

## 33. SQL Reconciliation After Every Benchmark

For fixtures where **each valid input produces exactly one output** (PostgreSQL):

~~~sql
-- Input rows missing business output.
SELECT s.record_id
FROM staged_payment s
LEFT JOIN normalized_payment o
  ON o.batch_key = s.batch_key
 AND o.record_id = s.record_id
WHERE s.batch_key = :batchKey
  AND o.record_id IS NULL;

-- Output rows not belonging to the source batch snapshot.
SELECT o.record_id
FROM normalized_payment o
LEFT JOIN staged_payment s
  ON s.batch_key = o.batch_key
 AND s.record_id = o.record_id
WHERE o.batch_key = :batchKey
  AND s.record_id IS NULL;

-- Tenant or business value mismatch, assuming rule net = amount * 95%.
SELECT s.record_id, s.amount, o.net_amount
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

**Expectation:** all three queries return zero rows. If fixtures include `input_version`, verify every source row matches the intended version or include version predicates in staging identity; if a `batchKey` can ever span multiple snapshots, include version or batch identity in the business key/schema.

**Never compare `COUNT(*)` alone.** Missing record A while duplicating record B still yields matching row counts. When jobs filter or skip, expand expected outcomes to **output ∪ filtered ∪ quarantined** per policy; metadata `writeCount` never replaces SQL verification.

## 34. Resource Bottleneck Migration

Raising `gridSize` or active workers can shift where the bottleneck sits:

~~~text
G=1:
  Worker CPU busy, DB largely idle.

G=4:
  CPU and DB better utilized; throughput climbs.

G=8 (8 active workers):
  DB connections pending; multiple workers waiting.

G=16:
  DB lock waits + GC + broker reply queue grow;
  throughput nearly flat, p99 spikes sharply.
~~~

**These milestones are not universal**; they illustrate one common progression. Always measure bottlenecks **after every change**. If the DB is serialized on a single hot row, adding processors will not help; if the manager reader is the bottleneck, remote partitioning helps by moving readers onto workers, whereas remote chunking may leave the reader on the manager.

### Watch Database CPU, Not Just the Connection Pool

A 12-connection pool with DB CPU at 100% means adding 12 more connections will likely worsen context switching, lock contention, and p99. Conversely, high pending connections alongside low DB CPU/IO can indicate an undersized pool or connections held too long by cursors. Find the **root cause** using pool waits, query profiles, and resource metrics.

## 35. Remote Partitioning: gridSize and the Worker Fleet

In remote partitioning, `gridSize=16` may create 16 logical partitions dispatched to worker JVMs over middleware. **Concurrent workers/nodes/consumers** are determined by deployment, broker, and handler configuration.

~~~mermaid
flowchart TB
    M["Manager: gridSize=16"] --> P["16 partition requests"]
    P --> Q[("Broker request queue")]
    Q --> A["Worker pod A: concurrency 2"]
    Q --> B["Worker pod B: concurrency 2"]
    Q --> C["Worker pod C: concurrency 2"]
    Q --> D["Worker pod D: concurrency 2"]
    A --> DB[("Shared business DB")]
    B --> DB
    C --> DB
    D --> DB
    A -. "StepExecution" .-> J[("Shared JobRepository")]
    B -. "StepExecution" .-> J
    C -. "StepExecution" .-> J
    D -. "StepExecution" .-> J
~~~

**Measure remote-specific signals as well:**

- Broker `messages.ready`, `unacked`, oldest age, and redeliveries/failed publishes.
- Active worker fleet instances, consumer concurrency, scaling lag, and startup time.
- Partition request dispatch → worker start latency, and worker processing → manager observed completion latency.
- Serialization/deserialization/network bytes per partition; reply correlation and unknown outcomes.
- Shared `JobRepository` connection/locking overhead and total worker DB pool connections across pods.
- Worker crashes/restarts, late replies, data locality, and permission/mount failures.

**A job with 16 partitions across four pods does not automatically get 16 CPU workers.** If each pod sets concurrency=2, peak capacity is roughly eight worker steps before factoring in pools/DB. Adding pods can boost throughput if shared resources aren't saturated, but **never** makes partition delivery inherently exactly-once.

## 36. Choosing gridSize When Workers Autoscale

When the worker fleet autoscales, active worker count changes **mid-run**. Benchmarks should record:

1. Requested `gridSize` and actual partitions created.
2. Worker instances/consumer slots over time.
3. Worker pod startup/warm-up duration.
4. Queue wait time before scale-out kicks in.
5. Partitions completed before new pods become ready.
6. Tail duration of final partitions and scale-in timing.

**Never read final replica count at run end and assume that many workers ran every second.** If 8 pods only become ready at minute 5 of a 7-minute job, speedup differs starkly from having 8 pods ready at start.

**Trade-off:** splitting into many small partitions feeds work to the autoscaler but raises metadata/broker overhead; splitting into too few leaves new pods idle while a straggler holds the job. Choose granularity based on **partition duration versus startup+dispatch overhead**, not a rigid formula.

## 37. Failure and Restart Must Be a Dedicated Benchmark Phase

A `G=32` setup may finish faster than `G=8` error-free, yet **recover slower** due to more worker contexts, checkpoints, and retries. Test at least:

| Fault | Purpose | Post-Recovery Assertion |
| --- | --- | --- |
| Processor fails in one partition | Test independent chunk transactions | Failed partition surfaced accurately; committed work in others preserved |
| Worker JVM killed before commit | Test rollback and restart | No uncommitted output treated as success |
| Worker killed after commit before reply | Test commit/ACK uncertainty | Idempotent replay, zero duplicate effects |
| Manager restarts mid-dispatch | Test durable pending/reply state | No lost partitions or stale replies accepted |
| DB pool timeout | Test resource saturation | Bounded failure/timeout, never hangs indefinitely |
| DB deadlock | Test retry classification | Retries/fails per policy without double-applying |
| Broker queue backlog | Test distributed saturation | Pending age and dispatch lag clearly visible |
| Source version changes | Test snapshot integrity | Fails/quarantines instead of resuming wrong data |
| Last partition runs very slow | Test straggler tail | Does not "complete early"; QoS measured |

**With local partitioning**, killing the JVM kills **both the manager and all local worker threads**; throwing an exception in one worker thread is **not equivalent** to a whole-JVM crash. **With remote partitioning**, killing one worker node can leave the manager and other nodes alive; test both failure modes separately.

**Never mark a post-restart `COMPLETED` run as valid without reconciliation.** `JobRepository` checkpoints and business DB commits may not sit in a single ACID transaction, so output idempotency must withstand replays.

## 38. Never Change gridSize Mid-Restart of the Same JobInstance

Suppose the first run uses:

~~~text
grid=4:
partition0 = [0,2M)
partition1 = [2M,4M)
partition2 = [4M,6M)
partition3 = [6M,8M)
~~~

The manager reaches 60% and enters `FAILED`. If on restart you switch to `grid=8` and recompute ranges:

~~~text
partition0 = [0,1M)      (same name, different meaning)
partition1 = [1M,2M)
...
~~~

An old `StepExecution` named `partition0` holds checkpoints for `[0,2M)`; a new partition with the same name covering `[0,1M)` has different semantics. **It is unsafe to alter mappings mid-flight** and assume the framework resumes cleanly. To benchmark a different grid, launch **independent `JobInstances`**, never forcing a new grid onto the same `JobInstance`.

For genuine restarts:

- Preserve identifying `JobParameters` and snapshot.
- Keep partition identities and `ExecutionContext` stable per contract.
- If using `PartitionNameProvider` on restart, ensure names match the original run.
- Inspect `JobExecution/StepExecution` statuses, partial commits, and idempotency ledgers.
- Never manually edit `BATCH_STEP_EXECUTION` rows to `COMPLETED` to bypass stale metadata errors.

**This is one of the sharpest distinctions between benchmarking and production restarts.** Testing a new configuration must never masquerade as recovering partially processed data.

## 39. Selecting gridSize via SLAs and the Pareto Frontier

A sound configuration must satisfy **multiple constraints simultaneously**:

~~~text
MUST:
  Business reconciliation = PASS
  Job deadline <= 20 minutes
  Recovery path = PASS
  Worker / broker / DB resources within budget

PREFER:
  Lower median + p95 job makespan
  Lower p99 partition/chunk/record-to-visible latency
  Lower DB pool contention / GC / metadata overhead
  Adequate capacity headroom if one worker node is lost
~~~

**Pareto frontier:** a configuration not dominated by any other configuration that is **both faster (or equal) and lower in cost/tail latency (or equal)** while strictly better on at least one dimension. If `G=8` is only 5% faster than `G=4` while sharply raising p99 tail, metadata/heap pressure, or restart cost, `G=4` may be the safer production choice.

### Step-by-Step Decision Process

1. Disqualify runs with **missing/duplicate/incorrect output**, mismatched source version, or ambiguous job status.
2. Disqualify runs violating hard SLA deadlines, latency budgets, DB max connections, or memory/queue caps.
3. Compare candidates using **median + run-to-run variability**, never a single best-case sample.
4. Compare **logical committed effects** rate, not just `writeCount` or read counts.
5. Inspect p95/p99 **slowest partition**, retries, and recovery when a worker crashes.
6. Verify headroom at 70–80% peak load (or per capacity policy) rather than treating 100% utilization as success.
7. Prefer the simpler, steadier configuration if speedup gains are marginal.
8. Document **re-benchmark triggers**: schema/index changes, data skew shifts, worker pool, DB version, workload size, or transport changes.

**Do not treat `gridSize=CPU cores` as a universal rule:** CPU-bound and I/O-bound workloads behave differently; worker pools, DB servers, queueing, and partition costs govern outcomes.

## 40. Auditable Benchmark Reporting

Each run report should include:

~~~yaml
# Illustrative YAML report template, not a Spring Batch config.
runId: benchmark-grid-008-run-03
experiment: strong-scaling-fixed-pool
environment:
  java: "17"
  springBatch: "5.x"
  db: "PostgreSQL, recorded from actual environment"
  workerPoolSize: 4
  datasourcePoolLimit: 12
input:
  snapshotId: "staged-payment-v3"
  logicalInputRecords: 8000000
  inputChecksum: "sha256:expected-immutable-manifest-hash"
parameters:
  requestedGridSize: 8
  partitionsReturned: 8
  chunkSize: 200
results:
  jobStatus: COMPLETED
  wallTimeSeconds: 540
  committedLogicalRecords: 8000000
  committedThroughputPerSecond: 14815
  maxActiveWorkers: 4
  maxExecutorQueued: 4
  missingRecords: 0
  extraRecords: 0
  valueMismatches: 0
  correctness: PASS
notes:
  - "Numbers and checksum illustrate report format only"
~~~

**Never copy placeholder values into real reports.** Record Java/OS/container CPU limits, DB cluster topology, schema migration revision, broker config (if remote), cold/warm cache policy, run timestamps, benchmark seeds, and links to logs/traces/captured metadata where authorized.

### How Should Statistical Results Be Presented?

If each configuration runs seven times, report `median(T_job)`, `IQR`/min–max (or appropriate confidence intervals), plus all raw samples for review. If Run B is only 1–2% faster than Run A while IQR is wide, **do not claim a reliable speedup**. For p99 chunk latency, collect enough histogram observations; never **average** each worker's p99 into a global p99.

Configuration run order should be rotated or seeded-randomized to avoid warm-cache drift. Account for multiple comparisons when testing many configs and picking only the top scorer.

## 41. Negative Tests Before Trusting Any Curve

| Test | Fault Condition | Expected Behavior |
| --- | --- | --- |
| T01 | `gridSize=0` | Fail-fast configuration error, job does not start |
| T02 | `gridSize > record/file count` | Clear partitioner policy, no fake concurrency |
| T03 | Sparse IDs yielding empty ranges | Zero gaps/overlaps, skew measured |
| T04 | Reader mistakenly uses inclusive end | Property/integration test catches boundary duplicates |
| T05 | Two batches share record IDs | Zero cross-batch output leaks |
| T06 | Increase grid while holding pool=1 | Active workers stay ~1; no false concurrency reported |
| T07 | Four workers, undersized DB pool | Clear pending/timeouts, never hangs forever |
| T08 | Executor queue/rejection | Job fails cleanly without silently dropping partitions |
| T09 | One worker `StepExecution` fails | Partial commits/restart policy behave properly |
| T10 | Source snapshot changes before restart | Mismatch detected; refuses resuming stale checkpoint |
| T11 | Writer runs `DO NOTHING` on existing output | Reconciliation/metrics never count no-ops as new throughput |
| T12 | One partition holds 90% of records | Tail/skew clearly reflected in metrics |
| T13 | Uneven processor jitter | Variance captured with adequate samples |
| T14 | CPU-bound processor saturated | G above cores/pool stops helping |
| T15 | DB hot-row lock contention | p99/throughput reflect lock waits |
| T16 | Worker JVM crashes before commit | Clean rollback and safe replay |
| T17 | Worker commits then loses reply | Idempotent replay, outcomes not double-counted |
| T18 | Late remote reply arrives | Never correlated into a new `JobExecution` |
| T19 | Partitions scaled into thousands | Metadata/JobRepository overhead evidenced |
| T20 | Run A/B use different source versions | Harness rejects incomparable results |
| T21 | Policy-filtered/skipped records present | Quality gate checks exact expected outcomes |
| T22 | Broker backlog during remote node scaling | Queue wait measured separately from worker service time |

Tests T01–T05 suit unit/property/integration suites; T06–T15 need DB/executor metrics; T16–T18 require isolated fault-injection/crash tests. **Do not generate 8 million records and kill processes on every unit test run**; tier test suites so CI stays practical.

## 42. Runbook When Raising gridSize Slows the Job Down

**Scenario:** G=4 takes 600s while G=16 takes 750s on the same snapshot, even though the manager creates all 16 partitions.

1. **Check experiment validity:** same snapshot, outputs properly reset, chunk size/worker CPU/DB config unchanged, correctness PASS?
2. **Check effective concurrency:** do `partitionsReturned`, executor active max, queue depth, and ready remote workers align?
3. **Inspect per-partition durations/counts:** is there a straggler, empty partitions, or too many tiny partitions?
4. **Inspect reader/source:** indexed range scans vs. full scans, source I/O contention, connection lifetime?
5. **Inspect DB writer:** pool active/pending, transaction duration, row locks/deadlocks, WAL/checkpoints, unique key conflicts.
6. **Inspect `JobRepository`:** metadata insert/update latency, `StepExecution` count, shared pool contention.
7. **Inspect JVM:** CPU saturation, GC pauses, in-flight heap bytes/items, thread scheduling.
8. **If remote:** broker queue age, unacked/redelivery, headers/routing, worker startup, and reply delay.
9. **Separate attempts vs. effects:** are retries, duplicates, or no-ops inflating raw processor/s?
10. **Locate knee point:** re-run G=4/8/16 in rotated order with sufficient repetitions and log variance.
11. **Change one variable only:** lower G, swap partition strategy, or tune pool/chunk/SQL in a separate phase; re-measure end-to-end.
12. **Lock in a configuration with headroom:** correctness, deadline, tail, resource budgets, and recovery all pass; save report and rollback criteria.

### Diagnosis A — grid=16 Yet Only Four Active Workers

~~~text
Requested grid: 16
Partitions returned: 16
Executor max active: 4
Executor queue: 12 at peak
DB CPU: ~45%
Worker pool configured max: 4

=> You do not have 16 parallel workers. To test 16 active workers,
   run Phase 2 with a dedicated pool budget,
   then observe DB and resource headroom.
~~~

### Diagnosis B — 16 Active Workers Yet DB Is Saturated

~~~text
Requested grid: 16
Active workers: 16
DB CPU: ~100%
Hikari pending: high
DB lock wait p99: high
Logical committed throughput: almost flat

=> Hit DB bottleneck. Raising grid further mostly adds WIP and latency
   without extra committed results. Check SQL/locks,
   hot-spot reduction, pool sizing, and concurrency caps.
~~~

### Diagnosis C — Many Partitions Yet Still One Straggler

~~~text
Partitions: 32
P0..P30: 20-30 seconds each
P31: 6 minutes because 80% expensive rows
Overall job: dominated by P31

=> Split by actual cost/record volume instead of ID width,
   or use smaller stable shards / dynamic work queues
   with a sound recovery protocol.
~~~

**Never raise timeouts to infinity, wipe `JobRepository`, disable validation, or skip all exceptions** just to turn a benchmark "green." Those shortcuts mask correctness bugs and degrade production reliability.

## 43. Anti-Patterns in gridSize Benchmarking

| Mistake | Harm | Replace With |
| --- | --- | --- |
| Calling `gridSize` the CPU thread count | Wrong speedup conclusions | Measure `partitionsReturned`/`activeWorkers` |
| Changing grid and chunk size together | Cannot isolate cause | Sweep one variable at a time, then test interactions |
| Changing grid mid-restart of a `JobInstance` | Partition names/checkpoints drift | Independent `JobInstances` per config |
| Mutable source DB during range splitting | Lost or duplicated records | Immutable snapshot/version |
| `BETWEEN start AND endExclusive` | Boundary read twice | `>= start AND < endExclusive` |
| Using H2 to claim PostgreSQL throughput | Different query plans, locks, SQL | Production-like DB / Testcontainers |
| Ignoring per-partition `StepExecution` | Hides skew and failures | Worker metadata + business DB checks |
| Measuring processor time alone | Misses reader, DB, metadata, publication | End-to-end measurement |
| Picking mean or single best run | Skewed by noise, cache, outliers | Median + variability + repetitions |
| Running grids in strictly ascending order | Warm-cache bias | Randomize/rotate order |
| Reusing output from prior runs | Upsert no-ops fake high speed | Isolated outputs / verified reset |
| Counting broker ACK/read/s as throughput | No proof of business commit | Logical committed outcomes |
| Huge G on small data | Empty/tiny partition overhead | Bounded grid, cost-aware partitions |
| Enlarging DB pool whenever pending grows | DB server may already be saturated | Measure server CPU/locks and transactions |
| Scaling workers with a singleton reader | Broken cursors and thread safety | Step-scoped readers / partition ranges |
| Skipping failure/restart tests | Happy-path benchmarks hide broken replay | Fault injection + idempotency |
| Leaving executor queue unbounded | Memory/backlog/latency growth | Bounded queue / rejection policy |
| Ignoring `JobRepository` overhead | High G bottlenecks metadata | Repository metrics and retention |
| Using million-value partition IDs as metric tags | Severe cardinality explosion | Low-cardinality metric labels |
| Picking maximum grid ignoring SLAs/cost | Poor tail, recovery, and cost | Pareto/SLO + headroom |

## 44. End-of-Lesson Practical Lab

Build a Spring Batch 5.x / Java 17+ job using **PostgreSQL immutable staging**, `BenchmarkRangePartitioner`, `@StepScope` reader, idempotent business writer, and `TaskExecutorPartitionHandler`. Create three datasets—**uniform**, **sparse**, and **skewed cost**—running a local-worker version and, if broker/worker topology is available, a remote version.

**Part A — Correctness and Baseline**

1. Seed 100,000 records in a fast integration profile and 8 million records in a performance profile, with snapshot/version metadata.
2. Unit-test `gridSize=0/1/2/4/8` for range coverage, edge cases, zero overlap/gaps, and per-tenant isolation.
3. Run G=1, pool=4, chunk=200; record start/end, `StepExecution`/DB outcomes, and CPU/connection metrics.
4. Reconcile source keys/values against business output; verify identical snapshot semantics.

**Part B — Sweeping gridSize**

5. Hold pool=4 and test G=1/2/4/8/16/32. Use a fresh `JobInstance` and isolated output per config.
6. Run multiple repetitions in rotated order; retain raw samples.
7. Report requested grid, actual partitions, max active workers, queue max, per-partition durations, logical commits/s, and total makespan.
8. Tabulate speedup and parallel efficiency with the proper denominator and pick knee candidates.

**Part C — Resource and Skew Checks**

9. Run G=8 with pool=4 vs. pool=8; compare DB pending/CPU/GC and elapsed duration.
10. Introduce a hot aggregate row to trigger DB lock contention; record p99 transaction duration.
11. Run sparse/skewed datasets and inspect worker partition duration distributions.
12. Switch from numeric range to a record-count-balanced strategy while keeping source/rules equivalent.
13. Test chunk=50/200/1000 **in a separate phase** only after finishing the grid sweep.

**Part D — Recovery and Reporting**

14. Inject a failure in one partition after several chunks commit; restart the exact `JobInstance` with unchanged source mapping.
15. Inject worker crashes pre/post-commit in an appropriate process/broker test; verify idempotency.
16. Verify exact business coverage, payload/value correctness, and zero duplicate logical effects after recovery.
17. Recommend a `gridSize` based on SLAs, capacity headroom, cost, and variance; document rollback and re-benchmark triggers.

**Passing criteria:** you produce **measured evidence**, not "G8 beat G4" from a single run; tests prove real concurrent executor activity, data correctness is protected, restarts never alter the grid, and you can explain why raising grid size slowed a job down.

## 45. Pre-Production Checklist

- [ ] `gridSize` is understood as a **partitioning hint**, distinct from `partitionsReturned`, thread pools, remote pods, and DB connections.
- [ ] G=1 baseline and multi-G sweeps run on **the same immutable snapshot**.
- [ ] Independent `JobInstances` used across grid configs; restarts preserve mappings and identifying parameters.
- [ ] Partitioner/reader coverage verified via unit/integration tests: half-open ranges, zero overlaps/gaps, matching batch/version.
- [ ] `@StepScope`/reader state guarantees thread safety per worker `StepExecution`.
- [ ] Explicit resource budgets defined for executor queues, JDBC pools, CPU/heap, and worker nodes.
- [ ] Actual active worker steps and queue waits measured rather than inferred from G.
- [ ] `JobRepository` worker `StepExecution` counts, statuses, durations, and metadata latency collected.
- [ ] Committed logical throughput distinguished from read/attempt/`writeCount`/broker ACK rates.
- [ ] Exact source/output key/value reconciliation executed after every benchmark.
- [ ] Writers are idempotent; duplicate keys with differing payloads are handled per policy.
- [ ] Leftover outputs from earlier runs are never reused to make later runs artificially faster.
- [ ] DB schema/indexes/query plans and source/target states kept fair across runs.
- [ ] Runs repeated in rotated order, reporting median and variance rather than best-case alone.
- [ ] Strong scaling and weak scaling clearly labeled without mixing results across different workloads.
- [ ] Skew inspected by actual item count, bytes, and cost—not numeric range width alone.
- [ ] Pool pending, DB locks, WAL, source I/O, GC, and worker/`JobRepository` overhead checked.
- [ ] At high G, tiny/empty partitions and metadata scheduling overhead inspected.
- [ ] Remote benchmarks measure queue age, redeliveries, worker autoscaling/startup, and reply handling.
- [ ] Fault tests executed: worker failure, JVM kill, commit/reply uncertainty, restart, and source mismatch.
- [ ] Explicit SLOs defined for job deadline, p95/p99 tail, recovery latency, and resource headroom.
- [ ] Knee/Pareto candidates selected for correctness, stability, and cost rather than maximum grid.
- [ ] Metric tags keep controlled cardinality; execution/partition IDs stay in logs/traces/metadata.
- [ ] Benchmark reports archive snapshot ID, run config, versions, data checks, raw samples, and runbooks.
- [ ] Re-benchmark triggers documented for changes in source distribution, business SQL, DB/CPU, or worker topology.

**Key takeaway:** **benchmarking `gridSize`** is not simply incrementing an integer until CPU peaks. In Spring Batch partitioning, **separate `gridSize` from actual partition count and worker concurrency**, compare runs on the same snapshot, measure **`JobExecution` makespan, committed logical throughput, worker tail/skew, and DB/`JobRepository` contention**, then reconcile source-to-output and test crashes/restarts. The best value is the **evidence-backed balance point with adequate headroom**, not necessarily the largest `gridSize` or the fastest single run.
