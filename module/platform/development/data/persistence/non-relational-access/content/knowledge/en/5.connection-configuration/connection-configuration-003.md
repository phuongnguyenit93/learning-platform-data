# Distinguishing Client, Session, Physical Connection, and Connection Pool

## 1. Problem: Why Is "Opening a Connection to NoSQL" Insufficiently Precise?

In a Java application, phrasing like "each request opens a MongoDB/Redis/Cassandra/Neo4j connection" can lead to poor design. Drivers typically have multiple layers of resources: **application-level client or driver**, **session or operation context**, **physical network connection**, and **connection pool** managing connections for reuse. Naming varies across systems; in particular, an object named `Session` does not always have the same lifecycle.

This lesson belongs to the **Connection and Configuration** section of the `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` module. When a Java application accesses the document store MongoDB, the key-value store Redis, the wide-column store Cassandra, or the graph database Neo4j, understanding these four resource layers prevents opening too many sockets, resource leaks, pool contention, timeouts, and concurrency bugs.

After studying, you should be able to:

- Distinguish **client**, **session**, **physical socket/connection**, **pool**, and a query command.
- Know which resources to create **once for the application** and which to create **per unit of work**.
- Understand why Cassandra's `CqlSession` differs from MongoDB's `ClientSession` and Neo4j's `Session`.
- Configure pools/timeouts and handle shutdown properly for a Java application.
- Recognize symptoms of pool exhaustion, session leaks, excessive redundant connections, and load-amplifying retries.

## 2. Four Concepts to Distinguish

### 2.1. Client / driver handle

A **client** is the high-level object provided by a library for the application to interact with the storage system. Depending on the driver, it may manage topology, address resolution, authentication, TLS, buffering, connection pools, I/O threads, and retry mechanisms.

Examples:

- MongoDB Sync Driver: `MongoClient`.
- Redis Lettuce: `RedisClient` (or `RedisClusterClient` in cluster mode).
- Cassandra Java Driver: `CqlSession` **is simultaneously the high-level connection-managing object**.
- Neo4j Java Driver: `Driver`.

These objects are typically **reused across many requests and threads** per the driver's thread-safety contract. Creating a new client on every HTTP call easily triggers unnecessary handshakes, new pools, new threads, and background resources.

### 2.2. Session / operation context

**Session** does not have a single uniform definition across all stores:

- In MongoDB, `ClientSession` is a **logical context** to associate operations with a server session and options for transactions, causal consistency, etc. It is not synonymous with a socket kept open for the entire session lifetime.
- In Neo4j, `Session` is a **lightweight work context** created from `Driver`, using one or more transactions and borrowing connections when needed. It typically lives for the scope of a request or a related group of operations.
- In Cassandra, `CqlSession` is a **long-lived application-level object** that integrates topology management and connection pools to nodes. Despite having "Session" in its name, it is **not** a short-lived session to create per request.
- In Redis/Lettuce, regular commands can run over `StatefulRedisConnection`; Redis does not have a generic Java transaction session equivalent to MongoDB's `ClientSession`. If you need a sequence of commands inside a `MULTI/EXEC` or blocking operations, connection ownership must be managed appropriately.

Do not confuse a driver session with a **user login session**. A login session is business data, such as a Redis key `session:abc` with a TTL; it is not a Java driver session.

### 2.3. Physical connection

A physical connection is the actual communication channel to an endpoint, usually over a **TCP socket**, optionally protected with TLS. It carries network protocol bytes and consumes resources on the client, operating system, gateway/proxy, and server. Depending on the driver, a single connection can execute multiple requests sequentially or concurrently depending on protocol and multiplexing mechanisms.

A sequence of operations does not necessarily always use the same socket; the driver may select a node, acquire a connection from the pool, release it for reuse, or reopen it after a failure. Conversely, one connection may serve multiple operations from multiple application calls if the protocol and driver permit.

### 2.4. Connection pool

A **connection pool** is a mechanism that holds and manages **a group of connections** so operations can borrow/reuse them instead of continuously establishing new connections. It controls connection count, creation, wait times, connection age/idle time, and failure handling.

A pool is **not** a single socket, nor is it automatically a single shared pool across the entire cluster: many drivers maintain pools per server/node/endpoint; a single client may manage multiple pools.

### 2.5. Relationship Between the Layers

```mermaid
flowchart TD
    A["Multiple HTTP requests / jobs"] --> B["Application services"]
    B --> C["Shared client / driver handle"]
    C --> S["Session / operation context\n(if required by driver)"]
    S --> P["Pool / connection manager"]
    P --> N1["TCP/TLS connection 1"]
    P --> N2["TCP/TLS connection 2"]
    P --> N3["TCP/TLS connection N"]
    N1 --> DB[("Database endpoint(s)")]
    N2 --> DB
    N3 --> DB
```

