# Ownership, Lifecycle, and Change Frequency of Related Data

In NoSQL, deciding whether to **embed**, **reference**, or **denormalize in a controlled manner** cannot rest solely on the fact that two objects "are related". An order relates to a customer, products, inventory, and payments; yet that does not mean all of this information belongs in one document or should be updated together.

A sound design begins with three axes:

1. **Ownership:** Which entity, aggregate, or service has authority to decide the current value and perform changes?
2. **Lifecycle:** Which object governs when a record is created, modified, expired, deleted, or retained as history?
3. **Change frequency:** How often is a field or relationship read and written, on which keys do writes concentrate, and how many copies must be updated per change?

For instance, the current `Product` name may change, whereas the `Product` name on a confirmed `OrderLine` typically must reflect the transaction time. `ProductSearchCard` may need to sync the new name for search, while `OrderLine.nameAtPurchase` **should not** update when the catalog changes.

This lesson uses MongoDB's document model for concrete examples while analyzing principles that apply broadly across NoSQL systems. Atomicity, unique indexes, transactions, and sharding mechanics vary by database engine, configuration, and version.

## 1. Related Data Does Not Necessarily Share the Same Owner

Suppose an e-commerce system has:

~~~text
Customer ───── places ──────> Order
                               │
                               └── has ────────> OrderLine
                                                   │
                                                   └── references ──> Product

Product ───── belongs to ───> Category
Product ───── has ───────────> InventoryByWarehouse
Product ───── receives ──────> Review
Product ───── appears in ───> ProductSearchCard
~~~

Every part is related, yet business relationships differ from ownership.

| Data Type | Authoritative Owner of Current Value | Notes |
|---|---|---|
| Current customer profile | Customer/Profile | Name and contact info can be edited |
| Order details and status | Order | Must follow order update rules |
| Line items and finalized price | Order/OrderLine | Point-in-time transaction data |
| Product catalog info | Product/Catalog | Current name, SKU, status |
| Available stock | Inventory | Contended on by many orders |
| Review | Review or ratings domain | Has its own display, edit, and hide lifecycle |
| Search card | Projection/indexer | Read-optimized copy built from other sources |
| Activity history | Event/audit subsystem | Append-only and separate retention policy |

**Ownership** here is not merely database read/write permissions, but **business authority over truth**. A search system is allowed to store a copy of a `Product` name, yet it should not decide a new `Product` name on behalf of the Catalog.

### Source of Truth and Copies

- **Authoritative source:** where the currently valid value is defined.
- **Replica/projection:** a representation of data serving a specific query or task.
- **Historical snapshot:** a record of values at the moment an event was finalized.
- **Cache:** a temporary copy to reduce latency and load on the source.

These copy types have different update contracts. Do not lump them into a blanket rule of "sync everywhere whenever the source changes".

## 2. Three Meanings of Ownership

### 2.1. Attribute Ownership

For example, `Product.name` belongs to Catalog, `Inventory.available` belongs to Inventory, and `Order.totalMinor` belongs to Order. Even the same "Product" in everyday speech has attributes managed by different domains.

If an inventory team updates `available`, they should not have to overwrite the entire `Product` document containing marketing copy and descriptions read from a stale version.

### 2.2. Relationship Ownership

Relationships also have owners and rules:

- `Order` creates or removes `OrderLine`s while the order is `DRAFT`.
- `GroupMembership` grants or revokes a user's role in a group.
- `Enrollment` records a student joining a course.
- `Booking` manages reservation timestamps and booking status.

If a relationship has its own identity, role, timestamp, status, or independent edit permissions, it may be **a separate entity**, not merely an ID inside an array.

~~~json
{
  "membershipId": "member-701",
  "tenantId": "tenant-a",
  "userId": "user-9",
  "groupId": "group-3",
  "role": "EDITOR",
  "status": "ACTIVE",
  "joinedAt": "2026-11-14T08:00:00Z"
}
~~~

### 2.3. Mutation Authority Ownership

An application may read data from multiple domains, yet **every update command must follow an authoritative path**.

~~~text
CatalogService   -> Source Product
OrderService     -> Source Order
InventoryService -> Source Stock
SearchConsumer   -> ProductSearchCard projection
~~~

`SearchConsumer` must not mutate the source `Product` just because its copy holds a different name. When a copy is wrong, you **fix the source or re-sync from the source**, rather than creating "two competing truths".

## 3. Lifecycle: Creation, Existence, Retention, and Deletion

Lifecycle often matters more than how close data appears in the UI.

### Parent-Dependent Data

`OrderLine`s in a small order usually only make sense with the `Order`:

~~~javascript
{
  _id: "ord-1001",
  status: "DRAFT",
  lines: [
    { lineId: "L1", productId: "prod-101", quantity: 2 }
  ]
}
~~~

`Order` governs the number of lines, quantities, and status. If lines do not need independent querying or existence, embedding in `Order` can make sense.

### Independently Existing Data

