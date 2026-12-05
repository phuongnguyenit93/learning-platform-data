# Embedding Data vs. Referencing by Document Key in Spring Data Couchbase

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **embedding** data from **referencing by document key** in Couchbase.
2. Choose the right storage strategy based on **data lifecycle, business invariants, read/write frequency, size, and sharing scope**.
3. Design a document that both embeds nested data and stores keys to other documents, mapped with Spring Data Couchbase.
4. Design retrieval of related data via **Key-Value (KV)**, repositories, `CouchbaseTemplate`, and **SQL++ JOIN ON KEYS**.
5. Solve real-world issues: **historical snapshots, dangling references, CAS, multi-document transactions, TTL, N+1 reads, and indexing**.

This topic belongs to the **Document Modeling** chapter of the **SPRING_DATA_COUCHBASE** module. Spring Data Couchbase maps Java objects to JSON, accesses them via repositories and `CouchbaseTemplate`, or queries them with SQL++. However, the framework does not decide which relationships should be embedded and which should be referenced: that decision must start from the business domain and actual access patterns.

## 1. Two Ways to Represent Data Relationships

Suppose an e-commerce application has `Order`, `Customer`, `Product`, and `OrderLine`.

**Embedding** means writing child data into the **JSON body of the root document itself**:

~~~json
{
  "status": "CONFIRMED",
  "shipping_address": {
    "recipient": "Minh",
    "city": "Ho Chi Minh City",
    "detail": "10 Street A"
  },
  "lines": [
    {
      "productId": "product::coffee250",
      "productNameAtPurchase": "Coffee 250 g",
      "unitPriceVnd": 150000,
      "quantity": 2
    }
  ]
}
~~~

`shipping_address` and the `lines` elements reside **inside the same Order document**; they do not have their own independent document keys, CAS, or TTL.

**Referencing by key** means the document only stores the key of another document:

~~~json
{
  "customerId": "customer::u100",
  "lines": [
    {"productId": "product::coffee250", "quantity": 2}
  ]
}
~~~

A separate `Product` has key `product::coffee250`:

~~~json
{
  "display_name": "Coffee 250 g",
  "current_price_vnd": 165000,
  "active": true
}
~~~

In the second approach, `productId` is just a **string in JSON**. Couchbase does not automatically treat that string as a constrained foreign key, and Spring Data Couchbase does not automatically load `Product` when reading `Order`. The application decides whether to fetch the target document additionally.

~~~mermaid
flowchart LR
    O["Order document"] -->|embeds| A["ShippingAddress"]
    O -->|embeds| L["OrderLine array"]
    O -.->|customerId| C["Customer document"]
    L -.->|productId| P["Product document"]
~~~

**Core question:** does the data belong in the same atomic update unit and typically get read together, or must it exist and be modified independently?

## 2. Atomic Units and the Limits of Embedding

A mutation on **one Couchbase document** is atomic. If `Order` stores its order lines and total amount in the same body, a single successful write saves those changes as one consistent document state. Conversely, when `Order` and `Inventory` are two different documents, two independent `save` calls **do not form an atomic transaction**.

The **aggregate** concept in Domain-Driven Design helps determine boundaries: the aggregate root protects conditions that must always hold true (*invariants*). Child data sharing the same lifecycle and modified through the root is a good candidate for embedding. However, **an aggregate is a business boundary, whereas a document is a storage unit**; they often align, but are not automatically identical in every system.

| Criterion | Embed in Root Document | Reference by Document Key |
| --- | --- | --- |
| Reading related data | One root read is usually sufficient | Usually requires extra key reads or JOIN queries |
| Writing multiple related fields | Can happen in one document mutation | Requires multi-document coordination if changed together |
| Lifecycle | Bound to the root | Can be independent |
| Shared data | May be duplicated across many roots | One source document can be referenced from many places |
| Source data changes | Embedded copy only updates if rewritten | Reading source document can return latest values |
| Data growth | Bloats the root document | Increases document count; root stays small |
| Write contention | Multiple actors editing the same root can hit CAS conflicts | Writers to separate documents rarely hit the same CAS |
| TTL | Shares the root's TTL | Each document has its own expiry |
| Related queries | Read via JSON paths, array index if needed | KV fetch by key or SQL++ JOIN ON KEYS |

Do not choose based on dogma like "NoSQL always embeds" or "normalization is always better." Couchbase supports **both**, even simultaneously within the same document.

