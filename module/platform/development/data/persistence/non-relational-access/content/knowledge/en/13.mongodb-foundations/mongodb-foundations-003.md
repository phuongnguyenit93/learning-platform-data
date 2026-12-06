# Using `Document` or Codecs to Map Java Objects

## 1. Two Ways to Bring BSON into a Java Application

MongoDB stores data as **BSON documents**: sets of named fields and values where values can be strings, numbers, dates/times, arrays, nested objects, or binary data. When Java applications read from and write to MongoDB, two common approaches are used:

1. Using **`org.bson.Document`**: a map-like object that lets you manipulate fields by name and build flexible structures.
2. Using **POJOs with `CodecRegistry`**: the driver automatically encodes Java objects into BSON and decodes BSON back into Java objects according to configured mapping rules.

These two approaches are not strictly mutually exclusive. An application can use POJOs for stable data structures, `Document` for dynamic attribute sets, and **separate DTOs/domain models** so business logic is not coupled to storage schemas. Both approaches must still handle **field names, BSON types, missing or null fields, arrays, data versioning, and codec errors** accurately.

This lesson belongs to the **MongoDB Foundations** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module. Across the module, Java also accesses **Redis (key–value), Cassandra (wide-column), and Neo4j (graph)**; this lesson focuses specifically on **MongoDB document access** to build a proper adapter before evaluating queries/indexes, transactions, consistency, and error handling in later topics.

**Learning outcomes:** After this lesson, you will be able to create and query `MongoCollection<Document>`, configure `PojoCodecProvider` to use `MongoCollection<OrderDoc>`, map nested structures, validate data types, handle schema evolution, and choose cleanly between the flexibility of `Document` and the explicitness of POJOs or manual mappers.

## 2. Understanding the BSON – Document – POJO – Codec Relationship

~~~mermaid
flowchart LR
    D["Domain / application model"] --> M["MongoDB adapter / mapping"]
    M --> A["Document or POJO"]
    A --> C["CodecRegistry / Codec"]
    C --> B["BSON bytes via MongoDB Java Driver"]
    B --> S[("MongoDB collection")]
    S --> B
    B --> C
    C --> A
    A --> M
    M --> D
~~~

| Concept | Responsibility | Misconception to Avoid |
|---|---|---|
| **BSON** | Binary format with its own type system | BSON is not plain JSON or a Java Map |
| **`org.bson.Document`** | Dynamic document representation using Java key/value pairs | Has no automatic schema validation just because it is named Document |
| **POJO** | Java class describing fields and nested objects | Having a Java class does not mean the driver automatically knows how to decode it |
| **`Codec<T>`** | Rules for encoding/decoding type `T` to/from BSON | Not a full business-rule validator |
| **`CodecRegistry`** | Locates the codec for a required Java type | Missing or misordered codecs can fail at runtime |
| **`PojoCodecProvider`** | Generates POJO codecs from class models/conventions/annotations | Not an ORM that handles every immutable type or relationship automatically |
| **MongoDB adapter** | Selects queries, converts models, handles errors, enforces limits | Controllers should not depend directly on `Document` |

**A critical point:** `Document` and POJOs are two **in-memory Java representations**. Both pass through codecs when sending BSON to the server. The key difference is **who is responsible for naming, validating, and extracting fields**: manual code using `Document` versus Java classes and mapping codecs.

## 3. A Running Order Document Example

Suppose we want to store the following data:

~~~javascript
{
  _id: "O-1024",
  customerId: "C-71",
  status: "PENDING",
  version: NumberLong(1),
  shippingAddress: {
    recipient: "Lan",
    city: "Đà Nẵng",
    postalCode: "550000"
  },
  items: [
    { lineId: "L-1", sku: "BOOK-01", quantity: 2 },
    { lineId: "L-2", sku: "PEN-07", quantity: 1 }
  ],
  tags: ["gift", "priority"],
  createdAt: ISODate("2026-11-29T09:00:00Z"),
  schemaVersion: 1
}
~~~

This uses **MongoDB shell** syntax rather than strict JSON because of `NumberLong` and `ISODate`. If using `Document.parse` or other Java APIs, adhere to the JSON/Extended JSON syntax supported by that API rather than copying shell notation verbatim as standard JSON.

Invariants to define before choosing a mapping style:

| Field | Semantics | Rules to Consider |
|---|---|---|
| `_id` | Order identity in the collection | Unique; intentionally choose `String` or `ObjectId` |
| `customerId` | Customer reference key | Do not embed secrets or full account data merely for query convenience |
| `status` | Business status | Allowed values and transitions must be validated |
| `version` | Version number for optimistic concurrency | Keep Int64 type consistent and increment per rules |
| `shippingAddress` | Address snapshot at order placement | Nested document; subfields may be missing in older records |
| `items` | Ordered list of line items | May repeat SKUs; `lineId` provides line identity |
| `tags` | Order labels | If uniqueness is required, use appropriate write operators |
| `createdAt` | Creation timestamp | Use BSON Date type and normalize to UTC |
| `schemaVersion` | Storage schema version | Enables reading older records when structure changes |

A MongoDB document has a **BSON size limit of roughly 16 MiB**. Do not store unbounded lists, large PDF files, or entire event histories in one document just because MongoDB allows nested arrays.

## 4. Approach 1: Working Directly with `Document`

`Document` lives in `org.bson` and behaves much like a `Map<String, Object>`. It is flexible and convenient for testing the driver or writing adapters for evolving data. The trade-off is that field name typos or casting issues usually surface only at runtime.

### 4.1. Building a Document with Nested Objects

~~~java
import java.util.Date;
import java.util.List;
import org.bson.Document;

Document address = new Document("recipient", "Lan")
    .append("city", "Đà Nẵng")
    .append("postalCode", "550000");

List<Document> lines = List.of(
    new Document("lineId", "L-1")
        .append("sku", "BOOK-01")
        .append("quantity", 2),
    new Document("lineId", "L-2")
        .append("sku", "PEN-07")
        .append("quantity", 1)
);

Document order = new Document("_id", "O-1024")
    .append("customerId", "C-71")
    .append("status", "PENDING")
    .append("version", 1L)
    .append("shippingAddress", address)
    .append("items", lines)
    .append("tags", List.of("gift", "priority"))
    .append("createdAt", new Date())
    .append("schemaVersion", 1);
~~~

This snippet creates an **in-memory object tree in the JVM**; it has not yet written anything to MongoDB. Choosing `1L` produces a Java `Long` for `version`; using `1` would produce an `Integer`. In real code, `createdAt` should come from a testable `Clock` with defined precision.

### 4.2. Writing, Reading, and Bounding Results

