# Evaluating Indexes and Sorting Cost on the Actual Store

In the **Sorting** chapter of Spring Data Commons (`SPRING_DATA_COMMONS`), `Sort` expresses the ordering the application needs. It does not create indexes, select an execution plan, or guarantee that a query reads only the exact number of returned records.

To evaluate performance, trace from the repository contract down to the module's actual query, then inspect the plan and metrics in the store. This lesson uses PostgreSQL and MongoDB as two concrete examples; their index syntax and measurement tools are not shared APIs across all Spring Data modules.

## 1. Evaluate the whole query, not just the sort property name

A query must be examined across at least five components:

| Component | Question |
| --- | --- |
| Filter conditions | Which properties are compared by equality, range, or expression? |
| Ordering | Which properties are sorted, in what priority order and direction? |
| Limit and offset | How many items are fetched, at the beginning or at a deep offset? |
| Returned data | Fetching full entities/documents or only a subset of fields? |
| Data distribution | How many records match, and are filter values evenly distributed or heavily skewed? |

An index on `createdAt` alone may provide chronological ordering yet still have to scan through many records of other tenants to gather enough results.

Conversely, an effective tenant-filtering index may not return data in the desired chronological order.

Therefore, the question to answer is:

> Given these filter conditions and result size, how much data did the store read, how much data did it sort, and what resources did it consume?

## 2. Start from a concrete repository contract

Suppose `Ticket` has the following properties:

| Java property | Type | Role |
| --- | --- | --- |
| `id` | `Long` | Unique identifier. |
| `tenantId` | `String` | Organization owning the ticket. |
| `status` | `TicketStatus` | Status, e.g., OPEN. |
| `createdAt` | `Instant` | Creation timestamp. |
| `title` | `String` | Short content to display. |

In this example, ID and creation timestamp are non-null, and mapping and connectivity are configured properly per the module.

```java
import java.util.List;

import org.springframework.data.domain.Pageable;
import org.springframework.data.repository.CrudRepository;

public interface TicketRepository extends CrudRepository<Ticket, Long> {

    List<Ticket> findByTenantIdAndStatus(
        String tenantId,
        TicketStatus status,
        Pageable pageable
    );
}
```

Caller side:

```java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

Sort newestFirst = Sort.by(
    Sort.Order.desc("createdAt"),
    Sort.Order.desc("id")
);

List<Ticket> tickets = repository.findByTenantIdAndStatus(
    "ACME",
    TicketStatus.OPEN,
    PageRequest.of(0, 50, newestFirst)
);
```

Under an assumed SQL mapping, the data query can be semantically equivalent to:

```sql
SELECT id, tenant_id, status, created_at, title
FROM ticket
WHERE tenant_id = 'ACME'
  AND status = 'OPEN'
ORDER BY created_at DESC, id DESC
LIMIT 50;
```

This is illustrative SQL, not a claim that every module generates that exact string. When measuring in practice, capture the statement and parameter values the application actually executes, including any joins, conversions, and additional conditions.

## 3. Composite indexes must align with filter conditions and ordering

For the PostgreSQL query above, a B-tree candidate to evaluate is:

```sql
CREATE INDEX idx_ticket_tenant_status_created_id
ON ticket (
    tenant_id,
    status,
    created_at DESC,
    id DESC
);
```

Reasons to consider this candidate:

1. The query fixes tenant to a single value.
2. The query fixes status to a single value.
3. Within that group, it needs timestamp descending then ID descending.
4. Only a small number of leading results are needed.

The index can provide the opportunity to locate the exact group and read in order, instead of fetching the entire matching set and sorting separately.

