# Building Dynamic Filters, Sorting, and Pagination for an Order List

In an e-commerce application, an order management screen often needs to combine multiple criteria: order status, customer, amount, creation date range, and order code. Users can choose a sort column, ascending/descending direction, and navigate pages. Creating a dedicated repository method for **every filter combination** quickly becomes unmaintainable; concatenating raw user strings directly into SQL++ introduces injection risks, overly broad queries, and multi-tenant authorization leaks.

The lesson **"Building Dynamic Filters, Sorting, and Pagination for an Order List"** belongs to the **Hands-on Exercises** chapter in the **SPRING_DATA_COUCHBASE** module. We apply document mapping, `ReactiveCouchbaseRepository`, Couchbase SDK reactive queries, SQL++, buckets/scopes/collections, indexes, pagination, and `StepVerifier` to build an order search endpoint runnable in Spring WebFlux. At the same time, the lesson explains the difference between **limiting returned rows** and **query execution cost**, notes TTL, CAS, and consistency, and outlines how to extend to writes or transactions if requirements grow.

> **Core takeaway:** Filter values must be **bound via parameters**; field names and `ORDER BY` keywords must come from a **server-defined allowlist**; `tenantId` must come from the authenticated security context rather than the client; `LIMIT`/`OFFSET` must be pushed down to SQL++; and paginated results are reliable only with a **deterministic sort order** backed by proper indexes/`EXPLAIN`.

## 1. Learning Outcomes

After completing this exercise, you will be able to:

1. Design an `Order` document in a dedicated Couchbase collection with consistent document keys and JSON fields.
2. Model a search request with optional yet **validated** filters.
3. Build a dynamic SQL++ `WHERE` clause without concatenating user values directly into the statement.
4. Build `ORDER BY` with three valid columns and a deterministic tie-breaker.
5. Implement `LIMIT`/`OFFSET` pagination in the Query Service with bounded page size.
6. Return `hasNext` using the `pageSize + 1` technique instead of always running `COUNT`.
7. Execute SQL++ via the Couchbase Java SDK reactive API alongside a Spring Data Couchbase repository for CRUD.
8. Expose a WebFlux endpoint returning `Mono<OrderPage>` without calling `block()`/`subscribe()`.
9. Apply tenant isolation, read-only queries, timeouts, and deliberate error handling.
10. Design indexes for two common filter/sort patterns and inspect `EXPLAIN`.
11. Understand the limitations of offset pagination when data mutates while a user pages through results.
12. Upgrade to keyset/cursor pagination for deep pages or large datasets.
13. Write unit tests for inputs, the query builder, and the service; write integration tests against a real Couchbase cluster.
14. Evaluate performance, secondary-index consistency limits, and cases requiring CAS/transactions accurately.

## 2. Business Problem

Build the endpoint:

```http
GET /api/orders?status=PAID&customerId=CUST-001&minTotalMinor=100000&page=0&size=20&sort=CREATED_AT&direction=DESC
```

An authenticated manager views the list of orders for **the tenant they are authorized to access**. The API supports filtering by:

| Field | Example | Semantics |
| --- | --- | --- |
| `status` | `PAID` | Only return orders with the matching status. |
| `customerId` | `CUST-001` | Only return orders for a single customer. |
| `minTotalMinor` | `100000` | Total amount in minor units, greater than or equal to the value. |
| `maxTotalMinor` | `500000` | Total amount less than or equal to the value. |
| `createdFromMs` | Epoch milliseconds | Creation time **from this instant, inclusive**. |
| `createdToMs` | Epoch milliseconds | Creation time **before this instant, exclusive**. |
| `orderCodePrefix` | `O-2026-` | Order code starting with a valid prefix. |
| `page` | `0` | Zero-based page index. |
| `size` | `20` | Number of rows per page, from 1 to 100. |
| `sort` | `CREATED_AT` | `CREATED_AT`, `TOTAL`, or `ORDER_CODE`. |
| `direction` | `DESC` | `ASC` or `DESC`. |

Sample output:

```json
{
  "page": 0,
  "size": 20,
  "hasNext": true,
  "items": [
    {
      "id": "order::tenant-a::O-2026-102",
      "orderCode": "O-2026-102",
      "customerId": "CUST-001",
      "status": "PAID",
      "totalMinor": 245000,
      "currency": "VND",
      "createdAtMs": 1795000000000
    }
  ]
}
```

The JSON above **illustrates the structure**; `hasNext: true` assumes at least one additional result exists beyond the current page. It is not real output queried from a cluster in this article.

### Acceptance Criteria

- Omitting optional filters never drops the tenant predicate or `deleted = FALSE`.
- Empty or invalid filter values are rejected or normalized according to clear rules.
- Arbitrary column names or SQL++ keywords cannot be injected via `sort` or `direction`.
- Page 0, size 20 returns at most 20 items, setting `hasNext` based on the 21st row.
- Pages maintain a deterministic order when multiple orders share the same creation timestamp.
- Tenant A cannot view Tenant B's orders through any filter combination.
- Never run `findAll().filter(...).skip(...).take(...)` to paginate in Java.
- Indexes/`EXPLAIN` are verified, and tests run with more orders than a single page size.

## 3. Architecture Scope and API Choices

```mermaid
flowchart LR
    A[Client: GET /api/orders] --> B[WebFlux Controller]
    B --> C[OrderSearchService]
    D[Reactive Security Context] --> C
    C --> E[OrderQueryBuilder]
    E --> F[SQL++ + named parameters]
    C --> G[OrderQueryPort]
    G --> H[Couchbase Java SDK reactive query]
    H --> I[Query Service / Index Service]
    I --> H
    H --> C
    C --> B
    J[ReactiveCouchbaseRepository] --> K[KV CRUD by ID]
```

Within the same Spring Data Couchbase application:

- **`ReactiveCouchbaseRepository<OrderEntity,String>`** is convenient for CRUD, `findById`, and document mapping.
- **`ReactiveCouchbaseTemplate`** can support custom queries depending on the release API; check signatures and support for sorting, projection, and paging.
- **Couchbase Java SDK reactive query** is the path chosen in this exercise for explicit control over SQL++, named parameters, `ORDER BY`, and `LIMIT` when optional predicates vary widely.
- **Do not mix results across these paths** assuming they share identical entity callbacks, CAS metadata, auditing, or transaction context.

Examples use conceptual syntax from **Couchbase Java SDK 3.x**, Spring Data Couchbase, Java 17+, Spring WebFlux, and Reactor. For other deployment versions, verify exact query option APIs, reactive result mapping, annotations, and auto-configuration. Do not treat isolated snippets as a runnable project without adding dependencies, cluster configuration, fixtures, security, and tests.

## 4. Preparing the Practice Environment

You need a Couchbase Server/cluster where creating indexes and reading/writing documents is permitted in a **dedicated development or test environment**. Use:

```text
Bucket:      app
Scope:       sales
Collection:  orders
```

These names are illustrative namespaces. When running for real, application configuration and SQL++ must point to the exact same bucket/scope/collection, the user must have appropriate KV/query/index permissions, and the collection must exist before seeding.

In Spring Boot, dependencies typically include Spring WebFlux, Spring Data Couchbase reactive support, the Couchbase Java SDK, and Reactor/JUnit test libraries. Pick a compatible BOM/version via your Spring Boot version; **never add two different SDK versions just because you copied a snippet**.

### 4.1. Safety Rules for Testing

Never create indexes or run bulk seed/delete operations on production for this exercise. Fixture data must be isolated in a test keyspace or test tenant and cleaned up afterward. Never use real user PII or real tokens in sample records.

## 5. Designing the Order Document

A normalized document:

```json
{
  "tenant_id": "tenant-a",
  "order_code": "O-2026-101",
  "customer_id": "CUST-001",
  "status": "PAID",
  "total_minor": 145000,
  "currency": "VND",
  "created_at_ms": 1795000000000,
  "updated_at_ms": 1795000100000,
  "deleted": false
}
```

Document ID:

```text
order::tenant-a::O-2026-101
```

Rules:

1. `tenant_id` and `order_code` must be validated from business/identity context—never let the client supply an arbitrary tenant when searching.
2. `total_minor` is an integer representing **the currency's smallest minor unit**; never use `double` for monetary values.
3. `created_at_ms`/`updated_at_ms` store consistent epoch milliseconds; convert user timestamps at the request boundary.
4. `deleted` has an explicit boolean value on **every document**. The predicate `deleted = FALSE` does not automatically include documents missing the field.
5. `status` uses standardized values such as `NEW`, `PAID`, `SHIPPED`, `CANCELLED`.
6. The document key helps identify records, but **never replaces the tenant predicate or authorization checks**.
7. If orders contain large line-item arrays, list queries should use a **narrow projection** rather than loading full documents.

### 5.1. Entity for KV CRUD

```java
package example.orders;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("sales")
@Collection("orders")
public class OrderEntity {

    @Id
    private String id;

    @Field("tenant_id")
    private String tenantId;

    @Field("order_code")
    private String orderCode;

    @Field("customer_id")
    private String customerId;

    @Field
    private String status;

    @Field("total_minor")
    private Long totalMinor;

    @Field
    private String currency;

    @Field("created_at_ms")
    private Long createdAtMs;

    @Field("updated_at_ms")
    private Long updatedAtMs;

    @Field
    private Boolean deleted;

    @Version
    private Long version;

    protected OrderEntity() {}

    public String getId() { return id; }
    public String getTenantId() { return tenantId; }
    public String getStatus() { return status; }
    public Long getTotalMinor() { return totalMinor; }

    // Factory, validation, and other accessors omitted.
}
```

`@Version` provides optimistic locking/CAS on supported Spring Data Couchbase paths depending on release; it does not create a JSON `version` field or multi-document transactions.

```java
package example.orders;

import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;

public interface OrderRepository
        extends ReactiveCouchbaseRepository<OrderEntity, String> {
}
```

The list search exercise uses an SDK query returning a projection DTO; the repository here illustrates CRUD integration in the same module. **Never** map partial JSON from a list query into `OrderEntity` and then save an entity missing fields.

## 6. Test Dataset: Including Sort-Key Ties

Seed at least 25–50 documents for one tenant to test `hasNext`, plus some documents for another tenant. Sample table:

| Tenant | Order Code | Status | Customer | Total (minor) | created_at_ms | deleted |
| --- | --- | --- | --- | ---: | ---: | --- |
| tenant-a | O-2026-101 | PAID | CUST-001 | 145000 | 1795000000000 | false |
| tenant-a | O-2026-102 | PAID | CUST-001 | 245000 | 1795000000000 | false |
| tenant-a | O-2026-103 | NEW | CUST-002 | 98000 | 1794900000000 | false |
| tenant-a | O-2026-104 | SHIPPED | CUST-001 | 500000 | 1794800000000 | false |
| tenant-a | O-2026-105 | CANCELLED | CUST-003 | 20000 | 1794700000000 | false |
| tenant-a | O-2026-106 | PAID | CUST-002 | 155000 | 1794600000000 | true |
| tenant-b | O-2026-201 | PAID | CUST-001 | 999000 | 1795000000000 | false |

**Checkpoint:** `O-2026-101` and `O-2026-102` share the same `created_at_ms`, forcing the API to use a **tie-breaker** so ordering never shifts across query plans.

### 6.1. Seeding a Document via SQL++

```sql
INSERT INTO `app`.`sales`.`orders` (KEY, VALUE)
VALUES (
  "order::tenant-a::O-2026-101",
  {
    "tenant_id": "tenant-a",
    "order_code": "O-2026-101",
    "customer_id": "CUST-001",
    "status": "PAID",
    "total_minor": 145000,
    "currency": "VND",
    "created_at_ms": 1795000000000,
    "updated_at_ms": 1795000100000,
    "deleted": FALSE
  }
);
```

Run against the test keyspace. Use fixed IDs so re-seeding never creates duplicate documents; if already present, handle duplicate errors or reset fixtures through a controlled procedure—never run `UPSERT` recklessly in production.

## 7. Filter Model: Nullable with a Strict Contract

Status enum:

```java
package example.orders;

public enum OrderStatus {
    NEW, PAID, SHIPPED, CANCELLED
}
```

Sort direction and allowed columns:

```java
package example.orders;

public enum OrderSort {
    CREATED_AT, TOTAL, ORDER_CODE
}

public enum SortDirection {
    ASC, DESC
}
```

In a real Java project, each top-level `public enum` must reside in its own identically named file; this article groups them into one block for readability rather than implying two `public` enums belong in a single file.

Filter record:

```java
package example.orders;

import java.util.Locale;

public record OrderFilter(
    OrderStatus status,
    String customerId,
    Long minTotalMinor,
    Long maxTotalMinor,
    Long createdFromMs,
    Long createdToMs,
    String orderCodePrefix
) {
    public OrderFilter {
        if (customerId != null) {
            customerId = customerId.trim();
            if (customerId.isEmpty() || customerId.length() > 80) {
                throw new IllegalArgumentException(
                    "Invalid customerId"
                );
            }
        }

        if (minTotalMinor != null && minTotalMinor < 0) {
            throw new IllegalArgumentException(
                "minTotalMinor must not be negative"
            );
        }
        if (maxTotalMinor != null && maxTotalMinor < 0) {
            throw new IllegalArgumentException(
                "maxTotalMinor must not be negative"
            );
        }
        if (minTotalMinor != null && maxTotalMinor != null
                && minTotalMinor > maxTotalMinor) {
            throw new IllegalArgumentException(
                "minTotalMinor exceeds maxTotalMinor"
            );
        }

        if (createdFromMs != null && createdFromMs < 0) {
            throw new IllegalArgumentException(
                "Invalid createdFromMs"
            );
        }
        if (createdToMs != null && createdToMs < 0) {
            throw new IllegalArgumentException(
                "Invalid createdToMs"
            );
        }
        if (createdFromMs != null && createdToMs != null
                && createdFromMs >= createdToMs) {
            throw new IllegalArgumentException(
                "createdFromMs must precede createdToMs"
            );
        }

        if (orderCodePrefix != null) {
            orderCodePrefix = orderCodePrefix
                .trim()
                .toUpperCase(Locale.ROOT);
            if (orderCodePrefix.isEmpty()) {
                orderCodePrefix = null;
            } else if (!orderCodePrefix
                    .matches("[A-Z0-9-]{1,32}")) {
                throw new IllegalArgumentException(
                    "Invalid orderCodePrefix"
                );
            }
        }
    }
}
```

Intentional design choices:

- `null` means **do not apply** that predicate; never write `field = NULL` expecting the query engine to drop the filter automatically.
- `customerId` only needs trimming and a length limit because its value is bound as a parameter, not concatenated into a SQL++ fragment.
- `minTotalMinor`/`maxTotalMinor` enforce non-negativity and `min <= max`.
- Time boundaries use a half-open interval `[createdFromMs, createdToMs)`, making contiguous ranges easy to chain without overlapping boundaries.
- `orderCodePrefix` is normalized and restricted to `A–Z`, digits, and hyphens. Because `LIKE prefix%` is used, client-supplied `%` and `_` wildcards are forbidden.
- If legacy codes contain other characters, implement SQL++-version-appropriate `LIKE` escaping rather than loosely widening the regex.
- There is no `tenantId` field on the client-supplied `OrderFilter`.

## 8. Pagination and Sorting Model

```java
package example.orders;

public record OrderPageRequest(
    int page,
    int size,
    OrderSort sort,
    SortDirection direction
) {
    public OrderPageRequest {
        if (page < 0) {
            throw new IllegalArgumentException(
                "page must not be negative"
            );
        }
        if (size < 1 || size > 100) {
            throw new IllegalArgumentException(
                "size must be between 1 and 100"
            );
        }
        if (sort == null || direction == null) {
            throw new IllegalArgumentException(
                "sort and direction are required"
            );
        }
        long offset = (long) page * size;
        if (offset > 10_000L) {
            throw new IllegalArgumentException(
                "Deep OFFSET pages require cursor pagination"
            );
        }
    }

    public long offset() {
        return (long) page * size;
    }
}
```

