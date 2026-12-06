# Specifying Latency, Completion Deadlines, and Resource Budgets

In a **DATA_PROCESSING** pipeline, normalizing, filtering, transforming, grouping, joining, and aggregating data satisfies operational requirements only when results are **correct**, **available early enough**, and **produced within allowed resource limits**. A stream that computes accurately yet updates reports 15 minutes late, or a batch job that finishes on time by exhausting host memory, both violate the processing contract.

This topic belongs to the **Processing Contracts** chapter: turning vague requests like “process fast without overloading” into measurable clauses with start/end points, acceptance thresholds, breach handling, and verification tests. These rules apply to Java programs using Collections and the Stream API, scheduled batches, streaming jobs, and distributed pipelines.

## 1. Distinguishing Three Types of Commitments

| Clause | Question to answer | How to express | Typical violation scenario |
|---|---|---|---|
| **Latency** | How long must a record or request wait from receipt until its result is usable? | p95 ≤ 2 seconds; p99 ≤ 5 seconds per 1-hour window | Records piling up in queues or waiting on sink writes |
| **Completion deadline** | By what wall-clock time must a job or run finish? | 02:00 batch must finish before 02:10, `Asia/Ho_Chi_Minh` timezone | Batch still running past 02:10 even if average throughput looks fine |
| **Resource budget** | How much CPU, RAM, disk, connections, and concurrency may the pipeline consume? | Max 4 vCPU, 4 GiB RAM, and 16 sink connections per instance | Increasing parallelism exceeds RAM or connection limits |

Related quantities that **do not substitute for one another**:

- **Throughput** is records processed per unit time, e.g., 2,000 records/sec. High throughput does not guarantee low per-record latency.
- **Queueing delay** is time spent waiting to be processed; **processing time** is actual execution duration; **sink/commit delay** is time until output is persisted and readable. End-to-end latency contracts typically cover all three.
- **Lag/backlog** reflects volume or age of input awaiting processing. Lag is an early warning indicator for upcoming latency breaches.
- **Timeout** bounds waiting on a single operation. **Deadline** is the hard cutoff by which *the entire job* must complete; chained timeouts must never push total time past the overall deadline.
- **Freshness** measures how current the data visible to consumers is. For windowed aggregations, provisional availability and final locked availability can differ.

For event streams, separate **processing latency** (receipt to output update) from **event-time latency** (actual occurrence timestamp to output). If a device goes offline and sends an event 10 minutes late, processing it in 300 ms still does not make the data “fresh” relative to event time.

## 2. Defining Measurement Boundaries Before Picking Thresholds

A testable contract explicitly names the **measured subject**, **start point**, **end point**, **units**, **measurement window**, and **failure accounting**.

| Execution style | Suggested start point | Suggested end point | Commonly overlooked |
|---|---|---|---|
| Scheduled batch | Time scheduler triggers the batch | Results committed and queryable by consumers | Resource wait, input reads, output writes, retries |
| Micro-batch / inbound batch | Time the batch is accepted | Entire batch committed or marked failed | Partial record success before batch completion |
| Per-event streaming | Valid event accepted at ingress | Corresponding update committed/visible at sink | Queue wait, internal batching, state update, sink flush |
| Windowed streaming | Window eligible to close per event-time/watermark policy | Final window result written completely | Allowed lateness and watermark wait time |
| Distributed pipeline | Request received at system boundary | All required stages confirm result | Network hops, shuffles, retries, skewed partitions |

Example for an order pipeline:

```text
Event source
    |
    v
[Ingest/ack] -> [Queue] -> [Normalize/filter] -> [Join reference data]
                                                      |
                                                      v
                                    [Group/update aggregation state]
                                                      |
                                                      v
                                            [Write & commit output]
                                                      |
                                                      v
                                               [Queryable]
```

If the contract specifies “latency from receipt until queryable”, the clock starts at **ingest/ack** and stops at **commit/queryable**. Timing only `map` or `collect` in Java omits queueing, I/O, and external dependencies.

**Timing rules:**

