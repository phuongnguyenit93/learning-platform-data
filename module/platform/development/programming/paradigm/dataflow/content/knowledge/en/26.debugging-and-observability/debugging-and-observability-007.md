# Identifying Bottlenecks via Branch and Partition Status

## 1. Why Observe by Branch and Partition?

A dataflow pipeline can consist of many operators connected in a graph: sources reading data, validation and transformation stages, parallel fan-out branches, fan-in merges, and sinks writing outputs. When a pipeline slows down, looking only at total throughput or system-wide CPU is rarely enough to locate the root cause.

One branch may be stalled by a slow API while another branch runs smoothly. One partition may receive most hot keys and become the bottleneck while remaining partitions sit nearly idle. An operator may report a RUNNING state while actually spending most of its time waiting on the network or upstream.

To pinpoint bottlenecks accurately, observe at least three layers:

- **Graph/branch:** which stage is slow, blocked, retrying, or not progressing; which branch dictates fan-in completion time.
- **Partition:** how load, lag, queues, errors, and processing durations distribute across partitions/key ranges.
- **Resource/dependency:** whether CPU, memory, thread pools, network, disk, databases, and external services have sufficient capacity.

The goal is to trace where data stops progressing, then isolate whether the root cause sits in an operator, partition, scheduler, or dependency.

```mermaid
flowchart TD
    S["Source"] --> V["Validate"]
    V --> F{"Fan-out"}
    F --> A["Branch A: inventory"]
    F --> B["Branch B: pricing"]
    A --> J["Join"]
    B --> J
    J --> K["Sink"]
    A -. "partition 0..N" .-> PA["Partition metrics"]
    B -. "partition 0..N" .-> PB["Partition metrics"]
    J --> O["Observe status, lag, latency, errors"]
```

This lesson belongs to the **Debugging and Observability** chapter of the **DATAFLOW_PROGRAMMING** module. The module teaches the dataflow programming model where dependencies are expressed as graphs, alongside pipeline design, scheduling, backpressure, distributed processing, and implementations using `CompletableFuture` or Reactive Streams. This lesson focuses on reading branch and partition status to locate runtime bottlenecks.

After this lesson, you will be able to:

- Distinguish branches, operators, edges, partitions, and consumers.
- Interpret running, idle, blocked, backpressured, failed, and restarting states.
- Use throughput, latency, queue depth, lag, and utilization to find bottlenecks.
- Detect partition skew using load distributions instead of averages alone.
- Analyze fan-out/fan-in and critical paths.
- Link metrics, traces, and logs by pipeline, branch, partition, and event.
- Write observability queries and set contextual alerts.
- Execute a diagnostic workflow from symptom to root cause and post-fix verification.

## 2. The Model to Observe

Before reading dashboards, align on graph components:

| Component | Diagnostic Meaning |
|---|---|
| Source | Where data is generated/read; has offsets, polling rate, or input lag |
| Operator/stage | A processing step; has processing time, queues, errors, and concurrency |
| Edge/channel | Data transfer path; has buffers, demand, serialization, and network |
| Branch | A processing path after fan-out or a logical route in the graph |
| Fan-out | One input distributed across multiple branches |
| Fan-in/join | Multiple branches converging before downstream continues |
| Partition | A slice of data divided by key, range, or shard |
| Worker/task | Execution unit running one or more partitions/operators |
| Sink | Where results are written or emitted; has commit latency and failure rate |

### 2.1. Branch Is Not Synonymous with Partition

A branch is a logical path through the graph. A partition is a unit of data or work division for parallel processing. One branch can contain many operators, and each operator can have many partitions. One partition does not necessarily correspond to one thread or one process.

For example, the pricing branch has 8 partitions while the inventory branch has 4 partitions. Both branches can still converge at a single join. If pricing partition 3 suffers from a hot key, the entire join may wait even though the other 7 pricing partitions are healthy.

### 2.2. Logical Graph vs. Physical Execution

The logical graph describes business steps and dependencies. Physical execution reveals which worker runs an operator, which partition, which thread/executor, and whether edges use queues or network channels.

When debugging, link both perspectives:

- Logical: which step is slow or failing to finish?
- Physical: which task, worker, partition, or resource is bearing the load?

A single logical operator may deploy across many physical tasks. Conversely, one physical worker may run multiple operators.

### 2.3. Record Versioned Topologies

Dashboards should tag graph version or deployment version. When topology changes, branch counts, partition counts, and operator names can shift. Comparing metrics before and after deployment without knowing graph versions easily produces wrong conclusions.

## 3. Reading Branch and Operator States

Different runtimes use different state names. The table below is a general interpretation model; check against your framework's exact semantics.

