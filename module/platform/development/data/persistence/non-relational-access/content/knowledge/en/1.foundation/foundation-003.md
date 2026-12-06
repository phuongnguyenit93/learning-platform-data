# Data Store Families: Key–Value, Document, Wide-Column, and Graph

## 1. Why Distinguish NoSQL Families?

**NoSQL** is an umbrella term for multiple data storage and query models. They do not share a single data structure, query language, or consistency guarantee. A common trait is allowing applications to organize data around access needs, rather than always representing every relationship with tables and `JOIN` operations as in relational databases.

When developing a Java application, the first question to ask is: **how does the application read, write, and relate data?** Four common families are:

| Data Store Family | Primary Unit of Organization | Suitable Access Patterns | Common Example |
| --- | --- | --- | --- |
| **Key–value** | Keys mapped to a value or data structure | Fast reads/writes when key is known; TTL; counters; short-lived state | Redis |
| **Document** | JSON/BSON documents with fields and nested structures | Search by attributes, filtering, updating, aggregating data within an entity | MongoDB |
| **Wide-column** | Partitioned tables with columns sorted by clustering keys | Querying large numbers of records by partition key and pre-designed order | Apache Cassandra |
| **Graph** | Nodes, edges/relationships, and properties | Multi-hop link traversal, path finding, relationships, and connection patterns | Neo4j |

This is a classification of **dominant data models**, not an absolute boundary: Redis also has hashes, sets, and sorted sets; MongoDB has graph lookup capabilities to a degree; a single product may support multiple access styles. Conversely, two systems in the same family can differ significantly in transactions, durability, and distribution capabilities.

Throughout this lesson, consider an e-commerce platform that needs to store login sessions, a product catalog, browsing event history, and relationships between users and products.

## 2. Key–Value: Fetching Data via a Known Key

### 2.1. Model and Operations

A record is viewed as a mapping:

```text
"session:s_42"  ->  "{userId: 'u7', role: 'buyer'}"
"counter:sku:P9" ->  318
```

Applications typically call operations such as `GET`, `SET`, `DEL`, `INCR`, or attach a time-to-live (**TTL**). The advantage is a clear access path: once you have the key, you can retrieve the data without expressing complex filter queries.

With **Redis**, values are not limited to strings: Redis supports hashes, lists, sets, sorted sets, and several other data types. Consequently, choosing the Redis data type also affects operation atomicity and access cost.

**Suitable cases:** storing short-lived sessions with TTL, caching product details by code, rate limiting by key, or maintaining counters. **Unfavorable cases:** asking “find all orders with total over 2 million across three provinces” when you only have scattered keys and have not built additional indexes or query structures.

### 2.2. Java Access Example with Redis

Example using **Lettuce** (a Redis client for Java), with `sessionId` and `jsonSession` created beforehand:

```java
RedisClient client = RedisClient.create("redis://localhost:6379");
try (StatefulRedisConnection<String, String> connection = client.connect()) {
    RedisCommands<String, String> redis = connection.sync();

    String key = "session:" + sessionId;
    redis.setex(key, 1_800, jsonSession); // TTL: 30 minutes

    String cached = redis.get(key);
    if (cached == null) {
        // Session expired or does not exist.
    }
} finally {
    client.shutdown();
}
```

This is an API example, assuming Lettuce classes are imported and Redis is running locally. In production deployments, configure authentication/TLS, timeouts, connection reuse, and clear data formats.

**Key design points:**

- Namespace key names, e.g. `session:{id}`, `product:{sku}`, to avoid collisions and ease administration.
- Choose TTL based on business rules. Expiring data should not be the sole source of truth for critical transactions.
- Use atomic commands or appropriate mechanisms if multiple threads update the same key; do not implement `GET` then `SET` manually for incrementing counters.
- Define strategies for cache misses, cache deletion, and *stale data*.
- Redis has persistence mechanisms like RDB/AOF, but data recovery capabilities depend on configuration and failure scenarios; do not assume every write has been safely flushed to disk.

## 3. Document: Grouping Co-Accessed Data into One Entity

### 3.1. Document Model

Document stores save records as objects consisting of fields, arrays, and nested objects. In **MongoDB**, the storage format is BSON; Java can interact with it through MongoDB Java Driver classes.

Example product with attributes varying by category:

```json
{
  "sku": "P-104",
  "name": "Tai nghe không dây",
  "category": "audio",
  "price": 890000,
  "attributes": {
    "color": "black",
    "batteryHours": 20
  },
  "tags": ["bluetooth", "portable"]
}
```

Documents allow querying by `category`, `price`, `attributes.color`, and combining conditions. Documents in the same collection can differ in fields, yet the application **must still maintain schema conventions**, data validation, and a versioning strategy.

**Embed or reference?**

- **Embed** small elements commonly read/updated with the entity, such as product specs or a bounded list of attributes. Embedding can reduce query counts and allow atomic updates across multiple fields in the same document.
- **Reference** entities with independent lifecycles, shared across records, or subsets that can grow unboundedly, such as a customer and their entire order history. Embedding an endlessly growing array bloats documents and makes updates costly.

### 3.2. Java Example with MongoDB

Example using **MongoDB Java Sync Driver** and an externally configured `mongoUri` variable:

```java
try (MongoClient client = MongoClients.create(mongoUri)) {
    MongoCollection<Document> products = client
            .getDatabase("shop")
            .getCollection("products");

    Document product = products.find(
            Filters.eq("sku", "P-104")
    ).first();

    if (product != null) {
        String name = product.getString("name");
        System.out.println(name);
    }
}
```

Since queries commonly filter by `sku`, a **unique index** can be created on this field; if you frequently filter by `category` and sort by `price`, evaluate a compound index matching the exact query shape. Indexes speed up reads but increase write cost, storage size, and maintenance overhead. Verify query plans using `explain` on representative data.

**Transaction boundaries:** MongoDB guarantees atomicity for changes **within a single document**. MongoDB also supports multi-document transactions when the deployment environment meets requirements, but wide transactions increase cost and require proper error handling and retry logic. This is why documents are designed around changes that typically occur together.

**Suitable** when data is hierarchical, relatively self-contained, and needs filtering across multiple attributes. **Requires careful evaluation** when cross-entity relationships or complex JOINs are central to the system.

## 4. Wide-Column: Designing Tables from Queries and Partition Keys

### 4.1. Do Not Confuse with Columnar Analytical Databases

The **wide-column** family such as **Apache Cassandra** is commonly used for write-heavy workloads distributed across many nodes. Cassandra represents data as tables with a primary key consisting of:

- **Partition key:** determines which rows belong to the same partition and where data is distributed.
- **Clustering columns:** determine the sort order of rows **inside** a partition.

The name “wide-column” is **not synonymous** with columnar analytical databases like ClickHouse or formats like Parquet. Cassandra focuses on partition-key access paths and ordered rows within a partition.

Suppose we need to display the 100 most recent events for each device on each day. Design a table directly around that question:

```sql
CREATE TABLE events_by_device_day (
    tenant_id text,
    device_id text,
    event_day date,
    event_time timestamp,
    event_id timeuuid,
    event_type text,
    PRIMARY KEY (
        (tenant_id, device_id, event_day),
        event_time,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    event_time DESC,
    event_id DESC
);
```

When `tenant_id`, `device_id`, and `event_day` are known, the system reads a single partition and fetches the latest events in the pre-designed order:

```sql
SELECT event_time, event_type
FROM events_by_device_day
WHERE tenant_id = 't1'
  AND device_id = 'd7'
  AND event_day = '2026-11-29'
LIMIT 100;
```

Do not treat this table like a general SQL table to filter arbitrarily by `event_type` across the entire cluster. To serve a different query pattern, you may need an additional query-specific table and accept controlled data duplication.

### 4.2. Java Example with Cassandra

Example using **DataStax/Apache Cassandra Java Driver 4.x**; the session receives connection and keyspace configuration from the environment:

```java
try (CqlSession session = CqlSession.builder().build()) {
    PreparedStatement statement = session.prepare(
        "SELECT event_time, event_type " +
        "FROM shop.events_by_device_day " +
        "WHERE tenant_id = ? AND device_id = ? " +
        "AND event_day = ? LIMIT ?"
    );

    BoundStatement query = statement.bind(
        "t1", "d7", LocalDate.parse("2026-11-29"), 100
    );

    for (Row row : session.execute(query)) {
        Instant when = row.getInstant("event_time");
        String type = row.getString("event_type");
        System.out.println(when + " " + type);
    }
}
```

**Architectural notes:**

