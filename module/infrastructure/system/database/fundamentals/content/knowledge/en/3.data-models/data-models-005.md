# Document Model: Nested Structures, Embedding, and Referencing

## 1. What Problem Does the Document Model Solve?

In the **Data Models** chapter of the **DATABASE_FUNDAMENTALS** course, the *document model* is a popular way of organizing data in non-relational database systems. Rather than starting with multiple tables and rows, the system stores **documents** made up of field name–value pairs. A document can contain nested sub-objects and arrays of elements.

Picture an order details screen: the user wants to see order info, the shipping address, and the purchased items. While the relational model typically stores this information across multiple tables linked by keys, the document model can place pieces of data read together **inside a single order document**.

This approach is especially useful when data parts have clear ownership and are frequently read and updated together. That does not mean everything should be embedded: customers, shared products, or unboundedly growing lists may be better suited to **referencing**.

After this lesson, learners will be able to:

- Explain documents, collections, nested objects, arrays, and identifier fields.
- Distinguish **embedding** from **referencing** when expressing data relationships.
- Choose how to organize data based on read/write patterns, element counts, lifecycles, and consistency.
- Write simple query and update examples for nested data.
- Recognize the limits of large documents, duplicated data, and reference maintenance.

Examples use **MongoDB/mongosh** syntax for illustration. The design ideas apply broadly across many document databases, though size limits, transaction capabilities, schema validation, and query syntax must be checked per DBMS.

## 2. Documents, Collections, and Nested Structures

### 2.1. What Is a Document?

A document is a unit of data containing fields whose values can be primitive types or composite structures. A document database typically groups similar documents into a **collection**.

Example of a customer document:

```javascript
{
  _id: "C001",
  fullName: "Nguyễn An",
  email: "an@example.com",
  contact: {
    phone: "0900000000",
    preferredChannel: "email"
  },
  addresses: [
    {
      label: "Nhà",
      city: "Đà Nẵng",
      street: "12 Lê Lợi"
    },
    {
      label: "Văn phòng",
      city: "Huế",
      street: "8 Trần Hưng Đạo"
    }
  ],
  active: true
}
```

The document above has four structural forms to recognize:

| Component | Example | Meaning |
| --- | --- | --- |
| Identifier field | `_id: "C001"` | Uniquely identifies the document within the collection. |
| Scalar-value field | `fullName`, `email`, `active` | Strings, numbers, booleans, timestamps, etc. |
| **Nested object** | `contact: { ... }` | Groups related attributes into a sub-structure. |
| **Array** | `addresses: [ ... ]` | Holds multiple values or sub-objects; elements can be added/removed. |

The notation above resembles JSON for readability. In MongoDB, documents are stored in **BSON**, supporting types beyond plain JSON, such as dates and ObjectId. For example, in `mongosh`, `ISODate("2026-12-01T02:00:00Z")` can represent timestamps and `ObjectId(...)` an auto-generated identifier. `_id` is a mandatory field for stored documents; if omitted, MongoDB typically generates an ObjectId automatically.

**Nested structure** is a characteristic of how data is represented. **Embedding** is a design decision to place dependent object data directly inside a parent document. The two concepts are related but not identical: seeing a sub-object does not by itself mean that storage layout fits the business domain.

### 2.2. What Does Flexible Schema Mean?

Two documents in the same collection can have different sets of fields. For instance, one customer has `contact.phone` while another has only an email. This supports data with optional attributes and requirements that evolve over time.

However, **flexibility does not mean no schema is needed**. The application still needs to know which fields are required, which data types are valid, and which fields can be absent. MongoDB supports schema validation using validators such as `$jsonSchema`; additionally, application-layer checks and strategies for evolving data structures on new releases are still required.

## 3. Embedding: Keeping Related Data in the Same Document

**Embedding** means storing all or part of a child object's information inside the parent document. A natural example is the shipping address **at order placement time** and the line items of an order.

Suppose a sales system has three collections: `customers`, `products`, `orders`. We first create two referenced documents:

```javascript
db.customers.insertOne({
  _id: "C001",
  fullName: "Nguyễn An",
  email: "an@example.com"
});

db.products.insertMany([
  {
    _id: "P101",
    name: "Bình giữ nhiệt",
    currentPriceVnd: 130000
  },
  {
    _id: "P102",
    name: "Sổ tay",
    currentPriceVnd: 45000
  }
]);
```

Next, create an order document:

```javascript
db.orders.insertOne({
  _id: "O5001",
  customerId: "C001",
  createdAt: ISODate("2026-12-01T02:00:00Z"),
  status: "PENDING",
  shippingAddress: {
    recipient: "Nguyễn An",
    city: "Đà Nẵng",
    street: "12 Lê Lợi"
  },
  items: [
    {
      productId: "P101",
      productName: "Bình giữ nhiệt",
      quantity: 2,
      unitPriceVnd: 120000
    },
    {
      productId: "P102",
      productName: "Sổ tay",
      quantity: 1,
      unitPriceVnd: 45000
    }
  ],
  itemsValueVnd: 285000
});
```

**Reading the document structure above:**

- `orders` is the collection; `O5001` is the order's `_id`.
- `shippingAddress` is an **embedded** object. It stores the address used for this specific order.
- `items` is an array of **embedded line items**. Each element includes the product, quantity, and locked-in unit price.
- `customerId` and `items[].productId` are **references** to documents in other collections.
- `productName` and `unitPriceVnd` are **point-in-time snapshots**. They remain valid even when the current name or price in `products` changes.
- `itemsValueVnd` is a **precomputed value** from the line items: `2 × 120000 + 1 × 45000 = 285000` VND. If this value is stored, the application must keep it consistent with `items`.

The diagram below highlights where data is embedded and where only reference IDs are kept:

```mermaid
flowchart LR
    O["orders / O5001"]
    A["shippingAddress<br/>Address at order time"]
    I["items[]<br/>Line items and locked price"]
    C["customers / C001"]
    P["products / P101, P102"]
    O -->|"embed"| A
    O -->|"embed"| I
    O -. "customerId: reference" .-> C
    I -. "productId: reference" .-> P
```

Key point: **a single document can combine embedding and referencing**. This is usually a more practical design than forcing everything to be embedded or everything to be referenced.

### 3.1. Benefits of Embedding

1. **Convenient reads aligned with business screens.** Opening order O5001 immediately gives the address and line items without assembling rows from another collection.
2. **Data locality.** Parts belonging to the same order sit together conceptually and are typically processed together.
3. **Single-document updates are atomic** in MongoDB: one command modifying multiple fields of the same document applies either completely or not at all.
4. **Preserves historical context.** Changing a customer's current address or a product's current price does not automatically alter past order data.

### 3.2. Costs of Embedding

- **Data duplication:** product names or addresses may appear across many orders. This can be a necessary snapshot, or redundant data if global synchronization is required.
- **Document bloat:** continuously growing arrays—such as every view, every comment, or every lifetime order of a customer—make documents grow ever larger.
- **Write contention:** multiple processes modifying the same large document can increase conflicts or resource contention.
- **Fan-out updates:** if shared information is embedded and every copy must update together, many documents must be updated.

For example, embedding **an entire order history** inside a customer document may look convenient for viewing what a customer bought. Yet one customer can have tens of thousands of orders; the array grows indefinitely and updating, paginating, and storing it becomes unmanageable. In that scenario, creating separate order documents with `customerId` is a sturdier choice.

## 4. Referencing: Linking by Identifier

**Referencing** means storing the ID of another document instead of copying all of its data into the current document. In our example:

```javascript
// An order referencing a customer:
{ _id: "O5001", customerId: "C001" }

// An embedded line item referencing a product:
{ productId: "P101", quantity: 2, unitPriceVnd: 120000 }
```

`customerId` points to `customers._id`; `productId` points to `products._id`. When the latest customer info is needed, the application reads `customers` by ID; when the latest catalog info is needed, it reads `products`.

