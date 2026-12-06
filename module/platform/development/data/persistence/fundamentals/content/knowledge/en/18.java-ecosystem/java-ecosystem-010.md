# Accessing Non-Relational Stores via Their Respective APIs and Drivers

Not all data in a Java application suits JDBC and SQL statements. An e-commerce system may store product catalogs as documents, use a key–value store for caching, write high-throughput clickstreams to a wide-column store, index text for full-text search, and model complex relationships in a graph database. Each storage system provides its own **data model, API, driver, and consistency guarantees**.

This lesson belongs to the **Java Ecosystem** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. The goal is not memorizing library names, but **choosing the right way to access non-relational stores from Java**, structuring persistence boundaries, managing clients and resources, understanding transactions/isolation/durability, handling connection failures, and retrying safely. A driver only handles communication with the store; it **never makes a flawed data model or business flow correct**.

## 1. What Is a Non-Relational Store and Why Is There No Single JDBC for All Stores?

"Non-relational" (often grouped under *NoSQL*) covers storage engines that do not center on relational tables, JOINs, and standard SQL as their primary interface. It is **not** a single database category. NoSQL systems vary widely in storage layout, querying, transactions, distribution, and performance trade-offs.

| Storage Category | Technology Examples | Prominent Data / Query Unit | Typical Java API |
| --- | --- | --- | --- |
| **Document** | MongoDB | BSON/JSON-like documents, filters, aggregations, indexes | MongoDB Java Sync/Async/Reactive Streams Driver |
| **Key–value / cache** | Redis | Keys and structures: strings, hashes, sets, sorted sets, streams | Lettuce or Jedis |
| **Wide-column / partition-distributed** | Apache Cassandra | Tables queried by partition key and clustering key, CQL | Cassandra Java Driver |
| **Graph** | Neo4j | Nodes, relationships, pattern matching via Cypher | Neo4j Java Driver |
| **Search engine** | OpenSearch, Elasticsearch | Indexed documents, full-text search, aggregations | Corresponding HTTP-based Java API Client |
| **Object storage** | S3-compatible APIs | Objects by bucket/key, metadata, byte streams | AWS SDK for Java or vendor SDK |

Object storage and search engines are typically deployed **alongside** transactional databases; never assume every entry in this table is a drop-in replacement for an RDBMS.

Some NoSQL stores offer SQL-like query layers or JDBC wrappers, yet native drivers expose specialized capabilities much more cleanly: BSON filters, atomic commands, consistency levels, cursors, graph traversals, or search aggregations. Picking a JDBC wrapper purely out of familiarity can **hide critical semantics**.

**Questions to answer before choosing a driver:** which store is the *source of truth*, what shape is the data, what are the primary read/write patterns, what atomicity and latency are required, and how are disconnects after a write handled?

## 2. Tracing the Path of a Java Request

Business logic does not need direct coupling to `MongoCollection`, `RedisCommands`, `CqlSession`, or `Neo4j Driver`. Typically, separate layers cleanly:

~~~mermaid
flowchart TD
    A[HTTP Controller / Message Consumer] --> B[Application Service]
    B --> C[Domain and Repository / Port contract]
    C -. implemented by .-> D[Mongo / Redis / Cassandra / Graph Adapter]
    D --> E[Driver / Java SDK]
    E --> F[(Specialized Data Store)]
    B --> G[Transaction / Idempotency / Outbox policy]
~~~

For example, an application service simply needs `reserveIfAvailable(productId, quantity)`. A MongoDB adapter may use a conditional single-document update, a Redis adapter may use an atomic command/script as required, and a relational store may use `UPDATE ... WHERE stock >= ?`. **Identical interface semantics do not imply every backend delivers identical guarantees.** If a backend cannot achieve the atomicity or durability required by the contract, change the design rather than just swapping libraries.

Clean separation of duties:

- **Domain/application:** business invariants, authorization, idempotency, operation boundaries, and primary source-of-truth choice.
- **Repository/port:** defines inputs, outcomes, errors, consistency expectations, and the atomic unit to protect.
- **Adapter:** translates domain objects into store-specific commands; reads responses, maps driver errors, and manages sessions/cursors.
- **Driver/SDK:** connections, wire protocol, routing, pooling, serialization, timeouts, and limited retry policies.
- **Database:** enforces actual guarantees around atomicity, consistency, durability, and replication.

## 3. Selecting Libraries and Version Compatibility

Common dependency coordinates in Java projects:

| Store | Artifact Example | Integration Notes |
| --- | --- | --- |
| MongoDB | `org.mongodb:mongodb-driver-sync` | Offers distinct sync/async/reactive APIs; pick one model matching your architecture |
| Redis (Lettuce) | `io.lettuce:lettuce-core` | Supports sync, async, and reactive over Redis connections |
| Redis (Jedis) | `redis.clients:jedis` | Has its own connection/pool APIs; never mix Lettuce and Jedis patterns |
| Cassandra | `com.datastax.oss:java-driver-core` in matching 4.x line | Check active driver lineage, namespaces, and cluster compatibility |
| Neo4j | `org.neo4j.driver:neo4j-java-driver` | Works with Bolt, sessions, and transactions |
| OpenSearch | `org.opensearch.client:opensearch-java` | Client API and version must match server |
| Elasticsearch | `co.elastic.clients:elasticsearch-java` | Client is not identical to OpenSearch despite similar concepts |
| S3 | `software.amazon.awssdk:s3` | Object storage SDK, not a JDBC database driver |

These coordinates are **illustrative library identifiers**, not pinned version numbers. Use project-managed versions/BOMs and consult **driver ↔ server ↔ JDK ↔ framework** compatibility matrices before upgrading. Outdated SDKs can lack features or security patches; newer major SDKs can rename packages/APIs.

Example Gradle dependency declaration using a project version catalog:

~~~kotlin
dependencies {
    implementation(libs.mongodb.driver.sync)
    implementation(libs.lettuce.core)
    // Declare only the drivers the application actually needs.
}
~~~

This snippet **assumes** `libs.mongodb.driver.sync` and `libs.lettuce.core` are defined in your project's version catalog; they are not built-in defaults everywhere. Never pull in half a dozen drivers just because a comparison table listed them: every driver expands configuration, failure modes, and maintenance surface.

## 4. MongoDB Java Sync Driver: Querying Documents

MongoDB stores BSON documents, typically accessed via `MongoClient`, `MongoDatabase`, and `MongoCollection`. Usage pattern:

~~~java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoDatabase;
import org.bson.Document;

public class MongoBootstrap {
    public static void main(String[] args) {
        String uri = System.getenv("MONGODB_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException("Missing MONGODB_URI");
        }

        // Standalone example. In services, create client once at startup.
        try (MongoClient client = MongoClients.create(uri)) {
            MongoDatabase db = client.getDatabase("catalog");
            MongoCollection<Document> products =
                    db.getCollection("products");
            System.out.println("Collection: " +
                    products.getNamespace().getCollectionName());
        }
    }
}
~~~

`MongoClient` is built to be **reused and manage connections**. In web services, instantiate it once at the application/container level and close on shutdown — never create and close a `MongoClient` per HTTP request. The driver handles pooling, topology discovery, and socket management; recreating clients repeatedly adds unnecessary overhead.

### 4.1. Filters and Result Mapping

Suppose product documents have `_id`, `tenantId`, `name`, and `available`:

~~~json
{
  "_id": "p-42",
  "tenantId": "tenant-501",
  "name": "Office Desk",
  "available": 12
}
~~~

A repository can use filter builders instead of building JSON queries via string concatenation:

~~~java
import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Filters.gte;
import static com.mongodb.client.model.Updates.inc;

import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import java.util.Optional;
import org.bson.Document;

public final class MongoProductRepository {
    private final MongoCollection<Document> products;

    public record ProductView(String id, String name, int available) {}

    public MongoProductRepository(MongoClient client) {
        this.products = client.getDatabase("catalog")
                .getCollection("products");
    }

    public Optional<ProductView> findById(String tenantId, String id) {
        Document doc = products.find(and(
                eq("_id", id),
                eq("tenantId", tenantId))).first();
        if (doc == null) {
            return Optional.empty();
        }
        // Schema validated: available is integer, name is String.
        return Optional.of(new ProductView(
                doc.getString("_id"),
                doc.getString("name"),
                doc.getInteger("available")));
    }

    public boolean reserve(String tenantId, String id, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        UpdateResult result = products.updateOne(
                and(eq("_id", id), eq("tenantId", tenantId),
                    gte("available", quantity)),
                inc("available", -quantity));
        return result.getModifiedCount() == 1;
    }
}
~~~

