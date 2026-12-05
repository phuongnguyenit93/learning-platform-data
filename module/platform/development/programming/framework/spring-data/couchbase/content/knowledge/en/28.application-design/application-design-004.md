# Repository Fragments and Custom Query Implementations with Template

## 1. When Built-In Repository Methods Are No Longer Enough

Suppose a sales application stores orders in Couchbase and exposes an endpoint:

```http
GET /api/orders?status=PAID&customerId=C-42&from=1790000000000&page=0&size=20
```

Early on, the repository might need only:

```java
List<OrderDocument> findByTenantIdAndStatus(
        String tenantId, String status);
```

Later, however, the search screen lets users combine multiple statuses, customer filters, minimum totals, date ranges, sorting, and pagination. Creating a separate `findByTenantIdAndStatusAndCustomerIdAnd...` method for every combination leads to an explosion of method names. Putting SQL++ queries or `CouchbaseTemplate` directly inside the Controller couples the HTTP layer to storage details.

**Repository fragments** fill this gap: they extend a Spring Data repository with custom methods and implementations **without replacing** existing CRUD operations, derived queries, or query methods.

This lesson belongs to the **Application Design** chapter of **SPRING_DATA_COUCHBASE**. The module scope covers document mapping, repositories, `CouchbaseTemplate`, SQL++, bucket/scope/collection design, secondary indexes, TTL, CAS, transactions, and reactive API choices. Here we focus on placing flexible queries on the proper **persistence boundary**, preserving tenant isolation, consistency, and testability.

**After this lesson, you will be able to:**

1. Distinguish repository fragments from derived queries, `@Query`, custom base repositories, and services.
2. Declare a fragment interface, implement it using the `Impl` suffix, and compose it into a `CouchbaseRepository`.
3. Use `CouchbaseTemplate`, `Query`, and `QueryCriteria` to build dynamic queries from validated filters.
4. Implement `Page` with separate data and `count` queries sharing identical predicates.
5. Prevent multi-tenant leaks, arbitrary sorting/deep offsets, shared mutable queries, and `@Field` mapping mismatches.
6. Design reactive fragments, test repository composition, and analyze SQL++ performance.

> **Version note:** Examples target Java 17+, Spring Data Couchbase 5.x/6.x, and Java SDK 3.x. The `Query`, `QueryCriteria`, `findByQuery` APIs and fragment composition follow Spring Data documentation; in a real project, pin a compatible BOM and test against a real Couchbase Server. Code blocks in different packages belong in separate Java files.

## 2. Where Do Repository Fragments Fit in the Architecture?

A Spring Data repository in practice is a **composition** of multiple capabilities:

- **Base repository:** `save`, `findById`, `deleteById`, etc.
- **Query methods:** derived queries from method names or `@Query`.
- **Aspects:** module-supported extensions, such as Querydsl when version and configuration allow.
- **Custom fragments:** project-defined interfaces and implementations.

```mermaid
flowchart TB
    API["OrderController"]
    APP["OrderSearchService: tenant permissions + input policy"]
    PROXY["OrderRepository (Spring Data proxy)"]
    BASE["Base Couchbase repository"]
    DERIVED["Derived queries / @Query"]
    FRAG["OrderSearchFragment"]
    IMPL["OrderSearchFragmentImpl"]
    TEMPLATE["CouchbaseTemplate"]
    COUCHBASE["Couchbase Query Service + indexes"]
    API --> APP --> PROXY
    PROXY --> BASE
    PROXY --> DERIVED
    PROXY --> FRAG
    FRAG --> IMPL --> TEMPLATE --> COUCHBASE
```

A fragment **is not a standalone repository** that the application instantiates manually with `new`. Spring Data detects fragments when a repository extends the interface and locates the implementation by configured naming conventions. The implementation is a standard Spring bean, so it can use constructor injection for `CouchbaseTemplate` and other dependencies.

### 2.1. Which Technique Should You Choose?

| Need | Typically suitable approach | Notes |
| --- | --- | --- |
| CRUD by document ID | `CouchbaseRepository` | Uses KV path when key is known; verify authorization |
| Query by 2–3 fixed properties | Derived repository | Concise, readable method names |
| Stable SQL++ with `ANY`, aggregations, or projections | Repository `@Query` or SDK adapter | Bind parameters and use exact JSON field names |
| Optional filters with many combinations | **Fragment + `CouchbaseTemplate`** | Construct fresh criteria/queries per request |
| Multiple repositories needing shared custom behavior | Reusable fragment | Watch generic domain types, naming, and metadata |
| Altering behavior of **every** repository in the module | Custom base repository / repository factory | High complexity; overkill for one screen |
| Domain boundary independent of Spring Data | Application port + Couchbase adapter | Can still use fragments **inside** the adapter |

**No single API is automatically fastest.** Derived queries, Template fragments, and `@Query` can all issue SQL++ to the Query Service. Performance depends on the resulting SQL++, secondary indexes, sorting, projections, scan consistency, dataset size, and tenant data distribution.

## 3. Running Example: Dynamic and Safe Order Search

Assume bucket `shop`, scope `sales`, collection `orders` holds documents like:

```json
{
  "tenant_id": "store-01",
  "customer_id": "customer-42",
  "status": "PAID",
  "total": 250000,
  "created_at_ms": 1792992000000,
  "sort_key": "order::store-01::71af"
}
```

To illustrate `@Field` aliases, the entity uses Java property names different from the JSON keys:

```java
package com.example.shop.orders.persistence;

import java.math.BigDecimal;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;
import org.springframework.data.couchbase.core.mapping.Collection;

@Document
@Scope("sales")
@Collection("orders")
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

    @Field("sort_key")
    private String sortKey;

    @Version
    private Long version;

    public OrderDocument() {}

    // Required constructor/getters/setters omitted.
}
```

`sortKey` is a **unique, immutable stored value** assigned at order creation, often matching the document key. It serves as a secondary sort tie-breaker when multiple orders share the same `createdAtMillis`. Do not assume `Sort.by("id")` always translates to `META().id` across every query path and version; an explicit `sort_key` field keeps the example less dependent on how converters treat `@Id`.

### 3.1. Search Contract

| Field | Required? | Rules in this lesson |
| --- | --- | --- |
| Tenant | **Yes** | Derived from an authenticated, authorized principal; **never taken from query parameters** |
| `customerId` | No | `null` = no filter; blank string = error |
| `statuses` | No | `null` = no filter; empty set `[]` = error; element outside allowlist = error |
| `minTotal` | No | `null` = no filter; `0` valid; negative = error |
| `fromInclusive` | No | Epoch milliseconds, filters `createdAtMillis >= from` |
| `beforeExclusive` | No | Epoch milliseconds, filters `createdAtMillis < before` |
| `page`, `size` | Defaults provided | `page >= 0`; `1 <= size <= 100`; disallow excessively deep offsets |
| Sorting | Server-controlled | `createdAtMillis DESC, sortKey DESC` |

The tenant predicate applies **across all branches**; if `OR` clauses are added later, explicitly parenthesize optional predicates after `tenant = ... AND (...)`.

### 3.2. An Application Filter Type, Not an HTTP DTO

```java
package com.example.shop.orders.application;

import java.math.BigDecimal;
import java.util.Set;

public record OrderSearchFilter(
        String customerId,
        Set<String> statuses,
        BigDecimal minTotal,
        Long fromInclusive,
        Long beforeExclusive
) {
    public OrderSearchFilter {
        // Snapshot; Set.copyOf also rejects null elements.
        statuses = statuses == null ? null : Set.copyOf(statuses);
    }
}
```

`OrderSearchFilter` can be built from query parameters by an API mapper, but **never** attach `@RequestParam` or `@Field` to it. The Service owns authorization and pagination policy. The fragment belongs to the persistence layer, not the place that reads cookies or JWTs.

## 4. Step 1 — Declare the Fragment Interface

Declare only the specialized query capability:

```java
package com.example.shop.orders.persistence;

import com.example.shop.orders.application.OrderSearchFilter;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;

public interface OrderSearchFragment {
    Page<OrderDocument> searchForTenant(
            String trustedTenantId,
            OrderSearchFilter filter,
            Pageable pageable);
}
```

Name it after **the added capability**—`OrderSearchFragment`—rather than a "do-everything repository." The interface publishes only the contract to callers; it contains no SQL++ or `CouchbaseTemplate`.

### 4.1. Main Repository Extends Both Base and Fragment

```java
package com.example.shop.orders.persistence;

import org.springframework.data.couchbase.repository.CouchbaseRepository;
import java.util.List;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String>,
                OrderSearchFragment {

    // Simple queries are still declared as usual.
    List<OrderDocument> findByTenantIdAndStatus(
            String trustedTenantId, String status);
}
```

The Service injects only `OrderRepository` and calls `findById`, `save`, derived queries, and `searchForTenant`:

```java
Page<OrderDocument> found =
        orderRepository.searchForTenant(
                trustedTenantId, filter, pageable);
```

