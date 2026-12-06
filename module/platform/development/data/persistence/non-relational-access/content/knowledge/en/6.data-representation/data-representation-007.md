# Collections, Nested Objects, and Binary Data

## 1. Why Does Data Representation Directly Impact NoSQL Access?

A Java application may need to store an order containing multiple line items, a shipping address with nested fields, classification tags, and an attachment. As soon as you persist that object to a database, three questions arise:

1. Should **collections** be kept as ordered lists, unique sets, key–value maps, or separate records?
2. Should **nested objects** be embedded directly, split into referenced entities, or modeled as relationships?
3. Should **binary data** live inside the record, in a dedicated file/chunk store, or in object storage referenced by key?

There is no single representation suited to every NoSQL engine. **MongoDB** supports BSON documents containing arrays and nested documents; **Redis** offers keyed data structures and byte values; **Cassandra** provides CQL collections and `blob`; **Neo4j** has properties, property value lists, and relationships between nodes. Query capabilities, update limits, storage size, and transaction guarantees differ for each approach.

This lesson belongs to the **Data Representation** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module. Its goal is to help Java developers select data mappings across document, key–value, wide-column, and graph models, understanding effects on drivers, indexing, consistency, scaling, and error handling. This foundation prepares you for MongoDB querying, Redis usage, Cassandra partition design, and Neo4j graph traversal.

After this lesson, you should be able to:

- Distinguish `List`, `Set`, `Map`, embedded objects, references, and binary payloads by **business semantics**.
- Decide when to embed data and when to split it into separate records or entities.
- Know how Java drivers map data types and recognize common type/schema pitfalls.
- Identify each store's limits on size, ordering, atomicity, and update costs.
- Propose a complete storage and retrieval design with error paths and tests.

## 2. Start with a Concrete Business Model

Suppose an e-commerce system models an order:

~~~json
{
  "orderId": "O-1024",
  "customerId": "C-71",
  "tags": ["gift", "priority"],
  "shippingAddress": {
    "recipient": "Lan",
    "city": "Đà Nẵng",
    "postalCode": "550000"
  },
  "items": [
    {"lineId": "L-1", "sku": "BOOK-01", "quantity": 2},
    {"lineId": "L-2", "sku": "PEN-07", "quantity": 1}
  ],
  "attachment": {
    "fileName": "invoice.pdf",
    "contentType": "application/pdf",
    "sizeBytes": 182400,
    "sha256": "example-digest-placeholder",
    "storageKey": "invoices/O-1024/invoice.pdf"
  }
}
~~~

This JSON is an **illustrative representation**, not a default database schema. The `attachment` field holds **metadata and a reference key**, not file bytes. Another design might inline bytes if files are small and access patterns justify it.

Business rules matter more than technical types:

| Data | Question to Answer | Representation Consequence |
|---|---|---|
| `items` | Does line order matter? Can the same SKU appear on two lines? | A list with distinct `lineId` values models this better than a Set of SKUs |
| `tags` | Are duplicate tags allowed? Is ordering required? | Use a Set if semantics are unique values; if stored as a JSON array, enforce uniqueness explicitly |
| `shippingAddress` | Is this a point-in-time snapshot at purchase? | Embedding inside the order preserves transaction history |
| `attachment` | Do order readers always need to download file bytes? | If downloads are rare, metadata + reference avoids transferring unnecessary bytes |
| `customerId` | Is this a reference key to the customer or a full copy of customer data? | Choose key/relationship per query patterns and data ownership |

**Good data design starts with invariants and access patterns**, then selects collections, documents, blobs, or graphs.

## 3. Collections: `List`, `Set`, `Map`, and Semantic Differences

### 3.1. Three Familiar Forms in Java

| Form | Properties to Preserve | Use Cases | Mapping Risks |
|---|---|---|---|
| `List<T>` | Positional ordering; duplicates allowed | Order lines, workflow steps | Database may not guarantee order across separate rows without an explicit sort field |
| `Set<T>` | Unique by equality; ordering is not core | Tags, permission groups, unique code lists | Persisting as an array without uniqueness enforcement introduces duplicates |
| `Map<K,V>` | Lookup value by key; each key maps to one value | Config options, dynamic attributes with controlled keys | Key-type limits, restricted field names, map size, and inner queries |

Java example:

~~~java
import java.util.List;
import java.util.Map;
import java.util.Set;

List<String> steps = List.of("created", "paid", "shipped");
Set<String> labels = Set.of("gift", "priority");
Map<String, String> preferences = Map.of(
    "language", "vi",
    "theme", "dark"
);
~~~

