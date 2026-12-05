# Comparing Derived Queries, @Query, QueryCriteria, and SDK Calls

## 1. One Problem, Four Levels of Abstraction

A sales system needs to search Couchbase orders by logged-in store, status, customer, time range, and sometimes by SKU inside a line-items array. This can be implemented in four ways:

1. **Derived queries:** Spring Data parses repository method names such as `findByTenantIdAndStatus(...)`.
2. **`@Query` on repositories:** the developer declares a **SQL++ (formerly N1QL)** statement via annotation, while Spring Data manages parameters and results.
3. **`Query` / `QueryCriteria` with `CouchbaseTemplate`:** builds conditions in Java dynamically for whichever filters are supplied.
4. **Couchbase Java SDK:** calls `Cluster.query(...)` (or other SDK APIs) to explicitly control SQL++, execution options, and JSON handling.

This lesson belongs to the **Dynamic Queries** chapter of **SPRING_DATA_COUCHBASE**, part of the roadmap for building a Couchbase access layer using document mapping, repositories, `CouchbaseTemplate`, and SQL++. Beyond syntax, your choice of API affects bucket/scope/collection design, indexes, TTL, CAS, transactions, query consistency, performance, and reactive adoption.

**Objectives:** after this lesson, you will know how to pick the right query mechanism rather than forcing one choice everywhere; understand parameter binding, mapping, flexibility, and maintenance cost; and build an equivalence test suite comparing results across APIs.

> Examples target Java 17+, modern Spring Data Couchbase (5.x/6.x), and Couchbase Java SDK 3.x. Details around field names, `@Query` macros, and specific APIs must be verified against your actual application version. Never assume Spring Data's converter automatically rewrites field names inside hand-written SQL++ strings.

## 2. Shared Data Model Used Throughout

Suppose bucket `shop`, scope `sales`, collection `orders` stores orders. The entity purposefully gives several **Java properties different names from their JSON keys** to make mapping boundaries clear:

```java
package com.example.orders;

import java.math.BigDecimal;
import java.util.List;
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;

@Document
public class OrderDocument {
    @Id
    private String id;

    @Field("tenant_id")
    private String tenantId;

    @Field("customer_id")
    private String customerId;

    private String status;
    private BigDecimal total;

    @Field("created_at_ms")
    private Long createdAtMillis;

    @Field("order_number")
    private String orderNumber;

    @Field("line_items")
    private List<LineItem> lineItems;

    // Constructors, getters, and setters omitted.
}

class LineItem {
    private String sku;
    private Integer quantity;
}
```

A JSON document:

```json
{
  "tenant_id": "store-01",
  "customer_id": "customer-42",
  "status": "PAID",
  "total": 450000,
  "created_at_ms": 1792992000000,
  "order_number": "SO-2026-0042",
  "line_items": [
    { "sku": "SKU-42", "quantity": 2 },
    { "sku": "SKU-09", "quantity": 1 }
  ]
}
```

In real systems, Spring Data may also store a type discriminator such as `_class`; the exact field and value depend on converter, type alias, and mapping settings. **`@Id` represents the document key**, not automatically a JSON field named `id`; in SQL++ the key can be accessed via `META(o).id`.

### 2.1. Common Query Contract

We want to retrieve orders matching these rules:

- `tenantId` is **mandatory**, taken from trusted authentication metadata; clients may never pick their own tenant.
- `status` may be fixed to PAID, or be a list of allowed statuses.
- `customerId`, `createdFromInclusive`, and `createdBeforeExclusive` are optional filters.
- For the advanced query, match **at least one element** in `line_items` satisfying both `sku` and `quantity`.
- Return 20–100 rows per page, ordered by `createdAtMillis` descending with a unique tie-breaker key.

To compare fairly, each approach must enforce the exact same authorization checks, identical semantics for `null`/omitted filters, matching value types, and identical sort ordering.

## 3. High-Level Comparison

| Criterion | Derived Query | Repository `@Query` | `QueryCriteria` + Template | Java SDK |
| --- | --- | --- | --- | --- |
| **Conciseness for fixed queries** | Very concise | Concise to moderate | More boilerplate | Most boilerplate |
| **Runtime filter combinations** | Awkward; explodes into many signatures | Fixed SQL++, can use optional toggles | **Well suited** for adding/omitting conditions | **Maximum flexibility**, full caller responsibility |
| **Advanced SQL++ features** | Limited by method-name grammar | Explicit SQL++ | Good for DSL-supported operators | Any syntax supported by server/SDK |
| **Entity ↔ JSON mapping** | Spring Data | Spring Data when selecting required entity fields | Spring Data | **Does not run through Spring Data converter** |
| **`@Field` path handling** | Uses property metadata | Inline SQL++ must use stored names | Verify mapper/generated SQL++ | Uses actual JSON keys directly |
| **Safe parameter binding** | Repository parameters | `$1` or `$name` placeholders | Criteria serialized into parameterized query | `QueryOptions.parameters(...)` |
| **Sort, page, count** | `Pageable`, repository return types | Supports `Pageable`; avoid duplicate clauses | `Query.with(Pageable)`; separate count query | Explicit `ORDER BY`, `LIMIT`, `OFFSET`/cursor, and count |
| **SDK-specific options** | Not directly | Partial | Via fluent template | Full control over `QueryOptions`, metadata, SDK |
| **Reactive** | Dedicated reactive repository APIs | Dedicated reactive repository APIs | `ReactiveCouchbaseTemplate` | `cluster.reactive()` and reactive APIs |
| **Maintenance cost** | Long method names as combinations grow | Maintaining inline SQL++ | Maintaining criteria factories and unit/integration tests | Maintaining raw SQL++, result mapping, and options |