`reserve()` modifies **a single document** and embeds `available >= quantity` inside the update predicate. MongoDB provides single-document atomicity, which works cleanly when the stock invariant resides in that document. This is **not** an atomic transaction spanning stock deduction and order creation in another collection.

Notes:

- If documents lack `available` with the right type, `getInteger` can fail or return unexpected `null`s; the adapter must enforce schema and mapping hygiene.
- Take `tenantId` from an **authenticated context**, never trusting an arbitrary tenant ID from unauthorized input.
- Driver calls can throw connection, timeout, auth, or write errors; `Optional.empty()` represents **not found**, never swallowing infrastructure failures.
- Writes may have driver/config-governed retry behavior; never confuse a retryable single-write command with a multi-side-effect workflow.

### 4.2. Cursors and MongoDB Transactions

`find(...).first()` suits single-document lookups. For multiple results, iterate `MongoCursor` inside `try-with-resources`:

~~~java
import com.mongodb.client.MongoCursor;

try (MongoCursor<Document> cursor = products
        .find(eq("tenantId", tenantId)).iterator()) {
    while (cursor.hasNext()) {
        Document product = cursor.next();
        processProduct(product);
    }
}
~~~

Never hold a cursor across HTTP calls or slow work; avoid scanning entire collections when pagination is needed.

MongoDB also supports **multi-document transactions** on compatible deployment topologies. When atomic cross-collection writes are needed, use proper sessions/transactions and account for write concerns, transaction retries, and operational limits. Never assume `updateOne()` creates a cross-collection transaction, and never keep transactions open for external non-DB tasks.

## 5. Redis from Java via Lettuce: Key–Value Operations

Redis offers data types and commands suited for caches, counters, stream-like queues, and fast-access structures. Java can use **Lettuce** or **Jedis**. The example below uses Lettuce; the two libraries differ in APIs and connection management.

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public final class RedisExample {
    public static void main(String[] args) {
        String uri = System.getenv("REDIS_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException("Missing REDIS_URI");
        }

        RedisClient client = RedisClient.create(uri);
        try {
            try (StatefulRedisConnection<String, String> connection =
                         client.connect()) {
                RedisCommands<String, String> redis = connection.sync();

                redis.setex("cache:product:p-42", 60, "available=12");
                String cached = redis.get("cache:product:p-42");
                Long newCount = redis.incr("metrics:product:p-42:views");

                System.out.println(cached + " / views=" + newCount);
            }
        } finally {
            client.shutdown();
        }
    }
}
~~~

This is a standalone program. In services, configure **RedisClient** and connection/pooling strategy at application scope and shut it down on exit — never create a client per request. Lettuce supports sync, async, and reactive APIs with distinct thread-safety/connection contracts; verify the contract of your chosen connection and command style before sharing across threads.

### 5.1. Atomic Commands vs. Multi-Step Operations

Redis executes single commands like `INCR` or `DECRBY` atomically on the server, yet:

~~~text
GET stock:42       -> 10
Java: stock = 10 - 1
SET stock:42 9
~~~

leaves a gap between `GET` and `SET`. Two requests both reading `10` can both write `9`, losing an update. For counters, use `INCR`/`INCRBY`; for "deduct only if sufficient" invariants, use atomic test-and-update mechanisms such as a **Lua script**, conditional commands where supported, or `WATCH` + `MULTI/EXEC` with conflict handling. Never assume merely using a Redis driver guarantees multi-step read–modify–write safety.

### 5.2. TTL, Caching, and Durability

`setex(..., 60, ...)` sets a 60-second expiration on the cache key. Cached entries can expire or be evicted under memory limits; Redis also offers RDB, AOF, and replication settings affecting durability. Therefore:

- When Redis is purely a **cache**, handle cache misses against the primary store, plan invalidation, and avoid relying on stale cache data for critical business decisions.
- When Redis is the **primary store** for some data, design backups, persistence, recovery, replication, TTL, and data-loss policies carefully; "Redis runs in memory" never implies writes automatically survive crashes.
- A successful command in Redis **cannot** commit a SQL or MongoDB transaction outside Redis.

## 6. Cassandra: Driver, CQL, and Partition-Driven Design

Apache Cassandra is a distributed store typically chosen for scalable storage and predictable query-pattern access. Unlike an RDBMS where design starts from normalized tables and JOINs, Cassandra modeling starts from **query patterns and partition keys**.

Example schema:

~~~sql
CREATE TABLE orders_by_customer (
    customer_id uuid,
    order_id uuid,
    status text,
    PRIMARY KEY (customer_id, order_id)
);
~~~