## 3. Decision Process: Embed vs. Reference

Before creating Java classes, list **actual operations**. For example:

| Access Pattern | Required Data | Initial Recommendation |
| --- | --- | --- |
| View confirmed order details | Order, line list, shipping address at purchase, amounts | Embed confirmed values inside Order |
| View current customer details | Customer and latest contact info | Reference `customerId` |
| View Product name/price in catalog | Current Product | Independent Product document |
| Lock in order line pricing | Price and name at purchase time | Embed **snapshot** in OrderLine |
| Record stock changes | Available quantity of Product | Inventory as a separate document/aggregate |
| Product review list | Potentially huge number of Reviews | Separate Review, filtered by `productId` |
| Customer order report | Many Orders by `customerId`, paginated | Separate Order, indexed by customerId/time |

After listing the workload, apply these questions in order:

1. **Consistency:** must fields change together to uphold invariants? If yes, favor the same aggregate and consider the same document.
2. **Lifecycle:** does the child component still make sense if the root is deleted, and does anything update it independently?
3. **Co-reading:** does the screen usually need both root and child data? How many KV/SQL++ round-trips does embedding save?
4. **Growth bounds:** does the array/object have a reliable upper bound on element count? Could the document grow large enough to waste bandwidth or approach size limits?
5. **Sharing scope:** is a piece of data referenced by many roots? If duplicated, who owns synchronization?
6. **Write contention:** do concurrent requests modify different parts of the same document? Would embedding create a **hot document**?
7. **History vs. freshness:** do you need a point-in-time snapshot or the latest source value? Sometimes both a snapshot and a reference must be stored.
8. **Retention/TTL:** does child data have a different lifespan, access control, or deletion policy than the root?

**Practical rule:** embed **bounded child data sharing the same lifecycle**; reference **independent, shared, or high-growth/high-write-contention entities**. This rule is a starting point that must be verified with metrics.

## 4. When to Embed: Value Objects, Order Lines, and Snapshots

### 4.1. Value Objects Read and Written with the Root

The confirmed shipping address of an `Order` is typically embedded:

~~~json
{
  "shipping_address": {
    "recipient": "Minh",
    "phone_last4": "1234",
    "city": "Ho Chi Minh City",
    "detail": "10 Street A"
  }
}
~~~

The shipping address of a **confirmed order** is a historical fact. When a customer changes their default profile address, old orders must retain the confirmed delivery destination. Thus, rather than referencing `customer.addressId` alone, `Order` can store a business-appropriate snapshot while keeping `customerId` to look up the current customer profile when needed.

A `ShippingAddress` object nested inside `Order` needs no `@Document`, `@Id`, or separate repository if it only lives with `Order`.

### 4.2. Order Lines Are Usually Part of Order

Suppose each order has at most 50 lines, and modifying lines requires keeping the total amount in sync. Embedding `List<OrderLine>` is usually sensible:

~~~json
{
  "lines": [
    {
      "productId": "product::coffee250",
      "productNameAtPurchase": "Coffee 250 g",
      "unitPriceVnd": 150000,
      "quantity": 2
    },
    {
      "productId": "product::cup01",
      "productNameAtPurchase": "Ceramic Mug",
      "unitPriceVnd": 50000,
      "quantity": 1
    }
  ],
  "total_amount_vnd": 350000
}
~~~

`productId` remains a **reference to the current Product**, whereas `productNameAtPurchase` and `unitPriceVnd` are **locked-in snapshots**. When the catalog changes a name or raises a price, past order data is not unintentionally altered. This demonstrates that **embedding and referencing can easily be combined**.

### 4.3. A Snapshot Is Not a Copy Requiring Perpetual Sync

Clearly classify every duplicated field:

- **Historical snapshot:** purchase price, item name on invoice, confirmed shipping address. Intentionally **not updated** when source data changes.
- **Denormalized read copy:** current customer name shown in an order list. May require event-driven updates, tolerating lag, or reading directly from Customer.
- **Source of truth:** `Product` owns current price; `Inventory` owns stock count; `Customer` owns profile info. Allowing arbitrary edits in multiple places easily breeds conflicting data.

Naming fields with suffixes like `AtPurchase`, `AtCheckout`, or `Snapshot` expresses the policy; this is an application convention, not a Couchbase annotation.

