# Page, Slice, and Total Count Query Cost

In **Spring Data Couchbase**, a list API might return 20 customers, yet to display a label like "Page 1/12,435" the system must also know the **total number of customers matching the filter criteria**. Fetching 20 rows and counting every matching row are two distinct problems. On large datasets, computing the total can introduce significant latency and cost.

Spring Data provides two common paginated result types:

- **`Page<T>`**: returns the page content plus metadata for **total elements and total pages**.
- **`Slice<T>`**: returns the page content plus whether **a next page exists**, without needing the total across the entire result set.

This lesson belongs to the **Projections and Pagination** chapter of the **SPRING_DATA_COUCHBASE** module. We combine Spring Data repositories, document mapping, SQL++, `CouchbaseTemplate`/SDK, secondary indexes, and reactive APIs to understand when to pick `Page`, `Slice`, or self-managed bounded queries. The goal is ensuring **accurate data, clear API contracts, and predictable operational cost**, rather than blindly issuing `COUNT(*)` for every list load.

After this lesson, you will be able to:

1. Explain the metadata of `Page`, `Slice`, `List`, and `Pageable`.
2. Write paginated repository methods for Spring Data Couchbase.
3. Analyze why `Page` may require a `COUNT` query, while `Slice` typically uses the `pageSize + 1` technique.
4. Write data SQL++ and count SQL++ sharing identical filter predicates.
5. Distinguish `COUNT` cost from `LIMIT/OFFSET` cost, read `EXPLAIN` plans, and evaluate covering indexes.
6. Decide when you need an exact total, a deferred total, an approximate total, or no total at all.
7. Handle stable sorting, keyset pagination, post-write queries, and concurrent changes.

## 1. The problem: one API, two potential queries

Suppose the system stores customer documents in bucket `shop`, scope `crm`, collection `customers`. Each document has its own ID and body:

~~~json
{
  "fullName": "Tran Minh",
  "email": "minh@example.test",
  "active": true,
  "tier": "GOLD",
  "address": {
    "city": "Da Nang"
  }
}
~~~

An admin screen has three common requirements:

| UI requirement | Information needed | Suitable contract |
| --- | --- | --- |
| Display "20 customers" and a "Load more" button | List and whether a next row exists | `Slice` |
| Display "Page 3/257" and total matching records | List and exact total | `Page` |
| Export or batch-process with its own cursor | Current batch and next position | Keyset/cursor or appropriate streaming |
| Widget "How many active customers are there?" | Only the total | Dedicated `COUNT` query |

On large datasets, the page-fetching query can be fast when backed by an index matching the filter and sort. The count query, however, may have to examine many index entries or documents before producing a result, depending on the index and execution plan.

Suppose there are 2,000,000 customers, 700,000 active: the UI renders 20 rows yet may need the exact total `700000`. You cannot infer count cost from a page size of 20, nor should you claim every `COUNT` scans all documents; the Query Engine can apply appropriate index/count optimizations.

## 2. `Pageable` is the request; `Page` and `Slice` are the results

`Pageable` holds **which page to read**: page number, page size, and sort order. In Spring Data, the first page is **page 0**.

~~~java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

Pageable request = PageRequest.of(
    0,
    20,
    Sort.by(Sort.Order.asc("fullName"),
            Sort.Order.asc("id"))
);
~~~

Distinguish clearly:

- `request.getPageNumber()`: zero-based page number, e.g. `0`.
- `request.getPageSize()`: requested element count, e.g. `20`.
- `request.getOffset()`: elements preceding the page—for the third page (`pageNumber = 2`), this is `40`.
- `request.getSort()`: sort rules that must map properly to the underlying query path.

When creating a `Pageable` for an entity with `@Field` renaming properties or `@Id` mapped to the document key, inspect the generated SQL++. In hand-written SQL++, secondary ordering by ID is expressed reliably via `META(c).id` rather than assuming a `c.id` field exists in JSON.

### `Page` metadata

~~~java
Page<Customer> page = repository.findByActiveTrue(request);

List<Customer> content = page.getContent();
long total = page.getTotalElements();
int totalPages = page.getTotalPages();

boolean hasNext = page.hasNext();
Pageable next = page.nextPageable();
~~~

`Page` implements `Slice`'s metadata and adds totals:

- `getContent()`: elements in the current page.
- `getNumber()`, `getSize()`, `getNumberOfElements()`: page-level metadata.
- `getTotalElements()`: total elements matching the criteria across the full dataset per the count result.
- `getTotalPages()`: page count derived from total elements and page size.
- `hasNext()`: whether a subsequent page exists based on available metadata.

### `Slice` metadata

~~~java
Slice<Customer> slice = repository.findByActive(true, request);

List<Customer> content = slice.getContent();
boolean hasNext = slice.hasNext();
Pageable next = slice.nextPageable();
~~~

