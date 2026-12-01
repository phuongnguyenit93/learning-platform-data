# Experimenting with the Same Business Logic Using Embedded vs. Referenced Data

In a **document database**, a business relationship can be represented in two common ways: **embedding data** inside the parent document, or **separating it into independent documents linked by reference keys** (*referencing*). Both approaches can yield the same business outcome, yet their read paths, write counts, concurrent update behavior, and scaling costs differ substantially.

This lesson builds **the exact same order workflow** under both models and walks through running experiments in MongoDB. The goal is not to declare one model universally faster, but to learn how to **design a fair experiment**, inspect data and execution metrics, and pick the structure that fits your application's critical queries.

After this experiment, you will know how to:

- Represent orders and line items using an **embedded array** or a **detail collection referencing the order**.
- Generate two datasets **equivalent in contents and business rules** for comparison.
- Run operations to **view order details, filter orders by product, list orders by customer, and update quantities**.
- Analyze **query counts, indexes, data read volume, atomic update boundaries, and growth behavior**.
- Make design decisions grounded in data volume and real requirements.

> **Scope:** Hands-on syntax uses `mongosh` and MongoDB. Embedding/referencing principles transfer across many document databases, though query, index, transaction, and document-limit details must be checked against your specific product.

## 1. Fixed Problem: An Order with Multiple Line Items

An e-commerce system manages **orders** and **order lines**. Each order has an ID, customer, status, creation date, shipping address, and total amount. Each line item records a product SKU, quantity, and **unit price at order time**.

Business requirements remain identical across both storage layouts:

1. View an order along with all its line items.
2. List recent orders for a customer.
3. Find orders containing a given SKU.
4. Increment the quantity of a line item and increase the order total accordingly.
5. Never let the order total drift out of sync with its line items after a successful update.
6. Preserve historical prices even if the product's current catalog price changes.

Sample order:

~~~json
{
  "_id": "ORD-000001",
  "customerId": "C-001",
  "status": "CREATED",
  "createdAt": "2026-10-01T00:01:00Z",
  "shippingAddress": {
    "city": "Ha Noi",
    "country": "VN"
  },
  "totalAmount": 70000,
  "items": [
    {
      "lineId": "L1",
      "sku": "SKU-0004",
      "quantity": 2,
      "unitPrice": 10000
    },
    {
      "lineId": "L2",
      "sku": "SKU-0005",
      "quantity": 1,
      "unitPrice": 20000
    },
    {
      "lineId": "L3",
      "sku": "SKU-0006",
      "quantity": 1,
      "unitPrice": 30000
    }
  ]
}
~~~

Total amount:

\[
2 \times 10\,000 + 1 \times 20\,000 + 1 \times 30\,000 = 70\,000\ \text{VND}
\]

The unit price stored on each line item is a **historical snapshot**, not a live lookup against the product catalog. Keep this rule identical across both models so the comparison does not alter business semantics.

## 2. Model A: Data Embedded Inside the Order Document

In the embedded model, each order is **one document** in the `orders_embedded` collection. Line items sit in that document's `items` array.

~~~text
orders_embedded
┌───────────────────────────────────────────┐
│ Document ORD-000001                       │
│  customerId, status, createdAt            │
│  shippingAddress, totalAmount             │
│  items[]                                  │
│   ├─ {lineId: L1, sku: SKU-0004, ...}      │
│   ├─ {lineId: L2, sku: SKU-0005, ...}      │
│   └─ {lineId: L3, sku: SKU-0006, ...}      │
└───────────────────────────────────────────┘
┌───────────────────────────────────────────┐
│ Document ORD-000002                       │
│  ...                                      │
└───────────────────────────────────────────┘
~~~

**Key characteristics:**

- When loading an order by `_id`, the app receives **all line items in a single document read**.
- Line items share the same **document boundary**. In MongoDB, a single-document update is atomic even when modifying multiple fields or array elements within that document.
- The array can grow in size. If an order holds an unbounded number of lines, the document bloats, raising update costs and risking size limits.
- Queries asking "which orders contain SKU X?" can use a **multikey** index on `items.sku`.
- An embedded line item is a **subdocument/embedded document**; it does not automatically have an independent lifecycle, index, or storage key like a document in another collection.

This model tends to fit when line items **are routinely read with the order** and **the number of lines per order is bounded**.

## 3. Model B: Data Referenced Across Two Collections

