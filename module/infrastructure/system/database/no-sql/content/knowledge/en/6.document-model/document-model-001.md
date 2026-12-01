# Documents, Collections, Fields, and Nested Structures in NoSQL

In the **document data model**, data is organized into **documents** whose structure closely matches the objects an application works with. A document typically contains simple **fields** as well as composite structures such as nested objects or arrays. Multiple related documents are managed together within a **collection**.

This organization appears in document databases such as MongoDB and other document-oriented data stores. Although commonly illustrated using JSON, the exact details of data types, query syntax, update capabilities, and storage limits vary by product.

This lesson walks through the four foundational concepts **document → collection → field → nested structure**, then connects them to querying, updating, indexing, and practical data modeling.

## 1. From Business Object to Document

Suppose an e-commerce application needs to store an order. An order has an ID, a customer, a shipping address, and line items. Instead of splitting every attribute across multiple separate tables as in a normalized relational design, a document database allows representing parts that are frequently used together inside a nested object.

~~~json
{
  "_id": "order-1001",
  "customerId": "usr-007",
  "status": "PAID",
  "placedAt": "2026-11-14T08:00:00Z",
  "currency": "VND",
  "shipping": {
    "recipient": "Mai",
    "address": {
      "street": "12 Duong A",
      "city": "Da Nang",
      "country": "VN"
    },
    "method": "STANDARD"
  },
  "items": [
    {
      "lineId": "line-1",
      "sku": "sku-book-01",
      "name": "Sach A",
      "quantity": 2,
      "unitPrice": 100000
    },
    {
      "lineId": "line-2",
      "sku": "sku-pen-02",
      "name": "But B",
      "quantity": 3,
      "unitPrice": 50000
    }
  ],
  "totalAmount": 350000
}
~~~

This is **a single order document**, even though it has many fields and two line items. The objects inside `shipping` and `items` are **nested structures**; they do not automatically become independent documents with their own keys in another collection.

Hierarchical diagram of the document:

~~~text
Order document (_id: order-1001)
├── customerId: "usr-007"               [string field]
├── status: "PAID"                       [string field]
├── placedAt: "2026-11-14T08:00:00Z"    [timestamp represented as a string]
├── currency: "VND"                      [string field]
├── shipping                            [nested object]
│   ├── recipient: "Mai"
│   ├── address                          [object nested one level deeper]
│   │   ├── street: "12 Duong A"
│   │   ├── city: "Da Nang"
│   │   └── country: "VN"
│   └── method: "STANDARD"
├── items                               [array]
│   ├── element 0                        [line-item object]
│   │   ├── lineId, sku, name
│   │   └── quantity, unitPrice
│   └── element 1                        [line-item object]
│       ├── lineId, sku, name
│       └── quantity, unitPrice
└── totalAmount: 350000                  [numeric field]
~~~

The `placedAt` value is written as an ISO 8601 string so the example stays valid JSON. In production implementations, use the database's **native date/time type** if you need to compare timestamps, compute intervals, or index by time. For example, MongoDB supports BSON Date instead of strings.

## 2. The Four Concepts and Their Relationships

| Concept | Meaning | Example | Common Misconception |
| --- | --- | --- | --- |
| **Document** | Logical unit of data containing the fields and values of an object | Order document `order-1001` | A document is not equivalent to a physical file |
| **Collection** | Named group of documents managed and queried within the same scope | `orders`, `users`, `products` | A collection does not automatically enforce all the same constraints as a relational table |
| **Field** | Named attribute within a document or nested object | `status`, `shipping.method` | A field does not have to hold only a string or number |
| **Nested structure** | An object or array inside a document, which can span multiple levels | `shipping.address`, `items[]` | Nesting is not equivalent to a foreign-key relationship |

A document is typically identified by its own key. Multiple documents of the same kind are usually placed in a collection. Each document holds its own set of fields; a field's value can be simple data or a nested structure.

~~~text
Database: commerce
│
├── Collection: users
│   ├── Document: usr-007
│   │   ├── name
│   │   └── contact
│   │       ├── email
│   │       └── phone
│   └── Document: usr-008
│
├── Collection: products
│   ├── Document: sku-book-01
│   └── Document: sku-pen-02
│
└── Collection: orders
    ├── Document: order-1001
    │   ├── customerId
    │   ├── shipping
    │   │   └── address
    │   └── items[]
    │       ├── item 0
    │       └── item 1
    └── Document: order-1002
