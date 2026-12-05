# OFFSET and LIMIT as Data Volume Grows

In **Spring Data Couchbase**, a query fetching a page of data often looks like `LIMIT 20 OFFSET 0`. This is clear and convenient for tables with "Previous / Next Page" buttons. However, as the dataset grows to hundreds of thousands or millions of documents, a very deep page such as `LIMIT 20 OFFSET 1000000` can be far more expensive than the first page, even though the result contains at most 20 rows.

This lesson belongs to the **Projections and Pagination** chapter of the **SPRING_DATA_COUCHBASE** module, in the context of building a Couchbase access layer using document mapping, repositories, `CouchbaseTemplate`, SQL++ queries, indexes, and reactive APIs. We will distinguish **the number of rows returned** from **the number of rows the system must examine before returning results**, and then pick the right technique for deep pagination.

Key objectives:

1. Understand precisely how `LIMIT` and `OFFSET` operate in a SQL++ query with `ORDER BY`.
2. Estimate why cost grows with page depth and when indexes help reduce it.
3. Combine `Pageable`/`PageRequest` with Spring Data Couchbase repositories without emitting duplicate SQL++ clauses.
4. Use `EXPLAIN` and query profiling to inspect scan, sort, fetch, and pagination pushdown steps.
5. Switch from offset to keyset/cursor pagination when the product only needs sequential reading or "Load more."
6. Ensure ordering with a tiebreaker key, and handle concurrent changes, `NULL`/`MISSING`, TTL, and index freshness.
7. Design safe API limits, test cases, and operational metrics as data grows.

## 1. A practical example

Suppose bucket `shop`, scope `crm`, collection `customers` holds documents like:

~~~json
{
  "fullName": "Tran Minh",
  "email": "minh@example.test",
  "active": true,
  "createdAt": "2026-11-20T08:15:00.000Z",
  "tenantId": "tenant-01"
}
~~~

The document key is `customer::42`, stored in Couchbase metadata. An admin screen wants to display at most 20 active customers, newest first:

~~~sql
SELECT META(c).id AS id,
       c.fullName AS fullName,
       c.email AS email,
       c.createdAt AS createdAt
FROM `shop`.`crm`.`customers` AS c
WHERE c.active = TRUE
  AND c.tenantId = "tenant-01"
ORDER BY c.createdAt DESC, META(c).id DESC
LIMIT 20 OFFSET 0;
~~~

`LIMIT 20` caps how many rows are returned. `OFFSET 0` skips 0 leading rows in the **ordered result**. For subsequent pages, the application increases `OFFSET`.

Example with page size 20:

| UI page (1-based) | Spring Data page (0-based) | `OFFSET` | `LIMIT` |
| ---: | ---: | ---: | ---: |
| 1 | 0 | 0 | 20 |
| 2 | 1 | 20 | 20 |
| 11 | 10 | 200 | 20 |
| 1,001 | 1,000 | 20,000 | 20 |
| 50,001 | 50,000 | 1,000,000 | 20 |

Formula:

\[
\text{offset} = \text{pageNumber} \times \text{pageSize}
\]

With `pageNumber` equal to 50,000 and `pageSize` equal to 20, the offset is 1,000,000. The API still receives only 20 rows, yet to pick them, the query may have to traverse many preceding rows.

**Note:** "May have to process `offset + limit` rows" is a common mental model of cost, **not a claim that every SQL++ query reads every skipped document in full**. Couchbase can use secondary indexes, push `LIMIT/OFFSET` down to the Index Service, or apply other optimizations; the number of scanned index entries, body fetches, and sort work depend on the execution plan.

## 2. What do `LIMIT` and `OFFSET` actually do?

A simple query:

~~~sql
SELECT META(c).id AS id,
       c.fullName AS fullName
FROM `shop`.`crm`.`customers` AS c
WHERE c.active = TRUE
ORDER BY c.fullName ASC, META(c).id ASC
LIMIT 3 OFFSET 4;
~~~

Suppose the output of `WHERE` and `ORDER BY` is:

~~~text
Position 0: An    / customer::101
Position 1: An    / customer::102
Position 2: Binh  / customer::103
Position 3: Chi   / customer::104
Position 4: Dung  / customer::105
Position 5: Ha    / customer::106
Position 6: Minh  / customer::107
Position 7: Nam   / customer::108
~~~

The query skips the first four positions and returns up to the next three rows:

~~~text
Dung / customer::105
Ha   / customer::106
Minh / customer::107
~~~

Three fundamentals:

- `WHERE` selects qualifying rows.
- `ORDER BY` establishes the order used for slicing pages.
- `OFFSET` skips the prefix; `LIMIT` caps what is returned.

At the final output, `LIMIT 3` does not mean every preceding operator touched only three rows. If the query has `JOIN`, `UNNEST`, `GROUP BY`, `DISTINCT`, or a materializing sort, the final row limit can occur after expensive intermediate stages.

### What if there is no `ORDER BY`?

~~~sql
SELECT META(c).id AS id
FROM `shop`.`crm`.`customers` AS c
WHERE c.active = TRUE
LIMIT 20 OFFSET 20;
~~~

SQL++ **makes no row-order guarantee** without `ORDER BY`. Index-scan order or parallel execution order is not a business ordering. Thus there is no basis to say page 1 and page 2 are two consecutive slices of a stable sequence.

