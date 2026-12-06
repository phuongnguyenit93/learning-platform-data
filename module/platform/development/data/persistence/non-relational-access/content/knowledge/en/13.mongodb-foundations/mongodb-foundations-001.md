# Databases, Collections, BSON Documents, and the `_id` Identifier

## 1. How Does MongoDB Organize Data?

In a Java e-commerce application, we often need to store customers, products, and orders. With MongoDB, data is represented as **documents** with a flexible field–value structure, grouped into **collections**, and collections belong to a **database**. This is the foundation of the **MongoDB Foundations** chapter in the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, where Java applications learn how to access document, key-value, wide-column, and graph NoSQL stores via MongoDB, Redis, Cassandra, and Neo4j, while evaluating read/write design, indexes, transactions, consistency, scaling, and error handling.

An example:

~~~javascript
// Collection commerce.orders
{
  _id: ObjectId("6749d7a1234567890abcde01"),
  tenantId: "TENANT-A",
  orderNumber: "ORD-2026-001",
  status: "PAID",
  customer: {
    customerId: "C-19",
    displayName: "Minh"
  },
  items: [
    { sku: "BOOK-01", quantity: 2, unitPriceMinor: NumberLong("120000") },
    { sku: "PEN-02",  quantity: 1, unitPriceMinor: NumberLong("15000") }
  ],
  totalMinor: NumberLong("255000"),
  createdAt: ISODate("2026-11-29T03:00:00Z")
}
~~~

This document is a **BSON value**, not just a JSON string. It has an `_id` field to identify a record in the collection, nested fields such as `customer`, an `items` array, and date/time and 64-bit integer types supported by BSON.

Objectives after this lesson:

1. Distinguish between database, collection, document, field, and nested field paths.
2. Understand how BSON differs from JSON; choose the right types for numbers, dates, ObjectId, UUID, null values, and arrays.
3. Know how MongoDB assigns and checks `_id`, uniqueness, immutability, and common pitfalls when choosing a key.
4. Write basic operations with `mongosh` and the MongoDB Java Sync Driver without mixing ID types or concatenating queries from untrusted input.
5. Design a simple document with size limits, indexes, and an appropriate schema validation mechanism.

## 2. Structural Hierarchy: database → collection → document

~~~mermaid
flowchart TD
    CL["MongoDB deployment\nstandalone / replica set / sharded cluster"]
    DB["Database: commerce"]
    C1["Collection: orders"]
    C2["Collection: products"]
    C3["Collection: customers"]
    D1["Document: _id=ObjectId(...)\norderNumber=ORD-001"]
    D2["Document: _id=ObjectId(...)\norderNumber=ORD-002"]
    CL --> DB
    DB --> C1
    DB --> C2
    DB --> C3
    C1 --> D1
    C1 --> D2
~~~

### 2.1. A Database Is a Namespace Scope

A **database** is a group of related collections and administrative objects. For example, the `commerce` database contains `orders`, `customers`, and `products`; an `analytics` database might contain derived collections for reporting.

In `mongosh`:

~~~javascript
use commerce
db.getName()
db.getCollectionNames()
~~~

The `use commerce` command **switches the shell context**; it does not necessarily create a physical database with data immediately. In typical scenarios, a non-existent database/collection may be created when a collection-creation operation or the first write succeeds. Therefore, `show dbs` not displaying a name you just `use`d without data does not mean a connection error.

A database is not "one big transaction" or "a file containing tables." Choose databases based on administrative needs, access control, environments, and data boundaries—not arbitrarily per HTTP request.

### 2.2. A Collection Is Analogous to a Table, Not Synonymous with a Relational Table

A collection is where **documents** serving the same purpose are stored. For example:

| Database | Collection | Representative Document | Typical Queries |
|---|---|---|---|
| `commerce` | `orders` | An order, customer, and line items at placement time | Find orders by ID, customer, status |
| `commerce` | `products` | A product and its currently effective attributes | Search by SKU, category, price |
| `commerce` | `customers` | A customer and profile information | Read by customer ID |
| `commerce` | `order_events` | A change event for an order | Read history by order ID and time |

Unlike SQL tables with a fixed column schema by default, a regular collection can hold documents with different structures. This enables flexible schema evolution, but it **does not** mean you should omit validation or let every writer store arbitrary fields and types.

MongoDB also has specialized collection types and features such as time-series collections, capped collections, views, and collections with validators; these have different usage rules from regular collections. This lesson uses **regular collections** to teach the fundamentals.

### 2.3. A Document Is a Tree-Shaped Unit of Data

A document consists of **field name → BSON value** pairs:

~~~javascript
{
  _id: ObjectId("6749d7a1234567890abcde01"),
  status: "PENDING",
  shippingAddress: {
    city: "Hà Nội",
    countryCode: "VN"
  },
  tags: ["gift", "priority"],
  paidAt: null
}
~~~