~~~

This diagram illustrates the **logical organization**. It does not describe which disk a document resides on, how many files it is stored in, how many replicas exist, or how the collection is sharded.

## 3. Document: A Structured Unit of Data

### 3.1. How Does a Document Differ from a Relational Table Row?

In a typical relational table, rows conform to the columns declared in the schema. In a document database, each document carries its own field-name–value pairs, so two documents in the same collection can have different sets of fields if the system and validation policy allow it.

Example of two customer documents:

~~~json
{
  "_id": "usr-007",
  "name": "Mai",
  "contact": { "email": "mai@example.invalid" },
  "preferences": { "language": "vi" }
}
~~~

~~~json
{
  "_id": "usr-008",
  "name": "An",
  "contact": {
    "email": "an@example.invalid",
    "phone": "+84000000001"
  },
  "loyaltyLevel": "GOLD"
}
~~~

Document `usr-008` has `contact.phone` and `loyaltyLevel`, which document `usr-007` does not have. This illustrates **schema flexibility**. However, the application still must know which fields are required, which are optional, and what value types are valid. "Flexible schema" does not mean "no data contract needed."

### 3.2. Common Data Types

A field does not only hold text. Common types include:

| Type Group | Example JSON Representation | Meaning |
| --- | --- | --- |
| String | `"PAID"` | Statuses, codes, display names |
| Number | `350000`, `4.5` | Quantities, measured values |
| Boolean | `true`, `false` | On/off flags |
| Null | `null` | Explicitly null value |
| Object | `{"city": "Da Nang"}` | Group of related attributes |
| Array | `["RED", "BLUE"]` | Ordered collection of elements |
| Date/time | `"2026-11-14T08:00:00Z"` | Time representation in JSON; the database may have a native date type |
| Binary, decimal, specialized IDs | No unified primitive representation in JSON | Usually product-specific extended types |

Standard JSON has a limited set of types. **MongoDB stores BSON**, which adds types such as `ObjectId`, `Date`, and `Decimal128`. Some other document systems store JSON or another internal representation. When exchanging data over a JSON API, BSON type information may need to be represented using **Extended JSON** or an appropriate conversion format.

**Monetary amounts** should use integers in the smallest currency unit (e.g., VND) or an exact decimal type per business requirements. Do not default to floating-point numbers for financial calculations.

### 3.3. Document Identifier Keys

Every document needs a way to be identified. In MongoDB, the `_id` field uniquely identifies a document **within a collection**. For example:

~~~text
orders:
    _id = "order-1001"
    _id = "order-1002"

users:
    _id = "usr-007"
    _id = "usr-008"
~~~

Two different collections can have the same `_id` value because MongoDB's uniqueness scope is the collection. The identifier field name and uniqueness rules are not identical across all document databases.

Distinguish among:

- **Document ID**: identifies a document.
- **Business key**: a business-meaningful identifier such as an order number or email; it may or may not match the document ID.
- **Partition/shard key**: used to distribute documents to the appropriate partition or node in a distributed system; it may differ from the document ID.
- **Reference ID**: a value stored in document A pointing to an entity in document B, such as `customerId`.

When an application changes a user's email, an independent and stable document ID ensures orders do not have to be modified just because the email changed.

## 4. Collection: Document Grouping and Management Boundary

A **collection** is a namespace and management scope for a set of documents. When an application asks to "fetch pending orders," it typically queries the `orders` collection and filters by the `status` field.

MongoDB example:

~~~javascript
// Select the "commerce" database in mongosh.
use commerce

// Count order documents with status PENDING.
db.orders.countDocuments({ status: "PENDING" })

// Read a single user by ID.
db.users.findOne({ _id: "usr-007" })
~~~

In the illustrative model, `users`, `products`, and `orders` are three collections. They are typically separated because their lifecycles, query patterns, constraints, indexes, and access permissions differ.

### Collections and SQL Tables: Close, Yet Not Identical

| Aspect | Collection in a Document Database | Table in a Typical RDBMS |
| --- | --- | --- |
| Storage unit | Document | Row |
| Record shape | Field sets can vary across documents, depending on validators | Conforms to the table's column list and constraints |
| Substructures | Can embed objects/arrays directly | Typically uses child tables and foreign keys; some RDBMSs also support JSON |
| Relationships | Usually modeled via embedding or reference IDs at the application layer | Well-defined foreign key and JOIN mechanisms |
| Indexes | Can index fields and nested paths | Indexes columns, expressions, or JSON depending on the system |
| Distribution | Collections can be sharded/replicated depending on the product | RDBMSs can also be partitioned/replicated |

