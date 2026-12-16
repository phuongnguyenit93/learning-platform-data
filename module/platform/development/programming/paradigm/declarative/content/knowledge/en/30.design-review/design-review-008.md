# Comparing Declarative and Imperative Solutions by Real Cost

Two solutions can produce the exact same result yet carry vastly different costs. An SQL query can push filtering and aggregation down to the database; a Java Stream can express a clear pipeline on data already in the JVM; an imperative loop can reduce allocations or better fit a stateful algorithm. You cannot conclude which is faster simply by counting lines of code or looking at syntax.

Design evaluation must start from **workload and data locality**, then measure CPU, I/O, network, memory, latency, throughput, operational complexity, and correctness risk. The goal is choosing an expression that meets requirements at a reasonable total cost in the real-world context.

## 1. One Requirement, Multiple Implementations

Suppose the system must return the top 100 `PAID` orders with the largest total amount from the `orders` table. The result needs order ID, customer, and total amount; if two orders tie on amount, sort by `order_id` ascending.

For deterministic ordering in this example, assume `total` and `order_id` are non-NULL and `order_id` is unique. If the schema allows `NULL`s or duplicate `order_id`s, define `NULL` ordering and add a unique tie-breaker key in both SQL and Java.

The requirement can be stated as:

- Condition: `status = PAID`.
- Order: `total` descending, `order_id` ascending.
- Limit: 100 rows.
- Projection: select only `order_id`, `customer`, `total`.

This is the exact same semantics, yet where the data lives and which engine executes it determine most of the cost.

## 2. SQL: Specifying Close to Where Data Is Stored

If the data resides in a relational database, SQL can perform all the work where the data lives:

~~~sql
SELECT order_id, customer, total
FROM orders
WHERE status = ?
ORDER BY total DESC, order_id ASC
FETCH FIRST 100 ROWS ONLY;
~~~

The `PAID` value is bound via a parameter. The database optimizer may choose:

- Index scan if a suitable index exists.
- Index-only scan if the index covers all needed columns and visibility conditions allow.
- Sequential scan if most of the table must be read.
- Top-N sort rather than sorting the entire result set.
- Parallel scan or parallel plan if the workload and configuration permit.

SQL describes the desired result. The optimizer chooses the physical plan based on statistics, cost models, constraints, indexes, and system state. A short SQL query does not guarantee a cheap plan; a long SQL query is not necessarily slow.

An illustrative index might be:

~~~sql
CREATE INDEX idx_orders_status_total_order
ON orders (status, total DESC, order_id ASC)
INCLUDE (customer);
~~~

This index can support predicate filtering, ordering, and projection in some DBMSs. `INCLUDE` is DBMS-specific syntax, not portable across all databases. Whether an index-only scan, index ordering, and `INCLUDE` are used depends on the DBMS, storage layout, visibility map, selectivity, and write workload. Indexes also increase storage footprint, `INSERT/UPDATE/DELETE` overhead, and maintenance time.

## 3. Java Stream: Pipelines on Data in the JVM

If the application already holds the list of `Order` objects in memory:

~~~java
record OrderSummary(
    String orderId,
    String customer,
    BigDecimal total
) {}

List<OrderSummary> result = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .sorted(
        Comparator.comparing(Order::total)
            .reversed()
            .thenComparing(Order::orderId)
    )
    .limit(100)
    .map(order -> new OrderSummary(
        order.orderId(),
        order.customer(),
        order.total()
    ))
    .toList();
~~~

Stream expresses a chain of transformations. Intermediate operations are generally lazy; terminal operations trigger the pipeline. However, `sorted` needs sufficient data to establish global order in the general case. Consequently, `limit` after `sorted` does not mean only the first 100 elements are processed.

For $N$ matching orders, general sorting typically costs roughly $O(N \log N)$ and requires auxiliary memory for sorting. Depending on implementation and data source, allocation and buffering can be substantial.

## 4. Imperative Loops: Direct Algorithmic Control

If data is already in the JVM and only the top 100 are needed, a min-heap of max size 100 can be used instead of sorting everything:

~~~java
Comparator<Order> bestFirst =
    Comparator.comparing(Order::total)
        .reversed()
        .thenComparing(Order::orderId);

Comparator<Order> worstFirst = bestFirst.reversed();

PriorityQueue<Order> top = new PriorityQueue<>(worstFirst);

for (Order order : orders) {
    if (order.status() != Status.PAID) {
        continue;
    }

    if (top.size() < 100) {
        top.add(order);
    } else if (bestFirst.compare(order, top.peek()) < 0) {
        top.poll();
        top.add(order);
    }
}

List<OrderSummary> result = top.stream()
    .sorted(bestFirst)
    .map(order -> new OrderSummary(
        order.orderId(),
        order.customer(),
        order.total()
    ))
    .toList();
~~~

This algorithm costs approximately $O(N \log K)$ with $K = 100$, maintains an $O(K)$ heap, and then sorts the final $K$ elements. It cuts both work and memory when $K$ is small relative to $N$. In exchange, the code carries more state and is easier to get wrong; comparators must be tested carefully to avoid inverted ordering or evicting the wrong element.

Because `PriorityQueue` places the smallest element per its comparator at the head, using the reverse of `bestFirst` keeps the worst of the $K$ retained elements at `top.peek()`. Whenever a better candidate appears, it replaces the head. This is an important invariant to test with tied `total`s, differing `order_id`s, and small $K$.

This illustrates why comparing "Stream vs. loop" purely on syntax is flawed. The Stream above performs a full sort; the loop uses a different top-K algorithm. To compare abstractions fairly, compare identical algorithms first, then compare API overhead.

To compare Stream and loop using the same full-sort algorithm, the loop can be written as:

~~~java
List<Order> selected = new ArrayList<>();
for (Order order : orders) {
    if (order.status() == Status.PAID) {
        selected.add(order);
    }
}

selected.sort(
    Comparator.comparing(Order::total)
        .reversed()
        .thenComparing(Order::orderId)
);

List<OrderSummary> result = selected.stream()
    .limit(100)
    .map(order -> new OrderSummary(
        order.orderId(),
        order.customer(),
        order.total()
    ))
    .toList();
~~~

This loop and the full-sort Stream both have $O(N \log N)$ complexity after filtering and must hold the matching set to sort. Any runtime difference should be benchmarked; differences from the top-K algorithm belong in a separate comparison.

These examples use `record` and `Stream.toList()`, assuming Java 16 or newer. For older Java versions, replace `record` with a class and use `Collectors.toList()`.

## 5. Define Semantics Before Measuring

Before benchmarking, align all three approaches on identical outcomes:

- Only `PAID` orders.
- Top 100 by `total` descending.
- Tie-breaker `order_id` ascending.
- Projection of the same three fields.
- `NULL` rules for `total` and `order_id`.
- Whether duplicate `order_id`s are allowed.
- Whether results must be stable across runs.

If SQL excludes `NULL` totals in `ORDER BY` under one rule while a Java comparator handles nulls differently, the two programs are not equivalent. If one picks any 100 tied rows while another adds a tie-breaker, their outputs are not equivalent either.

Correctness comes first. A faster program returning a different answer is not a valid optimization.

## 6. What Makes Up Real Cost?

Total cost can be broken down into groups:

| Cost Group | Questions to Answer |
|---|---|
| CPU | How many comparisons, transforms, hashes, and serializations? |
| I/O | How many pages/records read or written? Is there random I/O? |
| Network | How many bytes cross DB connections or service boundaries? |
| Memory | How many objects, buffers, and intermediate collections? |
| Allocation/GC | How many objects allocated and what is the GC pause/CPU cost? |
| Latency | P50, P95, P99 from request to result? |
| Throughput | How many requests or records per second? |
| Contention | Locks, connection pools, CPU saturation, queueing? |
| Operational cost | How much do indexes, caches, deployment, tuning, and observability cost? |
| Change cost | How easy is code to understand, test, and modify when rules change? |

Not all costs collapse into a single number. Some are resource consumption, others are SLO limits or human costs. Clarify the optimization target first: low latency, high throughput, low cloud spend, operational simplicity, or ease of change.

