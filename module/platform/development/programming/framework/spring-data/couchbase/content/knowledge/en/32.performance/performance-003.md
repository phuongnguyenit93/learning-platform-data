# Optimizing Indexes for Filtering and Sorting Conditions

## 1. A Good Index Must Serve Real Queries

In an order service built with **Spring Data Couchbase**, a transaction history screen needs to retrieve the **20 most recent orders for a customer with status PAID**. The `orders` collection contains millions of documents, yet the query returns only 20 rows:

~~~sql
SELECT META(o).id AS id, o.status, o.createdAtEpochMs, o.total
FROM `commerce`.`sales`.`orders` AS o
WHERE o.docType = "order"
  AND o.customerId = $customerId
  AND o.status = $status
ORDER BY o.createdAtEpochMs DESC
LIMIT 20;
~~~

If the index is poorly suited, the Query service may have to scan too many index entries, fetch many documents, or sort a large intermediate dataset before returning 20 results. Adding indexes arbitrarily can also slow down mutations because every write must maintain additional index structures.

The lesson **"Optimizing Indexes for Filtering and Sorting Conditions"** belongs to the **Performance** chapter of the **SPRING_DATA_COUCHBASE** module. The module scope covers building a data access layer using document mapping, repositories, `CouchbaseTemplate`, and SQL++; as well as designing buckets/scopes/collections, indexes, TTL, CAS, transactions, and choosing reactive APIs to ensure performance, consistency, and operability.

**Lesson objectives:**

1. Read a SQL++ query to identify equality filter fields, range fields, and sorting fields.
2. Design secondary indexes and key ordering matched to access patterns.
3. Understand index prefixes, selectivity, range scans, `ORDER BY`, `LIMIT`, and conditions that reduce sorting/fetching.
4. Choose among composite, covering, partial, expression, and array indexes based on requirements.
5. Inspect `EXPLAIN` and metrics instead of assuming the optimizer will "definitely" pick an index.
6. Understand the effects of the Spring Data mapper, derived queries, projections, and scan consistency.
7. Evaluate write cost, index footprint, build/rollout, and production operations.
8. Build before/after benchmarks with identical query semantics and data correctness.

Examples use SQL++ on Couchbase Server with buckets/scopes/collections, Java 17, Spring Boot 3.x, Spring Data Couchbase 5.x, and compatible Java SDK 3.x. Certain features, syntax, `EXPLAIN` operator names, and optimizer algorithms **depend on the server version**. Every final recommendation must be verified against the query plan, index definitions, and data of the running system.

## 2. Distinguishing KV Lookups from SQL++ Index Scans

If the application already knows the **exact document ID** in the right collection, `CouchbaseRepository.findById(id)` or SDK `Collection.get(id)` normally goes via **Key-Value (KV)**. Do not create a GSI just to GET a single key.

When the application asks "which orders belong to customer A, with status PAID, sorted newest first?", it **does not yet have the list of document IDs**. SQL++ and secondary indexes are the tools for finding the matching document set.

~~~mermaid
flowchart TD
    A["Request from Spring service"] --> B{"Full document key known?"}
    B -- "Yes" --> C["KV GET / lookupIn / replace"]
    B -- "No, needs WHERE/ORDER BY" --> D["SQL++ Query service"]
    D --> E["Select index and determine spans"]
    E --> F["Index scan"]
    F --> G["Fetch if needed"]
    G --> H["Filter / Order / Limit / projection"]
    C --> I["Key-based result"]
    H --> I
~~~

This diagram is conceptual: not every query plan includes all steps. If an index covers all required data, the Query service may **avoid fetching full documents**. If ordering/limiting is effectively pushed down to the index, some sorting steps can be reduced or eliminated.

### 2.1. An Index Optimizes the Search Path Without Changing the Data Contract

A fast query that returns wrong results due to missing tenant filters, insufficient data consistency, or filtering the wrong document type is not a valid optimization.

Always lock down first:

- Business predicates and access control.
- Deterministic result ordering.
- Row count and pagination semantics.
- Read-after-write and scan consistency requirements.
- Actually required projection fields.

Only then should you choose the index.

## 3. Running Data Model

Assume the collection:

~~~text
Bucket: commerce
Scope: sales
Collection: orders
Document ID: order::O-2026-001
~~~

Document JSON:

~~~json
{
  "docType": "order",
  "customerId": "u-42",
  "status": "PAID",
  "createdAtEpochMs": 1795582800000,
  "orderSequence": 10051,
  "total": 150000,
  "currency": "VND",
  "itemCount": 3
}
~~~

In this example, `createdAtEpochMs` is epoch milliseconds, making time comparisons and sorting straightforward. Field names are illustrative schema only; production requires consistent timestamp rules, timezones, and migrations.

Several use cases:

| Name | WHERE | ORDER BY | LIMIT |
| --- | --- | --- | --- |
| A. Customer history | `customerId = ? AND status = ?` | `createdAtEpochMs DESC` | 20 |
| B. Orders by customer | `customerId = ?` | `createdAtEpochMs DESC` | 20 |
| C. PAID orders report | `status = ?` | `createdAtEpochMs DESC` | 100 |
| D. Time range | `customerId = ? AND createdAtEpochMs >= ?` | `createdAtEpochMs DESC` | 50 |
| E. Find one order | `META().id = ?` | None | 1 |
| F. Aggregation by status | `status = ?` | None | Aggregation |

**No single index is optimal for every row above.** The task is to select a small set of high-value indexes guided by frequency, selectivity, cost, and SLOs.

## 4. Secondary Indexes Are Defined Per Collection

Example composite index for use case A:

~~~sql
CREATE INDEX ix_orders_customer_status_created
ON `commerce`.`sales`.`orders`
(
    customerId,
    status,
    createdAtEpochMs DESC
);
~~~

The index has key order: `customerId`, then `status`, then `createdAtEpochMs DESC`.

Query path:

~~~sql
SELECT META(o).id AS id, o.status, o.createdAtEpochMs
FROM `commerce`.`sales`.`orders` AS o
WHERE o.customerId = $customerId
  AND o.status = $status
