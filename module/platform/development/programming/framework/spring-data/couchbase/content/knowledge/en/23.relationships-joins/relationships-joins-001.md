# Embedding Documents, Key References, and On-Demand Denormalization in Spring Data Couchbase

In relational databases, development teams typically start with tables, foreign keys, and `JOIN`. With Couchbase, a more suitable starting point is **data access patterns**: what the application needs to fetch together, which objects are updated independently, how large the number of related elements can grow, and how consistent the data needs to be when changes occur.

Three key techniques for representing relationships between entities in Couchbase are:

1. **Embedding:** placing nested objects or arrays directly inside the parent document so they can be read or modified as a single unit of data.
2. **Key referencing:** storing the document ID of the related entity, accessing it via the KV API or combining data via SQL++ when needed.
3. **Intentional denormalization:** storing a subset of fields from another entity to optimize queries or preserve a historical snapshot, accompanied by a policy for handling changes in the source data.

No single option is best for every relationship. Embedding everything can create oversized documents and write hot spots; referencing everything can force the application to perform many round-trip reads; duplicating everything leads to synchronization overhead and data drift.

This lesson belongs to the **Relationships and JOINs** chapter of the **SPRING_DATA_COUCHBASE** module. It connects to document mapping, repositories, `CouchbaseTemplate` and SQL++, bucket/scope/collection design, secondary indexes, TTL, CAS, transactions, and the reactive API. The overarching goal is to **choose a data model suited to each read–write pattern and operational requirement**, rather than replicating relational structures verbatim from an SQL DBMS.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the differences between embedding objects, referencing document IDs, and denormalizing data in Couchbase.
2. Choose representations for one-to-one, one-to-many, and many-to-many relationships based on cardinality, lifecycle, read/write frequency, and data ownership.
3. Organize Spring Data Couchbase entities with `@Document`, `@Id`, `@Scope`, and `@Collection`; distinguish a reference ID field from automatic relationship loading.
4. Access relationships via KV repositories, `CouchbaseTemplate`, or SQL++ `JOIN ... ON KEYS`; distinguish `JOIN` from `UNNEST` on embedded arrays.
5. Determine how to index the filtering side, lookup side, and collections holding separated elements.
6. Design rules for synchronization, snapshot refresh, deletion/TTL, CAS, transactions, and handling broken relationships.
7. Recognize when to move a large embedded array into a separate collection or create a denormalized read model.

## 2. Business Scenario: Customers, Orders, Order Lines, and Products

Suppose an e-commerce system stores data in the `commerce` bucket:

```text
commerce
├── scope crm
│   └── collection customers
├── scope catalog
│   └── collection products
└── scope sales
    ├── collection orders
    ├── collection order_lines   (only when line items need to be split)
    └── collection order_views   (only when a read model is needed)
```

There are three groups of data with different behaviors:

| Data | Primary Need | Change Characteristics |
| --- | --- | --- |
| Customer | View profile, email, display name, and default address | Name/email/address may change |
| Order | Read details, status, checkout price, shipping address at purchase time | Status changes; locked-in price carries historical meaning |
| Product | Look up existence, current price, description, and catalog | Price and name may change over time |

Example customer document, ID `customer::C-42` at `commerce.crm.customers`:

```json
{
  "_class": "customer",
  "tenantId": "TENANT-A",
  "displayName": "Nguyen An",
  "email": "an@example.test",
  "defaultAddress": {
    "city": "Ha Noi",
    "district": "Ba Dinh"
  }
}
```

Product document, ID `product::SKU-42` at `commerce.catalog.products`:

```json
{
  "_class": "product",
  "tenantId": "TENANT-A",
  "sku": "SKU-42",
  "name": "Insulated bottle",
  "currentPrice": 390000,
  "status": "ACTIVE"
}
```

Order document, ID `order::1001` at `commerce.sales.orders`:

```json
{
  "_class": "salesOrder",
  "tenantId": "TENANT-A",
  "customerId": "customer::C-42",
  "customerNameAtPurchase": "Nguyen An",
  "status": "PAID",
  "createdAt": "2026-11-20T08:15:00Z",
  "shippingAddress": {
    "city": "Ha Noi",
    "district": "Ba Dinh",
    "line1": "12 Example Street"
  },
  "items": [
    {
      "lineId": "L1",
      "productId": "product::SKU-42",
      "productNameAtPurchase": "Insulated bottle",
      "unitPriceAtPurchase": 350000,
      "quantity": 2
    }
  ],
  "total": 700000,
  "currency": "VND"
}
```

This order document intentionally **combines all three techniques**:

- `shippingAddress` and `items` are **embedded** data, serving full order reads and storing information that must be locked in per order.
- `customerId` and `productId` are **referenced document IDs**, used when the current customer or product profile is needed.
- `customerNameAtPurchase`, `productNameAtPurchase`, and `unitPriceAtPurchase` are **snapshot denormalized** data, not intended to always match current catalog values.

This is an illustrative model, not a mandatory schema. Prefixing document IDs is merely a convention for readability; you must ensure IDs do not collide and have clear tenant scoping in a real architecture.

## 3. Choosing a Model from Data Access Questions

### 3.1. Four Decision Axes

Before writing Java entities, answer:

| Question | Favors Embedding | Favors Referencing |
| --- | --- | --- |
| **Read together?** | Child data is almost always returned with the parent | Child data is frequently accessed separately |
| **Lifecycle?** | Child belongs to the parent and is usually deleted with it | Entity has an independent lifecycle/owner |
| **Scale?** | Small number of elements with a clear upper bound | Large or unbounded number of elements |
| **Updates?** | Changes together with the parent, low write contention | Independent or high-frequency updates |

Add a fifth axis: **historical meaning and freshness**. A field that must remain fixed at order creation time may need to be copied into the order; information that must always be current, such as present account status, should have a clearly designated source of truth and an appropriate fetch/sync strategy.

