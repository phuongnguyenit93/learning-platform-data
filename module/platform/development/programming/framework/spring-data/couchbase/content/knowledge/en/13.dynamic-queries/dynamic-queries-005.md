# Sorting, Limiting, and Pagination in Dynamic Queries

## 1. Why Can a Query with Correct Filters Still Yield Hard-to-Use Results?

Suppose a sales admin page lets users search orders by customer, status, and time range. A request such as "fetch the 20 newest orders for the current store" requires solving **three problems** after filtering:

1. **Sorting:** determine the order of orders, such as descending creation time.
2. **Limiting:** fetch only an amount appropriate for the UI and infrastructure on each call.
3. **Pagination:** determine which 20 records belong to the requested page and how to navigate to the next page.

Without `ORDER BY`, the database **does not guarantee return order**. If you sort only by timestamp when multiple orders share the exact same timestamp, the relative order of tied orders is also underdetermined. When a user switches pages, this can cause duplicate or missing orders.

This lesson belongs to the **Dynamic Queries** chapter of **SPRING_DATA_COUCHBASE**, the foundation for building a Couchbase access layer with **Spring Data** using document mapping, repositories, `CouchbaseTemplate`, and SQL++. It connects sorting and pagination to bucket/scope/collection design, indexes, operability, consistency, TTL, CAS, transactions, and choosing reactive APIs.

After this lesson, you will be able to:

- Use SQL++ `ORDER BY`, `LIMIT`, and `OFFSET` and understand their exact evaluation order.
- Apply `Sort`, `PageRequest`, `Pageable`, `Query.with(...)`, `Query.limit(...)`, and `Query.skip(...)`.
- Build a dynamic filtering/sorting API with field allowlists, page size limits, and mandatory tenant conditions.
- Distinguish `List`, `Page`, `Slice`, and total counts from a count query.
- Recognize the limits of offset pagination and use keyset/cursor pagination when deep traversal is required.
- Verify indexes suitable for `ORDER BY` and understand risks when documents are inserted, updated, or expire via TTL between reads.

> **Version note:** Code examples use Java 17+, Spring Data Couchbase 5.x/6.x, and Couchbase Java SDK 3.x. The API signatures `Query.with(Pageable)`, `Query.skip(long)`, and `Query.limit(int)` match the official API; verify mapping and your exact Spring Boot version in real projects.

## 2. Data Model and Deterministic Sorting Rules

Suppose the entity defines these properties:

```java
import java.math.BigDecimal;
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;

@Document
public class OrderDocument {
    @Id
    private String id;

    private String tenantId;
    private String orderNumber;
    private String customerId;
    private String status;
    private BigDecimal total;
    private long createdAtMillis;

    // Constructors, getters, and setters omitted.
}
```

Example JSON stored in the `shop.sales.orders` collection:

```json
{
  "tenantId": "store-01",
  "orderNumber": "SO-2026-0105",
  "customerId": "customer-42",
  "status": "PAID",
  "total": 650000,
  "createdAtMillis": 1792992000000
}
```

In this example, **Java property names match JSON field names** so we can focus on pagination. If your project uses `@Field("created_at_ms")`, hand-written SQL++ must reference `created_at_ms`, while Spring Data APIs taking property paths must be verified against the converter of your running version. `@Id` represents the document key, which can be accessed in SQL++ via `META(o).id`.

**Business assumptions:** each `orderNumber` is unique within a `tenantId` and never changes when the order is updated. `createdAtMillis` is assigned once at creation and never modified afterward. This assumption is critical when using the `(createdAtMillis, orderNumber)` pair for total ordering and cursor pagination.

Example of five orders in the same tenant, already filtered by `status = "PAID"`:

| Order by Descending Time | `orderNumber` | `createdAtMillis` | Notes |
| ---: | --- | ---: | --- |
| 1 | SO-0105 | 1792992000000 | Same timestamp as SO-0104 |
| 2 | SO-0104 | 1792992000000 | Same timestamp as SO-0105 |
| 3 | SO-0103 | 1792905600000 | |
| 4 | SO-0102 | 1792819200000 | |
| 5 | SO-0101 | 1792732800000 | |

If you only use `ORDER BY createdAtMillis DESC`, SO-0104 and SO-0105 could swap positions. Therefore, add a **deterministic tie-breaker key**:

```sql
SELECT o.orderNumber, o.status, o.createdAtMillis
FROM `shop`.`sales`.`orders` AS o
WHERE o.tenantId = $tenantId
  AND o.status = $status
ORDER BY o.createdAtMillis DESC, o.orderNumber DESC;
```

