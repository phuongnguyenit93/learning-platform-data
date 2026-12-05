# Choosing Indexes or Optimizing Queries in the Right Storage Module

A repository method with a valid name, valid return type, and accurate results can still be slow. It may generate a query that scans too many records, sorts a large dataset, loads unneeded data, or performs too many round trips to the datastore.

In the **Performance** chapter of the **SPRING_DATA_COMMONS** module, this lesson shows how to take a performance problem from the repository abstraction down to the specific module and storage system responsible for executing it. Repositories, derived queries, QBE, pagination, sorting, projections, and auditing help organize code; choosing indexes and query plans still depends on the store, mapping, driver, data, and actual workload.

## 1. Identify Each Layer's Responsibility

There is no single kind of "Spring Data Commons index" that applies uniformly to every database.

```text
Business requirements and API contract
                 |
                 v
Repository, Pageable, Sort, Example, projection
                 |
                 v
Store module: JPA, MongoDB, JDBC, R2DBC, or other module
                 |
                 v
SQL, document query, pipeline, or store query language
                 |
                 v
Storage engine's optimizer, indexes, partitions, caches, and resources
```

| Layer | Decisions Typically Owned by That Layer |
| --- | --- |
| API and services | Predicates, tenant scope, returned data, result bounds, and consistency |
| Commons abstractions | Repository contract shape, pagination, sorting, and shared interfaces |
| Store module | Translating methods and mappings into queries, projection support, custom queries, and hints |
| Storage system | Index structure, scan/join/sort plans, statistics, and execution cost |

When choosing a solution, locate the exact layer creating the cost. Switching an entity to a DTO does not fix indexes by itself; adding an index does not automatically eliminate hundreds of repository calls made inside a loop.

## 2. Start from a Concrete Workload

Suppose a screen needs to view paid orders for a single tenant, newest first, within a recent time window. Each fetch returns roughly 50 rows containing ID, creation timestamp, and total amount.

An illustrative repository contract:

```java
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;
import org.springframework.data.repository.Repository;

import java.math.BigDecimal;
import java.time.Instant;

public interface SalesOrderRepository
        extends Repository<SalesOrder, Long> {

    Slice<OrderSummary> findByTenantIdAndStatusAndCreatedAtGreaterThanEqual(
            Long tenantId,
            OrderStatus status,
            Instant since,
            Pageable pageable);

    interface OrderSummary {
        Long getId();
        Instant getCreatedAt();
        BigDecimal getTotalAmount();
    }
}
```

The domain types `SalesOrder` and `OrderStatus` are defined by the application. The example assumes the chosen storage module supports the corresponding execution and projection; do not assume every store with repositories can execute this exact signature verbatim.

Invocation with deterministic ordering:

```java
Pageable first = PageRequest.of(0, 50, Sort.by(
        Sort.Order.desc("createdAt"),
        Sort.Order.desc("id")));

Slice<SalesOrderRepository.OrderSummary> result = orders
        .findByTenantIdAndStatusAndCreatedAtGreaterThanEqual(
                42L, OrderStatus.PAID, since, first);
```

The call uses `PageRequest` and `Sort` from `org.springframework.data.domain`. `id` acts as a tie-breaker when multiple orders share the same creation timestamp.

### 2.1. Information Needed Before Designing an Index

Do not look only at what columns a table has. You need to know:

- How often the query runs, and on large or small tenants.
- The proportion of `PAID` status within each data slice.
- Typical time ranges and how many rows actually match.
- Whether `status` is always filtered, or if the UI also lets users select all statuses.
- Whether total result counts, deep page jumps, or sequential reads are required.
- Write rate, status updates, and storage budget for indexes.

An index serving this query pattern well may not suit a tenant-wide report, email search, or full-year aggregation.

## 3. Inspect the Actual Query Before Deciding

A repository method name states intent, yet does not reveal everything:

- Column or field names after mapping.
- How enums, timestamps, and parameters are represented.
- Joins generated from property paths.
- Fields selected by the entity or projection.
- Count queries required by `Page`.
- Auxiliary queries when accessing relationships or serializing results.

