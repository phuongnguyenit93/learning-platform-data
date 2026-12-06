# Document Model and Nested Data Structures

In the **document storage model**, a record does not have to be a flat row of scalar columns. It can be a structure composed of objects, sub-objects, and arrays, directly representing a slice of data that the application reads or modifies together. This model commonly appears in document databases such as MongoDB and in JSON columns of relational databases. Although both represent nested data, query capabilities, indexing, transactions, and constraints can differ across systems.

This lesson situates the document model within **Java application data persistence**: designing storage structures, choosing consistency boundaries, querying nested fields, controlling concurrent updates, evolving schemas, and protecting data over time.

## Learning Objectives

After this lesson, you will be able to:

- Explain how documents, nested objects, arrays, and field paths differ.
- Decide when to **embed** data inside a document versus when to **reference** another document.
- Design documents around business read/write operations and consistency boundaries rather than blindly mirroring Java class structures.
- Write and reason about queries, conditional updates, and indexes on nested fields; identify limits of large arrays and large documents.
- Map data into Java, enforce business invariants, handle schema changes, and address operational requirements.

## 1. From Flat Records to Structured Documents

In the relational model, order metadata often lives in `orders`, line items in `order_items`, and addresses or customers in other tables. Applications may need `JOIN`s or multiple queries to reconstruct a complete order. In the document model, an order can be stored as **a single document** combining simple fields and multiple levels of nesting.

Core components:

| Component | Meaning | Example |
|---|---|---|
| Document | Data unit containing field-name and value pairs | An order |
| Scalar field | String, number, Boolean, date/time, or `null` per store-supported types | `status`, `totalVnd` |
| Nested object | Group of fields sharing a logical concept | `shipping.address` |
| Array | Ordered list of elements; scalar or object | `items` |
| Identifier | Value uniquely identifying a document within scope | `_id` in MongoDB |
| Field path | Way to address a field nested inside a document | `shipping.address.city` |

The common interchange format is **JSON**; MongoDB stores data as **BSON** and supports additional types beyond plain JSON. Thus, ISO 8601 date strings in the JSON examples below are simply human-readable representations; when persisting to MongoDB, use the BSON Date type for proper temporal queries and sorting. Do not assume all document stores share identical types, size limits, or transaction guarantees.

### Example: An Order with Nested Data

```json
{
  "_id": "ord_1042",
  "schemaVersion": 2,
  "revision": 3,
  "customerId": "cus_007",
  "buyer": {
    "fullName": "Nguyễn An"
  },
  "shipping": {
    "recipient": {
      "name": "Nguyễn An"
    },
    "address": {
      "line1": "12 Đường Minh Họa",
      "city": "Đà Nẵng",
      "countryCode": "VN"
    }
  },
  "items": [
    {
      "productId": "sku_keyboard_01",
      "productName": "Bàn phím cơ",
      "unitPriceVnd": 750000,
      "quantity": 1
    },
    {
      "productId": "sku_pad_02",
      "productName": "Lót chuột",
      "unitPriceVnd": 90000,
      "quantity": 2
    }
  ],
  "totalVnd": 930000,
  "status": "PLACED",
  "createdAt": "2026-11-21T12:00:00Z"
}
```

This is **one** multi-level nested document, not five independent documents. `shipping.address.city` is a field of the address object inside the shipping object; `items` is an array where each element is a line item. The `930000` VND total is `750000 × 1 + 90000 × 2`; the example assumes no shipping fee or discount.

Notice three modeling decisions:

1. `buyer.fullName` and `items[].productName` are **snapshots at order placement time**. Future product name changes do not silently alter order history.
2. `customerId` and `items[].productId` are **identifier references** to master customer and catalog data. They are not equivalent to database-enforced foreign keys.
3. `schemaVersion` identifies the document shape; `revision` tracks update versions for conflict detection under concurrent modifications.

A document resembles a **tree**: the root is the order, branches are `buyer`, `shipping`, `items`, and leaves are values. However, tree storage does not mean every business relationship belongs inside the same document.

## 2. Designing Structures Around Business Logic and Access Patterns

Good starting questions are: *Which data do users typically read together? Which fields must change consistently in one operation? Can child lists grow indefinitely? Who owns and updates each piece of data?*

For an order, the detail screen usually needs shipping address, line items, and total amount together. Embedding `shipping` and `items` lets them be read as a single unit. Conversely, product inventory or current selling price has its own lifecycle and update frequency, so copied names/prices inside an order cannot serve as the master source of truth.

In domain design, an **aggregate** is a cluster of data defining a boundary for business invariants. An order aggregate may hold line items and total amount, whereas product stock belongs to a separate aggregate. Documents and aggregates often align, yet there is no universal rule that "one Java class = one document" or "one aggregate = one document".

### Embed or Reference?

