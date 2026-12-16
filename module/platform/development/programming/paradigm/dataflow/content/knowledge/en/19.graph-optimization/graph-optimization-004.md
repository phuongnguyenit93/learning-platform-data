# Operator Fusion and Reducing Data Movement Costs

A dataflow graph is commonly built from small operators such as `filter`, `map`, `flatMap`, `project`, `aggregate`, and `sink`. This decomposition makes pipelines easier to read, reuse, and test. However, if the runtime executes each operator as an independent stage, each boundary can add function calls, intermediate objects, queues, serialization, or memory read/write passes.

**Operator fusion** merges compatible operators into a single execution unit to reduce intermediate overhead. For instance, instead of creating a new list after `filter` and iterating over that list to `map`, the runtime can filter and transform each record in the same loop. When data does not have to cross a distributed boundary, fusion can reduce allocations, memory traffic, and scheduling overhead.

However, fusion is not always desirable. A boundary may be necessary to shuffle data, run in parallel, isolate failures, hold state, checkpoint, or exert backpressure. Graph optimization must balance execution cost against semantics, observability, and schedulability.

This lesson belongs to the **Graph Optimization** chapter of the `DATAFLOW_PROGRAMMING` module. We examine operator/loop fusion, predicate and projection pushdown, materialization elimination, cost models for data movement, boundaries that should not be fused, Java examples, and verification methods.

## Learning Objectives

After this lesson, you can:

1. Explain operator fusion and loop fusion using before/after optimization graphs.
2. Identify costs of intermediate materialization, object allocation, queues, and stage scheduling.
3. Apply predicate pushdown, projection pushdown, and consecutive transformation fusion.
4. Distinguish vertical fusion, horizontal fusion, and code generation/vectorization.
5. Identify boundaries to preserve, such as shuffle, repartition, async I/O, stateful operators, and side effects.
6. Evaluate the impact of fusion on parallelism, backpressure, checkpoints, metrics, and failure isolation.
7. Use a cost model and benchmarks to determine whether an optimization delivers real improvements.

## 1. Why Does Operator Fusion Reduce Costs?

Consider the pipeline:

```mermaid
flowchart LR
    S["Source"] --> F["Filter"]
    F --> M["Map"]
    M --> P["Project fields"]
    P --> K["Sink"]
```

If each node materializes its output into a separate collection/queue, a record may be read, allocated as a new object, written into a buffer, read again, and forwarded across multiple hops. With N records and K materialization boundaries, data movement grows with the number of intermediate hops a record traverses.

Fusion turns compatible nodes into a single execution pipeline:

```mermaid
flowchart LR
    S["Source"] --> X["Fused operator\nfilter → map → project"]
    X --> K["Sink"]
```

Rather than writing the full output of `filter` to an intermediate structure and reading it back, the fused operator can:

1. Read one record.
2. Check the predicate.
3. If satisfied, compute the required fields.
4. Emit the result downstream.

Records rejected by the filter do not need output objects allocated. Retained records flow directly to the next operator without materializing the full intermediate set.

### Cost Categories Reduced

| Cost | Why fusion can reduce it |
| --- | --- |
| **Intermediate allocation** | Eliminates creating intermediate collections/records per stage. |
| **Memory traffic** | Reduces writing and reading back the same data from RAM/cache. |
| **Function dispatch** | Enables inlining or generating code that invokes transforms directly. |
| **Queue/buffer overhead** | Can drop queues between operators running synchronously in the same task. |
| **Scheduling overhead** | Fewer small stages/tasks to coordinate. |
| **Serialization** | When operators run in the same process/partition, data need not be encoded/decoded between nodes. |

Fusion does not eliminate business computation. It reduces implementation overhead between computations. If a pipeline is bound by network shuffle, disk I/O, or a very heavy processing function, fusion alone may yield only modest gains.

## 2. Operator Fusion and Loop Fusion

### Operator Fusion

Operator fusion merges multiple dataflow nodes into a single execution unit. The runtime can run consecutive operators on the same thread/task and pass records via direct calls or internal callbacks.