In MongoDB, **storing an ID field does not automatically create a foreign key constraint like in a relational database**. If customer C001 is deleted, an order with `customerId: "C001"` can still remain. To avoid orphan references, the application needs deletion/archiving rules, business checks, or to execute related changes within an appropriate transaction.

### 4.1. Why Does Referencing Fit Shared Objects?

Product P101 may appear in thousands of orders. If every order stored the product's full description, images, and current inventory, data would be duplicated and current information would be hard to synchronize. Storing `productId` lets common info be read from one place.

However, when computing the total of an **old order**, you must not read `products.currentPriceVnd`: the catalog has risen to 130,000 VND, whereas the customer bought P101 at a locked price of 120,000 VND. Therefore, the hybrid design:

- **References `productId`** to know which product was purchased and look up catalog info when needed.
- **Embeds `productName`, `unitPriceVnd`** in the line item to preserve the historical transaction's name and price.

The embedded data here carries independent meaning as a **"transaction snapshot,"** not a copy that must stay in sync with the catalog at all times.

### 4.2. Benefits and Costs of Referencing

| Benefits | Costs to Account For |
| --- | --- |
| Individual documents stay smaller; avoids embedding unbounded arrays | Requires extra queries or join steps when reading multiple objects together. |
| Shared information has a clear place of management | Can incur multiple round-trip reads between application and DBMS. |
| Objects have independent lifecycles and are easy to update | Validity of reference IDs must be maintained via logic or custom mechanisms. |
| Fits many-to-many relationships or very large item counts | If business rules require updating multiple documents together, cross-document consistency must be solved. |

Do not equate referencing with automatic foreign keys, and do not conclude that the document model "has no JOIN." MongoDB provides `$lookup` to join data across collections; the difference lies in how design and execution depend on access patterns.

## 5. Choosing Embedding vs. Referencing: Start from How the Application Uses Data

There is no rule saying "if it's one-to-many, always embed." Evaluate **together** record counts, access frequency, data lifecycle, rate of change, and transaction requirements.

| Design Question | Leaning Toward **Embedding** | Leaning Toward **Referencing** |
| --- | --- | --- |
| How many child objects are in the relationship? | One-to-one or one-to-few, predictably bounded count | One-to-very-many, continuously generated, or unboundedly growing |
| Is it usually read together with the parent document? | Almost always read together | Usually only individual parts needed, filtered/paginated independently |
| Does the child object have an independent lifecycle? | Tightly bound to the parent object | Can exist, be managed, or be shared independently |
| Must they be updated together? | Usually updated as a single unit | Independent update streams, multiple writers |
| Do fields frequently change everywhere? | Historical snapshots are allowed to stay unchanged | Need a single source of current truth to avoid syncing many copies |
| Size / write contention? | Small, stable, few concurrent writers | Large, fast-growing, or updated by many processes |

A pragmatic decision process:

1. **Sketch key queries first.** For example, the order details screen always needs line items; customer search needs email; product reports need orders and products.
2. **Define ownership boundaries.** An order's shipping address belongs to that order; the product catalog is a shared object.
3. **Estimate element growth over time.** An order usually has a finite number of lines; a customer's activity history can grow without end.
4. **Determine what must be consistent in a single write.** Fields within one order must change together; different documents may require multi-document transactions.
5. **Accept hybrid solutions.** Embed data for reading and historical capture; reference shared entities.
6. **Measure real queries.** When data or volume changes, use indexes, test queries, and performance metrics to revisit decisions.

### Typical Scenarios

| Scenario | Often Reasonable Choice | Reason |
| --- | --- | --- |
| User profile with display settings | Embed `preferences` | Small, tightly coupled to user, usually read with profile. |
| Order and shipping address at placement time | Embed snapshot `shippingAddress` | History must not change when customer edits default address. |
| Order and product line items | Embed `items[]` if line count has a reasonable bound | Read together and updated at order level. |
| Order and customer | Reference `customerId` | One customer has very many orders; customer has its own lifecycle. |
| Product and hundreds of thousands of reviews | Reviews as separate documents referencing `productId` | Long-term growth, needs independent pagination and moderation. |
| Article with very few category tags | Can embed an array of tag names | Small and usually read with the article; if tags are shared objects with metadata, consider referencing. |

