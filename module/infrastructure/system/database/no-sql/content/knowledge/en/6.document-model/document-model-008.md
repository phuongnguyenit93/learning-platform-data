# Projection, Sorting, Pagination, and Document Aggregation

In a **document-model** NoSQL database, data is typically stored as nested structured objects: a product contains category, brand, variants, and images; an order contains line items along with a shipping address. When reading documents, an application cares not only about **which documents are selected**, but also **which fields are returned, in what order, how pages are fetched, and how data is aggregated**.

Four techniques usually work together:

- **Projection** shapes the returned data so clients receive only the fields they need.
- **Sorting** orders documents by a specified key and must handle tied values deterministically.
- **Pagination** divides result sets into manageable chunks with stable navigation.
- **Aggregation** transforms document sets into summaries, groupings, computations, and new output structures.

This lesson uses **MongoDB** for concrete queries; the principles covering API design, payload sizing, pagination, and query cost also transfer well to other document stores. Exact syntax and capabilities must be verified against the product, version, indexes, and consistency model in use.

## 1. From Raw Documents to Screen-Ready Data

Suppose an e-commerce application has a **products** collection:

~~~javascript
{
  _id: ObjectId("67340d86e3bcdf25a8901001"),
  sku: "LAPTOP-014",
  name: "Laptop Atlas 14",
  categoryId: "laptop",
  status: "ACTIVE",
  price: NumberDecimal("18500000.00"),
  currency: "VND",
  createdAt: ISODate("2026-11-01T03:20:00Z"),
  updatedAt: ISODate("2026-11-12T10:20:00Z"),
  brand: {
    id: "atlas",
    name: "Atlas"
  },
  tags: ["office", "portable"],
  images: [
    { url: "/images/atlas-front.webp", alt: "Front view" },
    { url: "/images/atlas-side.webp", alt: "Side view" }
  ],
  variants: [
    { code: "GRAY-16", color: "gray", memoryGb: 16, stock: 8 },
    { code: "SILVER-32", color: "silver", memoryGb: 32, stock: 0 }
  ],
  supplierCost: NumberDecimal("16000000.00"),
  internalNotes: "Supplier cost for admin use only"
}
~~~

A product card in a listing needs only **id, name, price, primary image, brand**. The detail page additionally needs variants, tags, and images. Meanwhile, revenue reports must read from orders/payments—you cannot infer actual revenue from list prices in `products`.

If the API always returns the entire document, listing views receive unused data, risk leaking internal fields, and waste bandwidth. If the API fetches thousands of documents and filters/groups/sorts client-side, the system loses accurate pagination and database index utilization.

~~~mermaid
flowchart LR
    A[Collection documents] --> B[Filter]
    B --> C[Project fields]
    C --> D[Sort in deterministic order]
    D --> E[Paginate]
    E --> F[API response]
    B --> G[Aggregation pipeline]
    G --> H[Group and compute]
    H --> I[Dashboard / report]
~~~

This is a conceptual model, not a claim that the database always executes steps in the exact order drawn. The query optimizer may reorder or push down transformations as long as semantics are preserved.

## 2. What Is Projection?

**Projection** selects and/or transforms which fields appear in the output. Distinguish two forms:

1. **Field selection:** including or excluding specific fields, commonly used in document read queries.
2. **Computed projection:** creating derived fields, renaming, computing values, extracting array elements, or reshaping structures, commonly used in aggregation pipelines.

### 2.1. Returning Only Fields Needed for Display

In MongoDB:

~~~javascript
db.products.find(
  { categoryId: "laptop", status: "ACTIVE" },
  {
    name: 1,
    price: 1,
    currency: 1,
    "brand.name": 1,
    createdAt: 1
  }
);
~~~

Setting a field to **1** includes it in the result. MongoDB still includes **_id** by default unless explicitly excluded:

~~~javascript
db.products.find(
  { categoryId: "laptop", status: "ACTIVE" },
  {
    _id: 0,
    name: 1,
    price: 1,
    currency: 1
  }
);
~~~

You can also project by **excluding** fields:

~~~javascript
db.products.find(
  { _id: ObjectId("67340d86e3bcdf25a8901001") },
  {
    supplierCost: 0,
    internalNotes: 0
  }
);
~~~

In standard query projections, you cannot arbitrarily mix inclusion (**1**) and exclusion (**0**); **_id** is the common exception. When complex reshaping is required, use aggregation or construct explicit DTOs.

**Projection does not replace access control.** If a role is not permitted to read internal data, enforce permissions at the appropriate API/database layer. Forgetting to add a new sensitive field to an exclusion list can accidentally leak it. For public APIs, an **allowlist of fields permitted for return** is usually safer to maintain than fetching everything and excluding a few sensitive fields.

### 2.2. Nested Fields

The document stores **brand.name** inside the **brand** object. MongoDB supports querying, projecting, and sorting along dotted paths with specific semantics:

~~~javascript
db.products.find(
  { "brand.id": "atlas" },
  {
    _id: 0,
    name: 1,
    "brand.name": 1
  }
);
~~~

This is **field path selection**, not a join to a `brands` collection. If you need to pull data from another collection, consider **$lookup**, while measuring real join cost.

### 2.3. Computed Projection in Aggregation Pipelines

A pipeline uses **$project** to shape outputs tailored to the API:

~~~javascript
db.products.aggregate([
  {
    $match: {
      categoryId: "laptop",
      status: "ACTIVE"
    }
  },
  {
    $project: {
      _id: 0,
      productId: { $toString: "$_id" },
      name: 1,
      price: 1,
      currency: 1,
      brandName: "$brand.name",
      thumbnailUrl: {
        $arrayElemAt: ["$images.url", 0]
      }
    }
  },
  { $limit: 20 }
]);
~~~

Here **productId** is converted to a string, **brandName** is extracted from a nested field, and **thumbnailUrl** takes the first image URL. For missing fields or empty arrays, the API must standardize whether to return **null**, omit the field, or use a fallback—never assume a thumbnail always exists.

### 2.4. Projecting Nested Arrays

A document may store multiple variants, while the screen wants only in-stock variants:

~~~javascript
db.products.aggregate([
  { $match: { sku: "LAPTOP-014" } },
  {
    $project: {
      _id: 0,
      sku: 1,
      name: 1,
      availableVariants: {
        $filter: {
          input: "$variants",
          as: "variant",
          cond: { $gt: ["$$variant.stock", 0] }
        }
      }
    }
  }
]);
~~~

**$filter** retains array elements satisfying the condition. When the field may be missing or non-array, define data policies and add appropriate checks/normalization before applying array operators.

**$map** can reshape each array element:

~~~javascript
{
  $project: {
    sku: 1,
    variantOptions: {
      $map: {
        input: "$variants",
        as: "v",
        in: {
          code: "$$v.code",
          label: {
            $concat: ["$$v.color", " / ", { $toString: "$$v.memoryGb" }, " GB"]
          }
        }
      }
    }
  }
}
~~~

The snippet above is a pipeline **stage** meant to run inside an aggregation pipeline, not a standalone query.

## 3. What Projection Optimizes—and What It Does Not

Typical benefits:

- Shrinks returned JSON/BSON payload when only a small part of the document is needed.
- Reduces network bytes and serialization/deserialization load across driver, API, and client.
- Reduces data accidentally held in application memory or logs.
- Makes API responses cleaner and easier to version.
- Under suitable conditions, enables a **covered query** served straight from an index without reading full documents.

However, **projecting fewer fields does not always mean reading less data from disk**. If the database still must fetch the whole document to read fields missing from the index, storage access costs remain substantial.

For example, if an index contains every field needed to **filter, sort, and return**, the query may be satisfied primarily from the index depending on the execution plan:

~~~javascript
db.products.createIndex({
  categoryId: 1,
  status: 1,
  createdAt: -1,
  _id: -1,
  name: 1,
  price: 1
});

db.products.find(
  { categoryId: "laptop", status: "ACTIVE" },
  { _id: 0, name: 1, price: 1, createdAt: 1 }
).sort({ createdAt: -1, _id: -1 }).limit(20);
~~~

A query is **not guaranteed** to be covered merely because an index was declared: execution plans also depend on query shape, multikey status, collations, projected fields, and engine version. Inspect **explain** and actual document reads.

Do not stuff every field into a compound index just to avoid document fetches. Larger indexes consume more RAM/disk, slow down writes, and increase build overhead. Measure whether covering projections actually pay off for your workload.

## 4. Sorting: Ordering Must Be Deterministic

Sorting typically uses one or more fields:

~~~javascript
db.products.find(
  { categoryId: "laptop", status: "ACTIVE" },
  { name: 1, price: 1, createdAt: 1 }
).sort({ price: 1, _id: 1 });
~~~

In MongoDB, **1** is ascending and **-1** is descending. The query above sorts from lowest to highest price, breaking ties by **_id**.

### 4.1. Why Do We Need a Tie-Breaker?

Suppose three products share the exact same **createdAt**:

~~~text
createdAt            _id
2026-11-10T10:00Z    A
2026-11-10T10:00Z    B
2026-11-10T10:00Z    C
~~~

If you only call:

~~~javascript
.sort({ createdAt: -1 })
~~~

the relative order of A/B/C **has no stability guarantee** to anchor pagination. Results can shift due to query plans, shards, new inserts, updates, or other factors.

Add a unique identifier key:

~~~javascript
.sort({ createdAt: -1, _id: -1 })
~~~

Now every document in the matching set has a **total order** on the tuple *(createdAt, _id)*. A stable sort does not freeze the underlying dataset over time, but it eliminates ambiguity when primary sort keys tie.

### 4.2. Data Types and Missing Values

A field may be missing or carry mixed types across documents. MongoDB defines a BSON type comparison order, so mixing **string, number, date, and null** in the same field can yield unexpected user-facing ordering.

For example, prices stored in two types:

~~~javascript
{ sku: "A", price: "90000" }     // string
{ sku: "B", price: 100000 }      // number
~~~

Do not rely on numeric price sorting if the schema allows mixed price types. Standardize numeric type, currency unit, monetary representation, and null/missing handling upfront.

For money, many systems use **Decimal128** or integers in minor units. When sorting, clarify whether **VND** and **USD** amounts can be compared directly or must be normalized to a common currency.

### 4.3. String Sorting and Collation

Accented characters, case sensitivity, and locale rules affect string ordering. MongoDB supports **collation** for string-comparison operations.

~~~javascript
db.products.find(
  { status: "ACTIVE" },
  { name: 1 }
).collation({ locale: "vi", strength: 2 })
 .sort({ name: 1, _id: 1 });
~~~

Query collation must match the index's collation to leverage the index for string sorting. **Code-point order** and **locale-aware alphabetical order** are different requirements; Vietnamese product names should be tested against real datasets and your exact MongoDB configuration.

### 4.4. Sorting on Array Fields

When sorting on an array field or a path resolving to multiple elements, the database applies array-specific sort semantics; the result may not match "first variant" or "whichever element matched the filter." If business rules require sorting by lowest variant price, **store/materialize the minimum price**, or compute **minVariantPrice** explicitly in aggregation before sorting.

Frequently sorted fields should be defined explicitly in both schema and API contracts.

## 5. Indexes Supporting Filtering and Sorting

In the document model, indexes typically determine whether a paginated query must scan and sort large numbers of documents or can read an index range already in order.

API example:

~~~text
GET /products?categoryId=laptop&status=ACTIVE&sort=newest
~~~

Query:

~~~javascript
db.products.find({
  categoryId: "laptop",
  status: "ACTIVE"
}).sort({
  createdAt: -1,
  _id: -1
}).limit(20);
~~~

A matching compound index:

~~~javascript
db.products.createIndex({
  categoryId: 1,
  status: 1,
  createdAt: -1,
  _id: -1
});
~~~

When **categoryId** and **status** are filtered by equality, the trailing keys of the index can satisfy the **createdAt DESC, _id DESC** sort order.

A common rule of thumb for compound indexes is **Equality → Sort → Range (ESR)**, though this is a *heuristic*; selectivity and specific range predicates can lead the optimizer to different plans. Actual indexes should be driven by primary query shapes, call frequency, data volume, and `explain` metrics.