ORDER BY o.createdAtEpochMs DESC
LIMIT 20;
~~~

This is a **strong candidate** for a query with two equality predicates and a timestamp sort. The Query service can narrow the index span by `customerId` and `status`, then read entries ordered by `createdAtEpochMs`.

However, there is no absolute guarantee the optimizer will pick this index or eliminate every sort: it still depends on query shape, index statistics, ordering/null/missing semantics, execution plans, and server version. **Use `EXPLAIN` to verify.**

### 4.1. Namespace Must Match

An index on `commerce.sales.orders` does not help a query that accidentally reads `commerce.checkout.orders`. Spring Data `@Scope`/`@Collection` annotations must also point to the exact namespace.

Index names can repeat across different keyspaces; always record the full bucket/scope/collection when tracking and benchmarking.

## 5. Practical Heuristic: Equality First, Sort After

For access pattern A:

~~~sql
WHERE customerId = $customerId
  AND status = $status
ORDER BY createdAtEpochMs DESC
LIMIT 20
~~~

A sensible index:

~~~text
(customerId, status, createdAtEpochMs DESC)
   equality  equality        sort
~~~

**Reason:** when the first two keys are pinned by equality values, entries in that group can be scanned in order of the next key, closely matching the required `ORDER BY`.

However, "put all equality keys before sort keys" is only a **heuristic**:

- If queries frequently omit `status`, an index starting with `customerId, status, createdAtEpochMs` may not maintain a global time ordering across all statuses.
- If `status IN (...)` contains multiple values, each status may form a separate group of entries, requiring a merge/sort plan check.
- If a range predicate appears before another sort key, sort pushdown behavior can change.
- Index cardinality, selectivity, query frequency, and mutation cost matter as well.

Therefore, design indexes **for the real workload**, not from a universal formula.

## 6. Composite Indexes and the Prefix Key Rule

Index:

~~~text
(customerId, status, createdAtEpochMs DESC)
~~~

Scenarios:

| Predicate | Fit with Above Index | What to Verify |
| --- | --- | --- |
| `customerId = ?` | Has leading key | Does global time ordering across statuses need a sort? |
| `customerId = ? AND status = ?` | Matches equality prefix | Sort pushdown / spans |
| `status = ?` | Missing equality on leading key | Does optimizer pick another index or scan broadly? |
| `createdAtEpochMs >= ?` | Filters only the third key | Low chance of efficient use without prefix |
| `customerId = ? AND status IN (...)` | Multiple ranges/groups | Whether merge/sort occurs and how many entries are scanned |
| `customerId = ? AND status = ? AND createdAtEpochMs >= ?` | Has prefix and range | Range scan, ordering, limit |

Simply put: **the leading key dictates which predicates an index serves well**. Omitting the leading key typically widens the scan or causes the optimizer to choose a different index. Some optimizers have specialized optimizations, but you should never assume skip-scan or efficient lookups when prefixes are missing.

### 6.1. One Index Does Not Automatically Cover Every Query

If the second most common endpoint filters only on `customerId` and orders by time, you may need:

~~~sql
CREATE INDEX ix_orders_customer_created
ON `commerce`.`sales`.`orders`
(
    customerId,
    createdAtEpochMs DESC
);
~~~

This index serves use case B more cleanly, but also adds **write amplification**. Before creating it, measure how often B runs and confirm whether index A fails the SLO; do not create extra indexes merely out of a theoretical belief that every query needs its own index.

## 7. Key Ordering: Equality, Range, and Sorting

Consider use case D:

~~~sql
SELECT META(o).id AS id, o.createdAtEpochMs, o.total
FROM `commerce`.`sales`.`orders` AS o
WHERE o.customerId = $customerId
  AND o.createdAtEpochMs >= $fromEpochMs
ORDER BY o.createdAtEpochMs DESC
LIMIT 50;
~~~

A suitable index:

~~~sql
CREATE INDEX ix_orders_customer_created_total
ON `commerce`.`sales`.`orders`
(
    customerId,
    createdAtEpochMs DESC,
    total
);
~~~

Here:

- `customerId` is the equality prefix.
- `createdAtEpochMs` serves both the range predicate and the sort key.
- `total` is appended to support a covering projection.

Do not move `total` ahead of `createdAtEpochMs` simply because it appears in the SELECT list; doing so can break the useful sort order.

### 7.1. Range Predicate Before Another Sort Field

Query:

~~~sql
WHERE customerId = $customerId
  AND total >= $minTotal
ORDER BY createdAtEpochMs DESC
LIMIT 20
~~~

Two candidates:

~~~text
(customerId, total, createdAtEpochMs DESC)
(customerId, createdAtEpochMs DESC, total)
~~~

The first candidate narrows by the `total` range, but does not necessarily yield results globally sorted by `createdAtEpochMs` without an explicit sort. The second candidate scans in timestamp order and filters `total`, which is fast if 20 matches are found early—but if `total >= ?` is extremely selective/rare, it may scan many entries.

**Do not choose by slogan.** Use real cardinality, `EXPLAIN`, and latency/scan metrics for both common and rare `$minTotal` values.

## 8. Multi-Field ORDER BY and Tie-Breakers

If multiple orders share the same `createdAtEpochMs`, this query:

~~~sql
ORDER BY o.createdAtEpochMs DESC
LIMIT 20
~~~

may produce unstable ordering across rows with identical timestamps, causing duplicates or skipped items during pagination.

You can add a `orderSequence` that is unique within the context:

~~~sql
ORDER BY o.createdAtEpochMs DESC,
         o.orderSequence DESC
LIMIT 20;
~~~

Candidate index:

~~~sql
CREATE INDEX ix_orders_customer_created_seq
ON `commerce`.`sales`.`orders`
(
    customerId,
    createdAtEpochMs DESC,
    orderSequence DESC
);
~~~

The uniqueness of `orderSequence` must be guaranteed by the data model within the pagination scope. Otherwise, choose a truly unique tie-breaker.

