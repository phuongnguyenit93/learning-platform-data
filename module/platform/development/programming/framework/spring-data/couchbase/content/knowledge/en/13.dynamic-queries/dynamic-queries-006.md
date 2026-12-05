# Reusing Criteria Without Sharing Mutable State

## 1. The Problem: Reusing Logic While Isolating Every Query Execution

An order lookup service often supports multiple operations driven by the same set of conditions: fetching a page of results, counting total matches, exporting a report, or retrieving the latest order. You want to **reuse the filtering rules** to avoid duplicating code and to prevent the list filter from drifting out of sync with the count query. However, reusing **the same mutable query object** across calls can introduce subtle, hard-to-diagnose bugs.

Suppose request A searches for orders in `store-A` on page 0, and request B searches for orders in `store-B` on page 3. If both call `addCriteria(...)`, `with(Pageable)`, or `limit(...)` on **one shared `Query` instance**, one call can retain predicates, sorting, or pagination from the other. Even without concurrent threads, reusing that instance across two sequential calls can leave stale state behind.

In the **Dynamic Queries** chapter of **SPRING_DATA_COUCHBASE**, the safe technique is:

> **Reuse the criteria-building rules or factory functions; instantiate a fresh `Query` and fresh `QueryCriteria` instances for each operation to be executed.**

This is part of building a Couchbase data access layer with Spring Data: document mapping, repositories, `CouchbaseTemplate`, SQL++, and decisions around bucket/scope/collection, indexes, performance, consistency, TTL, CAS, transactions, and reactive APIs.

After this lesson, you will be able to:

1. Distinguish **reusable code** from **shared mutable state objects**.
2. Identify operations that mutate `Query` and `QueryCriteria` chains.
3. Build a **factory method** that produces fresh queries from input filters.
4. Share the same rules across data fetching, counting, exporting, and pagination without leaking state.
5. Design input DTOs protected against unintended mutation and test isolation across requests.

> **Version note:** Examples use Java 17+ and the `org.springframework.data.couchbase.core.query.Query`, `QueryCriteria`, and `CouchbaseTemplate` APIs of modern Spring Data Couchbase (5.x/6.x). Cross-check exact APIs against your project's Spring Boot/Spring Data version. The examples focus on object lifecycle and do not assume query objects are thread-safe to share.

## 2. Three Object Categories with Different Lifecycles

| Object | Responsibility | Recommended Lifecycle |
| --- | --- | --- |
| `CouchbaseTemplate` | Executes Couchbase operations using connection and mapping config | Spring-managed bean; typically reused |
| `QueryCriteria` | Represents comparison predicates and logical `AND`/`OR` links | Newly created when building a query expression |
| `Query` | Holds criteria, sort, skip/limit, consistency options, and query metadata | Newly created for each execution with its own parameters/result type |
| Filter DTO | Carries validated input values | An immutable snapshot per request |
| Factory / helper | Translates a filter into `Query` and `QueryCriteria` | Pure functions or stateless components holding no mutable query |

APIs such as `Query.addCriteria(...)`, `Query.with(Sort)`, `Query.with(Pageable)`, `Query.skip(...)`, `Query.limit(...)`, and `Query.scanConsistency(...)` **set or mutate state on the target `Query` object**. `QueryCriteria` provides chaining methods like `and(...)` and `or(...)`; reusing an instance or criteria chain makes it easy to accidentally carry over previously attached links and conditions. Treat the entire criteria tree under construction as **local state belonging to a single query**.

Spring Data Couchbase provides a `new Query(existingQuery)` constructor, but the existence of a copy constructor **does not guarantee that all nested criteria objects remain independent as your application intends**. When reliable isolation is required, construct a fresh query from immutable inputs rather than relying on copying a mutated query.

### 2.1. Visualizing the Correct Data Flow

```mermaid
flowchart TD
    RULE["Shared filter logic: newQuery(tenantId, filter)"]
    FILTER["Immutable filter values"]
    REQ_A["Request A / tenant A"]
    REQ_B["Request B / tenant B"]
    QUERY_A["New Query A + new criteria A"]
    QUERY_B["New Query B + new criteria B"]
    REQ_A --> RULE
    REQ_B --> RULE
    FILTER --> RULE
    RULE --> QUERY_A
    RULE --> QUERY_B
    QUERY_A --> EXEC_A["CouchbaseTemplate"]
    QUERY_B --> EXEC_B["CouchbaseTemplate"]
```