| Design Question | Prefer Embedding in Parent When... | Prefer Referencing / Separate Document When... |
|---|---|---|
| Read pattern | Child is almost always read with parent | Child is frequently queried independently |
| Lifecycle | Child is created, updated, and deleted with parent | Child has an independent owner or lifecycle |
| Cardinality | Element count has a practical upper bound | Element count can grow without bound |
| Write frequency | Fields must update together | Multiple actors update child parts frequently and independently |
| Sharing | Data belongs exclusively to one parent | One entity is referenced by many parents |
| History | Need a point-in-time snapshot | Must always read the current state from source |

These choices are not mutually exclusive. In the order example, you can **both embed** `productName` and `unitPriceVnd` for history **and store** `productId` to trace back to the current product when needed. Avoid embedding an entire customer profile, all product reviews, or thousands of change logs just to save one query.

### Nested Arrays Must Be Bounded

The `items` array works when business rules bound the number of lines in an order. For continuously accumulating comments, sessions, device events, or status histories, embedding everything into one document can cause:

- Document bloat, wasting bandwidth and memory on reads.
- Higher update costs and contention hotspots when many writes touch the same document.
- Difficulty paginating, indexing, or managing per-element lifecycles.
- Hitting DBMS document size limits; **MongoDB enforces a 16 MiB limit per BSON document**, though this is not a universal limit across all document databases.

Alternatives include extracting comments into their own collection with `orderId`, paginating by a stable sort key, or using **buckets** by time/size window when accessed in groups. Do not pick bucket sizes or array limits without knowing real data volumes and query patterns.

## 3. Querying Nested Fields and Arrays

Examples from here use **MongoDB Query Language** for concrete illustration. This syntax does not transfer directly to PostgreSQL `jsonb`, Elasticsearch, or other document databases; use the API of your chosen engine.

### Querying by Field Path

```javascript
db.orders.find(
  { "shipping.address.city": "Đà Nẵng" },
  { _id: 1, customerId: 1, status: 1 }
);
```

Dot notation queries deeply into `shipping.address`. The second argument is a **projection**, retrieving only needed fields instead of always transferring the entire order over the wire. When an interface actually needs line items, the application can choose a different projection.

### Matching Conditions on the Same Array Element

Suppose you want orders containing **a single line item** that both has `productId` `"sku_pad_02"` and quantity at least 2:

```javascript
db.orders.find(
  {
    items: {
      $elemMatch: {
        productId: "sku_pad_02",
        quantity: { $gte: 2 }
      }
    }
  },
  { _id: 1, customerId: 1, createdAt: 1 }
);
```

`$elemMatch` requires all conditions to hold **on the same array element**. Writing two independent predicates like `"items.productId": ...` and `"items.quantity": ...` can match **different** elements, producing business-incorrect results.

### Query-Driven Indexing

```javascript
// Customer's orders, newest first.
db.orders.createIndex({ customerId: 1, createdAt: -1 });

// Support lookups by productId inside the items array.
db.orders.createIndex({ "items.productId": 1 });

db.orders.find({ customerId: "cus_007" })
         .sort({ createdAt: -1 })
         .limit(20);
```

In MongoDB, an index on an array field becomes a **multikey index**. It helps certain array queries, but has specific rules for sorting, compound conditions, and compound indexes. Do not assume an index on `items.productId` automatically optimizes every query adding `items.quantity`.

Index strategy should be driven by **query frequency, selectivity, filter/sort order, and write cost**. Use `explain("executionStats")` to inspect execution plans and how many documents/index keys are scanned. Every index increases storage and write overhead; do not index every field merely because it exists.

## 4. Conditional Updates and Data Consistency

Suppose two requests both read an order at `revision = 3`. One transitions status to `PAID`; the other also modifies status based on the stale read. Without a conditional update, the later write can overwrite the earlier decision.

With MongoDB, use **optimistic concurrency control** via `revision`:

```javascript
const result = db.orders.updateOne(
  {
    _id: "ord_1042",
    revision: 3,
    status: "PLACED"
  },
  {
    $set: { status: "PAID" },
    $inc: { revision: 1 }
  }
);

if (result.matchedCount === 0) {
  // Order is no longer at the read revision or status;
  // re-read before deciding to retry or report a conflict.
}
```

Filtering on `revision: 3` and `status: "PLACED"` checks both the version and valid state transition together. In MongoDB, an update on **a single document** is atomic, so updating `status` and incrementing `revision` happen together. `matchedCount = 0` can also occur if the order was not found; the application should distinguish these cases if the UI or API requires it.

For the invariant `totalVnd = sum(quantity × unitPrice)`, modifying `items` must recalculate `totalVnd` within the same update boundary, or be coordinated by a business command enforcing the invariant. Updating `items[0].quantity` alone and hoping another process fixes `totalVnd` later can leave inconsistent data if that process fails.