| Observed State | Common Meaning | Diagnostic Question |
|---|---|---|
| RUNNING/ACTIVE | Task is executing or considered active by scheduler | Is it processing data or just holding a thread? |
| IDLE | No input or ready work available | Is the source out of data or has upstream stalled? |
| WAITING | Waiting on dependency, event, lock, or resource | What is it waiting on and for how long? |
| BLOCKED | Cannot proceed due to locks, buffers, downstream, or scheduler | Who holds the resource or refuses data? |
| BACKPRESSURED | Downstream demand/capacity is lower than upstream rate | Are queues/lags growing and where does pressure originate? |
| RETRYING | Retrying after an error | Transient error or retry storm? |
| FAILED | Task failed | Root error, restart count, and blast radius? |
| RESTARTING | Runtime is reinitializing task/partition | Is recovery progressing or looping in restarts? |
| COMPLETED | Branch/task finished per contract | Is fan-in still waiting on another branch? |

### 3.1. RUNNING Does Not Guarantee Throughput

A thread may stay `RUNNABLE` while mostly spinning, serializing, performing GC work, or repeatedly attempting to acquire a lock. Combine state with completed records, processing latency, CPU time, and queue movement.

### 3.2. IDLE May Be an Upstream Symptom

An idle operator may lack new data, or it may mean upstream is blocked, source partitions disconnected, or the scheduler has not assigned tasks. Inspect input rate and edge status before concluding an operator needs less capacity.

### 3.3. BLOCKED and BACKPRESSURED Differ

Blocked usually indicates a specific condition halting task progress, such as a lock or exhausted resource. Backpressure is a capacity/demand signal propagating from slow consumers to producers. A runtime may surface both under the same status or separate metrics.

### 3.4. States Need Duration and Transitions

A single state snapshot can mislead. Check time spent in that state, state transition counts, and progress speed. A task `WAITING` for 5 ms may be normal; `WAITING` for 10 minutes alongside growing queues warrants investigation.

## 4. Core Metrics to Locate Bottlenecks

No single metric pinpoints a bottleneck. View them together and per stage/branch/partition.

| Metric | Interpretation | Signs to Watch |
|---|---|---|
| Input rate | Records/bytes entering per second | Sudden drops, cross-partition imbalance |
| Output rate | Records/bytes leaving per second | Sustainably lower than input |
| Processing latency | Execution time at a stage | Rising p95/p99 in a stage |
| End-to-end latency | Time from source to sink | Rising even while stage latencies look fine |
| Queue depth | Waiting item count | Continuously rising or near capacity |
| Consumer lag | Gap between source head and processed/committed position | Rising lag, failing to catch up |
| In-flight | Accepted work not yet completed | Growing unboundedly |
| Error/retry rate | Errors and retries per unit time | Sharp spike in one partition/branch |
| Utilization | Usage of CPU, threads, connections, disk, or network | Saturated resource |
| Skew | Load imbalance across partitions | High max/median or p95/p50 |
| Backpressure time | Duration upstream is throttled by downstream | Concentrated on one edge/branch |

### 4.1. Use Rates Rather Than Raw Counters Alone

Counters grow monotonically over time. To observe speed, calculate rates over an appropriate window. Compare input/output rates over the same time window, accounting for batching, retries, and filtered records.

### 4.2. Latency Needs Percentiles

Averages hide a few very slow requests. Track p50, p90, p95, and p99; for workloads with heavy tail latencies, p99 often exposes faulty partitions or dependencies.

### 4.3. Queue Depth Needs Capacity and Trend

A queue depth of 500 is minor if capacity is 100,000, but critical if capacity is 512. Inspect queue capacity, growth rate, and how long items wait in the queue (queue age).

### 4.4. Lag Must Be Properly Defined

Lag can mean unprocessed offsets, event-age duration, unacknowledged messages, or watermark distance. Never directly compare different lag definitions. Dashboards must state units and measurement points clearly.

## 5. Distinguishing Stage-Bound vs. Edge-Bound Bottlenecks

A pipeline may slow down because an operator processes slowly or because data fails to reach the operator.

### 5.1. Operator-Bound

Common symptoms:

- Steady input rate;
- Low output rate;
- High processing latency;
- High CPU/GPU utilization, or a slow dependency inside the stage;
- Growing queue ahead of the stage.

Investigation areas: algorithms, batch sizes, serialization, lock contention, thread pools, database/API calls, and parallelism.

### 5.2. Edge-Bound

Symptoms:

- Operator processes fast when fed, yet often sits idle;
- Slow queue/channel or network transfer;
- Serialization, compression, or data copying consumes significant time;
- Full buffers or insufficient demand.

Investigation areas: queue capacity, network, partition routing, batching, buffer ownership, and backpressure policies.

### 5.3. Source-Bound

Symptoms:

- Input rate below downstream capacity;
- Downstream operators idle;
- High source poll latency or broker fetch latency;
- Few active source partitions or connection errors.

Do not add downstream workers if the source produces no more data or source partitions cannot be split further.

### 5.4. Sink-Bound

Symptoms:

- Growing output queue ahead of the sink;
- High sink commit latency and error rate;
- Downstream backpressure propagating back to operators;
- Exhausted connection pools or external service quotas.

Check batching, transaction sizes, connection pools, rate limits, and sink scalability.

## 6. Reading Fan-Out/Fan-In and Critical Paths

When a node fans out data across multiple branches, each branch can exhibit different latency and throughput. If a downstream join requires results from all branches, the slowest branch typically governs completion time for a group of records.

### 6.1. Fan-Out

Fan-out can multiply work volume. If one event issues 3 requests to 3 dependencies, an input rate of 2,000 events/s creates up to 6,000 requests/s even before retries. Track the amplification factor:

\[
Amplification=\frac{Downstream\ operations}{Input\ events}
\]

Unexpected amplification spikes may indicate retries, duplicate deliveries, or logic changes generating more work per input.

### 6.2. Fan-In

Joins may wait for all branches, a quorum, or a timeout condition. Know the join's exact contract. If a join waits for all inputs, a single slow partition in one branch stretches end-to-end latency.

### 6.3. Critical Path

In a DAG, the critical path is the dependency chain with the longest total execution duration. The single operator with the highest individual processing time is not always on the critical path; many small sequential stages can also dominate latency.

Measure:

- Wait time before a stage begins;
- Processing duration;
- Wait time for output pickup downstream;
- Wait time for join inputs to arrive;
- Sink commit duration.

### 6.4. Compare Branches Using the Same Cohort

Do not compare branch latencies if they process different event sets or time windows. Attach correlation/event IDs and measure the same cohort to identify which branch slows down a given transaction.

## 7. Partitioning and Partition Skew

Partitioning splits data to increase parallelism. A partition is typically defined by key hash, range, topic partition, or shard. Performance depends on key distribution and processing cost uniformity.

### 7.1. What Is Skew?

Partition skew occurs when some partitions receive significantly more data or costlier work than the rest. Cluster-wide CPU might sit at 40%, yet a single saturated task/partition caps the entire pipeline's throughput.

Example:

| Partition | Input records/s | CPU utilization | Consumer lag |
|---|---:|---:|---:|
| p0 | 1,000 | 35% | 120 |
| p1 | 980 | 33% | 100 |
| p2 | 1,050 | 38% | 140 |
| p3 | 5,800 | 99% | 48,000 |
| p4 | 1,020 | 36% | 110 |
| p5 | 990 | 34% | 105 |

Here, `p3` receives much higher input volume. Increasing total worker count may not help if `p3`'s keys still route to the same single partition.

### 7.2. Measuring Skew

You can use:

\[
SkewRatio=\frac{Max(Partition\ Load)}{Median(Partition\ Load)}
\]

Or the coefficient of variation:

\[
CV=\frac{StandardDeviation(Partition\ Load)}
{Mean(Partition\ Load)}
\]

`SkewRatio` is intuitive when hunting hot partitions; `CV` tracks overall dispersion. Compute these on relevant metrics like records/s, bytes/s, processing time, or lag; record count alone misses records with uneven processing costs.

### 7.3. Hot Keys

A very high-traffic key concentrates onto one partition under `hash(key)` partitioning. Inspect top keys by event count, byte size, and processing cost. Never put high-cardinality raw keys into metric labels; use top-key reports or controlled sampling.

### 7.4. Uneven Processing Cost

Even with uniform record counts, certain records can trigger huge joins, slow lookups, or heavy payloads. Track processing time by operation type, key group, or event class.

## 8. Identifying Causes of Partition Skew

Common causes:

- Skewed key distribution or one massive tenant;
- Low-cardinality partition keys;
- Unbalanced hash functions or range boundaries;
- Larger payloads landing in one partition;
- One partition hitting a slow or rate-limited dependency;
- A partition assigned to a worker with weaker CPU/memory/network;
- Continuous rebalances migrating partitions across workers;
- Poison events causing repeated retries in one partition;
- Oversized state for one key group or slow state backend access.

### 8.1. Distinguishing Hot Partitions from Slow Workers

If the same partition stays slow after moving to a healthy worker, the cause is likely data skew or a state/key issue. If multiple partitions on the same worker slow down together, inspect host resources, GC, disk, network, and the executor.

### 8.2. Check Rebalances

Partition movement causes pauses, state restores, and network transfers. Track rebalance counts, durations, assignment churn, and recovery times. A system with fine average throughput can still exhibit poor latency if rebalances happen repeatedly.

### 8.3. Check State Size

