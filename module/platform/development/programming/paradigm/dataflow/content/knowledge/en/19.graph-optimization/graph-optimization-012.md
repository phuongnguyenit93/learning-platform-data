# Reading Execution Plans to Verify Real Optimization

## 1. Why Must We Read Execution Plans?

Changing code or configuration does not prove a graph runs better. You may add a filter, raise parallelism, enable operator fusion, or switch a join strategy, yet the runtime might construct a different physical plan than expected. The optimizer may ignore hints, fail to push a predicate to the source, insert a new shuffle, or pick a join suited to stale statistics rather than current data.

An **execution plan** reveals which operators, tasks, exchanges, partitions, and dependencies the runtime intends to execute or is executing. Reading a plan answers:

- Which operators actually run?
- Are filters and projections pushed down to the source?
- Must data shuffle across the network?
- Does the join use broadcast, hash join, or nested-loop?
- Does aggregation have partial and final stages?
- Which operators are fused into the same chain?
- Do parallelism and partitioning match the workload?
- Where might state, queues, or checkpoints bottleneck?

A plan is only part of the evidence. Static plans can show estimated rows/costs; the runtime can still adapt the plan or encounter skew and backpressure. To verify real optimization, cross-check the plan against runtime metrics, output correctness, and recovery times.

This lesson belongs to the **Graph Optimization** chapter of the **DATAFLOW_PROGRAMMING** module. We cover reading logical plans, physical plans, and runtime execution graphs; recognizing operators and boundaries; comparing pre- and post-optimization plans; and verifying with throughput, latency, network, state, checkpoint, and recovery numbers.

After this lesson, you can:

1. Distinguish logical plans, optimized logical plans, physical plans, and runtime graphs.
2. Read sources, transformations, exchanges, joins, aggregates, sinks, and operator chains.
3. Interpret estimated rows, actual rows, cardinality, cost, and parallelism.
4. Identify filter pushdown, projection pruning, partial aggregation, and join strategies.
5. Spot network shuffles, data skew, spills, queue growth, and backpressure.
6. Cross-check plans against runtime metrics to confirm an optimization helps.
7. Design fair baseline/candidate experiments and verify correctness.
8. Write evidence-based optimization conclusions, even when a cleaner plan runs no faster.

## 2. Four Perspectives of an Execution Plan

Tools use varying terminology, yet four perspectives commonly emerge.

| Perspective | Description | Key question |
|---|---|---|
| Logical plan | Business operations and dependencies | What must the system compute? |
| Optimized logical plan | Logical plan after rewrites/optimizations | How did the optimizer transform the computation? |
| Physical plan | Execution via operators, join strategies, exchanges, partitions | Which mechanisms will the runtime use? |
| Runtime execution graph | Tasks, workers, chains, channels, and live state | How is the system actually running? |

### 2.1. Logical Plan

A logical plan typically represents operations like:

```text
Source
  -> Filter(status = 'PAID')
  -> Project(account_id, amount)
  -> GroupBy(account_id, sum(amount))
  -> Sink
```

It expresses computational intent without necessarily specifying network hops, worker counts, or join algorithms.

### 2.2. Optimized Logical Plan

The optimizer may:
- Push filters closer to sources.
- Drop unused columns.
- Combine equivalent transformations.
- Reorder joins using statistics.
- Simplify expressions.
- Introduce partial aggregation to cut data before shuffles.

Valid rewrites must preserve semantics. If a filter has side effects, an expression is nondeterministic, or processing order matters, the optimizer may not reorder arbitrarily.

### 2.3. Physical Plan

The physical plan chooses concrete execution mechanisms: scan type, hash vs. broadcast exchange, hash vs. sort-merge join, local vs. global aggregate, chained operators vs. separate tasks.

This is where you verify whether an optimization idea materialized into the execution structure.

### 2.4. Runtime Graph

Upon submission, the runtime may:
- Split stages into tasks/subtasks.
- Assign workers and slots.
- Choose or adjust parallelism.
- Create channels and network connections.
- Apply adaptive execution if supported.
- Retry tasks or switch execution regions on errors.