Never compute `page * size` as an `int` before casting to `long`: integer multiplication can overflow prior to conversion. The `offset <= 10000` cap is purely an **illustrative bound**; production applications choose limits based on SLOs and measured query cost.

### 8.1. Why Is a Secondary Sort Key Required?

If two orders share `created_at_ms = 1795000000000`, `ORDER BY created_at_ms DESC` leaves their relative order undefined. During `OFFSET` pagination, rows can swap positions across calls or query plans.

Solution: add the **document ID** as a tie-breaker:

```sql
ORDER BY o.created_at_ms DESC, META(o).id DESC
```

When sorting by total amount:

```sql
ORDER BY o.total_minor ASC, META(o).id ASC
```

`META(o).id` is the document ID and uniquely distinguishes every row in the collection. Matching the tie-breaker direction keeps cursor expressions simpler. Evaluate indexes and plans: adding `META(o).id` can affect index sort pushdown, so never assume sorting is always pushed down automatically.

## 9. Response Model: DTO Instead of Full Entity

```java
package example.orders;

public record OrderListItem(
    String id,
    String orderCode,
    String customerId,
    String status,
    long totalMinor,
    String currency,
    long createdAtMs
) {
}
```

```java
package example.orders;

import java.util.List;

public record OrderPage(
    List<OrderListItem> items,
    int page,
    int size,
    boolean hasNext
) {
}
```

Do not return CAS/version, sensitive payment fields, street addresses, or full line items when the list screen needs only the fields above. Narrow projections reduce network bytes and mapping overhead, though they **do not automatically guarantee** a covering index—always inspect `EXPLAIN`.

## 10. Principles for Building Dynamic SQL++ Safely

A dynamic query has two categories of inputs:

**Data values** such as tenant, status, min/max, timestamps, and prefix **are bound** via `$tenantId`, `$status`, `$minTotalMinor`, etc.

**SQL++ structure** such as column names, `ASC`/`DESC` direction, and collection names **must never come directly from client strings**. They must be selected by the server from a fixed set of constants.

### 10.1. Dangerous Example: Concatenating Raw Input into `ORDER BY`

```java
// Anti-pattern: letting the client inject arbitrary SQL fragments.
String sql = "SELECT ... FROM ... ORDER BY "
    + requestSort;
```

Client-supplied `requestSort` can break syntax or alter query structure. Named parameters **do not replace identifier allowlisting**: `ORDER BY $sortField` cannot be used to bind arbitrary column names.

### 10.2. Dangerous Example: Concatenating Filter Values

```java
// Anti-pattern: concatenating customerId into a SQL literal.
String sql = "WHERE o.customer_id = '"
    + customerId
    + "'";
```

Even if code attempts manual escaping, correctness depends on character encoding and SQL++ parsing rules. Using **named parameters** is safer and easier to test.

## 11. Creating `QuerySpec` Independent of Query Execution

```java
package example.orders;

import com.couchbase.client.java.json.JsonObject;

// Application model, not a built-in SDK class.
public record QuerySpec(
    String statement,
    JsonObject parameters
) {
}
```

The query builder layer is responsible solely for:

- Constructing structurally valid SQL++.
- Collecting named parameters.
- Enforcing the sort column allowlist.
- Remaining free of Spring WebFlux or live SDK connection dependencies.

Separating this layer lets you unit test **SQL++ text and bound values** without a running cluster.

## 12. Solution: SQL++ Builder with Dynamic Filters

```java
package example.orders;

import com.couchbase.client.java.json.JsonObject;
import org.springframework.stereotype.Component;

@Component
public final class OrderQueryBuilder {

    public QuerySpec build(
            String authenticatedTenant,
            OrderFilter filter,
            OrderPageRequest page) {

        if (authenticatedTenant == null
                || authenticatedTenant.isBlank()) {
            throw new IllegalArgumentException(
                "Authenticated tenant is required"
            );
        }

        JsonObject params = JsonObject.create()
            .put("tenantId", authenticatedTenant)
            .put("limit", page.size() + 1)
            .put("offset", page.offset());

        StringBuilder sql = new StringBuilder("""
            SELECT META(o).id AS id,
                   o.order_code AS orderCode,
                   o.customer_id AS customerId,
                   o.status AS status,
                   o.total_minor AS totalMinor,
                   o.currency AS currency,
                   o.created_at_ms AS createdAtMs
            FROM `app`.`sales`.`orders` AS o
            WHERE o.tenant_id = $tenantId
              AND o.deleted = FALSE
            """);

        if (filter.status() != null) {
            sql.append(" AND o.status = $status");
            params.put("status", filter.status().name());
        }

        if (filter.customerId() != null) {
            sql.append(" AND o.customer_id = $customerId");
            params.put("customerId", filter.customerId());
        }

        if (filter.minTotalMinor() != null) {
            sql.append(" AND o.total_minor >= $minTotalMinor");
            params.put(
                "minTotalMinor", filter.minTotalMinor()
            );
        }

        if (filter.maxTotalMinor() != null) {
            sql.append(" AND o.total_minor <= $maxTotalMinor");
            params.put(
                "maxTotalMinor", filter.maxTotalMinor()
            );
        }

        if (filter.createdFromMs() != null) {
            sql.append(
                " AND o.created_at_ms >= $createdFromMs"
            );
            params.put(
                "createdFromMs", filter.createdFromMs()
            );
        }

        if (filter.createdToMs() != null) {
            sql.append(
                " AND o.created_at_ms < $createdToMs"
            );
            params.put(
                "createdToMs", filter.createdToMs()
            );
        }

        if (filter.orderCodePrefix() != null) {
            sql.append(
                " AND o.order_code LIKE $orderCodePattern"
            );
            params.put(
                "orderCodePattern",
                filter.orderCodePrefix() + "%"
            );
        }

        // Only append expressions mapped from server-defined enums.
        String sortExpression = switch (page.sort()) {
            case CREATED_AT -> "o.created_at_ms";
            case TOTAL -> "o.total_minor";
            case ORDER_CODE -> "o.order_code";
        };

        String direction = switch (page.direction()) {
            case ASC -> "ASC";
            case DESC -> "DESC";
        };

        sql.append(" ORDER BY ")
            .append(sortExpression)
            .append(" ")
            .append(direction)
            .append(", META(o).id ")
            .append(direction)
            .append(" LIMIT $limit OFFSET $offset");

        return new QuerySpec(sql.toString(), params);
    }
}
```

Inside `build`:

- `authenticatedTenant` is passed by the **service** from the security context, never from a client query parameter.
- `deleted = FALSE` is always present and cannot be dropped when `status == null`.
- Predicates are appended only when the corresponding filter field is present.
- All **values** use `JsonObject` named parameters.
- `sortExpression` and `direction` come from fixed enums/switches—never raw client strings.
- `LIMIT` requests `size + 1` to detect whether another page exists.
- `OFFSET` is already validated inside `OrderPageRequest`.
- `ORDER BY` includes the document ID as a tie-breaker to stabilize ordering when primary sort keys collide.

### 12.1. Example Generated SQL++

With `status=PAID`, `minTotalMinor=100000`, `sort=TOTAL`, `direction=ASC`:

```sql
SELECT META(o).id AS id,
       o.order_code AS orderCode,
       o.customer_id AS customerId,
       o.status AS status,
       o.total_minor AS totalMinor,
       o.currency AS currency,
       o.created_at_ms AS createdAtMs
FROM `app`.`sales`.`orders` AS o
WHERE o.tenant_id = $tenantId
  AND o.deleted = FALSE
  AND o.status = $status
  AND o.total_minor >= $minTotalMinor
ORDER BY o.total_minor ASC, META(o).id ASC
LIMIT $limit OFFSET $offset;
```

Corresponding parameters:

```json
{
  "tenantId": "tenant-a",
  "status": "PAID",
  "minTotalMinor": 100000,
  "limit": 21,
  "offset": 0
}
```