Partitions with large state spend longer snapshotting/restoring, inflating checkpoint durations and recovery time. Track state bytes, key counts, checkpoint bytes, and restore durations per operator/partition.

## 9. Backpressure Propagating Through the Graph

Backpressure occurs when consumers cannot accept data as fast as producers generate it. In multi-stage graphs, pressure can propagate upstream from the sink back to the source.

```mermaid
flowchart LR
    S["Source"] --> A["Operator A"]
    A --> B["Operator B"]
    B --> K["Slow sink"]
    K -. "capacity exhausted" .-> B
    B -. "queue full / demand low" .-> A
    A -. "pause or reduce demand" .-> S
```

### 9.1. Distinguishing Real Backpressure from Queue Growth

Growing queues show producers outpacing consumers over an interval. Backpressure is the reactive mechanism limiting rate or in-flight volume. A system with growing queues but no backpressure mechanism keeps accepting data until it runs out of memory.

### 9.2. Measuring Pressure Along Edges

Monitor:

- Queue depth and capacity;
- Enqueue/dequeue rates;
- Oldest item age;
- Demand/requested count if exposed by the API;
- Time blocked on submit/send;
- Dropped/rejected item counts;
- In-flight requests.

### 9.3. One Slow Branch Can Stall Another

If fan-out shares a single source and policy requires every subscriber to receive all items, a slow subscriber can stall the producer or fill shared buffers. If branches are independent with separate buffers, fast branches can proceed temporarily. Read multicast/join operator semantics rather than assuming every graph isolates branches.

### 9.4. Combined Backpressure and Partition Skew

A hot partition can slow down its consumer; that partition's queue fills; upstream partitions experience backpressure. If metrics aggregate only by operator, the whole operator appears slow. Always drill down to partitions and edges.

## 10. Observability Metrics and Labels

Metrics must answer operational questions while controlling cardinality.

### 10.1. Recommended Metric Set

| Metric | Typical Type | Recommended Labels |
|---|---|---|
| `dataflow_records_in_total` | Counter | pipeline, operator, branch, partition |
| `dataflow_records_out_total` | Counter | pipeline, operator, branch, partition |
| `dataflow_processing_seconds` | Histogram | pipeline, operator, branch |
| `dataflow_queue_depth` | Gauge | pipeline, edge, partition |
| `dataflow_queue_capacity` | Gauge | pipeline, edge |
| `dataflow_consumer_lag` | Gauge | pipeline, source, partition |
| `dataflow_inflight_records` | Gauge | pipeline, operator, partition |
| `dataflow_errors_total` | Counter | pipeline, operator, error_class |
| `dataflow_retries_total` | Counter | pipeline, operator, retry_reason |
| `dataflow_backpressure_seconds_total` | Counter | pipeline, operator, edge |
| `dataflow_partition_state_bytes` | Gauge | pipeline, operator, partition |
| `dataflow_checkpoint_duration_seconds` | Histogram | pipeline, checkpoint_type |

Metric names are illustrative. Follow the naming conventions and instrumentation standards of your target system.

### 10.2. Label Cardinality

Labels like `event_id`, `request_id`, raw `customer_id`, or full URLs can create millions of time series. Use bounded-domain labels such as `pipeline`, `operator`, `branch`, `status`, `error_class`, and controlled `partition` IDs.

For hot keys, use log/trace sampling or top-N diagnostic reports instead of creating metric series for every key.

### 10.3. Histogram Buckets

Choose latency buckets around real SLOs. If the SLO is p99 under 500 ms, buckets need fine resolution near 500 ms. Too few buckets obscure percentiles; too many buckets raise storage and query costs.

### 10.4. Metrics Need Metadata

Attach deployment version, graph version, worker pool, and environment to resource metadata or low-cardinality labels. This makes before/after deployment comparisons and environment isolation straightforward.

## 11. Tracing and Logging by Branch/Partition

Metrics show trends; traces show an event's path; logs explain specific decisions and errors.

### 11.1. Trace Context

Propagate trace IDs and span contexts across async boundaries, queues, and worker transfers. Each stage can create a span or span event recording:

- Operator/branch name;
- Partition or shard ID;
- Safe event/correlation ID;
- Queue wait duration;
- Processing duration;
- Dependency call duration;
- Retry count and outcome.

Avoid creating individual spans for every record at very high throughput if overhead is prohibitive; use sampling, batch spans, or exemplars depending on your tracing system.

### 11.2. Structured Logging

Logs should include timestamp, severity, pipeline, graph version, operator, branch, partition, worker, event/correlation ID, attempt, and error class. Query using structured fields instead of concatenating free-form strings.

### 11.3. Do Not Log Sensitive Payloads

