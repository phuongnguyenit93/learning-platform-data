# Estimating Target Throughput When Scaling Spring Batch

## Learning Objectives

After this lesson, you will be able to:

- Translate business requirements for record volume, completion deadlines, and processing windows into a **target throughput with explicit units**.
- Distinguish **useful business throughput** from raw read, process, write, or retry counts reported by the system.
- Compute a time budget after subtracting data preparation, output verification, reserve buffers, and non-parallelizable stages.
- Estimate worker, connection, and CPU/DB/API capacity needs from baseline measurements, and detect when adding threads still fails to meet the SLA.
- Verify estimates via representative load testing, measuring p95/p99 job duration, partition distribution, rollback/restart behavior, and sustained throughput.
- Choose a Spring Batch scaling model suited to actual resources without sacrificing data correctness.

## 1. What Is Target Throughput?

For large workloads in the **SPRING_BATCH_SCALING_OPERATIONS** module, multi-threaded steps, parallel steps, partitioning, and remote workers are **means**; the end goal is completing business volume on time, accurately, and with reliable restartability.

**Throughput** is the amount of work completed per unit of time. However, "work" must be defined first. A job can simultaneously report:

- `readCount/s`: items returned by the reader to the step per second; not necessarily processed successfully or durably written.
- `processCount/s`: items passing through the processor; may include multiple attempts under retries.
- `writeCount/s`: items Spring Batch records as handled by the writer; not necessarily equal to new physical rows in the DB.
- `businessItems/s`: **unique, valid** business units completed according to rules (for example, each order cleanly imported into the target table).
- `bytes/s` or `transactions/s`: supplementary metrics when items vary in size or one item triggers multiple SQL/API calls.

To evaluate SLA feasibility, use **sustained, end-to-end useful business throughput**:

~~~text
R_effective = completed valid and unique business units
              -----------------------------------------
                        actual elapsed time (seconds)
~~~

The denominator can use **total job duration** or **processing-stage duration only**; these answer different questions and must be labeled clearly. Never replace elapsed wall-clock time with cumulative CPU time or the sum of worker durations because workers run concurrently.

For example, two workers run concurrently for 60 seconds, each validly writing 12,000 orders. Stage throughput is `24,000 / 60 = 400 orders/s`, **not** `24,000 / 120 = 200 orders/s`. Yet if the job also spends 20 seconds on preparation and 10 seconds on reconciliation, **end-to-end** throughput is `24,000 / 90 ≈ 267 orders/s`.

### Three Concepts Often Confused

| Term | Question It Answers | Where Mistakes Happen |
| --- | --- | --- |
| **Required throughput** (`R_target`) | How many valid items/second are needed to finish on time? | Failing to subtract preparation, downtime, or validation time |
| **Observed sustainable throughput** (`R_sustainable`) | What speed does the job actually sustain on a representative workload? | Using a few-second initial peak or measuring only on a warm cache |
| **System capacity with headroom** (`R_capacity`) | What safety margin handles variance, retries, and concurrent load? | Multiplying single-thread ideal throughput linearly by worker count |

Thread count or partition count is a **configuration input**; completion rate and resource cost are **measured outputs**. Never call "8 partitions/s" item throughput without defining how much work each partition contains.

## 2. Locking the Work Unit and Input Demand

Suppose a job processes the `orders` table. Clearly define **what counts as one item**:

- One `orders` row, an entire order spanning multiple line items, or a file batch?
- How many records are legitimately filtered? Does filtering count as "business completion" or only written records?
- Does one input generate multiple outputs, or do multiple inputs merge into one output?
- Is the target data a fixed snapshot at a business date, or continuously growing while the job runs?
- Is input volume skewed across tenants, payload types, or peak seasons?

For instance, consider 20 million source rows where 2 million are duplicates skipped per business rules. If the SLA requires **scanning and classifying the full source** within the window, read volume is still 20 million, even though output holds only 18 million unique orders. Quantify both **work done** (reads/processing) and **business completion** (valid output), rather than using one ratio to represent every stage.

Collect metrics per workload dimension:

| Information | Example | Why Needed |
| --- | --- | --- |
| Volume `N` | 18 million orders/day | Numerator of the target rate |
| Growth rate | +15%/quarter | Future demand and headroom |
| Item size | p50 2 KB, p99 120 KB | CPU, network, memory, batch sizing |
| Cost distribution | 5% of items require extra queries | Estimating partition skew |
| Error/retry rate | Average 10% repeated operations | Raw capacity need exceeds useful throughput |
| Background load from other apps | 40% of DB pool used at peak | Remaining capacity available to batch |
| SLA | Complete before 05:00 | End-to-end time constraint |
| Reliability target | 99% of jobs must meet SLA | Must inspect p99 percentile, not just average |

When items vary widely in cost, add **weighted work units**. For example, a standard record requires one write while a complex record requires five writes; in that case, track SQL operations/s, CPU-seconds, and bytes/s alongside records/s.

## 3. Converting the SLA into a Useful Processing Time Budget

Foundational formula:

~~~text
T_available = T_SLA_window - T_prepare - T_finalize - T_reserve - T_other

R_target = N_required / T_available
~~~

Where:

- `T_SLA_window`: elapsed window from when data becomes processable to the deadline.
- `T_prepare`: snapshot determination, input validation, staging, job startup.
- `T_finalize`: aggregation/merging, data verification, publishing results.
- `T_reserve`: buffer for variance, retries, and brief incidents; this is a **time budget**, not an item count.
- `T_other`: known lock, resource, or dependency waits not already covered above.

All components must be measured or estimated under the same load conditions. If preparation and processing truly overlap, map the critical path rather than subtracting twice; this example assumes they are **sequential**.

### Running Example: 18 Million Orders in 3 Hours

The job may start at 02:00 and must finish before 05:00:

| Budget Item | Minutes |
| --- | ---: |
| SLA window from 02:00 to 05:00 | 180 |
| Prepare snapshot, validate source | −20 |
| Reconcile and publish results | −10 |
| Reserve for incidents/load variance | −30 |
| **Remaining time for data processing** | **120** |

Therefore:

~~~text
N_required   = 18,000,000 valid orders
T_available  = 120 minutes × 60 = 7,200 seconds

R_target     = 18,000,000 / 7,200
             = 2,500 valid orders/second
~~~

**2,500/s** is the useful throughput the processing phase must **sustain across the allocated 2 hours**, not a brief peak. If throughput fluctuates, briefly hitting 4,000/s does not offset long stretches running below 1,500/s unless the cumulative average truly meets the target.

For a multi-stage sequential job, allocate per-stage budgets:

~~~text
02:00 ─ 02:20   prepare snapshot
02:20 ─ 04:20   read, process, write data
04:20 ─ 04:30   verify & publish
04:30 ─ 05:00   reserve buffer
~~~

If processing throughput reaches only 2,000/s, 18 million orders take `18,000,000 / 2,000 = 9,000 seconds = 150 minutes`: the phase exceeds its 120-minute budget by 30 minutes and consumes the entire reserve buffer.

### Percentile-Based SLAs Instead of One "Clean" Run

If 99% of runs must finish on time, measure the **duration distribution across multiple runs** under representative load. `p99(job_duration)` must fit the limit; a low `average(job_duration)` is not enough.

Individual `p95(step_duration)` values cannot be arbitrarily summed or multiplied to produce `p95(job_duration)`, because step distributions and correlations differ. Measure end-to-end or build a probabilistic model grounded in real data.

## 4. From Useful Throughput to Required Raw Capacity

In practice, part of the work repeats due to retries, rollbacks, message redeliveries, network errors, or conflicts. For planning, define a **raw work amplification factor**:

~~~text
W = actual processing attempts / valid completed business items

R_raw_required = R_target × W
~~~

If on average each completed item requires **1.10 attempts** (`W = 1.10`), the stage above needs:

~~~text
R_raw_required = 2,500 × 1.10 = 2,750 equivalent processing ops/second
~~~

