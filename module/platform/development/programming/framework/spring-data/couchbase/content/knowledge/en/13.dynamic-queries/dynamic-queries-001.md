# Building `Query` and `QueryCriteria` from Input Filters

## 1. Problem and Objectives

In an e-commerce or sales system, an order lookup screen typically allows combining multiple filters: customer, status, total amount range, order creation time range, and pagination. Users may select only a few conditions, causing the number of filter combinations to grow rapidly. Creating a separate repository method for every combination quickly becomes hard to read and hard to maintain.

With **Spring Data Couchbase**, you can construct conditions at runtime using `QueryCriteria`, pass those conditions into `Query`, and execute the query with `CouchbaseTemplate`. This is an essential technique in the **Dynamic Queries** topic of **SPRING_DATA_COUCHBASE**: building a Couchbase data access layer with document mapping, repositories, `CouchbaseTemplate`, and SQL++, while accounting for indexes, performance, consistency, and choosing reactive APIs when needed.

After this lesson, you will be able to:

- Distinguish the responsibilities of `QueryCriteria`, `Query`, and `CouchbaseTemplate`.
- Convert optional fields in a DTO into `WHERE` conditions combined with `AND`.
- Properly handle omitted values, empty strings, zero values, time ranges, and value lists.
- Add sorting, pagination, and result counting without altering the query scope.
- Select appropriate indexes, avoid overly broad queries, and identify differences between SQL++ and relational SQL.

> **API Version:** Examples use `org.springframework.data.couchbase.core.query.Query`, `QueryCriteria`, and the fluent `CouchbaseTemplate.findByQuery(...)` API in modern Spring Data Couchbase (5.x/6.x series). Check your project's actual Spring Boot/Spring Data version before using additional version-specific APIs.

## 2. Three Classes with Distinct Responsibilities

| Component | Role | Example |
| --- | --- | --- |
| `QueryCriteria` | Represents comparisons on document fields and logical condition combinations | `QueryCriteria.where("status").is("PAID")` |
| `Query` | Holds one or more criteria, sorting, limit, offset, and query options | `Query.query(criteria).limit(20)` |
| `CouchbaseTemplate` | Executes SQL++ queries against mapped entities and converts results into Java objects | `template.findByQuery(OrderDocument.class).matching(query).all()` |

Typical data flow:

```mermaid
flowchart LR
    A[HTTP/Service: OrderFilter] --> B[Validate input and access permissions]
    B --> C[Build QueryCriteria for present conditions]
    C --> D[Query: sort, limit, offset]
    D --> E[CouchbaseTemplate]
    E --> F[Couchbase SQL++ Query Service]
    F --> G[Indexes and documents]
    G --> H[List of OrderDocument]
```

Couchbase's `QueryCriteria` resides in the `org.springframework.data.couchbase.core.query` package. Do not confuse it with Spring Data MongoDB's `Criteria` or JPA's `Specification`: their syntax and translation capabilities are not entirely identical.

### Commonly Used Operators

| Filter | How to Create `QueryCriteria` | Equivalent SQL++ Meaning |
| --- | --- | --- |
| Exact match | `where("status").is("PAID")` or `.eq("PAID")` | `status = "PAID"` |
| Not equal | `where("status").ne("CANCELLED")` | `status != "CANCELLED"` |
| Greater than / greater than or equal | `where("total").gt(100)` / `.gte(100)` | `total > 100` / `total >= 100` |
| Less than / less than or equal | `where("total").lt(500)` / `.lte(500)` | `total < 500` / `total <= 500` |
| In value set | `where("status").in("NEW", "PAID")` | `status IN ["NEW", "PAID"]` |
| Inclusive range on both ends | `where("total").between(100, 500)` | `total BETWEEN 100 AND 500` |
| Starts with string | `where("customerCode").startingWith("VIP")` | Corresponding prefix condition |
| JSON `NULL` value | `where("note").isNull()` | `note IS NULL` |
| Missing field | `where("note").isMissing()` | `note IS MISSING` |

The `.and(...)` and `.or(...)` methods help combine criteria. When mixing `AND` and `OR`, verify how parentheses are grouped in the generated SQL++; in particular, authorization/tenant conditions must apply to **every** `OR` branch. When a single field has multiple valid values, `.in(...)` is usually clearer than manually chaining multiple `OR` branches.

## 3. Preparing the Entity and Filter DTO

