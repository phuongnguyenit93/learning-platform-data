# Document or Record Identifiers and Key Format Conversions

In a Java application accessing NoSQL stores, a business entity may have the identifier **customerId = 6f9f2d4e-94d3-47bd-94a4-55853e534d35**, yet across data stores that identifier appears in different forms: MongoDB's **_id** field, part of a Redis key name, a Cassandra **uuid** column, or a **customerId** property on a Neo4j node. Without explicit encoding and decoding rules, the application may write records it cannot read back, create duplicates, or link the wrong entities.

This lesson belongs to the **Data Representation** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module. It focuses on how Java identifies documents/records and converts keys between application memory and document, key-value, wide-column, and graph stores—while accounting for indexing, uniqueness, consistency, transactions, scaling, and error handling across MongoDB, Redis, Cassandra, and Neo4j.

After this lesson, you will be able to:

- Distinguish **business identifiers**, **technical identifiers**, **storage/lookup keys**, and **partition/query keys**.
- Choose Java identifier types and stable representations at API, message, and database boundaries.
- Convert key types cleanly across **String**, **UUID**, MongoDB **ObjectId**, Redis keys, Cassandra **uuid**, and Neo4j properties.
- Spot bugs caused by mismatched BSON types, dropped leading zeros, missing namespaces, colliding keys, inconsistent normalization, or leaking internal IDs as durable IDs.
- Design identifier migrations, reconciliation, and round-trip tests.

## 1. First: One "ID" Can Serve Multiple Roles

| Concept | Purpose | Examples | Required Stability |
| --- | --- | --- | --- |
| **Business / domain ID** | Identifies an entity the business cares about | Customer code, `orderId`, `accountId` | Stable across the entity's lifecycle and business rules |
| **Technical identifier** | References a specific stored record/document inside a system | MongoDB ObjectId, application-generated ID | Depends on design; may match the domain ID or stay separate |
| **Storage / lookup key** | Enables the engine to locate data for reads/writes | MongoDB `_id`, Redis key, Cassandra primary key, indexed Neo4j property | Must match the engine's exact type, uniqueness scope, and lookup rules |
| **Partition key** | Determines data grouping and distribution in partitioned stores | Cassandra `tenant_id`, MongoDB shard key if sharded | Aligned with queries and load distribution; not necessarily a record ID |
| **Link / reference key** | Connects entities across records or stores | `order.customerId`, relationship to `Account` | Requires consistent namespace, entity type, tenant scope, and semantics |
| **Idempotency key** | Detects duplicate delivery of an operation | `requestId`, `paymentOperationId` | Stable per *operation*; does not replace the entity's ID |

For example, an order has its own **orderId**, holds **customerId** to point to the customer, and an order-creation request carries **requestId** to prevent duplicate creation. These three identifiers solve three separate problems. Never conflate them simply because all three use Java **String**.

**Uniqueness scope** also matters: a code like **C-001** might be globally unique or unique **only within a tenant**. If scoped to a tenant, the true logical key is the pair **(tenantId, customerId)**; omitting the tenant when constructing a Redis key or querying Neo4j can mix data across customer organizations.

## 2. A General Model for Key Conversion

~~~mermaid
flowchart LR
    A["ID at API / message"] --> B["Validate and normalize per contract"]
    B --> C["Domain ID in Java"]
    C --> D{"Datastore adapter"}
    D --> E["MongoDB: _id / BSON"]
    D --> F["Redis: namespace + encoded key"]
    D --> G["Cassandra: partition + clustering key"]
    D --> H["Neo4j: ID property + constraint"]
    E --> I["Read / decode back"]
    F --> I
    G --> I
    H --> I
    I --> J["Domain ID in Java"]
~~~

A sound conversion contract satisfies:

1. **Injectivity within scope:** two distinct valid identifiers never collapse into the same storage key.
2. **Invertibility or deterministic lookup:** you can convert Java IDs to storage values and back as needed.
3. **Stability:** rules do not depend on locale, time zone, application version, or ad-hoc string concatenation.
4. **Type explicitness:** BSON ObjectId, BSON String, and CQL `uuid` are never conflated just because they look similar when printed.
5. **Explicit uniqueness scope:** entity type, tenant, environment, and encoding version are clearly specified.
6. **Query alignment:** an ID that looks nice in a UI is not necessarily a good partition key for load distribution.