With JPA, inspect the actual SQL and parameter types, not just JPQL or derived query names. With MongoDB, inspect the filter, sort, projection, and pipeline sent. With JDBC or R2DBC, inspect the SQL used by the executing component, including custom queries.

### 3.1. Do Not Confuse API Latency with Database Time

Latency seen by the user can include connection pool waits, executing multiple queries, data transfer, mapping, application CPU, and serialization.

If the database executes quickly while the application waits on the pool or loads extra data row by row, adding more indexes may not noticeably reduce total latency. Correlate observations from the request down to its associated data accesses.

### 3.2. Data and Parameters Must Be Representative

A query that runs fast on a few hundred rows does not predict behavior on millions of rows. A tenant holding most of the data may also get a different optimal plan than a small tenant.

Measure multiple meaningful parameter sets, including empty, small, and large result sets. When the application uses prepared statements, plans for actual parameters must also be checked against how the database picks and reuses plans.

## 4. PostgreSQL Example: Choosing an Index from Predicates and Ordering

This section applies strictly to the PostgreSQL relational database example. Assume the SQL mapping:

```text
sales_order
    id
    tenant_id
    status
    created_at
    total_amount
```

`status` is stored as a string in this example, `created_at` has a timestamp type matching application parameters, and the fields used for ordering are non-null under this contract.

An observable content query shape:

```sql
SELECT id, created_at, total_amount
FROM sales_order
WHERE tenant_id = 42
  AND status = 'PAID'
  AND created_at >= TIMESTAMPTZ '2026-11-01 00:00:00+00'
ORDER BY created_at DESC, id DESC
LIMIT 51;
```

The limit of 51 illustrates fetching one extra row to determine whether more data exists for a `Slice` of size 50. Exact SQL syntax, parameters, and limiting strategy still must be checked on the implementation in use.

### 4.1. A Candidate Index for This Query Pattern

```sql
CREATE INDEX sales_order_tenant_status_time_id_idx
ON sales_order (tenant_id, status, created_at DESC, id DESC);
```

Reasons to evaluate it:

1. `tenant_id` and `status` are equality predicates in the chosen query pattern.
2. `created_at` participates in the time range and is the primary sort key.
3. `id` continues the ordering when creation timestamps tie.
4. After narrowing the appropriate range, the engine has an opportunity to read in the needed order and stop at the limit.

This is a candidate to verify, not a default index for every orders table. Check existing indexes, data distribution, and other queries before accepting the cost of adding an index.