Avoid two extreme assumptions: **a collection is not an exact replica of an SQL table**, and **a document database does not forbid schemas, joins, or transactions**. Specific capabilities depend on the product and how it is configured.

### Should One Collection Store Every Kind of Object?

No. Putting all users, orders, and products into a single collection and adding a `type` field solely to tell them apart makes query rules, indexing, validation, and access control hard to manage. However, having a collection hold several variants of the same object family is completely reasonable if there is a clear data contract.

For example, `payments` can hold both card payments and bank transfers, provided there is a discriminator field such as `method`, a contract for shared fields, and specific rules for each variant.

## 5. Field: Attributes, Values, and Paths

A **field** is a named attribute. In a document:

~~~json
{
  "_id": "order-1001",
  "status": "PAID",
  "shipping": {
    "method": "STANDARD",
    "address": {
      "city": "Da Nang",
      "country": "VN"
    }
  }
}
~~~

- `status` is a top-level (root) field.
- `shipping` is a top-level field whose value is an object.
- `method` is a field inside `shipping`.
- `address` is a field inside `shipping` that itself contains an object.
- `city` and `country` are fields at a deeper level.

A **field path** is a way to express the location of a field within the data tree. In MongoDB, dot notation represents nested fields, for example:

~~~text
status
shipping.method
shipping.address.city
shipping.address.country
~~~

The path `shipping.address.city` means "read the `city` field inside the `address` object, where `address` is inside the `shipping` object." That is a structural access operation, not a JOIN relationship.

### 5.1. A Missing Field Differs from a Null Field

The following two documents do not have the same meaning:

~~~json
{ "_id": "usr-101", "nickname": null }
~~~

~~~json
{ "_id": "usr-102" }
~~~

The first document has the `nickname` field with a value of `null`; the second document **does not have the `nickname` field**. There are also cases where a field holds an empty string `""` or an empty array `[]`.

In MongoDB:

~~~javascript
// Find only documents missing the nickname field.
db.users.find({ nickname: { $exists: false } })

// Find documents where nickname explicitly has the BSON null value.
db.users.find({ nickname: { $type: "null" } })

// Note: the following query matches both null and missing fields.
db.users.find({ nickname: null })
~~~

This distinction affects validation, update logic, and reporting. For example, "phone number not yet provided," "confirmed no phone number," and "data still loading" can be three distinct business states. Do not assume all of them are equivalent to `null`.

### 5.2. Field Names Are Part of the Data Contract

The application must standardize naming conventions, types, units of measurement, and the meaning of each field:

| Field | What the Contract Should Specify |
| --- | --- |
| `totalAmount` | What is the currency unit, integer or decimal, and does it include tax/shipping? |
| `status` | Valid values and allowed state transitions |
| `placedAt` | UTC or local time zone; native Date type or string |
| `customerId` | Canonical ID of which collection; is there a tenant scope? |
| `items.quantity` | Positive integer or are fractional quantities allowed? |
| `shipping.address.country` | ISO code or free-form country name? |

If one record stores `amount` in VND while another stores it in USD without a `currency` field, aggregations will produce wrong results even though the JSON is completely valid syntactically.

## 6. Nested Structures: Objects, Arrays, and Arrays of Documents

A strength of the document model is the ability to place related components close together in a tree structure. There are two forms of nesting to distinguish.

### 6.1. Embedded Object

An **embedded object** groups multiple fields into a single structured value:

~~~json
{
  "_id": "usr-007",
  "profile": {
    "fullName": "Mai",
    "contact": {
      "email": "mai@example.invalid",
      "phone": null
    }
  }
}
~~~

`profile` is an object nested in the document, and `contact` is an object nested inside `profile`. Accessing `profile.contact.email` means traversing three fields in order.

This form fits well when the attributes belong to the same entity, are usually read together, and share a similar lifecycle.

### 6.2. Array

An array is an **ordered** collection of elements. Elements can be strings, numbers, objects, or even other arrays depending on the system.