This diagram is a conceptual model, **not a literal object graph of every driver**. For instance, Cassandra manages pools directly inside `CqlSession`, while Lettuce can share a single `StatefulRedisConnection` across many commands without needing per-request pool borrow/return.

## 3. Quick Comparison Table Across the Four NoSQL Systems

| System / Java driver | Long-lived shared resource | Short-lived context | Connections and pools | Special notes |
| --- | --- | --- | --- | --- |
| **MongoDB Java Sync Driver** | `MongoClient` | `ClientSession` when session/transaction is needed; not required for every simple read | `MongoClient` manages pools to servers in the topology | Do not create `MongoClient` per request; do not share `ClientSession` across threads |
| **Redis Lettuce** | `RedisClient` / `RedisClusterClient` | Typically execute commands on `StatefulRedisConnection`; create separate connections when isolation is needed | Connections can multiplex many commands; pooling is **case-dependent**, not always needed | Avoid sharing a connection for blocking commands, uncoordinated `MULTI/EXEC` across threads, or unsuitable Pub/Sub |
| **Cassandra Java Driver 4.x** | `CqlSession` | `BoundStatement` and query execution; do not create `CqlSession` per request | `CqlSession` manages topology and per-node connection pools | The name `CqlSession` easily leads to misunderstanding it as short-lived |
| **Neo4j Java Driver** | `Driver` | `Session` and `Transaction`, created for specific work | `Driver` manages the connection pool; `Session` borrows connections when doing work | `Session` is not designed for concurrent shared use across threads |

**General lifecycle rule:** create the **shared client/driver** at application startup; create and close **short-lived contexts** close to the work that needs them; let the driver manage physical connections and pools per configuration.

## 4. MongoDB: `MongoClient` vs. `ClientSession`

### 4.1. Lifecycle and Path of a Query

`MongoClient` is the entry point of the Java Sync Driver. One instance is usually shared across the application, holding topology information, monitoring, connection pools, and access settings. Obtaining a `MongoDatabase` or `MongoCollection` from the client **does not mean** opening a new socket each time.

A typical query can be written as:

```java
// Created once in the application configuration layer.
MongoClient mongoClient = MongoClients.create(mongoUri);
MongoCollection<Document> products = mongoClient
        .getDatabase("shop")
        .getCollection("products");

// Requests reuse products/mongoClient:
Document product = products.find(
        Filters.eq("_id", productId)
).first();

// At application shutdown: mongoClient.close();
```

In the example, `mongoUri` comes from the environment/secret manager. `MongoClient` can be used concurrently from multiple threads per the driver API; `MongoCollection` is a namespace handle, not an exclusive socket.

### 4.2. What Is `ClientSession`?

Use `ClientSession` when you need to group operations in a logical session, especially for transactions:

```java
try (ClientSession session = mongoClient.startSession()) {
    session.withTransaction(() -> {
        products.updateOne(
            session,
            Filters.eq("_id", productId),
            Updates.set("name", newName)
        );

        auditCollection.insertOne(
            session,
            new Document("productId", productId)
                .append("action", "RENAMED")
        );
        return null;
    });
}
```

In this snippet, the transaction applies **within the MongoDB system** on a topology that meets support requirements; it does not cover Redis or Neo4j. Keep transactions short and do not call external network APIs inside the transaction callback to avoid repeating side effects if the callback is retried. Determining "committed or not" on network errors must also be handled per transaction/idempotency policy.

`ClientSession` **must not be used concurrently at random across multiple threads**. Close the session when finished. It does not necessarily lock a physical connection for the entire time it remains open when idle; connection pinning during transactions depends on the topology and driver path.

### 4.3. Pools of `MongoClient`

The MongoDB driver typically maintains a connection pool **for each server** the client interacts with. This differs from "a single pool for the entire cluster." Server selection, open connection count, pool wait, and timeouts are distinct parts of the configuration.

Illustrative configuration example (MongoDB Java Sync Driver):

```java
MongoClientSettings settings = MongoClientSettings.builder()
    .applyConnectionString(new ConnectionString(mongoUri))
    .applyToConnectionPoolSettings(pool -> pool
        .maxSize(40)
        .maxWaitTime(2, TimeUnit.SECONDS))
    .applyToSocketSettings(socket -> socket
        .connectTimeout(3, TimeUnit.SECONDS)
        .readTimeout(5, TimeUnit.SECONDS))
    .build();

MongoClient mongoClient = MongoClients.create(settings);
```