## 5. When to Reference: Independent, Shared, and High-Growth Entities

### 5.1. Product and Customer

The `Product` catalog has an independent lifecycle and editing rules from `Order`. One `Product` can be referenced by thousands of `Order`s; having every current-price change rewrite every `Order` makes no sense. Likewise, a `Customer` has many `Order`s and manages its own access controls, deletion policies, and personal data.

An `Order` document can therefore store:

~~~json
{
  "customerId": "customer::u100",
  "lines": [
    {"productId": "product::coffee250", "quantity": 2}
  ]
}
~~~

**No automatic foreign keys:** Couchbase does not prevent you from saving an invalid `customerId` or one pointing to a deleted document. The application must choose a handling strategy: validate existence on write, keep sufficient history snapshots, **soft-delete** source entities, display "no longer exists," or run reference cleanup jobs.

### 5.2. Reviews, Events, and Unbounded Data

A `Product` can accumulate a vast number of `Review`s. Embedding all `Review`s in a `product.reviews` array causes:

- Document size to grow with review count.
- Every `Product` read to process a huge body even when the screen only needs name/price.
- Concurrent reviewers to write to the same document, causing CAS conflicts.
- Harder pagination, review retention/deletion, and per-author edit controls.

Store `Review` as a separate document with a `productId` reference field, and design indexes on `productId`, timestamp, and moderation status. You can store a **summary** such as review count or average rating on `Product` as a read model, provided you define the recomputation mechanism and accept lag.

### 5.3. Inventory and High-Contention Workflows

`Inventory` must uphold the invariant of never overselling available stock and is frequently updated concurrently by many orders. Embedding stock into `Product` or `Order` forces unrelated flows onto one unsuitable root. Separating the `Inventory` aggregate/document lets you optimize its write path; coordination with `Order` can use multi-document transactions or reservations/compensating workflows depending on requirements.

**Do not split merely because a reference exists:** an `OrderLine` that always changes with `Order`, has no separate lifecycle, and is bounded in count can still be embedded even though it holds `productId`.

## 6. Designing Document Keys and Storage Locations

Couchbase organizes data by **bucket, scope, collection**. Document keys are unique **within a collection**; identical keys can exist in different collections. Illustrative examples under bucket `shop`:

| Keyspace | Document Key | Purpose |
| --- | --- | --- |
| `shop.sales.orders` | `order::2026::00125` | `Order` root with child values |
| `shop.crm.customers` | `customer::u100` | Customer profile |
| `shop.catalog.products` | `product::coffee250` | Current product info |
| `shop.catalog.reviews` | `review::01J...` | Independent review with `productId` |
| `shop.stock.inventory` | `stock::coffee250` | Stock counts and reservations per design |

The keys above are illustrative conventions. You can use UUID/ULID or normalized domain keys; pick **stable**, sufficiently unique IDs that avoid secrets or sensitive data and do not change when display names change. When referencing across collections, knowing the **key alone is not enough** if the application does not know the target collection; standardize lookup locations or store type/routing metadata when genuinely needed.

Distinguish clearly:

- **Document key:** accessed via `@Id` and KV.
- **Reference field:** fields like `customerId` or `productId` in JSON; they do not become enforced links merely because they contain key-like strings.
- **SQL++ path:** use the exact `bucket.scope.collection` and actual field names when querying.

Do not put `@Id` on each nested `OrderLine` inside `Order` if you do not intend to save separate documents. An array element can carry a **domain** `lineId` to target edits to that element, but that `lineId` does not become an independent Couchbase document key.

## 7. Mapping with Spring Data Couchbase

The example below maps **Order as root**, **ShippingAddress and OrderLine as embedded**, and **Customer and Product referenced by string IDs**. Bucket `shop` is configured at the connection layer; scope/collection annotations select where the entity lives.

### 7.1. Order.java Entity

~~~java
package com.example.shop.sales;

import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("sales")
@Collection("orders")
public class Order {

    @Id
    private String id;

    @Version
    private Long version;

    @Field
    private String customerId;  // Customer document key, not auto-JOINed

    @Field("shipping_address")
    private ShippingAddress shippingAddress;

    @Field
    private List<OrderLine> lines = new ArrayList<>();

    @Field("total_amount_vnd")
    private long totalAmountVnd;

    @Field
    private String status = "DRAFT";

    @Field
    private Instant createdAt;

    protected Order() {}