For example, `filter → map → sink` can execute record-by-record instead of creating three independent physical stages. Logical nodes can still exist in the plan for optimization, lineage, and metrics; fusion primarily changes the execution plan.

### Loop Fusion

Loop fusion merges multiple passes over the same data into a single pass. Example:

Note: Java Streams typically execute intermediate operations like `filter` and `map` lazily within a single traversal when driven by a terminal operation; they do not automatically allocate an intermediate list after each operator. The example below intentionally calls `toList()` between two pipelines to illustrate an explicit materialization boundary.

```java
// Two passes: filter creates an intermediate list, map iterates over it again.
List<Integer> selected = values.stream()
        .filter(value -> value > 10)
        .toList();
List<Integer> doubled = selected.stream()
        .map(value -> value * 2)
        .toList();
```

This can be written as a single pass:

```java
List<Integer> doubled = new ArrayList<>();
for (int value : values) {
    if (value > 10) {
        doubled.add(value * 2);
    }
}
```

In the fused version, each input is visited once and no `selected` list is created. If only the sum of transformed values is needed, aggregation can happen directly inside the loop without creating `doubled` either.

### Vertical and Horizontal Fusion

- **Vertical fusion:** merging sequential operators along the same data path, such as `filter → map → project`.
- **Horizontal fusion:** merging branches or computations that read the same input to share scanning/record decoding, such as computing `count` and `sum` simultaneously over the same stream.

Horizontal fusion reduces repeated source reads, yet requires managing branches with differing speeds and independent failures. If one branch slows down, sharing a source or buffer can backpressure the other branches as well.

## 3. Predicate Pushdown and Projection Pushdown

Fusion reduces cost between operators; **pushdown** reduces the amount of data entering costlier operators. The two techniques often go together.

### Predicate Pushdown

Predicate pushdown moves filtering conditions as close to the source as possible. If the source supports filtering, the system reads or transmits only matching records.

```mermaid
flowchart TD
    A["Before: scan all columns/rows"] --> B["Deserialize all records"]
    B --> C["Filter status = PAID"]
    C --> D["Join / Aggregate"]
```

After pushdown:

```mermaid
flowchart TD
    A["Source scan with predicate"] --> B["Read matching records only"]
    B --> C["Join / Aggregate"]
```

Example query:

```sql
SELECT customer_id, amount
FROM orders
WHERE status = 'PAID'
  AND created_at >= TIMESTAMP '2026-12-01 00:00:00';
```

If the storage engine supports predicate pushdown, the condition can be applied directly during scan/partition metadata or file reading. This reduces bytes read, records deserialized, and data forwarded downstream.

Not every predicate can be pushed down. Conditions invoking nondeterministic functions, depending on external state, or having differing semantics between source and runtime may be unsafe. Null semantics, collation, timezone, and data types must be preserved.

### Projection Pushdown

Projection pushdown reads only the columns downstream actually needs. If a table has 80 columns yet the pipeline only uses `customer_id`, `status`, and `amount`, the reader does not need to materialize the remaining 77 columns.

```text
Input schema: 80 columns
Required fields: customer_id, status, amount
Projected schema: 3 columns
```

Projection reduces I/O, network bytes, allocations, and serialization costs. With columnar storage, readers can skip unneeded column chunks entirely.

### Combining Filters and Projections

The typical optimization order is to push predicates and projections as close to the source as possible, then fuse the remaining lightweight transformations. However, the optimizer must retain fields needed for predicates, join keys, or grouping keys even if those fields do not appear in the final output.

For example, output only needs `customer_id` and `total`, while a join needs `order_id` to match; the optimizer must keep `order_id` until after the join before dropping it.

## 4. Eliminating Materialization and Intermediate Data

Materialization occurs when a stage writes its entire result to a collection, buffer, file, or storage and a subsequent stage reads it back. It is useful for reuse, checkpointing, exchanges, or decoupling execution schedules; however, it can be wasteful when data is consumed exactly once.

### Materialize or Stream-Through?