### Single-Document Atomicity Does Not Extend to Other Documents

For instance, `orders`, `inventory`, and `payments` may be three distinct documents/collections. **Atomicity on an order** does not mean decrementing stock and recording payment are atomic with the order. If business rules require consistency across multiple documents, evaluate the database's multi-document transaction capabilities, deployment constraints, isolation level, and overhead; or design a controlled multi-step workflow using inventory reservations, domain events, idempotency keys, and compensation on failure.

Similarly, **durability** depends on write concerns, acknowledgements, and storage configuration. The application must define which state is durably saved, when success may be returned to the user, and what happens on network loss right after sending a request. A command may have been applied on the server even if the client receives no reply; therefore, order creation or payment recording requires an **idempotency** strategy rather than blind retries.

## 5. Mapping Nested Structures in Java

In Java, `record` types work well for data crossing persistence boundaries when data is largely immutable and fields are explicit. The example below mirrors the order document shape; `@JsonProperty` illustrates mapping `_id` when using Jackson for JSON serialization:

```java
import com.fasterxml.jackson.annotation.JsonProperty;
import java.time.Instant;
import java.util.List;

record BuyerSnapshot(String fullName) {}

record Recipient(String name) {}

record Address(String line1, String city, String countryCode) {}

record Shipping(Recipient recipient, Address address) {}

record OrderItem(
    String productId,
    String productName,
    long unitPriceVnd,
    int quantity
) {
    long subtotalVnd() {
        return Math.multiplyExact(unitPriceVnd, (long) quantity);
    }
}

record OrderDocument(
    @JsonProperty("_id") String id,
    int schemaVersion,
    long revision,
    String customerId,
    BuyerSnapshot buyer,
    Shipping shipping,
    List<OrderItem> items,
    long totalVnd,
    String status,
    Instant createdAt
) {}
```

With Jackson, you need a version supporting `record` and the `jackson-datatype-jsr310` module to handle `Instant` properly. When using the MongoDB Java Driver, you must also configure codecs or write mappers between Java objects and BSON; **declaring a record does not automatically guarantee correct BSON mapping**.

Using `long` here stores **whole Vietnamese Dong amounts**, avoiding `double` for money to prevent binary floating-point rounding errors. If business logic deals with fractional currency units, exchange rates, or tax calculations, consider `BigDecimal` with explicit rounding rules and units. `Math.multiplyExact` detects arithmetic overflow, while valid quantities and totals must still be validated.

A pre-write validator can guard simple invariants:

```java
final class OrderValidator {
    static void validate(OrderDocument order) {
        if (order.items() == null || order.items().isEmpty()) {
            throw new IllegalArgumentException("Order must contain line items");
        }

        long computedTotal = 0L;
        for (OrderItem item : order.items()) {
            if (item.quantity() <= 0 || item.unitPriceVnd() < 0) {
                throw new IllegalArgumentException("Invalid quantity or unit price");
            }
            computedTotal = Math.addExact(computedTotal, item.subtotalVnd());
        }

        if (computedTotal != order.totalVnd()) {
            throw new IllegalArgumentException("Total amount does not match line items");
        }
    }
}
```

This is only partial validation: the application must also validate identifiers, allowed states, timestamps, permissions, and other rules. Invariants checked at **creation** must hold across all **update** paths. Database-level validation (if supported by the engine) can be added to reduce the risk of bad data entering from other programs.

### Decoupling Domain from Storage Format

A clean architecture can separate layers:

```mermaid
flowchart LR
    A[API / Use case] --> B[Domain: Order]
    B --> C[OrderRepository]
    C --> D[Mapper]
    D --> E[Order document]
    E --> F[(Document database)]
```

`OrderRepository` acts as a boundary so the domain does not invoke query syntax directly. `Mapper` handles document versions, date formatting, `_id` mapping, and type conversions. In small projects, the same type can serve both sides if constraints remain controlled; as schemas evolve, separating `Order` and `OrderDocument` helps isolate business logic from storage changes.

An update API should express conflict protection, e.g., `changeStatus(orderId, expectedRevision, nextStatus)` returning success, not found, or conflict. Unconditionally calling `save(order)` everywhere turns writes into unintended **last write wins**.

## 6. Flexible Schemas Still Need a Data Contract

Many document databases allow two documents in the same collection to have different fields. That flexibility helps schema evolution, but **it does not mean no schema is needed**. Software still needs to know which fields are required, which types are valid, what defaults apply, and how to handle legacy documents.

For example, version 1 stored addresses as a single string:

```json
{
  "_id": "ord_1001",
  "schemaVersion": 1,
  "shippingAddress": "Đà Nẵng, Việt Nam"
}
```