**No single approach is universally faster than the other three.** All four can emit SQL++ to the same Query Service. Performance depends on **actual SQL++, indexes, data size, execution plans, and scan consistency**, not merely which Java API was invoked.

```mermaid
flowchart LR
    A["HTTP / service receives filters"]
    B1["Derived repository"]
    B2["@Query repository"]
    B3["QueryCriteria + CouchbaseTemplate"]
    B4["Java SDK Cluster.query"]
    C["SQL++ Query Service + secondary indexes"]
    D["JSON documents / result rows"]
    E["Spring Data converter"]
    F["JsonObject / custom DTO mapping"]
    A --> B1 & B2 & B3 & B4
    B1 & B2 & B3 --> C
    B4 --> C
    C --> D
    D --> E
    D --> F
```

The diagram illustrates **SQL++-based query paths**. Lookups by **known document key** behave differently: `repository.findById(id)`, `CouchbaseTemplate.findById(...)`, or SDK KV operations can hit the Key/Value Service directly without invoking SQL++ or needing secondary indexes.

## 4. Approach 1 — Derived Queries from Method Names

Spring Data parses method names, properties, and operators to construct queries. Repository declaration:

```java
package com.example.orders;

import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {

    List<OrderDocument> findByTenantIdAndStatus(
            String tenantId, String status);

    Page<OrderDocument> findByTenantIdAndStatus(
            String tenantId, String status, Pageable pageable);

    List<OrderDocument> findByTenantIdAndCustomerIdAndStatus(
            String tenantId, String customerId, String status);

    List<OrderDocument> findByTenantIdAndCreatedAtMillisGreaterThanEqual(
            String tenantId, Long createdFromInclusive);
}
```

Example fetching the first page:

```java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

var page = repository.findByTenantIdAndStatus(
        trustedTenantId,
        "PAID",
        PageRequest.of(0, 20,
                Sort.by(Sort.Order.desc("createdAtMillis"),
                        Sort.Order.desc("orderNumber"))));
```

**Important notes:**

1. Method names reference **Java properties**: `TenantId`, `CustomerId`, `CreatedAtMillis`; never name methods using JSON aliases like `tenant_id` or `created_at_ms`.
2. `Pageable` carries sort, page limit, and offset. Returning `Page` usually triggers work to determine total element count; `Slice` may be more appropriate when you only need to know whether a next page exists.
3. If filtering can hit any of 20 optional combinations, avoid declaring 20 verbose methods that duplicate logic.
4. Keywords like `And`, `Or`, `Between`, `In`, and `GreaterThanEqual` are available, yet **never assume every complex SQL++ expression** maps cleanly to a method name.
5. Ensure `orderNumber` is a stable, unique discriminator within a tenant; otherwise pick another secondary sort key for deterministic pagination.

### 4.1. Strengths and Limitations

**Use when:** conditions are short, rarely change, and map directly to properties—for example, "get all PAID orders for tenant T."

**Do not force it when:** users select arbitrary combinations of optional filters, queries require `ANY ... SATISFIES`, queries need complex aggregations, JOINs, or Query Service-specific features. Overly long method names become hard to read, hard to maintain, and obscure SQL++ intent.

### 4.2. Derived Queries Are Not KV Operations

`findByTenantIdAndStatus(...)` normally executes as a SQL++ query because it does not know exact document keys. It requires a **suitable secondary index**.

By contrast:

```java
OrderDocument order = repository
        .findById("order::2026::0042")
        .orElseThrow();
```

This looks up by document key and typically goes over KV. Do not invent a derived query like `findByIdAndStatus(...)` just to re-check a document when KV + application-level scope checking is cleaner; ensure any post-read tenant check **never leaks data** and respects the authorization contract.

## 5. Approach 2 — `@Query` with Fixed SQL++ on Repositories

Spring Data Couchbase provides `org.springframework.data.couchbase.repository.Query`. This annotation lets you supply a SQL++ statement on a repository method; Spring Data executes it with parameters and maps results to the declared return type.

### 5.1. A Complete Query for Entity Hydration