**Do not automatically append** `;` to every dynamic query if your driver/SDK follows different statement rules. The semicolon shown in the SQL++ example is just for readability.

### 12.2. Why Not Use `($status IS NULL OR o.status = $status)` for Every Filter?

Writing one static statement with many `OR` branches can seem convenient, but with complex optional filters `OR` can prevent the Query Service from choosing efficient indexes and scan ranges. Appending **predicates only when provided** makes intent clearer and lets you evaluate plans per query shape. However, it also produces multiple statement shapes: monitor query plans, prepared statement caches, and performance under real workloads.

## 13. Query Port: Decoupling the SQL Builder from the SDK

```java
package example.orders;

import reactor.core.publisher.Flux;

// Application-defined port.
public interface OrderQueryPort {
    Flux<OrderListItem> fetch(QuerySpec spec);
}
```

Benefits:

- The builder does not depend on any specific reactive query API.
- The service depends only on `Flux<OrderListItem>`.
- Unit tests can supply a fake port.
- Switching between `Cluster.reactive().query`, `ReactiveCouchbaseTemplate`, or a release-specific wrapper leaves the service contract unchanged.

## 14. Reactive Couchbase SDK Adapter

```java
package example.orders;

import static com.couchbase.client.java.query.QueryOptions.queryOptions;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import org.springframework.stereotype.Repository;
import reactor.core.publisher.Flux;

@Repository
public final class CouchbaseOrderQueryPort
        implements OrderQueryPort {

    private final Cluster cluster;

    public CouchbaseOrderQueryPort(Cluster cluster) {
        this.cluster = cluster;
    }

    @Override
    public Flux<OrderListItem> fetch(QuerySpec spec) {
        return cluster.reactive()
            .query(
                spec.statement(),
                queryOptions()
                    .parameters(spec.parameters())
                    .readonly(true)
            )
            .flatMapMany(result -> result.rowsAsObject())
            .map(this::toItem);
    }

    private OrderListItem toItem(JsonObject row) {
        // Fixtures/schema ensure required fields are non-null.
        return new OrderListItem(
            row.getString("id"),
            row.getString("orderCode"),
            row.getString("customerId"),
            row.getString("status"),
            row.getLong("totalMinor"),
            row.getString("currency"),
            row.getLong("createdAtMs")
        );
    }
}
```

**API note:** This reflects the typical shape of **Couchbase Java SDK 3.x**. Verify `Cluster.reactive().query`, `QueryOptions`, `rowsAsObject()`, `readonly(true)`, and return types against your installed SDK. Mapping JSON here builds a **read-only projection DTO** and bypasses Spring Data entity auditing callbacks/converters used by `repository.save`.

**Invalid data:** `getLong` returns `null` if the field is missing or mis-typed, causing auto-unboxing to throw. In production, enforce schema constraints on write, add explicit null/type checks, emit metrics, and handle legacy records cleanly. **Never default a missing amount to `0`** so the API silently misreports monetary values.

### 14.1. Read-Only Queries Perform No Mutations

`readonly(true)` is the appropriate query option for `SELECT` under SDK support; it **does not replace** Couchbase RBAC permissions or the tenant predicate in SQL++.

### 14.2. Never Close `Cluster` per Request

`Cluster` is typically a singleton bean shared across the application lifecycle. Never call `disconnect` inside `doFinally` per `fetch`. Connection resources are managed by Spring Boot/the application container.

### 14.3. Why Never Call `block()`?

Never write:

```java
// Anti-pattern in WebFlux:
var result = cluster.reactive()
    .query(statement)
    .block();
```

`block()` stalls the calling thread while waiting on the SDK. Return `Flux`/`Mono` to the service layer so WebFlux manages subscription and cancellation.

## 15. Service Building Pages with the `size + 1` Technique

```java
package example.orders;

import java.util.List;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

@Service
public final class OrderSearchService {

    private final TrustedTenantProvider tenants;
    private final OrderQueryBuilder queryBuilder;
    private final OrderQueryPort queryPort;

    public OrderSearchService(
            TrustedTenantProvider tenants,
            OrderQueryBuilder queryBuilder,
            OrderQueryPort queryPort) {
        this.tenants = tenants;
        this.queryBuilder = queryBuilder;
        this.queryPort = queryPort;
    }

    public Mono<OrderPage> search(
            OrderFilter filter,
            OrderPageRequest page) {

        return tenants.requireCurrentTenant()
            .switchIfEmpty(Mono.error(
                new IllegalStateException(
                    "Authenticated tenant is missing"
                )
            ))
            .flatMap(tenantId -> {
                QuerySpec spec =
                    queryBuilder.build(tenantId, filter, page);

                return queryPort.fetch(spec)
                    .collectList()
                    .map(rows -> {
                        boolean hasNext =
                            rows.size() > page.size();

                        List<OrderListItem> visible =
                            List.copyOf(
                                rows.subList(
                                    0,
                                    Math.min(
                                        page.size(),
                                        rows.size()
                                    )
                                )
                            );

                        return new OrderPage(
                            visible,
                            page.page(),
                            page.size(),
                            hasNext
                        );
                    });
            });
    }
}
```

`TrustedTenantProvider` is an **application port**:

```java
package example.orders;

import reactor.core.publisher.Mono;

public interface TrustedTenantProvider {
    Mono<String> requireCurrentTenant();
}
```

A production implementation must extract the tenant from verified principal/claims in the Spring Security reactive context, verify authorization, and never return an empty tenant. `ReactiveSecurityContextHolder` lets you read `SecurityContext`; however, mapping the principal to a tenant depends on your identity schema—never blindly use `getName()` as the tenant without verification.

### 15.1. Why Is `collectList` Acceptable Here?

This exercise **sets `LIMIT = size + 1` in SQL++** and validates `size <= 100`. When the query and SDK honor that row limit, `collectList` collects at most 101 DTOs per request rather than loading all orders of a tenant.

Still account for **row size** (keep projections narrow), HTTP request concurrency, and SDK overhead. `collectList` must never be called on an unbounded `findAll()`.

### 15.2. Why Not Run `COUNT` Immediately?

To render a "Next Page" button when `size=20`, you only need to know whether a **21st row** exists. A separate `COUNT(*)` query may have to scan many index entries and add latency, especially with complex filters. If the UI genuinely needs total page counts, adopt a dedicated or deferred count strategy while accepting that two independent queries can observe slightly different database states.

## 16. WebFlux Controller Accepting Optional Filters

```java
package example.orders;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/api/orders")
public final class OrdersController {

    private final OrderSearchService service;

    public OrdersController(OrderSearchService service) {
        this.service = service;
    }

    @GetMapping
    public Mono<OrderPage> list(
        @RequestParam(required = false)
        OrderStatus status,

        @RequestParam(required = false)
        String customerId,

        @RequestParam(required = false)
        Long minTotalMinor,

        @RequestParam(required = false)
        Long maxTotalMinor,

        @RequestParam(required = false)
        Long createdFromMs,

        @RequestParam(required = false)
        Long createdToMs,

        @RequestParam(required = false)
        String orderCodePrefix,

        @RequestParam(defaultValue = "0")
        int page,

        @RequestParam(defaultValue = "20")
        int size,

        @RequestParam(defaultValue = "CREATED_AT")
        OrderSort sort,

        @RequestParam(defaultValue = "DESC")
        SortDirection direction
    ) {
        OrderFilter filter = new OrderFilter(
            status,
            customerId,
            minTotalMinor,
            maxTotalMinor,
            createdFromMs,
            createdToMs,
            orderCodePrefix
        );

        OrderPageRequest paging =
            new OrderPageRequest(
                page, size, sort, direction
            );

        return service.search(filter, paging);
    }
}
```

Spring WebFlux binds enums from query strings like `PAID`, `CREATED_AT`, and `DESC` depending on conversion configuration. Invalid inputs must return 400 through the framework/exception handler. Notice the code never accepts `tenantId` from the query string.

### 16.1. Use a Dedicated DTO in Real APIs

