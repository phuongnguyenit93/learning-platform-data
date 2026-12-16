# Materialization, Result Reuse, and Memory Trade-offs

## Objectives

After this lesson, you can:

- Explain materialization and distinguish it from lazy evaluation, caching, and materialized views.
- Identify where a pipeline transitions from per-element processing to retaining results in memory or storage.
- Distinguish operators that can pipeline from operators that typically need to maintain state or full datasets.
- Understand how Java Stream defers intermediate operations and produces results upon a terminal operation.
- Understand why databases pipeline operators, build temporary structures, or spill intermediate results to disk.
- Weigh recomputation cost against the cost of storing and re-reading results.
- Choose appropriate scope, lifetime, and format for materialization.
- Control cache invalidation, freshness, concurrency, and snapshot consistency.
- Reduce memory pressure via partitioning, batching, streaming, spill-to-disk, and backpressure.
- Measure and test the benefits of result reuse.

## 1. What is materialization?

In a declarative program, we describe the desired result set or chain of transformations. The engine can defer computation until a consumer requests the result. When the result is computed and retained in a readable form, we call that **materialization**.

Pipeline example:

~~~text
Orders
  |
  v
Filter: status = PAID
  |
  v
Project: customerId, total
  |
  v
Aggregate: sum(total) by customerId
  |
  v
Result
~~~

The engine can stream each element through Filter and Project without storing all intermediate results. However, if the aggregate result is needed multiple times, the engine or application may store it in a collection, temporary table, cache, or maintained view.

Materialization establishes a boundary where intermediate output becomes retained data.

### 1.1. Why materialize?

Materialization helps when:

- An expensive transformation is reused multiple times.
- Multiple consumers need the same result.
- Results require random access or multiple passes.
- Downstream operations must inspect the entire dataset.
- Processing stages need decoupling for coordination, retries, or inspection.
- Results must persist across multiple requests or executions.
- You want to offload source databases by storing a read model.

For instance, a report sums revenue per customer across millions of orders. If several dashboards request that summary, recomputing the aggregation every time consumes heavy CPU and I/O. Materializing the aggregated result lets dashboards read it directly.

### 1.2. Materialization has costs

Retaining results consumes resources:

- RAM when kept on the heap or in memory buffers.
- Disk when written to temporary files or temporary tables.
- Network when sent to caches or external services.
- CPU for serialization, deserialization, copying, or refreshing.
- Complexity/time for managing lifecycle and invalidation.

Materialization is therefore not always faster. It trades repeated computation cost for storage, re-reading, and state-management costs.

## 2. Distinguishing lazy evaluation, materialization, and caching

These three concepts frequently appear together yet answer different questions.

| Concept | Question | Behavior |
|---|---|---|
| Lazy evaluation | When does computation run? | Defers until results are demanded |
| Materialization | Where and in what form are results held? | Creates collections, buffers, temporary tables, or persisted data |
| Cache | Can prior computation results be reused? | Stores results to skip recomputation within a defined scope and lifetime |

A computation can be lazy without materializing full results. A computation can materialize without being a cache—for example, creating a list traversed only once. Caching typically involves materialization while adding key, lifetime, invalidation, and reuse rules.

### 2.1. Lazy does not mean free

Lazy pipelines avoid doing work before needed, yet once a terminal operation runs, the work still executes.

Example:

~~~java
Stream<Order> paidOrders = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .map(order -> enrich(order));
~~~

Merely declaring paidOrders does not force the pipeline to process all orders. Only when a terminal operation like count, collect, or forEach runs does the engine consume the stream.

Lazy evaluation avoids computing unneeded elements, yet can also cause duplicate work if the application constructs multiple similar pipelines.

### 2.2. Materialization does not automatically create a shared cache

~~~java
List<OrderSummary> summaries = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .map(this::toSummary)
    .toList();
~~~

toList allocates a list retained in memory. This is materialization. Yet if another request runs the same pipeline, it does not automatically reuse this list.

Reusing across requests requires a cache or storage layer with keys and lifetime policies.

### 2.3. Caching does not automatically guarantee the freshest data

A cache may serve results computed from prior state. Read speed improves, yet the system must define acceptable staleness bounds.

A fast cache with broken semantics can cause business logic to display stale balances, permissions, or inventory.

## 3. Streaming pipelines vs. stateful operators