The diagram emphasizes that two requests **share how a query is built**, not a `Query` **instance**. In practice, each request has its own filter snapshot; the edges from the factory to the queries depict the shared builder logic, with no mutable object passed across threads.

## 3. Anti-Pattern: Storing `Query` in a Field or Singleton

The following code **should not be used**:

```java
import org.springframework.data.couchbase.core.query.Query;
import org.springframework.data.couchbase.core.query.QueryCriteria;
import org.springframework.data.domain.PageRequest;
import org.springframework.stereotype.Service;

@Service
public class UnsafeOrderQueryFactory {
    // WARNING: shared mutable state across every request to this service.
    private final Query shared = Query.query(
            QueryCriteria.where("status").is("PAID"));

    public Query forRequest(String tenantId, int page) {
        shared.addCriteria(QueryCriteria.where("tenantId").is(tenantId));
        shared.with(PageRequest.of(page, 20));
        return shared;
    }
}
```

Problems that arise:

- Calling A with `tenantId=store-A` followed by B with `tenantId=store-B`: the underlying query can accumulate both tenant conditions instead of each request having only one tenant.
- A subsequent call with `page=3` can overwrite `skip`/`limit` on the object still used by an earlier call.
- Under concurrent execution, there is no basis to treat these mutations as synchronized across request boundaries.
- `@Service` beans default to singleton scope, making a `shared` field especially prone to becoming unintended shared state.

Similarly, the following pattern is also unsuitable:

```java
// WARNING: do not cache a criteria instance and keep chaining per-request conditions onto it.
private static final QueryCriteria BASE =
        QueryCriteria.where("status").is("PAID");

static QueryCriteria forTenant(String tenantId) {
    return BASE.and("tenantId").is(tenantId);
}
```

Criteria-chaining methods can affect the internal structure of the criteria chain. Never treat `BASE` as an immutable constant merely because it is declared `static final`: `final` only prevents reassigning the reference, not mutating the object's internal state.

### 3.1. The Problem Appears Even in Single-Threaded Code

Even purely sequential code can break:

```java
Query q = Query.query(QueryCriteria.where("tenantId").is("store-01"));
q.with(PageRequest.of(2, 20));

// Later reusing q for counting and forgetting to build a fresh query.
// q still carries page 2 offset and limit 20.
```

The count result can become misleading or depend on how `count` handles leftover options. The right rule is to **build a separate count query from the same filters**, rather than reusing an object carrying pagination state.

## 4. Design Rule: Immutable Inputs, Fresh Query, Discard After Use

A well-designed factory has these characteristics:

1. Receives all required inputs via parameters; never reads or mutates a shared `Query` field.
2. Validates the mandatory access scope and filter invariants.
3. Calls `QueryCriteria.where(...)` and `Query.query(...)` **fresh inside each invocation**.
4. Each optional branch builds a new criterion from current inputs without grabbing criteria linked by a prior request.
5. Returns the new query so the caller can configure sorting, pagination, and consistency for its specific operation.
6. Never retains the created query in `static` fields, `@Service` fields, caches, or user session state.

General pattern:

```java
Query newQuery(String trustedTenantId, SearchFilter filter) {
    Query query = Query.query(
            QueryCriteria.where("tenantId").is(trustedTenantId));

    if (filter.hasStatus()) {
        query.addCriteria(
                QueryCriteria.where("status").is(filter.status()));
    }
    // ... Remaining optional conditions are likewise created fresh.
    return query;
}
```

`newQuery` is the **reusable function**. `query` and the `QueryCriteria` inside it are **fresh objects** for that invocation. Note that the snippet above is an illustrative pattern; `hasStatus()` and the DTO record in the next section are defined by the application.

## 5. Complete Example with `CouchbaseTemplate`

The system stores orders in the collection configured for the entity. In this example, Java property names and stored field names match:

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

Suppose a document looks like:

```json
{
  "tenantId": "store-01",
  "orderNumber": "SO-2026-0421",
  "customerId": "customer-42",
  "status": "PAID",
  "total": 250000,
  "createdAtMillis": 1792992000000
}
```

