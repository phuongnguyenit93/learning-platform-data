# Comparing Low-Duplication Models vs. Access-Path-Optimized Models

In NoSQL design, two goals often pull data modeling in opposite directions:

1. **Minimizing data duplication:** each business fact has one primary owning location; other places store reference keys and query or join when needed. This reduces how many records must be edited when data changes.
2. **Optimizing access paths:** organizing data to match exactly what an API or screen reads, even storing selected fields across multiple records, tables, or keys for fast queries with fewer joins.

There is no rule saying "always avoid duplication" or "NoSQL must duplicate everything". Focusing solely on avoiding duplication can force a page to read and join too many sources. Focusing solely on read speed can force a single source edit to update thousands of copies, letting stale and fresh values coexist. What is needed is defining **the source of truth**, **real read/write paths**, **business invariants**, **acceptable sync lag**, and **operational costs**.

This lesson uses an **e-commerce product listing** example in MongoDB to compare both models, then extends to Redis, Cassandra, and historical-data scenarios. Numbers in examples are educational assumptions, not benchmarks or universal default configurations.

## 1. First, Understand What "Data Duplication" Means

Consider a product sold by a seller. The listing page needs to display:

~~~text
productId          p-42
title              A5 Notebook
priceMinor         80000
currency           VND
sellerDisplayName  An Stationery
availability       IN_STOCK
~~~

There are two approaches:

**The low-duplication model** stores product details in **`products`**, seller names in **`sellers`**, and stock in **`inventory`**. Product documents store only **`sellerId`** as a reference. Renaming a seller writes to a single location.

**The read-path-optimized model** also stores **`product_cards`** documents pre-containing both the seller name and stock status. The product listing API reads only this collection, while requiring mechanisms to update copies whenever **`sellers`** or **`inventory`** changes.

~~~mermaid
flowchart LR
    subgraph Canonical["Source data"]
      P["products"]
      S["sellers"]
      I["inventory"]
    end
    P -->|"sellerId"| S
    P -->|"productId"| I
    P --> V["product_cards: read model"]
    S --> V
    I --> V
    V --> A["Product listing API"]
~~~

**The same datum appearing in multiple places is not automatically wrong.** It may be:

- **A derived copy:** the current seller name copied onto product cards for fast reads, requiring sync when renamed.
- **A cache:** values that can expire or rebuild from the primary source, typically paired with TTLs/invalidation.
- **A historical snapshot:** the unit price at purchase time stored on an invoice; **never** updated when the catalog price changes.
- **A shared entity:** a seller profile has its own identity and lifecycle; never turn each copy into a competing primary source.

A mandatory step is assigning **semantics** to duplicated data: must it match the live source now, may it lag, or must it preserve a past state permanently?

## 2. Two Design Directions and What Each Optimizes

| Criterion | Low Duplication (Separate Sources + References) | Access-Path Optimized (Denormalized / Read Model) |
|---|---|---|
| **Where source data updates** | Usually centralized in one owning entity | Should still have a primary source; copies sync from it |
| **Reading a composite page** | May require joins, batch reads, or multiple round-trips | Can fetch a single pre-assembled document/item |
| **Updating shared info** | Edit one place; primary reads see new value per consistency mode | May require updating large batches of copies |
| **Storage** | Usually fewer copies of the same field | Adds duplicated payloads, indexes, checkpoints |
| **Write cost** | Writes to authoritative source | Write amplification from updating read models |
| **Freshness of displayed data** | Depends on read path, caches, replicas, and consistency | Depends on synchronous vs. asynchronous sync |
| **Querying a new dimension** | May need additional indexes/lookups | May require building another read model |
| **Read/write within one consistency boundary** | Easier to keep one clean source entity | Must separate source invariants from read copies |
| **Deletes / permission changes** | Fewer business copies to track down | Must find and update copies, caches, archives |
| **System complexity** | Complexity in read paths and joins | Complexity in sync pipelines, partial failures, operations |

The term **"normalization"** commonly describes reducing duplication; **"denormalization"** describes copying or reorganizing data for access goals. In NoSQL, this is **a spectrum of choices**, not two mutually exclusive extremes.

For instance, an order document can embed its own line items (natural within the same transaction), reference `customerId` (an entity with its own identity), and publish to an order-list read model. All three techniques can coexist.

## 3. Start With Access Patterns, Not Collection Counts

Suppose an office-supplies marketplace has these requirements:

1. Customers pick category **`stationery`**, view the **20 most recently updated products**, with seller name, current price, and in/out-of-stock label.
2. Customers open product details by **`productId`**; must see catalog details and seller info.
3. Sellers update **`displayName`**; listing pages must reflect changes within an acceptable window.
4. Inventory updates **`availableStock`** continuously as orders are placed or canceled.
5. At checkout, the system **must re-verify price and stock at authoritative sources**, never charging based solely on a cached product card.
6. Administrators can suspend a product; suspended products must not appear on public read paths per contract.

Read/write requirements table:

| Operation | Input Conditions | Required Output | Freshness / Atomicity |
|---|---|---|---|
| List category | `tenantId`, `categoryId`, cursor | 20 sorted product cards | E.g., tolerates up to 30s lag on seller name |
| Product detail | `tenantId`, `productId` | Catalog + seller + availability | Product data fresh enough for detail view |
| Rename seller | `tenantId`, `sellerId` | Rename exactly one seller | **`sellers`** source accurate right after write succeeds |
| Change price | `tenantId`, `productId` | Valid current price | Checkout must verify latest price per contract |
| Reserve stock | `tenantId`, `productId`, `quantity` | Never reserve more than allowed | Stock condition must be guarded at write time |
| Unpublish | `tenantId`, `productId` | Stop selling suspended product | Never rely solely on lagging copies |

