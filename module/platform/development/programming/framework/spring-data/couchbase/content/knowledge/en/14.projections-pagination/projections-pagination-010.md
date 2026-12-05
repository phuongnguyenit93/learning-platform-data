# Pagination in Reactive Streams Without Assuming Automatic Page

In **Spring Data Couchbase**, a synchronous repository can often return `Page<T>` so the application receives page content, total elements, and total pages. When moving to **reactive APIs**, you should not mechanically change the return type to `Mono<Page<T>>` and assume the framework will automatically paginate, run `COUNT`, and populate all metadata.

Reactive programming changes how asynchronous operations are executed and consumed; it **does not automatically generate the business semantics of a data page**. A `Flux<Customer>` can be bounded by `Pageable`, yet `Flux` itself does not tell you how many total customers match the criteria, nor does it prove whether a next page exists.

This lesson belongs to the **Projections and Pagination** chapter of the **SPRING_DATA_COUCHBASE** module. We connect Spring Data repositories, `ReactiveCouchbaseTemplate`, the reactive Couchbase Java SDK, SQL++, indexes, CAS, TTL, and consistency to build **contract-accurate** paginated APIs, avoiding conflating backpressure with `LIMIT` or mistaking `Pageable` for an already-constructed `Page`.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish `Pageable` (request), `Page<T>`/`Slice<T>` (results), `Flux<T>`, and `Mono<T>` (publishers).
2. Write reactive repository methods accepting `Pageable` without assuming an automatic `Page`.
3. Build "Load more" pages with `LIMIT pageSize + 1`, determine `hasNext`, and return a window DTO.
4. Run a **separate** `COUNT` query when the product requires `totalElements`/`totalPages`.
5. Use `ReactiveCluster.query(...)` and map SQL++ result rows without blocking the event loop.
6. Distinguish `OFFSET`-based pagination from keyset/cursor pagination inside a reactive pipeline.
7. Handle validation, backpressure, cancellation, query errors, consistency, and indexes.
8. Write integration tests verifying data, query counts, ordering, and behavior under concurrent mutations.

> **Key takeaway:** `Pageable` only expresses a request for a range; `Flux` only emits elements. If an API needs metadata such as `hasNext` or a total record count, define **which query** computes it and **where** it is packaged.

## 2. Running example: customer list

Suppose documents reside in bucket `shop`, scope `crm`, collection `customers`:

~~~json
{
  "fullName": "Tran Minh",
  "email": "minh@example.test",
  "tenantId": "tenant-01",
  "active": true,
  "createdAt": "2026-11-20T08:15:00.000Z"
}
~~~

The document key `customer::42` sits in Couchbase metadata, not necessarily as a field in the JSON body.

The product has three screens:

| Screen | Needs content? | Needs to know if next page exists? | Needs total? |
| --- | --- | --- | --- |
| Autocomplete 10 customers | Yes | No | No |
| Customer feed with "Load more" button | Yes | Yes | No |
| Admin table "Page 1/250" | Yes | Yes | Yes |

Do not force all three into a `Page` type and run counts on every read. In systems with high concurrency, every unneeded total query adds extra work for the Query/Index Service.

## 3. Four easily confused concepts

### `Pageable`: parameters of a request

~~~java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

Pageable request = PageRequest.of(
        0,
        20,
        Sort.by(Sort.Order.desc("createdAt"),
                Sort.Order.desc("id")));
~~~

`PageRequest.of(0, 20, sort)` requests page 0, size 20, with ordering. Page numbering in Spring Data starts at **0**. `getOffset()` equals `pageNumber × pageSize` and has type `long`.

### `Flux<T>`: multi-element publisher

~~~java
Flux<Customer> customers = repository.findByActiveTrue(request);
~~~

`Flux<Customer>` emits customers when subscribed. It does not inherently carry `getTotalElements()`, `getTotalPages()`, or `hasNext()`.

### `Mono<T>`: publisher of at most one value

~~~java
Mono<Long> total = countActiveCustomers();
~~~

A `Mono<Long>` can hold a count result. Putting data into `Mono<Page<Customer>>` merely **means a publisher emitting one Page**; it does not prove the framework automatically ran a count or built a `Page`.

### `Page<T>`/`Slice<T>`: business result structures

- `Page<T>` holds content plus total elements/pages.
- `Slice<T>` holds content plus `hasNext`, without needing a dataset-wide total.
- Equivalent structures can be assembled manually from data query / `COUNT` / `pageSize+1` when desired by the API.

| Concept | Represents | Does not automatically guarantee |
| --- | --- | --- |
| `Pageable` | Page number, size, sort | Not a result |
| `Flux<T>` | Asynchronous stream of elements | No built-in total/hasNext |
| `Mono<T>` | Single-result publisher | No built-in Page semantics |
| `Page<T>` | Content + total metadata | No multi-query snapshot guarantee |
| `Slice<T>` | Content + hasNext | Does not supply total |
| Keyset cursor | Position by sort key values | Not a snapshot |

## 4. Reactive repository: passing `Pageable` without assuming an automatic Page