```java
package com.example.orders;

import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.couchbase.repository.Query;
import org.springframework.data.repository.query.Param;

public interface OrderSqlRepository
        extends CouchbaseRepository<OrderDocument, String> {

    @Query("#{#n1ql.selectEntity} " +
           "WHERE #{#n1ql.filter} " +
           "AND tenant_id = $tenantId " +
           "AND status = $status")
    List<OrderDocument> findByTenantAndStatusSql(
            @Param("tenantId") String trustedTenantId,
            @Param("status") String status);
}
```

The two SpEL macros serve distinct purposes:

- `#{#n1ql.selectEntity}` generates the `SELECT ... FROM ...` projection containing fields required by the converter to **reconstruct the entity**, including document key/CAS metadata where applicable.
- `#{#n1ql.filter}` appends Spring Data's entity type-discriminator condition so documents managed by other entities/repositories in the same keyspace do not leak in.

**`#{#n1ql.filter}` is not a tenant authorization mechanism.** It never replaces `AND tenant_id = $tenantId` sourced from the authentication context. The two predicates serve completely different purposes.

`tenant_id` in the SQL++ string is the **actual JSON field name**; writing `tenantId` instead will not be rewritten by the converter inside manual SQL++ strings. Macros like `#n1ql.bucket`, `#n1ql.scope`, and `#n1ql.collection` are also available when manually constructing `FROM`, though `selectEntity` is preferred for standard entity queries.

### 5.2. Positional vs. Named Parameters

The example above uses **named parameters** `$tenantId` and `$status` bound via `@Param`. You can also use **positional parameters** `$1` and `$2`:

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} " +
       "AND tenant_id = $1 AND status = $2")
List<OrderDocument> findWithPositionalParams(
        String tenantId, String status);
```

Do not mix both placeholder styles within the same `@Query`. `@Param` is clearer and avoids depending on compiler parameter-name retention. Values must always be bound; never concatenate inputs:

```java
// DO NOT DO THIS: building SQL++ via direct value concatenation.
String unsafe = "WHERE status = '" + requestedStatus + "'";
```

Note the distinction: **repository** `@Query` uses `$1`, `$name` placeholders and SpEL macros, whereas **SDK** `Cluster.query(...)` uses `QueryOptions.parameters(...)`. The two APIs do not share binding logic.

### 5.3. `@Query` Expresses Array Predicates Better Than Method Names

Example: "at least one line item satisfies both SKU and minimum quantity":

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} " +
       "AND tenant_id = $tenantId " +
       "AND ANY li IN line_items " +
       "SATISFIES li.sku = $sku AND li.quantity >= $minQuantity END")
List<OrderDocument> findContainingItem(
        @Param("tenantId") String trustedTenantId,
        @Param("sku") String sku,
        @Param("minQuantity") int minQuantity);
```

The `ANY` clause ensures **both checks evaluate on the same element `li`**. Replacing it with two separate `ANY` clauses would wrongly match orders where one item has the SKU and a different item has the quantity.

### 5.4. `Pageable` with Inline Queries

Spring Data Couchbase supports `Pageable`/`Sort` parameters on repository methods. When using an inline `@Query`, **do not hardcode `ORDER BY`, `LIMIT`, or `OFFSET` inside the inline string** while also passing `Pageable`: the framework appends those clauses itself, and the server can reject duplicate clauses.

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} " +
       "AND tenant_id = $tenantId AND status = $status")
Page<OrderDocument> findStatusPageSql(
        @Param("tenantId") String trustedTenantId,
        @Param("status") String status,
        Pageable pageable);
```

This remains a **fundamentally fixed query**. To skip the status condition when omitted, you could write `($status IS NULL OR status = $status)`, though that requires clear `NULL` semantics and index-usage evaluation. For many optional filters, `QueryCriteria` or SDK queries built from controlled fragments are usually easier to optimize.

### 5.5. Strengths and Limitations of `@Query`

**Use when:** SQL++ has a complex yet fixed structure—such as array predicates, specialized aggregations/conditions, or when keeping queries inside repositories is desirable.

**Be careful when:** returning entities from projections missing required metadata fields, mistyping JSON field names, omitting `#n1ql.filter`, mixing placeholder styles, concatenating raw input as identifiers, or trying to stretch a fixed SQL++ statement across hundreds of optional filter combinations.

## 6. Approach 3 — `QueryCriteria` and `CouchbaseTemplate`

When clients may supply or omit individual fields arbitrarily, a factory building criteria at runtime is generally far cleaner than dozens of derived methods or a sprawling `@Query` with toggleable predicates.

### 6.1. Filter DTO

```java
import java.math.BigDecimal;
import java.util.Set;

public record OrderFilter(
        String customerId,
        Set<String> statuses,
        BigDecimal minTotal,
        Long fromInclusive,
        Long beforeExclusive
) {
    public OrderFilter {
        statuses = statuses == null ? null : Set.copyOf(statuses);
    }
}
```

Under this contract, `null` means **do not filter**, while `statuses=[]` is rejected as invalid. Copying the `Set` inside the `record` prevents callers from mutating filter state while the service builds queries.

### 6.2. Building a Fresh Query from Present Conditions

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
public class OrderCriteriaSearch {
    private static final Set<String> ALLOWED_STATUSES =
            Set.of("NEW", "PAID", "SHIPPED", "CANCELLED");