SQL++ evaluates `ORDER BY` keys from left to right. The second key only determines order when the first key is equal. This ordering keeps **a static dataset** paginated consistently; it does not create an immutable snapshot under concurrent writes.

### 2.1. ASC, DESC, and Missing Fields

- `ASC`: ascending, the default if no direction is specified.
- `DESC`: descending.
- `ORDER BY total DESC, orderNumber ASC`: higher-total orders come first; tied orders are sorted by ascending order number.
- `NULL` and `MISSING` have specific ordering rules in SQL++. You can use `NULLS FIRST`/`NULLS LAST` when needed, though it is better to define missing-data behavior clearly and keep field types consistent.
- When a single field mixes numbers and strings, ordering follows JSON type comparison rules, which usually **differs** from business expectations. Timestamps should be stored uniformly as numbers or consistently formatted date strings.

Do not use `ORDER BY` on a field allowed to be `MISSING` and assume pagination remains meaningful. For specialized filters, consider mandatory field constraints, `IS VALUED` predicates, or an explicit policy for sorting missing values.

## 3. SQL++: How Are LIMIT and OFFSET Applied?

```sql
SELECT o.orderNumber, o.createdAtMillis
FROM `shop`.`sales`.`orders` AS o
WHERE o.tenantId = $tenantId
  AND o.status = $status
ORDER BY o.createdAtMillis DESC, o.orderNumber DESC
LIMIT 2 OFFSET 2;
```

With the five rows in the table above, this query returns **SO-0103 and SO-0102**: it skips the first two rows in the defined order, then takes at most two rows.

| `page` (0-indexed) | `size` | `OFFSET` | Expected Result |
| ---: | ---: | ---: | --- |
| 0 | 2 | 0 | SO-0105, SO-0104 |
| 1 | 2 | 2 | SO-0103, SO-0102 |
| 2 | 2 | 4 | SO-0101 |
| 3 | 2 | 6 | Empty array |

Offset pagination formula:

\[
\text{OFFSET} = \text{page} \times \text{size}
\]

Here `page >= 0`, `size > 0`, and `LIMIT` equals `size`. Couchbase applies `ORDER BY` before `OFFSET`/`LIMIT` on SELECT results; when both `OFFSET` and `LIMIT` are present, rows are skipped before capping the number of returned rows.

```mermaid
flowchart LR
    A["WHERE: filter by tenant and dynamic filters"]
    B["ORDER BY: sort rows"]
    C["OFFSET: skip first n records"]
    D["LIMIT: take at most size records"]
    E["Result page"]
    A --> B --> C --> D --> E
```

`LIMIT` does **not** mean "get the first page regardless of order." Without `ORDER BY`, `LIMIT 20` merely caps row count; the returned subset has no guaranteed ordering. This is a common reason the same page shows different records across calls.

Applying `LIMIT` at the query layer is better than loading every document into the JVM and slicing with `subList`: it limits returned rows and network bandwidth, though the query itself may still scan or sort many records if no suitable index exists.

## 4. Pagination in Spring Data Couchbase

### 4.1. Key Classes

| API | Role |
| --- | --- |
| `Sort` | Specifies sort fields and directions |
| `PageRequest.of(page, size, sort)` | Creates a 0-indexed `Pageable` |
| `Query.with(Sort)` | Applies sorting to a query |
| `Query.with(Pageable)` | Applies sorting, `skip`, and `limit` from `Pageable` together |
| `Query.skip(long)` | Skips leading records |
| `Query.limit(int)` | Limits returned records |
| `Page<T>` | Page content together with total record/page metadata |
| `Slice<T>` | Content of a chunk plus whether a next chunk exists |

Example sorting and taking at most 20 orders:

```java
import org.springframework.data.couchbase.core.query.Query;
import org.springframework.data.couchbase.core.query.QueryCriteria;
import org.springframework.data.domain.Sort;

Query query = Query.query(
        QueryCriteria.where("tenantId").is(trustedTenantId));

query.with(Sort.by(
        Sort.Order.desc("createdAtMillis"),
        Sort.Order.desc("orderNumber")));
query.limit(20);

List<OrderDocument> orders = template.findByQuery(OrderDocument.class)
        .matching(query)
        .all();
```

Fetching the second page, 20 rows per page:

```java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;

Pageable pageable = PageRequest.of(1, 20,
        Sort.by(Sort.Order.desc("createdAtMillis"),
                Sort.Order.desc("orderNumber")));

query.with(pageable); // Automatically applies sort, offset=20, limit=20.
```