A `Product` exists before and after many orders. Do not treat `Product` as a child of an `Order` merely because `Order` needs product info. Likewise, a `Category` shared by thousands of `Product`s should not be deleted just because one `Product` is deleted.

### Data With a Historical Lifecycle

Once an `Order` is confirmed, the price, product name, and shipping address at confirmation time often must be preserved separately, even if current profiles change. Such a snapshot **belongs to the Order lifecycle**, not to the day-to-day update lifecycle of `Product` or `Customer`.

### Expiring Data

Caches, sessions, temporary reservations, and telemetry often have TTL/retention policies. TTL cleanup may run asynchronously; never confuse physical record purging with **exact point-in-time business rule enforcement**.

For example, a reservation expiring at 10:00 must be rejected by a time check on the write path if required by business rules, even if the TTL background job has not deleted the record yet.

## 4. Change Frequency: More Than Counting Writes

When evaluating related data, measure multiple dimensions:

| Dimension | Question | Impact |
|---|---|---|
| Read frequency | How many requests/sec need the data? | May require a cache/projection |
| Write frequency | How often is the field modified? | Index, sync, and contention cost |
| Co-read | Are parent and child always read together? | Embedded reads may help |
| Co-write | Which fields must change atomically? | Defines aggregate/document boundary |
| Fan-out | How many copies must one edit update? | Determines denormalization cost |
| Skew | Do a few keys absorb nearly all changes? | Hot document/partition |
| Growth | How large does the relationship array grow? | Size limits and pagination |
| Freshness | How stale may copies be? | Consistency contract |

Suppose a `Product` appears in **200,000 historical orders**. If renaming the `Product` updated every `OrderLine`, a single edit would trigger massive write volume. More importantly, `OrderLine`s **should not change historical names to match the current Product**.

Conversely, a `ProductCard` for the search screen can be updated after a `Product` rename. Here, the copy is responsible for reflecting **current state** and needs a sync rule.

## 5. Four Distinct Strategies

| Strategy | Usually Fits When | Example | Responsibility |
|---|---|---|---|
| **Embedding** | Same owner/lifecycle, bounded size, co-read/co-written | `Order.lines[]` | Size bounds, atomic updates, versioning |
| **Referencing** | Independent, shared, separately changing data | `Order.customerId` | Valid references, extra queries, deletion |
| **Snapshot** | Preserve value at event time | `OrderLine.unitPriceMinor` | Historical semantics, audited adjustments |
| **Projection / denormalization** | Frequent reads, bounded lag acceptable | `ProductSearchCard` | Sync, versioning, retries, rebuilds |

Caching can be viewed as a temporary form of copy, though cache invalidation must be distinguished from maintaining a durable read model.

**Embedding is not synonymous with duplication.** Storing `OrderLine`s inside `Order` can be the natural structure of an aggregate; copying the current `Product` name into many cards is denormalization; storing the name at purchase time is a transaction snapshot.

## 6. End-to-End Example: Customer, Product, and Order

Source data:

~~~javascript
// customers
{
  _id: "cus-21",
  tenantId: "shop-a",
  displayName: "Nguyễn Minh",
  defaultAddressId: "addr-7",
  version: NumberLong("3")
}

// products
{
  _id: "prod-101",
  tenantId: "shop-a",
  sku: "KB-RED",
  name: "Red Mechanical Keyboard",
  currentPriceMinor: NumberLong("350000"),
  status: "ACTIVE",
  version: NumberLong("12")
}
~~~

When creating an order, a document might look like:

~~~javascript
// orders
{
  _id: "ord-1001",
  tenantId: "shop-a",
  customerId: "cus-21",
  customerNameAtPurchase: "Nguyễn Minh",
  shippingAddress: {
    recipientName: "Nguyễn Minh",
    city: "Ho Chi Minh City",
    street: "Sample street address"
  },
  lines: [
    {
      lineId: "L1",
      productId: "prod-101",
      skuAtPurchase: "KB-RED",
      nameAtPurchase: "Red Mechanical Keyboard",
      unitPriceMinor: NumberLong("350000"),
      quantity: 2,
      lineTotalMinor: NumberLong("700000")
    }
  ],
  totalMinor: NumberLong("700000"),
  currency: "VND",
  status: "CONFIRMED",
  confirmedAt: ISODate("2026-11-14T08:00:00Z"),
  version: NumberLong("4")
}
~~~

This example assumes prices lock at confirmation, omits tax/discounts, and uses minor currency units for illustration. In a real product, define tax, promotion, currency, and rounding policies explicitly.

### Classifying Each Field

| Field | Owner | When the Live Source Changes |
|---|---|---|
| `Customer.displayName` | Customer | Can change |
| `Order.customerNameAtPurchase` | Order | Usually preserved at transaction time |
| `Product.name` | Product | Can change |
| `OrderLine.nameAtPurchase` | Order | Does not auto-change with Product |
| `Product.currentPriceMinor` | Catalog/Pricing | Can change |
| `OrderLine.unitPriceMinor` | Order | Locked price does not change arbitrarily |
| `Order.shippingAddress` | Order/fulfillment | Changes only via Order's own workflow |
| `Inventory.available` | Inventory | Changes with stock-in/stock-out/reservations |
| `Order.status` | Order | Follows order state machine |

