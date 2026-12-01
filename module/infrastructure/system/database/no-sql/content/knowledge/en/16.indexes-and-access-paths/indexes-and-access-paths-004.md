# Indexes for Nested Fields and Collection Elements

In NoSQL databases, records do not only hold scalar fields like `id`, `name`, or `price`. Documents can contain **embedded objects**, **arrays of values**, and **arrays of objects**; wide-column databases can store `list`, `set`, or `map` columns; search engines can index individual elements inside document arrays. These structures allow modeling data closely to the domain, yet **fast reads on a subfield or a collection element** must be designed deliberately.

For example, an e-commerce site needs to answer:

- Which products have `attributes.color = "black"`?
- Which products carry the `"bluetooth"` tag?
- Which products have **a single variant** that is both black and has at least 3 items in stock?
- Which orders contain a line item with a given SKU?
- Which documents have at least one shipping address in a given city?
- Which records have a specific key inside `metadata`, when key names can vary?

Indexing nested structures can dramatically shorten searches, yet it can also easily produce **semantically wrong results**, bloated index entry counts, or high write costs if you do not understand how the database "unrolls" elements into index keys.

This lesson belongs to the **Indexes and Access Paths** chapter. It uses MongoDB as the primary example for dotted-path, multikey, `$elemMatch`, compound, and wildcard indexes, and then contrasts with DynamoDB, Cassandra/ScyllaDB, Elasticsearch/OpenSearch, and Redis with search modules. Exact capabilities depend on product, version, configuration, and topology; syntax from one system does not automatically apply to another.

## 1. What Are "Nested Fields" and "Collection Elements"?

Distinguish the common data shapes:

| Data shape | Example | Question type |
|---|---|---|
| Scalar field | `priceMinor: 2999` | Value equals / falls within range |
| Embedded object | `attributes.color: "black"` | Search by a nested field |
| Scalar array | `tags: ["mouse","wireless"]` | Does it contain element `"wireless"`? |
| Object array | `variants: [{sku,color,stock},...]` | Is there **one** variant satisfying multiple criteria? |
| Nested arrays | `groups: [{members:[...]}]` | How do elements across multiple levels relate? |
| Map/dictionary | `metadata: {"feature.bluetooth": true}` | Dynamic keys / dynamic values? |
| Set/list in wide-column | `labels set<text>` | Does the collection contain a value? |
| Collection of documents (DB level) | `products`, `orders` | Find records via collection indexes |

The word "collection" in this lesson primarily refers to a **collection of elements stored inside a field**, such as an array, list, set, or map. That is distinct from a **MongoDB collection**, which is a set of documents. An index on `products.tags` is defined on the `products` collection, while the indexed values are the **elements inside the `tags` array**.

### 1.1. Sample Record

Consider a product with nested attributes:

~~~javascript
{
  _id: "p100",
  tenantId: "t01",
  name: "Wireless Mouse",
  status: "ACTIVE",
  priceMinor: 2999,
  attributes: {
    color: "black",
    dimensions: {
      widthMm: 62,
      heightMm: 38
    },
    warrantyMonths: 24
  },
  tags: ["wireless", "mouse", "bluetooth"],
  variants: [
    { sku: "MOUSE-BLACK", color: "black", stock: 8 },
    { sku: "MOUSE-WHITE", color: "white", stock: 0 }
  ],
  metadata: {
    sellerRegion: "VN",
    energyRating: "A"
  }
}
~~~

Different query types require different indexes. An index on `attributes.color` does not automatically help search `variants.color`. An index on `tags` does not automatically help query `tags.length` or evaluate complex intersections between two arrays.

## 2. Why Are Indexes on Nested Fields Useful?

Without a suitable index, the database may have to read many documents and evaluate predicates inside each record. With an index, the engine can look up sorted/indexed keys, retrieve candidate documents, and verify remaining predicates.

Illustration:

~~~text
Without index:
  Query color="black"
       |
       v
  Read many product documents
       |
       v
  Inspect attributes.color on each document

With index:
  Query color="black"
       |
       v
  Index key "black" -> document references
       |
       v
  Fetch documents/needed fields and verify predicates
~~~

An index is a **secondary access path**, not a full copy of all query logic. An index can reduce documents examined yet still require a `FETCH` to verify remaining predicates or return non-indexed fields. For array fields, one document often generates **many index entries**: this helps membership queries while increasing index size and update cost.

## 3. Preparing a Practice MongoDB Dataset

The example below is for a dedicated test database; never run broad write/delete commands on production.

~~~javascript
use nosql_nested_index_lab

db.products.insertMany([
  {
    _id: "p100",
    tenantId: "t01",
    name: "Wireless Mouse",
    status: "ACTIVE",
    priceMinor: 2999,
    attributes: {
      color: "black",
      dimensions: { widthMm: 62, heightMm: 38 }
    },
    tags: ["wireless", "mouse", "bluetooth"],
    variants: [
      { sku: "MOUSE-B", color: "black", stock: 8 },
      { sku: "MOUSE-W", color: "white", stock: 0 }
    ],
    metadata: { sellerRegion: "VN", energyRating: "A" }
  },
  {
    _id: "p101",
    tenantId: "t01",
    name: "Desk Lamp",
    status: "ACTIVE",
    priceMinor: 4599,
    attributes: {
      color: "white",
      dimensions: { widthMm: 140, heightMm: 360 }
    },
    tags: ["desk", "lamp"],
    variants: [
      { sku: "LAMP-B", color: "black", stock: 0 },
      { sku: "LAMP-W", color: "white", stock: 5 }
    ],
    metadata: { sellerRegion: "SG", energyRating: "B" }
  },
  {
    _id: "p102",
    tenantId: "t02",
    name: "Travel Keyboard",
    status: "INACTIVE",
    priceMinor: 7999,
    attributes: {
      color: "black",
      dimensions: { widthMm: 280, heightMm: 20 }
    },
    tags: ["wireless", "keyboard"],
    variants: [
      { sku: "KEY-B", color: "black", stock: 3 }
    ],
    metadata: { sellerRegion: "VN" }
  }
]);
~~~