### 3.2. Quick Selection Table

| Problem | Reasonable Starting Choice | Why |
| --- | --- | --- |
| Shipping address locked in per order | Embed snapshot into order | Part of order history and read with the order |
| A few bounded line items in an order | Embed `items` array | Read/write a small aggregate |
| Customer profile reused across many orders | Reference via `customerId` | Customer has its own lifecycle and update ownership |
| Product price and name at purchase time | Embed price/name snapshot while keeping `productId` | Prevents old invoices from changing when catalog updates |
| 100,000 events for a single order | Separate events collection, referencing `orderId` | High cardinality, independent writes and pagination |
| Dashboard list frequently needing customer names | Denormalized read model with a freshness contract | Avoids repeated joins, though copies must be maintained |
| Fetching an order by a known ID | KV `findById` | No query index needed just to look up an ID |

This is a design starting point. If the workload or consistency requirements differ, the choice may change.

## 4. Embedding Objects and Arrays: Treating the Order as an Aggregate

### 4.1. Reading One Document Fetches the Entire Aggregate

With `shippingAddress` and `items` stored inside the order:

```sql
SELECT META(o).id AS orderId,
       o.status,
       o.shippingAddress,
       o.items,
       o.total
FROM `commerce`.`sales`.`orders` AS o
USE KEYS "order::1001";
```

Or use repository `findById("order::1001")` over KV. When the ID is known, KV is usually the direct access path; no Query Service secondary index is required for this operation.

A single document represents data managed together. When the application updates the entire document as a single successful KV mutation, there is no case where only half of that mutation is applied. However, write-conflict control remains important when multiple requests concurrently update the `items` array or `status`.

### 4.2. Why Should the Shipping Address Be Embedded?

A customer's default address can change, but the address used to deliver an order on Nov 20 must be retained for shipping lookup, reconciliation, and disputes. If you only store `customerId` and always read the current `defaultAddress`, the system might display **the new address on an old order**.

Therefore:

```json
{
  "customerId": "customer::C-42",
  "shippingAddress": {
    "city": "Ha Noi",
    "district": "Ba Dinh",
    "line1": "12 Example Street"
  }
}
```

is a choice with business meaning: `shippingAddress` is an **order snapshot**, not a copy that must stay continuously synchronized with the customer profile.

### 4.3. Why Are Line Item Arrays Both Useful and Risky?

Embedding `items` works well when:

- The maximum number of line items is manageable.
- Line items are tightly bound to the order and are typically read with the order.
- Most line item changes happen within the same order update flow.
- There is no frequent need to paginate individual line items across requests.

However, be cautious when `items` grows unbounded, multiple actors concurrently edit different elements, or individual items need to be read independently. A change in a large array can mean processing more data, increasing document size, and making update conflicts harder to resolve.

Couchbase enforces document size limits depending on version and configuration. Do not rely on "there are only 10 items right now" if the business could allow hundreds of thousands of items in the future.

### 4.4. Querying Inside an Array Is Not a `JOIN` Between Two Collections

Find orders containing a SKU:

```sql
SELECT META(o).id AS orderId, o.status
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "TENANT-A"
  AND ANY i IN o.items
      SATISFIES i.productId = "product::SKU-42"
      END;
```

If you need one result row per line item, use `UNNEST`:

```sql
SELECT META(o).id AS orderId,
       i.lineId,
       i.productId,
       i.quantity
FROM `commerce`.`sales`.`orders` AS o
UNNEST o.items AS i
WHERE o.tenantId = "TENANT-A"
  AND i.productId = "product::SKU-42";
```

`ANY` returns **matching parent documents**; `UNNEST` expands array elements into **separate rows**. The two operations have different semantics and cardinality. `UNNEST` does not require creating a separate `items` collection: the data already resides inside the order JSON.

## 5. Document ID References: When Data Has an Independent Lifecycle

### 5.1. Store the ID, Not the Entire Customer in Every Order

The order keeps only:

```json
{
  "tenantId": "TENANT-A",
  "customerId": "customer::C-42",
  "status": "PAID"
}
```

The customer is stored independently in `commerce.crm.customers`. Thus, when a customer's email changes, you do not need to update the email across thousands of orders unless the order intentionally stores a historical email.

**A reference ID is not a self-enforced foreign key.** An order document can contain a `customerId` that does not exist, has been deleted, or belongs to another tenant if the application does not enforce it. Couchbase does not automatically enforce SQL-style foreign key constraints simply because a `customerId` string exists.

### 5.2. Use KV Lookups When Both IDs Are Known

A flow that fetches order details and the customer name:

```text
GET order::1001 from sales.orders
    |
    +-- customerId = customer::C-42
           |
           +-- GET customer::C-42 from crm.customers
    |
    +-- combine results in service
```

This can be two KV reads from two collections. For a detail screen, the cost is simple and predictable. If a list page displays 100 orders from 100 customers, issuing an independent KV read per row can cause **N+1 reads** in the service layer. In that case, consider bulk fetching, a SQL++ join, or a read model.

### 5.3. Do Not Treat References Like ORM Auto-Loaded Associations

A Java field:

```java
private String customerId;
```

is **an ID value**. It does not automatically become a navigation property with lazy loading, cascade save/delete, or foreign-key constraints like a JPA/Hibernate model. Specific association helpers depend on the version/library, but the safe baseline design here is that **the application explicitly decides when to fetch the customer and how to handle missing results**.

If you use an API/library with dedicated reference-mapping features, you must still evaluate how it generates queries, its latency, and its data lifecycle; never assume a JOIN comes for free.

## 6. Intentional Denormalization: Read Cache or Business Snapshot?

Two kinds of duplication look similar in JSON but require different update policies.