Plans printed before execution may not reflect runtime adaptations. Capture both pre-execution plans and the runtime graph/plan once the runtime decides.

## 3. Reading a Graph from Source to Sink

Start at the source and trace data flow toward the sink. For each node, identify inputs, outputs, record/byte counts, parallelism, state, and boundaries.

```mermaid
flowchart LR
    S[Source scan] --> F[Filter]
    F --> P[Projection]
    P --> X["Exchange / repartition"]
    X --> A[Aggregate]
    A --> K[Sink]
```

| Component | Meaning | What to check |
|---|---|---|
| Source/Scan | Reads files, logs, databases, or streams | Partitions, splits, bytes read, pushdowns |
| Map/Transform | Transforms records | CPU time, input/output rates |
| Filter | Drops records failing a condition | Selectivity and filter placement |
| Projection | Keeps only required fields | Bytes/record and field pruning |
| Exchange | Moves data between tasks/partitions | Network bytes, shuffle, buffers |
| Join | Combines two inputs | Join key, strategy, skew, state |
| Aggregate | Groups and computes | Partial/final stages, state size |
| Window/Timer | Computes by event-time or processing-time | Watermarks, timers, late events |
| Sink | Writes results | Commit latency, throughput, retries |

### 3.1. Reading Data Direction

Some tools print sinks at the top and sources at the bottom; others show sources first. Do not rely on line order. Follow arrows or parent/child relationships to trace data direction.

### 3.2. Do Not Confuse Nodes with Workers

One physical plan node may run across many parallel subtasks. One task chain can contain multiple operators. One worker can host multiple tasks. Therefore, node count in a diagram does not equal worker, thread, or partition count.

Look explicitly for fields such as parallelism, task count, partition count, slot assignment, and operator chains.

## 4. Common Fields in Plans

Field names vary by engine, yet these concepts appear consistently.

| Field | Meaning | How to use |
|---|---|---|
| Operator/type | Operation kind | Identify scans, filters, joins, aggregates |
| Estimated rows | Optimizer's predicted records | Catch bad cardinality estimates |
| Actual rows | Observed records | Measure selectivity and amplification |
| Estimated bytes | Predicted size | Estimate network/storage |
| Cost | Model-specific cost score | Compare within the same optimizer/model |
| Parallelism | Parallel execution units | Cross-check capacity and skew |
| Partitioning | Data division scheme | Identify locality and exchanges |
| Distribution | Hash, broadcast, singleton, etc. | Spot data movement |
| Output fields | Remaining columns/fields | Verify projection pruning |
| State size | State held by an operator | Predict checkpoint/restore impact |
| Chained operators | Operators inside the same task | Verify fusion/chaining |
| Exchange/shuffle | Data exchange boundary | Find network costs |
| Spill | Temporary data written to disk | Spot memory shortages or skew |

### 4.1. Estimated Rows vs. Actual Rows

If the optimizer predicts 1 million records yet the runtime receives 100 million, join orders or memory sizing may be wrong. Large gaps can stem from stale statistics, skew, correlated fields, or streams without stable cardinality.

A simple ratio:

\[
EstimateError=\frac{ActualRows}{EstimatedRows}
\]

This ratio flags divergence without explaining its cause. If estimated rows equal 0 while actual rows exceed 0, the ratio is undefined; use absolute difference and inspect optimizer statistics and assumptions. Inspect per operator and per partition.

### 4.2. Cost Is Not Real Elapsed Time

Cost is typically a unitless score computed by the optimizer from CPU, I/O, cardinality, or heuristics. A cost of 100 does not mean 100 ms. Compare cost only within the same engine, version, and optimizer configuration; use runtime duration to judge actual performance.

## 5. Reading Sources and Checking Pushdown

Sources are usually where data can be shrunk earliest. Check:
- How many partitions/splits are read?
- Is partition pruning active?
- Are filters pushed down to the connector/database?
- Is projection pushdown active?
- Does the source read more bytes or records than necessary?
- Are any predicates running only after data crosses the network?

### 5.1. Filter Pushdown

Suppose a source has 100 million records and only 10% have status `PAID`. If the connector supports predicate pushdown, the source can return only matching records. If filtering runs only after scanning and transmitting everything, downstream network and CPU still process 100 million records.

