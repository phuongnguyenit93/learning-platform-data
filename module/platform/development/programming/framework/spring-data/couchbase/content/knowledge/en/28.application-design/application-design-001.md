# Separating Controller, Service, Repository, and DTO Mapper Layers

## 1. Why Separate Layers When an Application Uses Couchbase?

Consider a sales API with three operations:

- `POST /api/orders`: a customer places an order by SKU and quantity.
- `GET /api/orders/{id}`: retrieves details of a created order.
- `GET /api/orders?status=PAID&page=0&size=20`: searches orders by status within the currently signed-in store.

A quick way to write this is to let `@RestController` receive JSON, build SQL++ manually, access `Cluster` directly, calculate prices, save the document, and return `OrderDocument` directly. This approach may work at first, but it introduces many problems: the endpoint knows bucket/scope/collection details; business rules are duplicated across APIs; changing a JSON field changes the HTTP contract; isolated testing becomes difficult; and internal data such as tenant, CAS/version, or cost price may be accidentally exposed externally.

The **Application Design** chapter of **SPRING_DATA_COUCHBASE** aims for a structure that is easy to develop, test, and operate. Spring Data Couchbase provides document mapping, repositories, `CouchbaseTemplate`, and SQL++ querying capabilities; the system still has to define boundaries between HTTP, business logic, data access, DTO mapping, and Couchbase characteristics such as bucket/scope/collection, secondary indexes, TTL, CAS, transactions, and reactive API choices.

**Core rule:**

> **The Controller handles the HTTP protocol; the Service makes business decisions; the Repository is responsible for reading/writing data; the Mapper converts data shapes across boundaries.**

By the end of this lesson, you will be able to:

1. Explain the responsibilities of each layer and a sensible dependency direction.
2. Design request/response DTOs not tied directly to stored documents.
3. Organize a service that protects the tenant, calculates prices, and orchestrates order creation/lookup/updates.
4. Use Spring Data repositories for CRUD, `CouchbaseTemplate` for dynamic filters, and the SDK when specialized capabilities are needed.
5. Place CAS, TTL, consistency, and transactions in the appropriate layer.
6. Test the Controller, Service, Mapper, and Couchbase integration separately.

> **Version scope:** Examples use Java 17+, Spring Boot 3+/4+, and a Spring Data Couchbase line compatible with the project's Spring Boot version; validation imports use `jakarta.validation`. Code snippets are intentional architectural fragments, not a complete runnable project. Verify bucket configuration, annotations, and APIs against your actual Spring Data version.

## 2. Responsibility Diagram and Dependency Direction

```mermaid
flowchart TB
    HTTP["HTTP client"]
    CTRL["OrderController: HTTP, @Valid, status code"]
    MAPPER["OrderDtoMapper: DTO ↔ command/response"]
    SERVICE["OrderService: business logic, tenant, authorization, status"]
    REPO["OrderRepository: read/write documents"]
    DB["Couchbase: bucket / scope / collection"]
    HTTP --> CTRL
    CTRL --> MAPPER
    CTRL --> SERVICE
    SERVICE --> REPO
    REPO --> DB
    SERVICE -. "Business result" .-> CTRL
    MAPPER -. "Response DTO" .-> CTRL
```

| Layer | Should know | Should not handle |
| --- | --- | --- |
| **Controller** | URL, HTTP method, status code, `@RequestBody`, `@RequestParam`, `@Valid`, authentication context | SQL++, price calculation, index selection, calling KV/SDK directly |
| **Service** | Use cases, business rules, tenant-based authorization, state transitions, data orchestration, consistency level decisions | HTTP/JSON syntax, `ResponseEntity`, unnecessary SQL++ query details |
| **Repository** | Entity/Document, key-based queries, predicates, `Pageable`, `CouchbaseTemplate`, required query options | Deciding who can place an order, valid status transitions, or selling price calculation |
| **DTO Mapper** | DTO structure, date/currency/status type conversions, property names used at the boundary | Querying Couchbase, verifying permissions, network calls, pricing rules |
| **Document model** | Storage schema, `@Id`, `@Field`, `@Version`, scope/collection | HTTP rules, client-facing validation messages |

Not every application must have exactly four classes. A simple read screen might have a thin service; a complex system might add a domain model and persistence adapter following hexagonal architecture. What matters is that **parts that change for different reasons are kept separate**:

- Changing REST paths → primarily update Controller/DTO.
- Changing price calculation → update Service/domain logic, without touching Repository.
- Renaming JSON field `tenant_id` or switching collections → update mapping/query/index in the data layer, without changing the HTTP contract.
- Changing time representation from epoch milliseconds to ISO-8601 → update Mapper/DTO, without changing order lookup rules.

### 2.1. Flow of an Order Creation Request

```mermaid
sequenceDiagram
    participant Client
    participant Controller
    participant Mapper
    participant Service
    participant Price as PriceCatalog
    participant Repository
    participant Couchbase
    Client->>Controller: POST /api/orders + JSON
    Controller->>Controller: @Valid + extract authenticated tenant
    Controller->>Mapper: toCommand(request)
    Mapper-->>Controller: CreateOrderCommand
    Controller->>Service: create(tenant, command)
    Service->>Price: currentUnitPrice(sku)
    Price-->>Service: BigDecimal
    Service->>Service: compute total, status NEW, generate ID
    Service->>Repository: save(document)
    Repository->>Couchbase: KV insert/upsert per policy
    Couchbase-->>Repository: document/version
    Repository-->>Service: saved document
    Service-->>Controller: result
    Controller->>Mapper: toResponse(document)
    Mapper-->>Controller: OrderResponse
    Controller-->>Client: 201 Created + JSON
```

Key point: **price is not a field the client writes directly into the document**, and `tenantId` comes from the authenticated context. The Mapper must not guess prices or tenants.

## 3. Reference Package Structure

```text
com.example.shop.orders/
├── api/
│   ├── OrderController.java
│   ├── OrderDtoMapper.java
│   ├── OrderApiExceptionHandler.java
│   └── dto/
│       ├── CreateOrderRequest.java
│       ├── ChangeOrderStatusRequest.java
│       ├── OrderResponse.java
│       └── OrderPageResponse.java
├── application/
│   ├── OrderService.java
│   ├── CreateOrderCommand.java
│   ├── PriceCatalog.java
│   └── OrderNotFoundException.java
├── persistence/
│   ├── OrderDocument.java
│   ├── OrderRepository.java
│   └── OrderSearchAdapter.java
└── security/
    └── CurrentTenant.java
```

This is a **feature-first** organization, with layers inside the `orders` feature. As a product grows, this usually makes code easier to locate than putting all controllers from every domain into a shared `controller` package and all repositories into a shared `repository` package.

In multi-module Gradle/Maven applications, the domain/application layer can define `OrderStore` as a **port** and have persistence implement it. This lesson chooses a pragmatic Spring Data design where Service knows `OrderDocument`; the final sections show when to separate a domain model further.

## 4. DTOs Are the HTTP Contract, Not the Couchbase Document