Do not call `skip(20)`/`limit(20)` again after `with(pageable)`: doing so obscures pagination intent and risks overwriting values.

### 4.2. How Do `Page`, `Slice`, and `List` Differ?

| Return Type | Has Content? | Has Total Count? | Extra Cost |
| --- | --- | --- | --- |
| `List<T>` | Yes | No | Data retrieval query |
| `Slice<T>` | Yes | No; exposes `hasNext` | Typically fetches 1 extra row to detect a next page |
| `Page<T>` | Yes | Has `totalElements`, `totalPages` | Typically runs a `COUNT` query |

Choose `Page` if the UI genuinely needs "Page 3 of 187"; choose `Slice` or the fetch-one-extra pattern if the UI only needs "Load more." Count queries can be quite expensive on large datasets.

## 5. Complete Example: Dynamic Filters, Sort Allowlist, and Page

Suppose the system endpoint accepts these parameters:

```text
GET /orders?status=PAID&from=1792732800000&page=1&size=20&sortBy=date&direction=desc
```

Conventions:

- `tenantId` is taken from the authenticated session, **never** read from the query string.
- `customerId`, `status`, and the time range are optional filters.
- Clients may only choose `sortBy=date` or `sortBy=amount`. All other values throw an error.
- `page` is 0-indexed; `size` is in **[1, 100]**.
- `orderNumber` is a secondary key guaranteed unique within a tenant.
- The example caps `OFFSET <= 10_000` to reject overly deep pagination requests. The API should switch to cursor pagination when deeper traversal is needed.

Filter DTO:

```java
// Java 17+
public record OrderFilter(
        String customerId,
        String status,
        Long createdFromInclusive,
        Long createdBeforeExclusive
) {}
```

Service:

```java
import java.util.List;
import java.util.Set;

import org.springframework.data.couchbase.core.CouchbaseTemplate;
import org.springframework.data.couchbase.core.query.Query;
import org.springframework.data.couchbase.core.query.QueryCriteria;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageImpl;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.stereotype.Service;

@Service
public class OrderSearchService {
    private static final Set<String> STATUSES =
            Set.of("NEW", "PAID", "SHIPPED", "CANCELLED");
    private static final int MAX_SIZE = 100;
    private static final long MAX_OFFSET = 10_000;

    private final CouchbaseTemplate template;

    public OrderSearchService(CouchbaseTemplate template) {
        this.template = template;
    }

    public Page<OrderDocument> searchPage(
            String trustedTenantId,
            OrderFilter filter,
            int page,
            int size,
            String sortBy,
            String direction) {

        validatePage(page, size);
        Sort sort = allowedSort(sortBy, direction);
        Pageable pageable = PageRequest.of(page, size, sort);

        // Data query: includes sort + limit + offset.
        Query dataQuery = buildFilterQuery(trustedTenantId, filter)
                .with(pageable);
        List<OrderDocument> items = template.findByQuery(OrderDocument.class)
                .matching(dataQuery)
                .all();

        // Count query: same filter conditions WITHOUT sort/limit/offset.
        long total = template.findByQuery(OrderDocument.class)
                .matching(buildFilterQuery(trustedTenantId, filter))
                .count();

        return new PageImpl<>(items, pageable, total);
    }

    private static void validatePage(int page, int size) {
        if (page < 0 || size < 1 || size > MAX_SIZE) {
            throw new IllegalArgumentException("Invalid page/size");
        }
        if ((long) page * size > MAX_OFFSET) {
            throw new IllegalArgumentException(
                    "Page is too deep; use cursor-based pagination");
        }
    }

    private static Sort allowedSort(String sortBy, String direction) {
        String property = switch (sortBy) {
            case "date"   -> "createdAtMillis";
            case "amount" -> "total";
            default -> throw new IllegalArgumentException(
                    "Unsupported sortBy");
        };

        Sort.Direction requested = switch (direction) {
            case "asc"  -> Sort.Direction.ASC;
            case "desc" -> Sort.Direction.DESC;
            default -> throw new IllegalArgumentException(
                    "direction must be asc or desc");
        };

        return Sort.by(
                new Sort.Order(requested, property),
                // Deterministic secondary key unique within tenant scope.
                new Sort.Order(Sort.Direction.DESC, "orderNumber"));
    }

    private static boolean hasText(String s) {
        return s != null && !s.isBlank();
    }

    private Query buildFilterQuery(String tenantId, OrderFilter filter) {
        if (!hasText(tenantId) || filter == null) {
            throw new IllegalArgumentException(
                    "Missing tenant scope or filter");
        }
        if (filter.createdFromInclusive() != null
                && filter.createdBeforeExclusive() != null
                && filter.createdFromInclusive()
                        >= filter.createdBeforeExclusive()) {
            throw new IllegalArgumentException("Invalid time range");
        }

        Query q = Query.query(QueryCriteria.where("tenantId").is(tenantId));

        if (hasText(filter.customerId())) {
            q.addCriteria(QueryCriteria.where("customerId")
                    .is(filter.customerId().trim()));
        }

        if (hasText(filter.status())) {
            String status = filter.status().trim();
            if (!STATUSES.contains(status)) {
                throw new IllegalArgumentException("Invalid status");
            }
            q.addCriteria(QueryCriteria.where("status").is(status));
        }

        if (filter.createdFromInclusive() != null) {
            q.addCriteria(QueryCriteria.where("createdAtMillis")
                    .gte(filter.createdFromInclusive()));
        }
        if (filter.createdBeforeExclusive() != null) {
            q.addCriteria(QueryCriteria.where("createdAtMillis")
                    .lt(filter.createdBeforeExclusive()));
        }

        return q;
    }
}
```