~~~java
import com.mongodb.client.MongoCollection;
import org.bson.Document;

import static com.mongodb.client.model.Filters.eq;

MongoCollection<Document> orders =
    database.getCollection("orders");

orders.insertOne(order);

Document saved = orders.find(eq("_id", "O-1024")).first();
if (saved == null) {
    // Valid read result, but document not found on the chosen read path.
    throw new IllegalStateException("Order not found");
}
~~~

Here `database` is a `MongoDatabase` provided by infrastructure already configured with hosts, TLS, authentication, timeouts, and a connection pool. Use **a single `MongoClient` managed by the application lifecycle**, rather than opening a new client per HTTP request. `insertOne` can throw duplicate `_id`, data, or connection errors; do not collapse those failures into `saved == null`.

When listing records, always apply explicit filters, projections, sorts, and limits. Unbounded `find()` is unsuitable for large collections.

### 4.3. Reading Data Types: Never Cast Blindly

~~~java
import java.util.List;
import org.bson.Document;

String id = saved.getString("_id");
String status = saved.getString("status");
Object rawVersion = saved.get("version");
if (!(rawVersion instanceof Number versionNumber)) {
    throw new IllegalStateException("version is not numeric");
}
long version = versionNumber.longValue();

Object rawAddress = saved.get("shippingAddress");
if (!(rawAddress instanceof Document addressDoc)) {
    throw new IllegalStateException("shippingAddress missing/invalid");
}
String city = addressDoc.getString("city");

List<Document> items = saved.getList("items", Document.class);
if (items == null) {
    throw new IllegalStateException("items missing");
}
~~~

This uses modern Java `instanceof` pattern matching. It only verifies that `version` is a `Number`; applications with strict monetary or numeric rules must additionally validate **integer values, bounds, exact BSON types, and overflow**. Never pass `BigDecimal` or `Decimal128` arbitrarily through `double`.

`getList("items", Document.class)` assumes all elements are `Document` instances. Corrupt data or legacy schemas can yield unexpected element types; the adapter should signal **INVALID_STORED_DATA** rather than silently substituting an empty list.

### 4.4. Distinguishing Absent Fields, Null, and Empty Objects

~~~java
Document missing = new Document("_id", "A");
Document explicitNull = new Document("_id", "B")
    .append("promotion", null);
Document emptyObject = new Document("_id", "C")
    .append("promotion", new Document());

boolean missingHasField = missing.containsKey("promotion");  // false
boolean nullHasField = explicitNull.containsKey("promotion"); // true
boolean emptyHasField = emptyObject.containsKey("promotion"); // true
~~~

Calling `get("promotion")` can return `null` for both **missing** and **explicit null**. When the domain must distinguish them, use `containsKey` and check the type. A MongoDB query `{promotion: null}` also matches documents without the field; to match explicit BSON null only, use appropriate type/existence predicates.

**Do not automatically normalize** missing, null, `{}`, `[]`, and `""` into a single value without knowing their business meaning.

### 4.5. Strengths and Weaknesses of `Document`

**Strengths:** fast structural iteration, convenient inspection of dynamic BSON data, easy handling of records with varying attribute sets or partial migrations.

**Weaknesses:** field names scattered as raw strings; typo-prone; type checks deferred to runtime; hard to express compile-time invariants; read logic easily leaks into controllers; schema changes can cause unexpected failures in `getString`/`getLong` calls.

To reduce risk, centralize mapping inside **a single adapter**, use purposefully named field constants, and convert to validated DTOs/domain objects before crossing the business boundary.

## 5. How Do `BsonDocument`, `Document`, and JSON Differ?

The MongoDB Java Driver also provides `org.bson.BsonDocument`, which stores values using strongly typed BSON classes like `BsonString`, `BsonInt32`, `BsonInt64`, `BsonArray`, or `BsonDateTime`.

~~~java
import org.bson.BsonDocument;
import org.bson.BsonInt64;
import org.bson.BsonString;

BsonDocument typed = new BsonDocument()
    .append("_id", new BsonString("O-1024"))
    .append("version", new BsonInt64(1L));

String id = typed.getString("_id").getValue();
long version = typed.getInt64("version").getValue();
~~~

| Representation | Access Style | Best Suited For |
|---|---|---|
| `Document` | Common Java values, `Map`-like | Standard CRUD, dynamic mapping |
| `BsonDocument` | Explicit `BsonValue` objects carrying exact BSON types | Strict BSON type control and protocol-level operations |
| `RawBsonDocument` | Raw/lazy BSON representation per driver API | Specialized optimizations/tooling requiring understanding of ownership and decoding |
| POJO + codec | Strongly typed Java properties | Relatively stable schemas wanting Java-boundary type safety |

`Document.toJson()` can produce **MongoDB Extended JSON** to represent types like `ObjectId`, dates, or binary data. It is **not** a default web-client REST JSON serializer, nor is it a PII-redaction tool. Never log `Document.toJson()` for orders containing addresses, tokens, or account details.

`Document.parse(...)` parses inputs according to driver/Extended JSON rules; it does not validate business rules and does not accept all shell syntax by default. When receiving HTTP JSON from clients, validate schema and permissions before persisting; never allow callers to set fields like `status`, `tenantId`, `version`, or admin flags directly.

## 6. Approach 2: POJO Codecs – Turning Schema into Java Classes

When documents have a fairly stable structure, POJOs provide typed getter/setter access. The driver uses a `Codec<T>` to convert `OrderDoc` to BSON and back.

### 6.1. Writing a POJO Structured for Easy Decoding

For example, a storage model class with a **public no-argument constructor** and **public getters/setters** compatible with standard POJO codec conventions. Note that this class is a **storage model**, not necessarily the domain entity:

~~~java
import java.util.Date;
import java.util.List;
import org.bson.codecs.pojo.annotations.BsonId;
import org.bson.codecs.pojo.annotations.BsonIgnore;

public class OrderDoc {
    @BsonId
    private String id;
    private String customerId;
    private String status;
    private Long version;
    private ShippingAddress shippingAddress;
    private List<OrderLine> items;
    private Date createdAt;
    private Integer schemaVersion;