In the following sections, `tenantId` represents a business boundary: the application must authenticate the tenant and enforce scope on every query. An index is not an authorization mechanism; a query missing tenant scope can still return unauthorized records if the application omits checks.

## 4. Indexing Nested Fields with Dotted Paths

MongoDB lets you index subfields using **dot notation**:

~~~javascript
db.products.createIndex(
  { "attributes.color": 1 },
  { name: "ix_attributes_color" }
);
~~~

Corresponding query:

~~~javascript
db.products.find(
  { "attributes.color": "black" },
  { name: 1, "attributes.color": 1 }
);
~~~

The dot in `"attributes.color"` traverses into the `attributes` object to reach `color` along that path. This differs from indexing the entire `attributes` object.

### 4.1. Indexing an Entire Embedded Object Differs from Indexing a Subfield

MongoDB can index an embedded document using whole-object comparison semantics, yet:

~~~javascript
db.products.createIndex({ attributes: 1 });
~~~

should not be treated as a general substitute for:

~~~javascript
db.products.createIndex({ "attributes.color": 1 });
~~~

When an application mainly filters by color, a **field-path** index aligns much better with the access path. Whole-object comparisons depend on the structure and field order of the embedded document; applications should not rely on whole-object equality when they only need to query one subfield.

### 4.2. Indexing Across Multiple Nesting Levels

~~~javascript
db.products.createIndex({
  "attributes.dimensions.widthMm": 1
});

db.products.find({
  "attributes.dimensions.widthMm": { $gte: 100 }
});
~~~

Mental model: pick a **stable access path from the root document to the filtered value**. If queries frequently combine width and tenant, a compound index may suit better than two separate single-field indexes.

## 5. Compound Indexes on Tenant and Nested Fields

In multi-tenant systems, most queries look like:

~~~javascript
db.products.find({
  tenantId: "t01",
  status: "ACTIVE",
  "attributes.color": "black"
});
~~~

An index matching the access pattern:

~~~javascript
db.products.createIndex(
  {
    tenantId: 1,
    status: 1,
    "attributes.color": 1
  },
  { name: "ix_tenant_status_color" }
);
~~~

Reading the index key structure:

~~~text
tenantId → status → attributes.color → document reference
~~~

Equality conditions on `tenantId` and `status` narrow the scope before matching color. Still, there is no rule that cramming the most fields into a compound index is best. Field order must reflect frequent queries, equality/range/sort predicates, selectivity, prefix reuse, index size, and write cost.

An index on `tenantId, status, attributes.color` fits queries specifying all three fields, yet may be ineffective for a query using only `attributes.color` without a tenant. If the application forbids cross-tenant queries, that trade-off is reasonable.

## 6. Indexing Array Elements: Multikey Indexes

A document may contain:

~~~json
{
  "_id": "p100",
  "tags": ["wireless", "mouse", "bluetooth"]
}
~~~

When creating an index:

~~~javascript
db.products.createIndex(
  { tags: 1 },
  { name: "ix_tags" }
);
~~~

MongoDB automatically treats the index as a **multikey index** when the indexed field holds an array. Each array element can produce index entries pointing to the document.

Conceptual diagram:

~~~text
Document p100:
  tags = [wireless, mouse, bluetooth]

Multikey index:
  bluetooth  -> p100
  mouse      -> p100
  wireless   -> p100

Document p102:
  tags = [wireless, keyboard]

Multikey index:
  keyboard   -> p102
  wireless   -> p102
~~~

This is a mental model, not a byte-level B-tree diagram or a full account of deduplication rules. The core idea: **a single document can generate multiple index keys** when a field is an array.

Membership query:

~~~javascript
db.products.find({
  tags: "wireless"
});
~~~

This query selects documents whose `tags` array contains `"wireless"`. An index on `tags` can locate matches faster than scanning the entire collection, depending on selectivity and the query plan.

## 7. Array Queries: Equality, $in, $all, and $elemMatch

Similar-looking expressions can return different result sets:

~~~javascript
// Contains at least one tag equal to "wireless".
db.products.find({ tags: "wireless" });

// Contains at least one tag from the list.
db.products.find({
  tags: { $in: ["wireless", "bluetooth"] }
});

// Contains both tags, not necessarily in any fixed position.
db.products.find({
  tags: { $all: ["wireless", "bluetooth"] }
});

// Contains a single tag element satisfying all conditions inside elemMatch.
db.products.find({
  tags: {
    $elemMatch: {
      $regex: "^wire",
      $options: "i"
    }
  }
});
~~~

For scalar arrays, `$elemMatch` is especially useful when a single element must satisfy multiple conditions simultaneously; for regex queries, index usability also depends on the regex pattern, collation, and data. Never infer from "an index exists" that every regex will be fast.

### 7.1. $all Does Not Mean the Same Element

`$all` checks that a set of values appears anywhere in the array. It does not mean one element holds multiple attributes simultaneously. For object arrays, if predicates must apply to **the same sub-object**, you need `$elemMatch` as shown next.

### 7.2. Array Membership vs Whole-Array Equality

Example:

~~~javascript
// Element "wireless" belongs to the array.
db.products.find({ tags: "wireless" });

// Document whose entire array equals the exact given order and values.
db.products.find({
  tags: ["wireless", "mouse", "bluetooth"]
});
~~~

These two queries have different meanings. A multikey index on `tags` optimizes many membership predicates; whole-array equality may still require a `FETCH` to verify full array structure and element order rather than relying on a single entry.

## 8. Object Arrays and the "Cross-Element Match" Bug

This is the most important point in the lesson.

Product `p101` has two variants:

~~~javascript
variants: [
  { sku: "LAMP-B", color: "black", stock: 0 },
  { sku: "LAMP-W", color: "white", stock: 5 }
]
~~~

Requirement: find products having **one black variant with stock at least 3**.

If you write two independent dotted conditions:

~~~javascript
db.products.find({
  "variants.color": "black",
  "variants.stock": { $gte: 3 }
});
~~~