As filters grow, the controller can adopt a request DTO with validation and binding instead of dozens of parameters. However, never place a **raw SQL++ sort field** or client-controlled tenant into a DTO and pass it straight into the builder.

### 16.2. Pagination Is Not a Transaction

Each `GET /api/orders?page=n` call is an independent query. Even when properly composed with `Mono`, it **does not create a cross-page snapshot**. Newly inserted, updated, or TTL-expired documents can shift the result set between requests.

## 17. Testing the Endpoint with Clear Scenarios

### 17.1. No Filters

```http
GET /api/orders?page=0&size=20
```

Expect: list of non-soft-deleted orders belonging to the **authenticated tenant**, sorted by `createdAtMs DESC` then document ID `DESC`, up to 20 items, with zero orders from other tenants.

### 17.2. Status + Customer

```http
GET /api/orders?status=PAID&customerId=CUST-001&page=0&size=10
```

Expect: only `PAID` orders for `CUST-001` within the current tenant. SQL++ must contain **all of** `tenant_id`, `deleted = FALSE`, `status`, and `customer_id`.

### 17.3. Total Amount Range

```http
GET /api/orders?minTotalMinor=100000&maxTotalMinor=250000&sort=TOTAL&direction=ASC
```

Expect: inclusive bounds on both ends; ascending order by `total_minor`, breaking ties by document ID.

### 17.4. Creation Date Range

```http
GET /api/orders?createdFromMs=1794500000000&createdToMs=1795100000000
```

Expect: `created_at_ms >= from` and `created_at_ms < to`. Do not confuse epoch **seconds** with **milliseconds**.

### 17.5. Order Code Prefix

```http
GET /api/orders?orderCodePrefix=O-2026-&size=30
```

Expect: the builder binds `"O-2026-%"` via named parameter `$orderCodePattern`. If the client supplies `%`, `_`, or invalid characters in the prefix, return 400 instead of assembling a raw `LIKE`.

### 17.6. Rejected Inputs

```http
GET /api/orders?page=-1&size=500
GET /api/orders?minTotalMinor=500000&maxTotalMinor=100000
GET /api/orders?sort=RAW_SQL
GET /api/orders?direction=SIDEWAYS
```

Expect: all rejected by validation/binding—never run SQL++ that silently clamps or guesses parameters without the user knowing.

## 18. WebFlux Error Handling and Authorization

Illustrative HTTP contract:

| Error Category | Typical Response |
| --- | --- |
| Invalid page/size/filter/date | `400 Bad Request` |
| Unauthenticated | `401 Unauthorized` |
| Unauthorized tenant or action | `403 Forbidden` or `404` per policy |
| Query Service/SDK temporarily unavailable | `503 Service Unavailable` |
| Backend timeout | `504 Gateway Timeout` depending on architecture |
| Misconfigured SQL++ syntax/index | `5xx` with correlation ID, operational alert |
| Valid empty result | `200 OK` with `items: []`, `hasNext: false` |

Do not do this:

```java
// Anti-pattern: masking outages with an empty page.
return queryPort.fetch(spec)
    .onErrorResume(error -> Flux.empty());
```

Database errors must be properly classified rather than disguised as "no orders found." Returning raw SQL++, stack traces, or sensitive bind values to clients is also inappropriate.

### 18.1. Validate at Both the Boundary and Service

Controller validation catches bad requests early with 400, while the service must still verify tenant/context and re-validate inputs when invoked from background jobs or consumers bypassing HTTP. Never treat internal callers as exempt from business validation.

### 18.2. DTO `status` Is a String While Input Status Uses an Enum

`OrderListItem.status` is a string read from document JSON; if legacy documents hold unexpected statuses, the app needs a clear policy for displaying, hiding, or flagging data errors. Never coerce unknown statuses into `PAID`. User filter inputs are restricted to the `OrderStatus` enum to prevent arbitrary filtering.

## 19. Indexes for Common Queries

Dynamic filters yield many combinations; **do not** create an index for every permutation. Start from actual workloads and measure.

### 19.1. Default List by Tenant and Time

```sql
CREATE INDEX ix_orders_tenant_live_created
ON `app`.`sales`.`orders` (
    `tenant_id`,
    `created_at_ms` DESC
)
WHERE `deleted` = FALSE;
```

### 19.2. List by Status and Time

```sql
CREATE INDEX ix_orders_tenant_status_created
ON `app`.`sales`.`orders` (
    `tenant_id`,
    `status`,
    `created_at_ms` DESC
)
WHERE `deleted` = FALSE;
```

### 19.3. List by Customer and Time

```sql
CREATE INDEX ix_orders_tenant_customer_created
ON `app`.`sales`.`orders` (
    `tenant_id`,
    `customer_id`,
    `created_at_ms` DESC
)
WHERE `deleted` = FALSE;
```

These indexes are **initial starting points**, not guarantees that the planner will pick them or cover every projection. With `ORDER BY META(o).id` as a tie-breaker, sorting or fetching may still be required; if many queries sort by `total_minor`, evaluate a supporting index after measuring.

### 19.4. Inspecting `EXPLAIN`

Example on test data:

```sql
EXPLAIN
SELECT META(o).id AS id,
       o.order_code AS orderCode,
       o.total_minor AS totalMinor,
       o.created_at_ms AS createdAtMs
FROM `app`.`sales`.`orders` AS o
WHERE o.tenant_id = "tenant-a"
  AND o.deleted = FALSE
  AND o.status = "PAID"
ORDER BY o.created_at_ms DESC, META(o).id DESC
LIMIT 21 OFFSET 0;
```

Inspect the plan and runtime metrics:

- Which index was chosen? Does it match the keyspace and predicates?
- Does the index scan narrow down by tenant and status?
- Is there a `Fetch` operator pulling wide documents?
- Does `ORDER BY` have to sort many candidates before returning 21 rows?
- Where is `LIMIT` applied or pushed down?
- How do result size and query duration change as `page` grows?
- Should extra fields be included in the index for a covering query?

**Never claim `LIMIT 21` forces the index to scan only 21 entries.** Filtering, sorting, paging, and execution plans may require significantly more work.

## 20. Why Does Offset Pagination Slow Down on Deep Pages?

`OFFSET` requires the server to determine and discard the leading portion of the ordered result set:

```sql
SELECT META(o).id AS id, o.order_code AS orderCode
FROM `app`.`sales`.`orders` AS o
WHERE o.tenant_id = "tenant-a"
  AND o.deleted = FALSE
ORDER BY o.created_at_ms DESC, META(o).id DESC
LIMIT 21 OFFSET 100000;
```

The query returns at most 21 rows, yet reaching offset 100,000 can require scanning, sorting, and skipping huge numbers of rows depending on the index and plan. That is why this solution caps offset rather than accepting `page=9999999`.

### 20.1. Instability When Data Changes Between Pages

Suppose a client fetches page 0 with `size=2`, and then a new order is inserted at the top of the list. Page 1 using `OFFSET 2` can repeat an order just shown on page 0; conversely, if an order is deleted, an item can be skipped. **A tie-breaker stabilizes ordering within a single state, but it does not create a snapshot across multiple requests.**

### 20.2. When Is Offset Still Appropriate?

Offset works well enough for early pages, small/medium datasets, UIs needing direct page-number jumps, and tolerable mutation rates. Do not ban offset mechanically—choose based on query cost, SLOs, and UX.

## 21. Advanced Exercise: Keyset/Cursor Pagination

When the UI only needs "Load More" over a large dataset, use keyset pagination with a **fixed sort order**:

```sql
SELECT META(o).id AS id,
       o.order_code AS orderCode,
       o.created_at_ms AS createdAtMs,
       o.total_minor AS totalMinor
FROM `app`.`sales`.`orders` AS o
WHERE o.tenant_id = $tenantId
  AND o.deleted = FALSE
  AND (
    o.created_at_ms < $lastCreatedAtMs
    OR (
      o.created_at_ms = $lastCreatedAtMs
      AND META(o).id < $lastDocumentId
    )
  )
ORDER BY o.created_at_ms DESC, META(o).id DESC
LIMIT $limit;
```