### 5.1. Supporting Multiple Sort Modes

An API might support:

- **newest:** createdAt DESC, _id DESC.
- **price_asc:** price ASC, _id ASC.
- **price_desc:** price DESC, _id DESC.
- **name:** name using desired collation.

These sort options may require separate indexes. You cannot simply pile every field into one giant index and assume every sort runs efficiently.

Design workflow:

1. List the filter/sort combinations actually supported and their relative traffic.
2. Create indexes for critical query paths.
3. Restrict arbitrary filter/sort combinations if there is no real business need.
4. Measure **keysExamined, docsExamined, nReturned**, and check for memory-intensive sort stages.
5. Factor in index costs on write throughput, RAM, and disk space.

### 5.2. Verifying with Explain

~~~javascript
db.products.find({
  categoryId: "laptop",
  status: "ACTIVE"
}).sort({
  createdAt: -1,
  _id: -1
}).limit(20)
  .explain("executionStats");
~~~

Useful metrics:

| Field | Practical Meaning |
| --- | --- |
| **winningPlan** | How the engine executes the query and whether it uses an appropriate index. |
| **totalKeysExamined** | Number of index entries scanned during the query. |
| **totalDocsExamined** | Number of documents inspected/fetched for processing. |
| **nReturned** | Number of documents actually returned to the client. |
| **executionTimeMillis** | Reported execution time under measurement conditions; does not replace end-to-end latency. |
| **SORT / IXSCAN / COLLSCAN** or equivalent stages | Indicators to investigate in-memory sorts, index scans, or collection scans, depending on engine/version. |

A query returning 20 documents after scanning millions is not efficient just because the response has 20 items. Nor is a query automatically "good" just because it shows `IXSCAN`; an index scan can still traverse huge ranges alongside document fetches, sorting, and network costs.

## 6. Pagination: Splitting Results Without Losing Order Semantics

When users browse thousands of products, the server should not return everything in one response. Pagination balances **resources**, **user experience**, and **result stability**.

Two common approaches:

1. **Offset pagination**: skip N documents, then take one page.
2. **Keyset/cursor pagination**: use the sort key of the previous page's last item to fetch the next slice.

Each strategy brings distinct trade-offs.

## 7. Offset Pagination with `skip`/`limit`

Example with 20 products per page:

~~~javascript
const page = 4;
const pageSize = 20;

db.products.find({
  categoryId: "laptop",
  status: "ACTIVE"
}).sort({
  createdAt: -1,
  _id: -1
}).skip((page - 1) * pageSize)
  .limit(pageSize);
~~~

Page 4 skips the first 60 documents of the sorted set and takes 20 documents.

### 7.1. Advantages

- Intuitive for **page 1, 2, 3…** UI controls.
- Direct random access to page N when required.
- Simple to implement for small lists or mostly static datasets.

### 7.2. Drawbacks on Large Datasets

At **page = 50,000, pageSize = 20**, the offset is nearly one million documents. The engine generally must walk through the skipped matches before discarding them; **`skip` does not jump to the last page in constant time**.

Beyond cost, when data mutates between requests:

~~~text
Page 1 (sorted newest):
[A, B, C]    -> client receives

New document X inserted at the top:
[X, A, B, C, D, ...]

Page 2 with skip(3), limit(3):
[C, D, E]    -> C is duplicated from page 1
~~~

Even with a tie-breaker, **offsets shift** whenever documents are inserted or deleted ahead of the current page. Under other update timings, items can be skipped entirely.

### 7.3. Total Page Counts Can Be Expensive

Offset APIs often want **totalCount** and **totalPages**:

~~~javascript
const filter = { categoryId: "laptop", status: "ACTIVE" };

const totalCount = db.products.countDocuments(filter);
const pageItems = db.products.find(filter)
  .sort({ createdAt: -1, _id: -1 })
  .skip(60)
  .limit(20);
~~~

Two independent commands can observe different snapshots under concurrent writes; **totalCount** is not guaranteed to match the exact item set paged across requests. Counting every matching document also carries cost; in many applications, **hasMore** or approximate counts are preferable to computing exact total page counts.

## 8. Cursor/Keyset Pagination Using `(createdAt, _id)`

Instead of saying "skip 60 items," keyset pagination says "fetch items **coming after the last key of the previous page** in the established sort order."

Suppose the sort is:

~~~javascript
.sort({ createdAt: -1, _id: -1 })
~~~

On the previous page, the last item had:

~~~text
createdAt = 2026-11-10T08:30:00Z
_id       = ObjectId("673354c8e3bcdf25a8901009")
~~~

Because both fields sort **descending**, the next page requires:

~~~text
(createdAt < lastCreatedAt)
OR
(createdAt == lastCreatedAt AND _id < lastId)
~~~

MongoDB query:

~~~javascript
const lastCreatedAt = ISODate("2026-11-10T08:30:00Z");
const lastId = ObjectId("673354c8e3bcdf25a8901009");

db.products.find({
  categoryId: "laptop",
  status: "ACTIVE",
  $or: [
    { createdAt: { $lt: lastCreatedAt } },
    {
      createdAt: lastCreatedAt,
      _id: { $lt: lastId }
    }
  ]
}).sort({
  createdAt: -1,
  _id: -1
}).limit(21); // request 20 + 1 to detect hasMore
~~~

**Limiting to 21** for a page size of 20 detects whether a next page exists:

- Fetch up to 21 documents.
- Return the first 20 documents.
- **hasMore = true** if a 21st document exists.
- **nextCursor** encodes the *(createdAt, _id)* pair of the **20th document**, not the 21st.

If you built the cursor from the 21st document without returning it on the current page, the next page would skip it.

### 8.1. Sequential Illustration

~~~text
Descending order by (createdAt, _id):

T9/C  T9/B  T9/A  T8/F  T8/E  T8/D  T7/Q ...

Page 1, size 3:
T9/C  T9/B  T9/A
Cursor = (T9, A)

Page 2, where key < (T9, A):
T8/F  T8/E  T8/D
Cursor = (T8, D)
~~~

When the sort tuple is unique, continuing strictly from that tuple and sort direction avoids pagination bugs caused by **tied `createdAt` timestamps**.

