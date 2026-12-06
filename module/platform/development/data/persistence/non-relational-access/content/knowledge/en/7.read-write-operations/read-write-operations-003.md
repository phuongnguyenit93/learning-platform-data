# Reading Partial Data with Projections Matched to Store Capabilities

## 1. Why Read Partial Data Instead of the Entire Object?

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java applications access NoSQL models including **document** (MongoDB), **key-value** (Redis), **wide-column** (Cassandra), and **graph** (Neo4j). Each system organizes and returns data differently. A screen that only needs a product's name and price does not need to receive its long description, images, list of technical specifications, and update history.

A **projection** is how you specify **which fields, columns, properties, or expressions are returned** from a read operation. For example, from a document:

```json
{
  "_id": "p-42",
  "tenantId": "shop-7",
  "name": "Tai nghe không dây",
  "price": 1250000,
  "description": "Mô tả dài...",
  "supplierCost": 820000,
  "specifications": {
    "batteryHours": 28,
    "weightGrams": 220
  }
}
```

A product listing API might only need:

```json
{
  "id": "p-42",
  "name": "Tai nghe không dây",
  "price": 1250000
}
```

Reading fewer fields can reduce network payload size, deserialization cost, memory allocation, and the risk of exposing sensitive fields in an API. **However, projection does not automatically guarantee fewer scanned records or faster execution for every query.** To know whether storage I/O is saved or indexes are used effectively, you must inspect the execution plan and physical storage layout.

Practical examples:

| Business Flow | Needed Data | Unneeded Data for That Read |
|---|---|---|
| Product listing | ID, name, price, thumbnail | Long description, raw images, supplier cost |
| Login session display | User ID, minimal permissions, expiration | Full user profile |
| IoT event list | Timestamp, event type, device ID | Large raw payload |
| Friend recommendations | ID and name of recommended user | All node properties and every graph edge |

This lesson in the **Read-Write Operations** chapter explains how to choose projections aligned with each store's actual capabilities and how a Java application uses projected data without breaking update operations.

## 2. Distinguishing Projection, Filter, and Access Path

These three concepts often appear in the same query but solve different problems:

- **Filter:** which records are selected, e.g., `tenantId = "shop-7"`.
- **Projection:** which fields are returned, e.g., `name`, `price`.
- **Access path:** how the database locates the records, e.g., using a compound index, key lookup, partition read, or edge traversal.

```mermaid
flowchart LR
    A["Business requirement"] --> B["Filter / key / traversal"]
    B --> C["Database locates data via access path"]
    C --> D["Projection: select fields or expressions"]
    D --> E["Java DTO / read model"]
    E --> F["API or business processing"]
```

The diagram shows logical responsibilities only; the query optimizer may combine or push projection down into certain execution steps. Do not assume the database always reads the full record first and projects afterward.

Example:

```text
Filter:     tenantId = shop-7 AND category = headphones
Sort:       price ASC, id ASC
Pagination: 20 records
Projection: id, name, price
```

If the query lacks a suitable index and must scan millions of records to return 20 results, selecting only three fields **does not fix an inefficient filter**. Conversely, an index containing both the filter fields and the returned fields can allow MongoDB to serve certain queries without reading the full documents; this is called a **covered query** and must be verified with `explain`.

### 2.1. Read Contract for a Projection

Before writing the query, specify:

| Element | Example |
|---|---|
| Inputs | `tenantId`, `category`, `cursor` |
| Output | `ProductCard(id, name, price)` |
| Required fields | ID, name, price; how to handle if missing/wrong type |
| Optional fields | Image URL may be absent or `null` |
| Limit | Return at most 20 results per page |
| Sorting | Price ascending, ID as tie-breaker |
| Access control | Never return out-of-tenant products or internal fields |
| Data freshness | Can cache lag, or must price be read from the primary source? |
| Load target | Read p95 and bytes/request verified by measurement |

A projection should be treated as **the contract of a read flow**. If a screen needs an extra field, update the read contract and re-measure rather than expanding every entity to "read everything for convenience".

## 3. MongoDB: Projecting Document Fields

MongoDB supports projections on `find` queries via include/exclude syntax, and provides `$project` in aggregation pipelines to reshape results or compute expressions.

### 3.1. Selecting Exactly the Fields to Return

Example in the MongoDB shell:

```javascript
db.products.find(
  { tenantId: "shop-7", category: "headphones" },
  { _id: 1, name: 1, price: 1 }
).sort({ price: 1, _id: 1 }).limit(20);
```

