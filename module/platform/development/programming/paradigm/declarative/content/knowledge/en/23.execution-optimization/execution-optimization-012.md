# Why Can Equivalent Specifications Still Produce Different Plans?

In declarative programming, authors describe desired results or constraints to satisfy; executors decide how to run them. Consequently, the same logical intent can map to multiple physical execution plans. A query may use an index scan or sequential scan, hash join or nested-loop join; a pipeline may execute sequentially or in parallel; a constraint solver may explore variables in different orders; a reconciler may apply changes in different sequences.

This does not automatically mean the system is broken. When plans preserve the observable contract, differences lie solely in execution strategy and cost. However, "two equivalent specifications" must be defined carefully: equivalent in result sets, ordering, errors, side effects, numeric precision, or final state? Certain transformations preserve only a subset of those properties.

Plans can differ because the optimizer sees different statistics, parameters, indexes, partitions, resources, engine versions, or runtime states. Understanding these factors separates valid plan variation from performance regressions or unintended semantic drift.

## 1. Declarative specifications do not pin execution algorithms

Consider a query request:

```sql
SELECT c.customer_id, SUM(o.total) AS revenue
FROM customers c
JOIN orders o ON o.customer_id = c.customer_id
WHERE o.status = 'PAID'
  AND o.created_at >= DATE '2026-01-01'
GROUP BY c.customer_id;
```

The specification states that the system needs paid revenue per customer from a given date onward. It does not mandate which table to read first, which index to pick, which join algorithm to use, or how to distribute aggregation.

For the same specification, an executor may choose to:

- Read `orders` via sequential scan or index range scan.
- Filter orders before joining or fold filters into the scan.
- Use hash join, merge join, or nested-loop join.
- Pre-aggregate partially on workers then merge, or aggregate post-join.
- Run portions of the plan in parallel or sequentially.

This is a core benefit of declarative style: authors focus on outcomes and constraints while the engine adapts to data and environment. In return, you cannot assume source text maps permanently to one physical algorithm.

## 2. Distinguishing three kinds of equivalence

Before comparing plans, specify what must stay identical.

| Equivalence type | What must be preserved | Example |
|---|---|---|
| Syntactic equivalence | Identical structure or normalized syntax | Two expressions yield identical normalized ASTs |
| Logical/denotational equivalence | Identical meaning under language semantics | Two queries return the same row multiset on all valid inputs |
| Observational equivalence | Callers observe identical contractual behavior | Results, promised ordering, errors, and effects preserved |

Two SQL queries can differ syntactically yet agree on result multisets. Two physical plans can use different operators while implementing the same logical plan. Conversely, two visually similar queries can yield different outputs due to `NULL`, duplicates, outer joins, or `LIMIT`.

### 2.1. Domain-dependent equivalence

Two expressions may be equivalent only when specific invariants hold. For example, eliminating a join can be valid if an enforced foreign key points to a unique key. If current data happens to lack orphan rows yet the database does not enforce the constraint, join elimination is unproven across all valid states.

State transformation preconditions explicitly: constraints, nullability, uniqueness, type ranges, function purity, or ordering guarantees.

### 2.2. Exact vs. approximate equivalence

Some systems permit approximate queries, approximate aggregates, or solvers returning any constraint-satisfying solution. Contracts may then allow bounded error or multiple valid solutions. Distinguish declared tolerances from out-of-contract divergence; never label approximate computation as exact equivalence.

## 3. Logical plan and physical plan

A logical plan expresses operations independently of implementation mechanics. A physical plan selects concrete operators and resources.

```mermaid
flowchart TD
    A[Declarative specification] --> B[Parse and validate]
    B --> C[Logical plan]
    C --> D[Logical rewrites]
    D --> E[Cost-based optimizer]
    E --> F[Physical plan]
    F --> G[Executor]
    G --> H[Result]
```

Example logical plan:

```text
Aggregate(customer_id, SUM(total))
  Join(customers.customer_id = orders.customer_id)
    Scan(customers)
    Filter(status = 'PAID')
      Scan(orders)
```

One physical plan may use hash join with sequential scans; another uses nested loop with index lookups. Both implement the same logical plan.

### 3.1. Logical rewrites vs. physical choices

Logical rewrites restructure representations while preserving semantics—such as pushing filters down toward scans or fusing filters. Physical choices pick concrete implementations for logical operators—such as hash aggregate versus sort-based aggregate.