The cursor predicate applies only on **subsequent pages**; the first page must omit the entire `lastCreatedAtMs/lastDocumentId` group—never pass `NULL` expecting `< NULL` to be ignored.

When sorting descending, rows on the next page must have a **smaller** primary sort key than the previous page's last cursor, or an equal timestamp with a smaller document ID. For ascending sorts, flip both the comparison operators and the sort direction.

### 21.1. Cursors Are Part of the Security Contract

A cursor must not be an unsigned base64 string of `tenantId:lastCreatedAtMs:lastDocumentId`. Users could tamper with it to escape bounds or probe other data.

A production cursor might contain:

```json
{
  "v": 1,
  "lastCreatedAtMs": 1795000000000,
  "lastDocumentId": "order::tenant-a::O-2026-101",
  "sort": "CREATED_AT_DESC",
  "filtersHash": "hash-of-normalized-filters",
  "expiresAt": 1795600000000
}
```

Then **sign/HMAC or integrity-check** it with a server-managed key, and always bind it to the authenticated tenant, filter/sort hash, cursor version, and expiration. A cursor never replaces `WHERE tenant_id = $tenantId`.

### 21.2. Keyset Still Does Not Automatically Provide a Snapshot

Keyset is usually more stable than offset when new records arrive at the top of the list, yet if an existing row's `created_at_ms`, status, or deleted flag mutates between requests, drift can still happen. When business rules require an immutable snapshot, design a versioned snapshot/export mechanism; Reactor/cursors do not span multiple HTTP calls as one snapshot.

### 21.3. Other Sort Orders Need Dedicated Cursors

For `TOTAL ASC`:

```sql
AND (
  o.total_minor > $lastTotalMinor
  OR (
    o.total_minor = $lastTotalMinor
    AND META(o).id > $lastDocumentId
  )
)
ORDER BY o.total_minor ASC, META(o).id ASC
```

You must bind the full tuple (`totalMinor`, document ID) and check null/missing values, sort direction, filter hash, and indexes. Never reuse a `CREATED_AT_DESC` cursor for `TOTAL_ASC`.

## 22. What If the UI Needs `totalCount`?

Some UIs display "Page 2 of 58." In that case, count using the **exact same filters and tenant**, never the whole collection:

```sql
SELECT COUNT(1) AS totalCount
FROM `app`.`sales`.`orders` AS o
WHERE o.tenant_id = $tenantId
  AND o.deleted = FALSE
  AND o.status = $status;
```

This snippet shows only `status`; a real count query must reuse the **exact predicate set** built for all active filters. Never copy a separate `WHERE` clause missing `tenant`, `deleted`, or amount bounds.

### 22.1. Two Queries Do Not Share a Snapshot Automatically

If the service runs data and count queries concurrently, inserts, updates, deletes, or TTL expirations can occur between them; `totalCount` and `items` will not always agree strictly. `Mono.zip(dataQuery, countQuery)` coordinates publishers—it **does not create a transaction or snapshot**.

### 22.2. `COUNT` Is Not Necessarily Cheap

`COUNT(1)` returns one row, yet it can scan many index entries. Consider:
- Fetching counts only when the UI truly requires them.
- Using `hasNext` for "Load more" UX.
- Caching or returning approximate counts when allowed and labeled clearly.
- Tuning indexes for filters and measuring p95/p99 latency and index scans.

## 23. Search Results and Index Consistency

Couchbase stores documents in KV, whereas SQL++ typically relies on secondary indexes to query by `tenant_id`, `status`, `total_minor`, etc.

After a mutation:

```java
Mono<OrderEntity> saved =
    orderRepository.save(order);
```

A KV `findById` by key sees the document immediately, whereas a SQL++ query by status may **not see it right away** if the secondary index has not caught up under default scan consistency.

If the UI requires read-your-own-write immediately after order creation, evaluate `REQUEST_PLUS` scan consistency or mutation-state/`consistentWith` options **where supported by your SDK/framework release**. Stronger consistency can wait on indexes and increase latency; avoid enabling it on every query when eventual visibility is acceptable.

### 23.1. `hasNext` Also Reflects Data at Query Time

The `(size + 1)`th row existed when the Query Service ran. There is no guarantee it still exists when the user clicks "Next"; TTL, soft deletes, or status changes can alter the list.

### 23.2. Query Options Must Be Chosen Deliberately

In `CouchbaseOrderQueryPort`, you can expand timeout, scan consistency, tracing, and metrics options per SDK version. Never assume options attached to `Cluster.reactive().query` apply identically inside `ReactiveCouchbaseRepository`. Each API path has its own configuration and lifecycle.

## 24. Retries, Timeouts, and Overload

An order search is **SELECT/read-only**, yet it can still be expensive without suitable indexes. Retrying every timeout with `retry(10)` can overload the Query Service.

Your policy should include:

- SDK/query timeouts aligned with SLAs and an end-to-end HTTP deadline.
- Bounded retries only for transient recoverable errors, using backoff and jitter.
- Never retrying input validation, permission, SQL++ syntax, or index configuration errors.
- Limiting concurrent queries via admission control/bulkheads per instance or tenant.
- Failing fast when queues fill instead of holding requests indefinitely.
- Measuring attempts, retries, query scans, response bytes, and p95/p99 latency.

```java
// Illustrative read-retry policy intent without a concrete classifier.
Retry retry = Retry.backoff(
        2,
        java.time.Duration.ofMillis(150)
    )
    .jitter(0.5)
    .filter(this::isTransientReadFailure);
```

`isTransientReadFailure` is an application helper that classifies errors per SDK/Spring Data release and operation. Never filter on `instanceof RuntimeException`, which would retry programming bugs and validation errors.

### 24.1. Cancellation Does Not Necessarily Stop Server Work

When a client disconnects or `timeout` makes Reactor cancel the subscription, the Query Service may already be scanning, sorting, or buffering rows. Never claim client cancellation halts Query Service execution instantaneously with zero resource cost.

## 25. Multi-Tenant Security: Test It as a Mandatory Feature

Seed at least two tenants sharing the same `customer_id` and `status`, and verify every executed query enforces `o.tenant_id = $tenantId` from the authenticated identity.

### 25.1. Do Not Trust a Tenant String in the Endpoint

Avoid endpoints like:

```java
// Anti-pattern: client picks tenant, missing authorization.
@GetMapping("/orders")
Flux<OrderEntity> list(@RequestParam String tenantId) {
    return repository.findAll()
        .filter(o -> tenantId.equals(o.getTenantId()));
}
```

Not only does this waste resources filtering in Java, it lets callers pick any tenant to read. The server-side query must enforce the tenant predicate from the security context.

### 25.2. `customerId` Alone May Not Suffice for Authorization

An employee of tenant A might only be allowed to view orders for customer groups they manage. When such rules apply, add policy-driven predicates/authorization (and check plans/indexes) rather than relying on tenant alone. This lab demonstrates baseline tenant isolation; production requires real ACL/RBAC/ABAC enforcement.

### 25.3. Bounding Page Size Is Also a Safety Control

`size=1000000` can generate massive responses, spiking Query/Index Service load and application memory. Size/offset validation, rate limits, timeouts, and narrow projections must be enforced even for authenticated users.

## 26. Testing the Builder: Verifying Safety Without a Cluster