Even with `ORDER BY c.fullName`, multiple documents sharing the same name have an unspecified order among themselves. Add a unique tiebreaker key, such as:

~~~sql
ORDER BY c.fullName ASC, META(c).id ASC
~~~

This is an essential condition for reproducible pagination when the dataset does not change. It **does not prevent positions from shifting when data mutates between two reads**.

## 3. Why are deep pages usually more expensive?

Picture a list of 2 million customers with a fixed search order:

~~~text
First page:
  Skip 0 rows         -> return 20 rows.

Page 1,001:
  Skip 20,000 rows    -> return 20 rows.

Page 50,001:
  Skip 1,000,000 rows -> return 20 rows.
~~~

Even when an index is already sorted by the target field, the system must still locate the exact starting position in the ordered result. Without a direct way to seek to the key of the first row on a deep page, the work of stepping past preceding results can scale with the offset.

Costs to distinguish:

| Cost type | What can happen as offset grows? |
| --- | --- |
| Index scan | May have to traverse many index entries to skip leading rows |
| Sort | Must establish ordering; if not backed by index order, an expensive sort operator can occur |
| Document fetch | May have to read bodies for rows not covered by the index; fetch count depends on the plan |
| Query Service | May have to process many intermediate rows before slicing the result |
| Network | Final payload may still be only 20 rows; it does not reflect all server resources spent |
| Latency | Can increase with page depth, predicate selectivity, and system load |
| COUNT | If returning `Page<T>`, an extra total-count query may run; independent of OFFSET cost |

**Do not equate** scanning many index entries with transferring many document bodies to the application. Index-only/covering queries can avoid body fetches, yet still evaluate ordering and page position.

### Two examples to avoid wrong conclusions

**Case A:** There is a suitable secondary index, the query is covered by the index, and the ordering matches the index. Couchbase can handle most of the work in the Index Service and send little data to the Query Service. Even so, a deep offset may still need to walk a large span of the index.

**Case B:** The query selects many unindexed fields, sorts by an expression mismatched with the index, and joins data. The Query Service may have to fetch and sort large intermediate datasets; deep offsets become much costlier.

Actual numbers must come from `EXPLAIN` and query profiling, not be inferred from `LIMIT 20`.

## 4. Pagination via Spring Data `Pageable`

`Pageable` is Spring Data's pagination request; `PageRequest` is a common implementation:

~~~java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

Pageable request = PageRequest.of(
        10,
        20,
        Sort.by(Sort.Order.desc("createdAt"),
                Sort.Order.asc("id"))
);
~~~

`PageRequest.of(10, 20, ...)` requests zero-based page 10—meaning UI page 11, at offset 200.

Commonly used APIs:

~~~java
int page = request.getPageNumber();   // 10
int size = request.getPageSize();      // 20
long offset = request.getOffset();     // 200L
Sort sort = request.getSort();         // createdAt DESC, id ASC
~~~

The `long` return type of `getOffset()` matters: computing an offset by multiplying two `int` values first can overflow. Even when the arithmetic is safe, the application should still enforce a deep-page limit aligned with business needs.

### Illustrative entity and repository

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;
import org.springframework.data.couchbase.core.mapping.Collection;

@Document
@Scope("crm")
@Collection("customers")
public class Customer {
    @Id
    private String id;

    private String fullName;
    private String email;
    private boolean active;
    private String createdAt;

    // Constructor and accessors matching project mapping.
}
~~~

~~~java
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;

public interface CustomerRepository
        extends CouchbaseRepository<Customer, String> {

    Page<Customer> findByActiveTrue(Pageable pageable);

    Slice<Customer> findByActive(boolean active, Pageable pageable);
}
~~~

Spring Data Couchbase can translate `Pageable` into SQL++ pagination on supported repository paths. Distinguish:

- `Page<Customer>` includes total metadata such as `getTotalElements()` and `getTotalPages()`; the framework may need to run a count query.
- `Slice<Customer>` provides `hasNext()` without needing a set-wide total, usually by fetching one extra row.
- **Neither Page nor Slice eliminates offset cost** when navigating by deep page numbers.
- `Sort.by("id")` uses the entity property name; when `id` maps via `@Id` to the document key, check whether the generated SQL++ actually uses `META(c).id`. If unsure, use explicit custom SQL++.

### `@Query` with `Pageable`: avoid two pagination sources

Entity query example:

~~~java
import org.springframework.data.couchbase.repository.Query;

@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} AND active = $1")
Page<Customer> findActiveCustomers(boolean active, Pageable pageable);
~~~

For inline queries with a `Pageable`/`Sort` parameter, Spring Data Couchbase can **append** `ORDER BY`, `LIMIT`, and `OFFSET` automatically. Do not hardcode those clauses and also pass `Pageable`, as appending clauses twice risks invalid query syntax.

If you need precise control over sorting by `META().id`, use a custom repository/SDK query and **manage pagination completely in one place**, instead of expecting an arbitrary property in `Sort` to translate into an arbitrary SQL++ expression.

## 5. SQL++ with limit and offset parameters in the Java SDK

For custom queries, use parameters to pass values:

~~~sql
SELECT META(c).id AS id,
       c.fullName AS fullName,
       c.email AS email