Here `customer_id` is the partition key and `order_id` is the clustering key. Querying by both aligns with the table layout, whereas ad-hoc filtering by `status` across the whole dataset will not perform well by default.

Example using the Cassandra Java Driver with an injected session:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import java.util.Optional;
import java.util.UUID;

public final class CassandraOrderStatusRepository {
    private final CqlSession session;
    private final PreparedStatement findById;

    public CassandraOrderStatusRepository(CqlSession session) {
        this.session = session;
        this.findById = session.prepare(
                "SELECT status FROM orders_by_customer " +
                "WHERE customer_id = ? AND order_id = ?");
    }

    public Optional<String> findStatus(UUID customerId, UUID orderId) {
        Row row = session.execute(
                findById.bind(customerId, orderId)).one();
        return row == null
                ? Optional.empty()
                : Optional.ofNullable(row.getString("status"));
    }
}
~~~

**Create the session once at startup for the cluster and close it on shutdown**; never open a new `CqlSession` per read. Prepared statements bind typed parameters cleanly and are reusable. If using async driver APIs, manage concurrency, timeouts, and cancellation per contract.

Key differences to remember:

- Cassandra has **per-operation tunable consistency levels** and a distributed replication model. Never infer from one successful read that every replica already holds the latest write.
- Cassandra lacks multi-row/multi-partition ACID transactions like traditional JDBC. Atomicity, batches, and **lightweight transactions (LWT)** carry specific scopes and costs; check the contract for your cluster version.
- Never slap `ALLOW FILTERING` onto queries to "fix" an unaligned access pattern. Design tables per query path and avoid oversized or hot partitions.
- CQL `BATCH` does not equal generic bulk-insert optimization and does not replace cross-partition business transactions.
- For compare-and-set, evaluate `IF` conditions and LWTs and handle rejected conditions explicitly.

## 7. Graph, Search, and Object Storage: Even Greater API Differences

### 7.1. Neo4j Java Driver

With a graph database, applications send **Cypher** queries over nodes and relationships. The Java driver typically maintains a long-lived `Driver` and opens short-lived `Session`s per unit of work; transactions can run inside transaction functions so the driver applies retry policies appropriately.

Illustrative parameterized Cypher:

~~~cypher
MATCH (u:User {id: $userId})-[:PURCHASED]->(p:Product)
RETURN p.id AS productId
LIMIT 20
~~~

Pass `$userId` through the driver's parameter API rather than concatenating user input into Cypher strings. Manage sessions, transactions, bookmarks, and consistency scope across requests; a graph database supporting transactions does not join another SQL database's transaction automatically.

### 7.2. OpenSearch / Elasticsearch Java API Client

Search engines index documents for **full-text search, filtering, ranking, and aggregation**. Java clients usually communicate over HTTP using typed builders/JSON requests and decoded responses.

Critical differences from transactional stores:

- A newly indexed document may not appear immediately in search results until a **refresh** makes it searchable.
- Indexing and searching do not carry order-system transactional guarantees.
- Reindexing and mapping changes can be major operational tasks; plan schema/index evolution explicitly.
- Never rely on potentially lagged search results to make authoritative inventory, payment, or authorization decisions.

For product search, store authoritative product records in a transactional/document store and update the search index from committed events. Synchronization pipelines may tolerate bounded lag and require reconciliation for delayed or duplicate events.

### 7.3. Object Storage via SDK

Object stores like S3 expose `put/get/list/delete` over buckets and keys via an SDK, fitting files, images, backups, and large blobs. They are **not** SQL JOIN engines or multi-row transactional stores.

Using the Java SDK requires managing streams/responses, upload durations, multipart uploads, checksums, credentials, and HTTP client lifecycles. When a database holds metadata while object storage holds bytes, **the two do not share a transaction**. To handle a succeeded upload followed by failed metadata persistence (or vice versa), use `PENDING`/`READY` states, orphan cleanup, and reconciliation.

## 8. Differences in Atomicity, Isolation, and Consistency

Never generalize that "all NoSQL is eventually consistent" or "NoSQL has no transactions." Each engine and operation has distinct guarantees.

