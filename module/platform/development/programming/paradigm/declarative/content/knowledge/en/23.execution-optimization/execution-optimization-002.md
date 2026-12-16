# Pushing Filter Conditions Early and Correctness Conditions

## 1. The idea behind pushing filter conditions early

A query typically reads data, combines sources, filters records, computes values, and produces results. If the engine filters only after reading and passing all data through multiple layers, it can waste memory, CPU, and bandwidth unnecessarily.

Predicate pushdown is a technique that moves filter conditions closer to the data source, usually lower down across operators in a query plan or down to the database/connector. The goal is to discard unnecessary records as early as possible so later stages process less data.

For example, instead of loading all orders into the application and filtering there:

~~~text
Database: Scan 10,000,000 orders
       |
       v
Transfer 10,000,000 rows
       |
       v
Application: Filter status = PAID
       |
       v
Return 80,000 rows
~~~

the engine can push the condition down to the database:

~~~text
Database: Scan / Index Scan
       |
       v
Filter status = PAID
       |
       v
Transfer 80,000 rows
       |
       v
Application: Continue processing
~~~

If the condition is executed accurately in the database, the number of rows sent over the network can drop dramatically. However, moving a predicate is valid only when the result and observable behavior remain equivalent.

## 2. What is a predicate?

A predicate is an expression that evaluates a condition on a value or a record. In relational queries, a predicate typically determines whether a row is retained.

Example:

~~~sql
WHERE status = 'PAID'
  AND total >= 100
  AND created_at >= DATE '2026-01-01'
~~~

Each condition is a predicate:

- status = PAID.
- total >= 100.
- created_at >= start date.

A predicate may reference one data source or multiple sources. For example, order.customer_id = customer.id references both sides of a join.

When analyzing pushdown, you must know which columns, data types, functions, and semantics the predicate depends on.

## 3. Filters in relational algebra

In relational algebra, selection is commonly denoted by sigma:

\[
\sigma_p(R)
\]

This means keeping the tuples of relation R that satisfy predicate p.

If R has one million rows and only 2% satisfy p, the selection result has roughly 20,000 rows. Subsequent joins, aggregates, or sorts can operate on that smaller set.

A fundamental rule:

\[
\sigma_p(R \Join S)
\]

can be rewritten as:

\[
\sigma_p(R) \Join S
\]

if predicate p references only attributes of R and the transformation preserves the semantics of the join in question.

This is the basis of filter pushdown. The crucial condition lies in the word *if*: not every predicate can move across every operator.

## 4. Pushing filters through scans

For a relation or table scan, a filter can usually be attached directly to the read step:

~~~text
Filter(status = PAID)
       |
       v
Scan(orders)
~~~

Instead of materializing every row and filtering in a separate node, the backend can:

- Use an index to locate matching rows.
- Read fewer partitions.
- Skip pages or row groups that cannot satisfy the condition.
- Ask storage to decode only required columns.
- Return fewer rows over the network.

This is the most straightforward form of pushdown, though actual effectiveness depends on indexes, statistics, data layout, and backend execution.

## 5. Splitting predicates by data source

Suppose a query joins Order and Customer:

~~~sql
SELECT o.id, c.name
FROM orders AS o
JOIN customers AS c ON c.id = o.customer_id
WHERE o.status = 'PAID'
  AND c.country = 'VN'
  AND o.total >= c.minimum_order_total;
~~~

The predicates can be split into:

- Order-only predicate: o.status = PAID.
- Customer-only predicate: c.country = VN.
- Two-sided predicate: o.total >= c.minimum_order_total.

With an inner join, the first two predicates can be pushed down to their respective relations:

~~~text
Join
  / \
 /   \
R     S

becomes:

Join
  / \
 /   \
Filter(R)  Filter(S)
~~~

The predicate referencing both sides must still be evaluated at the join or at a layer after both sides are available.

Splitting conjuncts must preserve the semantics of AND, NULL, and potentially failing expressions. Do not split arbitrarily if expressions are impure or evaluation order is part of the contract.

## 6. Conditions for pushing filters through inner joins

For an inner join R ⋈ S on condition theta, if p references only columns of R, then:

\[
\sigma_p(R \Join_\theta S)
\equiv
(\sigma_p(R)) \Join_\theta S
\]

Similarly, if q references only columns of S:

\[
\sigma_q(R \Join_\theta S)
\equiv
R \Join_\theta (\sigma_q(S))
\]

When a predicate can be split into pR, pS, and pRS:

\[
\sigma_{p_R \land p_S \land p_{RS}}(R \Join_\theta S)
\]

it can be implemented as:

\[
(\sigma_{p_R}(R)) \Join_{\theta \land p_{RS}} (\sigma_{p_S}(S))
\]

provided the expressions preserve results and data types.

The benefit is reducing row counts before the join. If one side shrinks from one million to a few thousand rows, the join can use significantly less memory and CPU.