- Choose a partition key that distributes well to avoid **hot partitions**, while bounding partition size (e.g., splitting by day).
- Data is commonly **denormalized** into tables serving individual queries. The application is responsible for writing and updating multiple logical copies.
- Cassandra offers **tunable consistency**: read/write levels like `ONE` or `QUORUM` are chosen based on requirements and configuration; there is no single default consistency level that fits all situations.
- Normal writes act as *upserts*; conditional operations like `IF NOT EXISTS` use a separate mechanism with different costs. TTLs and deletes can create **tombstones**, impacting queries and compaction.
- Global ordering across all partitions, multi-entity transactions, and ad-hoc filtering are requirements that must be carefully evaluated before choosing Cassandra.

## 5. Graph: Representing Relationships as First-Class Query Targets

### 5.1. Nodes, Relationships, and Query Traversal

In a **property graph** database, data consists of:

- **Node:** an entity, e.g., `User`, `Product`.
- **Relationship:** a directed and typed link, e.g., `FOLLOWS`, `VIEWED`.
- **Property:** attributes attached to nodes or relationships, e.g., `userId`, `viewedAt`.

A small graph can be represented as follows:

```mermaid
graph LR
    A["User: u1"] -->|FOLLOWS| B["User: u2"]
    B -->|FOLLOWS| C["User: u3"]
    A -->|VIEWED| P["Product: P-104"]
    C -->|VIEWED| P
```

The question “which users are followed by my friends whom I do not yet follow?” fits traversing along edges. Example **Cypher** query in Neo4j:

```cypher
MATCH (me:User {id: $userId})-[:FOLLOWS]->(friend:User)
      -[:FOLLOWS]->(candidate:User)
WHERE candidate <> me
  AND NOT (me)-[:FOLLOWS]->(candidate)
RETURN candidate.id AS candidateId,
       count(DISTINCT friend) AS mutualFriends
ORDER BY mutualFriends DESC
LIMIT 10;
```

This query expresses a two-hop path and counts mutual friends. For efficient query starting points, there should be a uniqueness constraint or appropriate index on `User.id`, for instance:

```cypher
CREATE CONSTRAINT user_id_unique IF NOT EXISTS
FOR (u:User) REQUIRE u.id IS UNIQUE;
```

### 5.2. Java Example with Neo4j

Example using **Neo4j Java Driver**, passing parameters into the query to avoid direct string concatenation:

```java
try (Driver driver = GraphDatabase.driver(
        neo4jUri, AuthTokens.basic(username, password))) {
    try (Session session = driver.session()) {
        List<String> followedIds = session.executeRead(tx ->
            tx.run(
                "MATCH (u:User {id: $id})-[:FOLLOWS]->(f:User) " +
                "RETURN f.id AS friendId LIMIT 20",
                Map.of("id", userId)
            ).list(record -> record.get("friendId").asString())
        );

        followedIds.forEach(System.out::println);
    }
}
```

Neo4j supports ACID transactions within its system scope. However, many relationships on a single node can make queries expensive, and scaling distributed graphs is more complex than many key-based access patterns. You should measure the number of edges traversed, traversal depth, and selectivity of starting nodes.

**Suitable** for social networks, link-based fraud detection, relationship-based authorization, knowledge graphs, pathfinding, and connection-based recommendations. **Not necessarily suitable** if the entire workload is simply reading independent records by ID.

## 6. Comparing Against Real Application Requirements

| Application Question | Family to Consider First | Reason | Things to Test |
| --- | --- | --- | --- |
| “Get session by token; auto-expire after 30 minutes?” | Key–value | Known key, needs TTL and fast access | Cache loss, eviction/expiration policy, memory capacity |
| “Find products by category, price, and custom attributes?” | Document | Attribute filtering, hierarchical data | Indexes, document size, updates |
| “Get the 100 latest events for a device on a given day?” | Wide-column | Partitioned by device/day, ordered by time | Hot partitions, write distribution, consistency level |
| “Find friend suggestions across two or three hops?” | Graph | Link traversal is central | Traversal depth, high-degree nodes, starting-node index |

The table above provides **access-pattern suggestions**, not mandatory rules. An RDBMS may handle some scenarios well; a single NoSQL system may also cover multiple query patterns. The final decision must rely on actual queries, load, latency requirements, consistency, cost, and operational capability.

### Asking the Right Questions When Choosing