| Store / Operation | Unit and Guarantee to Focus On | What Not to Assume |
| --- | --- | --- |
| MongoDB **single-document** update | Writes to one document are atomic at document scope | Two updates across two collections commit together automatically |
| MongoDB multi-document transaction | Transaction support on compliant deployments | Long or cross-system transactions are free |
| Redis single `INCR` command | Command executes atomically on the server | `GET` followed by `SET` forms a transaction |
| Cassandra CQL | Consistency level, partition key, LWT, and batch semantics | Every query provides RDBMS-style serializable isolation |
| Neo4j transaction | Graph DB transaction scope | Shares a transaction with another SQL/MongoDB store |
| OpenSearch / Elasticsearch indexing | Document write vs. search visibility occur at different times | Indexed writes are immediately searchable everywhere |
| S3 / object storage | Object API per provider contract | An object operation commits RDBMS metadata too |

A business example with a **quantity invariant**:

~~~text
Before: stock = 1
Request A: reserve(1)
Request B: reserve(1)
Requirement: at most one request succeeds; stock never goes negative.
~~~

In MongoDB, use `updateOne` with filter `available >= 1` and `inc(-1)` on one document. In Redis, use an atomic test-and-decrement mechanism. In Cassandra, choose an appropriate conditional write/LWT consistency model. In relational SQL, use `UPDATE stock = stock - 1 WHERE stock >= 1`. **Even behind the same `reserve` interface, how the guarantee is achieved depends on the store.**

When one use case modifies **two different stores**, the application service cannot create an ACID transaction across both with a plain `@Transactional` annotation. Design a clear source of truth, outbox, idempotency, intermediate states, compensation, and recovery flows.

## 9. Designing Keys, Indexes, and Queries Around the Data Model

In relational stores, teams think in foreign keys, JOINs, and B-tree indexes. For non-relational stores, ask store-specific questions:

| Technology | Efficient Queries Usually Depend On | Common Pitfall |
| --- | --- | --- |
| MongoDB | Filters, compound indexes, document shape, cardinality | Querying unindexed fields on huge collections |
| Redis | Key design, TTLs, data structures, memory bounds | Running `KEYS *` on large datasets to list keys |
| Cassandra | Partition keys, clustering keys, partition sizes | Querying without an access-path key, creating hot partitions |
| Graph | Appropriate labels/relationships, indexes/constraints, traversal shape | Unbounded wide traversals with huge starting sets |
| Search | Mappings, analyzers, tokenization, refresh, shards | Using full-text analyzers on identifiers requiring exact match |
| Object storage | Bucket/key prefixes, object size, paginated listing, streaming | Listing an entire bucket to locate a known key |

Example MongoDB index for reading products by tenant and custom ID:

~~~java
import static com.mongodb.client.model.Indexes.ascending;

products.createIndex(ascending("tenantId", "sku"));
~~~

If `sku` must be unique **within a tenant**, create a **unique compound index** (not an ordinary index) and check for duplicate data before adding the constraint. MongoDB already indexes `_id`; avoid creating redundant indexes that serve no real query.

Similarly, Redis `SCAN` is safer than `KEYS` for bounded iteration, yet `SCAN` lacks a point-in-time snapshot across mutations. Avoid turning key scanning into a primary business query path.

## 10. Closing Clients, Connections, Cursors, and Streams in the Right Scope

A key difference from JDBC is that **Java objects named "client" do not necessarily equate to a single pooled Connection**:

| Resource | Typical Appropriate Lifecycle |
| --- | --- |
| `MongoClient` | One/few shared instances per app; close on shutdown |
| `MongoCursor` | Short-lived; `try-with-resources` around iteration |
| `RedisClient` (Lettuce) | Shared; shut down when app stops |
| `StatefulRedisConnection` | Per connection/pool strategy and workload; close/return per contract |
| `CqlSession` | Reused across requests; close on shutdown |
| Neo4j `Driver` | Shared; close on shutdown |
| Neo4j `Session` | Short-lived; close after unit of work |
| HTTP search client / S3 SDK client | Reuse transport/pool; close on shutdown if supported |
| HTTP response body / object input stream | Close immediately after reading/processing |

A common mistake is **creating a new client per request**, spawning needless sockets/pools/network resources. Conversely, short-lived cursors or response streams get leaked until shutdown if left unclosed.

Never assume every client object is thread-safe at every API level. Long-lived clients normally support concurrent requests, while sessions, cursors, blocking ops, and transaction contexts may not be thread-safe. Always verify concurrency contracts for the **specific object type**.

## 11. Sync, Async, and Reactive: Stay Consistent with the Application

Many drivers offer multiple execution models:

| Model | Characteristics | What to Control |
| --- | --- | --- |
| **Synchronous/blocking** | Calls API and blocks the current thread for results | Thread pools, timeouts, connection pools |
| **Asynchronous** | Returns futures/callbacks, completes later | Error propagation, cancellation, concurrency caps |
| **Reactive** | Streams via publishers with backpressure | Subscriptions, cancellation, resource lifecycles, hidden blocking |

A blocking Spring MVC/JDBC app can pick the MongoDB sync driver for simplicity. A reactive WebFlux pipeline can pick a reactive driver — **never call the blocking MongoDB sync driver directly on an event loop** expecting non-blocking scalability just because the controller returns `Mono`.

Async does not solve backpressure automatically. Firing 100,000 operations into a driver without concurrency limits overwhelms pools and databases. Bound outstanding requests, timeouts, queues, retry budgets, and cleanup; ensure cursors/streams release cleanly when subscriptions cancel.

## 12. Connection Errors and Retries: Same Symptom, Different Meaning

A data-store request can fail at several stages:

1. Never connected: DNS, TLS, auth, topology discovery, pool timeout.
2. Command sent, no reply: network drop, request timeout, overloaded server.
3. Command rejected: schema/type mismatch, duplicate key, failed conditional update, permission denied.
4. Applied on server, reply lost: **operation outcome unknown** on the client side.

Classify errors before retrying:

| Error Type | Retry? | Reason |
| --- | --- | --- |
| Invalid input schema/data type | Usually no | Resending the same payload will not fix it |
| Business duplicate-key violation | Never retry blindly | Determine whether it is a replay or a true conflict |
| Connect timeout before sending | Possibly, bounded | Operation not sent yet, though verify whether driver actually transmitted |
| Timeout after send / during write reply | Only with idempotency/reconciliation | Command may already have applied |
| Transient failover/overload error | Possibly bounded with backoff/jitter | Avoid retry storms |
| Conditional update affected 0 rows | Usually a business/conflict outcome | Reload state or report unmet condition rather than retrying as a network glitch |

For example, "decrement stock by 1" is **not idempotent** if resent after the server deducted stock and lost the reply. Some drivers have retryable write features, yet never assume an **entire business workflow** executes exactly once. For order creation, payments, or business logs, design **idempotency keys**, unique constraints, and outcome lookup.

Never catch all exceptions and return `Optional.empty()`; that turns infrastructure failures into "data not found." Adapters should translate technical failures into stable port-contract exceptions while preserving causes and trace context.

## 13. Durability, Replication, and Write Acknowledgements

A write returning success **does not mean identical durability across all stores**:

- MongoDB: write concern and replication/acknowledgement levels determine write durability promises; read concern and read preference affect visibility.
- Redis: durability depends on RDB/AOF settings, sync policies, replicas, and failover; cache entries may still expire or be evicted.
- Cassandra: consistency levels, replication factors, and cluster behavior govern acknowledgements and read-after-write visibility; replication is not a full backup.
- Graph databases: inspect the specific engine's transaction commit and clustering semantics.
- Search engines: indexing confirmation and search visibility can lag apart.
- Object storage: inspect provider write/read/overwrite contracts; syncing metadata in another store is a separate workflow.

Ask the right question: **after the API returns success, what failures can happen with data still preserved?** Replication without backups still loses data from accidental deletes, application bugs, or compromised accounts. Backups, restores, and restore drills remain operational obligations.

## 14. Securing Non-Relational Store Access

NoSQL does not eliminate core persistence security requirements:

- **Authentication and least privilege:** use service-specific accounts/roles rather than admin credentials; restrict collections, key prefixes, keyspaces, indexes, and buckets appropriately.
- **TLS and server verification:** configure encrypted transport, CA/certificates, and hostname verification matching the environment. Never disable TLS checks "just to connect quickly."
- **Secret management:** load URIs/tokens/credentials from secret managers or protected env vars and rotate credentials; never hardcode secrets in source or logs.
- **Injection prevention:** use typed builders and parameterized filters/CQL/Cypher plus allowlists for dynamic field/sort names; never concatenate user input into JSON, CQL, or Cypher strings.
- **Multi-tenant isolation:** scope queries to the authenticated tenant and test read/write paths against cross-tenant leaks.
- **Data protection:** limit sensitive payload logging, enforce encryption at rest as needed, and govern backup retention and access.

A Redis key pattern like `tenant:501:user:42` is just a **naming convention**, not access control. If a service can read the entire keyspace, prefixes alone create zero security isolation between tenants.