Payloads may carry personal data, tokens, or sensitive business records. Use event IDs, schema versions, field summaries, or hashes for correlation. Redact sensitive data prior to logging.

### 11.4. Linking Metrics to Traces

Histogram exemplars or dashboard links to sample traces bridge "branch B p99 rose" to "this event waited 4 seconds in the queue before operator C." Exemplars require sampling so metric cardinality does not blow up.

## 12. Querying Metrics to Locate Bottlenecks

The examples below use PromQL syntax with the illustrative metric names above. Adjust labels and metrics to match your actual instrumentation.

### 12.1. Input/Output Rate per Operator

```promql
sum by (pipeline, operator) (
  rate(dataflow_records_in_total[5m])
)
```

Compare with output:

```promql
sum by (pipeline, operator) (
  rate(dataflow_records_out_total[5m])
)
```

Output persistently trailing input may stem from intentional filtering, batching, growing queues, or an operator falling behind. Always compare against stage semantics.

### 12.2. Queue Depth by Edge/Partition

```promql
max by (pipeline, edge, partition) (
  dataflow_queue_depth
)
```

Track queue growth over time, not a single snapshot. Queues near capacity combined with rising oldest item age are stronger signals than queue depth alone.

### 12.3. p95 Processing Latency by Branch

```promql
histogram_quantile(
  0.95,
  sum by (le, pipeline, branch) (
    rate(dataflow_processing_seconds_bucket[5m])
  )
)
```

### 12.4. Detecting Partition Skew

```promql
max by (pipeline, operator) (
  rate(dataflow_records_in_total[5m])
)
/
clamp_min(
  avg by (pipeline, operator) (
    rate(dataflow_records_in_total[5m])
  ),
  0.001
)
```

A high max/average ratio hints at skew, though you should also check median, per-record cost, and key distribution. If partitions show equal traffic yet different processing times, look at dependencies or state sizes.

### 12.5. Error Rate by Branch

```promql
sum by (pipeline, branch, error_class) (
  rate(dataflow_errors_total[5m])
)
```

Do not alert on raw error counts alone when pipeline traffic varies widely. Consider error ratios over processed volume combined with a minimum traffic threshold.

## 13. Applying Little's Law to Understand Queues and Latency

In a steady-state system, Little's Law expresses the relation:

\[
L=\lambda W
\]

Where:

- `L`: average work items in the system (WIP);
- `λ`: average throughput (records/second);
- `W`: average residence time of a work item in the system.

For example, if a pipeline holds 2,000 records in-flight on average and processes 1,000 records/s, average residence time is roughly 2 seconds, assuming steady state and identical measurement boundaries.

### 13.1. When the System Is Unstable

If queues grow continuously, a single snapshot of `L` and `λ` cannot imply a stable `W`. Monitor queue trends, input/output rates, and oldest item age. Little's Law is a steady-state measurement relationship, not a predictive formula for all overload conditions.

### 13.2. Queue Age Is Often More Actionable Than Queue Depth

A queue of 10,000 items may be fine if drained quickly, whereas a single oldest item waiting 20 minutes may breach SLA. Monitor age/lag and wait-time percentiles to detect stuck data.

## 14. Symptom-Driven Diagnostic Workflow

Follow this order to narrow scope before adjusting capacity.

1. **Identify impact:** which pipeline, graph version, start time, and SLOs are affected?
2. **Check end-to-end:** input rate, output rate, latency, error ratio, and backlog.
3. **Isolate stage:** find operators/branches with abnormal latency, queues, or retries.
4. **Drill down partitions:** compare max, median, p95, and lag across partitions.
5. **Check resources/dependencies:** CPU, memory/GC, thread pools, connection pools, network, disk, databases/APIs.
6. **Inspect traces/logs:** pick representative events and inspect queue wait, processing, retries, joins, and sink commits.
7. **Form hypothesis:** e.g., a hot key saturates partition `p7`.
8. **Test a small change:** adjust key distribution, concurrency, batching, or dependency limits in an appropriate environment.
9. **Re-measure:** confirm queues drop, throughput rises, and tail latency/error rates do not regress.
10. **Record evidence:** graph version, queries, traces, changes, and before/after metrics.

### 14.1. Do Not Blindly Scale

Adding workers helps operator-bound CPU work, not a hot key pinned to one partition. Raising concurrency can overload databases further. Expanding queue capacity merely postpones memory exhaustion. Identify the constraining resource before scaling.

### 14.2. Change One Variable at a Time

Whenever possible, vary a single parameter per experiment. Simultaneously changing worker count, batch size, queue capacity, and connection pools obscures which change drove the outcome.

## 15. Case Study: One Branch Slows Down the Entire Pipeline

Suppose an order-processing pipeline runs as follows:

```text
Source -> Validate -> Fan-out
                     |-> Inventory lookup --\
                     |-> Pricing lookup -----+-> Join -> Persist
                     |-> Fraud score --------/
```

The dashboard reports:

| Branch | p95 latency | Input rate | Queue age | Status |
|---|---:|---:|---:|---|
| Inventory | 80 ms | 2,000/s | 15 ms | RUNNING |
| Pricing | 110 ms | 2,000/s | 20 ms | RUNNING |
| Fraud | 1.8 s | 2,000/s | 1.2 s | BACKPRESSURED |

Join waits on all three branches. Fraud shows the highest tail latency and queue age.

### 15.1. Partition Drill-Down

Fraud has 8 partitions. `p6` receives 5x median input, sits at 98% CPU, and builds queue; the other 7 partitions sit below 45% CPU. Traces reveal many events sharing a merchant key routing to `p6` with slow feature-store lookups.

### 15.2. Hypothesis

A hot merchant key overloads `p6`, and feature-store lookups for that key are slow. Adding workers will not split the key if the partitioner still hashes it onto `p6`.

### 15.3. Experiment

- Measure top keys and per-key processing costs;
- Verify whether semantics allow splitting hot keys via sub-keys/salting;
- Check whether feature lookups can be cached or batched;
- Cap concurrency so the feature store is not overloaded;
- Test in staging and reconcile business outputs.

### 15.4. Post-Change Verification

Compare fraud p95/p99 latency, `p6` queue age, skew ratio, feature-store error rate, end-to-end latency, and output correctness. If latency drops yet fraud results become wrong due to altered grouping semantics, the change fails.

## 16. Tuning After Identifying the Bottleneck

Mitigations depend on the root cause:

| Cause | Candidate Mitigations | Risks to Measure |
|---|---|---|
| CPU-bound operator | Optimize algorithm, batch, raise parallelism | CPU contention, ordering |
| Blocking I/O on event loop | Offload blocking work to separate pool/executor | Thread growth, queues |
| Slow external dependency | Cache, batch, rate limit, tune connections | Stale data, quotas |
| Hot partition/key | Repartition, key salting, split hot keys | Ordering/state semantics |
| Network/serialization | Batch, compress, data locality | Latency, CPU |
| Queue capacity too small | Tune bounded buffer size | Memory usage, latency |
| Unbounded queue | Enforce bounds and backpressure | Producer slowdown |
| Fan-in waiting on slow branch | Optimize branch, use timeout/quorum if business allows | Partial result correctness |
| Retry storm | Backoff, jitter, retry budget, circuit breaker | Recovery delay |
| Slow state backend | Optimize key/state layout, checkpoints, storage | Restore compatibility |

### 16.1. Repartitioning Does Not Cure All Skew

If skew stems from one single key, hash partitioning still lands that key on a single partition. Key salting spreads load across tasks, though it alters grouping and requires a merge stage. Apply only when business semantics allow and state can be safely combined.

### 16.2. Timeouts and Partial Results

When fan-in waits on all branches, timeouts/quorums reduce latency at the cost of changing semantics. Use them only when the business explicitly defines optional branches, how missing data is represented, and whether later reconciliation runs.

## 17. Contextual Dashboards and Alerts

A practical dashboard supports multiple drill-down levels:

- **Pipeline overview:** input/output rates, end-to-end p50/p95/p99, backlogs, error ratio, deployment version.
- **Graph view:** node/edge states, queues, backpressure, branch latencies, and critical paths.
- **Branch view:** input/output rates, processing latency, retries, dependency durations.
- **Partition view:** lag, queue age, load, state size, worker assignment, and skew.
- **Resource view:** CPU, memory/GC, disk, network, thread/connection pools.
- **Trace/log view:** specific events flowing through the graph and emitted errors.

### 17.1. Symptom- and Duration-Based Alerts

Example alerts:

- End-to-end p99 persistently breaches SLO;
- Consumer lag climbs across multiple windows;
- Queue age exceeds threshold;
- A partition maintains a high skew ratio over an extended window;
- Output/input ratio stays abnormally low;
- Branch retry/error ratio climbs;
- Checkpoint/restore duration exceeds budget.

Alerts need thresholds, sustained durations, severity, owners, and links to dashboards/runbooks. Avoid paging on brief snapshots or momentary single-partition bursts.

### 17.2. Ratio-Based Alerts

An error count of 100 means something very different at 1,000 records vs. 10 million records. Alert on error ratios paired with a minimum traffic threshold to avoid dividing by tiny denominators.

### 17.3. Never Alert on Raw High-Cardinality Keys

Alert by bounded partition or operator dimensions. For raw keys, emit top-N diagnostic reports or trace samples instead of spawning per-customer alerts/time series.

## 18. Java Example: Stage and Partition Instrumentation