`List.of`, `Set.of`, and `Map.of` produce unmodifiable collections that also reject `null`. When reading from a database, drivers often return implementations with different mutability characteristics. **Do not rely on driver-returned mutability/immutability** unless the adapter contract guarantees it.

### 3.2. Null, Absent, and Empty Collections

Three commonly confused cases:

~~~json
{ "tags": [] }
{ "tags": null }
{ }
~~~

- An empty array may mean "the user is known to have no tags."
- `null` may mean "unspecified" if the domain permits it.
- An omitted field may result from legacy records, unwritten fields, or a different schema version.

They **do not always carry identical meaning**. MongoDB distinguishes missing fields, `null`, and empty arrays in queries; Redis returns `nil`/null to clients when a key does not exist, unlike a stored value; Cassandra has distinct semantics for `null`, `UNSET`, and deletions; Neo4j does not store a property with a `null` value as an existing property.

When designing a Java adapter, choose and document one policy:

1. Normalize absent values to an empty collection **only when** the business treats them as equivalent.
2. Preserve the "unknown" state with a dedicated wrapper or status flag.
3. Reject schema-violating data with a read error rather than silently discarding information.

### 3.3. Ordering, Duplicates, and Partial Updates

Java `List` order does not automatically survive when each element becomes an independent row or node. Include a position or timestamp field plus a tie-breaker to establish deterministic ordering. A `Set` generally has no guaranteed order; when an API requires sorted output, sort explicitly.

For large collections, ask: "Can we add or modify one element without loading the entire collection?" Each database has distinct limits and operations:

- MongoDB offers array update operators and supports embedded arrays inside documents.
- Redis supports direct commands on lists, sets, sorted sets, and hashes.
- Cassandra offers CQL collection operations, though it is unsuited for unbounded sets or arbitrary ad-hoc reads.
- Neo4j excels at **relationship** collections modeled as nodes and edges, especially for multi-hop traversals and filtering.

## 4. Nested Objects: Embed or Reference?

In Java, an order can hold `ShippingAddress` as a value:

~~~java
import java.util.List;

record ShippingAddress(
    String recipient,
    String city,
    String postalCode
) {}

record OrderLine(
    String lineId,
    String sku,
    int quantity
) {}

record Order(
    String orderId,
    String customerId,
    ShippingAddress shippingAddress,
    List<OrderLine> items
) {}
~~~

This **does not force** the database to store addresses and line items in the same record. Two common strategies exist:

**Embed:** child fields live inside the parent document or value. Convenient when child lifecycles are tied to the parent and both are read together.

**Reference:** the parent record holds a key; child data lives in another record, collection, or node. Useful when data is shared widely, updated independently, or too large to embed efficiently.

| Criterion | Embed | Reference / Separate |
|---|---|---|
| Reading an aggregate | Fewer round-trips when in one document/value | May require extra queries or joins/graph traversals |
| Updates | Simple when data changes with parent | Flexible when entities change independently |
| Reuse | Tends to create copies needing synchronization | One entity can be referenced from many places |
| Size | Risks oversized documents/values with many elements | Supports pagination and independent storage of large parts |
| Semantics | Suits value objects and point-in-time snapshots | Suits independent identity and lifecycle |
| Consistency | Single-document updates can be atomic within that document | Transactions or sync depend on store technology and store count |

**Example:** the shipping address at checkout should usually be embedded as a snapshot in the order so history does not mutate if the customer later updates their account address. Conversely, the customer profile can be referenced by `customerId` because it is managed by a separate bounded context.

Do not split every child object merely out of relational normalization habit; equally, never embed an unboundedly growing event list inside a single document.

## 5. Binary Data: Raw Bytes, Base64, and Metadata

An image, PDF, protobuf payload, or compressed archive is a **sequence of bytes**. Distinguish these options:

| Representation | Meaning | Notes |
|---|---|---|
| Java `byte[]` | Bytes in JVM memory | Mutable; avoid sharing references directly to protect contents |
| BSON Binary | Binary type inside a MongoDB document | Has subtypes; read/write through appropriate codecs |
| Redis String as bytes | Binary value stored at a key | Keys/values are binary-safe, though RAM cost, TTL, and size limits apply |
| Cassandra `blob` | Byte sequence; driver maps to `ByteBuffer` | Watch buffer `position`/`limit` and cell sizes |
| Binary in JSON via Base64 | Character string encoding bytes | Convenient for JSON transport, yet expands size by roughly 33% before other overhead |
| Object storage + reference | File bytes live in dedicated store; DB holds key/metadata | Adds a read hop and requires managing access control, deletion, and sync |