An execution engine can often combine operators into a pipeline.

Example:

~~~text
Source
  |
  v
Filter
  |
  v
Map
  |
  v
Consumer
~~~

Each element is read, filtered, transformed, and passed along without storing the entire intermediate result.

This is streaming or pipelined execution.

### 3.1. Stateless operators

A stateless operator processes each element without holding state across prior elements.

Examples:

- Filter evaluating a per-record condition.
- Map transforming one record.
- Projection selecting specific fields.
- Checking a pure predicate.

These operators pipeline smoothly with small memory footprints.

### 3.2. Stateful operators

A stateful operator retains information across multiple elements.

Examples:

- Sort needs ordering across the dataset or a partition.
- Group by accumulates groups and aggregate state.
- Distinct tracks previously seen values.
- Window operations buffer data within a window.
- Joins may retain one side to match against the other.

These operators require buffers, hash tables, sort structures, or state stores.

### 3.3. Blocking operators

Blocking operators generally must ingest most or all input before emitting complete output.

Example of sorting a whole dataset:

~~~text
Input rows
    |
    v
Collect / sort
    |
    v
Sorted rows
    |
    v
Next operator
~~~

Sort cannot emit its first row downstream until it has read and sorted most of the input.

Not every stateful operator must hold the entire dataset. Some aggregates hold compact per-group state; windows hold bounded ranges; top-N can maintain a heap of size N instead of sorting everything. Inspect the concrete algorithm.

## 4. Materialization in Java Stream

Java Stream clearly illustrates lazy intermediate operations and terminal operations.

~~~java
List<String> names = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .map(Order::customerName)
    .distinct()
    .sorted()
    .toList();
~~~

Breakdown:

| Component | Role |
|---|---|
| stream() | Creates stream from source |
| filter | Intermediate operation, lazy |
| map | Intermediate operation, lazy |
| distinct | Intermediate operation, tracks seen elements |
| sorted | Intermediate operation, requires buffering/sorting |
| toList | Terminal operation, consumes stream and materializes result |

A Stream is not a collection. A stream instance is normally consumed once. After a terminal operation, the same stream object cannot be reused for another terminal operation.

### 4.1. Materialize for multiple passes

If results must be traversed multiple times:

~~~java
List<OrderSummary> summaries = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .map(this::toSummary)
    .toList();

long count = summaries.size();

BigDecimal total = summaries.stream()
    .map(OrderSummary::total)
    .reduce(BigDecimal.ZERO, BigDecimal::add);
~~~

The first pipeline executes once and produces a list. Subsequent steps reuse that list.

The gain is avoiding repeated filtering and conversion of orders. The cost is keeping all summaries on the heap until unreferenced.

### 4.2. Do not materialize if only a single summary is needed

If only count and total are needed, use a collector or reduce without keeping every summary object:

~~~java
record OrderTotals(long count, BigDecimal total) {
    OrderTotals combine(OrderTotals other) {
        return new OrderTotals(
            count + other.count(),
            total.add(other.total())
        );
    }
}
~~~

~~~java
OrderTotals totals = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .map(order -> new OrderTotals(1, order.total()))
    .reduce(
        new OrderTotals(0, BigDecimal.ZERO),
        OrderTotals::combine
    );
~~~

The accumulator retains only count and total instead of the entire list. For parallel streams, combine must be associative so results stay independent of partition splits.

### 4.3. Collectors can materialize large structures

Collectors.toList, groupingBy, and toMap typically construct result containers.

Example:

~~~java
Map<CustomerId, List<Order>> byCustomer = orders.stream()
    .collect(Collectors.groupingBy(Order::customerId));
~~~

The result retains lists of orders per customer. On huge inputs, memory footprint dwarfs computing per-customer sums alone.

If only sums are needed:

~~~java
Map<CustomerId, BigDecimal> totalByCustomer = orders.stream()
    .collect(Collectors.groupingBy(
        Order::customerId,
        Collectors.reducing(
            BigDecimal.ZERO,
            Order::total,
            BigDecimal::add
        )
    ));
~~~

The map still consumes memory proportional to customer count, yet avoids holding every Order object inside each group.

### 4.4. Streams do not cache automatically

Creating a new stream from a collection and running a pipeline re-executes maps and filters every time.

Do not save a Stream expecting reuse:

~~~java
Stream<Order> paid = orders.stream()
    .filter(order -> order.status() == Status.PAID);