### 8.2. Behavior When New Records Arrive

If X is inserted with a newer `createdAt` at the top of page 1 after the client loaded page 1, keyset pagination continues **after the cursor**, avoiding offset shift from X appearing at the front. Still:

- Keyset **does not automatically create a frozen snapshot** of the entire collection.
- Deleted older documents will not appear on later pages.
- Documents whose **createdAt** or sort key changes can move across regions, causing duplicates or omissions depending on timing.
- A newly backfilled document with a timestamp **older than the cursor** can still appear on a later page even though it did not exist at the start.

For normal feeds, this is usually acceptable. For **report exports that must iterate over an immutable dataset**, use snapshots, cutoff timestamps, versioned cursors, or materialized results.

### 8.3. What Must a Cursor Carry?

A cursor payload can include:

~~~json
{
  "v": 1,
  "sort": "newest",
  "filtersHash": "sha256-of-canonical-filters",
  "lastCreatedAt": "2026-11-10T08:30:00.000Z",
  "lastId": "673354c8e3bcdf25a8901009"
}
~~~

You can encode the payload as an opaque token sent to the client. Essential fields:

- Token format **version** for future upgrades.
- **Sort** and **filters** (or their fingerprint) so an old cursor cannot be reused against a different query.
- **Last sort tuple** including all tie-breakers, restored to the exact BSON types upon decoding.
- **Tenant/authorization scope** in multi-tenant APIs so tokens cannot cross boundaries.
- Token **expiration** if the product bounds cursor lifetime.

Base64 is merely encoding, **not tamper protection**. If cursor contents influence access scope or query cost, use signed/HMAC tokens or equivalent validation and always re-apply authorization server-side. Never treat conditions inside a client-supplied cursor as the source of truth for authorization.

### 8.4. Suggested API Response

~~~json
{
  "items": [
    {
      "id": "67340d86e3bcdf25a8901001",
      "name": "Laptop Atlas 14",
      "price": "18500000.00",
      "currency": "VND"
    }
  ],
  "page": {
    "limit": 20,
    "hasMore": true,
    "nextCursor": "opaque-signed-token"
  }
}
~~~

The **price** field in this example API is a decimal string to avoid precision loss in JavaScript clients. Not every API must choose strings; what matters is maintaining a consistent serialization contract.

## 9. Cursor Pagination with Ascending and Multi-Key Sorts

For ascending sort:

~~~javascript
.sort({ price: 1, _id: 1 })
~~~

the next-page condition is:

~~~javascript
{
  $or: [
    { price: { $gt: lastPrice } },
    { price: lastPrice, _id: { $gt: lastId } }
  ]
}
~~~

For sorting by **price ASC, createdAt DESC, _id DESC**, build the continuation condition lexicographically with matching comparison directions:

~~~text
price > lastPrice
OR (price = lastPrice AND createdAt < lastCreatedAt)
OR (price = lastPrice AND createdAt = lastCreatedAt AND _id < lastId)
~~~

You cannot substitute a comparison solely on **_id** when the API sorts by price. For multi-field sorts, cursor predicates and indexes must align.

When sorting on rapidly changing fields (stock, likes, rankings, dynamic prices), keyset pagination struggles to stay stable across pages. Options depending on goals:

1. Accept a dynamic feed and document that items may shift positions.
2. Use a stable sort field or a dataset snapshot/version.
3. Freeze a list of IDs/results in a query job, then paginate over the fixed set.
4. With a dedicated search engine, use **search-after** paired with point-in-time snapshots if supported.

None of these options are free; choose based on consistency needs, churn rate, storage, and state lifetime.

## 10. Aggregation: Turning Documents into Insights

**Aggregation** processes a collection of documents to produce filtered, transformed, grouped, or computed outputs. In MongoDB, an **aggregation pipeline** is a sequence of stages where each stage receives the output of the previous stage.

~~~javascript
db.orders.aggregate([
  { $match: { status: "PAID" } },
  { $group: { _id: "$customerId", orderCount: { $sum: 1 } } },
  { $sort: { orderCount: -1, _id: 1 } },
  { $limit: 10 }
]);
~~~

Conceptual processing flow:

~~~mermaid
flowchart LR
    A[orders] --> B["$match PAID"]
    B --> C["$group by customerId"]
    C --> D["$sort orderCount DESC"]
    D --> E["$limit 10"]
    E --> F[Top customers]
~~~

Common stages:

| Stage | Purpose | Typical Scenario |
| --- | --- | --- |
| **$match** | Filters documents by predicates. | Paid orders within a date range. |
| **$project** | Selects, renames, and computes fields. | Response DTOs, flattening nested fields. |
| **$set / $addFields** | Adds or recomputes fields while keeping existing ones. | Creating `amountNormalized`, buckets. |
| **$group** | Groups documents by key and computes accumulators. | Total revenue per customer or day. |
| **$sort** | Sorts intermediate/final results. | Top N or time-series charts. |
| **$limit / $skip** | Slices results. | Top N or pagination. |
| **$unwind** | Expands array elements into separate pipeline documents. | Aggregating by `order.items[].sku`. |
| **$lookup** | Joins data from another collection by supported criteria. | Attaching customer names to a report. |
| **$facet** | Runs multiple sub-pipelines on the same stage input. | Data page plus total count/summary facets. |
| **$count** | Counts documents reaching the stage. | Total matches after filtering. |
| **$bucket / $bucketAuto** | Groups by value ranges. | Price distribution histograms. |

Do not think of aggregation as merely "MongoDB's version of SQL GROUP BY." Stages can reshape documents, manipulate arrays, join collections, and perform multi-level computations.

## 11. Example: Daily Revenue Aggregation

Suppose the **orders** collection holds:

~~~javascript
{
  _id: ObjectId("67348a5de3bcdf25a8902088"),
  orderId: "ORD-901",
  customerId: "CUS-14",
  status: "PAID",
  paidAt: ISODate("2026-11-10T04:20:00Z"),
  totalAmount: NumberDecimal("250000.00"),
  currency: "VND",
  items: [
    { sku: "A", quantity: 2, unitPrice: NumberDecimal("100000.00") },
    { sku: "B", quantity: 1, unitPrice: NumberDecimal("50000.00") }
  ]
}
~~~