## 7. Why outer joins require caution

An outer join produces rows with NULL values for the side where no matching record is found. Because of this, moving predicates can alter meaning.

Example:

~~~sql
SELECT o.id, p.status
FROM orders AS o
LEFT JOIN payments AS p ON p.order_id = o.id
WHERE p.status = 'PAID';
~~~

WHERE p.status = PAID removes rows where p.status is NULL. Thus the result keeps only orders with a paid payment; in effect, the WHERE clause negates LEFT JOIN's preservation of unmatched rows.

If you merely push the predicate down to payments and remove WHERE:

~~~sql
SELECT o.id, p.status
FROM orders AS o
LEFT JOIN (
    SELECT *
    FROM payments
    WHERE status = 'PAID'
) AS p ON p.order_id = o.id;
~~~

the result will retain orders without a PAID payment with p.status as NULL. That is a different result set.

Therefore, you cannot simply look at a predicate referencing table p, move it into the right input, and delete the WHERE condition.

## 8. Predicates in ON vs. WHERE for outer joins

Condition placement matters:

~~~sql
-- Condition restricts which payments match,
-- while still keeping every order.
SELECT o.id, p.id
FROM orders AS o
LEFT JOIN payments AS p
  ON p.order_id = o.id
 AND p.status = 'PAID';
~~~

Compared to:

~~~sql
-- Condition filters results after the LEFT JOIN.
SELECT o.id, p.id
FROM orders AS o
LEFT JOIN payments AS p
  ON p.order_id = o.id
WHERE p.status = 'PAID';
~~~

The two queries are not equivalent. The first keeps orders without a PAID payment; the second removes them.

Predicates on the preserved side, such as o.created_at >= cutoff, can usually be pushed down to the orders input of a LEFT JOIN while preserving meaning. Predicates on the null-supplying side must be analyzed for ON/WHERE placement and null-rejection before rewriting.

The optimizer must understand join type and side roles, not just column names.

## 9. Null-rejecting predicates

A predicate is null-rejecting with respect to a side if, when the columns of that side are replaced with NULL, the predicate cannot evaluate to TRUE.

Example:

~~~sql
p.status = 'PAID'
~~~

when p.status is NULL evaluates to UNKNOWN, not TRUE. In WHERE, only TRUE is kept, so null-extended rows are eliminated.

An optimizer can use this property to convert an outer join into an inner join in certain cases. However, the rewrite must examine the full expression, including OR, IS NULL, COALESCE, and related functions.

Example:

~~~sql
WHERE p.status = 'PAID' OR p.id IS NULL
~~~

can retain rows without payments. The same transformation as for the standalone predicate p.status = PAID cannot be applied.

## 10. Pushing filters through UNION

For two relations with the same schema, selection distributes over UNION:

\[
\sigma_p(R \cup S)
\equiv
\sigma_p(R) \cup \sigma_p(S)
\]

Example:

~~~sql
SELECT id, created_at FROM current_orders
UNION ALL
SELECT id, created_at FROM archived_orders;
~~~

If an outer query filters on created_at >= cutoff, the backend can push the same condition into both branches:

~~~sql
SELECT id, created_at
FROM current_orders
WHERE created_at >= ?
UNION ALL
SELECT id, created_at
FROM archived_orders
WHERE created_at >= ?;
~~~

The transformation must preserve column types, timezones, and semantics across both branches. With UNION (which removes duplicates), pushing selection can still be valid if the predicate operates on the same output schema and is pure, though UNION vs. UNION ALL differ in cost and duplicate elimination.

## 11. Pushing filters through aggregation

Aggregation produces a new row from a group of rows. Predicates referencing grouping columns can often be pushed down before aggregation; predicates referencing aggregate results usually cannot.

Example:

~~~sql
SELECT customer_id, SUM(total) AS amount
FROM orders
GROUP BY customer_id
HAVING SUM(total) >= 1000;
~~~

The condition SUM(total) >= 1000 depends on the group result. It cannot be converted into a per-order filter while preserving meaning.

Conversely, if examining only customers in one country and country is available before grouping:

~~~sql
SELECT customer_id, SUM(total)
FROM orders
WHERE country = 'VN'
GROUP BY customer_id;
~~~

the predicate country = VN executes before aggregation.

## 12. Predicates on grouping keys vs. predicates on aggregates

Consider:

~~~sql
SELECT country, COUNT(*) AS order_count
FROM orders
GROUP BY country
HAVING country = 'VN'
   AND COUNT(*) >= 100;
~~~

The condition country = VN depends on the grouping key, so it can be moved into WHERE before GROUP BY when schema and semantics match.

The condition COUNT(*) >= 100 must remain after aggregation because it evaluates the group's row count.

An optimizer can split HAVING into a pushable part and a remaining part. It must verify that every moved expression uses only grouping keys and has equivalent semantics.