## 7. Data Locality Usually Matters More Than Syntax

Consider two scenarios:

**Scenario A — data in the database:** 10 million rows sit in PostgreSQL, and the application only needs 100 rows. Filtering and top-N in SQL inside the database usually avoids pulling millions of records over the network.

**Scenario B — data already in the JVM:** 20,000 objects are already loaded from a file or cache. Running a Stream or loop in memory can be far cheaper than writing data into a database just to query it back.

Placing computation close to data reduces:

- Network transfer.
- Serialization/deserialization.
- Object materialization.
- Application-side buffering.
- Round-trip latency.

However, computing near data does not always win. The database may be overloaded, the JVM may have spare CPU, or the Java transformation may not map efficiently to SQL. Measure the whole system rather than a single code snippet.

## 8. Data Transfer Cost Model

A simple estimate:

\[
T_{transfer} \approx \frac{B}{R} + T_{roundtrip}
\]

Where:

- $B$ is bytes transferred.
- $R$ is effective network/connection throughput.
- $T_{roundtrip}$ is round-trip setup and response wait time.

If a query returns 100 rows × 200 bytes ≈ 20 KB, transfer cost may be tiny. If it loads 10 million rows × 200 bytes ≈ 2 GB only to filter in the JVM, network and allocation overhead can dwarf predicate CPU.

This is only a rough model. Compression, protocol framing, TLS, fetch size, connection pooling, row decoding, and network contention all affect real measurements.

## 9. Filter Early and Narrow Projections

Two principles commonly cut cost:

- Filter as close to where data resides as possible, when semantics and the optimizer allow.
- Select only the columns actually needed.

Unnecessary example:

~~~sql
SELECT *
FROM orders
WHERE status = 'PAID';
~~~

If the screen only needs `order_id`, `customer`, and `total`, a narrower query is:

~~~sql
SELECT order_id, customer, total
FROM orders
WHERE status = 'PAID';
~~~

Narrow projections reduce transferred bytes, memory materialization, and can enable covering/index-only access. Still, avoid creating wide indexes for every projection: every index carries write, storage, and cache costs.

In Java, map to `OrderSummary` after filtering to avoid allocating summaries for discarded items. Even so, if the source is already a `List<Order>`, the original `Order` objects already exist; the main savings are fewer new objects and smaller downstream data.

## 10. Algorithmic Complexity: Full Sort vs. Top-K

For $N$ items and $K$ requested results:

| Approach | Typical Complexity | Auxiliary Memory |
|---|---|---|
| Full sort then limit | $O(N \log N)$ | $O(N)$ or sort-implementation dependent |
| Min-heap top-K | $O(N \log K + K \log K)$ | $O(K)$ |
| Index supporting filter/order | Can approach $O(\log N + K)$ after range lookup | Depends on index and DBMS |
| Full scan then DB top-N | Scans $N$ rows, keeps top-N state | Depends on plan/operator |

These are complexity models, not runtime promises. If the predicate is very selective, an index may read only a small fraction. If most of the table has status `PAID`, a sequential scan can beat random index lookups.

SQL does not guarantee the optimizer always picks a top-N plan. Inspect execution plans and statistics. A top-K loop can work well on JVM data, subject to CPU, heap, comparator cost, and heap-invariant correctness.

## 11. Indexes Bring Both Benefits and Costs

Appropriate indexes can cut page reads and support ordering. However, indexes also:

- Increase disk footprint.
- Occupy buffer/cache memory.
- Increase write amplification on `INSERT/UPDATE/DELETE`.
- Cost time to build, vacuum/reindex, and back up.
- Can mislead the optimizer into bad plans if statistics are stale.

Do not judge an index by a single read query. Measure the overall workload: read/write ratio, number of queries benefiting, selectivity, hot/cold data, and operational overhead.

Composite index column order matters. Predicates on leading columns followed by sort keys can match well; reordering columns may make the index far less effective. Consult DBMS documentation and actual plans.

## 12. Java Stream vs. Loops: What Overhead Can Appear?