Here:

- `status` is a string field.
- `shippingAddress` is an **embedded document** containing subfields.
- `tags` is a **BSON array**.
- `paidAt: null` means the field is present with a null value; this differs from a **missing field**, even though some query patterns may match both if conditions are not written strictly.
- `_id` is the special identifier field.

In queries, you can use a **dotted path** to refer to a nested field:

~~~javascript
db.orders.find({
  "shippingAddress.city": "Hà Nội"
});
~~~

Dots in a query path traverse into nested structures. You should not use arbitrary field names containing dots or `$` characters from user data; some MongoDB versions allow such names within certain limits, but they carry operational, indexing, and import restrictions. Control field names via schema rather than accepting raw keys from clients.

### 2.4. Namespace and Authorization

A collection has a fully qualified name in the form `commerce.orders`. Two different collections can have documents with the same `_id` without conflict—for example, `commerce.orders` can have `_id="X"` and `commerce.products` can also have `_id="X"`.

In a multi-tenant system, simply sharing a collection does not mean every user is allowed to access every document. Applications typically must include the authenticated `tenantId` in query filters and enforce authorization decisions at the business layer. `_id` is **not a secret token** and does not replace authorization.

## 3. JSON and BSON: Similar Syntax, Different Data Types

### 3.1. What Is BSON?

**BSON (Binary JSON)** is the binary document-oriented format MongoDB uses to store and exchange structured values. It is not a plain UTF-8 JSON file. BSON supports types not present in standard JSON, such as `ObjectId`, `Date`, `Decimal128`, 32/64-bit integers, binary data, and several specialized types.

Standard JSON only has object, array, string, number, Boolean, and null. When viewing data in `mongosh`, representations like `ObjectId(...)`, `ISODate(...)`, and `NumberLong(...)` are how **the shell displays/constructs values**, not standard JSON that can be sent verbatim to a REST API.

**Extended JSON (EJSON)** is a way of representing BSON values in JSON with type notation:

~~~json
{
  "_id": { "$oid": "6749d7a1234567890abcde01" },
  "createdAt": { "$date": "2026-11-29T03:00:00Z" },
  "totalMinor": { "$numberLong": "255000" }
}
~~~

This is an Extended JSON example, not a mandatory REST payload format. If an API receives plain JSON from clients, it can use ISO-8601 strings, UUIDs, and integers under its own contract and let the Java layer convert them to BSON. Do not assume that any JSON object containing `"$oid"` will automatically be interpreted as an `ObjectId` by every JSON parser.

### 3.2. Key Data Types Table

| Meaning | BSON Type | Typical Java Type | Notes |
|---|---|---|---|
| String | String | `String` | May contain Unicode; validate length and normalization contract |
| Boolean | Boolean | `boolean`/`Boolean` | Distinguish false from null/missing field |
| 32-bit integer | Int32 | `int`/`Integer` | Range ±2,147,483,647 |
| 64-bit integer | Int64 | `long`/`Long` | Suitable for many counters and integer minor currency units |
| Binary floating-point | Double | `double`/`Double` | Unsuitable when exact decimal precision is required |
| Decimal | Decimal128 | `Decimal128` / `BigDecimal` with codec conversion | Watch precision, scale, and representability |
| Point in time | BSON Date | `java.util.Date` or appropriate `Instant` mapping | Stores epoch milliseconds; does not store original timezone |
| ObjectId identifier | ObjectId | `org.bson.types.ObjectId` | Dedicated BSON type, not Java `String` |
| UUID identifier | Binary subtype UUID by convention | `UUID` with configured codec | Check `UuidRepresentation` when using codecs/legacy data |
| Binary data | Binary | `byte[]` / `Binary` | Do not use a single document for oversized blobs |
| Embedded document | Document | `Document`, POJO, `BsonDocument` | Watch schema evolution and size |
| Array | Array | `List<T>` and corresponding codec | Avoid unbounded array growth |
| Null value | Null | `null` | Distinguish from missing field in business logic |

**Example with monetary amounts:** if a product costs 120,000 VND and the application defines prices as **integer units of dong**, `long priceMinor` is one option. If storing prices with fractional digits requiring exactness, consider `BigDecimal` ↔ `Decimal128` and validate ranges. Do not use `double` to accumulate money when the contract cannot tolerate floating-point rounding errors.

### 3.3. Stored Type vs. Read Type: A Silent Trap

~~~javascript
// Same numeric meaning in many comparisons, but different BSON types:
{ count: NumberInt(5) }
{ count: NumberLong("5") }
{ count: NumberDecimal("5.00") }
~~~

MongoDB has comparison rules across numeric types, but Java mapping still has to obey the actual decoded type. For example, `Document.getInteger("count")` is not a safe solution if legacy documents store `Long`. When migrating schemas, normalize types or perform controlled conversions instead of blind casting.