An entity mapped for Couchbase:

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
    private String tenantId;
    private boolean active;
    private String createdAt;

    // Constructor and getters/setters per project mapping rules.
}
~~~

A reactive repository can declare a derived query method taking `Pageable` and returning `Flux`:

~~~java
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import org.springframework.data.domain.Pageable;
import reactor.core.publisher.Flux;

public interface ReactiveCustomerRepository
        extends ReactiveCouchbaseRepository<Customer, String> {

    Flux<Customer> findByActiveTrue(Pageable pageable);
}
~~~

Usage:

~~~java
Pageable request = PageRequest.of(
        0, 20, Sort.by("createdAt").descending());

Flux<Customer> rows = repository.findByActiveTrue(request);
~~~

Here `Pageable` can be used by Spring Data Couchbase to generate sort/limit/offset on supported repository paths. However:

1. The method's return type is `Flux<Customer>`, **not `Page<Customer>`**.
2. Neither `totalElements`, `totalPages`, nor `hasNext` appears on this publisher automatically.
3. Do not assume `Mono<Page<Customer>>` or `Mono<Slice<Customer>>` is a supported query return type in the current module/version the way synchronous `Page` is.
4. If metadata is needed, **build the logic explicitly** or use an official API verified to be supported in your version.
5. Enable SQL++ logging or inspect the plan to confirm what clauses `Pageable` actually emits, especially how Spring Data maps `@Id` into document-key sorting.

**Important note:** reactive repository APIs, interface names, query methods, and supported return types change across Spring Data generations. Do not copy a `Page` contract from a synchronous repository to a reactive one and assume it is universally guaranteed.

## 5. Why does `collectList()` not automatically build a Page?

Suppose:

~~~java
Mono<List<Customer>> result = repository
        .findByActiveTrue(request)
        .collectList();
~~~

`collectList()` gathers all elements **actually emitted by the publisher** into a `List`. It **does not**:

- Run `COUNT(*)` to compute the dataset total.
- Know which documents lie beyond the bounded page.
- Infer `hasNext` from a page containing exactly 20 items.
- Turn an unbounded `Flux` into a resource-safe SQL++ query.
- Freeze a snapshot across requests.

If a query requests at most 20 rows and receives exactly 20 rows, you cannot tell whether a 21st row exists. To know `hasNext`, you need a **look-ahead** mechanism or a separate query.

**Memory caution:** calling `collectList()` on an unbounded `Flux` can buffer vast numbers of documents in RAM. Collect into a list only after **bounding at the query layer**, never just sizing collections in Java.

## 6. Designing reactive APIs without totals

For "Load more," instead of `Mono<Page<Customer>>`, design a read model:

~~~java
import java.util.List;

public record CustomerSummary(
        String id,
        String fullName,
        String email,
        String createdAt) {}

public record CustomerWindow(
        List<CustomerSummary> items,
        int page,
        int size,
        boolean hasNext) {}
~~~

The service returns:

~~~java
Mono<CustomerWindow> findWindow(
        int page, int size, String tenantId);
~~~

A `Mono<CustomerWindow>` publisher represents **one response combining items and metadata**. Metadata is computed in the service without assuming "the reactive repository will construct a Page automatically."

For numbered pages, the SQL++ can be:

~~~sql
SELECT META(c).id AS id,
       c.fullName AS fullName,
       c.email AS email,
       c.createdAt AS createdAt
FROM `shop`.`crm`.`customers` AS c
WHERE c.active = TRUE
  AND c.tenantId = $tenantId
ORDER BY c.createdAt DESC, META(c).id DESC
LIMIT $limit OFFSET $offset;
~~~

When `size=20`, the query requests `limit=21` and `offset=page × 20`. If 21 rows arrive, include only the first 20 rows in the response and set `hasNext=true`.

### Pitfall: `PageRequest.of(page, size + 1)` is not the right way to look ahead

Suppose you want `page=3`, `size=20`—the offset must be `60`.

- `PageRequest.of(3, 20)` gives offset `60`.
- `PageRequest.of(3, 21)` gives offset **63**, which is no longer the right boundary.

Therefore **never** bump the page size in `PageRequest.of(page, size+1)` thinking you just fetched one extra row at the same offset. Use custom SQL++ with `LIMIT = size+1` and `OFFSET = page×size`, a query API supporting independent limit/offset, or another verified strategy.

This is one of the off-by-one bugs easily masked when moving from `Page` to building `Slice` manually in a reactive flow.

## 7. Reactive Java SDK example: page query with look-ahead

The Couchbase Java SDK exposes a reactive entry point, e.g. via `cluster.reactive()`. In SDK 3.x, a reactive query emits a `ReactiveQueryResult` whose rows can be decoded via `rowsAsObject()`.

The example below illustrates **a single service method**, not a complete class. Your project must have a configured `Cluster`/`ReactiveCluster` managing lifecycle and Couchbase connections.

~~~java
import com.couchbase.client.java.ReactiveCluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryScanConsistency;
import reactor.core.publisher.Mono;