    private final CouchbaseTemplate template;

    public OrderCriteriaSearch(CouchbaseTemplate template) {
        this.template = template;
    }

    public List<OrderDocument> search(
            String trustedTenantId, OrderFilter filter,
            int page, int size) {

        if (page < 0 || size < 1 || size > 100
                || (long) page * size > 10_000L) {
            throw new IllegalArgumentException("Invalid page/size");
        }

        Query query = newFilterQuery(trustedTenantId, filter);
        query.with(PageRequest.of(page, size,
                Sort.by(Sort.Order.desc("createdAtMillis"),
                        Sort.Order.desc("orderNumber"))));

        return template.findByQuery(OrderDocument.class)
                .matching(query)
                .all();
    }

    public long count(
            String trustedTenantId, OrderFilter filter) {
        // Fresh query without the data query's skip/limit/sort.
        return template.findByQuery(OrderDocument.class)
                .matching(newFilterQuery(trustedTenantId, filter))
                .count();
    }

    private Query newFilterQuery(
            String tenantId, OrderFilter filter) {

        if (tenantId == null || tenantId.isBlank() || filter == null) {
            throw new IllegalArgumentException("Invalid tenant/filter");
        }
        if (filter.fromInclusive() != null
                && filter.beforeExclusive() != null
                && filter.fromInclusive() >= filter.beforeExclusive()) {
            throw new IllegalArgumentException("Invalid time range");
        }

        Query query = Query.query(
                QueryCriteria.where("tenantId").is(tenantId));

        if (filter.customerId() != null
                && !filter.customerId().isBlank()) {
            query.addCriteria(QueryCriteria.where("customerId")
                    .is(filter.customerId().trim()));
        }

        if (filter.statuses() != null) {
            if (filter.statuses().isEmpty()
                    || !ALLOWED_STATUSES.containsAll(filter.statuses())) {
                throw new IllegalArgumentException("Invalid status");
            }
            query.addCriteria(QueryCriteria.where("status")
                    .in(filter.statuses().toArray(new String[0])));
        }

        if (filter.minTotal() != null) {
            if (filter.minTotal().compareTo(BigDecimal.ZERO) < 0) {
                throw new IllegalArgumentException("minTotal must be >= 0");
            }
            query.addCriteria(QueryCriteria.where("total")
                    .gte(filter.minTotal()));
        }

        if (filter.fromInclusive() != null) {
            query.addCriteria(QueryCriteria.where("createdAtMillis")
                    .gte(filter.fromInclusive()));
        }
        if (filter.beforeExclusive() != null) {
            query.addCriteria(QueryCriteria.where("createdAtMillis")
                    .lt(filter.beforeExclusive()));
        }

        return query;
    }
}
```

In this example, `tenantId`, `customerId`, and `createdAtMillis` passed to `QueryCriteria.where(...)` are **Java property names** expressing criteria at the Spring Data layer. Because the entity uses `@Field` aliases, **verify the final SQL++ generated** by your active API and version to ensure it emits `tenant_id`, `customer_id`, and `created_at_ms` matching the JSON. Never assume every DSL variant automatically translates every string path to its stored name.

### 6.3. Strengths and Limitations

**Use when:** optional filter combinations are the primary concern and you want to leverage converters, entity mapping, `CouchbaseTemplate`, sorting, and `Pageable` pagination.

**Verify carefully when:** deeply nesting `AND`/`OR` groups; writing specialized array/array-index expressions; depending on server-specific SQL++ functions; renaming fields with `@Field`; or relying on newer APIs introduced in specific Spring Data releases.

Crucial rule: **never store a mutable `Query` or `QueryCriteria` chain in a singleton field** and reuse it across requests. Reuse only the `newFilterQuery` factory, creating fresh objects each time. Never reuse a query carrying `Pageable` for counting.

### 6.4. Controlling Consistency

For SQL++ queries that must wait for indexes to catch up with mutations acknowledged prior to query start, consider the fluent API:

```java
import com.couchbase.client.java.query.QueryScanConsistency;

Query consistentQuery = query.scanConsistency(
        QueryScanConsistency.REQUEST_PLUS);

List<OrderDocument> orders = template
        .findByQuery(OrderDocument.class)
        .matching(consistentQuery)
        .all();
```

`REQUEST_PLUS` can add latency. It **does not** turn separate `search()` and `count()` calls at different instants into a single snapshot. Choose consistency per business requirement rather than enabling it globally for every request.

## 7. Approach 4 — Calling the Couchbase Java SDK Directly

When you need full control over advanced SQL++ structures, exact field names, Query Service options, result metadata, prepared queries, or queries beyond repository limits, the SDK lets you talk directly to the database.

In Couchbase Java SDK 3.x, a typical SQL++ statement runs via `Cluster.query(statement, options)`. It returns a `QueryResult`; `rowsAsObject()` yields `JsonObject` rows shaped by the `SELECT` clause.

### 7.1. Parameterized Query with Array Conditions

```java
import java.util.List;
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryOptions;