## 13. Filters across DISTINCT

For a predicate referencing only retained columns with stable semantics:

\[
\sigma_p(\delta(R))
\equiv
\delta(\sigma_p(R))
\]

where delta is duplicate elimination.

Example:

~~~sql
SELECT DISTINCT country
FROM customers
WHERE country = 'VN';
~~~

filtering country before deduplication reduces the data that must be processed.

You cannot push down a predicate referencing a column dropped from the projection without an equivalent representation. One must also check projection expressions, NULL handling, and the collation used to determine duplicates.

## 14. Filters across LIMIT and TOP

This is an easy boundary to get wrong. Filtering before LIMIT is not equivalent to filtering after LIMIT in general.

Example:

~~~sql
SELECT *
FROM (
    SELECT *
    FROM orders
    ORDER BY created_at DESC
    LIMIT 10
) AS latest
WHERE status = 'PAID';
~~~

Meaning: take the 10 latest orders, then keep only those that are paid.

If the filter is pushed inside:

~~~sql
SELECT *
FROM orders
WHERE status = 'PAID'
ORDER BY created_at DESC
LIMIT 10;
~~~

New meaning: take the 10 latest paid orders. Both row counts and result sets can differ.

Moving across LIMIT is allowed only when the compiler proves special conditions making the two orders equivalent. General filter pushdown rules must not be applied across TOP, LIMIT, or FETCH.

## 15. Filters and ORDER BY

Without LIMIT or an order-sensitive operator, a pure filter can usually move across a sort without changing the row set:

\[
\sigma_p(sort_k(R))
\equiv
sort_k(\sigma_p(R))
\]

The relative order of remaining rows can be preserved if the sort has stable semantics. However, if the sort uses volatile expressions or nondeterministic tie-breaking, it requires separate analysis.

When ORDER BY is combined with LIMIT, pushing a filter across this boundary is generally unsafe, as shown above.

## 16. Filters across window functions

Window functions compute values over a set of rows in a partition or frame. Filtering rows before window evaluation can alter the results for remaining rows.

Example:

~~~sql
SELECT *
FROM (
    SELECT
        order_id,
        customer_id,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY created_at
        ) AS position
    FROM orders
) AS ranked
WHERE position <= 3;
~~~

The condition position <= 3 must be applied after ROW_NUMBER is computed. Filtering source rows before the window changes the rankings.

A predicate that filters entire partitions on a partition key attribute can sometimes be pushed below the window if guaranteed not to alter remaining partitions. Exact validity depends on the window definition and required output.

## 17. Filters across correlated subqueries

A correlated subquery references a row from the outer query:

~~~sql
SELECT c.id
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.id
      AND o.status = 'PAID'
);
~~~

The predicate o.status = PAID can be pushed down to the orders scan. However, o.customer_id = c.id depends on the outer row and forms the correlation link.

The optimizer may decorrelate the subquery into a semi-join or equivalent plan. The rewrite must preserve EXISTS, NULL, and duplicate semantics.

Do not turn a correlated expression into an independent filter while it still requires values from the outer row.

## 18. Filters across projections

If a projection merely renames or passes through required columns, a filter can be rewritten across the projection by substituting output aliases with source expressions.

Example:

~~~sql
SELECT id, total AS amount
FROM orders
WHERE amount >= 100;
~~~

The query above is not portable because many SQL dialects forbid SELECT aliases in the same query block's WHERE clause. A DSL may allow scoped aliases, but the compiler must lower them to the underlying expression or wrap a subquery.

If the projection computes an expression:

~~~sql
SELECT id, total * tax_rate AS gross
FROM orders;
~~~

the predicate gross >= 100 can push through the projection only by replacing gross with total * tax_rate, provided arithmetic, numeric types, rounding, and null semantics remain intact.

## 19. Expressions that can fail during evaluation

Not every expression is safe to relocate. Example:

~~~sql
WHERE is_numeric(raw_value)
  AND CAST(raw_value AS INTEGER) > 10
~~~

An author might expect is_numeric to execute before CAST. However, SQL optimizers do not guarantee conjunct evaluation in textual order. CAST may still be evaluated on invalid values depending on the database and plan.

Moving CAST closer to the scan or reordering filters can surface errors on rows that previously would not have been evaluated.

A better approach is to use safe conversion functions supported by the dialect, store validated data, or model parsing as an Option/Result operation in the IR.

Do not rely on AND ordering to protect an expression that can throw an error.

## 20. Volatile and non-deterministic functions

Functions such as random(), current_timestamp, or functions reading external state may be impure.

Relocating or re-evaluating them can change results:

- random() can return a different value per call.
- current_timestamp may be defined per statement, transaction, or invocation depending on the engine.
- External functions can read changing state.
- Functions with side effects can write logs or call services.

