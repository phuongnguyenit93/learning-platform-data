# Indexes, Data Access, and Physical Algorithm Selection

A declarative query describes the data to retrieve and conditions to satisfy, without usually specifying exactly how to read each data page, join two tables, or sort results. The database engine parses the query, constructs a logical plan, and selects a physical plan for execution. Indexes, data statistics, and a cost model help the engine pick appropriate access paths and algorithms.

The same SQL statement may run using a sequential scan or an index scan; join tables via nested-loop join, hash join, or merge join; or sort explicitly versus exploiting existing index order. These choices carry different costs depending on data size, predicate selectivity, value distribution, memory, cache, parallelism, and storage traits.

It is essential to distinguish **logical results** from **physical execution**. The optimizer may pick different access paths so long as they preserve query semantics. Query authors should understand these choices to design indexes, write index-friendly predicates, read execution plans, and measure performance on realistic workloads.

## 1. From declarative query to physical plan

Consider the query:

~~~sql
SELECT order_id, total
FROM orders
WHERE customer_id = 42
  AND status = 'PAID'
ORDER BY created_at DESC
LIMIT 20;
~~~

The query states that certain columns of orders are requested, filtered by customer and status, ordered newest first, and limited to 20 rows. It does not instruct the engine to scan end-to-end or use an index.

Typical pipeline:

~~~text
SQL source
    |
    v
Parse and resolve names
    |
    v
Logical query plan
    |
    v
Rewrite and simplify
    |
    v
Physical plan alternatives
    |
    v
Cost estimation
    |
    v
Chosen physical plan
    |
    v
Execution
~~~

**Logical plan** describes data operations semantically: scan relation, filter, project columns, join, aggregate, sort, and limit.

**Physical plan** specifies concrete execution: sequential scan, index scan, hash join, nested loop, sort, hash aggregate, parallel scan, or other engine-specific operators.

A logical filter may execute by checking every row after scanning the table or by looking up matching keys in an index. Both plans return identical results yet can incur vastly different costs.

### 1.1. Optimizers do not optimize literally by SQL phrasing

Predicate order or table order in SQL does not dictate execution order. The optimizer can normalize expressions, reorder joins, push filters down to data sources, or choose indexes using statistics.

SQL authors specify requirements and semantics. The optimizer selects a physical plan within equivalent transformations.

### 1.2. A plan comprises multiple operators

Conceptual example:

~~~text
Limit 20
  |
  v
Index Scan using idx_orders_customer_status_created
  Index condition: customer_id = 42 AND status = 'PAID'
~~~

Another engine might choose:

~~~text
Limit 20
  |
  v
Sort by created_at DESC
  |
  v
Filter status = 'PAID'
  |
  v
Index Scan using idx_orders_customer
~~~

These are conceptual diagrams, not fixed output from a specific database. Real plans depend on engine, schema, statistics, data, and version.

## 2. Data access paths

An access path is how the engine locates and reads needed rows from a data source.

### 2.1. Sequential scan

A sequential scan reads table pages or selected storage regions in order, checking predicates on each row.

Suited when:

- The table is small.
- The query needs most rows.
- Predicates have low selectivity (keep a large share).
- No helpful index exists.
- Sequential reading beats many random accesses.
- The engine can scan effectively in parallel.

Example:

~~~sql
SELECT *
FROM events
WHERE event_date >= DATE '2026-01-01';
~~~

If most of the table falls within that timeframe, sequential reading can be cheaper than traversing an index and hopping across many table pages.

A sequential scan does not automatically mean a bad plan. For queries reading nearly an entire table, it is often the right choice.

### 2.2. Index scan

An index scan traverses an index to find matching keys, then optionally accesses corresponding rows/pages in the table.

Suited when predicates select a small portion of data and an index supports the condition.

Example:

~~~sql
CREATE INDEX idx_orders_customer
ON orders(customer_id);

SELECT order_id, total
FROM orders
WHERE customer_id = 42;
~~~

If customer_id = 42 matches few rows, the index cuts pages read.

However, if customer_id = 42 matches a large share of the table, an index scan may jump across many pages. A sequential scan can be cheaper.

### 2.3. Index-only scan or covering access

Some engines retrieve all queried columns directly from the index without visiting table rows, provided the index holds the required data and engine visibility/consistency checks pass.

PostgreSQL syntax example:

~~~sql
CREATE INDEX idx_orders_customer_status
ON orders(customer_id, status)
INCLUDE (order_id, total);

