# Shared Clients/Sessions, Resource Lifecycles, and Thread Safety When Connecting Java to NoSQL

## 1. Opening Problem: What Should Be Shared, and When Should It Be Closed?

A Java API serves thousands of requests per second, accessing MongoDB for orders, Redis for caching, and a worker processing events from a queue. One developer writes:

```java
// Anti-pattern illustration: creating a client on every request.
public Order findOrder(String orderId) {
    MongoClient client = MongoClients.create(connectionString);
    try {
        MongoDatabase db = client.getDatabase("shop");
        // Query and map to Order...
        return loadOrder(db, orderId);
    } finally {
        client.close();
    }
}
```

Another optimizes by making everything `static`:

```java
// Another anti-pattern: sharing an active session across requests.
static MongoClient client = MongoClients.create(connectionString);
static ClientSession session = client.startSession();

// Multiple requests/threads share this same session.
```

The first approach causes **connection churn, repeated TLS/authentication handshakes, constant pool creation, and lower throughput**. The second can cause concurrent requests to **mix transaction contexts, race on cursor/session state, and hit thread-safety bugs**.

The right mindset is neither "everything must be a singleton" nor "everything must be recreated," but rather:

> **Share client objects that the library guarantees are thread-safe and designed for long lifespans; scope sessions, transactions, result cursors, and pooled connections to their unit of use; and close every resource by its rightful owner at the right time.**

Within the **Java Integration** chapter of the **NoSQL Database** module, this lesson explains how to build a resilient connection layer for MongoDB, Redis, Cassandra, DynamoDB, Neo4j, and other NoSQL drivers—especially under multithreaded load, async execution, startup/shutdown, and database failover.

## 2. Layers Commonly Lumped Together as "Connection"

A Java system may have:

```text
                Java application (one JVM)
                         |
                 Shared SDK client
                         |
               Cluster/topology metadata
                         |
              Connection pool / transport
                /        |         \
               /         |          \
           Socket A   Socket B    Socket C
               \         |          /
                \        |         /
                  NoSQL cluster

Each incoming request:
   request context
       -> session/transaction scope when needed
       -> execute command
       -> consume result/cursor
       -> release scoped resources
```

A **client** is typically an application-level configuration object managing pools, topology discovery, retries, and background I/O. A **physical connection** is a socket/transport to a node. A **logical session** is a context for a sequence of operations. A **transaction** is an engine-supported atomicity/isolation scope. A **cursor** is a result-reading handle that can hold server- or client-side resources.

There is no single Java standard forcing every NoSQL SDK to use identical names or identical thread-safety rules for these concepts.

| Object | How long should it typically live? | Safe to share across threads? | Who closes it? |
|---|---|---|---|
| `MongoClient`, `CqlSession`, `DynamoDbClient`, Neo4j `Driver` | Application/service lifetime | Usually yes, per SDK docs | Application/DI container |
| Redis Lettuce `RedisClient` | Application lifetime | Designed to be shared | Application |
| Redis Lettuce `StatefulRedisConnection` | Can be long-lived for normal commands | Most commands supported, with exceptions | Connection owner |
| Jedis `JedisPool` | Application lifetime | Pool supports concurrent borrowing | Application |
| Borrowed Jedis `Jedis` from pool | One task/borrow scope | **Do not** share arbitrarily | Task closes to return to pool |
| MongoDB `ClientSession` | One operation sequence/transaction | **No** concurrent execution on same session | Unit of work |
| Neo4j `Session` | Unit of work | **Do not** share across threads | Unit of work |
| Cursor/result stream | Duration of iterating results | Depends on API, usually not shared | Caller |
| Mutable request builder / mutable accumulator | Thread/request scope | **No** without synchronization | Owner scope |

**Note:** This table is a directional guide for common Java SDKs and does not replace the contract of your deployed version. For example, DataStax Java Driver's `CqlSession` does not share the same semantics as MongoDB's `ClientSession` even though both contain the word "Session."

## 3. Distinguish Three Kinds of "Session"

### 3.1. Session as a Long-Lived Client Connection

In Cassandra Java Driver 4.x, `CqlSession` is the application-level entry point, usually created once and **shared across threads**. It holds metadata, transport, and connection management.

### 3.2. Session as a Unit of Work

In MongoDB, `ClientSession` carries session/transaction metadata, has mutable state, and is **not meant for concurrent multi-threaded execution**. Create a session for a sequence of operations and close it afterward.

Neo4j `Session` is also a short-lived work context; `Driver` is the object designed for sharing.

### 3.3. User Security Session

An **HTTP login session**, JWT, or security principal is an authentication/authorization concern. It is not a MongoDB `ClientSession`. Never store a per-user singleton `ClientSession` or treat a database transaction as proof of user authorization.

### Naming Rule

Whenever an SDK names a class `Session`, ask:

1. Is this a **client/transport handle** or a **transaction context**?
2. Does it carry per-operation mutable state?
3. Do the docs state it is thread-safe?
4. Does the resource require `close()`?
5. Does closing it tear down sockets/pools for the whole application?

Answer only after checking the exact **SDK and version**, never by guessing from the class name.

## 4. What Thread-Safe Means — and What It Does Not Mean

A client documented as thread-safe means multiple threads may **invoke its supported APIs** without corrupting the client's internal state. It does not guarantee:

- Two writes to the same document will not contend.
- An application `read -> modify -> write` sequence becomes transactional.
- A non-idempotent command can be safely retried after a timeout.
- A single connection can be mixed across transactional, blocking, and pub/sub states.
- A cursor can be shared across multiple consumers.
- A client can be reused after `close()`.
- Accounts A and B may share credentials in every multi-tenant model.

Example:

```text
Thread 1: sharedClient.updateOne(id=K, increment +1)
Thread 2: sharedClient.updateOne(id=K, increment +1)
```

Both operations may be safe with respect to **client memory and connection framing**, while correctness of the resulting value belongs to **database atomicity and update semantics**.

Conversely, if two threads share a `ClientSession` to run transactions, `MongoClient`'s thread safety **does not transfer to the session**.

### Three-Level Rule

1. **Thread-safe client:** can be shared per the SDK contract.
2. **Operation scope:** each logical request/unit of work owns its own session and cursor.
3. **Business concurrency:** use conditional updates, unique constraints, transactions, CAS/versions, or idempotency to protect data.

These three levels address three distinct classes of risk.

## 5. Why Creating a Client Per Request Is an Anti-Pattern

An SDK client may need to:

- Initialize a connection pool.
- Resolve DNS/SRV and perform topology discovery.
- Perform TCP/TLS handshakes and authentication.
- Start background maintenance threads/timers.
- Initialize serializers, mappers, retry policies, and metrics.
- Maintain schema/shard/token/cluster metadata caches.
- Warm up transports or HTTP connection reuse.

If every request creates its own client:

```text
1,000 HTTP requests
  -> 1,000 new SDK clients
  -> each client opens transport/pool
  -> repeated handshakes and topology discovery
  -> resource churn, higher p99 latency
```

Consequences can include:

| Symptom | Common cause |
|---|---|
 `Too many open files` | Many unclosed sockets/clients |
 High latency at the start of every request | Client creation, TLS, DNS, auth |
 Many connections to a single node | Each client maintains its own pool |
 Growing heap/direct memory | Buffers, metadata, and background resources |
 Rising thread counts | Each client/transport spawns worker threads |
 Confusing pool metrics | Unexpected proliferation of pools |
 CPU/network spike on restart | Every request reconnects simultaneously |

**Using a long-lived client** enables connection reuse, cuts overhead, and lets the SDK manage topology and failover effectively.

### When Is Creating Multiple Clients Reasonable?

Yes, for example:

- Accessing **two independent clusters** with different endpoints.
- Enforcing **two credentials/security domains** that must not be mixed.
- Giving a workload separate transport/pool settings for isolation/SLO if supported.
- Running two clusters in parallel during a blue-green migration.

However, "one client per user/request" is rarely the right optimization when all requests target the same cluster and security domain.

## 6. Ownership Model: Whoever Creates Must Know Who Closes

A practical Java principle:

> **The owner of a long-lived resource is responsible for closing it; borrowers must never close it on the owner's behalf.**

Example:

```text
Application container
    owns MongoClient
        |
        +-- OrderRepository borrows MongoClient
        +-- UserRepository borrows MongoClient
        +-- BackgroundWorker borrows MongoClient

Request handler
    owns ClientSession (optional)
    owns FindIterable/MongoCursor while iterating

Application shutdown
    closes shared MongoClient ONCE
```

**Never** let a repository call `close()` on a container-shared `MongoClient` after a query. Conversely, never let a per-request cursor or session live indefinitely because the global client isn't closed yet.

### A Clear Lifecycle Contract

| Component | Creation | Closure |
|---|---|---|
| Container/app | Startup | Graceful shutdown |
| Shared client | Startup or synchronized lazy init | Shutdown |
| Per-request session | Start of unit of work | `finally` / `try-with-resources` |
| Per-request cursor | When query produces cursor | After iteration finishes or on error |
| Borrowed pool connection | When I/O is needed | Returned to pool immediately after operation |
| Transaction | When business logic needs atomic group | Commit or abort and close |
| Async task/subscription | On dispatch | Complete/cancel, cleanup callbacks |

Ownership is not merely coding style: it determines whether shutting down the application **drops in-flight requests**, whether pools leak, and who may abort a transaction.

## 7. Dependency Injection: Creating One Client for the Application

A straightforward pattern in Spring:

```java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MongoConnectionConfig {
    @Bean(destroyMethod = "close")
    public MongoClient mongoClient() {
        String uri = System.getenv("MONGODB_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException("Missing MONGODB_URI");
        }
        return MongoClients.create(uri);
    }
}
```

Repository receiving the dependency:

```java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import org.bson.Document;
import org.springframework.stereotype.Repository;

@Repository
public final class OrderRepository {
    private final MongoCollection<Document> orders;

    public OrderRepository(MongoClient client) {
        this.orders = client
            .getDatabase("shop")
            .getCollection("orders");
    }

    public Document findById(String id) {
        return orders.find(new Document("_id", id)).first();
    }
}
```

### Key Points to Understand

- The Spring container owns `MongoClient` and invokes `close()` when the context closes.
- The repository holds a reusable **collection handle**; each `find()` creates a new operation context.
- Do not store a mutable `ClientSession` in a singleton field.
- Never hardcode usernames/passwords in source code; use managed secrets/config.
- Real query paths must authenticate/authorize the tenant; this minimal example only illustrates lifecycle.
- With Spring Data MongoDB, the framework can provide `MongoTemplate`/client beans. If Spring Boot auto-configuration is active, avoid unintentionally instantiating extra clients.

### Avoid Hand-Rolled Singletons Without Shutdown

```java
// Avoid keeping a static client around with unclear ownership for closing:
static final MongoClient CLIENT =
    MongoClients.create("mongodb://example.invalid");
```

An unmanaged singleton easily leaks across tests, redeploys, or application context refreshes. **Singleton scope is useful; ownership and cleanup remain mandatory.**

## 8. MongoDB: Share `MongoClient`, Never Share `ClientSession`

With the MongoDB Java Sync Driver, the standard rules are:

- `MongoClient`: designed to be thread-safe, managing pools and cluster metadata; shared process-wide.
- `MongoDatabase`/`MongoCollection` handles: reusable across operations; configuration methods generally return handles with the requested read/write concern.
- `ClientSession`: scoped to a sequence of operations or a transaction; **never used concurrently by multiple threads**.
- `MongoCursor`: owns result-iteration resources and should be closed when done.

### Transaction Example with a Dedicated Session

```java
import com.mongodb.client.ClientSession;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import org.bson.Document;

public final class OrderService {
    private final MongoClient client;
    private final MongoCollection<Document> orders;
    private final MongoCollection<Document> ledger;

    public OrderService(MongoClient client) {
        this.client = client;
        var db = client.getDatabase("shop");
        this.orders = db.getCollection("orders");
        this.ledger = db.getCollection("requestLedger");
    }

    public void submit(String orderId, String requestId) {
        // Per invocation: do not share this session with another request.
        try (ClientSession session = client.startSession()) {
            session.withTransaction(() -> {
                var result = orders.updateOne(
                    session,
                    Filters.and(
                        Filters.eq("_id", orderId),
                        Filters.eq("state", "DRAFT")
                    ),
                    Updates.set("state", "SUBMITTED")
                );

                if (result.getMatchedCount() != 1) {
                    throw new IllegalStateException(
                        "Order missing or not DRAFT");
                }

                ledger.insertOne(
                    session,
                    new Document("_id", requestId)
                        .append("orderId", orderId)
                        .append("state", "COMMITTED")
                );

                return null;
            });
        }
    }
}
```

**This is an instructional example**: a real service must verify ownership, check the idempotency ledger **before** mutating state, handle unique indexes/retries, configure appropriate read/write concerns, and account for MongoDB's distributed transaction limits. The `withTransaction` callback may be retried by the driver on eligible transient errors; **never put non-idempotent external side effects such as sending emails, charging cards, or publishing outside events inside the callback**.

### Do Not Share a Session Across Two Transactions

```java
// Anti-pattern:
private final ClientSession sharedSession = client.startSession();

// Thread A: sharedSession.startTransaction();
// Thread B: sharedSession.startTransaction();
// Thread A: commitTransaction();
```

A session holds active transaction state. Concurrent mutation by two threads causes exceptions, mixed transaction contexts, or undefined SDK behavior. `MongoClient` thread safety does not extend to `ClientSession`.

### Do Not Run Parallel Operations on the Same Transaction/Session

```java
// Not recommended:
CompletableFuture.allOf(
    CompletableFuture.runAsync(() -> orders.updateOne(session, ...)),
    CompletableFuture.runAsync(() -> ledger.insertOne(session, ...))
).join();
```

Even if the database can handle parallel commands, the same `ClientSession`/transaction must not be used as a concurrently shared object unless explicitly supported by the driver documentation. Execute sequentially within the transaction or redesign work boundaries per contract.

## 9. MongoDB Cursors: Query Results Also Have Lifecycles

A query can return a cursor iterating over multiple batches. A cursor may hold server- and driver-side resources until exhausted or closed.

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoCursor;
import org.bson.Document;

public void processOrders(MongoCollection<Document> orders) {
    try (MongoCursor<Document> cursor = orders.find(
            new Document("state", "SUBMITTED")
        ).iterator()) {
        while (cursor.hasNext()) {
            Document order = cursor.next();
            processOne(order);
        }
    }
}
```

### Why `try-with-resources`?

- If `processOne` throws partway through, the cursor is still closed.
- Reading millions of documents can use server-side cursors/batches; do not leave them open indefinitely.
- Never let a cursor outlive a closed transaction or session.
- Never share a single mutable cursor across worker threads calling `next()` concurrently.

### Streaming Instead of Materializing Everything

```java
// Memory risk if the result set is very large:
List<Document> all = orders.find().into(new ArrayList<>());
```

For large workloads, consider keyset pagination/batching, cursors, and backpressure—while understanding query/snapshot semantics if data changes during pagination.

### Session Scope Is Not Just Java GC

A session is a logical resource that can occupy server resources; GC makes no guarantee that `close()` runs promptly. Always use `try-with-resources`/`finally` per the API.

## 10. Redis Lettuce: Connections Can Be Shared for Normal Commands, With Exceptions

Lettuce uses asynchronous transport and provides thread-safe sharing for **`RedisClient`**; a single `StatefulRedisConnection` may be shared by multiple threads for most regular commands per the SDK contract.

Example:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;

public final class RedisCache implements AutoCloseable {
    private final RedisClient client;
    private final StatefulRedisConnection<String, String> connection;

    public RedisCache(String redisUri) {
        this.client = RedisClient.create(redisUri);
        this.connection = client.connect();
    }

    public String get(String key) {
        return connection.sync().get(key);
    }

    public void put(String key, String value) {
        connection.sync().set(key, value);
    }

    @Override
    public void close() {
        connection.close();
        client.shutdown();
    }
}
```