1. Within a **single process**, measure elapsed durations using a monotonic clock like `System.nanoTime()`; never rely on `System.currentTimeMillis()` for elapsed time if system clocks can adjust.
2. Across **multiple machines**, propagate correlation/trace IDs and synchronized timestamps; monitor clock skew. Never subtract `System.nanoTime()` values from two different processes or hosts.
3. Record metrics for the **entire in-scope population**. Measuring only succeeded records hides dropped, timed-out, or missing results; measure success rate, missing outputs, and deadline misses separately.
4. Define percentile calculation and measurement periods (e.g., nearest-rank over all valid received events per 1-hour window with at least 10,000 samples). `p95 <= 2 seconds` only means at least ~95% of samples meet the threshold—it does **not** guarantee every sample is ≤ 2 seconds.

## 3. Writing Clauses into a Verifiable Contract

Suppose an order aggregation service receives **2,000 events/sec** on average, bursting to **5,000 events/sec for 30 seconds**. Outputs are revenue totals by group after normalization, filtering, catalog join, aggregation, and writing to a queryable store.

An illustrative contract specification:

```yaml
contract: order-summary-v1
mode: streaming
input_scope: accepted_valid_order_events
output: committed_queryable_aggregates
measurement:
  start: ingress_accepted
  end: aggregate_committed
  period: rolling_1h
  latency_percentile_method: nearest_rank
  min_samples: 10000
latency_slo:
  p95_ms: 2000
  p99_ms: 5000
  missing_or_failed_result: count_as_failure_separately
load_envelope:
  sustained_events_per_second: 2000
  burst_events_per_second: 5000
  max_burst_seconds: 30
resource_limit_per_instance:
  cpu_vcpu: 4
  resident_memory_mib: 4096
  max_in_flight_tasks: 8
  max_queued_events: 10000
  max_spill_disk_gib: 20
  max_sink_connections: 16
overload_policy:
  action: backpressure_or_explicit_rejection
  retries: bounded_and_idempotent
```

This is a **reference structure for aligning requirements**, not default syntax for Java's Stream API or any specific platform. The numbers are **design assumptions to validate with load testing**, not proven capacity.

In production contracts, add SLO owners, metric storage, effective dates, downtime policies, error budgets, valid vs. rejected distinctions, and total allocated instances. Per-instance CPU/RAM caps must pair with instance count caps if **total cost** is constrained.

### Batch-Specific Contract

Example daily reconciliation batch up to 2 million rows, running at **02:00 Asia/Ho_Chi_Minh**:

| Property | Illustrative specification |
|---|---|
| Trigger | 02:00 daily on configured schedule |
| Deadline | 02:10 same day, covering scheduling delay, reads, processing, writes, and commit |
| Success condition | All data in the input snapshot checked and results committed atomically or per defined consistency mechanism |
| Job resource limits | Max 4 vCPU, 4 GiB resident memory, 20 GiB spill/checkpoint disk |
| Deadline missed | Mark run failed/late, alert, retain prior published output per policy; retry only if time remains and idempotency holds |

A batch that “finished reading 2 million rows” is not “complete” before the result table commits. If partial publication is permitted, specify consistency semantics and how readers identify missing portions.

## 4. Allocating Time Budgets Across Stages

Suppose the operational target is roughly **2,000 ms** end-to-end latency. An initial budget helps pinpoint bottlenecks:

| Stage | Reference budget |
|---|---:|
| Ingress and queue wait | 250 ms |
| Normalize, filter, transform | 200 ms |
| Reference data join | 400 ms |
| Group and update state | 350 ms |
| Write, commit, acknowledge output | 600 ms |
| Variance buffer | 200 ms |
| **Total** | **2,000 ms** |

This table is a **technical target allocation**; adding individual stage p95s does not prove end-to-end p95 ≤ 2,000 ms, because percentiles of a sum do not generally equal the sum of percentiles. Measure true end-to-end latency while using stage timings to diagnose root causes.

When a stage calls external services, bind its timeout to **remaining budget**. Out of a 2,000 ms deadline, after spending 1,550 ms only 450 ms remain for everything left (including final writes). Starting a retry that could take up to 1 second simply because an HTTP client defaults to 1 second violates the budget.

In distributed pipelines, budgets must include network hops, serialization/deserialization, shuffles, barriers, checkpoints, and partition skew. Stage completion time is typically governed by the slowest worker, not the worker average.