then `p101` matches: the first element has `color: "black"`, and the second element has `stock: 5`. No **single** variant satisfies both. That is a wrong result if the storefront interprets it as the black variant being in stock.

The query matching intent:

~~~javascript
db.products.find({
  variants: {
    $elemMatch: {
      color: "black",
      stock: { $gte: 3 }
    }
  }
});
~~~

`$elemMatch` binds predicates to **the same object-array element**.

| Query | p100 | p101 | p102 |
|---|---|---|---|
| Black color in one element, stock ≥ 3 in any element | Yes | Yes | Yes |
| Same variant with black color **and** stock ≥ 3 | Yes | No | Yes |

In a multi-tenant app reading `t01`'s data, also include `tenantId: "t01"`; then `p102` (in `t02`) is properly excluded.

## 9. Creating Multikey Indexes on Attributes Inside Object Arrays

To find variants by color:

~~~javascript
db.products.createIndex(
  { "variants.color": 1 },
  { name: "ix_variant_color" }
);
~~~

To query by both color and stock:

~~~javascript
db.products.createIndex(
  {
    "variants.color": 1,
    "variants.stock": 1
  },
  { name: "ix_variant_color_stock" }
);
~~~

Because the values live inside the `variants` array, the index becomes a compound multikey index. Using `$elemMatch` with same-element conditions not only makes business semantics right, but in appropriate cases also lets the planner **combine index bounds** for fields originating from the same array path.

Example:

~~~javascript
db.products.find({
  variants: {
    $elemMatch: {
      color: "black",
      stock: { $gte: 3 }
    }
  }
}).explain("executionStats");
~~~

When inspecting `explain`, verify which index was chosen, total keys/docs examined, and the `FETCH` stage. Never assume from the index name alone that every predicate was evaluated entirely inside the index.

### 9.1. Compound Multikey Indexes Have Important Constraints

MongoDB restricts **multiple independent array fields within the same compound multikey index**. For example, if a document contains both:

~~~javascript
{
  tags: ["wireless", "mouse"],
  regions: ["VN", "SG"]
}
~~~

you cannot assume you can create and maintain a compound index `{tags: 1, regions: 1}` when both fields are arrays in the same document. MongoDB versions enforce compound multikey limits on the number of array paths; review the exact rules before designing. Conversely, multiple subfields coming from **the same array of objects**—such as `variants.color` and `variants.stock`—are a distinct case that should be verified with actual indexes and `explain`.

You cannot optimize every "has tag X and region Y" filter simply by throwing all array fields into one compound index. You may need to pick one leading index, adjust the data model, or materialize a specialized projection for common queries.

## 10. Preserving Relationships Between Subfields in One Element

Consider an order:

~~~javascript
{
  _id: "o500",
  tenantId: "t01",
  items: [
    { sku: "SKU-A", quantity: 1, unitPriceMinor: 2999 },
    { sku: "SKU-B", quantity: 5, unitPriceMinor: 499 }
  ]
}
~~~

Requirement: find orders containing an `SKU-A` line item with quantity at least 3.

Semantically wrong:

~~~javascript
db.orders.find({
  "items.sku": "SKU-A",
  "items.quantity": { $gte: 3 }
});
~~~

This matches `o500` because `SKU-A` is in the first element and `quantity: 5` is in the second.

Correct:

~~~javascript
db.orders.find({
  tenantId: "t01",
  items: {
    $elemMatch: {
      sku: "SKU-A",
      quantity: { $gte: 3 }
    }
  }
});
~~~

Suggested index if this is a frequent access pattern:

~~~javascript
db.orders.createIndex(
  {
    tenantId: 1,
    "items.sku": 1,
    "items.quantity": 1
  },
  { name: "ix_tenant_item_sku_quantity" }
);
~~~

Note: correct `$elemMatch` results do not mean every predicate is resolved purely inside the index. When returning line-item details, the database may still need to fetch the source document.

## 11. Scalar Arrays With Multiple Range Conditions

A document contains:

~~~javascript
{
  _id: "sensor-1",
  measurements: [2, 9, 20]
}
~~~

To require a **single measurement value** between 5 and 10:

~~~javascript
db.sensors.find({
  measurements: {
    $elemMatch: {
      $gte: 5,
      $lte: 10
    }
  }
});
~~~

If you instead write:

~~~javascript
db.sensors.find({
  measurements: {
    $gte: 5,
    $lte: 10
  }
});
~~~

on an array field, the conditions can be satisfied by different elements: 20 satisfies `>= 5` and 2 satisfies `<= 10`, even though this example happens to contain 9. On other data such as `[2, 20]`, the query without `$elemMatch` will falsely match even though no element lies in `[5, 10]`.

A multikey index on `measurements` can support range membership; with `$elemMatch`, the planner gains information to combine bounds properly. That is why **correct semantics and index strategy must be designed together**.

## 12. Unique Multikey Indexes Do Not Enforce Uniqueness Within One Document

Suppose you want no two products to share the same variant SKU across product documents:

~~~javascript
db.products.createIndex(
  { "variants.sku": 1 },
  { unique: true, name: "uq_variant_sku" }
);
~~~

Under valid index conditions, a unique multikey index prevents **two different documents** from producing the same indexed key. However, never assume it automatically blocks two elements with duplicate SKUs **inside the same document**. In MongoDB, multikey uniqueness does not act as a uniqueness constraint across elements within a single document.

For example, a product could still contain:

~~~javascript
variants: [
  { sku: "MOUSE-B", color: "black" },
  { sku: "MOUSE-B", color: "black" }
]
~~~

Enforce this via application validation, suitable document schema validation, or a model that promotes variants into standalone entities with their own keys. If per-variant uniqueness is a critical invariant, define how atomic updates enforce it rather than relying solely on a unique multikey index.

Furthermore, a unique index only on `variants.sku` applies collection-wide, which may be wrong if SKUs are only unique **per tenant**. In that case, evaluate an index including `tenantId` and how it interacts with multikey rules under your real data model.