The second argument to `find` is the projection. A value of `1` requests the field. The `_id` field **is returned by default** in an inclusion projection unless explicitly excluded. To omit `_id`:

```javascript
db.products.find(
  { tenantId: "shop-7", category: "headphones" },
  { _id: 0, name: 1, price: 1 }
);
```

Rules to keep in mind:

- **Include:** `{ name: 1, price: 1 }` selects only the specified fields plus `_id` by default.
- **Exclude:** `{ supplierCost: 0, internalNote: 0 }` omits the specified fields while keeping all remaining ones, including fields added in the future.
- In standard `find` projections, you cannot arbitrarily mix include and exclude; `_id` is the common exception.
- Use dot notation for nested properties, such as `"specifications.batteryHours": 1`.
- Special projection operators like `$slice` and `$elemMatch` have specific semantics; they do not turn a query into an arbitrary join or search.

**Inclusion projections are usually safer for public DTOs**, because when `supplierCost` or `internalNote` is later added to documents, the returned field list does not automatically expand. Access control is still required at both query and API layers.

### 3.2. Reading Projections with the MongoDB Java Driver

Example reading a result as a BSON `Document` and constructing a dedicated read model:

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Projections;
import com.mongodb.client.model.Sorts;
import org.bson.Document;

record ProductCard(String id, String name, long price) {}

MongoCollection<Document> products = database.getCollection("products");

Document row = products.find(
        Filters.and(
            Filters.eq("tenantId", tenantId),
            Filters.eq("_id", productId)))
    .projection(Projections.include("_id", "name", "price"))
    .first();

ProductCard card = null;
if (row != null) {
    card = new ProductCard(
        row.getString("_id"),
        row.getString("name"),
        row.getLong("price"));
}
```

This example assumes `_id` is stored as String and `price` as BSON Int64. If data uses `ObjectId` or another numeric type, adjust `getString`/`getLong` accordingly. Legacy documents missing fields or containing null values must be validated rather than arbitrarily defaulted to `0`. In production code, you must also manage client/pool lifecycle, timeouts, and access control.

**Never take `ProductCard` and write it back to overwrite the original document.** It lacks `description`, `tenantId`, and `supplierCost`; if converted into a replacement document, the omitted fields would be lost.

### 3.3. Projections with Spring Data MongoDB

Spring Data allows specifying fields via `Query.fields()` or `@Query(fields = ...)`. With `MongoTemplate`, you can select into `Document` to inspect structure explicitly:

```java
import org.bson.Document;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;

Query query = Query.query(
    Criteria.where("tenantId").is(tenantId)
        .and("category").is(category));

query.fields()
    .include("_id")
    .include("name")
    .include("price");
query.limit(20);

List<Document> cards = mongoTemplate.find(
    query, Document.class, "products");
```

With entity mapping, Spring Data's interface-based projections or DTO/record projections can also return fewer attributes. However:

- **Closed projections** allow the framework to infer required properties in many cases, but nested queries, dynamic expressions, and other projection styles may load extra data.
- Do not assume all Spring Data projection types optimize stored fields identically or apply uniformly across Redis, Cassandra, and Neo4j.
- Inspect the actual MongoDB command, `explain("executionStats")`, and bytes transferred before claiming a performance gain.

### 3.4. Aggregation Projection: Renaming, Computing, and Reshaping

```javascript
db.products.aggregate([
  { $match: { tenantId: "shop-7", category: "headphones" } },
  {
    $project: {
      _id: 1,
      title: "$name",
      price: 1,
      batteryHours: "$specifications.batteryHours"
    }
  },
  { $limit: 20 }
]);
```

`$project` can rename fields or compute expressions, not merely trim attributes. When adding `$sort`, `$lookup`, or `$group`, consider stage ordering and optimizer behavior; early projection does not always mean a fast query. Since this example defines no sort order, **do not** treat the 20 returned records as a stably ordered page.

### 3.5. Projection and Covered Queries

Consider this query:

```javascript
db.products.createIndex({
  tenantId: 1,
  category: 1,
  price: 1,
  _id: 1
});

db.products.find(
  { tenantId: "shop-7", category: "headphones" },
  { _id: 1, price: 1 }
).sort({ price: 1, _id: 1 }).limit(20)
  .explain("executionStats");
