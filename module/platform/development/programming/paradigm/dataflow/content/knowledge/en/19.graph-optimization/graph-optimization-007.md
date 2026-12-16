# Reordering Transformations When Conditions Hold

> **Key Takeaway:** Reordering transformations in a dataflow can reduce data volume, computation counts, network shuffles, and retained state. However, two graphs are equivalent only when reordering preserves observable results: output values, multiplicity, meaningful ordering, errors, state transitions, and side effects. Sound optimization starts with equivalence conditions, then uses cost statistics to pick a beneficial order.

This lesson belongs to the **Graph Optimization** chapter of the **DATAFLOW_PROGRAMMING** module. It connects graph transformations to pipelines, stream merging, scheduling, distributed processing, and implementations using `CompletableFuture` or Reactive Streams. The focus is on algebraic rules such as filter pushdown, projection pushdown, map/filter reordering, fusion, and join reordering—while identifying constraints imposed by state, side effects, event order, event time, and concurrency.

## 1. Why Is Reordering Transformations Useful?

A pipeline often consists of sequential operators. Each operator receives data, performs a transformation, and passes results to the next operator.

Example:

~~~mermaid
flowchart LR
    S["Source<br/>1,000,000 orders"] --> M["Normalize"]
    M --> F["Filter PAID"]
    F --> E["Enrich customer"]
    E --> A["Aggregate by region"]
    A --> K["Sink"]
~~~

If only 5% of orders have status `PAID`, this pipeline still normalizes one million records before discarding 95% of them. If the `PAID` condition can be checked directly on source data and normalization does not modify `status`, the filter can move ahead:

~~~mermaid
flowchart LR
    S["Source<br/>1,000,000 orders"] --> F["Filter PAID<br/>50,000 remain"]
    F --> M["Normalize"]
    M --> E["Enrich customer"]
    E --> A["Aggregate by region"]
    A --> K["Sink"]
~~~

Then normalization and enrichment process only the necessary records. Benefits may include:

- Fewer records passing through downstream operators.
- Lower CPU and fewer allocations.
- Fewer bytes serialized and sent over the network.
- Smaller queues, buffers, and state.
- Fewer requests to databases or external services.

This optimization is valid only when the predicate retains the exact same meaning before and after normalization. If `normalize` modifies `status`, or the filter depends on data produced by `enrich`, reordering alters results.

### Learning Objectives

After this lesson, you can:

1. Define equivalence between two operator orderings.
2. Identify conditions for reordering filters, maps, projections, and aggregates.
3. Understand when operators can be fused or joins reordered.
4. Use selectivity, cardinality, row width, and cost to choose a better plan.
5. Recognize constraints from side effects, exceptions, state, ordering, and event time.
6. Verify optimizations with differential testing, metrics, and benchmarks.

## 2. Equivalence Is the First Condition

Let `G` be the initial graph and `G'` be the optimized graph. A safe reordering must ensure:

\[
\llbracket G \rrbracket(I) = \llbracket G' \rrbracket(I)
\]

for every input `I` within the domain supported by the pipeline's contract.

In practice, "equal" must be defined explicitly. Depending on the application, you may need to preserve:

- Output values and schemas.
- Multiplicity (how many times each record appears).
- Output ordering if downstream observes order.
- State after processing the same event sequence.
- Emitted errors and the conditions triggering them.
- Side effects such as database writes, message sends, or API calls.
- Timestamps, watermarks, window assignments, and late-event semantics.

If a pipeline is purely a computation over an unordered set, conditions may be simpler. If the pipeline is a stream with state, side effects, and ordering, equivalence must cover all observable behavior.

### 2.1. Assumptions That Simplify Optimization

Algebraic rules typically rely on several assumptions:

- Operators are pure functions: identical inputs always yield identical outputs.
- Operators do not mutate shared objects or external state.
- Predicates/maps do not depend on execution time or call order.
- Multiplicity is not altered beyond declared rules.
- Ordering contracts are not broken.
- Environmental values such as clocks, random numbers, and external responses are fixed or supplied as explicit inputs.

Whenever an assumption does not hold, re-prove the rule for that specific case rather than applying it mechanically.

## 3. Reordering Two Filters

Two consecutive filters can be written as:

~~~text
input -> filter(p) -> filter(q) -> output
~~~