### 8.1. ASC/DESC Direction and NULL/MISSING

Index key directions affect `ORDER BY` eligibility, especially when mixing ASC and DESC across multiple fields. When fields are missing or `NULL`, ordering and predicate matching can behave unexpectedly.

Recommendations:

- Standardize the schema so key sorting fields are always present.
- Use consistent data types, such as numeric epoch milliseconds.
- Inspect `EXPLAIN` to check whether an `Order` operator still appears.
- Test missing/null cases if the API could encounter such documents.

Never treat a `DESC` index as a guarantee that every `ORDER BY` will be pushed down.

## 9. `LIMIT` Reduces Cost Only When the Plan Leverages the Index

Top-N query:

~~~sql
SELECT META(o).id AS id, o.createdAtEpochMs
FROM `commerce`.`sales`.`orders` AS o
WHERE o.customerId = $customerId
ORDER BY o.createdAtEpochMs DESC
LIMIT 20;
~~~

If the index scans in the exact order and satisfies the predicates, the Query engine can stop after collecting N entries without processing the entire match set. However, if the query requires an out-of-index sort or a residual filter that cannot be pushed down early, `LIMIT 20` **does not mean only 20 entries are scanned**.

Check:

- Is there an `Order` operator or intermediate sort?
- Is `Limit` pushed down to the scan?
- How many entries does the index scan actually traverse?
- How many documents are `Fetch`ed?
- Is there post-fetch filtering?

**LIMIT is part of plan optimization, not magic that caps all work to N rows.**

## 10. OFFSET Pagination Can Be Expensive at Deep Pages

Example:

~~~sql
SELECT META(o).id AS id, o.createdAtEpochMs
FROM `commerce`.`sales`.`orders` AS o
WHERE o.customerId = $customerId
ORDER BY o.createdAtEpochMs DESC
LIMIT 20 OFFSET 20000;
~~~

Even with an index supporting the sort, skipping the first 20,000 entries can still require traversing far more than 20 rows. The deeper the page, the higher the total work.

If the use case allows, consider **keyset/cursor pagination**:

~~~sql
SELECT META(o).id AS id,
       o.createdAtEpochMs,
       o.orderSequence
FROM `commerce`.`sales`.`orders` AS o
WHERE o.customerId = $customerId
  AND (
       o.createdAtEpochMs < $lastCreatedAt
       OR (
           o.createdAtEpochMs = $lastCreatedAt
           AND o.orderSequence < $lastSequence
       )
  )
ORDER BY o.createdAtEpochMs DESC,
         o.orderSequence DESC
LIMIT 20;
~~~

Candidate index:

~~~sql
CREATE INDEX ix_orders_cursor
ON `commerce`.`sales`.`orders`
(
    customerId,
    createdAtEpochMs DESC,
    orderSequence DESC
);
~~~

Do not assume a predicate containing `OR` is always pushed down optimally. Verify with `EXPLAIN` and test deep cursors. Cursors must be bound to the same filter/sort and signed/protected if clients could tamper with them. Keyset pagination also does not automatically provide an immutable snapshot when data mutates between pages; define required consistency clearly.

## 11. What Is a Covering Index?

A **covering index** contains all the information required to execute a query without fetching full documents from the Data service. For example, a list screen only needs:

~~~text
id, status, createdAtEpochMs, total
~~~

Candidate index:

~~~sql
CREATE INDEX ix_orders_list_cover
ON `commerce`.`sales`.`orders`
(
    customerId,
    status,
    createdAtEpochMs DESC,
    total
);
~~~

Query:

~~~sql
SELECT META(o).id AS id,
       o.status,
       o.createdAtEpochMs,
       o.total
FROM `commerce`.`sales`.`orders` AS o
WHERE o.customerId = $customerId
  AND o.status = $status
ORDER BY o.createdAtEpochMs DESC
LIMIT 20;
~~~

With the right index, keyspace, and server version, `META().id` and the projected fields can be served directly from index entries. `EXPLAIN` will indicate whether the query is covered or still has a fetch operator.

### 11.1. Why Does `SELECT o.*` Usually Not Cover?

~~~sql
SELECT o.*
FROM `commerce`.`sales`.`orders` AS o
WHERE o.customerId = $customerId
  AND o.status = $status
ORDER BY o.createdAtEpochMs DESC
LIMIT 20;
~~~

If a document contains many fields beyond those in the index, the Query service generally needs to fetch full document content to return `o.*`. An index containing only a few fields cannot satisfy arbitrary full-document projections.

**Do not bloat an index with every JSON field just to "cover everything."** Wider indexes consume more disk and memory, increase write amplification, and make scans less efficient.

### 11.2. DTO Projection vs. Reading Full Entities

A repository finder returning a full `OrderDocument` may require mapper fields and type metadata. A DTO projection query selecting only `status` and `total` can shrink response bytes and enable a covering index.

Inspect the actual SQL++ generated by Spring Data projections—including any added type filters or field mappings—before designing the index.

## 12. Partial Indexes: Index Only Relevant Documents

If a collection holds multiple document types or only a small subset of states needs querying, a **partial index** can shrink index size and maintenance cost compared to indexing every document.

Example for orders with `docType="order"`:

~~~sql
CREATE INDEX ix_orders_paid_like
ON `commerce`.`sales`.`orders`
(
    customerId,
    status,
    createdAtEpochMs DESC
)
WHERE docType = "order";
~~~

Here the index stores only documents matching the partial predicate per server semantics. For the optimizer to safely consider the index, **the query must include a predicate provably matching/subsuming the index WHERE clause**:

~~~sql
SELECT META(o).id AS id, o.status, o.createdAtEpochMs
FROM `commerce`.`sales`.`orders` AS o
WHERE o.docType = "order"
  AND o.customerId = $customerId
  AND o.status = $status
ORDER BY o.createdAtEpochMs DESC
LIMIT 20;
~~~

Do not create a partial index, omit `docType` from the query, and expect the optimizer to somehow know every document is an order.

### 12.1. Partial Index by Status

If the workload predominantly reads PAID orders, consider:

~~~sql
CREATE INDEX ix_orders_paid_recent
ON `commerce`.`sales`.`orders`
(
    customerId,
    createdAtEpochMs DESC,
    total
)
WHERE status = "PAID"
  AND docType = "order";
~~~

Candidate query:

~~~sql
SELECT META(o).id AS id,
       o.createdAtEpochMs,
       o.total
FROM `commerce`.`sales`.`orders` AS o
WHERE o.docType = "order"
  AND o.status = "PAID"
  AND o.customerId = $customerId
ORDER BY o.createdAtEpochMs DESC
LIMIT 20;
~~~

**Be careful with parameterized status:** a query with `status = $status` can take arbitrary values; whether the optimizer proves it matches a fixed `status="PAID"` partial index depends on parameter binding/preparation and plan caching. Never optimize by interpolating raw user input directly into SQL strings. If you have both fixed and dynamic access patterns, inspect the plans and design explicit queries/indexes.

## 13. Indexes Do Not Automatically Include Documents with Missing Fields

In many cases, secondary indexes follow specific **MISSING** field semantics for indexed entries. If a query targets documents missing the leading index key, the existing index may not serve them as expected.

Determine:

- Are filter/sort fields mandatory across all documents?
- Do legacy entities have older schemas or missing fields?
- Can a normalized field or default value be used validly under business rules?
- Does the index expression use `IFMISSING`, `IFNULL`, or an equivalent, and does the query use the matching expression?

Do not blindly default missing numbers to `0` or strings to `""` if that distorts business ordering. Handle schema migrations and query semantics deliberately.

## 14. Functions on Fields Can Prevent Normal Index Usage

Suppose you perform case-insensitive email lookup:

~~~sql
WHERE LOWER(o.email) = LOWER($email)
~~~

A plain index on `email` cannot necessarily be used efficiently for `LOWER(email)`. Two options:

1. Store a normalized field, e.g., `emailNormalized`, and index it directly.
2. Create an **expression index** matching the query expression, if supported by your server version.

~~~sql
CREATE INDEX ix_customers_email_lower
ON `commerce`.`crm`.`customers`
(
    LOWER(email)
);
~~~

Query:

~~~sql
SELECT META(c).id AS id
FROM `commerce`.`crm`.`customers` AS c
WHERE LOWER(c.email) = LOWER($email);
~~~

**Always verify** expression matching, collation, and the query plan. Choose a persisted normalized field if you want to avoid runtime function evaluation during writes/queries or need business-specific Unicode case-folding rules. Email normalization has subtleties; do not treat `LOWER` as a universal canonicalizer for every identifier.

### 14.1. Date Parsing on Hot Predicates

If every query must parse a timestamp string into a number while filtering, index/key schemas may not align. A consistent numeric `createdAtEpochMs` field simplifies range queries and sorting.

However, migrations must verify that every document is backfilled; never convert types on only a subset of data and compare skewed results.

## 15. LIKE and Prefix Searches

A prefix query generally has a better chance of utilizing an index than an arbitrary substring search, depending on collation and optimizer behavior:

~~~sql
WHERE o.referenceCode LIKE "ORD-2026%"
~~~

Versus:

~~~sql
WHERE o.referenceCode LIKE "%2026%"
~~~

A leading wildcard typically makes B-tree prefix range scans ineffective. If you need contains or full-text search, consider the Search service or a dedicated search index instead of forcing a standard secondary index to handle everything.

Never assume every `LIKE` pattern pushes down: check `EXPLAIN` and test with parameterized inputs.

## 16. `IN`, `OR`, and Multiple Spans

Query:

~~~sql
WHERE o.customerId = $customerId
  AND o.status IN ["PAID", "SHIPPED"]
ORDER BY o.createdAtEpochMs DESC
LIMIT 20
~~~

If the index is:

~~~text
(customerId, status, createdAtEpochMs DESC)
~~~

each status may correspond to a separate group/range, requiring the global results to be merged/sorted by `createdAtEpochMs`. Never assume the Query engine reads only 20 index entries.

For an "any status, newest first" use case, an index like:

~~~text
(customerId, createdAtEpochMs DESC, status)
~~~

can preserve chronological order better, though `status` becomes a residual filter that might scan more entries. Measure across real status ratios, scanned row counts, and p95/p99.

### 16.1. Do Not Unroll OR Clauses via Unsafe String Concatenation

Use parameterized SQL++ or repository query bindings instead of concatenating user values into query strings. Query injection is a correctness and security risk, never an optimization.

## 17. Array Indexes for Array Element Predicates

An order may contain:

~~~json
{
  "customerId": "u-42",
  "status": "PAID",
  "tags": ["fragile", "express"],
  "createdAtEpochMs": 1795582800000
}
~~~

Finding orders with a specific tag:

~~~sql
SELECT META(o).id AS id
FROM `commerce`.`sales`.`orders` AS o
WHERE ANY tag IN o.tags SATISFIES tag = "express" END;
~~~

For frequent workloads like this, an **array index** can be suitable:

~~~sql
CREATE INDEX ix_orders_tags
ON `commerce`.`sales`.`orders`
(
    DISTINCT ARRAY tag FOR tag IN tags END
);
~~~

Array index syntax and matcher/optimizer support have version-specific constraints. Orders with many tags generate multiple index entries, increasing index footprint and write cost. If the query also filters by customer or sorts by time, evaluate compound array indexes and inspect the actual plan; do not tack on arbitrary fields assuming sort pushdown will automatically work.

## 18. A Primary Index Is Not the Answer for Production Queries

A primary index can assist ad-hoc queries or situations lacking a matching secondary index, but it does not turn a selective predicate over millions of documents into an efficient query.

A statement like:

~~~sql
SELECT o.*
FROM `commerce`.`sales`.`orders` AS o
WHERE o.customerId = "u-42";
~~~

if backed by a large primary scan, can place unnecessary load on the cluster.

For known production workloads, prefer **secondary indexes tailored to predicates and projections**, inspecting `EXPLAIN` instead of relying on a primary index by default. Do not drop a primary index used by other tooling without auditing dependencies; that is a separate operational change.