Streams can allocate pipeline objects, lambda objects, spliterators, and intermediate state. The JIT may inline or elide some overhead, yet you should never assume every abstraction is free.

Loops can:

- Avoid some abstraction/intermediate objects.
- Use primitive accumulators or specialized data structures.
- Exit early via `break`.
- Make state and exception control explicit.

Streams can:

- Make pipelines concise and readable.
- Encourage pure functions.
- Leverage built-in collectors.
- Support parallel execution when workloads fit.

In many applications, database/network costs outweigh small differences between Streams and loops. Optimizing a loop before addressing data locality, query plans, or transferred bytes rarely yields large gains.

## 13. Allocation and Garbage Collection

When processing millions of records, allocation can become a major cost:

- Creating a DTO per row.
- Boxing primitives into wrappers.
- Building intermediate `List`/`Map` instances.
- Allocating strings or objects inside comparators.
- Buffering rows from the JDBC driver.

Streams do not necessarily allocate a collection per operator; intermediate pipelines are generally lazy. However, `sorted`, `groupingBy`, `toList`, and stateful collectors buffer state or materialize outputs.

Loops can also allocate heavily if they construct unnecessary objects. Measure allocation rates and GC with a profiler/JFR rather than guessing from line count or API names.

For large datasets, consider:

- Projecting to compact DTOs.
- Primitive streams when genuinely beneficial.
- Bounded-state collectors.
- Streaming/cursor fetching instead of loading everything.
- Batch sizes and backpressure.
- Reducing boxing and object churn.

## 14. Parallel Streams Are Not Automatically Faster

Parallel Streams split work across multiple tasks. They can improve throughput for sufficiently large, independent, evenly distributed CPU-bound computations. They can be slower when:

- The dataset is small and splitting overhead dominates.
- Work is primarily blocking I/O.
- There is shared state or contention.
- Splits are uneven or skewed.
- The common `ForkJoinPool` is shared with other workloads.
- CPU is already saturated.

Unsafe example:

~~~java
List<Order> result = new ArrayList<>();
orders.parallelStream()
    .filter(order -> order.status() == Status.PAID)
    .forEach(result::add);
~~~

Multiple threads can mutate `ArrayList` concurrently. Use a collector:

~~~java
List<Order> result = orders.parallelStream()
    .filter(order -> order.status() == Status.PAID)
    .toList();
~~~

Even when thread-safe, parallel execution still carries overhead and can alter encounter order if unordered operations are used. Decide whether ordering is required and benchmark under production-like concurrency.

## 15. SQL Parallelism and Database Contention

Databases can use parallel scans, parallel aggregates, or parallel sorts. Yet parallel queries consume CPU, memory grants, worker slots, and I/O. Making one isolated query faster can reduce overall throughput if it starves other queries.

Evaluate:

- Single-query latency.
- Concurrent throughput.
- CPU and I/O saturation.
- Lock/wait events.
- Connection pool queueing.
- Memory grants and disk spills.
- Impact on concurrent workloads.

Do not increase parallelism just to boost an isolated benchmark if production runs many competing queries.

## 16. Latency vs. Throughput

Latency is how long a single request takes to complete. Throughput is how many requests or records complete per unit of time.

Batching can raise throughput while making the first request wait longer. Parallelism can reduce latency for one workload while increasing contention when many requests run concurrently.

During reviews, specify:

- P50/P95/P99 latency SLOs.
- Target throughput.
- Bursts and concurrency.
- Queueing time vs. service time.
- Deadlines and timeouts.
- Error/retry rates.

Never report average latency alone. Tail latency exposes queueing, locking, GC pauses, and I/O variance that averages conceal.

## 17. A General Cost Model

Use a conceptual model:

\[
C_{total} =
C_{compute} + C_{io} + C_{network} + C_{memory}
+ C_{contention} + C_{operations}
\]

For latency:

\[
T_{request} =
T_{queue} + T_{compute} + T_{io} + T_{network}
+ T_{serialization}
\]

Components can overlap in parallel pipelines; thus total time is not always a simple linear sum of component times. This formula helps frame questions and structure measurements, not serve as a specific runtime's cost formula.

## 18. Workload Profiles Guide the Choice