Suppose the orders collection contains documents shaped like this:

```json
{
  "tenantId": "store-01",
  "orderNumber": "SO-2026-000123",
  "customerId": "customer-42",
  "status": "PAID",
  "total": 425000,
  "createdAtEpochMillis": 1792992000000
}
```

Mapping at the Java layer:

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
    private long createdAtEpochMillis;

    // Constructors, getters, and setters omitted to focus on querying.
}
```

Assume the bucket/scope/collection is already configured or mapped appropriately in the application. The entity's `id` field is the document key managed by Couchbase and is not necessarily a JSON field inside the document. `orderNumber` is an actually stored attribute that can be used as a secondary sort key when two orders share the same creation timestamp.

DTO representing the optional conditions:

```java
import java.math.BigDecimal;

// Java 17+
public record OrderFilter(
        String customerId,
        String status,
        BigDecimal minTotal,
        BigDecimal maxTotal,
        Long createdFromMillis,
        Long createdBeforeMillis
) {}
```

Input conventions are a critical part of API design:

1. `null` means **do not apply that filter**. Strings containing only whitespace are also treated as unfiltered after validation.
2. `minTotal = 0` **is still a valid condition**; do not use a truthy check or `> 0` to decide whether to create the filter.
3. Time ranges use **[from, before)**: `createdFromMillis` is inclusive (`>=`), while `createdBeforeMillis` is exclusive (`<`). This convention avoids boundary overlap between two adjacent intervals.
4. `tenantId` is a mandatory access scope passed separately from the authentication context. Do not accept an arbitrary `tenantId` from the user to widen the data they are permitted to view.
5. Using numeric epoch milliseconds keeps time comparisons consistent. If the system stores `Instant` as an ISO 8601 string, standardize the format and mapping before writing comparison conditions.

For example, finding paid orders for customer `customer-42`, with a total from 300,000 to 600,000 VND, starting from the beginning of a time period and before the next day; any other filters left as `null` do not participate in the query.

## 4. Implementing Dynamic Search with `Query` and `QueryCriteria`

The following example uses `CouchbaseTemplate` and keeps all conditions inside a single query-building helper so it can be reused for both searching and counting:

```java
import java.math.BigDecimal;
import java.util.List;
import java.util.Set;

import org.springframework.data.couchbase.core.CouchbaseTemplate;
import org.springframework.data.couchbase.core.query.Query;
import org.springframework.data.couchbase.core.query.QueryCriteria;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;
import org.springframework.stereotype.Service;

@Service
public class OrderSearchService {
    private static final Set<String> ALLOWED_STATUSES =
            Set.of("NEW", "PAID", "SHIPPED", "CANCELLED");

    private final CouchbaseTemplate template;

    public OrderSearchService(CouchbaseTemplate template) {
        this.template = template;
    }

    public List<OrderDocument> search(
            String tenantId, OrderFilter filter, int page, int size) {

        if (page < 0 || size < 1 || size > 100) {
            throw new IllegalArgumentException(
                    "page must be >= 0; size must be in [1, 100]");
        }

        Query query = buildFilterQuery(tenantId, filter);

        // Set a deterministic order so pagination is predictable.
        query.with(PageRequest.of(page, size, Sort.by(
                Sort.Order.desc("createdAtEpochMillis"),
                Sort.Order.desc("orderNumber"))));

        return template.findByQuery(OrderDocument.class)
                .matching(query)
                .all();
    }

    public long count(String tenantId, OrderFilter filter) {
        // Do not add LIMIT/OFFSET to the query used for counting.
        return template.findByQuery(OrderDocument.class)
                .matching(buildFilterQuery(tenantId, filter))
                .count();
    }

