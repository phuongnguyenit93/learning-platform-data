# Query Optimization

## What Is Query Optimization in a DSL?

A Domain-Specific Language for querying (query DSL) lets users describe data to read, filter conditions, joins, grouping, sorting, and result limits using syntax tailored to the application domain. The DSL may resemble SQL, object-oriented expressions, builder APIs, graph queries, or a custom declarative language.

Users typically specify **what result they want**, while the system decides **how to execute the query**. The same logical query can execute in many ways: scanning all data, using an index, reordering joins, pushing filters down to the data source, reading from a cache, or distributing work across nodes.

**Query optimization** is the process of transforming a query into a cost-effective execution plan while preserving semantics under the DSL's contract. The optimizer analyzes query structure and metadata, generates one or more execution plans, estimates costs, and selects the plan expected to be most efficient.

For example, a user writes:

~~~text
FROM Orders
WHERE customerId = 42
  AND status = "PAID"
SELECT id, total, createdAt
ORDER BY createdAt DESC
LIMIT 20
~~~

A naive execution reads every order, filters each record, extracts three fields, sorts all matches, and returns the first 20 rows. With a suitable index on `customerId` and `status`, the system locates a much smaller set upfront. If the index also supports `createdAt` ordering, the engine can read rows in order and stop after 20 matches.

Both approaches return identical results, yet their I/O, CPU, and memory costs differ dramatically.

Optimization is especially critical when:

- Data far exceeds available memory.
- Queries combine multiple sources or tables.
- The DSL supports joins, aggregates, sorting, subqueries, or graph traversals.
- Users do not directly control execution plans.
- Queries are generated dynamically by applications.
- The same DSL targets multiple backends.
- Workloads vary widely in data volume and value distributions.
- The system must bound latency, memory, or resource cost.

A good optimizer does more than make queries fast. It must also preserve determinism, handle types and nulls properly, respect access permissions, produce explainable plans, and avoid spending excessive time optimizing.

## Distinguishing Query Optimization from Parsing and Execution

A query pipeline typically spans multiple stages:

~~~text
Query DSL source
       |
       v
Lexing and parsing
       |
       v
AST / query syntax model
       |
       v
Name and type resolution
       |
       v
Logical query plan
       |
       v
Logical optimization
       |
       v
Physical plan selection
       |
       v
Physical optimization
       |
       v
Execution
       |
       v
Result
~~~

Each stage has a distinct responsibility:

| Stage | Responsibility |
|---|---|
| Parsing | Validate syntax and build query structure |
| Semantic analysis | Resolve names, types, permissions, and data relationships |
| Logical planning | Express query intent using operators |
| Logical optimization | Transform plans while preserving semantics |
| Physical planning | Pick algorithms and data access paths |
| Physical optimization | Choose ordering, parallelism, memory strategies, and runtime options |
| Execution | Run operators and produce results |

The parser should not try to pick indexes from tokens alone. At parse time, schemas, statistics, indexes, partitions, and backend capabilities may not yet be known.

Conversely, the executor should not re-interpret DSL syntax. It should receive a validated physical plan containing all required execution details.

### Optimization Is Not Rewriting Source Syntax

Two queries can differ syntactically yet yield the same logical plan. For instance, a DSL might support both filter-before-select and select-before-filter:

~~~text
FROM Orders
WHERE status = "PAID"
SELECT id, total
~~~

~~~text
FROM Orders
SELECT id, total
FILTER status = "PAID"
~~~

When grammar allows it and semantics match, the compiler can canonicalize both into the same logical plan. The optimizer operates on that model without modifying source text.

### Optimization Does Not Guarantee Every Query Is Fast

The optimizer chooses plans based on available metadata and a cost model. Statistics can be stale, data can be skewed, or backends can experience unexpected latency. A plan that looks optimal on paper can still underperform on real data.

Thus, pair optimizers with explain plans, runtime metrics, profiling, and statistics refresh mechanisms.

## Logical Query Plans

A logical plan describes a query using meaningful operators decoupled from storage formats or concrete algorithms.

Example query:

~~~text
FROM Orders
WHERE status = "PAID"
SELECT customerId, total
GROUP BY customerId
HAVING SUM(total) > 1000000
~~~

Can be represented as a logical plan tree:

~~~text
Filter (SUM(total) > 1000000)
             |
Aggregate (group by customerId, SUM(total))
             |
Project (customerId, total)
             |
Filter (status = "PAID")
             |
Scan (Orders)
~~~

Depending on the model, `Project` may sit before or after `Aggregate`; what matters is that each operator has clearly defined input/output schemas and semantics.

### Common Logical Operators

- `Scan`: read a data source.
- `Filter`: retain records matching a predicate.
- `Project`: select or compute columns.
- `Join`: combine two inputs by condition.
- `Aggregate`: compute per-group aggregations.
- `Sort`: order by expressions.
- `Limit`: bound result counts.
- `Distinct`: deduplicate records per semantics.
- `Union`: combine result sets.
- `Window`: compute over row windows.
- `Unnest`: expand collections or nested fields.
- `Apply`: evaluate expressions per record.
- `Exchange`: data distribution boundary across nodes.

Logical operators must carry enough detail to prove rewrites valid. For example, `Filter` must know whether predicates can return true, false, or unknown; `Sort` must know collation and null ordering; `Aggregate` must know whether functions are associative.

### Per-Node Schemas

Each node should carry an output schema listing column names or IDs, types, nullability, lineage, and relevant metadata.

Example:

~~~text
Project
  input:
    Orders(id: Int64, customerId: Int64, total: Decimal, status: String)
  output:
    customerId: Int64
    total: Decimal
~~~

Schemas enable the optimizer to prune unused columns, verify join types, insert casts, and avoid reading unrequested data.

### Normalizing Logical Plans

Before optimizing, the compiler typically normalizes expressions:

- Resolve identifiers to symbols or column IDs.
- Lower syntactic operators to canonical operators.
- Insert implicit casts allowed by the type system.
- Attach collation, timezone, or unit metadata.
- Normalize aliases and scopes.
- Represent subqueries as explicit nodes.
- Convert predicates into analysis-friendly forms.

Normalization should preserve source locations and mappings so diagnostics, explain output, and debugging trace back to the original DSL.

## Physical Query Plans

A physical plan describes concrete execution on a storage engine or backend. A logical `Join` might become a hash join, merge join, or nested-loop join. A logical `Scan` might become a full table scan, index scan, partition scan, or remote scan.

Example:

~~~text
Logical:
  Join Orders with Customers on customerId
       |
       v
Physical:
  Hash Join
    Build: Hash Scan Customers
    Probe: Index Range Scan Orders
~~~

Physical plans depend on:

- Storage engine types.
- Available indexes and partitions.
- Statistics and cardinality estimates.
- Parallel read capabilities.
- Data sizes and memory limits.
- Network and remote call costs.
- Backend capabilities.
- Ordering or consistency requirements.
- Runtime configuration.

### Multiple Physical Plans per Logical Plan

The optimizer can generate multiple candidates:

| Logical operation | Physical alternatives |
|---|---|
| Scan | Table scan, index scan, partition scan, remote scan |
| Filter | Local filter, storage pushdown, vectorized filter |
| Join | Nested loop, hash join, merge join, index nested loop |
| Aggregate | Hash aggregate, sort aggregate, streaming aggregate |
| Sort | In-memory sort, external merge sort, index order |
| Distinct | Hash distinct, sort distinct |
| Union | Concatenate, merge union, distributed union |

Algorithm choice balances startup cost against per-record cost. Index scans are not always faster than full scans; when a query reads most of a table, sequential scanning can be cheaper.

### Physical Properties

Physical operators can provide or require properties such as:

- Ordering: which keys the stream is sorted by.
- Distribution: how data is partitioned or hashed.
- Partitioning: which nodes or shards hold the data.
- Uniqueness: whether a key is unique.
- Boundedness: whether a stream is finite.
- Materialization: whether intermediate results are persisted.

The optimizer can exploit existing physical properties to skip redundant sorts, exchanges, or materializations.

## Rule-Based vs. Cost-Based Optimization

The two primary approaches are rule-based and cost-based optimization. Production systems usually combine both.

### Rule-Based Optimization

A rule-based optimizer applies a predefined set of transformations. Each rule matches a plan pattern and replaces it with an equivalent pattern.

Example:

~~~text
Filter(p, Filter(q, X))
              |
              v
Filter(p AND q, X)
~~~

Or pushing `Filter` below `Project` when the predicate maps safely:

~~~text
Filter(p, Project(a, b, X))
                  |
                  v
Project(a, b, Filter(rewrite(p), X))
~~~

Advantages:

- Easy to explain.
- Does not rely heavily on statistics.
- Deterministic outcomes.
- Ideal for clearly beneficial rewrites.
- Easy to unit test per rule.

Limitations:

- Does not always pick the best physical algorithm.
- Lacks visibility into actual data sizes.
- Rule application order can affect results.
- Some rewrites help only under certain workloads.

Rule-based optimization works well for normalization and algebraic rewrites before the cost-based planner picks physical plans.

### Cost-Based Optimization

A cost-based optimizer estimates the cost of candidate plans and chooses the plan with the lowest modeled cost.

Cost factors may include:

- Pages or records read.
- CPU cost for predicates and expressions.
- Memory for hash tables, sorts, and intermediate results.
- Network transfers across nodes.
- Disk spills when exceeding memory.
- Remote round trips.
- Startup latency.
- Serialization/deserialization overhead.

A simple cost model:

~~~text
TotalCost =
    ScanCost
  + FilterCost
  + JoinCost
  + AggregateCost
  + SortCost
  + NetworkCost
  + SpillCost
~~~

This is conceptual. Real engines calibrate weights to storage, runtime, workload, and latency vs. throughput goals.

Cost-based optimization chooses superior plans when statistics are good, yet quality depends heavily on estimates. Large cardinality estimation errors can yield terrible plans.

### Combining Both Approaches

A typical pipeline:

1. Normalize the logical plan.
2. Apply safe, clearly beneficial rewrites.
3. Generate physical alternatives.
4. Estimate cardinalities and costs.
5. Pick the lowest-cost plan.
6. Apply physical refinements such as parallelism or memory strategies.

Not every rewrite needs cost-based search. Straightforward simplifications can be applied directly.

## Common Logical Rewrites

Logical rewrites transform the query tree independently of concrete storage algorithms. Every rewrite must preserve results under DSL semantics.

### Predicate Pushdown

Predicate pushdown moves filter conditions as close to the data source as possible:

~~~text
Before:
Project
  |
Filter(status = "PAID")
  |
Scan(Orders)

After:
Project
  |
Scan(Orders, pushedPredicate = status = "PAID")
~~~

If the storage engine filters while scanning, fewer records flow up to parent operators, reducing I/O, memory, and network usage.

Not all predicates can be pushed down. Conditions may invoke application-only functions, non-deterministic functions, backend-unsupported casts, or differing null semantics.

### Projection Pushdown

Projection pushdown reads only required columns:

~~~text
Before:
Scan Orders(id, customerId, total, status, note, payload, createdAt)
  |
Project(id, total)

After:
Scan Orders(id, total)
~~~

Reading fewer columns lowers page I/O, network transfer, and memory—especially in columnar storage or wide-record schemas.

The optimizer must still retain auxiliary columns referenced in filters, joins, grouping, ordering, or expressions even if omitted from final output.

### Constant Folding

Expressions involving only constants can be precomputed:

~~~text
WHERE order.total > (100 * 10)
~~~

becomes:

~~~text
WHERE order.total > 1000
~~~

Constant folding reduces runtime work. However, it must respect overflow, precision, timezones, error semantics, and side-effecting functions. Never pre-evaluate an expression whose language semantics require evaluation only when its branch executes.