~~~json
{
  "_id": "product-11",
  "tags": ["education", "java", "database"],
  "prices": [120000, 110000, 100000]
}
~~~

`tags` is an array of strings; `prices` is an array of numbers. Element positions can be accessed by index in some APIs/query syntaxes. You should not use array indices as stable entity IDs because inserting, deleting, or reordering elements can shift positions.

### 6.3. Array of Embedded Documents

An order typically has an array of line items:

~~~json
{
  "_id": "order-1001",
  "items": [
    { "lineId": "line-1", "sku": "sku-book-01", "quantity": 2 },
    { "lineId": "line-2", "sku": "sku-pen-02", "quantity": 3 }
  ]
}
~~~

Each element `items[0]` and `items[1]` is an object; they do not have to be independent documents in another collection. They are stored **inside the parent document**.

`lineId` is a stable logical identifier for the line item, making it possible to find and update the right element even when the array order changes. In this example, `lineId` is not the `_id` of a separate document.

### 6.4. Nesting Depth Has a Cost

Very deep structures can be built, but "can be embedded" does not mean "everything should be embedded." Deep structures make writing queries, partial updates, validation, indexing, and handling schema changes more complex.

A document with an `orders` array growing unboundedly under a `customer` document is a sign to reconsider: document size bloats over time, every update touches a large document, and product size limits may be exceeded. In MongoDB, for example, each BSON document has its own size limit; other systems have different limits. Designs should account for the maximum possible size in advance.

## 7. Querying Documents and Nested Fields

This section uses **MongoDB Query Language** syntax for illustration, not a universal syntax applicable to every document database.

Assume `db.orders` contains the `order-1001` document from the beginning of the lesson.

### 7.1. Querying by Top-Level Fields

~~~javascript
// Paid orders.
db.orders.find({ status: "PAID" })

// Exactly one order by its _id key.
db.orders.findOne({ _id: "order-1001" })
~~~

Query results can return the entire document, meaning both `shipping` and `items` are included even if the application only cares about the order ID.

### 7.2. Querying Using Nested Paths

~~~javascript
// Orders with a shipping address in Da Nang.
db.orders.find({ "shipping.address.city": "Da Nang" })
~~~

The dot here denotes a **path to a nested field**. If you use `{ shipping: { address: { city: "Da Nang" } } }` to match the whole object, the semantics differ because the full object structure must match; using a field path is usually more appropriate when filtering by a single nested attribute.

### 7.3. Fetching Only Required Fields (Projection)

~~~javascript
db.orders.find(
  { status: "PAID" },
  {
    _id: 0,
    customerId: 1,
    totalAmount: 1,
    "shipping.address.city": 1
  }
)
~~~

Projection returns only the selected fields according to MongoDB's rules. Returning fewer fields makes the response smaller, but **it does not by itself prove that the engine reads fewer bytes from disk** in every situation; covered query capability depends on indexes and the execution path.

### 7.4. Querying Arrays of Objects and the Two-Condition Trap

In the example document at the start of the lesson, there are two elements: the book line has `quantity = 2` and the pen line has `quantity = 3`.

~~~javascript
// Find orders containing product sku-book-01 somewhere in items.
db.orders.find({ "items.sku": "sku-book-01" })
~~~

However, if you add another condition:

~~~javascript
db.orders.find({
  "items.sku": "sku-book-01",
  "items.quantity": { $gte: 3 }
})
~~~

This query **can match two different elements** within the same array: the first element has `sku-book-01`, and the second element has quantity 3. It does not require both conditions to hold on the **same line item**.

To require a single element to satisfy both conditions, use `$elemMatch`:

~~~javascript
db.orders.find({
  items: {
    $elemMatch: {
      sku: "sku-book-01",
      quantity: { $gte: 3 }
    }
  }
})
~~~

With the initial sample data, this last query **does not match** because the book has quantity 2. This is an important semantic distinction when working with an **array of embedded documents**.

### 7.5. Array of Scalars

Given a product:

~~~json
{
  "_id": "product-11",
  "tags": ["education", "java", "database"]
}
~~~

A MongoDB query such as `{ tags: "java" }` matches the document if any element of the array contains `"java"`. This differs from comparing the entire array for exact order and size. Operators such as `$all`, `$in`, and `$elemMatch` have distinct semantics; choose based on the specific business question.

## 8. Updating Nested Fields and Array Elements

Storing an order in a single document allows multiple changes to the **same order** to be performed in a single document update operation.