| Workload | Priority Focus | Worth Considering |
|---|---|---|
| Large dataset in database | Data locality, indexes, pushdown | SQL |
| Small list already in JVM | Readability, zero extra round-trips | Stream or loop |
| CPU-bound, pure transforms | Allocation, vectorization, parallelism | Stream/loop benchmarked with identical algorithms |
| Large N, small K needed | Complexity and bounded memory | Top-K heap, database top-N/index |
| Stateful workflow, side effects | Control flow, retries, transactions | Imperative orchestration with declarative rules |
| User-defined filters | Validation and security boundaries | DSL with AST/allowlist |
| Multiple backends | Semantics and conformance | Shared spec + backend adapters |

These are starting points for investigation, not absolute laws. Decide using measurements and system constraints.

## 19. What Must a Fair Benchmark Control?

Comparing SQL, Stream, and loops is meaningful only when controlling for:

- Identical datasets and data distributions.
- Identical semantics, filters, sorts, tie-breakers, and null handling.
- Identical projections and output shapes.
- Identical warm/cold cache conditions.
- Identical concurrency, or explicitly documented differences.
- Not charging fixture-creation time to one candidate while excluding it from another.
- Not ignoring network/serialization for one candidate.
- Consuming outputs to prevent dead-code elimination.
- Warmup and multiple measurement iterations.
- Variance and tail latency measurements.

Never compare a warm-cache SQL query against cold-startup Java code and draw conclusions from a single run.

## 20. Measuring Java Properly

For JVM microbenchmarks, use JMH instead of simple `System.nanoTime` loops.

A sound benchmark requires:

- Sufficient warmup for JIT compilation of hot code.
- Independent measurement iterations.
- JVM forks to reduce prior-state interference.
- Preparing input data outside the measured region when measuring transforms.
- Consuming results via return values or `Blackhole`.
- Avoiding benchmarks that merely measure fixture allocation.
- Checking GC/allocation when relevant.

If the goal is end-to-end request performance, include deserialization, database calls, and serialization; do not benchmark only a lambda when production spends most of its time elsewhere.

## 21. Measuring SQL Properly

For databases:

- Use `EXPLAIN` to read the estimated plan.
- Use `EXPLAIN ANALYZE` when actual row counts and timings are needed, keeping in mind `ANALYZE` executes the query.
- Inspect buffers/page reads, loops, rows, and sort methods.
- Compare estimated rows against actual rows.
- Check index usage and predicate pushdown.
- Monitor wait events, locks, and connection pools.
- Run against datasets matching production scale and distribution.

`EXPLAIN ANALYZE` can trigger side effects on `INSERT/UPDATE/DELETE` or side-effecting functions. Use transaction rollbacks or a test environment; note that rollbacks cannot undo external side effects outside the database.

## 22. Cold Cache vs. Warm Cache

Cold-cache tests reflect uncached data; warm-cache tests reflect repeated workloads with hot pages/objects.

These two states can reverse conclusions:

- Small, hot indexes can be extremely fast.
- Sequential scans can win when most of a table must be read.
- Java Streams on an already-loaded heap `List` omit the cost of loading that `List`.
- First runs can suffer JIT compilation, class loading, and connection setup costs.

Document cache state in benchmarks. Never clear production caches for testing without a plan and proper authorization.

## 23. Reading Metrics Across Multiple Levels

A benchmark report should include:

| Level | Metrics |
|---|---|
| Request | P50/P95/P99 latency, error rate |
| Throughput | Requests/s, rows/s |
| CPU | Process CPU, DB CPU, utilization |
| Memory | Heap, RSS, peak memory |
| GC | Allocation rate, pause time |
| Database | Buffers, rows read, rows returned, spills, waits |
| Network | Bytes sent/received, round trips |
| Queue | Queue depth, wait time, pool saturation |
| Cost | Compute hours, storage, DB tier, operational effort |

Measurements must be tied to workload, dataset size, hardware/runtime/DB versions, configuration, and commit hash. Otherwise results are hard to reproduce and easy to misinterpret.

## 24. Maintainability and Cost of Change