`W` is an empirically measured model, not a Spring Batch constant. If each independent attempt fails with probability `p` and retries until success, expected attempts are `1/(1-p)`; however, independence rarely holds when the DB is congested or an API returns 429s. As load climbs, retries can surge and trigger a **retry storm**.

Also avoid applying one factor across every operation type: reads may repeat, processors may be invoked multiple times, and writers may re-execute after rollbacks; use per-stage metrics when available.

### Headroom Is Distinct from Retries

Beyond rework, operations usually require **capacity headroom** to absorb data or resource fluctuations. For example, targeting 20% more raw capacity than calculated demand:

~~~text
R_raw_planned = R_target × W × 1.20
              = 2,500 × 1.10 × 1.20
              = 3,300 equivalent processing ops/second
~~~

This defines **20% more capacity above demand**, which is not the only formula for a "20% utilization reserve." If policy caps utilization at 80% of capacity, calculate `R_capacity ≥ R_raw_required / 0.80 = 3,437.5/s`. Agree on the convention upfront so two different numbers are not both called a "20% buffer."

In the example, the **30-minute** buffer in Section 3 is a time reserve; `1.20` here is an **instantaneous capacity** reserve. You can use both conservatively, but document them clearly because if metrics were already measured under worst-case load with margin, you risk unintentionally double-counting reserves.

## 5. Final Capacity Is Bounded by the Bottleneck

A worker consumes more than CPU. Each item may pass through a reader, processor, DB writer, object storage, network, and external APIs.

~~~mermaid
flowchart LR
    S["Data source / Reader"] --> P["Processor: CPU + API"]
    P --> W["Writer: DB / Object storage"]
    W --> V["Verify / Merge"]
    S -.-> C["DB connections + I/O"]
    P -.-> A["Rate limit / network"]
    W -.-> C
    V -.-> D["SLA deadline"]
~~~

For a stable pipeline without unbounded backlog growth, maximum throughput is bounded by the narrowest stage:

~~~text
R_pipeline ≤ min(R_reader, R_processor, R_writer, R_external)
~~~

This is a **simplified upper bound**: you cannot take peak speeds of individual stages measured at separate times and assume they hold simultaneously. Multi-stage pipelines also spend time filling/draining and require buffering and backpressure.

### Example: Why Four Workers Are Still Not Enough

Suppose one isolated worker handles `900 ops/s` in a small benchmark. Under ideal linear scaling:

~~~text
ideal minimum workers = ceil(3,300 / 900) = 4
4 workers × 900 = 3,600 ops/s (assuming zero contention)
~~~

However, load testing reveals the DB only sustains **2,800 equivalent write ops/second** over extended runs. Adding workers cannot push end-to-end capacity past the DB ceiling:

~~~text
R_raw_max       ≈ min(4 × 900, 2,800) = 2,800/s
R_effective_max ≈ 2,800 / 1.10 ≈ 2,545 valid items/s
~~~

`2,545/s` barely clears the `2,500/s` target and **misses the 3,300/s buffered capacity goal**. Factoring in real-world speed variance, locks, and restart time, this design risks breaching the SLA. The right fix may be SQL/index tuning, batch writers, more DB I/O, fewer writes per item, widening the window, or changing data partitioning; simply adding threads will not solve it.

### Common Bottlenecks

| Bottleneck | Symptoms | Investigation Direction |
| --- | --- | --- |
| Reader/SQL | Full table scans, DB reading far more than expected, cursor waiting on I/O | Index matching predicates, paging/keyset pagination, snapshots, source partitioning |
| Processor CPU | CPU near saturation, workers rarely wait on I/O | Reduce allocations, optimize algorithms, split across independent partitions |
| Writer DB | Slow commits, lock waits/deadlocks, saturated write IOPS | Batch writes, unique keys, upsert design, reduce contention |
| Connection pool | Workers waiting for connections, timeouts when adding threads | Size pool against actual transactions; reduce concurrency |
| External API | 429s/throttling, rising p95 latency | Global rate limiter, backoff, caching, or fewer calls |
| Network/serialization | Remote workers busy transferring data | Shrink payloads, batch chunks, move compute closer to data |
| JobRepository | Excessive metadata updates or partition counts | Balance chunk/partition sizes, monitor the repository |
| Skewed split | One worker drags on while others sit idle | Split by actual volume/cost rather than uniform ID ranges |