The **30-second** lag mark is an illustrative assumption. If business rules demand "hide immediately upon unpublish", an asynchronous read model cannot guarantee that unless the API checks source status or uses an immediate revocation mechanism.

Thus, **lagging seller names may be acceptable while stale inventory for sales confirmation is not**. Never force all fields under one uniform consistency level.

## 4. Low-Duplication Model: Separate Sources and Reference Keys

In MongoDB, a model might look like:

~~~javascript
// products: product with independent identity
{
  _id: "p-42",
  tenantId: "shop-a",
  sellerId: "seller-7",
  categoryIds: ["stationery", "office"],
  title: "A5 Notebook",
  priceMinor: 80000,
  currency: "VND",
  published: true,
  updatedAt: ISODate("2026-11-14T09:00:00Z")
}

// sellers: one seller can own many products
{
  _id: "seller-7",
  tenantId: "shop-a",
  displayName: "An Stationery",
  version: 3
}

// inventory: authoritative stock state for the product
{
  _id: "p-42",
  tenantId: "shop-a",
  availableStock: 18
}
~~~

These documents are **illustrative models**; production deployments need ID conventions, authorization, validation, and workload-matched indexes.

Pros:

- **`sellers.displayName`** is managed in one document.
- **`products.priceMinor`** has one source for current price.
- **`inventory.availableStock`** has one control point for stock deductions.
- Catalog, sellers, and inventory keep **separate lifecycles and update rates**.
- Editing a seller profile does not rewrite all product documents.

The drawback is that the API must gather multiple entities. Reading each product then issuing separate queries for seller name and stock easily causes **N+1 queries**.

### Two-Phase Source Reads

First fetch the 20 matching products:

~~~javascript
db.products.createIndex({
  tenantId: 1,
  categoryIds: 1,
  published: 1,
  updatedAt: -1,
  _id: -1
});

const productsPage = db.products.find(
  {
    tenantId: "shop-a",
    categoryIds: "stationery",
    published: true
  },
  {
    _id: 1,
    sellerId: 1,
    title: 1,
    priceMinor: 1,
    currency: 1,
    updatedAt: 1
  }
)
.sort({ updatedAt: -1, _id: -1 })
.limit(20)
.toArray();
~~~

**`categoryIds`** is an array, making that index a **multikey index**. This is only a **candidate index**: whether sorting uses the index efficiently depends on query predicates, multikey rules, and MongoDB's query planner. Inspect **`explain("executionStats")`** on representative data rather than assuming `createIndex` eliminates every sort stage.

Next, collect `sellerId`s and `productId`s for **that exact 20-product page** to fetch referenced data:

~~~javascript
const sellerIds = [...new Set(productsPage.map(p => p.sellerId))];
const productIds = productsPage.map(p => p._id);

const sellerRows = db.sellers.find(
  { _id: { $in: sellerIds }, tenantId: "shop-a" },
  { _id: 1, displayName: 1 }
).toArray();

const inventoryRows = db.inventory.find(
  { _id: { $in: productIds }, tenantId: "shop-a" },
  { _id: 1, availableStock: 1 }
).toArray();

const sellersById = new Map(sellerRows.map(s => [s._id, s]));
const stockByProduct = new Map(inventoryRows.map(i => [i._id, i]));

const cards = productsPage.map(p => ({
  productId: p._id,
  title: p.title,
  priceMinor: p.priceMinor,
  currency: p.currency,
  sellerDisplayName: sellersById.get(p.sellerId)?.displayName ?? null,
  availability: (stockByProduct.get(p._id)?.availableStock ?? 0) > 0
    ? "IN_STOCK"
    : "UNKNOWN_OR_OUT_OF_STOCK"
}));
~~~

This snippet targets **`mongosh`** with modern JavaScript. **`UNKNOWN_OR_OUT_OF_STOCK`** deliberately distinguishes a missing inventory row from confirmed stock; production apps must specify how missing references are handled.

For a 20-item page, two-phase reads collapse repeated lookups into **one `products` query, one batched `sellers` query, and one batched `inventory` query**. Joining still has cost, yet this refutes the myth that referencing inevitably causes 20–40 network round-trips.

## 5. Joining Directly in MongoDB With `$lookup`

On the same data, a MongoDB aggregation pipeline can join the required fields:

~~~javascript
db.products.aggregate([
  {
    $match: {
      tenantId: "shop-a",
      categoryIds: "stationery",
      published: true
    }
  },
  { $sort: { updatedAt: -1, _id: -1 } },
  { $limit: 20 },
  {
    $lookup: {
      from: "sellers",
      let: { sellerRef: "$sellerId", tenantRef: "$tenantId" },
      pipeline: [
        {
          $match: {
            $expr: {
              $and: [
                { $eq: ["$_id", "$$sellerRef"] },
                { $eq: ["$tenantId", "$$tenantRef"] }
              ]
            }
          }
        },
        { $project: { _id: 1, displayName: 1 } }
      ],
      as: "seller"
    }
  },
  {
    $lookup: {
      from: "inventory",
      let: { productRef: "$_id", tenantRef: "$tenantId" },
      pipeline: [
        {
          $match: {
            $expr: {
              $and: [
                { $eq: ["$_id", "$$productRef"] },
                { $eq: ["$tenantId", "$$tenantRef"] }
              ]
            }
          }
        },
        { $project: { _id: 1, availableStock: 1 } }
      ],
      as: "stock"
    }
  },
  {
    $project: {
      _id: 0,
      productId: "$_id",
      title: 1,
      priceMinor: 1,
      currency: 1,
      sellerDisplayName: { $arrayElemAt: ["$seller.displayName", 0] },
      availableStock: { $arrayElemAt: ["$stock.availableStock", 0] }
    }
  }
]);
~~~

Placing **`$match → $sort → $limit` before `$lookup`** works when product selection and ranking depend solely on **`products`** fields. We only join seller/inventory for the 20 products actually on the page.