    public Order(String id, String customerId, ShippingAddress address) {
        if (id == null || id.isBlank() ||
                customerId == null || customerId.isBlank() || address == null) {
            throw new IllegalArgumentException("Missing order information");
        }
        this.id = id;
        this.customerId = customerId;
        this.shippingAddress = address;
        this.createdAt = Instant.now();
    }

    public void addLine(OrderLine line) {
        if (!"DRAFT".equals(status)) {
            throw new IllegalStateException("Cannot modify confirmed order");
        }
        if (line == null || lines.size() >= 50) {
            throw new IllegalArgumentException("Invalid order line");
        }
        long lineTotal = Math.multiplyExact(
            line.getUnitPriceVnd(), line.getQuantity()
        );
        lines.add(line);
        totalAmountVnd = Math.addExact(totalAmountVnd, lineTotal);
    }

    public String getId() { return id; }
    public String getCustomerId() { return customerId; }
    public long getTotalAmountVnd() { return totalAmountVnd; }
    public List<OrderLine> getLines() { return List.copyOf(lines); }
}
~~~

`@Version` holds CAS metadata so Spring Data detects concurrent writes. `@Id` holds the document key; `@Field` controls the JSON body. `customerId` is saved as a plain string, so loading `Order` does not automatically invoke the `Customer` repository.

### 7.2. Embedded Value Objects

~~~java
package com.example.shop.sales;

import org.springframework.data.couchbase.core.mapping.Field;

public class ShippingAddress {
    @Field
    private String recipient;

    @Field
    private String city;

    @Field
    private String detail;

    protected ShippingAddress() {}

    public ShippingAddress(String recipient, String city, String detail) {
        if (recipient == null || recipient.isBlank() ||
                city == null || city.isBlank() ||
                detail == null || detail.isBlank()) {
            throw new IllegalArgumentException("Invalid address");
        }
        this.recipient = recipient;
        this.city = city;
        this.detail = detail;
    }
}

public class OrderLine {
    @Field
    private String productId;

    @Field
    private String productNameAtPurchase;

    @Field
    private long unitPriceVnd;

    @Field
    private int quantity;

    protected OrderLine() {}

    public OrderLine(
            String productId, String productNameAtPurchase,
            long unitPriceVnd, int quantity) {
        if (productId == null || productId.isBlank() ||
                productNameAtPurchase == null ||
                productNameAtPurchase.isBlank() ||
                unitPriceVnd < 0 || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order line");
        }
        this.productId = productId;
        this.productNameAtPurchase = productNameAtPurchase;
        this.unitPriceVnd = unitPriceVnd;
        this.quantity = quantity;
    }

    public long getUnitPriceVnd() { return unitPriceVnd; }
    public int getQuantity() { return quantity; }
    public String getProductId() { return productId; }
}
~~~

In a real Java project, place these two `public` classes in **two separate `.java` files**. You can use records or immutable value objects if your mapper version handles their constructors; verify write–read round-trips against real Couchbase.

### 7.3. Order JSON Document

A two-line order stored under key `order::2026::00125` in `shop.sales.orders`:

~~~json
{
  "_class": "com.example.shop.sales.Order",
  "customerId": "customer::u100",
  "shipping_address": {
    "recipient": "Minh",
    "city": "Ho Chi Minh City",
    "detail": "10 Street A"
  },
  "lines": [
    {
      "productId": "product::coffee250",
      "productNameAtPurchase": "Coffee 250 g",
      "unitPriceVnd": 150000,
      "quantity": 2
    },
    {
      "productId": "product::cup01",
      "productNameAtPurchase": "Ceramic Mug",
      "unitPriceVnd": 50000,
      "quantity": 1
    }
  ],
  "total_amount_vnd": 350000,
  "status": "CONFIRMED",
  "createdAt": "2026-11-25T02:00:00Z"
}
~~~

`_class` may be added by default mapping to identify the entity type, depending on configuration. `id` and `version` are key/CAS metadata and do not need to appear in the body. `ShippingAddress` and `OrderLine` are nested JSON objects, while `customerId`/`productId` point to independent documents.

## 8. Repositories: Load the Root First, Dereference When Truly Needed

Repository declarations:

~~~java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository extends CouchbaseRepository<Order, String> {
}

public interface ProductRepository extends CouchbaseRepository<Product, String> {
}
~~~