To report **revenue from PAID orders grouped by local Vietnam calendar day** over a given period:

~~~javascript
db.orders.aggregate([
  {
    $match: {
      status: "PAID",
      currency: "VND",
      paidAt: {
        $gte: ISODate("2026-11-01T00:00:00Z"),
        $lt: ISODate("2026-12-01T00:00:00Z")
      }
    }
  },
  {
    $group: {
      _id: {
        $dateTrunc: {
          date: "$paidAt",
          unit: "day",
          timezone: "Asia/Ho_Chi_Minh"
        }
      },
      orderCount: { $sum: 1 },
      grossRevenue: { $sum: "$totalAmount" },
      averageOrderValue: { $avg: "$totalAmount" }
    }
  },
  {
    $sort: { _id: 1 }
  },
  {
    $project: {
      _id: 0,
      day: "$_id",
      orderCount: 1,
      grossRevenue: 1,
      averageOrderValue: 1
    }
  }
]);
~~~

**Business definitions to align on before trusting the report:**

- Is **PAID** the revenue-recognition status or should it be **SETTLED**? How are cancelled or refunded orders handled?
- Is **paidAt** the right business timestamp? If reporting by "Vietnam day," UTC filter bounds must be converted to match local month boundaries—otherwise midnight-adjacent transactions land in the wrong month.
- Does **totalAmount** include taxes, shipping, and discounts? What about partial refunds?
- Are multiple **currencies** present? Never sum VND and USD directly into one total.
- Could **paidAt** or **totalAmount** be missing? Data must be normalized and type-checked before aggregating.
- **Gross revenue**, **net revenue**, **booked revenue**, and **cash received** can be four different numbers.

The example uses UTC bounds from Nov 1 to Dec 1 for syntactic clarity. If the business goal is **all of November in Vietnam time**, convert `00:00` Nov 1 and `00:00` Dec 1 in `Asia/Ho_Chi_Minh` to UTC before filtering; otherwise transactions near midnight get assigned to the wrong month.

### 11.1. Why Place `$match` Early?

Filtering **status, currency, and paidAt** reduces the number of documents entering **$group** and allows index usage:

~~~javascript
db.orders.createIndex({
  status: 1,
  currency: 1,
  paidAt: 1
});
~~~

However, not every pipeline needs an early **$project**. The optimizer can push projections down automatically. If an early `$project` drops fields needed by `$match`/`$sort`, or transforms fields in ways that prevent index usage, the pipeline can actually run slower.

For heavy reports, inspect **aggregate(...).explain("executionStats")** per your supported API/version; watch documents entering `$group`, sort stages, index reads, memory usage, and execution time.

### 11.2. How Does `$group` Handle Numeric Types?

Do not sum prices stored as strings:

~~~javascript
{ totalAmount: "250000" }
~~~

Storing monetary amounts in an appropriate numeric type (such as **Decimal128** or minor-unit integers) makes summation and rounding policies consistent. When returning results to JavaScript clients, serialize with enough precision—many APIs return Decimal128 as decimal strings.

The **$sum** operator does not turn a report into an accounting ledger. If source data has duplicate orders, unrecorded refunds, or mixed currencies, the math still runs while producing wrong business totals.

## 12. Aggregating Arrays with `$unwind`

Orders hold an **items** array of line items. To compute units sold per SKU, each item must become a logical row:

~~~javascript
db.orders.aggregate([
  {
    $match: {
      status: "PAID",
      paidAt: {
        $gte: ISODate("2026-11-01T00:00:00Z"),
        $lt: ISODate("2026-12-01T00:00:00Z")
      }
    }
  },
  { $unwind: "$items" },
  {
    $group: {
      _id: "$items.sku",
      unitsSold: { $sum: "$items.quantity" },
      lineRevenue: {
        $sum: {
          $multiply: [
            "$items.quantity",
            "$items.unitPrice"
          ]
        }
      }
    }
  },
  {
    $sort: { unitsSold: -1, _id: 1 }
  },
  { $limit: 20 }
]);
~~~

If an order has 5 items, after **$unwind** it becomes 5 intermediate documents. Therefore:

- **$sum: 1** after `$unwind` counts line items, **not orders**.
- If you need distinct order counts per SKU, use an appropriate distinct-order-ID aggregation strategy.
- For large arrays, fan-out multiplies the records entering `$group`/`$sort`.
- Empty arrays or missing **items** fields are dropped by default; if you need to keep them, configure **preserveNullAndEmptyArrays** and adjust downstream math accordingly.
- Computing line revenue via **quantity × unitPrice** can differ from order `totalAmount` due to taxes, discounts, shipping fees, refunds, and rounding.

This is why understanding **nested document structure** is essential before building aggregations.

## 13. Top N, Attribute Grouping, and Price Distributions

### 13.1. Top Categories by Active Product Count

~~~javascript
db.products.aggregate([
  { $match: { status: "ACTIVE" } },
  {
    $group: {
      _id: "$categoryId",
      productCount: { $sum: 1 }
    }
  },
  { $sort: { productCount: -1, _id: 1 } },
  { $limit: 10 },
  {
    $project: {
      _id: 0,
      categoryId: "$_id",
      productCount: 1
    }
  }
]);
~~~

Here **productCount** is the number of ACTIVE product documents, not total inventory units and not variant SKU count when each product holds multiple variants.

### 13.2. Product Distribution by Price Range

You can group into fixed price bands:

~~~javascript
db.products.aggregate([
  {
    $match: {
      status: "ACTIVE",
      currency: "VND",
      price: { $gte: NumberDecimal("0") }
    }
  },
  {
    $bucket: {
      groupBy: "$price",
      boundaries: [
        NumberDecimal("0"),
        NumberDecimal("1000000"),
        NumberDecimal("5000000"),
        NumberDecimal("10000000"),
        NumberDecimal("50000000")
      ],
      default: "50000000+",
      output: {
        productCount: { $sum: 1 }
      }
    }
  }
]);
~~~