Because `@Id` describes the document key, it is not necessarily stored as a JSON property named `id`. This example assumes `orderNumber` is populated on every document, unique, and immutable **within a tenant**, allowing it to act as a secondary sort key. For fields renamed via `@Field`, verify how your project's Spring Data Couchbase query API and mapping layer translate Java property paths to stored paths.

### 5.1. DTO Using Immutable Values

```java
// Java 17+: String, BigDecimal, and Long are all immutable value types.
public record OrderFilter(
        String customerId,
        String status,
        BigDecimal minTotal,
        Long createdFromInclusive
) {}
```

Using a `record` prevents setters from mutating the DTO after the service starts building queries. However, a `record` only gives **shallow immutability**: if a component is a `List`, `Set`, `Map`, array, or mutable object, make a defensive copy. Section 7 shows how.

### 5.2. Factory Always Creating a Fresh Query

```java
import java.math.BigDecimal;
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
    private static final Set<String> ALLOWED_STATUSES =
            Set.of("NEW", "PAID", "SHIPPED", "CANCELLED");
    private final CouchbaseTemplate template;

    public OrderSearchService(CouchbaseTemplate template) {
        this.template = template;
    }

    public Page<OrderDocument> searchPage(
            String trustedTenantId, OrderFilter filter,
            int page, int size) {

        if (page < 0 || size < 1 || size > 100
                || (long) page * size > 10_000L) {
            throw new IllegalArgumentException("Invalid page/size");
        }

        Pageable pageable = PageRequest.of(
                page, size,
                Sort.by(Sort.Order.desc("createdAtMillis"),
                        Sort.Order.desc("orderNumber")));

        // Data query A: includes filter conditions + pagination.
        Query dataQuery = newFilterQuery(trustedTenantId, filter);
        dataQuery.with(pageable);
        List<OrderDocument> items =
                template.findByQuery(OrderDocument.class)
                        .matching(dataQuery)
                        .all();

        // Count query B: created FRESH from the same inputs, without skip/limit/sort.
        Query countQuery = newFilterQuery(trustedTenantId, filter);
        long total = template.findByQuery(OrderDocument.class)
                .matching(countQuery)
                .count();

        return new PageImpl<>(items, pageable, total);
    }

    // Core idea of this lesson: each call receives an independent Query and criteria.
    private Query newFilterQuery(
            String trustedTenantId, OrderFilter filter) {

        if (trustedTenantId == null || trustedTenantId.isBlank()) {
            throw new IllegalArgumentException("Missing tenant scope");
        }
        if (filter == null) {
            throw new IllegalArgumentException("filter must not be null");
        }

        // Always add access constraints before optional conditions.
        Query query = Query.query(
                QueryCriteria.where("tenantId").is(trustedTenantId));

        if (filter.customerId() != null
                && !filter.customerId().isBlank()) {
            query.addCriteria(QueryCriteria.where("customerId")
                    .is(filter.customerId().trim()));
        }

        if (filter.status() != null && !filter.status().isBlank()) {
            String status = filter.status().trim();
            if (!ALLOWED_STATUSES.contains(status)) {
                throw new IllegalArgumentException("Invalid status");
            }
            query.addCriteria(QueryCriteria.where("status").is(status));
        }

        if (filter.minTotal() != null) {
            if (filter.minTotal().compareTo(BigDecimal.ZERO) < 0) {
                throw new IllegalArgumentException("minTotal must not be negative");
            }
            query.addCriteria(QueryCriteria.where("total")
                    .gte(filter.minTotal()));
        }

        if (filter.createdFromInclusive() != null) {
            query.addCriteria(QueryCriteria.where("createdAtMillis")
                    .gte(filter.createdFromInclusive()));
        }

        return query;
    }
}
```

Key observations:

- `template` is an **injected dependency** that can be reused across the bean lifecycle. The service holds no `Query` or `QueryCriteria` fields.
- `newFilterQuery(...)` uses only local variables. Even when called twice with the same inputs, it returns **two distinct query instances**.
- One instance receives `Pageable` to fetch data; the other retains only the filter predicates for counting.
- `tenantId` comes from the authenticated context, never letting an optional DTO alter the access scope.
- `minTotal = 0` still means the filter was provided; only `minTotal == null` means skip.
- The secondary sort key `orderNumber` guarantees total ordering under the assumption of uniqueness and immutability within the tenant. If your project cannot guarantee this, pick another unique discriminator such as the document key via the appropriate SQL++ API. Constructing fresh objects alone does not fix non-deterministic ordering.