However, if the requirement changes to **"filter in-stock products, then take the 20 newest among them"**, limiting to 20 before checking stock returns fewer or wrong results. You must then restructure the query or maintain a read model/index reflecting availability before limiting. **Stage order is part of semantics**, not just a performance tweak.

MongoDB supporting `$lookup` does not make joining huge sets universally cheap. Selectivity, indexes, payload size, tenant skew, and collection count still drive runtime.

## 6. Access-Path-Optimized Model: Pre-Built Product Cards

Suppose metrics show category listings receive heavy traffic while seller names rarely change. A dedicated read model can fit:

~~~javascript
// product_cards: derived read copy, not the sole source of price/stock
{
  _id: "p-42",
  tenantId: "shop-a",
  categoryIds: ["stationery", "office"],
  title: "A5 Notebook",
  priceMinor: 80000,
  currency: "VND",
  published: true,
  sellerId: "seller-7",
  sellerDisplayName: "An Stationery",
  sellerVersion: 3,
  availability: "IN_STOCK",
  updatedAt: ISODate("2026-11-14T09:00:00Z"),
  projectionUpdatedAt: ISODate("2026-11-14T09:00:02Z")
}
~~~

The API can query just one collection:

~~~javascript
db.product_cards.find(
  {
    tenantId: "shop-a",
    categoryIds: "stationery",
    published: true
  },
  {
    title: 1,
    priceMinor: 1,
    currency: 1,
    sellerDisplayName: 1,
    availability: 1,
    updatedAt: 1
  }
)
.sort({ updatedAt: -1, _id: -1 })
.limit(20);
~~~

This reduces read-time assembly because one read model holds prepared fields. Still, suitable indexes and query-plan measurement are mandatory. **Denormalization does not magically yield fast performance if filters and sorts lack index support.**

### Every Field's Source of Truth Must Be Transparent

| Field in `product_cards` | Primary Source | Allowed Lag in Example |
|---|---|---|
| `title`, `priceMinor`, `currency` | `products` | Per listing contract; checkout re-verifies |
| `published` | `products` | If immediate hiding is mandatory, read/revocation checks must enforce it |
| `sellerDisplayName` | `sellers` | E.g., max 30 seconds |
| `availability` | `inventory` | Advisory badge only; does not confirm transactions |
| `categoryIds` | `products` | Synced when product switches categories |
| `sellerVersion` | `sellers` | Used to reject stale updates and reconcile |
| `projectionUpdatedAt` | read-model pipeline | Observes copy age; does not replace source version |

Users must never treat **`IN_STOCK`** on a card as a valid reservation. Available stock can change right after rendering; checkout must run conditional writes or reservations against the inventory source.

## 7. How Many Writes Does Fast Reading Trade Off?

Suppose one seller has **20,000 products**. When **`displayName`** changes:

**Low-duplication model:**

~~~text
UPDATE sellers["seller-7"].displayName
-> one source entity changes
-> new page reads join to primary source per chosen consistency model
~~~

**Denormalized read-model approach:**

~~~text
UPDATE sellers["seller-7"].displayName
-> emit SellerRenamed event
-> find product_cards for seller-7
-> update up to 20,000 related product cards
-> confirm sync / retries / reconciliation
~~~

The **20,000** figure is the number of documents **potentially needing updates**, not necessarily 20,000 separate network round-trips. Databases support bulk operations; pipelines can batch or rebuild differently. Still, write volume, index maintenance, and sync costs remain real.

Conceptually:

\[
\text{Write amplification}
\approx
\frac{\text{operations/copies updated}}{\text{source entities modified}}
\]

When one seller rename updates 20,000 product cards, derived-record write amplification is very high. This is conceptual; physical I/O also depends on indexes, storage engines, batching, and replication.

Conversely, if product listings are read thousands of times per second, **joining sellers on every page** also carries cost. Evaluate both on the same scale:

- Read requests per second.
- Products rendered per request.
- Name/price/stock mutations per second.
- Copies affected per mutation.
- CPU, disk I/O, network, and p95/p99 latency.
- Maximum allowed lag and failure recovery.

Never claim "duplicating `sellerName` is always faster" if rename fan-out outweighs read savings or if caching/batched lookups already serve reads efficiently.

## 8. Not Every Field Should Be Duplicated

A nuanced choice is **selective denormalization** rather than copying every attribute.

| Field | Characteristics | Consideration |
|---|---|---|
| Seller display name | Changes rarely, read often | Copying onto product cards can pay off |
| Current price | Varies by industry; transaction-critical | Short-lived display copy fine, checkout must verify source |
| Exact available stock | Mutates constantly across many orders | Never rely on lagging copies to prevent overselling |
| Availability badge | Advisory "in stock" label acceptable | Cacheable if UI understands limits |
| Product title | Read frequently, edited infrequently | Can embed in card with source version |
| User password hash / secrets | Sensitive, specialized access paths | Never copy into public read models |
| Full review list | Grows unboundedly, can get huge | Store separately; copy only aggregates like `ratingCount` if needed |
| Total rating stars | Derived metric updatable via events | Keep only with clear calculation/reconciliation rules |

"Denormalize the whole object for convenience" leaks sensitive fields into caches/indexes, makes schema changes rigid, and multiplies personal-data erasure costs.

**A read model should contain only the fields needed by one query or tight group of access patterns**, not an unconditional dump of all source collections.

## 9. Syncing Duplicated Data: Synchronous or Asynchronous?

There are two primary modes.

### 9.1. Synchronous Updates Within a Transaction Scope

When writing the primary source, update derived copies in the same transaction if all writes fit within database-supported boundaries and the problem genuinely demands that coupling.

Pros: shrinks the window of divergence among records in the transaction. Cons: larger transactions increase write work, contention, latency, and retryable abort rates.