`Slice` still provides `getNumber()`, `getSize()`, `getContent()`, and `hasNext()`, but **does not have `getTotalElements()` or `getTotalPages()`**. This is a **data-contract difference**, not merely naming.

## 3. Spring Data Couchbase repository example

Suppose the entity maps to a Couchbase collection:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("crm")
@Collection("customers")
public class Customer {
    @Id
    private String id;

    private String fullName;
    private String email;
    private boolean active;

    // Constructor and getters/setters per project mapping.
}
~~~

A repository can declare **three methods with different return contracts**:

~~~java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;

public interface CustomerRepository
        extends CouchbaseRepository<Customer, String> {

    // For UIs needing total elements and total pages.
    Page<Customer> findByActiveTrue(Pageable pageable);

    // For UIs only needing to know whether a next page exists.
    Slice<Customer> findByActive(boolean active, Pageable pageable);

    // Only needs the content of the requested range.
    List<Customer> findByActiveFalse(Pageable pageable);
}
~~~

These methods use Spring Data Couchbase query derivation. With `Page` and `Slice`, Spring Data applies range limits from `Pageable` where supported by that version's repository and query path.

**Java note:** you cannot declare two methods differing only in return type with the same name and parameters; for example, `Page<Customer> findByActiveTrue(Pageable)` and `Slice<Customer> findByActiveTrue(Pageable)` in the same interface collide in signature. The names in the example differ so the code is valid.

### Calling from a service

~~~java
Pageable pageable = PageRequest.of(
    0, 20, Sort.by("fullName").ascending()
);

Page<Customer> page =
        repository.findByActiveTrue(pageable);

Slice<Customer> slice =
        repository.findByActive(true, pageable);

List<Customer> list =
        repository.findByActiveFalse(pageable);
~~~

In production, use a stable order and add a unique tiebreaker key when needed (such as the document key). Check how `Sort.by("id")` maps in Spring Data Couchbase; if full control is needed, use explicit SQL++ `ORDER BY c.fullName, META(c).id`.

### Can `PagingAndSortingRepository` be used?

Spring Data Couchbase supports N1QL/SQL++ pagination and repositories provide suitable `findAll(Pageable)` methods. However, the inheritance hierarchy of repository interfaces has changed across Spring Data generations; in newer versions, `PagingAndSortingRepository` is a fragment that can be combined with a CRUD repository. Inspect the actual interfaces in your project's dependencies rather than assuming every `CrudRepository` already includes `findAll(Pageable)`.

## 4. `Page` may issue an extra `COUNT`

To build a `Page`, Spring Data needs the total matching elements whenever it cannot be inferred from the current result.

Conceptual example of the two corresponding queries:

~~~sql
-- Fetch 20 active customers for the first page.
SELECT META(c).id AS id,
       c.fullName AS fullName,
       c.email AS email
FROM `shop`.`crm`.`customers` AS c
WHERE c.active = TRUE
ORDER BY c.fullName, META(c).id
LIMIT 20 OFFSET 0;
~~~

~~~sql
-- Count all customers matching the same filter.
SELECT COUNT(1) AS total
FROM `shop`.`crm`.`customers` AS c
WHERE c.active = TRUE;
~~~

The data query has `LIMIT`/`OFFSET`; the count query **must not carry the page's `LIMIT`/`OFFSET`** when the goal is the total across the whole filtered set. Filter conditions must match, including entity-type, scope/collection, tenant, status, and data-visibility constraints.

Do not state "`Page` always runs exactly two queries" as an absolute rule:

- Spring Data typically needs a `COUNT` query to obtain the total.
- In some cases, the total can be **inferred** from the actual result count (for example, the first page has fewer elements than the page size) and the count query skipped; the exact optimization depends on the repository path and version.
- A `Page` constructed by application code can use a total supplied from another source.
- Custom queries, groupings, joins, or aggregations may count differently or fail to work with default derived counting.

What must be verified is the **actual number of SQL++ queries sent to Couchbase** and the separate latency of the data query and count query, not merely the declared Java return type.

## 5. `Slice` typically uses the `pageSize + 1` technique

`Slice` only needs to know whether a next element exists. With `pageSize = 20`, the common approach requests up to **21 rows**:

~~~sql
SELECT META(c).id AS id,
       c.fullName AS fullName,
       c.email AS email
FROM `shop`.`crm`.`customers` AS c
WHERE c.active = TRUE
ORDER BY c.fullName, META(c).id
LIMIT 21 OFFSET 0;
~~~

Idea:

1. The query requests at most 21 rows.
2. If **21 rows** come back, return the first 20 rows and set `hasNext = true`.
3. If **0 to 20 rows** come back, return all of them and set `hasNext = false`.
4. No `COUNT(1)` is executed just to find a total.

Example with page size 3:

| Rows returned by query (limit 4) | Rows placed in `Slice` | `hasNext` |
| ---: | ---: | --- |
| 0 | 0 | false |
| 1 | 1 | false |
| 3 | 3 | false |
| 4 | 3 | true |

`Slice` is specified by Spring Data Commons with this look-ahead mechanism. How a given module emits it should be verified by inspecting the SQL++ on the Spring Data Couchbase version in use.

**Important requirement:** If a query uses `LIMIT 20` equal to the page size and tries to infer `hasNext = false` just because 20 rows arrived, the conclusion will be wrong. To know whether a next page exists, you need the extra look-ahead row, a next-page existence query, or a reliable cursor mechanism.

### `Slice` does not mean every query is cheap

`Slice` avoids the `COUNT` needed for total metadata, yet still pays for:

- Filtering/sorting to locate matching rows.
- `OFFSET` when users jump to distant pages.
- Network transfer and object mapping for the page, even if one extra row is read.
- Index scan consistency or sorting when the query plan is suboptimal.

If a user jumps to page 100,000, an offset-based `Slice` can still be slow. Dropping `COUNT` addresses only **one** part of pagination cost.

## 6. How does `List<T>` with `Pageable` differ from `Slice<T>`?

If the goal is solely fetching a bounded list, a repository can return `List<T>` alongside a `Pageable` parameter:

~~~java
List<Customer> findByActiveFalse(Pageable pageable);
~~~

Returning `List` typically applies only the limit/sort/range without generating `Page` total metadata; nor does it provide `Slice.hasNext()` automatically.

Comparison:

| Criterion | `Page<T>` | `Slice<T>` | `List<T>` + `Pageable` |
| --- | --- | --- | --- |
| Page content | Yes | Yes | Yes |
| Knows current page | Yes | Yes | Caller keeps `Pageable` |
| Has `hasNext()` | Yes | Yes | Not built in |
| Has total elements | Yes | No | No |
| Has total pages | Yes | No | No |
| May trigger `COUNT` | Yes | Usually no | Usually no |
| Usually needs 1-row look-ahead | Not required | Yes | Not automatic |
| Best-fit UI | Tables with total-based paging | "Load more", infinite scroll | Simple bounded lists |

The table above describes typical Spring Data contracts and behavior. Verify custom repository paths and library versions when exact query counts must be guaranteed.

## 7. What does counting totals in SQL++ cost?

A `COUNT(1)` query often looks tiny:

~~~sql
SELECT COUNT(1) AS total
FROM `shop`.`crm`.`customers` AS c
WHERE c.active = TRUE;
~~~

Yet its cost depends on:

- **Predicate selectivity:** how many documents or index entries are examined?
- **Indexes:** is there a suitable secondary index to filter and count from the index?
- **Query structure:** are there `DISTINCT`, `JOIN`, `GROUP BY`, `UNNEST`, or expensive expressions/functions?
- **Data volume:** counting a huge set can still take substantial work even though the response payload is a single number.
- **Consistency level:** query scan consistency settings can affect latency and freshness.
- **System load:** Query/Index Service resources, concurrent queries, and page requests per second.

Do not confuse **a few-byte response** with **the work required to compute it**. A count query may return `{"total": 700000}` after processing many entries.

Conversely, it is wrong to say every `COUNT` must read every full document body. The SQL++ optimizer can use index scans or count optimizations when the query and index align. Always inspect the concrete execution plan.

### How does `COUNT(1)` differ from `COUNT(c.email)`?

In SQL++, `COUNT(1)` counts every input row passing the filter, because the expression `1` always has a value. `COUNT(c.email)` counts rows whose `email` value is **not `NULL`/`MISSING`**; therefore its total can be smaller on heterogeneous data.

~~~sql
SELECT COUNT(1) AS allActive,
       COUNT(c.email) AS withEmail
FROM `shop`.`crm`.`customers` AS c
WHERE c.active = TRUE;
~~~

Never replace counting all results with `COUNT(field)` if that field can be absent or null. `COUNT(DISTINCT c.email)` is a different question altogether: counting **distinct email values**, not customer documents.

## 8. Filters in the data query and count query must match

Suppose the system is multi-tenant and one collection holds multiple document types. The data query filters:

~~~sql
SELECT META(c).id AS id,
       c.fullName AS fullName,
       c.email AS email
FROM `shop`.`crm`.`customers` AS c
WHERE c.active = TRUE
  AND c.tenantId = $tenantId
  AND c.type = "customer"
ORDER BY c.fullName, META(c).id
LIMIT $limit OFFSET $offset;
~~~

The corresponding count query must use the exact same predicate:

~~~sql
SELECT COUNT(1) AS total
FROM `shop`.`crm`.`customers` AS c
WHERE c.active = TRUE
  AND c.tenantId = $tenantId
  AND c.type = "customer";
~~~