import java.util.List;
import static com.couchbase.client.java.query.QueryOptions.queryOptions;

public Mono<CustomerWindow> loadCustomerWindow(
        ReactiveCluster cluster,
        String tenantId,
        int page,
        int size) {

    if (tenantId == null || tenantId.isBlank()) {
        return Mono.error(
                new IllegalArgumentException("tenantId is required"));
    }
    if (page < 0 || size < 1 || size > 100) {
        return Mono.error(
                new IllegalArgumentException("Invalid pagination"));
    }

    long offset = (long) page * size;

    if (offset > 10_000) {
        return Mono.error(new IllegalArgumentException(
                "Page too deep; use cursor pagination"));
    }

    String sql = """
        SELECT META(c).id AS id,
               c.fullName AS fullName,
               c.email AS email,
               c.createdAt AS createdAt
        FROM `shop`.`crm`.`customers` AS c
        WHERE c.tenantId = $tenantId
          AND c.active = TRUE
        ORDER BY c.createdAt DESC, META(c).id DESC
        LIMIT $limit OFFSET $offset
        """;

    JsonObject parameters = JsonObject.create()
            .put("tenantId", tenantId)
            .put("limit", size + 1)
            .put("offset", offset);

    return cluster.query(
            sql,
            queryOptions().parameters(parameters))
        .flatMapMany(result -> result.rowsAsObject())
        .map(row -> new CustomerSummary(
                row.getString("id"),
                row.getString("fullName"),
                row.getString("email"),
                row.getString("createdAt")))
        .collectList()
        .map(fetched -> {
            boolean hasNext = fetched.size() > size;
            List<CustomerSummary> visible = hasNext
                    ? fetched.subList(0, size)
                    : fetched;

            return new CustomerWindow(
                    List.copyOf(visible),
                    page,
                    size,
                    hasNext);
        });
}
~~~

**Points to recognize:**

- `ReactiveCluster.query` initiates a reactive SQL++ query instead of blocking via `Cluster.query` on the event loop.
- `flatMapMany(result -> result.rowsAsObject())` turns a reactive query result into a stream of JSON rows.
- `map(...)` converts rows to DTOs; `META(c).id AS id` supplies the document key.
- `collectList()` buffers **at most `size+1` rows** because the server query enforces the corresponding `LIMIT`.
- `hasNext` comes from the look-ahead row without a `COUNT`.
- `OFFSET` can still be costly on deep pages, so the method enforces an **illustrative** offset cap.
- `Mono.error(...)` signals validation errors inside the pipeline rather than blocking or throwing from async IO.
- You can add `queryOptions().scanConsistency(...)` when business rules need fresher index reads; weigh the latency cost.

Class/package names, method signatures, and `QueryOptions` should be cross-checked against your project's **Couchbase Java SDK** version. The snippet focuses on metadata construction and omits logging, tracing, timeouts, and full production exception handling.

### Why never call `block()`?

Do not write:

~~~java
// Do not use inside a WebFlux/event-loop processing flow.
List<CustomerSummary> rows = loadReactiveRows()
        .collectList()
        .block();
~~~

`block()` waits synchronously for asynchronous execution, tying up threads, violating non-blocking expectations, and causing performance problems or errors on event loops that forbid blocking.

In WebFlux, return `Mono<CustomerWindow>` directly to the controller or compose publishers further using Reactor operators.

## 8. Supplying an exact total: an independent `COUNT` query

If the UI requires "Page 3/500," `hasNext` is not enough. You must compute total matching items under the filter:

~~~sql
SELECT COUNT(1) AS total
FROM `shop`.`crm`.`customers` AS c
WHERE c.active = TRUE
  AND c.tenantId = $tenantId;
~~~

Keep the **exact same business predicates** in both the data query and the count query. Never drop `tenantId`, discriminators, status, or permission predicates, as that yields wrong totals and can leak other tenants' counts.

Illustrative service method fetching the total via the reactive SDK:

~~~java
import com.couchbase.client.java.ReactiveCluster;
import com.couchbase.client.java.json.JsonObject;
import reactor.core.publisher.Mono;

import static com.couchbase.client.java.query.QueryOptions.queryOptions;

public Mono<Long> countActiveCustomers(
        ReactiveCluster cluster,
        String tenantId) {

    String sql = """
        SELECT COUNT(1) AS total
        FROM `shop`.`crm`.`customers` AS c
        WHERE c.active = TRUE
          AND c.tenantId = $tenantId
        """;

    return cluster.query(
            sql,
            queryOptions().parameters(
                    JsonObject.create().put("tenantId", tenantId)))
        .flatMapMany(result -> result.rowsAsObject())
        .single()
        .map(row -> row.getLong("total"));
}
~~~

In SQL++, `COUNT(1)` counts rows matching the filter. `COUNT(c.email)` has different semantics if `email` is missing or `NULL`; do not substitute it casually.

### Designing a response with totals

~~~java
public record CustomerPageResponse(
        List<CustomerSummary> items,
        int page,
        int size,
        long totalElements,
        long totalPages) {}