**Note on DBMS limits:** MongoDB enforces a BSON document size limit (typically 16 MiB); even before hitting that limit, large arrays can cause unreasonable read and write load. Therefore, avoid designing an unboundedly growing document simply because it looks small initially.

## 6. Querying Nested Data

With the inserted order document O5001, you can use *dot notation* to query fields inside sub-objects or inside array elements.

### 6.1. Reading by Nested Object Fields

```javascript
// Find orders shipped to Đà Nẵng.
db.orders.find({
  "shippingAddress.city": "Đà Nẵng"
});

// Get list of a customer's orders, projecting needed display fields.
db.orders.find(
  { customerId: "C001" },
  { _id: 1, createdAt: 1, status: 1, itemsValueVnd: 1 }
).sort({ createdAt: -1 });
```

The path after the dot specifies how to reach the sub-field; with `"shippingAddress.city"`, MongoDB does not need a separate addresses collection just to filter by city.

### 6.2. Searching Inside Arrays and Notes on `$elemMatch`

```javascript
// Orders containing at least one line item for product P101.
db.orders.find({
  "items.productId": "P101"
});

// Orders with the SAME line item being both P101 and having quantity >= 2.
db.orders.find({
  items: {
    $elemMatch: {
      productId: "P101",
      quantity: { $gte: 2 }
    }
  }
});
```

Avoid writing two independent conditions like:

```javascript
db.orders.find({
  "items.productId": "P101",
  "items.quantity": { $gte: 2 }
});
```

In the last query, the product condition could match the **first array element**, while the quantity condition matches **another element**. To force both conditions to apply to the same line item, use `$elemMatch`.

### 6.3. Joining Referenced Data

When the customer's latest name is needed, `$lookup` can be used:

```javascript
db.orders.aggregate([
  { $match: { _id: "O5001" } },
  {
    $lookup: {
      from: "customers",
      localField: "customerId",
      foreignField: "_id",
      as: "customer"
    }
  },
  { $unwind: "$customer" },
  {
    $project: {
      _id: 1,
      status: 1,
      "customer.fullName": 1
    }
  }
]);
```

`$lookup` fetches documents from `customers` whose `_id` matches `orders.customerId` and places the result in the `customer` array; `$unwind` turns a single-element array into an object for presentation. If no customer is found, `$unwind` as written above drops the order document from the result; that behavior must be considered if the system allows retaining orders of deleted customers.

References can also be resolved via two queries in the application; whether to use `$lookup` depends on query characteristics and performance, rather than a fixed rule.

## 7. Updating Documents, Atomicity, and Consistency

MongoDB guarantees **every write operation on a single document is atomic**, even when it updates multiple fields within that document. For a `PENDING` order, you can mark it paid and record the timestamp in a single operation:

```javascript
db.orders.updateOne(
  { _id: "O5001", status: "PENDING" },
  {
    $set: {
      status: "PAID",
      paidAt: ISODate("2026-12-01T02:15:00Z")
    }
  }
);
```

The `status: "PENDING"` filter prevents a second update once the order is no longer awaiting payment. The application must inspect `matchedCount` and `modifiedCount` to know whether the operation actually applied; in real payment flows, verifying events from the payment gateway and preventing duplicate processing are also needed.

**Atomicity boundaries must be understood precisely:**

- One `updateOne` modifying multiple fields of **one document**: atomic.
- Two consecutive `updateOne` commands on the same document: **not automatically a single shared atomic transaction**.
- Simultaneously updating an order, inventory in a product document, and a balance in another document: requires ensuring consistency across **multiple documents**; MongoDB supports multi-document transactions in suitable deployment topologies, but transactions must be designed and used deliberately.