## 19. Using EXPLAIN to Verify Index Design

Run with the actual query shape and predicates:

~~~sql
EXPLAIN
SELECT META(o).id AS id,
       o.status,
       o.createdAtEpochMs,
       o.total
FROM `commerce`.`sales`.`orders` AS o
WHERE o.customerId = "u-42"
  AND o.status = "PAID"
ORDER BY o.createdAtEpochMs DESC
LIMIT 20;
~~~

In the plan, inspect the relevant operators (exact names vary by version):

- **IndexScan / IndexScan3:** which index is chosen, and are spans selective?
- **Covers / index projection:** are all returned fields present in the index?
- **Fetch:** is a full document fetch performed after the index scan?
- **Filter:** are any predicates applied only after scan/fetch?
- **Order:** must the Query engine re-sort results?
- **Limit / Offset:** can the scan stop early?
- **Estimated cost / cardinality:** how many rows does the optimizer estimate?

Do not see the right index name appear and immediately declare victory. An index that is selected yet scans millions of entries may still fail your target SLO.

### 19.1. Distinguishing IndexScan from Fetch

Conceptual execution flow:

~~~text
IndexScan(ix_orders_customer_status_created)
  -> Fetch(full documents)
  -> Order(createdAtEpochMs DESC)
  -> Limit(20)
~~~

This is an **illustrative sketch**, not actual `EXPLAIN` JSON output. Evaluate whether `Fetch` and `Order` can be reduced via covering indexes, query projections, and key ordering, while checking the maintenance cost of wider indexes.

### 19.2. Plans Can Change Across Versions and Statistics

The optimizer can choose a different plan when data volume, statistics, index state, or server version changes. Do not treat a plan snapshot in documentation as a permanent guarantee. If a plan regresses, inspect query structure, index definitions, and statistics updates supported in your version.

## 20. From EXPLAIN to Runtime Profiles and Metrics

`EXPLAIN` describes the intended plan; actual runtime latency also depends on key distribution, CPU, I/O, and queueing. When deeper insight is needed, use query profiling/metrics supported by your current server or SDK version.

Measure:

| Metric | Meaning |
| --- | --- |
| Query p50/p95/p99 | Latency experience under load and tail behavior |
| Index scan entries | How many index entries the query evaluates |
| Returned rows | Actual rows returned |
| Fetch count/bytes | Cost of retrieving documents from the Data service |
| Query CPU/service time | Bottlenecks in the Query service |
| Index CPU/scan latency | Bottlenecks in the Index service |
| Data service read ops | Load induced by fetches/KV |
| Network response bytes | Bandwidth saved by projections |
| Timeout/error rate | Stability of the new index under load |
| Write latency | Cost of extra indexes on mutations |

**Scanned entries / returned rows** is a useful signal for scan amplification, though exact metric reporting varies by operator and version; do not assume every index API exposes identical metric names.

## 21. Measure a Baseline Before Adding More Indexes

Do not optimize simply because a query took 150 ms in a single manual run. A meaningful baseline records:

~~~text
Use case: 20 most recent PAID orders for a customer
Query: parameterized SQL++ by customerId/status
Dataset: 5 million orders, known size distribution
Current indexes: names and DDL
Load: 100, 300, 600 requests/s
Consistency: NOT_BOUNDED or REQUEST_PLUS per contract
Result count: <=20
Measurement: warm-up + steady state
Metrics: p50/p95/p99, goodput, errors,
         scanned/returned rows, fetch, bytes, CPU
Run ID: baseline-orders-recent
~~~

This is a **template**, not measured data. After optimizing, hold dataset, key distribution, server topology, query semantics, consistency, and load constant.

### 21.1. Do Not Compare Queries with Different Functionality

Query A returns 20 rows with 4 fields; query B returns 20 full `SELECT *` entities. If B is slower, the difference may stem from payload size and mapping, not merely index selection.

A valid improvement preserves required business fields and auth/tenant filters, or explicitly documents any contract change.

## 22. Choose Indexes by Frequency and Selectivity

Consider three queries:

~~~text
Q1  70% traffic: customerId + status, recent 20
Q2  20% traffic: customerId, recent 20
Q3  10% traffic: status, recent 100
~~~

Candidates:

~~~text
I1 (customerId, status, createdAtEpochMs DESC)
I2 (customerId, createdAtEpochMs DESC)
I3 (status, createdAtEpochMs DESC)
~~~

You do not necessarily need to build all three. Ask:

1. What is the SLO for each query?
2. Is Q2 fast enough on I1 with real data?
3. Does Q3 have enough frequency/selectivity to justify I3?
4. How does each index affect mutation latency, storage, and memory?
5. Is an index nearly redundant with another index?
6. Can the query be rewritten or served by KV ID lookup instead of SQL++?

An **index portfolio** is a system-wide optimization problem, not habitually creating one index per query.

## 23. How Spring Data Derived Queries Affect Actual SQL++

Entity example:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("sales")
@Collection("orders")
public class OrderDocument {

    @Id
    private String id;

    private String customerId;
    private String status;
    private Long createdAtEpochMs;
    private Long total;

    protected OrderDocument() {
    }

    public String getId() { return id; }
    public String getCustomerId() { return customerId; }
    public String getStatus() { return status; }
    public Long getCreatedAtEpochMs() { return createdAtEpochMs; }
    public Long getTotal() { return total; }
}
~~~

Repository:

~~~java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.domain.Pageable;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {

    List<OrderDocument> findByCustomerIdAndStatus(
            String customerId,
            String status,
            Pageable pageable
    );
}
~~~

Calling with sort/paging:

~~~java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

var page = PageRequest.of(
        0, 20,
        Sort.by(Sort.Direction.DESC, "createdAtEpochMs")
);

var orders = repository.findByCustomerIdAndStatus(
        "u-42", "PAID", page
);
~~~

Derived query syntax, sorting, and return types should be checked against your Spring Data release. The key point is that **the index must match the actual SQL++ generated**, including mapped field names, type filters, pagination, and sorting.