public final class OrderSdkSearch {
    private final Cluster cluster;

    public OrderSdkSearch(Cluster cluster) {
        this.cluster = cluster;
    }

    public List<JsonObject> findOrdersContainingSku(
            String trustedTenantId,
            String sku,
            int minQuantity,
            int limit) {

        if (trustedTenantId == null || trustedTenantId.isBlank()) {
            throw new IllegalArgumentException("Missing authenticated tenant");
        }
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("Missing SKU");
        }
        if (minQuantity < 1 || limit < 1 || limit > 100) {
            throw new IllegalArgumentException("Invalid quantity/limit");
        }

        String sql = """
            SELECT META(o).id AS documentId,
                   o.order_number AS orderNumber,
                   o.status AS status,
                   o.created_at_ms AS createdAtMillis
            FROM `shop`.`sales`.`orders` AS o
            WHERE o.tenant_id = $tenantId
              AND ANY li IN o.line_items
                  SATISFIES li.sku = $sku
                       AND li.quantity >= $minQuantity
                  END
            ORDER BY o.created_at_ms DESC, META(o).id DESC
            LIMIT $limit
            """;

        JsonObject parameters = JsonObject.create()
                .put("tenantId", trustedTenantId)
                .put("sku", sku.trim())
                .put("minQuantity", minQuantity)
                .put("limit", limit);

        return cluster.query(
                sql,
                QueryOptions.queryOptions()
                        .parameters(parameters)
                        .readonly(true)
        ).rowsAsObject();
    }
}
```

This is a **direct SQL++ query** that bypasses Spring Data's converter. Accordingly:

- `o.tenant_id`, `o.line_items`, and `o.created_at_ms` are **JSON field names**, not Java property names.
- `$tenantId`, `$sku`, `$minQuantity`, and `$limit` are passed through `QueryOptions.parameters(JsonObject)`, never concatenated into `String sql`.
- `SELECT` defines the result shape; each `JsonObject` contains `documentId`, `orderNumber`, `status`, and `createdAtMillis`—**not an `OrderDocument` instance**.
- The query does not automatically add repository `#{#n1ql.filter}`. If multiple entity types share a collection, include an explicit document-type filter matching your schema/type alias.
- `readonly(true)` signals read-only intent; it does not replace Couchbase RBAC permissions or tenant checks.
- This code assumes `Cluster` is configured and injected by Spring or a lifecycle manager. Never create a new `Cluster.connect(...)` per HTTP request.

### 7.2. Supporting Dynamic Filters or Sorting

Placeholders **bind values**; they cannot arbitrarily substitute identifiers or SQL++ keywords. Never let clients send raw SQL++ snippets or unvalidated field names straight into `ORDER BY`.

```java
String orderExpression = switch (requestedSortBy) {
    case "date"   -> "o.created_at_ms";
    case "number" -> "o.order_number";
    default -> throw new IllegalArgumentException("Unsupported sort field");
};

String direction = switch (requestedDirection) {
    case "asc"  -> "ASC";
    case "desc" -> "DESC";
    default -> throw new IllegalArgumentException("Invalid sort direction");
};

// Only append expressions/directions drawn from a server-defined allowlist.
String orderClause = " ORDER BY " + orderExpression + " " + direction
        + ", META(o).id DESC";
```

When adding multiple optional filters, assemble `WHERE` clauses from **allowlisted** field structures/names, wrap `AND`/`OR` groups in parentheses, and bind all values. Never accept `requestedSortBy` as raw SQL++ or splice request-supplied tenant/collection names into the query.

### 7.3. Query Service vs. SDK KV API

The SDK also supports direct lookups by document key:

```java
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.GetResult;

Collection orders = cluster.bucket("shop")
        .scope("sales")
        .collection("orders");

GetResult result = orders.get("order::2026::0042");
JsonObject storedBody = result.contentAsObject();
```

This is a **KV Get** by document key; unlike `Cluster.query(...)` via Query Service, it requires no secondary index. However, if keys can span tenants, the application layer must still enforce document ownership—knowing a key does not automatically authorize reading it.

### 7.4. When Should You Drop Down to the SDK?

**Consider the SDK when:**

- You need SQL++ with `JOIN`, `UNNEST`, aggregations, subqueries, array predicates, or constructs awkward to express cleanly with existing DSLs.
- You need query metadata, specialized `QueryOptions`, custom JSON/projection shapes, or full control over statement construction.
- Part of the application requires queries beyond the verified capabilities or limits of repositories and templates.
- You explicitly need SDK KV, sub-document, durability, CAS, or transaction APIs.

**Associated costs:** managing JSON keys, discriminators, DTO mapping, bucket/scope/collection names, result limits, tenant authorization, SDK exception handling, and SQL++ test suites yourself. Direct SDK exceptions are also not automatically translated into Spring Data's `DataAccessException` hierarchy.

## 8. Choosing an API Based on Real Requirements