Similarly, if `createdAt` is stored as a BSON Date, passing `"2026-11-29T03:00:00Z"` (a string) in a filter cannot be implicitly treated as the same Date type for all operations.

### 3.4. Dates, Timezones, and Precision

A MongoDB BSON Date represents milliseconds since the Unix epoch. `ISODate("...Z")` is how `mongosh` displays UTC dates. A Java `Instant` with nanosecond precision can lose sub-millisecond parts when converted to BSON Date.

If the application needs to know the original `Asia/Ho_Chi_Minh` timezone to render according to a local-time policy, store the timezone or offset as separate metadata. A BSON Date alone does not tell you which local time the user entered.

## 4. Document Design: Embed or Reference?

A document can represent related data **inside** one record or reference another document. This is a key difference from thinking "every Java object must be a table/collection."

### 4.1. Embed When Lifecycles and Queries Are Tightly Coupled

An order usually needs to record a **snapshot of the item's name and unit price** at purchase time, because product prices can change later:

~~~javascript
{
  _id: ObjectId("6749d7a1234567890abcde01"),
  customerId: "C-19",
  items: [
    {
      sku: "BOOK-01",
      productNameAtPurchase: "Sách Java",
      quantity: 2,
      unitPriceMinor: NumberLong("120000")
    }
  ],
  totalMinor: NumberLong("240000")
}
~~~

Advantages of embedding:

- Reading one order document retrieves all needed display data with fewer round trips.
- Related fields can be updated atomically within the scope of **a single document** when using appropriate write operations.
- Preserves the business snapshot at order placement time without accidentally showing the current catalog price.

Trade-offs: data duplication, harder bulk updates across documents, larger documents, and continuously growing arrays can hit limits.

### 4.2. Reference When Data Is Large or Has an Independent Lifecycle

A `Product` in the `products` collection may be referenced by many orders via `sku`/`productId`. The product catalog has its own lifecycle; you should not embed every user's purchase and review into a single product document.

~~~javascript
// products
{
  _id: "TENANT-A:BOOK-01",
  sku: "BOOK-01",
  currentPriceMinor: NumberLong("130000")
}

// orders (price snapshot at purchase time)
{
  _id: ObjectId("6749d7a1234567890abcde01"),
  items: [
    { sku: "BOOK-01", unitPriceMinor: NumberLong("120000") }
  ]
}
~~~

References do not create automatic SQL-style foreign key constraints. If you delete a `Product`, the `Order` document still retains the stored `sku` value. That may be **desirable** for order history; other cases may require cleanup, permission checks, or synchronization workflows.

### 4.3. Size Limits and Unbounded Arrays

**The maximum size of a standard BSON document is 16 MiB.** MongoDB also enforces nesting depth limits and limits on field names and index keys. You should not use a single document as an accumulator for an unbounded list:

~~~javascript
// Unsuitable if appended to forever:
{
  _id: "product:BOOK-01",
  allViews: [ /* millions of views */ ],
  allReviews: [ /* tens of thousands of reviews */ ]
}
~~~

Instead, separate events/reviews into collections tailored to access patterns, with indexes, pagination, and retention policies. Final document size is not the only concern: repeatedly updating the same document also turns it into a write contention hotspot (hot document).

A guiding rule: **embed bounded data that is frequently read together; reference or split into another collection when data grows independently or without bound.** Always validate against the concrete workload.

## 5. The `_id` Field: Document Identity

### 5.1. Mandatory Rules to Remember

Every document in a collection has an **`_id`** field:

- `_id` is the **primary key identifying the document** within the collection.
- For regular collections, MongoDB automatically creates a unique index on `_id`; two documents cannot share the same `_id` value within the enforced index scope.
- `_id` is **immutable**: you cannot update a document's `_id` value with `$set`. If you genuinely need to change an identifier, design a new record creation / reference migration workflow with appropriate consistency handling.
- You can supply `_id` before inserting. If omitted, drivers typically generate an `ObjectId` and attach it to the document on insert; check the exact API/codec contract.
- `_id` does not have to be an ObjectId: you can use a string, UUID (with an appropriate BSON binary representation), number, or composite key document if the design is valid.
- Uniqueness **does not span across all collections/databases**. In a sharded collection, specifically verify how MongoDB enforces cluster-wide `_id` uniqueness when `_id` is not the shard key.

MongoDB does not automatically make `email`, `sku`, or `orderNumber` unique. If the domain requires a unique key other than `_id`, create a **unique index** with the proper scope and check schema and concurrency behavior.

### 5.2. What Is `ObjectId`?

`ObjectId` is a BSON type commonly used for generating identifiers. An ObjectId value is **12 bytes** long and is typically printed as **24 hexadecimal characters**:

~~~text
ObjectId("6749d7a1234567890abcde01")
         |------ 24 hex -------|
~~~

Modern ObjectId structure includes a **second-resolution** timestamp, a random value per process/generator, and an incrementing counter. This allows IDs to be generated client-side before writing and generally gives an approximate creation-time ordering.

However:

- **ObjectId is not a UUID.** A 24-character hex string is neither a UUID nor an ObjectId if a codec stores it as a String.
- Do not use ObjectId as proof of strict global ordering: multiple processes generate IDs in the same second, clocks differ, and counters do not give absolute business/commit order.
- Do not infer millisecond-precision `createdAt` or processing order solely from ObjectId; to query by business time, store a dedicated timestamp field and index it.
- ObjectId is not a secret; do not rely on "unpredictable IDs" to protect another tenant's resources.

Java:

~~~java
import org.bson.types.ObjectId;

ObjectId newId = new ObjectId();
String publicText = newId.toHexString();

ObjectId parsed = new ObjectId(publicText); // Throws if format is invalid.
boolean looksValid = ObjectId.isValid(publicText);
~~~

`ObjectId.isValid` checks **format only**; it does not prove that the document exists or that the caller is authorized to access it.

### 5.3. One Display Value, Two Different BSON Types

The two documents below have **different `_id` values**:

~~~javascript
// Actual BSON ObjectId:
{ _id: ObjectId("6749d7a1234567890abcde01"), name: "Product A" }

// UTF-8 string containing the same 24 characters:
{ _id: "6749d7a1234567890abcde01", name: "Product B" }
~~~

Queries:

~~~javascript
db.products.findOne({ _id: ObjectId("6749d7a1234567890abcde01") });
db.products.findOne({ _id: "6749d7a1234567890abcde01" });
~~~

These two queries should not be treated as equivalent. This is a common bug when a controller accepts `String id` and the repository calls `Filters.eq("_id", id)` while the stored data uses `ObjectId`.

**Good rule:** decide the `_id` type once in the data model, normalize at the API boundary, and filter using the exact type. Do not blindly try both ObjectId and String in every query; doing so can mask inconsistent schemas or cause identity confusion.

### 5.4. Choosing an `_id` Type by Domain Needs

| Option | Example | Benefits | Trade-offs |
|---|---|---|---|
| ObjectId | `ObjectId("...")` | Compact, client-side generation, idiomatic in MongoDB | No business meaning; requires consistent parsing/serialization |
| UUID | `UUID` stored as BSON binary via codec | Easy to share identifiers across services and external systems | Must align binary subtype/representation and legacy data migration |
| Business string | `"ORD-2026-001"` | Easy external reconciliation | Must control uniqueness, format, numbering rule changes, length |
| Composite key document | `{tenantId: "...", sku: "..."}` | Expresses identity scope directly in `_id` | Complex querying/serialization/canonicalization; BSON document field order must be consistent |

If using a document as `_id`:

~~~javascript
{
  _id: { tenantId: "TENANT-A", sku: "BOOK-01" },
  available: 42
}
~~~

Keep **field order** in a compound `_id` consistent across all writers because BSON documents are ordered and document comparisons can be sensitive to field order. An alternative is using a simple `_id` with a unique index on `(tenantId, sku)`, which is often easier to work with across APIs.

Do not use email addresses, phone numbers, or personal data as `_id` just to "avoid another ID field," unless you have accounted for mutability, privacy, and index/URL/logging impacts.

## 6. First Operations with `mongosh`

### 6.1. Creating a Collection and Writing a Document

~~~javascript
use commerce

db.createCollection("orders");

const result = db.orders.insertOne({
  tenantId: "TENANT-A",
  orderNumber: "ORD-2026-001",
  status: "PENDING",
  items: [
    { sku: "BOOK-01", quantity: 2, unitPriceMinor: NumberLong("120000") }
  ],
  totalMinor: NumberLong("240000"),
  createdAt: ISODate("2026-11-29T03:00:00Z")
});

print(result.insertedId);
~~~

In a regular collection, you can also **insert first** so MongoDB creates the collection on the first write if it does not yet exist. `createCollection` is useful when configuring collection options or validators beforehand; in production deployments, use controlled migrations rather than running blindly on every startup.

### 6.2. Querying, Updating, and Deleting by Key

~~~javascript
// Read with a tenant-scoped filter:
db.orders.find({
  tenantId: "TENANT-A",
  orderNumber: "ORD-2026-001"
});

// Update only while PENDING:
db.orders.updateOne(
  {
    tenantId: "TENANT-A",
    orderNumber: "ORD-2026-001",
    status: "PENDING"
  },
  { $set: { status: "PAID" } }
);

// Delete a specific document (only when permitted by business rules).
db.orders.deleteOne({
  tenantId: "TENANT-A",
  orderNumber: "ORD-2026-001"
});
~~~