Real cost also includes time to understand, modify, and operate:

- Declarative queries can be concise, yet execution plans require DB expertise to debug.
- Streams are readable for map/filter/reduce, yet hard to follow with deeply nested lambdas or side effects.
- Loops take more lines, yet state transitions can be clearer.
- DSLs empower business users to write rules, yet add parsers, validators, versioning, editors, diagnostics, and security surfaces.

Assess maintainability via:

- Number of concepts one must understand.
- Clarity of invariants.
- Testability at each layer.
- Observability on failure.
- Number of places needing edits on schema changes.
- Backward compatibility.
- Training and operational costs.

Never use lines of code as the sole metric.

## 25. Cost of Correctness and Side Effects

Imperative code offers direct control over ordering and side effects. That helps in workflows while increasing responsibility for managing state, retries, and partial failures.

Declarative code allows optimizers to reorder execution. Therefore:

- Keep predicates pure and deterministic whenever possible.
- Never hide email sending or database writes inside `filter`/`map`.
- Define transaction boundaries at the orchestration layer.
- Ensure retries are idempotent or deduplicated.
- Ensure cancellations release resources.
- Prevent the optimizer from altering observable semantics.

The cost of fixing a business bug or cleaning up duplicates can outweigh any CPU difference between two implementations.

## 26. The Database–JVM Boundary

A common anti-pattern:

~~~java
List<Order> allOrders = repository.findAll();

List<Order> paid = allOrders.stream()
    .filter(order -> order.status() == Status.PAID)
    .toList();
~~~

If the table is huge, `findAll` materializes unnecessary data onto the heap. Let the database filter:

~~~java
List<Order> paid = repository.findByStatus(Status.PAID);
~~~

If subsequent logic cannot be expressed in SQL, fetch a narrowed set or stream via cursor/batches into the JVM. Account for transaction lifetime, connection occupancy, fetch size, and backpressure.

Do not hold database cursors open across slow downstream processing without explicit designs for connection pools and timeouts.

## 27. Pushdown Can Alter Semantics If Unchecked

Pushing filters/projections down to the database cuts data transfer, yet requires verifying:

- SQL vs. Java null semantics.
- Collation and case sensitivity.
- Timezone/timestamp precision.
- Decimal rounding.
- Function semantic parity.
- Ordering and tie-breakers.
- Integer overflow and casting.

A Java filter might throw an exception on null; SQL might drop the row due to `UNKNOWN`. Never push down if outcomes diverge from the contract.

## 28. Optimize in Order of Impact

A pragmatic review sequence:

1. Confirm correctness and semantics.
2. Identify data locality and data volume.
3. Measure end-to-end latency/throughput.
4. Locate the biggest bottleneck: I/O, network, CPU, memory, or contention.
5. Inspect query plans or allocation profiles.
6. Reduce data transfer and intermediate materialization.
7. Pick an appropriate algorithm such as top-K instead of full sort where warranted.
8. Optimize API overhead or loops only after proving they are the bottleneck.
9. Re-measure under production-like concurrency.
10. Verify correctness, operability, and rollback paths.

Avoid micro-optimizing a snippet before knowing where time is actually spent.

## 29. Illustrative Review Example with Hypothetical Numbers

Suppose a workload has 5 million orders in the database, only 2% are `PAID`, and the client needs the top 100:

| Approach | Data Over Network | Application Memory | Primary Work |
|---|---:|---:|---|
| `SELECT` all then Stream filter/sort | Potentially gigabytes | Very large | Materialize, filter, sort |
| SQL filter + `ORDER BY` + `LIMIT` | Near size of 100 rows | Small | DB scan/index/top-N |
| Load `PAID` then top-K loop | Proportional to `PAID` rows | Medium/large | Transfer 100,000 rows, $O(100)$ heap |

This is a qualitative illustration, not a measured benchmark. SQL might use an index and read few pages, or scan most of the table if selectivity or indexes do not align. Loading `PAID` and running top-K might make sense if the app already needs all `PAID` orders for other steps, but makes little sense when only 100 rows are required.

Review conclusions must rely on `EXPLAIN`/actual metrics and end-to-end benchmarks rather than hypothetical tables.