The example below wraps an operation to measure record counts, processing duration, and failures per operator/partition. The `PipelineMetrics` interface is an abstraction connectable to Micrometer, OpenTelemetry metrics, or internal backends.

```java
interface PipelineMetrics {
    void recordInput(String operator, int partition);
    void recordOutput(String operator, int partition);
    void recordProcessingNanos(
            String operator, int partition, long nanos);
    void recordFailure(
            String operator, int partition, String errorClass);
}

@FunctionalInterface
interface ThrowingFunction<T, R> {
    R apply(T value) throws Exception;
}

final class InstrumentedStage {
    private final PipelineMetrics metrics;
    private final String operator;

    InstrumentedStage(PipelineMetrics metrics, String operator) {
        this.metrics = metrics;
        this.operator = operator;
    }

    <T, R> R process(
            int partition,
            T input,
            ThrowingFunction<T, R> operation) throws Exception {
        metrics.recordInput(operator, partition);
        long started = System.nanoTime();
        try {
            R output = operation.apply(input);
            metrics.recordOutput(operator, partition);
            return output;
        } catch (Exception failure) {
            metrics.recordFailure(
                    operator,
                    partition,
                    failure.getClass().getSimpleName());
            throw failure;
        } finally {
            metrics.recordProcessingNanos(
                    operator,
                    partition,
                    System.nanoTime() - started);
        }
    }
}
```

This wrapper measures synchronous processing inside `operation`. If `operation` merely creates and returns a `CompletableFuture`, the timer measures future creation rather than computation completion. For async stages, attach timers to completion callbacks and ensure callbacks never alter outcomes.

In production, `PipelineMetrics` should be a non-blocking adapter that never throws `RuntimeException` onto the processing path. Exporter/registry errors must never break record processing; report telemetry errors through an independent fallback channel.

### 18.1. Instrumentation for Async Stages

```java
import java.util.concurrent.CompletableFuture;
import java.util.function.BiConsumer;

static <T> CompletableFuture<T> observeCompletion(
        CompletableFuture<T> source,
        BiConsumer<T, Throwable> observer) {
    long started = System.nanoTime();
    return source.whenComplete((value, error) -> {
        long elapsed = System.nanoTime() - started;
        try {
            observer.accept(value, error);
        } catch (RuntimeException observationFailure) {
            try {
                safeReport(observationFailure);
            } catch (RuntimeException ignored) {
                // Observer and fallback reporting must not escape.
            }
        }
        try {
            recordAsyncDuration(elapsed);
        } catch (RuntimeException metricsFailure) {
            try {
                safeReport(metricsFailure);
            } catch (RuntimeException ignored) {
                // Metrics reporting must not change the future outcome.
            }
        }
    });
}
```

This snippet is illustrative; import `CompletableFuture` and `BiConsumer`. `recordAsyncDuration` and `safeReport` are application functions. Observers must be best-effort and never throw back onto the completion path; avoid blocking I/O inside callbacks.

## 19. Common Mistakes When Reading Dashboards

| Mistake | Why It Is Wrong | Better Check |
|---|---|---|
| Watching only cluster-wide CPU | One partition can saturate while total CPU stays low | Drill down by worker/task/partition |
| Relying on average latency | Masks tail latencies | Inspect p95/p99 and traces |
| Assuming `RUNNING` equals healthy | Threads may produce zero output | Compare input/output, queues, and processing |
| Seeing `IDLE` and adding workers | Source or upstream may emit nothing | Check source/edge status |
| Watching only queue depth | Ignores capacity and wait age | Check depth, capacity, oldest age, rates |
| Scaling workers to fix hot keys | Keys still route to one partition | Measure key distribution and partitioner |
| Expanding buffers unboundedly | Only postpones overload and causes OOM | Use bounded buffers, backpressure, spill/drop policies |
| Retrying all errors | Causes retry storms and holds poison events | Classify errors, use budgets, DLQs |
| Alerting by raw event ID | Unbounded cardinality | Use aggregates and trace sampling |
| Comparing across graph versions | Topology/partitioning may have shifted | Filter by deployment/graph version |
| Looking only at branch averages | One slow partition gets masked | Inspect per-partition distributions within branches |
| Optimizing without a baseline | Cannot prove improvements | Measure before/after under identical workloads |

## 20. Bottleneck Investigation Checklist

When pipeline latency or lag climbs, collect systematically:

- [ ] Identify pipeline, graph version, start time, and impacted SLOs.
- [ ] Compare input/output rates, end-to-end latency, and backlogs.
- [ ] Identify the branch with highest latency, retries, or backpressure.
- [ ] Inspect operators and edges: processing time, queue depth, queue age, demand.
- [ ] Compare partitions using max/median, p95/p50, lag, and state size.
- [ ] Locate hot keys or high-cost record classes.
- [ ] Check worker resources, thread/connection pools, and external dependencies.
- [ ] Inspect representative traces to confirm queue wait, processing, and dependency durations.
- [ ] Formulate a testable hypothesis and trial a small change.
- [ ] Re-measure correctness, throughput, tail latency, error rate, and resource usage.
- [ ] Save queries, traces, graph versions, changes, and results to the incident record.

