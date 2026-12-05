# Decoupling API Models from Storage Document Structures

## 1. The Problem: One JSON Shape Can Serve Two Very Different Contracts

Consider a sales API offering:

```http
POST /api/v1/orders
GET  /api/v1/orders/{id}
GET  /api/v1/orders?status=PAID
PATCH /api/v1/orders/{id}/shipping-note
```

Early on, a developer might pass `OrderDocument` directly in `@RequestBody` and return that exact entity as the response. The immediate benefit is fewer classes and less conversion code. But what happens when the data team renames a JSON key from `customer_id` to `buyer_id`, adds `@Version` metadata, moves orders to another collection, or drops a cost-price field? The API gets dragged along by changes in **storage layout**, even though the client only wants to view or place an order.

These two contracts serve different goals:

- **The API contract** answers: what is the client allowed to send, with what field names/formats is data returned, and how are API versioning, errors, and authorization handled?
- **The storage contract** answers: what document key, JSON fields, and type metadata exist, which bucket/scope/collection holds it, and how do reads/writes, concurrency, and TTL behave?

This lesson belongs to the **Application Design** chapter of **SPRING_DATA_COUCHBASE**. This module builds the Couchbase access layer using document mapping, repositories, `CouchbaseTemplate`, and SQL++ queries, while covering buckets/scopes/collections, indexes, TTL, CAS, transactions, and reactive APIs for performance, consistency, and operability. Decoupling API models from stored documents keeps these concerns within proper boundaries, preventing a storage optimization from becoming a breaking change for clients.

**After this lesson, you will be able to:**

1. Distinguish **request DTO**, **application command/result**, **domain model**, and **persistence document**.
2. Design mappers without allowing clients to alter `tenantId`, prices, statuses, or CAS.
3. Use `@Document`, `@Id`, `@Field`, `@Scope`, `@Collection`, and `@Version` without leaking them into the REST contract.
4. Handle `PATCH`, `null`, absent fields, and partial updates without losing internal data.
5. Keep the API stable when renaming fields, evolving document schemas, migrating data, or changing query mechanisms.
6. Test HTTP contracts, mappers, Couchbase queries, CAS/TTL, and multi-tenancy independently.

> **Version scope:** Examples use Java 17+, Spring MVC, and Spring Data Couchbase 5.x/6.x per the matching BOM, Couchbase Java SDK 3.x; validation annotations use `jakarta.validation`. Code blocks are self-contained fragments by role (not a runnable project created by concatenating every block into one file). When implementing, verify APIs and storage converter behavior against your **actual dependency versions**.

## 2. Four Representations of the Same Order

Suppose a customer wants to order two SKU-42 items with a shipping address. The system may need four representations:

| Model | Owned by | Purpose | Example fields |
| --- | --- | --- | --- |
| `CreateOrderRequest` | API layer | Data the client **is allowed to propose** | `customerId`, `lines[sku,quantity]` |
| `PlaceOrderCommand` / `Order` | Application/domain layer | Business intent, trusted tenant, price snapshot | `tenantId`, `lines`, `total`, `state` |
| `OrderDocument` | Persistence layer | Document representation stored in Couchbase | `tenant_id`, `buyer_id`, `total_amount`, `schema_version`, CAS |
| `OrderResponse` | API layer | Data the client needs to read per contract | `id`, `customerId`, `total.amount`, `status`, `createdAt` |

Direction diagram:

```mermaid
flowchart LR
    HTTP["JSON HTTP request"]
    REQUEST["CreateOrderRequest"]
    COMMAND["PlaceOrderCommand"]
    DOMAIN["Order (domain)"]
    DOCUMENT["OrderDocument (@Document)"]
    CB["Couchbase collection"]
    RESPONSE["OrderResponse"]
    CLIENT["JSON HTTP response"]
    HTTP --> REQUEST
    REQUEST -->|"API mapper"| COMMAND
    COMMAND -->|"Service + price catalog"| DOMAIN
    DOMAIN -->|"Persistence mapper"| DOCUMENT
    DOCUMENT --> CB
    CB -. "read" .-> DOCUMENT
    DOCUMENT -. "toDomain" .-> DOMAIN
    DOMAIN -. "API mapper" .-> RESPONSE
    RESPONSE --> CLIENT
```

Not every system needs all four classes for simple CRUD. However, **when you want the domain independent of storage**, a dedicated model/application command prevents the Service from knowing annotations, JSON field names, and SDK errors. A small service can condense down to DTO + document + mapper, provided **the document is never exposed directly over HTTP** and business rules still have a clear home.

### 2.1. Comparing the Same Record Across Two JSON Shapes

Stable API response:

```json
{
  "id": "ord_7b2a",
  "customerId": "customer-42",
  "status": "PAID",
  "total": { "amount": "250000", "currency": "VND" },
  "createdAt": "2026-11-25T08:30:00Z"
}
```

Document stored in `shop.sales.orders`:

```json
{
  "schema_version": 2,
  "tenant_id": "store-01",
  "buyer_id": "customer-42",
  "state": "PAID",
  "total_amount": 250000,
  "currency": "VND",
  "created_at_ms": 1795595400000,
  "internal_fraud_score": 0.06,
  "lines": [
    { "sku": "SKU-42", "qty": 2, "price": 125000 }
  ]
}
```