References preserve the **identity** of the live object; snapshots preserve **values in the context of a transaction**. Both kinds of data can coexist in `Order`.

## 7. Ownership of the "Right" Value Depends on Temporal Context

Suppose the current `Product` is named `"Red Mechanical Keyboard – New Edition"`, while a historical `OrderLine` stores `"Red Mechanical Keyboard"`.

Both values can be right:

- The live `Product` page needs `Product.name`.
- The `Order` history page needs `nameAtPurchase` if business rules preserve purchase-time details.
- Order search must decide whether to search by old name, current name, or both.
- Issued invoices may have separate adjustment rules.

Do not write a job that "syncs every product name field" without knowing **which fields are live copies and which are historical**.

### Semantic Field Naming

~~~text
Product.name
OrderLine.productNameAtPurchase
Booking.providerNameAtBooking
Invoice.sellerNameAtIssue
ProductSearchCard.productName
~~~

Naming clarifies whether a field is live state, a snapshot, or a projection. It does not replace a business contract, yet reduces development mistakes.

## 8. Shared Lifecycle and Small Size: Consider Embedding

Examples suited to embedding:

- `Order` and a bounded list of `OrderLine`s.
- `Survey` and answers edited together.
- `Product` and a few small technical specifications.
- `Contact` and small contact methods belonging strictly to one owner.
- `Workflow` draft and steps managed together.

### When Embedding Works Well

1. Child data lacks an independent lifecycle.
2. Element count can be bounded.
3. Commands typically read or mutate parent and child together.
4. Shared invariants must be protected atomically.
5. Multiple independent writers do not contend on the parent document.
6. Children do not require frequent independent search/pagination as standalone entities.

Survey example:

~~~javascript
{
  _id: "survey-11",
  status: "DRAFT",
  answers: [
    { questionId: "q1", value: "Yes" },
    { questionId: "q2", value: "No" }
  ],
  version: NumberLong("2")
}
~~~

If transitioning `status` to `SUBMITTED` requires all answers to be valid, the aggregate can validate logic and save the result atomically in one document.

However, **an atomic document write does not by itself prevent lost updates** if two writers read an old version and overwrite the whole document without a version check. Address update mechanics and concurrency handling.

## 9. Independent Lifecycle and Wide Sharing: Consider Referencing

For example, a `Category` can be shared by tens of thousands of `Product`s.

~~~javascript
// category
{
  _id: "cat-keyboards",
  tenantId: "shop-a",
  name: "Keyboards",
  status: "ACTIVE"
}

// product
{
  _id: "prod-101",
  tenantId: "shop-a",
  categoryId: "cat-keyboards",
  name: "Red Mechanical Keyboard"
}
~~~

When `Category` is renamed, there is no need to edit every source `Product` if only `categoryId` is stored.

### Trade-offs of Referencing

- May require a second query to fetch `Category`.
- Listing many `Product`s can cause **N+1 queries** if `Category` is looked up item by item.
- Can batch by `categoryId` set, use a cache, or use a read model.
- If `Category` no longer exists, orphaned references must be handled.
- Must validate `tenantId` and access permissions when following references.

Thus, **referencing keeps ownership clear**, while **controlled projections** can solve fast-read requirements.

## 10. Unbounded Arrays: A Signal to Split Entities

A `Product` might have:

- 8 variants.
- 10,000 reviews.
- 2 million views.
- Millions of click events.
- 100,000 stock changes over time.

Embedding everything:

~~~javascript
{
  _id: "prod-101",
  reviews: [ /* grows endlessly */ ],
  viewEvents: [ /* grows endlessly */ ]
}
~~~

hits document size limits, high write rates, hard pagination, and heavy indexing overhead. MongoDB documents have a BSON size limit; even before hitting the limit, memory, update, and contention issues appear.

A separate design for `Review`:

~~~javascript
{
  _id: "review-981",
  tenantId: "shop-a",
  productId: "prod-101",
  authorId: "cus-21",
  score: 5,
  status: "VISIBLE",
  createdAt: ISODate("2026-11-14T09:00:00Z")
}
~~~

and an aggregated projection:

~~~javascript
{
  _id: "shop-a:prod-101",
  productId: "prod-101",
  visibleReviewCount: 275,
  averageScore: 4.6,
  computedAt: ISODate("2026-11-14T09:05:00Z")
}
~~~

`Review`s can be edited or hidden under their own rules. `ProductReviewSummary` is derived data and does not govern the validity of source reviews.

## 11. N–N Relationships Often Have Their Own Lifecycle

A `User` can belong to many `Group`s; a `Group` has many `User`s. Two symmetric arrays:

~~~javascript
// user
{ _id: "u-1", groupIds: ["g-1", "g-2"] }

// group
{ _id: "g-1", memberIds: ["u-1", "u-3"] }
~~~