Notable choices:

1. **Filters are constructed separately** in `buildFilterQuery`, guaranteeing that the data query and count query share the exact same mandatory and optional predicates.
2. **`Query.with(Pageable)`** sets sort, `skip`, and `limit` on the data query. The count query is built fresh so pagination does not affect it.
3. **Sort fields are allowlisted**. Users cannot pass disallowed property names, SQL++ fragments, or arbitrary expressions.
4. **The tie-breaker key** `orderNumber` avoids nondeterministic order among documents sharing the same `total` or `createdAtMillis`.
5. **Input bounds** prevent huge page sizes and excessively deep offsets. Multiplication is performed in `long` to avoid `int` overflow.
6. **Tenant** is required and added to the query before any optional filters. The tenant value must originate from a trusted authorization context.

In this example, `sortBy` and `direction` must be valid non-null strings. The controller can apply defaults like `date` and `desc` before invoking the service.

### 5.1. Why Not Concatenate Field Names Directly into SQL++?

Unsafe code:

```java
// DO NOT do this:
String sql = "SELECT ... ORDER BY " + userProvidedSortBy;
```

In hand-written SQL++, identifiers such as field names or sort directions are not bound like **values** in `WHERE`. Map from a fixed list instead:

```java
String sqlSort = switch (sortBy) {
    case "date"   -> "o.createdAtMillis";
    case "amount" -> "o.total";
    default -> throw new IllegalArgumentException("Invalid sort");
};
```

Then append only the controlled `sqlSort` string; filter values must still be bound via `QueryCriteria` or named parameters.

## 6. When You Only Need to Know If Another Page Exists: Slice

In infinite-scroll UIs, `totalElements` is often unnecessary. You can read **`size + 1`** documents: if more than `size` are returned, at least one subsequent record existed at query time.

The method below lives **in the same service** as Section 5 and reuses `validatePage`, `allowedSort`, and `buildFilterQuery`:

```java
import java.util.ArrayList;
import org.springframework.data.domain.Slice;
import org.springframework.data.domain.SliceImpl;

public Slice<OrderDocument> searchSlice(
        String tenantId, OrderFilter filter,
        int page, int size, String sortBy, String direction) {

    validatePage(page, size);
    Sort sort = allowedSort(sortBy, direction);
    Pageable pageable = PageRequest.of(page, size, sort);

    // Query 1 extra record; no separate COUNT query needed.
    Query q = buildFilterQuery(tenantId, filter)
            .with(sort)
            .skip(pageable.getOffset())
            .limit(size + 1);

    List<OrderDocument> fetched = template.findByQuery(OrderDocument.class)
            .matching(q)
            .all();

    boolean hasNext = fetched.size() > size;
    List<OrderDocument> content = hasNext
            ? new ArrayList<>(fetched.subList(0, size))
            : fetched;

    return new SliceImpl<>(content, pageable, hasNext);
}
```

Both `Page` and `Slice` are useful, but `Slice` does not automatically solve deep offsets: on page 10,000, the database may still have to skip a huge number of documents. If the product only needs "Load more," consider switching to cursor pagination as data grows.

### 6.1. Using a Repository When Filters Are Fixed

When conditions are fixed, repository methods can accept `Pageable`:

```java
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {

    Page<OrderDocument> findByTenantIdAndStatus(
            String tenantId, String status, Pageable pageable);

    Slice<OrderDocument> readByTenantIdAndStatus(
            String tenantId, String status, Pageable pageable);
}
```