FROM `shop`.`crm`.`customers` AS c
WHERE c.active = $active
  AND c.tenantId = $tenantId
ORDER BY c.createdAt DESC, META(c).id DESC
LIMIT $limit OFFSET $offset;
~~~

Java example:

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryResult;
import java.util.List;

import static com.couchbase.client.java.query.QueryOptions.queryOptions;

public record CustomerCard(String id, String fullName, String email) {}

// Illustrative method inside a service/custom repository holding Cluster.
public List<CustomerCard> loadPage(
        Cluster cluster,
        String tenantId,
        int page,
        int size) {

    if (page < 0 || size < 1 || size > 100) {
        throw new IllegalArgumentException("Invalid pagination");
    }

    long offset = Math.multiplyExact((long) page, (long) size);

    if (offset > 10_000) {
        throw new IllegalArgumentException(
                "Page too deep; use cursor pagination");
    }

    String statement = """
        SELECT META(c).id AS id,
               c.fullName AS fullName,
               c.email AS email
        FROM `shop`.`crm`.`customers` AS c
        WHERE c.active = TRUE
          AND c.tenantId = $tenantId
        ORDER BY c.createdAt DESC, META(c).id DESC
        LIMIT $limit OFFSET $offset
        """;

    JsonObject params = JsonObject.create()
            .put("tenantId", tenantId)
            .put("limit", size)
            .put("offset", offset);

    QueryResult result = cluster.query(
            statement,
            queryOptions().parameters(params));

    return result.rowsAsObject().stream()
            .map(row -> new CustomerCard(
                    row.getString("id"),
                    row.getString("fullName"),
                    row.getString("email")))
            .toList();
}
~~~

Note the design choices:

1. `size` is bounded to keep a single request from returning hundreds of thousands of documents.
2. `offset` is computed as a `long` and has an illustrative product cap of `10_000`. That is an **example policy**, not a SQL++ or Couchbase Server limit.
3. `tenantId`, `limit`, and `offset` are bound as **values**. Bucket/scope/collection identifiers and `ORDER BY` expressions must come from trusted configuration/allowlists, never concatenated from arbitrary user input into SQL++.
4. `SELECT` picks only ID, name, and email to shrink the payload; the document key comes from `META(c).id`.
5. `createdAt` is used for sorting even when omitted from the returned payload; later, cursor pagination must fetch sort values to build cursors.
6. `rowsAsObject()` fits because result rows from `SELECT ... AS ...` are JSON objects. With `SELECT RAW` returning scalars, pick a scalar decoding API instead.

The snippet focuses on a single numbered page. In production integration, also manage timeouts, server errors, access control, query consistency, and query monitoring.

## 6. What indexes can optimize and what they cannot solve alone

Secondary indexes help Couchbase locate documents by predicate and can support ordering. Example candidate index:

~~~sql
CREATE INDEX ix_customers_active_created
ON `shop`.`crm`.`customers` (active, createdAt DESC);
~~~

With the query:

~~~sql
SELECT META(c).id AS id,
       c.fullName AS fullName,
       c.email AS email
FROM `shop`.`crm`.`customers` AS c
WHERE c.active = TRUE
ORDER BY c.createdAt DESC, META(c).id DESC
LIMIT 20 OFFSET 20000;
~~~

The index above is a **candidate to evaluate**, not a guarantee that the entire query uses index order or a covering index. `fullName` and `email` are not in the declared index key list; the optimizer may need a `Fetch`. The tiebreaker `META(c).id DESC` and index ordering also affect whether the optimizer pushes sort/pagination down.

If the workload truly demands optimizing this exact query, you can consider a covering index adding the returned fields, though that increases storage and index-maintenance costs. Use execution plans and measurements before deciding.

### Pagination pushdown

Couchbase can **push down** certain `LIMIT`, `OFFSET`, filter, or sort operations to the Index Service when conditions align. This can reduce rows transferred to the Query Service and eliminate intermediate operators.

However, **never assume having an index instantly makes `OFFSET 1000000` cheap**. The indexer must still locate the post-offset region according to the chosen plan. Features like `JOIN`, `DISTINCT`, index intersection, non-index sorts, or residual predicates can prevent pushdown.

Therefore, inspect the **actual query plan**, not just `CREATE INDEX` or the `LIMIT` value.

## 7. Reading `EXPLAIN` and query profiles

Measure the first page and a deep page separately:

~~~sql
EXPLAIN
SELECT META(c).id AS id,
       c.fullName AS fullName,
       c.email AS email
FROM `shop`.`crm`.`customers` AS c
WHERE c.active = TRUE
ORDER BY c.createdAt DESC, META(c).id DESC
LIMIT 20 OFFSET 0;
~~~

~~~sql
EXPLAIN
SELECT META(c).id AS id,
       c.fullName AS fullName,
       c.email AS email
FROM `shop`.`crm`.`customers` AS c
WHERE c.active = TRUE
ORDER BY c.createdAt DESC, META(c).id DESC
LIMIT 20 OFFSET 20000;
~~~

When inspecting the plan and profiling output, ask:

- **Index scan:** which index is chosen; does it scan many entries?
- **`Fetch`:** does the Query Engine need to load document bodies to read fields or evaluate predicates?
- **`Order`:** is there a sort step in the Query Service, or does the index supply the order?
- **`Limit`/`Offset`:** which operator handles them; is there evidence of pagination pushdown?
- **`covers`:** to what extent does the index cover select/filter/order expressions?
- **Intermediate row counts:** which operators read/emit many rows even though the final result has only 20?
- **Latency:** how do `elapsedTime`, `executionTime`, and per-operator times (with profiling enabled) scale?

Do not judge performance from a single `EXPLAIN` command. `EXPLAIN` describes the planned strategy; query profiling and workload metrics reveal **actual times and row counts**. Gather measurements at page 0, page 100, page 1,000, and the deepest page the product permits, across filters of varying selectivity.

### Illustrative measurement table to build

| Metric | First page | Middle page | Very deep page |
| --- | --- | --- | --- |
| `LIMIT` | 20 | 20 | 20 |
| `OFFSET` | 0 | 2,000 | 200,000 |
| p50 / p95 latency | Measure directly | Measure directly | Measure directly |
| Index entries scanned | Measure directly | Measure directly | Measure directly |
| Rows through `Fetch`/`Order` | Measure directly | Measure directly | Measure directly |
| Response bytes | Measure directly | Measure directly | Measure directly |

Do not fill a report with guessed performance numbers as if they were real benchmarks: data size, index configuration, infrastructure, and concurrency change results dramatically.

## 8. Another OFFSET pitfall: page drift when data changes

Suppose `ORDER BY c.createdAt DESC, META(c).id DESC` gives a clear order, with page size 3:

~~~text
Initially:
A  B  C  D  E  F  G

Client fetches page 0 (OFFSET 0):
A  B  C
~~~

Between two requests, a new document `X` is inserted at the front:

~~~text
After insertion:
X  A  B  C  D  E  F  G

Client fetches page 1 (OFFSET 3):
C  D  E
~~~

`C` appears a second time. There is no bug in `ORDER BY` or SQL++; the issue is that relative positions shifted.

Conversely, if a row before the offset is deleted:

~~~text
Initially:
A  B  C  D  E  F  G

Page 0 already fetched:
A  B  C

B is deleted:
A  C  D  E  F  G

Page 1 with OFFSET 3:
E  F  G
~~~

`D` is skipped even though the client never saw it.

Ordering with a tiebreaker key is **stable only over an unchanging result set**. Inserts, deletes, TTL expirations, or updates to sort fields can still cause duplicates or omissions when using offsets across multiple requests.

### Changing the sort field is even trickier

If sorting by `fullName` or `score`, a document can move from behind an offset to ahead of it (or vice versa) when updated. Hence even keyset pagination cannot by itself guarantee each document appears exactly once across a traversal session if sort keys mutate.

In systems that must process a **snapshot-immutable** set of documents, design specifically for snapshots, history tables, or batch jobs; `ORDER BY`/`OFFSET` does not provide that guarantee.

## 9. Keyset pagination: moving by key instead of skipped row count

For "Load more" UIs, feeds, or batch exports, an option is **keyset pagination** (*seek pagination*). Instead of passing `pageNumber` and `OFFSET`, the client sends values from the **last seen row** as a cursor.

Choose a predictable order:

~~~sql
ORDER BY c.createdAt DESC, META(c).id DESC
~~~

Suppose the application enforces that `createdAt` is always present, is a normalized ISO-8601 UTC string, and never changes after document creation. That is an **application-enforced data constraint** making cursors easy to compare; if documents have missing/null values or inconsistent strings, define dedicated rules.

### 9.1. First page

~~~sql
SELECT META(c).id AS id,
       c.createdAt AS createdAt,
       c.fullName AS fullName,
       c.email AS email
FROM `shop`.`crm`.`customers` AS c
WHERE c.active = TRUE
  AND c.createdAt IS NOT MISSING
  AND c.createdAt IS NOT NULL
ORDER BY c.createdAt DESC, META(c).id DESC
LIMIT 21;
~~~

Suppose page size is 20: request 21 rows to determine whether a next row exists. Return at most 20 rows to the client; if row 21 exists, `hasNext=true`.

**The cursor must be taken from the 20th displayed row**, not from the 21st look-ahead row.

Logical cursor example:

~~~json
{
  "afterCreatedAt": "2026-11-20T08:15:00.000Z",
  "afterId": "customer::42"
}
~~~

### 9.2. Next page

Because both sort keys are `DESC`, "after the cursor" means smaller values in comparison order:

~~~sql
SELECT META(c).id AS id,
       c.createdAt AS createdAt,
       c.fullName AS fullName,
       c.email AS email
FROM `shop`.`crm`.`customers` AS c
WHERE c.active = TRUE
  AND c.createdAt IS NOT MISSING
  AND c.createdAt IS NOT NULL
  AND (
      c.createdAt < $afterCreatedAt
      OR (
          c.createdAt = $afterCreatedAt
          AND META(c).id < $afterId
      )
  )
ORDER BY c.createdAt DESC, META(c).id DESC
LIMIT 21;
~~~

The predicate has two branches:

1. Select documents with `createdAt` strictly less than `afterCreatedAt`.
2. For equal `createdAt`, select only documents with keys less than `afterId`.