### 4.1. Request DTOs Contain Only What the Client Is Allowed to Propose

```java
package com.example.shop.orders.api.dto;

import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import com.example.shop.orders.application.OrderStatus;

public record CreateOrderRequest(
        @NotBlank String customerId,
        @NotBlank String sku,
        @Min(1) int quantity
) {}

public record ChangeOrderStatusRequest(
        @NotNull OrderStatus status,
        @NotNull Long expectedVersion
) {}
```

Each `public record` is a separate Java type and should live in **its own file** in a real project; they are placed in one code block here to compare inputs for the two endpoints. `@Valid` on the Controller triggers Bean Validation when the project includes the corresponding validation dependency.

The DTO intentionally **omits** `id`, `tenantId`, `unitPrice`, `total`, `createdAtMillis`, and `version` in the create-order request:

- `id` is generated server-side according to the key policy.
- `tenantId` is taken from the security context, never trusting an arbitrary `X-Tenant-Id`.
- `unitPrice` comes from a trusted catalog/pricing source and `total` is calculated in the Service.
- `createdAtMillis` comes from a server `Clock` so it remains testable.
- `expectedVersion` appears only in update requests for stale-update detection; it does **not** replace authorization to modify the order.

`OrderStatus` is declared in the application/domain layer (see section 8) and reused by DTOs to keep the example concise. If the API needs status names different from the domain, define a separate DTO enum and map explicitly; **Service should not import API-layer DTOs**.

`@Min(1)` on `int quantity` rejects `0` even when the field is missing and deserialized to its default value. If you need to distinguish "missing field" from "sent 0", use `Integer` with `@NotNull` and `@Min(1)`. A status enum in the request must also be checked for transition permissions and state rules in the **Service**, rather than being accepted merely because Jackson parsed it.

### 4.2. Response DTOs Return What the Client Needs

```java
package com.example.shop.orders.api.dto;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import com.example.shop.orders.application.OrderStatus;

public record OrderResponse(
        String id,
        String orderNumber,
        String customerId,
        OrderStatus status,
        int quantity,
        BigDecimal total,
        Instant createdAt,
        long version
) {}

public record OrderPageResponse(
        List<OrderResponse> items,
        int page,
        int size,
        long totalElements,
        boolean hasNext
) {}
```

The response uses `Instant` instead of epoch numbers in JSON and omits `tenantId` (if the UI does not need it). Even though `version` can be returned to support optimistic concurrency, the client **does not gain update permission** merely by knowing that version. If using ETag/`If-Match`, conversion and validation must be implemented consistently with CAS/version across all endpoints.

| Type | Responsibility | Should not contain |
| --- | --- | --- |
| `CreateOrderRequest` | Validate client input shape | Server-managed fields, Couchbase annotations |
| `ChangeOrderStatusRequest` | Desired status and version control token | State transition logic |
| `OrderResponse` | Outbound JSON contract | `@Document`, `@Id`, `@Version`, internal fields |
| `OrderPageResponse` | Stable pagination metadata | Raw `Page<OrderDocument>` object |

Because DTOs are a public API, adding or removing fields requires checking client compatibility. Changing the Couchbase schema can happen independently as long as the Mapper adapts properly.

## 5. The Document Model Reflects the Stored Structure

```java
package com.example.shop.orders.persistence;

import java.math.BigDecimal;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("sales")
@Collection("orders")
public class OrderDocument {
    @Id
    private String id;

    @Field("tenant_id")
    private String tenantId;

    @Field("order_number")
    private String orderNumber;

    @Field("customer_id")
    private String customerId;

    private String sku;
    private int quantity;
    private BigDecimal unitPrice;
    private BigDecimal total;
    private String status;

    @Field("created_at_ms")
    private long createdAtMillis;

    @Version
    private long version;

    public OrderDocument() {
        // No-arg constructor for mapping.
    }

    // Add constructor for order creation, getters, and setters as appropriate.
    // @Version represents CAS; do not use it as an arbitrary JSON value field.
}
```

Explanation:

- `@Document` marks the entity managed by Spring Data Couchbase.
- `@Scope("sales")` and `@Collection("orders")` select the scope/collection according to the mapping capabilities of the version in use; the **bucket** usually comes from the application's Couchbase configuration. Always verify the actual keyspace when running integration tests.
- `@Field("tenant_id")` and `@Field("created_at_ms")` specify the stored JSON field names. Derived repositories use the **Java properties** `tenantId` and `createdAtMillis`; hand-written SQL++ queries must use the **JSON field names**.
- `@Id` is the document key, typically accessed via `META(o).id` in SQL++. Do not assume the JSON document also contains an `id` field.
- `@Version` is used by Spring Data Couchbase for CAS-based optimistic locking. After a write, the version may change; **never recompute** this field from a business DTO.

Example stored JSON body:

```json
{
  "tenant_id": "store-01",
  "order_number": "SO-71FE09",
  "customer_id": "customer-42",
  "sku": "SKU-42",
  "quantity": 2,
  "unitPrice": 125000,
  "total": 250000,
  "status": "NEW",
  "created_at_ms": 1792992000000
}
```

This is an illustrative data shape, excluding the `_class` type discriminator or metadata added by converters depending on configuration. **CAS itself is document metadata** and should not be treated as a client-supplied JSON property.

### 5.1. Naming Document Keys and Preventing Cross-Tenant Exposure

A possible convention is `order::<tenant-id>::<random-id>`, for example:

```text
order::store-01::f719bc69-9c3c-4bfe-97d5-13d19a6f568a
```

Including the tenant in the key helps organize data, but it is **not sufficient for authorization**. Knowing a key does not mean a user is allowed to view the document; the Service must still verify the tenant from the authenticated context. Avoid predictable sequential numbers as keys if doing so increases enumeration risk.

### 5.2. Should the Domain Model Be Separated from the Document?

In small CRUD services, `OrderDocument` can serve as the internal business model and the Service can use the repository directly. For complex domains, you can define:

```text
Order (domain model)
  → OrderStore (port/interface)
  → CouchbaseOrderAdapter (persistence implementation)
  → OrderDocument (storage representation)
```

In that case, add a **persistence mapper** `Order ↔ OrderDocument`, separate from the **API mapper** `HTTP DTO ↔ command/result`. Changing the Couchbase schema will not force the domain to change. This adds extra code, so adopt it when the benefits for business logic, testing, or multiple storage backends are worthwhile.

## 6. Repository: Data Queries and Operations, Not HTTP Handling

```java
package com.example.shop.orders.persistence;

import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {

    Page<OrderDocument> findByTenantId(
            String tenantId, Pageable pageable);

    Page<OrderDocument> findByTenantIdAndStatus(
            String tenantId, String status, Pageable pageable);
}
```

The Repository focuses on **how data is accessed**:

- `findById(id)` / `save(document)` using keys and appropriate metadata.
- Derived query `findByTenantIdAndStatus` for common filters.
- `Pageable` supports sorting and pagination; the Service controls allowed `page`, `size`, and sort fields.
- If there are many dynamic conditions, create a custom repository adapter using `CouchbaseTemplate` and `QueryCriteria`; if you need `ANY ... SATISFIES`, JOINs, aggregations, or specialized query options, use parameterized SQL++ or the SDK **inside the adapter**, never directly in the Controller.