In the referenced model, the order header lives in `orders_reference`. Each line item is **its own document** in `order_items_reference`, carrying an `orderId` field pointing to the order.

~~~text
orders_reference
┌───────────────────────────────────────────┐
│ Document ORD-000001                       │
│  customerId, status, createdAt            │
│  shippingAddress, totalAmount             │
└───────────────────────────────────────────┘
                    │
                    │ _id = orderId
                    ▼
order_items_reference
┌───────────────────────────────────────────┐
│ _id: ORD-000001:L1                        │
│ orderId: ORD-000001                       │
│ lineId: L1, sku: SKU-0004                 │
│ quantity: 2, unitPrice: 10000             │
├───────────────────────────────────────────┤
│ _id: ORD-000001:L2                        │
│ orderId: ORD-000001                       │
│ lineId: L2, sku: SKU-0005                 │
│ quantity: 1, unitPrice: 20000             │
├───────────────────────────────────────────┤
│ _id: ORD-000001:L3                        │
│ orderId: ORD-000001                       │
│ lineId: L3, sku: SKU-0006                 │
│ quantity: 1, unitPrice: 30000             │
└───────────────────────────────────────────┘
~~~

Sample order header document:

~~~json
{
  "_id": "ORD-000001",
  "customerId": "C-001",
  "status": "CREATED",
  "createdAt": "2026-10-01T00:01:00Z",
  "shippingAddress": {
    "city": "Ha Noi",
    "country": "VN"
  },
  "totalAmount": 70000
}
~~~

A separate line-item document:

~~~json
{
  "_id": "ORD-000001:L2",
  "orderId": "ORD-000001",
  "lineId": "L2",
  "sku": "SKU-0005",
  "quantity": 1,
  "unitPrice": 20000
}
~~~

**Key characteristics:**

- To view a complete order, the app must **read the order header document and its line-item documents**—via two queries or an aggregation using `$lookup`.
- Each line item has its own storage key; the system can locate, update, and manage individual lines independently.
- Line items do not inflate the order header document's size.
- Modifying a line item **and** `totalAmount` on the order header touches **two documents**. Guaranteeing atomicity across both requires a transaction within MongoDB's supported scope or another consistency strategy.
- When deleting an order, related line items must be handled explicitly; `orderId` is not an automatic cascading foreign key as in many relational schemas.

**Both models store the exact same business information.** Line items in Model B **still store historical `unitPrice`**; dropping that price and referencing a mutable product catalog would turn it into a different problem.

## 4. Designing a Fair Comparison Experiment

We generate the same **3,000 orders**, each with **3 line items**, and write them to both layouts.

| Parameter | Model A: Embedded | Model B: Referenced |
| --- | ---: | ---: |
| Number of orders | 3,000 | 3,000 |
| Lines per order | 3 | 3 |
| Total logical line items | 9,000 | 9,000 |
| Order header documents | 3,000 | 3,000 |
| Separate line-item documents | 0 | 9,000 |
| Total stored documents | 3,000 | 12,000 |
| Business fields | Identical | Identical |
| Totals, unit prices, SKUs | Same values | Same values |

The differing document count is a **consequence of the representation**, not differing business volume. Never claim "referencing processes four times as much data" just because there are 12,000 documents; BSON sizes, indexes, read counts, and query shapes are what must be measured.

To reduce confounding variables, both models use the same input data, the same MongoDB environment, appropriate indexes for matching query paths, and the same iteration counts. **Do not pre-fill fabricated millisecond numbers into a results table.** Hardware, OS/DB caches, MongoDB version, query optimizer, and indexes all influence measured timings.

### Preparing the Environment

You need MongoDB and `mongosh` with permissions to create collections and indexes in a test database. This lab uses a dedicated database named `nosql_embed_ref_lab`.

The setup script **drops the three test collections** in this database to seed a clean dataset from scratch. Run this only in a practice environment—never store real data in those three collections.

## 5. Seeding the Identical Dataset for Both Models

Open `mongosh` and run the entire block below. Values are generated **deterministically without randomness**, making every seed run reproducible.

~~~javascript
const lab = db.getSiblingDB("nosql_embed_ref_lab");

// Refresh only the three collections used for this experiment.
["orders_embedded", "orders_reference", "order_items_reference"]
  .forEach(name => lab.getCollection(name).drop());

const N = 3000;
const embeddedOrders = [];
const referenceOrders = [];
const referenceItems = [];