## 30. Decision Matrix

| Criterion | SQL | Java Stream | Imperative Loop |
|---|---|---|---|
| Data in DB | Strong fit | Usually requires transfer | Usually requires transfer |
| Data already in JVM | Requires round-trip if moved to DB | Strong fit | Strong fit |
| Basic filter/sort/group | Handled by optimizer | Clear pipeline | Manual management |
| Specialized top-K | DB can pick top-N/index | `sorted` usually sorts all | Can use $O(K)$ heap |
| Stateful control flow | Limited in queries | Limited with side effects | Flexible |
| Parallel execution | DB planner/workers | Parallel Stream | Self-managed |
| Observability | Query plans, DB metrics | Profiler/JFR | Profiler/JFR |
| Side effects | Explicit DML/transactions, still needs care | Should not hide in pipelines | Order is visible, still needs care |
| Maintainability | Requires SQL/schema/plan knowledge | Great for simple pipelines | Great for stateful logic |

A decision matrix sparks questions rather than making decisions automatically. One system can use all three: SQL narrows the dataset, Stream transforms in the JVM, and a loop executes a specialized stateful algorithm.

## 31. Review Checklist

Before picking or changing an implementation:

- Do the candidates share identical semantics and output contracts?
- Where does the data live, and how many rows/bytes are involved?
- Can filtering, projection, and grouping be pushed down?
- Are suitable indexes available, and what is their write cost?
- Does the algorithm need a full sort or only top-K?
- Have memory, allocation, and GC been measured?
- Do P50/P95/P99 and throughput meet SLOs?
- Do benchmarks specify warmup, iterations, concurrency, and cache state?
- Have SQL plans been checked for actual rows, buffers, loops, and spills?
- Are side effects, transactions, retries, and cancellation accounted for?
- Are there null, collation, timezone, or decimal differences across backends?
- Are operational, debugging, and rule-change costs factored in?
- Can results be rolled back or shadow-compared?

## 32. Design Review Process

A review session can follow these steps:

1. Write the workload profile: data size, distribution, concurrency, bursts, and SLOs.
2. Lock down shared semantics and test cases.
3. List viable options: SQL, Stream, loop, or hybrid.
4. Trace data movement and physical operations for each option.
5. State assumptions about indexes, caches, memory, and parallelism.
6. Design fair benchmarks and production measurements.
7. Compare correctness, latency, throughput, resource usage, and change cost.
8. Pick an option, record trade-offs, and define revisit thresholds.
9. Deploy via an observable rollout with rollback capability.

Decision records should capture selection rationale, considered alternatives, measurements, benchmark environment, and limits of the conclusion. Revisit when workloads shift rather than treating past decisions as permanent.

## 33. Review Exercise

A service has two million records in a database. Each request filters by tenant, status, and date range; groups by customer; and returns the top 20 customers by total revenue.

Prepare a review:

1. Write SQL using `WHERE`, `GROUP BY`, `HAVING`/`ORDER BY`, and top-N.
2. Describe loading data into the JVM and using Stream.
3. Describe a loop with a top-K heap once data is in the JVM.
4. List data transferred and intermediate state for each option.
5. Identify candidate indexes and their write costs.
6. Note null, decimal, timezone, and tenant authorization differences.
7. Design benchmarks and metrics to collect.
8. Recommend a choice when data resides primarily in the database, and state what conditions could flip the choice.

A strong answer does not merely say SQL is faster. It explains why data locality, grouping pushdown, indexes, cardinality, and network transfer suit that workload—and specifies which measurements are required to confirm it.

## Takeaways

Comparing declarative and imperative solutions must start from semantics, workload, and data locality. SQL excels at filtering/aggregating near the database; Stream fits pipelines on JVM data; loops shine for specialized algorithms or stateful control flow. Real cost spans CPU, I/O, network, memory, allocation/GC, latency, throughput, contention, and operations. Use query plans, profilers, and fair benchmarks to locate bottlenecks; never infer speed from concise syntax. Decide based on measurements and SLOs, record trade-offs, and revisit as workloads evolve.