## 15. Keeping Domain Independent with Repository/Adapter Boundaries

Example use case needing stock lookup and reservation:

~~~java
import java.util.Optional;

public record ProductId(String value) {}
public record ProductStock(ProductId id, int available) {}

public enum ReserveResult {
    RESERVED, NOT_FOUND, INSUFFICIENT_STOCK
}

public interface ProductStockPort {
    Optional<ProductStock> findById(String tenantId, ProductId id);
    ReserveResult reserveIfAvailable(
            String tenantId, ProductId id, int quantity);
}
~~~

This contract **needs refinement** if an adapter cannot distinguish missing vs. out-of-stock from a single write (e.g., 0 documents modified). An adapter could follow up with a read to classify, though state may have changed in between; document clearly that the classification is point-in-time info while atomicity applies to whether the reservation succeeded.

A MongoDB implementation can map `reserveIfAvailable` to a conditional `updateOne`. With a Redis cache, you probably **should not** implement this authoritative port on Redis if real inventory lives in SQL/MongoDB: a cache must never quietly become the source of truth merely because it responds quickly.

Adapter rules:

1. Never leak `Document`, `Row`, or driver-specific exceptions into the domain unless the contract intentionally depends on them.
2. Document the exact atomicity and consistency unit. Returning `boolean` is insufficient if the use case needs to know "persisted durably."
3. Never hide uncontrolled side-effecting retries inside adapters.
4. Enforce consistent mapping, validation, and tenant authorization across backends.
5. If a backend cannot meet business requirements, reject it or adjust the design — never pretend every NoSQL adapter is a drop-in swap.

## 16. Integration Testing Real Driver and Server Semantics

Unit tests can use fake ports to verify application service logic, yet **mocks never verify** real driver behavior, serialization, timeouts, consistency, cursors, or locks. Run critical tests against production-like backends using containers or integration environments.

| Test Area | Scenarios |
| --- | --- |
| **Connection & auth** | Bad URI, expired credentials, TLS failures, brief server outage |
| **Mapping** | Null/missing fields, BSON types, JSON schemas, enums, UUIDs, large numbers |
| **Queries/indexes** | Tenant filters, partition-key queries, pagination/scans, real index usage |
| **Concurrent writes** | Two concurrent stock deductions allow at most one winner when stock is tight |
| **Retries & uncertain writes** | Write succeeds while client loses reply; same-key retry causes no duplicate effect |
| **Resource cleanup** | Cursors/streams/sessions/connections close even on mid-flight errors |
| **Consistency** | Read-after-write, replica reads, indexing lag, TTL, and cache invalidation |
| **Durability & recovery** | Backups/restores recover data within target RPO/RTO |
| **Security** | Tenant A cannot read/write tenant B; under-privileged roles are denied |

### Realistic Contention Test

Seed a product document with `available = 1`, start two threads sharing the **client properly**, synchronize start time with a `CountDownLatch`, and have both call `reserve(..., 1)`. Verify **exactly one** succeeds and final stock is `0`, never negative. For Redis, test the atomic conditional mechanism; for Cassandra, test conditional writes/LWTs if required by the architecture.

Never rely solely on `Thread.sleep()` to "induce races," as tests become flaky. For failover or crash-recovery drills, never disrupt production data; use controlled test environments.

## 17. Observability and Operational Tuning

A multi-store service has varied resource limits and failure signatures. Monitor per **backend, operation, and outcome**, not just overall HTTP duration:

| Metric | Meaning |
| --- | --- |
| p50/p95/p99 latency per command/query | Which queries are slow and why |
| Active/pending connections, pool wait | Too many clients, pool exhaustion, or long-held connections |
| Request timeouts, error types, retry counts | Driver experiencing failover/overload or retry storms |
| Cache hit/miss and TTL distribution | Whether Redis actually lowers load and latency |
| Mongo cursor duration, scan/index usage | Whether document queries hit indexes and close cursors properly |
| Cassandra partition hotness, read/write latency | Whether data model creates hot partitions or huge partitions |
| Search indexing lag / refresh latency | Why new data is not yet searchable |
| Replica lag / consistency failures | Stale reads or unmet acknowledgement guarantees |
| Storage size, object counts, backup/restore checks | Whether data can truly be restored on failure |