Here `Product` is a separate entity mapped to `shop.catalog.products`, with `@Id`, `displayName`, `currentPriceVnd`, and corresponding getters.

### Reading Order by Known Key

~~~java
Order order = orderRepository.findById("order::2026::00125")
    .orElseThrow();
~~~

This is normally a **KV lookup by ID**, requiring no secondary index on `customerId` or `lines.productId`. Nested objects inside `Order` are mapped along with the root. The string field `customerId` still holds only the key.

### Reading Product to Capture a Point-in-Time Snapshot

Example service adding a line based on the current `Product`:

~~~java
public Order addProduct(
        String orderId, String productId, int quantity) {
    if (quantity <= 0) {
        throw new IllegalArgumentException("Quantity must be positive");
    }

    Product product = productRepository.findById(productId)
        .orElseThrow(() ->
            new IllegalArgumentException("Product not found")
        );

    Order order = orderRepository.findById(orderId)
        .orElseThrow(() ->
            new IllegalArgumentException("Order not found")
        );

    order.addLine(new OrderLine(
        productId,
        product.getDisplayName(),
        product.getCurrentPriceVnd(),
        quantity
    ));
    return orderRepository.save(order);
}
~~~

In the code above, fetching `Product` by key creates a **snapshot** inside `OrderLine`. `save(order)` does not automatically save `Product` and does not form a transaction with `Product`. Prices in the catalog could change right after reading; a production system must define when prices lock, re-validation policies at checkout, and how concurrent changes are handled.

**Do not assume a reference is an automatic ORM relation:** adding `Product product` as a field on `Order` may cause the mapper to **embed the Product object** into JSON unless you explicitly build a custom referencing mechanism. When storing keys, declare `String productId` explicitly and load `Product` in the service or read model when needed.

## 9. Retrieving Referenced Data: KV, SQL++, and Avoiding N+1

### 9.1. Fetching Individual Documents by Key

When opening `Order` details, the line snapshots may suffice without reading `Product` at all. When a screen needs `Product`'s live availability status, the service can collect the needed `productId`s from `Order` and call the repository or KV SDK.

If loading a list of 20 orders with 10 lines each, calling KV sequentially for 200 references causes **N+1 reads** and high latency. Ways to reduce cost:

- Only load `Product` when the screen needs live data.
- Deduplicate keys (`distinct productId`) to avoid fetching the same `Product` repeatedly.
- Use **bounded** concurrent access or appropriate SDK multi-key KV retrieval; never launch unbounded requests.
- Cache catalog data with explicit expiration, invalidation, and access policies.
- When needing bulk filtered results, consider SQL++ or a read model instead of many tiny KV calls.

Reactive repositories/templates help orchestrate non-blocking I/O and bound concurrency, but **they do not reduce the number of documents that must be read** or solve consistency automatically.

### 9.2. JOIN ON KEYS Across Collections

Couchbase SQL++ provides **lookup JOINs** by document key. Assume `shop.sales.orders` and `shop.crm.customers` are collections the query user can access:

~~~sql
SELECT META(o).id AS orderId,
       o.status,
       o.total_amount_vnd AS totalAmountVnd,
       c.full_name AS currentCustomerName
FROM `shop`.`sales`.`orders` AS o
USE KEYS $orderId
LEFT JOIN `shop`.`crm`.`customers` AS c
ON KEYS o.customerId;
~~~

- `USE KEYS $orderId` selects the root `Order` by known key.
- `LEFT JOIN ... ON KEYS o.customerId` looks up `Customer` using the key stored in `Order`.
- `LEFT JOIN` preserves the `Order` row even if `Customer` is missing; `currentCustomerName` may then have no value.
- The result is a **read projection**; it does not automatically become a full `Order` entity. If writing a Spring Data `@Query` to materialize entities, you must select the exact fields and ID/type metadata required by the mapper.

JOINs can be convenient but are not free: the server still fetches target documents, checks collection permissions, and consumes CPU/memory during execution. For single-ID lookups, direct KV is usually simpler. When a target reference is missing, decide on display rules or error handling rather than silently dropping data.

### 9.3. Finding All Orders for a Customer

Filtering by a **reference field** like `customerId` is a JSON-attribute query, so it typically needs a secondary index:

~~~sql
CREATE INDEX ix_orders_customer_created
ON `shop`.`sales`.`orders`(customerId, createdAt DESC);
~~~