| Scenario | First Recommendation | Rationale |
| --- | --- | --- |
| Fetch PAID orders by tenant, few variants | **Derived query** | Very concise, expressive, method-name property checks |
| Stable SQL++ query with `ANY` on line items | **`@Query`** or SDK | Repository still maps entities; SQL++ expresses same-element check cleanly |
| Admin screen with 6 optional filters and pagination | **`QueryCriteria` + Template** | Adds only present predicates; easy to share one factory for list and count |
| Dashboard with custom aggregations/`UNNEST`/`JOIN` | **SDK SQL++** or `@Query` with projection | Full control over query and output shape |
| Exact lookup by document key | **Repository `findById`** / Template KV / SDK KV | Avoids unnecessary Query Service and secondary index hops |
| Need `OrderDocument` mapped by Spring converter | **Repository/Template** | Minimal manual JSON mapping code |
| Need fine-grained query options/metadata | **SDK** | Direct access to `QueryOptions` and `QueryResult` |
| Need reactive execution | **Verified native reactive APIs** | Never force blocking code onto a reactive pipeline |

Quick decision flow:

```mermaid
flowchart TD
    A["Exact document key already known?"]
    A -->|Yes| KV["Repository/Template/SDK KV"]
    A -->|No| B["Fixed, simple query?"]
    B -->|Yes| D["Derived query"]
    B -->|No| C["Stable SQL++, returning entities?"]
    C -->|Yes| E["@Query"]
    C -->|No| F["Mostly optional filter combinations?"]
    F -->|Yes| G["QueryCriteria + Template"]
    F -->|No| H["SDK SQL++ / specialized API"]
```

This chart is a starting point, not a rigid rule. You can use repositories for common operations, templates for flexible search screens, and the SDK for specialized reporting queries **within the same system**. What matters is that every access path enforces a consistent authorization contract and data semantics.

## 9. Principles All Four Approaches Must Respect

### 9.1. Tenant Protection and Type Discriminators

In multi-tenant applications, `tenantId = trustedTenantId` must be enforced on **every query**. It must come from the authentication/authorization context, never from a client-supplied query string.

```sql
-- Correct: tenant applies across the entire optional condition group.
WHERE tenant_id = $tenantId
  AND (status = "PAID" OR status = "SHIPPED")
```

```sql
-- Wrong: the SHIPPED branch can return documents from other tenants.
WHERE tenant_id = $tenantId AND status = "PAID"
   OR status = "SHIPPED"
```

Derived queries and templates can append entity discriminator conditions via converters; `@Query` should include `#{#n1ql.filter}` when appropriate; SDK queries must decide explicitly whether a type filter is needed. **Never confuse a type discriminator filter with tenant authorization.**

### 9.2. Java Property Names, JSON Keys, and Document IDs

| Concept | In Derived / Criteria | In `@Query` / SDK SQL++ |
| --- | --- | --- |
| Tenant | `tenantId` | `tenant_id` |
| Customer | `customerId` | `customer_id` |
| Timestamp | `createdAtMillis` | `created_at_ms` |
| Order number | `orderNumber` | `order_number` |
| Document key | `@Id`, `findById` | `META(o).id` |

Whenever changing an `@Field` annotation, audit all `@Query` statements, SDK SQL++, indexes, and historical data; annotations do not migrate old documents automatically.

### 9.3. `NULL`, `MISSING`, and "Omitted Filter"

In SQL++:

- JSON containing `"customer_id": null` evaluates to `NULL`.
- A document lacking the `customer_id` key evaluates to `MISSING`.
- DTO `customerId == null` in the **example API contract** means **do not add a customer filter condition**.

These three meanings are not interchangeable. If business rules require finding documents missing a field, query explicitly with `IS MISSING`. If searching specifically for `NULL`, use `IS NULL`. Never write `customer_id = NULL` to mean "skip this filter."

### 9.4. Page Limits and Total Ordering

Every API must enforce `page >= 0`, `1 <= size <= 100`, and deep-offset caps. Ordering by `createdAtMillis DESC` alone is insufficient if multiple orders share a timestamp; append `orderNumber` or the document key as a stable, unique tie-breaker.

For large datasets or continuous pagination under concurrent writes, consider **keyset/cursor pagination** instead of offsets. Cursors must lock down both sort order and filters; switching from Template to SDK does not fix duplicate or skipped rows caused by mutating data.

### 9.5. Secondary Indexes Matter More Than the API Name

For queries filtering tenant + status and sorting by timestamp:

```sql
CREATE INDEX ix_orders_tenant_status_created
ON `shop`.`sales`.`orders`(
    tenant_id, status, created_at_ms DESC, order_number DESC
);
```

For `ANY li IN line_items SATISFIES li.sku = ... END`, evaluate an **array index**:

```sql
CREATE INDEX ix_orders_tenant_item_sku
ON `shop`.`sales`.`orders`(
    tenant_id,
    DISTINCT ARRAY li.sku FOR li IN line_items END
);
```

