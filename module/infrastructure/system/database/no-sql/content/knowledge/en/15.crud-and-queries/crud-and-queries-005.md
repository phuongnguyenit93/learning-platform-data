# Projection and Reducing Data Transferred to the Application

In a NoSQL-backed application, many read operations only need **a small subset of a document or record**. A product listing screen needs the title, price, and thumbnail URL; it does not need the long description, full gallery, supplier details, moderation logs, or update history. If the backend always reads every field and strips unwanted ones right before returning a response, the system wastes bandwidth, memory, deserialization time, and processing resources.

**Projection** is the technique of **selecting only the fields or computed expressions to return** when querying data. In the context of NoSQL CRUD and queries, projection is typically applied right inside the DBMS query before results cross the network to the application.

For example, instead of:

~~~text
DBMS → full document (20 KiB) → backend trims to 5 fields (0.8 KiB) → client
~~~

we can request:

~~~text
DBMS → only 5 required fields (0.8 KiB) → backend → client
~~~

**Important point to get right:** projection usually reduces **returned payload and result-processing overhead**, yet **does not automatically reduce how many documents must be scanned or how many bytes are read from storage**. Actual gains depend on the DBMS, query plan, indexes, document size, field types, and storage layout.

This lesson uses **MongoDB** as the primary example and compares Redis, DynamoDB, and Cassandra to illustrate projection across different NoSQL models. After this lesson, you will be able to design queries that fetch only needed fields, choose where projection happens, and evaluate performance, security, and correctness trade-offs.

## 1. What is projection?

Consider a product document:

~~~json
{
  "_id": "mongo-internal-id",
  "tenantId": "T17",
  "productId": "P1001",
  "title": "Hardcover Notebook",
  "categoryId": "stationery",
  "status": "ACTIVE",
  "priceMinor": 89000,
  "currency": "VND",
  "thumbnailUrl": "https://example.invalid/img/P1001-thumb.jpg",
  "description": "Long product description...",
  "images": [
    {"url": "https://example.invalid/img/P1001-1.jpg", "width": 1600},
    {"url": "https://example.invalid/img/P1001-2.jpg", "width": 1600}
  ],
  "attributes": {
    "color": "blue",
    "pages": 160,
    "paperWeightGsm": 100
  },
  "supplierCostMinor": 54000,
  "internalNotes": "Visible to purchasing staff only",
  "createdAt": "2026-11-01T08:00:00Z",
  "updatedAt": "2026-11-14T09:00:00Z"
}
~~~

The **product card** screen only needs:

~~~json
{
  "productId": "P1001",
  "title": "Hardcover Notebook",
  "priceMinor": 89000,
  "currency": "VND",
  "thumbnailUrl": "https://example.invalid/img/P1001-thumb.jpg"
}
~~~

**Projection** is transforming a result with many attributes into a result containing only **the selected attributes**, or an output structure computed from those attributes.

### Distinguishing four commonly combined operations

| Operation | Question answered | Example |
| --- | --- | --- |
| **Filter** | **Which** records are selected? | Only products with `categoryId = stationery` |
| **Projection** | **Which fields** of a record are returned? | Only `productId`, `title`, `priceMinor` |
| **Sort** | In **what order** are records arranged? | `createdAt DESC` |
| **Pagination/limit** | **How many** records are returned at once? | 20 products/page |

A query often needs all four. Projection **does not replace** filtering or pagination: selecting 4 fields across 2 million documents can still produce a huge result.

~~~text
Initial document set
       │
       ▼
Filter: only documents matching predicates
       │
       ▼
Sort/limit: determine order and record count
       │
       ▼
Projection: include only required fields in output
       │
       ▼
Transfer data to application
~~~

This diagram shows a **mental model of the result**, not a mandatory physical execution order across all DBMSs. An optimizer may reorder steps, read indexes, or evaluate expressions according to its own plan.

## 2. DBMS-side projection vs trimming fields in the backend

Suppose a backend has two ways to implement this.

**Approach A — fetch full documents, then pick fields in code:**

~~~javascript
const products = await db.collection("products")
  .find({ tenantId: "T17", categoryId: "stationery" })
  .limit(20)
  .toArray();

const cards = products.map((p) => ({
  productId: p.productId,
  title: p.title,
  priceMinor: p.priceMinor,
  currency: p.currency,
  thumbnailUrl: p.thumbnailUrl
}));
~~~

**Approach B — project directly in the MongoDB query:**

~~~javascript
const cards = await db.collection("products")
  .find(
    { tenantId: "T17", categoryId: "stationery" },
    {
      projection: {
        _id: 0,
        productId: 1,
        title: 1,
        priceMinor: 1,
        currency: 1,
        thumbnailUrl: 1
      }
    }
  )
  .limit(20)
  .toArray();
~~~

In Approach B, the result sent by the DBMS to the driver **contains only the requested fields**. The application never has to receive `description`, `images`, `attributes`, `supplierCostMinor`, or `internalNotes` only to discard them.

### Achievable benefits

- **Reduced DBMS → application network traffic:** avoids transmitting large or unnecessary fields.
- **Lower deserialization overhead:** the driver deserializes fewer values into in-memory objects.
- **Lower application memory usage:** fewer attributes, strings, arrays, and large objects held temporarily.
- **Simpler response mapping:** data transfer objects (DTOs) stay closer to the fetched data.
- **Reduced accidental leakage risk:** the backend avoids receiving unneeded sensitive fields, though real authorization must still be enforced.
- **Opportunity for covered queries:** if query/index conditions align, the DBMS may return results from index entries without loading full source documents.

### Benefits you must not assume automatically

Projection **does not automatically**:

- Reduce how many documents/partitions the DBMS examines during filtering.
- Make searching on an unindexed field fast.
- Eliminate sort cost if an expensive in-memory sort is still required.
- Lower read capacity units or read charges on every DBMS.
- Make results more consistent or fresher.
- Replace application-layer authorization rules.

Therefore, "returning fewer columns" is usually a useful improvement, but determining how much faster a query gets requires **measuring on the specific DBMS**.

