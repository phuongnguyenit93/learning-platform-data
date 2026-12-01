# Document Model in NoSQL: Nested Data and Field-Based Queries

## 1. What Is the Document Model?

A **document database** stores data as **documents**. Each document describes an entity or a business data unit, consisting of **field name – value** pairs. Values can be simple types such as strings, numbers, booleans, dates/times, or complex types such as **nested objects** and **arrays**.

Documents are typically grouped into a **collection**. For instance, a sales system might have an `orders` collection containing orders, `customers` containing customers, and `products` containing products. In MongoDB, each document has an `_id` field serving as its unique identifier within the collection.

A defining characteristic of the document model is that data frequently read together can be placed **inside the same document**. Instead of forcing all information to be split across many tables and recombined via `JOIN`, an order can directly contain the shipping address and list of line items.

For example, a simplified data structure:

```json
{
  "_id": "ORD-1052",
  "customerId": "CUS-007",
  "status": "PAID",
  "shipping": {
    "recipient": { "name": "Mai", "phone": "0900000000" },
    "address": { "city": "Hanoi", "district": "Cau Giay" }
  },
  "items": [
    { "sku": "BK-101", "quantity": 2, "unitPrice": 150000 },
    { "sku": "BK-202", "quantity": 1, "unitPrice": 220000 }
  ],
  "tags": ["priority", "gift"]
}
```

Here:

- `shipping` is an **embedded document** (nested object).
- `shipping.recipient` and `shipping.address` add further nesting levels.
- `items` is an **array of objects**; each element describes a line item.
- `tags` is an **array of simple values**.
- `customerId` stores a **reference** to the customer instead of embedding the entire customer.

> The word "document" in a document database does not necessarily mean a Word/PDF file or long text. A document is usually a JSON-like structured record representing application data.

MongoDB is a widely used example of a document database. It represents data using JSON-like syntax while storing it internally as **BSON**, which adds types such as `Date`, `ObjectId`, and `Decimal128`. The following examples use **MongoDB/mongosh** for illustration; specific commands do not apply unchanged to every NoSQL system.

## 2. How Nested Documents Represent an Entity

Suppose the application wants to display order details, including the recipient, address, payment method, and each product. A fuller `orders` document can be designed as follows:

```javascript
db.orders.insertOne({
  _id: "ORD-1052",
  customerId: "CUS-007",
  status: "PAID",
  createdAt: ISODate("2026-11-11T08:30:00Z"),
  shipping: {
    recipient: {
      name: "Mai",
      phone: "0900000000"
    },
    address: {
      city: "Hanoi",
      district: "Cau Giay",
      street: "Sample Street 1"
    },
    deliveryMethod: "STANDARD"
  },
  payment: {
    method: "CARD",
    paidAt: ISODate("2026-11-11T08:32:00Z")
  },
  items: [
    {
      sku: "BK-101",
      name: "Book A",
      quantity: 2,
      unitPrice: 150000,
      attributes: { language: "vi", edition: 2 }
    },
    {
      sku: "BK-202",
      name: "Book B",
      quantity: 1,
      unitPrice: 220000,
      attributes: { language: "en", edition: 1 }
    }
  ],
  tags: ["priority", "gift"],
  totals: {
    merchandise: 520000,
    shippingFee: 30000,
    grandTotal: 550000
  }
})
```

Structure diagram:

```text
Document Order
├── _id: "ORD-1052"
├── customerId: "CUS-007"
├── status: "PAID"
├── createdAt: Date
├── shipping: object
│   ├── recipient: object
│   │   ├── name
│   │   └── phone
│   ├── address: object
│   │   ├── city
│   │   ├── district
│   │   └── street
│   └── deliveryMethod
├── payment: object
│   ├── method
│   └── paidAt
├── items: array<object>
│   ├── item 0: sku, name, quantity, unitPrice, attributes
│   └── item 1: sku, name, quantity, unitPrice, attributes
├── tags: array<string>
└── totals: object
    ├── merchandise
    ├── shippingFee
    └── grandTotal
```