~~~

Once a terminal operation consumes paid, that stream is spent. To run again, open a fresh stream from the source or materialize results into a collection.

### 4.5. Parallel streams do not eliminate materialization cost

Parallel streams distribute work across workers, yet:

- Each partition may keep separate accumulators.
- Results must still be combined.
- Some collectors require synchronization or merging.
- Object allocation and garbage collection still happen.
- Sorting or grouping can still consume heavy memory.

Parallelism reduces CPU-bound wall time without erasing memory pressure. Measure throughput and allocations before choosing it.

## 5. Pipelining and materialization in databases

Databases build execution plans from declarative queries. Plans combine scans, filters, joins, aggregates, sorts, and projections.

Example:

~~~sql
SELECT customer_id, SUM(total_amount)
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id
ORDER BY customer_id;
~~~

Conceptual execution plan:

~~~text
Sort by customer_id
       |
       v
Aggregate by customer_id
       |
       v
Filter status = PAID
       |
       v
Scan orders
~~~

The engine can pipeline rows through scan and filter. Aggregate holds per-group state; sort may require memory buffers or external sorting.

### 5.1. Operator pipelines

In a pipelined operator chain:

~~~text
Table scan
    |
    v
Predicate evaluation
    |
    v
Projection
    |
    v
Aggregate consumer
~~~

Each row passes forward right after processing. Memory holds only active rows and operator state rather than full copies of every intermediate step.

### 5.2. Temporary structures

Some algorithms construct internal intermediate structures:

- Hash joins build a hash table from one side.
- Hash aggregates maintain a hash map by group key.
- Sorts create runs or buffers.
- Distinct tracks seen keys.
- Recursive queries track frontiers or visited sets.

This is internal engine materialization. SQL authors do not specify each buffer explicitly.

### 5.3. Spill-to-disk

If an operator needs more memory than its allocated quota, the database can write part of the intermediate data to disk and read it back as needed.

Spilling prevents out-of-memory failures, typically at the cost of higher I/O and latency.

~~~text
Input
  |
  v
In-memory hash / sort
  |
  +---- fits in memory ----> Continue
  |
  +---- exceeds memory ----> Spill partitions to disk
                                  |
                                  v
                              Read / merge
                                  |
                                  v
                               Continue
~~~

Spilling is not always a bug. For huge queries, external sorting or partitioned hash joins are valid execution paths. Still, unexpected spills often signal cardinality misestimates, low memory grants, or query issues worth reviewing.

## 6. Intermediate materialization and CTEs

Common Table Expressions (CTEs) name sub-queries for clarity:

~~~sql
WITH paid_orders AS (
    SELECT customer_id, total_amount
    FROM orders
    WHERE status = 'PAID'
)
SELECT customer_id, SUM(total_amount)
FROM paid_orders
GROUP BY customer_id;
~~~

CTEs create a logical boundary aiding readability. Whether a CTE is materialized depends on database, version, CTE type, and optimizer.

Some engines inline CTEs into the outer plan. Specific cases or syntax hints may mandate or suggest materialization. Never assume writing WITH automatically creates a temporary table.

### 6.1. Inline vs. materialize

**Inline:** the optimizer merges the sub-expression into the larger query, enabling predicate and projection pushdown across the boundary.

**Materialize:** the engine evaluates the CTE once and retains results for consumers to read.

Inlining allows global optimization. Materializing avoids recomputing expressions referenced multiple times or creates helpful execution boundaries.

### 6.2. When materializing can hurt

If the outer query needs only a tiny slice of the CTE, materializing the entire CTE creates massive unnecessary intermediate rows.

For instance, the CTE produces millions of records, while the consumer filters down to one customer. If the optimizer cannot push predicates across the materialization barrier, the engine builds and stores far more data than needed.

Conversely, if an expensive expression is referenced several times, materializing can avoid redundant work.

Always inspect the actual execution plan rather than guessing from SQL syntax.

## 7. Temporary tables and explicit materialization

When you intentionally want to keep an intermediate result within a session or transaction, temporary tables can be used where supported.

~~~sql
CREATE TEMPORARY TABLE paid_order_summary AS
SELECT customer_id, SUM(total_amount) AS total
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id;
~~~

Multiple queries can then read it:

~~~sql
SELECT *
FROM paid_order_summary
WHERE total > 10000;
~~~