Do not let the Repository decide whether `NEW → SHIPPED` is valid; that is a **business rule**. The Repository is only responsible for persisted state, optimistic locking, and queries.

### 6.1. Large Datasets Require Appropriate Indexes

For the `tenantId + status` pattern sorted by `createdAtMillis DESC`, consider a SQL++ index on the **actual JSON field names**:

```sql
CREATE INDEX ix_orders_tenant_status_created
ON `shop`.`sales`.`orders`(
    tenant_id,
    status,
    created_at_ms DESC,
    order_number DESC
);
```

If the API also supports filtering by tenant alone (without status), consider adding:

```sql
CREATE INDEX ix_orders_tenant_created
ON `shop`.`sales`.`orders`(
    tenant_id,
    created_at_ms DESC,
    order_number DESC
);
```

The first index is not necessarily optimal across all statuses when `status` is not filtered. Run `EXPLAIN` on the actual SQL++ generated by the derived repository/`CouchbaseTemplate` to inspect the query plan. **Performance is not determined by whether a query lives in the Repository or Service**, but by the query, indexes, data distribution, and server configuration.

### 6.2. When to Use `CouchbaseTemplate`?

Place dynamic queries inside an adapter, for example:

```java
@Repository
public class OrderSearchAdapter {
    private final CouchbaseTemplate template;

    public OrderSearchAdapter(CouchbaseTemplate template) {
        this.template = template;
    }

    public List<OrderDocument> find(
            String trustedTenantId, String optionalStatus, int limit) {
        if (trustedTenantId == null || trustedTenantId.isBlank()) {
            throw new IllegalArgumentException("Missing tenant");
        }
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("Invalid limit");
        }

        Query query = Query.query(
                QueryCriteria.where("tenantId").is(trustedTenantId));

        if (optionalStatus != null && !optionalStatus.isBlank()) {
            query.addCriteria(
                    QueryCriteria.where("status").is(optionalStatus));
        }
        query.with(Sort.by(
                Sort.Order.desc("createdAtMillis"),
                Sort.Order.desc("orderNumber")));
        query.limit(limit);

        return template.findByQuery(OrderDocument.class)
                .matching(query)
                .all();
    }
}
```

The corresponding imports are `CouchbaseTemplate`, `Query`, and `QueryCriteria` from `org.springframework.data.couchbase.core` and `.core.query`; `Sort` from `org.springframework.data.domain`; and `@Repository` from Spring Framework. This snippet shows that **the Query lifecycle is scoped to a single invocation**; never cache a mutable `Query` as a singleton field.

**Mapping note:** with `@Field("tenant_id")`, certain DSL paths should be verified to ensure the converter/serializer in your Spring Data version translates Java property names to JSON field names as expected. Testing against a real Couchbase instance and checking the generated SQL++ is the most reliable way to catch mismatches.

## 7. Mapper Converts Data, Never Decides Business Logic

A pure Mapper should take clear inputs and produce outputs without depending on the SDK or network. It can be hand-written or generated with MapStruct when DTO counts grow; in this lesson we write it manually to keep boundaries visible.

```java
package com.example.shop.orders.api;

import java.time.Instant;
import com.example.shop.orders.api.dto.*;
import com.example.shop.orders.application.CreateOrderCommand;
import com.example.shop.orders.application.OrderStatus;
import com.example.shop.orders.persistence.OrderDocument;
import org.springframework.data.domain.Page;
import org.springframework.stereotype.Component;

@Component
public class OrderDtoMapper {

    public CreateOrderCommand toCommand(CreateOrderRequest request) {
        return new CreateOrderCommand(
                request.customerId().trim(),
                request.sku().trim(),
                request.quantity());
    }

    public OrderResponse toResponse(OrderDocument doc) {
        return new OrderResponse(
                doc.getId(),
                doc.getOrderNumber(),
                doc.getCustomerId(),
                OrderStatus.valueOf(doc.getStatus()),
                doc.getQuantity(),
                doc.getTotal(),
                Instant.ofEpochMilli(doc.getCreatedAtMillis()),
                doc.getVersion());
    }

    public OrderPageResponse toPageResponse(Page<OrderDocument> page) {
        return new OrderPageResponse(
                page.getContent().stream().map(this::toResponse).toList(),
                page.getNumber(),
                page.getSize(),
                page.getTotalElements(),
                page.hasNext());
    }
}
```

This Mapper only converts types and selects fields:

- `Long createdAtMillis` or `long` → `Instant` for the API.
- String `status` in the document → `OrderStatus` in the DTO; if legacy data contains a status outside the enum, a migration policy or data error handling is required—**do not swallow the error** and silently treat it as NEW.
- Omits `tenantId` from the response if the API does not need it.
- Does not update `@Version`, compute prices, adjust TTL, run queries, or check tenants.

`toCommand` assumes the Controller already ran `@Valid`; the Service still needs to enforce key invariants because it can be called from jobs, message consumers, or tests—not only over HTTP.

**If you have to check prices, discounts, inventory, or order status while mapping**, it is no longer a pure conversion. Move the business decision to the Service/domain, and let the Mapper receive the **already-decided result**.

## 8. Service Executes Use Cases and Protects Business Invariants

A Service may be called from an HTTP Controller, a queue consumer, a scheduled job, or an internal feature. Therefore:

- Do not rely **solely** on `@Valid` in the Controller to enforce critical rules.
- Do not accept an arbitrary `tenantId` from a client DTO. Scope must come from a trusted identity or authorized context.
- Do not recalculate prices using user-supplied values.
- Do not let the Repository decide the order state workflow.
- Do not use `@Transactional` as a promise that a multi-system process magically becomes atomic.

### 8.1. Input Types for Business Logic

```java
package com.example.shop.orders.application;

import java.math.BigDecimal;

public record CreateOrderCommand(
        String customerId,
        String sku,
        int quantity
) {}

public enum OrderStatus {
    NEW, PAID, SHIPPED, CANCELLED
}

// Port for catalog lookup: implementations may read from a DB or separate service.
public interface PriceCatalog {
    BigDecimal currentUnitPrice(String sku);
}
```

These declarations belong in **separate Java files** in a real project. The Service only knows `CreateOrderCommand` and `OrderStatus` in the application layer; it **does not import `CreateOrderRequest`** or `HttpServletRequest`. If the catalog service is external, the `PriceCatalog` adapter needs appropriate timeouts, retries, and a price snapshot policy at order placement time.

### 8.2. An `OrderService` Illustrating Complete Use Cases