~~~sql
SELECT META(o).id AS orderId,
       o.status,
       o.createdAt,
       o.total_amount_vnd
FROM `shop`.`sales`.`orders` AS o
WHERE o.customerId = $customerId
ORDER BY o.createdAt DESC
LIMIT 20;
~~~

The list query needs an index on fields **of Order**; a `get(Customer)` by key needs no `customerId` index. Check `EXPLAIN` and real metrics before adding indexes; every index incurs update, storage, and operational costs.

### 9.4. References Inside Arrays

When finding orders with a line referencing a specific `Product`:

~~~sql
SELECT META(o).id AS orderId, o.status
FROM `shop`.`sales`.`orders` AS o
WHERE ANY line IN o.lines
      SATISFIES line.productId = $productId END;
~~~

For frequent queries, consider an array index:

~~~sql
CREATE INDEX ix_orders_line_product
ON `shop`.`sales`.`orders`
(DISTINCT ARRAY line.productId FOR line IN lines END);
~~~

Do not create an index solely because the field exists. Check whether the planner uses the index, measure latency and write overhead, and consider whether the feature needs a dedicated read model of orders per `Product`.

## 10. Consistency: Embedded Values vs. Referenced Documents

### 10.1. Changing the Same Document

If you add an `OrderLine` and update `total_amount_vnd` in a single `save(order)`, the new body is written as one document. When two requests modify `Order` concurrently:

1. Both read `Order` with the same CAS.
2. Request A adds a line and writes successfully.
3. Request B tries to write using the stale CAS and receives `OptimisticLockingFailureException` if `@Version` is present.

The fix is to **re-read, re-check invariants, and retry the entire business operation** with a retry cap; do not re-call `save` on the stale snapshot. Avoid repeating side effects like charging payments or sending emails inside retryable sections.

### 10.2. Changing Multiple Documents

When confirming an order and reserving stock, `Order` and `Inventory` are independent. Two main strategies exist:

| Strategy | Suitable When | Must Control |
| --- | --- | --- |
| **Multi-document transaction** | Atomic commit of `Order` and related `Inventory` documents is mandatory | Transaction config, CAS/lock contention, retries, and latency |
| **Reservation/workflow** | A `PENDING` state and multi-step processing are acceptable | Idempotency, timeouts, reservation release, compensation, event replay |

Couchbase supports multi-document transactions; Spring Data Couchbase supports participating in transactions with proper configuration. However, do not turn every reference relationship into a transaction: coordinate only when **business invariants** demand it. Calling `orderRepository.save(order)` followed by `inventoryRepository.save(inventory)` **does not automatically ensure atomicity**.

### 10.3. Freshness of SQL++ vs. KV

Key-based KV and secondary-index queries observe data differently. After writing an `Order`, a SQL++ query filtering on `customerId` might not see the new document immediately if default scan consistency allows asynchronous index updates. If read-your-own-writes is required, consider key-based reads or setting an appropriate scan consistency level, then measure the latency impact.

### 10.4. Broken References and Source Deletions

If `Product` is deleted while `Order` still holds `productId`, `Order` does not disappear and the reference is not repaired automatically. Therefore:

- For historical data, snapshots of name/price inside `Order` must suffice to render receipts without needing the live `Product`.
- For active operations, verify `Product` existence/active status at critical action points.
- For `Customer`/`Inventory`, choose **soft-delete**, tombstones, or intentional cleanup workflows when permitted.
- Always define UI/API behavior when the target is absent: not found, partial skip, or render historical snapshot.

## 11. TTL, Document Size, Hot Keys, and Operations

### TTL Belongs to the Document

If a `Cart` contains embedded lines and has a TTL, when `Cart` expires, **the entire document** expires. An embedded line has no independent TTL. If a reservation needs a 15-minute expiry while `Order` must persist long-term, the reservation may need its own document with independent expiry or a business-level expiration check.

References can also point to expired documents: handle **dangling references** on reads. Do not put a TTL on an `Order` needed for long-term records simply because one child component is temporary.

### Size and Write Frequency

A document embedding too much data causes:

- Larger read payloads, especially when loading the whole root just to show a few fields.
- Higher Java/JSON serialization and network transfer costs.
- Shared CAS across unrelated writers, increasing conflict rates.
- Unbounded array growth and document size limit issues.