If ordering is `ASC`, "after cursor" is typically `>`. With a mix like `createdAt DESC, id ASC`, the timestamp uses `<` while the ID uses `>`. **Comparison operators must match each direction in `ORDER BY`**.

### 9.3. Why does the cursor need a tiebreaker key?

If the cursor stores only `createdAt`, any documents sharing that timestamp that have not yet been displayed can be skipped when a page boundary splits a group of identical timestamps. Adding `META(c).id` provides a unique tiebreaker within the collection, while carrying both keys in the cursor.

For `JOIN`/`UNNEST` queries emitting multiple rows per document, document keys can repeat across rows; in that case you need a unique tiebreaker for the **output row**, not just the source document.

### 9.4. Keyset is not always fast

Queries combining `OR` and range conditions can be handled differently by the optimizer and indexes. An index designed for `WHERE` and `ORDER BY` can enable efficient seeking, but verify with `EXPLAIN` on your target Server version.

Keyset is also inconvenient when users want to jump directly to page 500 without a prior page's cursor. Pick the technique based on UX, indexes, and measurements rather than repeating "keyset is always fast" as a slogan.

## 10. Custom repository example returning cursor pages

To avoid blurring `Pageable` and cursors, define a dedicated contract:

~~~java
import java.util.List;

public record CustomerCard(
        String id, String createdAt, String fullName, String email) {}

public record CustomerCursor(
        String createdAt, String id) {}

public record CursorPage(
        List<CustomerCard> items,
        boolean hasNext,
        CustomerCursor nextCursor) {}
~~~

Illustrative service/custom repository method:

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryResult;
import java.util.List;

import static com.couchbase.client.java.query.QueryOptions.queryOptions;

public CursorPage loadCustomerFeed(
        Cluster cluster,
        String tenantId,
        int size,
        CustomerCursor after) {

    if (size < 1 || size > 100) {
        throw new IllegalArgumentException("Invalid size");
    }
    if (after != null &&
        (after.createdAt() == null || after.id() == null)) {
        throw new IllegalArgumentException("Invalid cursor");
    }

    // Two SQL++ fragments owned by the application, accepting no syntax from the client.
    String cursorPredicate = after == null ? "" : """
        AND (
            c.createdAt < $afterCreatedAt
            OR (
                c.createdAt = $afterCreatedAt
                AND META(c).id < $afterId
            )
        )
        """;

    String statement = """
        SELECT META(c).id AS id,
               c.createdAt AS createdAt,
               c.fullName AS fullName,
               c.email AS email
        FROM `shop`.`crm`.`customers` AS c
        WHERE c.active = TRUE
          AND c.tenantId = $tenantId
          AND c.createdAt IS NOT MISSING
          AND c.createdAt IS NOT NULL
        """ + cursorPredicate + """
        ORDER BY c.createdAt DESC, META(c).id DESC
        LIMIT $limit
        """;

    JsonObject params = JsonObject.create()
            .put("tenantId", tenantId)
            .put("limit", size + 1);

    if (after != null) {
        params.put("afterCreatedAt", after.createdAt());
        params.put("afterId", after.id());
    }

    QueryResult result = cluster.query(
            statement,
            queryOptions().parameters(params));

    List<CustomerCard> fetched = result.rowsAsObject()
            .stream()
            .map(row -> new CustomerCard(
                    row.getString("id"),
                    row.getString("createdAt"),
                    row.getString("fullName"),
                    row.getString("email")))
            .toList();

    boolean hasNext = fetched.size() > size;
    List<CustomerCard> visible = hasNext
            ? fetched.subList(0, size)
            : fetched;

    CustomerCursor nextCursor = hasNext
            ? new CustomerCursor(
                    visible.get(visible.size() - 1).createdAt(),
                    visible.get(visible.size() - 1).id())
            : null;

    return new CursorPage(visible, hasNext, nextCursor);
}
~~~

Notable points:

- The code uses no `OFFSET`; it selects data strictly after the cursor.
- `size+1` determines `hasNext` without a `COUNT`.
- `tenantId` is enforced on both the first and subsequent pages to keep filters identical.
- Cursor values are bound as parameters; user data is never concatenated into SQL++ syntax.
- `CursorPage` makes no promise of knowing total page counts or jumping to arbitrary pages.
- Reusing a cursor with a different tenant/filter/sort is invalid; in production APIs, package those attributes into a verified token or validate them on receipt.
- Because `createdAt` is a string, the application must enforce a uniform UTC format. Mixed formats, timezones, or precisions can make string order diverge from chronological order.

The example demonstrates only the pagination mechanism and omits full business validation, connection error handling, consistency, and retry policies. Add those in production applications.

## 11. `NULL`, `MISSING`, and cursor comparisons

In Couchbase, a field can:

- Have a concrete value: `"2026-11-20T08:15:00.000Z"`.
- Be present with `NULL`.
- Be absent from the body: `MISSING`.

`ORDER BY` defines rules for these values; keyset range predicates must stay compatible with that ordering. For example:

~~~sql
WHERE c.createdAt IS NOT MISSING
  AND c.createdAt IS NOT NULL
~~~

In this example, we deliberately traverse only documents with valid timestamps. If business rules require displaying documents missing `createdAt` as well, design a normalized sort key or multi-branch cursor so none are dropped.