~~~

You can combine both publishers:

~~~java
Mono<CustomerWindow> rowsMono =
        loadCustomerWindow(cluster, tenantId, page, size);

Mono<Long> totalMono =
        countActiveCustomers(cluster, tenantId);

Mono<CustomerPageResponse> result = Mono.zip(rowsMono, totalMono)
        .map(tuple -> {
            CustomerWindow rows = tuple.getT1();
            long total = tuple.getT2();
            long totalPages = total / size
                    + (total % size == 0 ? 0 : 1);

            return new CustomerPageResponse(
                    rows.items(),
                    page,
                    size,
                    total,
                    totalPages);
        });
~~~

This example clarifies **responsibility**: the service must supply `totalMono`; reactive streams do not count automatically. `totalPages` uses ceiling integer division and avoids casting large totals to `int`.

**Consistency warning:** `Mono.zip` can run the data query and count query concurrently, yet they remain **two separate queries**. Inserts, deletes, TTL expirations, or index lag can cause `items` and `totalElements` to reflect different states. If business rules require a strict snapshot, zipping two publishers **does not satisfy** that requirement.

**Resource warning:** counting on every request increases Query/Index Service load. If the UI only shows "Load more," prefer a `hasNext` window instead of totals.

## 9. When should you use `PageImpl` or `SliceImpl`?

If another application layer expects Spring Data types, you can **construct** `PageImpl<T>` manually once content and total are obtained:

~~~java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageImpl;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;

Pageable pageable = PageRequest.of(page, size);

Page<CustomerSummary> pageResult =
        new PageImpl<>(content, pageable, totalElements);
~~~

This is simply **instantiating a result object**. It does not call Couchbase, does not run a count, creates no snapshot, and does not validate totals.

If you only need offset-based `hasNext` metadata, you can construct `SliceImpl`:

~~~java
import org.springframework.data.domain.Slice;
import org.springframework.data.domain.SliceImpl;

Slice<CustomerSummary> sliceResult =
        new SliceImpl<>(visibleItems, pageable, hasNext);
~~~

However, `SliceImpl.nextPageable()` still expresses advancement via page-numbered `Pageable`. For **keyset/cursor** APIs, do not use `nextPageable()` as a substitute for a cursor holding sort key values; they are two different navigation models.

A reactive service can certainly return `Mono<Page<CustomerSummary>>` **constructed by the service itself**. What you must not assume is that Spring Data Couchbase automatically supports every reactive repository return type or supplies matching content/`COUNT` for arbitrary queries.

## 10. Keyset/cursor in reactive flows

Offsets can grow deep:

~~~sql
ORDER BY c.createdAt DESC, META(c).id DESC
LIMIT 21 OFFSET 200000;
~~~

Even when the query is reactive, the server may still have to process many rows before skipping the prefix. Reactive execution **does not make `OFFSET 200000` constant-time**.

If the UI only needs sequential reading, use **keyset pagination**:

~~~sql
-- First page: no cursor.
SELECT META(c).id AS id,
       c.createdAt AS createdAt,
       c.fullName AS fullName,
       c.email AS email
FROM `shop`.`crm`.`customers` AS c
WHERE c.tenantId = $tenantId
  AND c.active = TRUE
  AND c.createdAt IS NOT MISSING
  AND c.createdAt IS NOT NULL
ORDER BY c.createdAt DESC, META(c).id DESC
LIMIT $limit;
~~~

After displaying 20 rows, build the cursor from the **20th row**:

~~~json
{
  "createdAt": "2026-11-20T08:15:00.000Z",
  "id": "customer::42"
}
~~~

Next-page query:

~~~sql
SELECT META(c).id AS id,
       c.createdAt AS createdAt,
       c.fullName AS fullName,
       c.email AS email
FROM `shop`.`crm`.`customers` AS c
WHERE c.tenantId = $tenantId
  AND c.active = TRUE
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
LIMIT $limit;
~~~

With `ORDER BY createdAt DESC, id DESC`, `<` means "after the cursor." For other sort directions, adjust the comparison operators for each key accordingly. Keeping only `createdAt` and dropping ID risks skipping documents sharing a timestamp.

### Cursor result DTOs

~~~java
public record CustomerCursor(
        String createdAt,
        String id) {}

public record CustomerCursorWindow(
        List<CustomerSummary> items,
        boolean hasNext,
        CustomerCursor nextCursor) {}
~~~

A pipeline after querying and mapping up to `size+1` rows:

~~~java
return queryAndMapRowsReactive(sql, parameters)
        .collectList()
        .map(fetched -> {
            boolean hasNext = fetched.size() > size;
            List<CustomerSummary> visible = hasNext
                    ? fetched.subList(0, size)
                    : fetched;

            CustomerCursor cursor = hasNext
                    ? new CustomerCursor(
                            visible.get(visible.size() - 1).createdAt(),
                            visible.get(visible.size() - 1).id())
                    : null;

            return new CustomerCursorWindow(
                    List.copyOf(visible),
                    hasNext,
                    cursor);
        });