With pure predicates that do not raise order-dependent errors, the retention condition is `p(x) && q(x)`. Because logical AND is commutative, we can swap them:

~~~text
input -> filter(q) -> filter(p) -> output
~~~

The retained record set is identical. However, predicate evaluation order changes. If either predicate has side effects, reads a clock, calls a service, or throws exceptions on some inputs, the two pipelines can be observed differently.

### 3.1. Choosing Low-Cost, Highly Selective Filters First

When both filters are pure and total, ordering can be chosen by cost. A common heuristic places cheap, highly selective filters first.

Let:

- `c_p`: cost of evaluating predicate `p` per record.
- `s_p`: fraction of records surviving `p`.
- `c_q`: cost of predicate `q`.
- `s_q`: fraction of records surviving `q`.

Expected cost for `p` then `q` is approximately:

\[
C_{p \rightarrow q} = c_p + s_p c_q
\]

Cost for `q` then `p` is approximately:

\[
C_{q \rightarrow p} = c_q + s_q c_p
\]

For example, `p` costs 1 unit and keeps 10% of records; `q` costs 5 units and keeps 80%. Placing `p` first prevents most records from running the costlier predicate `q`.

This is an approximate model. It assumes stable costs and selectivities and ignores predicate correlation, caching, batching, and scheduling overhead. Measure on representative workloads.

## 4. Pushing Filter Past Map

This is a very useful rule, yet easy to misapply.

Initial pipeline:

~~~text
input -> map(f) -> filter(q)
~~~

Pipeline after pushing filter ahead:

~~~text
input -> filter(p) -> map(f)
~~~

The two pipelines are equivalent when predicate `p` on the input satisfies:

\[
p(x) \iff q(f(x))
\]

In addition, skipping `f` on filtered-out records must not lose side effects or errors that the original pipeline would observe.

### 4.1. When Filter Can Be Pushed

Suppose `normalize` only trims whitespace in names and leaves `status` untouched:

~~~java
orders.stream()
    .map(this::normalize)
    .filter(order -> order.status().equals("PAID"))
    .toList();
~~~

This can change to:

~~~java
orders.stream()
    .filter(order -> order.status().equals("PAID"))
    .map(this::normalize)
    .toList();
~~~

The condition is that `normalize` does not alter `status` and has no side effects or errors required for discarded records. Filtering first avoids normalizing records that will not be kept.

### 4.2. When Filter Cannot Be Pushed

If `map` modifies `status`:

~~~text
map(normalizeStatus) -> filter(status == PAID)
~~~

checking `status` before `map` can yield different results. For instance, `map` converts `"paid"` to `"PAID"`. A record starting with `"paid"` is kept only after normalization.

Another option is computing an equivalent predicate over the input:

\[
p(x) = q(f(x))
\]

This works only if `p` can be expressed without executing all of `f` while preserving exact semantics.

### 4.3. Filter Depending on Enrichment

If `enrich` fetches customer tier from an external service and a predicate checks that tier, the filter cannot move ahead of `enrich` when tier data does not yet exist. You may push a preliminary filter based on already-available fields, provided it never discards records that should have been kept.

## 5. Pushing Projection Down Early

Projection selects a subset of fields from a record. For example, an order record has 30 fields while downstream needs only `orderId`, `storeId`, and `amount`.

If later operators do not use the remaining fields, early projection shrinks record size:

~~~mermaid
flowchart LR
    S["Wide source record"] --> P["Project 3 fields"]
    P --> F["Filter"]
    F --> J["Join"]
    J --> A["Aggregate"]
~~~

Savings are especially pronounced when records cross network shuffles, disk spills, or state backends. Fewer fields usually mean fewer serialized bytes, less memory, and less I/O.

### 5.1. Conditions for Projection Pushdown

Drop a field only when certain it is unused by:

- Predicates in subsequent operators.
- Join keys or grouping keys.
- Sort/ordering keys.
- Window/timestamp assignment.
- State transitions.
- Sink/output contracts.
- Error handling, auditing, or tracing requiring that field.

A query planner can push projection into the source to read only needed columns. For source connectors, this can cut I/O straight at storage.

### 5.2. Projection and Schema Evolution

In long-lived pipelines, downstream may add new fields or schemas may evolve. Projections must tie cleanly to explicit schemas/versions. Dropping a field that a consumer version still needs can break compatibility.