### 8.1. Updating a Deep Field by Path

~~~javascript
db.orders.updateOne(
  { _id: "order-1001" },
  {
    $set: {
      "shipping.address.city": "Hue"
    }
  }
)
~~~

`$set` with dot notation changes only the target field, without replacing the entire `shipping` object. Conversely, a statement like the following has a different meaning:

~~~javascript
db.orders.updateOne(
  { _id: "order-1001" },
  {
    $set: {
      shipping: { method: "EXPRESS" }
    }
  }
)
~~~

It **replaces the value of the entire `shipping` field**, causing previous fields such as `recipient` and `address` to no longer exist in that object. This is a common bug when applications confuse **merging fields** with **replacing an object**.

### 8.2. Updating the Exact Array Element

For example, changing the quantity of line `line-1` from 2 to 3:

~~~javascript
db.orders.updateOne(
  { _id: "order-1001" },
  {
    $set: {
      "items.$[line].quantity": 3
    }
  },
  {
    arrayFilters: [
      { "line.lineId": "line-1" }
    ]
  }
)
~~~

`$[line]` is an array element identifier variable, and `arrayFilters` selects the matching elements. This approach is clearer and safer than updating by index `items.0.quantity` when array order can change.

However, changing `quantity` from 2 to 3 must be accompanied by recalculating `totalAmount`, taxes, inventory, or business invariants. **The database does not automatically know these fields must stay synchronized** just because they are stored in one document.

### 8.3. Adding an Array Element

~~~javascript
db.orders.updateOne(
  { _id: "order-1001" },
  {
    $push: {
      items: {
        lineId: "line-3",
        sku: "sku-note-03",
        name: "Vo C",
        quantity: 1,
        unitPrice: 30000
      }
    }
  }
)
~~~

This operation illustrates appending an object to an array. If the system retries the request due to a timeout, repeating `$push` can create duplicate elements; the application needs **idempotency** mechanisms and `lineId` checks when business rules disallow duplicate lines.

### 8.4. Single-Document Atomicity

In MongoDB, a write operation on a **single document** is atomic. A single update statement modifying multiple fields in the same document can preserve the consistency of that operation itself. However, if a change spans **multiple documents**—such as creating an order and deducting inventory in a product document—you must examine the product's transaction capabilities and error-handling strategy.

For example, you can combine a version condition to prevent lost updates when two users edit concurrently:

~~~javascript
db.orders.updateOne(
  { _id: "order-1001", version: 4 },
  {
    $set: { status: "SHIPPED" },
    $inc: { version: 1 }
  }
)
~~~

If no document matches `version = 4`, the application must handle the case where **the version has changed or the order does not exist**. It must not assume the update succeeded and overwrite a newer state.

## 9. Embedding Data vs. Referencing Another Collection

A core decision in document modeling is: **what information belongs inside one document, and what should be a separate document?**

### 9.1. Embedding

Example of an order embedding its list of line items:

~~~json
{
  "_id": "order-1001",
  "customerId": "usr-007",
  "items": [
    { "sku": "sku-book-01", "name": "Sach A", "quantity": 2, "unitPrice": 100000 },
    { "sku": "sku-pen-02", "name": "But B", "quantity": 3, "unitPrice": 50000 }
  ]
}
~~~

**Benefits:** reading order details usually retrieves the related information in a single read; a single order update can modify multiple embedded fields together.

**Costs:** if the array grows without bound, the document becomes too large; if an embedded object is duplicated across many documents, updating shared information may require updating many places.

In this example, `name` and `unitPrice` on each line item can act as a **point-in-time snapshot**. Even if the product's name or price changes later, old orders still need to preserve the values from when the order was placed. This is a sound business reason to **intentionally embed a copy**, rather than syncing every value with the latest catalog.

### 9.2. Referencing

Customers generally exist independently of individual orders. Therefore, instead of embedding the entire user document into every order, an order can store:

~~~json
{
  "_id": "order-1001",
  "customerId": "usr-007",
  "items": [
    { "sku": "sku-book-01", "quantity": 2 }
  ]
}
~~~

Customer document:

~~~json
{
  "_id": "usr-007",
  "name": "Mai",
  "email": "mai@example.invalid",
  "membership": "GOLD"
}
~~~