~~~

`queryAndMapRowsReactive(sql, parameters)` is an **illustrative application helper**, not a built-in Spring Data Couchbase API. It must return a `Flux<CustomerSummary>` from a SQL++ query that already includes `LIMIT size+1`. When `hasNext=true`, `visible` contains `size` rows, so taking its last element is safe.

**Never take the cursor from row `size+1`** which exists purely for look-ahead; doing so permanently skips that extra row on the next request.

## 11. Reactor backpressure is not equivalent to SQL++ pagination

Several patterns look plausible yet fall short:

~~~java
Flux<Customer> rows = repository.findAll()
        .take(20);
~~~

~~~java
Flux<Customer> rows = repository.findAll()
        .skip(200000)
        .take(20);
~~~

~~~java
Flux<Customer> rows = repository.findAll()
        .limitRate(20);
~~~

The three operators mean different things:

- `take(20)`: downstream consumes at most 20 elements. It **does not prove** Couchbase SQL++ was optimized to `LIMIT 20` upfront; upstream may still plan or perform heavy work.
- `skip(200000)`: discards elements in the reactive stream. If upstream is not paginated on the server, the system still generates/emits many items only to throw them away.
- `limitRate(20)`: regulates Reactor demand/prefetching, **not** SQL++ `LIMIT 20`, and does not cap total emitted rows to 20.

In production, **push filters, sorting, and limits down into the SQL++ query** or appropriate repository/template APIs. Then use Reactor for mapping, metadata assembly, and error handling.

Backpressure helps manage in-flight items between publishers and subscribers in many cases, but never replaces index design, query planning, or server-side result limits.

### `collectList()` and memory retention

~~~java
// Reasonable when SQL++ already applies LIMIT 21.
Mono<List<CustomerSummary>> bounded =
        queryAtMostTwentyOneRows()
                .collectList();
~~~

~~~java
// Dangerous if the query returns millions of rows with no limit.
Mono<List<CustomerSummary>> unbounded =
        queryEveryCustomer()
                .collectList();
~~~

Never assume "it's reactive so it uses little RAM." `collectList()` still retains an entire list in memory before emitting a single value.

## 12. Data ordering: `ORDER BY` and Reactor operators

Accurate pagination requires **total ordering**:

~~~sql
ORDER BY c.createdAt DESC, META(c).id DESC
~~~

`createdAt` can collide; `META(c).id` serves as the unique tiebreaker within a single-source collection. If a query uses `JOIN`/`UNNEST` emitting multiple rows from one document, document ID is no longer unique per result row; redesign the tiebreaker key tuple.

Once SQL++ returns ordered rows, Reactor operators must also preserve order if mapping steps are asynchronous:

~~~java
// Synchronous map preserves emission order.
Flux<CustomerSummary> summaries =
        jsonRows.map(this::toSummary);
~~~

~~~java
// If each row needs an async operation and order matters:
Flux<CustomerSummary> ordered =
        jsonRows.concatMap(this::enrichAsync);
~~~

`concatMap` serializes async mapping to preserve ordering. `flatMap` can interleave async task completions, scrambling the SQL++ order when tasks finish out of order. Consider `flatMapSequential` when concurrency is needed while preserving output order and bounding buffers.

Additionally, if the frontend dispatches requests for pages 1, 2, and 3 concurrently, HTTP responses can arrive out of order. The UI must match responses to their exact cursor/page request; **never append responses purely in network arrival order**.

## 13. `NULL`, `MISSING`, schemas, and cursors

Because Couchbase is a document database, `createdAt` may:

- Hold a valid timestamp string.
- Be present with value `null`.
- Be absent from the body (`MISSING`).
- Hold another type such as a number or unnormalized string.

The keyset example above **excludes** `NULL`/`MISSING` documents so range comparisons run over a well-typed key set. That is valid only when business rules permit excluding them.

If every customer must appear in the feed, design a normalized sort key or expression with consistent comparison rules across:

1. `SELECT` projecting cursor values.
2. `ORDER BY` defining order.
3. Next-page keyset `WHERE`.
4. Supporting indexes.
5. Legacy data validation/migration.

For datetime strings, ISO-8601 UTC must share uniform precision and timezone so lexicographic order matches chronological order. For Vietnamese names, SQL++ character order does not automatically match the natural linguistic collation a UI expects.

## 14. Indexes and the cost of reactive queries

Reactive SQL++ still executes on the Couchbase Query Service, uses secondary indexes, and runs the same operators as blocking calls.

A candidate index:

~~~sql
CREATE INDEX ix_customer_tenant_active_created
ON `shop`.`crm`.`customers` (
    tenantId,
    active,
    createdAt DESC
);
~~~

Inspect the query with `EXPLAIN`:

~~~sql
EXPLAIN
SELECT META(c).id AS id,
       c.fullName AS fullName,
       c.email AS email,
       c.createdAt AS createdAt
FROM `shop`.`crm`.`customers` AS c
WHERE c.tenantId = "tenant-01"
  AND c.active = TRUE