| Situation | Usually appropriate choice | Reason |
| --- | --- | --- |
| Output used once by the next operator | Stream-through/fusion | No need to store the entire intermediate result. |
| Multiple branches share an expensive result | Controlled materialization/caching | Avoids recomputing the same upstream multiple times. |
| Shuffle or repartition required | Materialization/exchange boundary | Data must be distributed and fetched by target partition. |
| Checkpoint/recovery needed | State snapshots or runtime-durable intermediates | Must recover progress after failure. |
| Consumer needs random access or global sort | Appropriate materialization/buffer | Downstream operator must inspect across data ranges. |
| Data exceeds memory | Stream, spill, or external storage | Avoid holding the full dataset on the heap. |

### Eliminating Intermediate Collections

Example: computing the total amount of paid orders:

```java
// Creates an intermediate list after filter and map.
List<Long> paidAmounts = orders.stream()
        .filter(order -> order.status() == Status.PAID)
        .map(Order::amount)
        .toList();
long total = paidAmounts.stream()
        .mapToLong(Long::longValue)
        .sum();
```

This can be fused into a single terminal reduction:

```java
long total = orders.stream()
        .filter(order -> order.status() == Status.PAID)
        .mapToLong(Order::amount)
        .sum();
```

The latter version does not allocate `paidAmounts`. With large sources or continuous streams, avoiding intermediate result materialization can significantly reduce memory footprint.

### Reuse and Caching: Avoiding Wrong Optimizations

If two branches both invoke an expensive parse/lookup function, fusing each branch separately can execute that computation twice. In that case, caching/materializing once can be cheaper than recomputing. The decision depends on producer cost, data size, consumer count, lifetime, and invalidation capability.

## 5. Code Generation, Inlining, and Vectorization

Fusion can be implemented at multiple levels:

- **Runtime composition:** an operator calls the next operator directly within the same task.
- **Function inlining:** the compiler/runtime replaces small function calls with function bodies to cut dispatch and unlock further optimizations.
- **Loop fusion:** merging multiple traversal loops into one loop.
- **Generated operator:** generating specialized code for an operator chain known at plan time.
- **Vectorized execution:** processing a batch/vector of values together to leverage CPU SIMD and lower per-record overhead.

For example, instead of calling `filter` and `map` per object through multiple abstraction layers, the engine can generate a specialized operator:

```java
// Pseudocode of a generated fused operator.
while (input.hasNext()) {
    Row row = input.next();
    if (row.statusCode() == PAID) {
        output.collect(new Result(row.customerId(), row.amount() * TAX_FACTOR));
    }
}
```

Code generation reduces virtual dispatch and exposes multiple operations to the compiler in a single context. However, generated code can grow large, cost compile time, increase instruction-cache pressure, or complicate debugging. Fusion group size must be bounded with fallback when codegen is unsuitable.

### Vectorization Is Not the Same as Fusion

Vectorization processes multiple values in a batch, typically using columnar layouts or primitive arrays. Fusion combines steps; vectorization changes how each step processes data. The two techniques combine well: a fused vectorized pipeline can read a batch, apply a filter mask, transform columns, and write an output batch.

### When Is Vectorization Less Effective?

- Records have highly heterogeneous schemas or heavy object pointers.
- Processing functions have unpredictable branches or complex per-record logic.
- Batches are too small, making vector setup overhead larger than the benefit.
- Frequent conversions back and forth between row and column formats are required.

Never assume vectorized execution is always faster; benchmark on actual data, CPUs, and operators.

## 6. Boundaries Not to Fuse Arbitrarily

A graph boundary usually carries meaning for data, resources, or semantics. Deleting it can alter behavior or hurt operability.

| Boundary | Why keep it? | What can still be optimized? |
| --- | --- | --- |
| **Shuffle/repartition** | Must route records to the partition owning a key/range | Push filter/project before shuffle, combine locally, shrink payload. |
| **Global sort/barrier** | Must see full scope before emitting final order | Top-k, external sort, shrink fields and record counts before barrier. |
| **Async I/O** | Decouples I/O latency from compute and enables concurrency | Fuse lightweight request-prep/parsing; preserve in-flight limits and completion semantics. |
| **Stateful operator** | Has state, timers, key ownership, and checkpoint lifecycles | Fuse operators around state boundaries if ownership/ordering stay clear. |
| **Window/watermark** | Has triggers, event-time progress, and cleanup | Fuse per-event transforms inside a window stage; preserve trigger semantics. |
| **Side effect/sink** | Has transactions, retries, and idempotency boundaries | Fuse normalization before commit; do not drop commit protocols. |
| **Error isolation** | Needs per-record, per-partition, or per-service fault isolation | Fuse selectively; keep retry/quarantine boundaries if needed. |