SELECT order_id, total
FROM orders
WHERE customer_id = 42
  AND status = 'PAID';
~~~

The index holds filter keys and output columns, reducing heap/table access.

Index-only scans do not always avoid table reads entirely. Some engines must check visibility or row version status. INCLUDE syntax and index-only rules vary by DBMS.

### 2.4. Bitmap access

Some databases use bitmaps to represent row/page sets matching individual conditions and combine them. This helps when multiple separate indexes contribute and the matching row count is neither tiny nor huge.

Conceptual illustration:

~~~text
Index scan on status
       |
       v
Bitmap A
                  \
                   AND / OR
                  /
Index scan on date
       |
       v
Bitmap B
       |
       v
Visit matching table pages
~~~

Bitmaps consolidate locations to read and can avoid visiting the same page repeatedly. Implementation details depend on the engine.

### 2.5. Index scans do not guarantee result order

Even though indexes store keys in order, query output order is guaranteed only when query semantics require it and the engine provides it. In SQL, ORDER BY is required to request result order.

Without ORDER BY, never rely on incidental ordering from index scans, sequential scans, or parallel execution.

## 3. Common index structures

An index is an auxiliary structure accelerating lookups for certain access patterns. It speeds up certain queries while consuming storage and increasing write/update costs.

### 3.1. B-tree and B+ tree

The B-tree family is standard for equality and range queries. Many databases implement B+ tree variants where keys are ordered and leaf pages support sequential traversal.

Works well for patterns like:

~~~sql
WHERE customer_id = 42
WHERE created_at >= TIMESTAMP '2026-01-01 00:00:00'
WHERE total BETWEEN 100 AND 500
ORDER BY created_at DESC
~~~

B-trees can also support prefix lookups on composite indexes under engine rules.

Strengths:

- Equality lookup.
- Range scan.
- Can support ORDER BY.
- Can support MIN/MAX or merge join in certain plans.
- Suits a wide variety of OLTP queries.

### 3.2. Hash index

Hash indexes map keys via a hash function to support equality lookups.

~~~sql
WHERE session_token = 'abc123'
~~~

Hash indexes generally do not support range scans or key ordering like B-trees. Capabilities, limits, and crash recovery vary across DBMSs; never assume every database offers hash indexes with identical semantics or performance.

### 3.3. Bitmap index

Bitmap indexes store membership via bit vectors. They can suit analytical workloads, particularly on low-cardinality columns when queries combine multiple conditions.

Example attributes:

- region.
- subscription_type.
- active_flag.

Bitmap indexes can be very compact for read-heavy data. However, frequent concurrent updates can make them unsuitable for write-heavy workloads. Support for bitmap indexes and bitmap access paths depends on the engine.

### 3.4. Inverted index and full-text index

An inverted index maps a term to the list of documents/records containing that term.

~~~text
"declarative" -> [doc-2, doc-8, doc-19]
"database"    -> [doc-1, doc-2, doc-8]
~~~

Suited for:

- Full-text search.
- Token matching.
- JSON/document containment in some engines.
- Array membership or multi-valued fields.
- Search engines.

It does not replace B-trees for all predicates. Queries mixing full-text and relational filters may need multiple indexes or a dedicated search engine.

### 3.5. Spatial index

Spatial indexes accelerate lookups by location, region, or geometric relation. Some engines use R-tree variants, GiST, or similar structures.

Example:

~~~sql
SELECT id
FROM delivery_zones
WHERE ST_Contains(area, :point);
~~~

An index quickly locates candidate regions, and the engine then evaluates exact geometric predicates. Some spatial indexes filter coarsely via bounding boxes, producing false positives that require rechecking.

### 3.6. BRIN or block-range indexes

Some DBMSs provide lightweight indexes summarizing block/page ranges. BRIN in PostgreSQL is an example.

Suited when physical data order correlates with column values, such as append-only event tables ordered by time. The index records min/max or summaries per range, allowing blocks incapable of matching to be skipped.

BRIN is far smaller than a B-tree in such workloads yet lacks point-lookup precision. The engine may have to read and recheck candidate blocks.

### 3.7. Unique index

Unique indexes enforce key uniqueness and usually provide fast lookups.

~~~sql
CREATE UNIQUE INDEX uq_users_email
ON users(email);
~~~

Unique constraints are typically part of the data contract. Never check uniqueness solely in application code and assume concurrent requests cannot insert duplicate keys. Database constraints are the final line of defense for consistency.