**Consistency limitation:** even though both queries use the same logic, `all()` and `count()` are two separate executions. Under concurrent writes/deletes, TTL expirations, or index lag, they can still observe two different data states. Choose an appropriate scan consistency or snapshot design if business rules demand results from a single point in time.

## 6. Reusing Condition Fragments via Factories, Not Shared Instances

Sometimes multiple services need to reuse a predicate like "active orders" or "displayable statuses." Three common approaches are:

| Style | Reusable? | Safe from Shared Query State? |
| --- | --- | --- |
| `static final QueryCriteria ACTIVE = ...` | Shares the same instance | **Not recommended**; the criteria object could be chained further |
| `static final Query BASE_QUERY = ...` | Shares the same instance | **No**; mutating the query affects other requests |
| `static QueryCriteria activeCriteria() { return QueryCriteria.where(...); }` | Reuses creation logic | **Yes**, creates a fresh instance every call |
| `Supplier<QueryCriteria>` whose lambda calls `where(...)` inside | Reuses creation logic | **Yes**, provided it does not capture a mutable instance |
| `newFilterQuery(filter)` | Reuses all rules | **Yes**, provided the helper genuinely allocates new components |

### 6.1. Factory Method

```java
private static QueryCriteria paidCriteria() {
    return QueryCriteria.where("status").is("PAID");
}

private static QueryCriteria highValueCriteria(BigDecimal min) {
    return QueryCriteria.where("total").gte(min);
}

// Each call to these helpers returns a brand-new QueryCriteria.
Query first = Query.query(paidCriteria());
Query second = Query.query(paidCriteria());
```

This is the simplest, most testable approach when a reusable condition can be encapsulated in a method.

### 6.2. Proper and Improper `Supplier` Usage

```java
import java.util.function.Supplier;

// RIGHT: calling get() allocates a new QueryCriteria.
Supplier<QueryCriteria> freshPaid =
        () -> QueryCriteria.where("status").is("PAID");

Query queryA = Query.query(freshPaid.get());
Query queryB = Query.query(freshPaid.get());
```

Conversely:

```java
// WRONG: the lambda keeps returning the exact same prebuilt instance.
QueryCriteria cached = QueryCriteria.where("status").is("PAID");
Supplier<QueryCriteria> sharedPaid = () -> cached;

Query queryA = Query.query(sharedPaid.get());
Query queryB = Query.query(sharedPaid.get());
```

The `Supplier` type itself **does not guarantee** that every call produces a fresh object. What happens inside the lambda determines allocation. If a `Supplier` closes over a mutable collection or DTO, criterion values can also change between calls.

### 6.3. Combining Fragments with Clear Boundaries

If you want to compose an `OR` group, build a **fresh** group for each query and inspect the parentheses of the generated SQL++:

```java
private static QueryCriteria allowedStatusCriteria() {
    // Two statuses on the same field: IN is simpler than OR.
    return QueryCriteria.where("status").in("PAID", "SHIPPED");
}

private static Query newActiveOrdersQuery(String tenantId) {
    Query query = Query.query(
            QueryCriteria.where("tenantId").is(tenantId));
    query.addCriteria(allowedStatusCriteria());
    return query;
}
```

If business logic requires `tenantId = T AND (A OR (B AND C))`, ensure the grouped criteria are created fresh and **verify the actual parentheses**. For expressions not easily controlled with the DSL, consider parameterized SQL++:

```sql
SELECT META(o).id, o.status, o.total
FROM `shop`.`sales`.`orders` AS o
WHERE o.tenantId = $tenantId
  AND (
        o.status IN $activeStatuses
        OR (o.status = $newStatus AND o.total >= $minTotal)
      );
```

Here `$tenantId`, `$activeStatuses`, `$newStatus`, and `$minTotal` must be bound via the query API. Never concatenate values from an HTTP request directly into the SQL++ string.

## 7. DTOs with Collections: `record` Does Not Mean Deeply Immutable

Another pitfall is holding conditions in a mutable list inside a `record`:

```java
import java.util.List;

record UnsafeFilter(List<String> statuses) {}

List<String> callerList = new ArrayList<>();
callerList.add("PAID");

UnsafeFilter filter = new UnsafeFilter(callerList);
callerList.add("CANCELLED"); // filter.statuses() changed too.
```