### 6.1. Immutable Snapshot Tied to a Business Event

When a customer buys a product priced at 350,000 VND, the catalog might raise the price to 390,000 VND the next day. If the order only referenced `productId` and always read `currentPrice` from the catalog, old invoices would be calculated incorrectly.

Therefore, the line item should store:

```json
{
  "productId": "product::SKU-42",
  "productNameAtPurchase": "Insulated bottle",
  "unitPriceAtPurchase": 350000,
  "quantity": 2
}
```

`productId` provides access to the current catalog item, while `unitPriceAtPurchase` and `productNameAtPurchase` preserve transaction details. If business policy allows invoice adjustments, that must be an explicitly managed event/workflow, not an automatic snapshot sync whenever catalog prices change.

### 6.2. Duplicated Copy to Speed Up Reads Requires a Refresh Rule

A dashboard often displays the customer name right next to the order:

```json
{
  "customerId": "customer::C-42",
  "customerDisplayNameCache": "Nguyen An",
  "customerProfileVersion": 12
}
```

This is a **read cache/denormalized field** that may need updating when the customer changes their name. Unlike `customerNameAtPurchase`, `customerDisplayNameCache` reflects the current name **within an acceptable staleness window**.

You must define:

- **Source of truth:** `commerce.crm.customers`.
- **Unit of replication:** which fields are copied and which are not.
- **Update trigger:** profile update, event, sync job, or on-demand refresh.
- **Acceptable lag:** a few seconds, a few minutes, or immediate consistency?
- **Stale-overwrite protection:** version, CAS, or event sequencing.
- **Repair capability:** backfill/reconciliation if a consumer misses events.

If the application cannot maintain the duplicated copy, prefer reading the reference directly or keeping an immutable snapshot whose field name clearly communicates its meaning.

### 6.3. Distinguish Both Name Fields at Design Time

| Field | Meaning | Updated When Customer Changes Name? |
| --- | --- | --- |
| `customerId` | Reference key to Customer | Usually no; changing customers is a different operation |
| `customerNameAtPurchase` | Name captured at purchase time | No, except under controlled historical adjustment |
| `customerDisplayNameCache` | Current name copied to optimize reads | Yes, according to the refresh policy |
| `Customer.displayName` | Source of truth for current name | Yes, whenever the profile is edited |

Using the same field name `customerName` for both a snapshot and a cache makes the update policy ambiguous. Naming fields to reflect the **data contract** helps prevent business bugs.

## 7. Modeling One-to-One, One-to-Many, and Many-to-Many Relationships

### 7.1. One-to-One or One-to-Few

For example, a payment record has one `billingAddress` and one `shippingAddress` per order. If they are tightly coupled to the order, relatively small, and rarely updated independently, embedding is appropriate.

If an object requires different access permissions, contains sensitive data, or has a different deletion lifecycle (e.g., an identity verification record), consider a separate collection even if the relationship is one-to-one. **Low cardinality alone does not dictate embedding.**

### 7.2. Bounded One-to-Many

An order has 1–20 line items, and reading order details almost always requires the whole list: embedding `items` can save reads and simplify integrity within a single aggregate.

Still, verify business thresholds. If the product allows tens of thousands of lines per order, the initial embedding strategy may no longer hold.

### 7.3. Unbounded One-to-Many

An order could accumulate tens of thousands of status/fulfillment events over years. Instead of growing an `events` array forever inside the document:

```json
{
  "orderId": "order::1001",
  "eventType": "STATUS_CHANGED",
  "eventTime": "2026-11-20T09:00:00Z"
}
```

store each event under its own ID in `commerce.sales.order_events`. It can then be paginated and indexed:

```sql
CREATE INDEX ix_events_by_order_time
ON `commerce`.`sales`.`order_events`(
    `tenantId`,
    `orderId`,
    `eventTime` DESC
);
```

Referencing `orderId` lets you query related events without updating the parent document on every appended event.

### 7.4. Many-to-Many

For example, users follow multiple wishlists, and a product belongs to multiple wishlists. If the relationship count is large or requires metadata such as follow timestamp and role, you can represent a **link document**:

```json
{
  "tenantId": "TENANT-A",
  "listId": "wishlist::W-9",
  "productId": "product::SKU-42",
  "addedAt": "2026-11-20T12:00:00Z"
}
```

Store it in the `wishlist_items` collection with a deterministic/unique document ID per business rules, such as one derived from the `listId`–`productId` pair. Consider ID escaping/normalization to avoid collisions and avoid exposing sensitive information.

One index for "products in a list" and another for "lists containing a product" may be needed, though you should only create them when real queries exist:

```sql
CREATE INDEX ix_wishlist_items_by_list
ON `commerce`.`sales`.`wishlist_items`(
    `tenantId`, `listId`, `addedAt` DESC
);

CREATE INDEX ix_wishlist_items_by_product
ON `commerce`.`sales`.`wishlist_items`(
    `tenantId`, `productId`
);
```

Indexes on the `wishlist_items` collection do not automatically index `products` or `orders`.

## 8. Spring Data Couchbase: Embedded Mapping and Reference Fields

### 8.1. Order Entity Using Embedding and Reference IDs

Java example:

```java
import java.time.Instant;
import java.util.List;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.TypeAlias;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@TypeAlias("salesOrder")
@Scope("sales")
@Collection("orders")
public class SalesOrder {
    @Id
    private String id;

    @Version
    private Long version;

    private String tenantId;
    private String customerId;
    private String customerNameAtPurchase;
    private String status;
    private Instant createdAt;
    private ShippingAddress shippingAddress;
    private List<OrderLine> items;
    private long total;

    // Constructors, getters, and setters omitted.
}
```

`ShippingAddress` and `OrderLine` are plain value classes mapped into nested JSON fields:

```java
public class ShippingAddress {
    private String city;
    private String district;
    private String line1;
    // Constructors, getters, and setters omitted.
}

public class OrderLine {
    private String lineId;
    private String productId;
    private String productNameAtPurchase;
    private long unitPriceAtPurchase;
    private int quantity;
    // Constructors, getters, and setters omitted.
}
```

In this model, `OrderLine` is **not** a separate Couchbase entity and has no separate repository. Spring Data stores the `items` list as nested objects inside the `SalesOrder` document. When reading an order by ID, the line item data is already inside the same JSON.

`@Version` on a Couchbase entity is used by Spring Data to support CAS-based optimistic concurrency under the appropriate version mechanism; how metadata is stored and handled should be verified against your Spring Data Couchbase version. CAS detects overwriting a stale version, rather than automatically merging array changes from two concurrent requests.

### 8.2. Independent Customer Entity

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.TypeAlias;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@TypeAlias("customer")
@Scope("crm")
@Collection("customers")
public class Customer {
    @Id
    private String id;
    private String tenantId;
    private String displayName;
    private String email;
    // Constructors, getters, and setters omitted.
}
```

The `commerce` bucket is not inferred automatically from `@Scope`/`@Collection`; it must come from the active Couchbase/operations mapping configuration. If orders and customers belong to different buckets, the bucket must be specified explicitly on each access path.

### 8.3. Repositories Read Relationships Only When the Service Requests Them

```java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface SalesOrderRepository
        extends CouchbaseRepository<SalesOrder, String> {
}

public interface CustomerRepository
        extends CouchbaseRepository<Customer, String> {
}
```

The service can fetch both documents by ID:

```java
import java.util.Optional;

public class OrderDetailsService {
    private final SalesOrderRepository orders;
    private final CustomerRepository customers;

    public OrderDetailsService(
            SalesOrderRepository orders,
            CustomerRepository customers) {
        this.orders = orders;
        this.customers = customers;
    }

    public Optional<OrderWithCustomer> findByOrderId(String orderId) {
        return orders.findById(orderId)
                .map(order -> {
                    Customer customer = customers
                        .findById(order.getCustomerId())
                        .filter(c -> c.getTenantId().equals(order.getTenantId()))
                        .orElse(null);
                    return new OrderWithCustomer(order, customer);
                });
    }

    public record OrderWithCustomer(SalesOrder order, Customer customer) {}
}
```

This snippet relies on the omitted entity getters and Java records (Java 16+). Returning `customer = null` is an **illustrative policy** when a reference is no longer valid or the tenant does not match; a real API might choose a `404` error, snapshot fallback, or data warning depending on business requirements.

Important: because these are **two independent reads**, you cannot assume the result reflects a single system-wide snapshot timestamp. If multi-document transactional consistency is needed, design dedicated access/transactions using the supported Couchbase APIs.

### 8.4. For Multiple Orders, Avoid the N+1 Loop

A typically slow pattern:

```java
for (SalesOrder order : ordersPage) {
    Customer c = customerRepository
        .findById(order.getCustomerId())
        .orElse(null);
    // Build one row of the list page.
}
```

This can trigger one KV read per order. If multiple orders belong to the same customer, **deduplicate `customerId` values**, fetch in batches, or use an appropriate join/read model. `findAllById` and specific bulk/reactive APIs must be used according to your version; do not assume a bulk API translates to a single physical round trip.

Beyond total read counts, measure p95 latency, concurrency, timeouts, distinct customer counts, and data distribution. In some cases a SQL++ join query is cleaner; in others, a few KV lookups combined with cached data perform better.

## 9. SQL++ `JOIN ... ON KEYS`: Combining Two Keyed Documents

### 9.1. Key Join When the Right Side Is Looked Up by Document ID

An order holds `customerId = "customer::C-42"`, matching the customer's document ID. SQL++ can use a **key join**:

```sql
SELECT META(o).id AS orderId,
       o.status,
       o.createdAt,
       META(c).id AS customerId,
       c.displayName AS customerName
FROM `commerce`.`sales`.`orders` AS o
JOIN `commerce`.`crm`.`customers` AS c
  ON KEYS o.customerId
WHERE o.tenantId = "TENANT-A"
  AND c.tenantId = o.tenantId
ORDER BY o.createdAt DESC
LIMIT 20;
```

Meaning:

- `orders` is the left side; each order's `customerId` points to the right-side document ID.
- `JOIN ... ON KEYS o.customerId` joins by the customer document's key, not by an SQL column with a foreign key constraint.
- `c.tenantId = o.tenantId` is a same-tenant guard in this example. Business authorization must still be enforced at the service/API layer.
- With an inner join, an order **without a matching customer** produces no result row.

This is a sample SQL++ query using full collection paths. To optimize in practice, inspect `EXPLAIN` on your Couchbase version, the index serving filtering/sorting on the order side, and the customer lookup path.

### 9.2. `LEFT JOIN` When Orders Must Be Kept Even If the Customer Is Gone

In systems with customer deletion/archival policies, historical orders may still need to be displayed. For example:

```sql
SELECT META(o).id AS orderId,
       o.customerNameAtPurchase AS nameAtPurchase,
       c.displayName AS currentCustomerName
FROM `commerce`.`sales`.`orders` AS o
LEFT JOIN `commerce`.`crm`.`customers` AS c
  ON KEYS o.customerId
WHERE o.tenantId = "TENANT-A"
  AND o.status = "PAID"