In plans, look for markers like pushed filters, predicates, partition filters, or scan conditions. Then verify source input vs. output rows/bytes at runtime.

### 5.2. Projection Pruning

If a pipeline uses only `account_id` and `amount`, reading 40 extra unused fields increases I/O, serialization, and network traffic.

The plan should show a narrowed field list. On columnar files, projection pruning lets sources read only needed columns; on row-based sources, benefits can differ.

### 5.3. Predicates That Cannot Push Down

A predicate may stay unpushed because:
- The connector does not support that expression.
- A function has no translation to the source's query language.
- Cast or timezone semantics are incompatible.
- The expression is nondeterministic.
- The condition depends on state or another operator's output.

The plan shows where the predicate sits. Runtime bytes/rows show whether it actually cut read volume or merely dropped records post-scan.

## 6. Reading Exchanges, Repartitions, and Shuffles

Exchanges are among the most critical nodes when reading physical plans. They reveal where data changes distribution across operators or workers.

| Exchange type | Purpose | Risk |
|---|---|---|
| Hash exchange | Colocates identical keys in the same partition | Hot keys, network shuffle |
| Range exchange | Splits data by value ranges | Skew from uneven ranges |
| Broadcast exchange | Replicates a small input to many workers | Memory scales with worker count |
| Round-robin | Spreads records evenly by turn | Can break locality/ordering |
| Gather/singleton | Collects onto a single task | Single task becomes a bottleneck |

### 6.1. Hash Exchange

Joining or aggregating on `account_id` usually requires colocating records sharing a key. The plan shows hash partitioning on that key.

Check:
- Does the key match the join/group-by?
- Are there exchanges both before and after a join?
- Does partition count fit parallelism?
- Does one partition hold excessive records or state?
- Did network bytes shrink after optimization?

### 6.2. Broadcast Exchange

When one input is small, broadcast avoids shuffling a huge input. Yet the input is copied to many workers, so total memory/network grows with worker count. If statistics misclassify a large table as small, broadcast can trigger memory pressure or OOMs.

### 6.3. Exchanges and Backpressure

Network exchanges have buffers and channels. If a consumer slows down, queues fill and backpressure propagates to producers. Inspect queue bytes, oldest age, network utilization, and backpressure time around those boundaries.

## 7. Reading Join Strategies

A join plan should show:
- Which two inputs are joined?
- What are the join key and join type?
- Are there pre-join filters?
- How is data partitioned?
- Are there broadcasts or shuffles?
- Does the join hold large state or sort buffers?

### 7.1. Broadcast Hash Join

Fits when one side is small enough to broadcast and hold in memory on each worker. Avoids shuffling the large input, yet watch total copies and peak memory.

### 7.2. Shuffle Hash Join

Both inputs distribute by the join key, then each partition runs a local hash join. Network cost can be high, yet it fits when both sides are large and partitioning is balanced.

### 7.3. Sort-Merge Join

Both inputs are sorted or already ordered appropriately and merged by key. Effective on large datasets, yet sorting/spilling costs heavy I/O when inputs are unsorted.

### 7.4. Nested-Loop Join

Reasonable when one side is tiny or predicates are non-equi; extremely costly if both inputs are large. Check estimated/actual rows and comparison counts.

### 7.5. Join Skew

Average partition load may look small while one hot key dominates data. Signs:
- One task has vastly higher duration.
- One partition holds far more bytes/records.
- Some workers sit idle while one stays busy.
- Spills concentrate in a few tasks.
- High tail latency.

Plans show keys and partitioning strategies, yet per-task runtime metrics are needed to confirm skew.

## 8. Reading Aggregate and Window Operators

Distributed aggregation typically splits into two stages:

```text
Source
  -> Partial Aggregate (local worker)
  -> Hash Exchange (group key)
  -> Final Aggregate
  -> Sink
```

Partial aggregation computes interim results on workers, cutting records sent across the network. Final aggregation merges partial results by key.

### 8.1. When Is Partial Aggregation Effective?

When each worker receives many records across far fewer distinct group keys, partial aggregation sharply reduces shuffle volume.