## 6. Map Fusion and Filter Fusion

Fusion combines multiple consecutive operators into one larger operator to cut overhead and avoid creating intermediate collections.

### 6.1. Map Fusion

Two maps:

~~~text
map(f) -> map(g)
~~~

Can be combined into:

~~~text
map(g composed with f)
~~~

That is:

\[
g(f(x)) = (g \circ f)(x)
\]

For example, normalizing an order and then extracting its amount:

~~~java
orders.stream()
    .map(this::normalize)
    .map(this::toAmount)
    .toList();
~~~

Can be combined into one function:

~~~java
orders.stream()
    .map(order -> toAmount(normalize(order)))
    .toList();
~~~

Fusion cuts operator calls and can avoid intermediate objects. However, if separate metrics, separate retries, or a checkpoint boundary are needed between the steps, fusion alters operations and recovery.

### 6.2. Filter Fusion

~~~text
filter(p) -> filter(q)
~~~

Can be combined into:

~~~text
filter(x -> p(x) && q(x))
~~~

Retained results match if `p` and `q` are pure, total, and evaluation order has no observable significance. In languages with short-circuiting, AND still evaluates `p` before `q`; swapping to `q` before `p` requires confirming both are safe.

### 6.3. Fusion and Operator Boundaries

Fusion can reduce:
- Queue and scheduling overhead.
- Serialization between same-process operators.
- Intermediate collections.
- Per-record dispatches.

Yet fusion can also:
- Reduce independent stage scaling.
- Obscure per-operator bottlenecks.
- Increase task size and non-preemptive CPU duration.
- Merge failure scopes, retries, and checkpoint boundaries.
- Let a slow step hold resources of another step.

Not all adjacent operators should be fused. The runtime may keep boundaries at network exchanges, stateful operators, or isolation points.

## 7. Reordering Filters and Aggregates

Filtering before aggregation usually reduces records that must be aggregated:

~~~text
filter(status == PAID) -> groupBy(storeId).sum(amount)
~~~

This computes total revenue of paid orders per store.

If aggregation ran before filtering, different statuses would already be merged into the same total; afterward there is no longer enough information to exclude unpaid orders.

### 7.1. Filtering on Group Results

Another case is filtering after aggregation:

~~~text
groupBy(storeId).sum(amount) -> filter(total > 1000000)
~~~

This conditions on group results, analogous to HAVING. You cannot push `total > 1000000` ahead of aggregation because individual records do not carry the group total.

You may push an additional input-level predicate if it is a necessary and sufficient condition to reject an entire group, but equivalence must be proven.

### 7.2. Partial Aggregation Before Shuffle

For mergeable aggregations, the runtime can pre-aggregate locally before shuffling by key:

~~~mermaid
flowchart LR
    A["Input partition 0"] --> L0["Local sum by store"]
    B["Input partition 1"] --> L1["Local sum by store"]
    C["Input partition 2"] --> L2["Local sum by store"]
    L0 --> S["Shuffle partial sums"]
    L1 --> S
    L2 --> S
    S --> G["Global merge by store"]
~~~

For example, `sum`, `count`, `min`, and `max` can typically split into partial aggregates and merge. Average must retain both `sum` and `count`; never take an unweighted average of local averages.

Exact distinct counts, medians, or top-K require algorithms/structures with matching merge semantics. Never assume all aggregates are associative.

## 8. Join Reordering

In graphs with multiple joins, join order can dramatically alter intermediate result sizes.

Suppose there are three sources:

- Orders: 10 million records.
- Customers: 100 thousand records.
- Regions: 100 records.

Joining Orders with Customers yields 10 million records before joining Regions—a large intermediate result. If the planner joins Customers with Regions first to produce a smaller table, then joins Orders, total cost can be much lower.

~~~mermaid
flowchart TD
    O["Orders<br/>10M"] --> J1["Join"]
    C["Customers<br/>100K"] --> J1
    J1 --> R["Join"]
    G["Regions<br/>100"] --> R
    R --> X["Output"]
~~~

Alternative plan:

~~~mermaid
flowchart TD
    C["Customers<br/>100K"] --> J1["Join"]
    G["Regions<br/>100"] --> J1
    J1 --> R["Small dimension result"]
    O["Orders<br/>10M"] --> J2["Join"]
    R --> J2
    J2 --> X["Output"]