`updateOne` does not enforce `orderNumber` uniqueness by itself; if the filter matches multiple documents, only one document is updated according to the command's behavior. To guarantee "one order number has at most one document per tenant," you must have a unique index. In complex business logic, conditional/state/versioned updates prevent concurrent requests from overwriting each other.

### 6.3. Identifying a Document by `_id`

~~~javascript
const id = ObjectId("6749d7a1234567890abcde01");
db.orders.findOne({ _id: id, tenantId: "TENANT-A" });

// Invalid example: _id cannot be changed via update.
// db.orders.updateOne({ _id: id }, { $set: { _id: ObjectId() } });
~~~

The commands in this lesson are **learning examples**; never run delete or update commands on real data without verifying the database, collection, and business predicates.

## 7. Java Sync Driver: From `MongoClient` to `MongoCollection`

### 7.1. Shared Resources and Query Scope

Commonly used classes in Java:

| API | Role |
|---|---|
| `com.mongodb.client.MongoClient` | Shared client managing topology and connection pools |
| `MongoDatabase` | Handle pointing to a database |
| `MongoCollection<Document>` | Handle pointing to a collection with the `Document` codec |
| `org.bson.Document` | Convenient map-like BSON structure in Java |
| `org.bson.BsonDocument` | BSON structure using explicit `BsonValue` types |
| `org.bson.types.ObjectId` | ObjectId type |
| `Filters`, `Updates`, `Sorts`, `Indexes` | Builders for filters, updates, sorts, and indexes without manual JSON concatenation |
| `MongoCursor` | Result iterator; must be closed when stopping early before exhaustion |

`MongoClient`, `MongoDatabase`, and `MongoCollection` (Sync Driver) can be shared across multiple threads per the driver contract. Do not create a new `MongoClient` per HTTP request. In real applications, dependency injection creates one client at startup and closes it at shutdown.

Standalone example opening and closing a client:

~~~java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoDatabase;
import org.bson.Document;

public final class MongoStart {
    public static void main(String[] args) {
        String uri = System.getenv("MONGO_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException("MONGO_URI is required");
        }

        try (MongoClient client = MongoClients.create(uri)) {
            MongoDatabase database = client.getDatabase("commerce");
            MongoCollection<Document> orders =
                    database.getCollection("orders");
            System.out.println("Collection: " + orders.getNamespace());
        }
    }
}
~~~

`getDatabase` / `getCollection` return **handles**, not commands proving that the database/collection exists or that connections are healthy. Only an actual server operation (such as an appropriate command) verifies connectivity and access. Do not log URIs containing credentials, and production deployments require TLS, authentication, timeouts, pool sizing, and topology settings suited to the environment.

### 7.2. Java: Inserting with an Explicit `ObjectId`

~~~java
import com.mongodb.client.MongoCollection;
import org.bson.Document;
import org.bson.types.ObjectId;

import java.util.Date;

public final class OrderWriter {
    private final MongoCollection<Document> orders;

    public OrderWriter(MongoCollection<Document> orders) {
        this.orders = orders;
    }

    public ObjectId create(
            String authenticatedTenantId,
            String orderNumber
    ) {
        ObjectId id = new ObjectId();
        Document order = new Document("_id", id)
                .append("tenantId", authenticatedTenantId)
                .append("orderNumber", orderNumber)
                .append("status", "PENDING")
                .append("version", 1L)
                .append("createdAt", new Date());

        orders.insertOne(order);
        return id;
    }
}
~~~

Generating `ObjectId` before `insertOne` lets the method know the exact ID upon writing. If the insert errors or times out, **do not assume** whether the write succeeded or failed; the application needs idempotency/business keys and lookup/reconciliation policies on retry. `orderNumber` and `tenantId` still require validation, authorization, and a unique index if they must be unique within a tenant.

### 7.3. Java: Reading and Updating with the Right ID Type

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;
import org.bson.types.ObjectId;

import java.util.Optional;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.inc;
import static com.mongodb.client.model.Updates.set;

public final class OrderRepository {
    private final MongoCollection<Document> orders;

    public OrderRepository(MongoCollection<Document> orders) {
        this.orders = orders;
    }

    public Optional<Document> findByPublicId(
            String authenticatedTenantId,
            String idText
    ) {
        if (!ObjectId.isValid(idText)) {
            return Optional.empty();
        }
        ObjectId id = new ObjectId(idText);

        Document document = orders.find(and(
                eq("_id", id),
                eq("tenantId", authenticatedTenantId))).first();
        return Optional.ofNullable(document);
    }