    public OrderDoc() {}

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }

    public String getCustomerId() { return customerId; }
    public void setCustomerId(String value) { customerId = value; }

    public String getStatus() { return status; }
    public void setStatus(String value) { status = value; }

    public Long getVersion() { return version; }
    public void setVersion(Long value) { version = value; }

    public ShippingAddress getShippingAddress() {
        return shippingAddress;
    }
    public void setShippingAddress(ShippingAddress value) {
        shippingAddress = value;
    }

    public List<OrderLine> getItems() { return items; }
    public void setItems(List<OrderLine> value) { items = value; }

    public Date getCreatedAt() { return createdAt; }
    public void setCreatedAt(Date value) { createdAt = value; }

    public Integer getSchemaVersion() { return schemaVersion; }
    public void setSchemaVersion(Integer value) {
        schemaVersion = value;
    }

    @BsonIgnore
    public String getDisplayLabel() {
        return id + " (" + status + ")";
    }

    public static class ShippingAddress {
        private String recipient;
        private String city;

        public ShippingAddress() {}
        public String getRecipient() { return recipient; }
        public void setRecipient(String value) { recipient = value; }
        public String getCity() { return city; }
        public void setCity(String value) { city = value; }
    }

    public static class OrderLine {
        private String lineId;
        private String sku;
        private Integer quantity;

        public OrderLine() {}
        public String getLineId() { return lineId; }
        public void setLineId(String value) { lineId = value; }
        public String getSku() { return sku; }
        public void setSku(String value) { sku = value; }
        public Integer getQuantity() { return quantity; }
        public void setQuantity(Integer value) { quantity = value; }
    }
}
~~~

This example intentionally uses wrapper types `Long` and `Integer` to distinguish missing/null fields from `0`; domain mapping checks for nulls and valid values. Declaring `version` as `Long` does not make it auto-increment.

**Annotation notes:** `@BsonId` marks the property mapped to `_id`; `@BsonIgnore` excludes the computed getter from persistence when POJO codec annotation conventions are enabled appropriately. `@BsonProperty("stored_name")` can rename fields if needed, though this example keeps matching names for `customerId` and other fields to avoid confusion between Java properties and BSON fields.

### 6.2. Configuring `CodecRegistry` and `MongoClient`

Typical configuration with the **MongoDB Java Sync Driver**:

~~~java
import com.mongodb.ConnectionString;
import com.mongodb.MongoClientSettings;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoDatabase;
import org.bson.codecs.configuration.CodecRegistry;
import org.bson.codecs.pojo.PojoCodecProvider;

import static org.bson.codecs.configuration.CodecRegistries.fromProviders;
import static org.bson.codecs.configuration.CodecRegistries.fromRegistries;

String uri = "mongodb://mongo.db.example.internal:27017/?tls=true";

PojoCodecProvider pojoProvider = PojoCodecProvider.builder()
    .automatic(true)
    .build();

CodecRegistry registry = fromRegistries(
    MongoClientSettings.getDefaultCodecRegistry(),
    fromProviders(pojoProvider)
);

MongoClientSettings settings = MongoClientSettings.builder()
    .applyConnectionString(new ConnectionString(uri))
    .codecRegistry(registry)
    .build();

try (MongoClient client = MongoClients.create(settings)) {
    MongoDatabase database = client.getDatabase("app");
    MongoCollection<OrderDoc> orders =
        database.getCollection("orders", OrderDoc.class);

    OrderDoc existing = orders.find().first();
    // Use existing inside the adapter, checking for null before access.
}
~~~

**Step-by-step explanation:**

1. `PojoCodecProvider.builder().automatic(true)` enables automatic codec generation for POJOs compatible with the provider's conventions and annotations.
2. `MongoClientSettings.getDefaultCodecRegistry()` preserves built-in codecs for standard BSON types (`Document`, `String`, `Date`, `ObjectId`, etc.) before adding the POJO provider.
3. `fromRegistries` composes registries in order. Order matters when multiple codecs can handle a type; avoid unintentionally overriding standard codecs.
4. `getCollection("orders", OrderDoc.class)` selects the Java type for **decoding documents on read** and encoding POJOs on write.
5. `MongoClient` should be created once in infrastructure and reused; the `try` block only illustrates a small standalone program lifecycle.

Addresses shown here are **illustrative**, not real endpoints. Never hardcode credentials in source code; production connections require truststores/TLS, credentials, timeouts, pools, and policy-driven read/write concerns.

### 6.3. Why `automatic(true)` Is Not Magic

- Classes without a constructor/instantiation strategy supported by the provider may **fail to decode**.
- Getters/setters, naming conventions, generics, private/final fields, annotations, and inheritance all affect behavior.
- Certain Java types or custom value objects require **custom codecs** or intermediate mappers.
- Older BSON documents may lack fields that the Java class assumes are present.
- Automatic mapping does not create unique indexes, validate `status`, enforce CAS, or enforce authorization.
- Even with POJO codecs, query filters/updates written with string paths like `"shippingAddress.city"` must match **actual BSON field names**, not necessarily Java property names if renamed via annotations.

For critical storage models, **register classes explicitly** or maintain round-trip tests for all expected POJOs. `automatic(true)` speeds up demos, but it can broaden automatic codec inference further than intended in complex systems.

## 7. CRUD with `MongoCollection<OrderDoc>`

### 7.1. Inserting and Reading by ID

~~~java
import static com.mongodb.client.model.Filters.eq;

// collection is initialized with codecs for OrderDoc.
OrderDoc order = new OrderDoc();
order.setId("O-2048");
order.setCustomerId("C-81");
order.setStatus("PENDING");
order.setVersion(1L);
order.setSchemaVersion(1);

OrderDoc.ShippingAddress address =
    new OrderDoc.ShippingAddress();
address.setRecipient("Hà");
address.setCity("Huế");
order.setShippingAddress(address);
order.setItems(java.util.List.of());
order.setCreatedAt(new java.util.Date());

orders.insertOne(order);

OrderDoc found = orders.find(eq("_id", "O-2048")).first();
if (found == null) {
    throw new IllegalStateException("Order unexpectedly missing");
}
~~~

Declaring a typed `MongoCollection<OrderDoc>` does not alter types on the server. MongoDB still stores BSON as usual; only the **Java driver** converts it to POJOs on read. Two clients can access the same collection via `Document` or `OrderDoc` as long as codecs and schemas align.

### 7.2. Partial Updates Instead of Overwriting the Whole POJO

A common mistake:

~~~java
OrderDoc current = orders.find(eq("_id", orderId)).first();
if (current != null) {
    current.setStatus("PAID");
    orders.replaceOne(eq("_id", orderId), current);
}
~~~

If two writers read the same version and change different fields, **replacing the entire document** can overwrite the other writer's changes. For contended single-attribute updates, use **update operators** and version predicates:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import org.bson.conversions.Bson;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.inc;
import static com.mongodb.client.model.Updates.set;