`UnsafeFilter` is a record, yet it still holds a **reference** to the same `List`. If a request is in flight and other code mutates that list, calls to the factory at different moments can read different values.

The fix is to make a defensive copy:

```java
import java.util.List;
import java.util.Objects;

public record StatusFilter(List<String> statuses) {
    public StatusFilter {
        Objects.requireNonNull(statuses, "statuses");
        statuses = List.copyOf(statuses);
    }
}
```

`List.copyOf` produces an unmodifiable list and severs the link to the caller's mutable collection. It rejects `null` elements; if your API contract treats `statuses == null` as "no filter," handle `null` before calling `List.copyOf`:

```java
public record OptionalStatusFilter(List<String> statuses) {
    public OptionalStatusFilter {
        statuses = statuses == null ? null : List.copyOf(statuses);
    }
}
```

This only **protects the collection wrapper**. If elements themselves are mutable objects, snapshot each element to an immutable value as well; when order and duplicates matter, `List.copyOf` is preferable to `Set.copyOf`. For complex filter payloads, define dedicated DTOs composed of immutable nested records.

Once the filter is frozen, constructing both the list query and the count query from **the same snapshot** becomes unambiguous. Never store a mutable filter in a singleton field where other requests could modify it.

## 8. Should You Cache Queries?

Caching can help, provided you cache the right kind of data.

### 8.1. Things Safe to Share

- **Immutable constants:** validated stored field names, allowed status sets, maximum page sizes.
- **Query-building functions:** static methods, stateless helper components holding no query instances, or fresh-allocating `Supplier`s.
- **Immutable filter descriptors:** records/enums serving as configuration or schemas allowed in SQL++ construction.
- **Connections and templates:** `CouchbaseTemplate` beans and SDK `Cluster` instances managed across the application lifecycle according to library guidance.

### 8.2. Things You Should Not Cache as Mutable Templates

- A `Query` object to which later calls will add `criteria`, `sort`, `skip`, or `limit`.
- A `QueryCriteria` object chained with per-request `and(...)`/`or(...)` calls.
- A `Pageable` treated like a mutable configuration field modified by requests. (`PageRequest` itself is a value object and can be shared if it is truly fixed configuration; in applications, constructing it per request from `page/size/sort` avoids confusion.)
- An SDK `JsonObject` or parameter map being populated in place, if intended for reuse across requests.

If caching is genuinely needed, consider **caching query results** under a key containing tenant, permissions, filters, sort, page, and an appropriate version, paired with a TTL/invalidation policy. **Result caching** is a completely different decision from caching `Query`: stale results become wrong once an order changes status, expires via TTL, or is deleted. In multi-tenant applications, omitting the tenant from the cache key leaks data across users.

### 8.3. A Clean Option: Immutable Query Descriptors

```java
public record SearchDefinition(
        String trustedTenantId,
        OrderFilter filter
) {}

public Query newQuery(SearchDefinition definition) {
    return newFilterQuery(
            definition.trustedTenantId(),
            definition.filter());
}
```

`SearchDefinition` stores only **the data needed to construct** the query. `newQuery` is invoked whenever a `Query` is required. When the inner DTO is also immutable, the descriptor can pass freely across layers without sharing a mutable `Query`.

## 9. Correctness Under Concurrent Execution

In Spring Boot, multiple requests can invoke the same `@Service` instance concurrently. There is no guarantee that two calls execute sequentially in any predictable order. Therefore, your design must eliminate shared mutable state **even before introducing `@Async` or reactive processing**.

Example of a dangerous execution interleaving:

| Step | Request A | Request B |
| --- | --- | --- |
| 1 | Receives tenant A | Receives tenant B |
| 2 | Appends tenant A condition to shared query | |
| 3 | | Appends tenant B condition to shared query |
| 4 | Executes query polluted by both requests | Executes the same polluted object |

The result can be overly narrow conditions, broken pagination, or flaky behavior that is difficult to reproduce. Do not rely on wrapping queries in `synchronized` as a default workaround: it serializes throughput and fails to fix a flawed object-lifecycle design. **Local query construction** is both clearer and lock-free.

### 9.1. Three-Level Isolation Testing

**Level 1 — Factory:** call `newFilterQuery` twice with the same filter and assert that the two returned `Query` objects are **different instances**. Then modify sort/limit on query A and verify query B does not acquire those options. Do not merely compare two SQL++ strings and conclude no instance is shared.