The numbers above are purely illustrative, **not a standard configuration to copy for every environment**. When sizing the pool, consider the number of application replicas, the number of endpoints the client will talk to, concurrent load, and server-side connection limits. Distinguish `maxWaitTime` waiting for an available connection from `connectTimeout` when establishing a socket and `readTimeout` when waiting on I/O. The driver also has other timeouts, such as server selection; failures in each phase should be observed separately.

## 5. Redis/Lettuce: `RedisClient` and `StatefulRedisConnection`

### 5.1. Why Doesn't Redis Always Need a Large Pool?

Lettuce provides `RedisClient` to manage shared resources and create `StatefulRedisConnection` instances. For standard Redis commands, Lettuce allows **safely sharing one connection across multiple threads per the API contract**, while processing multiple in-flight commands over that connection. Thus, creating a pool of hundreds of connections **just because there are hundreds of requests** may offer no benefit.

```java
// Initialized once:
RedisClient redisClient = RedisClient.create(redisUri);
StatefulRedisConnection<String, String> connection =
        redisClient.connect();

RedisCommands<String, String> commands = connection.sync();

// Regular requests can reuse the connection:
String cached = commands.get("product:" + productId);

// At application shutdown, close in order:
connection.close();
redisClient.shutdown();
```

`RedisClient` is not "a connection." It manages resources to create and run connections. `StatefulRedisConnection` represents a stateful communication channel with Redis; if the connection encounters an error, Lettuce can manage reconnects per configuration.

### 5.2. When Do You Need a Dedicated Connection or Pool?

Use a separate connection or pool when operations can affect the connection's state/usage scope:

- **Blocking commands** such as `BLPOP` can hold the connection in a waiting state, affecting other commands sharing the channel.
- **`MULTI/EXEC` transactions** bind a command sequence to the connection's state; multiple threads interleaving commands on the same connection can break transaction boundaries.
- **Pub/Sub** has dedicated modes and connections (Lettuce provides corresponding APIs) and should not be treated like a connection for regular GET/SET.
- **Specific load or latency profiles** may warrant multiple connections to isolate workloads; this decision should be based on measurements.

Example logical structure:

```text
RedisClient (shared)
├── normalCommandsConnection  -> standard GET/SET
├── pubSubConnection          -> appropriate SUBSCRIBE/PUBLISH workflow
└── boundedPool               -> blocking/transaction operations needing isolation
```

If using Apache Commons Pool with Lettuce, you must **borrow and return connections to the pool** per the pool's contract; calling `close()` directly on a borrowed connection and assuming it automatically returns to the pool may be wrong depending on the wrapper/pool construction. Do not default to a pool before understanding how the driver multiplexes commands.

### 5.3. Timeouts and Concurrency

Distinguish three cases: inability to connect to Redis, command timeout, and application-side bottleneck due to sending too many concurrent commands. A single connection handling many requests does not mean unlimited throughput or queue memory.

Bound the number of pending requests, set appropriate timeouts, configure reconnection, and apply **backpressure**. When Redis is only a cache, some use cases can bypass cache failures and read from the origin data store; when Redis holds login sessions or critical counters, the failure policy may be stricter.

## 6. Cassandra: `CqlSession` Is Actually a Long-Lived Client

### 6.1. Difference in Naming

In Apache Cassandra Java Driver 4.x, `CqlSession` is the object encapsulating configuration, cluster metadata, connections, and CQL execution. It is **closer to `MongoClient` or Neo4j `Driver`** than to MongoDB's `ClientSession`.

Creating a `CqlSession` on every HTTP request forces the driver to set up cluster resources and connections unnecessarily. A single shared session is designed to execute many concurrent queries.

```java
// Initialized once when the application starts:
CqlSession cqlSession = CqlSession.builder()
        .addContactPoint(new InetSocketAddress("127.0.0.1", 9042))
        .withLocalDatacenter("datacenter1")
        .withKeyspace(CqlIdentifier.fromCql("shop"))
        .build();

// Across many requests, reuse cqlSession:
PreparedStatement prepared = cqlSession.prepare(
        "SELECT product_id FROM views_by_device_day " +
        "WHERE device_id = ? AND event_day = ? LIMIT ?"
);

BoundStatement statement = prepared.bind(
        deviceId,
        LocalDate.parse("2026-11-29"),
        50
);

ResultSet result = cqlSession.execute(statement);

// When shutting down the application:
cqlSession.close();
```