### 3.8. Partial or filtered index

A partial index contains only rows satisfying a predicate:

~~~sql
CREATE INDEX idx_open_orders_customer
ON orders(customer_id, created_at)
WHERE status = 'OPEN';
~~~

It can be small and fast when a specific subset is queried frequently. The optimizer uses it only when it proves the query predicate implies the index predicate under engine rules.

### 3.9. Expression or function-based index

Indexes can be built over expressions:

~~~sql
CREATE INDEX idx_users_lower_email
ON users(LOWER(email));
~~~

Matching query:

~~~sql
SELECT id
FROM users
WHERE LOWER(email) = LOWER(:email);
~~~

Useful when workloads repeatedly normalize values with the same expression. Expression, collation, and semantics must match the index definition according to engine rules.

## 4. Composite indexes and column ordering

A composite index includes multiple key columns:

~~~sql
CREATE INDEX idx_orders_customer_status_date
ON orders(customer_id, status, created_at);
~~~

For ordered B-trees, the leftmost prefix rule is crucial. This index works well for:

~~~sql
WHERE customer_id = 42
~~~

or:

~~~sql
WHERE customer_id = 42
  AND status = 'PAID'
~~~

and can support range/ordering on created_at when preceding columns are appropriately constrained.

It is generally ineffective for queries filtering only on status without customer_id, because keys are ordered primarily by customer_id. Some engines offer skip-scan or extra strategies, yet never assume a composite index automatically serves every component column.

### 4.1. Equality, range, and ordering

A common design heuristic puts key equality columns first, followed by range or ordering columns, always verified against the actual workload.

Example:

~~~sql
SELECT order_id, total
FROM orders
WHERE customer_id = 42
  AND status = 'PAID'
  AND created_at >= :start_time
ORDER BY created_at DESC;
~~~

Index:

~~~sql
CREATE INDEX idx_orders_customer_status_created
ON orders(customer_id, status, created_at DESC)
INCLUDE (order_id, total);
~~~

can serve customer/status filtering, the created_at range, ordering, and projection. An index does not guarantee the plan will use it; the optimizer compares cost against alternatives.

### 4.2. Do not create indexes mechanically per individual query

Too many overlapping indexes bloat storage and write amplification. Evaluate the holistic workload:

- Which queries run most often?
- Which queries have strict latency targets?
- Which columns are combined frequently?
- How is data distributed?
- What is the INSERT/UPDATE/DELETE rate?
- Which indexes are redundant or rarely used?
- Are uniqueness or foreign-key constraints required?

An index built for a rare query can slow down the entire write workload.

## 5. Selectivity, cardinality, and statistics

The optimizer estimates how many rows pass through each operator. Statistics predict selectivity and cardinality.

**Selectivity** is the expected fraction of rows satisfying a predicate. **Cardinality** is the estimated or actual row count at a plan step.

Example on a 10-million-row table:

- customer_id = 42 matches 20 rows: very low selectivity (highly selective).
- status = 'PAID' matches 7 million rows: high selectivity (poorly selective).
- created_at within one day matches 50 thousand rows: moderate selectivity.

Here selectivity means the fraction of rows retained by the predicate: lower values mean stronger filtering. Thus an index helps greatly for the first condition, yet not necessarily for status if it matches most of the table.

### 5.1. Types of statistics

Databases may maintain:

- Estimated row count.
- Page count.
- Number of distinct values (NDV).
- Value distribution histograms.
- Most-common values.
- Null fraction.
- Correlation between key order and physical placement.
- Extended/multicolumn statistics in some engines.

Statistics help the optimizer forecast row counts and plan costs.

### 5.2. Column correlation

Suppose status = 'PAID' occurs mostly for large customers. If the optimizer assumes customer_id and status are independent, it may misestimate rows satisfying both conditions.

Bad cardinality estimates can lead to:

- Picking nested loop when the inner side is huge.
- Sizing hash joins poorly.
- Allocating wrong memory grants.
- Picking the wrong index.
- Sorting or materializing excessive data.

Some engines support extended statistics or multi-column histograms to capture correlations.

### 5.3. Statistics can become stale

After large data shifts, outdated statistics cease to be representative, causing poor plans.

Understand auto-analyze, statistics sampling, and manual refresh commands for the target engine. Do not run manual analyze commands reflexively without reviewing operational policies.

### 5.4. Skew and parameter sensitivity

A parameter may match very few rows in one call yet match most of the table in another.

Example:

~~~sql
SELECT *
FROM events
WHERE tenant_id = :tenant_id;
~~~

A small tenant has hundreds of events; a giant tenant has millions. A plan tuned for small tenants may behave terribly for giant tenants.

Some engines use parameter sniffing, bind peeking, or plan caching. Under heavy parameter skew, inspect plans across representative parameter values and review engine plan-stability features.

## 6. Cost model: what does the optimizer estimate?

The cost model assigns estimated costs to operators and plans. The goal is not always fewest operations, but lowest expected cost under the engine's model.

Factors typically include:

- Pages read/written.
- Sequential I/O vs. random I/O.
- CPU for filtering, comparing, hashing, or sorting.
- Intermediate row counts.
- Memory and disk spills.
- Network transfer in distributed setups.
- Operator startup overhead.
- Parallelism potential.
- Cache residency and storage characteristics.

### 6.1. Startup cost vs. total cost

Some operators have high startup cost but low total cost over many rows. Sorting usually reads most input before emitting its first row; an index scan can emit early rows immediately.

For small LIMIT queries, startup latency may dominate. For batch queries reading all rows, total cost typically matters more.

### 6.2. Cost is an estimate, not wall-clock time

Cost units are usually internal metrics for comparing plans, not milliseconds. A lower-cost plan is not guaranteed faster under every cache, concurrency, or storage condition.

Use EXPLAIN to inspect predictions and appropriate tools to measure real execution.

### 6.3. No fixed index threshold across all databases

You cannot claim an index always wins below 5% or 10% of rows. The break-even point depends on:

- Row width.
- Clustering/correlation.
- Page size.
- Cache hit rate.
- Random I/O cost.
- Table size.
- Index depth.
- Parallel scan support.
- Storage hardware.
- Visibility checks and MVCC overhead.

Treat selectivity as one input to the cost model, not a universal percentage rule.

## 7. Choosing a JOIN algorithm

Joins combine rows from two sources according to a condition. The same logical join can execute via multiple physical algorithms.

### 7.1. Nested-loop join

For each outer row, the engine finds matching inner rows.

~~~text
for each row in outer:
    find matching rows in inner
    emit joined rows
~~~

Suited when:

- The outer side is small.
- The inner side has a fitting index.
- The join condition supports equality or indexed lookup.
- Early rows are needed quickly.

If the outer side is large and the inner side requires full scans per row, cost explodes.

Example:

~~~sql
SELECT o.order_id, c.name
FROM orders o
JOIN customers c ON c.id = o.customer_id
WHERE o.order_id = 1001;
~~~

With few orders and a unique index on customers.id, nested loop is very efficient.

### 7.2. Hash join

Hash join typically builds a hash table from one side and scans the other side to probe for matching keys.

~~~text
Build hash table from smaller input
              |
              v
Scan larger input
              |
              v
Probe hash table
              |
              v
Emit matches
~~~

Suited for equality joins when both inputs are sizable and indexed lookups do not fit.

Trade-offs:

- Needs memory to hold the hash table.
- Spills to disk if exceeding memory budget.
- Does not naturally preserve output ordering.
- Often excels at batch joins.

### 7.3. Merge join

Merge join requires both inputs sorted by join key. The engine advances through both streams in order and pairs matching keys.

~~~text
Sorted left input  ----\
                        > Merge by key
Sorted right input ----/
~~~

Suited when:

- Inputs arrive pre-sorted from indexes or upstream operators.
- Sort cost is acceptable.
- Join keys have compatible ordering semantics.
- Data is large and sequential traversal fits.

If neither input is sorted, sorting costs can make merge join unattractive.

### 7.4. Comparing join algorithms

| Algorithm | Typically suits | Primary cost/risk |
|---|---|---|
| Nested loop | Small outer, indexed inner | Repeated lookups |
| Hash join | Equality join, large inputs | Memory, hash build, spills |
| Merge join | Pre-sorted inputs or cheap sort | Sort cost and ordering requirements |
| Index nested loop | Indexed key lookups | Heavy random access if outer is large |

No single join algorithm wins every query. The optimizer chooses based on cardinality, indexes, memory, and cost model.

### 7.5. Join order matters too

With many tables, possible join permutations grow rapidly. Picking small or selective relations early shrinks intermediate results, though the optimal order depends on join predicates and cardinalities.

Large row-estimate errors can make the optimizer select a poor join order. Statistics and EXPLAIN are therefore crucial.