### 7.1. Benefits

- Compute an expensive aggregation once and reuse it repeatedly.
- Add dedicated indexes on the intermediate result if needed.
- Break complex queries into observable steps.
- Assist step-by-step testing.
- Reduce repeated load on base tables within the workflow.

### 7.2. Costs and lifecycle

Temporary tables consume memory or disk, require cleanup, and follow session/transaction scoping per database rules.

Clarify:

- Who creates and drops it?
- Does it live for a statement, transaction, or session?
- Does it have indexes?
- Can multiple requests share it?
- Is its data snapshot-consistent with source queries?
- How does the workflow recover if creation fails?

Do not introduce temporary tables just to avoid a short CTE without measurable gains.

## 8. Materialized views: persistence across queries

A materialized view stores a query's result as readable data.

Unlike standard views—which store a query definition evaluated on read—materialized views persist computed results from a snapshot or refresh cycle.

Example:

~~~sql
CREATE MATERIALIZED VIEW customer_sales AS
SELECT customer_id, SUM(total_amount) AS total_sales
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id;
~~~

Dashboards can read customer_sales instead of aggregating orders on every view.

### 8.1. Benefits

- Cuts cost of repeated queries.
- Creates read models tailored for dashboards.
- Allows indexing materialized results.
- Isolates analytical reads from heavy transactional writes.
- Stabilizes latency for common queries.

### 8.2. Full refresh vs. incremental refresh

Full refresh recomputes everything from source tables. Semantics are straightforward, though CPU and I/O cost can be high.

Incremental refresh updates only affected parts. It lowers cost yet requires tracking changes and handling inserts, updates, and deletes accurately.

Databases differ widely in refresh support. Verify capabilities and limits for your engine.

### 8.3. Freshness and staleness

Materialized views may lag behind the latest source changes.

Define clearly:

- Scheduled refresh or event-driven refresh?
- Maximum acceptable lag?
- Do refreshes run concurrently with readers?
- If refresh fails, how long is stale data served?
- Is last-updated timestamp surfaced to users?

For live balances or immediate access checks, stale materialized views may be unsuitable. For daily revenue reports, minutes or hours of lag may be acceptable.

## 9. Result caching and cache invalidation

Caches store results for reuse across requests. A cache typically defines keys, values, lifetimes, and eviction policies.

~~~text
Request
   |
   v
Build cache key
   |
   v
Cache lookup
   |
   +---- Hit ----> Return cached value
   |
   +---- Miss ---> Compute result
                       |
                       v
                   Store value
                       |
                       v
                   Return result
~~~

### 9.1. Cache keys must represent all inputs

If results depend on tenant, user, locale, permissions, or filters, those dimensions likely belong in the cache key.

A cache key containing only orderId fails if visibility varies by user permissions or tenant.

Incomplete cache keys can leak one user's data to another. That is a correctness bug and potentially a security vulnerability.

### 9.2. TTL and invalidation

Two common freshness mechanisms:

- TTL: entries expire after a duration.
- Explicit invalidation: entries are deleted or updated when source data changes.

TTL is simple to implement yet bounds only maximum staleness rather than guaranteeing freshness. Explicit invalidation reacts faster yet must cover every write path and failure mode.

Systems often combine both: invalidate on events and set TTL as a safety net.

### 9.3. Cache stampede

When a hot entry expires, many concurrent requests can recompute the same expensive result simultaneously.

Mitigations include:

- Single-flight or request coalescing.
- Time-bounded locks around refresh.
- Stale-while-revalidate where business logic allows.
- TTL jitter so keys do not expire simultaneously.
- Pre-warming critical keys.

Locks must include timeouts and handle dead workers; otherwise refreshes can stall permanently.

### 9.4. Caches are not the source of truth

Caches can evict entries, lose data, or hold stale values. The source of truth must stay clearly defined.

Never store critical invariants solely in a cache lacking required consistency and durability guarantees.

## 10. Memory vs. recomputation trade-offs

Materialization reduces repeated computation while raising memory/storage footprints.

Conceptually:

~~~text
Cost without materialization
  = repeated computation

Cost with materialization
  = initial computation
  + write / allocation
  + storage
  + read / deserialize
  + invalidation / refresh
~~~

When reused widely, initial cost amortizes across consumers. If used once or oversized, storing can cost more than recomputing.