The example assumes table `shop.views_by_device_day` already exists and the contact point/datacenter are valid. In a real system, settings should come from secure configuration and cluster metadata; **reuse prepared statements** across calls instead of preparing per request for the same CQL query. A `BoundStatement` should be created for each parameter set, avoiding sharing stateful objects inappropriately.

### 6.2. How Does Cassandra Manage Connections?

`CqlSession` tracks topology, selects coordinator nodes, and maintains connection pools to nodes per configuration. Therefore, one `CqlSession` can manage multiple sockets; "session" in its name **does not mean holding exactly one network connection**.

Items to configure/observe:

- Local datacenter and request load-balancing policy; avoid inadvertently sending queries cross-region.
- Connections/in-flight requests per node, queue limits, and pool behavior per driver version.
- Request timeout, per-operation consistency level, retry policy, and CQL statement idempotency.
- Hot partitions or inappropriate scan queries: adding connections **cannot fix** a flawed partition key design.

**Note on transactions:** a single `execute` call is not equivalent to a multi-table ACID transaction in an RDBMS. Consistency levels such as `LOCAL_QUORUM`, `ONE`, or `ALL` govern how many replicas respond in an operation, not how to build a transaction across MongoDB/Cassandra/Neo4j.

## 7. Neo4j: Long-Lived `Driver`, Short-Lived `Session`

### 7.1. Path of an Operation

The Neo4j Java Driver provides a reusable `Driver` and a `Session` created for a group of tasks, particularly for executing transaction functions. Sessions are lighter than Driver; creating and closing them per unit of work is typically the right pattern.

```java
// Created once:
Driver driver = GraphDatabase.driver(
        neo4jUri,
        AuthTokens.basic(username, password)
);

// Per request/unit of work:
try (Session session =
        driver.session(SessionConfig.forDatabase("neo4j"))) {
    List<String> relatedIds = session.executeRead(tx ->
        tx.run(
            "MATCH (p:Product {id: $id})-[:RELATED_TO]->(q:Product) " +
            "RETURN q.id AS relatedId LIMIT 20",
            Map.of("id", productId)
        ).list(record -> record.get("relatedId").asString())
    );

    relatedIds.forEach(System.out::println);
}

// At application shutdown:
driver.close();
```

When a query runs, the driver locates an appropriate node, borrows a connection from the pool, and executes the Bolt/TLS protocol per configuration. `Session` does not map to one fixed physical socket for every operation. **Do not share a `Session` across concurrent threads**; share the `Driver` and create separate sessions.

### 7.2. Why Does `executeRead`/`executeWrite` Differ from Manual Transaction Management?

Managed transaction functions allow the driver to apply retry logic for certain eligible errors. Because the callback may be re-executed, it should only contain operations controlled within the transaction; do not send emails, charge payments via external APIs, or emit out-of-database events directly inside the callback.

Illustrative connection pool configuration:

```java
Config neo4jConfig = Config.builder()
        .withMaxConnectionPoolSize(50)
        .withConnectionAcquisitionTimeout(3, TimeUnit.SECONDS)
        .build();

Driver driver = GraphDatabase.driver(
        neo4jUri,
        AuthTokens.basic(username, password),
        neo4jConfig
);
```

Pool limits and connection acquisition timeouts must be sized for concurrency, long queries, server limits, and application instance counts. With a routing URI, the driver may connect to multiple cluster members per routing info, so a configured pool size **does not simply equal the total connections across the entire system**.

## 8. Comparing Lifecycles via Two Java Approaches

### 8.1. Overload-Prone Approach: Instantiating Heavy Resources Inside Requests

```java
// ANTI-PATTERN: illustrative only, do not use in real applications
public Product loadProduct(String productId) {
    try (MongoClient client = MongoClients.create(mongoUri)) {
        return mapProduct(
            client.getDatabase("shop")
                  .getCollection("products")
                  .find(Filters.eq("_id", productId))
                  .first()
        );
    }
}
```

If 500 concurrent requests each create a new `MongoClient`, the application can spawn hundreds of topology monitors, pools, and newly opened connections. This increases connection latency, risks resource exhaustion, and makes database limits hard to control.

### 8.2. Better Approach: Dependency Injection, Single Lifecycle Owner

```java
public final class MongoProductRepository {
    private final MongoCollection<Document> products;

    public MongoProductRepository(MongoClient mongoClient) {
        this.products = mongoClient
                .getDatabase("shop")
                .getCollection("products");
    }

    public Optional<Document> findById(String id) {
        return Optional.ofNullable(
            products.find(Filters.eq("_id", id)).first()
        );
    }
}

// The application bootstrap layer creates MongoClient once,
// injects it into repositories, and closes it at application shutdown.
```