can drift if adding a member updates only one side. If the relationship also carries `role`, `joinedAt`, and `status`, it usually merits its own document:

~~~javascript
{
  _id: "membership-1",
  tenantId: "tenant-a",
  userId: "u-1",
  groupId: "g-1",
  role: "MEMBER",
  status: "ACTIVE",
  joinedAt: ISODate("2026-11-14T09:00:00Z")
}
~~~

Indexes on `(tenantId, userId)` and `(tenantId, groupId)` can serve both query directions. If a user–group pair may have only one ACTIVE membership, enforce an appropriately scoped unique/conditional constraint across the lifecycle rather than merely querying before inserting.

A relationship is no longer "just connecting two IDs" once it has **its own attributes, lifecycle, and invariants**.

## 12. Change Frequency and Copy Count Create Write Amplification

Suppose a `Category` name changes `U` times per day and is duplicated across `N` `ProductCard`s. Choosing to update all copies on every change yields a conceptual propagation write volume of:

\[
W_{\text{propagation}} \approx U \times N
\]

For instance, 10 changes per day across 20,000 copies can generate nearly **200,000 replica writes/day**, before batching or other optimizations.

If `Category` has a single source and clients read the `Category` name through a shared cache, synchronous propagation writes drop substantially—though reads must combine data by `categoryId`.

The trade-off is not just "fewer writes", but also **read latency, availability, data freshness, and operational cost**.

### A Copy Excluded From Propagation Calculations

Historical `OrderLine`s carrying `categoryNameAtPurchase` or `productNameAtPurchase` must retain purchase-time values by policy. They are **not** live projections needing bulk updates.

Classify copy types properly before estimating fan-out.

## 13. Hot Documents From Embedding Too-Frequently Changing Data

Suppose all stock for a store is embedded into one document:

~~~javascript
{
  _id: "inventory:shop-a",
  items: [
    { sku: "A", available: 100 },
    { sku: "B", available: 200 }
    // Thousands of other SKUs
  ]
}
~~~

Independent requests writing different SKUs still contend on one large document, potentially creating a hotspot.

You can split by `(tenantId, warehouseId, sku)`:

~~~javascript
{
  _id: "shop-a:HCM:sku-A",
  tenantId: "shop-a",
  warehouseId: "HCM",
  sku: "sku-A",
  available: 100,
  reserved: 0
}
~~~

The benefit is that independent SKUs can be distributed and updated independently. Trade-off: reserving **multiple SKUs together** may now require a transaction or reservation workflow if all-or-nothing is required.

**The unit of frequent change** can outweigh the convenience of reading everything in one document.

## 14. Embedding Data Does Not Make Another Owner a Child

`Inventory` is shared across many `Order`s. Embedding live `available` into each `Order` for "fast reads" easily causes copies to drift and leaves no authoritative write point to prevent overselling.

A clean design assigns roles:

~~~text
Order aggregate:
    lines, total, status, reservation references

Inventory aggregate:
    available, reserved, warehouse, SKU

Product catalog:
    product name, SKU, current descriptive fields

Read model:
    product summary or display stock status that may lag
~~~

When a user places an order, the component deciding stock reservation must access `Inventory` or an appropriate reservation mechanism; reading from `ProductCard` may serve only as a UI hint.

### Conditional Update in MongoDB

~~~javascript
const quantity = 2;

const result = db.inventory.updateOne(
  {
    _id: "shop-a:HCM:sku-A",
    available: { $gte: quantity }
  },
  {
    $inc: {
      available: -quantity,
      reserved: quantity
    }
  }
);
~~~

The condition and mutation on a single document apply atomically within the write operation. However, if a client times out and retries the same intent, the command could deduct stock twice if enough remains; you also need `reservationId` and idempotency.

In other words, **clear ownership does not replace concurrency control**, yet it places concurrency control in the right component.

## 15. Frequently Co-Read and Rarely Changed: Projections Can Make Sense

A search page may need to display:

- `Product` name.
- `Category` name.
- Display price.
- Average review score.
- Availability within acceptable freshness bounds.

If every item pulls data from four services, a 20-item page generates many queries. A read model:

~~~javascript
{
  _id: "shop-a:prod-101",
  tenantId: "shop-a",
  productId: "prod-101",
  productName: "Red Mechanical Keyboard",
  categoryName: "Keyboards",
  displayPriceMinor: 350000,
  ratingAverage: 4.6,
  ratingCount: 275,
  sourceVersions: {
    product: NumberLong("12"),
    category: NumberLong("4"),
    reviewSummary: NumberLong("27")
  }
}
~~~

accelerates reads. Yet it is a **derived copy**, not the target for edit commands on `Product`, `Category`, or `Review`.

When sources change, the projection must update according to its contract. If a field needs very strong consistency, it may not belong in a lagging projection or must be re-verified during critical actions.

## 16. Historical Snapshots and Current Sources

Consider an `OrderLine`:

~~~javascript
{
  lineId: "L1",
  productId: "prod-101",
  skuAtPurchase: "KB-RED",
  nameAtPurchase: "Red Mechanical Keyboard",
  unitPriceMinor: 350000,
  quantity: 2
}
~~~

Its fields carry two kinds of relationships:

- `productId`: reference to a `Product` with a stable identity.
- `skuAtPurchase`, `nameAtPurchase`, `unitPriceMinor`: snapshot of values at transaction time.

If `Product` changes its name or price:

- The live `Product` changes.
- The live `SearchCard` can sync.
- The `OrderLine` snapshot usually does not change.
- If a transaction later needs adjustment, use an audited adjustment workflow rather than silently overwriting.

### When the Snapshot Is Taken

Explicitly document `captureAt`: at add-to-cart, order confirmation, payment, or invoice issuance?

Cart prices may only be **estimates**, whereas prices at `Order CONFIRMED` are committed prices. Without distinguishing capture timing, the system may record the wrong "price at purchase".

## 17. Event Time and Recorded Time

Temporal data should distinguish:

- **Effective/event time:** when a value takes effect or an event occurred.
- **Recorded/ingestion time:** when the system received/recorded it.

Example:

~~~json
{
  "productId": "prod-101",
  "priceMinor": 370000,
  "effectiveFrom": "2026-11-15T00:00:00Z",
  "recordedAt": "2026-11-15T00:05:00Z"
}
~~~

If an update arrives late, the price at 00:02 may differ from what the system thought was active at 00:02. Historical systems need explicit policies for late-arriving data, retroactive corrections, and locking prices when transactions occur.

A single `updatedAt` field is not always sufficient to answer historical questions.

## 18. Deleting Parents and Handling Relationships: No One-Size-Fits-All Rule

When a `Product` is removed from the catalog, different relationships have different lifecycles.

| Related Data | Common Direction to Consider |
|---|---|
| `ProductSearchCard` | Hide or delete projection following source |
| `Product` cache | Invalidate or expire |
| `OrderLine` snapshot | Retain under transaction history policy |
| `Review` | Hide, retain, delete, or archive per policy |
| `Inventory` | Reconcile remaining stock, stop sales, retain per workflow |
| Recommendation index | Exclude `Product` from candidates |
| Audit/events | Handle per applicable retention and privacy policies |

Common deletion strategies:

1. **Restrict:** block deletion while protected relationships exist.
2. **Cascade:** delete child data sharing the same lifecycle.
3. **Detach:** drop references while keeping valid independent data.
4. **Soft delete:** mark inactive while preserving identity.
5. **Tombstone:** keep minimal trace to prevent ID reuse or handle stale events.

Do not automatically delete every record containing `productId` when a `Product` is deleted. Doing so can break `Order` history or erase data operational workflows still need.

## 19. When References Become Orphaned

An `Order` has `customerId = "cus-21"` after the `Customer` was deleted, or a `Review` points to a deactivated `Product`.

NoSQL does not enforce foreign key constraints across every model. Design for:

- Reference validation on creation.
- Clear deletion authority and timing.
- Periodic scans/reconciliation for orphaned references.
- Read APIs with appropriate fallbacks/snapshots when targets are gone.
- Preventing cross-tenant exposure if IDs are mis-scoped.
- Handling late-arriving events after a source is deleted.

A stable `productId` aids identification, yet **does not guarantee existence or access permission** for the target `Product`.

## 20. Tenant Isolation Is Part of Ownership

In a multi-tenant system, referencing a `Product` or `Customer` must be explicitly scoped.

~~~javascript
db.orders.findOne({
  tenantId: authenticatedTenantId,
  _id: requestedOrderId
});
~~~

`authenticatedTenantId` must come from a trusted authentication/authorization context—never blindly trust a client-supplied parameter.

If `productId` is only unique within a tenant, a reference may require `(tenantId, productId)`. Even if IDs are globally unique, still verify read permissions and owning tenant. Random IDs are not an authorization mechanism.

When duplicating sensitive data such as shipping addresses or phone numbers, the number of places needing retention, encryption, auditing, and erasure/masking also multiplies. **Fast-read benefits come with copy-governance costs.**

## 21. Syncing Projections via Events

A common architecture:

~~~mermaid
flowchart TD
    A["Catalog service"] --> B["Product source"]
    B --> C["Event / CDC"]
    C --> D["Search card consumer"]
    C --> E["Cache invalidator"]
    C --> F["Recommendation builder"]
    D --> G["ProductSearchCard"]
    E --> H["Product cache"]
    F --> I["Recommendation projection"]
~~~

In this diagram, Catalog owns `Product`; consumers build **different views of the data**.

### Common Pitfalls

**Source commits, event never publishes:** Code that updates `Product` and then publishes an event has a gap if the process crashes in between. A transactional outbox or suitable CDC reduces this risk.

**Duplicate events:** A consumer processes the same event twice. Requires idempotency, `eventId`, or version-conditioned upserts.

**Out-of-order events:** Version 13 may arrive before version 12. Consumers must reject data older than the already applied version.