If the order screen always needs `shipping`, `items`, and `totals` together, a single read by `_id` can return all required information. However, embedding does not mean all data must be placed together: a customer profile shared across many orders should usually be managed separately; inside the order, keep only `customerId` and data that must be **captured as a snapshot at order placement**, such as product name and unit price.

### How Does a Document Differ from a Row in a Relational Table?

| Aspect | Document model | Traditional relational model |
|---|---|---|
| Primary data unit | Document in a collection | Row in a table |
| Hierarchical data | Nested objects and arrays | Usually split into tables/relations |
| Order line items | Can reside in `orders.items` | Usually has an `order_items` table |
| Structure declaration | Can vary per document, still benefits from conventions/schema | Table schema is explicitly declared |
| Combining entities | Embed, reference, or lookup operations if supported | Foreign keys and `JOIN` |
| Querying by attributes | Access fields including nested paths | Access columns, potentially requiring table joins |

This describes general design tendencies; both modern relational systems and document systems offer capabilities beyond the comparison table, such as JSON columns in SQL or `$lookup` in MongoDB.

## 3. Simple Field-Based Queries

A **field query** queries based on the value of one or more fields in a document. You can test equality, range comparisons, set membership, or combine conditions.

### Equality Comparison and Multiple Conditions

```javascript
// All PAID orders of customer CUS-007.
db.orders.find({
  customerId: "CUS-007",
  status: "PAID"
})
```

Two key–value pairs in the same condition object are combined by default with **AND** logic: both `customerId` and `status` must match.

### Range Comparisons and Set Membership

```javascript
// Paid orders with grand total >= 500,000 VND.
db.orders.find({
  status: "PAID",
  "totals.grandTotal": { $gte: 500000 }
})

// Orders in either of two statuses.
db.orders.find({
  status: { $in: ["PAID", "SHIPPED"] }
})
```

Common operators:

| MongoDB operator | Meaning | Example |
|---|---|---|
| `$eq` / direct assignment | Equal to | `{ status: "PAID" }` |
| `$ne` | Not equal to | `{ status: { $ne: "CANCELLED" } }` |
| `$gt`, `$gte` | Greater than, greater than or equal to | `{ "totals.grandTotal": { $gte: 500000 } }` |
| `$lt`, `$lte` | Less than, less than or equal to | `{ "totals.grandTotal": { $lt: 1000000 } }` |
| `$in` | Value is in a list | `{ status: { $in: ["PAID", "SHIPPED"] } }` |
| `$and`, `$or` | Combine conditions | `{ $or: [{status: "PAID"}, {status: "SHIPPED"}] }` |
| `$exists` | Field presence / absence | `{ "payment.paidAt": { $exists: true } }` |

Example filtering orders by date and status:

```javascript
db.orders.find({
  status: "PAID",
  createdAt: {
    $gte: ISODate("2026-11-01T00:00:00Z"),
    $lt: ISODate("2026-12-01T00:00:00Z")
  }
})
```

The snippet above uses a **half-open time interval** from the start of the month to just before the start of the next month, avoiding the issue of specifying the last millisecond of the month. The sample data stores dates in UTC; the application must agree on timezone handling when interpreting reporting periods.

## 4. Querying Nested Field Paths (Dot Notation)

Deeply structured documents do not force you to query the entire object. MongoDB supports **dot notation** to traverse from a parent field name down to child fields. When a path contains dots, wrap the path in quotes:

```javascript
// Find orders delivered to Hanoi.
db.orders.find({
  "shipping.address.city": "Hanoi"
})

// Find orders paid by card.
db.orders.find({
  "payment.method": "CARD"
})

// Find PAID orders of customer CUS-007 delivered to Hanoi.
db.orders.find({
  customerId: "CUS-007",
  status: "PAID",
  "shipping.address.city": "Hanoi"
})
```

The condition `"shipping.address.city": "Hanoi"` traverses `shipping` → `address` → `city`. It does not require the document to match a fixed `shipping` template verbatim; it only checks the field at that path.

**Comparing a whole object is not the same as comparing a field inside it.** For example:

```javascript
db.orders.find({
  "shipping.address": {
    city: "Hanoi",
    district: "Cau Giay",
    street: "Sample Street 1"
  }
})
```