You can use an IoC container like Spring to create singleton beans with destroy/close hooks, or manage the lifecycle in plain Java bootstrap code. The goal is **a single owner responsible for closing the resource**, preventing every adapter from calling `close()` on a shared client.

### 8.3. Resource Ownership Within the Same Application

| Resource | Who Typically Owns It? | When Is It Typically Closed? |
| --- | --- | --- |
| Mongo `MongoClient` | Application bootstrap / DI container | Application shutdown |
| Mongo `ClientSession` | Use case or adapter executing the transaction | When the work/transaction finishes |
| Lettuce `RedisClient` | Application bootstrap | Application shutdown |
| Shared Lettuce `StatefulRedisConnection` | Redis adapter / infrastructure | Shutdown or reconfiguration |
| Pooled Redis connection | Isolated command scope | Returned to pool on completion |
| Cassandra `CqlSession` | Application bootstrap | Application shutdown |
| Neo4j `Driver` | Application bootstrap | Application shutdown |
| Neo4j `Session`/transaction | Repository/use case | After the transaction/work |
| Cursor, stream, closeable result resource | Where the resource was opened | Immediately after use, per driver API |

Do not apply a blanket `try-with-resources` rule to every object named "Session": wrapping `CqlSession` in try-with-resources *per request* breaks sharing, whereas MongoDB `ClientSession` or Neo4j `Session` must be closed after the task.

## 9. A Pool Does Not Make Queries Infinitely Fast

### 9.1. When No Idle Connection Is Available

A request may wait because the pool reached its limit, not enough connections have opened yet, the server is busy, or long queries are holding resources. Increasing max pool size sometimes reduces wait time, but it can also push more concurrent queries to the database than it can handle.

Common phases of an operation:

```mermaid
flowchart LR
    A["Request"] --> B["Acquire / select connection"]
    B --> C["Send command"]
    C --> D["Server executes"]
    D --> E["Read response"]
    E --> F["Release / reuse connection"]
```

Not every driver has the exact same per-command borrow and return step. With a Lettuce shared connection, multiple commands may travel over the same channel; with MongoDB and Neo4j, pooling plays a prominent role at the acquire step.

### 9.2. Different Types of Timeouts

| Timeout / limit | Meaning | Common Symptoms |
| --- | --- | --- |
| **Connect timeout** | Waiting to establish a socket to the endpoint | Unreachable host, network/firewall error |
| **Connection acquisition / pool wait timeout** | Waiting for an eligible connection from the pool | Full pool, connection leak, queries holding connections too long |
| **Server selection / routing timeout** | Waiting to find a node eligible to receive the command | Topology unavailable, missing primary, wrong routing |
| **Command/read/request timeout** | Time limit for the operation or I/O per driver | Slow server, expensive query, network issue |
| **Application deadline** | Overall time budget for a multi-step request | Dependencies exhausting the end-to-end budget |
| **Idle/lifetime policy** | Idle timeout or maximum connection lifetime | Too many lingering sockets, unexpected connection expiry |

Timeout names and scopes vary by driver and version. One timeout does not necessarily cover the entire lifecycle of a use case. For instance, increasing pool wait time will not fix a node selection error or a CQL query missing its partition key.

### 9.3. Estimating Connection Scale

Suppose an application has **12 replicas**, each configured with up to **40 connections to an endpoint**. If all reach the ceiling simultaneously against the same endpoint, the connections from the application to that endpoint may be approximately:

```text
12 application replicas × 40 connections/replica
= 480 connections to the endpoint
```

If the driver maintains multiple pools across multiple nodes, total application sockets can be higher. This formula only illustrates the configured ceiling at one endpoint—it **does not** guarantee the driver will open all 480 sockets or that every endpoint has an equal pool. You must also account for connections from other services, monitoring tools, background jobs, and admin tools, as well as server, proxy, and OS limits.

Increasing the pool from 40 to 100 across 12 replicas raises the per-endpoint ceiling from 480 to 1,200. If the backend is already CPU/disk saturated or lock-contended, opening more connections can worsen latency. Pool sizing should start from measuring throughput, concurrent operations, connection hold time, and infrastructure limits.

## 10. Common Design Mistakes

### 10.1. Creating Clients per Request

**Symptoms:** connection and thread counts spike under load, latency exhibits spikes, and the server sees continuous handshakes.