**Level 2 — Semantics:** create test orders in `store-A` and `store-B` with identical statuses. Interleave calls:

```text
searchPage("store-A", status=PAID, page=0)
searchPage("store-B", status=PAID, page=2)
searchPage("store-A", status=PAID, page=0)
```

Expect both `store-A` calls to return the same dataset if the database did not change, and **no documents from `store-B`** in A's results. Also verify `count` is unaffected by the data query's `skip/limit`.

**Level 3 — Concurrency:** use two threads or a small concurrent load test sending requests with different tenants, `page/size` values, and filters. Verify every response contains only its target tenant and satisfies its own predicates; run against stable test data to avoid noise from mutations or TTL. Concurrent tests help surface bugs, though passing a few runs never proves a `Query` is safe to share.

### 9.2. JUnit Test Suggestion

The snippet below sits in an integration test with an injected `OrderSearchService service` and seeded data:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.data.domain.Page;

@Test
void filteringOneTenantDoesNotAffectAnotherRequest() {
    OrderFilter paid = new OrderFilter(null, "PAID", null, null);

    Page<OrderDocument> firstA =
            service.searchPage("store-A", paid, 0, 10);
    Page<OrderDocument> pageB =
            service.searchPage("store-B", paid, 0, 5);
    Page<OrderDocument> secondA =
            service.searchPage("store-A", paid, 0, 10);

    assertThat(firstA.getContent())
            .extracting(OrderDocument::getTenantId)
            .containsOnly("store-A");
    assertThat(pageB.getContent())
            .extracting(OrderDocument::getTenantId)
            .containsOnly("store-B");
    assertThat(secondA.getContent())
            .extracting(OrderDocument::getTenantId)
            .containsOnly("store-A");
    assertThat(secondA.getTotalElements())
            .isEqualTo(firstA.getTotalElements());
}
```

This test assumes the entity provides a `getTenantId()` getter omitted from the earlier domain snippet. Do not run this test against continuously mutating data and misdiagnose count drift as a state-sharing bug. An isolated test should seed tenant A/B data and clean up using the environment's standard mechanism.

## 10. Connections to SQL++, Indexes, and Reactive APIs

### 10.1. A Fresh Query Does Not Mean Every Read Sees the Same State

Two fresh queries built from the same filter can still execute at **different points in time**. Couchbase data can change because of:

- Mutations updating order status.
- Documents expiring via **TTL** or getting deleted.
- SQL++ indexes not yet reflecting recent mutations under default scan consistency.
- Transactions or writes using **CAS** changing the state observed afterward.

A factory **isolates query state on the Java side**; to guarantee result consistency, examine Couchbase read/write semantics separately. If business logic requires "read your own writes," evaluate scan consistency such as `REQUEST_PLUS` and its latency trade-off. Never assume a `Page` query and an independent `COUNT` query form a single snapshot.

### 10.2. Identical Query Shapes Still Need Suitable Indexes

For example, querying by `tenantId`, `status`, and sorting by timestamp:

```sql
CREATE INDEX ix_orders_tenant_status_created
ON `shop`.`sales`.`orders` (
    tenantId, status, createdAtMillis DESC
);
```

Running `EXPLAIN` on the actually generated SQL++ verifies whether the expected index is used. Requests built by the same factory but with different optional filter combinations can select different execution plans. Immutable index/field name constants can be shared, while each `Query` instance is still created separately.

### 10.3. Reactive Does Not Make Mutable Queries Safe

For `ReactiveCouchbaseTemplate`, apply the same principle:

```java
// Inside a service holding ReactiveCouchbaseTemplate reactiveTemplate:
public Flux<OrderDocument> findReactive(
        String tenantId, OrderFilter filter) {
    Query query = newFilterQuery(tenantId, filter);
    return reactiveTemplate.findByQuery(OrderDocument.class)
            .matching(query)
            .all();
}
```

A `Flux` executes when subscribed to; never mutate `query` after handing the `Flux` off to other threads. When **every subscription needs a fresh query**, use `Flux.defer` to allocate on each subscription rather than reusing one query across subscriptions:

```java
public Flux<OrderDocument> findReactivePerSubscription(
        String tenantId, OrderFilter filter) {
    return Flux.defer(() -> {
        Query query = newFilterQuery(tenantId, filter);
        return reactiveTemplate.findByQuery(OrderDocument.class)
                .matching(query)
                .all();
    });
}
```

This example assumes `tenantId` and `filter` were validated and snapshotted before creating the publisher. `Flux.defer` manages the query lifecycle per subscription; it does not automatically fix capturing a mutable `List` or an untrusted `tenantId`. Never call `.block()` to synchronize a reactive flow on a request path.

## 11. Pre-Production Checklist

| Question | Expectation |
| --- | --- |
| Is `Query` stored in `static`, singleton fields, caches, or sessions? | No, unless proven purely immutable data, which this lesson does not assume |
| Does every query receive fresh `QueryCriteria`? | Yes |
| Can `filter` be mutated elsewhere while building the query? | No; snapshot/defensive copy when needed |
| Do data queries and count queries share the same **filter logic**? | Yes; call the same factory to get two fresh queries |
| Are `Sort`, `Pageable`, `limit`, and `skip` applied only to the intended query? | Yes; never leak into counts or other requests |
| Is the mandatory tenant derived from a trusted context? | Yes, never chosen by the client |
| Are dynamic field names and sort directions controlled? | Yes, via allowlist; values are bound |
| Have sequential interleaved and concurrent two-tenant tests been run? | Yes |
| Are the generated SQL++ and indexes verified? | Inspect actual queries and `EXPLAIN` |
| Are reactive queries allocated within the right lifecycle? | Yes; use `defer` if subscriptions must be independent |

## 12. Practice Exercises

**Exercise 1 — Spotting shared state.** Why is the snippet below dangerous?

```java
private static final Query BASE =
        Query.query(QueryCriteria.where("tenantId").is("store-01"));