If the count drops `tenantId` or `type`, the UI displays wrong totals and may inadvertently leak aggregate counts outside authorized boundaries. In Spring Data Couchbase, entity discriminator filters can be supplied via `#n1ql.filter`/mapping for entity queries; hand-written `@Query` statements must verify that they apply appropriately.

For queries with `JOIN`, `UNNEST`, or `DISTINCT`, the post-join row count can **differ from the number of distinct entities**. Never take `COUNT(1)` on the base source and assume it equals the row count of a grouped or distinct query without analyzing query structure.

### A count can be accurate yet not match the instantaneous page content

Two SQL++ statements are usually two independent reads. If inserts, deletes, or filter-changing updates occur between fetching the page and running the count, the total can **differ from the dataset state that produced the page**.

This is not automatically a Spring Data bug. When strict snapshot consistency between page data and total is required, investigate transactional/snapshot reading patterns supported by Couchbase Server rather than assuming two separate queries observe the same point in time.

## 9. Optimizing COUNT starts with indexes and `EXPLAIN`

Example creating an index for the list's filter and sort:

~~~sql
CREATE INDEX ix_customer_active_name
ON `shop`.`crm`.`customers` (active, fullName);
~~~

Then inspect **both plans**, because the data query and the count query have different optimization goals.

~~~sql
EXPLAIN
SELECT META(c).id AS id,
       c.fullName AS fullName,
       c.email AS email
FROM `shop`.`crm`.`customers` AS c
WHERE c.active = TRUE
ORDER BY c.fullName, META(c).id
LIMIT 20 OFFSET 0;
~~~

~~~sql
EXPLAIN
SELECT COUNT(1) AS total
FROM `shop`.`crm`.`customers` AS c
WHERE c.active = TRUE;
~~~

When reading `EXPLAIN`/query profiles, check:

1. Which index does each query pick, and does it scan many entries?
2. Is there a document-body `Fetch` step, or does the index cover the query?
3. Are there separate sort steps, post-index filters, or costly aggregations?
4. Is indexer-level count optimization applied (when supported by the plan/version)?
5. Are `LIMIT`/`OFFSET` pushed down to the indexer, or handled in the Query Service?
6. What is the count query's latency, and how does it affect API p95/p99?

`COUNT` does not need all display fields from the data query; a narrow index for filtering/counting may suffice. Conversely, a covering index supplying every display field is wider and increases storage, write, and index-update costs. **Do not add indexes just because count is slow without inspecting the plan first.**

### `LIMIT/OFFSET` pushdown is not guaranteed

Couchbase can push pagination down to the Index Service under certain conditions. If a query uses multiple indexes, `JOIN`, or an `ORDER BY` misaligned with index order, the Query Service may have to process more data. Thus `LIMIT 20` does not by itself prove a query is cheap, especially with very large `OFFSET` values.

## 10. Spring Data `@Query` with `Pageable`: avoid duplicate pagination clauses

When writing inline N1QL/SQL++ queries on repository methods taking `Pageable` or `Sort`, Spring Data Couchbase can append sorting/pagination clauses to the query automatically.

Typical entity query pattern:

~~~java
import org.springframework.data.couchbase.repository.Query;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;

@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} AND active = $1")
Page<Customer> searchByActive(boolean active, Pageable pageable);
~~~

In this case, **let `Pageable` handle pagination** and do not hardcode `ORDER BY`, `LIMIT`, or `OFFSET` in the inline query string. Spring Data Couchbase documentation warns that mixing those clauses with pageable/sort parameters can produce invalid SQL++ because clauses are appended a second time.

For derived queries, Spring Data knows the predicate and can build a matching count query for `Page` in supported scenarios. For complex custom queries (`JOIN`, `GROUP`, `DISTINCT`, aliases, aggregations), inspect:

- The actual SQL++ generated for the **data query**.
- The actual SQL++ (if any) used for the **count query**.
- Whether `COUNT` measures the **business result total**, not raw source document counts by mistake.
- Whether results map to the expected type (entity/projection/DTO).
- Whether entity-type and tenant filters are present.

If a valid count cannot be derived automatically from a complex query, separate the data and count logic into a custom repository/service with explicit SQL++; do not rely on auto-generated counts without integration tests.

## 11. Implementing `Slice` manually with SQL++ to control query count

When you need a lean projection and want to guarantee no total query runs, you can use the Couchbase Java SDK inside a custom repository.

DTO definition:

~~~java
public record CustomerCard(String id, String fullName, String email) {}
~~~

Example page-loading method with look-ahead:

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryResult;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;
import org.springframework.data.domain.SliceImpl;
import org.springframework.data.domain.Sort;
import java.util.List;

import static com.couchbase.client.java.query.QueryOptions.queryOptions;