### 10.1. Recompute vs. retain example

Suppose a transformation takes 8 seconds and produces 300 MB.

- One consumer reads it once: materializing probably adds no net value.
- Five consumers reuse it in a short window: retaining avoids four recomputations.
- Hundreds of consumers read it over a day: caching or a materialized view makes sense if freshness holds.

Factor in build, write, read, eviction, and refresh costs—not just function call counts.

### 10.2. Memory footprint

Actual memory usage often exceeds logical payload size:

- Object headers and references.
- Slack capacity in collections.
- Hash table buckets.
- Strings and backing arrays.
- Wrapper objects and boxing.
- Alignment and allocator overhead.
- Temporary copies during transformation or serialization.

A list holding 100 MB of logical data can consume far more heap. Measure with profilers or runtime metrics.

### 10.3. Peak memory matters more than average

If a pipeline holds inputs, intermediate results, and outputs concurrently, peak memory can spike even when individual pieces look modest.

Example:

~~~text
Input collection        400 MB
Intermediate list       350 MB
Sorted copy             350 MB
Output map              200 MB
------------------------------
Peak logical data     1,300 MB
~~~

Numbers are illustrative; real runs also add object headers and GC overhead.

Reduce peak memory by:

- Releasing inputs once unneeded.
- Using iterators or streams.
- Processing in batches.
- Reusing buffers safely.
- Projecting only required fields.
- Avoiding redundant collection copies.
- Using external sort or spilling when needed.

## 11. Partitioning and batching

When total results exceed comfortable limits, split into partitions or batches.

### 11.1. Batch processing

Instead of materializing millions of records at once:

~~~text
Read batch 1 -> transform -> write
Read batch 2 -> transform -> write
Read batch 3 -> transform -> write
...
~~~

Memory footprint stays bounded near batch size plus essential state.

Too-small batches increase I/O and scheduling overhead. Too-large batches bring back memory pressure. Measure to tune batch size.

### 11.2. Partitioned execution

Data can split by key or range:

~~~text
Dataset
  |
  +--> Partition A --> Process A
  |
  +--> Partition B --> Process B
  |
  +--> Partition C --> Process C
                       |
                       v
                  Merge results
~~~

Partitioning bounds data per worker and unlocks parallelism.

Still, watch out for skew: an oversized partition or hot key can turn one worker into a bottleneck.

### 11.3. Combine aggregate state rather than merging raw rows

If aggregation is associative, each partition produces compact aggregate state and merges states:

~~~text
Partition A -> count=100, sum=2500
Partition B -> count=120, sum=3100
Partition C -> count=80,  sum=1900
                     |
                     v
               Combine states
                     |
                     v
            count=300, sum=7500
~~~

This cuts intermediate data transferred and stored. Combiners must preserve algebra and semantics; floating-point addition can vary bitwise when addition order shifts.

## 12. Backpressure and bounded buffers

In asynchronous pipelines, producers can emit faster than consumers process.

With unbounded buffers, queues grow indefinitely until exhausting memory.

Backpressure regulates producer pace based on downstream capacity.

~~~text
Producer ---> Bounded buffer ---> Consumer
                  ^
                  |
          Demand / capacity signal
~~~

Options:

- Bounded queues.
- Pull-based demand.
- Flow control.
- Bounded batch sizes.
- Dropping or sampling if semantics allow.
- Pausing/resuming ingestion.

Not all data may be dropped. Financial events or commands must be preserved, slowing producers if needed. Telemetry may permit declared sampling policies.

### 12.1. Buffers are a form of materialization

A bounded buffer holds a slice of intermediate output so producers and consumers need not run in lockstep per element. It is short-lived materialization.

Unbounded buffers let memory grow whenever producers outrun consumers. Bounding buffers is thus a core execution design choice, not an afterthought configuration flag.

## 13. Result reuse across scopes

Results can be kept at varying scopes:

| Scope | Example | Lifetime |
|---|---|---|
| Single expression | Local variable | One evaluation |
| Single pipeline | Buffer or collection | One pipeline execution |
| Single request | Request-scoped memoization | Request lifetime |
| In-process | In-memory cache | Until eviction/restart |
| Cross-instance | Distributed cache | Per TTL/invalidation |
| In-database | Temporary table | Per session/transaction |
| Persistent | Materialized view or summary table | Until refresh/update |