`customerId` is a **logical reference** to an entity outside the order. A document database does not automatically enforce a foreign key constraint simply because a field is named `customerId`. The application must ensure the key points to a valid entity and handle cases where the referenced object has been deleted or is no longer accessible.

### 9.3. Decision Table

| Scenario | Usually Favors | Reason |
| --- | --- | --- |
| Shipping address at the time of order placement | **Embedding** | Needs to preserve the exact address used for the historical transaction |
| Line items in an order with a reasonable bound | **Embedding** | Usually read and updated together with the order |
| Independent product catalog reused by many orders | **Referencing** | Has its own lifecycle and current attributes |
| Millions of access events for a single account | **Separate document/collection** | Embedded arrays should not grow without bound |
| Small settings used only alongside the user profile | **Embedding** | Profile and settings are read together |
| Records shared across multiple tenants/workflows | **Usually referencing** | Helps manage permissions and independent updates |
| Summary metrics frequently read with the main document | **Precomputing/controlled embedding** | Reduces recomputation queries, though derived data must be managed |

There is no rule to "always embed" or "always reference." Decide based on **business relationships**, **query patterns**, **update frequency**, **maximum element count**, and **required consistency guarantees**.

## 10. Indexing Fields and Nested Structures

If you frequently filter orders by city, scanning the entire `orders` collection can be expensive. Many document databases support creating indexes on field paths. MongoDB example:

~~~javascript
db.orders.createIndex({ "shipping.address.city": 1 })
~~~

The query:

~~~javascript
db.orders.find({
  "shipping.address.city": "Da Nang"
})
~~~

can use this index depending on the query optimizer and data distribution. The `1` indicates ascending sort order in a MongoDB index, not an array element index.

### 10.1. Indexing Arrays (Multikey Index)

MongoDB can create a **multikey index** when the indexed field contains an array:

~~~javascript
db.orders.createIndex({ "items.sku": 1 })
~~~

This allows queries searching for orders containing a given SKU to avoid scanning every document. However, indexing array fields often generates many index entries; large arrays and frequent writes can increase storage, write, and index maintenance costs.

### 10.2. Compound Indexes

For example, an admin dashboard frequently fetches a customer's orders sorted by most recent:

~~~javascript
db.orders.createIndex({
  customerId: 1,
  placedAt: -1
})
~~~

A compound index fits queries that filter by `customerId` and sort by `placedAt`, provided timestamps are stored in an appropriate date/time type and the query satisfies the engine's index usage rules.

**Do not index every field**: each index consumes memory/disk space and increases write amplification on updates. Start from actual queries and inspect execution plans, data selectivity, and performance statistics.

### 10.3. Indexes Differ from Collections and Fields

A field can exist without being indexed. A collection can hold millions of documents while having only a few indexes. And an index on `shipping.address.city` does not turn `address` into an independent collection. These are distinct technical layers.

## 11. Flexible Schemas and Controlling Structural Evolution

Document databases generally make it convenient to add fields as the application evolves. For example, version 1 stores:

~~~json
{
  "_id": "usr-007",
  "name": "Mai",
  "email": "mai@example.invalid"
}
~~~

The next version moves `email` into `contact` and adds `notificationPreferences`:

~~~json
{
  "_id": "usr-007",
  "name": "Mai",
  "contact": {
    "email": "mai@example.invalid"
  },
  "notificationPreferences": {
    "emailEnabled": true
  },
  "schemaVersion": 2
}
~~~

During the transition period, the collection may contain both version 1 and version 2 documents. The application must have rules for reading old data, migrating it, and writing new data.

### 11.1. Three Approaches to Schema Evolution

1. **Compatible reads:** readers check `schemaVersion` or field presence to handle both old and new formats.
2. **Backfill:** migrate old documents in batches and write results with version checks so concurrent updates are not overwritten.
3. **Write only the new structure:** from a chosen cutover point onward, new writers always produce the current schema version; only remove old read branches after data migration is complete and verified per system procedures.

In addition, **schema validation** can be used at the database or application layer to reject documents with wrong types, missing required fields, or invalid data. Cross-field validations such as "`totalAmount` must equal the sum of line items" typically require additional business logic.

### 11.2. Designing with Variants

If a `payments` collection stores multiple payment types, you can use a discriminator field:

~~~json
{
  "_id": "payment-1001",
  "method": "CARD",
  "card": {
    "network": "VISA",
    "last4": "1234"
  }
}
~~~