This is a **whole embedded document** equality comparison; extra fields, missing fields, or different field orderings can prevent a match. When you only need to match city and district, write:

```javascript
db.orders.find({
  "shipping.address.city": "Hanoi",
  "shipping.address.district": "Cau Giay"
})
```

### Missing Fields, `null`, and Data Types

Flexible schemas allow documents to differ in their fields. You must distinguish:

```javascript
// Has field payment.paidAt (even if its value is null).
db.orders.find({
  "payment.paidAt": { $exists: true }
})

// Does not have field payment.paidAt.
db.orders.find({
  "payment.paidAt": { $exists: false }
})

// In MongoDB, equality against null matches both null values and missing fields.
db.orders.find({
  "payment.paidAt": null
})
```

If business requirements need to distinguish **field not yet present** from **field exists without a value**, write explicit conditions and standardize data conventions. Do not assume `null` always means "no information" across all systems.

## 5. Querying Inside Arrays and Arrays of Objects

Arrays are a major advantage of the document model: a single document can hold multiple values of the same type or multiple child objects. However, array query predicates have semantics that must be understood clearly.

### Arrays of Simple Values

```javascript
// Simply requires "gift" to be in the tags array.
db.orders.find({
  tags: "gift"
})

// Requires both "gift" and "priority".
db.orders.find({
  tags: { $all: ["gift", "priority"] }
})

// The tags array contains exactly 2 elements.
db.orders.find({
  tags: { $size: 2 }
})
```

In MongoDB, `{ tags: "gift" }` matches if `tags` is an array **containing** the string `"gift"`; it does not require the entire `tags` field to equal that string. By contrast, `{ tags: ["priority", "gift"] }` compares the whole array by content and order, unlike `$all`.

### Arrays of Objects and Dot Notation

```javascript
// Orders having at least one line item with SKU BK-101.
db.orders.find({
  "items.sku": "BK-101"
})

// Orders having at least one item with quantity >= 2.
db.orders.find({
  "items.quantity": { $gte: 2 }
})

// Orders having an item with language attribute "vi".
db.orders.find({
  "items.attributes.language": "vi"
})
```

For an array of objects, a path like `items.sku` inspects the corresponding elements of `items`.

### When Multiple Conditions Must Match **the Same Element**: `$elemMatch`

Consider two line items:

```json
[
  { "sku": "BK-101", "quantity": 1 },
  { "sku": "BK-202", "quantity": 3 }
]
```

The following query:

```javascript
db.orders.find({
  "items.sku": "BK-101",
  "items.quantity": { $gte: 2 }
})
```

can **still match the document above**, because one element matches `sku` while another element matches `quantity`. The two conditions are not automatically bound to the same line item.

To require that **the line item with SKU BK-101 also has quantity >= 2**, use `$elemMatch`:

```javascript
db.orders.find({
  items: {
    $elemMatch: {
      sku: "BK-101",
      quantity: { $gte: 2 }
    }
  }
})
```

The distinction is crucial:

| Syntax | Satisfied by |
|---|---|
| `"items.sku": "BK-101"` and `"items.quantity": { $gte: 2 }` | May be two **different** items |
| `items: { $elemMatch: { sku: "BK-101", quantity: { $gte: 2 } } }` | Must be **the same** item |

This frequently arises when querying shopping carts, orders, multi-attribute events, role lists, and other arrays of objects.

## 6. Selecting Fields to Return (Projection)

Not every query needs to transfer entire documents back to the application. If a list screen only displays order ID, status, delivery city, and grand total, you can restrict the output fields:

```javascript
db.orders.find(
  { customerId: "CUS-007" },
  {
    _id: 1,
    status: 1,
    "shipping.address.city": 1,
    "totals.grandTotal": 1
  }
)
```

Projection `1` includes a field in the result; `0` excludes it. MongoDB normally does not allow mixing inclusion and exclusion fields in the same projection, with the common exception that `_id` can be set to `0`:

```javascript
db.orders.find(
  { status: "PAID" },
  { _id: 0, customerId: 1, "totals.grandTotal": 1 }
)
```