**Source deleted, projection still exists:** Requires delete/tombstone events, policy-based TTLs, and availability/permission checks on critical write paths.

**Unrebuildable projection:** If a projection stores fields the source cannot reconstruct, it has become the owner of other data and must be modeled accordingly.

### Sync Is Not Automatically a Shared Transaction

Updating the source `Product` and updating the Search index may not be atomic, especially across services or engines. Define acceptable freshness, lag detection, and error-recovery procedures.

## 22. Versioning Prevents Old Events From Overwriting Newer Ones

A projection can store:

~~~javascript
{
  _id: "shop-a:prod-101",
  productId: "prod-101",
  name: "Red Mechanical Keyboard",
  sourceVersion: NumberLong("12")
}
~~~

With a version-13 event, an example updating **an existing projection**:

~~~javascript
const incomingVersion = NumberLong("13");

db.productSearchCards.updateOne(
  {
    _id: "shop-a:prod-101",
    sourceVersion: { $lt: incomingVersion }
  },
  {
    $set: {
      name: "New Red Mechanical Keyboard",
      sourceVersion: incomingVersion
    }
  }
);
~~~

If version-12 event arrives later, `sourceVersion < 12` is false and will not overwrite version 13.

The case where the projection **does not yet exist** needs a dedicated creation path with unique identity; do not unconditionally pass `upsert: true` with a filter containing `sourceVersion < incomingVersion`, because it can conflict if a record already exists with a newer version. A complete implementation must handle initial creation, duplicates, out-of-order delivery, deletions, and rebuilds.

Versioning tracks **change order from a single source**; with multiple independent sources, track versions per field/owner or use an appropriate merge strategy.

## 23. When May a Copy Be Stale?

The same data may be read in different contexts:

| Context | Is Stale Data Acceptable? | Design Direction |
|---|---|---|
| Catalog listing | Possibly within SLO bounds | Projection or cache |
| Displayed review count | Usually bounded lag acceptable | Materialized summary |
| Reference price | Depends on product & display rules | Cache with notice/verification |
| Order checkout price | Must follow transaction confirmation rules | Authoritative source + snapshot |
| Stock for sale decision | Do not rely on a stale copy for final decision | Conditional reservation in Inventory |
| User permissions | Must not use a copy violating permission-revocation policy | Check per security requirements |
| Daily reports | Can lag per SLA | Projection/aggregation |

When showing "3 items left" on a search page, decide whether that is exact real-time stock or an approximate hint. If approximate, checkout must still pass through the component enforcing inventory invariants.

## 24. Choosing the Right Atomic Scope When Splitting Data

An `Order` holding `lines[]` and `totalMinor` can be updated atomically at the document level if modeled in one document with proper conditions. If `OrderLine`s are split into separate documents, keeping totals immediately consistent may require transactions or computing from source lines on read.

Example versioned `Order` update:

~~~javascript
const result = db.orders.updateOne(
  {
    _id: "ord-1001",
    status: "DRAFT",
    version: NumberLong("1")
  },
  {
    $set: {
      lines: [
        { lineId: "L1", quantity: 2, unitPriceMinor: 350000 },
        { lineId: "L2", quantity: 1, unitPriceMinor: 150000 }
      ],
      totalMinor: 850000
    },
    $inc: { version: NumberLong("1") }
  }
);
~~~

If `matchedCount = 0`, the application must handle the conflict or state change rather than treating it as success.

**Using NoSQL does not mean blindly accepting eventual consistency.** Your store may support multi-item/document transactions within defined limits. Still, avoid wrapping everything in giant transactions when business invariants do not demand it.

## 25. Handling Ownership Transfers

A `Project` transfers from workspace A to B, or a `Provider` moves to another organization. This is more than `UPDATE tenantId`.

Determine:

- Are references from the old tenant still valid?
- Are IDs globally unique or only tenant-unique?
- Might unique constraints in the new tenant collide?
- Are old-tenant search/cache entries cleaned or hidden promptly?
- How does access to historical records change?
- Could late events accidentally recreate projections in the old tenant?
- Should historical transaction records retain the original owner?

An intermediate workflow state and a migration plan may be needed. Some historical records must retain their original ownership scope while future-facing entities move/recreate appropriately. Document structure alone cannot dictate this.

## 26. Read Queries Shape the Relationship Model

Suppose the primary APIs are:

1. Read `Order` by ID with all line items.
2. List `Order`s of a `Customer`, paginated.
3. Read live `Product`.
4. List `Review`s of a `Product` chronologically.
5. Display 20 `ProductCard`s with ratings.

Consequences:

- `Order.lines[]` can be embedded if line counts are bounded.
- `Order` stores `customerId` for querying by `Customer`.
- `Product` is a separate document.
- `Review` is a separate collection due to unbounded growth and independent lifecycle.
- `ProductCard` holds a projection from multiple sources to cut round-trips.

Candidate indexes by access pattern:

~~~javascript
db.orders.createIndex({
  tenantId: 1,
  customerId: 1,
  confirmedAt: -1,
  _id: -1
});