### Constant Propagation

If a predicate fixes an expression's value, the optimizer can propagate that knowledge downstream.

Example:

~~~text
WHERE status = "PAID"
  AND status = "PENDING"
~~~

When equality and collation semantics prove the two conditions contradict, the plan can collapse to `EmptyResult`. Be cautious with nullable fields, case-insensitive collations, or three-valued comparisons.

### Predicate Simplification

Expressions can be simplified:

~~~text
WHERE isActive = true AND region = "APAC"
~~~

can drop `= true` when Boolean and null semantics permit. Rules like `p AND TRUE = p` hold only when the DSL's logic model guarantees them.

### Join Elimination

If a join contributes no needed columns, predicates, or uniqueness properties, it may be removed. For instance, joining a lookup table solely to verify existence can become a semi-join or be eliminated when foreign-key constraints prove the outcome unchanged.

Never drop a join solely because no columns from the other table are projected. A join can multiply rows in one-to-many relationships or filter rows via matching conditions.

### Subquery Decorrelation

A correlated subquery can be rewritten into a join or aggregate to avoid re-running the subquery per row.

Example:

~~~text
SELECT customer.id
FROM Customers customer
WHERE EXISTS (
  SELECT 1
  FROM Orders order
  WHERE order.customerId = customer.id
)
~~~

Can become a semi-join:

~~~text
SemiJoin(
  Customers,
  Orders,
  Customers.id = Orders.customerId
)
~~~

Decorrelation must preserve duplicates, nulls, and `EXISTS`/`IN` semantics. Not every subquery decorrelates trivially.

### Limit Pushdown

When semantics permit, `LIMIT` can be pushed closer to sources or into sort/index operators to reduce processed data.

However, never push `LIMIT` past an operator that changes ordering or row counts in ways that alter results. For example, `LIMIT` before `ORDER BY` is not equivalent to `LIMIT` after `ORDER BY`.

### Aggregate Pushdown

If a data source supports aggregation, the engine can push `SUM`, `COUNT`, or `GROUP BY` to storage/backend layers to shrink transferred data. In distributed aggregation, partial aggregates run per partition before merging.

Verify whether aggregate functions are accurately decomposable. `SUM` and `COUNT` support partial aggregation cleanly; `median` or percentiles may require large state or approximation algorithms.

## Join Optimization

Joins are often the costliest part of analytical queries because intermediate row counts can grow rapidly.

### Join Order

Across multiple tables, join order heavily dictates intermediate cardinality.

Example:

~~~text
A JOIN B JOIN C
~~~

Can execute as:

~~~text
(A JOIN B) JOIN C
~~~

or:

~~~text
A JOIN (B JOIN C)
~~~

If `A` and `B` produce a massive intermediate set while `B` and `C` have a selective filter, the second order can be far cheaper.

The optimizer uses statistics to estimate step sizes and pick a good join order. For $N$ tables, candidate combinations grow exponentially or factorially depending on the search space and constraints.

### Join Cardinality

Output row count depends on:
- Input row counts.
- Number of distinct values (NDV) on join keys.
- Key distributions.
- Nulls and duplicates.
- Join type.
- Additional predicates.
- Constraints such as primary and foreign keys.

A basic heuristic for equi-joins uses distinct value counts:

~~~text
EstimatedJoinRows ≈
  Rows(A) * Rows(B)
  / max(NDV(A.key), NDV(B.key))
~~~

This is only a heuristic. It assumes roughly uniform distributions and independence; skewed data or correlated columns can skew estimates badly.

### Nested-Loop Join

Nested-loop join iterates one input and searches for matching rows in the other. It fits when one side is very small or supports fast index lookups.

Costs spike if the engine scans the entire inner input for every outer row. Index nested-loop joins cut costs when the inner key is indexed.

### Hash Join

Hash join builds a hash table from one input and probes it with the other. It fits equi-joins well when one side fits comfortably in memory.

Pick the build side carefully—typically the smaller estimated input. If the hash table exceeds memory, the engine partitions and spills to disk, driving costs up sharply.

### Merge Join

Merge join requires both inputs sorted by join key and scans both streams in lockstep. When inputs already share the required ordering, merge join can be very fast; when both inputs require sorting, compare total cost against hash join.

### Semi-Join and Anti-Join

Semi-joins check only whether at least one matching row exists; anti-joins find rows with zero matching partners. They fit `EXISTS`, `NOT EXISTS`, and certain `IN` forms.

Using semi-joins instead of plain joins avoids unintended duplicate rows. However, `NOT IN` differs from `NOT EXISTS` when subqueries can yield `NULL`; the optimizer must uphold exact DSL semantics.

## Statistics and Cardinality Estimation

Cost-based optimizers rely on estimates of row counts, distinct values, distributions, and data sizes.

### Table Statistics

Common statistics include:

- Row count.
- Page count or byte size.
- Average row width.
- Number of distinct values (NDV).
- Null fraction.
- Minimum and maximum values.
- Value distribution histograms.
- Cross-column correlation.
- Index selectivity.

Statistics can be gathered during ingestion, via analyze commands, or on periodic schedules.

### Column Statistics

Suppose `status` across 100 million records has only three values. `status = "PAID"` might match 90% of data if `PAID` dominates, or 2% if rare.

Knowing only `NDV = 3` is insufficient for accurate selectivity estimates. Histograms or most-common-value lists improve accuracy.

### Correlation Between Predicates

Suppose `country` and `currency` are nearly functionally dependent. If the optimizer assumes independence, the selectivity of `country = VN AND currency = VND` will be underestimated.

Extended statistics or multi-column histograms improve estimates, at the cost of higher collection and storage overhead.

### Stale Statistics

Data evolves over time. Outdated row counts and histograms can steer the planner toward poor plans.

Systems can:
- Refresh on a schedule.
- Refresh once mutations exceed a threshold.
- Use adaptive statistics.
- Track statistics age.
- Alert when estimated and actual row counts diverge sharply.

### Estimation Errors and Consequences