Optimizers often interleave both: rewrites expand or normalize the plan space, and the cost model evaluates physical candidates.

### 3.2. One logical plan has many physical implementations

`Join(A, B)` has no single execution path. If A is tiny, nested loop may excel; if both are large, hash join may win; if both arrive sorted on the join key, merge join cuts work. Executors adapt to data traits and resources.

## 4. Cost-based optimization: choosing plans by estimated cost

Cost-based optimizers generate or explore candidate plans, estimate costs, and select a low-cost plan under the engine's model.

Cost models combine factors like:

- Pages or bytes read.
- Row counts flowing through each operator.
- CPU for predicates, hashing, sorting, and aggregation.
- Random I/O vs. sequential I/O.
- Network transfers across nodes.
- Memory required for hash tables or sort buffers.
- Disk spill overhead.
- Parallel startup and coordination overhead.
- Connection setup or remote service calls.

Cost numbers are internal relative units, not direct millisecond guarantees. Plans costing 100 and 120 need not run in 100 ms and 120 ms.

### 4.1. Why does the same query choose different plans?

Cost models receive shifting inputs even when SQL text never changes:

- Tables grow or value distributions shift.
- Statistics are refreshed or go stale.
- Indexes are added or dropped.
- Memory, parallelism, or I/O configurations change.
- Engine upgrades alter cost models or search algorithms.
- Parameter values shift selectivity.
- Cache warmth or concurrent workloads shift.

The optimizer picks a different plan because it is solving a different cost problem.

## 5. Cardinality estimation: predicting intermediate row counts

Cardinality is the row count an operator is expected to produce. Cardinality estimates strongly drive join, aggregate, and scan choices.

Suppose `orders` has 10 million rows and the optimizer estimates `status = 'PAID'` retains 5%:

\[
10{,}000{,}000 \times 0.05 = 500{,}000\text{ rows}
\]

If actual selectivity is 70%, output reaches 7 million rows. Huge misestimates can mislead the optimizer into nested loops or undersized memory grants.

### 5.1. Statistics supporting estimation

Engines consult:

- Total row and page counts.
- Distinct value counts.
- Null fractions.
- Histograms and most-common values.
- Correlation between column values and physical storage order.
- Per-partition statistics.
- Extended statistics capturing multi-column relationships.

Statistics summarize rather than mirror full data. Histograms can miss sharp skew or complex multi-column correlations.

### 5.2. Correlations across predicates

When `country = 'VN'` and `currency = 'VND'` co-occur frequently, assuming column independence misestimates combined rows. The engine may multiply individual selectivities as if independent despite strong correlation.

Extended statistics or multi-dimensional histograms help refine estimates yet do not eliminate all errors.

### 5.3. Bad estimates must not produce wrong results

Cardinality estimates guide plan choice; they never prove rows outside estimates cannot exist. Even when estimates fail badly, valid queries must return accurate results—only speed suffers.

## 6. Join order and search space

With multiple tables, join orderings grow combinatorially. The optimizer chooses both join sequence and algorithms.

Three-table example:

```sql
SELECT ...
FROM orders o
JOIN customers c ON c.id = o.customer_id
JOIN regions r ON r.id = c.region_id
WHERE r.code = 'SOUTH';
```

One plan joins `orders` with `customers` first and then `regions`. Another filters `regions` by `code`, joins `customers` to yield a tiny customer set, and joins `orders` last.

### 6.1. Conditional commutativity and associativity

Relational inner joins typically commute and associate under bag semantics when conditions and null behaviors match. This opens many equivalent join orders.

Outer joins, lateral/correlated operations, volatile expressions, and side effects restrict or forbid reordering. Never apply inner-join algebraic laws blindly across other join kinds.

### 6.2. Exhaustive search vs. heuristics

For small queries, optimizers can explore permutations exhaustively. For large queries, search spaces explode; engines apply bounded dynamic programming, greedy heuristics, genetic algorithms, or similar heuristics.

Two optimizer versions may explore different subsets or stop earlier, producing different physical plans from identical specifications.

### 6.3. Tie-breaking and stability

When two candidate plans estimate near-identical costs, engines break ties using internal ordering, search traversal order, or runtime state. Minor engine upgrades can flip plans without any query edits.