## 8. Sort, LIMIT, and top-N

ORDER BY requires sorting results under declared semantics. Without a matching index or upstream order, the engine performs a sort.

### 8.1. Full sort

A full sort collects input, sorts it, and outputs results. On huge data, sorts consume memory or spill to disk.

### 8.2. Top-N optimization

For:

~~~sql
SELECT order_id, created_at
FROM orders
ORDER BY created_at DESC
LIMIT 20;
~~~

the engine may use a top-N algorithm maintaining a bounded candidate set rather than sorting everything, depending on implementation.

With a matching index on created_at DESC, the engine can read the first 20 rows directly. With extra filters or joins, execution gets more nuanced.

### 8.3. LIMIT does not replace ORDER BY

~~~sql
SELECT *
FROM orders
LIMIT 20;
~~~

does not specify which 20 rows in any business order. The engine can return different rows as plans, parallelism, or data change.

To get the 20 newest orders, write ORDER BY with a deterministic tie-breaker:

~~~sql
SELECT *
FROM orders
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
~~~

### 8.4. Pagination with OFFSET vs. keyset

Large OFFSET values can force the engine to scan and discard many rows before returning the next page.

~~~sql
SELECT order_id, created_at
FROM orders
ORDER BY created_at DESC, order_id DESC
LIMIT 50 OFFSET 50000;
~~~

Keyset pagination uses the last item of the prior page to seek forward:

~~~sql
SELECT order_id, created_at
FROM orders
WHERE (created_at, order_id) < (:last_created_at, :last_order_id)
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
~~~

Row-comparison syntax and optimization depend on the engine. Proper indexing and a total-order sort key are required. Keyset pagination is generally more stable and efficient for deep pages, though jumping to arbitrary page numbers is less straightforward than with OFFSET.

## 9. Aggregation and algorithm choice

GROUP BY, DISTINCT, COUNT, and SUM can execute via multiple strategies.

### 9.1. Hash aggregate

The engine builds a hash table keyed by group key and updates aggregate state per row.

Suited when:

- Input is unsorted by group key.
- The hash table fits memory budgets.
- Single-pass processing suffices.

With many groups or wide group keys, hash tables can consume heavy memory or spill.

### 9.2. Sort-based or stream aggregate

If input is already sorted by group key, the engine processes consecutive groups and keeps state only for the current group.

It can leverage index order or an earlier sort. If the entire input must be sorted solely to aggregate, sort cost must be factored in.

### 9.3. DISTINCT

DISTINCT may use hashing or sorting to deduplicate. Choice depends on cardinality, memory, ordering, and engine.

### 9.4. Partial aggregation

In parallel/distributed execution, each worker computes local aggregates and combines them. Aggregation needs a semantically valid combiner; floating-point rounding, DISTINCT, and ordered aggregates require special care.

## 10. Predicate sargability and writing index-friendly queries

A sargable predicate is shaped so the engine can leverage an index or efficient access method. Not every expression is sargable across every engine.

### 10.1. Avoid wrapping columns in functions without matching expression indexes

Standard B-tree indexes struggle with:

~~~sql
WHERE LOWER(email) = 'linh@example.com'
~~~

if the index is only on email. Create a matching expression index or store canonicalized values by design.

### 10.2. Compare matching data types

Implicit type casts on columns can block index usage or alter semantics. Bind properly typed parameters and inspect the engine's plan.

### 10.3. Prefix search vs. leading wildcards

The condition:

~~~sql
WHERE name LIKE 'Ada%'
~~~

can leverage certain B-tree/collation/operator-class setups.

Meanwhile:

~~~sql
WHERE name LIKE '%Ada%'
~~~

typically cannot use standard B-tree prefix lookups. Full-text, trigram, or search indexes may be needed depending on requirements and database.

### 10.4. Half-open ranges for timestamps

Instead of applying a date function to a column:

~~~sql
WHERE DATE(created_at) = DATE '2026-12-01'
~~~

use a half-open range:

~~~sql
WHERE created_at >= TIMESTAMP '2026-12-01 00:00:00'
  AND created_at <  TIMESTAMP '2026-12-02 00:00:00'
~~~

This is typically friendlier to index range scans and avoids precision pitfalls. Define timezone and date conversion rules explicitly.

### 10.5. OR and multiple predicates

Some engines combine multiple indexes or rewrite OR into multiple branches. Not all OR conditions optimize equally well. Where logic permits, UNION ALL or query rewrites can yield better plans, provided duplicates and semantics are verified.