LIMIT 20;
```

For an order missing its customer, fields from the customer side in the result may be `MISSING`/`NULL` depending on projection and SQL++ semantics. If the API needs a fallback value, you can use an expression like `COALESCE` in the projection after agreeing on how missing data should be handled.

**Note:** Adding `AND c.tenantId = o.tenantId` in the `WHERE` clause of a left join without handling the missing-customer case can filter out unmatched orders, making it behave like an inner join. To preserve orders, design predicates and fallbacks carefully and test the `MISSING` case.

### 9.3. `JOIN ... ON` Using a Non-ID Condition

When joining by an attribute—for example, the customer has an `externalCode` field and the order stores `customerExternalCode`—an ANSI join form may be required:

```sql
SELECT META(o).id AS orderId, c.displayName
FROM `commerce`.`sales`.`orders` AS o
JOIN `commerce`.`crm`.`customers` AS c
  ON o.customerExternalCode = c.externalCode
WHERE o.tenantId = "TENANT-A"
  AND c.tenantId = o.tenantId;
```

This query does **not** hold the right-side document key inside the order, so it is not a key join. You must check indexes on `externalCode`, tenant filtering, cardinality, join plans, and the risk of duplicate codes. If storing a stable customer document ID is feasible, ID referencing usually makes the relationship clearer.

Do not assume every `JOIN` is slow or every key join is fast: cost also depends on left-side row counts, projected fields, data shape, indexes, and the execution plan.

## 10. `UNNEST` vs. `JOIN`: Working with Embedded Data

Comparing the models:

```text
Order + embedded items:
  orders JSON -> UNNEST o.items -> individual items within the same document

Order + referenced Customer:
  orders.customerId -> JOIN customers ON KEYS -> document in another collection
```

### 10.1. Do Not Confuse Row Count with Order Count

An order with 3 items produces 3 rows under `UNNEST`. Placing `LIMIT 20` after `UNNEST` limits **item rows**, not necessarily 20 distinct orders.

Example:

```sql
SELECT META(o).id AS orderId,
       i.lineId,
       i.productId
FROM `commerce`.`sales`.`orders` AS o
UNNEST o.items AS i
WHERE o.tenantId = "TENANT-A"
ORDER BY o.createdAt DESC
LIMIT 20;
```

When the UI asks for "the 20 newest orders," fetch 20 orders first and decide the appropriate item-expansion step; do not blindly apply `LIMIT 20` to unnested results and treat it as 20 orders. Test with multi-item orders and empty arrays.

### 10.2. Two-Level Nested Arrays

If an order has `packages[*].lines[*]`, you can apply `UNNEST` multiple times. However, cardinality multiplies across levels; huge intermediate row counts can make `ORDER BY`, aggregation, or pagination expensive.

If screens routinely browse all line items of an order with deep pagination, a separate `order_lines` model may fit better than deeply nested arrays; an index on `orderId` will then serve the read path.

## 11. Splitting Elements into Separate Documents When Arrays Grow Large

### 11.1. Independent `order_lines` Model

Instead of embedding all line items, each line is stored in `commerce.sales.order_lines`:

```json
{
  "_class": "orderLine",
  "tenantId": "TENANT-A",
  "orderId": "order::1001",
  "lineId": "L1",
  "position": 1,
  "productId": "product::SKU-42",
  "productNameAtPurchase": "Insulated bottle",
  "unitPriceAtPurchase": 350000,
  "quantity": 2
}
```

The order retains the total, status, and order-level metadata. Each line has its own ID and can be read, written, and paginated independently. A query:

```sql
SELECT META(l).id AS lineDocumentId,
       l.lineId, l.position, l.productId,
       l.quantity, l.unitPriceAtPurchase
FROM `commerce`.`sales`.`order_lines` AS l
WHERE l.tenantId = "TENANT-A"
  AND l.orderId = "order::1001"
ORDER BY l.position ASC
LIMIT 50;
```

Candidate index:

```sql
CREATE INDEX ix_order_lines_by_order_position
ON `commerce`.`sales`.`order_lines`(
    `tenantId`, `orderId`, `position` ASC
);
```

### 11.2. Benefits and Trade-Offs

**Benefits:** no need to read every line item just to fetch the first page, avoids oversized parent documents, makes independent updates easier, and allows resource allocation per collection.

**Trade-offs:** one order now spans **multiple documents**. Creating the order and its lines is no longer a single atomic KV mutation. You must decide:

- Whether to use a transaction when full order/line creation must be guaranteed?
- Whether intermediate states are acceptable, and if so, how to prevent incomplete orders from being shown?
- When an order is deleted, how are remaining lines handled?
- How is `total` updated and reconciled against the lines?
- Is an idempotency key needed so line-creation retries do not create duplicates?

**Do not split arrays just because "NoSQL should never embed."** Split only when size limits, independent access needs, concurrency, or pagination make embedding impractical.

## 12. Indexing for Each Relationship Modeling Pattern

### 12.1. ID References and Key Joins

If an order holds `customerId` as a document ID, the customer side can be looked up by key in a key join or via KV. You do not need a secondary index on `customers.id` just to look up by document ID; `@Id` is metadata for KV lookups, not a requirement for a SQL++ primary index.

However, a query that finds **all orders for a customer**:

```sql
SELECT META(o).id AS orderId, o.createdAt, o.status
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "TENANT-A"
  AND o.customerId = "customer::C-42"
ORDER BY o.createdAt DESC
LIMIT 20;
```

should consider an index on **the side holding the reference**:

```sql
CREATE INDEX ix_orders_by_customer_time
ON `commerce`.`sales`.`orders`(
    `tenantId`, `customerId`, `createdAt` DESC
);
```

This index is completely different from a KV lookup fetching a customer by ID. One serves **finding many orders by reference**, while the other serves **fetching a specific customer**.

### 12.2. Looking Up Customers by Attribute

If a query finds a customer by email:

```sql
SELECT META(c).id AS customerId, c.displayName
FROM `commerce`.`crm`.`customers` AS c
WHERE c.tenantId = "TENANT-A"
  AND c.email = "an@example.test";