For multi-column B-trees, predicates on leading columns strongly influence how much of the index must be traversed. Optimizer strategies, including skip scans where applicable, also depend on version and data. Do not turn column-order guidelines into an absolute rule that every query missing a leading column can never use an index. See [PostgreSQL multicolumn indexes](https://www.postgresql.org/docs/current/indexes-multicolumn.html).

### 4.2. When One Filter Disappears, the Query Pattern Has Changed

If the `status` predicate is dropped while still needing all orders for a tenant by time, the index above places `status` ahead of `created_at`. You cannot assume it still provides the same favorable read path as when `status` is fixed.

Inspect the plan for that variant and weigh usage frequency. You may need a different index or query design adjustment; do not automatically add an index for every optional filter combination.

### 4.3. Covering or Index-Only Scans Are Not Guaranteed by Projections Alone

If a query only fetches fields contained in an index, there may be an opportunity to reduce heap/table fetches depending on engine capabilities. PostgreSQL provides `INCLUDE` columns to serve some read-data needs.

Yet adding every projection column to an index is not a free optimization: wider indexes cost more on writes and can occupy more cache. Index-only scans also depend on PostgreSQL execution conditions, not merely the Java column list.

Before widening an index, confirm that the cost you need to cut truly lies in remaining table-page reads and that the gain outweighs write workload impact.

## 5. Read the Execution Plan Instead of Only Seeing an Index Name

Example analysis tool in PostgreSQL:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, created_at, total_amount
FROM sales_order
WHERE tenant_id = 42
  AND status = 'PAID'
  AND created_at >= TIMESTAMPTZ '2026-11-01 00:00:00+00'
ORDER BY created_at DESC, id DESC
LIMIT 51;
```

`EXPLAIN` shows the plan; with `ANALYZE`, the query executes to collect actual runtime metrics. The example runs a `SELECT` in an appropriate measurement environment. Metrics and how to read them are explained in [PostgreSQL Using EXPLAIN](https://www.postgresql.org/docs/current/using-explain.html).

Questions to answer:

| Observation | Analytical Question |
| --- | --- |
| Scan and index conditions | Where does the engine narrow the range, or does it read broadly and filter afterward? |
| Actual vs. estimated rows | Did the optimizer misestimate badly due to stale statistics or data skew? |
| Rows removed by filter | Is a large amount of unneeded data being read? |
| Sort and sort resources | Is there an explicit sort, large intermediate dataset, or spill to temporary disk? |
| Joins and loop counts | Is there row multiplication or expensive repeated lookups? |
| Buffers and timing | Does cost skew toward disk reads, cache hits, or other processing? |
| Limit | Can the engine stop early, or does it still do heavy work before returning a few rows? |

### 5.1. An Index That Is Used Can Still Be Slow

An index scan can still traverse huge numbers of entries and discard nearly all of them. A nested loop can repeat a small lookup hundreds of thousands of times. Seeing an index name in the plan does not by itself prove the query is optimal.

Conversely, a sequential scan can be the reasonable choice when a table is small or a query needs most of the rows. Do not force the engine to use an index just so the plan looks as expected.

### 5.2. Plan Cost Is Not Request Time in Milliseconds

Cost in a plan is an internal optimizer metric. Execution statistics also omit full application and network costs in the way an API timer sees them.

Compare plans and metrics under identical conditions, while also observing end-to-end latency if the goal is improving user response time.

## 6. When to Fix the Query Instead of Adding an Index

### 6.1. Avoid Wrapping Columns in Expressions Incompatible with Existing Indexes

For example, searching for a day via:

```sql
WHERE DATE(created_at) = :day
```

may require different handling than a direct range on the column. If the business rule is the time span of a day properly resolved in a time zone, it can be expressed as:

```sql
WHERE created_at >= :start_inclusive
  AND created_at < :end_exclusive
```

This form makes both bounds explicit and can align well with a standard timestamp index. It is a valid replacement only when bound calculation preserves date and time-zone semantics; do not replace every local calendar day concept with a fixed 24-hour span.

If the workload genuinely requires an expression on the column, evaluate an expression index according to the engine. It must match the exact transformation and data types.

### 6.2. `IgnoreCase` Must Be Checked Against Actual SQL

A method like `findByEmailIgnoreCase` may be translated by the module into a case-normalizing expression. If the SQL uses `upper(email)`, an index created on `lower(email)` is not automatically equivalent to the optimizer just because the author thinks of both as "case-insensitive."

Inspect the function, collation, comparison semantics, and data normalization strategy. Unicode rules or accent folding do not automatically materialize from the `IgnoreCase` name either.

### 6.3. `Contains` Does Not Default to Suitability for Standard B-Trees

Substring matching, such as a `LIKE` pattern with a leading wildcard, behaves differently from exact-match or prefix lookups. Do not pick a plain B-tree and expect every kind of string search to be solved.

If the business requires full-text search or complex string patterns, evaluate the store's search capabilities and specialized index types. Changing the search mechanism must preserve the case, accent, tokenization, and special-character rules required by the application.

### 6.4. Deep Offsets Can Be the Remaining Cost

A very deep page can force the engine to traverse or skip many records before returning a few rows, even with an index. If the UI accepts cursor-based continuation, keyset pagination can be evaluated.

PostgreSQL example when both sort keys are descending:

```sql
AND (created_at, id) < (:last_created_at, :last_id)
ORDER BY created_at DESC, id DESC
```

This condition must be combined with the tenant scope, `status`, and initial filters. It assumes non-null keys, compatible data types, and a cursor derived from the exact defined ordering. Do not switch pagination while dropping filter contracts or assuming a mutating dataset is read strictly once.

### 6.5. Eliminate Unnecessary Query Round Trips

If an endpoint runs one list query and then one query per row, the total cost may sit in round-trip count rather than the first query's index.

Review fetch plans, projections, aggregations, or custom queries appropriate for the module. Likewise, if the API only needs to know whether a next page exists, an expensive total count may be unnecessary; pick `Slice` or another return type only when the API contract permits.

## 7. MongoDB Example: Compound Indexes Aligned with Document Filters and Sorts

Do not carry PostgreSQL `CREATE INDEX` syntax directly over to MongoDB. Assume documents contain `tenantId`, `status`, `createdAt`, `totalAmount`, and `_id`.

An intended query in `mongosh`:

```javascript
db.orders.find(
  {
    tenantId: 42,
    status: "PAID",
    createdAt: { $gte: ISODate("2026-11-01T00:00:00Z") }
  },
  { _id: 1, createdAt: 1, totalAmount: 1 }
).sort({ createdAt: -1, _id: -1 }).limit(51);
```

BSON value types must match actual data and mapping. The shell example illustrates the idea; inspect the query actually sent by the application driver, including numeric and date types.

A candidate index:

```javascript
db.orders.createIndex(
  { tenantId: 1, status: 1, createdAt: -1, _id: -1 },
  { name: "orders_tenant_status_time_id_idx" }
);
```

Here, the two equality predicates narrow the range ahead of the timestamp and ID ordering. This remains a choice for the defined query pattern, not the optimal field ordering for every need.

### 7.1. ESR Is a Workload Guideline, Not a Magic Formula

MongoDB describes the Equality, Sort, Range guideline for compound indexes. If avoiding in-memory sorts is the priority, placing sort fields ahead of range fields may fit; if the range is highly selective, evaluate the alternative trade-off. See [MongoDB's ESR guideline](https://www.mongodb.com/docs/manual/tutorial/equality-sort-range-guideline/).

In the example above, `createdAt` is both the range field and the primary sort key. For a different workload—such as a range on total amount while sorting by timestamp—re-evaluate that trade-off instead of copying the index verbatim.

### 7.2. Inspect `explain` on the Real Query

```javascript
db.orders.find(
  {
    tenantId: 42,
    status: "PAID",
    createdAt: { $gte: ISODate("2026-11-01T00:00:00Z") }
  },
  { _id: 1, createdAt: 1, totalAmount: 1 }
).sort({ createdAt: -1, _id: -1 })
 .limit(51)
 .explain("executionStats");
```

Inspect the winning plan, returned document count, keys and documents examined, plus sort or other stages. A small projection does not mean a query is covered: if reading any field outside the index is still required, the engine may still have to fetch documents.

The ratio of keys or documents examined to results returned helps spot wasted work, though there is no fixed threshold valid for all queries. When zero results return, read absolute counts and examined bounds rather than doing a meaningless division.

## 8. Index Declarations Must Live Inside the Store's Management Mechanism

### 8.1. With JPA and Relational Databases

Metadata like index annotations in JPA mappings is meaningful within the corresponding schema generation mechanism. It does not prove an index already exists on a deployed database, where schemas may be managed by separate migrations.

The application workflow must track who applies schema changes, in which environments, and by what mechanism. Verify the index exists in the live database catalog, not merely as a Java annotation.

### 8.2. With Spring Data MongoDB

Spring Data MongoDB has its own index annotations and management APIs. Since version 3.0, automatic index creation must be explicitly enabled; having annotations on a document class does not mean every configuration creates indexes automatically at runtime. See [Spring Data MongoDB index management](https://docs.spring.io/spring-data/mongodb/reference/mongodb/mapping/mapping-index-management.html).

Also consider collection lifecycles: a collection recreated while the application is running is not guaranteed to regain all indexes merely because Java metadata still exists.

Do not place MongoDB annotations on a JPA entity expecting SQL indexes, or treat two identically named annotations as the same contract.

### 8.3. With Other Stores

| Module or Storage System | What to Evaluate in the Appropriate Docs and Tools |
| --- | --- |
| Spring Data JDBC or R2DBC | SQL, schemas, and indexes of the underlying relational database |
| Spring Data MongoDB | MongoDB filters, aggregations, compound indexes, collations, and `explain` |
| Elasticsearch | Query DSL, mappings, analyzers, and how fields serve search or sorting |
| Cassandra | Partition keys, clustering keys, and access-path-driven data modeling |
| Redis | Key design, data structures, and indexing mechanisms used by the module |
| JPA | SQL actually generated by the provider, relationship mapping, and database optimizer |

This table points to where solutions live, without asserting every module shares the same secondary index types or optimization rules. In particular, swapping an imperative API for a reactive one does not automatically change the server-side data access path.

## 9. Account for Index Cost Across the Whole Workload

An added index can lower read cost while increasing:

- Storage size and the data volume competing for cache.
- Work during inserts, updates, and deletes.
- Build, maintenance, and schema-change overhead.
- Risk of duplicating existing indexes without proportional benefit.

In the example where order status changes frequently, factor in the cost of updating indexes containing `status`. For a boolean field, do not conclude "never index it" merely because it has few distinct values; its role inside a compound or partial index and workload distribution are what matter.

Likewise, do not always put the "most selective" field first while ignoring equality, sort, range patterns, and other queries sharing a prefix.

### 9.1. Partial and Specialized Indexes Need Clear Usage Conditions

Some engines support partial indexes over filtered subsets or specialized index types. They can fit narrow workloads well, provided queries align with the predicate and the planner can recognize that compatibility.

If the application passes status as a parameter and plan caching/reuse applies, verify that exact execution path. Do not assume an `explain` run with literals always represents every prepared-query invocation.

### 9.2. Keep Only Indexes with Verified Value

Evaluate a new index alongside usage metrics of existing indexes. An index with a similar prefix does not automatically supersede another index: sorting, uniqueness, filter predicates, collations, or sizes may differ.

Any decision to drop an index must account for the full set of queries it serves and the store's change-management process, not just one endpoint you recently measured.

## 10. A Verifiable Optimization Process

1. Document the query contract clearly: filters, tenant scope, sort, result type, and bounds.
2. Measure latency and identify the notable cost components along the request path.
3. Observe generated queries, parameters, and induced accesses.
4. Run the appropriate storage engine's plan or `explain` tool on representative data.
5. Form a concrete hypothesis: index, query structure, projection, fetch plan, or pagination.
6. Test a tightly scoped change in an appropriate measurement environment.
7. Re-measure both reads and impact on writes and resources.
8. Verify business results are unchanged outside any intentionally redesigned API surface.

An experiment record should be able to answer:

```text
Which query pattern was optimized?
Which dataset and parameter sets were used?
Where did cost sit before the change?
What changed in the query or execution plan?
Did observed metrics improve against targets?
What is the impact on writes, storage, and other queries?
Which assumptions still limit the conclusions?
```

Do not use a single run's timing to draw conclusions. Caching, contention, and data variations can cause substantial swings between runs.

## 11. Preserve Correctness While Optimizing

| Change | What Must Be Re-Verified |
| --- | --- |
| Adding or modifying a compound index | Actual queries and variants remain appropriately served |
| Changing a date condition to a range | Time zones and both bounds preserve identical semantics |
| Switching to a projection | All required fields, nulls, and mappings are intact |
| Optimizing joins or fetches | No missing records or unexpected duplicate entities outside contract |
| Changing `Page` to `Slice` | API no longer promises total element count unless computed separately |
| Moving to keyset | Cursor holds the right keys; filters and ordering remain deterministic |
| Optimizing case-insensitive search | Case, collation, and Unicode rules still hold |
| Moving a query to a custom repository | Required data scoping, transactions, and error handling remain intact |

A plan that is faster because it drops tenant isolation or turns a join into an inner join that excludes records without relationships is not a valid optimization for the same requirement. Performance must remain paired with predefined result semantics.

Choosing indexes or rewriting queries is a decision made where data is organized and executed. Spring Data Commons helps express the access contract; to improve performance, follow that contract down to the right store module, inspect the queries and plans, and accept changes based on measurements and whole-workload impact.