## 3. Estimating data transferred over the network

A rough calculation shows projection's impact.

Suppose:

- The API returns **50 products** per page.
- Each full document is roughly **24 KiB** at the encoded level considered.
- Each projected result is roughly **1 KiB**.
- During peak hours, the backend serves **200 pages/second**.

Fetching full documents:

\[
50 \times 24\ \mathrm{KiB} = 1200\ \mathrm{KiB}
\]

Or roughly **1.17 MiB/page**.

With projection down to 1 KiB/product:

\[
50 \times 1\ \mathrm{KiB}=50\ \mathrm{KiB}
\]

At 200 pages/second, estimated raw result payload:

| Metric | Full read | With projection |
| --- | ---: | ---: |
| Documents/page | 50 | 50 |
| Assumed result size/document | 24 KiB | 1 KiB |
| Result/page | 1,200 KiB | 50 KiB |
| Result/second at 200 pages/s | 240,000 KiB | 10,000 KiB |
| Assumed payload ratio | 24x | 1x |

Under these assumptions, transferred result size drops by roughly **95.8%**. This is purely an **arithmetic illustration**, not a MongoDB benchmark: real data may be compressed, many fields may be tiny, results may come from indexes, or non-payload overhead may exist.

### Two distinct network hops

In a typical backend architecture:

~~~text
           (A) Internal network               (B) Client network
MongoDB ────────────────────────> Backend API ──────────────────> Browser
               BSON result                       JSON response
~~~

DBMS-side projection directly reduces result payload on hop **A**. Having the backend send only public fields in the API reduces payload on hop **B**.

If the backend already trims fields before returning to the client, adding DBMS projection **does not necessarily shrink the HTTP response size**, since that response was already small. The new gains live mainly on hop DB → backend, CPU, RAM, and index coverage opportunities.

### A mental formula for load

A simple estimate:

\[
\text{Bytes/second}
\approx
\text{requests/second}
\times
\text{rows/request}
\times
\text{bytes/row}
\]

Projection directly acts on **returned bytes/row**. Filtering and pagination act on **rows/request**; indexes and query strategy largely govern the cost of **finding those rows**.

Without pagination, shrinking bytes/row while still returning millions of records will not be enough to keep the system stable.

## 4. MongoDB: inclusion projection

In MongoDB, the most common pattern is **listing the fields to keep** using `1` or `true`.

Example in `mongosh`:

~~~javascript
db.products.find(
  {
    tenantId: "T17",
    status: "ACTIVE"
  },
  {
    productId: 1,
    title: 1,
    priceMinor: 1,
    currency: 1,
    _id: 0
  }
);
~~~

Sample output:

~~~json
{
  "productId": "P1001",
  "title": "Hardcover Notebook",
  "priceMinor": 89000,
  "currency": "VND"
}
~~~

Unrequested fields do not appear in the projected output.

### The default `_id` field

In MongoDB, `_id` is **returned by default**, even when a projection selects a few other fields:

~~~javascript
db.products.find(
  { productId: "P1001" },
  { title: 1, priceMinor: 1 }
);
~~~

The result can still include `_id`. If the API does not need it, write:

~~~javascript
db.products.find(
  { productId: "P1001" },
  { _id: 0, title: 1, priceMinor: 1 }
);
~~~

**Do not confuse `_id` with `productId`.** A system may use `_id` as an internal ObjectId while `productId` is the stable business code. Whether to expose `_id` in the external API is a data contract decision, not a universal rule.

### Inclusion should fit each endpoint

Endpoints might request:

~~~text
GET /products/P1001
  → productId, title, priceMinor, description,
    images, attributes, availability

GET /products?category=stationery
  → productId, title, priceMinor, thumbnailUrl
~~~

Two read paths have **different projections** even though both read from the `products` collection. One "full product" shape shared across every API drags excess data into listings and risks exposing internal fields.

## 5. MongoDB: exclusion projection and combination rules

MongoDB also lets you **exclude** unwanted fields using `0`:

~~~javascript
db.products.find(
  { tenantId: "T17", productId: "P1001" },
  {
    internalNotes: 0,
    supplierCostMinor: 0,
    auditTrail: 0
  }
);
~~~

This keeps most of the document and drops only specific unwanted fields.

### Do not freely mix inclusion and exclusion

In standard `find` projections, MongoDB **forbids arbitrarily mixing inclusion and exclusion specifiers** in the same projection. The familiar exception is **excluding `_id`** while using inclusion:

~~~javascript
// Valid: include desired fields and exclude _id.
db.products.find({}, {
  _id: 0,
  productId: 1,
  title: 1
});

// Invalid: include title while excluding internalNotes
// in a standard find projection.
db.products.find({}, {
  title: 1,
  internalNotes: 0
});
~~~

When you need transformations, computed expressions, or complex selection logic, use an **aggregation pipeline** rather than forcing everything into a `find` projection object.

### Inclusion vs exclusion under schema evolution

Suppose today a document has 15 fields; tomorrow the team adds `employeeOnlyMargin`.

- An **inclusion** projection returns only allowlisted fields, so the new field **does not appear automatically**.
- An **exclusion** projection only strips known fields, so the new field can **surface unexpectedly** if the endpoint passes results straight through.

Thus, for **public APIs and sensitive data**, an allowlist (*inclusion*) is usually safer than a denylist (*exclusion*).

This is still **not a complete authorization mechanism**: verify tenant, owner, role, and permissions on each record or field before returning data.

## 6. Projecting nested fields in documents

NoSQL documents often contain nested objects:

~~~json
{
  "productId": "P1001",
  "title": "Hardcover Notebook",
  "manufacturer": {
    "name": "Factory A",
    "address": {
      "city": "Da Nang",
      "street": "Internal info"
    },
    "phone": "Internal info"
  },
  "dimensions": {
    "widthMm": 145,
    "heightMm": 210,
    "weightG": 300
  }
}
~~~