### 23.1. Do Not Guess SQL++ from the Method Name

When optimizing:

- Enable query logging/observability in a test environment as supported by your version.
- Confirm the exact statement and parameter bindings.
- Run `EXPLAIN` on that generated statement.
- Reconcile field mappings (Java property vs. JSON field).
- Check any type discriminator predicates added by the mapper.
- Check whether `Page`/count queries issue extra queries beyond the main `SELECT`.

An index that optimizes the `SELECT` while a pagination count query still scans broadly can keep the endpoint slow. If you only need "is there a next page?", consider `Slice` or cursor pagination as supported by your API/version.

## 24. Mapping Type Filters and Partial Indexes

Spring Data Couchbase typically uses type metadata/discriminators to distinguish entities; in some query paths, the framework adds a type-filter predicate automatically. If a partial index filters only on an application-added `docType="order"` while generated SQL++ filters on a different type metadata field, the optimizer cannot deduce that the two conditions are equivalent.

Options:

1. Design indexes matching the real predicates emitted by Spring Data.
2. Consistently use `docType` in both entities and queries where business logic needs it.
3. Verify `@Query`, derived methods, and type discriminators for your specific version.
4. Never strip or alter type metadata just to make a query "faster" if it breaks entity mapping.

This illustrates why you should inspect the **actual SQL++**, not just the Java method signature.

## 25. `@Query` and Intentional Projections

When derived queries are difficult to control or require custom projections, Spring Data Couchbase supports `@Query` in compatible versions.

A pattern may use Spring Data SpEL variables:

~~~java
import java.util.List;
import org.springframework.data.couchbase.repository.Query;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderQueryRepository
        extends CouchbaseRepository<OrderDocument, String> {

    @Query(
        "#{#n1ql.selectEntity} WHERE #{#n1ql.filter} " +
        "AND customerId = $1 AND status = $2 " +
        "ORDER BY createdAtEpochMs DESC LIMIT 20"
    )
    List<OrderDocument> recentByCustomerAndStatus(
            String customerId, String status);
}
~~~

This snippet **illustrates** entity SELECT generation and type filtering; it does not claim the query is automatically covered or fetch-free. `selectEntity` usually requires full entity fields. Always verify SpEL placeholders, generated query output, and your exact library version.

For narrow projections, you can execute SQL++ directly via SDK `Cluster.query`, map to a contract DTO, and use named parameters. Never concatenate user input strings into SQL++.

## 26. SDK SQL++ with Parameter Binding

Example:

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryOptions;
import com.couchbase.client.java.query.QueryScanConsistency;

public final class RecentOrderQuery {

    private final Cluster cluster;

    public RecentOrderQuery(Cluster cluster) {
        this.cluster = cluster;
    }

    public java.util.List<JsonObject> findRecent(
            String customerId,
            String status) {

        String sql = """
                SELECT META(o).id AS id,
                       o.status,
                       o.createdAtEpochMs,
                       o.total
                FROM `commerce`.`sales`.`orders` AS o
                WHERE o.customerId = $customerId
                  AND o.status = $status
                ORDER BY o.createdAtEpochMs DESC
                LIMIT 20
                """;

        var result = cluster.query(
                sql,
                QueryOptions.queryOptions()
                        .parameters(
                                JsonObject.create()
                                        .put("customerId", customerId)
                                        .put("status", status))
                        .scanConsistency(QueryScanConsistency.REQUEST_PLUS)
        );

        return result.rowsAsObject();
    }
}
~~~

**Note:** `REQUEST_PLUS` is shown for use cases whose contract requires waiting for index updates. It can add latency and is unnecessary for every history screen. Benchmarks must compare matching consistency requirements; use default/`NOT_BOUNDED` when business rules allow and measure its cost accordingly.

### 26.1. SQL Strings and Scope

The example qualifies bucket/scope/collection explicitly. With different query contexts and namespaces, SQL++ references can be shorter; always verify the actual resolution path and RBAC permissions.

## 27. Query Scan Consistency and Index Lag

The SQL++ Query service relies on the Index service; KV mutations are indexed asynchronously. Common consistency modes:

- `NOT_BOUNDED`: does not wait for index scans to catch up to the latest mutations at request time.
- `REQUEST_PLUS`: requires index freshness per contract at query start, which may wait for indexing.
- Token-based consistency: constrains the index scan to reflect specific known mutations, where supported by the SDK/API.

**Do not drop required consistency just to lower p99** if an endpoint requires read-after-write. Conversely, do not apply `REQUEST_PLUS` to every query thinking it makes indexes "faster"; it is a **data freshness** setting, not an index-geometry optimization.

When the document key is known, use KV GET where appropriate to avoid unnecessary index visibility dependencies.

## 28. Indexes Increase Write Costs

Every index added to a collection can generate extra work when documents are inserted, updated, deleted, or expired, depending on indexed fields and engine behavior. A wide covering index consumes additional disk, memory, and Index service resources.

Trade-off table:

| Read Optimization | Potential Cost |
| --- | --- |
| Narrow composite index | Extra entry maintenance on writes |
| Wide covering index | Larger index size, higher resource usage |
| Partial index | Smaller index, but queries must match predicate |
| Expression index | Expression computation/maintenance and storage |
| Array index | Multiple index entries per array elements |
| Multiple overlapping indexes | Write amplification and operational overhead |
| Index replicas/partitioning | Resource, topology, and version-specific behavior |

Therefore, evaluate **write p95/p99, mutation throughput, index memory/disk, and mutation backlog**, not just query p50.

### 28.1. Measure Write Speed After Adding Indexes

If a service has 80% GETs and 20% UPSERTs, a new index might improve query latency while slowing down a subset of writes. Run a representative mixed workload, not an isolated SELECT-only benchmark.

## 29. Index Build and Rollout in Production

An index change has its own lifecycle:

~~~mermaid
flowchart TD
    A["Lock query and baseline"] --> B["Author DDL / permissions"]
    B --> C["Build on production-like staging"]
    C --> D["EXPLAIN + correctness tests"]
    D --> E["Load test reads and writes"]
    E --> F{"Meets SLO and resource budget?"}
    F -- "No" --> G["Adjust index/SQL"]
    F -- "Yes" --> H["Observed production rollout"]
    H --> I["Verify index online and plan"]
    I --> J["Evaluate dropping old index if safe"]
~~~

Building indexes on large datasets can consume significant CPU/I/O and raise Index service load. You should:

1. Coordinate and communicate with operations.
2. Estimate capacity and build duration.
3. Use deferred build / batch build features when supported by your version and workflow.
4. Monitor index build progress until online.
5. Deploy dependent application changes only after the index is ready.
6. Monitor p95/p99, errors, and Index/Data resource usage post-rollout.
7. Never drop an old index until proving no queries still depend on it.

**Never run `DROP INDEX` or create dozens of experimental indexes directly in production.**

## 30. Use Index Hints Only After Understanding the Optimizer

Some SQL++ versions support hints like `USE INDEX` to guide the optimizer toward a specific index.

Hints can be useful when:

- The optimizer selects an unexpected index despite accurate statistics and DDL.
- A temporary workaround is needed for a critical query.
- Benchmark evidence exists and predicate/index tuning has already been explored.

However, hints carry risk: as data, schemas, indexes, or server versions evolve, a forced plan can become suboptimal. Do not use hints as a "first fix" ahead of `EXPLAIN`, query rewrites, and statistics/index health checks.

### 30.1. Updating Statistics Is Not a Cure-All

Some Couchbase versions provide optimizer statistics and corresponding management commands. They can improve cardinality estimates, but cannot fix an index missing a leading key or a query lacking sargable predicates.

Verify syntax for your version and re-measure before drawing conclusions. Do not run statistics collection on a heavily loaded cluster without understanding the operational cost.

## 31. Verify Result Correctness Before Measuring Speed

Index optimization must **preserve the exact result set and business ordering**.

Tests should cover:

1. Customer with no orders: empty result.
2. Customer with multiple statuses: accurate filtering.
3. Two orders sharing `createdAt`: deterministic tie-breaker.
4. NULL/MISSING sort fields (if permitted by schema).
5. `status IN` multiple values: accurate global sort.
6. Customer in another tenant: never leaked.
7. Newly written document queried immediately: matches consistency contract.
8. Deep pagination: no unexpected gaps or duplicates when data is stable.
9. Spring Data entity type filter: does not omit valid documents.
10. Index offline: follows designed error/fallback behavior.

Create a **small test dataset with deterministic expected ordering** and run query variants against it. Never rely solely on performance tests to verify correctness.

## 32. Integration Testing Indexes and SQL++

An isolated integration test can follow:

~~~text
Arrange
  - Provision test bucket/scope/collection.
  - Provision required index.
  - Wait for index to come online.
  - Write known dataset: customer, status, timestamp, total.

Act
  - Execute parameterized query.
  - Use scan consistency appropriate for testing newly written data.

Assert
  - Exact row IDs, fields, and ORDER BY.
  - Correct LIMIT.
  - No leakage from other tenants/statuses.
  - Inspect EXPLAIN plan if needed.

Cleanup
  - Delete test documents and isolated test resources safely.
~~~

When testing `EXPLAIN`, avoid byte-for-byte assertions on the full JSON plan: plans can shift across versions/optimizers. For regression guards, assert key properties—such as index name, absence of primary scan, and absence of unexpected fetch/order operators—and review during version upgrades.

## 33. Before/After Benchmarking: Three Performance Axes

The previous lesson emphasized baselining **latency, throughput, and data transferred**; when evaluating indexes, also track scan/fetch counts and write amplification.

| Metric | Baseline | Candidate |
| --- | --- | --- |
| Query p50/p95/p99 | Measured under equivalent load | Re-measured |
| Goodput query req/s | Useful queries/s | Useful queries/s |
| Unexpected errors/timeouts | Clearly classified | Clearly classified |
| Index entries scanned | From profile/metrics | Compare vs. baseline |
| Document fetch count | From plan/metrics | Check for reduction |
| Response bytes | Same projection | Compare under same contract |
| Query/Index CPU/memory | Before index | After index |
| Index disk/footprint | Before | After |
| KV write p95/p99 | Before | After |
| Write throughput | Before | After |

**Hypothetical** example numbers, not an actual benchmark:

| Metric | Unoptimized | After Covering Index |
| --- | ---: | ---: |
| Query p95 | 170 ms | 38 ms |
| Query p99 | 350 ms | 85 ms |
| Scan entries/query | 25,000 | 70 |
| Fetch docs/query | 2,000 | 0 |
| Additional index footprint | 0 | 1.2 GiB |
| Write p95 | 18 ms | 21 ms |

If these were real results, you would weigh the read gains against index/write costs and resource footprint. Reporting only that p95 dropped while ignoring a write regression is incomplete.

## 34. Diagnosing Common Scenarios

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| Customer filter query is very slow | No index leading with `customerId` | `EXPLAIN`, spans |
| Right index used, yet still sorts | Key order doesn't match ORDER BY; multiple ranges | `Order` operator, query predicates |
| LIMIT 20 still scans many entries | Residual filter or sorting | Scan/fetch/limit pushdown |
| `SELECT *` query fetches heavily | Index does not cover entity fields | Projection/covering, index width |
| Partial index not selected | Query does not subsume index WHERE | Inspect actual predicates |
| `LOWER(email)` query is slow | Plain email index doesn't match expression | Expression/normalized index |
| `status IN` top 20 is slow | Multiple spans, merge/sort | Adjust index strategy to workload |
| Deep OFFSET page is slow | Skipping many rows | Keyset pagination |
| Derived query differs from hand-written SQL | Mapping, type filter, sort/page differences | Log generated query |
| Query misses newly written data | Insufficient index consistency | `REQUEST_PLUS` / token semantics |
| Query fails after index creation | Index not yet online, permissions/schema | Index status, Query plan |
| Write p99 rises after adding index | Write amplification, Index service load | Mixed workload benchmark |
| Index size grows too rapidly | Wide covering fields, array entries, duplicates | Review definitions/footprint |
| Optimizer picks unexpected index | Statistics, selectivity, version | EXPLAIN/profile, update stats appropriately |
| No improvement despite good index | Bottleneck in app/network/DTO | End-to-end trace |
| GET by ID is using SQL++ | Wrong access path | Use KV `repository.findById` / SDK `get` |