Create `RedisCache` once at application startup and close it on shutdown; **do not create a client + connection inside every `get`**.

### Important Exceptions

Do not interpret "thread-safe connection" as "every command can be mixed on one socket":

- **`MULTI/EXEC`:** transaction state can be bound to the connection; other threads sending commands on the same connection will corrupt the intended transaction.
- **Blocking commands:** commands like `BLPOP` or connection-occupying operations stall regular traffic; use dedicated connections when needed.
- **Pub/Sub:** carries subscription state and command restrictions; use dedicated connections/patterns.
- **Long-running commands/large responses:** can cause head-of-line blocking or memory pressure.
- **Pipelining/manual flush settings:** check threading/concurrency rules for special modes.

With Lettuce, sharing one connection works well for **short commands without special connection-local state**. Use a connection pool or dedicated connections for **blocking/transactional isolation** based on workload and documentation.

### Watch the Shutdown Order

Close connections first, then shut down the application-owned `RedisClient`. Do not shut down the client while workers are still issuing commands.

## 11. Redis Jedis: Share the Pool, Borrow Clients Per Task

Jedis uses a different API model than Lettuce. In the standard `JedisPool` pattern:

- `JedisPool` is shared across threads.
- Each thread/request borrows a `Jedis` instance via `getResource()`.
- A borrowed `Jedis` **must not** be shared concurrently across threads.
- Calling `close()` on a pooled resource **returns it to the pool** rather than closing the entire pool.

```java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;

public final class JedisCache implements AutoCloseable {
    private final JedisPool pool;

    public JedisCache(String host, int port) {
        this.pool = new JedisPool(host, port);
    }

    public String get(String key) {
        try (Jedis jedis = pool.getResource()) {
            return jedis.get(key);
        }
    }

    public void set(String key, String value) {
        try (Jedis jedis = pool.getResource()) {
            jedis.set(key, value);
        }
    }

    @Override
    public void close() {
        pool.close();
    }
}
```

### Never Hold a Borrowed Resource in a Singleton

```java
// Anti-pattern: a borrowed Jedis stored in a field for multiple threads to use.
class WrongService {
    private final Jedis sharedBorrowedJedis;

    WrongService(JedisPool pool) {
        sharedBorrowedJedis = pool.getResource();
    }
}
```

This is both unsafe across threads and never returns the connection to the pool. One thread could be mid-transaction or mid-subscription while another thread sends a command.

### SDK Variants

Jedis also provides modern wrappers/APIs such as `JedisPooled` or cluster clients with different concurrency contracts. Never assume every class in Jedis follows the same rules as a `Jedis` borrowed from `JedisPool`; check the specific version and client class.

## 12. Comparing Lettuce and Jedis Sharing Behavior

| Aspect | Typical Lettuce usage | Typical Jedis pool usage |
|---|---|---|
 Shared application-level owner | `RedisClient` | `JedisPool` |
 Normal multi-threaded commands | Can use shared `StatefulRedisConnection` per docs | Each worker borrows its own `Jedis` |
 Blocking/transactional/pubsub | Dedicated connection/pool per mode | Dedicated borrow, no mixed state |
 Per-task release | No need to close shared connection per query | `try (Jedis jedis = pool.getResource())` |
 Application shutdown | Close connections, shut down client | Close pool once no borrowers remain |
 Backpressure | Control outstanding commands | Control pool waits/borrowers |

There is no "always use a singleton connection" rule for both. Each SDK's thread-safety and connection-local state model dictates the pattern.

## 13. Cassandra Java Driver: Shared `CqlSession`

DataStax/Apache Cassandra Java Driver 4.x uses `CqlSession` as the cluster entry point. Typically, **one `CqlSession` per target cluster/application** is created at startup and shared across threads.

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

public final class AccountDao {
    private final CqlSession session;
    private final PreparedStatement byId;

    public AccountDao(CqlSession session) {
        this.session = session;
        this.byId = session.prepare(
            "SELECT email FROM accounts_by_id WHERE account_id = ?"
        );
    }

    public String emailOf(String accountId) {
        Row row = session.execute(
            byId.bind(accountId)
        ).one();
        return row == null ? null : row.getString("email");
    }
}
```

Application owner:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import java.net.InetSocketAddress;

public final class CassandraRuntime implements AutoCloseable {
    private final CqlSession session;

    public CassandraRuntime() {
        session = CqlSession.builder()
            .addContactPoint(new InetSocketAddress("127.0.0.1", 9042))
            .withLocalDatacenter("dc1")
            .build();
    }

    public CqlSession session() {
        return session;
    }

    @Override
    public void close() {
        session.close();
    }
}
```

Hosts and DC names are lab illustrations. Real clusters require authentication/TLS, discovery/driver config, connection limits, and matching schemas.

### Prepared Statements Can Be Reused

`PreparedStatement` is meant to be cached and reused across repeated queries. When binding:

```java
var bound = byId.bind(accountId);
session.execute(bound);
```

Avoid mutating a shared builder or parameter object across threads. Immutable bound statements/values may be passed across threads per the driver contract, whereas **mutable builders and iterators/result paging state** must stay properly scoped.

### Async and Paging

`CqlSession.executeAsync` enables async I/O, yet having a shared session does not mean firing **unbounded concurrent requests**. Enforce concurrency bounds, timeouts, retry budgets, and paging/backpressure controls.

### Do Not Confuse `CqlSession` with MongoDB `ClientSession`

The names look similar, but their lifecycles and thread-safety guarantees are fundamentally different. This is a classic mistake when memorizing `try(session)` and applying it blindly to every NoSQL SDK.

## 14. DynamoDB Java SDK v2: Share Service Clients, Create Requests Per Call

In AWS SDK for Java v2, `DynamoDbClient` and `DynamoDbAsyncClient` are designed as **thread-safe service clients** and can be shared across the application when configured properly.

```java
import java.util.Map;
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.GetItemRequest;
import software.amazon.awssdk.services.dynamodb.model.GetItemResponse;

public final class DynamoCustomerRepository {
    private final DynamoDbClient db;

    public DynamoCustomerRepository(DynamoDbClient db) {
        this.db = db;
    }

    public GetItemResponse getCustomer(String id) {
        var key = Map.of(
            "customerId", AttributeValue.builder().s(id).build()
        );

        var request = GetItemRequest.builder()
            .tableName("Customers")
            .key(key)
            .build();

        return db.getItem(request);
    }
}
```

Application creates once:

```java
DynamoDbClient db = DynamoDbClient.builder()
    .region(Region.AP_SOUTHEAST_1)
    .build();

try {
    DynamoCustomerRepository repo =
        new DynamoCustomerRepository(db);
    repo.getCustomer("C001");
} finally {
    db.close();
}
```

**This is a lifecycle demo**, without full exception mapping, retry policies, credential/security boundaries, or tenant authorization.

### Request Objects vs Mutable Builders

SDK v2 generally produces **immutable request objects** after `build()`. Create a new request per operation, or reuse immutable values where safe per contract. Never share a **mutable builder** across threads while mutating keys/values.

### Sync vs Async Transports

A `DynamoDbAsyncClient` has its own async HTTP transport. Do not create a sync client per request and invoke it inside an async callback just to "avoid blocking the main thread." Pick the right API/HTTP client and manage concurrency, timeouts, and transport lifecycle if injected separately.

### Do Not Treat a Thread-Safe Client as Business-Logic Transaction Safety

Two threads calling `UpdateItem` concurrently are fine for SDK thread safety yet still contend on the same item. Use `ConditionExpression`/versions/`TransactWriteItems` when invariants are required, and request idempotency for unknown outcomes.

## 15. Neo4j Java Driver: Share `Driver`, Scope `Session` to a Unit of Work

Neo4j makes a clear distinction:

- `Driver`: thread-safe, relatively expensive to construct; should be shared.
- `Session`: not thread-safe, lightweight; short-lived.
- Transactions/cursors/`Result`: scoped to the session/operation; results should be consumed before closing the session per API rules.

Example:

```java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.Values;

public final class GraphCustomerService implements AutoCloseable {
    private final Driver driver;

    public GraphCustomerService(String uri, String user, String password) {
        driver = GraphDatabase.driver(
            uri, AuthTokens.basic(user, password)
        );
    }

    public String customerName(String id) {
        try (Session session = driver.session(
                SessionConfig.forDatabase("neo4j"))) {
            return session.executeRead(tx -> {
                var result = tx.run(
                    "MATCH (c:Customer {id: $id}) RETURN c.name AS name",
                    Values.parameters("id", id)
                );
                return result.single().get("name").asString();
            });
        }
    }

    @Override
    public void close() {
        driver.close();
    }
}
```

This example uses the newer `executeRead` API of the Neo4j Java Driver; method names may differ across major versions. Production code must handle missing or multiple records, validation, authorization, TLS/credentials, and retries.

### Transaction Functions May Be Retried

The driver may retry a managed transaction function on eligible transient errors. Never place non-idempotent external side effects such as charging cards or sending emails inside the callback.

### Never Pass a Single Session into a Parallel Stream

```java
// Anti-pattern:
Session session = driver.session();
ids.parallelStream().forEach(id -> {
    session.run("MATCH ..."); // shared mutable session
});
```

Each task may open its own scoped session or use proper batching; bound fan-out and close each session on completion.

## 16. Couchbase, Elasticsearch/OpenSearch, and Other SDKs

Not every SDK names its entry class `Client`.

### Couchbase Java SDK

`Cluster`/`Bucket`/`Scope`/`Collection` handles are generally designed for reuse rather than reconnecting on every request. Illustrative example:

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;

Cluster cluster = Cluster.connect(
    "couchbase://127.0.0.1", "user", "password"
);

try {
    Collection collection =
        cluster.bucket("shop").defaultCollection();
    var result = collection.get("order::1001");
    System.out.println(result.contentAsObject());
} finally {
    cluster.disconnect();
}
```

With real SDKs and Couchbase clusters, check bucket readiness, SDK configuration, timeouts, TLS, missing-key errors, and scopes. Never call `Cluster.disconnect()` after every `collection.get()`.

### Elasticsearch Java API Client

`ElasticsearchClient` is a facade paired with an `ElasticsearchTransport` and an underlying pooled HTTP client/transport. Typically, the client and transport are created and shared over the application lifecycle, while request builders and response handlers are created per call.

**Ownership matters:** if a factory creates the transport or HTTP client for multiple services, do not close it inside one repository. If the application owns the transport, close it exactly once at shutdown. API/transport classes differ among the Elasticsearch Java API Client, legacy `RestHighLevelClient`, and OpenSearch clients; never copy lifecycle assumptions from one library to another.

### Kafka Is Not a NoSQL Client, Yet Often Runs Alongside

A system may run Kafka consumers/producers for CDC/outbox. Producers, consumers, and admin clients have **their own thread-safety rules**; in particular, never assume a Kafka `Consumer` is safe to share across threads just because another database client is thread-safe.

## 17. API Contracts Matter More Than Library Names

A practical rule: before sharing object X, search the documentation for X's exact version:

- Does it state **thread-safe**, **not thread-safe**, **one per application**, **one per thread**, or **one per transaction**?
- Are builders and returned results **immutable**?
- Does it carry connection-local state such as transactions, pipelining, or subscriptions?
- Are there `close`, `shutdown`, `dispose`, or `cancel` APIs?
- Does `close` block, cancel in-flight calls, or return a resource to a pool?
- Can retry policies re-invoke callbacks?
- Does a result iterator hold a server cursor or paging token?
- Do these objects have different lifecycles across sync/async/reactive APIs?

Never "guess thread safety" from a single load test that showed no exceptions. Races may only surface during failover, callback retries, or pool pressure.

## 18. Mutable State Inside Singleton Repositories

Even when a repository holds a thread-safe client, application code itself may not be thread-safe:

```java
// Anti-pattern: mutable request state in a singleton repository.
public final class WrongCustomerRepository {
    private final StringBuilder filterBuilder = new StringBuilder();

    public String buildFilter(String customerId) {
        filterBuilder.setLength(0);
        filterBuilder.append("id=").append(customerId);
        return filterBuilder.toString();
    }
}
```

Two threads can interleave `setLength(0)` and `append`, corrupting the string.

### How to Fix It

```java
public String buildFilter(String customerId) {
    StringBuilder local = new StringBuilder();
    return local.append("id=").append(customerId).toString();
}
```

Better yet, for queries use **typed parameters/bind variables** instead of string concatenation from inputs—for example MongoDB `Filters.eq("customerId", customerId)`, Cassandra prepared statements, or Neo4j parameters.

### Data That Must Never Live in Mutable Singleton Fields

- `currentTenantId`.
- `currentUserId`.
- `currentClientSession`.
- `currentTransaction`.
- `currentCursor`.
- `lastOperationResult` when used for business decisions.
- A reusable builder whose parameters are mutated.

These values belong to **request/unit-of-work scope**. Putting them in a singleton lets request A read or write with request B's context.

## 19. A Stateless Service Is Not a Service Without Any Fields

A singleton service can hold immutable dependencies/handles:

```java
private final MongoClient client;
private final MongoCollection<Document> orders;
private final Clock clock;
```

Those are injected dependencies/configurations, not per-request business state.

A method can use local variables:

```java
public boolean updateOrder(String tenantId, String orderId) {
    var filter = Filters.and(
        Filters.eq("tenantId", tenantId),
        Filters.eq("_id", orderId)
    );
    return orders.updateOne(
        filter,
        Updates.set("state", "READY")
    ).getMatchedCount() == 1;
}
```

Local objects belong to a single invocation, avoiding Java object-level races. Still, database operations must enforce **state conditions, versions, and authorization**.

### Thread Confinement

A `ClientSession` should be **confined** to a single thread or a controlled sequential chain of async operations—never used concurrently. "Thread confinement" reduces risk, yet contractually what matters is **no disallowed concurrent access** and a clear lifecycle, even when async continuations hop threads.

## 20. Async I/O: A Thread-Safe Client Does Not Allow Infinite Concurrency

Suppose an API receives 10,000 requests and calls the database asynchronously:

```text
10,000 in-flight requests
       |
       v
Shared async client
       |
       v
Transport pools / event loops / DB capacity
```

Without bounding in-flight operations, queues and memory grow rapidly, causing p99 timeouts and retry storms.

### Basic Backpressure

Limit concurrent operations:

```java
import java.util.concurrent.Semaphore;

public final class BoundedDbInvoker {
    private final Semaphore permits = new Semaphore(100);

    public <T> T call(DbCall<T> action) throws Exception {
        permits.acquire();
        try {
            return action.run();
        } finally {
            permits.release();
        }
    }

    @FunctionalInterface
    public interface DbCall<T> {
        T run() throws Exception;
    }
}
```

**Example for blocking operations**: the permit limit of 100 is illustrative. With async APIs, the permit must be held until the **future actually completes**, not released immediately after dispatch.

### Async Semaphores Must Release on Completion

```java
// Pseudocode — semantic illustration, not a production utility.
acquirePermitAsync()
  .thenCompose(permit ->
      databaseAsyncCall()
        .whenComplete((value, error) -> permit.close())
  );
```

If the permit is released before the DB call completes, concurrency limiting is illusory. If callbacks throw or requests cancel, ensure the permit is still released exactly once.

### Never Block Event-Loop Threads

Many HTTP/Redis/Cassandra async libraries run dedicated event-loop/I/O executors. Calling `join()`, `get()`, `Thread.sleep`, or a blocking SDK on an event loop can stall the entire pipeline and cause cascading timeouts.

Distinguish:

- Async I/O completion callbacks.
- CPU-intensive transformations.
- Blocking downstream calls.

When CPU or blocking work is required, offload to an appropriate worker executor/`boundedElastic` pool per your framework instead of tying up network event loops.

## 21. Reactive Streams: Subscription, Cancellation, and Lifecycle

A reactive API may return a `Publisher` or `Flux`. Do not assume "returning a publisher means the query has finished":

```text
Build Publisher
    |
    v