```java
package example.orders;

import static org.assertj.core.api.Assertions.*;

import org.junit.jupiter.api.Test;

class OrderQueryBuilderTest {

    private final OrderQueryBuilder builder =
        new OrderQueryBuilder();

    @Test
    void bindsTenantAndOptionalFilters() {
        OrderFilter filters = new OrderFilter(
            OrderStatus.PAID,
            "CUST-001",
            100000L,
            250000L,
            null,
            null,
            "O-2026-"
        );

        OrderPageRequest page = new OrderPageRequest(
            0, 20, OrderSort.TOTAL, SortDirection.ASC
        );

        QuerySpec spec = builder.build(
            "tenant-a", filters, page
        );

        assertThat(spec.statement())
            .contains("o.tenant_id = $tenantId")
            .contains("o.deleted = FALSE")
            .contains("o.status = $status")
            .contains("o.customer_id = $customerId")
            .contains("o.total_minor >= $minTotalMinor")
            .contains("o.total_minor <= $maxTotalMinor")
            .contains("o.order_code LIKE $orderCodePattern")
            .contains(
                "ORDER BY o.total_minor ASC, META(o).id ASC"
            )
            .contains("LIMIT $limit OFFSET $offset");

        assertThat(
            spec.parameters().getString("tenantId")
        ).isEqualTo("tenant-a");

        assertThat(
            spec.parameters().getString("status")
        ).isEqualTo("PAID");

        assertThat(
            spec.parameters().getString("orderCodePattern")
        ).isEqualTo("O-2026-%");

        assertThat(
            spec.parameters().getInt("limit")
        ).isEqualTo(21);

        assertThat(
            spec.parameters().getLong("offset")
        ).isEqualTo(0L);
    }

    @Test
    void rejectsInvalidFilterRange() {
        assertThatThrownBy(() -> new OrderFilter(
            null, null, 200L, 100L,
            null, null, null
        )).isInstanceOf(IllegalArgumentException.class);
    }

    @Test
    void rejectsExcessivelyDeepOffset() {
        assertThatThrownBy(() -> new OrderPageRequest(
            10000, 20, OrderSort.CREATED_AT,
            SortDirection.DESC
        )).isInstanceOf(IllegalArgumentException.class);
    }
}
```

These tests verify query structure and validation, **not** that SQL++ executes cleanly or uses indexes efficiently. Integration tests are still required.

### 26.1. Testing Multiple Filter Combinations

Use parameterized tests covering:
- No filters.
- Each filter individually.
- Status + customer + ranges + prefix combined.
- Sort across all 3 fields × 2 directions.
- Boundary equality on timestamps.
- Missing/empty/invalid prefix.
- Blank tenant ID rejected.
- Size 1, size 100, size 0, and 101.
- Page 0 and page/offset exceeding the cap.

### 26.2. Injection Tests

`orderCodePrefix` containing `%`/`_` or injection attempts must be rejected per policy; `sort` and `direction` are strict enums disallowing arbitrary SQL expressions. For `customerId`, since values are safely bound, do not test by concatenating into the statement—assert the value appears solely inside `parameters`.

## 27. Testing the Service with a Fake Query Port and `StepVerifier`

You can test the `size + 1` logic without Couchbase using a fake `OrderQueryPort` returning 3 items when `size=2`.

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class OrderSearchServiceTest {

    @Test
    void returnsSizeItemsAndHasNextWhenExtraRowExists() {
        TrustedTenantProvider tenantProvider =
            () -> Mono.just("tenant-a");

        OrderQueryPort fakePort = spec -> Flux.fromIterable(
            List.of(
                item("O-001"),
                item("O-002"),
                item("O-003")
            )
        );

        OrderSearchService service =
            new OrderSearchService(
                tenantProvider,
                new OrderQueryBuilder(),
                fakePort
            );

        OrderFilter emptyFilters = new OrderFilter(
            null, null, null, null,
            null, null, null
        );

        OrderPageRequest page = new OrderPageRequest(
            0, 2,
            OrderSort.CREATED_AT,
            SortDirection.DESC
        );

        StepVerifier.create(
                service.search(emptyFilters, page)
            )
            .assertNext(result -> {
                assertThat(result.items()).hasSize(2);
                assertThat(result.hasNext()).isTrue();
                assertThat(result.page()).isZero();
            })
            .verifyComplete();
    }

    private OrderListItem item(String code) {
        return new OrderListItem(
            "order::tenant-a::" + code,
            code, "CUST-001", "PAID",
            1000L, "VND", 1795000000000L
        );
    }
}
```

This test verifies list slicing and `hasNext` calculation. A **fake port** does not prove SDK `LIMIT` works; integration tests must execute the real statement and verify row counts when seeding more than one page.

### 27.1. Ensure Tests Catch Missing Tenants

Configure the fake `TrustedTenantProvider` to return `Mono.empty()`, assert the service emits an error, and **never invokes `queryPort`**. For unauthenticated requests, never emit SQL++ with an empty tenant and leak all data.

### 27.2. Testing Empty Results

When the fake port emits `Flux.empty()`, the service must return `OrderPage(items=[], hasNext=false)` cleanly. Never turn empty results into a "database unavailable" error.

## 28. Integration Testing Against Real Couchbase

An integration test should:

1. Create the test namespace and configured indexes.
2. Seed at least 30 orders for `tenant-a`, plus orders for `tenant-b` and `deleted=true`.
3. Use the real `CouchbaseOrderQueryPort` implementation rather than a fake.
4. Invoke the service with a controlled test tenant.
5. Verify responses using `StepVerifier`.
6. Assert `size`, `hasNext`, sort order, and field projection.
7. Fetch the next page and cross-check IDs on an immutable fixture dataset.
8. Inspect SQL++/`EXPLAIN` for common query shapes.

Skeleton:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import reactor.test.StepVerifier;

// Illustrative skeleton: integration fixtures/service already wired.
@Test
void firstPageHasTwentyResultsWhenMoreExist() {
    OrderFilter filters = new OrderFilter(
        OrderStatus.PAID,
        null, null, null, null, null, null
    );

    OrderPageRequest page = new OrderPageRequest(
        0, 20,
        OrderSort.CREATED_AT,
        SortDirection.DESC
    );

    StepVerifier.create(service.search(filters, page))
        .assertNext(result -> {
            assertThat(result.items()).hasSize(20);
            assertThat(result.hasNext()).isTrue();

            assertThat(result.items())
                .allSatisfy(item ->
                    assertThat(item.status()).isEqualTo("PAID")
                );
        })
        .verifyComplete();
}
```

Passing depends on **fixtures containing at least 21 PAID orders for the tested tenant**. If a dataset only has 3 PAID orders, the test must expect `hasNext=false` and the actual size, or seed sufficient data.

### 28.1. Tie-Breaker Test

Seed two orders with identical `created_at_ms` and distinct IDs, then repeat the query multiple times on an **unchanged** dataset. Assert ordering by `META().id`, not merely row count.

### 28.2. Tenant Isolation Test

Query as tenant A and assert no `order::tenant-b::...` IDs appear even when tenant B has orders matching status, customer, and amount. Also query as tenant B to verify B's data appears when properly authenticated. If security-context mapping is complex, test the WebFlux filter/controller layer too rather than only mocking the provider in the service.

### 28.3. Controlled Index/Consistency Testing

When seeding via KV and querying immediately, an index may not yet be caught up under default scan consistency. Integration tests should wait for index readiness or specify appropriate consistency per SDK release rather than relying on arbitrary `Thread.sleep` calls as a guarantee.

## 29. Common Error Analysis

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Returns another tenant's orders | Missing tenant predicate or reading tenant from client | Check builder, `SecurityContext`, and cross-tenant tests. |
| Status filter has no effect | JSON field differs from Java property or predicate not appended | Check `@Field`, `params`, and statement. |
| Date filter returns wrong rows | Using epoch seconds instead of milliseconds, or wrong bounds | Assert `>= from` / `< to` against boundary fixtures. |
| Prefix with `%` widens query | `LIKE` pattern not validated/escaped | Whitelist prefix, bind pattern. |
| Arbitrary sort causes SQL++ error | Raw user input concatenated into `ORDER BY` | Enum/switch allowlist. |
| Pages duplicate or skip rows | Unstable sort or mutating data | Tie-breaker, keyset/UX snapshot policy. |
| `hasNext=false` when more data exists | Query used `LIMIT size` without fetching `size+1` | `LIMIT size + 1`, fixture > size. |
| Response too large | Unbounded `size`, wide projection | Validate `size`, DTO projection. |
| Query slow despite `LIMIT 20` | Unsuitable index, wide sort/fetch/scan | `EXPLAIN` and runtime metrics. |
| Deep pages very slow | Large `OFFSET` | Keyset/cursor and offset cap. |
| Count disagrees with items | Two queries at different instants/consistency | Explain eventual consistency, snapshot policy. |
| Newly saved order missing from query | Secondary index lag | Read by ID, scan consistency, test mapping. |
| SDK mapping null error | Document missing field or wrong type | Validate schema, readback, migration. |
| Client times out while server stays busy | Cancel does not immediately halt Query Service | SDK/Server timeouts, admission control, metrics. |
| Empty filter result hides outage | Overly broad `onErrorResume(Flux.empty())` | Distinguish empty vs. error, log/trace. |