Additionally, JSON permits mixed data types. If some documents store `createdAt` as a number and others as an ISO-8601 string, SQL++ comparison order may not match business chronological order. Standardize storage types and migrate data before relying on keyset pagination.

Test boundary cases carefully:

| Scenario | What to verify |
| --- | --- |
| Two documents with identical `createdAt` | `META(c).id` breaks ties properly |
| Missing timestamp | Document excluded/included per policy |
| `null` timestamp | Cursor handles it cleanly without leaking or dropping rows |
| Wrongly typed timestamp | Does the query sort unexpectedly |
| Timestamp edited after display | Document can shift past cursor and repeat/skip |
| Cursor key no longer exists | Value-based range condition still runs; define clear API rules |

For usernames or Vietnamese accented strings, SQL++ comparison order may not match expected linguistic collation. If name sorting has linguistic requirements, create a normalized sort key and fitting index rather than using raw display names as cursors without agreed comparison rules.

## 12. OFFSET, Slice, Page, and COUNT cost are separate concerns

Suppose the API serves a numbered-page UI:

~~~java
Page<Customer> page =
        repository.findByActiveTrue(
            PageRequest.of(250, 20, Sort.by("createdAt").descending()));
~~~

`Page<T>` provides `getTotalElements()` and `getTotalPages()`. To compute the total, Spring Data typically needs a `COUNT` query, or may infer it in special cases. The filtered count query can account for a significant share of latency.

Meanwhile:

~~~java
Slice<Customer> slice =
        repository.findByActive(
            true,
            PageRequest.of(250, 20, Sort.by("createdAt").descending()));
~~~

`Slice<T>` needs only content and `hasNext()`, usually via `pageSize + 1` look-ahead. **However**, because `PageRequest.of(250, 20, ...)` is still passed, the query can still use an offset of 5,000.

Switching `Page` to `Slice` can reduce `COUNT` cost, **not automatically fix deep-offset cost**.

| Design | Data query | Count query | Best fit |
| --- | --- | --- | --- |
| `Page<T>` + offset | `LIMIT/OFFSET` | May be required | Tables with totals and numbered page jumps |
| `Slice<T>` + offset | Bounded with look-ahead | Usually none | Numbered-page lists without totals |
| Custom cursor + look-ahead | Range predicate on sort keys | Not needed for `hasNext` | Feeds, "Load more," sequential browsing |
| Batch export with checkpoint | Range/cursor in fixed order | Business-dependent | Large jobs needing resume and resource bounds |

If the UI only has a "Load more" button, ask why the API computes a total on every request. If the UI genuinely needs jumping to arbitrary page 50, offset may remain sensible when combined with bounds and performance measurement.

## 13. Total-count queries on large datasets

A count query might look like:

~~~sql
SELECT COUNT(1) AS total
FROM `shop`.`crm`.`customers` AS c
WHERE c.active = TRUE
  AND c.tenantId = $tenantId;
~~~

`COUNT(1)` counts rows matching the filter, independent of the current page's `LIMIT`/`OFFSET`. It can be aided by indexes, yet still incurs scan or aggregation cost depending on the plan.

Pitfalls to avoid:

1. **Count drops filters:** data query filters by `tenantId`, `active`, and type discriminator while count omits them -> wrong totals and potential data leakage.
2. **Post-join count differs from entity count:** when using `JOIN`/`UNNEST`/`DISTINCT`, clarify whether the desired total is output rows or distinct documents.
3. **Count and data queries run at different instants:** two independent queries do not form a snapshot by default.
4. **Counting on every scroll:** wastes resources when the UI never displays a total.
5. **Uncapped count caching:** totals become stale; define TTL, per-tenant/per-filter cache keys, and acceptable staleness.

Optimizations to consider:

- Use `Slice` or cursors when only `hasNext` is needed.
- Compute totals only when explicitly requested by the user.
- Cache totals for stable filters and communicate staleness if needed.
- Use approximate values on dashboards if accepted by the business, clearly labeled as **approximate**.
- Design count indexes from real workloads after inspecting `EXPLAIN`.

## 14. Scan consistency and freshly written data

The Couchbase Query Service has scan consistency levels. A query using a secondary index might not immediately reflect a just-executed mutation if the consistency policy permits index lag.

Example sequence:

1. Service inserts a new customer.
2. Service immediately queries the first page with `ORDER BY createdAt DESC`.
3. Depending on consistency, the query may not yet see the newly written customer.

When business rules require seeing recent changes, choose an appropriate scan consistency (such as `REQUEST_PLUS` when warranted), accepting higher latency while waiting for index catch-up.

This **does not create a shared snapshot across multiple pages**. A query at 10:00 and the next query at 10:02 can still observe different data states even if each query individually honors the requested consistency.

### TTL and document deletions

If documents carry TTL and expire between two page fetches, the result set shifts. With offsets, trailing rows can be skipped; with cursors, expired rows simply disappear, yet the overall traversal is still not guaranteed as a snapshot.

### CAS and keyset are two separate mechanisms

CAS provides optimistic concurrency for **a single document**, not a page-positioning token or global timestamp. Keyset cursors should rely on **sort keys and tiebreakers**; never sort by CAS to simulate "newest" or expect a consistent snapshot.

If a page supports per-row updates, keep a separate version token for mutations, distinct from the pagination cursor.