ORDER BY c.createdAt DESC, META(c).id DESC
LIMIT 21;
~~~

When reading the plan:

- Is the index used for `tenantId`/`active`/`createdAt` predicates?
- Is there a body `Fetch` because `fullName` and `email` are not covered by the index?
- Is there an `Order` step in the Query Service?
- Is `LIMIT` applied early / pushed down appropriately?
- Is ordering by `META(c).id` actually supported by the index?
- How expensive is `COUNT`'s separate plan (if the API needs totals)?
- On deep offsets, how steeply do scanned index entries and latency climb?
- Does the keyset `OR` query achieve an efficient range scan?

The candidate index above **is not a promise of a covering index or index-order pushdown**. The optimizer also considers other expressions, statistics, predicates, and the Couchbase Server version. Measure with real query profiling rather than looking only at `Flux` size.

### Do not confuse "returns 21 rows" with "scans 21 entries"

`LIMIT 21` caps output only after preceding query stages. Queries may still process many more entries if sorting, filtering, or indexes are suboptimal. Reactive execution does not change that.

## 15. Query scan consistency and dynamic data

After a mutation, secondary indexes can reflect changes with lag depending on scan consistency policy. The SDK offers options such as `NOT_BOUNDED` and `REQUEST_PLUS` on supported query paths.

~~~java
import com.couchbase.client.java.query.QueryScanConsistency;
import static com.couchbase.client.java.query.QueryOptions.queryOptions;

// Example selecting consistency when business rules require queries
// to see recently completed mutations.
var options = queryOptions()
        .scanConsistency(QueryScanConsistency.REQUEST_PLUS);
~~~

`REQUEST_PLUS` can wait for indexes to catch up to request time per Query Service semantics, at the cost of higher latency.

Do not conclude:

- "Reactive queries always see the newest data."
- "With `REQUEST_PLUS`, two pages read one minute apart share a snapshot."
- "`Page`, or count and data queries, are atomic when combined with `Mono.zip`."

Each query is an independent read with its own policy. When inserts, deletes, TTL expirations, or updates occur between requests, page metadata and content can still shift.

### CAS does not solve pagination snapshots

CAS is a version token for **a single document**. Spring Data `@Version` and Couchbase SDK mutations use CAS to detect concurrent updates. It is not a collection-wide ordering token and cannot replace the (`createdAt`, `id`) cursor.

If a list includes an "Edit" button, separate the **list read path** (projection/page/cursor) from the **edit path** (full read / keeping CAS / conditional mutation). Never call `save` with a partial projection DTO merely because it came from a feed.

## 16. TTL, transactions, and snapshot semantics

A document with TTL can expire between page 1 and page 2; its ID/row disappears from the query set. A document changing `active` status can also enter or leave the result set. Keyset reduces positional offset shifts yet **never resurrects deleted documents** or freezes modified bodies.

UIs can typically use **live feed** semantics. However, if business rules require exporting the exact set of documents at T0:

- Define the exact target set and data values as of T0.
- Consider materializing the IDs or even the contents/versions of the set.
- If storing only IDs, subsequent edits or deletions prevent recovering old values automatically.
- Implement checkpoints, retries/idempotency, and a consistent snapshot-creation strategy.
- Multi-document transactions fit specific scopes and practical limits, not holding a live transaction open across many HTTP requests.

Never promise "reactive + keyset = visiting every document exactly once with concurrent writers." That is a business requirement far more complex than publisher choice.

## 17. Error handling in pagination pipelines

A reactive endpoint must distinguish:

1. **Validation:** negative `page`, zero or oversized `size`, sort outside allowlist, invalid/expired cursor.
2. **Query/configuration:** invalid SQL++, missing index, invalid field mapping.
3. **Timeout/network:** Query Service unresponsive within budget, SDK timeouts, dropped connections.
4. **Data:** missing/`null`/wrongly typed JSON fields, DTO mapping failures.
5. **Authorization:** out-of-scope tenant or collection; never let cursors bypass access checks.
6. **Concurrent changes:** data shifting between queries; do not treat every change in `total` as an exception.

Example validation error mapping in a service:

~~~java
public Mono<CustomerWindow> listCustomers(
        String tenantId, int page, int size) {

    if (page < 0 || size < 1 || size > 100) {
        return Mono.error(
            new IllegalArgumentException("Invalid page/size"));
    }

    return loadCustomerWindow(cluster, tenantId, page, size)
            .doOnError(error -> logQueryFailure(error));
}
~~~

`logQueryFailure(...)` is an **illustrative application helper**, not an SDK method. In production, configure structured logging, metrics, and correlation IDs. Avoid logging full cursor tokens, PII, or queries containing sensitive parameters unnecessarily.

Never write `onErrorResume(error -> Mono.just(emptyPage))` for all errors just so "the UI doesn't crash": a failed query is not equivalent to a valid empty page. Map errors to proper HTTP responses and preserve monitoring signals.

### Selective retries