With UUID domain IDs, for example, you can use **UUID** in Java, canonical **8-4-4-4-12** hex strings in JSON APIs, **uuid** in Cassandra, UUID strings in MongoDB **_id**, **customerId** string properties in Neo4j, and encoded Redis key segments. This is **one consistent design choice**, not an automatic default across every NoSQL system.

## 3. Choose the ID Strategy Before Choosing the Storage Format

| ID Type | Advantages | Considerations |
| --- | --- | --- |
| **Sequential integer** | Human-readable, easy to debug, compact | Requires centralized/coordinated allocation; may leak order or volume; JSON/JavaScript transport must protect large integers from precision loss |
| **UUID** | Generated application-side without a central counter; native support in Java/Cassandra | Distinguish UUID variants; do not assume UUID v4 is time-ordered; specify exact storage type per engine |
| **MongoDB ObjectId** | 12-byte BSON type, client-generatable, standard default for MongoDB `_id` | Not a String; 24-char hex is only text display; avoid treating it as a cross-store business ID by default |
| **String business code** | Meaningful to users and aligns with existing workflows | Needs contracts for case sensitivity, Unicode, whitespace, delimiters, length, and mutability |
| **Composite / structured ID** | Expresses tenant scope, data type, or version | Never concatenate arbitrarily; use explicit encoding or length-prefixed framing to avoid collisions |

A maintainable pattern is using an **immutable technical ID** for internal references and storing any mutable **human-facing business code** as a separate attribute. For example, changing a phone number or email should never force every order and cache key to change IDs.

Time-embedded IDs or IDs used for storage locality must be evaluated per engine: Cassandra focuses on partition distribution and clustering; MongoDB is affected by indexes and shard keys; Redis Cluster relies on hash-slot balance; graphs need fast traversal entry points. No single ID generation scheme fits every access pattern.

## 4. UUID Representation Rules in Java

If the team selects UUIDs as domain IDs, document clearly:

- The API accepts **canonical UUID strings**, specifying whether uppercase hex is accepted.
- Java code passes **java.util.UUID** rather than passing unvalidated strings across services.
- When converting to String, use **uuid.toString()** for canonical lowercase formatting; avoid **toUpperCase()** or stripping hyphens arbitrarily.
- On ingest, validate both syntax and semantic bounds rather than relying on permissive parsers.
- Ensure identical ID converters are used consistently across all adapters.

Boundary codec example:

~~~java
import java.util.UUID;

public final class CustomerIds {
    private CustomerIds() {}

    /** Accepts canonical UUID; permits uppercase hex but formats lowercase. */
    public static UUID parse(String input) {
        if (input == null) {
            throw new IllegalArgumentException("Missing customerId");
        }
        UUID parsed;
        try {
            parsed = UUID.fromString(input);
        } catch (IllegalArgumentException ex) {
            throw new IllegalArgumentException("Invalid customerId", ex);
        }
        if (!parsed.toString().equalsIgnoreCase(input)) {
            throw new IllegalArgumentException(
                "customerId must be in canonical UUID form");
        }
        return parsed;
    }

    public static String format(UUID customerId) {
        return java.util.Objects.requireNonNull(customerId).toString();
    }
}
~~~

Given **6F9F2D4E-94D3-47BD-94A4-55853E534D35**, `parse` produces the UUID and `format` outputs lowercase **6f9f2d4e-94d3-47bd-94a4-55853e534d35**. Accepting both cases is safe here only because the contract defines the ID as a UUID; **never apply lowercase normalization blindly to arbitrary String IDs**.

A Java domain record might look like:

~~~java
import java.util.UUID;

public record Customer(UUID id, String displayName) {}
~~~

When crossing into a database, the **adapter** handles store-specific conversion. Never force the domain record to use `ObjectId` just because one adapter writes to MongoDB.

## 5. MongoDB: `_id` Is a Typed BSON Value

Every MongoDB document has an **_id** field backed by a unique index. MongoDB accepts multiple supported types for `_id`—it does not require every document to use `ObjectId`. Many drivers/write paths generate an `ObjectId` by default when `_id` is omitted, yet that does not require forcing every domain ID into `ObjectId`.

### 5.1. Storing a Domain UUID as a BSON String

Suppose the **customers** collection stores canonical UUID **Strings** in **_id**:

~~~java
import com.mongodb.client.MongoCollection;
import org.bson.Document;
import java.util.UUID;
import static com.mongodb.client.model.Filters.eq;

// customers is a shared injected MongoCollection<Document>.
UUID customerId = UUID.randomUUID();
Document doc = new Document("_id", customerId.toString())
    .append("displayName", "An");
customers.insertOne(doc);

Document found =
    customers.find(eq("_id", customerId.toString())).first();
if (found != null) {
    UUID reloaded = CustomerIds.parse(found.getString("_id"));
    System.out.println(reloaded.equals(customerId)); // true
}
~~~

Here **_id is a BSON String**, even though its content looks like a UUID. MongoDB compares by **both BSON type and value**, so querying with a `UUID` object encoded by the driver as BSON Binary will not match documents whose `_id` is a String. Similarly, querying with an `ObjectId` will not match a hex String `_id`. Read and write codecs must align.

Storing UUIDs as BSON Strings works well when debuggability and API symmetry are priorities, at the cost of different storage size and index characteristics compared to BSON Binary subtype 4. If storing UUIDs as binary, specify the **UUID representation**, configure compatible codecs, and migrate intentionally. Never mix both types in one collection and expect a single query predicate to find both.

### 5.2. Using ObjectId: Distinguishing 12 Bytes from 24 Hex Characters

When a system chooses **ObjectId** as a technical `_id`, an API may receive a hex string that the adapter converts to `ObjectId` before querying:

~~~java
import org.bson.types.ObjectId;
import java.util.regex.Pattern;

public final class MongoObjectIds {
    private static final Pattern HEX_24 =
        Pattern.compile("[0-9a-fA-F]{24}");

    private MongoObjectIds() {}

    public static ObjectId parseHex(String value) {
        if (value == null || !HEX_24.matcher(value).matches()) {
            throw new IllegalArgumentException("Invalid ObjectId hex");
        }
        return new ObjectId(value);
    }

    public static String asHex(ObjectId id) {
        return java.util.Objects.requireNonNull(id).toHexString();
    }
}
~~~

~~~java
// Collection storing _id as BSON ObjectId.
String idFromRequest = "673b9f77c4755e63d9b58a31";
ObjectId id = MongoObjectIds.parseHex(idFromRequest);
Document found = customers.find(eq("_id", id)).first();
~~~

**ObjectId("673b...")** and **String "673b..."** do not have the same BSON type, even though they print with identical characters. Therefore, do not automatically convert every 24-character hex string into an `ObjectId` if the collection stores `_id` as a String. Schema and API contracts must fix the type upfront.

MongoDB **_id** is the document's identity; if a business has a mutable **customerCode**, store it in a separate field with its own index/constraint. An update cannot simply mutate a document's `_id`; changing technical IDs typically requires migrating documents and updating all references.

### 5.3. Mapping with Spring Data MongoDB

With Spring Data, annotations and converters affect `_id` storage types. If `_id` must be a **String UUID**, one way to avoid unexpected type conversion is annotating **@MongoId(FieldType.STRING)** (verify against your Spring Data version):

~~~java
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.core.mapping.MongoId;
import org.springframework.data.mongodb.core.mapping.FieldType;

@Document(collection = "customers")
public record CustomerDocument(
    @MongoId(FieldType.STRING) String id,
    String displayName
) {}
~~~

The adapter converts **Customer.id()** to **id.toString()** on write and uses **CustomerIds.parse(...)** on read. Always verify mapping behavior on your exact Spring Data version. Notably, a plain **String `@Id`** in some Spring Data MongoDB configurations can be converted to `ObjectId` if the string is valid 24-char hex—so never assume a Java **String** field automatically guarantees a BSON String `_id`.

## 6. Redis: Keys Are Structured Names, Not Just an ID Field

Redis primarily looks up entries by **key**. Keys are byte/string sequences, and the Java application needs a deterministic encoding rule so the same identifier always produces the same key.

A practical convention:

**<entity-type>:<version>:<tenant>:<encoded-ID>**

For example, a customer profile key might look like **customer:v1:t:...:id:...**. Namespaces prevent collisions with sessions, carts, or counters; versions allow planned format transitions. Enforce encoding rules for both **tenantId** and **customerId**, rather than concatenating unvalidated inputs with delimiter characters.