`Pageable` already carries `Sort`, so do not pass both `Pageable` and a separate `Sort` parameter to the same derived query. When using `@Query` with custom SQL++ and a `Pageable` parameter, avoid hardcoding `ORDER BY`/`LIMIT`/`OFFSET` inside the inline query string so Spring Data can append them exactly once.

## 7. Deep Offsets, Mutating Data, and Cursor Pagination

Suppose page 0 is read at 10:00:

```text
SO-0105, SO-0104 | SO-0103, SO-0102 | SO-0101
```

The user has just viewed page 0 (`LIMIT 2 OFFSET 0`). Before they request page 1, a newer order **SO-0106** is inserted:

```text
SO-0106, SO-0105, SO-0104, SO-0103, SO-0102, SO-0101
```

Now `LIMIT 2 OFFSET 2` returns **SO-0104 and SO-0103**; SO-0104 appeared on the previous page already. This happens even when `ORDER BY` has a tie-breaker. Offset depends on **position within the current result set**, so inserts or deletes before the offset shift pages.

In addition, `OFFSET 100000 LIMIT 20` may require the database to read, sort, or skip a large number of index entries. The optimizer can push `LIMIT`/`OFFSET` down to the index when conditions permit, but not every query qualifies. Inspect `EXPLAIN` instead of assuming pushdown occurs.

### 7.1. What Is Keyset Pagination?

**Keyset**, or **cursor pagination**, does not say "skip N rows." It says: "fetch rows **coming after the last row of the previous page in the chosen sort order**."

If every page uses the order:

```sql
ORDER BY o.createdAtMillis DESC, o.orderNumber DESC
```

and the last record of the previous page was `(createdAtMillis = 1792992000000, orderNumber = "SO-0104")`, the next page needs the condition:

```sql
WHERE o.tenantId = $tenantId
  AND o.status = $status
  AND (
       o.createdAtMillis < $lastCreatedAt
       OR (
            o.createdAtMillis = $lastCreatedAt
            AND o.orderNumber < $lastOrderNumber
          )
      )
ORDER BY o.createdAtMillis DESC, o.orderNumber DESC
LIMIT $fetchSize;
```

The `<` comparison is used for both keys because **both are sorted descending**. If you change either key to `ASC`, adjust the cursor comparison accordingly. Using only the timestamp key without `orderNumber` risks skipping orders that share the same timestamp.

### 7.2. Java SDK Example for a Fixed Sort Order

The following example uses the SDK directly to express the cursor predicate explicitly. Unlike the `CouchbaseTemplate` snippet, results are `JsonObject` instances and require additional mapping if you need entity objects.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Set;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryOptions;

public final class OrderCursorSearch {
    // Cursor applies only to a fixed DATE_DESC sort order.
    public record OrderCursor(long createdAtMillis, String orderNumber) {}

    public record CursorPage(
            List<JsonObject> items, OrderCursor nextCursor) {}

    private static final Set<String> STATUSES =
            Set.of("NEW", "PAID", "SHIPPED", "CANCELLED");

    private final Cluster cluster;

    public OrderCursorSearch(Cluster cluster) {
        this.cluster = cluster;
    }