**Never treat Base64 as security encryption.** Anyone with the Base64 string can decode the original bytes. TLS protects transport; encryption at rest and authorization are separate concerns.

### 5.1. When Should Bytes Live Inside the Database?

You can store **small, size-bounded binary payloads typically fetched alongside the record** if the engine supports it cleanly. For instance, small device configuration bytes can live in MongoDB BSON Binary or Cassandra `blob`.

For large files, videos, high-resolution images, or independently downloaded files:

- Store file contents in **object storage** or a specialized mechanism like **MongoDB GridFS** when appropriate.
- Keep `storageKey`, `contentType`, `sizeBytes`, checksum, status, and authorization metadata in the database.
- Stream file transfers with bounded buffers; avoid loading hundreds of MBs into a `byte[]`.
- Implement orphan-file cleanup, reference reconciliation, and recovery for interrupted uploads.

**A MongoDB document has a BSON size limit of roughly 16 MiB.** GridFS splits files into chunks with metadata for retrieval, avoiding oversized single documents. Simply switching from Base64 to BSON Binary does not overcome this limit if the payload still exceeds the threshold.

### 5.2. Hashes, Checksums, and Byte Order

When storing binary data, define:

- **Format and version:** `application/pdf`, `image/png`, protobuf schema version, etc.
- **Byte size:** used to enforce upload limits and budget memory.
- **Checksum/hash:** e.g., SHA-256 to verify integrity during storage and synchronization; does not replace source authentication or digital signatures.
- **Compression and encryption:** each has its own ordering, metadata, and decoding steps; randomized encryption causes identical payloads to yield different ciphertexts.
- **Endianness and numeric encoding:** when serializing numbers manually into bytes, specify conventions explicitly rather than relying on `ByteBuffer` defaults.

Avoid constructing storage paths directly from client-supplied filenames; generate safe storage keys and verify authorization on every download request.

## 6. MongoDB: Nested Documents, Arrays, and BSON Binary

MongoDB excels when aggregate components are typically read together. Order example:

~~~javascript
{
  _id: "O-1024",
  customerId: "C-71",
  tags: ["gift", "priority"],
  shippingAddress: {
    recipient: "Lan",
    city: "Đà Nẵng",
    postalCode: "550000"
  },
  items: [
    {lineId: "L-1", sku: "BOOK-01", quantity: 2},
    {lineId: "L-2", sku: "PEN-07", quantity: 1}
  ],
  schemaVersion: 1
}
~~~

The Java Sync Driver constructs BSON documents with `Document` and lists of sub-documents:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoDatabase;
import java.util.List;
import org.bson.Document;

MongoCollection<Document> orders = database.getCollection("orders");

Document address = new Document("recipient", "Lan")
    .append("city", "Đà Nẵng")
    .append("postalCode", "550000");

List<Document> items = List.of(
    new Document("lineId", "L-1")
        .append("sku", "BOOK-01")
        .append("quantity", 2),
    new Document("lineId", "L-2")
        .append("sku", "PEN-07")
        .append("quantity", 1)
);

Document order = new Document("_id", "O-1024")
    .append("customerId", "C-71")
    .append("tags", List.of("gift", "priority"))
    .append("shippingAddress", address)
    .append("items", items)
    .append("schemaVersion", 1);

orders.insertOne(order);
~~~

This snippet assumes `database` is a configured, authenticated `MongoDatabase` passed into the adapter. Code samples in this lesson show usage at the call site; place them inside appropriate methods/classes with dependencies and error handling in production.

### 6.1. Querying Nested Fields and Indexes

MongoDB supports dot-notation queries such as `shippingAddress.city` or `items.sku`. For common predicates, evaluate suitable indexes:

~~~javascript
db.orders.createIndex({customerId: 1, "items.sku": 1});
db.orders.find({
  customerId: "C-71",
  "items.sku": "BOOK-01"
});
~~~

Indexes on array fields become **multikey indexes**. Queries requiring multiple conditions to match **the same array element** may require `$elemMatch`; filtering separate dot paths independently can match across different elements. Always inspect `explain`, documents/keys examined, and actual results.

### 6.2. Partial Updates and Document-Level Atomicity

~~~javascript
db.orders.updateOne(
  {_id: "O-1024", "items.lineId": "L-1"},
  {$set: {"items.$.quantity": 3}}
);
~~~