Wider scopes expand reuse while raising requirements for consistency, eviction, security, and operations.

### 13.1. Memoization

Memoization stores function results keyed by input so subsequent calls with identical inputs return cached values.

Suited when:

- The function is deterministic in its inputs.
- The function has no observable side effects.
- Inputs form stable keys.
- Key cardinality stays manageable.

Unsuitable if the function depends on time, randomness, external state, or mutable data absent from the key.

### 13.2. Reuse within the same execution

If a subexpression appears repeatedly in a query plan, the optimizer can consider common subexpression elimination or materialization.

Reuse only when semantics permit. Volatile or side-effecting expressions cannot be computed once and reused if doing so alters behavior.

## 14. Snapshots, consistency, and concurrency

When materializing results, specify what point-in-time state they represent.

Suppose an aggregation runs while source tables mutate concurrently. Reading different chunks from different snapshots can produce inconsistent mixtures that never existed at any single point.

### 14.1. Snapshot consistency

Databases provide statement-level or transaction-level snapshots depending on isolation levels and engines.

If multiple queries build parts of one report needing a shared snapshot, use suitable transactions/isolation or consistent snapshot/export mechanisms.

### 14.2. Cache invalidation races

An event sequence can occur:

1. Request A reads an old value from the database.
2. Request B updates the database and invalidates the cache.
3. Request A finishes late and writes the old value into the cache.

The cache now holds stale data even though invalidation ran.

Use versioning, compare-and-set, write ordering, or proper synchronization. Simple TTL limits entry lifespan yet does not eliminate races.

### 14.3. Multi-tenancy and access control

When caching query results per tenant or user, keys and invalidation must respect access boundaries.

Never reuse results filtered for user A to serve user B. Either cache shared base data and apply authorization filters on read, or include vetted security context in cache keys.

## 15. When should you materialize?

Signals favoring materialization:

- An expensive transformation is used repeatedly.
- Consumers traverse results multiple times.
- Downstream operators need random access or full inputs.
- Results are moderately sized with clear lifetimes.
- Recomputation costs exceed storage and re-read costs.
- Valid invalidation/freshness mechanisms exist.
- Memory budgets suffice or spill strategies exist.

Conversely, prefer streaming or recomputation when:

- Results are consumed once.
- Results far exceed memory budgets.
- Computations are cheap.
- Data must always be live and invalidation is hard to guarantee.
- Pipelines can process element by element.
- Operations have side effects or depend on volatile state.

### 15.1. Decision matrix

| Question | Favors streaming/recompute | Favors materialization |
|---|---|---|
| Usage count | Once | Repeatedly |
| Computation cost | Cheap | Expensive |
| Result size | Huge | Moderate or manageable |
| Access pattern | Sequential | Multi-pass / random |
| Freshness | Must be live | Snapshot / stale window acceptable |
| Operator | Stateless pipeline | Sort, group, reuse, multi-consumer |
| Memory | Tight budget | Sufficient budget or spill |
| Side effects | Impure / hard to cache | Pure, deterministic in inputs |

These are directional guidelines. Final decisions must rest on benchmarks and concrete consistency requirements.

## 16. Measuring before and after optimization

Never materialize merely because caching sounds faster. Measure:

- CPU time.
- Wall-clock latency.
- Throughput.
- Allocation rate.
- Heap usage and peak live set.
- Garbage collection pauses.
- Disk I/O and temporary spills.
- Cache hit ratio.
- Refresh duration.
- Stale data duration.
- Rows scanned and execution plans.

### 16.1. Java

Use profilers, Java Flight Recorder, heap histograms, or benchmark frameworks to measure allocations and latency.

Measure with data sizes and distributions approximating production. Small lists in unit tests do not reflect millions of records.

### 16.2. Databases

Use EXPLAIN or database plan-analysis tools. Where available, inspect actual rows, estimated rows, sort methods, hash memory, temporary I/O, and per-operator timings.

Syntax and granularity vary by DBMS. Estimated plans do not replace actual execution measurements.

### 16.3. Fair comparisons

When benchmarking streaming vs. materialization:

- Use identical inputs.
- Use identical semantics and outputs.
- Exclude setup time from execution time where appropriate.
- Run enough iterations to minimize warm-up bias.
- Monitor GC and cache warm state.
- Measure both peak memory and latency.
- Verify results match.