    private Query buildFilterQuery(String tenantId, OrderFilter filter) {
        if (!hasText(tenantId)) {
            throw new IllegalArgumentException("Missing tenantId scope");
        }
        if (filter == null) {
            throw new IllegalArgumentException("filter must not be null");
        }

        if (filter.minTotal() != null && filter.maxTotal() != null
                && filter.minTotal().compareTo(filter.maxTotal()) > 0) {
            throw new IllegalArgumentException("minTotal > maxTotal");
        }
        if (filter.minTotal() != null
                && filter.minTotal().compareTo(BigDecimal.ZERO) < 0) {
            throw new IllegalArgumentException("minTotal must not be negative");
        }
        if (filter.createdFromMillis() != null
                && filter.createdBeforeMillis() != null
                && filter.createdFromMillis() >= filter.createdBeforeMillis()) {
            throw new IllegalArgumentException("Invalid time range");
        }

        // Mandatory condition is always present, even when all filters are empty.
        Query query = Query.query(
                QueryCriteria.where("tenantId").is(tenantId));

        if (hasText(filter.customerId())) {
            query.addCriteria(QueryCriteria.where("customerId")
                    .is(filter.customerId().trim()));
        }

        if (hasText(filter.status())) {
            String status = filter.status().trim();
            if (!ALLOWED_STATUSES.contains(status)) {
                throw new IllegalArgumentException("Invalid status");
            }
            query.addCriteria(QueryCriteria.where("status").is(status));
        }

        if (filter.minTotal() != null) {
            query.addCriteria(QueryCriteria.where("total")
                    .gte(filter.minTotal()));
        }
        if (filter.maxTotal() != null) {
            query.addCriteria(QueryCriteria.where("total")
                    .lte(filter.maxTotal()));
        }

        if (filter.createdFromMillis() != null) {
            query.addCriteria(QueryCriteria.where("createdAtEpochMillis")
                    .gte(filter.createdFromMillis()));
        }
        if (filter.createdBeforeMillis() != null) {
            query.addCriteria(QueryCriteria.where("createdAtEpochMillis")
                    .lt(filter.createdBeforeMillis()));
        }

        return query;
    }

    private static boolean hasText(String value) {
        return value != null && !value.isBlank();
    }
}
```

### Why Choose This Implementation?

- `Query.query(...)` creates a `Query` with the first criterion; `query.addCriteria(...)` appends each additional criterion. These criteria are combined using `AND` logic when building the query.
- Each condition appears only when its corresponding field has a valid value. You do not need to write SQL++ expressions like `($param IS NULL OR field = $param)` for every field.
- Field names are chosen in source code from a finite set; values are passed through `QueryCriteria` so the framework handles conversion and parameter binding. Never concatenate input strings directly into SQL++.
- `count()` reuses **the exact same filter scope** and constructs a separate unpaginated `Query`, so the total count shown in the UI is never confused with the current page's item count.
- `size` is bounded and `tenantId` is always present. Therefore, leaving optional filters blank will never trigger an automatic scan across other tenants' data.

A search with `status = "PAID"`, `minTotal = 300000`, and `createdFromMillis = 1792992000000` has equivalent logic to:

```sql
-- Illustrates the filtering logic; NOT the verbatim SQL++ generated by Spring Data.
SELECT ...
FROM `shop`.`sales`.`orders` AS o
WHERE o.tenantId = $tenantId
  AND o.status = $status
  AND o.total >= $minTotal
  AND o.createdAtEpochMillis >= $createdFrom