Query forPage(int page) {
    return BASE.with(PageRequest.of(page, 20));
}
```

**Suggested answer:** `BASE` is assigned only once, yet the `Query` itself can be mutated via `with(...)`. Later calls can overwrite `skip/limit` inside the existing object. Replace it with a `newQuery(tenantId)` factory that returns a fresh instance.

**Exercise 2 — Two operations, one rule.** Implement `searchPage` and `countOrders` sharing `newFilterQuery`. Prove that `countOrders` returns the total count matching the filter, unaffected by `searchPage`'s `page/size`.

**Exercise 3 — Deep immutability.** Given `record Filter(List<String> statuses)`, write a compact constructor preventing callers from adding elements to the list after creating the filter. Then try `filter.statuses().add("PAID")` and state the expected behavior.

**Answer:** use `statuses = List.copyOf(statuses)` if the list is required, or handle `null` per your contract. Calling `add` on the snapshotted record's list must be rejected.

**Exercise 4 — Fixing a reactive bug.** A service stores a `Query` in a field and reuses it across two different `Flux` pipelines. Replace it with a factory + `Flux.defer(...)`, and explain why each subscription needs a fresh query if the publisher can be subscribed to multiple times.

**Exercise 5 — Tenant cross-talk test.** Seed `store-A` and `store-B` orders both having status PAID. Call `searchPage` interleaved with different page sizes and verify no document from another tenant leaks into the results; cross-check the total count from the separate count query.

## 13. Summary and References

**Reuse criteria-building logic, never mutable criteria objects.** In Spring Data Couchbase, `CouchbaseTemplate` is a long-lived collaborator, whereas `Query` and `QueryCriteria` must be constructed per execution. An immutable input DTO and a data-driven pure factory prevent overlapping conditions, broken pagination, wrong counts, and concurrency hazards. Couchbase data consistency, index tuning, and query execution plans remain distinct concerns that still require verification.

Official documentation:

- [Spring Data Couchbase — `Query` API](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/query/Query.html), especially `Query(Query)`, `addCriteria`, `with`, `skip`, `limit`, and `scanConsistency`.
- [Spring Data Couchbase — `QueryCriteria` API](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/query/QueryCriteria.html), especially `where`, `and`, `or`, `in`, and `export`.
- [Spring Data Couchbase — Template operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html).
- [Spring Data — Paging and sorting](https://docs.spring.io/spring-data/commons/reference/repositories/query-methods-details.html).
- [Project Reactor — `Flux.defer` API](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Flux.html#defer-java.util.function.Supplier-).
- [Couchbase Server — Indexing overview](https://docs.couchbase.com/server/current/indexes/indexing-overview.html).