Ranges in **$bucket** are defined by consecutive boundaries, inclusive of the lower bound and exclusive of the upper bound. Values equal to or above the final boundary fall into the **default** bucket in this example. Any remaining values outside the defined boundaries (after filtering) also follow the `default` rule.

You can use **$bucketAuto** to let the engine choose buckets from the data distribution, though for recurring business reports, fixed boundaries are usually easier to compare over time.

## 14. `$lookup`: Combining Documents from Another Collection

The document model favors **embedding** data read together, yet not every relationship should be embedded. **$lookup** supports joining documents from another collection under supported conditions.

For example, orders carry **customerId** while customer profiles live in **customers**:

~~~javascript
db.orders.aggregate([
  { $match: { status: "PAID" } },
  { $sort: { paidAt: -1, _id: -1 } },
  { $limit: 20 },
  {
    $lookup: {
      from: "customers",
      localField: "customerId",
      foreignField: "customerId",
      as: "customer"
    }
  },
  {
    $unwind: {
      path: "$customer",
      preserveNullAndEmptyArrays: true
    }
  },
  {
    $project: {
      _id: 0,
      orderId: 1,
      paidAt: 1,
      totalAmount: 1,
      customerName: "$customer.displayName"
    }
  }
]);
~~~

This example limits to 20 orders **before `$lookup`** to avoid joining the entire collection when only the newest page is needed. That fits "list the 20 newest orders"; if the goal were to filter or sort by customer name before paginating, placing `$limit` early would **produce wrong results**.

Checklist of things to verify:

- **Cardinality:** does one `customerId` match exactly one customer or multiple? If the join returns a multi-element array, **$unwind** multiplies output rows.
- **Index on the foreign collection:** ensure an index exists on **customers.customerId**.
- **Missing references:** an order may reference a deleted customer; handle missing customer gracefully.
- **Data volume:** broad lookups and heavy pipelines can cost more than storing a customer-name snapshot on the order when business rules only need the name at order time.
- **Consistency semantics:** if a customer updates their display name between report runs, joining shows the current name rather than the name at transaction time.

Embedding, referencing, and `$lookup` are modeling options; there is no rule to "always lookup" or "never use lookup."

## 15. Combining Pagination and Aggregation

A listing API may need both a **data page** and **totalCount**. MongoDB can use **$facet**:

~~~javascript
db.products.aggregate([
  {
    $match: {
      categoryId: "laptop",
      status: "ACTIVE"
    }
  },
  {
    $facet: {
      items: [
        { $sort: { createdAt: -1, _id: -1 } },
        { $skip: 40 },
        { $limit: 20 },
        {
          $project: {
            _id: 0,
            name: 1,
            price: 1,
            createdAt: 1
          }
        }
      ],
      metadata: [
        { $count: "totalCount" }
      ]
    }
  }
]);
~~~

**$facet** feeds the same stage input into multiple sub-pipelines. The **items** branch builds page 3; the **metadata** branch counts all matching documents. For very large sets, exact counting and deep sort/skip carry substantial cost; `$facet` also has its own resource and output-size limits, so it is not a "free count-and-paginate" tool.

If the UI only needs to know whether a next page exists, use **limit(pageSize + 1)** on the primary query without running an exact count. For large, read-heavy lists, consider **pre-aggregated counts**, caches with documented staleness, or a separate count endpoint.

### 15.1. Paginating `$group` Results

Suppose a report groups by `customerId` and sorts by **totalRevenue**:

~~~javascript
db.orders.aggregate([
  { $match: { status: "PAID" } },
  {
    $group: {
      _id: "$customerId",
      totalRevenue: { $sum: "$totalAmount" }
    }
  },
  { $sort: { totalRevenue: -1, _id: 1 } },
  { $limit: 20 }
]);
~~~

Here each output record is **a customer aggregate**, no longer a raw order. Any cursor must use **(totalRevenue, customerId)** post-grouping; a cursor on **orders._id** would be meaningless.

As revenue keeps changing, a customer's rank shifts between pages. Reports requiring stability can materialize periodic aggregate snapshots tagged with **reportVersion/asOf** and paginate over the fixed set. With very high-cardinality groups, sorting all groups on every request is expensive; consider pre-aggregated results.

## 16. Live Aggregation vs. Materialized/Pre-Aggregated Views

Not every dashboard should scan millions of orders on every refresh. Choose among three approaches:

| Approach | Description | Benefits | Trade-offs |
| --- | --- | --- | --- |
| **Live aggregation** | Runs pipeline on source collection on demand. | Up-to-date at read time; simple for small reports. | Repeated compute cost; easily overloads under concurrent viewers; needs proper indexes/partitioning. |
| **Pre-aggregation** | Scheduled job aggregates source data into a summary collection. | Fast dashboard reads; easy sorting and pagination. | Data lags behind live writes; needs scheduling, failure recovery, and reconciliation. |
| **Incremental materialization** | Updates summary views as change events arrive. | Low latency while avoiding full scans. | Complex with duplicates, updates, deletes, refunds, out-of-order events, and replays. |

Example daily revenue summary document:

~~~javascript
{
  _id: "revenue:VND:2026-11-10",
  day: "2026-11-10",
  currency: "VND",
  grossRevenue: NumberDecimal("186500000.00"),
  orderCount: 742,
  dataThrough: ISODate("2026-11-10T23:59:59Z"),
  computedAt: ISODate("2026-11-11T00:10:00Z"),
  reportVersion: 5
}
~~~

**dataThrough** must be defined clearly with respect to time zones and late-arriving events; a timestamp alone does not prove no late events remain. You can add **PROVISIONAL/FINAL** flags, a grace window for late arrivals, and a rebuild command from the authoritative source.

If an order message arrives twice, an incremental job must not double-count revenue. Implement **idempotent event processing**, processing locks, or reconciliation. When an order is refunded, revenue adjustments must follow business definitions rather than handling only the initial INSERT.

### 16.1. Consistency Between Source Data and Aggregates

An order is committed at T0, and the aggregate updates at T1. Between T0 and T1, dashboard queries still see the prior total. Your API contract should document:

- What is the **source of truth** for revenue?
- What is the **maximum acceptable lag** for updating summaries?
- What is the **cutoff timestamp** reflected in results (`asOf`/`dataThrough`)?
- **Behavior when jobs lag or fail:** emit stale warnings, serve cached totals with disclaimers, or block queries.
- **Recovery procedure:** rebuild aggregates from source data or idempotently replay events.

In distributed systems, "write acknowledged" and "all materialized views reflect the new value" are two distinct milestones.

## 17. Authorization and Data Exposure Risks in Queries

A multi-tenant API may derive the **tenantId** filter from the authenticated request identity:

~~~javascript
const filter = {
  tenantId: authenticatedTenantId,
  status: "ACTIVE"
};
~~~

Never trust a `tenantId` passed in a query string or client cursor without enforcing authorization. Projection trims returned fields, yet without proper authorization checks, clients can still read another tenant's documents or infer counts/groupings via aggregations.

Practical rules:

1. Every paginated query, count, and aggregation must enforce **the exact same authorization boundaries**.
2. Allowlist client-requested sort, filter, and projection fields; never pass raw JSON query objects from HTTP straight into the database.
3. Public APIs should map to explicit output DTOs so internal fields never leak via missing projections.
4. Bound query cost: cap `pageSize`, client-controlled pipeline stages, query execution time, and reporting date ranges.
5. Put only necessary data into cursors; protect sensitive token contents appropriately.
6. Never return `totalCount` or aggregations spanning a broader scope than the caller is authorized to view.

## 18. Performance: Common Bottlenecks

### 18.1. Sorting Many Documents Without a Supporting Index

A pipeline:

~~~javascript
db.products.aggregate([
  { $match: { status: "ACTIVE" } },
  { $sort: { price: 1 } },
  { $limit: 20 }
]);
~~~

may scan and sort many documents if no index covers it. Depending on optimizer optimizations, a **top-k sort** reduces memory compared to a full sort, yet it does not remove the cost of reading and filtering documents. Design indexes for actual filter + sort combinations.

### 18.2. Deep `skip`

**skip(500000)** wastes work walking past half a million entries before returning a page. If the UI only needs **next/previous**, keyset pagination usually fits large lists better. If arbitrary page jumping is required, cap max offset depth or use materialized snapshots.

### 18.3. `$unwind` Multiplying Row Counts

One order with 200 items expands into 200 intermediate records. Across 1 million orders, intermediate documents balloon far beyond order count. Filter as early as business rules allow, choose suitable schemas, and consider pre-aggregation if item-level grouping runs frequently.

### 18.4. `$lookup` Fan-Out

Joining an order against non-unique customer records multiplies output rows, skewing counts and inflating memory usage. Index the foreign collection, enforce clear cardinality, and handle mismatched data.

### 18.5. Unbounded Aggregation Ranges

Running an "all-time total revenue" report every second across multiple dashboards quickly saturates CPU and I/O. Add date-range filters, caching, or pre-aggregation, and surface data freshness timestamps.

### 18.6. Over-Indexing

Every index consumes storage and slows writes. Creating indexes for every conceivable ad-hoc sort hurts write throughput and resource budgets. Prioritize high-frequency, high-volume query paths.

### 18.7. Result Sets and Memory Limits

Stages such as **$group, $sort, and $facet** can consume substantial resources. MongoDB manages memory limits and offers **allowDiskUse** in supported contexts, yet spilling to disk does not make a heavy pipeline cheap. Some stages impose hard limits even with disk use enabled; check version-specific limits and profile resource usage.

## 19. Java / Spring Data MongoDB: Writing Intentional Paginated APIs

In Spring Data MongoDB, you can build queries using **MongoTemplate**, **Query**, **Criteria**, and **Sort**. Simple example for the first "newest" page:

~~~java
import java.util.List;
import org.springframework.data.domain.Sort;
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;

public final class ProductQueryService {
    private final MongoTemplate mongo;

    public ProductQueryService(MongoTemplate mongo) {
        this.mongo = mongo;
    }

    public List<ProductDocument> firstPage(
        String categoryId,
        int pageSize
    ) {
        if (pageSize < 1 || pageSize > 100) {
            throw new IllegalArgumentException("Invalid pageSize");
        }

        Query query = new Query(
            Criteria.where("categoryId").is(categoryId)
                .and("status").is("ACTIVE")
        );

        query.fields().include("name", "price", "currency", "createdAt");
        query.with(Sort.by(
            Sort.Order.desc("createdAt"),
            Sort.Order.desc("_id")
        ));
        query.limit(pageSize + 1);

        return mongo.find(query, ProductDocument.class, "products");
    }
}
~~~

This illustrates **projection + filter + sort + limit**. Production code typically maps to a dedicated response DTO (especially when projection leaves some entity fields unloaded), handles **pageSize + 1**, and computes the next cursor from the last actually returned document. Never treat a partially projected entity as a full aggregate to **save** back to the database; saving an entity with unloaded fields can wipe out data depending on the persistence mechanism.

### 19.1. Repository Paging vs. Keyset Pagination

Spring Data provides **Pageable**, **Page**, and **Slice** abstractions depending on module and version. When using page-number pagination, verify whether the implementation uses **skip/limit** and executes a **count** query.

- **Page** typically aims to provide total item/page counts and may trigger a count query.
- **Slice** focuses on whether a next slice exists, potentially avoiding count overhead.
- **Cursor/keyset** requires continuation predicates over the sort tuple, sometimes requiring custom queries or version-specific Spring Data APIs.

If an API must scale cleanly to deep pages, do not pick **Page** out of habit while ignoring offset and count costs.

## 20. Common Mistakes and How to Fix Them