    public CursorPage next(
            String trustedTenantId,
            String status,
            OrderCursor cursor,
            int pageSize) {

        if (trustedTenantId == null || trustedTenantId.isBlank()) {
            throw new IllegalArgumentException("Missing tenant");
        }
        if (status == null || !STATUSES.contains(status)) {
            throw new IllegalArgumentException("Invalid status");
        }
        if (pageSize < 1 || pageSize > 100) {
            throw new IllegalArgumentException("Invalid pageSize");
        }
        if (cursor != null && (cursor.orderNumber() == null
                || cursor.orderNumber().isBlank())) {
            throw new IllegalArgumentException("Invalid cursor");
        }

        StringBuilder sql = new StringBuilder("""
                SELECT o.orderNumber, o.status, o.createdAtMillis,
                       META(o).id AS documentId
                FROM `shop`.`sales`.`orders` AS o
                WHERE o.tenantId = $tenantId AND o.status = $status
                """);

        JsonObject params = JsonObject.create()
                .put("tenantId", trustedTenantId)
                .put("status", status)
                .put("fetchSize", pageSize + 1);

        if (cursor != null) {
            sql.append("""
                 AND (
                       o.createdAtMillis < $lastCreatedAt
                       OR (o.createdAtMillis = $lastCreatedAt
                           AND o.orderNumber < $lastOrderNumber)
                     )
                """);
            params.put("lastCreatedAt", cursor.createdAtMillis())
                    .put("lastOrderNumber", cursor.orderNumber());
        }

        sql.append("""
                 ORDER BY o.createdAtMillis DESC, o.orderNumber DESC
                 LIMIT $fetchSize
                """);

        List<JsonObject> fetched = cluster.query(
                sql.toString(),
                QueryOptions.queryOptions().parameters(params)
        ).rowsAsObject();

        boolean hasNext = fetched.size() > pageSize;
        int count = Math.min(pageSize, fetched.size());
        List<JsonObject> items =
                new ArrayList<>(fetched.subList(0, count));

        OrderCursor nextCursor = null;
        if (hasNext) {
            JsonObject last = items.get(items.size() - 1);
            nextCursor = new OrderCursor(
                    last.getLong("createdAtMillis"),
                    last.getString("orderNumber"));
        }
        return new CursorPage(items, nextCursor);
    }
}
```

Explanation:

- **First page:** call `next(tenant, status, null, size)`; the query omits the cursor condition.
- **Next page:** pass the previous page's `nextCursor` to form the "after the last record" predicate.
- **`pageSize + 1`:** fetches one extra row to determine `hasNext`; that extra row is **excluded** from returned items and the cursor.
- **Parameters:** status, tenant, cursor values, and fetch limit are all bound; field names and sort directions are constants in code.
- **Ordering:** the `(createdAtMillis, orderNumber)` pair must be present, properly typed, immutable during traversal, and unique within the filter scope. If those guarantees do not hold, choose a truly unique tie-breaker such as `META(o).id` in SQL++ and build the cursor condition accordingly.

In public APIs, **do not let clients craft or tamper with cursor tuples unverified**. Wrap the tuple in an integrity-protected opaque token (for example HMAC-signed), bound to the tenant, filters, sort field/direction, schema version, and expiration. Never reuse a cursor across different filters; a new query must start from the beginning.

**Practical limitation:** keyset pagination mitigates "position shift" from inserts before the cursor and is well suited for deep traversal, but **it does not automatically provide a snapshot**. Status updates, document deletions, TTL expirations, or changes to sort key values during pagination can still alter the result set. If you need a consistent point-in-time snapshot, design an appropriate consistency or snapshot mechanism for the business case.

## 8. Indexes for Filters Combined with ORDER BY

Writing a query with `LIMIT` is not enough for fast execution. For the common pattern:

```sql
WHERE o.tenantId = $tenantId AND o.status = $status
ORDER BY o.createdAtMillis DESC, o.orderNumber DESC
LIMIT 20;
```

you can evaluate an index whose leading filter keys align with the sort keys:

```sql
-- Bucket/scope/collection names are illustrative; replace with your actual keyspace.
CREATE INDEX ix_orders_tenant_status_date_desc
ON `shop`.`sales`.`orders` (
    tenantId,
    status,
    createdAtMillis DESC,
    orderNumber DESC
);
```

If many requests **omit `status`** while still filtering by tenant and sorting by date, an index on `tenantId, status, createdAtMillis` will not preserve the unified sort order across all statuses. You may need a separate index:

```sql
CREATE INDEX ix_orders_tenant_date_desc
ON `shop`.`sales`.`orders` (
    tenantId,
    createdAtMillis DESC,
    orderNumber DESC
);
```

To choose indexes, evaluate common combinations:

| Filter and Sort | Index to Evaluate | Notes |
| --- | --- | --- |
| Tenant + status; descending date | `tenantId, status, createdAtMillis DESC, orderNumber DESC` | Equality filter keys precede sort keys |
| Tenant only; descending date | `tenantId, createdAtMillis DESC, orderNumber DESC` | Independent of status |
| Tenant + status; descending total | `tenantId, status, total DESC, orderNumber DESC` | Check whether amount-sort frequency justifies the index |
| Keyset by date | Index ordered by date + tie-breaker | Cursor predicate must align with index order |
| Sort on nested field or expression | Index on the actual field/expression | Verify mapping and computational cost |

Use `EXPLAIN` on the final SQL++ statement:

```sql
EXPLAIN SELECT META(o).id, o.orderNumber, o.createdAtMillis
FROM `shop`.`sales`.`orders` AS o
WHERE o.tenantId = "store-01"
  AND o.status = "PAID"