## 7. Scan strategies: sequential, index, and bitmap

A data source can be read via multiple access paths:

| Strategy | Suited when | Trade-off |
|---|---|---|
| Sequential/table scan | Reading most of the table or contiguous storage | Reads extra pages unnecessarily when selective |
| Index scan | Highly selective predicate and matching index | Random I/O turns expensive if matching many rows |
| Bitmap index/heap scan | Combining multiple conditions or moderate row sets | Overhead building bitmaps and visiting heap |
| Partition scan | Only specific partitions match | Requires partition metadata and prunable predicates |

An existing index does not mean the optimizer should always use it. When predicates match most of a table, sequential scans beat scattered random lookups.

### 7.1. Selectivity and break-even points

Selectivity is the fraction of rows kept after a predicate. Low selectivity favors indexes; high selectivity favors table scans. Exact break-even points depend on row width, clustering, storage media, caches, and engines.

### 7.2. Index coverage

If an index contains every column required for output and predicates, the engine may perform an index-only/covering scan under certain conditions. When every row still requires a heap visit, index gains shrink.

## 8. Join algorithms: hash, merge, and nested loop

Join algorithms trade off CPU, memory, and I/O differently.

### 8.1. Nested-loop join

For each outer row, look up matching inner rows. Effective when the outer side is tiny and the inner side has a strong index. When outer is huge and inner lookups are costly, lookup counts soar.

### 8.2. Hash join

Builds a hash table on one side and probes from the other. Suited for equi-joins when one side fits memory comfortably. Memory shortages trigger partitioning and disk spills, driving up cost.

### 8.3. Merge join

Reads both inputs sorted on join keys and merges them. If inputs arrive pre-sorted, merge join avoids sorting; otherwise sort costs can outweigh gains.

### 8.4. Same results, different resources

All three return identical join outputs for identical conditions while varying in CPU, I/O, memory, and latency. Shifting data sizes or indexes easily shifts which wins.

## 9. Aggregation, sorting, and materialization

Aggregations can run via hash aggregation or sort-based aggregation. `ORDER BY` queries can sort completely or apply top-N if only leading rows are requested. CTEs/subqueries may inline or materialize depending on engine and semantics.

| Operator choice | Favorable conditions | Costs to watch |
|---|---|---|
| Hash aggregate | Moderate group counts, ample memory | Hash table size, spills, skew |
| Sort aggregate | Pre-sorted input or reusable sort order | Sort overhead, memory, disk spills |
| Full sort | Full output ordering required | O(n log n) comparisons in standard models |
| Top-N | Only small leading slice needed | Heap/selection overhead and tie semantics |
| Materialize | Intermediate results reused or boundary needed | Memory/disk usage, write/read time |
| Inline | Optimizations cross query boundaries | Repeated evaluation if referenced multiple times |

No operator wins universally. Optimizers estimate group counts, input sizes, spill risk, and reuse frequency.

## 10. Parameter sensitivity and bind values

Two runs of identical SQL text with different parameters may call for different plans.

Example:

```sql
SELECT *
FROM orders
WHERE customer_id = $1;
```

If `$1` matches a customer with 3 orders, index lookup shines. If `$1` matches a customer owning 40% of all orders, scanning large ranges wins.

### 10.1. Generic plans vs. custom plans

Engines may pick a single generic plan for prepared statements or generate parameter-specific custom plans. Generic plans save planning CPU and reuse cleanly; custom plans adapt better to skewed parameters.

Strategies vary by engine, settings, and execution history. Never assume prepared statements always freeze one plan or always optimize per current parameter.

### 10.2. Parameter sniffing/peeking

Some engines inspect parameter values during compilation to estimate selectivity. Caching that plan and reusing it on wildly different parameter distributions causes poor performance—known as parameter-sensitive plan problems.

### 10.3. Do not inline literals arbitrarily to force plans

Replacing parameters with literals reveals concrete values to the optimizer yet hurts plan caching, security, and parse overhead. Keep parameter binding to prevent injection; adjust plan strategies only after measuring and weighing trade-offs.

## 11. Schemas, indexes, and constraints reshape the plan space

Plans depend heavily on physical structures and metadata:

- New indexes open new access paths.
- Partitioning unlocks partition pruning.
- Unique constraints prove upper bounds on join cardinality.
- Enforced foreign keys can enable join elimination where valid.
- Nullability shapes outer-join and predicate reasoning.
- Columnar storage or clustering shifts read costs.
- Materialized views offer alternate data sources where supported.

Schema migrations adding indexes or altering constraints can shift plans immediately without any query text edits. This is usually intentional, though real workloads should still be measured.

## 12. Statistics, data skew, and data updates

Data rarely distributes uniformly. One `status` value like `PAID` might cover 95% of rows while others share 5%. One `customer_id` might own half the orders while most customers have only a handful.

If statistics record only averages, optimizers misjudge frequent and rare values alike.

### 12.1. Histograms and most-common values

Histograms summarize interval distributions; most-common-value statistics highlight frequent entries. They sharpen predicate estimates while remaining constrained by bucket counts and multi-column correlations.

### 12.2. Partition statistics

Distributions can vary widely across partitions. Global statistics can hide a hot partition or skewed segment. Engines need statistics aligned with pruning and scan scopes.

### 12.3. When should statistics be refreshed?

After bulk loads, massive deletes/updates, distribution shifts, or partition maintenance, consider refreshing statistics per DBMS practices. Avoid blind constant refreshes; monitor divergence between estimated rows and actual rows.

## 13. Runtime conditions and adaptive execution

Some executors adjust plans mid-execution upon observing real data.

Examples:

- Switching join strategies when a build side exceeds estimates.
- Dynamic partition pruning when join keys arrive at runtime.
- Adjusting worker counts or batch sizes.
- Picking execution branches from actual cardinalities.
- Re-optimizing remaining plan fragments after earlier stages finish.

```mermaid
flowchart TD
    A[Initial plan] --> B[Execute first stage]
    B --> C[Observe actual rows and resource use]
    C --> D{Estimate still valid?}
    D -->|Yes| E[Continue current plan]
    D -->|No| F[Adapt remaining plan]
    F --> G[Continue execution]
    E --> G
```

Adaptive execution can make final physical plans diverge from initial plans. This is expected behavior when engines declare adaptive capabilities and preserve semantics.

### 13.1. Adaptive plans are not always faster

Collecting runtime metrics and switching plans adds overhead. If adaptation triggers too late or early observations misrepresent remaining data, adaptive adjustments may not lower latency.

### 13.2. Inspect both initial and final plans

During diagnostics, distinguish the optimizer's initial plan from the actual post-adaptation plan. Checking only the initial plan misses operators swapped mid-run.

## 14. Parallelism and work distribution

A plan may execute sequentially on one worker or distribute across many. Chosen parallelism depends on:

- Data volume and partition counts.
- Available CPU and memory.
- Concurrent system load.
- Serialization and network exchange costs.
- Whether operators parallelize cleanly.
- Ordering and effect contracts.

Higher parallelism cuts wall-clock time yet adds coordination, memory, and contention. On tiny queries, worker startup cost outweighs gains.

### 14.1. Parallel plans can alter result order

Without `ORDER BY`, SQL makes no row-order promises. Parallel scans or exchanges can vary observed order across runs. When order matters, declare it explicitly with deterministic tie-breakers.

### 14.2. Parallel aggregates and floating point

Partial aggregation and merging can sum floating-point values in a different order from sequential runs. Because floating-point addition is not strictly associative, low bits may differ. For monetary or exact calculations, pick numeric types and reduction semantics carefully.

## 15. Unordered results often mistaken for plan bugs

SQL yields a bag/multiset of rows with no deterministic order unless `ORDER BY` governs the relevant query block.

Example:

```sql
SELECT order_id
FROM orders
WHERE status = 'PAID'
LIMIT 10;
```

Two runs may return 10 different rows because the engine is free to pick any 10 matching rows without ordering. That is not necessarily a plan bug.

If the 10 latest orders are required:

```sql
SELECT order_id
FROM orders
WHERE status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 10;
```

The tie-breaker `order_id` ensures determinism when `order_id` is unique. `ORDER BY created_at` alone still permits tied timestamps to swap places.

## 16. Rewrites that break equivalence under NULL or duplicates

Optimizers must obey exact language semantics.

### 16.1. SQL bag semantics

SQL preserves duplicates unless `DISTINCT` is specified. Rewriting `UNION ALL` to `UNION`, or injecting unnecessary distincts, drops duplicates and changes results.