1. **Read/write by what?** Single key, attributes, time-based partition, or multi-hop relationships?
2. **What is the consistent update unit?** One key, one document, one partition, or multiple related entities?
3. **In which dimension does scale grow?** Number of keys, document size, rows per partition, or edges per node?
4. **What are the consequences of data loss or stale reads?** Use that to choose durability, replication, consistency level, and recovery plan.
5. **Can the Java application and ops team support it?** Evaluate driver, connection model, performance observability, backups, migrations, and cost.

Do not deduce transaction guarantees solely from the “NoSQL” label. Redis has atomic command operations, yet its durability and transactions differ from MongoDB; MongoDB has document-level atomicity and multi-document transactions; Cassandra allows per-operation consistency levels with specific limits; Neo4j supports ACID transactions. **Always verify the concrete guarantees of the product, version, topology, and configuration in use.**

## 7. Combining Families in One Java System

An application does not have to choose only one storage type. For example:

```mermaid
flowchart LR
    App["Java application"] --> Redis["Redis\nsession, cache"]
    App --> Mongo["MongoDB\nproduct catalog"]
    App --> Cassandra["Cassandra\nactivity by device/day"]
    App --> Neo4j["Neo4j\nuser-product graph"]
```

This approach only pays off when each store solves a distinct access pattern. In return, the application must manage multiple drivers, operate multiple clusters, and handle duplicated data.

**Java implementation principles:**

- **Define repository/service boundaries by business domain.** For example, `SessionStore`, `ProductCatalogRepository`, `ActivityEventRepository`, and `RecommendationGraphRepository`; avoid letting controllers depend directly on individual driver APIs.
- **Manage connections with proper lifecycles.** Reuse clients, drivers, or sessions per library recommendations; set timeouts, bound pending requests, and close resources on application shutdown.
- **Ensure writes can be retried safely.** Losing a connection after sending a command does not mean the command was not executed. Use business IDs, conditional writes, or idempotent operations; retry only when the operation and error type permit.
- **Parameterize and bound queries.** Avoid building queries by concatenating input strings; bound result pages, graph depth, and returned record counts.
- **Handle cross-store data with explicit mechanisms.** If products are stored in MongoDB while recommendation edges are updated in Neo4j, two writes do not automatically form a single transaction. Use events, outbox, idempotent consumers, and reconciliation to accept eventual consistency where the business allows.
- **Measure performance by access pattern.** Track p95/p99 latency, timeout counts, retries, cache hit rate, partition sizes, index usage, and traversed edge counts. Test with data distributions close to production, not just a few sample records.
- **Manage schemas and migrations.** Even for “schema-flexible” document stores, Java still needs data validation, payload versioning, and handling for legacy records.

Example flow when a customer opens a product page: the API reads the cache in Redis; on a cache miss, it reads MongoDB and updates Redis with a TTL; it emits a product-view event to the event stream for Cassandra and Neo4j. Displaying product details should not depend on every analytics/recommendation system receiving the event instantaneously.

## 8. Applied Exercise

A delivery service has three APIs:

1. `GET /devices/{id}/events?day=...`: returns up to 50 latest events.
2. `GET /packages/{id}`: returns package status, recipient, and a bounded list of shipping milestones.
3. `GET /users/{id}/network`: returns contacts within two connection hops.

Sketch the data organization before choosing products:

- **API 1:** a wide-column table partitioned by device/day and sorted by time; consider splitting into smaller partitions if a single device emits too many events in one day.
- **API 2:** a document holding status and basic package info; embed bounded milestones or reference an event store if history grows unboundedly.
- **API 3:** a graph `User -[:KNOWS]-> User`, querying along a two-hop path with an index on user ID.

If you add a requirement to “look up login status by session token with TTL”, a key–value store becomes a natural candidate. For each choice, write down the **primary query, key/index, update unit, consistency requirement, and failure scenario**. Those five factors determine whether the model can serve the application.

## 9. Takeaways

- **Key–value:** think in terms of “given a known key, what do we read/write?”, especially useful for caches, sessions, TTL, and counters.
- **Document:** think in terms of “which fields belong to the same entity and are read and updated together”.
- **Wide-column:** think in terms of “which partition key the query starts from and how rows should be sorted”.
- **Graph:** think in terms of “which relationships need to be traversed and across how many hops”.
- **In Java:** the driver is only a tool; designing keys, queries, indexes, consistency, load limits, and error handling is what determines whether the solution operates sustainably.