### Shuffle Boundary

`map → filter → project` can typically be fused before a shuffle to reduce payload. However, if downstream needs hash partitioning by key, the exchange must still exist. Fusing across a shuffle can only happen if the runtime adopts another exchange strategy that still guarantees every key reaches the right partition.

### Async Boundary

An async operator may have many in-flight requests completing out of send order. If fusion eliminates the queue/demand boundary or alters output ordering, semantics can change. Correlation IDs, concurrency limits, timeouts, cancellation, and ordered/unordered completion rules must be preserved.

### Stateful and Checkpoint Boundaries

Lightweight parsing/filtering can be fused right before keyed state, but state must never be updated outside the checkpoint protocol or keys moved to tasks that do not own them. Fusion must preserve snapshot cuts, timers, watermarks, and state update order.

## 7. Cost Model: Computation or Data Movement?

Graph optimization should target actual bottlenecks. Execution time can be decomposed as:

\[
T_{total} \approx T_{compute} + T_{memory} + T_{network} + T_{disk} + T_{scheduling}
\]

Components often overlap when pipelines run concurrently, so this is a mental model rather than an exact sum across runtimes. Fusion primarily reduces `T_memory`, part of `T_compute` from dispatch/allocation, and `T_scheduling` across small operators. Predicate/projection pushdown can reduce `T_network` and `T_disk` by shrinking input bytes.

### Estimating Data Movement

With `N` records, average size `S` bytes, and `K` intermediate writes/reads, intermediate memory traffic is approximately:

\[
Bytes_{intermediate} \approx 2 \times N \times S \times K
\]

The factor of 2 represents one write pass and one read pass; actual traffic also depends on caching, object layout, compression, and copies. If fusion eliminates one materialization, it can avoid roughly `2NS` bytes of traffic at that boundary.

### Quantitative Example

Suppose 10 million records, averaging 64 bytes each. One intermediate collection written and read back has payload traffic roughly:

```text
10,000,000 × 64 × 2 = 1,280,000,000 bytes
≈ 1.28 GB (decimal), excluding object/header/allocator overhead
```

If the pipeline creates two similar intermediate collections, payload traffic approaches 2.56 GB. Fusion eliminating one collection can substantially lower memory traffic, though final speedup still depends on CPU, cache hits, GC, and source/sink speed.

### When Fusion Helps Little

- Operators mainly wait on networks or remote services.
- Shuffle bytes dominate runtime; reduce data before exchanges or address skew.
- A very heavy CPU-bound computation dominates runtime while dispatch overhead is tiny.
- Source/sink throughput is the hard bottleneck.
- The pipeline is already auto-fused/codegened by the runtime and benchmarks show no significant intermediate materialization left.

## 8. Scheduling, Parallelism, and Backpressure After Fusion

Fusion reduces the number of operator execution units, yet also reduces independent scheduling points. A long fused task can hold a thread longer and make load balancing harder if operators have very different costs.

### Impact on Parallelism

If `filter` is lightweight and `map` is lightweight, fusion usually helps because coordination overhead exceeds dispatch cost. If operator A is very light while operator B is heavy and needs independent scaling, fusion can force the entire group to share one parallelism level. Keeping a stage boundary allows B to have its own worker count or separate CPU/memory resources.

### Backpressure

Queues between operators absorb bursts and propagate demand signals upstream. Fusion removing a queue lowers buffer/memory usage, yet can place producer and consumer on the same call stack/thread. When the sink slows down, upstream blocks directly; confirm whether this behavior is desired.

### Batch Size and Yield Points

A fused loop processing millions of records continuously can monopolize a worker too long. The runtime may need yield/checkpoint points per batch or cap records per firing to maintain task fairness. Batches too small increase dispatch overhead; batches too large raise latency and slow cancellation responsiveness.