The optimizer should reorder or duplicate expressions only when function semantics allow. A safe approach is tagging functions with metadata such as immutable, stable, or volatile according to the engine's model.

If a timestamp needs to stay consistent throughout a query, pass it as a parameter or statement context instead of letting each node read the clock independently.

## 21. SQL three-valued logic and pushdown conditions

SQL predicates can yield TRUE, FALSE, or UNKNOWN. WHERE keeps only rows where the condition is TRUE.

Example:

~~~sql
NULL = 5       -- UNKNOWN
NULL <> 5      -- UNKNOWN
NULL IS NULL   -- TRUE
~~~

A valid rewrite must preserve UNKNOWN handling. Two-valued Boolean transformations do not always hold in the presence of NULL.

For example, the law of excluded middle in two-valued Boolean logic:

~~~text
p OR NOT p
~~~

is always TRUE in two-valued logic. However, if p is UNKNOWN in SQL, the expression remains UNKNOWN, not TRUE. Thus the optimizer cannot apply all two-valued Boolean laws while ignoring NULL.

Conversely, two expressions:

~~~sql
NOT (x = 5)
~~~

and:

~~~sql
x <> 5
~~~

produce the same result under standard SQL comparison, including when x is NULL (both return UNKNOWN). This shows why the truth table of each rewrite must be checked rather than relying on syntactic appearance.

The IR should represent nullability and semantics explicitly. Backends must not assume every predicate is strictly true or false.

## 22. Type coercion and implicit conversions

Two backends may coerce types differently:

- String to number.
- Integer to decimal.
- Timestamp to date.
- Text to enum.
- Numerics with different precision.

For instance, a text column storing numbers might be compared with a numeric literal. A database may implicitly cast according to its dialect. When pushed down to another connector, that cast may not exist or may follow different error rules.

The compiler must:

- Resolve types on both sides.
- Insert explicit casts into the IR where semantics are defined.
- Check overflow and precision.
- Push down casts only if the backend has an equivalent operation.
- Keep a residual filter if exact translation is impossible.

Do not let each backend infer coercions according to differing defaults.

## 23. Collation, case sensitivity, and Unicode

String comparisons may depend on collation:

- Case-sensitive or case-insensitive?
- Accent-sensitive or accent-insensitive?
- Which Unicode normalization form is used?
- Which locale defines sort order?
- Are two strings considered equivalent under linguistic rules?

Java String.equals and a case-insensitive database collation can yield different results.

If a DSL has the predicate:

~~~text
customer.name == "Nguyen Van A"
~~~

the comparison semantics must be specified. If the SQL backend uses a different collation from the Java backend, equivalence cannot be asserted.

Push down string predicates only when source/backend collation and normalization are compatible, or when the compiler can emit an explicitly equivalent comparison.

## 24. Timezone and timestamp semantics

The condition:

~~~text
createdAt >= startOfDay
~~~

depends on timestamp types and timezones:

- Instant represents a point on the timeline.
- LocalDateTime has no timezone.
- Timestamp without time zone and timestamp with time zone have different semantics across databases.
- startOfDay must specify a timezone.

When pushing predicates down to a database, the compiler must bind the exact instant or convert according to the declared timezone. Do not use the database machine's default timezone in place of business context.

If two backends use different timestamp precisions, comparisons at microsecond/nanosecond boundaries can differ. This case requires dedicated tests.

## 25. Decimal precision and rounding

A predicate on money or decimal numbers can behave differently if backends round differently:

~~~text
order.total >= 10.005
~~~

Java BigDecimal, SQL DECIMAL, and connectors may use different precisions/scales. If a backend casts to DECIMAL(10,2), values may be rounded or rejected.

The compiler must know:

- Field precision and scale.
- Literal type.
- Cast rules.
- Rounding mode.
- Overflow behavior.

Do not push down financial calculations without proving identical precision semantics.

## 26. Predicate pushdown to connectors or external data sources

In federated multi-source systems, a query engine can send part of a condition to a connector:

~~~text
Query engine
    |
    v
Logical plan
    |
    v
Connector capability check
    |
    +---- Supported predicates ----> Remote source
    |
    +---- Unsupported predicates --> Local residual filter
~~~

For instance, a query engine reading from object storage, REST APIs, search services, or external databases. A connector may support some comparisons and lack other functions.

The compiler must know whether the connector supports:

- Comparison operators.
- AND/OR/NOT.
- IN and BETWEEN.
- Null checks.
- String functions.
- Date/time operations.
- Casts and decimal arithmetic.
- Collation or timezone handling.
- Projection and aggregation.

Capabilities must be declared per connector and source version. Never assume all sources share identical semantics.

## 27. Residual filters: remaining conditions in the engine

If only part of a predicate is pushed down, the unsupported portion must still execute in the engine layer:

~~~text
Original predicate:
  status = PAID
  AND customRiskScore(customer) >= 80