~~~

### 8.1. When Can Inner Joins Be Reordered?

For inner equi-joins, joining is generally associative with respect to relational results if:
- Corresponding join conditions are preserved.
- Record multiplicity is preserved.
- Null semantics and data types are preserved.
- Join expressions have no side effects.
- No intervening limit/order/window alters the record set.
- Fields needed by subsequent joins are not dropped.

Join commutativity also holds for the set of output pairs when swapping left/right sides and adjusting conditions, though output column order/schema may need remapping.

### 8.2. Be Careful with Outer Joins

A left outer join preserves left-side records even without matches. Reordering into a right join or inner join can alter NULL-extended rows.

Example:

~~~sql
SELECT *
FROM customers c
LEFT JOIN payments p ON p.customer_id = c.id
WHERE p.status = 'SETTLED';
~~~

The predicate in `WHERE` removes rows where `payment` is NULL, making behavior inner-like. Moving predicates into `ON` or changing join order requires checking the exact intended semantics. Never apply inner-join rules mechanically to outer joins.

### 8.3. Cost-Based Join Ordering

Planners typically estimate:
- Cardinality of each input.
- Selectivity of join keys.
- Record size after projection.
- Feasibility of broadcasting a small side.
- Network shuffle and skew.
- Memory needed for hash tables or sorting.
- State retained for streaming joins.

Poor estimates lead to poor plans. Real data diverging from statistics, key correlations, or hot keys can inflate intermediate results far beyond expectations.

## 9. Reordering Independent Transformations

Two independent operators can run concurrently or change order when there is no data dependency and no shared side effect.

Example of two branches reading the same event:

~~~mermaid
flowchart TD
    E["Order event"] --> A["Compute tax"]
    E --> B["Compute shipping"]
    A --> C["Combine result"]
    B --> C
~~~

Tax and shipping can be computed concurrently if:
- Only immutable input is read.
- Neither writes unsynchronized shared state.
- Combining does not depend on completion order.
- Single-branch errors are handled under a clear contract.
- No shared resource causes races or concurrency bottlenecks.

If one branch updates inventory while the other prices items using updated inventory, they are not independent. Dependencies or the exact snapshot/version each branch reads must be preserved.

## 10. Transformations That Cannot Be Arbitrarily Reordered

Certain operators have order-dependent or state-dependent semantics:

| Operator | Why it is order-sensitive |
| --- | --- |
| **Limit/take/first** | Reordering filters or sorts can change selected records |
| **Sort/orderBy** | Defines observable output order |
| **Distinct/deduplicate** | Depends on keys, windows, and state retention |
| **Window** | Depends on timestamps, watermarks, and window assignment |
| **Stateful map** | Each output depends on prior state |
| **Join** | Depends on join type, keys, multiplicity, and time |
| **Side effect** | Call/write order can be observed |
| **Retry** | Can repeat operations or alter timing |
| **Checkpoint/barrier** | Defines consistency and recovery points |

Example:

~~~text
sortBy(timestamp) -> take(10)
~~~

is not equivalent to:

~~~text
take(10) -> sortBy(timestamp)
~~~

The first pipeline picks the 10 earliest records by timestamp; the second merely sorts the first 10 records that happen to arrive.

Similarly, `distinct` before a window differs from `distinct` within each window. Explicitly state deduplication scope and retention.

## 11. Side Effects, Exceptions, and Evaluation Order

A `map` operation can be impure if it:
- Writes order-dependent logs.
- Sends emails or publishes messages.
- Increments shared counters.
- Reads a clock or random generator.
- Calls an API whose responses vary over time.
- Mutates shared mutable objects.

In these cases, reordering can change call counts, call order, or external outcomes.

Exceptions are also observable behavior. If `map(f)` can throw, pushing a filter ahead prevents rejected inputs from reaching `f` and thus prevents those exceptions. This optimization is valid if errors on rejected records are outside the output contract; it is invalid if the system must detect every invalid source record.

Define explicitly which errors belong to semantics and which may be skipped once a record is excluded from output.

## 12. Floating-Point Arithmetic and Non-Associative Operations

Optimizers often want to reorder additions or split an aggregate into partial aggregates. That works for non-overflowing integers, yet does not always hold for floating-point numbers.