```

The index contains all filtered, sorted, and returned fields, so it **can** serve a covered query when other conditions are also met. If the projection also requests `name`, which is not in the index, MongoDB may have to fetch documents. Observe `totalDocsExamined`, `totalKeysExamined`, result count, and execution plan instead of guessing.

Adding every field to an index to "cover everything" carries write, memory, and storage costs. Optimize only critical query patterns and avoid overly wide unused indexes.

## 4. Redis: Reading Hash Fields, Not Document Projections

Redis is a key-value store with multiple data structures. **Partial-read capability depends on the value type and how the application encodes data.**

If an object is stored as a hash:

```text
HSET product:shop-7:p-42 name "Tai nghe không dây" price "1250000" description "..."
HGET product:shop-7:p-42 name
HMGET product:shop-7:p-42 name price
HGETALL product:shop-7:p-42
```

- `HGET` retrieves one hash field.
- `HMGET` retrieves the specified fields in the requested order; missing fields return nil.
- `HGETALL` retrieves all fields and values of the hash, which may be unsuitable if the hash is large.

**Do not use `GET key` to retrieve a single field of a hash**: `GET` reads String values and raises a type error if the key holds a hash. Conversely, if the application uses `SET key "JSON..."`, `GET` returns the whole JSON string; core Redis does not parse internal JSON fields. Solutions using JSON/search modules may support path/index projections, but you must verify module availability and semantics.

### 4.1. Java with Spring Data Redis

```java
import org.springframework.data.redis.core.StringRedisTemplate;
import java.util.List;

String key = "product:" + tenantId + ":" + productId;
List<Object> values = stringRedisTemplate.opsForHash()
    .multiGet(key, List.of("name", "price"));