When nearly every record has a distinct key, partial outputs nearly equal input records and gains are slim. The plan confirms partial/final stages; runtime rows in/out and shuffle bytes prove whether data actually shrank.

### 8.2. Stateful Aggregates and Windows

In stream processing, aggregates/windows retain keyed state, timers, and watermarks. Inspect in the plan:
- State backend or state descriptors.
- Key partitioning.
- Window assigners and triggers.
- Allowed lateness and cleanup.
- Watermark inputs/outputs.
- State bytes and checkpoint duration.

An aggregate operator that runs fast in steady state yet leaks unbounded state or stalls checkpoints is not a good optimization.

## 9. Reading Operator Fusion and Task Chains

Plans often display operator chains or fused stages. Check:
- Which operators are chained?
- Which boundaries create network exchanges?
- Does a chain contain an I/O-bound stage?
- How is chain parallelism chosen?
- When a task fails, which operators belong to the restart unit?
- Do operators' states keep stable identities?

Fusion usually cuts scheduling, serialization, and network overhead between operators. Yet it can let a slow stage stall an entire chain and widen restart scope. Reading the plan reveals structure; operator-level metrics verify whether the chain actually helps.

## 10. Reading Parallelism and Partitioning

Too little parallelism underutilizes CPU/network; too much increases scheduling, connection, buffer, and state-metadata overhead.

Check:
- Are there enough source partitions/splits to keep workers busy?
- Does parallelism exceed useful partitions?
- Do exchanges produce the right downstream partition count?
- Are key groups distributed evenly?
- Does the sink have enough partitions/concurrency?
- Is there a singleton operator on the main throughput path?

A single operator at parallelism 1 can bottleneck the entire job even when other stages run 64 tasks. Never look only at total worker count.

### 10.1. Parallelism and Capacity

Increasing parallelism helps only when work is divisible and downstream has capacity. If the bottleneck is an API quota, sink transaction, or a single hot key, adding workers only adds queued requests and contention.

### 10.2. Partition Counts and State Ownership

For stateful operators, changing parallelism alters key-group ownership. Verify that the runtime supports checkpoint rescaling with accurate state mapping. A new plan may look cleaner yet fail to restore from an older checkpoint if topology/state mappings are incompatible.

## 11. Reading Plans in Batch vs. Streaming

Many concepts overlap, yet runtime meanings differ.

| Topic | Batch | Streaming |
|---|---|---|
| Input | Bounded scope | Potentially unbounded |
| Stage completion | May wait for full stage completion | Operators run continuously |
| Exchange | Stage-based shuffle | Continuous network channels/partitions |
| Backpressure | Can affect stages and spills | Propagates demand/pressure continuously |
| State | Typically scoped to stage/job | Long-lived across events |
| Progress | Rows/bytes/task completion | Watermark/frontier, lag, and in-flight work |
| Recovery | Retry stage/task and reread input | Checkpoints, replay, state restore |
| Finality | Job/batch completes | Windows/epochs finalize while graph keeps running |

### 11.1. Reading Progress in Streaming Plans

A static plan cannot tell where watermarks currently sit. Use runtime graphs or dashboards to inspect per-source/per-operator watermarks, input lag, backpressure, state size, and checkpoints.

### 11.2. Reading Async Boundaries

An async operator can hold many in-flight requests. Plans may show concurrency or async stages; runtime metrics must reveal pending requests, queue age, timeouts, retries, and response latency.

If concurrency is too high, APIs or memory overload. If too low, throughput drops while CPU sits idle.

## 12. Estimated Plans vs. Executed Plans

Pre-run plans rely on statistics. Runtimes with adaptive execution can alter join strategies, partition counts, or stages after observing real data.

Collect:

1. Initial plan before submission.
2. Optimized/physical plan after optimization.
3. Runtime graph after scheduling.
4. Executed plan or SQL query profile after completion.
5. Per-operator/per-task metrics.

### 12.1. Why Can Plans Change?

- Stale statistics or wrong cardinality estimates.
- Runtime adaptive execution.
- Source splits/partitions discovered at runtime.
- Retries or rescaling.
- Dynamic filtering.
- Broadcast thresholds reacting to actual data sizes.
- Operator chaining determined by runtime configuration.