Over-referencing, on the other hand, causes many KV round-trips, complex JOINs, higher latency, and availability coupling across collections. Measure **p95 latency**, KV requests per API, p95/max document size, array element counts, CAS conflict rate, index overhead, and write throughput.

### Reactive Does Not Fix the Data Model

Using `ReactiveCouchbaseRepository` or `ReactiveCouchbaseTemplate` helps achieve non-blocking I/O under concurrent load. However, reactive does not automatically dereference pointers, manage cross-document invariants, or alter the embed-vs-reference trade-off. When loading hundreds of `Product`s, you still need concurrency limits, backpressure, and per-reference error handling.

## 12. Hybrid Patterns That Work Well in Practice

| Requirement | Recommended Structure | Rationale |
| --- | --- | --- |
| Order details after purchase | Embed `OrderLine` + price/name snapshots, reference `Customer`/`Product` | Preserves history while linking to live records |
| Cart with a few dozen lines | Embed `CartLine`, store `productId` | Add/remove lines with `Cart`; bounded size |
| Customer's order list | Separate `Order`, `customerId` field, index | Enables pagination and avoids bloating `Customer` |
| Product with millions of Reviews | Separate `Review` with `productId`, `Product` keeps small summary | Avoids hot documents; easier pagination/moderation |
| Profile info used in many places | Separate `Customer` document, reference by key | Single source of truth |
| Confirmed delivery address | Snapshot embedded in `Order` | Unchanged when `Customer` updates profile |
| Small, unique tag list | `Set<String>` embedded in `Product` | Single read; bounded count |
| High-contention inventory data | Separate `Inventory`, `Order` references SKU/Product | Optimizes write paths and stock consistency |

The crux of hybrid modeling is identifying **which fields represent immutable history** and **which must always reflect current state**. When those two groups have different purposes, forcing pure referencing or pure embedding across all relationships causes business bugs.

## 13. Common Mistakes

1. **Embedding all Orders inside Customer.** As history grows without bound, the `Customer` document bloats and pagination suffers. Store `Order` separately with `customerId` and an index.
2. **Storing only `productId` in confirmed Orders.** When `Product` changes name or price, purchase-time figures cannot be reconstructed without snapshots. Store required historical fields in `OrderLine`.
3. **Embedding the entire Product in every OrderLine.** Duplicates unneeded attributes, inflates size, and creates confusion about syncing. Snapshot only invoice-relevant fields.
4. **Assuming an ID string is a foreign key.** Couchbase does not automatically enforce existence or cascade deletes. Validate and define deletion policies in the business layer.
5. **Assuming Spring Data auto-JOINs `customerId`.** Repositories read `Order` using `Order`'s own mapping; references must be fetched explicitly.
6. **Calling `findById` in a large unbounded loop.** Causes N+1 reads and latency; deduplicate, bound concurrency, cache, or choose an appropriate query/read model.
7. **Forgetting indexes for queries on reference fields.** `findById` uses KV, while finding `Order` by `customerId` usually needs a secondary index.
8. **Omitting `@Version` when multiple writers edit a large root.** Writes based on stale snapshots risk losing updates. Use CAS/optimistic locking or redesign hot aggregates.
9. **Keeping data with independent TTLs inside long-lived documents.** Document TTL does not expire individual array items; split documents or check business expiration timestamps.
10. **Wrapping every reference update in transactions.** Increases overhead without fixing the model. Only group documents in a transaction when invariants truly demand it.
11. **Changing document keys when display attributes change.** Every existing reference breaks. Choose stable IDs decoupled from mutable names, phone numbers, or emails.
12. **Spreading copies of live state without an update mechanism.** Define the source of truth, update events, retries/idempotency, or read directly when freshness is required.

## 14. Practice Exercise: Modeling an Online Course Platform

An online learning platform has:

- `Course`: course title, short description, up to 20 `Section`s; each section has several `LessonRef`s with `lessonId` and ordering.
- `Lesson`: potentially long content, edited independently, with version history.
- `Instructor`: instructor profile, may teach many courses, details updated frequently.
- `Enrollment`: each student generates many progress updates and statuses per course.
- The Course detail screen needs fast section structure; the Lesson detail screen loads lesson content only when the learner opens it.

**Task:** choose embed vs. reference for each relationship and explain the access paths.

### Suggested Solution