```java
package com.example.shop.orders.application;

import java.math.BigDecimal;
import java.time.Clock;
import java.util.UUID;

import com.example.shop.orders.persistence.OrderDocument;
import com.example.shop.orders.persistence.OrderRepository;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.stereotype.Service;

@Service
public class OrderService {
    private final OrderRepository repository;
    private final PriceCatalog prices;
    private final Clock clock;

    public OrderService(
            OrderRepository repository,
            PriceCatalog prices,
            Clock clock) {
        this.repository = repository;
        this.prices = prices;
        this.clock = clock;
    }

    public OrderDocument create(
            String trustedTenantId,
            CreateOrderCommand command) {

        requireTenant(trustedTenantId);
        if (command == null
                || command.customerId() == null
                || command.customerId().isBlank()
                || command.sku() == null
                || command.sku().isBlank()
                || command.quantity() < 1) {
            throw new IllegalArgumentException("Invalid order");
        }

        String sku = command.sku().trim();
        BigDecimal unitPrice = prices.currentUnitPrice(sku);
        if (unitPrice == null || unitPrice.signum() < 0) {
            throw new IllegalStateException("Unable to determine a valid price");
        }

        BigDecimal total = unitPrice.multiply(
                BigDecimal.valueOf(command.quantity()));

        OrderDocument doc = new OrderDocument();
        doc.setId("order::" + trustedTenantId + "::" + UUID.randomUUID());
        doc.setTenantId(trustedTenantId);
        doc.setOrderNumber("SO-" + UUID.randomUUID());
        doc.setCustomerId(command.customerId().trim());
        doc.setSku(sku);
        doc.setQuantity(command.quantity());
        doc.setUnitPrice(unitPrice);
        doc.setTotal(total);
        doc.setStatus(OrderStatus.NEW.name());
        doc.setCreatedAtMillis(clock.millis());

        // With a new key and @Version, Spring Data saves the document.
        // If the contract requires insert-only, use insertById
        // in an adapter instead of treating save as an overwrite guarantee.
        return repository.save(doc);
    }

    public OrderDocument get(
            String trustedTenantId, String documentId) {
        requireTenant(trustedTenantId);
        if (documentId == null || documentId.isBlank()) {
            throw new IllegalArgumentException("Missing documentId");
        }
        OrderDocument doc = repository.findById(documentId)
                .orElseThrow(OrderNotFoundException::new);

        // Do not let knowing a key grant cross-tenant read access.
        if (!trustedTenantId.equals(doc.getTenantId())) {
            throw new OrderNotFoundException();
        }
        return doc;
    }

    public Page<OrderDocument> list(
            String trustedTenantId,
            OrderStatus optionalStatus,
            int page,
            int size) {

        requireTenant(trustedTenantId);
        if (page < 0 || size < 1 || size > 100
                || (long) page * size > 10_000L) {
            throw new IllegalArgumentException("Invalid page/size");
        }

        Pageable pageable = PageRequest.of(page, size,
                Sort.by(
                        Sort.Order.desc("createdAtMillis"),
                        Sort.Order.desc("orderNumber")));

        return optionalStatus == null
                ? repository.findByTenantId(trustedTenantId, pageable)
                : repository.findByTenantIdAndStatus(
                        trustedTenantId,
                        optionalStatus.name(), pageable);
    }

    public OrderDocument changeStatus(
            String trustedTenantId,
            String documentId,
            OrderStatus target,
            Long expectedVersion) {

        if (target == null || expectedVersion == null) {
            throw new IllegalArgumentException(
                    "Missing status or version");
        }

        OrderDocument doc = get(trustedTenantId, documentId);
        if (doc.getVersion() != expectedVersion.longValue()) {
            throw new StaleOrderException();
        }

        OrderStatus current = OrderStatus.valueOf(doc.getStatus());
        if (!canTransition(current, target)) {
            throw new InvalidOrderTransitionException();
        }

        doc.setStatus(target.name());
        // @Version/CAS provides additional protection against concurrent writes after reading.
        return repository.save(doc);
    }

    private static boolean canTransition(
            OrderStatus current, OrderStatus target) {
        return switch (current) {
            case NEW -> target == OrderStatus.PAID
                    || target == OrderStatus.CANCELLED;
            case PAID -> target == OrderStatus.SHIPPED
                    || target == OrderStatus.CANCELLED;
            case SHIPPED, CANCELLED -> false;
        };
    }

    private static void requireTenant(String tenantId) {
        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("Missing authenticated tenant");
        }
    }
}
```

In the code above, `OrderNotFoundException`, `StaleOrderException`, and `InvalidOrderTransitionException` are **application business exceptions** (which can extend `RuntimeException`) and are translated into HTTP status codes by Controller advice. `OrderDocument` needs appropriate getters/setters; the entity snippet in section 5 omitted accessors to focus on mapping.

To inject `Clock`, configure a bean in Spring's bootstrap/configuration layer; `PriceCatalog` must also have an implementation suitable for the system:

```java
@Configuration
public class TimeConfiguration {
    @Bean
    public Clock applicationClock() {
        return Clock.systemUTC();
    }
}
```

Here `Clock` is `java.time.Clock`, and `@Configuration`/`@Bean` belong to `org.springframework.context.annotation`. In tests, you can pass `Clock.fixed(...)` directly without starting the full Spring context.

**Points showing clear boundaries:**

1. Controller/DTO only propose `sku` and `quantity`; Service fetches the unit price via `PriceCatalog`, computes `total`, and determines the initial status.
2. `Clock` is injected so unit tests can fix the time instead of calling `System.currentTimeMillis()` directly.
3. `get()` verifies both existence and tenant scope **before** returning the document. Returning the same not-found error for both "does not exist" and "belongs to another tenant" helps reduce ID probing.
4. `list()` bounds page size/offset and defines a secondary sort key. It assumes `orderNumber` is unique and immutable within a tenant; otherwise, choose a truly unique secondary key.
5. `changeStatus()` validates both the client's version and the status transition rules. `repository.save()` with `@Version` detects concurrent writes after the read, rather than assuming the initial version check eliminates all race conditions.
6. The Service may need `InventoryReservation`, `PaymentPort`, or events/outbox if the ordering workflow is complex. External side effects should never be invoked haphazardly from the Mapper or Repository.

### 8.3. CAS and Version Are Not an Authorization Layer

Suppose two administrators read an order's version and then request updates:

```text
T0: Both A and B read version V.
T1: A changes NEW → PAID, writes successfully, document gets a new CAS.
T2: B attempts to write NEW → CANCELLED with the stale CAS V.
T3: B receives an optimistic locking conflict and must re-read before deciding.
```

Spring Data Couchbase's `@Version` represents the document's CAS. If persistence raises `OptimisticLockingFailureException`, the HTTP layer can translate it to **409 Conflict**. Do not catch this error and blindly retry with the old object, as that would overwrite a newer business decision.

The `expectedVersion` field helps detect stale clients; **CAS remains the safeguard at write time**. If the application uses `If-Match`/ETag instead of a body version, the controller decodes the HTTP header; the Service receives a semantically meaningful version token without reading servlet headers directly.

### 8.4. Creation Operations Must Define a Key Collision Policy

`repository.save(document)` works for many applications, but you must be clear about the insert/update semantics and `@Version` behavior of your library version. If the requirement is **never overwrite an existing document**, place an insert-only operation in a persistence adapter (such as fluent `CouchbaseTemplate.insertById(...)` in supported versions) and handle duplicate key errors intentionally.