// Illustrative method placed in a service/custom repository holding Cluster.
public Slice<CustomerCard> loadActiveSlice(
        Cluster cluster, int pageNumber, int pageSize) {

    if (pageNumber < 0 || pageSize < 1 || pageSize > 200) {
        throw new IllegalArgumentException("Invalid paging request");
    }

    Pageable pageable = PageRequest.of(
            pageNumber,
            pageSize,
            Sort.by("fullName").ascending()
                .and(Sort.by("id").ascending()));

    String statement = """
        SELECT META(c).id AS id,
               c.fullName AS fullName,
               c.email AS email
        FROM `shop`.`crm`.`customers` AS c
        WHERE c.active = TRUE
        ORDER BY c.fullName, META(c).id
        LIMIT $limit OFFSET $offset
        """;

    JsonObject parameters = JsonObject.create()
            .put("limit", pageSize + 1)
            .put("offset", pageable.getOffset());

    QueryResult queryResult = cluster.query(
            statement,
            queryOptions().parameters(parameters));

    List<CustomerCard> fetched = queryResult.rowsAsObject()
            .stream()
            .map(row -> new CustomerCard(
                    row.getString("id"),
                    row.getString("fullName"),
                    row.getString("email")))
            .toList();

    boolean hasNext = fetched.size() > pageSize;
    List<CustomerCard> content = hasNext
            ? fetched.subList(0, pageSize)
            : fetched;

    return new SliceImpl<>(content, pageable, hasNext);
}
~~~

The sample assumes `Cluster` is configured, the DTO is valid, and sorting is restricted to name and document key. `Sort` metadata in `PageRequest` stays aligned with the executed `ORDER BY`; the method does not allow callers to pick arbitrary sorts.

**Key points:**

- The query selects only the three chosen fields rather than sending full entity bodies.
- `LIMIT` is `pageSize + 1` to determine `hasNext`.
- There is no `COUNT` query in this execution path.
- `SliceImpl` is the Spring Data result holding `hasNext`, `getContent`, and `nextPageable`.
- `pageSize` is bounded to prevent requests from returning excessive data.
- Even without counting, `OFFSET` remains costly when `pageNumber` is large.
- The SDK query in this example must be tested with your application's indexes, consistency, and mapping; data mapping is not automatically guaranteed by Spring Data converters.

### What if you want `Page` from the SQL++ SDK?

You need an appropriate total and then construct `PageImpl`:

~~~java
// Illustrative snippet once page content and total from COUNT are obtained.
// Both the data query and count query must share the same business filters.
Page<CustomerCard> page = new PageImpl<>(
        content,
        pageable,
        total
);
~~~

If an exact total is required, you must run a count query or use a consistently managed total source. Constructing `PageImpl` manually **does not make counting free**; it merely moves responsibility for fetching `total` to the application. When data changes between the two queries, you must accept or handle the consistency trade-off.

## 12. Techniques to avoid or defer `COUNT`

Not every endpoint needs a record total **on every single request**.

### 12.1. Switch the UI to "Load more"

If the UX only needs a **Load more** button, use `Slice` and `hasNext`. This is usually the simplest solution because it eliminates counting on every page transition.

### 12.2. Count only when the user asks

For instance, a list page loads quickly with `Slice`; the user has a "Show total results" button that invokes a separate count endpoint only when clicked. This keeps list loading fast while still supporting total-count needs.

### 12.3. Cache counts per filter

For popular filters where second-by-second accuracy is unnecessary, you can cache counts keyed by:

- Tenant/access permissions and normalized filter set.
- Entity type, status, and query predicates.
- Computation timestamp and cache TTL.

Define an invalidation policy or staleness tolerance clearly. Never share a single cached total across different tenants or different filters.

### 12.4. Use approximate totals and label them clearly

A dashboard might only need "about 700k customers." That figure can come from a purpose-built statistics/aggregation pipeline. **Do not label an approximate number or a number out of sync with the current predicate as an "exact total."**

### 12.5. Some cases can infer the total from page results

If the first page receives fewer than `pageSize` items (with no client-side filtering issues), the total can be inferred from the returned items. Certain Spring Data mechanisms leverage this to skip running `COUNT`.

This is a **situational optimization**, not a replacement for counting when result sets span multiple pages. Verify actual behavior on the query path in use.

## 13. Large `OFFSET`: switch to keyset pagination when appropriate

Skipping counts does not fix large `OFFSET` values. For lists ordered ascending by `fullName` and document key, you can use **keyset pagination**:

~~~sql
-- First page.
SELECT META(c).id AS id,
       c.fullName AS fullName,
       c.email AS email
FROM `shop`.`crm`.`customers` AS c
WHERE c.active = TRUE
ORDER BY c.fullName, META(c).id
LIMIT 21;
~~~

After displaying 20 records, the client keeps the sort values of the **20th row** as the cursor:

~~~json
{
  "afterFullName": "Tran Minh",
  "afterId": "customer::42"
}
~~~

Query for the next page:

~~~sql
SELECT META(c).id AS id,
       c.fullName AS fullName,
       c.email AS email