~~~json
{
  "_id": "payment-1002",
  "method": "BANK_TRANSFER",
  "bankTransfer": {
    "bankCode": "BANK-A",
    "reference": "REF-205"
  }
}
~~~

Both have `_id` and `method`, while method-specific data resides in its corresponding object. The data contract should clearly specify: if `method = CARD`, which fields are required, whether `bankTransfer` is allowed, and how invalid values are handled.

These payment examples are purely for data modeling illustration; sensitive card details should never be stored carelessly in documents. The `last4` field represents only the last four digits to illustrate a display attribute.

## 12. The Document Model in Distributed Systems

Documents, collections, and fields are **logical** concepts. As a database scales, they also relate to physical storage and distribution.

~~~text
Application
  |
  v
Database / namespace
  |
  +-- Collection: orders
  |     |
  |     +-- Document order-1001 (shipping, items, ...)
  |     +-- Document order-1002
  |     +-- Document order-1003
  |
  +-- Collection: users
        |
        +-- Document usr-007
        +-- Document usr-008

Below the logical layer:
  - indexes accelerate query paths
  - partitions/shards determine where data lives (if sharded)
  - replicas maintain copies for availability/reads (if deployed)
  - nodes/clusters run the storage components
~~~

Documents in a single collection can be placed across multiple partitions, and partitions can have replicas. **A document is not by default a single file, a single shard, or a single replica.** Likewise, **a collection does not necessarily reside on a single machine**.

If an operation primarily reads and updates information belonging to one document, embedding can reduce coordination across multiple records. If the business logic must modify multiple independent documents, you must examine the product's transaction capabilities, consistency policies, and distributed architecture. The document model organizes data by entity, but it does not eliminate the cost of coordinating across multiple entities.

## 13. Common Modeling Mistakes

### 13.1. Embedding Unbounded Lists in a Single Document

~~~json
{
  "_id": "usr-007",
  "allOrders": [
    "... thousands or millions of orders ..."
  ]
}
~~~

If the list grows continuously, reading the user profile pulls in unnecessary data, updates put pressure on the document, and it risks hitting document size limits. Usually, orders should be stored in a separate collection keyed by `customerId`, then queried with an appropriate index.

### 13.2. Duplicating Frequently Changing Data Without Rules

Embedding `customer.email` into 500 orders may make display convenient, but if the UI must always reflect the current email, updating one email could require rewriting many documents. Decide whether embedded data is a **historical snapshot** or a **copy that must stay synchronized**; the two cases require different update strategies.

### 13.3. Overusing Deep Nesting Instead of Query-Driven Design

A multi-level document such as `company.departments[].teams[].members[].activity[]` might seem convenient because it keeps "everything in one place," but querying one member's activities becomes hard to index, hard to update, and hard to authorize per member. Consider separating entities that have distinct lifecycles and access frequencies.

### 13.4. Replacing an Entire Object When You Only Meant to Update One Field

Using `$set: { shipping: { method: "EXPRESS" } }` in MongoDB replaces the contents of `shipping`. If you want to keep `address` and `recipient`, update the specific path `shipping.method` or perform an intentional transformation.

### 13.5. Misunderstanding Array Queries

The conditions `items.sku = A` and `items.quantity >= 3` can match two different elements in the same array. When you need to check the **same element**, use the appropriate operator such as `$elemMatch` in MongoDB.

### 13.6. Confusing a Missing Field with a Null Value

If an application defaults every missing `emailVerified` field to `false`, it may accidentally treat data that was "never verified" as a recorded verification decision. The design should explicitly define the semantics of **missing**, **null**, and concrete values.

### 13.7. Treating a Collection as Forever Schema-Free

If each service writes `totalAmount` in a different type (string, number, object), queries become difficult and error rates rise. Even though a collection allows structural variation, establish field conventions, validators, versioning, and contract tests between producers and consumers.

### 13.8. Embedding Sensitive Data in Shared Documents

A large document can mix public information with phone numbers, addresses, or private secrets. If an API returns the whole document to clients, sensitive details can leak due to incomplete projections or authorization checks. Restrict returned fields, enforce entity- and attribute-level access control, and consider separating data with different access tiers.

## 14. Choosing Structures Based on Real Query Patterns

A good document design should start from the screens and operations the application must support.