for (let i = 1; i <= N; i++) {
  const orderId = "ORD-" + String(i).padStart(6, "0");
  const customerId = "C-" + String(i % 200).padStart(3, "0");

  const items = [1, 2, 3].map(j => ({
    lineId: "L" + j,
    sku: "SKU-" + String((i * 3 + j) % 1000).padStart(4, "0"),
    quantity: j === 1 ? 2 : 1,
    unitPrice: j * 10000
  }));

  const totalAmount = items.reduce(
    (sum, item) => sum + item.quantity * item.unitPrice,
    0
  );

  const order = {
    _id: orderId,
    customerId,
    status: i % 4 === 0 ? "PAID" : "CREATED",
    createdAt: new Date(Date.UTC(2026, 9, 1) + i * 60 * 1000),
    shippingAddress: {
      city: i % 2 === 0 ? "Da Nang" : "Ha Noi",
      country: "VN"
    },
    totalAmount
  };

  // Model A: all line items live inside one order document.
  embeddedOrders.push({ ...order, items });

  // Model B: order header and line items are separate documents.
  referenceOrders.push({ ...order });

  for (const item of items) {
    referenceItems.push({
      _id: orderId + ":" + item.lineId,
      orderId,
      ...item
    });
  }
}

lab.orders_embedded.insertMany(embeddedOrders);
lab.orders_reference.insertMany(referenceOrders);
lab.order_items_reference.insertMany(referenceItems);

print("Embedded orders:", lab.orders_embedded.countDocuments({}));
print("Reference orders:", lab.orders_reference.countDocuments({}));
print("Reference items:", lab.order_items_reference.countDocuments({}));
~~~

Expected counts are **3,000**, **3,000**, and **9,000**, respectively. These counts follow from the seed script; if a command errors or stops partway, actual counts will differ and must be resolved before continuing.

For order `ORD-000001`, both models have three lines with an initial total of **70,000 VND**. Timestamps are stored as MongoDB `Date` values even though the introductory JSON example showed a string.

### Creating Matching Indexes for Query Paths

~~~javascript
// Both models list orders by customer and timestamp.
lab.orders_embedded.createIndex({
  customerId: 1,
  createdAt: -1
});
lab.orders_reference.createIndex({
  customerId: 1,
  createdAt: -1
});

// Embedded model: find orders by SKU inside the items array.
lab.orders_embedded.createIndex({
  "items.sku": 1
});

// Referenced model: fetch an order's lines and find by SKU.
lab.order_items_reference.createIndex({
  orderId: 1,
  lineId: 1
});
lab.order_items_reference.createIndex({
  sku: 1,
  orderId: 1
});
~~~

MongoDB maintains a default unique index on `_id` for each standard collection. The embedded model's `items.sku` index is a **multikey index** because `items` is an array. The referenced model needs an index on `orderId` to fetch all line items of an order. Index overhead is part of the storage and write comparison.

**Comparison note:** do not force both collections to have the exact same index count. Different data models require different access paths; fairness means equipping each model with sensible indexes for the same business requirements while accounting for those indexes' costs.

## 6. Experiment A: Fetching Order Details

### Approach A: Reading One Document with an Embedded Array

~~~javascript
const orderId = "ORD-000001";

const embeddedDetail = lab.orders_embedded.findOne({
  _id: orderId
});

printjson(embeddedDetail);
~~~

The returned document immediately contains `items`. The application typically needs a single document read and no client-side assembly.

### Approach B: Reading the Header, Then Fetching Referenced Lines

~~~javascript
const orderId = "ORD-000001";

const header = lab.orders_reference.findOne({
  _id: orderId
});

const lines = lab.order_items_reference
  .find({ orderId })
  .sort({ lineId: 1 })
  .toArray()
  .map(({ _id, orderId, ...item }) => item);

const referencedDetail = header === null
  ? null
  : { ...header, items: lines };

printjson(referencedDetail);
~~~

Counting application-issued queries, Model B executes **two collection reads**: one for the order header and one for line items. Each query leverages its own index. To reduce client–database round trips, you can use an aggregation with `$lookup`:

~~~javascript
lab.orders_reference.aggregate([
  { $match: { _id: "ORD-000001" } },
  {
    $lookup: {
      from: "order_items_reference",
      localField: "_id",
      foreignField: "orderId",
      as: "items"
    }
  }
]).toArray();
~~~