This is only an example of **JSON shape**. The actual document key might be `order::store-01::7b2a` and live outside the body; CAS is Couchbase metadata and likewise not a client-settable field. `_class` (Spring Data's type discriminator) may be added by converters depending on configuration. The API ID `ord_7b2a` is a **public identifier**; the application can map it to an internal document key without requiring public IDs to match raw keys.

Renaming `buyer_id` to `customer_ref` or switching `created_at_ms` to another timestamp structure **does not force** `customerId` or `createdAt` in the API to change.

### 2.2. Field Ownership Across Boundaries

| Information | Sent by client on create? | Returned by API? | In document? | Who decides |
| --- | :---: | :---: | :---: | --- |
| SKU, quantity | Yes | Depends on endpoint | Yes | Client proposes, Service validates |
| `customerId` | Yes, after permission check | Yes if allowed | `buyer_id` | API contract + authorization |
| `tenantId` | **No** | Usually no | `tenant_id` | Principal/Service |
| Unit price, total | **Never trusted from client** | Yes | Yes | PriceCatalog + business rule |
| `status` | No on create | Yes | `state` | Order state machine |
| `createdAt` | No | Yes as ISO-8601 | `created_at_ms` | Server clock |
| `@Version`/CAS | No on create | Can become an opaque ETag | KV metadata | Couchbase/persistence |
| `schema_version` | No | No | Yes | Storage migration |
| `internal_fraud_score` | No | No | Yes if policy permits | Internal risk service |
| TTL/expiry | Never arbitrary | Not by default | Expiry metadata | Data retention policy |

Decoupling models is not merely renaming fields. It is a defense against **unintended write privileges (mass assignment)** and protects long-term contracts.

## 3. Package Design and Dependency Direction

```text
com.example.shop.orders
├── api/
│   ├── OrderController.java
│   ├── OrderApiMapper.java
│   └── dto/
│       ├── CreateOrderRequest.java
│       ├── OrderResponse.java
│       ├── MoneyResponse.java
│       └── ShippingNotePatchRequest.java
├── application/
│   ├── OrderService.java
│   ├── PlaceOrderCommand.java
│   ├── OrderView.java
│   └── OrderStore.java
├── domain/
│   ├── Order.java
│   ├── OrderLine.java
│   └── OrderStatus.java
├── infrastructure/couchbase/
│   ├── OrderDocument.java
│   ├── CouchbaseOrderRepository.java
│   ├── CouchbaseOrderStore.java
│   └── OrderDocumentMapper.java
└── security/
    └── CurrentTenant.java
```

Two principles:

1. **API DTOs never import `OrderDocument` and never carry Couchbase annotations.** Repositories never accept `CreateOrderRequest` and never return `ResponseEntity`.
2. When using **port/adapter**, the `application` layer defines `OrderStore` to decouple data access; `infrastructure` implements it using Spring Data. Small modules may let the Service use `CouchbaseRepository` directly, though doing so couples the domain/service more tightly to persistence—make that choice intentionally.

Mappers also have **two distinct jobs**:

- `OrderApiMapper`: converts between HTTP DTOs and commands/views.
- `OrderDocumentMapper`: converts between domain/application models and Couchbase structures.

Never create one giant mapper holding `HttpServletRequest`, `Cluster`, and `@Document` to do everything.

## 4. API Request DTOs: Describing Only What Clients May Propose

### 4.1. Order Creation DTO and Validation

```java
package com.example.shop.orders.api.dto;

import java.util.List;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;

public record CreateOrderRequest(
        @NotBlank String customerId,
        @NotEmpty List<@Valid CreateLineRequest> lines
) {}

public record CreateLineRequest(
        @NotBlank String sku,
        @NotNull @Min(1) Integer quantity
) {}
```

Each `public record` in the example belongs in **its own Java file** in a real project. `@Valid` triggers cascade validation on list elements, requiring a compatible Bean Validation provider (such as Spring Boot's validation starter).

The DTO **intentionally omits** `tenantId`, `total`, `status`, `createdAt`, `expiry`, `version`, and `documentKey`. If clients send undeclared fields, establish an explicit policy to reject or ignore them **intentionally** at JSON binding time; never assume "omitting a field from the DTO" alone eliminates all security issues.

### 4.2. Request Is Syntax; Command Is Business Intent

```java
package com.example.shop.orders.application;

import java.util.List;

public record PlaceOrderCommand(
        String trustedTenantId,
        String customerId,
        List<RequestedLine> lines
) {
    public PlaceOrderCommand {
        lines = List.copyOf(lines);
    }
}

public record RequestedLine(String sku, int quantity) {}
```

`trustedTenantId` comes from the principal or an object whose tenant permission has already been verified by the application. Never pass a `tenantId` from the request body into the command and trust it. Commands have no `@RequestBody`, `@Field`, or SDK dependencies: the same use case can be invoked from HTTP, queue consumers, or scheduled jobs.

When business rules restrict reading/placing orders to specific customers, the application layer needs an **authorization port** rather than embedding permission checks in the Mapper:

```java
public interface OrderAccessPolicy {
    void assertMayPlace(String trustedTenantId, String customerId);
    void assertMayRead(String trustedTenantId, String customerId);
}
```

Implementations must bind actions to the **authenticated principal** or trusted context, not just compare two client-supplied strings. Internal jobs without an HTTP principal must run under an explicitly authorized actor/service identity.

### 4.3. API Mapper for Creation

```java
package com.example.shop.orders.api;

import com.example.shop.orders.api.dto.CreateOrderRequest;
import com.example.shop.orders.application.PlaceOrderCommand;
import com.example.shop.orders.application.RequestedLine;
import org.springframework.stereotype.Component;

@Component
public class OrderApiMapper {
    public PlaceOrderCommand toCommand(
            String trustedTenantId, CreateOrderRequest request) {

        return new PlaceOrderCommand(
                trustedTenantId,
                request.customerId().trim(),
                request.lines().stream()
                        .map(line -> new RequestedLine(
                                line.sku().trim(), line.quantity()))
                        .toList());
    }
}
```

This conversion function **does not** calculate prices, decide which SKUs a user may buy, or call repositories. Pricing, stock, status, line-count/volume limits, and `customerId` authorization belong in the Service/domain. The Mapper runs after HTTP validation, yet the Service must still enforce invariants because non-HTTP callers exist.

**Defensive copy:** `PlaceOrderCommand` uses `List.copyOf` so mutating the request list after mapping cannot alter the command structure. If elements were mutable objects, deep copying would be needed; `record RequestedLine` here holds immutable values.

## 5. Response DTO: A Display Contract Independent of Documents

```java
package com.example.shop.orders.api.dto;

import java.time.Instant;
import java.util.List;

public record MoneyResponse(String amount, String currency) {}

public record OrderLineResponse(
        String sku, int quantity, MoneyResponse unitPrice
) {}

public record OrderResponse(
        String id,
        String customerId,
        String status,
        MoneyResponse total,
        Instant createdAt,
        List<OrderLineResponse> lines
) {}
```

Each `public record` belongs in its own file. `amount` is a **clearly specified decimal string** to avoid precision loss in clients using floating-point types; this is an API choice, not a Couchbase requirement. Decimal numbers can be used if clients support them, provided monetary representation is consistent.

The application layer can provide a storage-independent read model:

```java
package com.example.shop.orders.application;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;

public record OrderView(
        String publicId,
        String customerId,
        String status,
        BigDecimal total,
        String currency,
        Instant createdAt,
        List<OrderLineView> lines
) {}

public record OrderLineView(
        String sku, int quantity, BigDecimal unitPrice
) {}
```

An outbound mapper:

```java
public OrderResponse toResponse(OrderView view) {
    var lines = view.lines().stream()
            .map(line -> new OrderLineResponse(
                    line.sku(),
                    line.quantity(),
                    new MoneyResponse(
                            line.unitPrice().toPlainString(),
                            view.currency())))
            .toList();

    return new OrderResponse(
            view.publicId(),
            view.customerId(),
            view.status(),
            new MoneyResponse(
                    view.total().toPlainString(), view.currency()),
            view.createdAt(),
            lines);
}
```

This method lives in `OrderApiMapper` with the required record imports. It is a pure transformation and **never queries Couchbase** to enrich fields. If you also need `customerName` from another system, the Service or read-model adapter should fetch or supply it; calling external APIs per order inside a mapper quickly causes N+1 requests.

### 5.1. Response DTOs Control Sensitive Data Exposure

Never return fields such as `tenant_id`, `internal_fraud_score`, CAS metadata, investigation notes, internal payment details, or schema version directly. Which fields are exposed is a **product/security contract** decision, not whatever getters `ObjectMapper` happens to discover on `OrderDocument`.

A dangerous approach:

```java
// DO NOT DO THIS: entity may expose new fields when schema changes.
@GetMapping("/{id}")
public OrderDocument get(@PathVariable String id) {
    return repository.findById(id).orElseThrow();
}
```

Replace it with an **allowlist of response fields** via `OrderResponse`. When persistence adds `fraudScore`, the DTO does not automatically emit a new JSON property.

## 6. Couchbase Document Model: Optimizing Storage Without Leaking to the API

### 6.1. Entity Mapping

```java
package com.example.shop.orders.infrastructure.couchbase;

import java.math.BigDecimal;
import java.util.List;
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

    @Field("schema_version")
    private Integer schemaVersion;

    @Field("tenant_id")
    private String tenantId;

    @Field("buyer_id")
    private String buyerId;

    @Field("public_id")
    private String publicId;

    @Field("state")
    private String state;

    @Field("total_amount")
    private BigDecimal totalAmount;

    private String currency;

    @Field("created_at_ms")
    private Long createdAtMillis;

    private List<StoredLine> lines;

    @Version
    private Long version;

    // No-arg constructor and getters/setters for mapper.
}

class StoredLine {
    private String sku;
    @Field("qty") private Integer quantity;
    @Field("price") private BigDecimal price;

    // No-arg constructor and getters/setters.
}
```

The document model knows storage metadata:

- `@Document`: entity managed by Spring Data Couchbase.
- `@Scope("sales")`, `@Collection("orders")`: keyspace when supported by your version; bucket is usually configured separately.
- `@Field("buyer_id")`: Java property is `buyerId`, JSON key is `buyer_id`. Hand-written SQL++ queries must use **JSON names**, never guess from Java names.
- `@Id`: document key; does not imply an `id` JSON field exists.
- `@Version`: CAS metadata for optimistic locking, not `schema_version`, and does not automatically reflect business ordering.
- `schemaVersion`: **document structure version** managed by the application for migrations; completely distinct from `@Version`.

Changing `@Field` alone does not migrate historical data. If older documents have `customer_id` while the new entity uses `buyer_id`, you need a migration or an adapter capable of reading both versions during transition.

### 6.2. Distinguishing Types of Versions

| Value | Purpose | Who updates it | Exposed directly? |
| --- | --- | --- | --- |
| API version `/api/v1` | HTTP client compatibility | API owner | Yes |
| `schema_version` in document | Know how to decode/migrate stored data | Persistence/migration owner | Not by default |
| CAS via `@Version` | Prevent lost updates on one document | Couchbase/Spring Data | Can map to an opaque ETag; never client-editable |
| Domain `revision` | Track event/order transitions | Domain owner | Depending on requirements |
| Spring Data/Couchbase SDK version | Library compatibility | Build/deployment | Not a field on the order |

In particular, **CAS is not a counter** for comparing "which order is newer" across different documents. Never set `schema_version = CAS` or manually run `version++` expecting optimistic locking to work properly.

### 6.3. Using Public IDs Independent of Internal Keys When Needed

```text
API public ID: ord_7b2a
KV document ID: order::store-01::7b2a
```

You can derive the key from the authenticated tenant + public ID using a **fixed, unambiguous convention**, or resolve the mapping via an index. If `publicId` requires a SQL++ lookup, evaluate secondary indexes and consistency. Never expose `order::<tenant>::...` keys in the API merely because the repository uses them.

Knowing a public ID also **does not grant permission to view the order**. Whether using KV or querying by ID, the service must verify tenant and authorization against actual data.

## 7. Persistence Mapper: A Separate Conversion Layer from the API Mapper

`OrderApiMapper` converts JSON-facing DTOs to/from commands and views. `OrderDocumentMapper` deals exclusively with Couchbase entities. Separating these two ensures renaming a JSON field or switching collections never forces the Controller to change.

Suppose the application layer constructs a validated, priced draft:

```java
package com.example.shop.orders.application;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;

public record PricedLine(
        String sku, int quantity, BigDecimal unitPrice
) {}

public record OrderDraft(
        String documentId,
        String publicId,
        String tenantId,
        String customerId,
        List<PricedLine> lines,
        BigDecimal total,
        String currency,
        Instant createdAt
) {
    public OrderDraft {
        lines = List.copyOf(lines);
    }
}
```

This is data **already normalized by the Service/domain**, not an object instantiated directly from request JSON. Only one place computes `total` from line items carrying verified unit prices.

Persistence mapper:

```java
package com.example.shop.orders.infrastructure.couchbase;

import java.time.Instant;
import com.example.shop.orders.application.OrderDraft;
import com.example.shop.orders.application.OrderView;
import com.example.shop.orders.application.OrderLineView;
import org.springframework.stereotype.Component;

@Component
public class OrderDocumentMapper {
    public OrderDocument toNewDocument(OrderDraft draft) {
        OrderDocument doc = new OrderDocument();
        doc.setId(draft.documentId());
        doc.setSchemaVersion(2);
        doc.setPublicId(draft.publicId());
        doc.setTenantId(draft.tenantId());
        doc.setBuyerId(draft.customerId());
        doc.setState("NEW");
        doc.setTotalAmount(draft.total());
        doc.setCurrency(draft.currency());
        doc.setCreatedAtMillis(draft.createdAt().toEpochMilli());

        doc.setLines(draft.lines().stream().map(line -> {
            StoredLine stored = new StoredLine();
            stored.setSku(line.sku());
            stored.setQuantity(line.quantity());
            stored.setPrice(line.unitPrice());
            return stored;
        }).toList());

        // Do not manually set CAS/@Version for a new document.
        return doc;
    }

    public OrderView toView(OrderDocument doc) {
        var lines = doc.getLines().stream()
                .map(line -> new OrderLineView(
                        line.getSku(),
                        line.getQuantity(),
                        line.getPrice()))
                .toList();

        return new OrderView(
                doc.getPublicId(),
                doc.getBuyerId(),
                doc.getState(),
                doc.getTotalAmount(),
                doc.getCurrency(),
                Instant.ofEpochMilli(doc.getCreatedAtMillis()),
                lines);
    }
}
```

In real code, `OrderDocument`/`StoredLine` need constructors/getters/setters compatible with your converter, plus imports for the application records. `OrderView` contains no `schemaVersion`, bucket name, or CAS. This mapper **does not check tenant permissions**: it receives only documents already filtered by the Service/adapter. Never turn a Mapper into a place that makes network calls or holds a mutable document cache.

### 7.1. Rules During Data Conversion

| Conversion | What to guard against |
| --- | --- |
| `Instant → Long epoch millis` | **Milliseconds** unit, never confuse with seconds |
| `BigDecimal → Couchbase JSON number` | Never route through `double` before writing; test precision and scale |
| `Long epoch millis → Instant` | Null/missing policy when reading legacy documents |
| `StoredLine.qty → OrderLineView.quantity` | Field alias mapping; never turn null quantity into 0 arbitrarily |
| `state → API status` | Controlled enum/alias mapping; never silently allow unknown states |
| `buyer_id → customerId` | API independent of storage JSON names |
| `@Version` | Never copy arbitrarily from API into document CAS |
| `schema_version` | Verify version support; never leak over HTTP |

**Monetary precision:** `BigDecimal` avoids binary representation errors in Java arithmetic, but when storing/reading JSON numbers, verify that your transcoder and clients do not convert through `double`. For strict requirements, store **integer minor units** (`amountMinor`) plus currency/scale—a storage schema choice you can change without altering the API `amount` response.

### 7.2. Mappers Must Never Silently Patch Corrupted Data

When encountering a legacy document missing `currency`, there are three deliberate options:

1. **Apply a valid default** if there is proof all legacy documents used `VND` and the migration plan allows it.
2. **Route through a legacy version decoder** with tested compatibility logic.
3. **Reject/flag the data error** for migration handling instead of returning an API amount with a missing currency.

Never write `catch (Exception) { return emptyOrder(); }` inside a mapper. That hides schema errors and causes clients to act on false data.

## 8. Service and Repository: A Bidirectional Flow Example

The application layer does not need to know `@Field("buyer_id")` or collection `orders`. It needs only a load/store interface:

```java
package com.example.shop.orders.application;

import java.util.Optional;

public interface OrderStore {
    OrderView insert(OrderDraft draft);
    Optional<OrderView> findByPublicId(
            String trustedTenantId, String publicId);
}
```

### 8.1. Service Decides Business Logic, Not JSON Fields

```java
package com.example.shop.orders.application;

import java.math.BigDecimal;
import java.time.Clock;
import java.util.List;
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class OrderService {
    private final OrderStore orders;
    private final PriceCatalog prices;
    private final OrderAccessPolicy accessPolicy;
    private final Clock clock;

    public OrderService(
            OrderStore orders, PriceCatalog prices,
            OrderAccessPolicy accessPolicy, Clock clock) {
        this.orders = orders;
        this.prices = prices;
        this.accessPolicy = accessPolicy;
        this.clock = clock;
    }

    public OrderView place(PlaceOrderCommand command) {
        if (command == null
                || command.trustedTenantId() == null
                || command.trustedTenantId().isBlank()
                || command.customerId() == null
                || command.customerId().isBlank()
                || command.lines() == null
                || command.lines().isEmpty()
                || command.lines().size() > 100) {
            throw new IllegalArgumentException("Invalid order creation command");
        }

        accessPolicy.assertMayPlace(
                command.trustedTenantId(), command.customerId());
        List<PricedLine> lines = command.lines().stream()
                .map(line -> {
                    if (line.sku() == null || line.sku().isBlank()
                            || line.quantity() < 1) {
                        throw new IllegalArgumentException("Invalid order line");
                    }
                    BigDecimal price =
                            prices.currentPrice(line.sku().trim(), "VND");
                    if (price == null || price.signum() < 0) {
                        throw new IllegalStateException("Invalid price");
                    }
                    return new PricedLine(
                            line.sku().trim(), line.quantity(), price);
                })
                .toList();

        BigDecimal total = lines.stream()
                .map(line -> line.unitPrice()
                        .multiply(BigDecimal.valueOf(line.quantity())))
                .reduce(BigDecimal.ZERO, BigDecimal::add);

        String publicId = "ord_" + UUID.randomUUID();
        String documentId = "order::"
                + command.trustedTenantId() + "::" + publicId;

        OrderDraft draft = new OrderDraft(
                documentId,
                publicId,
                command.trustedTenantId(),
                command.customerId().trim(),
                lines,
                total,
                "VND",
                clock.instant());

        return orders.insert(draft);
    }

    public OrderView get(
            String trustedTenantId, String publicId) {
        if (trustedTenantId == null || trustedTenantId.isBlank()
                || publicId == null || publicId.isBlank()) {
            throw new IllegalArgumentException("Invalid Tenant/ID");
        }
        OrderView view = orders.findByPublicId(trustedTenantId, publicId)
                .orElseThrow(OrderNotFoundException::new);
        accessPolicy.assertMayRead(trustedTenantId, view.customerId());
        return view;
    }
}
```

The example assumes `PriceCatalog` is an application port with signature `BigDecimal currentPrice(String sku, String currency)` and `OrderNotFoundException` is an application-defined business exception. `OrderAccessPolicy` enforces principal-based permissions on both **create** and **read**, not merely checking the tenant in the KV key. `Clock` is configured as a bean or passed directly in unit tests.

Idempotency policy also requires attention: two POST retries after a timeout can generate two different UUIDs/orders. If the use case requires an exactly-once *effect*, use a stable `idempotencyKey`, a receipt record, and insert-only semantics in the store; never assume UUID alone suffices.

### 8.2. Storage Adapter Knows Only Couchbase

```java
package com.example.shop.orders.infrastructure.couchbase;

import com.example.shop.orders.application.*;
import java.util.Optional;
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.stereotype.Repository;

interface SpringOrderRepository
        extends CouchbaseRepository<OrderDocument, String> {
}

@Repository
public class CouchbaseOrderStore implements OrderStore {
    private final SpringOrderRepository repository;
    private final OrderDocumentMapper mapper;

    public CouchbaseOrderStore(
            SpringOrderRepository repository,
            OrderDocumentMapper mapper) {
        this.repository = repository;
        this.mapper = mapper;
    }

    @Override
    public OrderView insert(OrderDraft draft) {
        OrderDocument doc = mapper.toNewDocument(draft);
        // Minimal version: save with a newly generated ID and null @Version.
        // If the contract requires strict insert-only, use adapter/template insertById
        // and handle DocumentExists instead of treating save as the sole uniqueness check.
        return mapper.toView(repository.save(doc));
    }

    @Override
    public Optional<OrderView> findByPublicId(
            String trustedTenantId, String publicId) {
        String documentId =
                "order::" + trustedTenantId + "::" + publicId;
        return repository.findById(documentId)
                .filter(doc -> trustedTenantId.equals(doc.getTenantId()))
                .map(mapper::toView);
    }
}
```

Both `SpringOrderRepository` and `CouchbaseOrderStore` belong in **separate files** if `CouchbaseOrderStore` is `public`. With server-generated `publicId` values, key-building rules must match between create and get, and clients must not inject arbitrary characters to escape the expected namespace. Always validate `publicId` format when synthesizing keys.

**Security note:** Scoping keys by tenant prevents some accidental accesses, but it does not replace **per-order** authorization. In systems where users may only view their own orders, check `customerId`/principal ownership in addition to tenant. Never return a document just because someone guessed a valid `publicId` belonging to another user in the same tenant.

### 8.3. Why Does the Adapter Not Return `OrderDocument` Directly?

If the port returned `OrderDocument`, the application layer would know `schemaVersion`, `@Version`, JSON aliases, and converter quirks. Migrating from Couchbase to another store or splitting one document into multiple documents would impact the service. `OrderView` or a domain model keeps `get` signatures stable. In exchange, the adapter performs mapping—a small cost compared to the payoff when schemas evolve frequently.

## 9. Controller: Simply Connecting HTTP and Use Cases

```java
package com.example.shop.orders.api;

import com.example.shop.orders.api.dto.*;
import com.example.shop.orders.application.OrderService;
import com.example.shop.orders.security.CurrentTenant;
import jakarta.validation.Valid;
import java.net.URI;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/v1/orders")
public class OrderController {
    private final OrderService service;
    private final OrderApiMapper mapper;
    private final CurrentTenant tenant;

    public OrderController(
            OrderService service,
            OrderApiMapper mapper,
            CurrentTenant tenant) {
        this.service = service;
        this.mapper = mapper;
        this.tenant = tenant;
    }

    @PostMapping
    public ResponseEntity<OrderResponse> create(
            @Valid @RequestBody CreateOrderRequest request) {
        var result = service.place(
                mapper.toCommand(tenant.requireTenantId(), request));

        return ResponseEntity.created(
                URI.create("/api/v1/orders/" + result.publicId()))
                .body(mapper.toResponse(result));
    }

    @GetMapping("/{publicId}")
    public OrderResponse get(@PathVariable String publicId) {
        return mapper.toResponse(
                service.get(tenant.requireTenantId(), publicId));
    }
}
```

In a real project, `CurrentTenant` extracts the tenant from an authenticated principal and verifies permissions; never trust a client-supplied `X-Tenant-Id` header directly. The Controller never imports `OrderDocument`, `Cluster`, `QueryCriteria`, or `JsonObject`. When storage field names change, endpoints and JSON contracts stay intact.

Controller advice maps errors to HTTP statuses—for example, `400` for invalid requests, `404` for missing/unauthorized orders per anti-enumeration policy, and `409` for CAS or state-transition conflicts. Never expose bucket names, internal CAS values, SQL++ queries, or stack traces in `ProblemDetail`.

## 10. PATCH: Distinguishing Absent Fields, `null`, and Real Values

`PUT` typically expresses full replacement, whereas `PATCH` expresses partial updates. Never use `@RequestBody OrderDocument` with `save` for PATCH:

```json
{"shippingNote": "Deliver before 5 PM"}
```

When deserializing into a fresh entity, omitted fields become `null` or default values. Saving that entity risks wiping `total_amount`, `tenant_id`, and lines, or overwriting newer values. Worse, clients could attempt to send unauthorized `schema_version` or `state` values.

### 10.1. Designing Three Change States

Suppose business rules allow:

- **Key `shippingNote` absent**: leave unchanged.
- **Key `shippingNote` set to `null`**: clear the note (if authorized).
- **Key `shippingNote` set to a string**: set a new note; empty strings may be rejected per contract.

A command model separating all three meanings:

```java
public sealed interface ShippingNoteChange
        permits ShippingNoteChange.Unchanged,
                ShippingNoteChange.Clear,
                ShippingNoteChange.SetValue {

    record Unchanged() implements ShippingNoteChange {}
    record Clear() implements ShippingNoteChange {}
    record SetValue(String value) implements ShippingNoteChange {}
}
```

An API parser using `JsonNode` to distinguish **absent** from **explicit null**:

```java
import com.fasterxml.jackson.databind.JsonNode;

public ShippingNoteChange parsePatch(JsonNode body) {
    if (body == null || !body.isObject()) {
        throw new IllegalArgumentException("PATCH body must be an object");
    }
    // Field allowlist check: body may contain only shippingNote,
    // preventing clients from modifying tenant, total, status, or schemaVersion.
    var fields = body.fieldNames();
    while (fields.hasNext()) {
        if (!"shippingNote".equals(fields.next())) {
            throw new IllegalArgumentException("PATCH field not allowed");
        }
    }
    if (!body.has("shippingNote")) {
        return new ShippingNoteChange.Unchanged();
    }
    JsonNode value = body.get("shippingNote");
    if (value.isNull()) {
        return new ShippingNoteChange.Clear();
    }
    if (!value.isTextual() || value.asText().isBlank()
            || value.asText().length() > 500) {
        throw new IllegalArgumentException("Invalid shipping note");
    }
    return new ShippingNoteChange.SetValue(value.asText().trim());
}
```

Using Jackson `JsonNode` in the API layer is **intentional** to inspect presence. In a real project, place the parser in a dedicated conversion class and return consistent API errors. `JsonNode.has("shippingNote")` returns true even when the value is JSON null—that is the key difference from a regular nullable `String shippingNote`.

### 10.2. Service Decides Transitions, Not the Mapper

Example:

```java
public OrderView changeShippingNote(
        String trustedTenantId,
        String publicId,
        ShippingNoteChange change,
        String expectedEtag) {

    if (change instanceof ShippingNoteChange.Unchanged) {
        return store.getView(trustedTenantId, publicId); // Separate read path.
    }
    // May forbid editing the note once SHIPPED.
    // The store must read state, verify tenant ownership, and write with CAS.
    return store.changeShippingNote(
            trustedTenantId, publicId, change, expectedEtag);
}
```

`store.getView` and `store.changeShippingNote` are **illustrative extended port methods**; they were not in the minimal `OrderStore` interface in section 8 and must be added when implementing PATCH. The Store must not blindly allow every change: Service/domain define rules, and persistence enforces CAS. If an `Unchanged` command must still validate `If-Match` per contract, enforce that policy rather than returning early as shown here.

### 10.3. Why Couchbase SQL++ `NULL` and `MISSING` Still Matter

In Couchbase, a document can contain:

```json
{"shipping_note": null}
```

or **lack the `shipping_note` field entirely**. They differ in SQL++: `IS NULL` vs. `IS MISSING`. The API layer can choose whether `Clear` always **removes the key** (`MISSING`) or stores JSON `null`, but the contract and migrations must document it clearly. Do not assume a `null` Java field always serializes to JSON `null`—that depends on your actual mapping/serialization configuration.

An important test is reading the raw document via SDK to verify PATCH did not accidentally erase other fields. If using sub-document `mutateIn` to replace a single path, writes still require CAS conditions whenever a state machine or multi-field invariant is involved.

## 11. Evolving Couchbase Structures Without Breaking the API

This is the biggest reason to separate DTOs from documents: **a change in how data is stored is not necessarily a business change clients need to know about**.

Suppose initial storage (schema version 1) looks like:

```json
{
  "tenant_id": "store-01",
  "customer_id": "customer-42",
  "status": "PAID",
  "total": 250000,
  "created_at_ms": 1795595400000
}
```

After storage optimization (schema version 2):

```json
{
  "schema_version": 2,
  "tenant_id": "store-01",
  "buyer_id": "customer-42",
  "state": "PAID",
  "total_amount": 250000,
  "currency": "VND",
  "created_at_ms": 1795595400000
}
```

The API can still keep:

```json
{
  "customerId": "customer-42",
  "status": "PAID",
  "total": { "amount": "250000", "currency": "VND" }
}
```

In practice, renaming `status` to `state` may require updating indexes, SQL++ queries, and document converters. Yet it **does not force** changing the `GET /api/v1/orders/{id}` path, the `status` field in responses, or client SDKs.

### 11.1. Expand → Migrate → Contract

| Phase | Action | Acceptance criteria |
| --- | --- | --- |
| **0. Audit** | Inventory document versions, missing/null fields, active queries/indexes | Know V1/V2 ratios and all dependencies |
| **1. Expand reader** | Adapter reads both V1 and V2, mapping both to the same `OrderView` | Fixtures of both versions yield identical API output |
| **2. Upgrade writer** | New writers produce V2; updates on V1 follow migrate-on-write or safe update policy | No hybrid documents missing required fields |
| **3. Backfill** | Run paginated job with CAS/bounded retries and progress metrics | V1 count drops steadily without overwriting newer mutations |
| **4. Index/query cutover** | Create indexes on new fields; migrate queries in controlled steps with `EXPLAIN` | Queries return accurate results within latency target |
| **5. Contract** | After all readers/writers upgrade, drop legacy field support and old indexes | Zero clients/jobs reading or writing V1 |

**Never** change `@Field("customer_id")` to `@Field("buyer_id")` and assume existing documents migrate automatically. Annotations only tell the converter **which key to read/write from deployment onward**; they do not rewrite historical JSON.

### 11.2. When Reading V1/V2 Concurrently, Use an Explicit Version Adapter

When handling raw JSON from the SDK, you can define a decoder:

```java
public final class OrderStorageDecoder {
    public OrderView decode(String publicId, JsonObject body) {
        Integer version = body.getInt("schema_version");

        if (version == null || version == 1) {
            // Apply an explicit policy for legacy data missing currency.
            return decodeV1(publicId, body);
        }
        if (version == 2) {
            return decodeV2(publicId, body);
        }
        throw new UnsupportedSchemaVersionException(version);
    }
}
```

`decodeV1` and `decodeV2` are **illustrative methods you must implement and test**; they are not Couchbase APIs. `JsonObject` comes from `com.couchbase.client.java.json`. Because V1 lacks `currency`, default to `VND` only if business evidence confirms all legacy records actually used that currency; otherwise, flag an error or migrate using auxiliary data.

A SQL++ projection can assist during the transition:

```sql
SELECT META(o).id AS documentKey,
       IFMISSINGORNULL(o.buyer_id, o.customer_id) AS customerId,
       IFMISSINGORNULL(o.state, o.status) AS status,
       IFMISSINGORNULL(o.total_amount, o.total) AS amount
FROM `shop`.`sales`.`orders` AS o
WHERE o.tenant_id = $tenantId;
```

`IFMISSINGORNULL(a,b)` falls back to `b` when `a` is `NULL` or `MISSING`. It is **not** equivalent to "prefer V2 field when present even if its null value carries business meaning." If `null` is a meaningful state to preserve, use an explicit presence check such as `CASE WHEN o.buyer_id IS MISSING THEN o.customer_id ELSE o.buyer_id END`. Every fallback rule needs unit/integration tests covering missing fields, null fields, and empty fields.

**Spring Data warning:** the SQL++ projection above returns custom columns—**do not assume** Spring Data `@Query` on a repository will automatically assemble an arbitrary complex DTO the way it maps full entities. Use projection APIs verified in your version, or an SDK/query adapter with an explicit result mapper; when returning full entities, check the `#{#n1ql.selectEntity}` macro and entity mapper metadata.

### 11.3. Backfills Must Respect CAS, TTL, and Ownership

For each document to migrate:

1. Read the document, schema version, and CAS via KV.
2. If already V2, **skip** so the job is safe to re-run.
3. Transform data without guessing tenants, order states, or amounts based on unverified assumptions.
4. Perform `replace` with the **observed CAS**; on CAS mismatch, re-read and evaluate against fresh data rather than overwriting.
5. Preserve expiry if the document has a TTL and retention policy requires it.
6. Emit metrics for migrated/failed/conflicted documents, with checkpointing and a rollback plan.

Java SDK illustration:

```java
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.GetResult;
import com.couchbase.client.java.json.JsonObject;
import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;

public boolean upgradeOne(Collection collection, String documentId) {
    GetResult result = collection.get(documentId);
    JsonObject body = result.contentAsObject();

    Integer version = body.getInt("schema_version");
    if (version != null && version >= 2) {
        return false;
    }
    if (!body.containsKey("customer_id")
            || !body.containsKey("status")
            || !body.containsKey("total")) {
        throw new InvalidLegacyDocumentException(documentId);
    }

    // Safe only if the V1=VND currency rule has been verified.
    body.put("buyer_id", body.getString("customer_id"));
    body.put("state", body.getString("status"));
    body.put("total_amount", body.get("total"));
    body.put("currency", "VND");
    body.put("schema_version", 2);

    // During transition, old fields can be retained for legacy readers.
    // Remove legacy keys only after all old readers/writers are retired.
    collection.replace(
            documentId,
            body,
            replaceOptions().cas(result.cas()).preserveExpiry(true));
    return true;
}
```

**Critical caveat:** `preserveExpiry(true)` on replace requires Couchbase Server **7.0+**; on older servers, fetch expiry and re-apply it using supported APIs. The snippet above illustrates **a single attempt**—it lacks CAS retry loops, pagination, index scanning, backoff, and ownership checks. Never run it blindly in production; jobs require dry runs, rate limits, monitoring, and broad data sampling. If legacy JSON money types do not cleanly convert to the new schema, never coerce through `double`.

### 11.4. When Is API v2 Needed?

Renaming `customer_id → buyer_id` in storage **does not** force API v2. However, if business logic changes `total` from "pre-tax price" to "tax-included price," or changes what `status` means to clients, that is a **semantic contract** change requiring versioning/feature negotiation and client migration.

In short: **API version reflects changes to the consumer contract; schema version reflects changes to internal storage representation.** Do not couple their version numbers together.

## 12. List Queries: Returning Full Entities Is Not Always Free

An order list screen needs only ID, status, total, and creation timestamp; order details need line items. Fetching the entire `OrderDocument` for every row in a listing wastes bandwidth and converter time unnecessarily.

### 12.1. Read Model for Listings

```java
package com.example.shop.orders.application;

import java.math.BigDecimal;
import java.time.Instant;

public record OrderSummary(
        String publicId,
        String status,
        BigDecimal total,
        String currency,
        Instant createdAt
) {}
```

The API layer can have its own `OrderSummaryResponse`, instead of adding an `includeLines=false` flag to the entity and conditionally serializing it. The API mapper determines the response shape, while the query adapter returns only the fields it actually projected.

### 12.2. SDK Projection with Explicit Mapping

```sql
SELECT o.public_id AS publicId,
       o.state AS status,
       o.total_amount AS totalAmount,
       o.currency AS currency,
       o.created_at_ms AS createdAtMillis
FROM `shop`.`sales`.`orders` AS o
WHERE o.tenant_id = $tenantId
  AND o.state = $status
ORDER BY o.created_at_ms DESC, META(o).id DESC
LIMIT $limit;
```

With Couchbase Java SDK 3.x, an adapter can use:

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import static com.couchbase.client.java.query.QueryOptions.queryOptions;

String sql = """
    SELECT o.public_id AS publicId, o.state AS status,
           o.total_amount AS totalAmount, o.currency AS currency,
           o.created_at_ms AS createdAtMillis
    FROM `shop`.`sales`.`orders` AS o
    WHERE o.tenant_id = $tenantId AND o.state = $status
    ORDER BY o.created_at_ms DESC, META(o).id DESC
    LIMIT $limit
    """;

JsonObject params = JsonObject.create()
        .put("tenantId", trustedTenantId)
        .put("status", "PAID")
        .put("limit", 20);

var rows = cluster.query(sql,
        queryOptions().parameters(params).readonly(true))
        .rowsAsObject();

var summaries = rows.stream()
        .map(row -> new OrderSummary(
                row.getString("publicId"),
                row.getString("status"),
                row.getBigDecimal("totalAmount"),
                row.getString("currency"),
                java.time.Instant.ofEpochMilli(
                        row.getLong("createdAtMillis"))))
        .toList();
```

This is an **SDK projection**, not Spring Data entity mapping. `rowsAsObject()` returns `JsonObject`; converting to `OrderSummary` is the **read adapter's** job and must guard against missing/null values and actual numeric types. `getBigDecimal` depends on the `JsonObject` version; if your pinned SDK lacks that method, use the supported `JsonNumber`/numeric conversion without routing through `double` when exact precision is required.

The API layer still converts `OrderSummary` into a stable JSON response. Rather than returning `JsonObject` directly, the application explicitly controls which fields appear. If the API needs `Page`, the count query must apply the exact same filter (and tenant) without `LIMIT/OFFSET`; account for semantics when data changes between the two queries.

### 12.3. Keep Queries in the Data Adapter, Never Embedded in the Controller

With Spring Data, you can choose:

- **Derived repositories** for stable predicates like `findByTenantIdAndState`.
- **`CouchbaseTemplate` + `QueryCriteria`** for optional filters.
- **`@Query`** for explicit SQL++ and `#{#n1ql.selectEntity}`/`#{#n1ql.filter}` macros when full entities are needed.
- **Java SDK SQL++** for projections and advanced options, inside a dedicated adapter.

Never force every query into a 30-field `OrderDocument` just to reuse one mapper, and never let the Controller assemble `SELECT` strings. If a storage field is renamed, only the data adapter, queries, and indexes are directly affected.

### 12.4. Indexes Follow JSON Fields, Not API DTOs

For V2's `tenant_id`, `state`, and `created_at_ms`, a candidate index:

```sql
CREATE INDEX ix_orders_tenant_state_time
ON `shop`.`sales`.`orders`(
    tenant_id, state, created_at_ms DESC
);
```

It does **not** use API names like `status` or `createdAt`. While V1 and V2 coexist, V1 compatibility queries may need separate indexes or a migration plan. Inspect `EXPLAIN` on actual SQL++ after changing fields, rather than stopping once Java compiles.

## 13. Where Do CAS, ETag, and TTL Sit on the Storage/API Boundary?

### 13.1. CAS Is for Concurrency; the API Can Expose an Opaque ETag

Couchbase assigns a CAS value to every document version. Spring Data Couchbase maps CAS via `@Version`; the direct SDK provides `GetResult.cas()` and `replaceOptions().cas(...)`. If clients need **optimistic concurrency** on `PATCH`, design an `If-Match`/ETag mechanism or equivalent token in the API.

```http
GET /api/v1/orders/ord_7b2a
ETag: "rev-opaque-a1b2"
```

```http
PATCH /api/v1/orders/ord_7b2a/shipping-note
If-Match: "rev-opaque-a1b2"
Content-Type: application/json

{"shippingNote": "Deliver before 5 PM"}
```

**Proper design:**

1. The ETag is a **server-issued token**, never a client-chosen value.
2. The persistence adapter validates the token against the current record before writing, and uses CAS to block concurrent updates on the server.
3. If the token is stale, return `412 Precondition Failed` for failed `If-Match` per HTTP contracts; if `If-Match` is omitted when required by the API, return `428 Precondition Required`.
4. For other business conflicts (e.g., an already-shipped order cannot be edited), `409 Conflict` is appropriate.
5. The token must bind to the right **resource representation** and change whenever the underlying record updates; an ETag derived from version/CAS should be treated as opaque, not as a business sequence number.

The string `"rev-opaque-a1b2"` is illustrative. If encoding CAS into an ETag, ensure symmetric encode/decode, never treat an arbitrary CAS as access permission, and test behavior when the document changes between read and write. Checking ETag only in the Service without passing CAS in the mutation still leaves a race window.

### 13.2. `@Version` Differs from `schema_version`

```java
@Version
private Long version; // Couchbase CAS metadata.

@Field("schema_version")
private Integer schemaVersion; // Application-managed schema version.
```

When migrating V1 → V2, `schemaVersion` advances per schema policy; CAS also changes because a mutation occurred, yet they **do not** increment in lockstep. Never copy `expectedVersion` from HTTP directly into `@Version` without proper precondition verification.

### 13.3. TTL/Expiry Should Not Be Exposed as an Arbitrary API Field

Couchbase supports document expiration. Sessions might expire after 30 minutes, while orders follow a different retention policy. API callers should not send `expirySeconds` to dictate which documents self-delete. Application/retention policies determine lifetimes; the persistence adapter sets expiry via the SDK/Template.

SDK example when **updating** a document that already has a TTL:

```java
import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;

var found = collection.get(documentId);
var body = found.contentAsObject();
body.put("shipping_note", "Deliver before 5 PM");
collection.replace(
        documentId,
        body,
        replaceOptions()
                .cas(found.cas())
                .preserveExpiry(true));
```

`preserveExpiry(true)` requires Couchbase Server **7.0+**. On older versions, read the expiry (e.g., `getOptions().withExpiry(true)`) and re-apply it via the SDK. Otherwise, mutations can unintentionally reset expiry. Even though DTOs omit expiry, persistence tests must verify actual retention across create/update/migrate operations.

### 13.4. Read-After-Write and Search Listings

`GET` by document key usually uses KV, while `GET /orders?status=PAID` may use SQL++/secondary indexes. A successful mutation does not guarantee a SQL++ query using default scan consistency sees it immediately.

- When SQL++ requires read-your-writes, select the appropriate scan consistency (`REQUEST_PLUS` or mutation-state per API/version) and measure latency.
- With asynchronous projections, even strong scan consistency on **source indexes** does not mean the projection worker has processed the event yet.
- The API layer should document consistency expectations for search screens rather than mistaking convergence lag for a DTO mapper bug.
- Returning the command result after `POST` lets the client see the newly created state right away without immediately hitting an un-converged search query.

Consistency settings are use-case decisions, not reasons for `OrderResponse` to know about the Couchbase Query Service.

## 14. Validation, Authorization, and Data Protection Across Multiple Models

Separating DTOs does not automatically guarantee security. You must define **who controls which fields** at every boundary.

| Entry point | Checks required | Owner |
| --- | --- | --- |
| JSON request | Type correctness, payload size bounds, `@Valid` constraints | API/controller |
| `PlaceOrderCommand` | Trusted tenant, quantities, prices, and customer permissions | Application Service |
| `Order` domain | Valid state transitions, totals, quantity invariants | Domain |
| `OrderStore` | No cross-tenant writes, valid IDs, insert-only/CAS | Persistence adapter |
| `OrderDocument` | Schema version, JSON aliases, keyspace, TTL | Persistence + migration |
| `OrderResponse` | Field allowlist, money/time formatting, zero internal leaks | API mapper |
| Read projection | Tenant scope, field policy, index/consistency | Query adapter |

### 14.1. Mass Assignment: Never Bind Client Input to Storage Entities

Malicious request example:

```json
{
  "customerId": "customer-42",
  "lines": [{"sku":"SKU-42","quantity":2}],
  "tenantId": "another-tenant",
  "state": "PAID",
  "totalAmount": 1,
  "schemaVersion": 99,
  "version": 0
}
```

If the controller binds directly into an `OrderDocument` with setters and persists it, callers can attempt to forge tenants, statuses, prices, schema versions, or concurrency tokens. **Allowlisted request DTOs**, business validation, and storage adapter methods accepting only validated commands mitigate this risk.

In real systems, decide between `FAIL_ON_UNKNOWN_PROPERTIES` or an equivalent error strategy per API policy, and write contract tests confirming whether unknown fields are **rejected** or **ignored**. Never assume every Jackson configuration rejects unknown properties by default.

### 14.2. Multi-Tenant: Keys Do Not Equal Authorization

Suppose two users both belong to `store-01`, and only one is allowed to view orders with `customerId=customer-42`. An adapter filtering only by tenant is **insufficient** for that rule. The Service/authorization port must verify:

```text
authenticated principal
   └── authorized for tenant store-01?
         └── authorized for this specific order/customer?
               └── authorized to perform this command?
```

Returning the same `404 Not Found` for nonexistent IDs and unauthorized IDs can reduce resource enumeration if that matches API policy. For administrative actions, `403` with auditing may be appropriate. That is a security contract decision, not determined by mapper class names.

Never run a SQL++ query like `WHERE public_id = $id` without a tenant predicate if multiple tenants share a collection. On KV access, validate both key namespace **and** authorization after reading. Never expose raw keys, CAS, or `_class` in error responses.

### 14.3. Never Let Mappers Make Business Decisions

The following **are not mapping**:

- `unitPrice = requestedUnitPrice` taken from client JSON.
- `if (total == null) total = 0` inside a mapper "to let it pass."
- `if (state == "PAID") ship()` while merely converting a document into a view.
- Calling `PaymentGateway` or `PriceCatalog` inside `toResponse`.
- Swallowing schema errors and returning `status="NEW"` "so the UI keeps working."

Mappers should be **pure, deterministic functions** testable without starting Couchbase; Service/domain decide prices, permissions, and transitions.

### 14.4. Error Contracts Must Also Be Storage-Independent

Never send raw SDK `CasMismatchException` details or collection names to clients. An API can standardize errors:

```json
{
  "type": "https://example.invalid/problems/order-conflict",
  "title": "Order conflict",
  "status": 409,
  "detail": "Order has changed; please reload before updating."
}
```

For invalid `If-Match`, return HTTP 412. For missing or unauthorized resources, return 404 per policy. Domain error codes stay stable even if persistence switches from repositories to the SDK or changes exception classes.

## 15. Reactive: Model Separation Stays the Same; Execution Changes

A WebFlux application using `ReactiveCouchbaseRepository`, `ReactiveCouchbaseTemplate`, or `cluster.reactive()` still needs the same four roles: request DTO, command, domain/view, and persistence document.

```mermaid
flowchart LR
    A["WebFlux Controller: Mono<OrderResponse>"]
    B["Application Service: Mono<OrderView>"]
    C["Reactive OrderStore"]
    D["Reactive Couchbase API"]
    A --> B --> C --> D
    D -. "Mono<OrderDocument>/raw row" .-> C
    C -. "Mono<OrderView>" .-> B
    B -. "map(apiMapper::toResponse)" .-> A
```

Example read path:

```java
@GetMapping("/{publicId}")
public Mono<OrderResponse> get(@PathVariable String publicId) {
    String trustedTenant = currentTenant.requireTenantId();
    return reactiveOrderService.get(trustedTenant, publicId)
            .map(apiMapper::toResponse);
}
```

Here `reactiveOrderService.get` must genuinely use a reactive data adapter—never:

```java
// DO NOT DO THIS: blocking call before creating the publisher.
return Mono.just(blockingOrderService.get(tenant, publicId));
```

If the mapper only instantiates Java objects with no I/O, `.map(apiMapper::toResponse)` fits cleanly; there is no need for a "reactive mapper" just to call `Mono.just`. For query builders or mutable `JsonObject` instances, create a **fresh instance per subscription** when needed (e.g., `Mono.defer(() -> ...)`), never sharing a mutable `Query` or request object.

### 15.1. Asynchronous Results Share the Same Security Contract

In WebFlux, tenant/principal info may live in the Reactor context rather than a standard `ThreadLocal`. Resolve the tenant properly within the reactive context before passing it to the Service. Never assume a `ThreadLocal` follows a single request across threads.

CAS and mapping errors should flow through `onErrorMap`/exception handlers properly—never swallow errors with `onErrorReturn(emptyOrder)` causing the API to return bogus data. Never call `.block()` on a request pipeline to reuse a blocking repository.

## 16. Testing Along Each Boundary

Tests should prove not only that "the API returns the right JSON today," but also that **storage schemas can change while the API contract remains unchanged**.

| Test type | Fixtures/inputs | Mandatory assertions | Needs real Couchbase? |
| --- | --- | --- | :---: |
| **API mapper unit** | `OrderView` with money, time, line items | `OrderResponse` formatted accurately, no metadata leaked | No |
| **Request validation** | Missing SKU/quantity, unknown fields | 400 or published policy, no document written | No |
| **Service unit** | Command and fake `PriceCatalog` | Ignores client price/tenant, correct total, fixed Clock | No |
| **Persistence mapper unit** | Fake V2 `OrderDocument` | Aliases/createdAt/amount mapped accurately | No |
| **Legacy decoder unit** | JSON V1, V2, NULL/MISSING | Yields identical `OrderView`; unsupported version fails | No |
| **Repository integration** | Real JSON docs, CAS, field aliases | `@Id`, `@Version`, `@Field` work end-to-end | **Yes** |
| **Projection query integration** | Multiple tenants and statuses | Exact ID set returned, no extra unprojected fields | **Yes** |
| **PATCH integration** | Docs containing internal fields | Only `shipping_note` changes; total/tenant preserved; CAS enforced | **Yes** |
| **Migration integration** | Mixed V1/V2 docs with expiry | Idempotent backfill, zero field loss, TTL preserved | **Yes** |
| **Contract snapshot** | API responses before/after migration | Identical JSON schema and semantics | HTTP server (can use fake store) |
| **Read-after-write** | KV write then query | Matches required scan consistency | **Yes** |
| **Reactive** | Publishers with fake/reactive store | Proper mapping, errors, and auth after subscribe | Depends on test tier |

### 16.1. Output Mapper Unit Test

Assuming `OrderApiMapper apiMapper` is instantiated:

```java
import static org.assertj.core.api.Assertions.assertThat;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import org.junit.jupiter.api.Test;

@Test
void mapsApplicationViewWithoutStorageMetadata() {
    OrderView view = new OrderView(
            "ord_7b2a",
            "customer-42",
            "PAID",
            new BigDecimal("250000"),
            "VND",
            Instant.parse("2026-11-25T08:30:00Z"),
            List.of(new OrderLineView(
                    "SKU-42", 2, new BigDecimal("125000"))));

    OrderResponse response = apiMapper.toResponse(view);

    assertThat(response.id()).isEqualTo("ord_7b2a");
    assertThat(response.total().amount()).isEqualTo("250000");
    assertThat(response.createdAt())
            .isEqualTo(Instant.parse("2026-11-25T08:30:00Z"));
    assertThat(response.lines()).hasSize(1);
}
```

This test knows nothing about `@Field("buyer_id")`, `@Version`, or Couchbase. To verify **no unintended fields leak**, add a test serializing the response with Jackson and asserting exact JSON field names (or snapshot/OpenAPI contract tests); plain Java object assertions alone do not prove the exact serialized JSON.

### 16.2. Testing the Create Boundary

Test from HTTP down to application:

```json
{
  "customerId": "customer-42",
  "lines": [{ "sku": "SKU-42", "quantity": 2 }],
  "totalAmount": 1,
  "tenantId": "other-store",
  "state": "PAID",
  "schemaVersion": 99
}
```

Tests must confirm the endpoint **ignores** client `totalAmount` or `tenantId` and rejects unauthorized state injection via extra fields. Depending on policy, unknown fields must yield `400` or be ignored with **zero effect** on the command. Assert whichever policy you choose explicitly rather than relying on accidental ObjectMapper defaults.

A Service unit test can mock `PriceCatalog` returning `125000` VND for `SKU-42`, mock `OrderStore.insert`, pass `Clock.fixed`, and assert the resulting draft has:

```text
tenantId = tenant from CurrentTenant/trusted principal
default state = NEW (selected by persistence mapper from new command)
quantity = 2
total = 250000
createdAt = Clock.fixed instant
```

In complex domains, `NEW` status should be set by the aggregate factory rather than left to the persistence mapper. Section 7's example simplified the create path to spotlight data conversion; **never delegate state-machine decisions to mappers** in multi-step workflows.

### 16.3. Testing V1/V2 Mapping and SQL++ Aliases

Seed two documents with identical semantics but different field layouts:

```json
{"tenant_id":"store-IT", "customer_id":"C-42",
 "status":"PAID", "total":250000, "created_at_ms":1795595400000}
```

```json
{"schema_version":2, "tenant_id":"store-IT", "buyer_id":"C-42",
 "state":"PAID", "total_amount":250000, "currency":"VND",
 "created_at_ms":1795595400000}
```

Assertions:

1. V1 and V2 decoders both yield `OrderView(customerId="C-42",status="PAID",total=250000)`.
2. API responses share the exact same schema despite differing raw JSON.
3. V2 SQL++ queries use `buyer_id`/`state`; legacy compatibility queries apply policy-defined fallbacks.
4. Index `tenant_id,state,created_at_ms` serves only V2 paths properly; check `EXPLAIN`.
5. Never rely solely on `getString("buyer_id") == null` to tell missing keys from JSON `null`: use `containsKey` and matching fixtures.
6. Re-running backfill skips V2, leaves API unchanged, and preserves expiry.

**Do not test only fresh documents written by Spring Data converters.** Legacy documents and documents inserted via SDK/ETL may lack `_class` or use different naming; test raw JSON fixtures against actual repository mapping as well.

### 16.4. Testing PATCH and Optimistic Concurrency

Prepare document:

```json
{
  "tenant_id": "store-IT",
  "state": "PAID",
  "total_amount": 250000,
  "shipping_note": "Morning delivery",
  "internal_fraud_score": 0.06
}
```

Verify:

| PATCH | Expectation |
| --- | --- |
| `{}` | Leaves fields unchanged or enforces precondition per contract |
| `{"shippingNote":null}` | Clears note per policy while preserving total/tenant/fraud fields |
| `{"shippingNote":"Deliver before 5 PM"}` | Updates only the shipping note |
| `{"shippingNote":""}` | `400` if contract forbids empty strings |
| `{"state":"CANCELLED"}` | `400` because field is forbidden on this endpoint |
| `{"tenantId":"other"}` | `400` or ignored without altering tenant |
| Stale ETag / CAS mismatch | `412`/`409` accordingly; current data is not overwritten |
| Key from another tenant | No read/write, no internal values leaked |

In integration tests, read the raw document back via SDK KV **after PATCH** to confirm unmentioned fields stayed intact. Do not assert only that the HTTP response echoes the new `shippingNote`.

### 16.5. Testing Retention/TTL and Read Consistency

For documents with expiry:

1. Write a document with a known TTL into the test collection.
2. Fetch expiry metadata (via SDK options when supported).
3. Update a field through the PATCH adapter.
4. Re-read expiry and verify it was not unexpectedly reset.
5. On servers older than 7.0, test the fallback branch instead of `preserveExpiry(true)` where unsupported.

For SQL++ after mutations, check scan consistency and index online status. Never blame an empty search result caused by index lag on a broken DTO mapper; compare the KV document body with the actual SQL++ query and index first.

## 17. Anti-Patterns to Avoid

### 17.1. One Class Serving as Both HTTP Request and `@Document`

```java
// DO NOT DO THIS:
@Document
public class OrderDocument {
    @Id String id;
    String tenantId;
    String state;
    BigDecimal total;
}

@PostMapping
public OrderDocument create(@RequestBody OrderDocument request) {
    return repository.save(request);
}
```

**Problems:** clients can submit server-owned fields; DTO changes whenever schema changes; responses leak internal metadata; no use case validates price/state/tenant.

**Fix:** focused request DTO, application command, service pricing/authorization, persistence repository/mapper, and separate response DTO.

### 17.2. Uncontrolled Bidirectional `BeanUtils.copyProperties`

Copying all matching property names automatically carries newly added document or DTO fields across boundaries. This is dangerous for `tenantId`, CAS/version, `total`, `state`, and `schemaVersion`. **Fix:** map fields explicitly and write contract tests; if using MapStruct, configure explicit mappings/ignores and review every newly added field.

### 17.3. Exposing `Page<OrderDocument>` Directly as the API

Clients get coupled to persistence representations and framework pagination metadata. **Fix:** define an explicit `OrderPageResponse`, use summary DTOs, and bound page size/sort/totals. Never expose `PageImpl` as a long-term JSON contract unintentionally.

### 17.4. Treating `@Field` as Automatic Migration

Changing an alias affects only future mapping; historical documents, hand-written SQL++, and secondary indexes do not update automatically. **Fix:** compatibility decoders, CAS-safe backfills, before/after tests, index cutovers, and stable API contracts.

### 17.5. Reusing One Mutable `Query` Across Requests

`Query.addCriteria`, `with(Pageable)`, `limit`, and `skip` mutate query state. Caching a `Query` in a singleton lets criteria from one request bleed into another. **Fix:** construct a fresh query per execution, pass trusted tenants, and separate list queries from count queries.

### 17.6. Ignoring Differences Between `MISSING`, `NULL`, and Empty Strings

An absent JSON field, a `null` field, and `""` are not identical. PATCH using a nullable DTO cannot distinguish "keep unchanged" from "clear field" without presence tracking or explicit policy. **Fix:** use tri-state commands, SQL++ `IS NULL`/`IS MISSING` when needed, and dedicated test fixtures.

### 17.7. Leaking Storage Errors into API Responses

Never return raw SDK exceptions or SQL++ query plans. **Fix:** translate exceptions into stable domain/API errors; log internally with request IDs and redaction, never sending credentials/PII to clients.

## 18. Acceptance Checklist

Before merging a Spring Data Couchbase endpoint:

1. **API request:** contains only fields clients may propose; enforces Bean Validation, payload limits, and an unknown-fields policy?
2. **Application command:** uses trusted tenant/principal; snapshots data and enforces business rules?
3. **API response:** exposes only allowlisted fields; uses stable money/time formats; hides `@Version`, `_class`, `schema_version`, and internal fields?
4. **Document mapping:** `@Id`, `@Field`, `@Scope`, `@Collection`, and `@Version` tested against raw JSON and the proper keyspace?
5. **Mappers:** perform zero I/O, never compute prices or mutate status; handle legacy NULL/MISSING by explicit policy?
6. **PATCH:** distinguishes missing/null/value; never calls `save` on a partially deserialized entity and wipes other fields?
7. **CAS/ETag:** conflicts detected at mutation time with appropriate HTTP statuses; CAS never abused as a domain revision?
8. **TTL:** updates/backfills preserve expiry when policy requires and match server version capabilities?
9. **Migration:** expand-reader, V2 writer, idempotent backfill, index cutover, and contract cleanup covered by tests/metrics?
10. **Query:** KV for key lookups, SQL++/secondary indexes for searches; queries use accurate JSON field names?
11. **Security:** checks tenant and order/customer ownership; never treats key knowledge as authorization?
12. **Reactive:** if WebFlux, non-blocking persistence throughout with zero `.block()` calls on request paths?
13. **Tests:** includes mapper unit tests, HTTP contracts, real Couchbase integration, negative mass-assignment tests, concurrency, and legacy data?
14. **Observability:** tracks mapper failures, unknown schemas, migration progress, CAS mismatches, and query latency without flooding logs with customer data?

## 19. Practice Exercises

### Exercise 1 — Classifying Fields

Given a request containing `customerId`, `sku`, `quantity`, `total`, `tenantId`, `schemaVersion`, and `version`, identify which fields the client is allowed to send when creating an order and who must decide each of the remaining fields.

**Hint:** the request proposes only customer, SKU, and quantity; the Service gets tenant from context and computes total/prices; persistence manages `schemaVersion`/CAS.

### Exercise 2 — Writing an Explicit Mapper

Given a document using `buyer_id` and `created_at_ms`, and an API requiring `customerId` and ISO-8601 `createdAt`, write the mapper and test boundary timestamps, seconds vs. milliseconds confusion, and null values.

### Exercise 3 — Tri-State PATCH

Design the JSON and command for three actions: omitting `shippingNote`, sending `null` to clear it, and sending a string to update it. Why is `record PatchRequest(String shippingNote)` insufficient to distinguish all three cases?

**Suggested answer:** absent and explicit null both collapse to Java `null`; use `JsonNode.has` or a dedicated presence/patch type; validation must not accidentally turn an omitted field into "delete."

### Exercise 4 — Non-Breaking Migration

Rename `customer_id` to `buyer_id` and `status` to `state`. Outline a rollout sequence for a system with millions of documents and multiple running app instances. What must happen to indexes and SDK queries using the old field names?

**Hint:** expand reader, deploy new writer, run idempotent CAS/expiry-preserving backfill, perform index/query cutover, verify legacy data, and only then drop old fields/indexes. API responses can stay unchanged.

### Exercise 5 — ETag vs. Schema Version

Why can `schema_version=2` not serve as an optimistic concurrency token? When two users edit a shipping note concurrently, how do `@Version`/CAS and `If-Match` cooperate? What HTTP status should a stale token return?

**Suggested answer:** `schema_version` does not change on every mutation, whereas CAS changes on every document write. For a stale `If-Match`, return HTTP 412 per precondition policy; never apply the mutation on CAS mismatch.

### Exercise 6 — Projection Without Leaking Entities

A list view needs only `id`, `status`, `total`, and `createdAt`. Design `OrderSummary`, a parameterized SQL++ query with mandatory tenant filtering, and the API response; explain why selecting all `lines` or returning `JsonObject` directly is undesirable.

### Exercise 7 — Security

A controller allows sending `tenantId` and `state=PAID` in an order-creation request. Identify the attack vectors and where authorization checks belong. If two customers share a tenant but may only view their own orders, is checking tenant alone enough?

### Exercise 8 — Testing Two Schemas

Create fixtures for V1, V2, and a malformed document missing `currency`; specify decoder expectations for each case. Design a test proving API responses remain unchanged when reading migrated data, while unknown schema versions are never silently swallowed.

## 20. Conclusion

**Decoupling API models from storage document structures** enables Spring Data Couchbase systems to preserve stable HTTP contracts even when storage renames JSON fields, adds metadata, changes collections, tunes indexes, or migrates schemas. Request DTOs act as an allowlist of client proposals; application/domain models enforce business invariants; document models handle Couchbase mapping; response DTOs expose only authorized read fields. Mappers at both boundaries are tested independently.

When applying this pattern, watch three common trouble spots: **mass assignment** from binding JSON into entities, **partial updates** losing fields by conflating absent vs. null, and **migrations** updating `@Field` while forgetting historical data and indexes. Configure and test CAS/ETag, TTL, and consistency at the proper layer rather than pushing storage details into the API for convenience.

## 21. References

- [Spring Data Couchbase — Modeling Entities](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): constructor mapping, `@Field`, metadata, `@Version`/optimistic locking.
- [Spring Data Couchbase — Collection Support](https://docs.spring.io/spring-data/couchbase/reference/couchbase/collections.html): bucket, scope, and collection mapping.
- [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): derived queries, `@Query`, entity metadata, projections.
- [Spring Data Couchbase — Template Operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html): Fluent API for KV and dynamic queries.
- [Couchbase Java SDK — Data Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): KV, CAS, TTL, and `preserveExpiry`.
- [Couchbase Java SDK — SQL++ Queries](https://docs.couchbase.com/java-sdk/current/howtos/sqlpp-queries-with-sdk.html): named parameters, query consistency, and JSON projections.
- [Couchbase Java SDK — `JsonObject` API](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/json/JsonObject.html): `containsKey`, `getBigDecimal`, `removeKey`.
- [Couchbase Server — Indexing Overview](https://docs.couchbase.com/server/current/indexes/indexing-overview.html): indexes and `EXPLAIN` when changing fields.
- [Spring Framework — Bean Validation](https://docs.spring.io/spring-framework/reference/core/validation/beanvalidation.html): constraint validation at the API.
- [HTTP Semantics — Conditional Requests](https://www.rfc-editor.org/rfc/rfc9110.html#name-conditional-requests): ETag, `If-Match`, HTTP 412.