Remote source supports:
  status = PAID

Plan:
  Remote Scan with status = PAID
       |
       v
  Local residual filter:
       customRiskScore(customer) >= 80
~~~

A residual filter is the remaining condition left after pushdown. It ensures predicates not executed at the source are still evaluated.

Never drop the residual portion just because the connector accepted part of the query. If the compiler cannot translate a conjunct, it must keep that conjunct in the local plan or reject the query if no valid execution path exists.

## 28. Partial pushdown and result completeness

A safe pushdown must guarantee:

1. Every row discarded by the remote source definitely cannot satisfy the original predicate.
2. Every row that could satisfy the original predicate is still returned for the residual filter to inspect.
3. Data types and comparison semantics do not drop valid rows.
4. No remote limits such as top-N or page-size truncate candidate rows.
5. Pagination and continuation tokens still preserve the full result set.

If a remote source filters too aggressively and returns a strict subset of rows matching the original predicate, valid dropped rows cannot be recovered by the local residual filter.

If the remote filter acts as a broader prefilter—returning a superset containing every potentially matching row plus possibly extra non-matching rows—the local residual filter can discard the extras. This is a conservative strategy when a source does not support the exact full semantics.

## 29. Partition pruning vs. predicate pushdown

Partition pruning eliminates entire partitions that cannot contain matching rows. Predicate pushdown applies conditions closer to where data is read.

Example of a date-partitioned table:

~~~text
orders/
  year=2025/month=12/
  year=2026/month=01/
  year=2026/month=02/
  year=2026/month=03/
~~~

Query:

~~~sql
WHERE created_at >= DATE '2026-02-01'
  AND created_at < DATE '2026-03-01'
~~~

may let the engine read only the February partition if partition metadata and predicate are compatible.

Within selected partitions, the engine may still have to read and filter rows. Partition pruning narrows the scan scope; row-level predicate pushdown reduces data within that scope.

## 30. Indexes, zone maps, and row-group pruning

Storage engines can skip data using metadata:

- B-tree or hash indexes locate matching row positions.
- Zone maps store block min/max values.
- Column statistics identify blocks incapable of matching a predicate.
- Columnar row groups keep per-column metadata.
- Bloom filters exclude blocks guaranteed not to contain a searched value.

For example, a row group has total values between 10 and 50. The predicate total >= 100 allows skipping that group.

These techniques differ in precision:

- Indexes locate candidate rows.
- Min/max metadata skips definitely non-matching blocks.
- Bloom filters generally have no false negatives but can have false positives.

Pushdown merely gives storage the opportunity to use these mechanisms; it does not guarantee every predicate will leverage an index.

## 31. Sargability and predicate shape

A predicate can be correct yet fail to use an index if a column is wrapped in a function:

~~~sql
WHERE DATE(created_at) = DATE '2026-02-01'
~~~

Depending on the database, this expression may not use an index on created_at.

A potentially more sargable form:

~~~sql
WHERE created_at >= TIMESTAMP '2026-02-01 00:00:00'
  AND created_at <  TIMESTAMP '2026-02-02 00:00:00'
~~~

The range condition preserves semantics if timezone and precision are properly defined. Do not rewrite automatically if DATE(created_at) has different semantics due to timezone.

Other cases:

- LIKE '%suffix' typically struggles to use a B-tree index.
- Casting an indexed column can inhibit index usage.
- OR across multiple columns may require a bitmap/index strategy.
- Range predicates often suit indexes better than function calls.

Sargability relates to a backend's ability to use an access path, not whether a rewrite is unconditionally valid.

## 32. Selectivity and evaluation cost

Selectivity is the fraction of rows expected to remain after a predicate:

\[
selectivity(p) =
\frac{estimatedRowsAfterFilter}{estimatedRowsBeforeFilter}
\]

A predicate with selectivity 0.01 keeps about 1% of rows. A predicate with selectivity 0.9 keeps about 90%.

However, a low-selectivity filter should not always run first. Consider:

- Predicate evaluation cost.
- Availability of indexes or partition pruning.
- How much data must be decoded.
- Whether it can run cheaply at the source.
- Whether it reduces network transfer.
- Whether the predicate can run safely before the current operator.

A very expensive predicate such as calling a model or external service should generally not run over millions of rows if a cheaper filter can reduce candidates first.

## 33. Cost-based optimizers and statistics

An optimizer can estimate costs across multiple plans:

~~~text
Plan A:
  Scan all rows
  Filter locally
  Transfer large result

Plan B:
  Index/partition scan
  Filter at source
  Transfer small result
~~~

Estimates depend on:

- Row counts.
- Histograms and data distribution.
- Distinct value counts.
- Null fractions.
- Correlations between columns.
- Index and partition metadata.
- Network cost.
- CPU/memory cost.
- Source latency and connector throughput.