## 30. Graduated Exercise Extensions

### Level 1 — Mandatory Completion

- Implement the entity, repository, DTOs, and filter model.
- Build the query builder with named parameters and a sort allowlist.
- Implement the reactive SDK adapter, service, and WebFlux endpoint.
- Seed more than one page with two tenants and tied timestamps.
- Test validation, `hasNext`, zero cross-tenant leakage, and index plans.

### Level 2 — Performance and Product

- Record metrics for query duration, row/byte counts, p95/p99, and retries.
- Add indexes for high-frequency filter combinations.
- Add response metadata: sort, effective filters, request ID.
- Avoid running count queries when unnecessary.
- Add cursor pagination on `/api/orders/search` or the same endpoint via a dedicated `cursor` parameter.
- Enforce page size and query load quotas per tenant.

### Level 3 — Consistency and Operations

- Identify which read-after-write flows require stronger scan consistency.
- Build an order export job with checkpoints and bounded memory.
- Design soft deletes/tombstones and retention policies.
- If adding order status updates, use CAS/`@Version` and validate state transitions.
- If order status changes must coordinate with inventory/ledgers, use release-supported transactions or outbox/saga patterns.
- Create runbooks for unavailable indexes, Query Service overload, and retry storms.

## 31. Self-Check Questions

**Q1.** Why not create a derived repository method for every combination of status/customer/min/max/date/sort?

Because combinations grow exponentially, method names become unreadable, and different sorts/paginations need tailored policies. A controlled SQL++ builder or dynamic query abstraction centralizes validation, the tenant predicate, and query plan control.

**Q2.** Does a `customerId` containing a single quote pose a SQL injection risk?

If it is **strictly bound** via a named parameter and never spliced into a SQL++ fragment, the quote is treated as data. You should still bound length/format per business rules. The risk comes from concatenating raw text into statements.

**Q3.** Should you bind `$sortField` to substitute column names in `ORDER BY`?

Never use it as a way to accept dynamic field names from callers. Use a server-side enum/switch allowlist and append **server-controlled SQL++ expressions**.

**Q4.** Why is `ORDER BY created_at_ms` insufficient?

Multiple documents can share the same timestamp. You need a unique tie-breaker like `META(o).id` to keep ordering deterministic for a given data snapshot.

**Q5.** Why does the builder use `LIMIT 21` when `size=20`?

The 21st row determines whether a next page exists (`hasNext=true`); the response returns only 20 rows.

**Q6.** Does `LIMIT 21` guarantee the Query Service scans only 21 documents?

No. Filters, sorting, indexes, and query plans can require scanning/fetching many more candidates. Check `EXPLAIN` and runtime metrics.

**Q7.** Is `collectList` always dangerous?

No. When SQL++ caps results at 101 small DTOs, collecting into a page is typically acceptable. What is dangerous is collecting an unbounded `Flux` without server-side limits or with oversized rows.

**Q8.** Why does `status = NULL` not mean "ignore filter"?

In SQL++, `NULL`/`MISSING` have distinct semantics and do not automatically disable a predicate. The builder appends `AND status = $status` only when status is supplied.

**Q9.** Why can consecutive calls to page 0 and page 1 repeat an ID even with a tie-breaker in the sort?

Because consecutive requests can observe **two different states of the dataset** when inserts, deletes, or updates happen between calls. A tie-breaker orders rows within one state; it does not create a multi-request snapshot.

**Q10.** When should you use a cursor?

For deep pages, "Load More" flows, or when you want to avoid high `OFFSET` costs and reduce certain anomalies from inserts at the top of the list. Cursors must still bind tenant/filters/sort and still do not create snapshots.

**Q11.** Why do count and data not always match?

They are usually two independent SQL++ queries that can execute at different instants or consistency points. `Mono.zip` does not create a transaction.

**Q12.** Can you filter by tenant using `Flux.filter` after `findAll()`?

No. The application would read other tenants' data and incur massive unnecessary load. The tenant predicate must run server-side using a trusted identity.

**Q13.** KV `findById` sees a newly saved order, while SQL++ does not—why?

Check secondary index lag, scan consistency, keyspace, field mapping, and type discriminators. Never jump to the conclusion that the write failed.

**Q14.** Does `@Version` on `OrderEntity` force two page queries to share the same snapshot?

No. It provides optimistic locking/CAS on supported mutation paths, not snapshot isolation across paginated queries.

**Q15.** Why never call `repository.save(order)` inside `map` on search results and manually `subscribe()`?

It introduces side effects outside the query lifecycle, breaks error propagation, and can repeat on resubscription. Search endpoints must remain read-only; mutations belong in dedicated services with authorization, CAS/transactions, and idempotency where appropriate.

## 32. Completion Checklist

| Criterion | Evidence |
| --- | --- |
| Correct namespace | Test bucket/scope/collection exist. |
| Correct entity mapping | `@Field` matches JSON, `@Id` matches key. |
| Tenant never from client | `TrustedTenantProvider` reads verified identity. |
| Valid optional filters | Unit tests for min/max/date/prefix. |
| Filters never drop tenant/deleted | Tests for SQL++ text + cross-tenant fixtures. |
| Query values are bound | `JsonObject` named parameters, no raw literal concatenation. |
| Sort uses an allowlist | Enums/switch, invalid input tests. |
| Deterministic tie-breaker | `META(o).id` in `ORDER BY`. |
| Page size/offset capped | `OrderPageRequest` validation. |
| Query-side `LIMIT` fetches extra row | `size + 1`, `hasNext` tests. |
| Response uses narrow DTO/projection | Does not return unnecessary full documents. |
| Controller never calls `block`/`subscribe` | WebFlux returns `Mono<OrderPage>`. |
| SDK query adapter matches release | Tests `Cluster.reactive().query` and row mapping. |
| Missing-field documents handled | Never defaults `amount=0`. |
| Indexes for common workloads | `CREATE INDEX` in test env and `EXPLAIN`. |
| Pages 0/1 verified with fixture > size | Integration tests on a stable dataset. |
| No tenant B leakage | Cross-tenant integration tests. |
| Query failures never become empty pages | Error handling/metrics tests. |
| Timeouts/admission controls present | SDK/Query options and service limits. |
| Consistency properly understood | KV read vs. SQL++ index tests. |
| Cursors follow binding rules | Tenant/filter/sort/HMAC/expiry if implemented. |
| Query cost reported | p95/p99, scans, rows/bytes, timeouts. |
| TTL/soft delete accounted for | Fixtures and `deleted=FALSE` predicate. |
| Future mutations use CAS/transactions | Never infer atomicity from Reactor. |

## 33. Key Takeaways

**Dynamic filtering, sorting, and pagination** in Spring Data Couchbase should follow **a safe, measurable query contract**. Use `OrderFilter` for validation, a builder that appends only active predicates, **named parameters** for data values, an **allowlist** for `ORDER BY`, document ID as a deterministic tie-breaker, and `LIMIT size+1 / OFFSET` at the Query Service to return pages with `hasNext`. In WebFlux, services and reactive SDK adapters must **return publishers** without calling `block()` or `subscribe()`.

Correctness also requires **tenant isolation, narrow projections, proper indexes, and explicit error handling**. Offset pagination is simple but costly on deep pages and does not create snapshots across requests; cursor/keyset pagination is the next step when scale demands it. Secondary indexes may lag recent mutations under default consistency, and TTL/soft deletes/updates can shift results over time. Complete the exercise with **unit tests for the builder and service, integration tests across multiple tenants and tied timestamps, plus `EXPLAIN` and real load measurement**—not merely seeing the endpoint return HTTP 200.