### 16.2. Three-valued logic

Predicates with `NULL` can yield `UNKNOWN`. Boolean rewrites must follow three-valued truth tables rather than mechanically applying two-valued Boolean identities.

### 16.3. Outer joins

Shifting predicates between `WHERE` and `ON` alters which rows survive. Join elimination requires enforced constraints and clear nullability rules.

For example, the following two queries are not equivalent:

```sql
-- Keep only customers with at least one paid order.
SELECT c.customer_id, o.order_id
FROM customers c
LEFT JOIN orders o ON o.customer_id = c.id
WHERE o.status = 'PAID';

-- Keep every customer; order columns are NULL if no paid order exists.
SELECT c.customer_id, o.order_id
FROM customers c
LEFT JOIN orders o
  ON o.customer_id = c.id
 AND o.status = 'PAID';
```

In the first query, unmatched rows extend to `NULL` and get dropped by `WHERE o.status = 'PAID'`. In the second, the condition limits right-side matches, keeping customers without paid orders. Optimizers may relocate predicates only when both forms are proven equivalent in context.

### 16.4. Volatile and effectful functions

`random()`, clock functions, sequences, or side-effecting UDFs vary by invocation count and evaluation order. Optimizers must respect volatility/effect tags before inlining, folding, duplicating, or removing calls.

## 17. Evaluation order and observable errors

Two expressions can match on non-error inputs yet differ when one throws an exception.

Example:

```text
denominator != 0 and (100 / denominator) > 2
```

If a DSL guarantees left-to-right short-circuiting, division never runs when denominator is 0. If an optimizer swaps the operands without proving safety, errors start appearing.

In SQL, evaluation order is not guaranteed merely by left-to-right text placement. Never rely on predicate ordering to guard potentially failing casts or divisions; use dialect-safe constructs or pre-validated data.

## 18. Plan caches and plan stability

Engines cache execution plans to avoid repeated planning. Plan caching lowers planning CPU yet can keep stale plans active after data, statistics, schemas, or parameter distributions change.

### 18.1. Plan cache invalidation

Cached plans may invalidate when:

- Schemas or dependencies change.
- Indexes are dropped or altered.
- Statistics refresh.
- Functions or extensions are replaced.
- The engine detects a cached plan is stale or invalid.

Details vary by DBMS. Never assume every change invalidates immediately or identically across systems.

### 18.2. Plan stability is not an absolute goal

Keeping plans steady helps sensitive workloads, yet old plans degrade as data scales. The primary goal is preserving semantics and meeting performance targets—not freezing every operator regardless of shifting conditions.

### 18.3. Plan baselines and hints

Some systems support plan baselines, profiles, or hints to steer optimizers. These operational levers carry risk: hints age badly after schema/data shifts and can lock in poor plans. Apply them only after measurement, with documented justification and scheduled reviews.

## 19. Plan differences across engines and versions

The same SQL or DSL can run on different engines, differing in:

- Supported features and operators.
- Cost models and statistics formats.
- Rewrite rules and join enumeration.
- Index access methods.
- Null, collation, timezone, or numeric semantics.
- Parallelism, vectorization, and distributed exchanges.
- Runtime adaptation and plan caching.

Even on the same engine, minor version upgrades adjust optimizer behavior. Portability therefore means satisfying the shared language contract and semantics—not guaranteeing every engine builds an identical physical plan.

### 19.1. SQL dialects and compatibility

Two DBMSs may accept identical SQL syntax while differing in implementations or subtle semantics. Syntax compatibility alone is insufficient; test nulls, ordering, decimals, timezones, isolation, and function behavior.

### 19.2. Versioned execution profiles

Record engine version, capability profile, planner settings, and schema revision alongside plan fingerprints so conditions producing a plan stay auditable.

## 20. Java Stream: same pipeline, different execution strategies

Java Stream lets the same pipeline run sequentially or in parallel:

```java
long sequential = orders.stream()
    .filter(Order::isPaid)
    .mapToLong(Order::totalInCents)
    .sum();

long parallel = orders.parallelStream()
    .filter(Order::isPaid)
    .mapToLong(Order::totalInCents)
    .sum();
```

With non-overflowing integers and pure functions, both produce identical sums. Yet parallel execution brings different overhead and processing order. If lambdas mutate shared state, rely on side-effect order, or lack thread safety, results break.