Stale or missing statistics can mislead the optimizer. Update statistics and compare estimated rows with actual rows when analyzing plans.

## 34. Evaluation order of multiple predicates

For pure, independent predicates with no observable errors, the optimizer can choose evaluation order based on cost and selectivity.

Example:

~~~text
P1: status == PAID
P2: expensiveRiskScore(customer) >= 80
P3: createdAt >= cutoff
~~~

If P1 and P3 are cheap, they can shrink candidates before invoking P2.

However, do not write logic relying on P1 always running before P2 simply because P1 appears first in source text. SQL optimizers may reorder expressions according to semantics.

If P2 has side effects or can throw on certain inputs, design a safe function or move that logic out of the predicate. Do not use AND ordering to ensure a function runs only after a guard condition.

## 35. Predicates with side effects do not fit optimizers

A predicate should be modeled as a pure computation:

~~~java
boolean isEligible(Order order)
~~~

if the optimizer is permitted to:

- Reorder.
- Duplicate.
- Pushdown.
- Cache results.
- Evaluate in parallel.

A predicate that sends emails, writes audit logs, or calls a payment gateway is no longer a pure condition. Pushing it across a join or re-evaluating it can trigger side effects multiple times or skip them.

Separate decision from action. Predicates identify matching rows or objects; a separate workflow layer executes commands.

## 36. Preserving security predicates

A multi-tenant query may always require a condition:

~~~sql
tenant_id = :currentTenant
~~~

This is a security condition, not merely an optimization filter. The optimizer can push it down to reduce data, but must never drop it or let a user-supplied condition override it.

Principles:

- Security predicates are attached at a trusted layer.
- User predicates are combined only via AND according to contract.
- Users must not override tenant scope.
- Every backend must enforce the same access-control semantics.
- Residual filters must not expose rows before permissions apply.
- Explains and logs must not leak tenant data or secrets.

If the database uses row-level security, ensure the policy runs under the right session/role and the connector preserves identity context.

Pushdown must never become a vulnerability by routing a query to a backend lacking the same security boundary.

## 37. Pushdown in distributed systems

In a distributed query engine, data can live across multiple nodes or sources:

~~~text
Coordinator
    |
    +----> Worker A / Source A
    |
    +----> Worker B / Source B
    |
    +----> Worker C / Source C
              |
              v
       Partial results
              |
              v
        Coordinator
~~~

Pushdown can shrink data sent from sources to the coordinator. However, consider:

- Do workers share the same schema/version?
- Is the snapshot consistent?
- Do predicates have identical semantics across all sources?
- Does pagination miss rows when data changes?
- Could one source return stale results?
- Does retrying a partition introduce duplicates?

When sources do not share a common transactional snapshot, results may be best-effort or eventual-consistent. The query contract must state this clearly.

## 38. Pushdown via REST or search APIs

A REST API may support query parameters:

~~~http
GET /orders?status=PAID&createdAfter=2026-02-01
~~~

A connector can push these conditions to the server. However, an API may:

- Support only certain filters.
- Enforce a page-size limit.
- Use different timezone semantics.
- Not guarantee stable ordering during pagination.
- Apply its own default filters or permissions.
- Return eventual-consistent data.

The connector must distinguish filters accepted by the remote from filters still requiring local evaluation. If an API silently ignores a query parameter, the compiler must not treat that predicate as successfully pushed down.

Verify capabilities via contracts or trustworthy response metadata, rather than inferring success from an HTTP 200 status.

## 39. Pushdown and pagination

When a source paginates, each page may return a continuation token. If filtering occurs remotely, the token must advance over the filtered result set.

If the local engine filters after receiving a page, a single page may not contain enough valid rows. The connector must keep fetching pages until enough results are gathered or data is exhausted.

Do not confuse page size with query LIMIT. Page size is merely a transport batch size; LIMIT is a semantic bound on the result.

If the sort key is unstable or data changes across pages, rows may be missed or duplicated. Use stable ordering, cursors, or snapshot tokens if the source supports them.

## 40. Connector negotiation and residual plans

A pushdown protocol should answer:

- Which predicates are accepted?
- Which predicates are translated accurately?
- Which predicates are rejected?
- Which collation/timezone/types does the remote source use?
- Which projections are pushed down?
- Which aggregations or limits are supported?
- Can it be verified that the query applied the filter?

Negotiation outcome might look like:

~~~text
Requested:
  status = PAID
  total >= 100 USD
  customRiskScore(customer) >= 80

Accepted remotely:
  status = PAID
  total >= 100 USD

Residual locally:
  customRiskScore(customer) >= 80
~~~

The plan must record what runs where. If the remote rejects a mandatory condition for which no local fallback exists, the query must fail instead of returning incomplete results.

## 41. When pushdown is not beneficial

Pushdown does not always make a query faster:

- The remote predicate is too CPU-intensive.
- The source lacks indexes and must scan everything anyway.
- The remote source is throughput-limited.
- Sending many small requests adds overhead.
- The predicate prevents using a cache or materialized view.
- The connector translates the query into multiple sequential calls.
- Network latency exceeds the cost of local filtering on a small dataset.

The optimizer should estimate total cost:

\[
Cost =
SourceScan + RemoteFilter + Transfer + LocalFilter + Downstream
\]

Do not compare only discarded row counts. Measure wall time, CPU, network, request counts, and tail latency.

## 42. Materialized views and precomputed filters

If the same predicate or subset of data is queried frequently, a materialized view or index can be more effective than re-evaluating it every time.

Example:

~~~sql
CREATE MATERIALIZED VIEW paid_orders AS
SELECT id, customer_id, total, created_at
FROM orders
WHERE status = 'PAID';
~~~

Queries can read from the materialized view. However, freshness and refresh policies must be managed. A stale view can return wrong results relative to current table data.

A materialized view is a storage/precomputation strategy; predicate pushdown is a plan optimization. They can work together, but they are not the same technique.

## 43. Inspecting query plans

To confirm whether predicates were actually pushed down, inspect the plan:

~~~text
RemoteScan(orders)
  pushedFilters:
    status = PAID
    total >= 100 USD
  outputColumns:
    id, customer_id, total

RemoteScan(customers)
  outputColumns:
    id, risk_factors

Join:
  orders.customer_id = customers.id

LocalFilter:
  customRiskScore(customer) >= 80

Project:
  id, total
~~~

A good plan should show:

- Pushed filters.
- Residual filters.
- Executing source/connector.
- Estimated rows and actual rows.
- Columns read.
- Partitions selected/pruned.
- Indexes or access paths.
- Network bytes.
- Per-stage timing.

If explain shows only a generic Filter node, inspect the query sent by the connector or the database's own explain output.

## 44. EXPLAIN and EXPLAIN ANALYZE

EXPLAIN usually shows the plan the database expects to use. EXPLAIN ANALYZE typically executes the query and adds actual runtime statistics; exact syntax and behavior depend on the database.

Conceptual example:

~~~sql
EXPLAIN
SELECT id
FROM orders
WHERE status = 'PAID';
~~~

When actual rows are needed:

~~~sql
EXPLAIN ANALYZE
SELECT id
FROM orders
WHERE status = 'PAID';
~~~

EXPLAIN ANALYZE can actually execute the query and place load on the system. Use it only in appropriate environments and datasets; for queries with side effects or impure functions, evaluate impact beforehand.

Compare estimated rows with actual rows to detect stale statistics or poor cardinality estimation.

## 45. Testing correctness of predicate pushdown

One verification approach is comparing results between:

1. The original query running with the filter at the outer layer.
2. The rewritten query with the pushed-down filter.

On the same data snapshot, results must be equivalent per contract.

Tests should cover:

- Matching and non-matching rows.
- NULL in all relevant columns.
- Boundary values.
- Duplicate rows.
- Unmatched outer joins.
- Empty relations.
- Decimal precision.
- Timezone and timestamp boundaries.
- Collation/case sensitivity.
- Predicates with casts or functions.
- Pagination and limits.

Do not compare only row counts. Compare result sets, duplicate semantics, nulls, and ordering when ordering is part of the contract.

## 46. Differential testing between local and remote execution

If a connector can run predicates locally and remotely, build shared test datasets and compare:

~~~text
Test data snapshot
       |
       +--------------------+
       |                    |
       v                    v
Local evaluator        Remote pushdown
       |                    |
       v                    v
Local result           Remote result
       |                    |
       +---------+----------+
                 |
                 v
          Compare semantics
~~~

Cases to include:

- Different string collations.
- NULL and missing fields.
- Cast failures.
- Decimal overflow.
- Unit conversions.
- Date/time timezones.
- Partially supported functions.
- OR combining supported and unsupported predicates.
- Page boundaries and source mutations.

If the remote result is an intentional superset, the local residual filter must produce a final result equivalent to the original query. If the remote result is a subset due to overly strict filtering, the residual filter cannot fix it.

## 47. Testing equivalence with randomized data

Property-based testing can generate small relations with:

- Many duplicate values.
- NULLs.
- Skewed distributions.
- Unicode strings.
- Timestamps near boundaries.
- Decimals with varying scales.

Then run both the original query and the rewritten query and compare results.

For outer joins, aggregations, and limits, generators should include matched/unmatched cases, empty groups, multiple rows per key, and tie orderings.

Such tests often expose rewrite bugs that simple example datasets miss.

## 48. Measuring performance in a controlled manner

Pushdown benchmarks should measure:

- Rows scanned at the source.
- Rows returned from the source.
- Rows discarded by the residual filter.
- Bytes transferred over the network.
- CPU at the source and coordinator.
- Request/page counts.
- Database execution time.
- Application processing time.
- Peak memory.
- P50/P95/P99 latency.