UUIDs reduce the probability of ID collisions, but they **do not replace idempotency**. When a client retries a POST after a timeout, two orders with two different UUIDs may be created. If the business requires one request to produce only one order, you need a controlled idempotency key, safe result tracking, and handling for concurrent duplicate requests.

## 9. Controller: HTTP Protocol and Input/Output Conversion

A clean Controller should read like a list of endpoints rather than a SQL++ compiler.

```java
package com.example.shop.orders.api;

import java.net.URI;
import com.example.shop.orders.api.dto.*;
import com.example.shop.orders.application.OrderService;
import com.example.shop.orders.application.OrderStatus;
import com.example.shop.orders.security.CurrentTenant;
import jakarta.validation.Valid;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/orders")
public class OrderController {
    private final OrderService service;
    private final OrderDtoMapper mapper;
    private final CurrentTenant currentTenant;

    public OrderController(
            OrderService service,
            OrderDtoMapper mapper,
            CurrentTenant currentTenant) {
        this.service = service;
        this.mapper = mapper;
        this.currentTenant = currentTenant;
    }

    @PostMapping
    public ResponseEntity<OrderResponse> create(
            @Valid @RequestBody CreateOrderRequest request) {
        var created = service.create(
                currentTenant.requireTenantId(),
                mapper.toCommand(request));

        return ResponseEntity
                .created(URI.create("/api/orders/" + created.getId()))
                .body(mapper.toResponse(created));
    }

    @GetMapping("/{id}")
    public OrderResponse get(@PathVariable String id) {
        return mapper.toResponse(
                service.get(currentTenant.requireTenantId(), id));
    }

    @GetMapping
    public OrderPageResponse list(
            @RequestParam(required = false) OrderStatus status,
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "20") int size) {
        var result = service.list(
                currentTenant.requireTenantId(), status, page, size);
        return mapper.toPageResponse(result);
    }

    @PatchMapping("/{id}/status")
    public OrderResponse changeStatus(
            @PathVariable String id,
            @Valid @RequestBody ChangeOrderStatusRequest request) {
        return mapper.toResponse(service.changeStatus(
                currentTenant.requireTenantId(),
                id,
                request.status(),
                request.expectedVersion()));
    }
}
```

`CurrentTenant` is an application/security interface of the project, for example:

```java
package com.example.shop.orders.security;

public interface CurrentTenant {
    String requireTenantId();
}
```

A real implementation retrieves the tenant from an **authenticated and authorized principal/claims verified by the server**, typically via Spring Security. Never create an implementation that blindly echoes an `X-Tenant-Id` header from the client without verifying that the principal is authorized for that tenant. If a user is permitted to choose among multiple tenants, the service can accept a tenant that has passed an explicit authorization check.

The Controller is responsible for mapping:

| Case | Expected HTTP status | Who decides |
| --- | --- | --- |
| Valid order created | `201 Created` and `Location` | Controller |
| Valid order retrieved | `200 OK` | Controller |
| Invalid query parameter / malformed JSON / validation failure | `400 Bad Request` | Validation/Controller advice |
| Missing ID or unauthorized tenant | `404 Not Found` in the example contract | Service throws exception, advice maps code |
| Invalid status transition | `409 Conflict` | Service decides error, advice maps code |
| Stale CAS/version | `409 Conflict` | Persistence/Service detects, advice maps code |
| Transient Couchbase connectivity error | `503 Service Unavailable` or suitable app policy | Infrastructure/exception translation |

Specific error codes are an API contract decision; choosing `403` vs. `404` for cross-tenant access requires a consistent security policy. **Never return stack traces, SQL++ queries, or internal bucket names** in error responses.

### 9.1. An Illustrative `@RestControllerAdvice`

```java
import org.springframework.dao.OptimisticLockingFailureException;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.web.bind.annotation.*;

@RestControllerAdvice
public class OrderApiExceptionHandler {

    @ExceptionHandler(IllegalArgumentException.class)
    @ResponseStatus(HttpStatus.BAD_REQUEST)
    public ProblemDetail badRequest(IllegalArgumentException error) {
        return ProblemDetail.forStatusAndDetail(
                HttpStatus.BAD_REQUEST, "Invalid parameter");
    }

    @ExceptionHandler(OrderNotFoundException.class)
    @ResponseStatus(HttpStatus.NOT_FOUND)
    public ProblemDetail notFound(OrderNotFoundException error) {
        return ProblemDetail.forStatusAndDetail(
                HttpStatus.NOT_FOUND, "Order not found");
    }

    @ExceptionHandler({
        StaleOrderException.class,
        InvalidOrderTransitionException.class,
        OptimisticLockingFailureException.class
    })
    @ResponseStatus(HttpStatus.CONFLICT)
    public ProblemDetail conflict(RuntimeException error) {
        return ProblemDetail.forStatusAndDetail(
                HttpStatus.CONFLICT,
                "Order has changed or status is invalid");
    }
}
```

In real code, import the exceptions from their respective application packages. This example maps `IllegalArgumentException` for bad inputs to `400`; a larger application should define **dedicated validation/domain exceptions** so programming bugs are not accidentally turned into client errors. Unauthenticated/unauthorized errors should be handled by Spring Security/`CurrentTenant` with proper `401`/`403` responses, not lumped into generic request errors. Spring MVC/Spring Boot provides built-in handling for validation and conversion errors; applications can add handlers for consistent error payloads. Never attach `@ExceptionHandler(Exception.class)` to return `200 OK` or swallow every exception under a "success" message.

**Pattern boundary:** The Controller has zero calls to `Cluster.query`, `CouchbaseTemplate`, `QueryCriteria`, or SQL++ strings. It simply translates HTTP into use-case invocations and maps results to DTOs.

## 10. Where Should Couchbase Decisions Live?

A well-layered design does not hide the fact that Couchbase has specific semantics. Instead, it **places each decision where sufficient information and responsibility live**:

| Concern | Primary decision owner | Implementation and boundaries |
| --- | --- | --- |
| Bucket/scope/collection | Persistence/configuration | `@Scope`, `@Collection`, bucket config; never accept arbitrary keyspaces from HTTP |
| Document ID | Service/domain and persistence contract | New IDs generated by convention; clients cannot overwrite arbitrarily |
| `@Field` alias | Document mapping/persistence | API Mapper does not need to know `tenant_id` differs from `tenantId` |
| Derived query/`QueryCriteria`/SQL++ | Repository or persistence adapter | Separate queries for data fetch and count; bind parameters |
| Secondary indexes | Data design and infrastructure deployment | Check `EXPLAIN` against actual queries; never create indexes ad hoc in Controllers |
| TTL/expiration | Business policy + persistence adapter | Service selects retention duration; adapter applies appropriate SDK/Template option |
| CAS/version | Application service + persistence | Service handles conflicts; Repository/Spring Data uses CAS for conditional writes |
| Read-your-writes/scan consistency | Use-case requirement in Service; option in Repository | Choose `REQUEST_PLUS`/mutation state as needed, trading off latency |
| Multi-document transactions | Use-case design + supported transaction boundary | Verify Couchbase transaction scope and external non-DB side effects |
| Reactive | End-to-end architectural decision | Controller, service, and data adapter are all non-blocking; never `.block()` |