Archiving only pre-run plans risks analyzing a graph that never actually executed that way.

### 12.2. Tools for Inspecting Plans

Depending on the engine, tools provide:
- SQL `EXPLAIN` in logical/physical forms.
- `EXPLAIN ANALYZE` or query profiles with actual rows/timings.
- Job graph/DAG visualizations.
- Operator/task metrics.
- Checkpoint details and backpressure views.
- Runtime traces or execution event logs.

Command names, detail levels, and semantics vary across engines. Consult version-specific docs; never assume `EXPLAIN` always shows actual runtime behavior.

## 13. Before-and-After Optimization Example: Revenue Aggregation

Suppose a source holds 100 million order records averaging 1 KB each. The pipeline needs only `PAID` orders, two fields (`account_id` and `amount`), and sums by account.

### 13.1. Plan Before Optimization

```text
Source Scan: 100,000,000 rows, 1 KB/row
  -> Deserialize all fields
  -> Exchange (all order columns)
  -> Filter status = 'PAID'
  -> Project account_id, amount
  -> Final Aggregate by account_id
  -> Sink
```

Visible issues:
- Filter runs after exchange, so non-matching records cross the network.
- All fields are deserialized and transmitted despite needing only two.
- Aggregate has only one stage, shuffling all records by `account_id`.
- No evidence of source pruning or partial aggregation.

### 13.2. Expected Plan After Optimization

```text
Source Scan:
  pushed filter = status = 'PAID'
  projected fields = account_id, amount
  -> Partial Aggregate by account_id (local)
  -> Hash Exchange (account_id)
  -> Final Aggregate by account_id
  -> Sink
```

Expected new plan:
- Source returns only `PAID` records if connector supports filter pushdown.
- Reads only two needed fields if source supports projection pruning.
- Partial aggregation cuts records before the shuffle.
- Hash exchange transfers only partial results by `account_id`.
- Final aggregation merges results.

### 13.3. Checking with Illustrative Numbers

Assuming 10% of orders are `PAID`, projection shrinks records to 100 bytes, and partial aggregation reduces to 2 million partial rows:

| Indicator | Before | Expected after |
|---|---:|---:|
| Source rows read | 100M | Potentially 10M if filter pushdown works |
| Fields deserialized | All | 2 fields if projection pushdown works |
| Bytes sent across exchange | Nearly 100 GB | Depends on partial rows and partial size |
| Rows entering final aggregate | 100M before filter/shuffle | 2M partial rows |
| Aggregate stages | Final | Partial + final |

These figures are illustrative. If the source lacks predicate pushdown, it may still read 100M records and filter locally. If nearly every account has only one order, partial aggregation reduces very little. Only runtime metrics prove real gains.

## 14. Process for Reading Plans to Verify Optimizations

### Step 1 — State the Change to Verify

Write concrete hypotheses, such as:
- Filter pushed down to the source.
- Exchange bytes dropped via partial aggregation.
- Join avoided a large shuffle by broadcasting a small input.
- Fusion reduced serialization and scheduling overhead.
- Higher parallelism lowered task duration without inflating state/queues.

Avoid vague claims like "the plan looks cleaner."

### Step 2 — Capture Baseline

Record:
- Logical/physical plans.
- Runtime graph.
- Source input rows/bytes.
- Operator input/output rows.
- Exchange/shuffle bytes.
- CPU/busy/backpressure.
- State/checkpoint size and duration.
- Latency p50/p95/p99.
- Sink throughput/commit latency.
- Restore/replay time if optimization affects recovery.

### Step 3 — Inspect the Relevant Nodes

Follow data from source to sink. Inspect filters, projections, exchanges, joins, aggregates, chains, and sinks. Note which operators changed and which nodes the optimizer added.

### Step 4 — Compare Estimated vs. Actual

Spot nodes with large estimate divergences. If the optimizer mispredicts cardinality, the new plan may choose poor join strategies or parallelism. Refresh statistics or enable dynamic/adaptive strategies if supported.

### Step 5 — Measure Runtime Under Identical Workloads