Updating a single document in MongoDB is atomic **within that document's scope**. Updating two documents or synchronizing to Redis requires transactions or synchronization mechanisms as needed. Replacing an entire document just to update one `quantity` risks overwriting concurrent changes; use version fields or conditional updates under write contention.

If `items` can grow unboundedly, appending indefinitely can bloat the document. Bound line counts, store events separately, paginate in read models, or split into a separate collection when lifecycles diverge.

### 6.3. Storing a Small Binary Payload

~~~java
import org.bson.Document;
import org.bson.types.Binary;

byte[] signatureBytes = new byte[] {0x01, 0x02, 0x03}; // Sample bytes for illustration.
Document signedOrder = new Document("_id", "O-1024")
    .append("signature", new Binary(signatureBytes));
~~~

This illustrates syntax; replace `signatureBytes` with real data. Do not embed large files in documents merely because BSON supports bytes. For large payloads or independently downloaded files, use GridFS or object storage with metadata references.

## 7. Redis: Keyed Data Structures and Byte Values

Redis is a key-value data structure store offering multiple structures:

| Structure | Key Example | Command Pattern | Typical Semantics |
|---|---|---|---|
| **String** | `order:O-1024:json` | `SET`, `GET`, `SETEX` | Serialized string or byte value |
| **Hash** | `order:O-1024:summary` | `HSET`, `HGET`, `HGETALL` | Flat fields of a small object |
| **List** | `order:O-1024:steps` | `LPUSH`, `RPUSH`, `LRANGE` | Sequence ordered by push direction |
| **Set** | `order:O-1024:tags` | `SADD`, `SMEMBERS` | Unique elements; order not guaranteed |
| **Sorted set** | `customer:C-71:recent` | `ZADD`, `ZRANGE` | Elements ordered by score |
| **Stream** | `orders:events` | `XADD`, `XREADGROUP` | ID-ordered event records with consumer groups |

Core Redis **does not understand nested JSON** stored in a String. Without modules like RedisJSON (which has its own API and deployment requirements), inspecting or updating inside JSON values requires reading and writing the whole value. A Redis Hash is a flat field map, not an automatically nested object tree.

Example storing an order summary using core Redis:

~~~text
HSET order:O-1024:summary status PAID itemCount 2 customerId C-71
EXPIRE order:O-1024:summary 3600
SADD order:O-1024:tags gift priority
RPUSH order:O-1024:steps CREATED PAID
~~~

These commands **do not form a single cross-key transaction**. When atomic updates across keys are needed, use appropriate mechanisms (transactions/scripts or key redesign), and still handle synchronization with the authoritative database.

### 7.1. Redis Can Also Store Raw Bytes

The Redis protocol is binary-safe for both keys and values. With Lettuce, use a byte codec:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;
import io.lettuce.core.codec.ByteArrayCodec;
import java.nio.charset.StandardCharsets;

// redisClient is initialized, authenticated, and lifecycle-managed externally.
byte[] key = "thumbnail:product-7"
    .getBytes(StandardCharsets.UTF_8);
byte[] imageBytes = new byte[] {0x01, 0x02, 0x03}; // Sample bytes, not a real image.

try (StatefulRedisConnection<byte[], byte[]> connection =
         redisClient.connect(new ByteArrayCodec())) {
    RedisCommands<byte[], byte[]> commands = connection.sync();
    commands.setex(key, 300, imageBytes);
}
~~~

Place this inside a real adapter method and supply valid `imageBytes`. `300` sets a 300-second TTL. `RedisClient` should be reused and shut down on application exit—never created per request. Using a byte codec avoids unnecessary String conversions for binary data.

Redis incurs RAM cost and eviction policies. **Caching size-bounded thumbnails** can make sense, whereas durable large-file storage belongs in object storage. When Redis acts solely as a cache, missing keys and expired TTLs must be handled on the read path.

## 8. Cassandra: CQL Collections, UDTs, and `blob`

Cassandra supports `list`, `set`, `map`, and `blob`, plus **user-defined types (UDTs)** for multi-field structures. However, type choices must derive from **partition keys and queries**, not merely because Java uses `List` or `Map`.

Table example:

~~~sql
CREATE TABLE user_profiles (
    user_id uuid PRIMARY KEY,
    labels set<text>,
    preferences map<text, text>,
    recent_actions list<text>,
    thumbnail blob
);
~~~

If an application stores a small number of labels and preferences per user, CQL collections are convenient. For **unboundedly growing events**, packing everything into `recent_actions` is poor design: rows/partitions grow large, update/delete overhead rises, and time-based pagination suffers. Model individual events as rows partitioned and clustered for actual queries instead.