### 10.1. TTL Is a Lifecycle Policy, Not Just an Annotation

Suppose `CANCELLED` orders are retained for 90 days for archival requirements, whereas `PAID` orders must be kept longer. That is a business or compliance decision. The Service should express **the required retention period** based on policy; the persistence adapter enforces it using Couchbase's expiration feature, via document mapping, `CouchbaseTemplate`, or the SDK depending on version and needs.

Never allow clients to pass an arbitrary `expirySeconds` to set TTL themselves. Also, do not assume **every** `save` operation preserves the existing TTL: expiry handling rules can depend on the API and write options. If TTL matters, test the **create → update → read expiry metadata** flow with your actual SDK/version.

TTL also affects paginated queries: a document may expire between `GET page=0` and `GET page=1`. The Service and API must agree that listings can shift over time.

### 10.2. Transactions Do Not Cover External Side Effects Outside Couchbase

A real order may need to reserve inventory, record an event, and call a payment gateway. Putting a generic `@Transactional` on the Service **does not automatically make** emails, HTTP APIs, or message brokers atomic together with Couchbase.

Keep business rules in the Service, and design explicitly:

- When multiple Couchbase documents must be updated atomically: use **Couchbase transactions** and the API/transaction manager supported by your Spring Data version; write integration tests for commit and rollback.
- When coordinating with systems outside Couchbase: use outbox, saga, idempotency, and appropriate retry mechanisms instead of calling third parties inside mappers or assuming one transaction wraps everything.
- Never hold a transaction open across multiple HTTP requests for long paginated workflows.

### 10.3. Writing Then Querying Does Not Always Show the Same Set Immediately

`repository.findById(id)` by document key typically uses KV, whereas `findByTenantIdAndStatus(...)` typically uses SQL++/secondary indexes. Right after creating an order, a SQL++ query with default scan consistency may not yet see the new mutation if the index has not caught up.

What to separate:

1. **The Service decides** whether a use case requires read-your-writes guarantees or can tolerate eventual consistency.
2. **The persistence adapter configures** the appropriate scan consistency (`REQUEST_PLUS` or mutation-state where supported by the API).
3. **Integration tests verify** behavior against a real dataset and index.

`REQUEST_PLUS` can increase index wait latency; it does not create an immutable snapshot across separate page requests. Do not default to the strictest consistency level for every query without measuring real load.

### 10.4. Choosing KV, Query Service, or Analytics

Endpoints do not have to use the same storage API:

- `GET /api/orders/{id}`: usually fits **KV** since the document key is known.
- `GET /api/orders?status=PAID`: usually requires **SQL++** and a secondary index.
- Monthly statistics dashboard: may require SQL++ aggregation, `UNNEST`/array indexes, or a dedicated analytics pipeline.

Encapsulate these access patterns as methods in the repository/adapter. The Service layer only knows it needs to **get an order**, **search orders**, or **compute a report**; there is no need to leak SDK `QueryResult`/`JsonObject` types up to the Controller.

## 11. When to Add Ports and Separate Persistence Mapping?

The design above is pragmatic for a CRUD service, though the Service returns and manipulates `OrderDocument` directly. That means part of the application is aware of persistence annotations/mappings, even though the Controller is shielded from them by the Mapper.

As the domain grows or storage needs change, you can evolve toward:

```mermaid
flowchart LR
    API["HTTP Controller + API Mapper"]
    APP["OrderApplicationService"]
    DOMAIN["Order (domain)"]
    PORT["OrderStore (port)"]
    ADAPTER["CouchbaseOrderStore (adapter)"]
    PERSIST["OrderDocument + Spring Data Repository"]
    DB["Couchbase"]
    API --> APP --> DOMAIN
    APP --> PORT
    ADAPTER -. "implements" .-> PORT
    ADAPTER --> PERSIST --> DB
```

Example port in application/domain:

```java
public interface OrderStore {
    Order save(Order order);
    java.util.Optional<Order> findById(String documentId);
    OrderPage search(OrderSearchCriteria criteria);
}
```

Here, `Order` is the domain model, `OrderPage` is a pagination result **independent of `Page<OrderDocument>`**, and `OrderSearchCriteria` is the application filter. `CouchbaseOrderStore` maps `Order ↔ OrderDocument` and delegates to the Spring Data repository.

| Scenario | Sufficient approach |
| --- | --- |
| Simple CRUD, single data store, minimal logic | Controller → Service → Spring Data Repository + API Mapper |
| Domain with rich rules/aggregates needing persistence-free unit tests | Application Service → domain port → Couchbase adapter |
| One domain reading from Couchbase and writing to multiple backends | Clear port/adapter, separate mappers per storage |
| Reports reading multiple sources with projections differing from entities | Dedicated query/read-model adapter returning suitable internal DTOs |

Do not create dozens of mappers/ports merely to satisfy an idealized diagram. Introduce them when boundary protection **genuinely reduces cascading changes**.

## 12. Reactive: Every Participating Layer Must Match the Processing Style

If a system uses Spring WebFlux, `ReactiveCouchbaseRepository`, and `ReactiveCouchbaseTemplate`, the Controller typically returns `Mono<OrderResponse>` or `Flux<OrderResponse>`. Returning `Mono` from a Controller while calling a blocking repository and wrapping the result in `Mono.just(...)` is not a truly non-blocking access path.

Example reactive design **using genuinely reactive components**:

```java
// In ReactiveOrderController: currentTenant.requireTenantId()
// returns an authenticated String; service.get(...) returns Mono<OrderDocument>.
@GetMapping("/{id}")
public Mono<OrderResponse> get(@PathVariable String id) {
    String tenant = currentTenant.requireTenantId();
    return reactiveOrderService.get(tenant, id)
            .map(mapper::toResponse);
}
```

Corresponding reactive Service:

```java
public Mono<OrderDocument> get(String tenantId, String id) {
    return reactiveOrderRepository.findById(id)
            .filter(doc -> tenantId.equals(doc.getTenantId()))
            .switchIfEmpty(Mono.error(new OrderNotFoundException()));
}
```

In this example, `ReactiveOrderService` and `reactiveOrderRepository` are dedicated reactive components, not the same objects from the blocking example in section 8. `OrderDtoMapper` can be reused if its mapping methods are **pure and lightweight**. If a conversion involves heavy CPU work or blocking network calls, isolate and schedule it appropriately.

Principles that remain unchanged in reactive code:

- Tenant/authorization checks are still mandatory.
- Never expose `@Version` or raw entities in the API; CAS must still be handled at the write layer.
- Dynamic filters still need a fresh `Query` per subscription when mutable state is involved.
- Never call `.block()` on a reactive request path.
- Never mix a blocking repository into a reactive chain just because the API returns `Mono`.

## 13. Testing Along Exact Boundaries