ORDER BY o.createdAtMillis DESC, o.orderNumber DESC
LIMIT 20 OFFSET 40;
```

Inspect the chosen index, `IndexScan`, `Fetch`, `Order`, `Offset`, `Limit` operators, and **index pushdown** eligibility. When predicates, sort directions, and the index align, operations can be pushed down to the Index Service; otherwise, the Query Service may have to sort or materialize large intermediate sets before slicing the page.

Every secondary index consumes storage and write overhead; do not create every permutation of filters and sort directions. Measure with representative data, query frequencies, and real write loads.

## 9. Pagination and Consistency

| Scenario | What Can Happen | Design Approach |
| --- | --- | --- |
| New insert before current offset | Duplicate items across pages | Use keyset/cursor when continuous traversal is needed |
| Document deleted or TTL expired | Total count and page item counts shift | Accept a dynamic dataset, or snapshot per business rules |
| `createdAtMillis`/`orderNumber` updated | Cursor may repeat or skip items | Use immutable, unique sort keys |
| Query right after write while index lags | Newly written record may not appear in SQL++ results | Consider an appropriate scan consistency |
| `Page` runs data query then count query | The two queries can observe different points in time | Do not assume results form a single snapshot; evaluate business requirements |
| Sorting across mixed JSON types or missing fields | Business ordering becomes unpredictable | Normalize schema, enforce constraints, specify `NULLS FIRST/LAST` |
| Using CAS to update documents | CAS prevents lost updates on writes, but does not freeze reads | Pair write concurrency control with an appropriate read/pagination strategy |

In Spring Data Couchbase, `Query.scanConsistency(QueryScanConsistency.REQUEST_PLUS)` can be considered for queries requiring the index to reflect mutations acknowledged prior to query start:

```java
import com.couchbase.client.java.query.QueryScanConsistency;

Query query = Query.query(
        QueryCriteria.where("tenantId").is(trustedTenantId))
        .scanConsistency(QueryScanConsistency.REQUEST_PLUS)
        .with(PageRequest.of(0, 20,
                Sort.by(Sort.Order.desc("createdAtMillis"),
                        Sort.Order.desc("orderNumber"))));
```

`REQUEST_PLUS` can increase latency while indexes catch up. It **does not** turn separate paginated requests into a shared data snapshot. When fetching by a known **document key**, KV/repository `findById` has different characteristics from SQL++ queries and is usually more suitable.

Couchbase transactions provide atomicity/consistency for operations within a transaction boundary; never hold a transaction open across multiple user HTTP requests to simulate pagination.

### 9.1. Reactive Does Not Change Pagination Rules

`ReactiveCouchbaseTemplate` allows non-blocking processing with `Flux`/`Mono`. Whether blocking or reactive:

- You still need deterministic sorting and an appropriate tie-breaker key.
- `limit`, `skip`, `Pageable`, and cursor logic must still be defined properly.
- Do not load an entire collection into a `Flux` and apply `skip`/`take` in application memory to fake database pagination.
- Avoid `.block()` on reactive request paths.

Example using the same bounded `Query`:

```java
// Executed in a service with ReactiveCouchbaseTemplate.
Flux<OrderDocument> orders = reactiveTemplate
        .findByQuery(OrderDocument.class)
        .matching(query)
        .all();