`$lookup` returns line-item documents including their internal `_id` and `orderId` fields. If the API expects Model A's exact shape, transform via `$project`/`$map` or in application code; do not assume `$lookup` element ordering without an explicit sort step.

### Verifying Identical Business Output

When reading via the two-query pattern above, verify equivalence after normalization:

~~~javascript
print(
  "Two detail documents are equivalent:",
  EJSON.stringify(embeddedDetail) ===
    EJSON.stringify(referencedDetail)
);
~~~

With the freshly seeded dataset and lines sorted by `lineId`, the expected output is `true`. If one model was mutated beforehand, results will differ.

### Interpretation

- **Embedded:** advantageous when screens routinely need **complete order details**, especially with small, stable line counts.
- **Referenced:** incurs extra read/assembly work, yet allows loading **the order header first** and fetching line items on demand; better suited when line counts are huge or lines update independently.

Conclusions about **latency** must rest on empirical measurements. "One query" is not automatically faster than "two queries" if document sizes, indexes, caching, or returned payload sizes differ sharply.

## 7. Experiment B: Listing a Customer's Orders

Suppose the "My Orders" screen needs only order ID, timestamp, status, and total amount, **without line items**.

### Approach A: Using Projection to Omit the `items` Array

~~~javascript
lab.orders_embedded.find(
  { customerId: "C-001" },
  {
    _id: 1,
    customerId: 1,
    status: 1,
    createdAt: 1,
    totalAmount: 1
  }
).sort({ createdAt: -1 }).limit(10).toArray();
~~~

### Approach B: Reading Directly from the Order Headers Collection

~~~javascript
lab.orders_reference.find(
  { customerId: "C-001" },
  {
    _id: 1,
    customerId: 1,
    status: 1,
    createdAt: 1,
    totalAmount: 1
  }
).sort({ createdAt: -1 }).limit(10).toArray();
~~~

**The business output is identical.** The difference lies in storage layout: Model A stores `items` inside the order document, while Model B keeps header documents compact. Projection trims bytes returned to the client in Model A, yet does not automatically prevent the storage engine from reading BSON payloads containing `items`. Inspect the execution plan to see whether the query is fully covered by an index.

Thus, if many screens list only **order metadata**, the separated model may be worth considering. Conversely, if almost every order view loads line items anyway, that header compactness may not outweigh assembly costs.

## 8. Experiment C: Finding Orders Containing a Specific SKU

Requirement: find orders containing `SKU-0007`, returning order ID and status.

### Approach A: Querying via the Embedded Array Path

~~~javascript
const embeddedMatches = lab.orders_embedded.find(
  { "items.sku": "SKU-0007" },
  { _id: 1, status: 1 }
).toArray();

printjson(embeddedMatches);
~~~

The `items.sku` index accelerates filtering. Because the field is inside an array, the engine maps matching SKU values back to their containing order documents.

### Approach B: Querying Line Items First, Then Fetching Orders

~~~javascript
const matchedOrderIds = lab.order_items_reference.distinct(
  "orderId",
  { sku: "SKU-0007" }
);

const referencedMatches = lab.orders_reference.find(
  { _id: { $in: matchedOrderIds } },
  { _id: 1, status: 1 }
).toArray();

printjson(referencedMatches);
~~~

The `{ sku: 1, orderId: 1 }` index serves the line-item lookup. However, retrieving `status` requires a second query against `orders_reference` or a `$lookup` pipeline.

If you need only **order IDs**, Model B can stop at `distinct("orderId")`; if you need **order metadata**, factor in the join cost. Base comparisons on the exact required business output.

### Verifying Matching Order ID Sets

~~~javascript
const idsEmbedded = lab.orders_embedded
  .distinct("_id", { "items.sku": "SKU-0007" })
  .sort();

const idsReferenced = lab.order_items_reference
  .distinct("orderId", { sku: "SKU-0007" })
  .sort();

print(
  "Order ID sets match:",
  EJSON.stringify(idsEmbedded) === EJSON.stringify(idsReferenced)
);
~~~

This verifies that both layouts return **the exact same set of orders** before comparing performance. This match holds only while both datasets remain in sync since seeding.

## 9. Experiment D: Updating Line Quantity and Order Total

This test clearly exposes **atomic update boundaries**. Requirement: increment quantity of line `L2` on order `ORD-000001` from **1 to 2**. That line's unit price is **20,000 VND**, so `totalAmount` must rise from **70,000 to 90,000 VND**.

Both values must change together per business contract.