### 8.1. Java Driver 4.x Example

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import java.nio.ByteBuffer;
import java.util.Map;
import java.util.Set;
import java.util.UUID;

PreparedStatement insert = session.prepare(
    "INSERT INTO user_profiles " +
    "(user_id, labels, preferences, thumbnail) VALUES (?, ?, ?, ?)"
);

UUID userId = UUID.randomUUID(); // In practice, use the business identifier.
byte[] thumbnail = new byte[] {0x01, 0x02, 0x03}; // Sample bytes for illustration.

session.execute(insert.bind(
    userId,
    Set.of("vip", "newsletter"),
    Map.of("language", "vi", "theme", "dark"),
    ByteBuffer.wrap(thumbnail)
));
~~~

This snippet assumes `session` is a `CqlSession` configured with keyspace, connectivity, authentication, consistency, and existing table. `ByteBuffer` tracks `position`/`limit`; when extracting `byte[]`, never assume every buffer has a backing array or that `array()` holds only the intended slice. Use `duplicate()` or `asReadOnlyBuffer()` and read `remaining()` bytes to copy safely.

~~~java
import java.nio.ByteBuffer;

static byte[] copyRemainingBytes(ByteBuffer source) {
    ByteBuffer copy = source.asReadOnlyBuffer();
    byte[] result = new byte[copy.remaining()];
    copy.get(result);
    return result;
}
~~~

### 8.2. Never Turn a CQL Collection into a Giant Sub-Table

Limits and trade-offs to remember:

- Collections suit **small or size-bounded sets**; oversized collections inflate read/write costs, compaction, and tombstones.
- Element add/remove behavior depends on `list`, `set`, `map`, and whether the column is declared `frozen`.
- `frozen` treats the value as **a single unit** in many contexts, meaning updating one element can require rewriting the entire value.
- UDTs group structured fields, but they do not turn Cassandra into a document database supporting ad-hoc queries on arbitrary nested fields.
- Collection behavior under concurrent writers and varying consistency levels must be tested against real data.
- Table design, partition keys, clustering keys, and TTL determine scalability far more than choosing Java `Set` vs. `List`.

Representing an address as a UDT can fit when it is always read with the row:

~~~sql
CREATE TYPE shipping_address (
    recipient text,
    city text,
    postal_code text
);

CREATE TABLE orders (
    order_id uuid PRIMARY KEY,
    shipping frozen<shipping_address>
);
~~~

This is a standalone schema example; in production, create UDTs in the target keyspace and manage schema migrations. `shipping` is stored as a single `frozen` UDT value in the row, with `frozen` update constraints. If an order can contain thousands of lines, use a dedicated order-lines table rather than a massive collection inside the order row.

## 9. Neo4j: Property Lists vs. Graph Relationships

A graph database models data using **nodes, relationships, and properties**. Neo4j supports basic property types and **lists/arrays of supported property values**, but it cannot store an **arbitrary nested map** directly as a property the way BSON stores nested documents. Maps can serve as **query parameters**, while structured graph data is normally modeled with nodes and edges.

Example product with simple tags:

~~~cypher
CREATE (p:Product {
    id: "P-7",
    name: "Notebook",
    tags: ["stationery", "gift"]
});
~~~

For order lines that have identities and need relational queries, model them as nodes:

~~~cypher
MERGE (o:Order {id: $orderId})
WITH o
UNWIND $items AS item
MERGE (line:OrderLine {id: item.lineId})
SET line.sku = item.sku,
    line.quantity = item.quantity
MERGE (o)-[:HAS_LINE]->(line);
~~~

`$items` can be a **list of maps passed from Java into Cypher**; those maps drive node creation, **not** an `items` property holding a list of maps. This example assumes `lineId` is globally unique, or else a composite key scoped to the order must be used; create corresponding uniqueness constraints/indexes to prevent duplicate nodes under concurrency.

### 9.1. When to Use Property Lists vs. Nodes?

**Property lists** fit simple, small, rarely changing values tied solely to one node. **Nodes + relationships** are better when child elements:

- Have their own attributes and independent lifecycles.
- Need multi-directional queries or graph traversals.
- Are shared across entities, such as a product appearing in many orders.
- Need dedicated indexes/constraints or complex relationship tracking.

Do not use a graph database merely to mimic nested JSON objects if there are no relationship traversal queries. Every node and edge adds storage, index, and traversal overhead.

### 9.2. Bytes and Files in a Graph