Projection avoids transmitting unnecessary data over the network and reduces the data the application must process. However, it **does not guarantee** that the database avoids reading the underlying document: that depends on indexes and the execution plan. If an index contains all fields needed for filtering and returning, the query can become a **covered query** in supported cases.

## 7. Sorting Results by Fields

Field queries are commonly combined with `sort` and `limit`. For example, listing a customer's 20 most recent orders:

```javascript
db.orders
  .find(
    { customerId: "CUS-007" },
    { _id: 1, status: 1, createdAt: 1, "totals.grandTotal": 1 }
  )
  .sort({ createdAt: -1, _id: -1 })
  .limit(20)
```

`-1` means descending; `1` means ascending. `_id` is used as a tie-breaker to produce deterministic ordering when multiple orders share the same `createdAt`. With large datasets, sorting can consume memory; an index aligned with the filter predicates and sort order reduces that cost.

For example:

```javascript
db.orders.createIndex({ customerId: 1, createdAt: -1, _id: -1 })
```

This index targets queries with an equality filter on `customerId` sorted by `createdAt`, `_id` descending. Index selection should be based on actual queries and workload; no single compound index optimizes every filter combination.

## 8. Indexes for Nested Fields and Arrays

An **index** is a data structure that enables the database to locate matching documents without always scanning the entire collection.

### Index on a Nested Field

```javascript
db.orders.createIndex({ "shipping.address.city": 1 })

db.orders.find({
  "shipping.address.city": "Hanoi"
})
```

An index on the path `shipping.address.city` supports filtering by city without putting the entire `shipping.address` object into the index key.

### Compound Index for Frequent Queries

Suppose an admin screen frequently filters by status, city, and creation time:

```javascript
db.orders.createIndex({
  status: 1,
  "shipping.address.city": 1,
  createdAt: -1
})

db.orders
  .find({
    status: "PAID",
    "shipping.address.city": "Hanoi"
  })
  .sort({ createdAt: -1 })
  .limit(20)
```

This example places equality predicates first in the index, followed by the field serving the sort order. If real queries differ in filters or sort order, the order of index fields may need to change.

### Multikey Indexes for Arrays

When creating an index on an array field in MongoDB, the database creates a **multikey index**: array elements contribute index keys to locate documents.

```javascript
db.orders.createIndex({ "items.sku": 1 })

db.orders.find({ "items.sku": "BK-101" })
```

Each order can contain multiple SKUs, yet `find` still returns **order documents**, not one separate result row per SKU. When combining multiple array fields in a compound index, multikey index restrictions and `$elemMatch` rules also apply; do not assume every combination of array fields can be indexed or utilized like single-value fields.

**Trade-off:** indexes speed up certain reads, but consume extra storage and must be updated on writes. High-churn or rarely queried paths do not necessarily merit their own indexes.

### Inspecting Query Execution Plans

In MongoDB you can use `explain`:

```javascript
db.orders.find({
  "shipping.address.city": "Hanoi",
  status: "PAID"
}).explain("executionStats")
```

Metrics such as `totalDocsExamined`, `totalKeysExamined`, and `nReturned` show how many documents/index keys were inspected and how many results were returned. Having an index does not guarantee a fast query if the predicate has low selectivity, the result set is large, or the planner does not use the index as expected.

## 9. Updating Nested Fields and Array Elements

The document model allows modifying **a deeply nested field inside a document** without replacing the entire document.

### Updating a Nested Field with `$set`

```javascript
db.orders.updateOne(
  { _id: "ORD-1052" },
  { $set: { "shipping.address.street": "Sample Street 2" } }
)
```

Writing `$set: { shipping: { ... } }` instead of using a nested path will **replace the entire `shipping` field value**; subfields omitted from the new object will be lost. Thus, dot notation is equally important in write operations.

### Adding a Value to an Array

```javascript
// Add the tag if it does not already exist.
db.orders.updateOne(
  { _id: "ORD-1052" },
  { $addToSet: { tags: "verified" } }
)
```

`$addToSet` prevents adding duplicate values to an array within a document. If business logic needs an ordered array that permits duplicates, `$push` is more appropriate. Do not use an unboundedly growing array to hold years of logs/events inside one document.