If renaming a seller touches 20,000 cards, never blindly wrap it in one giant transaction. Evaluate limits, performance, fan-out scale, and freshness needs.

### 9.2. Asynchronous Updates From Change Events

A common pattern:

~~~mermaid
flowchart TD
    A["Rename seller command"] --> B["Update primary sellers source"]
    B --> C["Write versioned outbox / change event"]
    C --> D["Worker receives SellerRenamed"]
    D --> E["Batch-update related product_cards"]
    E --> F["Record checkpoint & measure lag"]
    E -->|"Error"| G["Safe retry / dead-letter / reconcile"]
    G --> D
~~~

Here, primary writes succeed before all product cards finish updating. You must **define the acceptable drift window** and monitor it.

Illustrative event:

~~~json
{
  "eventId": "seller-7-version-4",
  "eventType": "SellerRenamed",
  "tenantId": "shop-a",
  "sellerId": "seller-7",
  "version": 4,
  "displayName": "An Stationery",
  "occurredAt": "2026-11-14T10:00:00Z"
}
~~~

**`version`** is the seller's monotonic version issued by the source; consumers use it to reject older events arriving after newer ones. **`eventId`** identifies redeliveries. These differ: one event can be redelivered multiple times while its `version` stays unchanged.

## 10. Preventing State Regression on Out-of-Order Events

Suppose a seller renames twice:

~~~text
Version 4: "An Stationery"
Version 5: "An Office"

Consumer arrival order:
  event version 5 arrives first
  event version 4 arrives second
~~~

If the consumer overwrites **`sellerDisplayName`** unconditionally on every event, product cards end up reverting to version 4.

Version-conditioned update:

~~~javascript
db.product_cards.updateMany(
  {
    tenantId: "shop-a",
    sellerId: "seller-7",
    $or: [
      { sellerVersion: { $lt: 5 } },
      { sellerVersion: { $exists: false } }
    ]
  },
  {
    $set: {
      sellerDisplayName: "An Office",
      sellerVersion: 5,
      projectionUpdatedAt: ISODate("2026-11-14T10:00:05Z")
    }
  }
);
~~~

When version 4 arrives later, the consumer filters with **`sellerVersion < 4`**; cards already at version 5 are untouched. This is part of out-of-order protection.

Production systems must also handle:

- Updating **`sellers`** before emitting events using a mechanism that never loses events.
- When new products for the same seller are created mid-fan-out, new cards receive the right version.
- Retrying an update batch never downgrades versions or overwrites newer state.
- If a product switches sellers mid-processing, block old-seller events from corrupting the live product.
- If legacy records lack **`sellerVersion`**, backfill or handle initial conditions safely.
- If any copy is missed completely, reconciliation or rebuild jobs repair it from source.

**A successful `updateMany` does not prove all 20,000 cards were updated** if new records or concurrent mutations happen during the run. Inspect modified counts, checkpoints, re-scan rules, and reconciliation per business goals.

## 11. Preventing Lost Events on Source Updates

Classic bug:

~~~text
1. UPDATE sellers succeeds
2. Application crashes before publishing SellerRenamed
3. product_cards never receives the update
~~~

Emitting events via an independent post-commit network call leaves primary sources and event buses permanently diverged without recovery mechanisms.

Options:

**Transactional outbox:** write the seller mutation and an outbox row in the same database transaction when supported. A worker reads the outbox, publishes events, and updates state per retry workflow. Consumers still need idempotency because events may redeliver.

**Change data capture / change streams:** observe changes from the source store; understand change-log retention, resume tokens/checkpoints, prolonged-outage gaps, and backfills.

**Periodic reconciliation:** compare versions/timestamps or critical fields between source and read model, repairing missing/wrong entries.

Not every system needs all three simultaneously. Yet if read models inform important actions, handle **lost events, duplicates, reordering, and mid-flight consumer stops**.

## 12. Two Consistency Layers: Source Invariants and Read Freshness

A system can enforce two distinct levels:

**Source invariant:** when a customer orders 4 units, stock must never deduct below zero. MongoDB conditional update example:

~~~javascript
const requested = 4;

const stockResult = db.inventory.updateOne(
  {
    _id: "p-42",
    tenantId: "shop-a",
    availableStock: { $gte: requested }
  },
  { $inc: { availableStock: -requested } }
);

if (stockResult.modifiedCount !== 1) {
  print("Unable to reserve requested quantity");
}
~~~

Checking the condition atomically inside the update prevents two clients from reading the same old stock and both deducting. This illustrates one SKU; multi-SKU orders and payments require dedicated invariant/transaction/reservation workflows.

**Read freshness:** product cards might still display **`IN_STOCK`** for a few seconds after stock hits zero. If the product accepts advisory badges, display lag does not allow checkout to oversell.

If business rules require hiding **`unpublished`** products immediately upon completion, choose among:

- Checking source state before display or before critical actions.
- Using synchronous updates/invalidation with appropriate guarantees.
- Never relying solely on async read models for visibility decisions when lag is disallowed.

**Duplicating data for fast reads never alters invariant ownership.** The system still needs clear write boundaries governing valid prices, stock counts, and permissions.

## 13. Historical Data Is a Completely Different Kind of Intentional Duplication

Example paid order:

~~~javascript
{
  _id: "order-900",
  tenantId: "shop-a",
  productId: "p-42",
  items: [
    {
      productId: "p-42",
      titleAtPurchase: "A5 Notebook",
      unitPriceAtPurchase: 80000,
      quantity: 2
    }
  ],
  totalMinor: 160000,
  currency: "VND",
  status: "PAID"
}
~~~

If the catalog price rises from **80,000** to **90,000 VND**, live product cards can update, whereas **`unitPriceAtPurchase`** on past orders **must never sync to the catalog**. It is a transaction snapshot, not a stale cache.

Distinguish:

| Copy Type | Goal | When Primary Source Changes |
|---|---|---|
| **Historical snapshot** | Preserve finalized facts | Does not change with current source |
| **Cache** | Cut latency for current data | Expires / invalidated / rebuilt |
| **Read model** | Organize data for a query | Synced via events/backfills within allowed lag |
| **Replica** | Engine-level fault tolerance / read scaling | Synced by database replication mechanics |

A **database replica** is not the same concept as a **denormalized read model**. Replicas copy engine storage for availability/reads; read models reshape **logical data structures** to serve different queries.

Confusing snapshots with caches destroys transaction records and financial history.

## 14. When Queries Evolve, Optimization Models Must Evolve Too

Suppose on day one there was only "product details by `productId`". Reading one product, one seller, and one inventory record was fast enough.

Later, three new queries arrive:

1. **Category listing:** 20 newest cards per page.
2. **All products of a seller:** paginated by `updatedAt`.
3. **Weekly top-selling products:** aggregated order quantities.

These three paths differ:

~~~text
Get product by productId
  -> products + seller + stock

List products by category
  -> product_cards indexed by category + sort key

List products by seller
  -> products indexed by sellerId + sort key,
     or a dedicated read model if needed

Top-selling by week
  -> sales_aggregates_by_week or analytics pipeline
~~~

Do not bloat **`product_cards`** into a catch-all record carrying every statistic for every screen. A read model earns its keep when it serves **a sufficiently important access path** at explainable, bounded sync cost.

### Add an Index or Build Another Read Model?

Before duplicating data, ask:

- Can existing source queries use better indexes, projections, or pagination?
- Can reference lookups be batched to eliminate N+1 queries?
- Can `$lookup` run after filtering/limiting the primary set?
- Does a short-lived keyed cache absorb most read load?
- Does the query genuinely sort/filter across attributes of multiple entities?
- Which bottleneck—latency, CPU, memory, or network—shows up in actual metrics?

**Adding indexes** carries write/storage costs, yet is usually far simpler than a multi-collection sync pipeline. **Adding a read model** should be justified by measured workload needs, not a knee-jerk reaction to every join.

## 15. Wide-Column Model: Optimizing by Changing Access Keys

In Cassandra, tables are designed around **partition keys** and **clustering columns** for known queries. To look up products by `productId`:

~~~sql
-- Illustrative CQL on a configured demo keyspace
CREATE TABLE catalog.products_by_id (
  tenant_id text,
  product_id text,
  title text,
  price_minor bigint,
  seller_id text,
  PRIMARY KEY ((tenant_id, product_id))
);
~~~

Another access path: "20 newest published products in a category for a given month". This may require:

~~~sql
CREATE TABLE catalog.products_by_category_month (
  tenant_id text,
  category_id text,
  month_bucket text,
  published_at timestamp,
  product_id text,
  title text,
  price_minor bigint,
  seller_name text,
  PRIMARY KEY (
    (tenant_id, category_id, month_bucket),
    published_at,
    product_id
  )
) WITH CLUSTERING ORDER BY (published_at DESC, product_id DESC);
~~~

Querying one bucket:

~~~sql
SELECT product_id, title, price_minor, seller_name, published_at
FROM catalog.products_by_category_month
WHERE tenant_id = 'shop-a'
  AND category_id = 'stationery'
  AND month_bucket = '2026-11'
LIMIT 20;
~~~

In the second table, **`title`**, **`price_minor`**, and **`seller_name`** are duplicated from product/seller sources. In return, category-month reads hit a single partition and read pre-sorted rows.

Watch out for:

- Multi-month queries must compute relevant **`month_bucket`**s and merge in order.
- A category with huge monthly product volumes can create oversized/hot partitions; finer buckets or sharding may be needed.
- Changing **`published_at`** (a clustering key) or moving categories may require **deleting the old-key row and inserting a new-key row**, not an ordinary field update.
- Renaming a seller requires syncing/reconciling every derived row holding `seller_name`.
- Reading two tables does not automatically observe a mutation simultaneously; each table needs an explicit consistency contract.

This is the hallmark of query-driven NoSQL design: **one entity can appear in multiple tables sorted by different keys** to serve prioritized access patterns.

## 16. Key–Value: Caching One Card or Maintaining Relationship Sets?

In Redis, a cached product card can be one key:

~~~redis
SET product-card:shop-a:p-42 "{\"title\":\"A5 Notebook\",\"priceMinor\":80000,\"sellerDisplayName\":\"An Stationery\"}" EX 60
GET product-card:shop-a:p-42
TTL product-card:shop-a:p-42
~~~

On expiration, the app rebuilds from source. This is a **per-`productId` cache**, cutting repeated reads for one product's card/details. Yet it **does not by itself serve** "20 newest products in category `stationery`", because you need a way to locate and order `productId`s in that category.

A Sorted Set can hold time-scored IDs, e.g.:

~~~redis
ZADD category:shop-a:stationery:products 1794646800 "p-42"
ZREVRANGE category:shop-a:stationery:products 0 19
~~~

The score here is purely an **illustrative timestamp**. After fetching 20 IDs, the app still fetches product cards, checks permissions, and handles cache misses. Removing a product from a category must update the index set, not just delete the card key.

In Redis Cluster, multi-key operations face hash-slot and command restrictions. Never assume updating a product card and a sorted set together is an atomic transaction across all deployments.

Key–value stores shine for simple keyed lookups, yet **structured values, ID sets, and read models all need sync policies**. Cache misses, evictions, TTLs, and out-of-order events are part of the design.

## 17. Many-to-Many Relationships: Duplicate or Join Based on Query Direction

Consider learners and courses:

~~~text
student-01 -> course-nosql
student-01 -> course-java
student-02 -> course-nosql
~~~

Storing only **`courseIds[]`** in `student` makes "courses of a student" easy while making "students of a course" scan across huge numbers of students.