Log operation names, collections/keyspaces/indexes, trace IDs, error types, and latencies appropriately; **never** log connection strings with credentials or full customer payloads. For slow commands, inspect query plans, indexes, and data models **before** blindly increasing pool sizes or retries.

## 18. Synthesis Scenario: A Polyglot E-Commerce System

Suppose a Java application has these needs:

1. Manage product attributes whose schemas vary by category.
2. Render product pages rapidly.
3. Search by name, description, and faceted filters.
4. Ingest high-volume click/view events.
5. Create orders and reserve inventory **without duplicates or negative stock**.

One **candidate architecture**:

~~~mermaid
flowchart LR
    A[Java Application] --> B[Product Repository]
    B --> C[(Document Store)]
    A --> D[Cache Adapter]
    D --> E[(Redis)]
    A --> F[Search Adapter]
    F --> G[(Search Index)]
    A --> H[Event Adapter]
    H --> I[(Wide-column Store)]
    A --> J[Order / Inventory Service]
    J --> K[(Authoritative Transactional Store)]
    K --> L[Transactional Outbox]
    L --> M[Workers updating cache / search / analytics]
~~~

This is not mandatory: a small system may need **only a single RDBMS** and run far better than maintaining five stores. When combining multiple stores:

- Pick **one source of truth** per critical dataset.
- Define the primary write path and how caches/search/replicas update post-commit.
- Publish idempotent events; consumers must tolerate duplicate or delayed delivery.
- Build reconciliation when search indexes or caches drift from the source of truth.
- Never trust potentially stale search/cache reads to confirm orders or deduct critical stock.
- Weigh operational, backup/restore, security, migration, and observability costs before adding any new backend.

## 19. Applied Exercises

**Scenario A:** An API increments product views in Redis. The developer runs `GET views`, adds 1 in Java, and runs `SET views`. Under 100 concurrent requests, the total view count undercounts.

**Question:** What is the bug, and how should Redis access be changed?

**Hint:** This is a non-atomic read–modify–write race. Use `INCR`/`INCRBY` instead of GET–SET, or use an event ingestion pipeline if counts demand high durability/auditing.

**Scenario B:** A MongoDB product document has `available = 2`. Two requests both try to reserve 2 units.

**Question:** How can you write the operation so at most one succeeds? What if an order must also be created in another collection simultaneously?

**Hint:** Use `updateOne` with `available >= 2` and `inc("available", -2)` on the document. If creating an order in another collection must be atomic, consider multi-document transactions on supported deployments with their trade-offs, or state/outbox patterns.

**Scenario C:** A team uses Cassandra to find all `status = PENDING` orders across all customers, while the table's primary key is `(customer_id, order_id)`.

**Question:** Why does querying by status fail to fit, and what should change?

**Hint:** The query does not specify the table's partition key. Design a **query-driven table**, materialized view/index where appropriate for engine and load, or use a dedicated query store rather than scanning the entire cluster.

**Scenario D:** A product was updated in the database, yet users still see the old description in search results.

**Question:** Does this necessarily mean committed data was lost?

**Hint:** No. The search index may be lagging behind events, awaiting refresh, or hitting a sync pipeline error. Check the source of truth, indexing lag, retry/outbox queues, and reconciliation.

## 20. Key Takeaways

- **Choose Java drivers matching the store model**, never assuming every NoSQL engine uses JDBC or shares identical transaction levels.
- **Reuse long-lived clients/sessions** while closing short-lived cursors, responses, and connections in scope; never create a new client per request.
- **Use typed builders and parameterized queries** to avoid concatenating user input, while managing schemas, data types, and tenant scoping.
- **Distinguish single-command/single-document atomicity from multi-step business atomicity**; update preconditions must execute where atomicity is enforced.
- **Know each backend's real consistency and durability** — especially cache TTLs, Cassandra consistency levels, MongoDB write/read concerns, and search indexing lag.
- **Retries require error classification and idempotency.** A lost reply after a write may mean the server already applied it.
- **Keep Repository contracts aligned with domain needs**; adapters translate commands and driver errors without promising guarantees the backend lacks.
- **Test against real backends and concurrent requests**, not just mocked clients.
- **Never add NoSQL purely for novelty**: every extra store multiplies security, sync, backup, monitoring, and recovery overhead.

Accessing non-relational stores from Java combines **data modeling, driver APIs, and business boundaries**. By picking the right abstractions, understanding how clients dispatch commands, and knowing how databases confirm them, applications can leverage each store's strengths while preserving persistence correctness and reliability.