This helps explain why placing fields that must update together inside one document can reduce complexity. However, **do not lump many large entities into one document just to avoid transactions**: size, lifecycles, and concurrency can make the cost outweigh the benefit.

### How Must Precomputed Data Be Preserved?

The `itemsValueVnd` field in the example is controlled redundancy. If a new line item is added using `$push` onto `items` while forgetting to update `itemsValueVnd`, reports will be wrong.

Two common design options exist:

- **Compute on read:** do not store `itemsValueVnd`; compute from `items[].quantity × items[].unitPriceVnd` when needed. Lower risk of drift, at the cost of computation.
- **Store precomputed value:** faster reads, but must remain synchronized with `items` via an atomic update operation or appropriate consistency control workflow.

Choosing an option depends on read/write frequency, array size, and accuracy requirements, rather than a rigid normalization rule.

## 8. Indexes, Schemas, and Operations in the Document Model

### 8.1. Creating Indexes for Actual Access Paths

Nested data can still be indexed. For example:

```javascript
// Find orders by customer, newest first.
db.orders.createIndex({ customerId: 1, createdAt: -1 });

// Find orders containing a product.
db.orders.createIndex({ "items.productId": 1 });

// Filter by shipping city.
db.orders.createIndex({ "shippingAddress.city": 1 });
```

An index on `items.productId` is an example of a **multikey index** when the indexed field contains an array; one document with multiple array values can contribute multiple keys to the index. Indexes accelerate certain queries, but consume memory/storage and add write overhead. Do not create every conceivable index; evaluate real queries using plan analysis tools such as `explain()`.

To reduce unnecessary data transfer and reading, queries can use **projection** to return only required fields. Yet projection does not replace proper document design when a document contains unboundedly large arrays.

### 8.2. Controlling Data Structure

A collection being able to hold varied structures does not mean the application should accept arbitrary data. Example of a simple schema validator when **creating a new `orders` collection**:

```javascript
// Use only when the "orders" collection does not yet exist.
db.createCollection("orders", {
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["customerId", "status", "items"],
      properties: {
        customerId: { bsonType: "string" },
        status: { enum: ["PENDING", "PAID", "CANCELLED"] },
        items: { bsonType: "array", minItems: 1 }
      }
    }
  }
});
```

This snippet illustrates requiring certain mandatory fields and disallowing orders with an empty `items` array. It **does not yet** validate per-line quantities, totals, whether the customer exists, or whether a paid status has supporting payment records. Production models need fuller validators and business rules at the appropriate layers. For an existing collection, changing the validator requires using the appropriate collection-modification mechanism (such as `collMod` in MongoDB) rather than rerunning `createCollection`.

### 8.3. Versioning Schema Changes

Suppose version 1 only has `shippingAddress.city` and `street`; later `postalCode` is added. Some historical documents may lack the new field. The application needs to:

1. Specify whether the new field is optional or required for **new data**.
2. Handle old documents on read (sensible default or displaying "unavailable").
3. When needed, run a controlled data migration and assess impact before tightening validators.
4. Consider `schemaVersion` inside documents if many complex changes occur, so each version can be interpreted properly.

Do not assume every document has every field just because today's sample data does. A flexible schema requires **discipline in versioning and data contracts**.

### 8.4. Access Boundaries, Backups, and Data Observability

Placing data in one document does not remove authorization requirements. An order read query may return address, phone number, and purchase details; the application must check order ownership and return only fields matching the caller's permissions. Systems also need backups, recovery, error monitoring, and to avoid logging unnecessary personal data.

## 9. Comparison with the Relational Model