if (values != null && values.size() == 2 &&
    values.get(0) != null && values.get(1) != null) {

    String name = (String) values.get(0);
    long price = Long.parseLong((String) values.get(1));
    ProductCard card = new ProductCard(productId, name, price);
}
```

This example uses `StringRedisTemplate` and a convention that hash fields store strings. Hence `price` must be parsed and malformed data checked. If the hash does not exist or a field is missing, you cannot automatically infer whether it is "product does not exist", "old schema", or "corrupt cache" without a data contract.

A single `HMGET` reads multiple fields in one command, which is better than sending sequential `HGET` calls when only a few fields are needed. However, being able to read individual fields **does not create a secondary index to filter all products with prices in a range**. Querying by price requires separate structures/indexes or reading from an appropriate datastore.

### 4.2. Consistency of Fields and Cache

Writing a hash with one `HSET` containing multiple field-value pairs executes atomically as a single Redis command. But if the application sends two separate `HSET` commands to update `name` and then `price`, another request may read an intermediate state. Projecting two fields does not by itself guarantee atomic updates.

Redis also has key TTLs, eviction, and replication. Reading fewer fields does not guarantee the cache is always fresh or present. For fields requiring authoritative accuracy—such as price at checkout—reconcile against the authoritative source and enforce a cache invalidation policy.

Key limitations to remember:

| Redis storage form | Possible partial read | Limitations |
|---|---|---|
| JSON string via `SET` | Usually `GET` full blob and parse on client | No built-in field projection in core Redis |
| Hash via `HSET` | `HGET`, `HMGET` specific fields | Does not filter across multiple hashes by condition |
| Sorted set | `ZRANGE`/variants by score and range | Result is member/score, not a document projection |
| RedisJSON or search module | May provide path queries/projections | Depends on deployed modules and versions; must verify |

## 5. Cassandra: Selecting Columns in a Properly Partition-Routed Query

Cassandra stores data as rows within partitions ordered by clustering columns. CQL allows listing columns in the `SELECT` clause, yet **selecting only a few columns does not turn Cassandra into a flexible ad-hoc query store**. The access path must still align with partition and clustering keys, or use a properly configured and evaluated indexing capability.

Suppose a system collects device events by day:

```sql
CREATE TABLE events_by_device (
    device_id text,
    day_bucket text,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    payload text,
    metadata map<text, text>,
    PRIMARY KEY ((device_id, day_bucket), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id DESC);
```

A listing screen needs only timestamp, ID, and event type:

```sql
SELECT occurred_at, event_id, event_type
FROM events_by_device
WHERE device_id = 'device-17'
  AND day_bucket = '2026-11-29'
LIMIT 20;
```

The `payload` and `metadata` columns are not requested. This can save network bandwidth and application decoding work, especially when payloads are large. However, the query still must route to the appropriate partition and read relevant storage structures; actual physical I/O saved **depends on Cassandra's storage layout, compaction, tombstones, and the specific query**.

### 5.1. Java with the Cassandra Java Driver

```java
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;

PreparedStatement statement = session.prepare(
    "SELECT occurred_at, event_id, event_type " +
    "FROM events_by_device " +
    "WHERE device_id = ? AND day_bucket = ? LIMIT ?");

ResultSet rows = session.execute(
    statement.bind(deviceId, "2026-11-29", 20));

for (Row row : rows) {
    java.time.Instant timestamp = row.getInstant("occurred_at");
    java.util.UUID id = row.getUuid("event_id");
    String type = row.getString("event_type");
    // Build EventSummary from the retrieved columns.
}
```

In this example, `day_bucket` is defined as `text`; if using CQL `date`, the Java driver must bind the matching date type. `session` is a `CqlSession` initialized and managed at the connection layer. Prepared statements bind parameters cleanly; never concatenate user input into CQL strings.

If a repository method receives only `event_type = "ERROR"` while the table is partitioned by `(device_id, day_bucket)`, adding a projection that selects only `event_type` **does not make the query cheap**. You may need a table designed for that query, an index evaluated for your version/volume, or a different aggregation design. Do not use `ALLOW FILTERING` as a default solution for high-load online queries.

### 5.2. Practical Limitations When Projecting Columns

- **Partition before projection:** identify the target partition; avoid scatter-gather fan-out or oversized partitions.
- **Large columns:** omitting `payload` from `SELECT` reduces returned data, though it does not guarantee zero server-side I/O for it.
- **TTL/tombstones:** expired or deleted data can still hurt a partition's read performance even when selecting only a few columns.
- **Pagination:** the driver uses paging state/streaming over results; it is not equivalent to arbitrary offset-to-page-N.
- **Consistency:** the chosen consistency level determines involved replicas and freshness; projection does not change consistency guarantees.
- **Schema evolution:** new columns without values on older rows can return null; the Java reader needs an explicit contract for required vs. optional fields.

Spring Data Cassandra can map results to entities and supports some projection mechanisms depending on version. Inspect the actual CQL emitted and how converters treat unreturned columns. **Do not save a full entity that was only partially loaded** expecting omitted columns to be preserved; update, null, and unset semantics must be verified against the driver and store.

## 6. Neo4j: Returning Only Needed Node/Relationship Properties

Graph databases are designed for connected queries. Projection in **Cypher** normally resides in the `RETURN` clause and can construct result maps, rename properties, or compute expressions from the graph.

Example querying a user's details:

```cypher
MATCH (u:User {id: $userId})
RETURN u.id AS id, u.displayName AS displayName;
```

This query returns the two needed values instead of `RETURN u`, which returns the whole node. Another style is **map projection**:

```cypher
MATCH (u:User {id: $userId})
RETURN u { .id, .displayName } AS summary;
```

Cypher can also return properties of relationships:

```cypher
MATCH (u:User {id: $userId})-[r:FOLLOWS]->(v:User)
RETURN v.id AS followedUserId, r.since AS followedSince
ORDER BY followedUserId
LIMIT 20;
```

Here the projection returns only the ID and follow timestamp; it does not return the whole `v` node or `r` relationship. Still, **the database must locate the starting node and traverse matching edges** to produce the result. If `u` has millions of `FOLLOWS` relationships, returning fewer properties does not fix a supernode degree problem. You must bound depth, edge types, filters, and measure the query plan.

### 6.1. Neo4j Java Driver: Mapping Field by Field

```java
import org.neo4j.driver.Session;
import java.util.List;
import java.util.Map;

record UserCard(String id, String displayName) {}

List<UserCard> cards;
try (Session neoSession = driver.session()) {
    cards = neoSession.executeRead(tx ->
        tx.run(
            "MATCH (u:User {tenantId: $tenantId}) " +
            "RETURN u.id AS id, u.displayName AS displayName " +
            "ORDER BY id LIMIT $limit",
            Map.of("tenantId", tenantId, "limit", 20))
        .list(record -> new UserCard(
            record.get("id").asString(),
            record.get("displayName").asString()))
    );
}
```

The example assumes `id` and `displayName` are required String properties. If a property is absent, the Cypher value may be `null` and calling `asString()` may fail: check `isNull()` or handle via the application's data policy.

In multi-tenant systems, the `tenantId` filter is mandatory and must be applied **inside the query**, not merely filtered in Java after loading nodes. Depending on scale, create indexes on properties used to locate starting nodes. Use `PROFILE` to inspect node/edge hits and intermediate row counts, especially for multi-hop traversals.

### 6.2. Projection Is Not a Substitute for Bounding Relationships

Distinguish:

```cypher
// Returns all connected nodes, potentially huge.
MATCH (u:User {id: $userId})-[:FOLLOWS]->(friend:User)
RETURN friend.id;
```

from:

```cypher
// Returns at most 20 IDs in deterministic order.
MATCH (u:User {id: $userId})-[:FOLLOWS]->(friend:User)
RETURN friend.id AS friendId
ORDER BY friendId
LIMIT 20;
```

The second query limits returned results, yet if it must sort a large set of edges, the server may still process many intermediate rows. For multi-hop graph queries, projections, `LIMIT`, and pagination must be designed together with the traversal pattern and profiled.

Additionally, `OPTIONAL MATCH` produces `null` when a relationship or property is absent, and can multiply rows when a node has multiple matching relationships. Do not confuse that `null` with a property explicitly stored as null.

## 7. Comparing Partial-Read Mechanisms Across Stores

| Datastore | Typical mechanism | Common benefits | What must not be assumed |
|---|---|---|---|
| MongoDB/document | `find` projection, `$project`, DTO/closed projection | Fewer fields returned; possible covered query with sufficient index | Fast filtering without index; that every projection is covered |
| Redis/key-value | `HGET`, `HMGET` on hashes; JSON module if present | Avoids transferring whole hash when few fields needed | `GET` on JSON string trims fields; hashes have built-in secondary indexes |
| Cassandra/wide-column | `SELECT col1, col2` on matching table and partition | Less wire traffic and decoding work | Projection allows querying across arbitrary partitions |
| Neo4j/graph | `RETURN n.prop`, map projection, Cypher expressions | Fewer result attributes and clean read models | Traversed edge count or intermediate rows drop proportionally |

Three questions help evaluate the same requirement across multiple stores:

1. **Where is the data stored?** Document, hash/string, partition row, or node/relationship?
2. **How are records located?** Filter/index, key lookup, partition key, or graph traversal?
3. **How is only the needed subset returned?** Document projection, hash fields, CQL column list, or Cypher RETURN?

Answer all three before choosing a Java API. Reducing payload size is worthwhile, but it must always pair with a suitable access path.

## 8. Spring Data Projections Do Not Share Identical Semantics Across Modules

Spring Data offers multiple projection mechanisms in Java, such as interface-based projections, class/record DTOs, dynamic projections, and declarative queries. **These Java types are data-mapping tools, not a universal contract for physical queries across MongoDB, Redis, Cassandra, and Neo4j.**

A closed projection in Spring Data MongoDB can be expressed as:

```java
interface ProductListItem {
    String getId();
    String getName();
    Long getPrice();
}

interface ProductMongoRepository
        extends MongoRepository<ProductDocument, String> {

    List<ProductListItem> findByTenantIdAndCategory(
        String tenantId, String category);
}
```

Here `ProductDocument` is the application-defined MongoDB entity, while `ProductListItem` is the read-flow view. With a closed projection, Spring Data MongoDB **can** limit fetched fields when the query and mapping provide sufficient metadata. However, check these details:

- **Interface projections:** which getters are declared? Are there nested getters, SpEL expressions, or computed properties forcing the framework to load extra data?
- **Class/record DTOs:** do constructor parameter names and conversions match stored fields, and are missing/null fields handled safely?
- **Nested projections:** do they cause loading a larger nested structure than intended?
- **Actual emitted query:** inspect the real MongoDB command, CQL, Cypher, or Redis command; never judge solely by Java return type.
- **Execution:** network bytes dropped, but did query plan or fan-out improve?

There is no guarantee that Spring Data Redis, Cassandra, and Neo4j repositories interpret an interface projection the same way Spring Data MongoDB does. Some projection types may execute **after data has already been fetched**, or have distinct mapping requirements. For critical queries, using native drivers/templates and returning explicit DTOs makes requested fields, columns, or properties transparent.

### 8.1. Read Models Differ from Write Models

Keep them clearly separated:

```java
record ProductCard(
    String id,
    String name,
    long price
) {}

record ProductDetail(
    String id,
    String name,
    String description,
    long price,
    List<String> imageUrls
) {}
```

Across different flows, the same record can be projected into different read models. Do not build one `ProductEntity` containing every field if a flow only needs IDs and names.

**Important:** a partially loaded entity is not a complete snapshot of the data. Calling `save(partialEntity)` may cause the driver, converter, or write method to replace/overwrite unloaded fields, generate nulls/tombstones, or alter relationships depending on the store.

For writes, express exact intent:

- **MongoDB:** `$set`/`$inc` with filter and optimistic revision when needed, instead of replacing the document from an incomplete DTO.
- **Redis:** `HSET` only the fields to modify, or a script/transaction if multiple changes must be atomic.
- **Cassandra:** `UPDATE` writing only the changed columns; distinguish null values from unbound/unset variables per driver.
- **Neo4j:** `SET n.property = ...` or purposeful Cypher relationship updates; avoid saving a partially loaded graph aggregate assuming all edges remain intact.

A read query with projection **does not by itself provide optimistic locking**. If business rules must prevent lost updates, use revisions/write conditions, transactions, or equivalent store-appropriate mechanisms.

## 9. Projection and Pagination Must Be Designed Together

List views typically require **filter, sort, paginate, then project**. If these steps are not designed together, a projection might return the right display fields while dropping the information needed to fetch the next page.

For example, an app sorts products by `(price ASC, _id ASC)`. To use **keyset pagination**, it must retain the last key pair from the previous page:

```javascript
// First page
db.products.find(
  { tenantId: "shop-7", category: "headphones" },
  { _id: 1, name: 1, price: 1 }
).sort({ price: 1, _id: 1 }).limit(20);

// Next page, after the last record with price=1250000, _id="p-42"
db.products.find(
  {
    tenantId: "shop-7",
    category: "headphones",
    $or: [
      { price: { $gt: 1250000 } },
      { price: 1250000, _id: { $gt: "p-42" } }
    ]
  },
  { _id: 1, name: 1, price: 1 }
).sort({ price: 1, _id: 1 }).limit(20);
```

This condition assumes `_id` is a String and `price` uses a uniform currency unit. If the projection drops `price` or `_id`, Java cannot construct a safe continuation cursor. You can keep sort fields in an **internal DTO** and omit them from the public JSON response if the API does not display them.

By datastore:

- **MongoDB:** requires stable sorting and matching indexes; avoid large `skip` offsets when unnecessary.
- **Redis:** if using sorted sets to paginate by score, define behavior for tie scores and concurrent updates; issuing `HGET` for details across many keys can cause many round-trips.
- **Cassandra:** paging state is not an arbitrary offset; read within a partition by clustering order and pass page tokens cleanly.
- **Neo4j:** `LIMIT` bounds returned results, whereas `ORDER BY` and traversal may still process large numbers of nodes/edges.

Selecting fewer fields does not mean you can drop sort keys, identifiers, or fields needed to verify pagination correctness.

## 10. Projection, Access Control, and Sensitive Data

Projections can **reduce the likelihood of accidentally returning sensitive fields**, yet projection itself **is not a complete authorization mechanism**.

For example, a product document has `supplierCost` meant only for internal staff. A public API should select only:

```javascript
db.products.find(
  { tenantId: "shop-7", isPublished: true },
  { _id: 1, name: 1, price: 1 }
);
```

This avoids returning `supplierCost`, but you must also enforce:

1. Authenticating the caller and verifying read permission for the target catalog.
2. Applying tenant and visibility conditions **directly inside the query**; never filter only in the controller after loading data.
3. Using a field allowlist for the API, never accepting arbitrary client-supplied projection strings and concatenating them into queries.
4. Avoiding logging raw records, commands, or bind parameters containing private data.
5. Applying least privilege to database accounts and application access controls.

Depending on the store, a database user may still have read privileges on the entire document/hash/row/node even when an API projects only a few fields. When field-level protection is required at the datastore tier, use mechanisms appropriate to that system (such as separating sensitive data, source-level permissions, or encryption/authorization), never treating projection as the sole security boundary.

**Never accept client projections unconditionally.** If a frontend sends `fields=name,price,supplierCost`, the backend must validate against the authorized field set before building the query. Hiding a field in the UI does not stop another client from calling the API directly.

## 11. Consistency and Error Handling When Reading Partial Data

Projection defines **which subset of data is returned**, not the point in time or version of the data.

Situations to design for in advance:

| Scenario | Risk | Mitigation |
|---|---|---|
| Redis cache older than MongoDB | Price on list view differs from checkout price | Define authoritative source, invalidation/TTL; re-verify price at order placement |
| A Redis hash updated via separate commands | `HMGET` may read fields mid-update | Update related fields atomically in one command or suitable atomic mechanism |
| Cassandra consistency level too weak for freshness | Projected columns may reflect stale record | Choose consistency per business need, measure and handle stale reads |
| Graph changes during traversal | Relationships and properties may no longer hold immediately afterward | Define transaction/snapshot scope and explicit business guarantees |
| Old document missing new required field | Mapper gets null or fails building DTO | Check version/schema, validate and apply principled fallback |
| Server timeout after returning partial page | App does not know if full page was received | Never return an incomplete page as success; define retry/cursor rules |

Example flow "list from Redis, authoritative price from MongoDB":

```mermaid
flowchart LR
    A["Product list API"] --> B["Redis: projection cache"]
    B --> C["Return summary to UI"]
    D["Order placement API"] --> E["MongoDB: read authoritative data"]
    E --> F["Verify price and inventory in checkout flow"]
```

This is a logical diagram. The authoritative store and transaction guarantees must be chosen properly for each system; there is no rule that MongoDB is always the source of truth for every deployment.

Reading via different projections at different times can also produce inconsistent views at the application tier. If a business decision requires a consistent snapshot across multiple fields, design the read and transaction/consistency mechanism at the datastore level rather than arbitrarily stitching unrelated requests together.

## 12. Performance Verification: Does "Fewer Fields" Actually Help?

Evaluate projections with repeatable measurements:

| Metric | Interpretation |
|---|---|
| Response size | Bytes transferred from database and API, affecting network and serialization |
| Latency p50/p95/p99 | Latency at target load, especially tail distribution |
| Java CPU/memory | Cost of decoding BSON/Redis/CQL/Bolt and instantiating DTOs |
| Command/round-trip count | Did payload shrink while extra calls were added to fetch missing fields? |
| Records/keys/edges processed | How much data does the query still scan or traverse? |
| Indexes/partitions | Does the access path truly match filter and sort? |
| Missing data and mapping errors | How many records lack required fields or have mismatched versions? |
| Cache hit rate and freshness | Do faster responses still satisfy consistency requirements? |

Observability by store:

- **MongoDB:** use `explain("executionStats")` to inspect `totalKeysExamined`, `totalDocsExamined`, stages, and indexes. Measure the difference between projections covered vs. uncovered by an index.
- **Redis:** measure latency and actual bytes/commands for `HMGET`, `HGETALL`, and `GET`; watch the number of round-trips when fetching many keys.
- **Cassandra:** inspect tracing/metrics, partitions queried, tombstones, response size, and latency per consistency level.
- **Neo4j:** use `PROFILE`/`EXPLAIN` appropriately, measuring node/relationship traversals, intermediate rows, query time, and returned payload.

**Controlled experiment example:** with 100,000 synthetic products matching realistic data distributions, run two MongoDB queries with identical filter, sort, and limit. One returns full documents; one projects only `_id`, `name`, and `price`. Compare network bytes and p95 latency while inspecting the execution plan. If performance barely improves because it is bound by scanned documents, fix the access path before proliferating DTO variants.

Do not dump sensitive records into logs while benchmarking; collect only metrics and query metadata needed for analysis.

### 12.1. Avoid Optimizations That Increase Total Cost

If a page needs 20 products, querying IDs first and then issuing 20 sequential `HGET` calls can generate more total round-trip latency than a single query returning the summary directly. Consider pipelining/batching, caching a pre-shaped read model, or projecting directly at the primary store. Base the choice on measurements, access frequency, and required freshness.

Similarly, issuing two reads to fetch "omitted" fields can introduce inconsistency bugs and cost more than reading all required fields in one call. **Projections should match the read flow's actual needs**, rather than minimizing bytes at the expense of multiplying requests.

## 13. Practical Workflow in a Java Application

Follow six steps:

**Step 1 — Define the read model.** For example `ProductCard(id, name, price)`, `EventSummary(id, type, occurredAt)`, `UserCard(id, displayName)`. Separate required fields, optional fields, and cursor-only fields omitted from public display.

**Step 2 — Choose keys and access conditions.** MongoDB needs filters/indexes; Redis needs keys and hash fields; Cassandra needs partition/clustering keys; Neo4j needs starting nodes and traversal patterns.

**Step 3 — Write native queries with projections.** Specify the exact fields/columns/properties using the driver or Spring Data module API.

**Step 4 — Map to DTOs.** Validate missing values, nulls, and wrong types. Never use a partial entity as a write model.

**Step 5 — Set bounds and consistency rules.** Define explicit contracts for limits/pagination, timeouts, tenant filters, read concern/consistency, TTL, and retries.

**Step 6 — Test and measure.** Run against realistic data scale, checking correctness, security, execution plans, latency, byte volume, and behavior under mutations or errors.

### 13.1. End-to-End Scenario: Product Listing and Event APIs

A service requires:

- Displaying 20 products by category with only `id`, `name`, `price`.
- Displaying the 30 most recent events for a device with only `eventId`, `eventType`, `occurredAt`.
- Displaying a list of followed users with `id`, `displayName`.

Proposed test setup:

| API | Target Store | Access Path and Projection |
|---|---|---|
| Product list | MongoDB | Tenant/category filter, sort-aligned index, three-field projection |
| Product detail cache | Redis | Hash by tenant/id, `HMGET` needed fields; primary-source fallback |
| Recent device events | Cassandra | Partition `(deviceId, dayBucket)`, `SELECT` needed columns, row limit |
| Follow list | Neo4j | `MATCH` user by ID, traverse `FOLLOWS`, `RETURN` ID/name, limit |

For each API, document latency targets, permitted output fields, pagination mechanism, consistency expectations, and UI error states. Then measure whether projection actually improves read latency or mainly reduces response size.

## 14. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating projection as a filter | Still scans many records | Separate filter/access path from returned field list |
| Using `GET` on a Redis JSON String expecting one field | Core Redis returns the entire blob | Use Hash + `HGET/HMGET` or a verified JSON module capability |
| Cassandra `SELECT col1` without partition key | Invalid or expensive query | Design tables/queries around partition and clustering keys |
| Neo4j `RETURN n.id` assuming traversal is cheap | Reads excessive edges before filtering/limiting | Start from indexed nodes, bound patterns, inspect `PROFILE` |
| Reading an incomplete DTO then calling `save` | May lose fields/relationships or write nulls | Use field-level write commands and optimistic concurrency |
| Returning unauthorized fields | Internal data leak | Allowlist projections, tenant filters, and authorization checks |
| Projection omits sort/cursor keys | Next page lacks positioning data | Keep necessary keys in an internal read model |
| Fetching each field via separate requests | Higher network latency and snapshot skew | Use one suitable projection or batch requests |
| Seeing Spring Data `Page<T>` and assuming every store supports offsets | Pagination fails or behaves unexpectedly | Choose pagination matching each datastore's capabilities |
| Assuming fewer fields always runs faster | Bottleneck remains in scanning or traversal | Measure query plan, bytes, CPU, and p95/p99 |

## 15. Exercises and Self-Check Questions

### Exercise 1 — MongoDB

The `orders` collection contains `_id`, `tenantId`, `customerId`, `status`, `totalAmount`, `items`, and `internalNote`.

1. Write a query returning the 20 most recent orders for a tenant with `_id`, `status`, `totalAmount`.
2. Identify the filter, sort, projection, and index to evaluate.
3. If `internalNote` is added later, explain why an inclusion projection helps limit data leakage.
4. Define a separate DTO and explain why you must not `save` that DTO back over the original document.

### Exercise 2 — Redis and Cassandra

Redis hash `session:abc` contains `userId`, `expiresAt`, `permissions`, `lastSeenIp`. An endpoint needs only `userId` and `expiresAt`. Write the appropriate Redis command and describe the behavior if a field is missing. If the same data were stored using `SET` with a JSON string, what changes?

Cassandra has the `events_by_device` table from Section 5. Write CQL for a screen needing only `event_type` and `occurred_at`, identifying the required partition key. Then explain why changing `SELECT *` to `SELECT event_type` cannot make querying all `ERROR` events across the entire cluster efficient.

### Exercise 3 — Neo4j and Combined API

An application wants the names of 10 users that a user follows:

1. Write Cypher returning `friend.id` and `friend.displayName` with a result limit.
2. When the starting node has millions of edges, what cost does projection reduce, and what problem remains unsolved?
3. If results are served from both Redis cache and MongoDB, propose a consistency policy and fallback on cache miss.

### Self-Check Questions

1. What is the difference between **filter**, **projection**, and **access path**?
2. Why is a MongoDB query returning fewer fields not necessarily a covered query?
3. When is Redis `HMGET` a better choice than `GET` or `HGETALL`?
4. Why does `SELECT`ing a few columns in Cassandra not replace partition-key design?
5. Why does Neo4j `RETURN n.name` not automatically reduce traversed relationships?
6. Does a Spring Data interface projection guarantee that every backend reads only the corresponding fields?
7. What is the risk of using a partially loaded Java object for a write operation?
8. Why can projection not replace access control or data freshness contracts?
9. What measurement distinguishes payload reduction from access-path improvement?

**Key takeaway:** Projection is the contract for **returning only the needed fields**, yet effectiveness also depends on filtering and how data is located. With MongoDB, use document projections and verify indexes; with Redis, select fields according to the data structure; with Cassandra, `SELECT` columns on an appropriate partition; with Neo4j, `RETURN` properties while still bounding traversal. In Java, prefer explicit read models, retain pagination keys, protect sensitive data, and never persist a partial entity as if it were the complete record.