    public boolean markPaid(
            String authenticatedTenantId,
            ObjectId id,
            long expectedVersion
    ) {
        UpdateResult result = orders.updateOne(
                and(eq("_id", id),
                    eq("tenantId", authenticatedTenantId),
                    eq("status", "PENDING"),
                    eq("version", expectedVersion)),
                combine(set("status", "PAID"), inc("version", 1))
        );
        return result.getModifiedCount() == 1;
    }
}
~~~

This snippet illustrates two principles: **an `ObjectId` `_id` must be parsed into `ObjectId`** before filtering; **tenant** comes from the authenticated identity and is included in the filter. Updating with `status + version` prevents concurrent requests from overwriting each other. Real payment processing also requires business validation, idempotency, and handling ambiguous commit outcomes on timeout.

If the document stores `version` as BSON Int64, Java should read it as `Long` or perform a controlled conversion. Do not assume every number can be read via `Document.getInteger`.

### 7.4. Java: Use `Filters` and `Updates` Instead of String Concatenation

Do not do this:

~~~java
// Unsafe/hard to control: building JSON queries from unvalidated input.
String rawFilter = "{ tenantId: '" + tenantIdFromRequest
        + "', status: '" + statusFromRequest + "' }";
~~~

Instead, do this:

~~~java
import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;

var filter = and(
        eq("tenantId", authenticatedTenantId),
        eq("status", validatedStatus)
);
var results = orders.find(filter);
~~~

The reason is not only injection prevention: BSON builders preserve accurate **data types**, reduce quoting/escaping bugs, and keep queries readable. Do not let a request supply an entire MongoDB filter/operator map directly when an API only permits searching on specific fields; allowlist fields, operators, and input types.

## 8. The `_id` Index and Business Unique Indexes

### 8.1. The Default Index on `_id`

MongoDB creates an `_id` index for regular collections; querying by `_id` is typically an efficient way to locate a single document. You can inspect indexes:

~~~javascript
db.orders.getIndexes();
~~~

However, not every query uses the `_id` index. Querying customer order history or listing the newest orders per tenant needs indexes tailored to the **access pattern**.

~~~javascript
db.orders.createIndex(
  { tenantId: 1, customerId: 1, createdAt: -1, _id: -1 },
  { name: "orders_by_customer_recent" }
);
~~~

This index illustrates filtering by `tenantId/customerId` and sorting by `createdAt`, `_id`. There is no single index that is "right for every query"; indexes speed up reads but consume storage and add write overhead.

### 8.2. An Order Number Within a Tenant Must Be Unique

~~~javascript
db.orders.createIndex(
  { tenantId: 1, orderNumber: 1 },
  { unique: true, name: "unique_order_number_per_tenant" }
);
~~~

With this index, two concurrent write requests with the same `(tenantId, orderNumber)` cannot both create two documents accepted by the index within the scope where MongoDB enforces the constraint. On collision, the application may receive a duplicate key error (commonly code `11000`); you must distinguish a retry of your own request from an order created by someone else.

Checking `find({orderNumber})` before `insertOne` **does not replace** a unique index because two requests can both observe "does not exist yet."

### 8.3. Sharding Considerations and Unique Fields

When a collection is sharded, index uniqueness enforcement constraints must align with the **shard key and MongoDB version**. In particular, relying solely on the `_id` index when `_id` is not part of the shard key may not guarantee **cluster-wide** `_id` uniqueness as beginners often assume. Do not choose a shard key first and only later discover that a required business unique index cannot be enforced as intended.

In a simple unsharded system, you can start with a stable `_id` and composite unique indexes for business keys, then measure throughput and partitioning before deciding on sharding.

## 9. Flexible Schema Still Requires a Contract

### 9.1. A Schemaless Collection Does Not Mean "Any Type Goes"

One document might store `totalMinor` as `Long`, while another stores `"255000"` as a `String`. A regular collection may accept both, but reporting code and Java mappers will struggle to operate consistently.

Example application contract for `orders`:

~~~text
_id           : ObjectId, required, immutable
tenantId      : String, required
orderNumber   : String, required, unique within tenant
status        : PENDING | PAID | CANCELLED
version       : Int64 >= 1
totalMinor    : Int64 >= 0
items         : Array, bounded element count per business rules
createdAt     : BSON Date, UTC semantics
schemaVersion : Integer, for migration support if needed
~~~

These rules are enforced in the API/domain layer and can be reinforced by a database **collection validator**.

### 9.2. MongoDB `$jsonSchema` Validation

~~~javascript
db.createCollection("validated_orders", {
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["tenantId", "orderNumber", "status", "version"],
      properties: {
        tenantId: { bsonType: "string" },
        orderNumber: { bsonType: "string" },
        status: { enum: ["PENDING", "PAID", "CANCELLED"] },
        version: { bsonType: "long", minimum: 1 },
        totalMinor: { bsonType: "long", minimum: 0 },
        createdAt: { bsonType: "date" }
      }
    }
  },
  validationAction: "error"
});
~~~