Neo4j can store byte-array property values supported by the driver and database, yet a graph is **not a dedicated file store**. For PDF invoices, large images, or streamed documents, store **metadata + storage key** on the node and place file contents in object storage. Download endpoints must enforce per-user/per-order authorization rather than exposing storage keys or URLs to unauthorized callers.

## 10. Mapping in Java: Keep the Boundary Between Domain and Storage

In a ports-and-adapters architecture, the domain expresses business semantics while adapters translate to store-specific types:

~~~mermaid
flowchart LR
    API["HTTP / message"] --> APP["Application use case"]
    APP --> PORT["OrderStore port"]
    PORT --> AD["NoSQL adapter + mapper"]
    AD --> DR["Java driver"]
    DR --> DB[("Database")]
    AD <--> STORAGE["BSON / Redis bytes / CQL UDT / Graph"]
    APP --> DOMAIN["Order + Address + OrderLine"]
~~~

An adapter should define clearly:

1. **Storage schema:** field names, types, versions, and presence/absence rules.
2. **Mapping:** how `String`, `UUID`, `Instant`, `BigDecimal`, `byte[]`/`ByteBuffer`, collections, and nested objects convert.
3. **Validation:** what errors are raised for missing/wrong-type fields or exceeded bounds.
4. **Ownership:** across JSON copies, Redis caches, and Cassandra read models, which store is authoritative.
5. **Versioning:** when fields are added, removed, or change meaning, how the adapter reads legacy versions.

### 10.1. Recommended Java Model with Clear Invariants

~~~java
import java.util.List;
import java.util.Objects;
import java.util.Set;

record OrderSnapshot(
    String id,
    ShippingAddress shipping,
    List<OrderLine> lines,
    Set<String> tags
) {
    OrderSnapshot {
        Objects.requireNonNull(id);
        Objects.requireNonNull(shipping);
        lines = List.copyOf(lines);
        tags = Set.copyOf(tags);
        if (lines.stream().anyMatch(line -> line.quantity() <= 0)) {
            throw new IllegalArgumentException("quantity must be positive");
        }
    }
}
~~~

`List.copyOf` and `Set.copyOf` create unmodifiable collection snapshots, though **they do not deep-copy mutable elements inside**; for `OrderLine` records containing only immutable values as shown, they are safe. If child objects or `byte[]` are mutable, perform defensive copies.

Simple example for bytes:

~~~java
import java.util.Objects;

final class StoredBinary {
    private final byte[] bytes;

    StoredBinary(byte[] source) {
        this.bytes = Objects.requireNonNull(source).clone();
    }

    byte[] copyBytes() {
        return bytes.clone();
    }
}
~~~

Never expose an internal byte array directly to callers, because a plain `record(byte[] bytes)` still lets callers mutate array contents through the generated accessor.

### 10.2. Watch Special Types

| Business Type | Conversion Risk | How to Define the Contract |
|---|---|---|
| `Instant`, `LocalDate` | Time zones, precision, string/epoch format | Specify UTC/epoch or native DB temporal type and precision |
| `BigDecimal` | Precision loss when cast to `double` | Use supported decimal type/codec; define scale and rounding |
| `UUID` | Differing binary representations/subtypes across codecs/versions | Fix codec/UUID representation on both writes and reads |
| `Map<String, ?>` | Arbitrary keys, unchecked dynamic data | Restrict key names, size, schema, and update rules |
| `byte[]` | Cloning/ownership, size, and encoding | Store typed bytes, version/checksum metadata, and enforce size limits |
| `List<T>` | Ordering, bounds, null elements, and mutation | Define ordering, unique keys, size limits, and immutability |

Never automatically turn every number into `double` or every binary payload into a Base64 string just for serialization convenience; those shortcuts sacrifice precision or inflate payload cost.

## 11. Trade-Offs: Consistency, Querying, and Data Growth

### 11.1. One Large Record or Multiple Small Records?

Embedding multiple components reduces round-trips when reading an aggregate in full. However:

- Every read may transfer unneeded fields, increasing network and memory load.
- Independent updates by multiple actors contend on the same document/value.
- Unbounded arrays can hit size limits or cause hotspots.
- Indexes on many nested fields increase storage footprint and write amplification.

Splitting into separate records enables pagination, independent updates, and query-aligned partitioning. In return, the application must coordinate multiple reads and manage transactions or synchronization when values must stay consistent together.

### 11.2. Defining Atomicity Boundaries