If the UI only displays manufacturer name and 2D dimensions, MongoDB can use **dot notation**:

~~~javascript
db.products.find(
  { productId: "P1001" },
  {
    _id: 0,
    productId: 1,
    title: 1,
    "manufacturer.name": 1,
    "dimensions.widthMm": 1,
    "dimensions.heightMm": 1
  }
);
~~~

Expected result from the sample data:

~~~json
{
  "productId": "P1001",
  "title": "Hardcover Notebook",
  "manufacturer": {
    "name": "Factory A"
  },
  "dimensions": {
    "widthMm": 145,
    "heightMm": 210
  }
}
~~~

Projection picks nested fields **without flattening them** into top-level `manufacturerName` or `widthMm`. To reshape output structure, use aggregation `$project` or controlled backend mapping.

### Missing, null, and optional fields

With flexible documents, not every document contains `manufacturer.name`. When projection requests a missing field, the output will not necessarily contain that field. This differs from a field explicitly stored as `null`.

The application should define:

- Is the field **required** by this API?
- If missing, return `null`, omit the field, or supply a default?
- Is a default purely for UI display or does it carry business meaning?
- Do legacy-schema documents require migration or compatibility mapping?

Projection does not turn missing data into valid data. It only decides which fields are emitted in the result.

## 7. Array projection: do not confuse field selection with element limiting

Suppose a product has an array of images:

~~~json
{
  "productId": "P1001",
  "images": [
    {"url": "img-1.jpg", "width": 1600, "height": 900},
    {"url": "img-2.jpg", "width": 1600, "height": 900},
    {"url": "img-3.jpg", "width": 1600, "height": 900}
  ]
}
~~~

Requesting `images.url` selects the `url` field across the elements; **it does not limit the array to a single image**:

~~~javascript
db.products.find(
  { productId: "P1001" },
  { _id: 0, productId: 1, "images.url": 1 }
);
~~~

To cap the **number of elements** in an array in `find`, MongoDB offers the `$slice` projection operator:

~~~javascript
db.products.find(
  { productId: "P1001" },
  {
    _id: 0,
    productId: 1,
    images: { $slice: 2 }
  }
);
~~~

This requests **at most the first two elements of `images`**, though each returned element may still retain all attributes from the original structure.

### Can you both limit elements and select attributes?

When you want "the first two images, each with only its URL," understand the syntax limits and behavior of your MongoDB version. A clear approach is **aggregation** with `$slice` and `$map` to construct a new output array:

~~~javascript
db.products.aggregate([
  {
    $match: { tenantId: "T17", productId: "P1001" }
  },
  {
    $project: {
      _id: 0,
      productId: 1,
      thumbnails: {
        $map: {
          input: {
            $slice: [
              { $ifNull: ["$images", []] },
              2
            ]
          },
          as: "image",
          in: {
            url: "$$image.url"
          }
        }
      }
    }
  }
]);
~~~

Result:

~~~json
{
  "productId": "P1001",
  "thumbnails": [
    {"url": "img-1.jpg"},
    {"url": "img-2.jpg"}
  ]
}
~~~

This is a **computed projection**: it not only selects fields but also **reshapes the output array** using operators.

### `$elemMatch` differs from `$filter`

In some cases, MongoDB `find` supports `$elemMatch` projection to return **only the first array element matching** a condition. It is not meant to return **all matching elements**.

To return multiple elements satisfying a condition, aggregation with `$filter` is usually better. Distinguish three requirements:

1. Return the **entire array** with only a few attributes.
2. Return the **first/last N elements**.
3. Return **elements matching a predicate**.

Plain field projection alone does not solve all three.

## 8. Projection in a MongoDB aggregation pipeline

MongoDB provides the `$project` stage in aggregation. It helps when you need to:

- Pick a subset of fields.
- Rename fields.
- Compute new fields.
- Drop intermediate fields.
- Reshape objects/arrays in the response.

Example: an order-list API needing order ID, amount, status, and buyer name:

~~~javascript
db.orders.aggregate([
  {
    $match: {
      tenantId: "T17",
      status: "PAID"
    }
  },
  {
    $sort: {
      createdAt: -1,
      orderId: -1
    }
  },
  {
    $limit: 20
  },
  {
    $project: {
      _id: 0,
      orderId: 1,
      status: 1,
      createdAt: 1,
      totalMinor: 1,
      currency: 1,
      customerName: "$customerSnapshot.displayName"
    }
  }
]);
~~~

Here:

- `$match` selects the order set.
- `$sort` establishes order.
- `$limit` caps the count.
- `$project` picks fields and renames nested `customerSnapshot.displayName` to `customerName`.

The output contains only fields selected/created in `$project`, assuming complete source data.

### Computed projection expressions

Suppose the system stores money in minor units and the API wants to include item line count:

~~~javascript
db.orders.aggregate([
  { $match: { tenantId: "T17", orderId: "O1001" } },
  {
    $project: {
      _id: 0,
      orderId: 1,
      totalMinor: 1,
      currency: 1,
      lineCount: {
        $size: { $ifNull: ["$items", []] }
      }
    }
  }
]);
~~~

`$size` counts elements of `items`. `$ifNull` returns an empty array if `items` is null or missing; however, if the field holds a **non-array** value, proper validation/schema checks are still needed.

### When should computation NOT happen in projection?

Expressions such as "post-tax total," "withdrawable balance," or "payable amount" may involve complex business rules, rounding, and concurrency checks. Never push formulas into `$project` just to save backend code if doing so creates **two places computing diverging numbers**.

Consider:

- Is the computation purely for **display** or does it govern a transaction?
- Does it require strict decimal precision and rounding rules?
- Can it run cleanly on the stored data types?
- Will it spike DBMS CPU under high query frequency?
- Is a derived value queried often enough to warrant a dedicated read model?

Projection should slim down returned data, not turn the DBMS into the host of all business logic when costs and rules are unclear.

## 9. Where should projection sit in a pipeline?

In a multi-stage pipeline, `$project` placement affects both performance and correctness.

Suppose:

~~~javascript
db.orders.aggregate([
  { $match: { tenantId: "T17" } },
  { $project: { _id: 0, orderId: 1, totalMinor: 1 } },
  { $sort: { createdAt: -1 } },
  { $limit: 20 }
]);
~~~

Written this way, `$project` **drops `createdAt` before `$sort` needs it**. Consequently, the pipeline lacks the data to sort properly by creation time, and the ordering and output will not match requirements.

A cleaner structure:

~~~javascript
db.orders.aggregate([
  { $match: { tenantId: "T17" } },
  { $sort: { createdAt: -1, orderId: -1 } },
  { $limit: 20 },
  {
    $project: {
      _id: 0,
      orderId: 1,
      totalMinor: 1
    }
  }
]);
~~~

**Rule of thumb:** a stage should not discard a field before a later stage needs it for filtering, sorting, grouping, or computation.

However, this does not mean "always put `$project` last." MongoDB has a pipeline optimizer that automatically prunes unnecessary fields in many cases. If an early projection deliberately drops a huge blob before an expensive step, evaluate it using the actual execution plan.

When building multi-stage pipelines:

1. Get result **semantics** right first.
2. Ensure downstream stages retain every field they need.
3. Inspect the query plan/`explain` instead of guessing from syntax order.
4. Optimize pipeline layout only with evidence of CPU, RAM, index, or network bottlenecks.

## 10. Projection and covered queries

This is one of the most important connections between **projection** and **query performance**.

Suppose a MongoDB index exists:

~~~javascript
db.products.createIndex({
  tenantId: 1,
  categoryId: 1,
  status: 1,
  createdAt: -1,
  productId: -1,
  title: 1,
  priceMinor: 1,
  currency: 1
});
~~~

A query:

~~~javascript
db.products.find(
  {
    tenantId: "T17",
    categoryId: "stationery",
    status: "ACTIVE"
  },
  {
    _id: 0,
    productId: 1,
    title: 1,
    priceMinor: 1,
    currency: 1
  }
).sort({
  createdAt: -1,
  productId: -1
}).limit(20);
~~~

Every field used for filtering, sorting, and returning results **appears in the illustrative index**. Depending on the execution plan, index type, and other conditions, MongoDB may satisfy the query using **index keys** without reading full documents.

Such a query is typically called a **covered query** when all data needed for predicates and output comes directly from the index via the DBMS engine.

### Distinguishing "small projection" from "covered query"

~~~text
Case A — index locates records, must fetch document:

Index scan
    │
    ▼
Fetch full document from collection
    │
    ▼
Projection selects fields
    │
    ▼
Network response

Case B — query can be covered by index:

Index scan
    │
    ▼
Read fields directly from index keys
    │
    ▼
Network response
~~~

**Case A** shrinks network payload, yet the DBMS still fetches documents. **Case B**, when actually applied, avoids fetching source documents for result rows altogether.

### Watch out for `_id`

MongoDB returns `_id` by default. If the index excludes `_id` while the projection still requests it, the query may **lose index coverage** solely because of that missing field. Therefore, when `_id` is not needed, specify `_id: 0` explicitly.

### Wide indexes are not always better

An 8-field index is larger, increases write/update cost, and uses more RAM/disk than a 3-field index. Stuffing every response field into an index can **make the entire workload more expensive**.

Key trade-offs:

- Query frequency and latency savings from skipping document fetches.
- Index size and total index count.
- Update frequency of indexed fields.
- Filter selectivity.
- Whether sort matches index key ordering.
- Whether fields are arrays/multikey or overly large.
- Impact when schemas or projections change.

**Never confuse "the query uses a projection" with "the query uses a covering index."** A covered query is a property of the actual execution plan.

## 11. Measuring projection with explain and telemetry

MongoDB example:

~~~javascript
db.products.find(
  {
    tenantId: "T17",
    categoryId: "stationery",
    status: "ACTIVE"
  },
  {
    _id: 0,
    productId: 1,
    title: 1,
    priceMinor: 1,
    currency: 1
  }
).sort({
  createdAt: -1,
  productId: -1
}).limit(20).explain("executionStats");
~~~

When reading `explain`, look at:

| Component | What to check |
| --- | --- |
| `totalDocsExamined` | How many source documents were examined? |
| `totalKeysExamined` | How many index keys were scanned? |
| `nReturned` | How many results were returned? |
| Index/fetch/projection stages | Is there a source-document fetch stage? |
| Sort stage | Is extra sorting happening outside the index? |
| Execution time and stats | Does it improve under representative data, load, and config? |

Never assume `totalDocsExamined` drops simply because the output has fewer fields. If the filter lacks a matching index, the query can still examine many documents.

### Application-level measurements

Beyond query plans, measure:

- **DB → application response bytes** for identical filters and result counts.
- **Query latency** at p50, p95, p99 under representative load.
- **DBMS CPU** and **backend CPU**.
- **Peak memory** during receiving and transforming lists.
- **Documents actually examined** and examined/returned ratio.
- **HTTP response size** if client DTOs change.
- **Total request count** in case projection forces extra DB round-trips for missing fields.

For example, before the change:

~~~text
50 documents × ~24 KiB = ~1,200 KiB result
backend maps to 1 KiB/card
~~~

After the change:

~~~text
50 documents × ~1 KiB = ~50 KiB result
backend maps without full payload
~~~

If query latency barely moves because it is bound by filtering/I/O, projection can still help network bandwidth or backend RAM. Report the actual measured numbers rather than claiming the index scan got 24x faster.

## 12. Projection does not replace pagination

Suppose a collection holds 3 million events. A query:

~~~javascript
db.events.find(
  { tenantId: "T17" },
  { _id: 0, eventId: 1, occurredAt: 1 }
);
~~~

returns only two fields, yet returning 3 million documents still incurs massive scanning, transfer, memory, and processing costs.

Applications typically need:

~~~javascript
db.events.find(
  {
    tenantId: "T17",
    occurredAt: {
      $gte: ISODate("2026-11-01T00:00:00Z"),
      $lt: ISODate("2026-12-01T00:00:00Z")
    }
  },
  {
    _id: 0,
    eventId: 1,
    occurredAt: 1
  }
).sort({
  occurredAt: -1,
  eventId: -1
}).limit(100);
~~~

Here, **tenant/time filtering**, **deterministic sorting**, **limit**, and **projection** work together to return a bounded volume of data.

### Cursor/keyset pagination

On large tables or collections, high-offset pagination can be slow and suffer from shifting rows under concurrent writes. A cursor design can use the `(occurredAt, eventId)` pair:

~~~text
Page 1:
  ORDER BY occurredAt DESC, eventId DESC
  LIMIT 100

Cursor:
  (lastOccurredAt, lastEventId)

Page 2:
  Read subsequent events with sort keys smaller than cursor,
  using the same filter, permissions, and semantic version.
~~~

**The cursor is part of the API projection contract**: if the backend needs `occurredAt` and `eventId` to build the next cursor and the query drops them, adjust the projection or generate cursors on the DB side appropriately.

Never drop sort fields too early if the application still needs them for pagination, deduplication, or reconciliation.

## 13. Projection in Redis: hash fields vs monolithic JSON strings

Redis is a key–value store with multiple data structures. How you read part of a value depends on **the chosen data structure**.

### Case A — JSON stored as a Redis string

~~~redis
SET cache:product:P1001 '{"productId":"P1001","title":"Notebook","priceMinor":89000,"description":"..."}' EX 300
GET cache:product:P1001
~~~

With a Redis string holding plain JSON, `GET` returns **the entire string value**. Core Redis does not inspect JSON fields inside a string to execute `GET only title`.

To pick fields from JSON stored this way, an application can:

- Fetch the string and parse/trim fields in the backend.
- Redesign keys around access patterns.
- Use a JSON data type/module supporting path-level reads if deployed.

Dropping fields in the backend **does not shrink the Redis → backend payload** when `GET` fetches the full string.

### Case B — Redis hash supports reading individual fields

~~~redis
HSET cache:product:P1001 productId "P1001" title "Notebook" priceMinor "89000" currency "VND" description "..."
EXPIRE cache:product:P1001 300
~~~

Read all fields:

~~~redis
HGETALL cache:product:P1001
~~~

Read only one field:

~~~redis
HGET cache:product:P1001 title
~~~

Read a few fields:

~~~redis
HMGET cache:product:P1001 title priceMinor currency
~~~

`HMGET` lets the application receive only requested fields from a Redis hash instead of `HGETALL`. That is **hash-based projection**.

### Hash trade-offs

- You must define how scalars, numbers, and missing fields are represented.
- Nested objects/arrays require extra encoding or separate structures.
- Per-field updates have different semantics from replacing an entire JSON string.
- Redis TTL attaches to the **key**, not independently to individual hash fields in this model.
- Hashes do not automatically enforce per-field authorization if applications share access to the entire key.

If the application always reads/writes the entire small object, a Redis string holding JSON can be simpler. Do not convert every cache entry to a hash just to optimize one rare query.

## 14. Projection in DynamoDB: saving returned bytes does not automatically save read capacity

Amazon DynamoDB supports **ProjectionExpression** to choose which attributes appear in read results.

Conceptual low-level API example:

~~~json
{
  "TableName": "Products",
  "Key": {
    "pk": {"S": "TENANT#T17"},
    "sk": {"S": "PRODUCT#P1001"}
  },
  "ProjectionExpression": "productId, title, priceMinor"
}
~~~

This illustrates a `GetItem` request structure using DynamoDB's `AttributeValue` format. In real applications, use the proper SDK, table name, and schema keys, plus `ExpressionAttributeNames` if field names are reserved keywords or contain special characters.

It means only the selected attributes are returned in the result.

### An easy-to-miss pitfall: RCU

In DynamoDB, **read capacity is billed by the size of the item read and the read consistency mode**, not merely by the byte size of returned attributes. Hence, adding `ProjectionExpression` can:

- **Reduce response payload and network overhead.**
- **Reduce data the application must process.**
- **Not automatically reduce consumed read capacity units for reading that same item.**

This is a critical difference from assuming "returning 10% of fields costs 10% of read capacity."

### Index projection vs query result projection

DynamoDB lets you define which attributes are **projected into a secondary index**; that belongs to **index design**, distinct from a single read's `ProjectionExpression`.

For instance, on a global secondary index (GSI), available attributes are the index keys, base-table primary keys, and projected attributes defined on the index. A GSI query needing unprojected attributes cannot simply assume the DBMS automatically fetches them like a covering index across all engines.

Thus:

| Projection type | Primary meaning |
| --- | --- |
| `ProjectionExpression` at read time | Limits attributes **returned** |
| Index projection at GSI/LSI creation | Determines attributes **stored in the index** |

The two concepts are related but do not replace each other. When designing, specify which access paths hit the base table, which hit indexes, and which fields belong in each.

### FilterExpression does not solve everything either

A query/scan using both `FilterExpression` and `ProjectionExpression` does not mean DynamoDB only reads the items ultimately returned. Filtering can occur after items are read within the operation's scan scope under DynamoDB semantics. Always distinguish **items read**, **items matching filter**, and **attributes returned**.

## 15. Projection in Cassandra and wide-column stores

With CQL, applications can select specific columns:

~~~sql
SELECT order_id, created_at, status, total_minor
FROM orders_by_customer_month
WHERE tenant_id = 'T17'
  AND customer_id = 'C42'
  AND bucket_month = '2026-11'
LIMIT 20;
~~~

Compared to:

~~~sql
SELECT *
FROM orders_by_customer_month
WHERE tenant_id = 'T17'
  AND customer_id = 'C42'
  AND bucket_month = '2026-11'
LIMIT 20;
~~~

The first query places only selected columns in the result, reducing serialization and bandwidth for unneeded payload columns.

### Partition keys remain foundational