Subscribe
    |
    v
Request(n) / emit batches
    |
    v
Complete / Error / Cancel
```

Connections or cursors may be held **for the entire duration of the subscription**, not merely while building the publisher.

### Common Mistakes

- Subscribing inside a repository and discarding the result/cancellation handle.
- Failing to propagate cancellation down to the query when supported by the SDK/framework.
- Constructing a publisher without subscribing and assuming the DB was updated.
- Running blocking code inside a reactive chain.
- Unbounded `flatMap` concurrency when calling the DB.
- Sharing mutable state across multiple subscriptions.
- Closing the client before active subscriptions finish.

### Cancellation Is Not Transaction Rollback

Canceling a subscriber can instruct the driver to stop fetching/iterating a cursor, yet an already-committed update **is not reversed**. If the network drops after commit before the ACK returns, the client still faces an **unknown** outcome.

### Resource Scope in Reactive APIs

For resources that must be opened and closed per subscription, use the framework's **resource ownership** operators (such as `using`/`usingWhen` where appropriate). Never open a session in a singleton constructor and bind it to every subscription.

## 22. Connection Pools: Sizing and Limits

Pools avoid opening a TCP connection per command, yet they are not free:

- Every connection consumes sockets, buffers, and server sessions.
- A pool that is too small causes **wait queues** and higher p99 latency.
- A pool that is too large consumes excessive sockets, CPU, and memory on both client and database.
- Each application instance's pool multiplies across all instances.

### Back-of-the-Envelope Total Connection Estimate

```text
App replicas: 20
Configured max connections per client to a target node: 100
Potential total connections to that node: up to 2,000
```

This is a **per-node/per-pool-style estimate**, not proof the database will definitely open 2,000 sockets; topology, lazy connection creation, per-endpoint pooling, and real traffic determine actual open sockets.

### Little's Law for Concurrency

Under steady state:

\[
L \approx \lambda W
\]

where:

- \(L\): average number of waiting/in-flight requests.
- \(\lambda\): average arrival rate (requests/second).
- \(W\): average processing time (seconds).

If a service receives 1,000 requests/s and each DB operation takes 50 ms, the approximate concurrency needed is on the order of:

\[
L \approx 1000 \times 0.05 = 50
\]

This **does not mean max pool size must literally be 50**, because of burstiness, node routing, multi-round-trip commands, thread scheduling, and tail latency. It provides a rational starting point instead of picking 1,000 connections by gut feel.

### Key Configuration Parameters

| Parameter | Effect |
|---|---|
| Max pool size | Maximum usable connections |
| Min idle / warm-up | Avoids cold latency at the cost of idle resources |
| Pool wait timeout | How long callers wait when no connection is free |
| Connection establishment timeout | Connecting to a node |
| Socket/command timeout | Waiting for I/O or operation completion |
| Max lifetime / idle timeout | Recycling aging connections |
| Keepalive | Detecting dead idle connections per transport stack |
| Retry budget | Preventing load amplification during errors |
| Max in-flight | Protecting transport and database capacity |

Config names vary by SDK. **Never reuse one timeout across every layer**, and never try to fix slow queries or hot shards merely by inflating pool size.

## 23. Measure Pool Wait and Database Execution Separately

Request latency breakdown:

```text
Request
  |
  +-- wait for connection   30 ms
  +-- network RTT           10 ms
  +-- DB execution          20 ms
  +-- decode response        5 ms
  +-- application mapping    3 ms
  |
Total ≈ 68 ms (illustrative)
```

If p99 jumps from 70 ms to 500 ms due to **pool wait**, adding an index may not solve the root cause; investigate pool saturation, long-running cursors, blocked connections, and unclosed resources.

If p99 jumps due to **DB execution**, enlarging the pool can overload the database further. Inspect execution plans, shard routing, hot keys, locks, compaction, throttling, or quotas.

### Do Not Confuse Timeout Types

- **Connect timeout:** connection was not established.
- **Pool acquire timeout:** failed to borrow a connection in time.
- **Socket read timeout:** command may have reached the server; outcome is unknown.
- **Server max execution time:** database aborted or capped an operation.
- **Business deadline:** end-to-end work exceeded its budget.

No timeout by itself proves a write did not commit.

## 24. Sessions and Transactions Under Async/Multi-Threading

Suppose a checkout request needs:

```text
1. Load order
2. Transition DRAFT -> SUBMITTED
3. Store request ledger
4. Commit transaction
```

Unit-of-work boundary:

```text
HTTP request / job
    |
    v
Acquire transaction/session scope
    |
    +-- sequential operations required by session contract
    |
    v
Commit or abort
    |
    v
Close session
```

### Things You Must Not Do

- Cache a single global session across all requests.
- Pass a session into a parallel stream.
- Close a session on thread A while thread B is still querying.
- Reuse a transaction handle after commit/abort.
- Launch an async operation and close the session before the future completes.
- Put external payment calls inside a retryable transaction callback without provider idempotency.

### One Thread Can Serve Many Sessions

"Session belongs to one thread forever" is a misconception. A thread-pool worker handles many sequential requests, each creating its own session; an async request may resume on another thread per framework behavior. What must be protected is **lifecycle and absence of disallowed concurrent access**, not permanently pinning a session to one OS thread.

## 25. Do Not Abuse `ThreadLocal` to Hold Sessions

An anti-pattern:

```java
static final ThreadLocal<ClientSession> CURRENT =
    new ThreadLocal<>();
```

In a servlet thread pool, forgetting `remove()` in `finally` lets a reused thread carry an old transaction/session into the next request.

In async/reactive flows, continuations may run on **different threads**, causing `ThreadLocal` to lose the context, or leak/mix contexts across requests.

### If the Framework Has a Transaction Context

Use the framework's official transaction/context propagation API; never assume `ThreadLocal` travels across every `CompletableFuture` or reactive chain.

### If Managing Context Manually

Pass the scope/token explicitly through designed methods or builders:

```java
void updateOrder(ClientSession session, String id) {
    // Call happens within a single controlled unit of work.
}
```

Even then, never pass the session into parallel callbacks; finish all work before closing.

## 26. Graceful Shutdown: Stop Accepting Work First, Close Clients Last

Sequence:

```text
RUNNING
   |
   v
Stop accepting new requests / jobs
   |
   v
Drain or cancel in-flight operations by policy
   |
   v
Finish/mark unknown work with durable status
   |
   v
Close sessions/cursors/borrowed connections
   |
   v
Close shared clients/transports/pools
   |
   v
TERMINATED
```

Closing the shared client immediately upon receiving a shutdown signal while hundreds of requests are still using it triggers a wave of I/O errors, timeouts, and unknown outcomes.

### Spring Bean Lifecycle

```java
@Bean(destroyMethod = "close")
MongoClient mongoClient() {
    return MongoClients.create(
        System.getenv("MONGODB_URI")
    );
}
```

The container closes the client when the application context shuts down; however, **graceful draining** must also be configured on the HTTP server, message consumers, and job schedulers to reject new arrivals first.

### An `ExecutorService` Example

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.TimeUnit;

public static void stopWorkers(ExecutorService workers)
        throws InterruptedException {
    workers.shutdown(); // do not accept new jobs

    if (!workers.awaitTermination(20, TimeUnit.SECONDS)) {
        workers.shutdownNow(); // cooperative interruption attempt
        workers.awaitTermination(5, TimeUnit.SECONDS);
    }
}
```

In production, handle `InterruptedException` per policy—typically restoring the interrupt flag after appropriate cleanup. `shutdownNow()` **does not** roll back already-committed database writes or guarantee remote work stops.

### Pending Transactions at Shutdown

If uncommitted, abort per the API. If the commit response was lost, the outcome may be **unknown**; record the `requestId`/ledger to reconcile after restart rather than blindly marking everything aborted.

## 27. Application Startup: Readiness Is More Than Constructing an Object

`MongoClients.create(...)` or a client builder may return a client object before all connections or network probes complete, depending on the SDK.

Distinguish:

- **Constructed:** the Java object exists.
- **Transport initialized:** pools/network resources are initialized.
- **Topology discovered:** the client knows cluster nodes.
- **Authentication succeeded:** credentials have been verified.
- **Ready for required operations:** required operations and consistency levels actually succeed.

### Startup Strategy

1. Create clients inside the container.
2. When needed, run a bounded-timeout readiness probe (lightweight ping/query using real credentials and region).
3. Do not advertise readiness for critical traffic until required dependencies cross their threshold.
4. If a dependency drops temporarily, liveness need not fail; readiness can stop accepting traffic per policy.
5. Avoid all instances retrying in lockstep; use backoff and jitter.

### Readiness Probes Can Create Load

Never put a heavy table-scan query inside a health check. A simple ping generally does not verify uniqueness or transaction semantics; health checks should measure **minimal serving capability** while critical business paths are monitored separately.

## 28. Retries, Failover, and Unknown Write Outcomes

A shared client may retry transient errors per SDK defaults. Yet when a client times out after sending a write:

```text
Client -> DB: INCREMENT views
DB executes and commits
Network drops ACK
Client sees TIMEOUT
```

Retrying the request can increment the counter twice. This is not a client thread-safety bug; it is **idempotency and unknown commit outcome**.

### Three Outcomes

| Status | Meaning |
|---|---|
| Known committed | Evidence exists per contract that the write committed |
| Known not committed | API/protocol guarantees no effect occurred |
| Unknown | May have committed; insufficient evidence |

When unknown, never resend a non-idempotent mutation with a **new operation ID**. Require:

- A stable `requestId`/`idempotencyKey`.
- A result ledger per logical operation.
- Conditional writes / unique guards in the same authority/transaction.
- Authoritative read verification where appropriate.
- Bounded backoff/retries.

### Retrying Transaction Callbacks

Some drivers automatically retry transaction callbacks on eligible transient failures. Callbacks must **not contain non-idempotent external side effects** such as sending emails, charging cards, or mutating an external Redis instance. Use an outbox or provider-side idempotency per business design.

### Failover and Pools

When a primary changes, the shared client refreshes topology and reconnects. Never treat a socket error as proof that "the DB wrote nothing." Classify timeouts, stale leaders, transient transaction errors, and unknown commits per SDK guarantees.

## 29. Cancellation: Canceling a Future Does Not Close Connections or Roll Back

An HTTP caller may cancel a request, a `CompletableFuture` may be canceled, or a reactive subscriber may cancel. However:

- The server may still be executing the command.
- The database may already have committed.
- A worker may continue processing from a queue.
- A result cursor may still need cleanup.
- Connections shared by other requests must not be closed abruptly.

Example:

```java
CompletableFuture<String> future =
    CompletableFuture.supplyAsync(() -> performDatabaseWrite());

future.cancel(true);
```

`CompletableFuture.cancel(true)` does not guarantee interrupting the supplier and **does not issue a rollback to the database**. Never treat it as business cancellation.

### Cancellation Boundaries

To cancel a long export job, design a job status/`CANCEL_REQUESTED` flag and worker checkpoints. To cancel a payment, use a state machine, idempotency, and compensation—never close a shared database client to "stop" one request.

## 30. Multi-Tenancy: Sharing a Client Must Never Leak Data

A client using application-level credentials may access multiple tenants. That **does not** mean a shared session/context can swap `tenantId` between requests.

Wrong:

```java
class WrongTenantRepository {
    private String currentTenantId; // shared mutable field

    void setTenant(String tenantId) {
        currentTenantId = tenantId;
    }

    // Concurrent request may use another user's tenant.
}
```

Better:

```java
public Document findOne(String tenantId, String orderId) {
    return orders.find(
        Filters.and(
            Filters.eq("tenantId", tenantId),
            Filters.eq("_id", orderId)
        )
    ).first();
}
```

**However,** `tenantId` must come from an authenticated/authorized identity; never blindly trust a URL or request-body parameter from the client. Bind the tenant in every filter/write and align indexes and partition keys accordingly.

### One Client for All Tenants or Multiple Clients?

| Model | Feasibility | Considerations |
|---|---|---|
| Shared app credential, one cluster | Single thread-safe client | Authorization must be enforced per request |
| Per-tenant credentials | May need separate clients/security scopes | Client/pool counts grow; bound them |
| Per-tenant cluster | One client per cluster | Manage caching/eviction/lifecycle at high tenant counts |
| Region-isolated per policy | Clients per region/credential | Data residency, routing, retries |

Never share a single global client if doing so crosses security or data-residency boundaries. Conversely, do not spawn a new pool for **every HTTP request** within the same security domain.

### Secrets Rotation

When credentials or TLS certificates rotate, clients/transports may need reloading or rebuilding per SDK APIs. Never close an active client before the replacement client is ready and older requests have drained. Manage pool capacity during the overlap window.

## 31. Circuit Breakers, Rate Limits, and Bulkheads

A thread-safe client can be shared across every endpoint. If one endpoint runs an expensive query, it can saturate the pool and slow down all other endpoints.

A pattern:

```text
Shared MongoClient
   |
   +-- /orders/point-lookup      fast small query
   +-- /reports/full-scan        huge streaming query
   +-- /analytics/aggregation    CPU-heavy DB query
```

Layers of protection:

- **Bulkheads:** bound concurrency per workload class.
- **Rate limits:** throttle incoming requests.
- **Circuit breakers:** stop calling a dependency exhibiting failure patterns.
- **Deadlines:** prevent cursors/connections from being held too long.
- **Query limits:** page size, max execution time, projections/filters/indexes.
- **Dedicated pool/client** for isolated workloads when evidence justifies it and the SDK supports it.

### Separating Pools Does Not Replace Backend Isolation

Two separate clients still hit the **same database** and can contend on locks, CPU, I/O, or hot partitions. Client-side bulkheads only regulate one load source; they do not fix bad shard keys or counter hotspots.

## 32. Connection Leaks and Cursor Leaks

Symptoms:

```text
Traffic stable
Connections in use:    increasing
Pool wait time:        increasing
Idle connections:      near zero
Requests completing:   decreasing
```

Possible causes:

- Forgetting to close a borrowed `Jedis`.
- Forgetting to close a `MongoCursor` or Neo4j `Session`.
- Async futures never completing while holding permits/resources.
- Long-open transactions never committed or aborted.
- Streaming results abandoned mid-way without disposal.
- Reload/shutdown sequences creating new clients without closing old ones.

### Close in `finally`

```java
Jedis jedis = pool.getResource();
try {
    return jedis.get(key);
} finally {
    jedis.close(); // return to pool even on exception
}
```

`try-with-resources` is cleaner whenever the class implements `AutoCloseable`.

### Leaks Are Not Always Unclosed Sockets

A server-side cursor, connection-local transaction, or stream subscription can pin resources even while the TCP socket remains healthy and "connected." Monitor metrics for **active sessions, cursor counts, long-running operations, and borrowed connection age**.

## 33. Comparison Table of NoSQL Java Clients

| System/SDK (common generation) | Long-lived shared object | Scoped objects to watch | Special notes |
|---|---|---|---|
| MongoDB Sync Java Driver | `MongoClient`, database/collection handles | `ClientSession`, `MongoCursor` | No parallel transactions on one session |
| Redis Lettuce | `RedisClient`; connection for normal commands per contract | Dedicated connections for transactions/blocking/pubsub | Connection-local state and Netty event loop |
| Redis Jedis + pool | `JedisPool` | Borrowed `Jedis` object | Close borrowed object to return to pool |
| Cassandra Driver 4.x | `CqlSession`, prepared statements | Result paging/iterators/builder scope | `CqlSession` **is the shared client**, unlike Mongo session |
| DynamoDB AWS SDK v2 | `DynamoDbClient`, `DynamoDbAsyncClient` | Per-call request builders/responses | HTTP transport, retries/throttling |
| Neo4j Java Driver | `Driver` | `Session`, transactions/results | Managed transaction callbacks may retry |
| Couchbase Java SDK 3.x | `Cluster`, bucket/scope/collection handles | Operations/subscriptions/result handling | Disconnect cluster on app shutdown |
| Elasticsearch Java API Client | `ElasticsearchClient`/transport | Request builders, response streams/tasks | Transport ownership and search task lifecycle |