static boolean markPaid(
    MongoCollection<OrderDoc> orders,
    String orderId,
    long expectedVersion
) {
    Bson filter = and(
        eq("_id", orderId),
        eq("status", "PENDING"),
        eq("version", expectedVersion)
    );
    Bson change = combine(
        set("status", "PAID"),
        inc("version", 1L)
    );
    UpdateResult result = orders.updateOne(filter, change);
    return result.getMatchedCount() == 1L;
}
~~~

This is a **helper method** to place inside an adapter/class. MongoDB guarantees that an update to **a single document** is atomic within that document. A `false` return could mean the document is missing, its version changed, or its status changed; do not guess between 404 and 409 without sufficient evidence.

**POJO codecs do not widen transaction scope.** If you must commit changes to `orders` and `outbox` together, configure a MongoDB transaction explicitly; never assume one Java method calling two `insert`/`update` statements creates a transaction.

### 7.3. Queries Still Use BSON Field Names and MongoDB Operators

~~~java
import com.mongodb.client.MongoCollection;
import java.util.ArrayList;
import java.util.List;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.elemMatch;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Filters.gte;
import static com.mongodb.client.model.Sorts.descending;

List<OrderDoc> result = orders.find(and(
        eq("customerId", "C-71"),
        elemMatch("items", and(
            eq("sku", "BOOK-01"),
            gte("quantity", 2)
        ))
    ))
    .sort(descending("createdAt"))
    .limit(20)
    .into(new ArrayList<>());
~~~

`$elemMatch` ensures that both SKU and quantity predicates hold for **the same element of the `items` array**. Writing `"items.sku"="BOOK-01"` and `"items.quantity">=2` as two separate conditions can match across **two different array elements**. Typed collections define the Java return type; they do not change filter semantics.

When sorting records that can share identical `createdAt` timestamps, add a tie-breaker such as `_id` for stable pagination, and design indexes for the actual filter, sort, and limit.

## 8. Field Naming: `_id`, `@BsonId`, and `@BsonProperty`

### 8.1. `_id` Is a Special Field

MongoDB requires every document in a collection to have a unique `_id`. In Java:

- With `Document`, you can set `new Document("_id", "O-1024")`.
- With POJOs, `@BsonId` marks the property mapped to `_id`.
- If `_id` is omitted on insert, ID generation depends on the driver, codec, POJO ID generator, and insert method; do not rely on implicit defaults when business logic requires deterministic keys.

**A `String` ID is not an `ObjectId`.** If an existing collection stores `ObjectId`, filtering `eq("_id", "507f...")` with a `String` will not match the `ObjectId` holding that hex value. Align ID types and conversion at the API/adapter boundary.

~~~java
import org.bson.types.ObjectId;

ObjectId id = new ObjectId("507f1f77bcf86cd799439011");
// Filter by ObjectId when _id in BSON is actually an ObjectId.
~~~

A 24-character hex string does not automatically become an `ObjectId` if code stores it as a String. Also never pass client-supplied ObjectIds straight into queries without validating format, ownership, and tenant scope.

### 8.2. Intentionally Renaming BSON Fields

~~~java
import org.bson.codecs.pojo.annotations.BsonId;
import org.bson.codecs.pojo.annotations.BsonProperty;

public class CustomerDoc {
    @BsonId
    private String id;

    @BsonProperty("display_name")
    private String displayName;

    public CustomerDoc() {}
    public String getId() { return id; }
    public void setId(String id) { this.id = id; }
    public String getDisplayName() { return displayName; }
    public void setDisplayName(String value) { displayName = value; }
}
~~~

When the stored schema uses `display_name`, filters must use the **BSON field name**:

~~~java
import static com.mongodb.client.model.Filters.eq;

// Correct when BSON stores field "display_name".
var filter = eq("display_name", "Lan");
~~~

**Do not treat `@BsonProperty` as an automatic field-name rewriter across every query builder.** Filters and updates constructed with raw path strings operate on BSON structures and must match the stored schema.

### 8.3. Choosing Stable Conventions and Annotations

POJO codec annotations like `@BsonId`, `@BsonProperty`, `@BsonIgnore`, and `@BsonCreator` only work when supported by the configured conventions and codec provider. When customizing `PojoCodecProvider`, **do not accidentally drop annotation conventions**.

Renaming a Java property is not an automatic migration of existing data. Changing `customerId` to `buyerId` without a mapping strategy or migration can cause old documents to decode as `null` and break existing queries and indexes. Check **read paths, write paths, indexes**, and other consumers.

## 9. Nested Objects, Arrays, and Dynamic Attributes

### 9.1. Nested POJOs

`OrderDoc` contains `ShippingAddress` and `List<OrderLine>`. When decoding BSON:

~~~javascript
{
  shippingAddress: { recipient: "Lan", city: "Đà Nẵng" },
  items: [
    { lineId: "L-1", sku: "BOOK-01", quantity: 2 }
  ]
}
~~~

`PojoCodecProvider` must know how to decode child classes, collection types, and nested fields. Under common POJO conventions, **compatible nested types** map automatically; if a nested type is an unsupported custom class, register a dedicated codec or write a mapper.

### 9.2. Null and Missing in POJOs

`Document` lets you call `containsKey("promotion")`. A POJO with a `Promotion promotion` property, however, receives `null` in both cases:

~~~javascript
{ _id: "A" }
{ _id: "B", promotion: null }
~~~

If the domain needs to distinguish **never had the field** from **has the field set to explicit null**, a simple POJO loses that distinction; you will need:

- An explicit schema state field (`promotionState`, `schemaVersion`) if it is a business invariant.
- `Document`/BSON-aware mapping for that field retaining presence metadata.
- A combined DTO/adapter design rather than relying on `Optional<T>` to infer full BSON presence.

On writes, driver/POJO conventions and codec choices may omit or encode null fields per policy. **Run round-trip tests** with missing, null, and empty values rather than assuming they behave identically.

### 9.3. `Map` for Dynamic Attributes

If an order has `metadata` as a bounded set of key/value pairs, `Map<String, String>` can work:

~~~java
import java.util.Map;

Map<String, String> metadata = Map.of(
    "source", "mobile",
    "campaign", "autumn"
);
~~~

However, never accept arbitrary keys from clients and embed them blindly into documents: special field names, dots, `$` prefixes, duplicate keys, nesting depth, and size can cause query, indexing, and update issues. MongoDB has version- and tool-dependent capabilities/limits for field names containing such characters; **safe key conventions and validation** are far easier to operate.

Dynamic attribute maps should never hold secrets, tokens, or authorization flags editable by clients. If metadata keys are queried frequently, promote them into explicit indexed schema fields; unbounded maps carry heavy operational costs.

### 9.4. Unbounded Arrays and Size