In Cassandra, an efficient query still needs the proper partition key/clustering range matching the table design. Selecting fewer columns cannot fix a query that lacks a valid access path.

For example, a customer/month-partitioned table will not serve "all PAID orders for a tenant today" efficiently without knowing `customer_id`, even if projection selects only `order_id`.

### Do not mistake wide columns for arbitrary ad-hoc field fetching

Wide-column engines organize storage and access costs differently from document stores. Whether `SELECT`-ing fewer columns reduces physical I/O depends on SSTable layout, clustering, column types, caches, indexes, and scan volume. Measure under your actual workload and DBMS version.

If an application has two query patterns with different filter/sort keys, projection will not make them share one table efficiently. You may need **query-specific read tables** or separate read models.

## 16. Result projection vs derived read-model projection

The word "projection" appears at two layers:

**A. Query projection — selecting fields in a query's output**

~~~text
products collection
    │ find(..., projection={title, priceMinor})
    ▼
title, priceMinor
~~~

Does not necessarily create new stored data. Each query picks output fields at read time.

**B. Read-model projection — creating a derived data view for read paths**

~~~text
Product source of truth
         │
   ProductChanged events
         │
         ▼
 product_cards_by_category
   {productId, title, priceMinor, thumbnailUrl}
         │
         ▼
    Product listing
~~~

In B, the system **maintains another copy of data** tailored for a query family. In CQRS/materialized-view architectures, this is also called a *projection*.

| Aspect | Query projection | Read-model projection |
| --- | --- | --- |
| Stores an extra copy of data? | Usually no | Yes |
| Has its own update path? | Not necessarily | Yes; must sync when source changes |
| Reduces returned fields? | Yes | Can do so |
| Solves queries by different keys? | Not automatically | Can do so if read model has matching keys/indexes |
| Stale data risk? | Matches source being read | May lag during async sync |
| Cost | Query and result processing | Storage, derived writes, sync, rebuilds, reconciliation |

### When do you need a read-model projection?

If a product listing API needs only 5 fields yet must **filter by category, sort by sales volume, and merge ratings from another service**, a simple query projection on the source collection may fall short. A dedicated read model makes sense when:

- Queries need **different key/sort paths** than the source data.
- Multiple sources must be combined and the API tolerates bounded lag.
- Expensive computations are reused repeatedly.
- Read traffic should be isolated from transactional write load.

However, you must define the **authoritative source**, update mechanism, duplicate/out-of-order event handling, acceptable lag, and rebuild procedure.

**Do not build a separate read model just to replace a simple field projection that already meets your needs.**

## 17. Projection and data security

Selecting the right fields reduces the risk of sending unnecessary sensitive data. However, **field-level selection is not field-level authorization**.

Suppose a customer document:

~~~json
{
  "customerId": "C42",
  "displayName": "An",
  "email": "an@example.invalid",
  "phone": "0900000000",
  "shippingAddresses": [
    {"city": "Da Nang", "details": "Private info"}
  ],
  "riskScore": 0.8,
  "internalSupportNotes": "Not public"
}
~~~

A public profile page only needs:

~~~javascript
db.customers.find(
  { customerId: "C42" },
  {
    _id: 0,
    customerId: 1,
    displayName: 1
  }
);
~~~

In multi-tenant or user-scoped applications, the query must also verify **who is authorized to access the record**, not just which fields are returned.

### Three layers to separate

1. **Authentication:** who is making the request?
2. **Authorization:** is this caller allowed to view this document/field?
3. **Projection:** once access is valid, which fields actually need to be returned?

A query returning `displayName` for a **customer the caller is unauthorized to view** is still an authorization bug, even without returning the phone number.

### Never let clients request arbitrary internal fields

A field-selecting GraphQL/REST API might receive:

~~~text
GET /customers/C42?fields=displayName,riskScore,internalSupportNotes
~~~

If the backend builds a projection straight from `fields` without checking a **permission-aware allowlist**, clients can read unpublished data. Validate field names, permissions, and selection depth/size before constructing the query.

Pseudocode example:

~~~javascript
const publicFields = new Set([
  "customerId",
  "displayName"
]);

function validateRequestedFields(requested) {
  for (const field of requested) {
    if (!publicFields.has(field)) {
      throw new Error("Field not allowed");
    }
  }
}
~~~

In multi-role systems, allowlists must map to specific roles. With nested fields or dynamic expressions, block unauthorized internal paths or aliases.

### DB-level projection does not replace sensitive data masking

One endpoint may retrieve `email` for an authorized user; another may require masked output `a***@example.invalid`. **Masking/redaction** rules can live in the DBMS or backend depending on architecture, provided one authoritative layer enforces the policy reliably.

Do not log full documents for debugging when responses already use projection. Logs, traces, and error dumps can become another data leak channel.

## 18. Projection strategy per screen and API

An e-commerce app has at least three product read paths:

| Read path | Required fields | Fields usually omitted |
| --- | --- | --- |
| **Product listing** | ID, title, price, currency, thumbnail, display status | Long description, all images, audit |
| **Product detail** | ID, title, price, description, images, attributes, display info | Supplier cost, internal notes |
| **Admin edit page** | ID, version, editable fields per role, status | Unrelated personal data, full logs |

A query-shape specification can look like:

~~~yaml
accessPatterns:
  - id: PRODUCT-LIST
    filter: "tenantId + categoryId + status"
    sort: "createdAt DESC, productId DESC"
    pageSize: 20
    projection:
      - productId
      - title
      - priceMinor
      - currency
      - thumbnailUrl

  - id: PRODUCT-DETAIL
    filter: "tenantId + productId"
    projection:
      - productId
      - title
      - priceMinor
      - currency
      - description
      - images
      - attributes

  - id: PRODUCT-ADMIN-EDIT
    filter: "authorized tenant + productId"
    projection:
      - productId
      - title
      - priceMinor
      - currency
      - status
      - revision
~~~

This is an **illustrative access-pattern specification**, not runnable MongoDB configuration. The point is that field selection must flow from **actual usage needs** rather than a habit of always running `SELECT *`.