**Do not create a new `OrderRepositoryImpl` and re-implement all CRUD methods.** Spring Data weaves the fragment implementation directly into the repository proxy.

### 4.2. Implementation Naming and File Location

```text
com.example.shop.orders.persistence
├── OrderDocument.java
├── OrderRepository.java
├── OrderSearchFragment.java
└── OrderSearchFragmentImpl.java   <-- matches FRAGMENT name + Impl
```

In Spring Data, the default discovered class name is **`OrderSearchFragmentImpl`**—*the fragment interface name + `Impl` suffix*, not `OrderRepositoryImpl`. Naming it `OrderRepositoryImpl` follows the legacy "single repository-wide custom implementation" pattern, which Spring Data now **discourages** due to ambiguity and naming collisions.

The implementation must reside in a package visible to repository scanning. If placed outside scanned packages or inside a separate library module, configure discovery per Spring Data docs rather than assuming Spring scans the entire classpath automatically.

## 5. Step 2 — Implement the Fragment Using `CouchbaseTemplate`

### 5.1. The Fragment Bean Injects `CouchbaseTemplate`

```java
package com.example.shop.orders.persistence;

import com.example.shop.orders.application.OrderSearchFilter;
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
import org.springframework.stereotype.Component;

@Component
public class OrderSearchFragmentImpl implements OrderSearchFragment {

    private static final Set<String> VALID_STATUSES =
            Set.of("NEW", "PAID", "SHIPPED", "CANCELLED");

    private static final Sort STABLE_SORT = Sort.by(
            Sort.Order.desc("createdAtMillis"),
            Sort.Order.desc("sortKey"));

    private final CouchbaseTemplate template;

    public OrderSearchFragmentImpl(CouchbaseTemplate template) {
        this.template = template;
    }

    @Override
    public Page<OrderDocument> searchForTenant(
            String trustedTenantId,
            OrderSearchFilter filter,
            Pageable pageable) {

        validate(trustedTenantId, filter, pageable);

        // Do not let clients pick arbitrary Sort fields or excessive page sizes.
        Pageable safePageable = PageRequest.of(
                pageable.getPageNumber(),
                pageable.getPageSize(),
                STABLE_SORT);

        // Two separate Query instances with identical filter logic.
        Query pageQuery = newFilterQuery(trustedTenantId, filter)
                .with(safePageable);
        Query countQuery = newFilterQuery(trustedTenantId, filter);

        List<OrderDocument> content = template
                .findByQuery(OrderDocument.class)
                .matching(pageQuery)
                .all();

        long total = template
                .findByQuery(OrderDocument.class)
                .matching(countQuery)
                .count();

        return new PageImpl<>(content, safePageable, total);
    }

    private static Query newFilterQuery(
            String tenantId, OrderSearchFilter filter) {

        // Java property; JSON mapping needs integration testing.
        Query query = Query.query(
                QueryCriteria.where("tenantId").is(tenantId));

        if (filter.customerId() != null) {
            query.addCriteria(QueryCriteria.where("customerId")
                    .is(filter.customerId().trim()));
        }
        if (filter.statuses() != null) {
            query.addCriteria(QueryCriteria.where("status")
                    .in(filter.statuses().toArray(String[]::new)));
        }
        if (filter.minTotal() != null) {
            query.addCriteria(QueryCriteria.where("total")
                    .gte(filter.minTotal()));
        }
        if (filter.fromInclusive() != null) {
            query.addCriteria(
                    QueryCriteria.where("createdAtMillis")
                            .gte(filter.fromInclusive()));
        }
        if (filter.beforeExclusive() != null) {
            query.addCriteria(
                    QueryCriteria.where("createdAtMillis")
                            .lt(filter.beforeExclusive()));
        }
        return query;
    }

    private static void validate(
            String tenantId,
            OrderSearchFilter filter,
            Pageable pageable) {

        if (tenantId == null || tenantId.isBlank()
                || filter == null || pageable == null
                || pageable.isUnpaged()) {
            throw new IllegalArgumentException(
                    "Invalid tenant/filter/pageable");
        }
        if (pageable.getPageNumber() < 0
                || pageable.getPageSize() < 1
                || pageable.getPageSize() > 100
                || pageable.getOffset() > 10_000L) {
            throw new IllegalArgumentException("Invalid page limits");
        }
        if (filter.customerId() != null
                && filter.customerId().isBlank()) {
            throw new IllegalArgumentException("Blank customerId");
        }
        if (filter.statuses() != null
                && (filter.statuses().isEmpty()
                    || !VALID_STATUSES.containsAll(filter.statuses()))) {
            throw new IllegalArgumentException("Invalid statuses");
        }
        if (filter.minTotal() != null
                && filter.minTotal().compareTo(BigDecimal.ZERO) < 0) {
            throw new IllegalArgumentException("Negative minTotal");
        }
        if (filter.fromInclusive() != null
                && filter.beforeExclusive() != null
                && filter.fromInclusive() >= filter.beforeExclusive()) {
            throw new IllegalArgumentException("Invalid date range");
        }
    }
}
```

The implementation intentionally avoids storing `Query` or `QueryCriteria` in fields of the singleton fragment: they are created **fresh per invocation**. `CouchbaseTemplate` is a thread-safe injectable dependency; per-request query objects holding filters must never be shared.

### 5.2. Explaining Each Decision

1. **`OrderSearchFragmentImpl` implements `OrderSearchFragment`**: the repository factory discovers it by name and package during scanning and binds `searchForTenant` into `OrderRepository`.
2. **`CouchbaseTemplate.findByQuery(OrderDocument.class)`**: the template knows the entity type, executes SQL++, and uses Spring Data converters to instantiate `OrderDocument` instead of raw SDK `JsonObject`.
3. **`Query.query(QueryCriteria.where(...))`** starts with the mandatory tenant predicate; optional filters are appended only when present.
4. **`.matching(pageQuery).all()`** returns `List<OrderDocument>`; **`.matching(countQuery).count()`** returns `long`. Both belong to Spring Data Couchbase's fluent Template query API.
5. **`PageImpl`** combines content, `safePageable`, and total count into a `Page`. `Page` provides total elements/pages at the cost of a count query, which is unnecessary for APIs that only ask "is there a next page?".
6. **`safePageable`** enforces two deterministic sort keys, preventing clients from injecting arbitrary sorts and avoiding nondeterministic `ORDER BY` ties when documents share timestamps.
7. **`fromInclusive`/`beforeExclusive`** uses a half-open interval `[from,before)` so adjacent time windows split cleanly without boundary overlaps.
8. **`statuses=[]` is rejected** rather than silently dropping the filter to return all statuses; `minTotal=0` still adds `>= 0` because `null` means "unfiltered."

**Design note:** a fragment interface does not have to return `Page<OrderDocument>`. With strict domain/storage separation, an adapter can return `OrderSummary` or an application page model. This lesson uses `Page<OrderDocument>` to highlight how **Spring Data composition** works.

## 6. Step 3 — Service Controls Authorization, Inputs, and Outputs

The fragment lives in the repository layer and should not read security contexts itself. A service must handle:

- Obtaining the tenant from a trusted principal/session and checking scope authorization.
- Mapping HTTP filters into an application `OrderSearchFilter`; never letting clients compose SQL++.
- Bounding pages/sorts and defining behavior for absent filters, empty sets, or out-of-domain values.
- Enforcing per-customer read permissions when multiple users within a tenant have different access rights.
- Mapping `OrderDocument` into an authorized response/read model without exposing raw entities, CAS, or `_class`.

Minimal service example:

```java
package com.example.shop.orders.application;

import com.example.shop.orders.persistence.OrderDocument;
import com.example.shop.orders.persistence.OrderRepository;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.stereotype.Service;

@Service
public class OrderSearchService {
    private final OrderRepository repository;
    private final OrderAccessPolicy access;

    public OrderSearchService(
            OrderRepository repository, OrderAccessPolicy access) {
        this.repository = repository;
        this.access = access;
    }

    public Page<OrderDocument> search(
            String trustedTenantId, OrderSearchFilter filter,
            int page, int size) {
        access.assertMaySearchTenant(trustedTenantId);
        if (page < 0 || size < 1 || size > 100) {
            throw new IllegalArgumentException("Invalid page");
        }
        return repository.searchForTenant(
                trustedTenantId, filter, PageRequest.of(page, size));
    }
}
```

`OrderAccessPolicy` is an application interface declaring `assertMaySearchTenant`, implemented via your identity/authorization context. If user access is further restricted to **specific customer groups/orders**, the service must pass those restrictions as **mandatory predicates** or deny access—you cannot query by tenant alone and hope the API mapper filters unauthorized rows afterward.

**Filtering permissions after pagination is broken.** Querying 20 orders across the tenant and discarding 15 unauthorized orders produces short pages, leaks counts, and breaks pagination stability. Security predicates belong **before `LIMIT`/count** in the query path or inside appropriately scoped store methods.

### 6.1. Never Attach HTTP Annotations to Fragments