With `List<OrderLine>`, POJO mapping reads the entire list, which does not prevent a document from accumulating 100,000 elements. If line items require pagination or high-rate independent writes, consider a **separate collection** instead of embedding everything. The 16 MiB BSON limit is a hard ceiling, not a target document size.

## 10. BSON Types You Must Explicitly Standardize

### 10.1. Key Type Matrix

| BSON / Storage | Typical Java Type | Risk |
|---|---|---|
| String | `String` | Storing numbers/dates as strings breaks query consistency |
| Int32 / Int64 | `Integer` / `Long` | `getLong` does not convert all `Number` types; mixed-type schemas |
| Double | `Double` | Unsuitable for money needing exact decimal precision |
| Decimal128 | `org.bson.types.Decimal128`, or configured decimal mapping | `BigDecimal` precision/range/scale must be verified |
| ObjectId | `org.bson.types.ObjectId` | Hex string is not the same type as BSON ObjectId |
| DateTime | `java.util.Date`, or appropriate Java Time codec/mapper | Display timezone and millisecond precision limits |
| Binary | `org.bson.types.Binary`, `byte[]` via codec | Subtype, payload size, defensive copies for mutable byte arrays |
| Array | `List<T>` or BSON array | Ordering, nulls, element schemas, and size |
| Embedded document | Nested POJO, `Document`, or `BsonDocument` | Missing fields, renames, and lifecycle |
| BSON null / missing | `null` or intentional status | Simple POJOs can lose the distinction |

### 10.2. Money: Use Decimal Intentionally

~~~java
import java.math.BigDecimal;
import org.bson.Document;
import org.bson.types.Decimal128;

BigDecimal amount = new BigDecimal("123456.78");
Document payment = new Document("orderId", "O-1024")
    .append("amount", new Decimal128(amount))
    .append("currency", "VND");

Decimal128 stored = payment.get("amount", Decimal128.class);
BigDecimal decoded = stored.bigDecimalValue();
~~~

This illustrates the data type only, not a complete VND currency design. The domain must specify currency units, scale/rounding rules, non-negative constraints, and bounds. **Never pass exact decimal values through `double`**.

### 10.3. Time: BSON DateTime

~~~java
import java.time.Instant;
import java.util.Date;
import org.bson.Document;

Instant created = Instant.parse("2026-11-29T09:00:00Z");
Document data = new Document("createdAt", Date.from(created));

Date stored = data.getDate("createdAt");
Instant roundTripped = stored.toInstant();
~~~

BSON DateTime stores milliseconds since the UTC epoch. `Date` / `Instant` do not carry local timezones; timezones belong to presentation or business rules. Java `Instant` has sub-millisecond precision, which is **truncated** when stored as BSON DateTime.

If POJOs use `Instant`, `LocalDate`, or `OffsetDateTime`, verify the codec provider, driver version, and actual mapping behavior. Do not assume all Java Time types are handled uniformly.

### 10.4. UUIDs and Identifier Types

UUIDs have binary subtypes/representations depending on driver settings and historical data. When using UUIDs, configure **UUID representation** explicitly—typically `STANDARD` for new data where appropriate—and plan for any data written with legacy representations.

~~~java
import com.mongodb.MongoClientSettings;
import org.bson.UuidRepresentation;

MongoClientSettings settings = MongoClientSettings.builder()
    .uuidRepresentation(UuidRepresentation.STANDARD)
    // ... codecRegistry, connection settings, TLS...
    .build();
~~~

This is illustrative configuration only. Never change the UUID representation on a live system with legacy data without testing existing IDs; changing it can make UUID queries fail to match existing documents even though the bytes remain in storage.

### 10.5. Binary Data and Files

~~~java
import org.bson.Document;
import org.bson.types.Binary;

byte[] smallSignature = new byte[] {0x01, 0x02, 0x03};
Document doc = new Document("signature", new Binary(smallSignature));
~~~

For large images or PDFs, avoid embedding them inside documents due to size limits and read amplification. Use **GridFS** or object storage while keeping metadata, reference keys, and checksums in MongoDB. Never treat Base64 as encryption; Base64 is only an encoding.

## 11. Immutable POJOs, Java Records, and Custom Codecs

### 11.1. A Setter-Based POJO Does Not Mean the Domain Cannot Be Immutable

A storage POJO with setters is convenient for decoders, while the domain model may use records, value objects, or invariant-enforcing constructors. Separate the two layers:

~~~java
import java.util.List;
import java.util.Objects;

record OrderView(
    String id,
    String status,
    long version,
    List<String> skus
) {
    OrderView {
        Objects.requireNonNull(id);
        Objects.requireNonNull(status);
        skus = List.copyOf(skus);
        if (version < 1) {
            throw new IllegalArgumentException("Invalid version");
        }
    }
}

static OrderView toOrderView(OrderDoc stored) {
    if (stored == null || stored.getItems() == null ||
        stored.getVersion() == null) {
        throw new IllegalStateException("Invalid persisted Order");
    }
    return new OrderView(
        stored.getId(),
        stored.getStatus(),
        stored.getVersion(),
        stored.getItems().stream().map(OrderDoc.OrderLine::getSku).toList()
    );
}
~~~

`toOrderView` is a **sample method** meant to live inside a mapper/class, not a top-level Java function. The example uses modern Java features (`record` and `Stream.toList()`).

**Benefit:** every document read passes through one invariant-checking boundary instead of letting controllers rely directly on nullable getters. If an element inside `items` is malformed, the mapper should raise a classified data error rather than silently filtering out invalid lines.

### 11.2. Can Java Records Be Used Directly as POJOs?

Support for mapping immutable classes and Java records **depends on the MongoDB Java Driver version, registered codec providers, and conventions**. Some configurations provide constructor/record codecs or annotations; the public no-args + setter POJO pattern **is not the only strategy**.

Before persisting records directly, verify:

1. Whether your exact driver version includes a **record/constructor codec**.
2. Whether parameter names/annotations map `_id`, nested fields, and renamed fields properly.
3. Whether null, missing, and default values behave as expected.
4. Whether custom types like `Money`, `OrderId`, or `Email` have matching codecs.
5. **Write → read → semantic equality** tests across both new and legacy records.

If any requirement is unmet, use a dedicated storage POJO or **manual mapper** instead of tying domain immutability to unverified automagic behavior.

### 11.3. When Should You Write a Custom Codec?

A custom `Codec<T>` makes sense when a value has a specialized BSON representation requiring exact encoding control. You implement the MongoDB Codec API contract:

~~~java
import org.bson.BsonReader;
import org.bson.BsonWriter;
import org.bson.codecs.DecoderContext;
import org.bson.codecs.EncoderContext;