### Approach A: Updating One Embedded Document

~~~javascript
const embeddedUpdate = lab.orders_embedded.updateOne(
  {
    _id: "ORD-000001",
    items: {
      $elemMatch: {
        lineId: "L2",
        quantity: 1
      }
    }
  },
  {
    $inc: {
      "items.$[line].quantity": 1,
      totalAmount: 20000
    }
  },
  {
    arrayFilters: [
      { "line.lineId": "L2", "line.quantity": 1 }
    ]
  }
);

printjson(embeddedUpdate);
~~~

MongoDB applies both `$inc` updates within **a single operation on the order document**. The `quantity: 1` precondition guards against applying the exact same increment twice; the application must inspect `matchedCount`/`modifiedCount` and define clear retry handling.

In real systems, the increment amount must come from historical unit price and tax/discount rules. If quantities can be updated concurrently across threads, add version preconditions or idempotency keys to prevent duplicate increments.

### Approach B: Updating Two Referenced Documents

If you update the line item and then update the order total separately:

~~~javascript
lab.order_items_reference.updateOne(
  { _id: "ORD-000001:L2", quantity: 1 },
  { $inc: { quantity: 1 } }
);

lab.orders_reference.updateOne(
  { _id: "ORD-000001" },
  { $inc: { totalAmount: 20000 } }
);
~~~

**the two commands do not automatically form an atomic transaction**. If the first succeeds and the second fails, line items and order total drift out of sync. Furthermore, if the first command matches nothing because it already ran, the second command in this naive snippet still increments `totalAmount`. That is the **unsafe gap to observe**, not a pattern to use with money.

When MongoDB runs under a topology supporting transactions (such as a replica set), one option is conditional updates inside a transaction:

~~~javascript
const session = lab.getMongo().startSession();

try {
  session.startTransaction();

  const txDb = session.getDatabase("nosql_embed_ref_lab");

  const lineResult = txDb.order_items_reference.updateOne(
    { _id: "ORD-000001:L2", quantity: 1 },
    { $inc: { quantity: 1 } }
  );

  if (lineResult.matchedCount !== 1) {
    throw new Error("Line item changed or does not exist");
  }

  const orderResult = txDb.orders_reference.updateOne(
    { _id: "ORD-000001", totalAmount: 70000 },
    { $inc: { totalAmount: 20000 } }
  );

  if (orderResult.matchedCount !== 1) {
    throw new Error("Total amount changed or order does not exist");
  }

  session.commitTransaction();
} catch (error) {
  session.abortTransaction();
  throw error;
} finally {
  session.endSession();
}
~~~

This illustrates **transaction boundaries**, omitting full retry logic for transient transaction errors or uncertain commit outcomes. Production applications must follow driver transaction/retry APIs and request-ID idempotency. **Multi-document transactions generally carry higher coordination cost than single-document updates**, though actual magnitude must be measured.

**How to run the test:** after seeding, run A's update once and B's update once. Re-read both models and verify `L2` has `quantity = 2` and `totalAmount = 90000`. Before repeating from initial values, re-run the seed script to reset both models to identical states.

### What If a New Line Item Must Be Added?

In the embedded model, adding a new line typically uses an array `$push` update; updating `totalAmount` can happen in the same document write. In the referenced model, inserting a new line document and updating the order header are two separate writes—requiring a transaction or controlled synchronization if business rules demand immediate total consistency.

When line counts can grow without bound, referencing prevents the header document from growing indefinitely, at the cost of extra coordination.

## 10. Experiment E: Reading Metadata Only vs. Reading All Line Items

Not every query needs full documents. Compare two workloads with different frequencies:

| Query | Required Output | What to Observe |
| --- | --- | --- |
| **E1: Order listing** | `_id`, `status`, `createdAt`, `totalAmount` | Returns few fields; does the embedded model still pull larger records? |
| **E2: Order detail** | Metadata **plus all `items`** | Referenced model requires assembly; does the embedded model benefit from locality? |

For E1, use the projections from Section 7. For E2, use the two patterns from Section 6. Run each workload repeatedly across varied order IDs or a preselected ID set rather than testing only one tiny order.

An embedded design can shine on E2 while being suboptimal for E1 when orders contain hundreds of lines. A referenced design can shine on E1 while paying extra round trips or `$lookup` costs on E2.

This is why modeling decisions must reflect **workload query ratios**: 95% metadata listings and 5% detail views point to a different choice than 95% full-detail reads.