| Requirement | Modeling Suggestion |
| --- | --- |
| View an order along with its shipping address and line items | One `orders` document with `shipping` and a bounded `items` array |
| Find all orders for a customer | `orders.customerId` as a reference, indexed by customer and timestamp |
| Update a customer's current contact info | `users` document storing `contact`, referenced by a stable ID |
| Preserve product price at the time of order placement | Snapshot `name` and `unitPrice` in `orders.items[]` |
| View multi-year history with millions of events | Separate events collection, partitioned/indexed by query pattern |
| Filter orders by delivery city | Path `shipping.address.city` with an index if the workload requires it |
| Find line items matching both SKU and quantity | Array element query with same-element semantics, e.g., `$elemMatch` |

Also account for **read/write frequency**, **maximum document count**, **maximum document size**, **data distribution**, **consistency**, and **authorization requirements**. Do not choose embedding merely because JSON supports deep nesting.

## 15. Thought Exercises

### Exercise 1: Identifying Data Levels

Given the document:

~~~json
{
  "_id": "course-01",
  "title": "NoSQL Basics",
  "metadata": {
    "language": "vi",
    "level": "BEGINNER"
  },
  "lessons": [
    { "id": "l1", "title": "Documents", "minutes": 20 },
    { "id": "l2", "title": "Collections", "minutes": 25 }
  ]
}
~~~

**Question:** How many top-level documents are there? Is `metadata` a field or a collection? What is `lessons[1].minutes`?

**Suggested answer:** This is **one top-level document** with `_id = course-01`. `metadata` is a field whose value is an object, not a collection. `lessons[1].minutes` is the `minutes` field inside the second object of the `lessons` array; its value is 25.

### Exercise 2: Path Querying

Using the order from the start of the lesson, filter orders by city `Da Nang` and return only `_id`, `status`, and `totalAmount`. Write the MongoDB query.

**One way to write it:**

~~~javascript
db.orders.find(
  { "shipping.address.city": "Da Nang" },
  { _id: 1, status: 1, totalAmount: 1 }
)
~~~

### Exercise 3: Distinguishing Two Array Queries

An order has two line items: `{sku: "A", quantity: 1}` and `{sku: "B", quantity: 5}`. A query requires `items.sku = "A"` and `items.quantity >= 5`. Can it match?

**Suggested answer:** Yes, it can match if the two conditions are evaluated across **two different elements** under MongoDB's semantics. If you want to find a single line item that has both `sku = "A"` and `quantity >= 5`, use `$elemMatch`; with that data, it will not match.

### Exercise 4: Embedding vs. Referencing?

An application has one user document and 200,000 activity records per user, continuing to grow daily. Should all activities be embedded into the `users.activities[]` array?

**Suggested answer:** Usually no. This is an unbounded one-to-many relationship, so consider a separate activities collection storing `userId` and a timestamp key for querying by user. You can keep a bounded set of the most recent activities in the user document if the application needs fast access and has a clear update mechanism.

### Exercise 5: Schema Versioning

The `profiles` collection has old documents using `email` at the root level and new documents using `contact.email`. While the system is still serving read/write traffic, what needs to be prepared?

**Suggested answer:** Readers must support both structures during the transition; new writers use the unified schema; backfill old documents in batches with concurrency control; after sufficient reconciliation, enable the validator and remove the old read path once no dependent data remains.

### Exercise 6: Atomicity

One operation transitions an order to status `PAID` while updating `paidAt` in the same document. Another operation must decrement inventory in a product document. Can you infer a single atomic transaction across both simply because both are documents?

**Suggested answer:** No. Updating multiple fields **within a single document** has its own guarantee scope; updating **multiple documents** requires the specific system's transaction capability or a coordination, retry, and reconciliation strategy.

## 16. Master the Four Layers Before Designing Further

- **Document:** a logical unit of information with an identifier, composed of fields and values.
- **Collection:** a named group of documents that can be queried, indexed, and schema-controlled according to the product's mechanisms.
- **Field:** an attribute of a document; its value can be simple or composite, and nested fields can be accessed by path.
- **Nested structure:** objects and arrays inside a document; helps model components that are read and updated together.

When reviewing a document-oriented NoSQL design, ask in order: **what entity does one document represent, why do these documents belong in this collection, which fields carry business meaning, how do nested structures grow, and do real queries read/update them together?** Those questions turn "knowing how to write JSON" into **designing a document model that fits the application**.