### Metrics After Fusion

When multiple logical operators become one execution unit, per-operator metrics can become hard to separate. The runtime should preserve logical operator IDs or instrumentation hooks so duration, input/output counts, and errors remain observable per logical node.

## 9. Java 17 Example: Fusion for Filter, Map, and Aggregate

The following example computes total amount and count of paid orders. The first version allocates an intermediate list after filter/map; the second fuses filter, transform, and aggregate into one traversal. The fused version avoids creating the intermediate `paidAmounts` list.

```java
import java.util.List;

public class OperatorFusionDemo {
    enum Status { PAID, PENDING, CANCELLED }

    record Order(String customerId, Status status, long amount) {}
    record Summary(long paidCount, long totalAmount) {}

    static Summary materialized(List<Order> orders) {
        List<Long> paidAmounts = orders.stream()
                .filter(order -> order.status() == Status.PAID)
                .map(Order::amount)
                .toList();

        long total = paidAmounts.stream()
                .reduce(0L, Math::addExact);
        return new Summary(paidAmounts.size(), total);
    }

    static Summary fused(List<Order> orders) {
        long count = 0;
        long total = 0;

        for (Order order : orders) {
            if (order.status() != Status.PAID) {
                continue;
            }

            long projectedAmount = order.amount();
            count = Math.addExact(count, 1L);
            total = Math.addExact(total, projectedAmount);
        }

        return new Summary(count, total);
    }

    public static void main(String[] args) {
        List<Order> orders = List.of(
                new Order("C1", Status.PAID, 100),
                new Order("C2", Status.PENDING, 50),
                new Order("C1", Status.PAID, 75),
                new Order("C3", Status.CANCELLED, 20)
        );

        System.out.println(materialized(orders)); // Summary[paidCount=2, totalAmount=175]
        System.out.println(fused(orders));        // Summary[paidCount=2, totalAmount=175]
    }
}
```

Both versions must yield the exact same result. `fused` visits each order once, accesses `amount` only after passing the filter, never allocates `paidAmounts`, and updates count/total immediately. Both use `Math.addExact` so both detect overflow rather than silently wrapping.

### Horizontal Fusion: Multiple Aggregates in One Pass

The same loop can compute multiple aggregates simultaneously:

```java
long paidCount = 0;
long paidTotal = 0;
long maxAmount = Long.MIN_VALUE;
for (Order order : orders) {
    if (order.status() != Status.PAID) continue;
    paidCount = Math.addExact(paidCount, 1);
    paidTotal = Math.addExact(paidTotal, order.amount());
    maxAmount = Math.max(maxAmount, order.amount());
}
```

A single scan serves count, sum, and max. This reduces repeated input scans, yet accumulator state grows with aggregate count and loop logic becomes more complex. If aggregates have widely different costs or need separate parallelism, keeping independent branches is sometimes better.

## 10. Preserving Semantics During Fusion

An optimization is only valid if observable behavior remains unchanged under the pipeline contract. Several subtle differences are easy to overlook:

### Ordering and Side Effects

If an operator has side effects (logging, mutating variables, calling APIs), fusion/reordering can change call order or execution count. Optimizers must not treat effectful functions as pure functions. Keep transformations pure and move side effects to controlled sink/commit boundaries.

### Exceptions and Error Boundaries

Two pipelines may yield identical outputs on clean inputs yet behave differently when a record throws an exception. If separate stages have operator-level retry/quarantine, fusion can cause an exception to propagate across the whole fused group. Define whether errors are caught per record, per operator, or per task; preserve error boundaries when they are part of semantics.

### Nulls, Type Conversions, and Overflow

Pushdown/fusion must preserve null rules, casts, decimal precision, timezones, string collation, and overflow behavior. For instance, moving `filter` past a cast can change which records fail: before optimization, the cast ran only on records surviving the filter; after reordering, the cast may run on records that would have been discarded.

### Short-Circuiting and Cancellation

`limit`, `take`, `findFirst`, or `anyMatch` can stop upstream early. Fusion must not continue processing records past the short-circuit point if doing so produces observable side effects or resource usage. For async operators, cancellation must propagate to in-flight requests.