Version 2 moves to a `shipping.address` object with `line1`, `city`, and `countryCode`. This is not a simple field rename: the old string may **lack** enough detail to split into structured fields. Never fabricate plausible-looking values without an authoritative data source.

A safe evolution workflow includes:

1. Define the new contract and `schemaVersion`; specify required/optional fields, formats, and constraints.
2. Deploy readers capable of parsing existing versions or performing explicit transformations; handle missing or unconvertible cases.
3. Switch writers to the new version and monitor whether anything still writes the old version.
4. Backfill old data in idempotent batches; track errors, handle incomplete records, and avoid overwriting newer user updates.
5. Only after verifying data and application versions have migrated, remove old read paths and unused indexes.

Distinguish **missing field**, **field present with `null`**, **empty array**, and **empty string**. They can carry different business meanings, and engines query and index these states differently. Do not assume `null` means "not provided".

## 7. Performance, Security, and Recoverability

Good document design serves both current features and long-term operational costs.

**Performance.** For each core use case, specify filters, sort order, returned count, and read payload size. Inspect execution plans on representative datasets; paginate large results and avoid loading entire arrays just to show a few items. Monitor document sizes, array growth rates, update frequency, and contention; when access patterns change, embed/reference boundaries may also need to change.

**Security and privacy.** Orders may contain names, addresses, and contact details. Store only necessary data, restrict fields returned by APIs, and enforce request-level authorization—for instance, every customer order query must bind `customerId` from the authenticated identity. Filtering on the frontend after loading all orders is too late. Apply appropriate encryption and key management, retention/deletion policies, and never embed passwords or unnecessary sensitive payment details in order documents.

**Backup and recovery.** Replicas across nodes improve availability, not replace independent backups. Define Recovery Point Objective (RPO), Recovery Time Objective (RTO), point-in-time recovery capabilities, and test actual restores. During restore, data, metadata/indexes, application code, and schema versions must align; a system only has a recovery strategy once the procedure has been tested.

**Connection errors and retries.** Configure timeouts, identify retryable errors, bound retries, and use idempotency keys/unique identifiers for critical writes. On uncertain network outcomes, read/reconcile persisted state before replaying commands with side effects.

## 8. Common Mistakes

| Practice | Consequence | Improvement |
|---|---|---|
| Embedding every relationship into parent | Large documents, unbounded arrays, write contention | Embed only parts with shared lifecycle and bounded size |
| Using references for everything | Extra round trips, hard to preserve historical snapshots | Embed values needed for display and aggregate consistency |
| Thinking documents need no schema | Readers crash on missing fields or wrong types | Maintain contracts, validation, and versioning plans |
| Mutating arrays while ignoring aggregates | `totalVnd` mismatches line items | Enforce invariants inside one business command and atomic boundary |
| Updating solely by `_id` | Overwrites concurrent updates | Use version checks and state-transition preconditions |
| Indexing every field | Slow writes, wasted space, ineffective indexes | Measure workloads and execution plans before adding indexes |
| Treating single-document atomicity as system-wide atomicity | Inconsistency across orders, payments, and inventory | Design multi-document transactions or cross-aggregate coordination |

## 9. Applied Scenario

An e-commerce system needs fast order detail views and consistent totals and contents, while product prices and stock are managed by separate services.

- **In the order document:** ID, necessary buyer info at order time, shipping address, line items, locked-in unit prices, total amount, status, creation time, and `revision`.
- **References:** `customerId`, `productId`, payment transaction ID, or stock reservation ID; only store additional snapshot data when justified by business rules.
- **Do not embed unboundedly:** full payment histories, shipping logs, comments, or processing events. Extract them if they require long retention, pagination, or independent writes.
- **Invariants to enforce:** total matches line items plus fees/discounts; valid state transitions; never overwrite concurrent updates.
- **Operations:** index for customer/time order lookups, authorization scoped by order owner, schema version for upgrades, backups, and tested restores.

### Design Exercise

Design two models for a *wishlist* that may hold from a few items up to tens of thousands of items, updated by multiple devices for the same user:

1. Model A embeds all `items` inside the user document; Model B stores each wishlist entry as its own document with `userId` and `productId`.
2. For each model, evaluate document size, write frequency, duplicate prevention, pagination, and required indexes.
3. Choose a model and explain the update boundary. Hint: if item count is unbounded and frequent pagination/search is needed, Model B usually scales better; verify an appropriate unique constraint on `(userId, productId)`.

## Key Takeaways

**The document model groups data frequently used together into a nested structure**, simplifying many reads and localized consistency updates. Its value depends on choosing document boundaries wisely: embed data with matching lifecycles and bounded size; reference data that is shared, mutates independently, or grows without bound. In Java applications, treat document structure as a **persistence contract** backed by validation, query/index planning, concurrency control, schema versioning, and tested recovery—not merely as a Java object serialized to JSON.