Performance tuning must never alter results or consistency contracts.

## 17. Testing materialization and caches

Tests should validate both values and lifecycles.

### 17.1. Testing reuse

- Does a materialized pipeline compute exactly once?
- Does a second consumer read the same result?
- Are consumed streams prevented from invalid reuse?
- Do cache hits bypass expensive computation?

### 17.2. Testing invalidation

- Do input mutations invalidate entries?
- Does TTL expire accurately under controlled clocks?
- How are delayed or lost invalidation events handled?
- Do refresh failures retain prior valid data if designed to?
- Can older versions overwrite newer entries?

### 17.3. Testing memory boundaries

- Inputs exceeding memory budgets.
- Partition skew.
- Full buffers.
- Slow consumers.
- Spill-to-disk behavior.
- Mid-batch cancellation.
- Worker crashes mid-write.

Tests must verify bounded memory and proper recovery, not just happy paths.

### 17.4. Testing consistency

When materializing across tables or partitions, verify snapshot semantics. For tenant-scoped caches, verify zero cross-tenant leakage. For materialized views, confirm refresh lag meets contracts.

## 18. Common misconceptions

**"Lazy evaluation means results are cached."** False. Laziness only defers execution; it does not retain results for future calls.

**"Materializing is always faster."** False. Storing, copying, serializing, and re-reading carry real costs.

**"toList just converts a Stream type to List."** Not only that. It consumes the stream, executes the pipeline, and retains all elements in memory.

**"A Stream can run multiple terminal operations."** False on a single stream instance. Once consumed, open a fresh stream or keep materialized results.

**"CTEs always create temporary tables."** False. Optimizers may inline or materialize depending on engine and conditions.

**"Materialized views are always up to date."** False. They reflect the last refresh or update cycle.

**"A cache hit means correct data."** False. Keys, invalidation, authorization, and freshness must all be right.

**"Spill-to-disk means the query failed."** Not necessarily. Spilling can be a valid execution strategy, though it raises I/O and latency.

**"Parallel execution reduces memory."** Not guaranteed. Multiple partitions can allocate concurrent accumulators and buffers, raising peak memory.

**"Measuring time alone is enough."** Insufficient. Measure allocations, peak heap, GC, disk I/O, freshness, and correctness.

**"Any function can be cached."** False. Functions must be deterministic with respect to keys and free of unmodeled side effects.

## 19. Workflow for choosing materialization points

When designing a pipeline or query, proceed in order:

1. **Identify output:** does the consumer need a full collection, aggregate, or element stream?
2. **List operators:** which are stateless, stateful, or blocking?
3. **Determine usage count:** consumed once or multiple times?
4. **Estimate recomputation cost:** CPU, I/O, and external calls.
5. **Estimate size:** row count, object size, cardinality, and peak memory.
6. **Pick lifetime scope:** local, pipeline, request, process, distributed cache, or persistent view.
7. **Pick storage:** heap, bounded buffer, temporary table, disk, or materialized view.
8. **Define freshness:** snapshot, TTL, refresh schedule, or invalidation events.
9. **Verify consistency:** transactions, versioning, tenant, and authorization boundaries.
10. **Design limits:** batch sizes, partitions, memory quotas, spills, and backpressure.
11. **Benchmark:** latency, throughput, allocations, GC, and I/O.
12. **Test failures:** cache stampedes, stale writes, refresh failures, cancellations, and retries.
13. **Monitor operations:** hit ratios, refresh lag, memory pressure, and spill frequency.

## Conclusion

Materialization turns intermediate results into retained data for reading or reuse. It differs from lazy evaluation—which controls when computation happens—and from caches or materialized views—which add reuse lifecycles across calls or requests.

Pipelining fits operators that process element by element; sorts, groups, distincts, joins, and stateful operators often require buffers or intermediate structures. In Java Stream, intermediate operations are usually lazy, terminal operations consume streams, and toList or groupingBy can materialize large outputs. In databases, optimizers pipeline, inline CTEs, allocate temporary structures, or spill to disk depending on execution plans.

Materialization choices must balance recomputation against allocations, storage, reads, refreshes, invalidation, and peak memory. Define reuse counts, result sizes, freshness, snapshots, and memory budgets before introducing caches or materialized views. Measure both latency and memory/I/O, and test consistency to ensure execution optimization never alters result meaning.