// Illustrative skeleton: must decode/encode exact BSON format.
interface IllustrativeCodecContract<T> {
    T decode(BsonReader reader, DecoderContext context);
    void encode(BsonWriter writer, T value, EncoderContext context);
    Class<T> getEncoderClass();
}
~~~

This interface **illustrates the key signatures**, not a complete registrable codec. A real codec implements `org.bson.codecs.Codec<T>` and must strictly follow BSON read/write state transitions, missing/null handling, nested values, precision, and schema versioning. Custom codecs are harder to maintain than simple mappers; choose them only with clear justification.

**Prefer manual mappers** when translating 5–10 fields and enforcing domain invariants. Never write complex binary codecs just to avoid a few readable lines of mapping code.

## 12. Distinguishing the MongoDB Java Driver from Spring Data MongoDB

These two integration approaches **do not share the same default mapping layer**:

| Approach | Core API | Primary Mapping Layer | Familiar Annotations |
|---|---|---|---|
| MongoDB Java Sync Driver | `MongoClient`, `MongoDatabase`, `MongoCollection<T>` | `CodecRegistry`, `PojoCodecProvider` | `@BsonId`, `@BsonProperty` |
| Spring Data MongoDB | `MongoTemplate`, repositories | `MappingMongoConverter` and Spring Data mapping context | `@Document`, `@Id`, `@Field` |

**Do not assume** adding Spring's `@Document` to a POJO makes a raw driver `MongoCollection<T>` use Spring's converter. Conversely, driver `@BsonProperty` annotations do not automatically substitute for all Spring Data annotations.

Spring Data example:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.core.mapping.Field;

@Document(collection = "orders")
public class SpringOrderEntity {
    @Id
    private String id;

    @Field("customerId")
    private String customerId;

    public SpringOrderEntity() {}
    public String getId() { return id; }
    public void setId(String value) { id = value; }
    public String getCustomerId() { return customerId; }
    public void setCustomerId(String value) { customerId = value; }
}
~~~

Spring Data offers different mapping capabilities from raw POJO codecs, including constructor/record support in appropriate versions, custom converters, and lifecycle callbacks. Stick to the API docs of whichever stack you choose; mixing samples from both stacks can yield unexpected BSON output.

**The choice depends on needs:** the raw driver works well when you want direct control over the MongoDB API and codecs; Spring Data works well when an application already uses Spring repositories/templates and Spring mapping conventions. Neither can be declared universally faster without benchmarking the actual workload.

## 13. Schema Evolution: When Legacy Documents Differ from Current Java Classes

MongoDB does not require every document in a collection to share the exact same fields. That enables rapid iteration, but it is also a source of **silent mapping failures**.

### 13.1. Structural Change Example

Schema v1:

~~~json
{
  "_id": "O-42",
  "customerId": "C-7",
  "shippingCity": "Hà Nội",
  "schemaVersion": 1
}
~~~

Schema v2:

~~~json
{
  "_id": "O-42",
  "customerId": "C-7",
  "shippingAddress": {
    "city": "Hà Nội",
    "recipient": "Lan"
  },
  "schemaVersion": 2
}
~~~

If the POJO only declares `shippingAddress`, a v1 document decodes with `shippingAddress = null`. If the mapper calls `getShippingAddress().getCity()` without checking, a `NullPointerException` triggers far away from migration logic.

### 13.2. Versioning Strategy

A safe rollout typically follows these steps:

1. **Expand read:** deploy readers that understand both v1 and v2, or mappers that translate legacy data under explicit rules.
2. **Deploy write v2:** write the new schema and avoid writing conflicting variants unintentionally.
3. **Controlled backfill:** migrate v1 records to v2 in bounded batches with limits, checkpoints, and idempotent retries.
4. **Measure:** count documents by `schemaVersion`, mismatched types, missing fields, and decode errors.
5. **Contract:** once all readers/writers are compatible and data is migrated, retire legacy branches.

Never change a field's type from string to document without checking queries/indexes, CDC events, Redis caches, and direct database consumers.

### 13.3. Version-Aware Adapter Mapping

~~~java
import org.bson.Document;

static String cityFromStoredOrder(Document doc) {
    Number v = (Number) doc.get("schemaVersion");
    int version = v == null ? 1 : v.intValue();

    return switch (version) {
        case 1 -> {
            String city = doc.getString("shippingCity");
            if (city == null) {
                throw new IllegalStateException("v1 city missing");
            }
            yield city;
        }
        case 2 -> {
            Object raw = doc.get("shippingAddress");
            if (!(raw instanceof Document nested)) {
                throw new IllegalStateException("v2 address invalid");
            }
            String city = nested.getString("city");
            if (city == null) {
                throw new IllegalStateException("v2 city missing");
            }
            yield city;
        }
        default -> throw new IllegalStateException(
            "Unsupported stored schema version: " + version
        );
    };
}
~~~

This shows that **version-based reading** is far more explicit than forcing all BSON shapes into one POJO and patching null errors everywhere. It uses modern Java switch expressions; in production, verify that `schemaVersion` is actually a valid integer type before casting.

## 14. Validation, Security, and Data Ownership

A codec only decodes data. It **does not prove** that client-submitted data is valid or that the caller is authorized to set every field.

### 14.1. Never Bind Requests Directly to Storage Documents

Example of an untrusted request:

~~~json
{
  "customerId": "C-71",
  "status": "PAID",
  "version": 999,
  "tenantId": "other-tenant",
  "isAdmin": true
}
~~~

If a controller converts the entire request JSON into a `Document` and passes it to `insertOne` or `$set`, clients can overwrite **server-owned fields**. Likewise with automatic POJOs, having a public setter does not mean an API should expose every setter to clients.

A safer flow:

~~~mermaid
flowchart LR
    HTTP["Validated Request DTO"] --> APP["Use case + authorization"]
    APP --> DOMAIN["Domain command"]
    DOMAIN --> MAP["Storage mapper"]
    MAP --> BSON["Document / OrderDoc"]
    BSON --> DB[("MongoDB")]
~~~

The use case sets `status=PENDING`, `version=1`, and `tenantId` from the authenticated caller, ignoring any client-supplied values for those fields. Queries must also enforce **tenant filters** along ownership boundaries rather than filtering by `_id` alone in multi-tenant systems.

### 14.2. Validation at the Right Layer

| Layer | Type of Check | Examples |
|---|---|---|
| API boundary | Request shape, length, encoding | Non-empty `sku`, `items` at most 100 |
| Domain/application | Invariants and authorization | Only owner can view; disallow CANCELLED→PAID |
| Storage mapper | BSON types and `schemaVersion` | `version` is non-negative integer, `shippingAddress` has right type |
| MongoDB collection validator | Server-enforced document schema constraints | JSON Schema validation for field types and required fields |
| Database index/transaction | Uniqueness, atomic conditional writes | Unique `_id`, CAS on `version` |