**Fix:** initialize clients once per appropriate configuration/tenant, inject them into adapters, and close them at shutdown. If a multi-tenant app requires distinct credentials, proactively design client lifecycles and cap client counts; never default to creating a client per request.

### 10.2. Holding Sessions/Transactions Too Long

**Symptoms:** long pool waits, transaction timeouts, hanging requests, or rising memory usage.

**Fix:** create MongoDB `ClientSession`/Neo4j `Session` close to the operation scope, keep transactions short, consume required results, and close resources in `finally` or `try-with-resources`. Avoid holding open transactions while calling external systems.

### 10.3. Mistaking `CqlSession` for a Short-Lived Session

**Symptoms:** calling `CqlSession.builder().build()` in every repository method, rising sockets to Cassandra nodes, and heavy initialization overhead.

**Fix:** create one shared `CqlSession` and close it at application shutdown; prepare recurring CQL statements once and bound concurrency.

### 10.4. Sharing Transaction Contexts Across Threads

**Symptoms:** commands from different transactions interleave, corrupted transaction state, or concurrent-access errors from the driver.

**Fix:** short-lived sessions/transactions belong to a single clear unit of work. With Lettuce, dedicate separate connections for transactions or blocking operations needing isolation; with Neo4j/MongoDB, never share short-lived sessions across threads.

### 10.5. Multi-Layer Retries Amplifying Load

**Symptoms:** driver retries, adapter retries, service retries, and API gateway retries combine to cause a surge of database requests.

**Fix:** designate which layer owns retries, cap retry counts/backoff/jitter, and budget an overall deadline. For writes, distinguish errors guaranteed not to have executed from errors that might have committed; use idempotency keys/version conditions for safe operations.

### 10.6. Enlarging Pools to Mask Query Problems

**Symptoms:** a Neo4j query traverses millions of edges, MongoDB lacks an index, or Cassandra hits a hot partition; increasing connections still leaves p99 rising.

**Fix:** inspect execution plans, indexes, partition keys, result widths, and concurrency; address the DB bottleneck before changing pool size.

## 11. Observing the System: What to Check to Verify Good Configuration?

Monitor both the **Java application** and the **database/server**:

| Category | Metric or Signal | Meaning |
| --- | --- | --- |
| Client startup | URI, DNS, TLS, authentication, cluster discovery errors | Is the application truly ready to connect? |
| Connection lifecycle | Active, newly created, closed, connection errors | Is there churn/leaking or network instability? |
| Pool | In-use/idle/waiting connections, acquire wait time | Is the pool hitting its limit and making requests wait? |
| Operation | P50/P95/P99 latency per command, timeouts, error rate | Which queries are causing latency? |
| Retry | Retry count, retried error types, total retry time | Is load being multiplied during incidents? |
| Server | CPU, memory, I/O, active queries, locks, or saturation | Is the bottleneck at the client or server? |
| NoSQL-specific | Mongo slow queries; Redis command latency; Cassandra hot partitions; Neo4j graph traversal cost | Diagnose the exact access pattern |

Not all drivers expose the same metric names or instrumentation hooks. You can use driver listeners/metrics and observability stacks like Micrometer/OpenTelemetry where appropriate. Avoid putting `userId` or `productId` in metric tags because cardinality grows unboundedly.

### 11.1. Diagnostic Scenario

An application has 8 replicas. Product read P99 from MongoDB jumps from 80 ms to 2 seconds after deploying a reporting feature.

An analysis workflow could be:

1. Separately inspect **server selection**, **pool wait**, and **command timeout** errors.
2. Correlate in-use connections and acquire time against slow queries on the server.
3. Check whether the reporting feature holds cursors/transactions open too long or performs unindexed scans.
4. If database CPU/I/O is saturated, optimize queries or offload traffic appropriately before raising pool size.
5. If the pool hits its ceiling while the database still has spare capacity, consider raising limits incrementally and re-measuring p95/p99 and connection counts across all replicas.

You cannot infer "every timeout means raise pool size"; each failure point has a different root cause.

## 12. Security and Availability

Connection lifecycles are also a security and operational surface:

- **Credentials:** obtain from a secret manager or controlled environment variables; never hard-code or log full URIs containing passwords.
- **TLS:** enable certificate/hostname verification per environment; never disable certificate validation to "fix" connection errors.
- **Least privilege:** each adapter/service uses the minimum required permissions. Redis, MongoDB, Cassandra, and Neo4j have different permission models.
- **Rotation:** plan credential and certificate rotation; determine whether clients/pools must be recreated or reconnected to pick up updates.
- **Startup readiness:** a client may instantiate before network connections actually succeed or before a node is selected. If the application must be query-ready before receiving traffic, implement a cost-bounded health check with timeouts.
- **Graceful shutdown:** stop accepting new requests/jobs, let in-flight tasks finish within a deadline, close adapter-owned sessions/connections, then close clients/drivers. Consumers must checkpoint/ACK at the right moment to avoid data loss or uncontrolled duplicate processing.
- **Intentional degradation:** temporary Redis cache failure can fall back to MongoDB depending on the use case; temporary Cassandra event-store or Neo4j graph failure requires deciding on queueing, retrying, notifying, or degrading functionality per application contract.

A passing startup health check does not guarantee connections will stay healthy; networks, topologies, and resources can change while the application runs.

## 13. Complete Design Example for a Java Service

A product service uses MongoDB as its system of record, Redis as a cache, Cassandra for recording view events, and Neo4j for reading recommendations. Proposed lifecycle architecture:

```mermaid
flowchart TB
    Boot["Application Bootstrap / DI container"]
    Boot --> MongoClient["MongoClient singleton"]
    Boot --> Lettuce["RedisClient + shared connection(s)"]
    Boot --> Cql["CqlSession singleton"]
    Boot --> Driver["Neo4j Driver singleton"]

    API["HTTP requests / background jobs"] --> App["Application services"]

    App --> MP["Mongo Product Adapter"]
    App --> RP["Redis Cache Adapter"]
    App --> CP["Cassandra Event Adapter"]
    App --> NP["Neo4j Recommendation Adapter"]

    MP --> MongoClient
    RP --> Lettuce
    CP --> Cql
    NP --> Driver

    MongoClient --> M[("MongoDB pools")]
    Lettuce --> R[("Redis channels")]
    Cql --> C[("Cassandra node pools")]
    Driver --> N[("Neo4j pool")]
```

### 13.1. Managing Lifecycles via Java Bootstrap

The snippet below illustrates creation and closing order. URIs, passwords, and specific settings must come from secure configuration; repository and service classes are application-defined.

```java
public final class DataClients implements AutoCloseable {
    private final MongoClient mongo;
    private final RedisClient redis;
    private final StatefulRedisConnection<String, String> redisConnection;
    private final CqlSession cassandra;
    private final Driver neo4j;

    public DataClients(
        MongoClient mongo,
        RedisClient redis,
        StatefulRedisConnection<String, String> redisConnection,
        CqlSession cassandra,
        Driver neo4j
    ) {
        this.mongo = mongo;
        this.redis = redis;
        this.redisConnection = redisConnection;
        this.cassandra = cassandra;
        this.neo4j = neo4j;
    }

    public MongoClient mongo() { return mongo; }
    public RedisCommands<String, String> redisCommands() {
        return redisConnection.sync();
    }
    public CqlSession cassandra() { return cassandra; }
    public Driver neo4j() { return neo4j; }

    @Override
    public void close() {
        // Simplified example: production code should handle close errors per resource.
        neo4j.close();
        cassandra.close();
        redisConnection.close();
        redis.shutdown();
        mongo.close();
    }
}
```

This snippet primarily illustrates **resource ownership**; a production implementation must handle partial initialization failures and ensure that if one `close()` throws an exception, the remaining resources still close. For example, if using Spring/Quarkus, you can delegate lifecycle management to the container instead of building a custom holder.

Controllers only call application services; repositories/adapters receive already-initialized handles via constructor injection. Never allow controllers to invoke `CqlSession.builder()` or `MongoClients.create()` per request.

### 13.2. Using Short-Lived Sessions in the Right Places

Even though clients/drivers are shared, Neo4j and MongoDB sessions can be created inside adapters per use case:

```java
// Inside the Neo4j adapter:
public List<String> related(String productId) {
    try (Session session = driver.session()) {
        return session.executeRead(tx ->
            tx.run(
                "MATCH (p:Product {id: $id})-[:RELATED_TO]->(r:Product) " +
                "RETURN r.id AS id LIMIT 20",
                Map.of("id", productId)
            ).list(record -> record.get("id").asString())
        );
    }
}

// Inside the MongoDB adapter when a transaction is needed:
public void updateWithAudit(String id, String value) {
    try (ClientSession session = mongo.startSession()) {
        session.withTransaction(() -> {
            products.updateOne(session,
                Filters.eq("_id", id),
                Updates.set("name", value));
            audits.insertOne(session,
                new Document("productId", id));
            return null;
        });
    }
}
```