Do not do this:

```java
public interface OrderSearchFragment {
    Page<OrderDocument> search(
            @RequestParam String tenantId,
            @RequestParam String status,
            Pageable pageable);
}
```

A fragment is a data access abstraction, not a Controller. `@RequestParam` belongs in the HTTP adapter, and `tenantId` must be verified from identity before entering the data layer. Internal schedulers/jobs can also invoke fragments with a valid authorization context without faking HTTP requests.

### 6.2. Map Results to DTOs Instead of Returning Entities

Example response:

```java
public record OrderSummaryResponse(
        String id,
        String status,
        java.math.BigDecimal total,
        java.time.Instant createdAt
) {}
```

An API mapper selects fields explicitly:

```java
public OrderSummaryResponse toSummary(OrderDocument doc) {
    return new OrderSummaryResponse(
            doc.getId(),
            doc.getStatus(),
            doc.getTotal(),
            java.time.Instant.ofEpochMilli(doc.getCreatedAtMillis()));
}
```

Larger systems may convert `OrderDocument` to `OrderSummary` in an adapter before the API mapper builds the DTO. The goal is preventing `OrderDocument.version`, `tenantId`, schema metadata, and internal fields from leaking into JSON simply because getters exist.

## 7. Fragment Mechanics: Naming, Bean Scanning, Precedence, and Extensions

### 7.1. Why Is `OrderSearchFragmentImpl` Discovered?

Under **Spring Data repository composition**:

1. `OrderRepository` extends `OrderSearchFragment`.
2. Repository infrastructure builds a proxy for `OrderRepository`.
3. Spring looks up custom fragment implementations matching the interface within scanned packages using the default `Impl` postfix.
4. It weaves the fragment implementation into the proxy composition alongside base CRUD and query methods.
5. Calls to `orderRepository.searchForTenant(...)` dispatch to that implementation.

Standard layout:

```text
OrderSearchFragment.java
  public interface OrderSearchFragment

OrderSearchFragmentImpl.java
  public class OrderSearchFragmentImpl implements OrderSearchFragment

OrderRepository.java
  interface OrderRepository
      extends CouchbaseRepository<OrderDocument, String>,
              OrderSearchFragment
```

This is the **fragment-based programming model** recommended by Spring Data documentation. Avoid `OrderRepositoryImpl` as a monolithic custom implementation tied to the repository name unless required for legacy compatibility.

### 7.2. The `Impl` Postfix Is Configurable

If a project does not use the default postfix, repository configuration can specify another:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.couchbase.repository.config.EnableCouchbaseRepositories;

@Configuration
@EnableCouchbaseRepositories(
        basePackages = "com.example.shop.orders.persistence",
        repositoryImplementationPostfix = "Custom")
class RepositoryConfiguration {
}
```

The implementation must then be named `OrderSearchFragmentCustom` instead of `OrderSearchFragmentImpl`. **Do not add this configuration just to create a fragment**: keeping the default postfix requires zero extra configuration.

When enabling `@EnableCouchbaseRepositories` manually in Spring Boot, verify scan packages carefully so you do not accidentally duplicate repository factories or miss other repositories. In multi-module or multi-tenant cluster setups, bean/template wiring must also align with the selected keyspace and `CouchbaseClientFactory`.

### 7.3. One Repository Can Compose Multiple Fragments

```java
public interface OrderReportFragment {
    java.util.Map<String, Long> countByStatusForTenant(
            String trustedTenantId);
}

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String>,
                OrderSearchFragment,
                OrderReportFragment {
}
```

Its implementation is `OrderReportFragmentImpl`. Fragment inheritance order matters **if two fragments declare conflicting signatures**; custom fragments take precedence over base repositories/aspects, and Spring Data resolves ambiguity by composition order. Avoid overriding `save` or `delete` accidentally, especially when they enforce CAS, auditing, or TTL rules.

### 7.4. Naming and Structural Pitfalls

| Name / structure | Consequence | Fix |
| --- | --- | --- |
| `OrderRepositoryImpl` instead of `OrderSearchFragmentImpl` | Falls back to legacy mechanism or fails to bind as intended | Name after the **fragment interface** |
| Fragment interface not in `OrderRepository extends` | Repository lacks the fragment method | Add the interface to the `extends` clause |
| `OrderSearchFragmentImple` (typo in postfix) | Method parsed as a derived query, failing repository startup | Use `Impl` or the configured postfix |
| Implementation outside scanned packages | Spring Data fails to discover fragment bean | Move into scanned scope or configure documented registration |
| Two implementation beans matching convention name | Ambiguous bean lookup | Clarify bean names/qualifiers and wiring |
| Implementation injects `OrderRepository` itself | Circular dependency risk, unpredictable behavior | Inject `CouchbaseTemplate` or a lower-level port |
| `@NoRepositoryBean` placed on final `OrderRepository` | Concrete repository bean never created | Use only on intermediate base interfaces not meant to be instantiated |

### 7.5. Never Inject the Repository Back Into Its Own Fragment

Anti-pattern:

```java
@Component
class OrderSearchFragmentImpl implements OrderSearchFragment {
    private final OrderRepository orderRepository; // Avoid!
    // ...
}
```

While Spring constructs the repository proxy, it needs the fragment; the fragment in turn demands the repository, creating a circular dependency. A fragment exists to **operate at a lower level**: inject `CouchbaseTemplate`, the SDK, or another data access dependency. If you need to combine base repository operations, orchestrate them in a service or clean port/adapter without creating proxy cycles.

## 8. Entity Mapping, Type Discriminators, and Choosing the Right Keyspace

When using `CouchbaseTemplate` inside a fragment, remember it is Spring Data's mapping layer, **not the raw Couchbase SDK**.

| Representation | Which names to use? |
| --- | --- |
| Java properties and derived methods | `tenantId`, `customerId`, `createdAtMillis` |
| `QueryCriteria.where(...)` in examples | Java properties; verify converter behavior per version |
| Hand-written SQL++ `@Query` | `tenant_id`, `customer_id`, `created_at_ms` |
| Direct SDK SQL++ | Actual JSON names and `META(o).id` for keys |
| API responses | Per HTTP contract: `customerId`, `createdAt` |

### 8.1. Equivalent SQL++ to Inspect Behavior

For example, when filtering tenant = `store-01`, status = `PAID`, and time from `1790000000000`, the semantically equivalent SQL++ is:

```sql
SELECT META(o).id AS documentId,
       o.tenant_id, o.customer_id, o.status,
       o.total, o.created_at_ms, o.sort_key
FROM `shop`.`sales`.`orders` AS o
WHERE o.tenant_id = $tenantId
  AND o.status = $status
  AND o.created_at_ms >= $fromMillis
ORDER BY o.created_at_ms DESC, o.sort_key DESC
LIMIT $limit OFFSET $offset;
```

This is **semantically illustrative SQL++**, not a guarantee of the **exact** SQL++ generated by `CouchbaseTemplate`: Spring Data may add entity construction metadata, type discriminators, aliases, and different SELECT/WHERE structures. Inspect the **actual generated queries** in integration tests and verify JSON field names, tenant predicates, type filters, and indexes.

### 8.2. Raw Fixtures Can Be Filtered Out by Type Metadata

Spring Data may persist a type discriminator such as `_class` to distinguish entities sharing a collection. When inserting fixtures directly via the SDK without the metadata expected by converters/repositories, Template queries can return different results than raw SQL++.

Your test workflow should:

1. Write one fixture via the Spring Data repository and inspect its body via KV to see actual `_class`/fields.
2. Seed JSON fixtures intentionally with matching type aliases, or adopt an explicit discriminator-free mapping policy.
3. Run both the repository fragment and raw SQL++, comparing returned **document IDs**.
4. Distinguish type-filter mismatches from tenant-predicate or secondary-index issues.

**`_class`/type filters never replace tenant authorization.** A document of the right entity type can still belong to a different tenant.

### 8.3. `@Scope` and `@Collection` Are Not Tenant Filters

`@Scope("sales")` and `@Collection("orders")` designate where entities live per mapping configuration. Multiple tenants can share the `orders` collection, so queries must always filter by tenant.

Wrong approach:

```java
// Never accept arbitrary bucket/scope/collection from an HTTP request.
String collectionFromClient = request.getParameter("collection");
```

If a system has multiple Couchbase clusters or templates, the fragment must inject the **matching template** for its repository and domain objects. Injecting a `CouchbaseTemplate` wired to the wrong cluster can run syntactically valid queries against the wrong dataset or breach tenant isolation.

### 8.4. Renaming Fields Requires Migration, Not Just Editing Annotations

Changing `@Field("customer_id")` to `@Field("buyer_id")` points new code at a different JSON key; historical documents, custom SQL++, and indexes do not migrate automatically. Fragments are often **first in the blast radius**, so maintain V1/V2 mapping tests and an expand/migrate/contract rollout plan.

A repository fragment should never hide schema mismatches by silently dropping customer predicates; if older documents lack a field, define explicit `MISSING`/`NULL`/fallback semantics and execute a controlled migration.

## 9. Pagination, Counting, and Bounding Results

### 9.1. Why Build Two Separate `Query` Instances?

A `Query` after `.with(pageable)` typically carries:

```text
filter: tenant + optional predicates
ORDER BY: createdAtMillis DESC, sortKey DESC
OFFSET: page * size
LIMIT: size
```

Whereas `count` needs to count **the entire** filtered dataset:

```text
filter: tenant + optional predicates
ORDER BY: not needed
OFFSET: none
LIMIT: none
```

Reusing the paginated `Query` instance for counting can break semantics or depend on framework optimizations. Calling `newFilterQuery(...)` twice guarantees identical predicates while keeping query state independent.

**Never store `Query` in a bean field:** adding criteria, limits, or sorting mutates the object. A `@Component` fragment is a singleton serving concurrent requests; cross-request filter leakage is a severe data and security bug.

### 9.2. `Page` Has a Cost; Sometimes `Slice` Is Enough

`Page<OrderDocument>` provides `getTotalElements()` and `getTotalPages()`, requiring a count (explicitly called in our example). If the UI only displays a "Load more" button without total counts:

- Fetch up to `size + 1` elements.
- If the `(size + 1)`-th element exists, `hasNext = true`.
- Return at most `size` elements to the UI.
- Skip the count query on this request path.

Check offset and sort bounds when implementing `Slice` logic; ensure `size + 1` stays within system query caps. Across millions of rows, **keyset/cursor pagination** is usually far better than deep offsets.

### 9.3. A Dedicated `Slice` Variant

```java
import java.util.ArrayList;
import java.util.List;
import org.springframework.data.domain.Slice;
import org.springframework.data.domain.SliceImpl;