Compare on the same data snapshot, cache state, and equivalent workload. Test both warm-cache and cold-cache if both represent key operating states.

A single faster run is inconclusive. Repeat measurements and check variance, especially with distributed queries or external sources.

## 49. End-to-end example: filtering orders before joining

Requirement: fetch paid orders from the last 30 days along with customer names.

Query:

~~~sql
SELECT o.id, o.total, c.name
FROM orders AS o
JOIN customers AS c
  ON c.id = o.customer_id
WHERE o.status = 'PAID'
  AND o.created_at >= ?
  AND c.country = 'VN';
~~~

Initial logical plan:

~~~text
Project(o.id, o.total, c.name)
       |
Filter(o.status = PAID
       AND o.created_at >= cutoff
       AND c.country = VN)
       |
Join(o.customer_id = c.id)
      / \
Orders Customers
~~~

Plan after pushdown:

~~~text
Project(o.id, o.total, c.name)
       |
Join(o.customer_id = c.id)
      / \
     /   \
Filter   Filter
Orders   Customers
status   country
= PAID   = VN
and
created_at >= cutoff
~~~

Conditions on orders and customers are applied before the inner join. The join still uses customer_id/id keys. If all comparisons preserve semantics and predicates are pure, both plans yield the same result.

## 50. Conditions for a valid rewrite

Before pushing down, the compiler or optimizer should verify:

1. The predicate references only columns available at the new location.
2. The predicate can be represented accurately on the target backend.
3. Data types, casts, and units do not alter semantics.
4. NULL/UNKNOWN are handled identically.
5. Collation, timezone, and precision are compatible.
6. Operators produce no side effects and do not rely on evaluation order.
7. Moving across join/aggregate/window/limit obeys valid rewrite rules.
8. Outer joins preserve null-extension and preserved rows properly.
9. The connector does not mistakenly drop rows before residual filtering.
10. Pagination and snapshots do not drop or duplicate data.
11. Security predicates remain enforced at a trusted boundary.
12. The plan can explain both pushed-down and residual portions.

If required conditions cannot be proven, keep the predicate in its original position or reject pushdown. Never prioritize performance over correctness.

## 51. Common anti-patterns

| Anti-pattern | Risk | Remedy |
| --- | --- | --- |
| Pushing every WHERE into scan | Changes semantics across LIMIT/outer joins | Apply operator-specific rewrite rules |
| Moving outer-join WHERE predicates into ON | Retains unwanted NULL rows | Analyze preserved vs. null-supplying sides |
| Pushing HAVING aggregates into WHERE | Changes group sets | Separate grouping-key predicates from aggregate predicates |
| Relying on AND order to avoid errors | Optimizer may reorder | Use safe conversions |
| Dropping residual filters | Returns rows failing original query | Keep unpushed predicates locally |
| Treating HTTP 200 as proof filter applied | Source may ignore parameters | Verify capability/response contracts |
| Pushing down across differing collations | Local vs. remote results diverge | Normalize semantics or filter locally |
| Treating LIMIT like page size | Drops rows or changes results | Distinguish result limits from transport paging |
| Dropping tenant predicates during rewrites | Cross-tenant data leak | Protect security filters at a trusted layer |
| Measuring only row counts | Misses CPU/network/latency effects | Measure end-to-end and per-stage metrics |

## 52. Predicate pushdown review checklist

When reviewing a rewrite or query plan, ask:

- Is the predicate located before or after which operators?
- Which columns does it depend on?
- Can it be split into per-input predicates?
- Is the operator an inner join, outer join, aggregate, distinct, window, or limit?
- Are there NULL or missing values?
- Are there backend-dependent casts, functions, collations, or timezones?
- Is the predicate pure and deterministic?
- Does the backend declare capabilities accurately?
- Is there a residual filter?
- Does the remote source guarantee pagination and snapshot consistency?
- Are security filters still enforced?
- Does the explain plan show where the filter actually runs?
- Do tests compare original vs. rewritten results?
- Do benchmarks use representative data and measure network/CPU?

## Conclusion

Pushing filter conditions early reduces rows scanned, joined, aggregated, sent over the network, and processed in downstream layers. For scans and inner joins, many predicates can be pushed down when they reference only the corresponding input and preserve semantics. For outer joins, aggregations, windows, DISTINCT, LIMIT, and correlated subqueries, dedicated rewrite rules are required.

A pushdown is valid only when it preserves data types, NULL handling, collation, timezone, precision, evaluation behavior, pagination, snapshots, and security boundaries. When a backend supports only part of a predicate, the remainder must stay as a residual filter; never drop conditions or let a source filter too aggressively and lose valid rows. Combine capability negotiation, explain plans, differential testing, and benchmarks to achieve strong performance without altering business results.