### 34.1. Decision Tree

~~~mermaid
flowchart TD
    A["SQL++ WHERE/ORDER BY is slow"] --> B{"Exact document ID known?"}
    B -- "Yes" --> C["Prefer KV get/findById"]
    B -- "No" --> D["Run EXPLAIN"]
    D --> E{"Index has matching leading predicate?"}
    E -- "No" --> F["Design composite/partial index"]
    E -- "Yes" --> G{"Extra Sort/Fetch/broad scan?"}
    G -- "Yes" --> H["Review order, covering, range, and projection"]
    G -- "No" --> I["Check Query/Index resources + app mapping"]
    F --> J["Benchmark reads + writes + consistency"]
    H --> J
    I --> J
~~~

## 35. Practice Exercise: Order System

The application has:

~~~text
commerce.sales.orders
commerce.sales.invoices
commerce.checkout.carts
~~~

Queries:

- Q1: 20 most recent PAID orders for a customer.
- Q2: 20 most recent orders for a customer, regardless of status.
- Q3: 100 most recent PAID orders system-wide.
- Q4: Top 20 orders with `total >= threshold`, sorted by creation date.
- Q5: Filter by `LOWER(email)`.
- Q6: Find order by document ID.
- Q7: Cursor-based history pagination.
- Q8: Filter orders containing tag `express`.

**Questions:**

1. Why should Q6 use KV instead of creating a GSI on `META().id`?
2. Propose a composite index for Q1; analyze leading equality keys and sort key.
3. Why might Q2 not be optimally served by Q1's index?
4. Why can `status IN [...]` defeat the sort advantage of an index starting with `status`?
5. Compare `(customerId, total, createdAt)` vs. `(customerId, createdAt, total)` for Q4.
6. When should `total` be added to a covering index? When should it not?
7. Why does a partial index require the corresponding predicate in the query?
8. Should Q5 use an expression index or a normalized field, and what are the trade-offs?
9. What tie-breaker does Q7 need to avoid ambiguous pagination?
10. For Q8, what write costs can an array index introduce?
11. Why does `LIMIT 20` not automatically mean scanning only 20 entries?
12. How would you use `EXPLAIN` to verify index name, spans, Fetch, Order, and Limit?
13. Design a before/after baseline measuring p95/p99 + scan/fetch + write p95 when adding an index.
14. If a new index speeds up queries yet slows order updates by 30%, what should you investigate?
15. If a repository query returns full entities, why might an index covering a few fields still not eliminate Fetch?

**Guidance:** understand each query by its predicates, sort, projection, and selectivity. Invest in indexes based on workload and SLOs, inspect plans, and measure reads, writes, and consistency together—never index a field just because it appears in `SELECT`.

## 36. Production Checklist

- [ ] Clearly distinguish which use cases have a document ID vs. require query predicates.
- [ ] Inspect actual SQL++ from repository/template/SDK, not just method names.
- [ ] Verify bucket/scope/collection and type filters.
- [ ] Classify equality, range, IN/OR, and sort fields.
- [ ] Composite indexes lead with keys serving frequent queries.
- [ ] Multi-field ORDER BY includes a stable tie-breaker when paginating.
- [ ] Verify DESC/ASC direction, null/missing handling, and sort data types.
- [ ] Evaluate LIMIT/OFFSET against actual scan volume.
- [ ] Consider cursor pagination for deep pages.
- [ ] Covering indexes only include fields whose read benefit justifies the cost.
- [ ] Partial indexes have matching query predicates.
- [ ] Expression/array indexes used strictly where needed and supported by version.
- [ ] Primary indexes are not treated as the default production strategy.
- [ ] EXPLAIN confirms appropriate index, spans, Fetch, Order, and Limit.
- [ ] Runtime profiles/metrics collected, not just EXPLAIN.
- [ ] Cardinality/selectivity verified on representative data.
- [ ] Consistency matches business contract during benchmarks.
- [ ] CAS/TTL/security filters never removed just for speed.
- [ ] Measure read p50/p95/p99, throughput, errors, and bytes.
- [ ] Measure write p95/p99, index footprint, and Index service load.
- [ ] Audit for duplicate or unneeded indexes.
- [ ] Staging index build, rollout plan, online verification, and rollback ready.
- [ ] Never DROP an index in use without dependency checks.
- [ ] Query parameters safely bound, never concatenated into SQL strings.
- [ ] Correctness, sort order, pagination, and tenant isolation tested.
- [ ] Regression tests for generated queries/mappings across Spring Data/Server upgrades.
- [ ] Baseline, run ID, and config archived, and candidates compared on the same workload.

## 37. Summary

Optimizing SQL++ indexes in **Spring Data Couchbase** starts with **real filtering predicates and sorting orders**, not adding indexes for every field. A well-designed composite index typically pairs equality prefixes with sort/range keys; covering indexes can eliminate fetches, partial indexes narrow the indexed subset, and expression/array indexes handle specialized predicates.

Yet key ordering is only a hypothesis for the query plan: `IN`, ranges, multi-field `ORDER BY`, `LIMIT/OFFSET`, projections, missing fields, and Spring Data generated SQL++ can all shift execution. Therefore, use **EXPLAIN + real runtime measurements** to verify index scans, sorts, fetches, latency, and throughput.

Ultimately, a good index balances **fast reads**, **acceptable write overhead**, **required data freshness**, **index footprint**, and **operability**. By designing around access patterns, running before/after benchmarks, and rolling out changes carefully, you can achieve stable SQL++ performance while preserving metadata, CAS, TTL, and application consistency.