public Slice<OrderDocument> searchSlice(
        String tenantId, OrderSearchFilter filter, Pageable pageable) {

    validate(tenantId, filter, pageable);
    Pageable safePageable = PageRequest.of(
            pageable.getPageNumber(), pageable.getPageSize(), STABLE_SORT);
    Query query = newFilterQuery(tenantId, filter)
            .with(safePageable);
    query.limit(safePageable.getPageSize() + 1);

    List<OrderDocument> received = template
            .findByQuery(OrderDocument.class)
            .matching(query)
            .all();
    boolean hasNext = received.size() > safePageable.getPageSize();
    List<OrderDocument> content = hasNext
            ? new ArrayList<>(
                    received.subList(0, safePageable.getPageSize()))
            : received;
    return new SliceImpl<>(content, safePageable, hasNext);
}
```

This method is an **extended example** inside `OrderSearchFragmentImpl` (if adopted, declare it on the fragment interface and enforce `size + 1` bounds). Build queries from the factory on every call; **never mutate a shared `Pageable`**. Declare it explicitly on the fragment interface so Spring Data does not try to parse it as a new derived query.

### 9.4. `Page` Is Not an Atomic Snapshot Under Concurrent Writes

Executing `pageQuery` and `countQuery` does not automatically share a single snapshot or transaction. If documents are inserted, deleted, or modified in between:

- `content.size()` may not align with `totalElements` at an instant in time.
- `hasNext` can shift between requesting page 1 and page 2.
- Secondary sorting fixes order **for a stable dataset**, not against concurrent inserts/deletes across requests.

If a use case demands snapshots or strict read-your-writes, design explicit transactions, consistency settings, or versioned read models. Never assume `PageImpl` implies point-in-time snapshot isolation.

## 10. Secondary Indexes and Fragment Query Performance

`findByQuery(...)` targets the Query Service/SQL++ rather than automatically using KV Get. Predicates on `tenantId`, `status`, `customerId`, `createdAtMillis`, and `ORDER BY` need **secondary indexes matching the actual queries**.

### 10.1. Observe Different Query Shapes Separately

When filtering by tenant + one status:

```sql
EXPLAIN SELECT o.tenant_id, o.status,
               o.created_at_ms, o.sort_key
FROM `shop`.`sales`.`orders` AS o
WHERE o.tenant_id = "store-01"
  AND o.status = "PAID"
ORDER BY o.created_at_ms DESC, o.sort_key DESC
LIMIT 20 OFFSET 0;
```

A candidate index:

```sql
CREATE INDEX ix_orders_tenant_status_time
ON `shop`.`sales`.`orders`(
    tenant_id, status, created_at_ms DESC, sort_key DESC
);
```

When filtering by tenant alone **without status**, the query planner may need a different index to avoid excessive scans or sorts:

```sql
CREATE INDEX ix_orders_tenant_time
ON `shop`.`sales`.`orders`(
    tenant_id, created_at_ms DESC, sort_key DESC
);
```

These two indexes illustrate **different access paths**. You do not necessarily deploy both in production; base the decision on traffic distribution, index write overhead, status selectivity, and `EXPLAIN` against representative data.

If `customerId` filters are frequent and highly selective, check whether an index starting with `tenant_id, customer_id, ...` or a specialized query shape performs better. An index tuned for status filters is not automatically optimal when status is absent and customer is present. Avoid blindly creating a separate index for every filter permutation.

### 10.2. Indexes Must Use JSON Names, Not DTO Names

| Java property | JSON key via `@Field` | In SQL++ / index |
| --- | --- | --- |
| `tenantId` | `tenant_id` | `tenant_id` |
| `customerId` | `customer_id` | `customer_id` |
| `createdAtMillis` | `created_at_ms` | `created_at_ms` |
| `sortKey` | `sort_key` | `sort_key` |
| `status` | `status` | `status` |

Changing `@Field` aliases or nested mappings changes the query schema. **Inspect the final SQL++**, because string-based `QueryCriteria` expressions or custom SQL++ are not always translated as assumed. Test against raw V1 and V2 JSON fixtures to catch mismatched field keys rather than relying solely on compilation.

### 10.3. Projections Can Save More Than Changing the API

If the list API only needs ID, status, total, and timestamp, loading full `OrderDocument` instances with large `lineItems` arrays wastes network bandwidth and conversion overhead. A fragment can return `OrderSummary`:

```java
public record OrderSummary(
        String id,
        String status,
        java.math.BigDecimal total,
        java.time.Instant createdAt
) {}

public interface OrderSummaryFragment {
    org.springframework.data.domain.Page<OrderSummary> searchSummaries(
            String trustedTenantId,
            OrderSearchFilter filter,
            org.springframework.data.domain.Pageable pageable);
}
```

When implementing, use the **projection API supported by your Spring Data version** or SDK SQL++ selecting only required fields with explicit row mapping. Do not assume `template.findByQuery(OrderDocument.class)` automatically maps arbitrary DTOs just because field names match: verify how `.project(...)`, `.as(...)`, and converters handle constructors and metadata.

Separating read models from entities also keeps the REST API from accidentally exposing `tenantId`, `@Version`, or type discriminators.

### 10.4. Reading `EXPLAIN` Purposefully

When reviewing a fragment query, record:

1. Actual SQL++, bucket/scope/collection keyspace, and redacted parameters.
2. Selected index, predicates pushed down to index scan, and number of documents fetched.
3. Whether an expensive sort occurs or `ORDER BY` is satisfied by index order.
4. Whether the `count` query uses an efficient index scan.
5. Whether deep `OFFSET` forces the server to scan and discard too many rows.
6. The cost of optional `OR`, `IN`, date-range, and nested-array predicates.

Never optimize on gut feeling that "Template is slower than repositories": both can generate nearly identical SQL++. Measure p50/p95/p99 latency, index scan/fetch counts, payload sizes, and Java conversion time.

## 11. Scan Consistency, TTL, CAS, and Transactions in Fragments

### 11.1. Read-After-Write: Why Doesn't a Query Immediately See a Just-Written Document?

`OrderRepository.save(document)` or `CouchbaseTemplate.insertById(...)` typically uses KV. A status search query, however, reads a **secondary index**, which may lag slightly behind recent mutations. If a test creates an order and immediately searches without finding it, **index lag**—not necessarily a broken fragment binding—may be the cause.

Spring Data `Query` lets you configure scan consistency:

```java
import com.couchbase.client.java.query.QueryScanConsistency;

Query pageQuery = newFilterQuery(trustedTenantId, filter)
        .with(safePageable)
        .scanConsistency(QueryScanConsistency.REQUEST_PLUS);

Query countQuery = newFilterQuery(trustedTenantId, filter)
        .scanConsistency(QueryScanConsistency.REQUEST_PLUS);