Do not blindly retry every query indefinitely; retries amplify load when a Couchbase cluster is degraded. For read queries, retrying transient errors can make sense with bounded attempts, timeouts, and backoff—while recognizing that **a retried query can observe a newer dataset state**.

If a query drives a job with side effects, design idempotency on the write path rather than relying on `Flux` retries.

## 18. Subscription cancellation and resource pressure

In WebFlux, clients can close connections mid-query. Downstream cancellation propagates upstream through the reactive pipeline, yet you should not assume every server-side operation already started halts immediately or releases all resources instantly.

Applications should:

- Configure timeouts at HTTP, service, and SDK layers per real requirements.
- Cap page size and concurrent query counts.
- Avoid calling `subscribe()` inside a service while returning a different publisher: doing so detaches lifecycle, cancellation, and errors from the controller's pipeline.
- Use `Mono.zip`/`flatMap`/`concatMap` semantically and avoid spawning unneeded background queries.
- Monitor active query counts, timeouts, cancellations, and slow requests.

Anti-pattern:

~~~java
// Poor design direction: subscription is detached from the HTTP response.
loadCustomerWindow(cluster, tenant, page, size)
        .subscribe(window -> sendSomewhere(window));
return Mono.just("request accepted");
~~~

Unless business rules **intentionally** spawn an independent job with its own lifecycle management, services return publishers directly so the framework manages backpressure and errors.

## 19. Choosing among offset, keyset, and snapshot

| Requirement | Fitting reactive contract | Key notes |
| --- | --- | --- |
| Autocomplete up to 10 results | Bounded `Flux<Summary>` or `Mono<List<Summary>>` | No total needed |
| "Load more" 20 rows | `Mono<Window>` from `LIMIT 21` | `hasNext` computed from extra row |
| Table with total pages | `Mono<CustomPage>` and `Mono<Long> COUNT` | Count is costly; two queries do not share a snapshot |
| Small numbered-page browsing | `Pageable`/SQL++ `OFFSET` | Verify sort, depth, and mapping |
| Very long feeds | `Mono<CursorWindow>` from keyset | Cursor from sort values; suitable index needed |
| Exporting millions of rows | Batch/cursor job with checkpoints | Manage memory, retries, idempotency, snapshot |
| Editing a document from a list | Read model + CAS-guarded KV/repo mutation | Never use cursor as version |
| Multi-document aggregation | Dedicated aggregation query | Do not page everything just to sum/count |

No single "reactive Page type" replaces all these choices. Pick based on the **UI contract**, then implement the corresponding queries and metadata.

## 20. Integration testing checklist

### Return types and metadata

1. Repository methods taking `Pageable` and returning `Flux<Customer>` work on the Spring Data Couchbase version in use.
2. Do not assume `Mono<Page<T>>` is auto-generated by repositories; if using `Mono<CustomPage>`, verify service assembly thoroughly.
3. Actual SQL++ includes proper `LIMIT`, `OFFSET`, and `ORDER BY`; do not verify Java code alone.
4. With `size=3`: datasets of 0, 1, 3, 4, and 7 rows yield accurate `hasNext` values.
5. With `page=2, size=3`: `OFFSET` must be **6**, even when querying `LIMIT 4` for look-ahead.
6. Never pass `PageRequest.of(2, 4)` as a substitute for `page=2, size=3`.

### Count and consistency

7. APIs not needing totals emit zero `COUNT` queries.
8. APIs needing totals match tenant/filter/discriminator predicates in the count query.
9. Counts use `long` for large datasets; avoid casting `totalPages` to `int` prematurely.
10. Inserts/deletes/TTL expirations between data and count queries do not cause the app to imply a snapshot.
11. Post-write queries under real scan consistency; compare `NOT_BOUNDED` and `REQUEST_PLUS` where supported.

### Dynamic data, ordering, and cursors

12. Multiple rows sharing `createdAt` break ties deterministically via document key.
13. First and next keyset pages share identical filters, sort, and comparison operators.
14. Cursors come from the last displayed row, not the look-ahead row.
15. When documents edit sort keys, verify cursor limitations and UI rules.
16. Test `NULL`/`MISSING`/wrongly typed timestamps per data policy.
17. Cursors with mismatched tenant, mismatched sort, expiration, or tampering are rejected.

### Reactive pipeline and performance

18. Zero `block()` calls on WebFlux request paths.
19. Zero `collectList()` calls on unbounded queries.
20. Zero `Flux.skip(...)` simulating deep-page offsets on the client.
21. Async mapping steps preserve SQL++ row order.
22. Cancellations, timeouts, and query exceptions propagate cleanly into the pipeline and monitoring.
23. `EXPLAIN`/query profiles inspected for deep offset, keyset, count, and projections.
24. Benchmark p50/p95 latency, index entries scanned, `Fetch` counts, response bytes, and queries per request.

### Expected results table with `size = 3`

| Existing rows, stationary data | Query `LIMIT 4` receives | API returns | `hasNext` |
| ---: | ---: | ---: | --- |
| 0 | 0 | 0 | false |
| 1 | 1 | 1 | false |
| 3 | 3 | 3 | false |
| 4 | 4 | 3 | true |
| 7 (first page) | 4 | 3 | true |
| 7 (third page, offset 6) | 1 | 1 | false |