### Nondeterminism and Concurrency

If operators run in parallel, output order can differ from input order. Fusion can accidentally serialize or increase concurrency; both can change timing and ordering. Only reorder when semantics permit—for example, associative/commutative aggregates with well-defined numerical types and rounding rules.

## 11. Graph Optimization Process

An optimizer usually transforms the logical plan first, then selects a physical execution plan. A sound process includes:

1. **Normalize plan:** standardize expressions, types, and operators so equivalent patterns can be matched.
2. **Push filters:** move predicates as close to the source as semantics allow.
3. **Push projections:** keep only fields needed for predicates, joins, grouping, and outputs.
4. **Simplify expressions:** constant folding, eliminating redundant casts/transforms, and common subexpression elimination when safe.
5. **Fuse compatible operators:** merge stateless transformations or operators that can share an execution loop.
6. **Choose physical boundaries:** preserve shuffle, state, async, sort, checkpoint, and sink commit boundaries where needed.
7. **Estimate cost:** evaluate selectivity, row width, partition count, memory, network bytes, and parallelism.
8. **Instrument and compare:** compare plans before/after and benchmark on representative data.

### Common Rewrite Rules

| Rewrite | Before | After | Condition |
| --- | --- | --- | --- |
| Filter fusion | `filter(p1) → filter(p2)` | `filter(p1 && p2)` | Pure predicates; preserve short-circuit/error semantics. |
| Map fusion | `map(f) → map(g)` | `map(g ∘ f)` | Equivalent order and exception behavior. |
| Filter-map fusion | `filter(p) → map(f)` | One loop: if `p(x)` emit `f(x)` | Do not run `f` on discarded records. |
| Projection pruning | `project(a,b,c) → project(a)` | Keep only `a` if no other consumer needs other fields | Do not drop fields used for predicates/joins/keys/side outputs. |
| Constant folding | `map(x → x * (2+3))` | `map(x → x * 5)` | Does not alter overflow, precision, or exception semantics. |
| Common subexpression | Compute `parse(x)` in two branches | Compute once and share result | Deterministic/pure function; controlled lifetime/cache. |

### Logical Plan and Physical Plan

The logical plan describes query/pipeline meaning: filter, map, join, aggregate. The physical plan decides which operators run in the same task, which partitioning is used, whether vectorization/codegen or shuffles apply, and where buffers sit. A single logical plan can map to multiple physical plans with very different costs.

The optimizer should retain lineage metadata and logical operator identities after fusion so explain plans, metrics, and errors still trace back to original logical nodes.

## 12. Cost-Based Optimization

A rule-based optimizer applies rewrites whenever patterns are valid. A cost-based optimizer evaluates multiple plans and picks the one with lower estimated cost. Estimates typically rely on:

- **Cardinality:** record counts before/after filters and joins.
- **Selectivity:** fraction of records surviving a predicate.
- **Row width:** average bytes per record after projection.
- **CPU cost:** complexity of map, parse, hash, sort, and aggregate.
- **Data movement:** bytes over network, memory, and disk.
- **Parallelism:** tasks, workers, cores, and skew level.
- **State size:** keyed/window state, caches, and intermediate buffers.

For example, a 1% predicate selectivity cuts 100 million records down to 1 million. If that predicate can run at the source before shuffling, data needing serialization/fetching drops by nearly two orders of magnitude. Yet if the predicate is CPU-heavy and the source has different indexing/pruning, the optimizer must compare actual costs.

### Statistics Can Be Wrong

Stale statistics or unrepresentative samples can mislead the optimizer into picking a poor plan. For instance, predicting a join table is small enough to broadcast when it actually exceeds memory; or predicting a filter keeps 5% when it actually keeps 90%, making the shuffle far larger. The runtime can use adaptive query execution to observe actual bytes/cardinalities and adjust partitions or join strategies.

### Fusion and Adaptive Execution

If fusion happens too early and hard-locks physical boundaries, the runtime may struggle to change parallelism or split stages after seeing actual sizes. A good design retains logical plans and sufficient metadata for an adaptive optimizer to re-decide at valid boundaries, rather than losing all cost information during fusion.