```

`REQUEST_PLUS` waits for the index to catch up to mutations committed up to query start before returning results, trading latency for freshness. **Do not apply it globally to every request** without weighing SLAs and cluster load. When mutation-state consistency (`consistentWith`) is required, use the API supporting mutation tokens and test thoroughly.

Note: two `REQUEST_PLUS` queries still execute at **two distinct points in time**; they do not guarantee a shared snapshot between content and count under concurrent writes.

### 11.2. TTL Can Cause Page and Count Mismatches

Couchbase supports document expiration. If certain orders or reservations carry TTLs, documents can expire between the page query and count query, or between two HTTP requests. A fragment **does not decide** document lifetimes; retention belongs to Service/domain policies enforced by the persistence write adapter.

Do not treat a TTL-induced mismatch between count and content as a framework bug. Define the contract for dynamic lists: either accept transient drift or build a snapshot/versioned read model where auditability demands it.

### 11.3. `@Version`/CAS Belongs on the Write Path, Not Filter Predicates

A search fragment is read-only; `@Version` on `OrderDocument` lets Spring Data retain CAS metadata for conditional writes later. If a Service loads a document via a fragment and then updates its status, it **must** enforce authorization and the state machine and let the repository handle CAS. Never mutate status with an ad hoc SQL++ `UPDATE` just because the fragment lives near query code.

Proper separation:

```text
OrderSearchFragment.searchForTenant(...)
    → finds matching documents and returns read models

OrderApplicationService.confirmPaid(orderId)
    → checks tenant and state machine
    → persistence save/update with CAS
    → handles optimistic locking conflicts
```

Never treat `version` from the API as authorization proof, and never let mappers copy arbitrary request payloads onto entities to overwrite CAS.

### 11.4. Multi-Document Transactions Do Not Automatically Form Around Fragments

Spring Data Couchbase supports transactions with appropriate APIs and configuration, yet **calling `searchForTenant` does not create a transaction** or cluster-wide snapshot across the Query Service. If a Service uses `@Transactional`, verify the right transaction manager, which template/repository operations actually enlist, read consistency boundaries, and callback retry rules for your release.

Never keep a transaction open merely to freeze search pages across multiple user requests. When a business operation updates multiple aggregates, design transactions or sagas in the **Service/owner**, never placing commit/rollback logic inside a search fragment.

## 12. Reusing Fragments and Generic Limitations

A fragment can be shared when multiple repositories truly need identical behavior. However, avoid over-genericizing to the point where a fragment guesses domain types, collections, and metadata from unrelated classes.

### 12.1. Capability-Oriented Fragments

Suppose two repositories need a shared count check:

```java
public interface TenantScopedCountFragment {
    long countForTenant(String trustedTenantId);
}
```

It can have a dedicated `TenantScopedCountFragmentImpl` for one domain type, yet if both `OrderRepository` and `InvoiceRepository` extend it unchanged, **which entity type should it count?** `CouchbaseTemplate` always needs `Class<T>` and associated collection metadata; the interface name alone is insufficient.

Options:

1. **Aggregate-specific fragments**, such as `OrderSearchFragment` and `InvoiceSearchFragment`: clear domain type, indexes, predicates, and type filters.
2. **Explicitly wired generic fragments/factories**, e.g., passing `Class<T>` and typed converters via constructor rather than hardcoding the wrong domain type.
3. **Shared application services over multiple ports**, when reusing business validation or query policy rather than Spring Data mechanics.
4. **`spring.factories` fragment registration** when packaging an extension library outside repository packages, per current Spring Data guidelines.

Do not pick generics purely to save lines of code if doing so risks querying the wrong collection or weakening tenant isolation.

### 12.2. When Packaging an Extension as a Library

Spring Data supports registering fragments via `META-INF/spring.factories` for implementations outside component-scanned packages, especially shared repository extensions. Conceptual declaration format:

```properties
com.example.shared.SearchExtension=com.example.shared.DefaultSearchExtension
```

This is a **pattern for packaged extensions**, not a required file for `OrderSearchFragmentImpl`. Implementing a generic extension requires resolving domain types, index names, and repository metadata; Spring Data also offers `RepositoryMethodContext`/metadata exposure with associated runtime overhead. Do not enable metadata exposure across all repositories when only one feature needs it.

### 12.3. When Should You Use an Application Port Instead of a Fragment?

A fragment still surfaces Spring Data types such as `Page<OrderDocument>` to the service. If the domain must stay completely decoupled from storage, define:

```java
// Application layer:
public interface OrderSearchPort {
    OrderSearchPage search(
            AuthorizedOrderScope scope,
            OrderSearchFilter filter,
            PageRequestSpec pageRequest);
}
```

Here `AuthorizedOrderScope`, `OrderSearchPage`, and `PageRequestSpec` are application-owned types rather than Spring Data APIs. `CouchbaseOrderSearchAdapter` implements the port, invokes `OrderRepository.searchForTenant(...)`, and maps entities/pages into application models.

This adds boilerplate, yet makes switching storage or testing business logic without mocking Spring Data repositories straightforward. For smaller CRUD modules, calling the fragment directly from the Service remains pragmatic.

## 13. Reactive Fragments: More Than Wrapping `Page` in `Mono`

If an application uses WebFlux, use **reactive repositories and reactive templates** matching your version instead of calling a blocking Template and wrapping results in `Mono.just(...)`.

### 13.1. Reactive Interface and Repository

```java
import reactor.core.publisher.Mono;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;

public interface ReactiveOrderSearchFragment {
    Mono<Page<OrderDocument>> searchForTenantReactive(
            String trustedTenantId,
            OrderSearchFilter filter,
            Pageable pageable);
}

public interface ReactiveOrderRepository
        extends ReactiveCouchbaseRepository<OrderDocument, String>,
                ReactiveOrderSearchFragment {
}
```

Place `ReactiveOrderSearchFragment` and `ReactiveOrderRepository` in **two separate Java files**. The implementation must be named `ReactiveOrderSearchFragmentImpl` and inject `ReactiveCouchbaseTemplate`.

### 13.2. Implementation That Never Shares `Query` Across Subscriptions

```java
import java.util.List;
import org.springframework.data.couchbase.core.ReactiveCouchbaseTemplate;
import org.springframework.data.couchbase.core.query.Query;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageImpl;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import reactor.core.publisher.Mono;

public class ReactiveOrderSearchFragmentImpl
        implements ReactiveOrderSearchFragment {

    private final ReactiveCouchbaseTemplate reactiveTemplate;

    public ReactiveOrderSearchFragmentImpl(
            ReactiveCouchbaseTemplate reactiveTemplate) {
        this.reactiveTemplate = reactiveTemplate;
    }

    @Override
    public Mono<Page<OrderDocument>> searchForTenantReactive(
            String tenantId, OrderSearchFilter filter, Pageable pageable) {

        // validate and criteria factory are pure reusable functions.
        return Mono.defer(() -> {
            validate(tenantId, filter, pageable);
            Pageable safe = PageRequest.of(
                    pageable.getPageNumber(),
                    pageable.getPageSize(),
                    Sort.by(Sort.Order.desc("createdAtMillis"),
                            Sort.Order.desc("sortKey")));

            Query pageQuery = newFilterQuery(tenantId, filter).with(safe);
            Query countQuery = newFilterQuery(tenantId, filter);

            Mono<List<OrderDocument>> rows = reactiveTemplate
                    .findByQuery(OrderDocument.class)
                    .matching(pageQuery)
                    .all()
                    .collectList();

            Mono<Long> total = reactiveTemplate
                    .findByQuery(OrderDocument.class)
                    .matching(countQuery)
                    .count();

            return Mono.zip(rows, total)
                    .map(tuple -> (Page<OrderDocument>) new PageImpl<>(
                            tuple.getT1(), safe, tuple.getT2()));
        });
    }

    private static void validate(
            String tenantId, OrderSearchFilter filter, Pageable page) {
        // Apply the exact same validation/authorization policy as the blocking fragment.
        // Full example in section 5; never skip checks when going reactive.
    }

    private static Query newFilterQuery(
            String tenantId, OrderSearchFilter filter) {
        // Apply the exact same business factory (mandatory tenant).
        // You can extract an OrderSearchQueryFactory shared by both fragments.
        return Query.query(QueryCriteria.where("tenantId").is(tenantId));
    }
}
```

**Warning:** The reactive snippet above is a **structural skeleton**, not a full equivalent of the blocking implementation: `validate` and `newFilterQuery` must be filled with the real logic from section 5, including all status/customer/amount/time filters. Never deploy to production with an empty `validate` or tenant-only query. Its purpose is demonstrating **deferred publisher creation + two separate queries**. When sharing a query factory, never share `Query` instances—share only the factory logic creating fresh ones.

`Mono.defer` ensures queries are constructed at subscription time, preventing mutable queries from leaking across subscribers. **However**, the input `OrderSearchFilter` must still be immutably snapshotted (`Set.copyOf`) before creating the publisher; otherwise a caller holding a mutable object could mutate it before subscription, and `Mono.defer` alone would not protect it.

### 13.3. Count and List May Execute Concurrently

`Mono.zip(rows,total)` can subscribe to both queries almost simultaneously; they **do not form a transaction** and do not share a snapshot. If sequential execution is desired, chain `rows.flatMap(...)`, though that still does not guarantee a snapshot.

For reactive pipelines:

- Never call `.block()` on request threads.
- Never call blocking `CouchbaseTemplate` inside `Mono.defer` thinking it becomes non-blocking.
- Map entities to response DTOs with pure transformations.
- Use `StepVerifier` to test emissions, errors, and completion, plus real Couchbase integration tests as needed.
- Verify your Spring Data version supports the reactive fragment setup rather than assuming newer methods exist in older releases.

## 14. Component Testing: Did the Fragment Actually Compose Into the Repository?

In Spring Data, code that compiles **does not prove** the proxy picked up your fragment. One of the most frustrating errors is declaring a custom method on the repository interface only for Spring Data to miss the implementation, attempt to parse the method name as a derived query, and fail context startup.

### 14.1. Pre-Test Checklist

```text
src/main/java/com/example/shop/orders/persistence/
    OrderDocument.java
    OrderSearchFragment.java
    OrderSearchFragmentImpl.java
    OrderRepository.java