### 10.6. Do not sacrifice readability to second-guess the optimizer

Write clear predicates, use parameterized queries, and preserve semantics. Rewrite only when execution plans and benchmarks identify a concrete bottleneck. Optimizers evolve across versions and statistics.

## 11. Indexes have costs: write amplification and operations

Every index is a structure that must be maintained when data changes.

INSERT may update multiple indexes. UPDATE on indexed columns may modify entries. DELETE marks or removes entries per engine design.

Consequences:

- Slower writes.
- Transactions hold locks or latches longer.
- Extra disk and cache consumption.
- Higher backup/replication overhead.
- Added maintenance and vacuum/rebuild work depending on the engine.
- Potential page splits or fragmentation.
- Rarely used indexes still consume resources.

### 11.1. Indexes do not replace constraints and transactions

Indexes can back unique constraints, yet correctness relies on database enforcement. Application pre-checks cannot prevent uniqueness violations under concurrency.

### 11.2. Online index builds and migrations

Building an index on a large table can impact live workloads. Some engines offer concurrent/online index creation with specific trade-offs. Check lock behavior, disk headroom, replication lag, and rollback plans.

### 11.3. Monitoring index usage

Track index scan statistics, read counts, sizes, and duplicate indexes. Low usage does not automatically mean useless: an index may enforce a constraint, serve rare critical queries, or support seasonal workloads.

## 12. Reading execution plans with EXPLAIN

EXPLAIN reveals which operators the engine plans to execute or actually executed.

PostgreSQL syntax example:

~~~sql
EXPLAIN
SELECT order_id, total
FROM orders
WHERE customer_id = 42
  AND status = 'PAID';
~~~

EXPLAIN ANALYZE runs the query and reports actual numbers:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, total
FROM orders
WHERE customer_id = 42
  AND status = 'PAID';
~~~

Option names and formatting vary by database.

### 12.1. Details to inspect

- Scan type: sequential, index, index-only, bitmap.
- Join type: nested loop, hash, merge.
- Estimated rows vs. actual rows.
- Loops.
- Filters and rows removed.
- Sort method and memory/spill.
- Hash buckets/batches.
- Buffer hits/reads.
- Planning time and execution time.
- Parallel workers.
- Where predicates are evaluated.

### 12.2. Comparing estimated rows with actual rows

If estimated rows are 100 while actual rows are 500,000, the optimizer severely misestimated cardinality. This often explains a bad join or access path.

Locate the first node with major divergence, then inspect statistics, skew, correlations, parameter values, and predicate semantics.

### 12.3. EXPLAIN ANALYZE can execute statements

For SELECT, it runs the query. On some DBMSs, EXPLAIN ANALYZE on INSERT/UPDATE/DELETE also executes the DML. Wrap writes in rollback transactions or use safe environments when measuring; never run mutating statements on production just to view plans without understanding impact.

### 12.4. Plans shift with data and parameters

Cached plans may not fit all parameter values. Plans can also change after analyze, vacuum, upgrades, or data growth. Never snapshot one plan for one input and treat it as universal.

## 13. Example index design for an orders workload

Suppose a regular workload:

1. Find orders by customer and status.
2. Fetch the 20 latest orders for a customer.
3. Count orders by status within a date range.
4. Update order status.

Primary query:

~~~sql
SELECT order_id, total, created_at
FROM orders
WHERE customer_id = :customer_id
  AND status = 'PAID'
ORDER BY created_at DESC
LIMIT 20;
~~~

Candidate index:

~~~sql
CREATE INDEX idx_orders_customer_status_created
ON orders(customer_id, status, created_at DESC)
INCLUDE (order_id, total);
~~~

Analysis:

- customer_id and status are equality predicates.
- created_at serves range/ordering after both equality keys.
- order_id and total enable covering access where supported.
- The index adds write and storage overhead.
- If the query matches many rows or the table is tiny, the optimizer may still pick another scan.

Aggregation query:

~~~sql
SELECT status, COUNT(*)
FROM orders
WHERE created_at >= :from_time
  AND created_at < :to_time
GROUP BY status;
~~~

An index on created_at can assist range scans. However, if the date range covers most of the table, sequential scan plus hash aggregate can be cheaper.

Never choose indexes by column names alone. Measure against real distributions and frequencies.

## 14. From SQL to Java Stream and in-memory data structures

Java Stream expresses pipelines over data already in the JVM. Unlike a database, the Stream API has no query optimizer backed by statistics and an index catalog.