| Aspect | Relational Model | Document Model |
| --- | --- | --- |
| Basic organizational unit | Tables, rows, columns | Collections, documents, fields |
| Multi-level data | Typically expressed across multiple tables and foreign keys | Can be expressed directly via nested objects/arrays |
| Combining data | `JOIN` by keys | Embed to read together, reference with optional `$lookup`/multiple queries |
| Referential integrity | Declarative FK mechanisms in common relational DBMSs | Reference IDs normally lack automatic FKs in MongoDB |
| Schema | Typically strictly declared at the table level | Can vary across documents, while supporting validators |
| Transaction scope | Many relational DBMSs support multi-row/table transactions | MongoDB writes single documents atomically and also supports multi-document transactions |
| Query-driven design | Normalization is often the starting point; further optimized as needed | Weigh embedding/referencing early based on read/write patterns and document boundaries |

**There is no absolute opposition.** A relational DBMS can support JSON columns; a document DBMS can join data, validate schemas, and run transactions. Technology choices must be based on integrity needs, access patterns, scale, operability, and team skills. Many systems combine different data models for different needs.

## 10. Common Mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Embedding all orders into one customer document | Document grows unboundedly, hard to paginate and update | Create separate order documents and store `customerId`. |
| Referencing every field, including the order's locked shipping address | Requires extra reads; updating current address can erase history without a snapshot | Embed the shipping address at order placement time. |
| Copying current price but using it to calculate old orders | Historical reports change when the price list changes | Store `unitPriceVnd` locked at order time and distinguish it from current catalog price. |
| Assuming a reference ID equals an FK | Dangling/not-found references can appear | Design deletion policies and link checks. |
| Assuming two document update commands form one transaction | Failure between the two commands leaves data out of sync | Combine updates into one atomic operation when appropriate, or use a transaction. |
| Storing precomputed totals without syncing when line items change | Totals and line details contradict each other | Compute on read or update in a controlled manner. |
| Ignoring array/document limits | Slow queries, bloated documents, hard to scale | Bound embedded element counts or split elements into separate documents. |
| Treating "flexible schema" as needing no validation | Wrong types and missing fields are hard to handle | Use validation, data contracts, and version upgrade strategies. |

## 11. Applied Exercises

**Scenario A — Online Learning App:** Each course has a title, display settings, a list of lessons, and hundreds of thousands of user learning enrollments. Which parts would you store embedded, and which parts referenced? Why?

**Scenario B — Social Network:** Each post can have a million comments. Initially the designer stored `comments: [ ... ]` inside the post document. What is the biggest risk? How should it be redesigned to still fetch a post's comments newest-first?

**Scenario C — Orders:** After placing an order, a customer changes their default address. Should the system update `orders.shippingAddress` on old orders? If an admin wants to see the customer's current email, where should it be read from?

**Scenario D — Array Query:** You need to find orders having the same line item with `productId = "P101"` and `quantity >= 2`. Why is using two independent dot-path conditions on the array insufficient?

### Suggested Answers

- **A:** Embed small settings in the course document. The lesson list can be embedded if bounded, tightly coupled in lifecycle, and usually read with the course; if each lesson has large content, independent edits, or reuse, store separate lesson documents referencing `courseId`. Learning enrollments grow continuously and tie to many users, so typically store separate enrollment/progress records with `courseId` and `userId`.
- **B:** Unbounded arrays bloat documents and cause write contention; store comments as separate documents with `postId` and `createdAt`, create appropriate indexes, and query/paginate by post.
- **C:** Do not edit the address snapshot on old orders; that address records the delivery destination at placement time. The latest email belongs to the customer document and is looked up via `customerId` when needed.
- **D:** Two conditions on array paths can match two different elements; use `$elemMatch` to require both conditions to match **the same** line item.

## 12. Key Takeaways

**A document is a critical design boundary** in the document model: sub-objects and arrays allow expressing multi-level data within one unit; embedding helps read and update tightly coupled data; referencing helps manage large, shared, or independently lifecycle-managed entities.

When designing, do not merely ask "is there a one-to-many relationship?" Ask: **to what extent is the data read together, how does it change together, how large does it grow, what history must be preserved, and at what scope are consistency guarantees needed?** From those answers, choose embedding, referencing, or a combination of both. This forms the foundation for deeper study of relational/non-relational models, keys and constraints, transactions, indexes, queries, and database operations.