## 13. Partial Indexes for Nested Fields

If queries only look up `ACTIVE` products, you can reduce index entries using a **partial index**:

~~~javascript
db.products.createIndex(
  {
    tenantId: 1,
    "attributes.color": 1
  },
  {
    name: "ix_active_color",
    partialFilterExpression: {
      status: "ACTIVE"
    }
  }
);
~~~

The index only includes documents matching the partial filter expression. Queries should state that condition explicitly:

~~~javascript
db.products.find({
  tenantId: "t01",
  status: "ACTIVE",
  "attributes.color": "black"
});
~~~

For queries omitting `status: "ACTIVE"`, the planner cannot safely use the partial index if doing so would omit valid documents. Query predicates must imply the partial filter so no out-of-scope documents are missed.

When a document transitions `ACTIVE → INACTIVE` or back, index entries are added or removed accordingly. Partial indexes help certain read/write workloads, yet require designers to be explicit about **which states may appear in results**.

### 13.1. Partial Indexes vs Sparse Indexes

A **sparse index** focuses on field presence and follows specific rules around missing and `null` values. A **partial index** uses a more flexible filter expression to decide which documents are indexed. The two are not equivalent, especially around `null`, `ACTIVE` statuses, array fields, and unique constraints.

Do not assume `sparse` "skips all nulls" without verifying product semantics. Write fixtures covering missing fields, explicit `null`, empty arrays, and populated arrays, and verify query/index behavior.

## 14. Wildcard Indexes for Dynamic Schemas

Some applications let product attributes vary by category:

~~~javascript
{
  _id: "p300",
  tenantId: "t01",
  attributes: {
    screenSizeInch: 14,
    memoryGb: 16,
    keyboardLayout: "US"
  }
}

{
  _id: "p301",
  tenantId: "t01",
  attributes: {
    material: "cotton",
    size: "M",
    organic: true
  }
}
~~~

If field names expand frequently across categories or user input, creating a separate index for every `attributes.X` can be impractical. MongoDB supports **wildcard indexes**:

~~~javascript
db.products.createIndex(
  { "attributes.$**": 1 },
  { name: "ix_attributes_wildcard" }
);
~~~

This supports queries across many paths within the `attributes` subtree without building a dedicated B-tree index per path.

Examples:

~~~javascript
db.products.find({
  "attributes.memoryGb": { $gte: 16 }
});

db.products.find({
  "attributes.material": "cotton"
});
~~~

**Trade-offs:** wildcard indexes can grow large, especially when documents hold many dynamic fields or arrays. Nor do they match specialized indexes across every kind of compound filter, sort, covering query, or multi-predicate workload.

Once an attribute becomes a high-traffic filter, measure the index/query plan and consider a dedicated index rather than expecting a wildcard index to solve everything.

## 15. Dynamic Keys in Maps: Keeping Key vs Value Distinct

In NoSQL, a map might look like:

~~~javascript
metadata: {
  sellerRegion: "VN",
  energyRating: "A",
  stockSource: "warehouse"
}
~~~

If key names are stable, indexing `metadata.sellerRegion` directly is clearest. If keys are truly dynamic, a wildcard index or a different key–value representation may fit better.

However, a string key containing dots or special characters can be hard to distinguish from dot-paths in queries, depending on the system and version. Do not rely on dotted-path access when key names come from user input and may contain dots. MongoDB offers specialized literal-field access operators in appropriate versions; check version-specific documentation or normalize key names before writing.

When you need to find all records containing arbitrary key/value pairs, a **row-per-attribute projection** can be an option:

~~~text
product_attribute_index
  (tenantId=t01, key=material, value=cotton) -> productId p301
  (tenantId=t01, key=memoryGb, value=16) -> productId p300
~~~

This is an **application-managed inverted index**, trading off updates/rebuilds on the projection whenever product attributes change.

## 16. Nested Objects and Embedded Collections: Which Fields Should Be Indexed?

Choose based on business questions rather than "one index per field."

| Query | Suggested starting index to measure | Notes |
|---|---|---|
| Product by tenant, color | `tenantId, attributes.color` | Equality and selectivity |
| Product with tag `bluetooth` | `tenantId, tags` | Multikey; very common tags have low selectivity |
| Product with variant SKU | `tenantId, variants.sku` | Object array; index entries scale with variants |
| Product with a black variant stock ≥ 3 | `tenantId, variants.color, variants.stock` | `$elemMatch` for same-element semantics |
| Order containing `SKU-A` | `tenantId, items.sku` | Returns orders; may need `FETCH` |
| Product with arbitrary dynamic attribute | `attributes.$**` | Monitor index size and query mix |
| ACTIVE product with color X | Partial index `tenantId, color` for ACTIVE | Safe only when queries include the partial filter |
| Sort by price after attribute filter | Compound index tailored to access pattern | Measure sort/index behavior, especially with multikey |

No single index wins every query. Creating many overlapping indexes inflates storage, memory, write amplification, and build/rebuild time. Identify critical read paths, measure, and expand selectively.

## 17. Selectivity and Array Size

An index only helps effectively when it shrinks the data scanned or supports sorting. If nearly every product carries the `"sale"` tag, an index on `tags` returns too many document references, and the planner may rightly prefer a scan.

Conversely, a rare tag like `"braille-keyboard"` selects very few documents.

Hypothetical example:

| Attribute | Share of documents matching | Implication |
|---|---|---|
| `tags: "sale"` | 85% | Low-selectivity membership index |
| `tags: "bluetooth"` | 15% | Potentially useful |
| `tags: "rare-feature"` | 0.01% | Highly selective |
| `attributes.color: "black"` | 35% | May need pairing with tenant/status |
| `variants.sku: "MOUSE-B"` | ~1 product | Relatively specific lookup |

These are illustrative numbers; always measure actual distributions. With long arrays, **index entry fan-out** grows: a document with 3 tags produces far fewer entries than one with 5,000 tags. That impacts update cost, inserts, storage, and sometimes engine document/index-key limits.

A rough estimation model:

\[
\text{Index entries} \approx \sum_{d \in \text{documents}} \text{number of indexed values in } d
\]

This formula only illustrates growth direction: real indexes have deduplication, sparse/partial rules, encoding, and structural overhead. Never use it to predict exact storage bytes.

## 18. Compound Multikey, Sorting, and Coverage Limits

A query may filter by tags and sort by price:

~~~javascript
db.products.find({
  tenantId: "t01",
  tags: "wireless"
}).sort({
  priceMinor: 1,
  _id: 1
}).limit(20);
~~~

Potential index:

~~~javascript
db.products.createIndex(
  {
    tenantId: 1,
    tags: 1,
    priceMinor: 1,
    _id: 1
  },
  { name: "ix_tenant_tag_price" }
);
~~~

Yet do not assume this index always eliminates every sort stage or enables a covered query. With multikey indexes, index-assisted sorting and covering projections face specific restrictions—especially when queries or projections access array fields or require `$elemMatch`.

Questions to check via `explain`:

1. Which `IXSCAN` does the planner choose?
2. Is there a `FETCH` stage checking source documents?
3. Is there an in-memory `SORT` stage consuming memory?
4. Are `totalKeysExamined` much higher than `nReturned`?
5. Do index bounds combine same-element predicates properly?
6. Is the index still helpful when the tag is very common?

The goal is **returning accurate results at acceptable cost**, not forcing every query to be index-only.

## 19. Index Intersection Does Not Replace Query Design

Suppose there are two single-field indexes:

~~~javascript
db.products.createIndex({ tenantId: 1 });
db.products.createIndex({ tags: 1 });
~~~

The engine may consider multiple paths, including index intersection in certain cases; however, never assume intersecting two indexes outperforms a compound index:

~~~javascript
db.products.createIndex({ tenantId: 1, tags: 1 });
~~~

Similarly, having separate indexes on `variants.color` and `variants.stock` does not prove a query is optimized for **the same element**. Correctness is governed by `$elemMatch` semantics; cost is governed by compound bounds, the chosen plan, and data distribution.

## 20. How Array Updates Increase Index Cost

When adding or removing elements in an indexed array, the database must ensure indexed values reflect the document's new state.

Examples:

~~~javascript
db.products.updateOne(
  { _id: "p100", tenantId: "t01" },
  { $addToSet: { tags: "ergonomic" } }
);

db.products.updateOne(
  { _id: "p100", tenantId: "t01" },
  { $pull: { tags: "mouse" } }
);
~~~

The index on `tags` must be updated as data changes. If an index includes `tenantId, tags, status`, changing `status` can also require updating all related index entries.

For arrays of objects:

~~~javascript
db.products.updateOne(
  { _id: "p100", tenantId: "t01" },
  {
    $set: { "variants.$[v].stock": 7 }
  },
  {
    arrayFilters: [
      { "v.sku": "MOUSE-B" }
    ]
  }
);
~~~

Indexed fields such as `variants.stock` or compound multikey entries must reflect the update. A product containing thousands of variants can create a hot document and heavy index maintenance. Never embed unbounded arrays—like a user's complete clickstream history—into a single document and add multiple multikey indexes on top.

### 20.1. Aggregate Boundaries and Splitting Collections

If each Product has 2–10 variants, embedding fits well for reading the entire product in one shot. If each Product has hundreds of thousands of offers/availability records, splitting into a separate `product_variants` collection can help:

- Index cleanly by `tenantId, sku, stock`.
- Update individual variants independently instead of contending on a parent document.
- Paginate and bound element-level queries.
- Manage variant lifecycles and indexes separately.

Trade-off: reading a full product plus variants may need two queries or an aggregation; invariants spanning Product and Variant may need transactions or consistency workflows. Do not split solely to get an index; weigh **write paths, atomicity boundaries, and primary queries**.

## 21. Indexing Deeply Nested Arrays

Example:

~~~javascript
{
  _id: "course-1",
  groups: [
    {
      groupId: "g1",
      members: [
        { userId: "u1", role: "mentor" },
        { userId: "u2", role: "learner" }
      ]
    },
    {
      groupId: "g2",
      members: [
        { userId: "u3", role: "mentor" }
      ]
    }
  ]
}
~~~

Asking "is `u2` present in any group?" differs from asking "does **group `g1`** contain `u2` with role `learner`?" With nested arrays, place `$elemMatch` at the exact nesting levels needed to bind predicates to **the same group** and **the same member**.

Illustrative query:

~~~javascript
db.courses.find({
  groups: {
    $elemMatch: {
      groupId: "g1",
      members: {
        $elemMatch: {
          userId: "u2",
          role: "learner"
        }
      }
    }
  }
});
~~~

An index on a path like `groups.members.userId` can exist under suitable versions and constraints, yet deeper array nesting requires even closer inspection of multikey limits, index bounds, and query plans. Never assume arbitrary predicates across nested arrays are served directly by a single compound index.

If the business frequently queries group members independently, a dedicated `group_memberships` collection keyed by `(courseId, groupId, userId)` often gives simpler access paths and clearer uniqueness enforcement.

## 22. DynamoDB: Nested Attributes Do Not Automatically Become Index Keys

DynamoDB supports items containing `Map` and `List` attributes. However, base primary keys and **GSI/LSI key attributes** have type and schema constraints different from MongoDB's automatic indexing of arbitrary nested paths.

Example item:

~~~json
{
  "PK": "TENANT#t01",
  "SK": "PRODUCT#p100",
  "attributes": {
    "color": "black",
    "warrantyMonths": 24
  },
  "tags": ["wireless", "mouse"]
}
~~~

If the access pattern is "get product p100 for tenant," the primary key serves it well. If it is "find all black products in a tenant," having `attributes.color` inside a `Map` **does not automatically create an index by color**.

A `FilterExpression` can filter items after reading via Query or Scan, but does not eliminate non-matching items from read consumption prior to filtering. Never mistake filtering over a List/Map for an index lookup.

### 22.1. Materializing Indexed Fields into Scalar Keys

One approach:

~~~json
{
  "PK": "TENANT#t01",
  "SK": "PRODUCT#p100",
  "attributes": {
    "color": "black"
  },
  "colorLookup": "TENANT#t01#COLOR#black",
  "productId": "p100"
}
~~~

Project a scalar key attribute for a GSI when schema and requirements warrant it. The GSI must be designed around an explicit key access pattern, with its own write/storage cost and freshness profile—not treated as ad-hoc Map traversal.

### 22.2. Multi-Valued Membership: Inverted-Index Items

To find all products with tag `"wireless"`, you can maintain dedicated lookup items:

~~~text
PK=TAG#t01#wireless   SK=PRODUCT#p100
PK=TAG#t01#mouse      SK=PRODUCT#p100
PK=TAG#t01#wireless   SK=PRODUCT#p102
~~~

Querying by the tag partition key returns product IDs, followed by fetching product details. You must handle tag additions/deletions, eventual consistency, idempotency, and projection recovery. This pattern resembles an **application-managed inverted index**, not automatic indexing of a nested List.

## 23. Cassandra/ScyllaDB: Collection Types and Access Paths

Cassandra supports collection types such as `list`, `set`, and `map` within specific limits and conditions. Conceptual example:

~~~sql
CREATE TABLE products_by_id (
  tenant_id text,
  product_id text,
  name text,
  tags set<text>,
  attributes map<text, text>,
  PRIMARY KEY ((tenant_id), product_id)
);
~~~

The natural efficient read path knows `tenant_id` and `product_id`:

~~~sql
SELECT name, tags, attributes
FROM products_by_id
WHERE tenant_id = 't01'
  AND product_id = 'p100';
~~~

To "find all products with tag wireless," check the **collection indexing mechanism** supported by your engine, version, and configuration (such as secondary indexes or Storage-Attached Indexing in supporting systems). Operators like `CONTAINS` and `CONTAINS KEY` have defined CQL semantics, yet they do not mean every table has an efficient unindexed read path.

Conceptual CQL showing collection predicate syntax:

~~~sql
-- Suitable only when schema, index, and version support it.
SELECT product_id, name
FROM products_by_id
WHERE tags CONTAINS 'wireless';
~~~

Never deploy this query on a high-volume table without verifying indexing, partitioning, and query plans. When tag lookups are core to the domain, a query-first table is often clearer:

~~~sql
CREATE TABLE products_by_tag (
  tenant_id text,
  tag text,
  product_id text,
  name text,
  PRIMARY KEY ((tenant_id, tag), product_id)
);
~~~

Given tag `wireless`, queries target partition `(tenantId, tag)` directly. Trade-offs include **writing multiple rows** when a product has many tags and keeping the auxiliary table synchronized on tag removals or product status changes.

### 23.1. Do Not Turn a Collection Column Into an Unbounded Set

In Cassandra, a large, frequently mutated collection can cause read/write overhead, tombstones, and oversized partitions. Even if the engine supports indexing collection membership, you should not store millions of elements in a single cell/row. Splitting into item rows with a well-chosen partition key is a far more sustainable model.

## 24. Elasticsearch/OpenSearch: Object Mapping vs Nested Mapping

A JSON search engine can **flatten object arrays** in a way that loses "same-element" correlation if the mapping uses standard `object` type.

Example document:

~~~json
{
  "productId": "p101",
  "variants": [
    {"color": "black", "stock": 0},
    {"color": "white", "stock": 5}
  ]
}
~~~

Independent predicates `variants.color=black` and `variants.stock>=3` risk matching this document unless the engine preserves sub-object boundaries.

In Elasticsearch/OpenSearch, **`nested` mapping** preserves boundaries between array elements and supports nested queries:

~~~json
{
  "mappings": {
    "properties": {
      "variants": {
        "type": "nested",
        "properties": {
          "color": { "type": "keyword" },
          "stock": { "type": "integer" }
        }
      }
    }
  }
}
~~~

A nested query:

~~~json
{
  "query": {
    "nested": {
      "path": "variants",
      "query": {
        "bool": {
          "filter": [
            { "term": { "variants.color": "black" } },
            { "range": { "variants.stock": { "gte": 3 } } }
          ]
        }
      }
    }
  }
}
~~~

This requires both conditions to match within the same nested element. **Define the right mapping upfront or build a new index / reindex** if data was already indexed under an unsuitable mapping. Do not assume changing a field's mapping from `object` to `nested` in an existing index happens in place without disruption.

### 24.1. Cost of Nested Indexing

In Elasticsearch/OpenSearch, nested objects use dedicated internal indexing mechanics that add storage and query overhead. Updating a parent document can require updating/reindexing related nested parts per engine mechanics. Systems also enforce configurable limits on nested fields/objects to guard against overly complex documents. Verify against your version and workload.

Use `nested` only when queries must preserve correlation between fields **inside the same element**. If each product has thousands of rapidly changing variants, indexing variants as separate documents may be preferable, trading off an aggregation/join-like step and synchronization.

## 25. Redis JSON/RediSearch: Secondary Indexes Are Not Built Into Every Deployment

Redis is fundamentally key–value; RedisJSON and RediSearch (or equivalent capabilities in your deployed distribution/version) can add JSON storage and configurable path indexing.

Example data model:

~~~json
{
  "tenantId": "t01",
  "name": "Wireless Mouse",
  "attributes": { "color": "black" },
  "tags": ["wireless", "mouse"]
}
~~~

Searching by `attributes.color` or `tags` may require declaring an index schema with JSONPath expressions and `TAG`/`TEXT`/`NUMERIC` field types. A standard Redis instance running only `GET/SET` commands does not provide nested JSON search out of the box.

Points to check:

- Are RedisJSON and RediSearch installed and enabled?
- Which version supports the required field types and JSONPath syntax?
- Does the search index support same-element semantics on object arrays as required?
- What are the index sync, RAM, and resource limits?
- When updating JSON via path, is the index refreshed within your freshness contract?
- If only key lookups are needed, is a search index even necessary?