Example:

~~~java
List<Order> result = orders.stream()
    .filter(order -> order.customerId().equals(customerId))
    .filter(order -> order.status() == Status.PAID)
    .sorted(Comparator.comparing(Order::createdAt).reversed())
    .limit(20)
    .toList();
~~~

The pipeline describes filter, sort, and limit. If orders is a plain List, filtering traverses elements sequentially. sorted may buffer and sort data before returning results.

### 14.1. Choosing suitable data structures

If workloads look up frequently by customerId, build a map:

~~~java
Map<CustomerId, List<Order>> ordersByCustomer;
~~~

If ordered key lookups or range queries are needed, TreeMap/NavigableMap may fit better than HashMap.

| Structure | Typical lookup | Useful when |
|---|---|---|
| ArrayList | O(n) by value; O(1) by index | Sequential traversal, positional access |
| HashMap | O(1) average by key | Equality lookup |
| TreeMap | O(log n) by key | Ordered lookup, range |
| HashSet | O(1) average membership | Existence check |
| TreeSet | O(log n) membership | Ordered membership and ranges |
| Specialized index | Structure-dependent | Search, spatial, or domain-specific |

Complexities are average/typical models, not real-time guarantees. Hash collisions, memory locality, comparator costs, and dataset sizes all affect performance.

### 14.2. In-memory indexes have update costs

Maintaining a Map or TreeMap alongside a List accelerates reads yet must stay synchronized on inserts, updates, and deletes. With multiple mutation sources, auxiliary structures risk becoming stale or inconsistent.

### 14.3. Parallel Stream does not replace an index

Parallel streams split traversal across workers, yet do not shrink the elements scanned when a proper access path is missing. A parallel scan can still burn far more CPU and memory than an indexed lookup.

Pick the right data structure first, then evaluate whether parallelism helps remaining work.

## 15. Constraint solvers also pick physical structures and heuristics

In constraint solving, users declare variables, domains, and constraints. The solver chooses search strategies: variable ordering, value ordering, propagation, and search heuristics.

Choices such as:

- Picking variables with the smallest domain first.
- Prioritizing constraints with strong propagation.
- Using watched literals in SAT solvers.
- Maintaining bounds or domain indexes.
- Caching propagation results.

are solver execution decisions that preserve the solution set if semantics are implemented accurately.

However, heuristics heavily influence solve time and which solution surfaces first. When multiple solutions exist and the contract specifies no ordering or optimization criterion, never rely on whichever solution happens to emerge first.

Like database optimizers, solvers balance search overhead against heuristic quality based on model traits.

## 16. DSLs and desired state: separating specification from physical choice

A query DSL may let users write:

~~~text
from orders
where customerId == 42 and status == PAID
select orderId, total
order by createdAt desc
limit 20
~~~

The compiler lowers the DSL into a logical plan. The query engine picks indexes, join algorithms, sorts, or scans.

A desired-state DSL may declare:

~~~yaml
service:
  replicas: 3
  image: catalog-api:2.4.1
  resources:
    cpu: 500m
    memory: 512Mi
~~~

The controller chooses how to create or update resources to converge to the desired state. Users do not specify individual API calls or internal controller orderings.

Both separate intent from execution mechanics, though goals differ:

- Query engines optimize data-reading and computation paths.
- Desired-state controllers optimize and coordinate state convergence.
- Constraint solvers search for configurations satisfying constraints.
- Java Streams execute pipelines over in-memory sources.

Do not force database index concepts onto every DSL. A DSL may rely on catalogs, caches, precomputed lookups, or specialized structures depending on its engine.

## 17. Why do optimizers occasionally choose poor plans?

Optimizers rely on available metadata and cost models. Poor plans stem from:

- Stale statistics.
- Uncaptured skew or correlations.
- Parameter sensitivity.
- Wrong cardinality estimates.
- Cost constants misrepresenting actual storage.
- Insufficient memory grants.
- Concurrent workloads shifting cache or I/O behavior.
- Functions or expressions resistant to selectivity estimation.
- Query rewrites blocking pushdown opportunities.
- Differences across engine versions or optimizer settings.

When facing a slow query, do not rush to add indexes. Identify the costly operator, where row estimates fail, whether spills or random I/O occur, and whether indexing is truly the bottleneck.

## 18. Process for optimizing data access