```

## 10. Testing and Error-Handling Checklist

### 10.1. Essential Test Matrix

| Scenario | Expected Outcome |
| --- | --- |
| `page=0,size=2` | First two records in the declared order |
| `page=1,size=2` | Next two records, no duplicates when data is unchanged |
| Page beyond the end | Empty list returned with valid metadata |
| Two orders with same `createdAtMillis` | Relative order determined by `orderNumber` |
| `sortBy=amount,direction=asc` | Total ascending; tied amounts resolved by tie-breaker |
| Invalid `sortBy` or SQL++ characters | Rejected before building the query |
| `size=0`, `size=101`, `page=-1`, overly deep offset | Rejected with a clear error message |
| All optional filters empty | Only results from the current tenant, bounded by `LIMIT` |
| Counting and pagination | `totalElements` counts the **same predicates** without `LIMIT/OFFSET` |
| `Slice` with more data | `hasNext=true` when a `(size+1)`th record exists |
| Cursor across tied timestamps | Does not skip items with the same timestamp and smaller code |
| Changing filters while using a cursor | Old cursor rejected or discarded; search restarts from page 0 |
| Inserting new order before offset | Demonstrates offset duplication/shift vs. keyset behavior |
| Document from another tenant | Never appears in results |

**Integration testing:** seed data for at least two tenants, multiple orders sharing identical timestamps, tied totals, and varied statuses. Read results back from a real Couchbase instance or equivalent environment to catch mapping and ordering bugs. To verify pagination behavior under writes, insert/delete documents **between two requests** and observe the effect.

### 10.2. Common Mistakes

1. **Missing `ORDER BY`**, or sorting only on a non-unique field: pages become unstable.
2. **Forgetting to cap `size`**: a single request can return excessive data.
3. **Confusing `page` with `OFFSET`**: `page=2,size=20` must produce offset 40, not 2.
4. **Counting on a query that already has `skip`/`limit`**: confuses total count with page item count; rebuild the filter query before counting.
5. **Concatenating client-supplied sort names directly**: always allowlist property/field names and directions.
6. **Ignoring mutating data**: `Page`/cursor does not automatically create a snapshot across HTTP requests.
7. **Using massive offsets without measuring**: check `EXPLAIN` and consider keyset pagination.
8. **Sorting by Java property names in manual SQL++ when documents use `@Field` aliases**: verify the actual stored field names.
9. **Using a repository inline `@Query` that already specifies `LIMIT` together with `Pageable`**: risks duplicate clauses; let the framework handle pagination.
10. **Relying on a single index for all sort combinations**: review query patterns and create dedicated indexes for common sort orders.

## 11. Practice Exercises

**Exercise 1 — Calculate offset.** For `page=4` and `size=25`, determine `LIMIT` and `OFFSET`, and explain why `ORDER BY` is mandatory.

**Answer:** `LIMIT 25 OFFSET 100`; `ORDER BY` defines the ordering before skipping the first 100 records.

**Exercise 2 — Fix unstable ordering.** A screen uses `ORDER BY total DESC LIMIT 20 OFFSET 20` and many orders have the same `total`. Add a tie-breaker key unique within the tenant and explain what conditions must be verified.

**Suggested answer:** `ORDER BY total DESC, orderNumber DESC` provided `orderNumber` has no duplicates within a tenant and is valued in every document. Otherwise, choose another unique discriminator such as the document key in SQL++.

**Exercise 3 — Dynamic filter.** Add `minTotal` to `OrderFilter`. Ensure `minTotal=0` remains a valid condition while `null` skips it, and both the data query and count query reflect the same filters.

**Exercise 4 — Cursor.** With ordering `createdAtMillis DESC, orderNumber DESC`, write the condition to fetch records after cursor `(1000, "SO-0104")`. If `orderNumber` is changed to `ASC`, update the comparison accordingly.

**Answer:**

```sql
-- Both keys DESC:
AND (createdAtMillis < 1000
     OR (createdAtMillis = 1000 AND orderNumber < "SO-0104"))

-- Date DESC, order number ASC:
AND (createdAtMillis < 1000
     OR (createdAtMillis = 1000 AND orderNumber > "SO-0104"))
```

Both snippets are appended after `WHERE tenantId = $tenantId` and other filter conditions. Keep parentheses so the `OR` branch never escapes the tenant scope.

**Exercise 5 — Choosing an API.** A reporting screen needs exact page numbers, whereas a mobile screen only has a "Load more" button. Compare `Page`, `Slice`, and keyset/cursor in terms of queried data volume, counting cost, and sensitivity to newly inserted orders.

## 12. Key Takeaways and References

A dynamic query is ready for pagination only when it guarantees all four properties together: **correct filter scope, deterministic ordering, bounded result size, and an appropriate page-navigation strategy**. Spring Data's `Query.with(Pageable)` applies sort/limit/offset consistently; `Page` serves UIs needing totals, while `Slice` serves UIs needing only a next-page indicator. For large datasets or heavy write rates, keyset/cursor pagination often fits better than offsets, though a mutating-data policy is still required. Design indexes covering both `WHERE` and `ORDER BY`, and measure with `EXPLAIN` on real queries.

Official documentation:

- [Spring Data Couchbase — `Query` API: `with`, `skip`, `limit`](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/query/Query.html).
- [Spring Data Couchbase — Query methods, sorting and pagination](https://docs.spring.io/spring-data/couchbase/reference/repositories/query-methods-details.html).
- [Spring Data Couchbase — Repository queries](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html).
- [Spring Data Couchbase — `CouchbaseTemplate`](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html).
- [Couchbase SQL++ — `ORDER BY`](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/orderby.html).
- [Couchbase SQL++ — `LIMIT`](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/limit.html).
- [Couchbase SQL++ — `OFFSET`](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/offset.html).
- [Couchbase Server — Index Pushdowns](https://docs.couchbase.com/server/current/indexes/index_pushdowns.html).