These indexes are **starting points**; they are not guaranteed optimal for every combination of status, customer, quantity, and sort. Take the SQL++ produced by whichever API you choose and run `EXPLAIN` to inspect selected indexes, index scans, fetches, sorts, and processed item counts. Avoid creating an index on Java property name `createdAtMillis` when JSON actually stores `created_at_ms`.

### 9.6. TTL, CAS, Transactions, and Scan Consistency

| Aspect | Impact on Queries | Application Decision |
| --- | --- | --- |
| **TTL** | Documents can expire between pages or between list and count queries | Decide whether UI tolerates dynamic datasets or needs snapshots |
| **CAS / `@Version`** | Guards concurrent writes, **does not** create read snapshots | Use optimistic locking on writes; do not treat it as read isolation |
| **Transactions** | Consistency boundaries live inside the transaction | Never keep transactions open across multiple HTTP user requests to fake pagination |
| **Scan consistency** | SQL++ may read secondary indexes lagging behind recent writes | Choose `REQUEST_PLUS`/mutation-state when needed and measure latency |
| **KV vs. SQL++** | KV by document key follows a different read path from Query Service | Prefer `findById`/KV when only the document key is needed |

The SDK offers `QueryOptions.scanConsistency(QueryScanConsistency.REQUEST_PLUS)` and `QueryOptions.consistentWith(MutationState)`; Spring Data offers corresponding scan consistency options per API/version. Match the exact read-after-write requirement rather than assuming `REQUEST_PLUS` gives a snapshot across multiple HTTP requests.

### 9.7. Reactive and Exception Handling

- **Reactive repositories** and `ReactiveCouchbaseTemplate` fit when the entire pipeline is non-blocking and your Spring Data version supports the required operations.
- The SDK provides reactive APIs like `cluster.reactive().query(...)`, returning `Mono`/`Flux` streams that require proper backpressure, error, and resource handling.
- Never call `.block()` on a reactive request path solely to invoke a blocking repository.
- Spring Data translates many data-access errors into its exception hierarchy, whereas the SDK throws its own exceptions. When mixing APIs, establish consistent error categorization, retry policies, and metrics.

## 10. Testing All Four Approaches on Identical Data

You cannot compare fairly if the four implementations run against different datasets or different conditions. Seed a multi-tenant fixture with at least two tenants:

| Document | Tenant | Status | Total | SKU/Quantity | Expected for tenant store-01, status PAID |
| --- | --- | --- | ---: | --- | --- |
| A | store-01 | PAID | 450000 | SKU-42 × 2 | Yes |
| B | store-01 | PAID | 120000 | SKU-42 × 1 | Yes |
| C | store-01 | NEW | 900000 | SKU-42 × 5 | No |
| D | store-01 | SHIPPED | 500000 | SKU-09 × 3 | No |
| E | store-02 | PAID | 900000 | SKU-42 × 4 | **No** |

**Equivalence test:** invoke derived `findByTenantIdAndStatus`, `@Query` repository, `QueryCriteria`, and SDK with identical tenant/store/status filters. Compare **sets of document IDs** (not merely counts) and exact ordering under identical `ORDER BY`. For SKU + minQuantity, compare `@Query` and SDK directly since derived/criteria approaches do not naturally express the same element-level semantics.

### 10.1. Test Matrix

| Case | What to Verify |
| --- | --- |
| Tenant only, no optional filters | Never returns records from other tenants |
| Status PAID | Returns A and B, never C, D, or E |
| `minTotal=0` | Not mistaken for "omitted" |
| `statuses=[]` and `statuses=null` | Follows chosen contract: empty rejected, null unfiltered |
| `fromInclusive = T` | Includes documents equal to T |
| `beforeExclusive = T` | Excludes documents equal to T |
| `line_items=[{SKU-42,1},{SKU-09,5}]` | Does not match SKU-42 with minQty=2 when checking same element |
| `customer_id` missing or `null` | `MISSING` differs from `NULL` and from omitted filter parameter |
| Two orders with same timestamp | Secondary sort key determines order |
| `Page` and `COUNT` | Count shares identical filters without page `LIMIT/OFFSET` |
| Write followed by immediate query | Scan consistency honors chosen contract |
| `@Field("tenant_id")` | Actual SQL++ uses `tenant_id`, not `tenantId` |
| Query lacking suitable index | `EXPLAIN` and metrics expose the cost rather than blaming a "slow API" |

### 10.2. Benchmarking Fairly

1. Capture the **actual SQL++** (and redacted parameters) emitted by each approach rather than judging from Java code alone.
2. Run `EXPLAIN` on equivalent SQL++ shapes and record the selected index name.
3. Keep keyspace, document count, tenant/status distribution, `LIMIT`, `ORDER BY`, and scan consistency identical.
4. Measure p50/p95/p99 latencies over multiple iterations; never draw conclusions from a single cold local run.
5. Separate end-to-end duration (including converter/JSON serialization/network) from Query Service execution time reported in metrics.
6. Control document size and projections: `SELECT`-ing whole entities has different payload cost than projecting a few columns.