## 11. Collecting Execution Metrics

### 11.1. Inspecting Execution Plans Instead of Looking Only at Milliseconds

In MongoDB, run `explain("executionStats")` on each read query:

~~~javascript
// Fetch one order by key.
printjson(
  lab.orders_embedded
    .find({ _id: "ORD-000001" })
    .explain("executionStats")
);

printjson(
  lab.orders_reference
    .find({ _id: "ORD-000001" })
    .explain("executionStats")
);

// Find orders by SKU.
printjson(
  lab.orders_embedded
    .find({ "items.sku": "SKU-0007" })
    .explain("executionStats")
);

printjson(
  lab.order_items_reference
    .find({ sku: "SKU-0007" })
    .explain("executionStats")
);
~~~

Examine metrics such as:

- **`totalKeysExamined`:** index entries inspected for that query phase.
- **`totalDocsExamined`:** documents examined.
- **`nReturned`:** documents returned.
- **`executionTimeMillis`:** engine-reported execution time inside explain, not necessarily matching end-to-end app latency.
- **`winningPlan`:** access stages such as index scan, document fetch, or collection scan; exact formatting varies by MongoDB version.

For the referenced model, account for **every step needed to produce the equivalent business output**. Comparing `orders_embedded.find` solely against `order_items_reference.find` while ignoring the order header lookup yields misleading conclusions.

### 11.2. Timing End-to-End Operations in `mongosh`

Define two detail-loading functions to benchmark identical outputs:

~~~javascript
function loadEmbedded(orderId) {
  return lab.orders_embedded.findOne({ _id: orderId });
}

function loadReferenced(orderId) {
  const header = lab.orders_reference.findOne({ _id: orderId });
  if (header === null) return null;

  const items = lab.order_items_reference
    .find({ orderId })
    .sort({ lineId: 1 })
    .toArray()
    .map(({ _id, orderId, ...item }) => item);

  return { ...header, items };
}

function measure(label, operation, iterations = 300) {
  // Warm-up iterations to reduce startup bias.
  for (let i = 0; i < 20; i++) operation(i);

  const start = Date.now();

  for (let i = 0; i < iterations; i++) {
    operation(i);
  }

  const elapsedMs = Date.now() - start;

  print(label + ": total=" + elapsedMs + " ms"
    + ", average=" + (elapsedMs / iterations).toFixed(3) + " ms");
}

// Vary IDs across iterations to avoid single-document caching bias.
measure("Embedded detail", i =>
  loadEmbedded("ORD-" + String((i % 3000) + 1).padStart(6, "0"))
);

measure("Referenced detail", i =>
  loadReferenced("ORD-" + String((i % 3000) + 1).padStart(6, "0"))
);
~~~

Timing with `Date.now()` is simple for learning the process, though shell resolution and overhead limit precision. For production sizing, benchmark through **the real application** with connection pools, concurrency, p50/p95/p99 percentiles, multiple trials, representative data, and planned cache states.

Running 300 sequential requests in `mongosh` does not simulate hundreds of concurrent users. It helps **observe relative differences between access paths**, not predict production capacity.

### 11.3. Comparing Storage and Index Footprints

The embedded collection holds fewer, larger documents. The referenced collections hold more, smaller documents plus extra reference keys/fields per line item.

~~~javascript
for (const name of [
  "orders_embedded",
  "orders_reference",
  "order_items_reference"
]) {
  const stats = lab.getCollection(name).stats();

  printjson({
    collection: name,
    count: stats.count,
    logicalSizeBytes: stats.size,
    storageSizeBytes: stats.storageSize,
    indexSizeBytes: stats.totalIndexSize
  });
}
~~~

When summing total footprint for Model B, add **`orders_reference` + `order_items_reference`**, including indexes on both. `stats.size` reports logical data size per MongoDB accounting; `storageSize` reflects storage-engine allocation affected by compression, block allocation, and deletes/rewrites. Do not extrapolate these numbers directly across different environments.

## 12. Recording Experiment Results

Do not chase a single metric just to declare "A beats B." Record results per **business operation with equivalent output**.