## 5. Tying Resource Limits to Algorithms and Real Workload

In Java Collections and the Stream API, `filter`, `map`, `groupingBy`, and `joining` carry distinct resource profiles:

| Approach | Resource characteristics | Common risks |
|---|---|---|
| Sequential `filter` / `map` | Linear pass per element; still consider input/output collections | `toList()` materializes full results in RAM |
| `groupingBy` / `toMap` | Memory scales with distinct keys and accumulated state | High cardinality exhausts heap |
| In-memory hash-map join | Requires memory for indexed lookup table | Datasets larger than expected, skewed keys, duplicate keys |
| `parallelStream()` | Uses shared `ForkJoinPool.commonPool()`; benefit depends on work cost and associativity | CPU contention, allocation/GC pressure, interference with other tasks |
| Paged / chunked batch | Bounds records held simultaneously if algorithm supports it | Chunks too big pressure memory; too small add overhead |
| Stateful/windowed streaming | Memory scales with keys, active windows, TTL, late data | State balloons when watermarks stall or cleanup is missing |

Example: with **100,000 keys**, **3 active windows**, and assuming **300 bytes of useful payload state per key–window**, state alone estimates at:

```text
100,000 keys × 3 windows × 300 bytes = 90,000,000 bytes
                                     ≈ 85.8 MiB
```

That is **not** actual RAM usage: add JVM object/hash-table overhead, buffers, GC headroom, serialization, metadata, off-heap memory, and join state. Profile and measure on production-like cardinalities with safety margins.

Useful resource limits specify **hard limits**, **warning thresholds**, and **actions**. For example:

- Warn on resident memory (RSS) at 75% and 90% of the 4 GiB cap; near thresholds, throttle concurrency or spill/chunk safely.
- Cap sink connections at 16; use a bounded connection pool and fixed queue so connections do not scale with event count.
- Allow at most 8 concurrent tasks; verify 8 concurrent runs fit within CPU/RAM budgets.
- Cap queue depth at 10,000 events; when full, trigger backpressure or explicit rejection. Never equate “enqueued successfully” with “processed successfully”.

Adding more threads/workers can sometimes **increase latency** via lock contention, GC pauses, or sink saturation. Optimize algorithms, batch sizes, and downstream capacity using metrics rather than scaling concurrency blindly.

### Example: Estimating Backlog Under Traffic Burst

Suppose inbound traffic spikes to 5,000 events/sec while the pipeline sustains 4,000 events/sec. After 30 seconds:

```text
Backlog growth rate = 5,000 - 4,000 = 1,000 events/sec
New backlog after 30s = 1,000 × 30 = 30,000 events
Time to drain 30,000 events at 4,000/s ≈ 7.5 seconds
```

This simplified math (assuming fixed capacity and ignoring ongoing arrivals during drain) shows the new backlog **exceeds the 10,000-event queue limit**, and queue wait alone breaks the 2-second SLO. The system needs backpressure, elastic headroom within limits, load-contract adjustments, or tracked rejections—increasing timeouts alone will not help.

Little's Law $L = \lambda \times W$ (in steady state, long-term average) also helps estimate in-flight volume: at 2,000 events/sec and **mean latency** 0.3 s, average in-flight items are ~600. Do not plug p95 into $W$ or apply the law while backlogs grow unstably.

## 6. Enforcing Deadlines in Java

The example below shows a **batch aggregation step** respecting a time budget from task submission to result retrieval. It filters invalid records and sums amounts by key using the Stream API:

```java
import java.time.Duration;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.stream.Collectors;

public final class BoundedAggregation {
    record Item(String group, long amount) {}

    static Map<String, Long> aggregate(
            List<Item> items,
            Duration budget)
            throws InterruptedException, ExecutionException, TimeoutException {

        long budgetNs = budget.toNanos();
        if (budgetNs <= 0) {
            throw new IllegalArgumentException("Budget must be positive");
        }

        ExecutorService executor = Executors.newSingleThreadExecutor();
        long startedNs = System.nanoTime(); // Includes queue waiting time.
        Future<Map<String, Long>> task = executor.submit(() ->
                items.stream()
                     .filter(it -> it.group() != null && it.amount() >= 0)
                     .collect(Collectors.groupingBy(
                             Item::group,
                             Collectors.summingLong(Item::amount))));

        try {
            long elapsedNs = System.nanoTime() - startedNs;
            long remainingNs = budgetNs - elapsedNs;
            if (remainingNs <= 0) {
                throw new TimeoutException("Aggregation deadline exceeded");
            }
            return task.get(remainingNs, TimeUnit.NANOSECONDS);
        } catch (TimeoutException ex) {
            task.cancel(true); // Request cancellation when budget expires.
            throw ex;
        } catch (InterruptedException ex) {
            task.cancel(true);
            Thread.currentThread().interrupt();
            throw ex;
        } finally {
            executor.shutdownNow();
        }
    }
}
```

**Limitations of the example:** `Future.cancel(true)` only sends an interrupt signal; non-interruptible computations or blocking I/O may keep running. `shutdownNow()` also does not guarantee immediate thread termination. Production code should break work into cancellable chunks, poll interruption flags, set I/O timeouts explicitly, and bound tasks/queues using a shared configured executor. For huge aggregations, control memory/state explicitly rather than expecting a deadline to cap RAM.

The example clock starts at task submission, **excluding** reading `items` from the source. To enforce an end-to-end batch deadline, capture the deadline at true job trigger and pass remaining time down through read → transform → join → write/commit. Production systems should also emit measured timings to histograms.

Avoid a classic bug: when a job has a 02:10 deadline, a retry starting at 02:09:59 must not receive a fresh default 10-minute timeout. It has roughly 1 second left (minus expected commit time); the system should skip retry, mark late/failure, and route records to controlled reprocessing.

## 7. Streaming: State, Windows, and Backpressure

In streaming, deadlines are typically **continuous per-event or per-window commitments**, without a single “job finished” moment as in batch:

- For **immediate updates**, commit e.g. “p95 from valid event receipt to queryable aggregate ≤ 2 seconds”.
- For **final window results**, specify window size, event time, watermark policy, and allowed lateness. For a 1-minute window accepting 30 seconds of late events, final emission naturally occurs more than 2 seconds after event occurrence; never apply provisional update SLOs to locked final results.
- When a **watermark stalls** because one partition stops advancing, state lingers, memory rises, and window deadlines slip. Define wait limits, idle-partition handling, and overly late record policies in the contract.
- When downstream slows down, use **bounded queues and backpressure** to match intake to capacity. If intake cannot keep up, fail/reject transparently or persist durably per agreement; never silently drop acknowledged records.
- Retry duplicates must be handled via event IDs, idempotent sinks, or bounded deduplication. Retries and checkpoints must jointly respect deadlines, throughput, and state limits.

In distributed pipelines, add **per-partition**, **per-worker**, and **cluster-wide** bounds. One partition carrying 80% of hot keys can breach end-to-end latency while average cluster CPU stays low. Track per-partition p95/p99, queue age, shuffle time, retry counts, checkpoint duration, and GC pauses to catch these issues.

## 8. Instrumentation and Alerting

Minimum recommended metrics:

| Metric | Type | Purpose |
|---|---|---|
| `end_to_end_latency_seconds` | Histogram | Compute p50/p95/p99 per window and data class |
| `queue_wait_seconds`, `processing_seconds`, `sink_commit_seconds` | Histogram | Pinpoint where latency grows |
| `records_accepted_total`, `records_committed_total`, `records_failed_total` | Counter | Reconcile inputs vs. outputs; expose failures |
| `deadline_miss_total`, `timeout_total` | Counter | Track SLA breaches and retry effectiveness |
| `queue_depth`, `oldest_event_age_seconds`, `consumer_lag` | Gauge | Warn early on congestion and stale data |
| `process_cpu_usage`, `process_resident_memory_bytes`, `jvm_gc_pause_seconds` | Gauge/histogram | Monitor CPU/RAM and GC pauses |
| `spill_disk_bytes`, `state_size_bytes`, `sink_connections_active` | Gauge | Monitor resources outside JVM heap alone |
| `window_finalization_delay_seconds`, `late_event_total` | Histogram/counter | Verify event-time/window policies |