db.reviews.createIndex({
  tenantId: 1,
  productId: 1,
  status: 1,
  createdAt: -1
});
~~~

These are **candidate indexes**, not guaranteed optimal configurations. Validate via query plans, data size, and write throughput. Extra indexes add storage and update costs, especially on array fields.

## 27. Write Frequency Affects Partitioning

If all orders of a large tenant write to one partition keyed by `tenantId`, a hot partition can occur. If a `Product` holds an ever-appending array of views, a hot document can occur. If one stock item is purchased concurrently by many buyers, adding shards does not automatically scale atomic writes to a single item.

Monitor:

- Requests/sec by tenant, `Product`, SKU, and key.
- Average and p99 document size.
- Update rate per document.
- Conflicts/retries.
- Index write amplification.
- Growth rate of child lists.
- Projection lag and fan-out cost.
- p95/p99 latency of critical read/write paths.

**Ownership tells you where changes belong; workload tells you whether that spot is a hotspot.** Both must be evaluated together.

## 28. Evolving the Model as Scale Grows

Initially a `Product` had 10 `Review`s embedded in `products.reviews[]`. A year later, the array grows large and each `Review` needs independent moderation, editing, and deletion. To split into a separate collection, a migration process might be:

1. Define the `Review` document with identity, `productId`, `tenantId`, `status`, and timestamps.
2. Create indexes/validators and verify uniqueness rules.
3. Backfill existing arrays into the new collection.
4. Ensure new reviews arriving during migration are not missed via controlled writer cutover or reliable CDC/dual-write.
5. Reconcile counts, IDs, versions, and required fields.
6. Cut over readers to the new source with a rollback plan.
7. Retire old writers and remove the embedded structure once safe.
8. Keep remediation mechanisms for missing/duplicate records from the cutover.

The hard part is that **ownership should cross a single clean boundary**. Letting two places edit `Review`s without consistency coordination causes drift.

### Migrating From Reference to Snapshot Requires Historical Data

If legacy `Order`s only stored `productId` without purchase-time price, you cannot simply take today's `Product.currentPriceMinor` and label it last year's price. Consult price history, events, or transaction evidence; if unavailable, represent missing history explicitly per policy.

Migration is not just copying bytes; it must preserve or restore **data semantics**.

## 29. Consolidated Decision Table

| Question | Direction to Consider |
|---|---|
| Does child have meaningful existence outside parent? | If not, consider embedding |
| Does child have a different owner? | Reference or read-only copy |
| Is data shared by many entities? | Independent source, optionally cached/projected |
| Does child grow unboundedly? | Separate collection, pagination, and retention |
| Needs atomic update with parent? | Embed or appropriate transaction |
| Changes frequently with hot distribution? | Split into smaller write units; avoid hot documents |
| Co-read very frequently? | Embed or optimized read model |
| Needs value preserved at event time? | Snapshot with clear capture timestamp |
| May copies lag? | Event/CDC/cache with freshness SLO |
| Would stale copy cause oversell or wrong billing? | Final decision at authoritative source |
| When parent is deleted, is child still valuable? | Do not cascade unconditionally |
| Does N–N relationship carry its own role/status? | Separate relationship entity |
| Is sensitive data duplicated widely? | Tighten access control, retention, and erasure |
| Can copies be rebuilt from source? | If yes, copy is cleanly a projection |

This table is not a mechanical formula. Invariants and security constraints must be satisfied before trading off for performance.

## 30. Common Mistakes

**"If they are related, embed."** A business relationship does not prove shared ownership or lifecycle.

**"No duplication is the only good design."** Transaction snapshots, caches, and projections are valid forms of duplication when purposeful and governed by contracts.

**"When Product is renamed, update names in historical Orders too."** That can corrupt purchase-time transaction facts.

**"Referencing is always cheaper."** It can cause N+1 queries, extra round-trips, and dependency on source services.

**"Embedding is always faster."** Huge arrays, hot documents, and write contention can degrade performance.

**"Deleting the parent means deleting all children."** Related records have differing retention, owners, and permissions.

**"TTL guarantees expiration at the exact scheduled minute."** TTL cleanup and business deadlines are separate concerns.

**"Events arrive exactly once and in order."** Retries, out-of-order delivery, and network failures must be designed for.

**"The read model has all fields, so it is the source of truth."** Derived data can lag; critical write paths must enforce invariants at the authoritative source.

**"Low average writes mean no hotspots."** A handful of keys can absorb the vast majority of updates.

**"Having an ID makes it safe."** Identity does not replace tenant authorization, lifecycle, and integrity checks.

## 31. Applied Exercises

### Exercise A — Customer Changes Address

A `Customer` has an address book, and a `CONFIRMED` `Order` must ship to the locked-in address.

**Question:** Should `Order` store only `addressId` or an address snapshot?

**Reasoning direction:** an address snapshot inside `Order` preserves shipping details at checkout; keeping a reference can still track the original source. Changing an `Order`'s shipping address is a separate business command, not an automatic side effect of editing the `Customer` address book.