Keep input distribution, concurrency, parallelism, checkpoint intervals, sink semantics, and warm-up identical. Measure over the same window—avoid comparing a warm-cache run against a cold start.

### Step 6 — Check Tails and Skew

Do not compare averages alone. Inspect the slowest task, largest partition, queue age p95/p99, spills, and worker utilization. One skewed task can dominate stage completion time.

### Step 7 — Verify Correctness

Compare counts, aggregates, key coverage, event IDs, late records, duplicates, and output revisions. An optimization is valid only when semantics remain intact.

### Step 8 — Test Failure Paths

Inject worker failures, checkpoint failures, or downstream slowdowns. Measure restart scope, restore duration, replay distance, and time-to-catch-up. A plan that runs fast while healthy yet blows recovery SLAs is a trade-off that must be surfaced.

### Step 9 — Conclude with Evidence

Document:
- Which plan elements changed.
- Which metrics improved and by how much.
- Which metrics regressed.
- Which correctness checks ran.
- Workload or engine version limitations.
- Whether rollback or further monitoring is needed.

## 15. Metrics to Cross-Check Against Plans

| Metric | Plan link | Used to verify |
|---|---|---|
| Source rows/bytes | Scan, filter, projection | Pushdown/pruning |
| Operator input/output rows | Filter, map, aggregate | Selectivity and amplification |
| Exchange bytes | Shuffle/broadcast/gather | Data movement |
| Per-task rows/bytes | Partitioning | Skew |
| CPU time/busy time | Operator/chain | Compute bottlenecks |
| Queue depth/age | Boundary/channel | Buffering and backpressure |
| Network throughput | Exchange/channel | Network bottlenecks |
| Spill bytes | Join/sort/aggregate | Memory pressure |
| State bytes | Stateful operators | Checkpoint/restore cost |
| Watermark lag | Streaming operators | Event-time progress |
| Checkpoint duration/size | State/channel topology | Recovery overhead |
| Restore duration | State placement/restart scope | Recovery performance |
| Replay records/bytes | Source offset/checkpoint | Recovery work |
| Sink commit latency | Sink strategy | End-to-end completion |

### 15.1. Throughput Up, Latency Worse

Larger batches can raise throughput yet raise queueing latency and p99. The new plan pays off only if SLAs accept that trade-off.

### 15.2. CPU Down, Network Up

Fusion or pushdown can cut CPU in one stage while triggering a larger exchange/broadcast. Inspect total bytes and end-to-end duration.

### 15.3. Faster Checkpoints, Slower Restores

Checkpoints may write less state or skip alignment, yet recovery may need to replay more input or read heavy channel data. Evaluate both write and restore paths.

## 16. Reading Plans Under Backpressure

When downstream slows down, the physical plan shows boundaries where pressure propagates. Yet plans do not show how full queues currently are; combine with runtime metrics.

Trace:
1. Is the sink committing slowly or throughput-capped?
2. Is the operator right before the sink busy or blocked?
3. Are queues/channels between two stages growing?
4. At which stage does backpressure start?
5. How far back toward the source does pressure propagate?
6. Is one skewed partition stalling other partitions?
7. Are checkpoint barriers stuck at that same boundary?

If a plan has an exchange yet runtime bytes are tiny, the exchange is likely not the bottleneck. If a plan looks tidy yet an operator chain sits backpressured most of the time, fusion will not boost real throughput.

## 17. Reading Plans to Predict Recovery

When reading a plan, mark elements impacting recovery:

- Stateful operators and state owners.
- Checkpoint barrier paths.
- Network channels and in-flight data.
- Durable queues/logs.
- Source offsets/partitions.
- Sink transaction/commit boundaries.
- Operator IDs and topology versions.
- Restart regions or task chains.

### 17.1. Questions to Answer

- When a given task fails, does the runtime restart the task, a region, or the entire graph?
- Which state must be restored?
- How many records must the source replay?
- Is channel data included in checkpoints?
- Has the sink already committed outputs?
- Are operator identities compatible with older checkpoints?
- Can new parallelism restore state from old key groups?
- Is recovery capacity sufficient to catch up with live input?