```

Verify:

1. `OrderSearchFragmentImpl` declares `implements OrderSearchFragment`.
2. Method signature, filter types, and return type match the interface identically.
3. `OrderRepository` explicitly `extends OrderSearchFragment`.
4. The implementation lives within packages scanned by Spring Data or is wired according to convention.
5. The suffix is `Impl` (or your configured postfix), not mistakenly named after the repository.
6. A suitable `CouchbaseTemplate` bean exists for the domain, or qualifiers disambiguate multiple templates.
7. `OrderDocument` is included in entity scanning, with valid `@Scope`/`@Collection` for your version.
8. `OrderSearchFragmentImpl` does not inject the `OrderRepository` proxy itself, avoiding circular dependencies.

A test that boots the Spring context and invokes the fragment method catches naming and wiring bugs. Do not run `new OrderSearchFragmentImpl(mockTemplate)` alone and conclude repository composition works—that bypasses proxy discovery completely.

### 14.2. Testing Proxy Dispatch Without Requiring a Succeeding Query

In an integration test, pass an **invalid filter**, because our fragment validates **before** touching the Template:

```java
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.domain.PageRequest;

@SpringBootTest
class OrderRepositoryCompositionTest {

    @Autowired
    OrderRepository repository;

    @Test
    void customFragmentIsDispatchedByRepositoryProxy() {
        var invalidFilter = new OrderSearchFilter(
                null, java.util.Set.of(), null, null, null);

        assertThatThrownBy(() ->
                repository.searchForTenant(
                        "store-IT", invalidFilter, PageRequest.of(0, 20)))
                .isInstanceOf(IllegalArgumentException.class)
                .hasMessageContaining("statuses");
    }
}
```

This test requires a Spring context with properly configured repository/template beans; it primarily proves the proxy dispatches to **the custom fragment's validation** rather than looking up a derived query method. It does not yet verify SQL++ or Couchbase indexes; subsequent tests cover the database layer.

If Spring context initialization fails with `No property 'searchForTenant' found for type 'OrderDocument'` or `QueryCreationException`, check **implementation naming and package scanning** before touching entity field names.

## 15. Validation Unit Tests: Never Issue Queries on Invalid Input

Invalid requests must be rejected **before** causing I/O or running overly broad queries. Because `validate` runs first in `searchForTenant`, mock the Template to prove zero interactions:

```java
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;
import java.math.BigDecimal;
import java.util.Set;
import org.junit.jupiter.api.Test;
import org.springframework.data.couchbase.core.CouchbaseTemplate;
import org.springframework.data.domain.PageRequest;

@Test
void emptyStatusesFailsBeforeTemplateIsCalled() {
    CouchbaseTemplate template = mock(CouchbaseTemplate.class);
    OrderSearchFragmentImpl fragment =
            new OrderSearchFragmentImpl(template);

    OrderSearchFilter invalid = new OrderSearchFilter(
            null, Set.of(), null, null, null);

    assertThatThrownBy(() ->
            fragment.searchForTenant(
                    "store-IT", invalid, PageRequest.of(0, 20)))
            .isInstanceOf(IllegalArgumentException.class)
            .hasMessageContaining("statuses");

    verifyNoInteractions(template);
}

@Test
void absentTenantFailsBeforeTemplateIsCalled() {
    CouchbaseTemplate template = mock(CouchbaseTemplate.class);
    OrderSearchFragmentImpl fragment =
            new OrderSearchFragmentImpl(template);

    OrderSearchFilter noFilters = new OrderSearchFilter(
            null, null, null, null, null);

    assertThatThrownBy(() ->
            fragment.searchForTenant(
                    "  ", noFilters, PageRequest.of(0, 20)))
            .isInstanceOf(IllegalArgumentException.class);

    verifyNoInteractions(template);
}
```

These are **two illustrative test methods** inside a JUnit class, not a standalone compilable Java file with top-level methods. In a project, place them inside `OrderSearchFragmentImplTest` with the corresponding application imports.

### 15.1. Validation Test Matrix

| Input | Expectation | Risk if omitted |
| --- | --- | --- |
| Null/blank tenant | Fails before I/O | Exposes other tenants' orders |
| Null filter | Fails before I/O | Uncontrolled `NullPointerException` |
| `statuses=null` | Does not filter by status | Confusing null with `status IS NULL` |
| `statuses=[]` | Fails | Accidentally returns every status |
| Status outside allowlist | Fails | Queries out-of-domain statuses |
| `customerId=""` or blank | Fails | Meaningless or overly broad query |
| `minTotal=null` | Does not filter by total | Adds unnecessary predicate |
| `minTotal=0` | Accepted, adds `>= 0` | Drops valid zero boundary |
| `minTotal<0` | Fails | Invalid domain filter |
| `fromInclusive >= beforeExclusive` when both set | Fails | Empty/inverted date range |
| `page<0`, `size=0` | Fails | Invalid pagination query |
| `size>100`, `offset>10000` | Fails | Excessive payload or deep offset scan |
| Caller requests unknown sort field | Replaced with server-allowed sort | Uncontrolled SQL++ sorting |

**Regarding authorization:** a syntactically valid `trustedTenantId` does not prove the caller has permission for that tenant. Separate service tests must verify `OrderAccessPolicy` is invoked and blocks unauthorized callers before the fragment runs. If per-customer access rules exist, test those restrictions as mandatory query filters or dedicated methods—never filter manually after pagination.

## 16. Integration Tests: Real SQL++, Real Converters, and Multi-Tenant Data

Fragment testing **must include at least one fixture suite on real Couchbase** or an equivalent integration environment, because unit tests cannot verify:

- `@Field("customer_id")` is honored in generated SQL++.
- Type discriminators/mappings match raw JSON documents.
- SQL++ queries have valid secondary indexes.
- `Pageable` generates `ORDER BY`, `LIMIT`, and `OFFSET` accurately.
- The `count` query applies the exact same tenant and filters.
- Scan consistency makes newly seeded fixtures visible.

### 16.1. Purposeful Dataset

Assume every document has a unique `sort_key`:

| ID | Tenant | Status | Customer | Total | Time (ms) | Purpose |
| --- | --- | --- | --- | ---: | ---: | --- |
| A | store-IT | PAID | C-42 | 100 | 1000 | Small baseline case |
| B | store-IT | PAID | C-42 | 250 | 2000 | Same-status case |
| C | store-IT | SHIPPED | C-99 | 300 | 2000 | Different status, same timestamp |
| D | **other-IT** | PAID | C-42 | 300 | 3000 | Detects tenant leakage |
| E | store-IT | PAID | C-42 | **0** | 2000 | Zero boundary, secondary sort |
| F | store-IT | PAID | **MISSING** | 500 | 4000 | Missing field in legacy data |

Set `sort_key` to unique strings `A`, `B`, `C`, `D`, `E`, `F` respectively. In real systems, document keys or stable unique IDs work well; tests must control deterministic data to predict exact ordering.

### 16.2. Expectations Table

| Filter (tenant always store-IT) | Expected IDs | Notes |
| --- | --- | --- |
| No other filters | A, B, C, E, F | D has wrong tenant |
| `statuses={PAID}` | A, B, E, F | C has wrong status |
| `customerId=C-42` | A, B, E | F lacks customer |
| `statuses={PAID}`, `customerId=C-42`, `minTotal=0` | A, B, E | Zero minimum is valid |
| `statuses={PAID}`, `minTotal=200` | B, F | E/A below 200 |
| `fromInclusive=2000`, `beforeExclusive=3000` | B, C, E | 3000 boundary excluded |
| `statuses={PAID}`, page=0,size=2 | F, E | Descending timestamp; sortKey E > B |
| `statuses={PAID}`, page=1,size=2 | B, A | Total remains 4 |

For `Page`, assert **ID order**, `getTotalElements()`, `getNumber()`, `getSize()`, and `hasNext()`. Asserting only `getTotalElements()==4` lets a query return the wrong two documents while still matching the count.

### 16.3. Illustrative Integration Test

```java
import static org.assertj.core.api.Assertions.assertThat;
import java.util.Set;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.domain.PageRequest;