### Choose minimal yet sufficient fields for the workflow

Fetching fewer fields is not always better. For instance, a conditional update API needs `revision` for optimistic concurrency control:

~~~text
GET product for edit:
  productId, title, priceMinor, revision

PATCH product:
  expectedRevision = revision that was read
~~~

If projection omits `revision` while the backend needs it to prevent concurrent overwrites, the application incurs extra round-trips or breaks correctness. **Required fields** include fields used for validation, authorization, cursors, concurrency, and mapping—not just UI display fields.

## 19. A good projection stays stable across flexible schemas

NoSQL documents can evolve across versions:

~~~json
{
  "schemaVersion": 1,
  "productId": "P1001",
  "name": "Notebook",
  "price": 89000
}
~~~

In a newer schema:

~~~json
{
  "schemaVersion": 2,
  "productId": "P1001",
  "title": "Notebook",
  "priceMinor": 89000,
  "currency": "VND"
}
~~~

A projection asking only for `title` and `priceMinor` will fail to build a complete response for v1 documents.

### Two handling approaches

**Approach A — Migrate source data** to a unified schema, ensuring compatible writers, readers, and indexes.

**Approach B — Compatibility mapping** fetching fields needed across versions and normalizing output:

~~~javascript
db.products.aggregate([
  { $match: { tenantId: "T17" } },
  {
    $project: {
      _id: 0,
      productId: 1,
      title: { $ifNull: ["$title", "$name"] },
      priceMinor: { $ifNull: ["$priceMinor", "$price"] },
      currency: { $ifNull: ["$currency", "VND"] }
    }
  }
]);
~~~

The example assumes **v1 `price` and v2 `priceMinor` represent the same VND unit**. If the legacy schema stored currency in another unit, never merely rename the field; convert values using a verified, reconcilable rule.

### Defaults must have valid business meaning

`$ifNull` helps handle missing fields, yet defaulting `currency` to `VND` is valid only if the domain guarantees legacy data truly used VND. If old records spanned multiple currencies without storing `currency`, a fallback default produces plausible-looking yet wrong data.

Projection does not replace validation, data migration, and schema contracts.

## 20. Common projection anti-patterns

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Always calling `find()` without projection for lists | Large payloads, wasted network and RAM | Select only screen-needed fields |
| Using `SELECT *` on tables with large columns | Transfers unneeded fields and hurts serialization | Select required columns |
| Backend fetches full docs then trims fields | DB → app leg remains heavy | Project at DBMS when supported |
| Using exclusion projection for public APIs | New fields can leak unintentionally | Inclusion allowlist and authorization |
| Assuming projection avoids collection scans | Query still lacks index/partition key | Optimize filter/sort access paths separately |
| Assuming projection always lowers read capacity | False on engines like DynamoDB | Understand engine-specific read billing |
| Placing `$project` before `$sort` and dropping sort keys | Wrong sort or missing data | Keep fields needed by downstream stages |
| Selecting few fields but returning millions of rows | Output remains huge | Paginate, filter, and limit |
| Dropping cursor or revision fields | Forces extra reads or breaks concurrency | Explicitly track non-UI required fields |
| Sending full nested object when one subfield is needed | Large subtrees/arrays still transferred | Dot projection or computed projection |
| Using `HGETALL` on Redis hashes for every request | Returns unwanted fields | Use `HGET`/`HMGET` |
| Calling `GET` on JSON string expecting one field | `GET` returns the entire string | Choose suitable data structure/JSON path |
| Adding every field into a covering index | Index bloats and slows writes | Evaluate whole workload and real impact |
| Letting clients supply unchecked projections | Leaks sensitive fields, abnormal queries | Allowlist and enforce role limits |
| Projecting new schema fields while old docs lack them | Broken or incomplete responses | Compatibility mapping/migration |
| Overusing computed projections for financial logic | Rules and rounding split across layers | Keep authoritative calculations centralized and precise |
| Creating a materialized read model just to omit 2 fields | Unnecessary sync overhead | Start with query projection |

## 21. Practice exercises

### Exercise 1 — Product card projection

Given document:

~~~json
{
  "productId": "P77",
  "tenantId": "T17",
  "title": "Backpack",
  "priceMinor": 350000,
  "currency": "VND",
  "thumbnailUrl": "bag-thumb.jpg",
  "description": "A very long product description...",
  "images": ["bag-1.jpg", "bag-2.jpg"],
  "supplierCostMinor": 270000
}
~~~

Write a MongoDB `find` query returning only `productId`, `title`, `priceMinor`, `currency`, and `thumbnailUrl`, excluding `_id`. Why should `supplierCostMinor` not be fetched?

**Hint:** use inclusion projection with `_id: 0`. Supplier cost does not serve public screens and may be internal data.

### Exercise 2 — Comparing filter vs projection

Two queries:

~~~javascript
// A
db.products.find(
  { categoryId: "books" },
  { title: 1, priceMinor: 1, _id: 0 }
);

// B
db.products.find(
  { priceMinor: { $lt: 100000 } },
  { title: 1, priceMinor: 1, _id: 0 }
);
~~~

They share the same projection, yet do they necessarily share the same access path and execution cost?

**Hint:** no. Filters, indexes, and selectivity can differ. Projection only controls output fields.

### Exercise 3 — Image array

A document has 200 elements in `images`, each with `url`, `width`, `height`, and `metadata`. The screen displays only the first 3 URLs.

Explain why `"images.url": 1` alone is insufficient, then propose an aggregation using `$slice` and `$map` to return only the URLs of at most 3 elements.

**Hint:** selecting a field inside elements differs from capping element count.

### Exercise 4 — MongoDB and `_id`

A query expected to be a covered query still shows a document fetch stage in `explain`. The query selects `title` and `priceMinor` without specifying `_id: 0`, and the index does not include `_id`. How could these be related?

**Hint:** `_id` is returned by default; if absent from the index, it can prevent index coverage. Inspect the full query plan.