FROM `shop`.`crm`.`customers` AS c
WHERE c.active = TRUE
  AND (
      c.fullName > $afterFullName
      OR (
          c.fullName = $afterFullName
          AND META(c).id > $afterId
      )
  )
ORDER BY c.fullName, META(c).id
LIMIT 21;
~~~

Meaning:

- The next-page query finds records **following the cursor pair** in exact sort order.
- `META(c).id` breaks ties because names can duplicate.
- No total page count is needed, and no growing `OFFSET` needs to be skipped.
- Indexes and query plans must match the range predicate, sort order, and `OR` expression; **never assert keyset is always faster** for every query.
- Define consistent handling for `NULL`/`MISSING` in sort fields.
- If documents are inserted/deleted or `fullName` changes between reads, the result set can still shift; keyset does not create a session-wide snapshot.
- For cursors exposed in public APIs, validate format, scope/tenant, and matching filter predicates; never trust arbitrary input.

When the UI requires jumping straight to "page 1,500," keyset is less convenient than absolute page numbers. Choose according to actual navigation needs.

## 14. COUNT, Page/Slice, and Couchbase consistency

The Couchbase Query Service uses secondary indexes and offers scan consistency options. A page query followed by a count query **is not automatically a transactional snapshot**.

For example, after a new customer is added:

1. The page query runs with a given scan consistency and sees one dataset state.
2. A new document is written successfully.
3. The count query runs afterward and sees a different total from the page query's point in time.

Conversely, if the index has not yet caught up under the current consistency policy, either the page query or count query may miss recently written changes. If business rules require read-after-write, choose a scan consistency supported by the SDK/Spring Data and account for its latency impact.

Key points:

- `REQUEST_PLUS` can wait for the index to catch up to the request timestamp, helping see recent changes at the cost of extra wait latency.
- Proper consistency configuration **still does not guarantee** two independent queries see the same snapshot while data keeps changing.
- An admin table can usually tolerate tiny count discrepancies; an audit report may need snapshot/transaction mechanisms or a dedicated aggregation pipeline.
- Never use CAS to turn page results or `COUNT` into a collection-wide snapshot. CAS protects **one document's** version on mutation, not consistency across aggregate queries.

### TTL and count

Documents with TTL can expire while a user browses a list. Thus `Page.getTotalElements()` represents the total computed at the time of the count query under the configured consistency, **not a permanent guarantee**. The UI should not treat `totalPages` as an invariant when inserts, deletes, or TTL expirations occur.

## 15. Combining pagination with projections

A row needing only ID, name, and email:

~~~sql
SELECT META(c).id AS id,
       c.fullName AS fullName,
       c.email AS email
FROM `shop`.`crm`.`customers` AS c
WHERE c.active = TRUE
ORDER BY c.fullName, META(c).id
LIMIT 20 OFFSET 0;
~~~

Projection reduces **each row's size**, `Slice` avoids counting, and `LIMIT` bounds **row count**. These are three separate optimizations:

| Optimization | Main impact | What it does not solve |
| --- | --- | --- |
| Select fewer fields via SQL++ projection | Payload size, JSON mapping | Count cost and large offsets |
| Use `Slice` instead of `Page` | No total/count needed for `hasNext` | Sorting, scanning, offsets, non-covering queries |
| Use keyset instead of large offset | Avoids skipping prior pages in many cases | Requires cursor, fitting index, still sees live mutations |
| Fitting covering index | Can reduce body `Fetch` and aid filter/sort | Not free in storage or write amplification |
| Cached count | Reduces how often totals are computed | Total may be stale; needs invalidation policy |

If a repository returns an interface projection or DTO, verify whether the actual SQL++ selects fewer fields or materializes full entities first. Declaring `Slice<CustomerSummary>` does not automatically make the query index-only. Testing data, generated queries, and execution plans are three separate checks.

## 16. Reactive APIs do not eliminate COUNT cost automatically

Spring Data Couchbase offers reactive repositories/templates, and the Couchbase Java SDK offers reactive APIs. In WebFlux, avoid blocking the event loop while waiting for queries or counts.

Conceptual example using a reactive query path:

~~~java
// Pseudocode: adapt the API to the SDK/version in use.
Mono<List<CustomerCard>> firstTwentyOne = queryActiveRowsReactive(21);

Mono<Slice<CustomerCard>> firstSlice = firstTwentyOne
    .map(rows -> {
        boolean hasNext = rows.size() > 20;
        List<CustomerCard> content =
                rows.subList(0, Math.min(rows.size(), 20));
        return new SliceImpl<>(
                content,
                PageRequest.of(0, 20),
                hasNext);
    });
~~~

This pseudocode shows the look-ahead pattern: a reactive query returns up to 21 rows, then wraps them in a `Slice`. `queryActiveRowsReactive` is an application-defined helper, not a built-in SDK API.