ORDER BY o.createdAtEpochMillis DESC, o.orderNumber DESC
LIMIT 20 OFFSET 0;
```

Actual SQL++ may include metadata fields, entity-type discriminator conditions, and different key naming depending on your Spring Data Couchbase mapping. Inspect the actual SQL++ statement and parameters in a test environment when optimizing queries.

## 5. Common Extension Scenarios

### 5.1. Single Field Accepting Multiple Values: `IN`

If the UI allows selecting multiple statuses simultaneously, change `status` in the DTO to `Set<String> statuses`. After verifying each element belongs to the allowed list, add:

```java
Set<String> statuses = filter.statuses();
if (statuses != null && !statuses.isEmpty()) {
    // Validated that every value in statuses is an allowed status.
    query.addCriteria(QueryCriteria.where("status")
            .in(statuses.toArray(String[]::new)));
}
```

Define clear semantics for an empty set: either **do not filter by status** or **return empty results**, depending on your API contract. Never accidentally pass an empty list to `IN` and expect it to always behave like `null`. Any constraints on the status list must be validated before constructing the criterion.

### 5.2. Combining `AND` and `OR`

Suppose a user searches for `(status = PAID OR status = SHIPPED) AND tenantId = T`. For multiple statuses on the same field, using `status IN [...]` is the easiest approach to control:

```java
Query query = Query.query(QueryCriteria.where("tenantId").is(tenantId));
query.addCriteria(QueryCriteria.where("status").in("PAID", "SHIPPED"));
```

For complex expressions such as `(status = PAID AND total > 100000) OR (status = NEW AND customerId = X)`, construct and verify explicit parenthesized grouping. Do not arbitrarily chain `.or(...)` after an authorization condition, as operator precedence could expose data outside the permitted scope. When the DSL does not clearly express the business rule, consider a parameterized SQL++ query and carefully inspect the `WHERE` expression.

### 5.3. `NULL`, `MISSING`, and Omitted Values

Because Couchbase stores JSON documents, you must distinguish among:

| State of `note` in Document | Meaning | Appropriate Check |
| --- | --- | --- |
| `"note": null` | Field is present with `NULL` value | `isNull()` |
| No `note` key | Field is `MISSING` | `isMissing()` |
| `"note": ""` | Empty string | `is("")` |
| DTO `filter.note() == null` | Caller did not apply this filter | Do not add `QueryCriteria` |

Do not default to `.is(null)` as a catch-all replacement for these cases. If the API contract requires matching both `NULL` and `MISSING`, explicitly design the corresponding condition and verify the generated SQL++.

### 5.4. Input-Driven Sorting and Pagination

`query.with(PageRequest.of(page, size, sort))` passes sorting and limit metadata to `Query`; `page` is 0-indexed. When allowing users to choose the sort column, map the input value against an **allowlist of fields**:

```java
String sortField = switch (requestedSort) {
    case "amount" -> "total";
    case "date"   -> "createdAtEpochMillis";
    default       -> "createdAtEpochMillis";
};
query.with(Sort.by(Sort.Direction.DESC, sortField));
```

Do not use arbitrary field names, collection names, or SQL++ fragments from an HTTP request. Even when condition values are bound, **identifiers** are not always bound through the same mechanism as values. For deep pagination, large `OFFSET` values can be costly; consider keyset/cursor pagination over a pair of sort fields with a deterministic ordering. Sorting by `createdAtEpochMillis` alone is not deterministic if multiple orders share the same timestamp.

### 5.5. When to Use Repository, Template, or Manual SQL++?

| Need | Suitable Choice |
| --- | --- |
| Lookup by document ID | `CouchbaseRepository.findById(...)` / KV API, avoiding unnecessary SQL++ queries |
| A few fixed, easily named conditions | Repository derived query, e.g. `findByStatusAndCustomerId(...)` |
| Many optional conditions at runtime | `Query` + `QueryCriteria` + `CouchbaseTemplate` |
| JOINs, aggregations, SQL++-specific expressions, complex grouping | Parameterized SQL++ via the appropriate API, along with access-control checks |
| Reactive application flows | `ReactiveCouchbaseTemplate` and `Flux`/`Mono` instead of blocking calls |

Example adapting the same `Query` to the reactive API:

```java
// Placed in a service with ReactiveCouchbaseTemplate injected.
Flux<OrderDocument> orders = reactiveCouchbaseTemplate
        .findByQuery(OrderDocument.class)
        .matching(query)
        .all();
```

`Query` and its criteria can be built the exact same way; the difference lies in the return type and non-blocking execution. In a reactive pipeline, avoid calling `.block()` to turn a `Flux` into synchronous processing on the request path.

## 6. Indexes, Performance, and Consistency

Building logically correct queries is not enough: SQL++ needs indexes to avoid scanning overly large sets of documents. For filters that commonly include `tenantId`, `status`, and creation timestamp, you can **start** by evaluating these two indexes:

```sql
-- Replace shop/sales/orders with your actual bucket/scope/collection.
CREATE INDEX ix_orders_tenant_status_created
ON `shop`.`sales`.`orders`
(tenantId, status, createdAtEpochMillis, orderNumber);

CREATE INDEX ix_orders_tenant_created
ON `shop`.`sales`.`orders`
(tenantId, createdAtEpochMillis, orderNumber);
```

These two indexes serve different query patterns: the first is useful when filtering by `tenantId` together with `status`; the second targets queries by `tenantId` and time range when `status` is absent. Key order, selectivity, sorting, `total`, and actual mapping predicates all affect the execution plan. Do not create excessive indexes merely because there are many fields; every index consumes storage and adds mutation overhead.

Verify with `EXPLAIN` on the **actual** SQL++ statement corresponding to the application query:

```sql
EXPLAIN SELECT o.orderNumber, o.status, o.total
FROM `shop`.`sales`.`orders` AS o
WHERE o.tenantId = "store-01"
  AND o.status = "PAID"
  AND o.createdAtEpochMillis >= 1792992000000