### Exercise 5 — Calculating payload savings from projection

An API returns 100 documents/page, each full document 12 KiB. After projection, each is 1.5 KiB/document. Load is 80 page fetches/second. Calculate:

1. Output size per page before/after.
2. Output size per second before/after.
3. Percentage payload reduction.
4. Why those numbers alone do not prove query latency drops proportionally?

**Hint:** before 1,200 KiB/page, after 150 KiB/page; 87.5% payload reduction under assumptions. Filter/index/I/O work may stay the same.

### Exercise 6 — Redis hash vs JSON string

A product cache stores a 20-field JSON object as a Redis string. An API only needs price and currency. To shrink Redis → application traffic, what approaches can be considered? Why does mapping only in the backend fail that goal?

**Hint:** Redis hash + `HMGET`, a separate summary key, or JSON path access if deployed. String `GET` returns the full payload.

### Exercise 7 — DynamoDB and RCU

A DynamoDB item is large; a `GetItem` call uses `ProjectionExpression` returning two attributes. Can you claim read capacity drops proportionally to returned bytes?

**Hint:** no. Distinguish response payload size from how item reads are metered.

### Exercise 8 — Placing `$project`

Given pipeline:

~~~javascript
[
  { $match: { tenantId: "T17" } },
  { $project: { _id: 0, orderId: 1, totalMinor: 1 } },
  { $sort: { createdAt: -1 } },
  { $limit: 20 }
]
~~~

Analyze why the pipeline fails to express "20 newest orders," then fix the stage order or field list.

**Hint:** `$project` drops `createdAt` before `$sort`. Sort and limit before dropping unneeded fields.

### Exercise 9 — Preventing internal field leaks

An API lets clients pass `fields=title,priceMinor,supplierCostMinor`. Why is passing this list directly as a MongoDB projection dangerous? Write allowlist rules for two roles: `CUSTOMER` and `CATALOG_ADMIN`.

**Hint:** enforce role-based allowlists; even for allowed fields, verify document/tenant access permissions.

### Exercise 10 — When is a read model needed?

A screen needs the top 20 best-selling products per category, combining name and price from the Product service with sales volume from the Order service. Is a simple projection on the `products` collection enough?

**Hint:** not necessarily. Best-seller ordering and aggregated metrics may require a derived read model/projection or separate aggregation query; evaluate freshness and sync cost.

## 22. Application implementation guide

A short checklist before adding projection to an endpoint:

### Step 1 — Define the response contract

Example:

~~~json
{
  "productId": "P1001",
  "title": "Hardcover Notebook",
  "priceMinor": 89000,
  "currency": "VND",
  "thumbnailUrl": "thumb.jpg"
}
~~~

Document required fields, optional fields, currency units, and access rules. Never expose the raw DBMS document directly as the API contract.

### Step 2 — Identify fields needed for internal processing

Beyond public fields, you may also need:

~~~text
createdAt + productId → build cursor
revision             → optimistic concurrency
tenantId             → verify scope per design
schemaVersion        → v1/v2 mapping
~~~

Not every field the backend fetches needs to be forwarded to the client.

### Step 3 — Specify the exact projection in the query

With MongoDB:

~~~javascript
const cursor = db.collection("products").find(
  {
    tenantId: "T17",
    categoryId: "stationery",
    status: "ACTIVE"
  },
  {
    projection: {
      _id: 0,
      productId: 1,
      title: 1,
      priceMinor: 1,
      currency: 1,
      thumbnailUrl: 1,
      createdAt: 1
    }
  }
).sort({ createdAt: -1, productId: -1 }).limit(20);

const rows = await cursor.toArray();
~~~

The backend uses `createdAt` and `productId` to construct the cursor, then passes rows through a DTO serializer exposing only the five public fields.

### Step 4 — Verify filter, sort, index, and pagination independently

Projection does not fix an unindexed access pattern or huge offset skips. Evaluate `tenantId + categoryId + status`, `createdAt/productId` ordering, and page depth on realistic data.

### Step 5 — Measure before/after

Collect:

~~~text
Before:
  query latency p95
  DB response bytes/request
  backend memory at peak
  documents examined
  index keys examined

After:
  same metrics for same workload

Notes:
  dataset size
  index definitions
  query filter/sort
  client/driver version
  cache warm/cold state
~~~

If returned bytes drop while query latency remains slow, investigate filters, sorting, hot partitions, and index selectivity. Do not randomly expand projections just to tweak unrelated metrics.

## 23. Summary

**Projection** is selecting or shaping the needed fields in query results. Used properly, it reduces **DBMS → application bandwidth**, deserialization overhead, backend memory, and DTO mapping work; paired with suitable indexes, it can also enable **covered queries**.

To apply projection effectively in NoSQL, remember:

1. **Projection differs from filter/sort/pagination.** It defines returned fields, not how documents are located.
2. **Select fields at the DBMS when possible.** Trimming fields after pulling full documents to the backend does not shrink DB → application payload.
3. **Read each engine's semantics carefully:** MongoDB `find`/`$project`, Redis `HMGET`, DynamoDB `ProjectionExpression`, and Cassandra column `SELECT` carry different constraints and costs.
4. **Never assume I/O or RCU drops automatically.** Projection shrinks output data; fewer fetched documents or lower read billing depends on storage engine, indexes, and DBMS mechanics.
5. **Projection and indexes complement each other.** Covered queries can skip source fetches, yet wide indexes raise write and storage costs.
6. **Keep every field the application needs.** Cursors, revisions, tenant scope, schema versions, or validation may require fields hidden from the UI.
7. **Never treat projection as authorization.** APIs must check resource permissions and allowlist exposed fields; inclusion is safer than exclusion for sensitive data.
8. **Distinguish query projection from read-model projection.** One selects fields at read time; the other materializes and maintains derived data for access patterns.

**Practical rule:** *return only the data needed, at the right boundary and permission scope, while measuring both transferred bytes and data-lookup cost.* That is how projection keeps NoSQL queries lean without sacrificing application correctness.