### 17.2. Plans Do Not Replace Recovery Drills

A plan reveals boundaries and state owners, yet does not prove restores succeed. Run failure drills to verify actual checkpoints, compatibility, source retention, sink idempotency, and RTO.

## 18. Java 17: Measuring Per-Stage Latency and Errors

The example below adds lightweight instrumentation per pipeline function. It tracks call counts, failures, total elapsed time, and max elapsed time—useful for adding operator-level metrics when experimenting with small Java pipelines.

This is not an execution-plan parser or production benchmark. In real systems, rely on runtime metrics, tracing, and engine profilers; custom instrumentation is only a supplementary observation layer.

```java
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.LongAdder;
import java.util.function.Function;

public class StageProbeDemo {
    static final class StageProbe<I, O> {
        private final String name;
        private final Function<I, O> function;
        private final LongAdder calls = new LongAdder();
        private final LongAdder failures = new LongAdder();
        private final LongAdder totalNanos = new LongAdder();
        private final AtomicLong maxNanos = new AtomicLong();

        StageProbe(String name, Function<I, O> function) {
            this.name = name;
            this.function = function;
        }

        O apply(I input) {
            long started = System.nanoTime();
            calls.increment();

            try {
                return function.apply(input);
            } catch (RuntimeException error) {
                failures.increment();
                throw error;
            } finally {
                long elapsed = System.nanoTime() - started;
                totalNanos.add(elapsed);
                maxNanos.accumulateAndGet(elapsed, Math::max);
            }
        }

        void printStats() {
            long count = calls.sum();
            double averageMicros = count == 0
                ? 0.0
                : totalNanos.sum() / 1_000.0 / count;
            double maximumMicros = maxNanos.get() / 1_000.0;

            System.out.printf(
                "%s calls=%d failures=%d avg=%.2f us max=%.2f us%n",
                name, count, failures.sum(), averageMicros, maximumMicros
            );
        }
    }

    public static void main(String[] args) {
        StageProbe<String, Integer> parse =
            new StageProbe<>("parse", Integer::parseInt);

        StageProbe<Integer, Integer> normalize =
            new StageProbe<>("normalize", value -> value * 2);

        StageProbe<Integer, Boolean> filter =
            new StageProbe<>("filter", value -> value % 4 == 0);

        long accepted = 0;

        for (int index = 0; index < 100_000; index++) {
            Integer parsed = parse.apply(Integer.toString(index));
            Integer normalized = normalize.apply(parsed);

            if (filter.apply(normalized)) {
                accepted++;
            }
        }

        parse.printStats();
        normalize.printStats();
        filter.printStats();
        System.out.println("Accepted records=" + accepted);
    }
}
```

Save as **StageProbeDemo.java**, compile with **javac StageProbeDemo.java**, and run **java StageProbeDemo** on JDK 17 or later.

### 18.1. Using the Results

- Call counts verify record counts passing each stage.
- Failures highlight stages throwing errors or seeing invalid data.
- Average time indicates mean per-call cost.
- Maximum time is only the single-run peak, not a substitute for p95/p99 histograms.
- Compare before/after with identical inputs and warm-up; never draw conclusions from a single short run.

## 19. Common Mistakes When Reading Execution Plans

**Reading only the logical plan.** It hides exchanges, join strategies, and task parallelism.

**Trusting estimated rows as actual measurements.** Statistics may be stale or miss skew.

**Treating cost as milliseconds.** Cost is an optimizer-model score.

**Seeing a filter in the plan and assuming pushdown.** The filter may sit after the source scan; inspect pushed predicates and bytes read.

**Seeing partial aggregation and assuming shuffles shrunk.** If keys are nearly unique, partial outputs remain nearly as large as inputs.

**Counting nodes to infer workers.** Nodes, tasks, subtasks, and workers are distinct concepts.

**Looking only at average task time.** One slow partition can dictate stage completion.

**Ignoring adaptive execution.** Final runtime plans can differ from initial plans.

**Judging throughput while ignoring p99.** Queues and batching can inflate tail latency.

**Ignoring checkpoints and restores.** A plan fast while healthy can be costly on failures.