If the UI needs `Page` with totals, the reactive service must still organize a corresponding **count path**. Reactive queries do not make `COUNT` cheaper; they change the asynchronous execution and thread management model. In particular, do not assume every reactive repository version supports `Mono<Page<T>>` or `Mono<Slice<T>>` directly; verify supported return types and pagination features in your Spring Data Couchbase version.

## 17. Selection table for product design

| Business requirement | Type to start with | Key notes |
| --- | --- | --- |
| List with a "Load more" button | `Slice<T>` | `pageSize + 1`; no total needed |
| Table allowing jumping to last page via total | `Page<T>` | Needs accurate count and acceptable cost |
| Dashboard showing only a single number | Dedicated count query | Do not return a page of items just for the total |
| Autocomplete returning at most 10 suggestions | `List<T>` or bounded query | No count/page metadata needed |
| Exporting millions of records | Cursor/keyset/streaming | Bound memory, timeouts; never load all at once |
| Lists browsing very deep pages | Keyset and cursor if UX permits | Ensure deterministic sort and matching index |
| Group/distinct reports with complex totals | Custom data query + semantically right count | Do not trust automatic counts untested |
| UI needing approximate total | `Slice` + independent approximate total | Label timestamp and approximation clearly |
| Continuously inserted/deleted data | `Slice` or `Page` with explicit consistency policy | Do not expect a fixed total across requests |

The deciding factor is **what information the UI truly needs**. If the total is never shown, do not force the system to compute it on every request.

## 18. Common mistakes

### Mistake 1 — "Page is always fast because it only fetches 20 rows"

`Page` can run an independent `COUNT` over the full filtered dataset. Overall latency may be dominated by counting, index scans, or sorting; measure each query separately.

### Mistake 2 — "Slice always runs a single query and is always fast"

The `Slice` contract avoids totals, but concrete implementations and query paths can vary; on deep pages, `OFFSET` still drives up cost. Inspect the actual SQL++ and profile.

### Mistake 3 — "20 rows came back, so total = 20"

`getNumberOfElements()` is the row count on the current page, not `getTotalElements()`. `Slice` has no total. Never infer the total from a full page's row count.

### Mistake 4 — "COUNT uses the same LIMIT as the data query"

A count computing the full dataset total **must not include the page's `LIMIT/OFFSET`**, unless the business requirement truly intends counting just that slice. Test the first, middle, and last pages separately.

### Mistake 5 — "Switched Page to Slice while keeping 'Page x/y' UI"

`Slice` does not know `y`. Either update the API contract and UI, or provide a separate count endpoint/source. Never fabricate a total from `hasNext`.

### Mistake 6 — "Data query filters by tenant, count query does not"

Totals will be wrong and may leak out-of-scope counts. Both queries must share identical business predicates, discriminators, and access checks.

### Mistake 7 — "Having ORDER BY makes pagination stable"

If sorting by `fullName` when many documents share a name, ordering among ties can be nondeterministic. Add a unique tiebreaker such as `META(c).id`, while still accounting for concurrent changes.

### Mistake 8 — "Accurate count means page data is always consistent"

Two independent queries can observe different points in time. TTL and mutations can also shift totals between requests. Define an acceptable discrepancy tolerance for the API.

### Mistake 9 — "COUNT scans all document bodies"

Count plans can use indexes and indexer optimizations. Rely on `EXPLAIN` and measurements rather than guessing from `COUNT` syntax.

### Mistake 10 — "@Query + Pageable automatically accepts hand-written LIMIT/OFFSET"

Spring Data Couchbase may append `ORDER BY/LIMIT/OFFSET` to inline queries taking pageable/sort parameters; duplicating those clauses manually easily produces invalid SQL++. Keep pagination control in one place.

## 19. Practical verification and optimization workflow

1. **Clarify the UI contract:** do you need an exact total, only `hasNext`, or just a bounded list?
2. **Pick the result type:** `Page`, `Slice`, or `List`/cursor; define the matching API response.
3. **Bound page sizes sensibly:** cap maximum size at the API; reject negative pages, size 0, oversized requests, and infeasible offsets.
4. **Pick deterministic ordering:** sort by business field then ID when needed; verify Spring Data mapping or write explicit SQL++.
5. **Inspect the data query:** payload, projection, predicate, `LIMIT`/`OFFSET`, and index plan.
6. **Inspect the count query:** does it run, how many times, do filters match the data query, and what are its latency and scan counts?
7. **Check `EXPLAIN` for both:** index choice, `Fetch`, sorting, count optimization, and pagination pushdown.
8. **Measure with realistic workloads:** first page, middle pages, deep offsets, narrow/broad filters, concurrent requests; inspect p50/p95/p99.
9. **Test mutating data:** inserts/deletes, updates altering filter membership, TTL expiration, and read-after-write.
10. **Consider dropping `COUNT` when unneeded:** `Slice`, lazy count, caching/estimates, and explicit UI updates.
11. **Optimize deep pages:** appropriate keyset/cursor and indexes aligned with predicates/sort.
12. **Lock in behavior with integration tests:** verify semantic count accuracy, `hasNext` correctness, tenant isolation, and expected query count.