| Data Store | Unit of Update to Reason About | Assumptions to Avoid |
|---|---|---|
| **MongoDB** | Single-document updates are atomic; multi-document transactions have explicit scope and settings | Two sequential document writes automatically form a transaction |
| **Redis** | Individual commands are atomic per Redis semantics; multi-command scripts/transactions have specific limits | Writing multiple Redis keys and MongoDB together is a single transaction |
| **Cassandra** | Write, batch, collection, and LWT semantics depend on operation, partition, and consistency | CQL looking like SQL means general relational transactions exist |
| **Neo4j** | Database-scoped transactions; nodes and relationships can change together within a transaction | A Neo4j transaction automatically guarantees object-storage file writes |

When binary files live in object storage and metadata lives in a database, there is usually no shared ACID transaction. Use a workflow such as **stage upload → verify bytes/checksum → persist metadata → clean up orphaned files**, or an equivalent pattern. Writing metadata before upload completes exposes broken references to readers.

### 11.3. Indexing and Query Considerations

- If querying `items.sku` frequently in MongoDB, check multikey index behavior and array element counts.
- When accessing by ID and TTL, Redis works well for key-based caching; never store JSON strings and expect core Redis to search inside them efficiently.
- In Cassandra, collections do not replace partition key design; if queries need all events over time, build a table tailored for that access path.
- In Neo4j, use indexes/constraints on starting nodes and bound traversal depth and fanout; property lists do not create graph traversals.

**There is no universal rule that "deeper nesting is always better" or "every collection must be normalized."** Base decisions on read/write patterns, size bounds, atomicity boundaries, and query requirements.

## 12. An Applicable Data Design Process

~~~mermaid
flowchart TD
    A["Identify read/write operations and data bounds"] --> B{"Need ordering or element relationships?"}
    B -- "Positional list" --> C["List / array with ordering rules"]
    B -- "Unique set" --> D["Set or uniqueness constraint"]
    B -- "Traversable relationships" --> E["Nodes + relationships"]
    C --> F{"Do children share lifecycle and have bounded size?"}
    D --> F
    E --> H["Design graph queries + indexes"]
    F -- "Yes" --> G["Embed/keep in aggregate where appropriate"]
    F -- "No" --> I["Split records and use reference keys"]
    G --> J{"Large binary payload?"}
    I --> J
    J -- "Yes" --> K["Object storage / GridFS + metadata"]
    J -- "No" --> L["Store small bytes in supported type"]
    H --> M["Verify consistency, query plans, limits"]
    K --> M
    L --> M
~~~

After choosing an initial representation:

1. **Define invariants:** ordering, uniqueness, size caps, null/missing rules, payload types/versions.
2. **Assign ownership:** which store owns authoritative writes; which queries each cache or read model serves.
3. **Design queries:** keys, indexes, partitions, traversals, and pagination.
4. **Specify updates:** atomicity scope, version checks, retries, and idempotency.
5. **Plan lifecycle:** creation, element addition, schema evolution, expiration, deletion, and recovery.
6. **Measure:** record size, p95/p99 latency, bytes transferred, memory/index overhead, and read/write throughput.

You do not need all four stores—MongoDB, Redis, Cassandra, and Neo4j—in every system. Adding more stores increases synchronization, error-handling, security, and operational costs.

## 13. Cross-Store Example: Orders and Attachments

Suppose `GetOrderDetail(orderId)` returns line items, shipping address, and invoice metadata, while users download the PDF only when clicking "Download invoice."

| Component | Recommended Representation | Access Path |
|---|---|---|
| Order and address snapshot | MongoDB document with nested address and bounded `items` array | Fetch by `_id`, with projection when the API needs fewer fields |
| Frequently viewed order summary | Redis cache keyed by `orderId` with TTL | Read cache; fall back to authoritative store on miss |
| Order event history | Appropriately partitioned/clustered Cassandra rows if scale and access patterns require it | Query by ID + time range, paginated |
| Product / buyer relationships | Nodes and relationships in Neo4j if graph queries are needed | Traverse relationships from indexed starting node |
| Invoice PDF | Object storage or GridFS; MongoDB stores metadata/key/checksum | Download separately through authorized, size-bounded endpoint |

The **file download flow** can look like:

~~~mermaid
sequenceDiagram
    participant U as Client
    participant A as Java Application
    participant D as Metadata Database
    participant S as File Storage
    U->>A: GET /orders/O-1024/invoice
    A->>D: Read order and invoice metadata
    D-->>A: Owner, storageKey, size, checksum
    Note over A: Verify user access rights for the order
    A->>S: Read object by storageKey
    S-->>A: Stream PDF bytes
    A-->>U: Stream response with safe MIME headers
~~~