Storing arrays on **both sides**:

~~~text
students.student-01.courseIds = [course-nosql, course-java]
courses.course-nosql.studentIds = [student-01, student-02]
~~~

creates two relationship records that must update together. If one side fails, two screens disagree.

A dedicated primary-source model:

~~~javascript
{
  _id: "enrollment-101",
  tenantId: "school-a",
  studentId: "student-01",
  courseId: "course-nosql",
  status: "ACTIVE",
  enrolledAt: ISODate("2026-11-14T09:00:00Z")
}
~~~

With **`enrollments`**, create an index by student and an index by course, plus a unique compound index on **`(tenantId, studentId, courseId)`** if business rules allow one link per pair. This gives both a single relationship source of truth and fast bidirectional reads via indexes.

Only when indexed queries fail load targets or multi-hop traversal is needed should you add specialized read models, adjacency lists, or graph edges. **Not every N:M relationship needs two duplicated business copies in both directions.**

## 18. Measure Both Read Cost and Update Cost

A model is only optimal once measured on critical access patterns.

### Metrics to Collect

| Group | Metric | Question It Answers |
|---|---|---|
| Reads | p50/p95/p99 API latency | How long do users actually wait? |
| Reads | Database calls / request | Are there N+1s or excessive round-trips? |
| Reads | Documents / keys examined | Are scans inspecting far more records than returned? |
| Reads | Bytes returned / read | Are embedded documents bloated with unused fields? |
| Writes | Records updated per source change | Is write amplification excessive? |
| Writes | p95 latency and conflict rate | Do transactions/fan-outs slow source writes? |
| Sync | Projection lag | Time from source event to accurate read model |
| Sync | Retried / dead-lettered events | Are copies being dropped or stalled? |
| Sync | Version mismatches | Which read copies lag behind source? |
| Storage | Data / index / backup bytes | How much total footprint does duplication add? |
| Correctness | Checkout validation failures | Does lagging UI cause frequent order rejections? |
| Operations | Rebuild / backfill duration | Can read models recover smoothly after faults? |

Rough sizing calculation: **1,000,000 products**, appearing in an average of **2 categories**, with each category card adding **600 bytes** of payload:

\[
1\,000\,000 \times 2 \times 600
= 1\,200\,000\,000\ \text{bytes}
\approx 1.2\ \text{GB (decimal)}
\]

That 1.2 GB covers only **raw payload in the read copy**. Real footprint adds indexes, metadata, compression, replication, padding, logs, and backups. When one source record updates once yet the read model writes many entries, I/O and operational cost can outweigh raw storage.

In Cassandra or distributed stores, also evaluate partition sizes, hot partitions, and duplicating records across tables with differing keys. In MongoDB, inspect **`totalDocsExamined`**, **`totalKeysExamined`**, `$lookup` plans, and index selectivity. In Redis, track RAM, evictions, hit ratios, and multi-key command latency.

## 19. When Is a Low-Duplication Model the Better Choice?

Situations favoring referencing and minimal duplication:

- Data is **shared by many entities** and **changes frequently**, such as inventory or live permissions.
- Data requires **strict freshness**, while the system lacks strong enough sync mechanisms for copies.
- Potential copy counts are huge—one edit would fan out to millions of documents.
- Read paths look up by ID, referenced entity counts are modest, and **batched lookups / `$lookup` are already fast enough**.
- Sensitive data or strict erasure/revocation rules make wide duplication risky.
- Operational cost of maintaining read models outweighs read savings.

For instance, seller names can be served via a centralized cache keyed by **`sellerId`** rather than duplicated into every product card if sellers own huge catalogs and rename relatively often.

**Minimizing duplication does not mean omitting indexes.** Collections still need indexes for lookups and sorts. Normalizing at the business level never precludes storage-level indexing optimizations.

## 20. When Is an Access-Path-Optimized Model Worth It?

Situations favoring read models / denormalization:

- A screen experiences **very high read traffic**, combines multiple sources, and reads are a measured bottleneck.
- Filter/sort paths cannot run on the source schema without scanning huge datasets.
- Derived data needs relatively few fields, **changes infrequently**, and tolerates bounded sync lag.
- You can operate **a clear source of truth, retryable pipelines, idempotency, versioning, and reconciliation**.
- Separating read models keeps source write units small with clean invariants.
- Wide-column/key–value stores require physical ordering by specific query keys.

For example, a dashboard showing "top 20 best-selling products this week" can read a weekly aggregate rather than scanning all paid orders on every request.

Still, if top-20 results determine payouts, commissions, or financial decisions, lock down exact formulas, lag bounds, late-arriving data, deduplication, and source order reconciliation.

## 21. Safe Migration Strategy From Source Model to Read Model

Teams can start with a referenced model and introduce read models once load metrics prove the need—avoiding a risky "big bang migration" switching all users at once.

~~~mermaid
flowchart TD
    A["Existing source model serving traffic"] --> B["Define product_cards contract"]
    B --> C["Backfill read model from source"]
    C --> D["Capture live changes (CDC/outbox)"]
    D --> E["Reconcile versions, counts, and fields"]
    E --> F["Shadow read / compare outputs"]
    F --> G{"Accurate and fast enough?"}
    G -->|No| H["Fix pipeline, rebuild, observe"]
    H --> E
    G -->|Yes| I["Gradually shift read traffic"]
    I --> J["Monitor lag, errors, and rollback readiness"]
~~~

### Step 1 — Lock Down the Data Contract

Specify **`product_cards`** explicitly: which field copies which source, which fields may lag, query keys, missing seller/inventory behavior, and authorization rules.

### Step 2 — Backfill Historical Data

Build the read model from source collections in checkpointed batches. Handle live source edits occurring mid-backfill so stale snapshots never overwrite newer events—using consistent snapshots paired with CDC or versions/sequences depending on the database.