PostgreSQL can use a suitable index to satisfy ORDER BY, which is especially beneficial with a small LIMIT. The planner still weighs scan-and-sort alternatives by cost. See [PostgreSQL — Indexes and ORDER BY](https://www.postgresql.org/docs/current/indexes-ordering.html).

### The same index with different queries must be re-evaluated

| Variant | Point to consider |
| --- | --- |
| Both tenant and status fixed, sort createdAt DESC, id DESC | Matches the stated candidate structure. |
| Only tenant fixed, sort everything by createdAt | Unfixed status creates intermediate groups; do not assume global order is satisfied. |
| Tenant/status fixed, sort createdAt DESC, id ASC | Direction of the ID criterion changed; re-check ordering support. |
| Tenant/status fixed, sort title | Initial candidate was not designed for title ordering. |
| Tenant/status fixed, additional filter added | Extra condition may cause the store to read and discard more records. |

In PostgreSQL, multi-column B-tree indexes can be used under various condition shapes, though effectiveness depends on leading columns, constraints, and version optimizations. Do not apply an absolute rule that "without the leading column, the index is never used." See [PostgreSQL — Multicolumn Indexes](https://www.postgresql.org/docs/current/indexes-multicolumn.html).

### Reverse scanning does not satisfy every direction combination

Once equality columns are fixed, scanning `createdAt DESC, id DESC` backwards corresponds to flipping both directions.

It does not automatically produce `createdAt DESC, id ASC`. For mixed-direction combinations, check the index structure and the plan of that exact query.

## 4. Reading EXPLAIN and EXPLAIN ANALYZE in PostgreSQL

To inspect the plan chosen by the planner:

```sql
EXPLAIN
SELECT id, tenant_id, status, created_at, title
FROM ticket
WHERE tenant_id = 'ACME'
  AND status = 'OPEN'
ORDER BY created_at DESC, id DESC
LIMIT 50;
```

To obtain actual execution metrics for a SELECT, use:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, tenant_id, status, created_at, title
FROM ticket
WHERE tenant_id = 'ACME'
  AND status = 'OPEN'
ORDER BY created_at DESC, id DESC
LIMIT 50;
```

`ANALYZE` in this EXPLAIN command executes the SELECT to collect metrics; it does not just display estimates.

The two plan shapes below are **illustrative diagrams**, not measured benchmark output.

Scan-then-sort plan:

```text
Limit
  -> Sort
       Sort Key: created_at DESC, id DESC
       -> Seq Scan on ticket
            Filter: tenant_id and status
```

Aligned index-scan plan:

```text
Limit
  -> Index Scan using idx_ticket_tenant_status_created_id
       Index Cond: tenant_id and status
```

Absence of a separate Sort node can be a positive signal for this goal, yet you must still examine how much data the index scan traverses.

Details to read together:

| Detail | How to use it |
| --- | --- |
| Estimated rows and actual rows | Compare planner estimates against actual data volume. |
| Loops | Read alongside row counts and node timings; do not overlook nodes executing multiple times. |
| Index Cond and Filter | Distinguish conditions used to access the index from remaining post-filtering. |
| Rows Removed by Filter | Identify read-and-discard work. |
| Sort Method, Memory or Disk | Check whether sorting runs in memory or spills to disk. |
| Buffers | Inspect buffer access activity and data read volume. |
| Execution Time | Measure server-side execution time in the test context. |

Planner costs are not milliseconds. A parent node's cost also includes the work of its child nodes; do not sum every cost in the tree as independent expenses. See [PostgreSQL — Using EXPLAIN](https://www.postgresql.org/docs/current/using-explain.html).

Server time also excludes service overhead, entity mapping, data transfer, and client-side processing.

## 5. A small LIMIT does not guarantee a small amount of work

With `LIMIT 50`, the store only needs to return at most 50 rows, yet it may have to inspect a great many rows to determine the 50 rows in the right order.

### Sorting after filtering

If data cannot be read in order from an index, the query may need to:

```text
Read data
  -> keep rows matching conditions
  -> determine top rows by order
  -> return at most 50 rows
```

A top-N sort algorithm can reduce the memory retained compared to sorting everything, yet it may still have to scan all qualifying input rows.

If sorting must spill temporary data to disk, I/O cost can climb. When seeing this symptom, examine input volume, row width, and indexes before thinking only about increasing memory.

### Reading in order from an index

An aligned index can enable early stopping once enough results are gathered. However, factors like additional filter predicates or table-heap lookups still affect actual step counts.

Therefore, do not expect every index-backed plan with LIMIT 50 to examine strictly 50 entries.

### Deep offsets

In PostgreSQL:

```sql
ORDER BY created_at DESC, id DESC
LIMIT 50 OFFSET 100000;
```

skipped rows must still be processed inside the server. An index providing order does not eliminate the cost of walking past a deep offset. See [PostgreSQL — LIMIT and OFFSET](https://www.postgresql.org/docs/current/queries-limit.html).

If the use case mainly steps forward in order, consider range/keyset/scrolling mechanisms supported by the module. When changing mechanisms, preserve all sort keys, null handling, and the navigation contract.

## 6. Expressions, collation, and null ordering must be factored into indexes

The Java name `displayName` can be mapped by the module to a different physical column or field. If a query applies ignoreCase using `lower(display_name)`, an index on raw `display_name` values is not automatically equivalent to an index on that expression.

PostgreSQL-specific example for a customer table:

```sql
SELECT id, display_name
FROM customer
WHERE region = 'SOUTH'
ORDER BY lower(display_name) ASC NULLS LAST,
         id ASC;
```

A candidate to evaluate:

```sql
CREATE INDEX idx_customer_region_lower_name_id
ON customer (
    region,
    lower(display_name) ASC NULLS LAST,
    id ASC
);
```

An expression index stores the evaluated expression values needed for access, while also carrying maintenance cost to compute the expression on writes. See [PostgreSQL — Indexes on Expressions](https://www.postgresql.org/docs/current/indexes-expressional.html).

When matching queries to indexes, check:

- Whether the actual expression is lower, upper, or something else.
- Whether collation is compatible.
- Whether each key's direction and null placement match.
- Whether data types or type conversions alter the expression.

Do not design indexes solely from the `Sort` object while ignoring the query translated by the module.

An "unsupported sort option" error also differs from a valid yet slow query. If the module cannot translate a hint, adding an index will not fix a gap in query generation.

## 7. Covering indexes and partial indexes require suitable conditions

The options below are specific candidates to weigh against the workload, not a checklist to create all at once.

### Covering and index-only scans

A query returning full entities may need many columns beyond the filter/sort keys. In PostgreSQL, a covering index can include payload columns via `INCLUDE`, such as title if that is a frequently read field.

However:

- Columns needed by the query must be present in the index for an index-only scan to be possible.
- Avoiding heap reads also depends on the visibility map.
- An `Index Only Scan` node name does not mean heap fetches are always zero.
- Wide payloads make the index larger and increase maintenance cost.

See [PostgreSQL — Index-Only Scans and Covering Indexes](https://www.postgresql.org/docs/current/indexes-index-only-scans.html).

Appropriate projections can reduce data retrieval and mapping work. Inspect the list of columns actually queried, rather than inferring solely from DTO or interface projection names.

### Partial indexes for a heavily queried subset

If the workload mainly reads OPEN tickets, you can evaluate this candidate:

```sql
CREATE INDEX idx_ticket_open_tenant_created_id
ON ticket (
    tenant_id,
    created_at DESC,
    id DESC
)
WHERE status = 'OPEN';
```

This candidate contains only the subset of data matching the predicate. To use it, the planner must recognize that the query's conditions imply the index's predicate.

An important detail with repositories is that queries are usually parameterized. A plan where status is an unknown bind parameter may not be able to prove the query always satisfies `status = 'OPEN'`.

Therefore, test query shapes and prepared-plan behavior resembling the real application, not only SQL where every parameter was replaced with a literal. See [PostgreSQL — Partial Indexes](https://www.postgresql.org/docs/current/indexes-partial.html).

If the ratio of OPEN tickets or query shapes changes sharply, the value of this candidate must also be re-evaluated.

## 8. A corresponding example on MongoDB

Suppose the `ticket` collection uses fields `tenantId`, `status`, `createdAt`, and physical identifier `_id`. Status in this example is stored as a string.

Compound index candidate:

```javascript
db.ticket.createIndex({
    tenantId: 1,
    status: 1,
    createdAt: -1,
    _id: -1
});
```

Query to inspect:

```javascript
db.ticket.find({
    tenantId: "ACME",
    status: "OPEN"
})
.sort({
    createdAt: -1,
    _id: -1
})
.limit(50)
.explain("executionStats");
```

Field names in store commands must match actual mappings. Do not assume a Java property named `id` is stored under a physical field named `id`.

MongoDB can use a compound index to provide ordering if keys and predicates align; for sort keys following prefix keys, consider equality conditions on the prefix. See [MongoDB — Use Indexes to Sort Query Results](https://www.mongodb.com/docs/manual/tutorial/sort-results-with-indexes/).

### Using ESR as an evaluation guideline

Equality–Sort–Range is a guideline for ordering index keys. When prioritizing avoiding an in-memory sort stage, Sort keys are usually considered before Range keys; for very selective range predicates, another arrangement may perform better.

Do not treat the guideline as proof that an index will be optimal across every data distribution. See [MongoDB — ESR Guideline](https://www.mongodb.com/docs/manual/tutorial/equality-sort-range-guideline/).

### Reading executionStats metrics

| Field or indicator | Meaning to check |
| --- | --- |
| `nReturned` | Number of documents returned. |
| `totalKeysExamined` | Number of index entries scanned. |
| `totalDocsExamined` | Number of document inspections, not just returned document count. |
| Scan stage | Whether the store is scanning the collection, an index, or another access path. |
| Sort stage | Whether a separate sort stage or corresponding spill indicator remains. |

Plan trees and exact stage names/placements may vary by query engine and version. `explain` also interacts with the plan cache in its own way, so explain timing is not an exact replica of every application call. See [MongoDB — Explain Results](https://www.mongodb.com/docs/manual/reference/explain-results/).

Seeing `IXSCAN` alone is not enough to conclude the plan is good. If examined keys/documents are huge relative to the needed results, there is still work to analyze.

## 9. Account for costs beyond the data query

An endpoint displaying 50 items can incur more work than a single SELECT or find.

### Page and count queries

`Page<T>` carries a total-element contract, so it may trigger an additional count query. A count query has a different goal than an ORDER BY/LIMIT query and can take a different plan.

When measuring, separate:

```text
Data query time.
Count retrieval time, if executed.
Application-side mapping and processing time.
```

`Slice<T>` does not require a total count like Page and can fit when the UI only needs to know whether more items follow. Changing return types should be driven by the product contract, not merely by wanting a smaller benchmark number.

### Joins, projections, and loading related data

Sorting along a nested path can introduce joins or extra module-specific work. Intermediate row counts after a join can exceed the final entity count.

A fast store query with a slow service can also stem from:

- Fetching too many columns or overly wide documents.
- Mapping large object graphs.
- Relationship fetches or N+1 follow-up queries.
- Network transfer and serialization.

Do not blame all latency on the Sort node if metrics do not point there.

## 10. Indexes carry write and maintenance costs

An index that speeds up reads still increases the data that must be maintained.

| Cost | How to evaluate in the workload |
| --- | --- |
| Storage size | Index size and duplicated payload data. |
| Insert/update/delete | Write throughput and latency before/after adding the index. |
| Cache | Which portions of indexes/data stay resident in memory. |
| Maintenance | Statistics, vacuuming/compaction, or rebuild tasks per store and operations. |
| Specialization | How many queries genuinely benefit from that index. |

For a candidate containing status, status transitions are part of the workload to measure. For a partial OPEN index, transitions into or out of the OPEN set also affect index maintenance.

A covering index with a large payload is not free. An index suite covering every possible sort permutation can quickly drive up write overhead.

Prioritize critical and frequent query patterns, while reviewing indexes with overlapping functionality. Do not declare an index redundant merely because two column lists look similar; sort directions, predicates, collations, and payloads may differ.

## 11. Designing an explainable comparison

A useful evaluation workflow consists of:

1. **Lock down the workload:** filters, parameters, sort directions, page size, offset, and returned data.
2. **Record the baseline:** plan, examined data counts, sort behavior, query time, and application time.
3. **Propose one reasoned change:** composite index, expression, projection, or pagination mechanism.
4. **Compare on representative data:** hold comparison conditions constant, noting cache state and concurrency level.
5. **Measure both reads and writes:** avoid shifting a bottleneck elsewhere unrecorded.
6. **Verify correctness:** ordering, filters, and paginated results must preserve the contract.
7. **Document the scope of conclusions:** store/module version, query type, and tested data distribution.

Parameter groups should represent skewed data:

| Group | Purpose |
| --- | --- |
| Tenant with many OPEN tickets | Test large matching sets. |
| Tenant with few OPEN tickets | Test selective queries. |
| Common and rare statuses | Observe the effect of data distribution. |
| First page and deep offset | Distinguish limit efficiency from offset traversal cost. |
| Conditions with zero results | Check work performed when early stop via enough results cannot trigger. |
| Queries with different sorts or expressions | Identify limits of the proposed index. |

Measure across multiple runs and distinguish cold vs. warm cache instead of concluding from a single run. Under concurrent requests, inspect appropriate latency percentiles and resource utilization, not just the mean of a single isolated query.

If estimated rows diverge sharply from actual rows, examine statistics and data distribution before forcing the planner to use an index as a default fix.

## 12. Easy-to-make wrong conclusions

| Hasty conclusion | More complete reading of evidence |
| --- | --- |
| There is an index on the sort field so the query must be fast. | Must evaluate filters, key order, directions, expressions, and data scanned. |
| The plan uses an index so it is optimal. | Check keys/rows examined, post-filtering, heap fetches, and latency. |
| A Sort node means the plan is wrong. | Scan-then-sort can be cheaper for certain datasets or match ratios. |
| LIMIT 50 means only 50 records are read. | The store may have to inspect many inputs to pick 50 results. |
| Sorting in Java after fetching a page is equivalent. | Only reorders the already-fetched slice, not the full dataset's order. |
| Literal SQL is fast so parameterized repository queries behave identically. | Check actual plan generation and bind parameters. |
| An index that improves reads should always be kept regardless of workload. | Balance against write cost, storage size, and actual usage. |

## 13. Practicing index candidate evaluation

For the lesson's ticket query, examine three conceptual candidates:

```text
A: created_at DESC, id DESC

B: tenant_id, status, created_at DESC, id DESC

C: tenant_id, status
```

Predict before checking the plan:

- A can supply ordering but must evaluate tenant/status conditions while searching for results.
- B is tailored to the two equality conditions followed by the primary query's ordering.
- C helps locate the matching group yet does not directly supply the required timestamp/ID ordering.

Then verify on the appropriate store:

1. Which queries still have a separate sort step?
2. How many rows or keys does each option examine before returning results?
3. Do small tenants and large tenants get the same plan?
4. How does a deep offset change the amount of work?
5. Is the write and storage impact commensurate with the read benefit?

There is no need to assume upfront that B always wins. Evaluation conclusions must stay grounded in the real query, data distribution, and execution evidence, while preserving the Sort contract published by the application.