These are two independent methods on two adapters; they do not run inside a single cross-database transaction. To synchronize MongoDB changes to Neo4j, a dedicated mechanism is needed (e.g., outbox + consumer) along with eventual consistency, idempotency, and replay rules.

## 14. Practice Exercises and Self-Check

### Exercise 1: Identifying Objects

Given the following declarations:

```java
MongoClient mongo = MongoClients.create(mongoUri);
ClientSession mongoSession = mongo.startSession();
RedisClient redis = RedisClient.create(redisUri);
StatefulRedisConnection<String, String> redisConn = redis.connect();
CqlSession cassandra = CqlSession.builder().build();
Driver neo4j = GraphDatabase.driver(neo4jUri, auth);
Session neo4jSession = neo4j.session();
```

Classify each variable as a **long-lived shared resource**, **short-lived context**, **stateful connection**, or **self-managed pool object**. Indicate which objects are designed for concurrent access and which must not be shared across threads.

**Suggested answer:**

- Long-lived: `mongo`, `redis`, `cassandra`, and `neo4j`.
- Short-lived: `mongoSession` and `neo4jSession`.
- `redisConn` is a stateful connection; it can be shared for regular commands per the Lettuce contract, yet should be isolated when using blocking/specialized transactions.
- `mongo`, `cassandra`, and `neo4j` manage connection pools/topology per their drivers; `redis` manages client resources, while whether multiple connections/pools are used depends on load and operation types.

### Exercise 2: Analyzing an Incident

A Java system receives 400 concurrent requests; each request executes:

```java
try (CqlSession session = CqlSession.builder().build()) {
    return session.execute(statement);
}
```

After traffic grows, the database sees many new connections and request latency rises sharply.

**Explain the design flaw and the fix.** Solution guidance: `CqlSession` is a long-lived client; creating it per request incurs topology/pool initialization and socket overhead. Create one `CqlSession` at bootstrap, reuse it across requests, prepare statements once, and bound pending queries. Continue checking partition keys, consistency levels, and server load, because sharing a session does not automatically cure every performance issue.

### Exercise 3: Choosing a Pool Policy

There are 10 Java replicas, and each replica is allowed to open up to 60 connections to a MongoDB endpoint. Estimate the ceiling on connections from the replica group to that endpoint; explain why this is not the total socket count of the entire system and does not yet prove that 60 is an appropriate pool size.

**Answer:** `10 × 60 = 600` connections as the theoretical ceiling *at the endpoint in question*. There are also other endpoints, monitoring, traffic from other applications, min/max pool settings, and driver server-selection behavior. You must measure acquisition wait times, p95/p99 latency, database load, and pool status before settling on 60.

### Exercise 4: Designing the Lifecycle

Write pseudocode or Java to:

1. Initialize a single MongoClient and a single Neo4j Driver in the application.
2. Inject them into repositories; MongoDB reads do not need `ClientSession` unless special session semantics are required.
3. For Neo4j use cases, open a `Session` in `try-with-resources` per request.
4. At shutdown, stop accepting new tasks, then close shared clients/drivers.
5. Describe how to handle Neo4j pool exhaustion and a MongoDB transaction that committed even though the client received a timeout.

The last question must distinguish **pool acquisition timeout** from **unknown write outcome**: the former requires reducing load/tuning the pool or optimizing queries; the latter requires checking idempotency/business version before retrying.

## 15. Key Takeaways

- **Long-lived clients/drivers** are the entry point and manage connection resources. Reuse `MongoClient`, `RedisClient`, `CqlSession`, and `Neo4j Driver` over the application lifecycle.
- **"Session" has no uniform meaning:** Mongo `ClientSession` and Neo4j `Session` are typically short-lived; Cassandra `CqlSession` is a long-lived client; Redis/Lettuce usually operates via `StatefulRedisConnection`.
- **Physical connections** are TCP/TLS sockets, consume resources, and can be reused. **Connection pools** manage groups of connections, often per endpoint/node; never assume one client or session always maps to one socket.
- **Lettuce does not default to needing a large pool for regular GET/SET:** a shared connection can multiplex; use isolated connections for blocking, transactions, or dedicated state scenarios.
- **Timeouts span multiple phases:** connect, server selection, pool wait, command/read, and application deadline. Diagnose the exact failure phase before raising pool sizes or timeouts.
- **Heavyweight resources belong to bootstrap; short-lived resources belong to the unit of work.** Close them in the component responsible for creating/owning them, keep transactions short, and never share non-thread-safe sessions across threads.
- **Measure before optimizing:** p95/p99 latency, pool wait, connection churn, retries, server load, and queries/indexes/partitions reveal root performance causes.