### Step 3 — Capture Live Changes

Implement outboxes/change streams, idempotent consumers, and version rules. When producers execute multi-step writes, know exactly which mutation an event represents and when it is committed.

### Step 4 — Reconcile Results

Compare counts by tenant/category, query result ID lists, key fields, versions, and mismatch rates. Equal document counts alone **are insufficient**, because equal counts can still hide wrong prices or statuses.

### Step 5 — Run Shadow Reads

Shadow-read a fraction of requests against both the source and read model, comparing differences within allowed lag bounds. Never expose unapproved shadow results to customers before validating security and accuracy.

### Step 6 — Gradual Cutover With Rollback

Use feature flags/canaries to shift traffic incrementally while watching p95/p99 latency, lag, and errors. Keep the old source read path ready early on, and establish runbooks for lagging read models or lost checkpoints.

**Rebuildability** is a major strength when read models hold strictly derived data: they can be wiped and rebuilt if source records and change logs suffice. Verify rebuildability rather than assuming it if change logs expire quickly.

## 22. Deletions, Permission Changes, and Unintended Copies

Denormalization multiplies the places data can live:

~~~text
Sources:
  products / sellers / inventory

Derived copies:
  product_cards
  Redis cache
  search index
  analytics exports
  backups/snapshots
~~~

When a seller requests personal-data erasure or a product is retracted, deleting the source record does not erase all copies immediately. Determine:

- Which copies must be deleted vs. retained under legal basis and for how long?
- Are **delete/unpublish** events prioritized to block serving retracted items?
- Do caches use TTLs, invalidation, or source checks on sensitive actions?
- Could a consumer replay an old **upsert** after a delete event and resurrect deleted data?
- Do search indexes/read models have checkpoints and orphan detectors?
- Do backup/restore procedures reapply deletion requests before exposing restored data?

A **versioned tombstone / deletion marker** or minimal deletion ledger prevents replays from resurrecting deleted records; scope it to authorization and retention policies. Never treat expiring one cache key via TTL as full compliance with data-erasure requests.

**Acceptable sync lag for a seller's display name is not acceptable lag for access revocation or data-takedown requests.** Classify events by severity and business contract.

## 23. Decision Table for a New System

| Design Question | If Answer Is "Yes" | Direction to Consider |
|---|---|---|
| Child data is small, bounded, and read with parent? | Yes | Embed in document/item |
| Entity has own identity, is shared, and updates independently? | Yes | Reference canonical source |
| Thousands/millions of N:M relationships? | Yes | Separate association/edge with bidirectional indexes |
| Read path performs heavy joins and is a measured bottleneck? | Yes | Try batch lookups, optimized joins, caching before read models |
| Need sorting/filtering on keys other than wide-column PK? | Yes | Access table / read model by alternate key |
| Field must be immediately accurate on critical decisions? | Yes | Never rely solely on eventually consistent copies |
| Value is a point-in-time transaction snapshot? | Yes | Embed snapshot; never sync backward from catalog |
| One source edit impacts huge numbers of copies? | Yes | Quantify write amplification and fan-out |
| Reliable retry/version/rebuild/reconciliation pipeline exists? | No | Limit critical derived copies |
| Strict deletion or authorization rules apply? | Yes | Minimize unnecessary copies; define explicit propagation |

Document decisions in a brief **ADR (Architecture Decision Record)**:

~~~markdown
## Decision: `product_cards` for Category Listing

Access pattern:
- 20 products by tenant/category, most recently updated

Primary sources:
- `products`: title/price/published/category
- `sellers`: displayName
- `inventory`: availableStock

Read model:
- `product_cards` holds display fields; availability is advisory only

Allowed freshness:
- `sellerDisplayName` <= 30 seconds (illustrative)
- Checkout verifies price + stock at authoritative sources

Sync:
- outbox/change stream + idempotent consumers + source versions
- reconciliation jobs, rebuildable from source

Risks:
- fan-out on seller rename
- stale copies, out-of-order events, deletion propagation

Verification:
- API p95/p99, documents examined, lag/mismatch rates,
  write amplification, rebuild duration
~~~

ADRs help future maintainers understand why fields are duplicated, which fields **must never be treated as the source of truth**, and when to revisit the decision.

## 24. Common Misconceptions

| Misconception | Problem | Accurate Understanding |
|---|---|---|
| "NoSQL forces denormalizing everything" | Creates pointless copies and hard updates | Choose by access pattern, ownership, and invariants |
| "Avoiding duplication means no index tuning needed" | Queries still scan large sets | Referencing and indexing are separate decisions |
| "`$lookup` is always slow" | May join only 20 indexed docs | Benchmark realistically before changing models |
| "A read model is always faster than sources" | Missing indexes, huge partitions, or lag | Still design keys/indexes and measure latency & accuracy |
| "A copy is a second source of truth" | Competing writes conflict | Designate canonical source vs. derived data |
| "Once an event publishes, all copies are accurate" | Consumers lag, fail, or drop events | Use retries, checkpoints, versions, reconciliation |
| "Setting a TTL guarantees freshness" | TTLs do not bound every field's freshness | Use invalidation/versions and source checks when needed |
| "Just update all products on seller rename" | Massive fan-out, partial failures | Weigh centralized cache/joins, batching, write amplification |
| "Duplicate price/stock so checkout skips source reads" | Risk overselling or stale prices | Display cards and transaction confirmations have different rules |
| "Order snapshots are misconfigured caches" | Overwrites finalized transaction history | Snapshots must preserve purchase-time state |
| "Fewer queries always means lower total cost" | Adds writes, indexes, storage, sync, deletes | Evaluate total read–write–operational cost |
| "Build one read model for every screen" | Bloated shape, optimal for no query | Model around specific query families |

## 25. Practical Decision Process