## 6. Estimating Resources from Required Throughput

### 6.1. CPU: Calculating by CPU Time per Item

If the processor needs an average of `c` CPU-seconds per business item and must handle `R` items/s, ideal demand is:

~~~text
CPU_cores_busy ≈ R × c

CPU_cores_provisioned ≥ (R × c) / target_CPU_utilization
~~~

Suppose an isolated test shows each item consumes 4 ms of CPU on average and you need 2,500 items/s:

~~~text
CPU busy demand = 2,500 × 0.004 = 10 CPU cores
If target CPU utilization = 70%:
cores to provision ≈ 10 / 0.70 ≈ 14.3 cores
~~~

This covers only **processor CPU** demand; reader/writer costs, GC, heavy-item skew, container CPU quotas, and contention may demand more resources. Never equate "16 allocated vCPUs" with "16 CPUs continuously available at 100%."

### 6.2. API Latency and In-Flight Requests

For systems with in-flight I/O requests, Little's Law in steady state gives sizing intuition:

~~~text
L ≈ λ × W

L : average number of requests currently in the system
λ : completed requests per second
W : average time a request spends in the system (seconds)
~~~

For example, needing `400 API requests/s` with `0.20 s` average response time:

~~~text
L ≈ 400 × 0.20 = 80 concurrent requests
~~~

If only 40 connections/in-flight slots are usable in practice, maximum throughput at that same average latency is only roughly `40 / 0.20 = 200 requests/s`, excluding queues and backoff. Adding `@Async` tasks without adding capacity or lowering latency just pushes more work into queues.

If the provider enforces a **250 RPS** limit, a 400 RPS target is unachievable even with 1,000 local threads. You must reduce call frequency, use batch APIs, or reschedule processing.

### 6.3. Connection Pools and Transactions

A partition with a cursor reader may hold a connection open long-term; writers may use separate transaction connections; `JobRepository` uses its own connections/transactions. Thus there is no fixed rule like "`poolSize = workerCount`."

Measure **peak connections**, connection wait times, DB `max_connections`, and usage by other services. Executor limits, JDBC pool sizing, and DB capacity must be designed together. An 8-worker partitioned job may run fine on 8 CPU cores yet time out if only 4 DB connections remain available.

### 6.4. Chunk Size and Commit Cost

For chunk-oriented processing, a simple model is:

~~~text
R_chunk_worker ≈ C / (C × t_item + t_commit + t_fixed_chunk)

C              : items per chunk
t_item         : average time per item
t_commit       : commit cost
t_fixed_chunk  : other fixed overhead per chunk
~~~

If `t_item = 5 ms` and total fixed cost per chunk is `40 ms`:

| Chunk Size | Modeled Duration | Approx. Worker Throughput |
| --- | ---: | ---: |
| 20 | `20 × 5 + 40 = 140 ms` | `20 / 0.140 ≈ 143 items/s` |
| 200 | `200 × 5 + 40 = 1,040 ms` | `200 / 1.040 ≈ 192 items/s` |

Increasing chunk size lowers per-item commit overhead in this model. However, overly large chunks prolong transactions, consume more heap, raise rollback/retry cost on failure, and worsen lock contention. Measure throughput, heap, commit latency, and rollbacks on real workloads rather than picking the largest chunk size from a formula alone.

## 7. Bounded Parallelism: Sequential Steps and Partition Skew

For work with a sequential fraction `s`, Amdahl's Law gives the speedup upper bound across `p` workers:

~~~text
Speedup(p) ≤ 1 / (s + (1 - s) / p)
~~~

If 10% of the phase cannot be parallelized and you run 8 workers:

~~~text
Speedup(8) ≤ 1 / (0.10 + 0.90 / 8) ≈ 4.71x
~~~