### Exercise B — 2 Million Views

A `Product` receives millions of view events in a month.

**Question:** Should all of them be stored in `Product.views[]`?

**Reasoning direction:** high write frequency, unbounded array, and different lifecycle/retention from `Product`. Consider a separate event/time-series store and a counter projection.

### Exercise C — Category Renamed

A `Category` has 100,000 `Product`s and is renamed quarterly. The catalog page needs fast reads.

**Question:** How should referencing and projections be combined?

**Reasoning direction:** `Category` owns the source, `Product` stores `categoryId`; a read model or cache serves display. Choose between update fan-out and batch/cache reads based on freshness SLO and cost.

### Exercise D — Enrollment With Score and Progress

A `User` enrolls in a `Course` with progress, score, and completion status.

**Question:** Is storing `courseId` in `user.enrolledCourseIds` enough?

**Reasoning direction:** `Enrollment` has its own attributes and lifecycle, so it can be an independent document with `userId` and `courseId`. `User` and `Course` exist separately.

### Exercise E — Out-of-Order Events

A consumer receives `ProductChanged` version 15, then version 14.

**Question:** How do you prevent the projection from rolling back its version?

**Reasoning direction:** update conditionally on `sourceVersion`, deduplicate, and handle initial creation when the projection does not yet exist; never assume network arrival order equals mutation order.

### Exercise F — Deleting a Provider

A `Provider` closes their account while active `Booking`s and historical `Booking`s remain.

**Question:** Which data should be hidden, retained, or handled via workflows?

**Reasoning direction:** hide search projections, handle active `Booking`s per business rules, retain or minimize historical snapshots per policy, and reconcile references and permissions.

### Exercise G — Flash Sale

One SKU sees 5,000 stock-reservation commands per second, while the `Product` description changes once a month.

**Question:** Should stock be embedded inside `Product`?

**Reasoning direction:** frequency and owners differ. Separating `Inventory` protects updates and lets distribution scale independently; use conditional writes, idempotency, and reservation workflows as needed.

## 32. Template for Documenting Model Decisions

You can document a relationship like this:

~~~yaml
relationship: Order -> Product
source:
  entity: Product
  owner: CatalogService
reference:
  field: productId
  scope: tenantId
  stability: immutable
snapshot:
  owner: Order
  fields:
    - skuAtPurchase
    - nameAtPurchase
    - unitPriceMinor
  captureAt: OrderConfirmed
  updateFromSourceAfterCapture: false
lifecycle:
  productDeactivation: "Order history keeps permitted snapshot"
consistency:
  currentCatalog: "Product source or approved projection"
  orderHistory: "Order snapshot"
readPatterns:
  - "Read order with lines by orderId"
  - "Read current product by productId"
invariants:
  - "Order total matches confirmed lines"
  - "Purchase price does not follow current catalog price"
~~~

This is a design specification, not YAML automatically executed by MongoDB. Decisions must be translated into domain code, storage rules, indexes, APIs, event contracts, and operational procedures.

## 33. Practical Decision Process

1. **Identify the relationship:** how are the two entities related?
2. **Identify the owner:** who holds authority over each field and creating/deleting the relationship?
3. **Map the lifecycle:** does data exist independently, require historical retention, or have a TTL?
4. **Measure the workload:** read/write rates, skew, fan-out, cardinality, and retention period.
5. **Classify copies:** live source, reference, snapshot, cache, or projection?
6. **Define invariants:** which rules must hold immediately within a transaction?
7. **Choose the structure:** embed, reference, or relationship entity matched to actual queries.
8. **Design synchronization:** `sourceVersion`, events/CDC/outbox, idempotency, deletion, rebuilds.
9. **Protect authorization:** tenant scope, sensitive-field controls, and retention.
10. **Test under concurrency and faults:** duplicate events, out-of-order delivery, deleted sources, backfills, hot keys, failovers.
11. **Observe operations:** projection lag, orphaned references, conflicts, p95/p99 latency, and index cost.
12. **Plan evolution:** can large arrays be split out or historical snapshots added later?

## 34. Conclusion

The three design axes answer three distinct questions:

- **Ownership:** Who has authority to state which value is valid?
- **Lifecycle:** With whom must the data live, change, and be deleted?
- **Change frequency:** How often are the data and relationship touched, and in how many places?

A pragmatic rule of thumb:

> **Same owner, same lifecycle, bounded size, and frequently mutated atomically together → consider embedding. Independent owner or lifecycle → reference. Value must reflect a historical point in time → snapshot. Need fast reads and lag is acceptable → projection/cache with a sync contract.**

This is a guiding heuristic, not a substitute for analyzing invariants, sharding, and real workloads. In NoSQL, **data duplication is not inherently a flaw**; trouble arises when a copy lacks a clear owner, is updated contrary to its lifecycle, or triggers excessive writes when source data changes. When all three axes are explicit, the relationship model becomes easy to explain, easier to keep consistent, and able to evolve with the system.