This is a **conceptual map**, not an immutable contract across major versions. In real code, check the Javadoc for your exact SDK version and sync/async/reactive mode.

## 34. Common Anti-Patterns

| Anti-pattern | Risk | Replacement |
|---|---|---|
| Creating `MongoClient` per HTTP request | Pool/TLS overhead, connection churn | One client per app/cluster |
| `static ClientSession` for all requests | Shared mutable transaction state | Session per unit of work |
| Sharing a borrowed `Jedis` across threads | Non-thread-safe / mixed connection state | `JedisPool`, borrow per operation |
| Mixing Lettuce transactions and normal commands on one connection | Command interleaving | Dedicated transactional connection |
| Sharing one mutable request builder across threads | Corrupted params / cross-tenant leaks | Builders per operation |
| Storing `currentTenantId` in a singleton | Cross-tenant data leaks | Request-local context + authz |
| Not closing cursors/transactions | Server resources held open | `try-with-resources` / structured cleanup |
| Dispatching async and closing session immediately | Operation unfinished | Await completion before closing |
| Using `ThreadLocal` across reactive chains | Lost or mixed context | Framework context propagation |
| Blocking the event loop with `join()` | Stalled I/O, timeouts | Async composition / worker executor |
| Unbounded `flatMap` calls | Pool/DB overload | Bounded concurrency / backpressure |
| Closing client while writes are in flight | Unknown outcomes and mass errors | Drain then close |
| Retrying increment after timeout with new ID | Double counting | Idempotency ledger |
| Relying on a thread-safe client instead of conditional writes | DB races still happen | CAS / unique index / transaction |
| Blindly increasing pool size to fix p99 | Can overload the DB | Separate pool wait vs DB execution |
| New client per tenant with same credentials/cluster | Pool explosion | Cache clients per security domain |
| Sharing credentials across security boundaries | Unauthorized reads/writes | Properly scoped clients/security domains |
| Relying on GC to close resources | Leaked sockets/cursors | Deterministic lifecycle |
| Shutting down without draining queues/requests | In-flight failures | Graceful shutdown + status recovery |

## 35. Observability and Performance Measurement

### Client-Side Metrics

| Category | Suggested metrics |
|---|---|
| Connections | Active/idle/open/created/closed connections |
| Pool | Wait queue depth, acquisition latency p95/p99, timeouts |
| Operations | In-flight requests, throughput, success/error by operation |
| Retries | Retry attempts, error labels, unknown outcomes |
| Topology | Primary/leader changes, DNS discovery issues |
| Latency | Total operation p50/p95/p99 and client-side queuing |
| Resources | Client heap/direct memory, thread/event-loop utilization |
| Lifecycle | Active sessions/cursors, oldest open transaction |
| Shutdown | Drain duration, canceled/unfinished operations |

### Database-Side Metrics

- CPU, memory, disk IOPS, network per node.
- Connection count per app/client.
- Slow queries / query execution time.
- Replication lag / leader elections / resharding.
- Hot partitions/keys and throttling.
- In-progress transactions, conflicts/aborts.
- Read/write concern or consistency failures.

These names are **conceptual metrics**; map them to actual JMX/Micrometer/SDK telemetry, exporters, and database metrics rather than assuming identical literal names.

### Tracing a Request

```text
traceId=TR-101
  HTTP handler .......................... 180ms
    pool acquire ........................  60ms
    DB command ..........................  90ms
    deserialization .....................  10ms
    app mapping .........................  20ms
```

Never log passwords, connection strings containing secrets, or query payloads packed with PII. In multi-tenant metrics, avoid raw `userId` values as high-cardinality labels.

## 36. Multithreaded Testing by Scope

Thread safety cannot be proven by code inspection or a single run. A solid test suite includes:

### Test 1 — Shared Client, Concurrent Requests

Initialize one thread-safe client; 100 workers read/write **distinct keys** with separate operation contexts. Monitor exceptions, pool waits, and leaks.

### Test 2 — Contended Same Key

100 workers increment the same counter via an atomic operator. Compare the final value against **confirmed committed** operations; then simulate lost responses/retries to see the difference between atomicity and idempotency.

### Test 3 — Unshared Sessions

Each worker uses its own session/transaction. Do not try to "test whether a shared session happens to work" and ship it after one clean run; an SDK declaring **not thread-safe** is a contract to obey.

### Test 4 — Pool Exhaustion

Set a small pool size in the lab and drive high concurrency; measure acquisition latency and behavior at deadline expiry. Verify all borrowed resources are returned when handlers throw exceptions.

### Test 5 — Cursor Early Exit

A streaming query covers 1 million records, and the worker aborts after 100. Verify the cursor/disposable closes and server resources do not grow.

### Test 6 — Async Cancellation

Cancel subscriptions/futures mid-operation; verify resource cleanup and ensure database commit outcomes are **not inferred from `Future` cancellation**.

### Test 7 — Shutdown Under Load

Drive continuous writes, trigger graceful shutdown, ensure new work is rejected, in-flight calls obey deadlines, clients close in order, and uncertain operations are logged.

### Test 8 — Failover

In the lab, trigger a leader/primary switch while the app uses a shared client; observe reconnects, driver retries, transaction errors, and idempotent outcome reconciliation.

### Test 9 — Multi-Tenant Concurrency

Send concurrent requests for two tenants. Verify no shared mutable `currentTenantId` leaks tenant A's data to tenant B.

### Test 10 — Reactive Fan-Out

Compare bounded vs unbounded concurrency; measure in-flight counts, pool waits, heap, and p99. Verify permits release across complete, error, and cancel signals.

## 37. Illustrative Java Concurrency Harness

The code below uses a repository abstraction; **it does not test a specific SDK**. Its purpose is to demonstrate driving concurrent requests through a shared repository/client while keeping each operation independent.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

interface CounterRepository {
    // Must implement an atomic or idempotent increment contract.
    void increment(String key, String operationId) throws Exception;

    long readAuthoritative(String key) throws Exception;
}