ORDER BY o.createdAtEpochMillis DESC, o.orderNumber DESC
LIMIT 20;
```

Inspect the selected index, number of documents scanned, sort stage, and actual cost. Test combinations with/without `status`, with/without total range, and early vs. deep pagination separately. The sample query here is illustrative; the real execution plan depends on dataset size and Couchbase version.

**Consistency:** SQL++ queries executed via indexes may not immediately observe a just-written change under the default consistency level. For flows that must read fresh results immediately after a write, consider an appropriate scan consistency, such as `QueryScanConsistency.REQUEST_PLUS`:

```java
// Consider the latency cost before enabling this for all requests.
import com.couchbase.client.java.query.QueryScanConsistency;

List<OrderDocument> rows = template.findByQuery(OrderDocument.class)
        .withConsistency(QueryScanConsistency.REQUEST_PLUS)
        .matching(query)
        .all();
```

`REQUEST_PLUS` makes the query wait for the index to catch up with mutations acknowledged prior to the query; the trade-off is higher latency when many mutations are pending indexing. For exact lookups by document ID, prefer KV operations since their characteristics and cost differ from SQL++.

## 7. Common Pitfalls and How to Avoid Them

| Issue | Impact | Resolution |
| --- | --- | --- |
| Calling `.is(null)` for every omitted field | Incorrect filtering or confusing `NULL` with unfiltered | Only create `QueryCriteria` for filters actually provided |
| Dropping the `tenantId` condition when the DTO is empty | May retrieve data outside the permitted scope | Create mandatory access-control criteria before any optional filters |
| Concatenating request values or field names into SQL++ | Injection risk or unintended field selection | Use `QueryCriteria` for values; allowlist field names and sort directions |
| `IN` with an empty set, or min greater than max | Confusing results | Define semantics for empty filters; validate before building the query |
| Counting on a query that already has `limit`/`offset` | May confuse total record count with page size | Create a fresh filter query for `count()` |
| Sorting without a tie-breaker key, very large `OFFSET` | Pages may duplicate/skip items when data changes; high cost | Use deterministic ordering; cap page size; consider cursor pagination |
| Missing suitable indexes | Slow or rejected queries | Design indexes around filter combinations and verify with `EXPLAIN` |
| Assuming writes are immediately visible to queries | Missing fresh data due to index lag | Choose scan consistency matching business requirements |

## 8. Recommended Test Scenarios

Write integration tests against a real Couchbase instance or equivalent environment containing data for **at least two tenants**. Verify result contents as well as ordering and total counts:

1. **`tenantId` only:** returns orders within the tenant without leaking other tenants; results remain bounded by page size.
2. **Single filters:** each condition (`status`, `customerId`, `minTotal`, `maxTotal`, `createdFromMillis`, `createdBeforeMillis`) works independently; `minTotal = 0` is accepted.
3. **Combined filters:** returns only orders satisfying **all** `AND` conditions; specifically test cases having both bounds on the same property.
4. **Time boundaries:** records equal to `createdFromMillis` are included; records equal to `createdBeforeMillis` are excluded.
5. **Invalid inputs:** negative page, oversized page size, disallowed status, `minTotal > maxTotal`, and inverted time range are rejected.
6. **Pagination and counting:** each page has at most `size` elements, deterministic ordering on two keys, and `count()` returns the total matching count independent of page.
7. **JSON field states:** verify distinction among `MISSING`, `NULL`, and empty string when business logic filters on optional fields.
8. **Performance:** run `EXPLAIN` and measure latency on a representative dataset size across multiple filter combinations, including the least-constrained query allowed.

## 9. Key Takeaways and References

Good dynamic query design starts with a **clear filter contract**, followed by **mandatory scope conditions**, and only then appends optional `QueryCriteria`. `Query` coordinates criteria, sorting, and pagination; `CouchbaseTemplate` executes it. Functional correctness must be paired with proper indexes, an intentional consistency strategy, and boundary tests.

Official documentation for version-specific APIs and behavior:

- Spring Data Couchbase — [QueryCriteria API](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/query/QueryCriteria.html).
- Spring Data Couchbase — [Query API](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/query/Query.html).
- Spring Data Couchbase — [Template & direct operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html).
- Couchbase Server — [SELECT overview and index selection](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/selectintro.html).