## 21. Practice Exercises

**Exercise 1 — Operator or source?** An operator shows low CPU, 0 input rate, and `IDLE` status. Which components should you inspect before adding workers?

**Exercise 2 — Partition skew.** Six partitions show input rates of 1,000, 1,020, 980, 1,050, 990, and 5,800 records/s. Which partition warrants investigation, and why can cluster CPU still look low?

**Exercise 3 — Fan-in.** Three branches show p95 latencies of 80 ms, 120 ms, and 1.4 s. The join waits on all three. Which branch governs latency, and which metrics confirm it?

**Exercise 4 — Queues.** Queue depth holds steady at 10,000 while oldest item age grows continuously. Is the queue healthy? Which metrics should you inspect?

**Exercise 5 — Little's Law.** A stable system achieves 2,500 records/s throughput with 5,000 records WIP on average. Approximately what is the average residence time?

**Exercise 6 — Hot keys.** Scaling workers from 8 to 16 still leaves one partition saturated because all events for one tenant share the same key. Name two remedies and what must be checked before applying them.

**Exercise 7 — Backpressure.** Sink write speed drops, upstream queues grow, and the source pauses. What does this signify? When should you inspect queue bounds or spill-to-disk?

**Exercise 8 — Metric cardinality.** Why avoid putting `customerId` or `eventId` in Prometheus labels? What can be used instead?

**Exercise 9 — Async instrumentation.** A method returns a `CompletableFuture` in 1 ms while the future completes after 2 seconds. What does a timer wrapped around the method call measure? How should completion latency be measured?

**Exercise 10 — End-to-end diagnosis.** The fraud branch has high p99, one partition shows large queue age and nearly 100% CPU, and traces reveal slow feature-store lookups. State a hypothesis, data to verify, and a safe experiment.

### Solution Hints

- **Exercise 1:** Check source input rate, source partition status, edge queues/demand, upstream blocked/failed states, and scheduler assignments. The operator may be idle simply from lacking input.
- **Exercise 2:** `p3` at 5,800 records/s. Total CPU stays low because only one task/worker/partition is saturated while others sit idle.
- **Exercise 3:** Branch 3 at 1.4 seconds. Inspect same-cohort traces, branch queue waits, processing latencies, and join wait times.
- **Exercise 4:** No. Rising oldest age shows records are getting stuck or drain rates lag behind; inspect enqueue/dequeue rates, capacity, consumer lag, and processing latency.
- **Exercise 5:** By \(L = \lambda W\), \(W = 5,000 / 2,500 = 2\) seconds.
- **Exercise 6:** Key salting/splitting hot keys or isolating the hot tenant onto a dedicated lane; check ordering, keyed state, aggregate merging, and idempotency before making changes.
- **Exercise 7:** Backpressure propagating upstream from the sink. Inspect queue capacity, queue age, in-flight counts, memory, and spill policies to prevent unbounded queue growth.
- **Exercise 8:** High cardinality spawns excessive time series. Use bounded `pipeline`/`operator`/`branch`/`partition`/`error_class` labels; use traces/logs/top-N reports for specific customers/events.
- **Exercise 9:** A timer around the call only measures future creation/return time. Measure completion via `whenComplete` or at executor/task completion while shielding observers from altering outcomes.
- **Exercise 10:** Hypothesis: a hot tenant key overloads `p6` and feature-store lookups are slow. Verify top keys, per-partition rates/latencies, feature-store latency/errors/quotas, and worker assignments. Trial caching/batching or splitting hot keys in staging while checking ordering/state, capping concurrency, and comparing correctness plus p99.

## 22. Summary

To locate bottlenecks in a dataflow graph, observe branch, operator, edge, and partition status simultaneously. `RUNNING` does not guarantee throughput; `IDLE` may originate from the source; `BACKPRESSURED` points to downstream capacity limits; and a single hot partition can cap throughput even when the overall cluster has spare capacity.

In **DATAFLOW_PROGRAMMING**, combine input/output rates, latency percentiles, queue depth/age, lag, in-flight counts, retries, and resource utilization. Follow branches through fan-out/fan-in to find the critical path, drill into partitions to expose skew, and confirm root causes with traces/logs. Only scale or repartition after understanding key distribution, dependencies, and ordering/state semantics. Measure before and after under identical workloads, verify correctness, and record evidence so incidents become repeatable operational knowledge.