Example:

\[
(a+b)+c \ne a+(b+c)
\]

due to floating-point rounding. Changing merge order across partitions can cause totals to differ in trailing digits.

Guidelines:

- Use integer minor units for money when range allows.
- Use decimals with defined precision/scale when decimal rounding rules apply.
- If rounding drift is acceptable, define a tolerance rather than bit-for-bit equality.
- For overflowing operations, specify wrap, exception, or saturation semantics.
- When reproducibility is required, use a fixed reduction order or compensated summation.

Mathematical associativity on paper does not automatically imply associativity of the implementation and data types used.

## 13. Event Time, Watermarks, and Windows in Streams

In stream processing, reordering operators can change when windows emit results and how late events are classified.

Example:

~~~text
assignTimestamp -> watermark -> window -> aggregate
~~~

Moving an operator in a way that alters timestamps or inter-stage delays can cause watermarks to reach the window at different times. This affects:
- When windows emit.
- Which events count as late.
- Allowed lateness and cleanup.
- State retention and checkpoints.
- How many updates/retractions sinks receive.

Never push a transformation past timestamp assignment or a window boundary without proving timestamp and watermark semantics stay intact.

A filter can cut load before a window, yet if the filter removes records participating in watermark generation or watermarks derive from post-filter data, event-time progress can shift. Understand where watermarks are generated and how the runtime propagates them.

## 14. Cost-Based Optimization: Choosing a Cheaper Order

Once validity is confirmed, the planner compares costs.

Common factors:

- **Cardinality:** record counts entering/leaving each operator.
- **Selectivity:** fraction of records remaining after a filter.
- **Row width:** average bytes per record.
- **CPU cost:** computation, parsing, encoding, or hashing cost.
- **Network cost:** shuffle bytes, hop counts, and latency.
- **Memory/state cost:** buffers, hash tables, caches, and keyed state.
- **I/O cost:** source reads, disk spills, and sink writes.
- **Parallelism/skew:** ability to spread load across subtasks.
- **Startup/coordination cost:** task creation, barriers, and scheduling overhead.

A simple cost model for a linear pipeline can estimate:

\[
C \approx \sum_i N_i \times c_i + \sum_j B_j \times n_j
\]

where `N_i` is records passing through operator `i`, `c_i` is average CPU cost, `B_j` is bytes over edge `j`, and `n_j` is the transfer cost factor.

This is only an overview model. Production planners must consider concurrency, I/O overlap, queueing, cache hits, skew, state, and tail latency.

### 14.1. Statistics and Selectivity

Planners can use:
- Source row counts.
- Field/key histograms.
- Distinct counts.
- Null fractions.
- Average/max row sizes.
- Historical runtime metrics.
- Sampling from live streams.

Stale statistics lead to bad plans. If distributions vary by hour or tenant, refresh statistics or use bounded adaptive optimization.

## 15. Adaptive Optimization When Workloads Shift

Static optimization chooses a plan before execution. Adaptive optimization observes runtime execution and adjusts the plan when actual cardinality, skew, or cost diverges sharply from estimates.

For example, the planner expects a dimension table to be small and picks broadcast. When table size exceeds the memory budget, the runtime switches to a partitioned join or pauses and replans safely.

When changing a running graph, examine:
- Which operators are stateless vs. stateful.
- Where draining and checkpointing can occur.
- How in-flight messages are handled.
- Whether key/partition mappings change.
- Whether rollback to a prior plan is possible.
- Whether outputs or side effects could duplicate.

Adaptive optimization does not mean mutating topology arbitrarily mid-batch. The runtime must enforce transition protocols and consistency boundaries.

## 16. Java Example: Pushing Filter Before an Expensive Map

Suppose normalizing an order is CPU-intensive yet leaves payment status unchanged:

~~~java
List<Summary> result = orders.stream()
    .map(this::normalizeOrder)
    .filter(order -> order.status() == Status.PAID)
    .map(this::toSummary)
    .toList();
~~~

This can be written as:

~~~java
List<Summary> result = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .map(this::normalizeOrder)
    .map(this::toSummary)
    .toList();
~~~

Conditions:
- `normalizeOrder` does not change `status`.
- `normalizeOrder` has no side effects required on dropped records.
- Observing exceptions from `normalizeOrder` on non-PAID records is not required.
- Input objects are not mutated concurrently by other code while the stream runs.