Declarative pipelines do not guarantee identical execution strategies across sequential, parallel, or alternate implementations. Honor contracts for statelessness, non-interference, and reduction associativity.

## 21. Logic engines and constraint solvers: same problem, different search strategies

### 21.1. Logic/rule engines

A rule set can evaluate via forward chaining, backward chaining, agenda strategies, or incremental evaluation. When semantics define only the final fact set without fixing firing order, engines can follow different execution paths.

If rules carry side effects or order-sensitive outputs, specify execution semantics explicitly or keep rules pure/idempotent. Never assume all evaluation strategies are equivalent in the presence of effects.

### 21.2. Constraint solvers

A constraint problem can be solved with varied variable orderings, propagation strategies, branching heuristics, and search algorithms. Solvers may discover different feasible solutions while still satisfying constraints. With objectives, solutions must meet declared optimality and tolerances.

When multiple optimal solutions exist, solvers may return different ones across runs unless tie-breaking or deterministic modes apply. Never interpret timeout/`UNKNOWN` as `UNSAT`.

### 21.3. Desired-state reconcilers

Two reconcilers can apply resources in different orders yet converge to the same desired state when dependencies and idempotency are modeled properly. When resources depend on each other, ordering or readiness checks still matter. Identical manifests do not guarantee identical API call sequences or convergence timings.

## 22. Reading and comparing execution plans

When a plan changes, compare structurally rather than glancing at a single operator line.

Information to gather:

- Query/specification fingerprint.
- Engine version and capability profile.
- Schema/index/partition revision.
- Statistics timestamp or digest.
- Parameter class or values masked per policy.
- Planner configuration and parallelism.
- Estimated rows/cost per node.
- Actual rows, loops, buffers, bytes, and timings where available.
- Initial plan vs. final/adaptive plan.

### 22.1. Estimated rows vs. actual rows

Wide gaps at a node usually signal cardinality misestimation. Find the earliest diverging node; early errors cascade into join orders and memory sizing upstream.

### 22.2. Plan fingerprints

Plan fingerprints normalize operator trees to detect structural changes. Fingerprints should strip volatile details like memory addresses or runtime durations while keeping scan types, join order, predicate placement, and distribution exchanges.

Do not equate differing fingerprints automatically with regressions. Combine structural comparison with actual metrics and correctness checks.

## 23. Explain and Analyze: know what the tool actually does

In many DBMSs, `EXPLAIN` shows estimated plans without executing queries. `EXPLAIN ANALYZE` runs the query to capture actual row counts and timings; syntax and behavior vary across engines.

PostgreSQL example:

```sql
EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT customer_id, COUNT(*)
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id;
```

`ANALYZE` genuinely executes the statement. On DML, it mutates data. For DML tests, use safe environments inside rollback transactions—keeping in mind that external side effects or sequences may not roll back. Never analyze sensitive production workloads without evaluating load and side effects first.

## 24. Methodical plan regression investigation

When a query suddenly slows down, do not jump straight to hints. First identify what changed.

Investigation workflow:

1. Verify whether query text/specification and parameter class changed.
2. Compare engine versions, schemas, indexes, and partitions.
3. Check statistics refresh timestamps and data distributions.
4. Capture estimated and actual plans in an appropriate environment.
5. Locate the first node with severe cardinality misestimation.
6. Inspect scans, join orders, join algorithms, sorts, spills, and parallelism.
7. Check cache state, concurrency, memory, and network.
8. Verify semantics and outputs before altering queries or hints.
9. Test statistics refreshes, index additions, or query adjustments on representative workloads.
10. Record baselines and monitor post-deployment.

### 24.1. Planning regression vs. runtime regression

Planning regressions occur when the optimizer selects a worse plan or spends longer planning. Runtime regressions happen even with identical plans due to I/O, locks, caches, network, or shifting load. Measure both planning time and execution time.

### 24.2. Do not compare across mismatched snapshots

If data mutates between runs, outputs and plans can shift due to altered cardinalities or distributions. Use fixed snapshots or datasets when comparing optimizers, then validate on production-like workloads.

## 25. Plan reproducibility vs. result reproducibility

These two concepts are distinct:

- **Plan reproducibility:** identical inputs/configurations yield the same or equivalent physical plan.
- **Result reproducibility:** identical specifications and snapshots/contexts yield the same semantic result.