In Spring Batch, the sequential portion can be snapshot preparation, a single reader, result merging, or report generation. Increasing partitions to 16 will not eliminate that cost.

Even when all work *can* be split, partitioning still faces **skew**:

~~~text
T_partition_phase ≥ max(T_partition_1, T_partition_2, ..., T_partition_n)
~~~

For example, four partitions take `100 s, 100 s, 110 s, 420 s`. The phase completes only when the heaviest partition finishes—at least 420 seconds—leaving three workers idle most of the time. Splitting by equal ID ranges rarely guarantees equal record counts, payload sizes, or API costs.

Re-splitting by quantiles or weighted groups helps. Still, if all transactions for one account must stay on the same worker to preserve order, you cannot arbitrarily split that group solely to balance CPU.

### Parallel Steps: Time on the Critical Branch

With two independent flows A and B launched via `split` before a downstream step C:

~~~text
T_parallel_job ≈ T_prepare + max(T_A, T_B) + T_C + overhead
~~~

Speeding up B from 6 minutes to 3 minutes will not shorten the job if A still takes 18 minutes. When measuring, always record the duration of the **slowest flow**, since it governs the join point.

## 8. Java: Target Calculator and Initial Capacity Check

The Java 17 program below turns planning inputs into numbers for sanity-checking **before** benchmarking. It has no direct Spring Batch dependencies and can run standalone as a console program:

~~~java
import java.time.Duration;
import java.util.Locale;

public final class BatchThroughputEstimate {

    public static void main(String[] args) {
        long eligibleItems = 18_000_000L;

        Duration slaWindow = Duration.ofMinutes(180);
        Duration prepare = Duration.ofMinutes(20);
        Duration finalizeStage = Duration.ofMinutes(10);
        Duration reserve = Duration.ofMinutes(30);

        Duration available = slaWindow
                .minus(prepare)
                .minus(finalizeStage)
                .minus(reserve);

        if (eligibleItems <= 0 || available.isZero() || available.isNegative()) {
            throw new IllegalArgumentException("Invalid items/time budget");
        }

        double seconds = available.toMillis() / 1000.0;
        double effectiveItemsPerSecond = eligibleItems / seconds;

        // Both factors must be calibrated against benchmark data.
        double workAmplification = 1.10; // retry/rework
        double capacityMargin = 1.20;    // added 20% raw capacity
        double rawRequired = effectiveItemsPerSecond * workAmplification;
        double plannedRawCapacity = rawRequired * capacityMargin;

        // Hypothetical measurements from a benchmark:
        double oneWorkerRawRate = 900.0;
        double observedDbRawCeiling = 2_800.0;

        long idealWorkers = (long) Math.ceil(
                plannedRawCapacity / oneWorkerRawRate);
        double idealAggregateRawRate = idealWorkers * oneWorkerRawRate;
        double cappedRawRate = Math.min(
                idealAggregateRawRate, observedDbRawCeiling);
        double estimatedNetRate = cappedRawRate / workAmplification;

        System.out.printf(Locale.US,
                "Available: %.0f seconds%n", seconds);
        System.out.printf(Locale.US,
                "Target effective: %.0f business items/s%n",
                effectiveItemsPerSecond);
        System.out.printf(Locale.US,
                "Raw required: %.0f work units/s%n", rawRequired);
        System.out.printf(Locale.US,
                "Planned raw capacity: %.0f work units/s%n",
                plannedRawCapacity);
        System.out.printf(Locale.US,
                "Ideal workers without contention: %d%n", idealWorkers);
        System.out.printf(Locale.US,
                "Effective after measured DB cap: %.0f items/s%n",
                estimatedNetRate);
        System.out.println(
                cappedRawRate >= plannedRawCapacity
                        ? "Capacity margin: PASS (estimated)"
                        : "Capacity margin: FAIL; remove bottleneck");
    }
}
~~~

Expected output (rounded):

~~~text
Available: 7200 seconds
Target effective: 2500 business items/s
Raw required: 2750 work units/s
Planned raw capacity: 3300 work units/s
Ideal workers without contention: 4
Effective after measured DB cap: 2545 items/s
Capacity margin: FAIL; remove bottleneck
~~~