A database validator rejects malformed data but cannot replace domain checks, since domain rules span states and user permissions. Conversely, never rely solely on Java validation if external clients or worker scripts can write directly to MongoDB.

### 14.3. Protecting Sensitive Data

- Never log raw `Document.toJson()` when PII, tokens, payment info, or personal data are present.
- Enforce TLS with certificate verification, least-privilege credentials, and keep secrets out of committed connection strings.
- Enforce payload size and object depth limits before constructing BSON.
- Never build update queries from client-supplied field names without allowlisting, especially paths touching system fields.
- If using field-level encryption, ensure codecs/mappings align with encryption policies and search capabilities; do not assume encrypted fields can be queried or indexed like plaintext.

## 15. Indexes, Projections, and Performance: Codecs Do Not Fix Slow Queries

POJO codecs improve how Java **works with data**; they do not create indexes or shorten network round trips. Example query:

~~~javascript
db.orders.find({
  customerId: "C-71",
  "shippingAddress.city": "Đà Nẵng"
}).sort({createdAt: -1, _id: -1}).limit(20)
~~~

An index to evaluate:

~~~javascript
db.orders.createIndex({
  customerId: 1,
  "shippingAddress.city": 1,
  createdAt: -1,
  _id: -1
})
~~~

Always run `explain("executionStats")` to inspect `totalKeysExamined`, `totalDocsExamined`, sort plans, and returned counts. If a BSON field was renamed via annotation, indexes and queries must reference the **server-side stored name**.

### 15.1. Projections Can Produce "Incomplete" POJOs

~~~java
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Projections.include;

OrderDoc partial = orders.find(eq("_id", "O-1024"))
    .projection(include("status", "version"))
    .first();
~~~

This query returns only the projected fields plus `_id` by default. If decoded into a full `OrderDoc`, omitted fields become **null/defaults**. If you subsequently pass that partial POJO to `replaceOne`, you risk wiping out all remaining fields!

**Recommendation:** for summary queries, use a dedicated summary DTO/projection or lightweight `Document` and map fields explicitly. Never pass a partially projected POJO to a full-document replacement.

### 15.2. Measuring Two Distinct Costs

| Cost | How to Identify |
|---|---|
| **Database/query** | Index scans, document scans, sorts, network round trips, read concern |
| **Codec/mapping** | BSON decoding, object allocation, GC pressure, mapping/validation |

If POJOs appear slower than `Document`, benchmark **with the same dataset, same projection, same driver/version, same pool, and proper warm-up**. Never blame codecs for latency caused by unindexed queries or mismatched payloads. With large arrays, decoding the entire object tree every time can pressure heap memory even when the server query is fast.

### 15.3. Avoiding Unbounded Collection Loads

~~~java
import java.util.ArrayList;
import java.util.List;
import static com.mongodb.client.model.Sorts.descending;

List<OrderDoc> page = orders.find()
    .sort(descending("createdAt", "_id"))
    .limit(50)
    .into(new ArrayList<>());
~~~

This only fetches the first page in descending order without a **next-page cursor**. For real paginated APIs, use keyset conditions / paging tokens aligned to the sort order and enforce a maximum page limit; large `skip` offsets perform poorly and shift under concurrent writes.

## 16. Handling Decoding Errors vs. Write Errors Differently

### 16.1. Error Categories to Separate

| Situation | Meaning | How to Handle |
|---|---|---|
| `find(...).first()==null` | No record found on that read path | `NOT_FOUND` per policy, not a codec exception |
| Missing codec for `OrderDoc` | Java/registry configuration lacks type mapping | Fix `CodecRegistry`; do not return 404 |
| Wrong BSON field type / missing required field | Schema evolution or invalid stored data | `INVALID_STORED_DATA`, migration/reconciliation |
| Duplicate `_id` or unique index | Business key collision | Classify duplicate; reconcile command ID on retry |
| CAS `matchedCount=0` | Current filter conditions not met | Conflict / not found / invalid transition per contract |
| Timeout during insert/update | Unknown whether server committed | `UNKNOWN_OUTCOME` if unconfirmed |
| Permission/TLS/auth failure | Privilege, configuration, or infrastructure failure | Remediate; never translate to an empty document |

A client-side `CodecConfigurationException` or `CodecException` does not mean the database lost data; it often means **the client does not know how to decode** a type or existing document. Isolate the cause before taking destructive actions such as deleting or recreating records.

### 16.2. Never Swallow All Exceptions

~~~java
// Wrong: hides network and codec failures.
try {
    return orders.find(eq("_id", id)).first();
} catch (RuntimeException ex) {
    return null;
}
~~~

Only consider `NOT_FOUND` when the query legitimately returns `null`. When the driver throws an exception, preserve it as a **technical failure** with correlation IDs and sanitized logs. Retry only transient eligible errors; retrying writes with side effects requires idempotency or safe preconditions.

### 16.3. Minimum Test Suite for Both Mapping Styles

1. **Round-trip:** write via `Document`, read via POJO; then write POJO, read via `Document`; compare BSON fields and domain values.
2. **Nested arrays:** test 0, 1, and multiple elements, plus elements with missing or mistyped fields.
3. **Null vs. absent:** read missing `promotion`, explicit null, and empty object; verify mapping policy.
4. **BSON types:** String ID vs. ObjectId, Int32 vs. Int64, decimals, sub-millisecond dates, UUID representation.
5. **Annotations:** verify `@BsonId`, `@BsonProperty`, and `@BsonIgnore` produce the expected BSON shapes.
6. **Projections:** read a subset of fields and ensure partial POJOs cannot replace full aggregates.
7. **Schema version:** read v1/v2; unsupported versions fail explicitly.
8. **Concurrent writes:** two writers targeting the same version; only one CAS succeeds.
9. **Failures:** codec errors, duplicate index violations, post-send timeouts, database unavailable.
10. **Security:** client requests cannot alter `tenantId`, `status`, or `version` outside permitted business transitions.

Do not rely solely on mocked `MongoCollection` tests; BSON codec nuances, index/validator enforcement, and transactions **surface only against a real MongoDB instance** in an integration test environment.

## 17. Choosing `Document`, POJO Codec, or Manual Mapper?