Result reproducibility usually matters more. Plans can vary while results stay identical. Conversely, identical plans do not guarantee identical results if data, parameters, clocks, random seeds, or external states differ.

To improve reproducibility, archive:

- Source specification and revision.
- Parameter values or protected parameter classes.
- Snapshot/transaction timestamps or dataset digests.
- Engine version and capability profile.
- Schema and statistics revisions.
- Planner settings and plan fingerprints.
- Random seeds/clock injections if semantics include nondeterminism.

Not every system needs pinned physical plans. For auditable workloads, recording the actual plan and context often beats forcing an unchanging plan forever.

## 26. Hints, plan forcing, and their limits

Hints can steer optimizers toward specific indexes, join orders, or parallelism. Plan baselines can lock vetted plans. They help when confirmed optimizer flaws exist, yet introduce technical debt.

Before applying a hint:

- Prove the current plan is problematic using actual metrics.
- Identify the root cause: statistics, schema, cost model, or parameter sensitivity.
- Check whether the hint blocks adaptation to future data growth.
- Set clear scope and review expiration dates.
- Monitor across engine/schema/data updates.
- Prepare a rollback path if the hint slows other workloads.

Never use hints to patch semantics or mask missing ordering/constraints. Hints control execution strategy, never replace logical contracts.

## 27. Testing correctness when plans change

Declarative engines should be tested across multiple physical strategies when configurable.

| Test | What to verify |
|---|---|
| Equivalent rewrites | Rewritten queries return identical results per semantics |
| Multiple physical plans | Varied scan/join/aggregate strategies stay accurate |
| Parameter classes | Rare and common values never break correctness |
| Statistics changes | Refreshing stats can alter plans without altering results |
| Schema/index migrations | New plans still honor contracts |
| Parallel vs. sequential | Results and effects honor execution contracts |
| NULL/duplicates/outer joins | Semantic edge cases are never mis-rewritten |
| Volatile/effectful functions | Call counts and ordering stay within contracts |
| Adaptive execution | Diverging initial/final plans preserve semantics |
| Cross-engine | Different executors satisfy portability profiles |
| Solver alternatives | Distinct solutions still meet constraints/objectives |
| Reconciler ordering | Valid apply sequences converge and stay idempotent |

### 27.1. Differential testing

Execute the same specification across two executors or plan strategies and compare outputs. Comparisons must match true semantics: bag vs. ordered equality, decimal precision, nulls, timezones, and tolerances for approximate results.

### 27.2. Metamorphic testing

Vary syntax while keeping proven meaning—such as reordering pure predicates or substituting logically equivalent queries—and assert outputs stay invariant. Never apply unproven rewrites to outer joins, volatile functions, or side effects.

## 28. Checklist for explaining why plans differ

1. Are both specifications equivalent under the same language contract?
2. Are there differences in bag/ordering, `NULL`, duplicates, or precision?
3. Are logical plans identical or did the optimizer apply different rewrites?
4. Which physical operators changed: scan, join, aggregate, sort, or exchange?
5. Where do cardinality estimates diverge from actual rows?
6. Did statistics, histograms, or data skew change?
7. Did parameter values or generic/custom plans differ?
8. Did indexes, partitions, constraints, or schema revisions change?
9. Did engine versions, cost models, or capability profiles differ?
10. Did memory, parallelism, cache warmth, I/O, or concurrency shift?
11. Did adaptive execution alter the final plan relative to the initial plan?
12. Do effects, volatile functions, or exceptions make rewrites unsafe?
13. Does the output specify deterministic ordering and tie-breakers?
14. Does the differing plan violate output or effect contracts?
15. Were actual metrics compared on the same snapshot/workload?
16. Should you refresh statistics, adjust indexes, revise the query, or use a time-bounded hint?
17. Are engine/configuration/plan fingerprints archived for reproducibility?

Equivalent specifications can yield different execution plans because executors optimize around current data, parameters, statistics, schemas, resources, and engine versions. Logical equivalence defines what must hold invariant; cost-based and adaptive optimization choose how to run it; physical plans reveal what the engine chose. To judge any change accurately, verify semantics first, then compare plans and actual metrics on identical workloads. The goal is letting engines adapt strategies as conditions shift while preserving results, ordering, errors, and side effects strictly according to contract.