## 15. Index pushdown does not replace API limits

Even if queries are currently fast at 100,000 documents, data volume can grow 10x or 100x. Establish page-limiting policies upfront:

| Condition | Illustrative API policy | Purpose |
| --- | --- | --- |
| `page < 0` | Return validation error | Reject nonsensical indices |
| `size <= 0` | Return validation error | Avoid useless queries |
| `size > 100` | Reject or cap per contract | Protect payloads and resources |
| `offset > 10000` | Require cursor or export feature | Prevent overly deep offsets |
| Sort field outside allowlist | Return validation error | Prevent arbitrary SQL++ and unexpected index scans |
| Invalid cursor | Return error, require loading page 1 | Prevent mixing sorts/filters |
| Unauthorized tenant | Refuse out-of-scope query | Enforce access control |

The numbers `100` and `10000` are just policy examples. Teams must set limits based on UX needs, p95 metrics, Index/Query Service capacity, and real traffic.

### Endpoint classification

- **Interactive lists:** typically small page sizes and capped page counts.
- **Feeds/infinite scroll:** cursor/keyset, skip totals unless needed.
- **Exporting millions of rows:** dedicated batch job with checkpoint/resume, timeouts, and snapshot policy.
- **Aggregate reports:** dedicated aggregations; never paginate a list just to compute a total.

Do not turn an interactive list endpoint into an unbounded export job via `page++`; that quickly triggers deep offsets, timeouts, and duplicate/skipped rows.

## 16. Does the reactive API make OFFSET faster?

Not automatically. Spring Data Couchbase and the Couchbase Java SDK provide reactive APIs, yet `LIMIT`/`OFFSET` still executes according to Couchbase Server's query plan.

Reactive programming helps avoid blocking threads during IO and processes results as streams, but it does not make `OFFSET 1000000` constant-time, nor does it waive sorting, index-scan, or counting costs.

With WebFlux:

- Prefer reactive query/repository APIs matching your Spring Data Couchbase version.
- Bound rows per query rather than relying on backpressure to rescue an unbounded query.
- Never call `block()` on a request-handling event loop.
- When using cursors, preserve consistent cursors and sorts across reactive requests.
- Track timeouts, cancellations, and actual Couchbase query duration.

If both a total and a list are needed, running two reactive queries concurrently can cut total wait time for some workloads, though it increases concurrent query load and **does not create a consistent snapshot**. Evaluate system capacity before adopting it.

## 17. Common pitfalls as data grows

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| First page fast, page 5000 slow | Deep OFFSET triggers heavy scanning/skipping | Measure plan, cap deep pages, consider keyset |
| Page speed erratic | Varying system load, index/sort, selectivity | Compare under identical workload and query profiles |
| Duplicate items across pages | Insert before offset or non-total sort | Add unique tiebreaker; consider cursor |
| Missing rows after deletion | OFFSET shifted positions | Use cursor or design required snapshot |
| Page lacks `ORDER BY` | Order not guaranteed | Specify explicit ordering |
| Many rows share `createdAt` | Timestamp is non-unique | Break ties with `META(c).id` |
| Keyset drops rows sharing timestamp | Cursor stores only timestamp | Store both timestamp and document key |
| Keyset breaks with DESC | Cursor condition uses wrong operator | Match `<`/`>` to each sort direction |
| Query returns 20 rows yet uses heavy server IO | Non-covering index, costly sort/fetch | `EXPLAIN`, profile, and review indexes |
| Switched Page to Slice yet still slow | Slice still uses OFFSET | Evaluate cursor/keyset and indexes |
| Count total is wrong | Data and count predicates differ | Align tenant, discriminator, and filters |
| Count is very slow | Large aggregation/index scan | Defer/cache count if UX allows |
| SQL++ error with `@Query` + `Pageable` | Duplicate ORDER BY/LIMIT/OFFSET clauses | Let only one place control pagination |
| Freshly written record missing on page | Index scan consistency | Choose consistency per business rules |
| Saving a small projection | DTO is not a full entity, risks writing partial data | Separate read models from CAS-guarded mutations |

### Avoid three hasty conclusions

**"It has LIMIT, so the query is cheap."** False—LIMIT caps output, not automatically all preceding work.

**"It has an index, so deep OFFSET is no problem."** Insufficient—you need a plan matching filter/order/projection and measurements at real depth.

**"Using a cursor means data never duplicates."** Insufficient—cursors reduce offset-drift risk, yet updates to sort fields, filter changes, and index consistency can still shift the result set.

## 18. How to benchmark usefully

Testing must reflect realistic workloads, not a single run on page 1.

### Setup

- Datasets scaling across sizes, e.g., 10,000, 100,000, and 1,000,000 documents.
- Filter cases returning many results and few results.
- Records with duplicate `createdAt` values to test the tiebreaker.
- Multiple tenants plus missing/`null` fields to evaluate filtering, indexes, and sorting.
- Identical index definitions and consistency settings within each comparison.

### Tests

1. `LIMIT 20 OFFSET 0`, `OFFSET 2000`, `OFFSET 20000`, `OFFSET 200000`.
2. Same query with index-backed sorting versus sorting forced in the Query Service.
3. Three-field projection query versus full multi-field body query.
4. `Page` with count versus `Slice` without count.
5. Offset versus timestamp+ID cursor/keyset.
6. Queries after mutations with appropriate consistency.
7. 10, 50, 100 concurrent requests matching expected traffic.
8. Inserts, deletes, updates, and TTL expirations occurring between page fetches.