Layering is not just about "clean code"—it gives each test type an accurate scope.

| Test layer | Real/fake dependencies | What it verifies | Not needed |
| --- | --- | --- | --- |
| **Mapper unit test** | Plain Java objects | Fields included/omitted, time, enum, currency, version | Couchbase, HTTP |
| **Service unit test** | Fake or mocked Repository/PriceCatalog, `Clock.fixed` | Total calculation, tenant checks, status transitions, valid pagination, repo interactions | HTTP server |
| **Controller test** | MockMvc/WebTestClient, mocked Service, CurrentTenant | Validation, routes, status codes, body, JSON contract | Real Couchbase |
| **Repository integration** | Couchbase test instance, indexes, converters | `@Field`, keyspace, derived queries, CAS, TTL, query consistency | HTTP endpoints |
| **End-to-end/API integration** | Real layers | No tenant leaks, create → get → update flows, errors and concurrency | Mocking all persistence |

### 13.1. Service Unit Test: Price Comes from a Trusted Source

Example test using Mockito and AssertJ (assuming the mocked repository returns the saved entity and accessors are defined):

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

@Test
void createUsesCatalogPriceAndServerClock() {
    Clock fixedClock = Clock.fixed(
            Instant.parse("2026-11-25T00:00:00Z"), ZoneOffset.UTC);
    when(prices.currentUnitPrice("SKU-42"))
            .thenReturn(new BigDecimal("125000"));
    when(repository.save(any(OrderDocument.class)))
            .thenAnswer(invocation -> invocation.getArgument(0));

    OrderService service =
            new OrderService(repository, prices, fixedClock);
    OrderDocument created = service.create(
            "store-01",
            new CreateOrderCommand("customer-42", "SKU-42", 2));

    assertThat(created.getTenantId()).isEqualTo("store-01");
    assertThat(created.getTotal()).isEqualByComparingTo("250000");
    assertThat(created.getCreatedAtMillis())
            .isEqualTo(fixedClock.millis());
    assertThat(created.getStatus()).isEqualTo("NEW");
}
```

In a real test, `repository` and `prices` should be mocks provided by `@Mock`/Mockito. This test needs no Couchbase connection; it tests **Service logic**, not server-side CAS.

### 13.2. Service Unit Test: Another Tenant Must Be Rejected

`assertThatThrownBy` is imported from `org.assertj.core.api.Assertions`; the snippet below reuses the `repository`, `prices` mocks and Mockito imports from section 13.1's test class, while creating a separate `service` instance.

```java
@Test
void cannotReadAnotherTenantsDocument() {
    OrderService service =
            new OrderService(repository, prices, Clock.systemUTC());
    OrderDocument foreign = new OrderDocument();
    foreign.setId("order::store-02::other");
    foreign.setTenantId("store-02");

    when(repository.findById(foreign.getId()))
            .thenReturn(java.util.Optional.of(foreign));

    assertThatThrownBy(() ->
            service.get("store-01", foreign.getId()))
            .isInstanceOf(OrderNotFoundException.class);
}
```

**Important:** Test not only that search queries include a tenant predicate, but also test the KV-backed `findById` path, as that is a common place for IDOR (insecure direct object reference) vulnerabilities.

### 13.3. Controller Tests Do Not Need to Know SQL++

With Spring MVC, you can use `@WebMvcTest(OrderController.class)` with mocks/beans for `OrderService`, `OrderDtoMapper`, and `CurrentTenant`. Assertions to include:

- `POST` missing `customerId` or with `quantity=0` → `400`.
- Valid `POST` → `201`, `Location`, response DTO omits internal fields.
- `GET` when Service signals not found → `404`.
- `PATCH` missing `expectedVersion` → `400`; stale version → `409`.
- `GET list` with `size=101` → error enforced by Service, no unbounded query.
- `CurrentTenant` is obtained from the authenticated context, not an arbitrary query parameter.

Do not use `@WebMvcTest` to claim you have verified Couchbase mappers or secondary indexes. Likewise, repository integration tests are not enough to confirm the Controller hides `tenantId` from JSON.

### 13.4. Repository Integration Tests Must Run Against Real Couchbase

At minimum, cover:

1. Test bucket/scope/collection configuration clearly defined; indexes online.
2. Write and read `OrderDocument`, verifying the `@Field("tenant_id")` alias and `@Id` document key.
3. Insert documents across two tenants, verifying `findByTenantIdAndStatus` does not leak across scopes.
4. Verify sorting and pagination when multiple orders share `createdAtMillis`; `orderNumber` is assumed unique.
5. Open two copies of the same document, update one, and verify the second write with stale CAS is rejected.
6. If TTL is used, test both create and update to catch unintended expiry resets.
7. If read-after-write via query is required, test scan consistency and index wait behavior.

This is the right place for Couchbase running in an integration environment or Testcontainers if supported by the project. Never run integration tests against a production bucket or wipe a shared collection to clean fixtures.

### 13.5. Fault Matrix to Intentionally Exercise

| Scenario | Layer to catch/represent | Expected outcome |
| --- | --- | --- |
| Malformed JSON, negative quantity | Controller/validation | `400`, no document written |
| Missing catalog price | Service/application | Clear domain error, never create a "0 price" order arbitrarily |
| Forbidden transition `NEW → SHIPPED` | Service | `409` per contract |
| Valid document ID but wrong tenant | Service | `404` or equivalent security policy |
| Client reads stale version | Service | No write, returns conflict |
| Concurrent write changes CAS | Persistence → Service/advice | Optimistic locking conflict, no lost update |
| `@Field` renamed while index stays old | Repository integration | Detects query no longer matches |
| Controller returns raw `OrderDocument` | API/contract test | Catches exposed internal fields or metadata |
| Status query lacks index | Integration/observability | `EXPLAIN`/latency shows improvement is needed |
| TTL expires document between two pages | API/domain policy test | Dynamic dataset behavior clearly defined |

## 14. Common Anti-Patterns and How to Fix Them

### 14.1. Controller Does Everything

```java
// DO NOT DO THIS: SQL++, pricing, and persistence directly in the Controller.
@PostMapping("/orders")
public Object create(@RequestBody java.util.Map<String, Object> body) {
    // Take tenant from body; trust client-supplied total;
    // build query and call cluster; return raw JsonObject.
    throw new UnsupportedOperationException("Anti-pattern example");
}
```

**Fix:** Request DTO accepts only allowed inputs; Controller extracts authenticated tenant; Service computes prices, enforces authorization, and decides status; Repository handles Couchbase; Mapper produces a stable response DTO.

### 14.2. Service Returns `ResponseEntity<OrderDocument>`

The Service then knows HTTP and persistence documents. Changing the response contract can force business logic changes, and testing the service requires mocking HTTP. **Fix:** Service returns business results or internal models; Controller/Mapper decide the body and status.

### 14.3. Mapper Calls Repository to "Enrich Information"

A Mapper calling the DB inside every `toResponse` easily causes N+1 queries and makes mapping impure. **Fix:** The Service or query adapter decides what data to load for the use case; the Mapper only transforms already-loaded data. If enrichment from multiple sources is needed, define a response projection/read model in the application layer.

### 14.4. Repository Contains Authorization Filters as an Optional Choice

A `findByStatus("PAID")` method accidentally called from a multi-tenant endpoint can leak other tenants' orders. **Fix:** Service requires a trusted tenant; query interfaces in multi-tenant flows take tenant as a mandatory argument; tests guard both KV and SQL++ paths.

### 14.5. Sharing One Mutable `Query` in a Singleton

```java
// DO NOT DO THIS: one shared Query mutated with criteria from multiple requests.
private final Query sharedQuery =
        Query.query(QueryCriteria.where("status").is("PAID"));