If these conditions are not met, preserve the original order or construct a proven equivalent predicate.

### 16.1. Reordering Filters by Cost

~~~java
List<Order> result = orders.stream()
    .filter(this::isValid)
    .filter(this::isPaid)
    .toList();
~~~

If both predicates are pure and do not throw order-dependent errors, run the cheaper, more selective predicate first. Measure actual selectivity; a cheap predicate that retains nearly all records may lose out to another predicate with lower total cost.

## 17. Reactor Example: Filter Pushdown in a Pipeline

~~~java
Flux<Summary> summaries = source
    .filter(this::isStructurallyValid)
    .map(this::normalize)
    .filter(order -> order.status() == Status.PAID)
    .map(this::toSummary);
~~~

The first filter sits before `normalize` because it uses only raw fields and discards malformed records before the CPU-heavy step. The `PAID` filter stays after `normalize` in this example under the assumption that `normalize` may standardize `status`.

If `normalize` is confirmed not to touch `status`, the `PAID` filter can also move ahead of `normalize`:

~~~java
Flux<Summary> summaries = source
    .filter(this::isStructurallyValid)
    .filter(order -> order.status() == Status.PAID)
    .map(this::normalize)
    .map(this::toSummary);
~~~

In Reactor, operator order can also affect scheduling, concurrency, buffering, and error propagation. Pure transforms are easier to optimize, yet always inspect operators like `publishOn`, `subscribeOn`, `flatMap`, `concatMap`, `onErrorResume`, `retryWhen`, and `window`.

## 18. Process for Applying a Graph Rewrite

1. **Choose objective:** reduce CPU, record count, shuffle bytes, state size, or latency?
2. **Specify semantics:** inputs, outputs, multiplicity, ordering, errors, and side effects.
3. **State equivalence rule:** write the algebraic condition or predicate equivalence.
4. **Verify assumptions:** purity, totality, immutability, keys, timestamps, and state.
5. **Estimate benefit:** cardinality, selectivity, row width, network, and CPU.
6. **Build new plan:** change only relevant operators.
7. **Differential test:** run old and new graphs on the same inputs.
8. **Benchmark:** compare throughput, p50/p95/p99, CPU, memory, network, and state.
9. **Canary:** roll out to a slice of workload if supported.
10. **Keep rollback capability:** record plan versions and before/after metrics.

Every rewrite should have a name, applicability conditions, and rejection reasons. That lets planners and debuggers explain why an optimization was or was not applied.

## 19. Equivalence Testing

Test across multiple layers:

### 19.1. Differential Testing

Run the original graph and optimized graph on the same inputs and compare outputs under the proper semantics:
- If output is a set, compare sets.
- If output is a multiset, compare multiplicity too.
- If output has an ordering contract, compare sequences.
- If stateful, compare final states and required intermediate outputs/events.
- If side-effecting, use a test sink recording observed commands and order.

### 19.2. Property-Based Testing

Generate random inputs covering:
- Nulls, empties, duplicates, and boundary values.
- Uniform keys and hot keys.
- Out-of-order timestamps and late events.
- Large and small records.
- Numeric values near overflow or precision limits.
- Various predicate true/false ratios.

Verify the original and rewritten graphs match across all generated inputs.

### 19.3. Benchmarks and Observability

Do not measure total runtime alone. Measure:
- Records/s before and after each operator.
- CPU time and allocations.
- Shuffle bytes and serialization time.
- Queue depth/backpressure.
- State size/checkpoint duration.
- Latency p50/p95/p99.
- Error, retry, and dropped-record rates.

A rewrite can raise average throughput while worsening p99 due to larger batches or skew. Evaluate against system SLAs.

## 20. Practice Exercise: Optimizing an Order Pipeline

Current pipeline:

~~~mermaid
flowchart LR
    S["Source<br/>2M orders"] --> N["Normalize"]
    N --> E["Enrich customer"]
    E --> F["Filter PAID"]
    F --> P["Project fields"]
    P --> A["Aggregate by region"]
    A --> K["Sink"]
~~~

Workload details:

- Only 8% of orders have status `PAID`.
- `Normalize` does not change `status` yet carries substantial CPU cost.
- `Enrich` calls a customer service over the network.
- `Aggregate` needs `region` and `amount`.
- `Sink` needs only `region`, `totalAmount`, and `orderCount`.
- Some events arrive late; timestamps come from the source.
- `Enrich` can suffer transient errors; the source supports replay.

Answer:

1. Can `Filter PAID` move ahead of `Normalize`? State the conditions.
2. Can the filter be pushed ahead of `Enrich`? What must you know about the predicate and enrichment?
3. Where should `Projection` be placed to cut network bytes while keeping needed fields?
4. Can you locally pre-aggregate before shuffling by `region`? Merge conditions?
5. Can `Normalize` and a subsequent `map` be fused? Which boundaries should remain?
6. Can a filter and window be reordered? Analyze event time, watermarks, and late events.
7. How do you prove the new graph is equivalent and measure the benefit?

<details>
<summary>Suggested Solution</summary>

`Filter PAID` can move ahead of `Normalize` because `Normalize` does not modify `status`, provided it is pure and rejected records need no side effects/errors emitted. The filter can move ahead of `Enrich` if the predicate uses only fields available before `Enrich` and skipping enrichment for rejected records does not violate the contract. If the predicate uses tier/region/customer attributes populated by the service, keep the filter after `Enrich` or build an equivalent predicate.

Projection should drop unused fields after required predicates, join keys, and timestamp assignments complete; placing it before the shuffle cuts network bytes. Local pre-aggregation by `region` works if the aggregate is mergeable; keep `(sum, count)` to compute averages if needed. Fuse maps only when pure and no checkpoint, metrics, or isolation boundary is needed.

Filters and windows can reorder only when window assignments, watermark progress, and late-data semantics stay unchanged; test out-of-order events and boundary cases. Run differential tests on identical inputs comparing output/multiplicity/order/state, then benchmark CPU, network, state, latency, and error rates.

</details>

### Self-Check Questions

1. **When are two graphs equivalent?** When they preserve all behaviors deemed observable by the contract.
2. **What is the condition for pushing a filter past a map?** The pre-map predicate must be equivalent to the post-map predicate: `p(x)` if and only if `q(f(x))`.
3. **Why is projection pushdown useful?** Reduces row width, serialization, network, and memory.
4. **When can two maps be fused?** When their composition preserves semantics and no separate boundary is needed for state, errors, or operations.
5. **Why are outer joins harder to reorder than inner joins?** Because outer joins retain unmatched rows and produce NULL-extended values.
6. **Can aggregates always be reordered?** No; aggregations must have valid merge rules and numeric types must preserve semantics.
7. **Why does reordering filter/window require caution?** It can change watermarks, late events, window emissions, and state cleanup.

## 21. Key Terms

| Term | Meaning |
| --- | --- |
| **Graph rewrite** | Transforming graph structure while conditionally preserving semantics |
| **Observational equivalence** | Two graphs indistinguishable across permitted observable behaviors |
| **Predicate pushdown** | Moving filters closer to the source to drop records early |
| **Projection pushdown** | Reading/retaining only required fields |
| **Map fusion** | Combining multiple maps into one composition |
| **Filter fusion** | Combining multiple filter predicates |
| **Selectivity** | Fraction of records remaining after a filter |
| **Cardinality** | Estimated record or element count |
| **Cost-based optimization** | Selecting a plan by estimated cost |
| **Join reordering** | Changing join order to shrink intermediate results |
| **Partial aggregation** | Aggregating locally before merging results |
| **Purity** | Having no side effects and producing identical outputs for identical inputs |
| **Total function** | A function defined for every input in its declared domain |
| **Multiplicity** | Number of times a record/value appears in the output |
| **Adaptive optimization** | Adjusting a plan based on runtime statistics |

## 22. Conclusion

Reordering transformations is a powerful optimization because it can filter data early, narrow row width, shrink shuffles, fuse operators, and reduce intermediate results. Filter pushdown, projection pushdown, map/filter fusion, partial aggregation, and join reordering can all improve performance when equivalence conditions hold.

No rule should ever be applied solely from operator names. Inspect purity, exceptions, side effects, multiplicity, ordering, state, join types, timestamps, and watermarks. After proving a rewrite preserves semantics, use statistics and a cost model to choose a better order; finally verify with differential tests, benchmarks, and per-operator metrics.