### Updating a Specific Element in an Array of Objects

For example, adding a note to the line item with SKU `BK-101`:

```javascript
db.orders.updateOne(
  { _id: "ORD-1052" },
  { $set: { "items.$[line].note": "Gift wrap" } },
  { arrayFilters: [{ "line.sku": "BK-101" }] }
)
```

`$[line]` combined with `arrayFilters` identifies the array element to update. This expresses the condition clearly by element attribute. Avoid relying on hardcoded positions like `items.0` when array order can change.

### Single-Document Atomicity

In MongoDB, a write operation on a **single document** is atomic: fields modified in the same write operation cannot be observed in a half-updated state of that operation. This helps when address, status, or multiple related values are kept in one document. When a business operation must update multiple documents/collections, however, consider another consistency mechanism such as supported transactions or an appropriate event-processing design.

## 10. When to Embed Data vs. When to Reference?

Two primary choices in document model design are:

- **Embedding:** placing dependent data inside the parent document, such as `orders.items` or `shipping.address`.
- **Referencing:** storing an identifier linking to another document, such as `orders.customerId = "CUS-007"`.

### Embedding Fits Best When...

- Child data is frequently read alongside the parent document.
- The relationship has bounded scope, size, and growth rate.
- Child data shares a tightly coupled lifecycle with the parent document.
- You want to update a group of related values in a single document write.
- You need a **historical snapshot**: product name, unit price, and address at the time the order was placed.

### Referencing Fits Best When...

- One entity is shared by many documents, such as customer profiles or product catalogs.
- The child entity has an independent lifecycle, update frequency, or access control.
- The child list can grow without bound, such as all orders of a customer over many years.
- Queries primarily need a subset of data and embedding would create oversized documents or transfer unnecessary payload.

| Need | Usually sensible design | Reason |
|---|---|---|
| Delivery address of an order | Embed in `order.shipping` | Read with the order; captures snapshot at delivery time |
| Line items of a typical order | Embed in `order.items` | Displayed and totaled with the order; item count is typically bounded |
| Customer account referenced by thousands of orders | Separate `customers` collection; store `customerId` in order | Customer has an independent lifecycle and operations |
| Continuously changing product catalog | Separate `products` collection; store `sku` and name/price snapshot in order | Avoids rewriting history when product info changes |
| Multi-year full event history of a user | Separate event collection with appropriate keys | Continuously growing arrays can bloat documents |

**Limit to remember:** MongoDB has a BSON document size limit of **16 MiB**. Do not place unboundedly growing datasets inside a single document. Other document systems have different size limits and update behaviors.

### Same Problem, Two Storage Approaches

**Embedded model:**

```json
{
  "_id": "ORD-1052",
  "items": [
    { "sku": "BK-101", "name": "Book A", "quantity": 2 }
  ]
}
```

**Referenced model:**

```json
{
  "_id": "ORD-1052",
  "itemIds": ["OI-001", "OI-002"]
}
```

With the referenced model, an additional `order_items` collection is needed containing documents `OI-001` and `OI-002`. This can fit when individual line items must be processed independently at scale, though reading an order may require extra queries or data assembly.

Real-world designs usually **combine both**: embedding parts tightly coupled to the order while referencing customers/products. You do not need to pick embedding or referencing as a rigid rule across the entire system.

## 11. Flexible Schema Does Not Mean Arbitrary Data

In a document database, documents can have different sets of fields:

```json
{ "_id": "CUS-001", "name": "An", "phone": "0900000001" }
{ "_id": "CUS-002", "name": "Binh", "preferences": { "language": "vi" } }
```

This supports heterogeneous data and version evolution, while introducing risks:

- Some documents store `total` as a number while others store it as a string, breaking filtering/calculations.
- The same concept is named differently: `city`, `cityName`, `province`.
- Different application versions assume different `shipping.address` structures.
- Required fields are missing, or `null` values are handled inconsistently.

To control this, the team should define a **data contract**: field names, types, required fields, allowed values, defaults, and how older documents are upgraded. MongoDB supports **schema validation** per collection, for example:

```javascript
db.createCollection("orderExamples", {
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["customerId", "status", "items"],
      properties: {
        customerId: { bsonType: "string" },
        status: { enum: ["PENDING", "PAID", "SHIPPED", "CANCELLED"] },
        items: { bsonType: "array" }
      }
    }
  }
})
```

This example creates a separate illustrative collection with basic fields; a real application can enforce deeper constraints on `items`, `shipping`, and `totals`. Beyond database-level validation, validate input at the API/service layer and define a migration strategy when schemas evolve.

For monetary values, standardize the representation—such as integer VND or the smallest currency unit, or an appropriate high-precision decimal type. Avoid mixing numbers and strings, and avoid using floating-point numbers by default for financial calculations requiring exact precision.

## 12. Hands-On Scenario: Querying an Orders Collection

Suppose the `orders` collection holds the sample document from the beginning of this article along with many other orders. Map business requirements to read operations:

| Requirement | Appropriate query / mechanism |
|---|---|
| Fetch order by ID | `findOne({ _id: "ORD-1052" })` |
| Find orders delivered to Hanoi | `find({ "shipping.address.city": "Hanoi" })` |
| Find orders with at least one Vietnamese-language product | `find({ "items.attributes.language": "vi" })` |
| Find orders containing SKU BK-101 with quantity >= 2 **in the same line item** | `$elemMatch` on `items` |
| Display ID, status, and grand total | Projection |
| Display the 20 most recent orders by customer | Filter `customerId`, sort `createdAt`, `_id`, and `limit(20)` |

**Combined example:** retrieve up to 10 paid orders containing line item `BK-101` with quantity >= 2, delivered to Hanoi, newest first; return only order ID, creation timestamp, and grand total:

```javascript
db.orders
  .find(
    {
      status: "PAID",
      "shipping.address.city": "Hanoi",
      items: {
        $elemMatch: {
          sku: "BK-101",
          quantity: { $gte: 2 }
        }
      }
    },
    {
      _id: 1,
      createdAt: 1,
      "totals.grandTotal": 1
    }
  )
  .sort({ createdAt: -1, _id: -1 })
  .limit(10)
```

This query illustrates four combined operations: **simple field filtering**, **nested path filtering**, **binding conditions to the same array element**, and **sorting/limiting results**. As data grows, measure query frequency and inspect execution plans before adding indexes.

## 13. Common Mistakes

1. **Equating documents with plain JSON.** Display syntax may look like JSON, but real databases add dedicated types, indexes, comparison rules, and transactions.
2. **Comparing an entire object when only one attribute is needed.** Equality conditions on whole embedded documents are sensitive to structure and field ordering; use dot notation to filter on the exact target field.
3. **Confusing multiple array predicates as matching the same element.** Querying multiple `items.*` paths can match across different elements; use `$elemMatch` when conditions must apply to the same item.
4. **Embedding unboundedly growing lists.** A customer's transaction/event/order array can grow until documents become huge, hard to update, and exceed size limits.
5. **Assuming projection always avoids reading documents.** Projection reduces returned data, yet avoiding reads of underlying documents still requires an appropriate query plan and index.
6. **Assuming NoSQL has no schema.** Even when documents with varying structures can be written, the application still needs type conventions, validation, handling of missing fields, and a data upgrade strategy.
7. **Indexing every field.** Indexes should serve actual queries; every index adds storage and write overhead.
8. **Confusing current data with historical data.** If an order only references the current product price, after a price change you may no longer know what price an old order sold at; store required snapshots in the order document.

## 14. Summary

The document model organizes data into **nested structured documents**, where objects, arrays, and simple values coexist in one data unit. In MongoDB, **dot notation** queries fields deep inside objects; array queries match element values or properties; and **`$elemMatch`** enforces multiple conditions on the same element. Projection, sorting, and indexing round out the read path to serve application needs.

Effective design starts with the questions: **which parts are always read or updated together, which parts grow independently, and which fields does the application filter on most often?** From those answers, choose embedding vs. referencing, field structure, data rules, and appropriate indexes. The flexibility of the document model is truly valuable only when its structure accurately serves business access patterns.