public final class SharedClientConcurrencyDemo {
    public static void exercise(CounterRepository repo) throws Exception {
        int n = 100;
        ExecutorService pool = Executors.newFixedThreadPool(20);
        CountDownLatch start = new CountDownLatch(1);
        List<Future<Void>> results = new ArrayList<>();

        try {
            for (int i = 0; i < n; i++) {
                final int index = i;
                Callable<Void> task = () -> {
                    start.await();
                    repo.increment("test:counter", "request-" + index);
                    return null;
                };
                results.add(pool.submit(task));
            }

            start.countDown();

            for (Future<Void> result : results) {
                result.get(); // propagates exceptions from worker
            }

            long value = repo.readAuthoritative("test:counter");
            System.out.println("value=" + value);
        } finally {
            pool.shutdown();
        }
    }
}
```

### Important Caveats

- `value == 100` only holds if the counter started at 0, all 100 calls succeeded, and the repository upholds the proper semantics.
- If a method throws due to a timeout after commit, `Future.get()` does not reveal the business outcome; you need status/ledger tracking.
- Never share a single `ClientSession` inside the repository implementation.
- Run fault injection in the lab covering primary failover, duplicate delivery, and pool pressure—not just the happy path.
- Never test against production data or sensitive credentials/keys.

## 38. Runbook When a Java App Hits Timeouts or Connection Leaks

### Step 1 — Scope the Failure

Determine whether one endpoint, one tenant, one shard, one node, or the whole cluster is affected. Record SDK version, pool size, and app instance count.

### Step 2 — Classify the Timeout

Is it pool acquisition, connection establishment, socket read, server execution, transaction timeout, or business deadline?

### Step 3 — Inspect Client Resources

Active/idle connections, waiters, long-lived cursors, sessions, event-loop saturation, GC pauses, in-flight futures.

### Step 4 — Inspect the Server

Slow queries, locks, hot partitions, replication lag, failover, throttling, and connection limits.

### Step 5 — Check for Anti-Patterns

Per-request client creation, missing `close()`, shared `Jedis`, singleton Mongo session, mutable builders, unbounded reactive fan-out.

### Step 6 — Shed Load Safely

Apply throttling/bulkheads, cap heavy queries, and bound retries. **Never close a shared client mid-flight to "clear the pool"** while writes are active.

### Step 7 — Handle Unknown Outcomes

On write timeouts, inspect the transaction/request ledger and idempotency keys. Never replay non-idempotent operations with a new ID.

### Step 8 — Fix and Validate

Change one configuration group at a time; compare p99, error rates, pool waits, and server metrics before and after. Use staged rollouts with checkpoints and a rollback plan.

### Step 9 — Verify Shutdown

During redeploys, confirm the app drains in-flight requests, returns borrowed connections, and closes resources by ownership.

## 39. Practice Exercises

### Exercise 1 — Find the Lifecycle Bug

A servlet calls `MongoClients.create()` inside every `doGet()` and then `close()`. Name three costs and design a Spring singleton bean replacement.

### Exercise 2 — `MongoClient` vs `ClientSession`

Why can `MongoClient` be shared across threads while one `ClientSession` must not run two transactions concurrently? Propose a scope for a unit of work.

### Exercise 3 — Cursor Leak

A query returns 100,000 documents; after 50 records, the callback throws an exception. Show how to close `MongoCursor` with `try-with-resources`.

### Exercise 4 — `JedisPool`

A singleton class holds a `JedisPool` but also stores a borrowed `Jedis` in a field. What is wrong? Refactor to borrow/return per operation.

### Exercise 5 — Lettuce Connection

One `StatefulRedisConnection` serves concurrent GET/SET operations. Later the team wants to run `MULTI/EXEC` and `BLPOP` on the same connection. Why must you check connection-local state and split connections?

### Exercise 6 — Cassandra `CqlSession`

A developer creates a `CqlSession` per request assuming `Session` is always non-thread-safe. Why is that reasoning wrong? How should its lifecycle and prepared statements be structured?

### Exercise 7 — DynamoDB Requests

Two threads share one `DynamoDbClient`, yet mutate the same `GetItemRequest.Builder`. Contrast thread safety of the client vs builder; show an immutable request per call.

### Exercise 8 — Neo4j

A singleton `Driver` has one `Session` used inside `parallelStream()`. Redesign the session scope and ensure results are consumed before closing.

### Exercise 9 — `ThreadLocal`

A servlet thread pool stores a MongoDB session in a `ThreadLocal` without calling `remove()`. Describe the bug when threads are reused. What additional danger arises with async continuations?

### Exercise 10 — Pool Sizing

An app has 20 replicas, each client configured with max 100 connections to a node. Compute the potential connection count. If the node caps connections at 1,000, what else should be considered besides lowering max pool size?

### Exercise 11 — Little's Law

A service averages 500 requests/s and DB operations take 80 ms. Estimate average concurrent operations; explain why you cannot pick max pool size from that single number alone.

### Exercise 12 — Backpressure

A reactive endpoint fires 20,000 concurrent async DB calls. Propose an in-flight limit, permit release across complete/error/cancel, and overload metrics.

### Exercise 13 — Blocking the Event Loop

A Netty callback calls `future.join()` to wait on the database. What can happen to other requests? Design proper async composition or worker offloading.

### Exercise 14 — Transaction Callback Retry

Inside `withTransaction`, code charges a payment provider and updates MongoDB. The driver retries the callback after a transient error. What is the risk? Design an outbox/ledger/provider-idempotency solution.

### Exercise 15 — Unknown Outcome

The client times out after Redis `INCR` or MongoDB `$inc`. Why is commit status unknown? Design a stable `operationId`/ledger check.

### Exercise 16 — Graceful Shutdown

During deploy, the server has 200 in-flight writes. A shutdown hook calls `mongoClient.close()` immediately. Analyze the risks and propose a drain → cleanup → close order.

### Exercise 17 — Multi-Tenant Race

A singleton repository has a `currentTenantId` field. Two requests for tenants T1 and T2 run concurrently. Trace a data-leak interleaving, then fix it with request-local context and authorization.

### Exercise 18 — Credential Rotation

An application must rotate certificates under live traffic. Design the overlap window between old and new clients, readiness, draining, and shutdown without pool explosion.

### Exercise 19 — Fault Injection

Design a lab testing concurrent queries, pool exhaustion, cursor early exit, primary failover, timeout after commit, and async cancellation. Which metrics prove clean resource cleanup?

### Exercise 20 — Architecture Review

An application uses the MongoDB Sync Driver, Lettuce, Cassandra Driver, and DynamoDB SDK. Diagram the application beans, indicating which objects are shared, which are per request, where resources close, and each engine's transaction boundary.

## 40. Pre-Deployment Checklist

1. **What is the exact SDK/version?** What do client, session, connection, and transaction mean in that library?
2. **Which objects are documented as thread-safe?** What exceptions apply for blocking/transactions/pubsub?
3. **Who owns the client and pool?** Is there a single place closing them once?
4. **Is any client created inside a request/job loop?** If so, why is it necessary?
5. **Is any session, cursor, or mutable builder held in a singleton field?**
6. **Do per-request resources use `try-with-resources`/`finally`?**
7. **Do async operations complete before closing sessions/transports?**
8. **Are any blocking operations running on event-loop threads?**
9. **Are in-flight calls bounded with backpressure?**
10. **Does pool sizing account for app replica count and endpoints?**
11. **Are pool wait, network RTT, and DB execution latency measured separately?**
12. **Which timeouts are client-side only?** Could write outcomes be unknown?
13. **Do retries preserve the same logical request ID and deduplicate?**
14. **Do driver transaction callbacks contain non-idempotent external side effects?**
15. **Is multi-tenant context strictly request-local and authorized?**
16. **Do health/readiness probes check real dependencies without heavy load?**
17. **Does shutdown stop accepting work and drain before closing clients?**
18. **Are active sessions, cursors, connections, pool waits, and p99 monitored?**
19. **Have failover, leaks, cancellation, and concurrent load been tested in a lab?**
20. **Is there a runbook for recovering unknown commits and rotating credentials/transports?**

## 41. Conclusion

Connecting Java to NoSQL is not just "open a socket and run a query." A production application using a real driver manages **thread-safe client objects, pools, topology, credentials, sessions, transactions, cursors, async tasks, and shutdown**.

Core principles:

1. **Share the right objects.** `MongoClient`, `CqlSession`, `DynamoDbClient`, Neo4j `Driver`, and similar shared SDK clients fit application lifespans; MongoDB `ClientSession`, Neo4j `Session`, borrowed `Jedis`, and cursors require narrow scopes.
2. **Never guess from class names.** `CqlSession` is not Mongo `ClientSession`; a shared Lettuce connection is not a borrowed `Jedis`.
3. **Thread-safe clients do not prevent business races.** Protect data with CAS, unique constraints, transactions, and idempotency.
4. **Resource lifecycles require clear ownership.** Initialize at startup, close per-request resources immediately, and drain before closing shared clients on shutdown.
5. **Async does not create backpressure automatically.** Bound in-flight calls, keep event loops unblocked, and hold permits until completion or cancellation.
6. **Pools should be neither too small nor too large.** Measure pool waits, topology, and DB bottlenecks rather than treating every timeout by adding connections.
7. **A timeout does not mean uncommitted.** Retrying non-idempotent writes requires request ledgers and status lookups.
8. **Tenant isolation must be enforced by the application.** Never store mutable tenant/principal state in shared repositories or share credentials across security boundaries.
9. **Test with realistic faults.** Connection leaks, cursor early exits, primary failovers, callback retries, async cancellations, and graceful shutdown expose subtle bugs early.

Before putting any connection object into a singleton, ask yourself:

> **"At what scope does the SDK guarantee this object is thread-safe? Who creates it and who closes it? Does it hold per-request session or transaction state? If 100 threads access it concurrently, or if a timeout or failover hits, will resources and write outcomes still be handled safely?"**

Answering these questions keeps a Java application on NoSQL **efficient, operable, and thread-safe**, instead of fighting elusive concurrency bugs in production.