Never attach `event_id` or `order_id` as **metric labels** due to extreme cardinality; use sampled logs/traces and correlation IDs for per-record tracing. Conversely, low-cardinality labels like pipeline, stage, outcome, or partition class support useful breakdowns.

Alerts should pair **leading indicators** (growing queue age, RSS near cap, slow sink) with **direct breaches** (p95/p99 above threshold, deadline misses, uncommitted records). Always check failure/drop rates too: a pipeline can appear blazingly fast if it drops slow events or measures latency only on successes.

## 9. Verifying the Contract with Concrete Scenarios

A reference acceptance test matrix:

| Scenario | Test action | What to verify |
|---|---|---|
| Steady load | Feed 2,000 events/sec long enough to measure 1-hour window | End-to-end p95/p99 within bounds, zero missing results, within instance limits |
| Burst | Feed 5,000 events/sec for 30 seconds | Backpressure/rejection matches contract; queue stays bounded; latency and success rate accurately reported |
| Slow sink | Inject commit delay or cap sink connections | Timeouts respect remaining budget, retries bounded, zero duplicate writes |
| Slow batch | Deliberately delay join or commit past 02:10 | Marked as deadline miss; partial results not published misleadingly |
| High key state | Increase distinct keys and concurrent open windows | Memory, spill, checkpoints, GC remain within limits and behave predictably near caps |
| Late/duplicate data | Inject old event-time records and duplicate IDs | Watermark, dedup, allowed lateness, and final output remain consistent |
| Worker/partition failure | Kill worker, skew partition traffic | Recovery follows policy, zero lost/duplicated outputs, tail latency observable |

During load tests, fix record sizes, key distributions, filter rates, join hit/miss ratios, JVM/GC flags, partition counts, sink settings, and warm-up duration. Compare two runs only when these factors are comparable. Set **alert thresholds below breach thresholds** to leave time to react.

## 10. Common Design Mistakes

1. **Measuring only CPU time or `collect()` duration.** Measure from ingress to sink commit to reflect real end-to-end experience.
2. **Specifying p95 while ignoring p99 and failure rates.** Tail latency, timeouts, and missing results still cause severe disruption.
3. **Confusing local timeouts with total deadlines.** Every step must use remaining budget; retries must never push past the overall deadline.
4. **Reaching for `parallelStream()` to cure every bottleneck.** Bottlenecks often lie in cardinality, joins, partition skew, GC, or sink limits.
5. **Using unbounded queues to absorb bursts.** Queues merely turn sustained excess arrival rate into memory exhaustion and growing wait time.
6. **Keeping state indefinitely for unclosed windows.** Enforce watermarks, TTLs, idle-partition handling, and late-event policies aligned with correctness.
7. **Marking success before commit.** Results must satisfy contract output readiness; batch and stream must never conflate “computed” with “published”.

## 11. Pre-Acceptance Checklist for a Processing Contract

- [ ] Pipeline name, version, owner, batch/streaming/distributed mode, valid input scope, and required outputs are stated.
- [ ] Observable start/end markers, timezones/clock sources, and queue/network/retry/commit scope are defined.
- [ ] Latency SLIs, p95/p99 thresholds, measurement windows, percentile method, and failed/missing record accounting are defined.
- [ ] Batch runs have deadlines and atomic commit criteria; windows have watermarks, allowed lateness, and finalization timing.
- [ ] Steady/burst load envelopes and CPU, memory, disk, connection, concurrency, and queue limits (per-instance and system-wide if needed) are defined.
- [ ] Overload/timeout responses are clear: backpressure, rejection, retry, cancellation, alerts, consistency, and recovery.
- [ ] Metrics, traces, load/burst/failure tests, record reconciliation, and benchmark evidence prove limits are achievable.

**Conclusion:** A processing contract becomes actionable when vague wishes like “data should arrive fast” are translated into **where latency starts and ends**, **when results must finish**, **what resources the pipeline may consume**, and **what happens when commitments fail**. Measure these constraints across the entire pipeline—normalize → filter → transform → join → aggregate → commit—under both normal and burst conditions.