```

candidate index:

```sql
CREATE INDEX ix_customers_by_tenant_email
ON `commerce`.`crm`.`customers`(
    `tenantId`, `email`
);
```

This index belongs to the **customers collection**, whereas `ix_orders_by_customer_time` belongs to **orders**. There is no single secondary index that spans both collections automatically.

### 12.3. Querying Embedded Arrays

For `ANY ... SATISFIES` over `items`, an array index may be needed:

```sql
CREATE INDEX ix_orders_tenant_item_product
ON `commerce`.`sales`.`orders`(
    `tenantId`,
    DISTINCT ARRAY i.productId FOR i IN items END
);
```

Array indexes can grow in entry count with the number of elements and distinct values; if arrays are large or frequently updated, measure write overhead. `EXPLAIN` shows whether the query actually uses the array index or still fetches and filters full documents.

### 12.4. Read Models and Covering Indexes

A dashboard needing only order ID, status, timestamp, and customer name can use an `order_views` collection containing aggregated data. Indexes on `order_views` must be tailored to the dashboard's `WHERE`/`ORDER BY`, rather than mechanically copying indexes from `orders`.

In some cases, instead of building a separate read model, a covering index over denormalized fields directly on `orders` suffices. Both approaches increase maintenance overhead; measure and pick the simplest option that meets the SLA.

## 13. Consistency Across Multiple Documents

### 13.1. Single Document: Atomic Updates Do Not Mean Conflict-Free

Embedding an aggregate ensures a single document mutation includes all updated fields. However, if two requests read the same order version and modify `status` and `items`, the second write can overwrite the first without concurrency control.

CAS or optimistic locking via `@Version` detects concurrent edits and forces the application to retry or merge according to business logic. **CAS does not automatically merge two object graphs.**

### 13.2. Multiple Documents: Define Business Invariants

With separate orders and customers, changing a customer's name does not require a transaction across thousands of orders **if** orders only hold historical snapshots. If orders hold a current-name cache, updates can accept eventual consistency backed by events and drift repair.

By contrast, when creating an order and multiple separate `order_lines`, the requirement "an order in `CONFIRMED` status must have all lines included in `total`" is a multi-document invariant. That requires designing transactions, a multi-step write flow with intermediate states, or another mechanism aligned with consistency and availability goals.

### 13.3. Transactions Do Not Replace Relational Modeling

Couchbase provides transaction capabilities within supported scopes depending on SDK/server version. Still, you should not create complex multi-document schemas assuming "using transactions makes everything free." Transactions add complexity, latency/operation overhead, and retry/timeout handling; nor do they remove the need for SQL++ indexes.

Only use transactions when multi-operation atomicity is required and after verifying the API, limits, and commit/rollback semantics of your deployed version.

### 13.4. DCP, Events, and Read Model Synchronization

If maintaining `order_views` or `customerDisplayNameCache`, you can use application events or an appropriate CDC/streaming mechanism to update copies. The design must tolerate:

- Delayed, duplicate, or out-of-order events.
- Consumers pausing and later resuming.
- Source records being deleted or expiring.
- The same change being retried multiple times.
- Backfills running while live stream updates continue.

One approach is storing a controlled `sourceVersion`, timestamp, or sequence and making updates idempotent; reject older-version events overwriting newer state. Add a reconciliation job to detect and fix drifted copies.

### 13.5. TTL and Deleting Related Data

TTL on an order does not automatically delete the customer, and TTL on a customer does not automatically delete orders referencing that customer. Likewise, deleting an order does not automatically delete `order_lines` or `order_events` in separate collections.

Establish explicit policies:

| Relationship | When Source Is Deleted/Expired | Possible Policy |
| --- | --- | --- |
| Order → Customer | Customer no longer exists | Keep order and snapshot; flag missing reference |
| Order → Separate OrderLine | Order is deleted | Coordinated deletion or retain per retention policy |
| Customer → OrderView | Customer renames/is deleted | Refresh, mask data, or tombstone per policy |
| Product → Order item snapshot | Product discontinued | Keep locked-in price/name; current reference may be missing |

Especially for personal data, evaluate retention, access control, and deletion requirements under applicable regulations. Denormalization spreads copies across multiple collections, making deletion or policy updates harder to enforce.

### 13.6. Scan Consistency Is Separate from Atomicity

Global Secondary Indexes (GSI) are updated asynchronously. After saving an order, a SQL++ query searching by `customerId` might temporarily miss the mutation if using a mode that does not wait for the index to catch up:

| Scan Consistency | Meaning |
| --- | --- |
| `NOT_BOUNDED` | Does not wait for indexes to catch up with mutations before querying; may return stale results |
| `REQUEST_PLUS` | Waits for indexes to catch up with relevant mutations at query time; fresher data at the cost of higher latency |

This does not replace CAS or transactions. **CAS/transactions** govern write correctness; **scan consistency** controls how fresh the index view is when the Query Service reads it. When you already know the ID of a newly written document and need to read it back, a KV lookup is usually simpler than a SQL++ attribute query.

## 14. Reading Related Data: KV, SQL++ JOIN, or Read Model?

### 14.1. Comparing Execution Approaches

| Read Pattern | Best Suited For | Costs/Risks to Evaluate |
| --- | --- | --- |
| Single KV read for embedded aggregate | Single order detail page with items/address | Oversized documents, overlapping updates |
| Order KV then Customer KV | Detail page with few references | Multiple round trips, results from different points in time |
| Bulk KV across references | List page of orders, many distinct customer IDs | Memory, concurrency, mapping, and batch sizing |
| SQL++ `JOIN ... ON KEYS` | Joining by document ID with left-side filtering/sorting | Query planning, join cardinality, Fetch count |
| SQL++ ANSI `JOIN ... ON` | Joining on an attribute instead of document ID | May need GSI on join side and selective filters |
| `UNNEST` | Querying individual items of an embedded array | Expands intermediate rows, affects pagination |
| Denormalized read model | Read-heavy dashboard with stable projection | Events/CDC, sync lag, backfill, and storage |

Base decisions on real metrics: p95/p99 latency, KV fetch counts, entries scanned, join/unnest row counts, payload size transferred to Java, mutation throughput, and index/read-model maintenance cost.

### 14.2. Avoid Apples-to-Oranges Benchmarks

Comparing a `JOIN` returning full customer details against a KV lookup returning only order IDs tests two different data contracts. Align the projected fields, filters, page sizes, and freshness requirements. SQL++ `EXPLAIN` shows the planned execution; Query Profile/metrics show actual runtime cost.

### 14.3. Reactive Does Not Eliminate N+1 or Expensive JOINs

`ReactiveCouchbaseRepository` or reactive template/SDK APIs enable asynchronous execution. Yet writing:

```java
ordersFlux.flatMap(order ->
    reactiveCustomerRepository.findById(order.getCustomerId())
        .map(customer -> /* combine order and customer */ customer)
);
```

can still issue many KV reads. Reactive execution does not turn N lookups into a single read; you must actively bound concurrency, deduplicate IDs, batch, or switch to a join/read model when appropriate.

Measure both application concurrency and KV/Query Service load. Do not simply raise `flatMap` concurrency to mask latency if doing so overloads the cluster.

## 15. Access Control and Multi-Tenancy Across References

An ID like `customer::C-42` does not prove the customer belongs to the authenticated tenant. On every join or fetch across a reference:

1. Ensure the request is authenticated and authorized for the tenant.
2. Scope order queries by `tenantId` from a trusted context, never solely from client-supplied input.
3. Verify that referenced customer/product/line documents have a matching `tenantId` if tenants share collections.
4. Never expose sensitive fields simply because a document holds a reference ID.
5. Apply RBAC at the bucket/scope/collection level alongside business authorization checks.

An index containing `tenantId` speeds up filtering; it **does not replace authorization**. In multi-tenant schemas, maintain consistent ID conventions and watch for ID collisions across collections/tenants, even when collection names repeat across scopes.

Denormalizing names, emails, or customer details into orders also increases the number of places where access control and deletion requests must be enforced; copy only the minimum fields genuinely required by the API.

## 16. Evolving Relationship Models in Production

### 16.1. From Embedded Array to Separate Line Documents

If `items` outgrows design thresholds over time, a safe migration requires:

1. Defining the new schema, `order_lines` collection, and stable IDs for each line.
2. Creating indexes on the new collection before switching dependent queries.
3. Backfilling from `orders.items` to `order_lines` with idempotent retries.
4. Handling new mutations occurring during backfill (dual-write or controlled sync stream).
5. Reconciling item counts, unit prices, quantities, and totals between old and new models.
6. Canary/feature-flagging reads while monitoring latency and errors.
7. Removing old embedded data only after no code or jobs depend on it and rollback criteria are met.

Do not treat "the new index is online" as proof that data migration is complete; those are two independent steps.

### 16.2. Adding a Customer Snapshot to Historical Orders

When adding `customerNameAtPurchase` for historical data, determine **whether the true value at purchase time can be recovered**. Copying current `displayName` retroactively onto old orders fabricates history if customers have renamed themselves.

Options include:

- Recording the snapshot only for new orders.
- Backfilling from historical events/audit logs if a reliable source exists.
- Leaving `MISSING` on old orders with a UI fallback explicitly labeled "current name."

Do not label data `AtPurchase` if the system does not genuinely know its value at purchase time.

### 16.3. Data Versioning and Read Models

When introducing `customerDisplayNameCache` or `order_views`, roll out via *expand → backfill → validate → switch → observe → contract*. During transition, specify which schema the application reads and how new events stay synchronized.

Rolling back application code does not mean immediately dropping the new collection or index. Preserve recoverability and clean up only after confirming no application versions or batch jobs still depend on them.

## 17. Common Pitfalls and Diagnostics

| Symptom | Typical Cause | Resolution |
| --- | --- | --- |
| Order has an ever-growing nested array | Embedding an unbounded relationship | Review cardinality, split to a collection indexed by `orderId` |
| List page triggers hundreds of KV lookups | N+1 fetching customers per order | Deduplicate IDs, batch, SQL++ join, or read model |
| Customer rename changes old invoices | Only reading current name via reference | Store a historically meaningful snapshot |
| Customer rename does not update dashboard | Cached copy lacks a refresh mechanism | Events/CDC, versioning, retries, and reconciliation |
| Old order prices shift with catalog | `unitPriceAtPurchase` was not locked in | Store price snapshot at checkout |
| Order references a non-existent ID | No automatic FK enforcement | Validate on write, missing-reference policy, reconciliation job |
| `LEFT JOIN` drops orders missing a customer | Filtering customer fields in `WHERE` | Check join semantics and handle `MISSING` |
| `UNNEST` query returns "too many orders" | Each item becomes a separate row | Distinguish order count from item count, design pagination properly |
| Concurrent updates lose an item | Overwriting stale documents without CAS | Use optimistic locking and business retry/merge |
| Splitting lines creates "half-written orders" | Multiple documents are no longer atomic by default | Transactions or state machine with intermediate states |
| SQL++ join is slow despite ID-based customer lookup | Broad scan on order side, joining many rows | Check order-side filter index, `EXPLAIN`, and Query Profile |
| Newly saved order missing from query results | GSI has not caught up with mutation | Choose scan consistency or KV by ID where appropriate |
| Deleted customer's PII remains in order cache | Denormalized across places without retention policy | Inventory copied fields and enforce deletion workflows |

## 18. Hands-On Exercise: Designing Three Order Storage Approaches

### Step 1 — Define Read Contracts

Assume three screens:

| Screen | Required Data | Example Frequency |
| --- | --- | --- |
| Order details | All items, address, locked price, buyer name at purchase time | High |
| Order list | ID, status, createdAt, current customer name | Very high |
| Shipping timeline | Events for an order, paginated by timestamp | Medium, may grow long-term |

Decide whether each field should be embedded, referenced, or denormalized. Specifically explain why **price at purchase time** differs from **current customer name** regarding synchronization policy.

### Step 2 — Design Two Alternative Models

**Model A — embedded items:**

```json
{
  "customerId": "customer::C-42",
  "customerNameAtPurchase": "Nguyen An",
  "items": [
    {
      "productId": "product::SKU-42",
      "unitPriceAtPurchase": 350000,
      "quantity": 2
    }
  ],
  "total": 700000
}
```

**Model B — separate order lines:**

```text
sales.orders:
  order::1001 -> customerId, status, total