This snippet assumes `validated_orders` does not exist yet; if the collection already exists, use an appropriate migration/`collMod` plan. Data rejected by the validator fails the write instead of silently becoming a malformed document.

A validator does not replace all business logic: it does not prove a tenant owns an order, does not enforce every state transition, and does not create a unique index for `orderNumber`. As the schema evolves, verify compatibility across old/new documents, mappers, indexes, and migration jobs.

### 9.3. Designing Versions for Schema Upgrades

Long-lived data can span multiple schema versions:

~~~javascript
// V1
{ _id: ObjectId("6749d7a1234567890abcde01"), total: "255000" }

// V2
{
  _id: ObjectId("6749d7a1234567890abcde01"),
  schemaVersion: 2,
  totalMinor: NumberLong("255000")
}
~~~

Migrations must convert types in a controlled manner without losing the monetary unit semantics. During a transition phase, Java readers may need to accept both shapes by version, while **new writers** should emit a single published representation. Do not use `Double` just to "make it run" if doing so loses precision.

## 10. Common Mistakes with Databases, BSON, and `_id`

| Scenario | Consequence | How to Handle |
|---|---|---|
| Running `use commerce` and not seeing the database in `show dbs` | Thinking database creation failed | Understand `use` only switches context; a collection creation or successful write is needed |
| Storing `_id` as ObjectId, querying with String | `find` does not match | Parse `ObjectId` and keep ID types consistent |
| Calling `$set` to change `_id` | Immutable field error | Choose a stable ID before insert; design a migration when a change is truly needed |
| Giving two documents the same `_id` | Duplicate key error | Generate IDs properly and handle retries/duplicates |
| Enforcing uniqueness on `orderNumber` alone when scoped per tenant | Wrongly blocks orders from other tenants | Unique index on `(tenantId, orderNumber)` |
| No business unique index, only "read first then insert" | Race creates duplicate data | Unique index or conditional operation at the authoritative store |
| Writing money amounts as `double` | Representation rounding errors | Use integer minor units or Decimal128 per contract |
| Calling `getInteger` when data stores `Long` | Runtime type/cast problem | Standardize types with clear mappers/migrations |
| Storing timestamps as strings instead of BSON Date | Inconsistent date queries/sorts | Parse from API into absolute instant and store BSON Date |
| Embedding unbounded event arrays | Large/hot documents that can exceed 16 MiB | Split into a collection matching access patterns with indexes and pagination |
| Treating `_id` as a secret | Data leak via accessing another tenant's ID | Authorization and tenant filters on all read/write paths |
| Creating `MongoClient` per request | Exhausts connection pools, increases latency | Create a shared client once |
| Not closing a cursor after partial iteration | Holds driver/server resources longer than necessary | `try-with-resources` with `MongoCursor` |
| Parsing raw JSON strings into BSON when building queries | Prone to type/escaping/operator bugs | Use BSON builders, DTO validation, allowlists |

## 11. A Complete Design for a Java E-Commerce Application

### 11.1. Defining the Source of Truth and Processing Flow

Suppose MongoDB is the **authoritative source** for orders; Redis only caches order details, Cassandra holds a customer order-history projection, and Neo4j models customer–product relationships.

~~~mermaid
flowchart LR
    API["Java Order API"]
    VAL["Validate payload\n+ authorized tenant"]
    MDB["MongoDB commerce.orders\nBSON document + _id + indexes"]
    R["Redis current-order cache"]
    C["Cassandra order-history projection"]
    G["Neo4j customer-product graph"]
    API --> VAL --> MDB
    MDB -.->|"invalidation/update"| R
    MDB -.->|"outbox / event"| C
    MDB -.->|"outbox / event"| G
~~~

Note: `_id` is the order's MongoDB identifier; a Redis key or Cassandra partition key **may use a representation of that ID**, but there must be an explicit serialization contract. Do not assume BSON ObjectId exists natively across every store.

### 11.2. Decisions for an `orders` Document

| Component | Illustrative Decision | Rationale |
|---|---|---|
| `_id` | ObjectId | Client-generated MongoDB identifier, free of personal data |
| `tenantId` | String from server auth context | Access scope and business uniqueness |
| `orderNumber` | System-assigned String | User-facing ID with unique index per tenant |
| `items` | Bounded array | Single read gets full order, snapshots purchase prices |
| `totalMinor` | BSON Int64 | Exact integer minor currency units, avoids Double |
| `status` | String-represented enum | Validated and guarded by conditional transitions |
| `version` | BSON Int64 | Supports optimistic concurrency |
| `createdAt` | BSON Date | Time-range queries; avoids using ObjectId as business timestamp |
| `schemaVersion` | Int32 | Manages schema changes over long-term storage |

### 11.3. Verification Before Opening Write Paths