| Experiment | Embedded (A) | Referenced (B) | Key Takeaway |
| --- | --- | --- | --- |
| View single order detail | Record read count, ms, docs/keys examined | Record combined header + lines | Latency and assembly cost |
| List customer orders | Record ms, documents returned | Record ms, documents returned | When line items are unneeded |
| Find orders by SKU | Record index and total reads | Record line lookup + header fetch | Array index vs. child collection index |
| Increment quantity & totalAmount | Single document update | Transaction or coordinated flow | Atomic boundary and retries |
| Storage footprint | `orders_embedded` | Sum of both collections | Embedding vs. repeated key metadata |
| Scaling as lines per order grow | Observe document size growth | Observe document count growth | Growth limits and split boundaries |

In update experiments, **business correctness** matters just as much as latency. A fast operation that can leave `totalAmount` inconsistent is unacceptable.

### Controlling Confounding Factors

- Measure only after all indexes finish building so index-build overhead is excluded from query timings.
- Keep data sizes, data types, and read/write rates identical across both models.
- Alternate A/B run order across trials to neutralize cache warming, host load, and startup bias.
- Run multiple trials and inspect distributions/percentiles rather than cherry-picking the fastest run.
- Count every database round trip, client assembly step, and network hop per logical request.
- Before update trials, re-seed initial state or target distinct orders with identical preconditions.
- Check error logs and validate data correctness before comparing numbers; never count failed requests as valid throughput.

On a tiny dataset with 3 lines per order, differences may look minor. To evaluate scalability, run follow-up tests with **many lines per order** and **varied metadata vs. detail query ratios**. Treat those as separate experiments without changing inputs mid-comparison between A and B.

## 13. Analyzing Trade-offs: Root Causes vs. Symptoms

### 13.1. Document Boundaries Dictate Atomic Operations

With embedding, `items[]` and `totalAmount` share one document, allowing MongoDB to update both atomically in a single command. With referencing, line items and order total sit in separate documents, requiring transactions or another coordination mechanism to maintain invariants.

Remember that **atomicity does not automatically enforce every business invariant**. Updating quantity without updating `totalAmount` in the same document still produces wrong data. Application logic must update all coupled fields and apply proper concurrency checks.

### 13.2. Full Reads vs. Selective Reads

Embedding excels when the entire order is needed. Referencing excels when only the header or a subset of lines is needed. Still, referencing adds assembly complexity and network round trips.

When documents carry large, rarely used fields, projection caps returned payloads without guaranteeing the engine skips reading the full stored document. Measure along the **actual access path**.

### 13.3. Growing One Document vs. Growing Document Count

An embedded array grows with line count. MongoDB imposes a BSON document size limit (typically **16 MiB**), so unboundedly growing datasets must not be embedded in one document. Referencing avoids that header-document cap while increasing document and index counts; reading many lines still reads substantial data.

The hard cap is not a comfortable design target. A document well below 16 MiB still causes friction if continuously rewritten, transferred over the wire, or loaded for tasks needing only a few fields.

### 13.4. References Are Not Relational Foreign Keys

`orderId` in `order_items_reference` is purely a logical reference. MongoDB does not automatically delete child lines when an order header is removed. Applications must define deletion behavior:

- Forbid deleting an order while line items exist?
- Delete related lines inside a transaction?
- Soft-delete the order and clean up lines via a background job?
- Retain historical records under archival policies?

Which option fits depends on business rules, consistency needs, and retention policies. Leaving it undefined creates **orphan line items**.

### 13.5. Never Mix Historical Snapshots with Live Catalog Data

In both models, a line item's `unitPrice` is **the locked price at checkout**. Live catalog data can remain in a separate `products` collection managing current titles, descriptions, images, and prices. Each order line can store `sku` referencing the catalog while retaining `unitPrice` and product title at purchase time.

If Model B kept only `productId` and looked up **current price** from `products`, historical order screens would show wrong totals. That bug would stem not from embedding vs. referencing, but from **changing business semantics between the two models**.

## 14. What If Line Counts per Order Grow Sharply?

Our initial seed had 3 lines per order. Imagine switching to wholesale orders with 500–2,000 lines, or an unboundedly growing **activity event stream**.

| Question | Embedded | Referenced |
| --- | --- | --- |
| Order header document size | Grows with line count | Nearly constant if holding metadata only |
| Loading all details | Single document, large payload | Multiple documents; can paginate |
| Updating a single line | Modifies array element in a large document | Modifies a standalone line document |
| Fetching first 20 lines | Can slice/project, though check engine read cost | Indexed range query by `orderId` and sort key |
| Maintaining order total | Atomic in one order update if co-located | Requires coordination when total lives on header |
| Unbounded line growth | Risks document limits, slow writes, heavy reads | Many separate documents; still manage pagination/indexes |
| Deleting order and lines | Delete one order document | Must handle referenced line documents |