sales.order_lines:
  line::1001::L1 -> orderId=order::1001, price, quantity
  line::1001::L2 -> orderId=order::1001, price, quantity
```

Build a comparison table covering document count, KV reads for the detail screen, line pagination capability, update cost, and atomicity requirements. Do not force Model B to win: if orders always have only a few lines, Model A may be simpler and more efficient.

### Step 3 — Test a Key Join on References

Prepare customer and order documents in the two collections. Run:

```sql
EXPLAIN
SELECT META(o).id AS orderId,
       c.displayName AS customerName
FROM `commerce`.`sales`.`orders` AS o
JOIN `commerce`.`crm`.`customers` AS c
  ON KEYS o.customerId
WHERE o.tenantId = "TENANT-A"
  AND c.tenantId = o.tenantId;
```

Next, test `LEFT JOIN` and delete a customer in the lab. Compare remaining order counts, customer field values, and snapshot fallback strategies. **Do not** run deletion experiments in production.

### Step 4 — Test `ANY` and `UNNEST`

```sql
-- Orders that have an item containing productId
SELECT META(o).id AS orderId
FROM `commerce`.`sales`.`orders` AS o
WHERE ANY i IN o.items
      SATISFIES i.productId = "product::SKU-42"
      END;

-- Specific line items matching productId
SELECT META(o).id AS orderId, i.lineId, i.quantity
FROM `commerce`.`sales`.`orders` AS o
UNNEST o.items AS i
WHERE i.productId = "product::SKU-42";
```

Given an order containing two items with the same product ID, explain why the first query returns one order while the second can return two rows. Measure the plan, row count, and cost as the array grows.

### Step 5 — Design a Read Model for the List Page

Sketch the `order_views` document:

```json
{
  "tenantId": "TENANT-A",
  "orderId": "order::1001",
  "status": "PAID",
  "createdAt": "2026-11-20T08:15:00Z",
  "customerId": "customer::C-42",
  "customerDisplayNameCache": "Nguyen An",
  "customerProfileVersion": 12
}
```

Choose the source of truth, create/update triggers, event ordering, idempotent retry strategy, and reconciliation job. Simulate a version 13 name event followed by a late version 12 event; the system must prevent stale data from overwriting the newer copy.

### Step 6 — Design for Missing Data and Deletion

Write a plan for when:

- `customerId` does not exist yet the order is already paid.
- A product is discontinued while orders still need historical invoices.
- An order with many separate `order_lines` is canceled/deleted.
- `order_views` documents hold personal data while a customer requests deletion under applicable policy.

For each scenario, specify whether you need transactions, events, batch cleanup, tombstones, or snapshot fallback, and why.

### Self-Check Questions

1. Why is an order's `shippingAddress` usually better embedded than referencing `Customer.defaultAddress`?
2. Is `customerId` a foreign key automatically enforced by Couchbase?
3. Why can embedding an order's entire event history into an array cause long-term problems?
4. When should `productNameAtPurchase` and `unitPriceAtPurchase` be stored even though `productId` is already present?
5. What is the difference between `customerNameAtPurchase` and `customerDisplayNameCache`?
6. What kind of link does `JOIN ... ON KEYS` require? How does it differ from field-based `JOIN ... ON`?
7. How does `UNNEST` change cardinality, and why does `LIMIT 20` after unnesting not mean 20 orders?
8. How does splitting `order_lines` into a separate collection help pagination, and how does it affect atomicity?
9. Why can reactive `flatMap(findById)` still trigger N+1 lookups?
10. What problem does CAS solve when two requests concurrently modify the `items` array?
11. When are multi-document transactions needed, and when is eventual consistency with events acceptable?
12. Why does `REQUEST_PLUS` scan consistency not replace transactions/CAS?
13. What must be checked when deleting source data that has been denormalized across multiple collections?
14. Before deciding to add an index for a `JOIN`, which side's `EXPLAIN` and Query Profile should you inspect?

## 19. Summary

Designing relationships in Couchbase does not start with "how do I map every foreign key?", but with **aggregate boundaries and how the application actually reads and writes**:

- **Embed** when data is small, bounded, shares the same lifecycle, and is typically read/updated with the parent.
- **Reference by ID** when data has its own lifecycle, is reused, and needs independent access; choose KV lookups, bulk reads, or SQL++ `JOIN` according to need.
- **Denormalize** when you need historical snapshots or read-heavy screen optimization; clearly distinguish immutable data from caches requiring refresh.

In **Spring Data Couchbase**, place entities in the proper bucket/scope/collection, avoid expecting a `customerId` string to auto-load relationships, use `UNNEST` for embedded arrays, and use `JOIN ... ON KEYS` for appropriate referenced documents. Then design indexes around real query paths, inspect `EXPLAIN`, measure read/write load, and explicitly define CAS, transactions, TTL, event sync, consistency, and access control. A good relationship model must be **business-correct, fast enough, scalable, and maintainable as data evolves**.