An early estimation error propagates up the plan tree. The optimizer might pick a nested loop over a huge input or build an oversized hash table that spills.

`Explain Analyze` should display both estimated and actual rows to pinpoint the first operator where estimates diverged.

## Indexes and Access Path Selection

An index is an auxiliary structure enabling lookups without scanning the entire source. The optimizer decides whether to use an index based on selectivity, cost, ordering, and column coverage.

### B-Tree Indexes

B-trees fit equality and range predicates on indexed keys, such as:

~~~text
WHERE createdAt >= DATE("2026-01-01")
  AND createdAt < DATE("2027-01-01")
~~~

Composite indexes are column-ordered. An index on `(customerId, createdAt)` supports filtering by `customerId` and sorting by `createdAt`, but may not efficiently serve queries filtering solely on `createdAt` if the leading key prefix is absent.

### Hash Indexes

Hash indexes excel at equality lookups, though they typically do not support range scans or ordering like B-trees. Exact capabilities depend on the storage engine.

### Covering Indexes

A covering index stores both keys and all queried fields, letting the engine answer queries without fetching base table rows.

For instance, a query reading `customerId`, `createdAt`, and `total` while filtering on `status` can be satisfied directly from a suitable covering index if it includes those columns.

### Bitmap and Specialized Indexes

Bitmap indexes can accelerate low-cardinality columns in analytical engines. Full-text, spatial, inverted, and vector indexes serve specialized predicates. The optimizer needs each index type's capabilities and cost model.

### Indexes Are Not Always Better Than Scans

If a predicate selects 70% of a table, index lookups can incur more random I/O than a sequential scan. On tiny tables, full scans can be cheaper than traversing index pages. The optimizer must weigh access paths using data size and storage characteristics.

### Partition Pruning

If data is partitioned by date and a query includes a clear date filter, the optimizer can skip irrelevant partitions:

~~~text
WHERE createdAt >= "2026-10-01"
  AND createdAt < "2026-11-01"
~~~

Partition pruning shrinks data read. Predicates must be clean enough to translate into bounds on partition keys; functions or incompatible casts around keys can block pruning.

## Predicate Ordering and Evaluation

Some engines evaluate multiple conditions sequentially. Evaluating cheap, highly selective predicates early reduces records passed to expensive predicates.

Example:

~~~text
WHERE status = "PAID"
  AND expensiveRiskScore(customerId) > 0.8
~~~

If `status` eliminates most rows, `expensiveRiskScore` runs far less often. However, reordering is valid only when expressions lack side effects and error/short-circuit semantics allow it.

### Predicate Selectivity

Selectivity is the fraction of rows passing a filter. A predicate with selectivity `0.01` retains ~1% of data; one with `0.9` retains ~90%.

The optimizer can prioritize cheap, selective predicates while weighing function cost and pushdown eligibility. Never reorder purely by selectivity if predicate evaluation can trigger errors or side effects.

### Short-Circuit Semantics

If the DSL specifies short-circuiting for `AND`, the right operand may not execute when the left operand is false. Swapping them can alter exceptions or side effects.

If the DSL defines query expressions as pure with unspecified evaluation order, the optimizer has wider latitude. Purity must be grounded in language semantics, not guessed from function names.

### Three-Valued Logic

In SQL-like DSLs, predicates can evaluate to `TRUE`, `FALSE`, or `UNKNOWN` when `NULL` appears. Two-valued Boolean identities do not always apply directly.

Example:

~~~text
NULL = 5
~~~

may yield `UNKNOWN`. Filters usually keep only `TRUE`, and `NOT`, `IN`, `BETWEEN`, and join conditions must obey the same logic model.

Optimizers must use matching truth tables for rewrites. Never turn `NOT IN` blindly into an anti-join when `NULL` values can alter outcomes.

## Optimizing Projection, Sorting, and Aggregation

Beyond filters and joins, operators handling large intermediate sets also need optimization.

### Projection Pruning

The optimizer removes unneeded columns from lower plan nodes, retaining columns used in predicates, join keys, grouping, sorting, or downstream expressions.

### Top-N Optimization

The query:

~~~text
ORDER BY total DESC
LIMIT 10
~~~

does not always need to sort every row. The engine can maintain a top-N heap of 10 elements, reducing memory from $O(N)$ to roughly $O(K)$ where $K$ is the limit, though candidate rows must still be read.

With an index on `total`, the engine can scan in order and stop early once enough rows match, subject to predicates and consistency.

### Partial Aggregation

In distributed systems, each partition can compute partial sums or counts and send compact states for merging:

~~~text
Partition 1 -> Partial Aggregate --\
Partition 2 -> Partial Aggregate ---+--> Final Aggregate
Partition 3 -> Partial Aggregate --/
~~~

This shrinks network traffic. Aggregate states must be associative/mergeable and preserve precision per semantics.

### Streaming Aggregation

If inputs arrive sorted by grouping keys, the engine can aggregate group by group without building a large hash table. Without ordering, hash aggregation is generally preferred, backed by memory budgets or disk spill strategies.

### DISTINCT

`DISTINCT` can use hash sets or sort-based deduplication. When constraints or keys guarantee uniqueness, the optimizer can eliminate `DISTINCT` altogether.

## Subqueries, CTEs, and Materialization

Query DSLs may support subqueries or common table expressions (CTEs) for structuring logic.

~~~text
WITH paidOrders AS (
  FROM Orders
  WHERE status = "PAID"
)
FROM paidOrders
WHERE total > 100000
SELECT id, total
~~~

The optimizer can inline CTEs into the plan or materialize intermediate results.

### Inlining

Inlining substitutes CTE references with the CTE's plan, enabling predicate pushdown and join reordering across CTE boundaries.

The downside is that if a CTE is referenced multiple times, inlining can duplicate computation or bloat the plan.

### Materialization

Materialization computes the CTE once and caches intermediate output for multiple consumers. It helps when the CTE is expensive and reused often, at the cost of intermediate writes/reads and blocking certain cross-boundary rewrites.