Each number in this example is meaningful only when item counting, retry factor, and the DB cap are measured on the **same kind of work**. If processor and writer throughput use different units, convert them to common operations/records before applying `min`.

## 9. Measuring Baseline and Sustained Throughput in Spring Batch

A useful benchmark starts with **one worker whose correctness has been verified**, then steps up parallelism gradually. Avoid taking a baseline from 100 cached records and scaling it up to 18 million records.

### 9.1. Collecting Accurate Metadata

Spring Batch records step metrics like `READ_COUNT`, `WRITE_COUNT`, `COMMIT_COUNT`, and `ROLLBACK_COUNT` in `BATCH_STEP_EXECUTION` of the JDBC `JobRepository`. For PostgreSQL and partition names matching `workerStep:partition0`, you can query one `JobExecution`:

~~~sql
SELECT
    STEP_NAME,
    STATUS,
    READ_COUNT,
    FILTER_COUNT,
    WRITE_COUNT,
    COMMIT_COUNT,
    ROLLBACK_COUNT,
    EXTRACT(EPOCH FROM (END_TIME - START_TIME)) AS elapsed_seconds
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
  AND STEP_NAME LIKE 'workerStep:%'
ORDER BY STEP_NAME;
~~~

The `:jobExecutionId` parameter is bound by a client supporting named parameters (or replaced with your SQL tool's placeholder). Use your application's **actual worker step name**. Avoid summing the manager step together with workers to prevent double-counting.

Notes:

- `readCount` does not automatically equal unique completed business keys.
- `writeCount` is a writer-process metric; it does not prove the DB gained that many new rows or that external side effects occurred exactly once.
- `commitCount` and `rollbackCount` expose transaction/fault-tolerance overhead; they do not replace valid item counts.
- `StepExecution` windows of concurrent partitions overlap. **Never sum** `elapsed_seconds` across all partitions as total job duration.
- Restarting the same `JobInstance` creates multiple `JobExecution` records; decide whether you are measuring one attempt or total time to complete a business window.

To measure `R_effective`, count successfully committed/reconciled output business keys and divide by **wall-clock time** from the required start to SLA-compliant completion. When outputs use upserts/deduplication, count distinct valid keys rather than total writer invocations.

### 9.2. A Minimum Operational Metric Set

| Metric | Purpose |
| --- | --- |
| `job_duration_seconds`, p50/p95/p99 | Prove SLA window compliance |
| `business_items_completed_total` | Numerator of useful throughput; avoid double-counting retries |
| `items_read_total` / `items_written_total` | Analyze per-stage throughput |
| `step_commit_count` / `step_rollback_count` | Transaction cost and failure rate |
| `partition_duration_seconds`, `partition_item_count` | Detect skew and critical path |
| `executor_active_threads` / `executor_queue_size` | Measure actual concurrency, queuing, and starvation |
| `jdbc_connections_active` / `pending` | Detect pool exhaustion and DB waiting |
| `db_lock_wait`, `slow_queries`, `IOPS` | Pinpoint DB bottlenecks |
| `api_requests_per_second` / `429` / p95 latency | Rate limits and retry storms |
| `retries_total` / `skips_total` / `business_duplicates` | Reconcile raw work against business outcomes |

The metric names listed above are **recommended dashboard names**, not guaranteed built-in Spring Batch/Micrometer names. Combine built-in framework metrics with custom metrics and DB observability while keeping label cardinality bounded (for example, never put unique `orderId` values on metric labels).

### 9.3. Comparable Test Protocol

1. Fix the dataset or snapshot, record count, payload mix, and tenant count. Include heavy items, sparse IDs, skewed partitions, and failing chunks.
2. Measure **1 worker** across at least several runs to establish sustained speed and variance.
3. Repeat with **2, 4, and 8 workers**, keeping total data constant and verifying equivalent output.
4. Measure preparation, processing, and reconciliation stages—never report processor duration alone.
5. Run long enough for caches/GC, connection pools, checkpoints, DB WAL/IO, and background load effects to surface; record steady-state behavior.
6. Test under production-like concurrent load (other APIs/DBs), not solely in an empty environment.
7. Deliberately induce rollbacks/retries and restart a partition after several chunks; verify recovery time, idempotency, and rework ratio.
8. Watch **end-to-end job** throughput; stop raising concurrency once the curve flattens or errors/resources degrade.

If throughput climbs from 900 to 1,700 to 2,600, yet 8 workers reach only 2,750/s, find the resource limit instead of extrapolating from 900. A 4-worker measurement is only safe to extrapolate if the DB, CPU, and infrastructure can handle the combined workload.

## 10. Calculating Throughput When the Source Generates Data Continuously

Not every job processes a fixed snapshot. With a backlog and a continuous inflow, merely matching "the incoming data rate" is **not enough to clear the backlog**.

Let:

- `B`: initial backlog items at period start.
- `λ`: arrival rate of new items (items/s).
- `μ`: sustained completion rate of valid items (items/s).

If `μ > λ` and the system is stable, catch-up time is approximately:

~~~text
T_catchup ≈ B / (μ - λ)
~~~

For example, 3 million backlogged items, source adding 100 items/s, job steadily completing 600 items/s:

~~~text
T_catchup ≈ 3,000,000 / (600 - 100)
          = 6,000 seconds = 100 minutes
~~~

If `μ ≤ λ`, the backlog cannot drain sustainably. Without a consistent snapshot or when inputs grow during scanning, define watermarks and a late-arrival strategy; never treat a single run's `readCount` as the entire demand.

## 11. Selecting a Spring Batch Architecture from Measured Demand

| Observed Signal | Option Worth Evaluating | Prerequisites Before Applying |
| --- | --- | --- |
| CPU-heavy processor, reader/writer already fast enough | Parallelize processor using the model supported by your Batch version | No shared mutable state; understand transaction boundaries |
| Multiple independent flows, each handling a separate source | **Parallel steps** via `split` | Downstream merge waits for required flows; no hidden dependencies |
| Large input splittable by ID/tenant/file | Local **partitioning** | Complete, disjoint partitions; `@StepScope` reader, stable restarts |
| Single node lacks CPU/RAM/network, data is splittable | **Remote partitioning** | Durable metadata and worker protocol, retry/idempotency, remote observability |
| Central reader is fast enough, processor/writer are resource-heavy | **Remote chunking** | Reliable messaging, backpressure, deduplicated side effects, avoid shifting bottleneck to broker |
| DB writer already saturates at just 2 workers | Optimize writes, indexes, transactions, physical partitions, or DB capacity | Do not add workers via a linear formula |
| External API has low RPS cap | Caching, batch APIs, rate limiter, rescheduling | Respect API limits and avoid retry storms |

Job-level concurrency also counts toward the shared budget: two concurrent `JobExecution` instances, each running 8 partitions, can spin up 16 workers competing for connections and CPU. Schedulers need overlap policies, queuing, or resource quotas so combined demand never exceeds infrastructure capacity.

Choose an architecture based on **bottleneck ceilings and data independence**, not simply because the framework can spawn more threads.

## 12. Sensitivity Analysis: When Initial Forecasts Shift

Returning to the 18-million-order, 7,200-second problem: what happens if volume grows or time shrinks?

| Scenario | Items to Complete | Useful `R_target` | `R_raw_planned` with `W=1.10` and `1.20` margin |
| --- | ---: | ---: | ---: |
| Baseline | 18,000,000 | 2,500/s | 3,300/s |
| +25% item volume | 22,500,000 | 3,125/s | 4,125/s |
| Processing time cut to 90 min | 18,000,000 | ≈3,333/s | ≈4,400/s |
| +25% load and only 90 min left | 22,500,000 | ≈4,167/s | 5,500/s |

Table values are rounded for capacity planning. Do not present them as achieved benchmarks. For skewed item sizes, also update corresponding CPU/DB/API costs; 25% more records does not automatically mean only 25% more runtime.

To assess risk, prepare at least three scenarios:

- **Normal:** typical weekday workload, low retries, steady resources.
- **Busy:** peak seasonal data, DB/API contention, several heavy partitions.
- **Recovery:** a worker/partition fails and must restart, yet the job must still finish or follow a clear catch-up procedure.

Deploy a target concurrency level to production only when projected load and recovery scenarios meet acceptable SLA and cost goals.

## 13. Target Throughput Acceptance Checklist

An estimate is well-supported only with the following evidence:

1. **Business item defined:** rules for counting valid items, duplicates, filters, skips, and per-stage units.
2. **SLA has an explicit window:** start/end times, timezone, staging/verification time, catch-up constraints, and reserve buffer.
3. **Target formula documented:** `N / T_available` along with agreed retry/rework and headroom factors.
4. **Baseline measured:** at least one complete worker configuration, representative data, and end-to-end metrics.
5. **Bottlenecks identified:** CPU, DB, indexes, connections, APIs, network, metadata; with a practical throughput ceiling.
6. **Correctness verified:** complete/disjoint partitions, independent processing, retry-safe and restart-safe writers.
7. **Scaling curve measured:** multiple concurrency levels, sustained throughput, p95/p99 durations, queue/lock behavior, and marginal gains.
8. **Fallback options prepared:** bottleneck optimization, cutting per-item work, changing architecture, scaling resources, widening the window, or splitting schedules.
9. **Operational readiness covered:** alerts for SLA risk, backlog, stalled partitions, retry storms, DB saturation, and recovery tooling.

### Self-Check Exercise

A job has 9 million valid items to process inside a 2-hour window. Pre-processing staging takes 15 minutes, post-processing verification takes 5 minutes, and 10 minutes are reserved as buffer. Benchmarks show each worker reaches 600 ops/s alone, average retry/rework amplification is `W = 1.08`, and capacity should exceed raw demand by 15%.

**Question:** Calculate available processing time, target throughput, buffered raw throughput, and minimum workers *under a linear model*. If the DB has a ceiling of 1,200 ops/s, is a three-worker configuration sufficient?

**Solution hints:**

~~~text
T_available = (120 - 15 - 5 - 10) × 60 = 5,400 seconds

R_target = 9,000,000 / 5,400 ≈ 1,666.67 items/s

R_raw_required = 1,666.67 × 1.08 ≈ 1,800 ops/s

R_raw_planned = 1,800 × 1.15 = 2,070 ops/s

Linear minimum workers = ceil(2,070 / 600) = 4

DB cap = 1,200 ops/s
⇒ R_effective_max ≈ 1,200 / 1.08 ≈ 1,111 items/s
~~~

Even four workers will not suffice if the actual DB ceiling is 1,200 ops/s. You must scale DB capacity, reduce writes/queries per item, optimize staging/SQL, or widen the window. This is precisely why throughput estimation must be **checked against bottlenecks** before locking in `gridSize`.

## References

- [Spring Batch Reference – Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): multi-threaded steps, parallel steps, partitioning, and remote processing.
- [Spring Batch 5.2 Reference – Scaling](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): configuration reference for Batch 5.x versions.
- [Spring Batch Reference – Monitoring and Metrics](https://docs.spring.io/spring-batch/reference/monitoring-and-metrics.html): Batch metrics and Micrometer integration for observing jobs and steps.
- [Spring Batch Reference – JobRepository](https://docs.spring.io/spring-batch/reference/job/configuring-repository.html): metadata, step state, and restarts.
- [Spring Batch Reference – Item Readers and Writers](https://docs.spring.io/spring-batch/reference/readers-and-writers/index.html): role of readers and writers in end-to-end throughput.

## Key Takeaways

**Target throughput estimation starts with business requirements: valid items that must finish within useful processing time, followed by retry factors, headroom, and resource constraints.** Worker count is only one piece of the model; actual speed is bounded by bottlenecks, critical-path durations, partition skew, transactions, and side effects. Measure sustained end-to-end job capacity alongside retry/restart correctness before deciding how to scale Spring Batch.