Log a correlation ID / client context ID to correlate application calls with Query Service traces, while **never logging sensitive values directly** such as tenant IDs, customer IDs, or payment details.

## 11. Common Mistakes and Fixes

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| Using derived queries for every filter variant | Method names bloat and lack flexibility | Use a criteria factory or explicit SDK/SQL++ |
| Assuming `@Query` rewrites `customerId` to `customer_id` inside strings | Inline SQL++ targets stored JSON fields | Use actual stored names and test mapping |
| Dropping `#{#n1ql.filter}` when returning entities | Different document types can mix together | Keep recommended macros and verify discriminators |
| Treating `#{#n1ql.filter}` as tenant isolation | Type filtering is not authorization | Enforce trusted tenant predicate separately |
| Mixing `$1` and `$tenantId` in one `@Query` | Parser binds positional and named modes differently | Pick one style and use `@Param` consistently |
| Putting `LIMIT` in `@Query` SQL++ while passing `Pageable` | Duplicate clauses cause malformed queries | Let the framework append sort/page once |
| Reusing a mutable `Query` across requests | Leaks criteria and pagination state | Allocate a fresh query per execution |
| Calling SDK `rowsAsObject()` and casting to `List<OrderDocument>` | Bypasses Spring Data converters | Map explicitly to DTOs or use Spring Data APIs |
| Concatenating client `sortBy` directly into SQL++ | Identifiers/keywords are not bound like values | Allowlist field names and sort directions |
| Querying via Query Service for exact IDs | Unnecessary query and index overhead | Use KV / `findById` |
| Comparing latencies across APIs with different SQL++ and indexes | Unfair comparison | Normalize queries/parameters and inspect `EXPLAIN` |

## 12. Practice Exercises and Suggested Answers

**Exercise 1 — Choosing the API:** Identify the best fit for each scenario:

1. Fetch orders by tenant and fixed status.
2. Screen with seven optional filters and pagination.
3. Find orders with at least one line item matching both SKU and quantity >= 3.
4. Read a document by exact known ID.

**Suggested answer:** (1) derived query; (2) `QueryCriteria` + Template; (3) `@Query` or SDK with `ANY ... SATISFIES`; (4) KV/`findById`.

**Exercise 2 — Spotting a security flaw:** Fix this clause so every branch enforces tenant scope:

```sql
WHERE tenant_id = $tenantId AND status = "PAID"
   OR status = "SHIPPED"
```

**Answer:**

```sql
WHERE tenant_id = $tenantId
  AND (status = "PAID" OR status = "SHIPPED")
```

**Exercise 3 — Mapping:** An entity defines `@Field("created_at_ms") private Long createdAtMillis;`. Write the property segment for a derived method, and the SQL++ path for `@Query` and SDK. Why can't the exact same identifier string be used in all three places?

**Answer:** derived queries use `CreatedAtMillis`; inline SQL++ and SDK use `created_at_ms`. They operate at different mapping layers.

**Exercise 4 — Count and pagination:** Write a `newFilterQuery(...)` returning a fresh `Query` per call; use one query with `PageRequest` to fetch the page and another to `count()`. Explain the risk of reusing the same instance carrying `skip/limit`.

**Exercise 5 — SDK:** Extend `findOrdersContainingSku` to accept optional `status` and allowlisted `sortBy`. Use `JsonObject` to bind values and never concatenate input into SQL++ identifiers.

**Exercise 6 — Choosing indexes:** For `WHERE tenant_id = $tenantId AND status = $status ORDER BY created_at_ms DESC`, propose an index; run `EXPLAIN` and inspect `Order` / index pushdown rather than guessing from the index name.

## 13. Summary and References

**Derived queries** shine for short, stable conditions. **`@Query`** fits when explicit SQL++ is needed while still returning entities through repository converters. **`QueryCriteria` + Template** handles arbitrary combinations of optional filters cleanly while sharing a factory for list and count queries. The **Java SDK** provides maximum control over SQL++, KV, and query options, at the cost of managing field names, mapping, and safety manually.

All SQL++ approaches require **proper tenant scoping, valid named/positional parameters, suitable secondary indexes, bounded results, and testing against real documents**. Never pick an API based on assumptions about speed; measure the final query and inspect `EXPLAIN`.

Official references:

- [Spring Data Couchbase — Repositories and Querying](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html).
- [Spring Data Couchbase — `@Query` Javadoc](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/repository/Query.html).
- [Spring Data Couchbase — Template and direct operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html).
- [Spring Data Couchbase — `Query` API](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/query/Query.html).
- [Spring Data Couchbase — `QueryCriteria` API](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/query/QueryCriteria.html).
- [Couchbase Java SDK — SQL++ Query](https://docs.couchbase.com/java-sdk/current/howtos/sqlpp-queries-with-sdk.html).
- [Couchbase Server — Indexing Overview](https://docs.couchbase.com/server/current/indexes/indexing-overview.html).
- [Couchbase SQL++ — Array Indexing](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/indexing-arrays.html).