### Metrics to record

| Metric | Meaning |
| --- | --- |
| p50, p95, p99 latency | Typical experience and tail latency |
| Rows returned | Rows sent to the client |
| Index entries scanned | Work done on the index side |
| Documents fetched | Bodies loaded from the Data Service if any |
| Sort/Fetch operator time | Bottlenecks in the Query Service |
| Query/count request count | Whether an extra COUNT executed |
| Response size | Actual payload size |
| Timeout/error rate | Operational risk |
| Correctness (duplicate/missing) | Accuracy across pages under concurrent changes |

Measure on identical predicates, ordering, data, and load conditions. Never compare an offset query *with* `COUNT` against a keyset query *without* count and attribute the entire difference to `OFFSET`: isolate each factor.

## 19. Hands-on exercise

Design a large customer-list API supporting two navigation modes.

**Track A — Numbered pages**

- `GET /customers?page=0&size=20&sort=createdAt,desc`.
- SQL++ query using `ORDER BY createdAt DESC, META(c).id DESC`.
- Use `LIMIT`/`OFFSET`, bounding `size` and maximum depth.
- When the UI genuinely needs totals, return `Page` with filter-aligned count logic.
- Measure latency as `OFFSET` grows.

**Track B — "Load more"**

- `GET /customers/feed?limit=20&cursor=...`.
- First query fetches up to 21 rows; displays 20 rows.
- Build the cursor from `createdAt` and the document key of the last displayed row.
- Subsequent queries use `<` comparisons for both `DESC` keys.
- Return `hasNext` without computing COUNT just for the load-more button.
- Test cursor behavior when multiple documents share the same `createdAt`.

Additional scenarios:

1. A new document is inserted at the top of the list between two requests; observe offset drift and cursor results.
2. A document ahead of the offset is deleted; observe skipped rows.
3. A document's `createdAt` changes; explain why keyset is also not a snapshot.
4. A document expires via TTL; analyze how the result set changes.
5. A client sets `size` to 100,000; verify the API blocks the request.
6. A sort field outside the allowlist is sent; verify it is never turned into arbitrary SQL++.
7. A query selects only three fields without a covering index; use `EXPLAIN` to check whether `Fetch` occurs.
8. Test a very deep page against a candidate index and inspect the query profile to draw data-backed conclusions.

### Self-check questions

1. Does `LIMIT 20 OFFSET 200000` necessarily read only 20 documents? Why or why not?
2. What offset does `PageRequest.of(100, 50)` produce?
3. Why is `ORDER BY fullName` still unstable when multiple customers share a name?
4. What is the difference between index scan, document fetch, and returned payload?
5. When can Couchbase push `LIMIT`/`OFFSET` down to the Index Service?
6. Why does index pushdown not mean every deep page is fast?
7. When an insert occurs ahead of the offset between two requests, which record tends to repeat?
8. For a cursor ordered by `createdAt DESC, id DESC`, which comparison operators are needed?
9. Why must the cursor keep the ID as well when `createdAt` is not unique?
10. Why can `Slice` still be slow on deep pages?
11. Why must a `COUNT` query share the exact same predicates as the data query?
12. When should a large export requirement move to a batch job instead of looping `page++`?

## 20. Official references

- [Couchbase SQL++ — LIMIT Clause](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/limit.html): semantics of limiting results.
- [Couchbase SQL++ — OFFSET Clause](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/offset.html): semantics of skipping rows.
- [Couchbase SQL++ — ORDER BY Clause](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/orderby.html): ordering, ASC/DESC, and `NULL`/`MISSING` handling.
- [Couchbase Server — Index Pushdowns](https://docs.couchbase.com/server/current/indexes/index_pushdowns.html): conditions under which the Query Service can push order, offset, and limit to the Index Service.
- [Couchbase Server — EXPLAIN](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/explain.html): analyzing SQL++ plans and operators.
- [Couchbase Java SDK — SQL++ Queries](https://docs.couchbase.com/java-sdk/current/howtos/sqlpp-queries-with-sdk.html): query parameters, result rows, and consistency.
- [Spring Data Couchbase — Couchbase Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): repository queries, `Pageable`, and inline `@Query`.
- [Spring Data — Query Methods](https://docs.spring.io/spring-data/couchbase/reference/repositories/query-methods-details.html): `Page`, `Slice`, and pagination metadata semantics.

Documentation and optimizer capabilities change across **Spring Data Couchbase, Couchbase Java SDK, and Couchbase Server** versions. Verify `@Query` behavior, index pushdown, query settings, and real metrics on the exact versions in use before finalizing a production strategy.

> **Remember:** `OFFSET` states "how many rows to skip"; as data grows, **what must be examined before skipping** can become the dominant cost. `LIMIT` keeps output small without automatically making the query cheap. If the product only needs sequential reading, keyset/cursor pagination over a stable sort key tuple is usually worth trying; if numbered page jumps are required, use offset with depth bounds, suitable indexes, and `EXPLAIN`/profiling measurements. Both approaches still require handling concurrent changes and explicit consistency.