```

`addCriteria`, `with(Pageable)`, `limit`, and `skip` mutate the query. **Fix:** Reuse factory methods and create fresh `Query`/`QueryCriteria` instances per execution. Never carry a paginated query into a count query.

### 14.6. Ignoring the Difference Between `NULL` and `MISSING`

A `null` field in a Java DTO does not guarantee the JSON document contains `null`; the field may be **MISSING**. When building dynamic queries on optional fields, define the input contract clearly along with how `IS NULL` and `IS MISSING` are expressed in SQL++. Write test fixtures for missing keys, null keys, empty strings, and empty input collections.

## 15. Design and Operations Checklist

Before merging an endpoint using Spring Data Couchbase, check:

1. **API:** Does the Controller know only DTOs and use cases, apply `@Valid`, use proper HTTP statuses, and avoid returning raw `OrderDocument`?
2. **Security:** Is the tenant taken from an authenticated/authorized principal rather than a client-supplied field? Is the `findById` path protected too?
3. **Business:** Are pricing, status, version, and idempotency rules in the Service/domain?
4. **DTO:** Are request DTOs free of server-managed fields; are response DTOs free of unintended metadata/PII? Does the Mapper only transform data?
5. **Storage:** Are document keys, `@Id`, `@Version`, `@Field`, and scope/collection verified via integration tests?
6. **Query:** Is KV used for IDs, SQL++/indexes for filters; is `QueryCriteria` created fresh per request; is `Pageable` bounded?
7. **Index:** Do indexes match actual JSON field names; have `EXPLAIN` plans and latencies been measured on representative data?
8. **Consistency:** Are read-after-write requirements, TTL, CAS, and transactions documented as contracts and tested?
9. **Reactive:** If using WebFlux, is the entire data access path non-blocking with zero `.block()` calls?
10. **Observability:** Are logs correlated by request/correlation ID, with metrics for slow queries and CAS errors, without flooding logs with personal data?

Depending on scale, include a **request ID** in logs/tracing, measure use-case and query durations, track validation/optimistic-lock error counts, and configure intentional timeouts/retries. Retrying a non-idempotent order creation can produce duplicates; retrying a CAS update without re-reading can mask business conflicts.

## 16. Practice Exercises

**Exercise 1 — Splitting Responsibilities.** A Controller currently has 120 lines: it generates document IDs, fetches selling prices, builds SQL++, calls `Cluster.query`, and returns the JSON result. Reallocate these responsibilities across Controller, Service, Repository/adapter, and Mapper, and state the testing benefits of each part.

**Hint:** Controller handles HTTP, Service verifies tenant/computes price/generates ID, adapter runs SQL++ queries, Mapper converts results to DTOs. Do not simply move all 120 lines into Service and consider it done.

**Exercise 2 — Fixing an IDOR Bug.** An endpoint calls `repository.findById(id)` and returns the result directly to the user. Why is this dangerous in a multi-tenant system? Write the missing check and decide whether `403` or `404` should be returned under a given policy.

**Suggested answer:** Knowing a document key is not proof of authorization. After reading, compare the document's tenant against the authenticated context; choose `404` for both non-existent and cross-tenant documents if policy aims to avoid leaking existence.

**Exercise 3 — Preventing Status Overwrites.** Users A and B both read an order at version V. A updates successfully, and B sends a request with version V. Explain why checking expected version in the Service alone is insufficient and what extra protection `@Version`/CAS provides in the Repository.

**Exercise 4 — API DTO vs. Entity?** When Couchbase data migrates `created_at_ms` to a new field, while the REST contract must still return `createdAt` as ISO-8601, which layers need updates? Do the URL and response DTO have to change?

**Suggested answer:** Update storage mapping, handle migration if legacy documents exist, and adjust the mapper if internal value types change; the API does not need to change as long as the contract remains intact.

**Exercise 5 — Reactive.** A WebFlux Controller returns `Mono.just(orderRepository.findById(id).orElseThrow())`. Why is this not non-blocking access? Propose a genuinely reactive repository/template approach and map to DTO with `.map(mapper::toResponse)`.

**Exercise 6 — Test Strategy.** Design three distinct tests for an order creation use case: (a) price calculation in Service, (b) JSON response excluding `tenantId`, (c) concurrent `@Version`/CAS writes. Indicate which test requires a real Couchbase instance.

**Exercise 7 — Choosing Indexes.** The API `GET /api/orders?status=PAID` is scoped to a tenant and sorted by `createdAtMillis DESC`. Propose an index using JSON field names and explain why the Service should not issue `CREATE INDEX` while handling HTTP requests.

## 17. Summary and Official References

The Controller–Service–Repository–Mapper architecture is not an end in itself; it helps **keep API contracts stable as schemas evolve, centralize business invariants, reduce multi-tenant data leaks, and test each decision independently**. Spring Data Couchbase provides multiple KV/SQL++ access mechanisms, but it does not replace application design. Keep the Controller thin, the Service focused on use cases, the Repository dedicated to storage, and the Mapper transparent; place TTL/CAS/consistency/indexes at the right boundaries and verify against real Couchbase.

Official reference documentation:

- [Spring Data Couchbase — Modeling Entities](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): `@Document`, `@Id`, `@Field`, type mapping, and optimistic locking.
- [Spring Data Couchbase — Collection Support](https://docs.spring.io/spring-data/couchbase/reference/couchbase/collections.html): selecting scope/collection via annotations and configuration.
- [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): derived queries, `Pageable`, `@Query`.
- [Spring Data Couchbase — Template Operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html): `CouchbaseTemplate` and fluent operations.
- [Spring Data Couchbase — Optimistic Locking](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): `@Version` and CAS under Modeling Entities.
- [Spring Framework — Validation](https://docs.spring.io/spring-framework/reference/core/validation/beanvalidation.html): Bean Validation for API inputs.
- [Spring Framework — REST Exception Handling](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-exceptionhandler.html): `@ExceptionHandler` and Controller Advice.
- [Couchbase Java SDK — KV Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): reading/writing documents by key, CAS, and expiration.
- [Couchbase Java SDK — SQL++ Queries](https://docs.couchbase.com/java-sdk/current/howtos/sqlpp-queries-with-sdk.html): parameterized queries, consistency.
- [Couchbase Server — Indexes](https://docs.couchbase.com/server/current/indexes/indexing-overview.html): secondary indexes and `EXPLAIN`.