1. **Types:** After insert, read back `_id` as `ObjectId`, `createdAt` as BSON Date, and `totalMinor` as Int64.
2. **Uniqueness:** Two concurrent requests with the same `orderNumber` and tenant must be arbitrated by MongoDB; never create two orders.
3. **Authorization:** Take a real ObjectId from tenant A and query as tenant B: return no data.
4. **Concurrency:** Two requests editing `version=1` concurrently: at most one version-conditioned update succeeds.
5. **Limits:** Requests with oversized `items` are rejected before attempting to write past 16 MiB.
6. **Legacy:** Read older documents missing `schemaVersion` and using older money types according to migration policy.
7. **Indexes:** Run `explain` on real queries: by `_id`, by customer, and by `orderNumber` within a tenant.
8. **Recoverability:** Configure write concern, backup/replication, and timeout handling per SLA rather than extrapolating from a single local `insertOne`.

## 12. Exercises and Guided Answers

### Exercise 1 — Distinguishing the Three Tiers

Given `commerce.orders`, `commerce.products`, and a document `{_id: ..., orderNumber: ...}`: identify the database, collections, and document; can the same `_id` value exist in both `orders` and `products`?

**Hint:** `commerce` is the database, `orders`/`products` are collections, and each object is a document. `_id` can have the same value in two different collections; it is not a database-wide identifier.

### Exercise 2 — Mismatched `_id` Type

An API receives `"6749d7a1234567890abcde01"`, and the repository calls `find(eq("_id", idText))`, but the document stores an `ObjectId`. Why is it not found?

**Hint:** String and BSON ObjectId are different types. Parse into `ObjectId` after validation; still include the tenant filter.

### Exercise 3 — JSON or BSON?

A document has `createdAt` as a Date and `amount` as a Decimal128. Can standard JSON directly represent those two types with BSON semantics?

**Hint:** No. An explicit representation/conversion is required, such as Extended JSON for BSON import/export, or API DTOs with ISO-8601 strings and contract-defined numbers.

### Exercise 4 — Choosing the `_id` Type

An order has display code `ORD-2026-001` and needs to be referenced across services. Should you use that string or an ObjectId as `_id`?

**Hint:** There is no single answer. ObjectId provides a stable internal ID decoupled from business rules; `orderNumber` can be a unique business key. If using `orderNumber` as `_id`, evaluate format changes, generation rules, uniqueness, tenant scope, sharding, and integrations.

### Exercise 5 — Embed or Separate Collection?

A product receives 10 million views and each view needs a timestamp stored for analytics. Should all `views[]` be placed inside the `products` document?

**Hint:** No. Use an events collection or a datastore matching the access pattern; the 16 MiB limit and hot-document contention make unbounded embedding a poor design.

### Exercise 6 — Uniqueness Per Tenant

Two tenants are allowed to have the same `orderNumber="001"`, but within one tenant there cannot be two duplicate orders. How should the index be created?

**Hint:** A composite unique index on `{tenantId: 1, orderNumber: 1}`; queries and authorization also filter by tenant. With sharding, verify that the unique index constraints align with the shard key.

### Exercise 7 — Protecting Updates

Two workers both read `status=PENDING, version=1` and want to transition to two different statuses. Why can updating by `_id` alone go wrong?

**Hint:** The second worker can overwrite the first worker's result. Include the expected status and `version` in the filter, use an atomic update, and handle conflicts according to business rules.

## 13. Memory Checklist

- **Database → collection → document** is MongoDB's three-tier storage hierarchy. Collections hold BSON documents and do not force every document to share a fixed schema by default.
- **BSON is not plain JSON:** ObjectId, Date, Int64, Decimal128, Binary, and embedded documents require type-safe Java mapping.
- **`_id` identifies a document within a collection**, is indexed, is immutable, and may have an ObjectId generated by the driver; `_id` does not have to be an ObjectId.
- **ObjectId differs from String**, even when both print identically. Also do not treat ObjectId as a secret key or a strictly globally ordered business timestamp.
- **Embed within limits**; reference when data grows independently or without bound. A standard BSON document is limited to **16 MiB**.
- **Business unique keys need their own indexes**, such as `(tenantId, orderNumber)`. Checking before inserting does not prevent races; sharding requires evaluating uniqueness rules.
- **Java `MongoClient`/collection handles are reusable**; build queries with `Filters`/`Updates`, and always validate tenant scope and input data.
- **Flexible schemas do not replace validation.** Design field types, indexes, and update rules before opening write paths.

**Conclusion:** Mastering databases, collections, BSON documents, and `_id` helps Java applications choose the right structure, data types, and query patterns in MongoDB. This is the foundation for advancing to document modeling, indexing, transactions, consistency, and scaling without stumbling over ID type mismatches, unbounded fields, or missing business constraints.