Avoid storing JSON in Redis under the assumption that Redis automatically behaves like MongoDB or Elasticsearch for nested document search.

## 26. Choose the Model From Queries, Not Just Embedding Capabilities

There are three common modeling options:

| Model | Strengths | Trade-offs |
|---|---|---|
| Embed array in parent document + multikey | Convenient single-aggregate reads; single-document updates can be atomic | Large arrays, index fan-out, hot documents |
| Split elements into separate documents/tables | Flexible per-element indexing, independent pagination and writes | Multiple reads, extra sync/references |
| Materialized inverted index/projection | Fast membership queries when keys are designed well | Write amplification, consistency/rebuilds, delete/update sync |

For example, a catalog with a dozen small variants per product, mainly reading product details and occasionally filtering by color: embedding + multikey works nicely. If each product has hundreds of thousands of offers changing every second, splitting offers into separate entities reduces hot-document contention and enables specialized indexing.

If the system needs "find products with a variant matching both color and stock," verify both **same-element semantics** and **access paths**. Never assume "indexing color and stock" solves the query by itself.

## 27. Nested Indexes and Missing/Null/Empty Data

With flexible schemas, documents can vary:

~~~javascript
{ _id: "a" }
{ _id: "b", attributes: null }
{ _id: "c", attributes: {} }
{ _id: "d", attributes: { color: null } }
{ _id: "e", attributes: { color: "black" } }
{ _id: "f", tags: [] }
{ _id: "g", tags: ["black"] }
~~~

Missing fields, `null`, empty objects, and empty arrays are not semantically equivalent in business logic. Querying `"attributes.color": null` in MongoDB matches both `null` and missing fields; distinguishing them requires `$exists`, `$type`, and explicit test fixtures.

Sparse/partial, compound, and wildcard indexes include or skip these states under different rules. A migration adding a new field can also alter what gets indexed.

Query predicates, schema validation, runtime defaults, and index definitions collectively determine outcomes. Never place a unique constraint on a field with many missing/`null` records without verifying the rules and migration impact.

## 28. Only Explain and Measurements Reveal Whether an Index Helps

In MongoDB, you can run:

~~~javascript
db.products.find({
  tenantId: "t01",
  variants: {
    $elemMatch: {
      color: "black",
      stock: { $gte: 3 }
    }
  }
}).explain("executionStats");
~~~

Signals to inspect:

| Metric / stage | Question |
|---|---|
| `winningPlan` | Which index is used, or is it a collection scan? |
| `IXSCAN` and index bounds | Which predicates actually narrow the key range? |
| `totalKeysExamined` | How many index keys were scanned? |
| `totalDocsExamined` | How many documents had to be fetched for verification? |
| `nReturned` | How many documents were returned? |
| `FETCH` | Must the engine inspect source documents? |
| `SORT` | Is there a separate sort stage after scanning? |
| Execution time / p95/p99 | Does latency meet targets under real workload? |

Never rely on a single warm-cache run. Test with realistic data volumes, multiple tenants, skewed value distributions, varying array sizes, and both selective and non-selective queries. Measure **write** overhead after adding indexes, not only read latency.

### 28.1. Should You Use Index Hints?

Hints are useful in experiments to compare plans and understand planner choices, but hardcoding hints in production arbitrarily can degrade queries as data distributions shift. Prefer capturing benchmark evidence, monitoring query plans/latency, and using hints only with a clear reason, bounded scope, and maintenance plan.

## 29. Practical Benchmark: Before and After Indexing

A test plan can use **synthetic data** (not an already-executed benchmark):

- 100,000 product documents.
- 1 to 20 tags per product.
- 1–15 variants per product; 1% of products with over 200 variants to test skew.
- 10 tenants, with one large tenant holding 60% of the data.
- Colors: black 35%, white 25%, remaining colors unevenly distributed.
- Rare tags appearing in 0.1% of products; popular tags in 80%.

Steps:

1. Run representative queries **before creating new indexes**, recording plans and latencies.
2. Create an index on `tenantId, attributes.color`; test color filters.
3. Create an index on `tenantId, tags`; test rare vs popular tag membership.
4. Create an index on `tenantId, variants.color, variants.stock`; test queries with and without `$elemMatch`.
5. Run `updateOne` to add tags, update variant stock, and append many variants.
6. Re-measure read latency, docs/keys examined, write latency, index size, and hot-document contention.
7. Compare against splitting variants into a separate collection if arrays grow too large.
8. Document conclusions scoped to dataset and workload; never extrapolate a single p50 number to every query.

| Workload | Query to measure | Verification target |
|---|---|---|
| Q1 | Color black within tenant | Does dot-path/compound index reduce scans? |
| Q2 | Tag `rare-feature` | How selective is multikey membership? |
| Q3 | Popular tag `sale` | Does the planner make a sound index choice? |
| Q4 | Same variant black & stock ≥ 3 | Does `$elemMatch` return the exact right set? |
| Q5 | Scalar array value in `[5, 10]` | Does `$elemMatch` prevent cross-element matches? |
| Q6 | Add/remove tag | How costly is index maintenance? |
| Q7 | Add 500 variants to one product | Index entries, document size, and write p99? |
| Q8 | Dynamic attribute lookup | Wildcard vs specialized index? |

This is a proposed test plan; real outcomes depend on server hardware, dataset, engine version, index build state, and concurrency.

## 30. Common Design Mistakes