| Scenario | Recommendation | Rationale |
|---|---|---|
| Prototyping, inspection, migrations of varying shapes | `Document` | Flexible and directly exposes BSON fields |
| Relatively stable data, JavaBean-friendly, round-trip tested | POJO codec | Cuts boilerplate field access with typed collections |
| Immutable domain with strict rules; legacy schemas need conversion | Storage DTO + manual mapper | Keeps boundaries, validation, and evolution explicit |
| Specialized BSON types or protocol-level manipulation | `BsonDocument`/custom codec | Fine-grained control over types and encoding |
| Spring Data MongoDB as primary stack | Spring mapping/converters | Integrates with Spring repositories, templates, and annotations |
| Narrow projections for API responses | Dedicated DTO/projection/small `Document` | Avoids decoding unnecessary full object trees |
| Many types unsupported out of the box | Custom codec or mapper | Tested, explicit conversions |

**Never choose merely because "typed POJOs look cleaner" or "Document is faster to write."** Evaluate against schema churn, invariant strictness, framework coupling, query/index needs, decode overhead, and legacy compatibility.

### 17.1. Quick Decision Guide

~~~mermaid
flowchart TD
    A["Need to read/write MongoDB BSON"] --> B{"Schema stable and JavaBean-friendly?"}
    B -- "Yes" --> C{"Can domain separate storage model?"}
    C -- "Yes" --> D["POJO codec + mapper validation"]
    C -- "No" --> E["Review coupling; test before direct use"]
    B -- "No / Dynamic" --> F{"Need detailed field/BSON presence info?"}
    F -- "Yes" --> G["Document / BsonDocument"]
    F -- "No" --> H["Dedicated DTO + explicit mapping"]
    D --> I["Round-trip + schema migration + codec tests"]
    E --> I
    G --> I
    H --> I
~~~

## 18. Practice Lab

**Scenario:** A Java application models `Order` with `orderId`, `customerId`, `status`, `version`, `shippingAddress`, up to 100 line items, and optional metadata. MongoDB is the authoritative source; Redis holds a summary cache, Cassandra holds events, and Neo4j holds a relational read model. Concurrent requests may update the same order.

**Requirements:**

1. Build a `Document` for an order with nested address, two items, and `version=1L`. Read it back with `MongoCollection<Document>` and check `version`'s type.
2. Create an `OrderDoc` class with a no-arg constructor, getters/setters, and `@BsonId`. Explain why an immutable domain model should stay separate from the storage POJO.
3. Configure `PojoCodecProvider` and `CodecRegistry`; read the same document using `MongoCollection<OrderDoc>`.
4. Create three documents: missing `promotion`, explicit `promotion: null`, and empty object; compare `containsKey` behavior against POJO properties.
5. Explain how a String `_id` differs from an `ObjectId` and what happens when filters use the wrong type.
6. Write an `updateOne` filtering by `_id`, `status=PENDING`, `version=3`, setting `PAID` and incrementing version. What happens if two writers both submit version 3?
7. When `OrderDoc` is read with a projection returning only `status` and `version`, explain why you must not call `replaceOne` with it.
8. Propose a migration when v1 `shippingCity` moves to v2 `shippingAddress.city`, including tests for legacy documents.
9. Store monetary amounts with `Decimal128`; explain why `double` is avoided and define scale rules.
10. Design a test matrix covering codec errors, invalid schemas, duplicate keys, timeouts, stale secondary reads, and projections to Redis/Cassandra/Neo4j.

### Reference Solutions

- `Document` directly reveals BSON fields, though Java must validate types; `get("version")` may return `Integer` or `Long` depending on what was written.
- POJO codecs help when structures are stable, yet no-arg constructors/getters/setters represent just **one** convention; verify nested types and annotations via round-trip tests.
- `@BsonId` maps `id` ↔ `_id`; query filters still use **names stored in MongoDB**, including names overridden by `@BsonProperty`.
- Reading missing `promotion` vs. explicit null via a POJO yields `null` in both cases; if the business needs the distinction, preserve presence in the adapter/schema.
- CAS filters `{_id: id, status: "PENDING", version: 3}` and updates `{$set: {status: "PAID"}, $inc: {version: 1}}`; the losing writer observes `matchedCount=0`.
- Update only the changed fields instead of replacing partial POJOs; standardize `schemaVersion`, migrations, and indexes on real stored field names.
- Redis, Cassandra, and Neo4j use different representations; do not assume those stores share MongoDB's `PojoCodecProvider` or reflect MongoDB commits instantaneously.

## 19. Pre-Production Mapping Checklist

1. **Boundaries:** Are `Document` and POJOs confined to adapters, or leaking into domains and controllers?
2. **Codec registry:** Are codecs registered for all nested/custom types while preserving default codecs?
3. **IDs:** Is `_id` a String, ObjectId, or UUID? Are conversion and versioning policies consistent?
4. **Field names:** Do annotations, query strings, indexes, and schema migrations agree on exact BSON names?
5. **Numeric/date types:** Are Int32/Int64, Decimal128, DateTime, and UUID representations explicitly defined?
6. **Null/missing:** Does the domain distinguish them, and do POJO reads/writes preserve what is needed?
7. **Nested/lists:** Are nesting depth, element count limits, invalid element types, and max document size checked?
8. **Immutable domain:** Does the mapper validate inputs and defensively copy lists/byte arrays where needed?
9. **Schema evolution:** Are legacy-compatible readers, backfills, versioning, index updates, and monitoring ready?
10. **Write correctness:** Are atomic updates/versions/CAS and transactions applied within appropriate scopes?
11. **Projections:** Are partially projected POJOs prevented from replacing full documents?
12. **Error handling:** Are `NOT_FOUND`, `CODEC_ERROR`, `DUPLICATE_KEY`, `CONDITION_NOT_MET`, and `UNKNOWN_OUTCOME` separated?
13. **Security:** Are arbitrary sensitive fields blocked, tenant filters enforced, inputs validated, and logs redacted?
14. **Testing:** Do real-MongoDB tests verify round-trips for Document/POJO, legacy/corrupt records, and concurrency?
15. **Operations:** Are latency, pool usage, codec failures, schema violations, query plans, and load shifts monitored?

## 20. Takeaways

`org.bson.Document` provides **flexible** BSON manipulation, placing responsibility on Java code to validate field names, types, and missing/null states. **POJO codecs** let `MongoCollection<T>` read and write typed objects, but only work reliably when the **`CodecRegistry`, POJO conventions, annotations, and stored schema** agree.

For Java systems using MongoDB within a NoSQL architecture, choose `Document`, POJO codecs, or storage DTOs + manual mappers based on **schema stability and business invariants**. Test **round-trips, BSON types, schema migrations, concurrency, projections, and decode failures** before deployment. Good mapping does more than reduce boilerplate: it keeps the data access path **type-safe, testable, decoupled, and safely evolvable**.