**Comparing two plans on different workloads.** Differing input distributions, caches, or parallelism invalidate comparisons.

**Skipping output correctness checks.** A faster plan that alters semantics is not a valid optimization.

## 20. Practice Exercise: Verifying an Order Pipeline Optimization

### Context

A pipeline ingests order events, filters `PAID` orders, joins account details, and computes revenue per account. The current plan has:
- Source scan reading all fields.
- `PAID` filter after exchange.
- Shuffle hash join.
- Single-stage aggregation.
- Batch-writing sink.

The engineering team proposes:
- Pushing filters and projections down to the source.
- Broadcasting the small account table.
- Adding partial aggregation.
- Increasing parallelism on the source and aggregate stages.

### Requirements

Read before/after plans and prove the changes benefit real workloads without hurting recovery.

### Implementation Steps

1. Save baseline logical plan, optimized plan, physical plan, and runtime graph.
2. Record estimated/actual rows at source, filter, join, and aggregate.
3. Verify whether the source actually performs filter/projection pushdown.
4. Confirm the broadcast table is genuinely small and fits within every worker's memory budget.
5. Verify whether partial aggregation reduces rows/bytes before the exchange.
6. Inspect parallelism, partition counts, and skew by account key.
7. Measure exchange bytes, spills, CPU, queue age, and p95/p99 latency.
8. Measure state bytes, checkpoint size/duration, and restore times.
9. Run identical input distributions, warm-ups, and sink semantics for both plans.
10. Inject worker failures and measure replay distance and time-to-catch-up.
11. Compare output counts, total amounts, account coverage, event IDs, and duplicates.
12. Write conclusions documenting improved metrics, regressed metrics, and limitations.

### Acceptance Criteria

- Execution plan reflects the proposed pushdown, projection, and partial aggregation.
- Actual source bytes/rows and exchange bytes are measured, not inferred solely from estimated cost.
- Broadcast introduces no abnormal memory pressure or spilling.
- Higher parallelism creates no new hot partitions or sink bottlenecks.
- p95/p99 latency and queue age stay within SLA.
- Checkpoints/restores remain within RTO.
- Outputs preserve correctness with zero duplicates or losses.
- Conclusions record baseline, candidate, workload, metrics, and reproducible measurement methodology.

## 21. Plan-Reading Checklist Before Concluding Optimization

1. **Plan type:** Are you reading a logical, optimized logical, physical, or runtime graph?
2. **Source:** Are partition pruning, filter pushdown, and projection pruning actually present?
3. **Rows/bytes:** How far do estimated and actual rows/bytes diverge?
4. **Operators:** Do filters, maps, joins, aggregates, and sinks keep valid order and semantics?
5. **Exchanges:** Were any new hash, broadcast, range, gather, or shuffle exchanges added?
6. **Joins:** Are strategy, keys, cardinality, and skew appropriate?
7. **Aggregates:** Do partial/final stages reduce data before the exchange?
8. **Fusion:** Which chains formed, and do any hold I/O-bound stages or large state?
9. **Parallelism:** Do task/partition counts fit inputs and capacity?
10. **State:** Did state bytes, timers, or key-group ownership change?
11. **Backpressure:** What are queue depths, channels, oldest ages, and blocked times?
12. **Checkpoints:** What are barrier alignment, in-flight bytes, snapshot sizes, and durations?
13. **Recovery:** What are restart scope, restore bytes, replay distance, and catch-up time?
14. **Sink:** Are commit latency, retries, and idempotency preserving semantics?
15. **Correctness:** Do output counts, key coverage, event IDs, and aggregates match?
16. **Experiments:** Did baseline/candidate share workloads, warm-ups, and measurement windows?
17. **Conclusion:** Are improvements, regressions, and limitations explicitly stated?

Reading execution plans connects optimization intent with the structure the runtime actually selects. Logical plans state what must be computed; physical plans show how operators, exchanges, joins, and partitions are arranged; runtime graphs alongside metrics reveal how those choices behave under real load. An optimization is verified only when the plan shows the intended changes, actual measurements confirm gains at the right bottleneck, outputs remain correct, and recovery still meets its targets.