For unboundedly growing arrays, splitting lines into a separate collection is usually far safer. Conversely, with 1–10 lines per order and most requests loading full details, embedding is simpler and often faster.

A **hybrid design** is also common: the order document keeps snapshot metadata, shipping address, and a bounded summary/preview of lines, while massive detail or history lives in a separate collection. Hybrid models require explicit synchronization contracts wherever data appears in two places.

## 15. Design Conclusions from a Single Workflow

| Decision Criterion | Favors Embedding | Favors Referencing |
| --- | --- | --- |
| Components are routinely read with the parent | Yes | Not always |
| Child count is small and predictably bounded | Yes | Not required |
| Need atomic updates across parent and children in one doc | Strong advantage | Requires transactions/coordination across docs |
| Child components have independent lifecycles | Poorer fit | Better fit |
| Need independent querying/pagination of children | Awkward | Better fit |
| Child list can grow unboundedly | High risk | Usually safer |
| Want to avoid extra round trips/joins on detail views | Advantage | Requires extra assembly step |
| Need separate access control, update cadence, or retention per child | Needs extra workarounds | Cleaner boundaries |

For **typical retail orders with bounded line counts**, a common choice is **embedding finalized line items inside the order document**, since detail views always need the lines and historical prices belong with the order. For **large, continuously growing, or independently queried/managed items**, **referenced documents** deserve serious consideration. Treat these as hypotheses to verify under real workloads rather than rigid dogma.

## 16. Practice Exercises and Reasoning Questions

### Exercise 1: Same Output, Different Read Counts

An application opens the order detail screen 500 times per minute. Each order has 4 lines and must display all lines immediately. Trace the read path for A and B, and predict which model reduces round trips.

**Hint:** the embedded model typically reads one document for both header and lines; the referenced model reads the header and lines separately or uses `$lookup`. Measure real latency to confirm.

### Exercise 2: Conditional Updates

Whenever `quantity` changes, the app must keep `totalAmount` accurate. If incrementing line `L2` by one unit times out and the request is retried, what can happen?

**Hint:** repeated `$inc` calls can increment twice without a precondition or idempotency key. With embedding, guard on quantity/version inside one document; with referencing, also ensure atomicity between the line item and order header.

### Exercise 3: Querying by SKU

Why does the embedded model need an index on `items.sku`, while the referenced model can use `{ sku: 1, orderId: 1 }`? If the API also needs `status`, what extra work must Model B do?

**Hint:** the two indexes match different storage layouts. Model B must still look up the order header by `orderId` or join to obtain `status`.

### Exercise 4: Unboundedly Growing Data

An account can generate one million activity events. A team proposes embedding all events into `users.events[]` so everything lives in one document. What concerns arise?

**Hint:** document size, BSON limits, write contention, loading paginated event slices, pagination, indexing, and retention lifecycles. A separate events collection keyed by `userId` and timestamp is usually better.

### Exercise 5: Product Price Changes

Today the catalog price of `SKU-0005` increases from 20,000 to 25,000 VND. Should `unitPrice` on already-paid orders be updated?

**Hint:** usually no, because `unitPrice` is a locked historical snapshot. Update the live price in the `products` collection while leaving historical line-item prices untouched—whether embedded or referenced.

### Exercise 6: Recording Your Own Experiment Results

After running Sections 6–11 locally, write a short report covering: **whether business outputs matched**, **read/write counts**, **docs/keys examined**, **measured latency**, **data + index size**, and **how atomicity was enforced**. Give recommendations for a 90% detail-read workload vs. a 90% header-listing workload.

**Hint:** those two workloads can point to opposite designs. Always state dataset scope and measurement methodology; never treat results from 3,000 orders × 3 lines as a universal law for every system.

## 17. Summary Along a Single Decision Axis

**Embedding** places tightly coupled data within **the same document boundary**, making full-object reads and atomic updates straightforward. **Referencing** separates data into **independently identified documents**, enabling independent lifecycle management and bounded growth at the cost of extra lookups/joins and sometimes multi-document transactions.

An experiment is meaningful when you **hold the business logic and data content constant**, vary only the representation, and observe **query paths, indexes, write patterns, and post-update correctness**. That is how you turn "embed or reference?" into a testable engineering decision.