### 6.1. Encoding Strings into a Key Component

Example using unpadded URL-safe Base64 to encode UTF-8 bytes of an ID component:

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.Objects;

public final class RedisKeyCodec {
    private RedisKeyCodec() {}

    private static String part(String raw) {
        Objects.requireNonNull(raw, "ID must not be null");
        return Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(raw.getBytes(StandardCharsets.UTF_8));
    }

    public static String customerKey(String tenantId, String customerId) {
        return "customer:v1:t:" + part(tenantId)
            + ":id:" + part(customerId);
    }

    public static String decodePart(String encoded) {
        byte[] bytes = Base64.getUrlDecoder().decode(encoded);
        return new String(bytes, StandardCharsets.UTF_8);
    }
}
~~~

For **tenantId = "north:1"** and **customerId = "C:001"**, the internal **:** characters are encoded away, preventing parsers from misreading namespace boundaries. URL-safe Base64 provides a reversible mapping for UTF-8 strings, **not cryptographic security**. Never place secret tokens, passwords, or sensitive PII into Redis keys just because they are Base64-encoded.

Spring Data Redis example:

~~~java
import java.time.Duration;
import org.springframework.data.redis.core.StringRedisTemplate;

// redis is a Spring-managed StringRedisTemplate.
String key = RedisKeyCodec.customerKey(
    "tenant-01", "6f9f2d4e-94d3-47bd-94a4-55853e534d35"
);
redis.opsForValue().set(key, "active", Duration.ofMinutes(30));
String loaded = redis.opsForValue().get(key);
~~~

TTL here is an example caching policy, not part of the identifier. The same key with different TTLs still points to the same entry; changing key encoding requires accounting for existing keys and their remaining lifetimes.

When using Redis Cluster, substrings wrapped in **{...}** act as **hash tags** controlling hash-slot placement. Use hash tags intentionally only when multi-key operations truly require co-location in the same slot; routing too many keys to one slot creates hotspots. Never insert unchecked user input directly into a hash tag expression.

### 6.2. Namespace Rules to Lock Down

| Decision | Example Convention | Rationale |
| --- | --- | --- |
| Entity type | **customer**, **session**, **rate-limit** | Prevents identical IDs from overwriting different entity types |
| Encoding version | **v1**, **v2** | Supports phased key-format migrations |
| Tenant scope | **t:<encodedTenant>** | Prevents identical IDs from colliding across tenants |
| ID format | Canonical UUID or encoded String | Prevents ad-hoc case, delimiter, and Unicode drift |
| Key length | Bounded and input-validated | Overly long keys inflate RAM and network overhead |
| Sensitive data | No raw secrets/PII in keys; use random tokens or keyed hashes if needed | Keys frequently appear in logs, metrics, and diagnostics |

Never apply **trim()** or **toLowerCase()** to arbitrary String IDs without an explicit contract. If **"A 1"** and **"A1"** represent distinct entities, stripping whitespace destroys identity.

## 7. Cassandra: `PRIMARY KEY` Combines Partition Key and Clustering Columns

In Cassandra, referring to a "record ID" without examining the **PRIMARY KEY** is misleading. A CQL primary key consists of a **partition key** and optional **clustering columns**. The partition key determines node/partition placement; clustering columns determine row ordering and uniqueness within that partition.

Example table querying events by tenant and time:

~~~sql
CREATE TABLE activity.events_by_tenant (
    tenant_id uuid,
    occurred_at timestamp,
    event_id uuid,
    payload text,
    PRIMARY KEY ((tenant_id), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
~~~

In this table:

- **tenant_id** is the partition key.
- **occurred_at** and **event_id** are clustering columns.
- A row is uniquely identified by **(tenant_id, occurred_at, event_id)**, not by **event_id** alone.
- Two rows sharing the same `event_id` but differing in timestamp or tenant can coexist.
- Under this example schema, every event for a tenant lands in one partition; if a tenant generates massive event volume, evaluate partition size / hot partitions and add a time bucket to the partition key.

The Java Driver should pass **UUID** values matching the CQL **uuid** type:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import java.time.Instant;
import java.util.UUID;

// session is a shared CqlSession created at bootstrap.
UUID tenantId = CustomerIds.parse(
    "6f9f2d4e-94d3-47bd-94a4-55853e534d35"
);
UUID eventId = UUID.randomUUID();
Instant occurredAt = Instant.now();

PreparedStatement insert = session.prepare(
    "INSERT INTO activity.events_by_tenant "
        + "(tenant_id, occurred_at, event_id, payload) "
        + "VALUES (?, ?, ?, ?)"
);
session.execute(insert.bind(
    tenantId, occurredAt, eventId, "customer.created"
));
~~~

CQL **uuid** and **text** are distinct types: binding a **String** to a `uuid` column through the driver can fail during encoding/binding. Parse API strings into Java `UUID` *before* binding. If the schema uses **timeuuid**, supply values satisfying time-based UUID semantics; **UUID.randomUUID()** generates version 4 UUIDs and must not be treated as a `timeuuid` merely because both use Java's `UUID` class.

### 7.1. Queries Must Start from Access Patterns

To fetch events for a tenant within a time window, the table above supports:

~~~java
PreparedStatement select = session.prepare(
    "SELECT occurred_at, event_id, payload "
        + "FROM activity.events_by_tenant "
        + "WHERE tenant_id = ? "
        + "AND occurred_at >= ? AND occurred_at < ?"
);

var rows = session.execute(select.bind(
    tenantId, fromInclusive, toExclusive
));
~~~

Assume **fromInclusive** and **toExclusive** are valid **Instant** values and the time column is **timestamp**. Fetching a single event solely by **event_id** requires a dedicated lookup table/path; Cassandra does not turn a clustering column into a global index. Changing ID types or partition keys is a **data model and migration change**, not merely a Java converter tweak.

## 8. Neo4j: Use Stable Business Properties Instead of Internal IDs

Neo4j stores nodes and relationships in a property graph. To identify a **Customer** node across requests and environments, use an application-owned **customerId** property backed by a uniqueness constraint:

~~~cypher
CREATE CONSTRAINT customer_id_unique IF NOT EXISTS
FOR (c:Customer)
REQUIRE c.customerId IS UNIQUE;
~~~

The constraint guarantees no two **Customer** nodes hold the same **customerId** within the database per constraint semantics. **Uniqueness** alone does not require every node to carry that property; if the domain requires it to always be present, validate on write and add property-existence constraints supported by your edition/version.

Java operation via the Neo4j Java Driver:

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.Values;
import java.util.UUID;

// driver is a shared Neo4j Driver.
UUID customerId = UUID.randomUUID();
try (Session neo4jSession = driver.session()) {
    neo4jSession.executeWrite(tx -> {
        tx.run(
            "MERGE (c:Customer {customerId: $id}) "
                + "SET c.displayName = $name",
            Values.parameters(
                "id", customerId.toString(),
                "name", "An"
            )
        ).consume();
        return null;
    });
}
~~~

If the system uses canonical UUID strings everywhere, Neo4j's **customerId** property should use that exact string. If IDs are unique only **within a tenant**, design a composite logical key **(tenantId, customerId)** with a corresponding composite uniqueness constraint; never place a standalone uniqueness constraint on `customerId` if different tenants can share the same value.

**Never use `id(n)` or `elementId(n)` as durable domain IDs across exports/imports or node recreation.** Neo4j-managed internal identifiers have engine-specific scopes and lifecycles; after data migration or node delete-and-recreate, they are not valid business reference contracts. Whenever an API returns a long-lived ID to clients, return the application-managed **customerId**.

Relationships connect nodes using patterns such as:

~~~cypher
MATCH (a:Customer {customerId: $fromId})
MATCH (b:Customer {customerId: $toId})
MERGE (a)-[:KNOWS]->(b);
~~~

Starting nodes are located using properties with matching constraints/indexes. Under concurrent relationship creation, verify `MERGE` semantics and transaction boundaries; ID values alone never replace concurrency control.

## 9. One Customer Across Four Data Stores: Key Map

Suppose a customer has UUID **6f9f2d4e-94d3-47bd-94a4-55853e534d35** and tenant **tenant-01**. Adapters can represent the identifier as follows:

| Store | Identifier / Key in That Store | Actual Type | Lookup by ID |
| --- | --- | --- | --- |
| Java domain | **UUID customerId** | `java.util.UUID` | Typed UUID comparison |
| API JSON | **"6f9f2d4e-94d3-47bd-94a4-55853e534d35"** | JSON string | Parse + validate into UUID |
| MongoDB | **_id** containing UUID string | BSON String | `eq("_id", customerId.toString())` |
| Redis | **customer:v1:t:<encodedTenant>:id:<encodedId>** | Redis String key | Rebuild key via same codec |
| Cassandra | **tenant_id** and **customer_id** | CQL `uuid` per schema | Bind UUID matching designed partition/primary key |
| Neo4j | **Customer.customerId** and **Customer.tenantId** | String properties | `MATCH` on properties with scoped unique constraint |

This table is **one intentional architectural example**; Cassandra may require tables aligned to other access patterns, and MongoDB may use `ObjectId` instead of UUID in `_id`. Whenever formats differ, define bidirectional mappings and maintain a mapping table where required. Never expect a UUID string to automatically share identical types and lookup behavior across every engine.

### A Mapping Record Must Separate Source ID and Target ID

When a legacy system used MongoDB `ObjectId` while the new domain adopts UUIDs, maintain a mapping table:

| oldMongoObjectId | newCustomerUuid | status |
| --- | --- | --- |
| 673b9f77c4755e63d9b58a31 | 6f9f2d4e-94d3-47bd-94a4-55853e534d35 | Migrated |

This preserves a single stable UUID when multiple legacy documents reference the same `ObjectId`. **Never generate a fresh UUID each time the same `ObjectId` is read.** Failing to keep a stable mapping causes events, orders, and caches to point to "different customers" for the exact same underlying profile.

## 10. Common ID Conversion Mistakes

| Mistake | Example | Consequence | Prevention |
| --- | --- | --- | --- |
| **BSON type mismatch** | MongoDB `_id` is ObjectId, queried as String | Document not found | Inspect schema/codec and query with matching type |
| **Dropped leading zeros** | Code `"00042"` parsed as number `42` | Key lookup fails or collides with another code | Keep as String whenever leading zeros carry meaning |
| **Inconsistent casing** | `"AC-7"` and `"ac-7"` collapsed via lowercase | Merges two distinct IDs | Lock down case-sensitivity rules before normalizing |
| **Concatenation collisions** | `tenant="a:b", id="c"` vs. `tenant="a", id="b:c"` | Different pairs produce identical keys under naive concatenation | Encode each segment or use length-delimited framing |
| **Omitted tenant in key** | Identical `customerId` across two tenants | Cross-tenant data leak or overwrite | Define full scope and enforce authorization |
| **Using Neo4j internal IDs** | Persisting `elementId` in external systems | References break across lifecycle ops or migrations | Use stable domain ID properties |
| **Wrong CQL UUID type** | Binding String to `uuid`, or UUID v4 to `timeuuid` | Binding/type error or broken semantics | Parse to `UUID` properly; choose CQL `uuid`/`timeuuid` intentionally |
| **Inconsistent Unicode normalization** | One service uses NFC, another keeps raw string | Keys look identical yet differ byte-for-byte | Specify normalization and apply before writing |
| **Passing large integer IDs through floats** | 64-bit ID sent through JavaScript Number | Precision loss silently alters IDs | Exchange large IDs as strings or exact types |
| **Changing key formats without migration** | v1 wrote old key; v2 reads only new key | Existing data becomes unreachable | Dual-read/migrate/reconcile, then retire v1 cleanly |

**Security:** an ID must never be treated as proof that the caller is authorized. Even if a caller guesses or knows someone else's UUID or ObjectId, the API must authenticate and authorize by tenant/context. Sequential or predictable IDs simplify enumeration, yet random UUIDs never replace authorization checks.

## 11. Impact of Identifiers on Indexing, Partitioning, and Transactions

A properly typed key is not automatically an efficient access key:

- **MongoDB:** `_id` is indexed by default; lookups by other business codes need dedicated indexes. Under sharding, shard-key selection drives routing and load distribution; do not assume `_id` is always the optimal shard key for every query.
- **Redis:** key names impact memory usage and namespace hygiene; in Redis Cluster, hash slots and multi-key commands impose constraints. Overly long keys add overhead and risk leaking info in logs.
- **Cassandra:** partition keys govern node placement and partition sizes. Using only `tenant_id` for a massive tenant can create hot or oversized partitions; add time bucketing or alternative query tables.
- **Neo4j:** business IDs require indexes/constraints for fast anchor-node lookup. Relationship traversal performance also depends on node degree, relationship direction, query patterns, and traversal depth.

Uniqueness and creation semantics also vary across stores. MongoDB `_id` enforces uniqueness; ordinary Redis **SET** overwrites keys unless **NX** is specified; Cassandra **INSERT** defaults to upsert semantics by primary key and does not automatically forbid overwriting an existing key; Neo4j **MERGE** requires matching constraints to enforce uniqueness under concurrency. You cannot port a **create-if-absent** operation between stores by changing syntax alone without accounting for semantics.

### Entity IDs vs. Operation IDs on Retry

Suppose a client submits an order-creation request, the server writes it successfully, and the response times out. Retrying with a **new `orderId`** can create duplicate orders. A better design has the client send the same **idempotencyKey** across retries, allowing the server to associate that key with the operation outcome using the engine's atomic primitives.

**orderId** identifies the entity; **idempotencyKey** identifies the *business request*. The two can be separate IDs. A random UUID alone does not make retries safe without uniqueness enforcement, concurrency handling, and key-retention policies.

## 12. Live Key-Format Migration Process

Suppose MongoDB uses `ObjectId` for customers while a new API standardizes on UUIDs across MongoDB, Redis, and Neo4j. Follow these steps:

1. **Inventory:** locate every occurrence of the old ID—`_id`, reference fields, API URLs, events, Redis keys, caches, batch jobs, logs, and logical foreign keys across stores.
2. **Finalize the new ID contract:** define allocation authority, uniqueness scope, storage type, and API format; decide whether old IDs remain accepted as aliases.
3. **Build a deterministic mapping:** each old ID gets one permanent new ID, backed by unique indexes. Keep the mapping table until all references are resolved.
4. **Add compatible read paths:** adapters accept the new ID and resolve legacy IDs via the mapping table where needed; avoid guessing `ObjectId` vs. `String` solely by string shape.
5. **Backfill data and references:** migrate in throttled, checkpointed batches with error recovery; capture concurrent writes occurring during migration.
6. **Switch write paths:** write new records using the new ID, coordinating any temporary dual-writes with a clear source of truth and partial-failure handling.
7. **Reconcile and cut over:** verify counts, uniqueness, links, queries, and consistency, and test rollback before retiring the old path.
8. **Retire legacy keys/codecs:** delete only after compatibility windows, cached entries, queued messages, and retention periods expire.

~~~mermaid
flowchart TD
    A["Legacy ObjectId and references"] --> B["ObjectId ↔ UUID mapping table"]
    B --> C["Backfill MongoDB / Redis / Neo4j"]
    C --> D["Adapters read both old and new IDs"]
    D --> E["Reconcile uniqueness, links, behavior"]
    E --> F{"Criteria met?"}
    F -- "No" --> C
    F -- "Yes" --> G["Switch write path to new ID"]
    G --> H["Monitor and retire legacy ID support"]
~~~

Changing primary keys/identifiers impacts concurrent writes. Never bulk-mutate `_id` types in place and assume every reference updates automatically. In distributed setups, test delayed messages, duplicate writes, and partial failures.

### Example: Migrating Redis Keys from v1 to v2

During transition, you can **read v2 first; if missing, read v1**, then copy the entry to v2 with an appropriate remaining TTL. Simply copying values is not enough: caches/sessions involve expirations, versions, concurrent updates, and concurrent deletions.

If v1 lacked segment encoding and v2 encodes namespaces, restrict v1 key generation strictly to migration logic and delete it on retirement. Dropping v1 abruptly can invalidate all existing sessions or caches.

## 13. Testing Identifier Conversions

A solid test suite verifies multiple layers:

| Layer | Essential Tests |
| --- | --- |
| **Pure Java codec** | ID → encode → decode returns original value; verify null, Unicode, casing, delimiters, leading zeros |
| **MongoDB integration** | Write with BSON String `_id` and query by String; write ObjectId and query by ObjectId; prove types do not cross-match |
| **Redis integration** | Distinct tenant/id pairs yield distinct keys; TTL, NX, or conditional writes match semantics |
| **Cassandra integration** | Bind `UUID` to `uuid` column properly; rows land in expected partition; clustering queries work |
| **Neo4j integration** | Constraints/lookups on business IDs, duplicate creation, and relationship integrity behave properly |
| **Migration/contract** | 1-to-1 old/new ID mapping; retries, dual-reads, backfills, deletions, and rollbacks |

Unit test example without a database for the Redis key codec:

~~~java
String a = RedisKeyCodec.customerKey("a:b", "c");
String b = RedisKeyCodec.customerKey("a", "b:c");
if (a.equals(b)) {
    throw new AssertionError("Collision from key concatenation");
}

String original = "khách:hàng/01";
String encoded = java.util.Base64.getUrlEncoder()
    .withoutPadding()
    .encodeToString(original.getBytes(java.nio.charset.StandardCharsets.UTF_8));
if (!RedisKeyCodec.decodePart(encoded).equals(original)) {
    throw new AssertionError("Codec failed round-trip");
}
~~~

Never test merely that "generated keys start with `customer`." Prove that **identical IDs yield identical keys, distinct IDs never collide within supported bounds, and every adapter sends the right storage type**.

## 14. Applied Scenarios and Self-Check Questions

**Scenario 1 — MongoDB.** A collection contains `_id: ObjectId("673b9f77c4755e63d9b58a31")`, yet a new repository queries with String `"673b9f77c4755e63d9b58a31"` and gets empty results. What is the likely cause, and what should you check in Spring Data mapping?

**Scenario 2 — Redis.** A team builds keys by concatenating `"customer:" + tenant + ":" + id`. Given pairs `("a:b", "c")` and `("a", "b:c")`, why is this dangerous? Propose an encoding fix.

**Scenario 3 — Cassandra.** A table uses `PRIMARY KEY ((tenant_id), occurred_at, event_id)`. A developer wants to look up an event by `event_id` from an API and writes `WHERE event_id = ?`. Why is this not a natural lookup for this schema?

**Scenario 4 — Neo4j.** An API returns `elementId(node)` to clients for long-term storage, and later the database migrates to a fresh Neo4j instance. Can old IDs be assumed to still target the same nodes? What design is needed?

**Scenario 5 — Key conversion.** An application converts string ID `"00042"` into Java `long 42`, then builds Redis keys from it. What can go wrong?

**Scenario 6 — Uniqueness.** Redis uses `SET key value` and Neo4j uses `MERGE` for the same domain ID; the team assumes both prevent duplicate creation under concurrency by default. What condition is missing from this assumption?

**Scenario 7 — Migration.** 200,000 MongoDB `ObjectId` documents are referenced across many orders. The team plans to generate a new random UUID every time a customer is read, without storing a mapping. Why does this fail to preserve identity?

### Suggested Answers

1. Although printed characters match, **BSON ObjectId differs from BSON String**. Inspect the actual `_id` type, Spring Data annotations/converters, query methods, and adapter ID conversions.
2. Both pairs collapse into **`customer:a:b:c`**. Encode each segment independently or use length-prefixed/structured framing, while keeping tenant in the key.
3. Cassandra partitions by **`tenant_id`** and orders by `occurred_at`/`event_id`. Knowing only `event_id` cannot route to a partition key; adjust the access pattern or add a lookup table keyed by `eventId`.
4. No. Use a stable domain ID property with a uniqueness constraint/index, and maintain a mapping for legacy IDs if already exposed externally.
5. Leading zeros are lost and new keys differ from legacy keys; if string codes carry distinct semantics, distinct IDs can collide when parsed as numbers.
6. Plain Redis `SET` overwrites keys; create-if-absent requires conditional flags like `NX`. Neo4j `MERGE` needs uniqueness constraints and proper concurrency/transaction design; both require explicit uniqueness scopes.
7. Each read generates a different UUID for the same customer, breaking all references. You need an immutable 1-to-1 mapping from `ObjectId` to `UUID`, backfill, and reconciliation.

## Key Takeaways

**Entity identity must be defined at the business level; engine key formats are implementation decisions.** Java should hold meaningful domain types, convert at adapter boundaries, and verify round-trips. MongoDB distinguishes BSON `ObjectId` from String; Redis requires namespacing and collision-free encoding; Cassandra demands partition- and clustering-aware keys; Neo4j should rely on stable ID properties backed by constraints. When changing formats or migrating stores, preserve identity, uniqueness scope, references, and historical readability through a reconciled migration plan.