### Materialization Boundaries

A DSL can offer hints or keywords requesting materialization. Specify whether this is a hint or a hard contract. If users rely on materialization for snapshot isolation or semantics, the optimizer must honor that contract.

### Recursive Queries

Recursive CTEs or graph traversals can generate vast volumes of data. Optimizers must enforce termination conditions, maximum depth, duplicate handling, and cycle detection. Never rewrite recursion in ways that alter ordering or traversal semantics when specified by the DSL.

## Optimizing Across Diverse Backends and Data Sources

A query DSL may target relational databases, document stores, search engines, data lakes, or APIs, each with unique operators and cost profiles.

### Capability-Aware Planning

Backends can advertise capabilities:

~~~text
BackendCapabilities
  supportsFilterPushdown
  supportsProjectionPushdown
  supportsHashJoin
  supportsWindowFunctions
  supportsTransactions
  supportedFunctions
  supportedTypes
  maxInListSize
~~~

The optimizer pushes an operator down only when the backend supports matching semantics. Unsupported functions can run in the application layer after fetching data.

### Remote Query Pushdown

Pushing filters, projections, or aggregates to remote sources cuts network traffic. However, remote backends may differ in collation, timezones, null semantics, or decimal precision.

Maintain compatibility mappings for operators and types. When semantics diverge, keep the operator local or use an adapter to normalize behavior.

### Federated Queries

When joining across sources, cost models must account for:
- Per-source access cost.
- Network latency and bandwidth.
- Pushdown capabilities.
- Post-filter data sizes.
- Data placement.
- Per-source permissions and credentials.
- Cross-source consistency.

The engine might ship a small set from source A to source B for joining, or pull data to a coordinator, depending on actual sizes and capabilities.

### Backend-Specific Optimizers

A clean architecture shares a logical optimizer while delegating physical planning per backend:

~~~text
Query DSL
   |
Canonical Logical Plan
   |
Shared Logical Rewrites
   |
   +--> SQL Backend Planner
   +--> Search Backend Planner
   +--> Document Store Planner
   +--> In-memory Engine Planner
~~~

This keeps shared semantics in the logical layer while letting each backend pick optimal access paths and algorithms.

## Parameterization and Prepared Queries

Many queries run repeatedly with varying inputs:

~~~text
FROM Orders
WHERE customerId = :customerId
  AND status = :status
SELECT id, total
~~~

Parameterization separates query structure from concrete values, enabling plan reuse, lowering parse/plan overhead, and preventing unsafe string concatenation.

### Prepared Plans

A prepared query can be parsed and optimized once, then executed repeatedly with bound parameters. However, parameter values can dramatically alter selectivity and optimal plans.

If most customers have few orders while one customer has millions, a single generic plan may not fit all values.

### Parameter-Sensitive Planning

Some engines use parameter-sensitive plans, adaptive plans, or re-optimization when parameter values swing cardinality heavily.

Balance re-optimization cost against runtime savings. Never cache plans solely by query text if schemas, statistics, roles, backends, or parameter classes affect plan validity.

### Query Parameters and Injection

User values should always bind as parameters rather than concatenating into DSL source. Structural elements such as column names or sort directions must resolve through schemas and allowlists because they typically cannot bind as value literals.

## Plan Caches and Result Caches

Caching can operate at multiple layers, provided cached artifacts and invalidation conditions are clearly separated.

### Parse Cache

Stores ASTs or normalized query models for identical query texts. Cache keys must include language version, grammar version, and relevant parse options.

### Plan Cache

Stores logical or physical plans. Keys may need to include:
- Normalized query shape.
- Schema version.
- Statistics epoch or plan invalidation version.
- Backend capabilities.
- Security context or role if plan-dependent.
- Parameter types and parameter-sensitive classes.
- Session options affecting semantics.

When indexes, schemas, or statistics change, cached plans require invalidation or revalidation.

### Result Cache

Stores query outputs. Result caching is trickier because source data changes, user permissions vary, and queries may invoke time-dependent functions.

Define:
- TTL.
- Data version or invalidation events.
- Security partitioning.
- Parameter keys.
- Function determinism.
- Maximum cache size.
- Stale-cache behavior.

Do not cache results for queries involving current time, randomness, or sensitive data without explicit semantics and policies.

### Cache Stampedes

Multiple concurrent requests missing the same key can simultaneously run the same expensive query. Use single-flight execution, request coalescing, or bounded locking—ensuring one slow request does not hold locks long enough to starve others.

## Distributed Query Optimization

In distributed systems, network cost, data movement, and synchronization often outweigh single-node CPU time.

### Data Locality

Execute filters and aggregates close to where data resides to cut data movement. A query coordinator can schedule execution based on partition locality.

### Exchange and Shuffle

Operators requiring matching keys on the same partition—such as distributed hash joins or `group by`—trigger shuffles:

~~~text
Input partitions
      |
      v
Hash partition by join key
      |
      v
Network exchange
      |
      v
Local join on each worker
~~~

Shuffling consumes heavy network bandwidth and disk I/O. The optimizer must estimate transferred bytes, skew, and partition counts.

### Broadcast Joins

When one side is very small, the engine can broadcast it to every worker instead of shuffling both sides. Cap broadcast size to avoid replicating large datasets across every node.

### Data Skew

Certain keys can occur far more frequently than others, creating oversized hash partitions and straggler workers.

Techniques include skew detection, salting, adaptive repartitioning, and special hot-key handling—while preserving exact results without accidental duplicates.

### Adaptive Query Execution

Some engines monitor actual cardinalities mid-flight and adjust plans dynamically, switching join strategies or partition counts.

Adaptive execution mitigates bad estimates at the cost of runtime complexity. `Explain Analyze` must report both initial plans and runtime adjustments so operators can interpret behavior.

## Preserving Semantics During Optimization

A rewrite is valid only if it preserves DSL semantics. Pure algebraic equivalence does not suffice when a language has side effects, observable errors, or special evaluation rules.