- **Course** is the root. Embed **Section** and the list of `LessonRef {lessonId, position}` in `Course` because they are bounded and usually read together with the course outline.
- **Lesson** is a separate document because content is large, edited/versioned independently, and users only load it upon opening a lesson. `Course` stores only `lessonId`.
- **Instructor** is a separate document; `Course` stores `instructorId`, optionally embedding an instructor-name snapshot if the UI needs fast reads with an update policy or acceptable historical naming.
- **Enrollment/Progress** is a separate document per student/course or partitioned to fit write frequency, never embedded inside `Course` which is read concurrently by all learners.
- **Access:** Course detail performs a KV read on `Course` by ID, obtaining section/lesson IDs immediately; Lesson detail performs a KV read on `Lesson`; an instructor's course list uses SQL++ filtering `instructorId` with an index or a read model.

Illustrative `Course` JSON:

~~~json
{
  "title": "Spring Data Couchbase",
  "instructorId": "instructor::42",
  "sections": [
    {
      "title": "Document Modeling",
      "lessons": [
        {"lessonId": "lesson::embed-reference", "position": 1},
        {"lessonId": "lesson::cas", "position": 2}
      ]
    }
  ]
}
~~~

Here `sections` and the `lessons` inside them are **course structure value lists**, while `lessonId` points to independent `Lesson` content. Naming the Java type `LessonRef` helps prevent accidentally embedding full `Lesson` bodies.

### Self-Check Questions

1. **If OrderLine is embedded, does it have its own CAS?** No. CAS belongs to the containing `Order` document.
2. **Does storing `productId` in Order enforce foreign-key integrity?** No. You must add validation and missing-reference policies.
3. **Why keep both `productId` and `unitPriceAtPurchase`?** The ID links to the live `Product`, while the price snapshot preserves accurate transaction history.
4. **Does reading Order via `findById` need a secondary index?** No, because it is a key-based KV operation.
5. **Does finding all Orders with a given `customerId` need an index?** Usually yes; it filters by a JSON field rather than `Order`'s key.
6. **What should you do if Product's Review array grows unboundedly?** Move `Review` to its own document, index by `productId`, and paginate.
7. **Do two consecutive `save` calls on Order and Inventory form a transaction?** No. You must configure transactions or design a coordinated workflow.
8. **Does a 15-minute TTL on Cart expire one line item earlier than others?** No. TTL applies to the entire `Cart` document.
9. **Do reactive APIs automatically eliminate N+1 reads or handle consistency?** No; you still must design request counts, concurrency, and transaction boundaries.

## 15. Pre-Deployment Checklist

- [ ] List read/write APIs with target frequency and latency.
- [ ] Identify invariants, aggregate roots, and child data lifecycles.
- [ ] Decide embed, reference, snapshot, or read model for each relationship.
- [ ] Set upper bounds on size, element count, and write contention for embedded documents.
- [ ] Use stable document keys; know the exact target collection of every reference.
- [ ] Design key-based reads first and reference/array queries second; inspect indexes and `EXPLAIN`.
- [ ] Define behavior when a referenced document is deleted, expired by TTL, or temporarily unavailable.
- [ ] Use `@Version`/CAS when roots have concurrent writers; evaluate transactions if modifying multiple documents.
- [ ] Define the source of truth, snapshot fields, and synchronization policies for read models.
- [ ] Measure p95 latency, payload sizes, KV/JOIN counts, index lag, and conflict rates under real workloads.
- [ ] Test read–write round-trips, deleted references, Product updates after Order creation, and concurrent writes.

## Official References

- [Couchbase — Document Data Model](https://docs.couchbase.com/server/current/learn/data/document-data-model.html): JSON structure, embedding/referencing, and the document-oriented perspective.
- [Couchbase — Key-Value Operations](https://docs.couchbase.com/server/current/guides/kv-operations.html): accessing documents directly by key.
- [Couchbase — SQL++ JOIN](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/join.html): JOIN types, including lookup JOINs by document key.
- [Couchbase — SQL++ CREATE INDEX](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/createindex.html): indexes on JSON fields and array expressions.
- [Spring Data Couchbase — Modeling Entities](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): mapping `@Document`, `@Id`, fields, and optimistic locking.
- [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): KV, repository methods, and queries.
- [Spring Data Couchbase — Transactions](https://docs.spring.io/spring-data/couchbase/reference/couchbase/transactions.html): multi-document transactions and limits to consider.