@SpringBootTest
class OrderSearchFragmentIntegrationTest {

    @Autowired
    OrderRepository repository;

    @Test
    void paginatesPaidOrdersWithinTenant() {
        // Seed A-F here or in @BeforeEach:
        // 1) insert matching JSON documents and _class/type metadata if needed;
        // 2) ensure indexes are ONLINE;
        // 3) control query consistency;
        // 4) isolate test IDs/tenants from other tests.

        OrderSearchFilter filter = new OrderSearchFilter(
                null, Set.of("PAID"), null, null, null);

        var first = repository.searchForTenant(
                "store-IT", filter, PageRequest.of(0, 2));
        var second = repository.searchForTenant(
                "store-IT", filter, PageRequest.of(1, 2));

        assertThat(first.getContent())
                .extracting(OrderDocument::getId)
                .containsExactly("F", "E");
        assertThat(second.getContent())
                .extracting(OrderDocument::getId)
                .containsExactly("B", "A");
        assertThat(first.getTotalElements()).isEqualTo(4L);
        assertThat(second.getTotalElements()).isEqualTo(4L);
        assertThat(first.hasNext()).isTrue();
        assertThat(second.hasNext()).isFalse();
    }
}
```

This is a **test skeleton**: fixture seeding, index creation, and domain imports are omitted rather than presented as a runnable project. Before running for real, prefix document IDs with a test tenant/UUID and assert against those actual generated IDs instead of hardcoding `"A"`–`"F"`. For `@Version`/converter behavior, either seed via repository and inspect raw JSON or seed via SDK with matching type metadata.

**Consistency caveat:** default templates may run with `NOT_BOUNDED` scan consistency; newly seeded KV mutations might not yet be indexed. Use `REQUEST_PLUS` in integration queries or poll for index convergence with a timeout before asserting—never use arbitrary `Thread.sleep` calls or mistake flaky timing for a predicate bug.

### 16.4. Verifying Count and Results Across Two Test Groups

`Page` tests must confirm:

1. Content query and count query share the **same tenant** and identical filters.
2. Count does **not** inherit `OFFSET/LIMIT` from the page query.
3. Absent filters do not accidentally emit `field = null` predicates.
4. `statuses=[]` is rejected rather than returning all orders.
5. With `minTotal=0`, orders totaling 0 still appear.
6. When all documents belong to another tenant, the page is empty and total is 0.
7. Ordering among orders sharing a timestamp is deterministically resolved by `sortKey`.

Never declare "search works" just because the Spring context boots: proxy wiring, SQL++ semantics, and data consistency are three separate test concerns.

### 16.5. Cleaning Up Test Data

Never wipe an entire shared collection with ``DELETE FROM `shop`.`sales`.`orders` `` in a shared integration suite. Generate isolated test keys/tenants, track seeded IDs, and delete only those IDs in `finally`/`@AfterEach`. With Testcontainers, wait for cluster and index readiness health checks, run against a compatible server version, and account for startup cost.

When running tests in parallel, give every case a distinct tenant prefix/ID; never share `store-IT` across concurrent tests in the same environment. Short names A–F in the table are for readability, not a production naming convention.

## 17. When Fragment Requirements Exceed the DSL

`QueryCriteria` works well for optional scalar filters, yet complex SQL++ should not be crammed into `where("...")`.

### 17.1. `ANY ... SATISFIES` Over Array Elements

Suppose an order contains an array:

```json
{
  "line_items": [
    { "sku": "SKU-42", "quantity": 1 },
    { "sku": "SKU-99", "quantity": 5 }
  ]
}
```

To match a single item having both `sku=SKU-42` and `quantity>=2`, the correct SQL++ is:

```sql
WHERE o.tenant_id = $tenantId
  AND ANY li IN o.line_items
      SATISFIES li.sku = $sku
             AND li.quantity >= $minQuantity
      END
```

Two separate `ANY` clauses could match across **two different items**. When the current DSL does not cleanly express the same semantics, use repository `@Query` or SDK SQL++ inside **a custom adapter/fragment**. Still bind values via named parameters and allowlist every identifier and sort field.

### 17.2. Aggregations, JOINs, and UNNEST

When building revenue-by-status reports or `UNNEST` line-item queries, define an explicit DTO/projection return type rather than forcing every result into `OrderDocument`. A fragment can return:

```java
public record SalesByStatus(
        String status, java.math.BigDecimal totalSales
) {}
```

With SDK SQL++, map `JsonObject`/query rows into this type directly; with Spring Data `@Query`, use the projection support of your pinned version. Never leak raw SDK results or SQL++ strings up to the Controller.

### 17.3. Drawing the Line Between Query-Building and Business Logic

A fragment should accept **already-validated, semantically clear predicates** and translate them to SQL++. It **does not**:

- Decide whether `PAID → SHIPPED` is allowed.
- Override `tenantId` from the request to an "admin tenant."
- Call a payment gateway while listing orders.
- Issue `CREATE INDEX` statements per HTTP request.
- Modify document TTL simply because a search filtered by date.
- Publish domain events after counting results.

Those responsibilities belong in Services/domain, infrastructure setup, or integration workflows.

## 18. Troubleshooting: Distinguishing Composition, Query, and Operational Errors

| Symptom | Common cause | How to investigate |
| --- | --- | --- |
| Startup fails with `No property searchForTenant found` | Fragment implementation undiscovered; Spring parses method name as derived query | Check `OrderSearchFragmentImpl`, `extends`, package scan, configured postfix |
| Two fragment implementations share the same name | Bean name / scanning ambiguity | Inspect bean names, packages, `@Component`/manual wiring |
| `UnsatisfiedDependencyException` on repository/fragment | Constructor cycle into proxy, or missing Template bean | Remove `OrderRepository` dependency from Impl; inject proper Template |
| Repository works but returns data from wrong cluster | Wrong `CouchbaseTemplate` injected | Check `CouchbaseClientFactory`, qualifiers, bucket/scope/collection |
| `@Field("customer_id")` fails to filter properly | Wrong field name in SQL++ or converter mismatch | Inspect raw JSON, compare generated SQL++, run integration test |
| Raw SDK SQL++ sees docs, Template returns none | Differing `_class` discriminator or wrong collection mapping | Compare Spring Data vs. raw SDK fixtures; verify type alias |
| `No index available` or Query Service index error | Missing valid secondary index | Run `EXPLAIN`, create index matching JSON names and query shape |
| Query misses newly written document | Index lag or loose scan consistency | Verify index is online; use `REQUEST_PLUS` selectively |
| Count = 10 while page has 2 items and isn't last page | Mismatched page/count filters or concurrent mutations | Compare page/count SQL++, timestamps, tenant, and offset |
| Two users see each other's orders | Optional/untrusted tenant or ungrouped `OR` | Enforce tenant from principal; add multi-tenant negative fixtures |
| Duplicate records across pages on tied timestamps | Missing unique secondary sort key | Add immutable `sortKey` and align index sort order |
| Latency degrades on higher page numbers | Deep `OFFSET` or non-index sort | Cap offsets; consider keyset/cursor pagination |
| `Query` carries criteria from previous request | Shared mutable `Query` in singleton bean | Construct fresh queries per call / per subscription |
| Reactive publisher never runs or blocks event loop | Blocking template used or unsubscribed publisher | Use `ReactiveCouchbaseTemplate`, `StepVerifier`, zero `.block()` |
| Renaming `@Field` causes old queries to return empty | Historical docs and indexes unmigrated | Apply expand/migrate/contract; test V1/V2 |

### 18.1. Step-by-Step Diagnostic Order

When a fragment query returns wrong results, check in order:

1. **Composition:** Is the proxy reaching your implementation? Pass an invalid filter to verify fragment validation runs.
2. **Input contract:** Does tenant come from a trusted principal? Are `null`, empty sets, and date ranges normalized?
3. **Mapping:** Do entity type, collection, `@Field`, and type discriminators match actual JSON?
4. **Query:** Does the final SQL++ have right predicates, AND/OR parentheses, bound params, ORDER BY, LIMIT/OFFSET?
5. **Index:** Does `EXPLAIN` show the expected index and plan?
6. **Consistency:** Was data written or indexes updated just prior? Is `REQUEST_PLUS`/mutation token needed?
7. **Environment:** Are concurrent tests deleting, expiring via TTL, or overwriting test fixtures?
8. **Output:** Is the DTO mapper accidentally dropping records or misconverting fields?

Never rename a fragment when context already boots fine just because a query returned empty; and never slap on a primary index just to mask a mapping bug.

## 19. Pre-Merge Architecture and Quality Checklist

### 19.1. Interface Design and Repository Composition

1. Does the fragment have a focused role like `OrderSearchFragment`, rather than becoming a "second repository" duplicating CRUD?
2. Does `OrderRepository` extend the fragment interface, and is the implementation named with the `Impl` postfix?
3. Are package/bean scans accurate, avoiding legacy `OrderRepositoryImpl` unless needed for compatibility?
4. Are dependency cycles (fragment → repository → fragment) eliminated?
5. Are `save`/`delete` or aspect methods left un-overridden unless strictly intentional?
6. When composing multiple fragments, are signatures collision-free and composition precedence understood?

### 19.2. Filter Contracts and Security

1. Is tenant **mandatory** and sourced from authenticated identity, never omitted when filters are null?
2. Are per-customer/order permissions applied **before** pagination and counting?
3. Are `statuses=[]`, blank strings, negative numbers, `minTotal=0`, and interval boundaries specified and tested?
4. Do all inputs use parameter binding or Criteria, never interpolating un-allowlisted SQL++ identifiers from clients?
5. Do API DTOs/responses exclude `OrderDocument`, CAS, `_class`, and internal fields?

### 19.3. Queries and Storage

1. Does every request construct fresh `Query`/`QueryCriteria` instances without caching mutable objects?
2. Do list and count queries share **identical filters** without sharing a `Pageable`-mutated instance?
3. Is secondary sorting unique and immutable, with page size and offset capped?
4. Are `@Field`, `@Scope`, `@Collection`, and type discriminators verified against raw fixtures?
5. Do indexes match JSON field names and query shapes, checked via `EXPLAIN` and latency measurements?
6. Does scan consistency match read-after-write needs, with non-snapshot count/page drift explicitly accepted?
7. Are TTL, CAS, and transactions owned by use cases/write owners rather than silently mutated by search fragments?
8. If reactive, is the template non-blocking and are queries built fresh per subscription?

### 19.4. Operations and Testing

1. Does a Spring context startup test confirm custom methods dispatch through the proxy?
2. Do unit tests prove invalid inputs fail before any I/O?
3. Do integration tests cover **at least two tenants**, JSON field aliases, null/blank filters, counts, and pagination?
4. Is there a test creating a document and searching it under controlled scan consistency?
5. Are metrics/tracing active for SQL++ and slow queries without flooding logs with sensitive parameters?
6. Can engineers inspect final Template SQL++ against `EXPLAIN` during tuning?
7. Are index/migration plans prepared when schemas change, beyond just editing Java properties?

## 20. Practice Exercises

### Exercise 1 — Creating a Convention-Compliant Fragment

`OrderRepository extends CouchbaseRepository<OrderDocument,String>` needs a `searchForTenant(...)` method. Write **three** declarations/definitions: the fragment interface, the implementation class, and the repository composition. Explain why naming the class `OrderRepositoryImpl` is disfavored for new fragments.

**Suggested answer:** `OrderSearchFragment` declares the method, `OrderSearchFragmentImpl implements OrderSearchFragment` injects `CouchbaseTemplate`, and `OrderRepository extends CouchbaseRepository<...>, OrderSearchFragment`. The `Impl` suffix pairs with the fragment interface under the modern convention.

### Exercise 2 — Adding a Bounded Filter

Extend `OrderSearchFilter` with `maxTotal`. Requirements:

- `null` means no filter.
- `maxTotal` must be non-negative.
- If both `minTotal` and `maxTotal` are set, explicitly pick `[min,max]` or `[min,max)` and validate the bounds.

Write code adding `QueryCriteria.where("total").lte(maxTotal)` for a closed interval. Add tests for `minTotal=0`, `maxTotal=0`, min>max, and documents whose total equals the exact boundary.

### Exercise 3 — Fixing a Tenant Leak with OR

Someone writes:

```sql
WHERE tenant_id = $tenantId AND status = "PAID"
   OR status = "SHIPPED"