## 13. Benchmarking and Verifying Effectiveness

Fusion cannot be judged solely by fewer nodes in the graph. Measure on the same workload and verify outputs before and after optimization.

### Designing Benchmarks

1. Use the same input, schema, parallelism, and runtime configuration.
2. Warm up the JVM/JIT or runtime long enough before taking measurements.
3. Run multiple iterations, reporting medians and percentiles rather than single runs.
4. Break down time across source, operator compute, memory allocation/GC, network, disk, and sink.
5. Use inputs of realistic size and distribution, including hot keys, nulls, large records, and low-selectivity cases.
6. Inspect the plan to confirm fusion/pushdown actually took effect.
7. Compare throughput, p50/p95 latency, peak memory, allocation rate, and error behavior.

### Useful Metrics

| Metric | Meaning |
| --- | --- |
| `operator_input_records{operator}` | Number of records entering a logical operator. |
| `operator_output_records{operator}` | Number of records emitted by the operator. |
| `operator_cpu_seconds{operator}` | CPU time of an operator or fused group. |
| `operator_allocated_bytes{operator}` | Bytes allocated by the operator if tracked by the runtime. |
| `pipeline_stage_duration_seconds{stage}` | Stage execution duration. |
| `intermediate_bytes{edge}` | Bytes materialized between operators. |
| `shuffle_bytes{stage}` | Bytes exchanged across shuffle boundaries. |
| `queue_wait_seconds{edge}` | Time records wait in queues. |
| `gc_pause_seconds{worker}` | GC pause duration. |
| `pipeline_backpressure_seconds{operator}` | Time operator is throttled by downstream/demand. |

When fused, retain labels by logical operator or fused group with bounded cardinality. Do not use record IDs, customer IDs, or data keys as metric labels.

### Verifying Equivalence

Compare outputs across multiple dimensions:

- Record counts, keys, and aggregate values.
- Ordering if the pipeline commits to ordering.
- Null, overflow, cast, and exception behavior.
- Side-effect counts and idempotency keys.
- Cancellation, timeouts, and retries.
- Watermark, timer, and checkpoint behavior if operators have state/time semantics.

An optimization can be faster yet wrong if it alters any property that consumers depend on.

## 14. Common Optimization Mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Fusing across shuffle | Keys are no longer colocated or exchange semantics break | Keep partition boundaries; shrink payload before shuffle. |
| Fusing across side effects | Alters order/count of API calls or writes | Keep commit boundaries and idempotency; fuse only pure parts. |
| Merging operators with vastly different speeds | Long tasks, hard to scale independently, higher tail latency | Keep boundaries for operators needing separate parallelism/resources. |
| Removing queues between producer/consumer | Loses burst-absorption buffers or backpressure propagation points | Keep bounded queues/demand when flow control is needed. |
| Unsafe predicate pushdown | Results change due to nulls, timezones, collation, or exceptions | Rewrite only when source and runtime semantics match. |
| Pruning fields too early in projection | Joins/filters/keys or side outputs lack required fields | Compute field dependencies across the entire plan before pruning. |
| Horizontal fusion creating a slow branch | Fast branches are stalled by slow branches | Split branches or use independent buffering/demand. |
| Overly large fusion/codegen groups | Slower compilation, instruction-cache pressure, harder debugging | Cap fusion group sizes, keep fallbacks, and track logical nodes. |
| Measuring throughput alone | Misses worsening p95 latency, memory, and GC | Measure throughput, latency, allocation, backpressure, and correctness together. |

## 15. Process for Applying Optimization to a Pipeline

When optimizing a real dataflow graph, follow this sequence:

1. **Inspect current physical plan:** locate small stages, queues, materialization, serialization, and shuffle boundaries.
2. **Capture baseline:** throughput, p95 latency, bytes read/written, allocations, GC, and network.
3. **Identify bottleneck:** CPU dispatch, memory traffic, I/O, shuffle, skew, or sink.
4. **Reduce data early:** push predicates/projections and combine locally when semantics permit.
5. **Fuse compatible groups:** prioritize stateless per-record operators within the same partition.
6. **Keep needed boundaries:** shuffle, state/checkpoint, async, sort, and sink commit.
7. **Compare outputs and failure semantics:** verify ordering, exceptions, retries, cancellation, and state.
8. **Re-benchmark:** use identical workloads, warm-up, and multiple runs.
9. **Monitor production:** canary, metrics, rollback plan, and regression thresholds.