~~~mermaid
flowchart TD
    A["List read/write access patterns"] --> B["Identify source of truth and invariants"]
    B --> C["Design clean low-duplication sources"]
    C --> D["Measure queries, indexes, joins, latency"]
    D --> E{"Meets SLOs and cost?"}
    E -->|"Yes"| F["Keep model simple, monitor"]
    E -->|"No"| G["Batch lookups, projections, indexes, caching"]
    G --> H{"Satisfied now?"}
    H -->|"Yes"| F
    H -->|"No"| I["Design access-path-optimized read model"]
    I --> J["Define consistency, versions, retries, deletions"]
    J --> K["Backfill + shadow read + reconcile"]
    K --> L{"Accurate and fast enough?"}
    L -->|"No"| J
    L -->|"Yes"| M["Gradual traffic cutover, monitor"]
~~~

Step by step:

1. **Write requirements:** inputs/filters/sorts/limits/fields, read rates, and freshness needs.
2. **Name owners:** who writes names, prices, stock, permissions; what is a historical snapshot.
3. **Define invariants:** which fields must never be wrong when confirming actions.
4. **Start simple enough:** bounded references/embedding, sensible indexes and keys.
5. **Measure bottlenecks:** operation counts, bytes, query plans, p95/p99, contention.
6. **Optimize existing reads first:** projections, pagination, batched reads, lookups/indexes before wide duplication.
7. **Introduce read models when genuinely needed:** exact fields, keys, and freshness bounds.
8. **Design sync paths:** atomic/outbox, event IDs/versions, retries, rebuilds, reconciliation.
9. **Test lag and partial failures:** concurrent edits, out-of-order events, deletes, restores.
10. **Monitor post-launch:** read latency, write amplification, projection lag, mismatches, cost.

Remember: **read paths determine the shape data needs**, while **invariants and ownership determine which data holds primary authority**. Read optimization stays sustainable only with mechanisms keeping derived copies faithful to those rules.

## 26. Applied Exercises

### Exercise 1 — Compare Two Storage Models

A system has **`products`**, **`sellers`**, and **`inventory`**. Category pages show 20 products, seller name, and stock status. Sketch both designs: separate sources + references, and **`product_cards`**. For each, list query paths, source update points, and where stale data can arise.

### Exercise 2 — Quantify Fan-Out

A seller has **80,000 products** and changes `displayName` three times a month. Category pages serve **10,000 requests/minute** at 20 products per page. Estimate copy-update volume using product cards versus query/join volume in the referenced model. Explain why theoretical counts alone cannot decide without caching, indexes, batching, compression, and load distributions.

### Exercise 3 — Pick Fields to Denormalize

Evaluate **`title`**, **`sellerName`**, **`priceMinor`**, **`stockExact`**, **`stockBadge`**, **`passwordHash`**, and **`ratingAvg`**. Classify which belong in public read models, which must be verified at the source, and which must never appear. Specify freshness or security rules for each.

### Exercise 4 — Out-of-Order Events

A seller renames through versions **9 → 10 → 11**, yet a consumer receives **11, 9, 10**. If each event blindly overwrites `sellerName` in `product_cards`, what final state results? Propose an update condition using **`sellerVersion`** preventing regression to older data.

### Exercise 5 — Source Update Succeeds, Publish Fails

After updating `seller`, the app crashes before emitting the event. Describe using an **outbox** or **change stream** to recover, why consumers need idempotency, and what evidence proves the read model converged.

### Exercise 6 — Evolving Query Paths

Initially the app only read products by ID. Later it adds top-20 products per category and weekly top-seller pages. Propose indexes, batched/join reads, caches, or separate read models for each path. Specify which fields are canonical sources and which aggregates may lag.

### Exercise 7 — Historical Data

A product's price rises from 80,000 to 90,000 VND after a customer pays. If the order item stores **`unitPriceAtPurchase = 80,000`**, should it sync to 90,000? Contrast invoice snapshots with product-price caches and listing read models.

### Exercise 8 — From N:M Relations to Read Models

Learners join many courses; a course has many learners. Design **`enrollments`** as the relationship source with unique keys and bidirectional indexes. Under what conditions would you add dual adjacency lists or graph edges, and how do you prevent two inconsistent relationship sources?

### Exercise 9 — Wide-Column and Duplication

A Cassandra system must read products by `productId` and top newest products per category each month. Propose two tables keyed accordingly. When title/price changes, what must update across tables, and what happens if one update succeeds while the other fails?

### Exercise 10 — Safe Migration

A system using `$lookup` on sources wants to introduce `product_cards`. Design backfill, live event capture, result comparison, shadow reads, traffic cutover, rollback, and rebuild workflows. List at least five metrics to monitor during migration.

### Exercise 11 — Deletion and Access Revocation

A seller's account is suspended and their profile must disappear from the UI. The seller's name exists in product cards, Redis caches, search indexes, and analytics exports. Distinguish **immediate display blocking** from **policy-based data erasure**, and explain how to stop consumers replaying stale events from bringing the profile back.

### Exercise 12 — Data-Driven Decision Making

A team proposes copying full seller profiles into 500,000 product records to "eliminate joins". Build a table tracking **reads/sec, seller edit rate, fan-out per edit, extra bytes, current latency, allowed lag, and rebuild time**. State which conditions favor a read model versus batched lookups/references.

---

**Conclusion:** Low-duplication models prioritize **one clear owner, centralized updates, and minimal divergence across copies**. Access-path-optimized models prioritize **bringing the right data shape close to queries**, often adding derived views, indexes, and sync pipelines. Effective NoSQL architectures usually combine both: **canonical sources enforce business invariants, read views align with access patterns, and every duplicated datum carries an explicit update–freshness–deletion–reconciliation contract**. Judge designs by read performance, write cost, and operational reliability together—never merely by collection count or join count.