```

**Answer:** parenthesize `AND (status = "PAID" OR status = "SHIPPED")` after the tenant predicate; test with another tenant's `SHIPPED` fixture. With `QueryCriteria`, verify exact DSL grouping behavior in your library version.

### Exercise 4 — Why Is Count Wrong?

A fragment builds one `Query`, applies `PageRequest.of(5,20)`, and uses it for both `.all()` and `.count()`. Refactor it to call `newFilterQuery` twice, explaining why list and count must not share a mutated query and why counts can still drift under concurrent writes.

### Exercise 5 — Switching from Page to Slice

The UI only has a "Load more" button. Write a `searchSlice` fragment fetching `size+1` rows to compute `hasNext` without counting. Specify checks preventing `size+1` from exceeding system caps, and test a final page with fewer than `size` items as well as a full page with one more row remaining.

### Exercise 6 — Diagnosing Startup Failures

After adding `searchForTenant`, the app fails with:

```text
No property 'searchForTenant' found for type 'OrderDocument'
```

List the diagnostic order: interface `extends`, `OrderSearchFragmentImpl` name, `Impl` postfix, package scan, bean construction, and method signature. Why will increasing the Query Service timeout not fix this?

### Exercise 7 — Indexing by Query Shape

The application runs two common queries:

```sql
WHERE tenant_id = $tenantId AND status = $status
ORDER BY created_at_ms DESC, sort_key DESC
```

```sql
WHERE tenant_id = $tenantId
ORDER BY created_at_ms DESC, sort_key DESC
```

Propose two candidate indexes, run `EXPLAIN` on representative data, and explain why `(tenant_id,status,created_at_ms)` does not necessarily eliminate the need for `(tenant_id,created_at_ms)`.

### Exercise 8 — Testing Two Tenants and `@Field`

Design fixtures with two tenants, two statuses, identical timestamps, and one document missing `customer_id`. Compare fragment results against raw SQL++ for the same filters. What must you watch out for regarding `_class` added by Spring Data converters when creating SDK fixtures?

### Exercise 9 — Reactive Fragment

Rewrite `ReactiveOrderSearchFragmentImpl` with `ReactiveCouchbaseTemplate` and a **complete** `OrderSearchQueryFactory` instead of tenant-only placeholders. Use `Mono.defer` and `StepVerifier`, testing that invalid filters trigger zero I/O and two subscriptions never share a mutable `Query`.

### Exercise 10 — When Not to Use a Fragment?

You must implement a reporting query using `UNNEST`, `GROUP BY`, JOINs, and JSON projections. Compare:

1. Adding a method to a fragment using SDK SQL++ with named parameters.
2. Using repository `@Query` with a suitable projection.
3. Creating a dedicated read-model adapter returning `SalesByStatus`.

**Hint:** decide based on SQL++ stability, reusability, DTO output needs, testability, and application boundaries. Never force every result into `OrderDocument`.

## 21. Conclusion

**Repository fragments** are the official way to extend a Spring Data Couchbase repository while retaining base CRUD, derived queries, and built-in aspects. The fragment interface describes the query capability; `<FragmentName>Impl` injects `CouchbaseTemplate` and builds dynamic filters with `Query`/`QueryCriteria`. The repository extends the fragment, Spring Data composes them via proxy, and the Service remains responsible for authorization, business logic, and API contracts.

In production, a fragment's value goes beyond "avoiding long method names": it **encapsulates SQL++/mapping inside the data layer**, shares filter predicates between page and count queries, prevents shared mutable query state, and provides a clear place to inspect `EXPLAIN`, evolve indexes, tune scan consistency, and run real Couchbase tests. Build fresh queries per call, enforce tenant filters before pagination, bound page/size, keep sorting deterministic, and never mix business state transitions into search methods.

## 22. Official Reference Documentation

- [Spring Data Couchbase — Custom Repository Implementations](https://docs.spring.io/spring-data/couchbase/reference/repositories/custom-implementations.html): fragment interfaces, `Impl` naming, composition, scanning, precedence, manual wiring, and `spring.factories`.
- [Spring Data Couchbase — Template & Direct Operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html): `CouchbaseTemplate` and fluent access.
- [Spring Data Couchbase — `Query` Java API](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/query/Query.html): `with(Pageable)`, `addCriteria`, `limit`, `scanConsistency`.
- [Spring Data Couchbase — `QueryCriteria` Java API](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/query/QueryCriteria.html): `where`, `is`, `in`, `gte`, `lt`.
- [Spring Data Couchbase — FindByQuery `all`/`count`](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/ExecutableFindByQueryOperation.TerminatingFindByQuery.html): Template terminal operations.
- [Spring Data Couchbase — Modeling Entities](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): `@Document`, `@Field`, `@Id`, `@Version`, and converters.
- [Spring Data Couchbase — Collection Support](https://docs.spring.io/spring-data/couchbase/reference/couchbase/collections.html): bucket/scope/collection mapping.
- [Spring Data Couchbase — Repository Query Methods](https://docs.spring.io/spring-data/couchbase/reference/repositories/query-methods-details.html): choosing derived/`@Query`, `Page`, `Slice`, and sorting.
- [Couchbase Java SDK — SQL++ Queries](https://docs.couchbase.com/java-sdk/current/howtos/sqlpp-queries-with-sdk.html): parameter binding and scan consistency when using the SDK.
- [Couchbase Server — Indexing Overview](https://docs.couchbase.com/server/current/indexes/indexing-overview.html): secondary indexes, query planner, and `EXPLAIN`.