## 16. Self-Check Exercises

**Question 1.** Why is `filter → map → sink` usually a strong candidate for operator fusion?

**Answer:** The operations process each record independently and typically run in the same partition. Fusion evaluates the predicate and maps directly in a single loop without materializing an intermediate record collection.

**Question 2.** A pipeline reads 80 columns yet outputs only 3 columns. Which technique reduces data directly at the source?

**Answer:** Projection pushdown/pruning: read only the 3 needed columns while retaining any fields used for predicates, joins, or keys until no longer needed.

**Question 3.** Why should you not fuse across a shuffle boundary arbitrarily?

**Answer:** Shuffle must distribute records via a partitioner so identical keys reach the right workers. Deleting the boundary can break colocation, join, or grouping semantics; shrink payload before the shuffle instead of removing the exchange.

**Question 4.** A pipeline has two branches that both call an expensive JSON parsing function. What can fusing each branch independently cause?

**Answer:** It can execute the parse twice. If parsing is deterministic/pure and results are reusable, common subexpression elimination or materializing/caching once may be cheaper.

**Question 5.** When should an operator boundary be preserved even if fusion would reduce allocations?

**Answer:** When independent parallelism/resources, async concurrency, bounded queues/backpressure, state/checkpoints, error isolation, shuffles, or sink commit semantics are required.

**Question 6.** Why can a map-side filter reduce shuffle bytes much more than fusion that only removes function dispatch?

**Answer:** Predicate pushdown drops records before the exchange, cutting the bytes that must be serialized, written, fetched, and merged across the network. Reducing data volume usually hits I/O bottlenecks directly.

**Question 7.** After fusion, throughput increases 15%, yet p95 latency doubles and cancellation responds slowly. Should the optimization be declared a success?

**Answer:** Not yet. Check latency/cancellation SLAs, fairness, and batch/yield points. A fused task may be running too long; adjust batching or preserve boundaries to satisfy both throughput and tail latency.

**Question 8.** Why must exception/overflow semantics be compared between pre-fusion and post-fusion pipelines?

**Answer:** Rewrites can alter execution order or when failing computations execute. For example, `filter` before `map` never calls `map` on dropped records; if an optimizer flips order, those records may raise unexpected exceptions.

**Question 9.** A cost model predicts fusion will save 1.2 GB of memory traffic, yet benchmarks show no speedup. What causes could explain this?

**Answer:** The pipeline may be bound by network, disk, sink, or CPU compute; intermediate data may already have fit in cache; the runtime may already have auto-fused; or other overheads increased. Profile each component.

## Key Takeaways

- **Operator fusion** merges compatible nodes into an execution unit; **loop fusion** combines multiple traversal passes into a single loop.
- **Vertical fusion** merges sequential operators; **horizontal fusion** shares scans/computations across multiple branches or aggregates.
- **Predicate/projection pushdown** shrinks records and fields right near the source, often yielding major network/disk savings.
- **Materialization elimination** reduces intermediate allocations and memory traffic; however, caching/materialization can win when multiple branches reuse an expensive result.
- **Shuffle, async, state/checkpoint, sort, and sink commit** are boundaries that protect semantics; optimize payloads around boundaries rather than deleting them arbitrarily.
- **Fusion can affect parallelism, backpressure, fairness, cancellation, and metrics**; overly large fused groups can hurt tail latency.
- **Cost models and benchmarks** must examine cardinality, row width, bytes moved, allocations, GC, network, disk, and sink—not just node count.
- **Correctness always goes with performance:** ordering, nulls, exceptions, overflow, side effects, and retries must remain equivalent under the pipeline contract.

Before fusing a graph, identify **which cost dominates, which data can be dropped early, which nodes are genuinely compatible, and which boundaries protect semantics**. Then measure plans before and after on representative workloads to prove you reduced data movement while preserving pipeline behavior.