| Mistake | Impact | Fix |
| --- | --- | --- |
| Omitting **sort** | Unspecified result ordering. | Add an explicit business sort order. |
| Sorting by **createdAt** without a tie-breaker | Items with equal timestamps can shift between pages. | Append **_id** or another unique key. |
| Using deep `skip` | Latency grows with page depth. | Switch to keyset/cursor or cap offset depth. |
| Cursor contains only `_id` when sorting by price | Next page sorts incorrectly, skipping or duplicating items. | Include the full sort tuple with matching comparison directions. |
| Relying on **$project** to hide sensitive fields without authorization | Risk of data leaks via query/field changes. | Enforce authorization and allowlists at API/database layers. |
| Returning every field in the document | Bloated payloads and leaked internal fields. | Use use-case-specific projections and DTOs. |
| Placing **$limit** before filters/groups needing the full set | Wrong report numbers. | Verify pipeline semantics before optimizing. |
| Using **$unwind** then **$sum: 1** to count orders | Counts line items instead of orders. | Group by order ID or adjust counting strategy. |
| Summing amounts across different units/currencies | Meaningless totals. | Group by currency or convert using approved rates. |
| Using current catalog price for historical revenue | Does not reflect transaction-time prices. | Use order line-item snapshots and refund logic. |
| Running exact total counts on every request | Higher I/O, CPU, and latency. | Use `hasMore`, caches, or precomputed counts as needed. |
| Assuming `IXSCAN` guarantees fast queries | May still scan millions of keys or fetch too many documents. | Read `executionStats` and measure end-to-end. |
| Using live pagination for reports needing a snapshot | Duplicates or missing records when data mutates. | Use snapshots, version cutoffs, or materialized results. |

## 21. Practice Exercise: Product Catalog and Analytics Endpoints

Suppose a `products` collection has **_id, categoryId, status, createdAt, price, name, currency** and an `orders` collection has **status, paidAt, totalAmount, items**. Design three endpoints with clear contracts:

### Exercise A: Newest Product Listing

~~~text
GET /products?categoryId=laptop&limit=20&cursor=...
~~~

Requirements:

- Return only **status = ACTIVE**.
- Sort by **createdAt DESC, _id DESC**.
- Return only **id, name, price, currency, createdAt**.
- Use **limit + 1**, **nextCursor**, and **hasMore**, capping limit at 100.
- Never allow clients to pass raw MongoDB query objects.
- Choose an index matching the filter and sort.

### Exercise B: Paginating Products by Price

~~~text
GET /products?categoryId=laptop&sort=price_asc&limit=20
~~~

Requirements:

- Sort by **price ASC, _id ASC**.
- Cursor from the previous page carries **lastPrice** and **lastId**.
- Filter subsequent pages using the corresponding lexicographical predicate.
- Ensure **price** uses a uniform type and compares within a single currency.
- Document that if prices change between requests, item ordering may shift.

### Exercise C: Top-Selling Products Report

~~~text
GET /reports/top-products?from=...&to=...&limit=20
~~~

Requirements:

- Select orders recognized per business revenue definitions.
- **$unwind** items, group by SKU, and sum quantities sold.
- Sort by **unitsSold DESC, sku ASC** for a deterministic tie-breaker.
- Do not count each line item as a separate order.
- Standardize time zone, refunds, and late-arriving data.
- Evaluate pre-aggregation if the report is queried continuously over large datasets.

### Sample Acceptance Criteria Table

| ID | Criterion | Verification Method |
| --- | --- | --- |
| **AC-01** | Each listing page has at most 20 items and contains only allowlisted fields. | Validate response schema, including nested fields. |
| **AC-02** | Newest ordering always follows *(createdAt, _id)*. | Generate multiple items with identical timestamps and verify order. |
| **AC-03** | No duplicates or omissions across pages due to equal `createdAt` values. | Traverse an entire static dataset via cursors and compare ID sets. |
| **AC-04** | When new items are inserted at the front, the next cursor page continues from the last key. | Insert X after reading page 1, then fetch page 2. |
| **AC-05** | Top-selling pipeline computes exact quantities across items of PAID orders. | Cross-check against a small hand-calculated fixture. |
| **AC-06** | Queries use appropriate indexes without excessive document/key scans relative to results. | Inspect `explain` on a representative dataset. |
| **AC-07** | No cross-tenant data leaks in listings, counts, or reports. | Test authorization across distinct tenant identities. |

Concrete performance thresholds such as p95/p99 latency must be specified based on agreed load, dataset size, and environment. Passing functional tests alone does not prove the system handles production traffic.

## 22. Choosing a Strategy Based on Real Needs

~~~mermaid
flowchart TD
    A[Design document read API] --> B{Need only raw fields?}
    B -->|Yes| C[Filter + projection]
    B -->|No| D[Aggregation project/transform]
    C --> E{Need multi-page listing?}
    D --> E
    E -->|No| F[Appropriate sort and limit]
    E -->|Yes| G{Need direct jump to page N?}
    G -->|Yes| H[Offset with bounded depth]
    G -->|No| I[Keyset/cursor with unique sort tuple]
    F --> J{Need grouping/totals?}
    H --> J
    I --> J
    J -->|Yes| K[Group/unwind/lookup or pre-aggregate]
    J -->|No| L[Response DTO]
    K --> L
    L --> M[Explain, load test, and verify correctness]
~~~

A clear design checklist can follow these steps:

1. **Write down the screen's question:** which list, which filters, which fields, and what the caller is authorized to see.
2. **Pick a deterministic order:** business sort key, unique tie-breaker, null/type rules, and collation.
3. **Choose pagination:** offset when page numbers are needed on bounded sets; cursor when deep sequential paging and stability against front inserts matter.
4. **Design indexes for filter and sort:** avoid ad-hoc indexing; verify with `explain` and representative workloads.
5. **Define aggregation semantics:** grouping keys, what is counted after `$unwind`, and whether currencies/units and statuses align.
6. **Specify consistency guarantees:** mutable live list vs. snapshot, and acceptable lag for aggregate views.
7. **Measure and observe:** response size, p95/p99 latency, keys/docs examined, sort/group memory, disk spills, error rates, and data freshness.

## Conclusion

In a document database, **projection** governs the shape of returned data; **sorting** establishes deterministic order; **pagination** keeps applications from loading entire result sets at once; and **aggregation** turns documents—including nested arrays—into meaningful reports and analytics.

The key takeaway is that these four techniques **are tightly coupled**: projections must align with APIs and access controls; sorting needs unique tie-breakers so cursors stay unambiguous; pagination must account for mutating data; and aggregations must preserve business semantics before and after grouping, unwinding, or joining. Combined with indexes, `explain`, DTOs, and an explicit consistency contract, you can design NoSQL queries that return accurate data and scale cleanly as documents and traffic grow.