Never infer `totalElements = 7` from the third window alone without a reliable total source; ordinary bounded data queries do not supply totals.

## 21. Hands-on exercise

Build three reactive endpoints over the `customers` collection.

**A. Bounded list**

~~~http
GET /customers/suggestions?limit=10
~~~

Requirements: query enforces `LIMIT` in Couchbase; return DTO with display fields only. No `COUNT`. Do not query the entire collection and rely on `Flux.take(10)` as the sole bound.

**B. Feed with `hasNext`**

~~~http
GET /customers/feed?page=2&size=20
~~~

Requirements:

- Validate `page >= 0` and `1 <= size <= 100`.
- Order by `createdAt DESC, META(c).id DESC`.
- SQL++ `OFFSET = page × size` and `LIMIT = size + 1`.
- Return `Mono<CustomerWindow>`.
- Do not run `COUNT`.
- Test `hasNext` with fewer than, equal to, and more than `size` items.

**C. Table with totals**

~~~http
GET /customers/table?page=0&size=20
~~~

Requirements:

- Return page content, `totalElements`, and `totalPages`.
- Use one reactive data query and one reactive count query **sharing identical predicates**.
- Try `Mono.zip` and observe total executed queries.
- Insert/delete documents between the two queries to observe snapshot limits.
- Use `EXPLAIN` to assess count cost separately.

**D. Keyset extension**

~~~http
GET /customers/stream?limit=20&cursor=...
~~~

Convert the feed from offset to SQL++ keyset over (`createdAt DESC`, `META(c).id DESC`), return an opaque cursor, and do not return `nextPageable` as if the cursor were a page number. Test invalid tokens, changed filters, duplicate timestamps, and updated sort keys.

### Self-check questions

1. Does a `Flux<Customer>` automatically carry `totalElements` or `totalPages`?
2. Why does a service-constructed `Mono<Page<Customer>>` differ from a repository-generated `Page`?
3. What metadata does `Pageable` in a reactive repository omit by default even when bounding the query?
4. Why does `collectList()` not execute `COUNT`?
5. To compute `hasNext` with `size = 20`, why do queries typically fetch 21 rows?
6. Why is `PageRequest.of(3, 21)` wrong when the UI wants `page=3, size=20`?
7. Does `Flux.take(20)` guarantee SQL++ scans only 20 index entries?
8. Is `limitRate(20)` equivalent to SQL++ `LIMIT 20`?
9. Why does `Mono.zip(data, count)` not create a snapshot?
10. With `ORDER BY createdAt DESC, id DESC`, what comparison operators appear in the post-cursor keyset condition?
11. Why should arbitrary async `flatMap` be avoided when row order must be preserved?
12. When should you choose cursors over offsets, and when is a dedicated snapshot/export needed?

## 22. Official documentation and version notes

- [Spring Data Commons — Reactive Repositories](https://docs.spring.io/spring-data/commons/reference/repositories/reactive-repositories.html): publisher types and reactive repository contracts.
- [Spring Data — Defining Query Methods](https://docs.spring.io/spring-data/couchbase/reference/repositories/query-methods-details.html): `Pageable`, `Sort`, `Page`/`Slice`, and count costs.
- [Spring Data — Repository Query Return Types](https://docs.spring.io/spring-data/couchbase/reference/repositories/query-return-types-reference.html): supported return types and constraints.
- [Spring Data Couchbase — Couchbase Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): repository queries, Couchbase mapping, `@Query`, and `Pageable`.
- [Couchbase Java SDK — Reactive APIs](https://docs.couchbase.com/java-sdk/current/howtos/concurrent-async-apis.html): reactive APIs, threading, and Reactor.
- [Couchbase Java SDK — SQL++ Queries](https://docs.couchbase.com/java-sdk/current/howtos/sqlpp-queries-with-sdk.html): named parameters, query results, and consistency.
- [Couchbase Server — ORDER BY](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/orderby.html), [LIMIT](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/limit.html), [OFFSET](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/offset.html): pagination syntax and semantics.
- [Couchbase Server — EXPLAIN](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/explain.html): query plan analysis.

**Note:** this lesson presents design patterns and examples for common APIs, yet **reactive repository return types, converters/templates, SDK signatures, and SQL++ optimizations must be verified against the exact Spring Data Couchbase, Java SDK, and Couchbase Server versions locked in your project**. In particular, do not infer that `Pageable` support on a reactive method automatically implies support for every `Mono<Page<T>>` variant.

> **Remember:** In reactive data access, **pagination is a query and result contract**, not an automatic transformation of `Flux`. Put `LIMIT/OFFSET` or seek predicates in Couchbase; use look-ahead for `hasNext`; run a separate `COUNT` only when totals are required; preserve ordering in Reactor; and test against real data. `Pageable` is the input request, whereas `Page`/`Slice` or a cursor window is a result the application must construct intentionally.