### Nulls and Three-Valued Logic

Comparisons with `NULL` can return `UNKNOWN`. Filters usually retain only `TRUE`. Rewrites involving `NOT`, `IN`, `NOT IN`, equality, and outer joins must uphold this logic.

For example, `NOT IN` over a set containing `NULL` differs from `NOT EXISTS`. The optimizer must model semantics explicitly instead of blindly swapping syntactic patterns.

### Duplicates and Bag Semantics

Some DSLs use set semantics, stripping duplicates by default; others use bag semantics, preserving multiplicities. Joins, unions, distinct elimination, and aggregations behave differently depending on the model.

Never drop `DISTINCT` unless input uniqueness is proven. Never rewrite `UNION ALL` to `UNION`, as doing so removes duplicates.

### Ordering

Datasets usually have no default order. If the DSL guarantees ordering only with `ORDER BY`, the optimizer can reorder internal steps beforehand. However, when `LIMIT`, `OFFSET`, or window functions rely on order, the ordering contract must be preserved.

Never push `LIMIT` past an operator that can alter result order.

### Volatile and Side-Effecting Functions

Functions like `random()`, `currentTimestamp()`, `sequenceNext()`, or external service calls can return different results across evaluations.

The optimizer must not arbitrarily:
- Evaluate a volatile function once instead of per row.
- Hoist expressions to evaluate earlier.
- Reorder evaluation when side effects exist.
- Prune an unprojected expression if its semantics require side effects or error checks.

Functions should carry metadata (`deterministic`, `immutable`, `stable`, `volatile`, `pure`, `side-effecting`) so the optimizer knows which rewrites are legal.

### Error Semantics and Casts

Casts can fail on invalid data. Pushing a cast below a filter or reordering it can surface errors earlier or on rows that would otherwise have been filtered out.

A DSL can offer safe casts returning null or `Result` types to make rewrites more predictable. Regardless, error semantics must be explicit.

### Timezones, Collation, and Numeric Precision

String comparisons depend on collation; timestamps depend on timezones; `Decimal` carries precision and scale; floating-point math has rounding error and non-associativity.

Optimizers should not apply exact algebraic rewrites to floating-point arithmetic if doing so changes observable output and the DSL requires preserving evaluation order.

### Security and Row-Level Filtering

Queries may be constrained by row-level security, tenant scopes, or permission filters. Optimizers may relocate predicates only when security boundaries remain intact and data cannot leak via timing, error channels, or intermediate results.

Policy filters must be modeled in the plan as mandatory semantics rather than optional predicates that can be pruned.

## Query Hints and User Control

Some DSLs let users guide the optimizer with hints:

~~~text
FROM Orders
HINT USE_INDEX("idx_orders_customer")
WHERE customerId = 42
SELECT id, total
~~~

Hints can request:
- Specific indexes.
- Join strategies.
- Join order.
- Parallelism.
- Materialization.
- Memory budgets.
- Backends or execution modes.

### Advisory Hints vs. Hard Constraints

Distinguish advisory hints from hard constraints:

- Advisory hints: the optimizer may ignore them if inappropriate.
- Hard constraints: the system must obey them or fail with an error.

When the optimizer ignores a hint, explain output should state why. When a hard constraint renders a plan unexecutable, emit a clear diagnostic.

### Do Not Let Hints Replace the Cost Model

Hints help investigate or tune edge-case workloads, but if users need hints on every query, the optimizer or statistics likely have flaws.

Collect plans and runtime evidence to improve the cost model, schemas, or indexes rather than baking hints into permanent configurations.

### Hints and Portability

Hints are frequently backend-specific. If a query DSL supports multiple backends, namespace hints or check capabilities so a hint never changes meaning unexpectedly across engines.

## Explain Plans and Performance Analysis

Users and developers need visibility into which plan the optimizer chose and why.

### EXPLAIN

`EXPLAIN` shows the plan prior to execution:

~~~text
EXPLAIN
FROM Orders
WHERE customerId = 42
  AND status = "PAID"
SELECT id, total
ORDER BY createdAt DESC
LIMIT 20
~~~

Illustrative output:

~~~text
Limit 20
  |
Index Scan idx_orders_customer_created
  Index condition: customerId = 42
  Filter: status = "PAID"
  Order: createdAt DESC
~~~

`EXPLAIN` should display:
- Logical plan.
- Physical plan.
- Access paths.
- Join strategies and join order.
- Estimated rows.
- Estimated cost.
- Pushed-down predicates.
- Sorts or exchanges.
- Caching or materialization.
- Warnings about estimates or unsupported operators.

### EXPLAIN ANALYZE

`EXPLAIN ANALYZE` executes the query and attaches actual runtime metrics:

~~~text
Index Scan
  estimated rows: 1200
  actual rows: 1187
  loops: 1
  time: 8.4 ms
  buffers read: 24
~~~

Warn users that `EXPLAIN ANALYZE` actually executes the query. For queries with side effects, mutations, or high cost, enforce read-only modes, transaction rollbacks, or confirmations.

### Estimated vs. Actual

Comparing estimated rows against actual rows exposes cardinality errors. Locate the first operator with a large discrepancy, since estimation errors propagate upward to parent nodes.

### Plan Visualization

Editors can render plans as trees or graphs, letting users inspect each node for:
- Operator type.
- Input/output schemas.
- Estimated vs. actual rows.
- Timing and memory.
- Predicates.
- Source location in the DSL query.
- Indexes or partitions used.

Mapping plan nodes back to source spans shows users which DSL constructs produced expensive operators.

### Plan Fingerprints

A stable fingerprint groups queries sharing the same plan structure, tracks versions, and detects plan regressions. Avoid using raw query text containing sensitive literals as telemetry identifiers when normalized query shapes work instead.

## Instrumentation and Runtime Feedback

Optimizers need execution telemetry to validate their cost models.

Runtime metrics may include:

- Actual rows per operator.
- Input/output bytes.
- CPU time.
- Wall-clock duration.
- Peak memory.
- Disk spill bytes.
- Buffer/cache hits.
- Network bytes.
- Loop counts.
- Filtered rows.
- Remote calls.
- Cancellations and timeouts.

A `Filter` operator can record input and output rows to measure actual selectivity. A `Join` can record build rows, probe rows, and output rows. A `Sort` can record element counts, peak memory, and spill counts.

### Keep Instrumentation Overhead Low

Counting every record or opening trace spans per operator call can add substantial overhead. Use batched counters, sampling, or explicit profiling modes.

### Feeding Back into the Optimizer

Some systems feed runtime metrics back to refresh statistics or refine subsequent plans. Guard against overfitting to outlier runs by tagging feedback with versions, workload classes, and outlier controls.

### Query Regressions

Store baselines for critical queries:
- Plan fingerprint.
- p50/p95 duration.
- Rows scanned.
- Memory.
- Spills.
- Result cardinality.
- Backend version.

Alert when plans shift or latency exceeds thresholds, comparing under matching workloads and data profiles.

## Optimization in Object-Oriented Query DSLs and Builder APIs

Not every query DSL uses text syntax. Some are constructed via method chaining or object expressions.

Example:

~~~java
query.from(Orders.class)
     .where(o -> o.getStatus().eq("PAID"))
     .where(o -> o.getCustomerId().eq(customerId))
     .select(o -> tuple(o.getId(), o.getTotal()));
~~~

API calls build an expression tree or query model. The optimizer can run identical logical rewrites once expressions are lowered into a canonical plan.

### Expression Trees Instead of Immediate Execution

If every method immediately queries the database, the system lacks global visibility to optimize the full query. Query builders typically assemble expression trees first and compile plans at execution time.

### Lambda Translation

When a DSL accepts lambdas, only statically analyzable expressions can translate into backend query operators. Lambdas containing I/O, mutable state, or arbitrary function calls may not translate.

Distinguish:
- Expressions translated to the backend.
- Expressions evaluated in the application.
- Unsupported expressions.

Never silently fall back to evaluating predicates on the client if doing so fetches huge volumes of data or alters semantics.

### Reuse and Parameterization

Query builders can produce stable query shapes with parameters, supporting prepared plans without generating separate plans per literal value.

## Query Optimization for Streaming and Event Data

Some query DSLs operate on continuous event streams rather than static tables. Optimizations must account for time and state.

### Windowing

Window operators group events by time or count:

~~~text
FROM PaymentEvents
WINDOW TUMBLING 5 MINUTES
GROUP BY merchantId
SELECT merchantId, COUNT(*)
~~~

The optimizer must understand event time, processing time, watermarks, lateness, and window boundaries. Reordering windows past filters or aggregates can alter results when predicates depend on time or late events occur.

### State Size

Stream-to-stream joins or keyed aggregations can retain state for long periods. Cost models must consider:
- Event ingestion rate.
- Window size.
- Key cardinality.
- Retention period.
- State backend.
- Checkpoint frequency.
- Late event handling.

### Filter Pushdown and Event-Time Predicates

Filtering on event time can discard events early, provided watermark and late-arrival semantics remain intact. Processing-time predicates may not behave identically during replay.

### Backpressure

Streaming plans must regulate producer and consumer rates. Queue depths, buffers, lag, and backpressure metrics reveal downstream operators falling behind.

## Optimizing Graph Queries

A graph query DSL expresses nodes, edges, paths, and traversals.

Example:

~~~text
MATCH (customer:Customer)-[:PLACED]->(order:Order)
WHERE customer.region = "APAC"
RETURN customer.id, order.total
~~~

The optimizer can:
- Start traversals from the most selective predicate node set.
- Use indexes on labels or properties.
- Pick optimal traversal direction.
- Push filters down to node scans.
- Bound path depth when semantics allow.
- Avoid expanding unnecessary paths.
- Choose strategies for variable-length traversals.

### Graph Cardinality

Traversal cost depends on degree distributions. A single high-degree hub node can trigger a path explosion. Average degree hides hub skew; the optimizer may need per-label or per-property histograms and statistics.

### Path Semantics

Some DSLs distinguish walks, trails, and simple paths, permitting or forbidding repeated nodes or edges. Optimizers must preserve exact semantics when pruning duplicates or reordering traversals.

### Early Termination

If a query needs only `EXISTS` or a small `LIMIT`, the engine can halt traversal once enough matches are found, provided ordering and path semantics do not require scanning the full graph.

## Safe and Resource-Controlled Optimization

A query DSL may accept queries from users or external systems. The optimizer and executor must enforce resource limits.

### Query Budgets

Limits can cover:
- Maximum execution time.
- Maximum rows scanned.
- Maximum memory.
- Maximum result size.
- Maximum join count.
- Maximum recursion depth.
- Maximum remote calls.
- Maximum concurrent queries.

Budgets can be enforced at plan time and runtime. Cost estimates can reject overly expensive queries upfront, while runtime guards catch inaccuracies in estimates.

### Query Complexity Limits

The parser or semantic analyzer can cap expression depth, subquery count, join count, and literal sizes to prevent plan explosion or resource exhaustion.

### Cancellation

Clients may cancel requests. The executor must propagate cancellation tokens into scans, joins, sorts, remote connectors, and background tasks. Operators ignoring cancellation continue wasting CPU long after results are discarded.

### Tenant Isolation and Authorization

The optimizer must never strip mandatory row-level filters or tenant predicates. Plan caches must also be partitioned by security context when plans depend on permissions.

### Resource Governance

Schedulers can enforce concurrency limits, memory reservations, and queues per tenant or workload class so massive analytical queries do not starve small interactive requests.

## Testing Optimizers and Equivalence

Because optimizers alter execution structures, tests must verify that results never change while target workload plans improve.

### Unit Tests per Rewrite Rule