1. **Define the workload.** List queries, frequencies, latency targets, read/write ratios, and data sizes.
2. **Verify semantics.** Check predicates, ordering, duplicates, NULLs, and pagination requirements.
3. **Measure baseline.** Capture execution plan, actual rows, buffers, latency, and throughput.
4. **Inspect statistics.** Check row counts, NDV, skew, correlations, and freshness.
5. **Determine access paths.** Sequential scan, index scan, index-only, bitmap, or partition pruning.
6. **Design indexes for the workload.** Pick key order, covering columns, and partial/expression indexes if warranted.
7. **Check joins/sorts/aggregates.** Weigh nested loop, hash, merge, sort, and hash/stream aggregates.
8. **Measure write cost.** Ensure new indexes keep write latency and storage within bounds.
9. **Test multiple parameters.** Include small/large tenants, common/rare values, and wide/narrow ranges.
10. **Verify post-change.** Compare plans and metrics against baseline on representative data.
11. **Monitor production.** Watch p50/p95/p99, rows examined, buffer reads, lock waits, spills, and index usage.
12. **Drop unneeded indexes safely.** Check constraints, rare queries, and seasonal cycles before dropping.

## 19. Benchmarking properly

A single measurement misleads due to caches, warm-up, concurrency, or unrepresentative data.

Best practices:

- Use datasets matching production scale and distribution.
- Repeat runs and report medians/percentiles.
- Separate cold-cache and warm-cache runs where relevant.
- Match target concurrency.
- Measure both throughput and tail latency.
- Record CPU, memory, I/O, and network.
- Benchmark write workloads when adding indexes.
- Use representative parameters, not just one convenient value.
- Check plans before and after statistics refreshes.
- Avoid benchmarking directly on production if it adds load or risk.

An index can cut latency for one query yet degrade overall throughput because every write must maintain extra indexes.

## 20. Common mistakes

### 20.1. Assuming the optimizer always uses an existing index

Index scans can be costlier than sequential scans when many rows match or rows scatter across many pages.

### 20.2. Indexing every column

Indexes consume storage and slow INSERT/UPDATE/DELETE. Choose indexes based on workloads and constraints.

### 20.3. Ignoring composite index column order

Indexes have concrete key orders. Queries filtering only trailing columns may fail to leverage the prefix as expected.

### 20.4. Using EXPLAIN without checking actual rows

Estimates can be wildly wrong. Compare estimated vs. actual rows, loops, buffers, and spills.

### 20.5. Relying on implicit ordering

Index scans or parallel scans do not replace ORDER BY. LIMIT without ORDER BY leaves returned rows undefined.

### 20.6. Benchmarking only a single parameter

Skew and parameter sensitivity can make one query produce multiple plans and wildly different latencies.

### 20.7. Adding indexes without measuring write cost

Write-heavy workloads can degrade substantially under excessive indexes.

### 20.8. Confusing logical and physical optimization

Shortening SQL syntax does not guarantee a better physical plan. Inspect plans and measure actual runs.

## 21. Index and physical plan review checklist

- [ ] Query semantics are accurate for filters, NULLs, duplicates, and ordering.
- [ ] Baseline execution plan and real metrics exist.
- [ ] Statistics reflect current data.
- [ ] Estimated rows align reasonably with actual rows at key operators.
- [ ] Access paths match selectivity and page-read costs.
- [ ] Composite indexes align key order with predicates/ordering.
- [ ] Covering columns genuinely serve high-value workloads.
- [ ] Indexes are non-redundant and avoid excessive write amplification.
- [ ] Join algorithms fit cardinalities and indexes.
- [ ] Sorts, hash aggregates, and spills are checked.
- [ ] LIMIT pairs with deterministic ORDER BY when order is required.
- [ ] Pagination fits dataset scale and access patterns.
- [ ] Queries are tested with both common and rare parameters.
- [ ] Write latency, storage, and maintenance costs are measured.
- [ ] Plans and latencies are monitored post-deployment.

## 22. Key principles to remember

An index is an auxiliary structure for locating data along specific access patterns. It does not automatically speed up every query and always imposes storage, update, and maintenance costs. Optimizers combine statistics and cost models to choose sequential scans, index accesses, join algorithms, sorts, or aggregate strategies suited to data and workloads.

**Execution optimization begins with understanding workloads and execution plans.** Design indexes around real predicates, ordering, and projections; inspect selectivity, cardinality, and statistics; compare estimated vs. actual rows; and measure both read and write costs. Keep query semantics as the ground truth before judging whether a physical plan is genuinely better.