### Minimal test matrix

| Initial data, `pageSize = 3` | Expected for `Page` | Expected for `Slice` |
| --- | --- | --- |
| 0 records | total = 0, empty content | empty content, `hasNext=false` |
| 2 records | total = 2, first page has 2 | first page has 2, `hasNext=false` |
| 3 records | total = 3, single page | first page has 3, `hasNext=false` |
| 4 records | total = 4, two pages | first page has 3, `hasNext=true` |
| 7 records, request page 1 | total = 7, page 1 has 3 | page 1 has 3, `hasNext=true` |
| 7 records, request page 2 | total = 7, last page has 1 | page 2 has 1, `hasNext=false` |

These are the logical expectations on a dataset unchanging between reads. With concurrent mutations, tests must specify scan consistency and how changing counts are handled.

## 20. Hands-on exercise

Build two endpoints against the same `customers` collection:

- `GET /customers?page=0&size=20` returning the list along with `totalElements`/`totalPages` for an admin table.
- `GET /customers/feed?page=0&size=20` returning the list and `hasNext`, **without** computing a total just to render a "Load more" button.

Requirements:

1. Seed 41 active documents, some with duplicate `fullName` values and some missing `email`.
2. Use repository methods returning `Page<Customer>` for the admin endpoint and `Slice<Customer>` for the feed.
3. Verify the first page at `size=20` has `hasNext=true`, while page 2 has 1 record and `hasNext=false`.
4. Inspect `Page` totals and the actual data and count SQL++ queries; record how many queries executed.
5. Try `@Query` with `Pageable` **without** manually writing `ORDER BY`/`LIMIT`/`OFFSET` inside the inline query string.
6. Write a custom SDK variant that `SELECT`s only ID/name/email, fetches `size+1`, and returns `SliceImpl`.
7. Use `EXPLAIN` to compare the data query and count query before and after evaluating indexes.
8. Test deep pages to observe the `OFFSET` issue, then write a keyset query using `fullName` and `META(c).id`.
9. Insert/delete documents between the page query and count query; document the UX contract when totals no longer match instantaneously.
10. If using a reactive service, verify the pipeline stays non-blocking and counts run only when needed.

### Self-check questions

1. Which metadata does `Page` have that `Slice` lacks?
2. Why does `Slice` need to fetch `pageSize+1` rows?
3. Why can you not infer the total from 20 rows on a full page?
4. When can `Page` skip running a `COUNT` query?
5. Under what circumstances can `COUNT` be computed from an index instead of reading every document body?
6. Why does a large `OFFSET` remain slow even after switching from `Page` to `Slice`?
7. In multi-tenant data, which predicates must the data query and count query share?
8. Why do `Page` and a separate count query not automatically form a consistent snapshot?
9. When is keyset pagination better suited than absolute page numbers?
10. Why should an API with only a "Load more" button avoid computing a total on every request?

## 21. Official documentation and version notes

- [Spring Data Couchbase — Query Methods](https://docs.spring.io/spring-data/couchbase/reference/repositories/query-methods-details.html): `Pageable`, `Page`, `Slice`, `List`, and count query cost.
- [Spring Data Couchbase — Couchbase Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): N1QL/SQL++, repository pagination, and notes on inline `@Query` combined with `Pageable`/`Sort`.
- [Spring Data Couchbase — Query Return Types](https://docs.spring.io/spring-data/couchbase/reference/repositories/query-return-types-reference.html): `Page` and `Slice` return types.
- [Spring Data Commons — Paging and Sorting](https://docs.spring.io/spring-data/commons/reference/repositories/query-methods-details.html): result structure, count queries, and look-ahead.
- [Couchbase Server — Index Pushdowns](https://docs.couchbase.com/server/current/indexes/index_pushdowns.html): conditions under which the optimizer can push `LIMIT`/`OFFSET` down to the Index Service.
- [Couchbase SQL++ — LIMIT Clause](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/limit.html): limiting results.
- [Couchbase SQL++ — EXPLAIN](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/explain.html): execution plan analysis.

Repository features, count optimizations, and query-generation strategies can vary across **Spring Data Couchbase, Couchbase Java SDK, and Couchbase Server** versions. Cross-check your actual dependencies and measure the SQL++ executed on your system before committing to query counts or cost guarantees.

> **Remember:** `Page` returns **content + total**, so it may pay the price of `COUNT`. `Slice` returns **content + hasNext** by looking ahead one extra row and usually avoids counting. Whichever type you choose, real-world performance still depends on filter predicates, indexes, `OFFSET`, projection size, consistency, and UI requirements.