| Misconception | Why it is wrong | Solution |
|---|---|---|
| Indexing the parent object optimizes every subfield | Access paths may differ | Index dotted paths matching queries |
| An index on `tags` speeds up all array queries | Membership differs from whole-array equality, sort, or array length | Inspect query plans for exact expressions |
| Two dotted conditions on an object array match the same element | Can match across two different objects | Use `$elemMatch` |
| Indexing `variants.color` and `variants.stock` ensures business correctness | Indexes do not fix query semantics | Enforce same-element semantics and verify compound bounds |
| Putting two independent arrays in one compound multikey works without checks | Parallel array limits apply | Use a different index or data model |
| Unique multikey enforces uniqueness within the same array | Primarily enforces uniqueness across documents | Validate in app/schema or promote to standalone entities |
| Wildcard indexes always replace specialized indexes | Carry overhead and query limitations | Measure; keep dedicated indexes for hot paths |
| DynamoDB `FilterExpression` acts like an index lookup | Filtering happens after reading | Use keys/GSIs or inverted-index items |
| Cassandra collection `CONTAINS` is automatically cheap | Requires suitable index/access pattern | Use query-first tables or verified SAI/indexes |
| Object arrays in search engines always preserve element boundaries | `object` mapping can flatten fields | Use `nested` mapping and `nested` queries |
| Indexes only impact reads | Inserts, updates, and deletes maintain indexes | Measure write amplification |
| Unbounded large arrays still make a healthy aggregate | Hot documents, index fan-out, and memory pressure | Split entities by lifecycle |
| Missing, `null`, and empty arrays behave identically | Query, index, and validation semantics differ | Build explicit fixtures and rules |
| Indexes enforce tenant authorization | Indexes only optimize access paths | Enforce authorization and tenant scoping |
| Having an index guarantees good p99 | Selectivity, skew, plans, and caching vary | Benchmark on realistic workloads |

## 31. Design Exercises

### Exercise A — Identifying and Fixing a Buggy Query

Given record:

~~~javascript
{
  _id: "p500",
  tenantId: "t01",
  variants: [
    { color: "black", stock: 0, sku: "BLACK" },
    { color: "white", stock: 10, sku: "WHITE" }
  ]
}
~~~

1. Write a buggy query that falsely returns `p500` when searching for a black variant with stock ≥ 5.
2. Fix the query using `$elemMatch`.
3. Create an appropriate index assuming the query includes `tenantId`.
4. Use `explain` to inspect index path and keys/docs examined.
5. Explain why `LIMIT 10` does not automatically make an unindexed filter cheap.

### Exercise B — From Tag Arrays to Lookup Tables

There are one million products, each with around 30 tags. The system needs high-throughput lookups by `tenantId + tag`.

1. Design a MongoDB multikey index on `tenantId, tags`.
2. Design inverted-index items keyed by `(tenantId, tag) → productId`.
3. Compare read latency, index entry count, write cost, and eventual consistency.
4. When a tag or product is deleted, which indexes/projections must update?
5. If tag `sale` appears on 90% of products, what issue will queries encounter?

### Exercise C — Correctness in Nested Arrays

Given a Course containing `groups[].members[]`:

1. Write a query finding a member in any group.
2. Write a query requiring member `u2` to belong specifically to group `g1` with role `learner`.
3. Identify at which levels `$elemMatch` is needed.
4. If member counts grow into millions, propose a separate collection model and access keys.
5. Define the uniqueness invariant of a membership.

### Exercise D — Comparing NoSQL Systems

A catalog has a flexible `attributes` field and an array `tags`:

1. In MongoDB, choose dot-path, multikey, or wildcard indexes per query.
2. In DynamoDB, explain why a `FilterExpression` on a nested `Map` is not a GSI lookup.
3. In Cassandra, design a `products_by_tag` table by partition key.
4. In Elasticsearch/OpenSearch, identify when `object` mapping falls short and `nested` is needed.
5. Outline the synchronization path when a product updates its tags and how to handle duplicate events.

### Exercise E — Empirical Evaluation

Create fixtures containing missing fields, `null`, empty arrays, duplicate tags, duplicate variant SKUs, two independent arrays, and object arrays where predicates match across different elements. Define expected results for each query before adding any indexes. Then measure p50/p95/p99, keys/docs examined, index size, and update cost. Your conclusion must distinguish **correct results** from **fast results**.

## 32. Self-Check Questions

1. How does a dotted-path index differ from indexing an entire embedded object?
2. Why does indexing an array field in MongoDB create a multikey index?
3. Do `{tags: "wireless"}` and `{tags: ["wireless", "mouse"]}` mean the same thing?
4. How does `$in` differ from `$all` when matching array elements?
5. Why can two independent predicates `variants.color` and `variants.stock` return false positives?
6. How does `$elemMatch` bind predicates to the same element?
7. What constraint differentiates a compound index on two fields of the same array from two independent arrays?
8. Does a unique multikey index automatically prevent duplicate elements within the same document?
9. What does a partial index optimize, and which queries must not use it if doing so would omit results?
10. Are sparse indexes and partial indexes completely identical?
11. When does a wildcard index fit, and why does it not always replace specialized indexes?
12. Why can a very common tag make a membership index less useful?
13. When does a multikey index still require a `FETCH` stage?
14. Why can updating a single tag or variant modify multiple index entries?
15. What does a DynamoDB `FilterExpression` on a Map/List imply for read cost?
16. Does CQL `CONTAINS` always mean the query is backed by an index?
17. Why does Elasticsearch `object` mapping not always preserve element boundaries?
18. When array data grows too large, which access paths improve by splitting into a separate collection?
19. When a product removes a tag, what must an inverted-index projection handle?
20. Can an index replace tenant/authorization checks?

## 33. Summary: Right Access Path and Right Element Semantics

Indexing nested fields and collection elements enables NoSQL databases to locate complex data without full scans. **Dot-path** indexes serve subfields; **multikey** indexes support array membership; **compound, partial, and wildcard indexes** address specialized access patterns. Yet what decides correctness is **semantics**: searching for black color and available stock requires specifying whether both conditions must hold on **the same variant**. In MongoDB, `$elemMatch` expresses that constraint; in Elasticsearch/OpenSearch, `nested` mapping and queries solve the corresponding problem within its index model.

When building real systems, start from business queries, identify field paths and element relationships, pick suitable indexes, and use `explain` plus benchmarks to measure selectivity, index bounds, docs examined, p95/p99, and write cost. When arrays grow large or element-level access dominates, consider splitting elements into standalone entities or building synchronized inverted-index projections. **A good index is one that returns accurate results within acceptable read, write, and operational costs — not the one created most frequently.**