On upload, never trust client-declared MIME types and file sizes alone; validate server-side against policy and resource limits. On download, set response headers (especially `Content-Type` and `Content-Disposition`) safely to prevent unwanted browser content execution.

**Error handling must distinguish:** order not found, unauthorized user, metadata pointing to a missing object, object storage timeout, checksum mismatch, and truncated download streams. Collapsing all errors into 404 or returning an empty byte array hides failures that need investigation.

## 14. Common Implementation Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using `Set` for ordered or duplicate-allowing lists | Loses positions or valid duplicate items | Choose `List` with `lineId` and explicit sort field |
| Treating `null`, missing fields, and `[]` identically | Alters data meaning or loses information | Define schema contracts and migration rules |
| Embedding unbounded lists inside one document/row | Exceeds size limits, slows updates, creates hotspots | Cap size; split into tables/collections with proper partitions |
| Storing binary in an encoding-less String | Corrupts bytes during transcoding | Use BSON Binary, Redis byte codecs, CQL `blob`, or dedicated storage |
| Using Base64 and assuming it provides security | Bytes remain trivially decodable; inflates size | Use TLS, authorization, and real encryption as required |
| Returning mutable `byte[]` directly from domain types | Callers can mutate internal state unexpectedly | Defensive copy in constructors and accessors |
| Building file paths from client filenames | Risk of unauthorized access or path traversal | Generate safe storage keys, enforce auth, never trust client filenames |
| Passing `ByteBuffer.array()` directly as file bytes | Missing/extra padding bytes or unsupported backing array | Copy `remaining()` properly respecting `position`/`limit` |
| Treating Cypher map-list parameters as graph properties | Storage type error | Model as nodes/edges or serialize intentionally |
| Ignoring orphan documents/files on failed uploads | Storage leaks or dangling metadata | Implement upload states, cleanup, and reconciliation |

## 15. Practice Exercise

**Context:** A Java application manages products and orders. Each product has classification tags, dynamic technical specifications, and up to 8 images; each order has up to 100 line items and a shipping address captured at checkout. Customer activity history grows continuously, and the system needs recommendations based on the customer–product relationship network.

Complete these tasks:

1. Choose `List`, `Set`, or `Map` for tags, images, line items, and technical specifications. Specify ordering and uniqueness rules.
2. Decide which fields to **embed** versus **reference**; state size bounds.
3. Propose image storage: in-document binary, GridFS, or object storage. Explain when each makes sense.
4. Sketch a MongoDB document containing the nested address and order items; identify at least one index for a business query.
5. Design a Redis cache for product summaries with TTL and cache-miss handling.
6. Propose a Cassandra partition key and clustering key for customer activity history over time; explain why all events must not go into a single list.
7. Explain how to model customer–product relationships in Neo4j and why nodes/relationships are chosen over a deep JSON object.
8. Outline a recovery/cleanup plan when file metadata was saved but object storage upload failed.

**Conditional solution hints:**

- Tags are typically a **Set**; images are typically a **List** when display order matters; attribute-keyed specs are a **Map** with an allowlist/schema; order lines are a **List** with `lineId`, `quantity`, and ordering if needed.
- Shipping address should be an embedded snapshot in the order; customer details can be referenced by ID. Order lines can be embedded given the 100-item cap, while still verifying document size and update patterns.
- Large or independently loaded images belong in object storage/GridFS with metadata; small thumbnails can be cached as bytes in Redis when RAM cost is acceptable.
- Continuously growing activity history should use separate rows keyed by `customerId` and time bucket, clustered by time/ID in Cassandra where appropriate—never an unbounded list.
- Relationships like `(:Customer)-[:VIEWED]->(:Product)` or `[:BOUGHT]` support graph queries. Domain ownership and relationship update pipelines must be defined.
- Across multiple stores, designate the **authoritative source**, synchronization policy, idempotency, and drift repair; never assume two writes to two databases are automatically atomic.

## 16. Key Takeaways

**Collections** express ordering, uniqueness, and lookup semantics; **nested objects** define lifecycle boundaries and embed-vs-reference trade-offs; **binary data** demands attention to raw bytes, size limits, encoding, and storage lifecycle. Poor representation choices lead to lost semantics, expensive queries, inconsistent data, or unrecoverable failures.

When writing Java applications across MongoDB, Redis, Cassandra, and Neo4j, design from **access patterns, invariants, and authoritative sources**. Pick fitting storage structures, enforce size caps, map types inside adapters, respect atomicity boundaries, and plan error handling. That keeps your data model resilient even as traffic, schemas, and query requirements evolve.