Each rule should test:
- Input logical plan.
- Expected transformed plan.
- Applicability preconditions.
- Negative cases where the rule must not fire.
- Semantic corner cases such as nulls, duplicates, and ordering.

### Result Equivalence Tests

Run both original and optimized queries against the same dataset and compare outputs under DSL semantics, checking duplicates and ordering where guaranteed.

### Differential Testing

Run the same query on a reference interpreter and on the optimized backend. Discrepancies expose non-equivalent rewrites or faulty backend mappings.

### Property-Based Testing

Generate random expressions and datasets and verify:
- Rewrites preserve output.
- Plans always carry valid schemas.
- Predicate pushdown preserves null behavior.
- Join reordering preserves duplicate semantics.
- Constant folding matches runtime evaluation.
- Limit/order rewrites honor contracts.

### Performance Regression Tests

Benchmarks should cover representative workloads:
- Small and large tables.
- High- and low-selectivity predicates.
- Skewed join keys.
- Indexed and unindexed paths.
- Cold and warm caches.
- Accurate and stale statistics.
- Varying concurrency levels.
- Queries with sorts, aggregates, and subqueries.

Measure more than wall-clock time: inspect rows scanned, memory, spills, network bytes, and plan shapes to understand why performance improved or regressed.

### Golden Plan Tests

Some teams store expected plans for critical queries. Golden plans catch unexpected optimizer shifts, though tests should avoid over-constraining exact physical plans across backends or versions—checking key properties such as index usage, absence of unwanted full scans, or allowed join strategies.

## Common Design Pitfalls

### Optimizing Directly on the Syntactic AST

The AST mirrors grammar, not necessarily an ideal model for optimization. Resolve names and types first, then lower to a logical plan with clean operators.

### Mixing Logical and Physical Plans

Embedding index names or hash joins directly in logical nodes hinders reusing semantics across backends. Separate query meaning from execution mechanics.

### Trusting Unreliable Statistics

Stale or missing statistics mislead the cost model into poor plans. Monitor estimated vs. actual cardinalities and maintain refresh mechanisms.

### Assuming Indexes Always Beat Scans

Indexes incur random I/O and perform poorly when predicates match large fractions of a table. Compare access paths with a cost model.

### Reordering Expressions with Side Effects

Reordering predicates or precomputing constants can alter exceptions, volatile outputs, or side effects. Function metadata and language semantics must gate rewrites.

### Ignoring Nulls and Duplicates

Many algebraic rewrites hold only under set semantics or two-valued logic. A query DSL must explicitly define bag/set semantics and three-valued logic.

### Pushing Down Without Checking Capabilities

Backends may differ on collation, timezones, or numeric arithmetic. Push operators only when semantics match.

### Lacking Helpful EXPLAIN Output

If plans omit access paths, estimates, join strategies, and pushed predicates, users cannot diagnose optimizer behavior. Provide `EXPLAIN` and actual runtime metrics.

### Caching Plans Without Dependencies

Plans go stale when schemas, indexes, statistics, backend capabilities, or security contexts change. Cache keys and invalidations must capture every dependency.

### Over-Optimizing

Exploring an overly broad plan search space can take longer than running the query. Bound search via memoization, heuristic pruning, and optimizer timeouts.

### Lacking Runtime Resource Guards

Cost estimates are imperfect. Runtimes still need timeouts, memory limits, cancellation, and scan budgets.

## Process for Building and Improving a Query Optimizer

A practical workflow follows these steps:

1. **Specify DSL semantics:** define nulls, duplicates, ordering, errors, function purity, types, timezones, and security.
2. **Build canonical logical plans:** model scan, filter, project, join, aggregate, sort, limit, and subqueries.
3. **Attach schemas and metadata:** column identities, types, nullability, source locations, constraints, and lineage.
4. **Implement rule-based rewrites:** safe constant folding, predicate/projection pushdown, simplification, and decorrelation.
5. **Build a physical operator catalog:** access paths, join algorithms, aggregates, sorts, and exchanges.
6. **Collect statistics:** row counts, NDV, histograms, null fractions, widths, and skew.
7. **Design the cost model:** CPU, I/O, memory, network, spill, and startup costs.
8. **Select physical plans:** generate candidates, estimate cardinalities, and pick plans within budgets.
9. **Integrate backend capabilities:** pushdown and translate only when semantics are equivalent.
10. **Add EXPLAIN and EXPLAIN ANALYZE:** display estimates/actuals, operators, costs, and source mappings.
11. **Capture runtime feedback:** latency, rows, memory, spills, cache hits, and network metrics.
12. **Test correctness:** rewrite tests, differential testing, property-based tests, and edge cases.
13. **Benchmark workloads:** cover small/large data, skew, caches, and concurrency.
14. **Monitor regressions:** track plan fingerprints, SLOs, query budgets, and versions.
15. **Iterate on evidence:** refine statistics, cost models, indexes, or operators based on measured bottlenecks.

An optimizer should allow disabling or scoping groups of rewrites during bug investigations under controlled, reproducible configuration. Every major optimizer decision should leave a trace in explain plans.

## Conclusion

Query optimization turns a logical query plan into a more efficient execution strategy while preserving the DSL's semantics. It typically comprises query canonicalization, logical rewrites, cardinality estimation, access-path and join-strategy selection, and backend-specific physical planning.

Techniques such as predicate pushdown, projection pruning, constant folding, join reordering, index selection, partition pruning, aggregate pushdown, top-N optimization, and subquery decorrelation dramatically reduce data read and computation. Their effectiveness relies on accurate statistics, physical properties, backend capabilities, and sound cost models.

Optimizers must preserve null logic, duplicates, ordering, function volatility, error semantics, numeric precision, timezones, and security policies. `EXPLAIN`, `EXPLAIN ANALYZE`, runtime metrics, query budgets, and equivalence testing give users plan transparency and help teams catch regressions. When logical semantics are rigorously defined, physical planning is cleanly separated, and optimization choices rely on empirical metrics, a query DSL delivers strong performance alongside a clear, stable declarative experience.
