# Opening a New Client or Connection per Request

## 1. A Small Code Mistake, a Big Problem Under Load

A Java API reading a MongoDB document can work completely fine in development, yet under a few hundred concurrent requests, latency spikes and the database reports thousands of short-lived connections. Sometimes the root cause is simply that every HTTP request calls `MongoClients.create(...)`, runs the query, and then calls `close()`. With Redis, Cassandra, or Neo4j, the same pattern can repeatedly trigger handshakes, authentication, topology discovery, pool creation, warm-up, and resource teardown.

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java accesses MongoDB (document), Redis (key-value), Cassandra (wide-column), and Neo4j (graph). Although each driver's API differs, the general rule is:

> **Resources managing connections and topology typically outlive a single request; resources bound to a single operation or transaction are typically short-lived.**

This should not be misinterpreted as “open only a single TCP connection for the entire application”. One **client/driver** can manage **many connections** via pools and connect to multiple nodes. Nor should a pooled session/cursor/connection borrowed for one task be recklessly shared across threads; thread-safety depends on the exact object type.

This lesson explains the cost of the mistake, remedies per NoSQL system, lifecycle configuration in Java/Spring Boot, and how to verify improvements under load.

## 2. Distinguishing Client, Pool, Connection, Session, and Operation

| Resource | Purpose | Typically Appropriate Lifecycle | Key Caveats |
|---|---|---|---|
| Driver/client | Endpoint config, authentication, topology, NoSQL protocol | One long-lived instance per connection configuration | Usually thread-safe if confirmed by driver documentation |
| Connection pool | Reuses connections, caps concurrency | Bound to client or shared pool | Has min/max limits, acquisition timeout, metrics |
| TCP/TLS connection | Network channel to a node | Reused via pool or long-lived connection | May close due to network/server; driver recreates as needed |
| Session/transaction | Execution context, consistency, or transaction | API-dependent: some shared, some per-operation | Never infer usage across drivers merely from the word “session” |
| Cursor/result stream | Iterates a query and result batches | Single query; close when no longer needed | Can hold server/client resources if abandoned |
| Prepared statement | Pre-prepared query template for parameter binding | Reusable where supported by driver | Bound statements/parameters are created per request |

Examples of critical differences:

- `MongoClient` in the MongoDB Java Driver is designed to be shared, managing pools and topology monitoring; `ClientSession` is for transactions/specific contexts that must be managed separately.
- `JedisPool` is shared; a `Jedis` instance borrowed from the pool is used and closed/returned after the operation. With Lettuce, `RedisClient` is shared and `StatefulRedisConnection` can be shared for normal commands per the library's thread-safety rules.
- `CqlSession` in DataStax Java Driver 4 is a shared object managing connections to Cassandra; do not recreate it for every CQL query.
- `Driver` in the Neo4j Java Driver is shared; `Session` is a short-lived object, not shared across threads, typically created per unit of work.

These are differences in **resource lifecycle**, not class naming. Always check the thread-safety/lifecycle contract for the exact driver version in use.

## 3. Anti-Pattern: Instantiating Clients Inside Controllers or Repository Methods

Unsuitable example with the MongoDB Sync Driver:

```java
@GetMapping("/orders/{id}")
public String getStatus(@PathVariable String id) {
    // Wrong: every HTTP request creates its own client and pool.
    try (MongoClient client = MongoClients.create(mongoUri)) {
        Document order = client.getDatabase("orders")
            .getCollection("orders")
            .find(Filters.eq("orderId", id))
            .first();

        return order == null ? "NOT_FOUND" : order.getString("status");
    }
}
```

Because the snippet closes the client, it is **not a classic memory leak**, yet it still causes severe issues:

1. Rebuilds configuration and pools on every request.
2. Can incur DNS resolution, socket connect, TLS handshake, and authentication.
3. The driver may need to discover servers, refresh topology, or spawn background resources.
4. Immediately after the query finishes, `close()` tears down the newly created pool; the next request repeats everything.
5. Under concurrent load, many clients opening connections spike CPU, socket counts, logs, and risk hitting database connection limits.
6. Attempt counts, timeouts, and retries can climb as repeated initializations contend for resources.

An even more dangerous variant creates a client and **never closes it**:

```java
// Wrong: leaks client, pools, and background resources.
MongoClient client = MongoClients.create(mongoUri);
return client.getDatabase("orders")
    .getCollection("orders")
    .find(Filters.eq("orderId", id))
    .first();
```

Another variant stores the client in an instance field of a controller that is instantiated **fresh per request** by a custom factory. What actually matters is **object lifetime scope**; naming a variable `globalClient` does not make it a singleton.

### 3.1. Operational Symptoms

| Symptom | Possible Explanation | What to Verify |
|---|---|---|
| Database reports connection spikes proportional to RPS | Each request opens a new client or pool | Client creation logs; open sockets per PID |
| High p95/p99 despite simple queries | Connection/topology setup dominates time | Separate connection acquisition vs query execution time |
| Bursts of simultaneous TLS handshakes/auth | Connections are not reused | Client/driver pool metrics, server connection logs |
| High JVM CPU, frequent GC | Allocating many short-lived clients, buffers, threads, and objects | Allocation profiling, thread counts |
| Timeouts during traffic spikes while query plans remain good | Pool/connection startup overhead or DB connection exhaustion | Connect error rate, pool wait, and socket errors |
| Redeploys overload DB nodes | All Pods simultaneously create pools/connections | Compare startup rate, readiness, and pool warm-up |
| Increasing pool size fails to improve goodput | DB already overloaded or too many clients opened | Offered load, goodput, DB CPU/queues |

These symptoms alone are not conclusive diagnoses. Slow queries, missing indexes, network faults, and database overload can look similar; trace phase-by-phase to isolate the root cause.

## 4. Why Is Connection Cost Amplified Under Load?

A request creating a new client goes through a sequence like:

```mermaid
sequenceDiagram
    participant U as HTTP client
    participant A as Java API
    participant C as NoSQL client/driver
    participant D as Database
    U->>A: GET /orders/123
    A->>C: Create new client
    C->>D: TCP/TLS, auth, topology discovery
    D-->>C: Ready
    A->>C: Execute query
    C->>D: Read
    D-->>C: Result
    C-->>A: Return document
    A->>C: Close client/pool
    A-->>U: HTTP response
```

When a client is shared, setup/connection/topology costs are amortized across many requests; each operation borrows or reuses an established connection from the pool. The pool also reconnects when a connection breaks, so “sharing a client” **does not mean TCP connections never change**.

A hypothetical calculation:

```text
API traffic:                        300 requests/second
1 client created per request:       300 client initializations/second
Assumed initialization time:        100 ms = 0.1 seconds

Approximate concurrent initializations in flight:
300 × 0.1 = 30 simultaneous initializations
```

By Little's Law over a steady interval, `L ≈ λ × W`. The number 30 merely illustrates overlapping initialization activities under those assumptions, **not** actual connection count: each client may open multiple connections or defer socket opening until first use. If initialization slows to 500 ms during degradation, pending initializations pile up further, blocking request threads and inflating tail latency.

The metric to optimize is **goodput** (business operations completed accurately and on time), not simply reducing constructor invocations.

## 5. Ownership and Resource Lifecycle Rules

A Java application layout can be pictured as:

```mermaid
flowchart TB
    A[Application startup] --> B[DI container creates client/pool]
    B --> C[Services and repositories receive shared client]
    C --> D[Request 1: borrow connection or open short-lived session]
    C --> E[Request 2: borrow connection or open short-lived session]
    C --> F[Request N: borrow connection or open short-lived session]
    D --> G[Close cursor/session, return connection to pool]
    E --> G
    F --> G
    G --> H[Client/pool stays alive for next requests]
    H --> I[On application shutdown: close client/pool]
```

Three implementation principles:

1. **Initialize shared resources once per application instance and per connection configuration.** Spring Boot typically uses singleton beans; plain Java apps create them during bootstrap and inject them into services.
2. **Close resources borrowed for a single request or transaction.** Pooled Redis `Jedis`, Neo4j `Session`, and MongoDB cursors/sessions must be closed per driver contract.
3. **Close shared clients/pools only on application shutdown**, or during a controlled configuration reload handoff. Never call `sharedClient.close()` inside an endpoint.

In multi-tenant, multi-cluster, or multi-credential apps, you may need **multiple managed shared clients**, each tied to a valid configuration. Do not let a “singleton rule” force all tenants onto one credential, nor create clients per request. If clients must be created per tenant, use a bounded lifecycle manager/cache with eviction, quotas, and explicit cleanup.

## 6. MongoDB: Share MongoClient, Scope Queries/Cursors to Operations

### 6.1. Spring Boot Configuration

Example for the MongoDB Java Sync Driver:

```java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import java.util.Objects;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MongoConfiguration {

    @Bean(destroyMethod = "close")
    MongoClient mongoClient() {
        String uri = Objects.requireNonNull(
            System.getenv("MONGODB_URI"),
            "MONGODB_URI must be configured"
        );
        return MongoClients.create(uri);
    }
}
```

The container creates the bean once in the default application context and calls `close()` on shutdown. If Spring Boot / Spring Data MongoDB already **auto-configures a `MongoClient`**, inject the existing bean instead of creating a duplicate pool.

Repositories/services receive the client via constructor injection:

```java
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Projections.include;

import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import java.util.Optional;
import org.bson.Document;
import org.springframework.stereotype.Service;

@Service
class OrderReader {
    private final MongoCollection<Document> orders;

    OrderReader(MongoClient client) {
        this.orders = client.getDatabase("orders")
            .getCollection("orders");
    }

    Optional<String> readStatus(String orderId) {
        Document found = orders.find(eq("orderId", orderId))
            .projection(include("status"))
            .first();

        return found == null
            ? Optional.empty()
            : Optional.ofNullable(found.getString("status"));
    }
}
```

`MongoCollection` is a query-configuration handle safe to hold on the service; each read returns its own result. Never share a single `MongoCursor` or `ClientSession` across threads concurrently.

### 6.2. Cursors and Transactions Have Their Own Lifecycles

When iterating over many records:

```java
try (var cursor = orders.find(eq("status", "NEW"))
        .batchSize(100)
        .iterator()) {

    while (cursor.hasNext()) {
        Document order = cursor.next();
        processOrder(order);
    }
}
```

Closing the cursor ensures cleanup on early termination or errors. For transactions, scope `ClientSession` to the unit of work, handle `commit/abort` properly, and close it when finished. **Never hold an active transactional session as a singleton field**, as its context and lifecycle differ from `MongoClient`.

### 6.3. Pool and Topology Considerations

- The MongoDB driver can maintain pools per server in the topology; a single `MongoClient` **does not necessarily equal a single TCP connection**.
- `maxPoolSize`, `minPoolSize`, connection wait queue timeout, connect timeout, server selection timeout, and heartbeats must be tuned to the workload.
- Increasing `maxPoolSize` will not cure unindexed queries, overloaded servers, or too many parallel client instances.
- When a primary changes or the network blips, a long-lived client tracks topology and reconnects; repeatedly creating new clients makes failover recovery heavier.
- Inspect driver metrics/command monitoring, connection pool events, and wait times instead of looking only at request latency.

## 7. Redis: JedisPool Differs From Jedis and Lettuce Connections

### 7.1. Mistake: Creating Direct Jedis Connections per Request

```java
// Wrong for API load: a fresh direct connection is opened per request.
try (Jedis jedis = new Jedis(redisHost, redisPort)) {
    return jedis.get("product:" + productId);
}
```

Even though `close()` is called, sockets are continuously created and torn down. With Jedis, a common approach is keeping a shared **JedisPool** and borrowing short-lived connections.

```java
import redis.clients.jedis.JedisPool;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class RedisConfiguration {

    @Bean(destroyMethod = "close")
    JedisPool jedisPool() {
        String host = System.getenv("REDIS_HOST");
        return new JedisPool(host, 6379); // Illustrative internal environment.
    }
}
```

Each operation borrows a resource:

```java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;
import java.util.Optional;

class ProductCache {
    private final JedisPool pool;

    ProductCache(JedisPool pool) {
        this.pool = pool;
    }

    Optional<String> read(String productId) {
        try (Jedis jedis = pool.getResource()) {
            return Optional.ofNullable(
                jedis.get("product:" + productId)
            );
        } // Jedis.close() returns the connection to the pool.
    }
}
```

`JedisPool(host, 6379)` only illustrates lifecycle; it is incomplete for production if Redis requires TLS, authentication, Cluster/Sentinel, connection timeouts, or specific topologies. When using a pool, configure max total, max idle, connection borrow timeouts, validation, and pool metrics per your Jedis version.

**Never share an ordinary `Jedis` instance across threads.** The pool is the shared object; each thread/request borrows and returns a resource. Forgetting to close a borrowed `Jedis` exhausts the pool, causing other requests to wait or time out.

### 7.2. Lettuce Uses a Different Model

With Lettuce, `RedisClient` or `RedisClusterClient` is long-lived; `StatefulRedisConnection` is designed to be thread-safe for most standard commands and can be shared per the driver's guidelines. You do not have to create one connection per request just because you use Redis.

Illustrative synchronous Lettuce example:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;

// Created once at bootstrap/DI; closed on application shutdown.
final class ProductRedisGateway implements AutoCloseable {
    private final RedisClient client;
    private final StatefulRedisConnection<String, String> connection;

    ProductRedisGateway(String redisUri) {
        this.client = RedisClient.create(redisUri);
        try {
            this.connection = client.connect();
        } catch (RuntimeException ex) {
            client.shutdown();
            throw ex;
        }
    }

    String read(String productId) {
        return connection.sync().get("product:" + productId);
    }

    @Override
    public void close() {
        try {
            connection.close();
        } finally {
            client.shutdown();
        }
    }
}
```

Register `ProductRedisGateway` as a singleton (or let the DI container manage client/connection directly) and call `close()` on shutdown. For blocking commands, transactions, or cases needing isolation, use dedicated connections per driver recommendations; do not mix long-held connection operations onto the shared traffic path.

Distinguish Lettuce single-node vs. cluster modes, how the driver manages node connections, reconnects, and pooling when multiple independent connections are genuinely required.

### 7.3. Mistakes With Pipelines and Redis Transactions

A large enough pool does not guarantee fast commands if:

- Each request sends hundreds of sequential commands instead of batching/pipelining properly.
- Connections are held long by `BLPOP`, stream consumers, transactions, or heavy Lua scripts.
- A hot key bottlenecks a single Redis node.
- Timeouts/retries resend non-idempotent writes like `INCR` when execution outcome is uncertain.

Separate connections for blocking workloads, bound concurrency, and govern retries; avoid blaming every Redis error on “not enough connections”.

## 8. Cassandra: CqlSession Is Not a Short-Lived Transaction Session

### 8.1. Anti-Pattern

```java
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

// Wrong: creating a new CqlSession and pool/topology on every HTTP request.
try (CqlSession session = CqlSession.builder()
        .addContactPoint(new InetSocketAddress(host, 9042))
        .withLocalDatacenter(localDc)
        .build()) {

    var statement = SimpleStatement.newInstance(
        "SELECT status FROM orders_by_id WHERE order_id = ?",
        orderId
    );
    return session.execute(statement).one();
}
```

The snippet binds parameters instead of concatenating CQL strings, yet **its `CqlSession` lifecycle is still wrong**. A session initializes metadata, establishes connections, and manages pools; recreating it per request is very expensive. For frequently run statements, prepare a `PreparedStatement` once and bind values per request as shown next.

### 8.2. Initialize Once and Reuse Prepared Statements

```java
import com.datastax.oss.driver.api.core.CqlSession;
import java.net.InetSocketAddress;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class CassandraConfiguration {
    @Bean(destroyMethod = "close")
    CqlSession cqlSession() {
        return CqlSession.builder()
            .addContactPoint(new InetSocketAddress("cassandra.internal", 9042))
            .withLocalDatacenter("dc1")
            .build();
    }
}
```

Repository:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import java.util.Optional;
import java.util.UUID;

class CassandraOrderReader {
    private final CqlSession session;
    private final PreparedStatement selectById;

    CassandraOrderReader(CqlSession session) {
        this.session = session;
        this.selectById = session.prepare(
            "SELECT status FROM orders_by_id WHERE order_id = ?"
        );
    }

    Optional<String> readStatus(UUID orderId) {
        var row = session.execute(selectById.bind(orderId)).one();
        return row == null
            ? Optional.empty()
            : Optional.ofNullable(row.getString("status"));
    }
}
```

`CqlSession` is thread-safe and shared per driver contract; `PreparedStatement` is also reused, creating a `BoundStatement` per operation. The session is closed when the app shuts down. This assumes table `orders_by_id` actually has a UUID partition key `order_id` and a `status text` column.

Cassandra considerations:

- The driver maintains connections to nodes and handles node availability/load balancing.
- Request timeouts, pool limits, and speculative executions/retries affect physical load, not just latency.
- Do not add more sessions to mask wrong-partition-key queries or missing replicas for your consistency level.
- Configure sessions by datacenter, authentication, TLS, and execution profiles; do not arbitrarily create sessions per partition or tenant.

## 9. Neo4j: Shared Driver, Short-Lived Session

### 9.1. Common Mistake

```java
// Wrong: opening a new Driver per request and closing right after the query.
try (Driver driver = GraphDatabase.driver(
        neo4jUri,
        AuthTokens.basic(username, password))) {
    try (Session session = driver.session()) {
        return session.run("RETURN 1 AS ok").single()
            .get("ok").asInt();
    }
}
```

`Driver` manages connectivity, routing, and connection pools. Continually creating and closing it forces the driver to redo most of that setup.

### 9.2. Managing Driver and Session Lifecycles Properly

```java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class Neo4jConfiguration {
    @Bean(destroyMethod = "close")
    Driver neo4jDriver() {
        return GraphDatabase.driver(
            System.getenv("NEO4J_URI"),
            AuthTokens.basic(
                System.getenv("NEO4J_USER"),
                System.getenv("NEO4J_PASSWORD")
            )
        );
    }
}
```

A short-lived session for one operation:

```java
import org.neo4j.driver.Driver;
import org.neo4j.driver.SessionConfig;
import java.util.Map;
import java.util.Optional;

class GraphOrderReader {
    private final Driver driver;

    GraphOrderReader(Driver driver) {
        this.driver = driver;
    }

    Optional<String> customerName(String customerId) {
        try (var session = driver.session(
                SessionConfig.forDatabase("neo4j"))) {

            return session.executeRead(tx -> {
                var result = tx.run(
                    "MATCH (c:Customer {customerId: $id}) " +
                    "RETURN c.name AS name",
                    Map.of("id", customerId)
                );
                return result.hasNext()
                    ? Optional.of(result.next().get("name").asString())
                    : Optional.empty();
            });
        }
    }
}
```

This is a key rule for Neo4j: **the Driver is thread-safe, while a Session must not be used concurrently across threads**. Sessions should be closed after the unit of work to release pool resources. Transactions should stay short-lived, with query results fully consumed within the transaction/session scope.

Managed transactions may be retried by the driver on eligible transient errors. Consequently, callbacks inside `executeRead`/`executeWrite` must not trigger non-idempotent external side effects—such as sending emails or processing payments—without duplicate protection.

## 10. Summary Table of Driver Lifecycles

| System | Objects to Share | Objects to Create/Close per Task | Common Mistakes |
|---|---|---|---|
| MongoDB | `MongoClient`, database/collection handles | Cursors, `ClientSession`/transactions | Creating `MongoClient` per request; failing to close cursors on early exit |
| Redis with Jedis | `JedisPool`/pool manager | Borrowed `Jedis`, scoped transactions/pipelines | Creating `new Jedis` directly or forgetting to return resources; sharing one `Jedis` across threads |
| Redis with Lettuce | `RedisClient` or `RedisClusterClient`; standard connections per driver rules | Dedicated connections for blocking/transactions/isolation | Creating clients/connections per request; mixing blocking ops onto shared traffic |
| Cassandra | `CqlSession`, `PreparedStatement` | Bound statements and per-query results | Creating `CqlSession`/preparing per request |
| Neo4j | `Driver` | `Session`, transactions, and results per unit of work | Creating `Driver` per request or sharing one `Session` across threads |

API names and settings can vary across driver versions. When using Spring Data, reactive repositories, or managed connectors, verify what the framework already provisions and manages to avoid creating duplicate pools.

## 11. Pool Sizing: Bigger Is Not Always Better

A pool smaller than demand queues requests. An oversized pool—or too many Pods—can push the database past socket, memory, and query capacity limits. Do not immediately raise max connections whenever timeouts appear.

### 11.1. Estimating From Actual Work

By Little's Law:

```text
Concurrent DB operations (average) ≈ DB requests/sec × connection hold time (sec)

Example:
300 DB operations/sec × 0.040 sec ≈ 12 operations running on average.
```

The number 12 is an average for one hypothetical traffic stream, not an optimal default pool size. Add headroom for bursts, tail latency distribution, long transactions, multiple workloads, and how the driver distributes connections across nodes.

Another example: a service has 20 Pods, each configured with a max pool of 50 connections to the same database endpoint. The **potential configured ceiling** is 20 × 50 = 1,000 connections, excluding admin, monitoring, and other pools. Actual connections need not always hit 1,000; with MongoDB/Cassandra/cluster clients, topology also affects pool counts and distribution. Read your driver's exact semantics and observe the database side.

### 11.2. Parameters to Tune Together

| Parameter | When Misconfigured | How to Measure |
|---|---|---|
| Max connections/pool | Too small queues; too large can overload DB | Active/idle/wait pool stats, DB connections |
| Min idle/min pool size | Too large causes connect storms during scale-out | Socket counts after rollout, warm-up duration |
| Connection acquisition timeout | Too long stalls requests; too short fails absorbable bursts | Pool wait p95/p99, timeouts |
| Connect/TLS timeout | Hangs long when a node is unreachable | Connect errors and duration |
| Request/query timeout | Holds connections long during slow queries | DB latency, request deadlines |
| Idle/lifetime/reconnect policy | Stale/broken connections or constant reconnects | Reset/reconnect rates |
| Retry/speculative attempt | Amplifies DB load during errors or tail latency | Physical attempts per logical request |

Design timeouts around the **end-to-end API time budget**: pool wait + every attempt + backoff + response serialization must fit within the business deadline. Slow pool acquisition can be a symptom that the DB is genuinely overloaded; retrying immediately at the service layer simply increases waiting requests.

### 11.3. Do Not Turn the Pool Into an Unbounded Queue

When a pool saturates, there are three basic choices: wait within a reasonable cap, reject/shed load cleanly, or scale real capacity after measuring. Bounding queued requests prevents cascading timeouts and unbounded memory growth.

Never treat “one client per request” as a way to bypass pool limits. It merely **hides concurrency limits by spawning extra pools** and pushes overload straight onto the database.

## 12. Thread Safety, Async, and Transactions

### 12.1. Sharing an Object Does Not Mean Sharing All State

A thread-safe client lets multiple threads issue commands concurrently. However, the following state must remain scoped to the specific task:

- Transaction contexts and non-thread-safe sessions/connections.
- Cursors, page iterators, streaming subscriptions, and result buffers.
- Business parameters, tenant IDs, request deadlines, and trace contexts.
- Blocking commands holding connections long or multi-step transactions.
- Retry callbacks with side effects or non-idempotent writes.

Holding a session/transaction open too long can exhaust the pool even at low request rates. Even single-page reads can hold cursors open during heavy CPU work; keep database resource hold times brief.

### 12.2. Reactive Programming Does Not Fix Reopening Clients Repeatedly

In reactive Java, creating a driver inside every subscription or signal can worsen the problem because a single logical request may trigger multiple subscribes/retries.

Conceptual anti-pattern:

```java
// Pseudocode: avoid creating a new client on every subscribe.
Mono.defer(() -> createNewDatabaseClientAndRead(id));
```

Instead, provide a shared reactive client via dependency injection and manage subscription/cursor lifecycles per driver contract. Do not block event loops with synchronous queries unless a dedicated execution strategy is configured.

### 12.3. Do Not Confuse Sessions With Pooled Connections

In Neo4j, `Session` is short-lived and not thread-safe; creating a session per request is **correct** when `Driver` is shared. In Cassandra, `CqlSession` is shared; creating a `CqlSession` per request is **wrong under normal lifecycle rules**. Similarly, borrowing a `Jedis` from a pool per request is right, whereas creating a `JedisPool` per request is wrong.

Thus, during code reviews, the exact question to ask is: **“What kind of object is being created, who owns it, who closes it, and where does the driver manage connections?”**

## 13. Graceful Shutdown, Startup, and Health Checks

### 13.1. Startup

Clients and pools are typically created at startup; some drivers open sockets lazily on the first query. Therefore, **successful bean creation does not prove the database is ready**.

- If the app strictly requires the database to serve traffic, readiness probes should reflect actual necessary conditions.
- Avoid hanging startup indefinitely if the database is temporarily unavailable; apply timeouts and controlled retries.
- If many Pods roll out together, tune min idle/warm-up and rollout pacing to avoid connection storms.
- Never run heavy writes or table scans inside periodic probes.

### 13.2. Shutdown

On receiving SIGTERM or during a planned shutdown:

1. Flip readiness to stop accepting new requests if your architecture supports it.
2. Allow in-flight requests/transactions to finish within a grace period.
3. Close cursors/sessions and release borrowed resources.
4. Close shared clients/pools **once** at the end of the application lifecycle.

Spring containers can invoke `destroyMethod="close"`; do not close resources prematurely in controllers. If a service shares a client across multiple components, **the component that created and owns the client** must close it—preventing another component from closing it and breaking active requests.

### 13.3. Health Checks Should Measure the Right Signal

Liveness should not flip DOWN merely because a NoSQL dependency has a brief connectivity blip. Readiness depends on your actual serving contract; a service still serving from cache might continue taking partial traffic. Regardless of readiness policy, expose metrics for pools, connection acquisition, failed commands, retries, and recovery times.

Never create a new client inside every health probe: 100 Pods checking readiness every 10 seconds already create 10 extra clients/sec from probes alone, before any user traffic arrives.

## 14. Measuring to Verify the Fix Worked

Moving from “client per request” to “shared client/pool” must be verified by **observed runtime behavior**, not just cleaner code.

| Metric | Possible Before Fix | Expected After Fix (If Connection Was Bottleneck) |
|---|---|---|
| Client creations | Roughly equal to logical requests | Near application instance startup/reconfigure count |
| TCP/TLS handshakes/sec | Scales with request rate | Drops, occurring mainly at warm-up/reconnect |
| Pool active/idle/wait | Many short-lived pools, hard to observe | Stable pools with visible utilization and wait times |
| DB connection count | Wildly fluctuating or abnormally high | Steady per Pod and topology, within budget |
| API p95/p99 latency | Includes client setup overhead | Drops if client creation cost was significant |
| Goodput | Collapses under load despite small queries | Higher or steadier at the same offered load |
| JVM threads/heap/GC | Many short-lived objects and background threads | Lower client management overhead |
| Connect/acquisition timeouts | Spikes during failovers and bursts | Fewer setup timeouts, though real DB faults still need handling |

Do not expect all metrics to improve equally. If the database is bottlenecked on full scans, sorts, or missing indexes, reusing clients cuts connection overhead without fixing query plans.

### 14.1. Comparing Before and After Under Identical Workloads

Experiment design:

1. Seed the same dataset, indexes, and topology; avoid hitting cache on one run and bypassing it on another.
2. Use a load generator with a **fixed arrival rate**, e.g., 50, 100, 200, 400 requests/sec; record actual achieved load.
3. Capture a baseline with the old code in an isolated test environment: p50/p95/p99, error rate, pool waits, sockets, DB CPU.
4. Deploy the shared client/pool using identical settings and workload to compare.
5. Run a phase with one slow/failed node to verify how long-lived clients refresh topology, reconnect, and enforce timeouts.
6. Test shutdown timing and resource closure, ensuring no new requests enter after draining.
7. If p95 drops while error rate climbs, do not declare success: re-examine pool bounds, offered load, and deadline budgets.

Example k6 script for a read-only API in a test environment:

```javascript
import http from 'k6/http';
import { check } from 'k6';

export const options = {
  scenarios: {
    reads: {
      executor: 'constant-arrival-rate',
      rate: 200,
      timeUnit: '1s',
      duration: '5m',
      preAllocatedVUs: 100,
      maxVUs: 400,
    },
  },
};

export default function () {
  const res = http.get(
    __ENV.API_URL + '/orders/known-order',
    { timeout: '2s' }
  );
  check(res, { 'status 200': (r) => r.status === 200 });
}
```

Watch `dropped_iterations`: if the load generator cannot dispatch enough requests, you cannot claim the system sustained 200 requests/sec. Also inspect database connection counts and client creation counts in the app; k6 only sees HTTP, not hidden database attempts underneath.

## 15. Testing Lifecycle and Concurrency

You do not need tests just to assert `@Bean` annotations exist, yet you must test behaviors prone to breaking under load.

### 15.1. Target-Driven Test Suite

| Test | Setup | Passing Evidence |
|---|---|---|
| T1: Shared client | Boot app, send concurrent requests | Clients/pools are not created per request |
| T2: Borrow/return | Run successful Jedis command and controlled exception | Resources always return to pool; active count drops back |
| T3: Session scope | Send concurrent Neo4j requests | Each operation gets a proper session without improper sharing |
| T4: Connection exhaustion | Low pool limit under high load | Waiting requests time out or shed cleanly; no extra pools opened |
| T5: Network timeout | One node unresponsive | Driver reports error, reconnects/fails over per policy, zero leaks |
| T6: Shutdown | Send SIGTERM with in-flight requests | Bounded drain, client closed once, no crash loop |
| T7: Scale-out rollout | Rapidly scale Pod count in test | Connection count stays within budget, under DB limit |
| T8: Retries | Inject transient errors for reads and writes | Retries bounded/measured; writes do not duplicate unintentionally |

### 15.2. Detecting Per-Request Client Creation

A helpful technique is routing creation through a **client factory** at bootstrap and incrementing `nosql_client_created_total` only on creation. In tests, send 1,000 concurrent requests and verify the client count matches **application instances/configs**, not 1,000 requests. Expected counts should include separate admin/analytics clients if any genuinely exist.

Pseudocode:

```text
bootApplication()
initialCount = nosql_client_created_total

sendConcurrentRequests(1000)

assert noNewUnmanagedClientWasCreated()
assert allBorrowedResourcesReturned()
assert poolActiveReturnsToSteadyState()
assert errorRateAndLatencyWithinExpectedBudget()
```

This tests behavior and resource usage. Do not hardcode the metric to exactly 1 across all topologies, as an app may intentionally manage distinct pools. If a framework auto-creates clients, observe bean or pool lifecycles directly rather than adding artificial constructors.

### 15.3. Testing Exception Paths

Bugs frequently surface only along exception paths:

```java
try (Jedis jedis = jedisPool.getResource()) {
    String value = jedis.get(key);
    validate(value); // May throw an exception.
    return value;
} // Still closes/returns connection when validation fails.
```

With Neo4j, use `try (Session session = driver.session())` and ensure results/transactions finish within the session scope. With MongoDB, close cursors and `ClientSession` on every exit path; never rely on GC to reclaim resources promptly.

## 16. Related Mistakes With Different Root Causes

| Case | Is It “Opening Client per Request”? | Remediation |
|---|---|---|
| Shared client, unindexed queries | No | Analyze query plans and indexes |
| Shared pool, forgot `close()` on Jedis | No; it is a pool leak | Try-with-resources, active/leak metrics |
| One singleton Neo4j Session for entire API | No; wrong thread-safety/lifecycle | Singleton `Driver`, per-work `Session` |
| Cassandra `CqlSession` created per request | Yes | Shared session, prepare statements ahead |
| Retrying 5 times when DB is overloaded | No | Deadlines, backoff, retry budgets, load shedding |
| Redis pipeline holding connection too long | No | Cap batch sizes, isolate connections |
| Unbounded per-tenant `MongoClient` creation | Yes, a scaling variant | Client registry with quotas, eviction, and lifecycle |
| Raising max pool on all Pods ignoring Pod count | No | Cluster-wide connection budget |
| Using closed client after hot reload | No; mismanaged lifecycle | Synchronize config swap, drain before closing old pool |
| Creating fresh client inside health checks | Yes | Use managed client, lightweight probes |

## 17. Hands-On Exercise: Fixing an Order API Across Four NoSQL Systems

**Context:** A Spring Boot application exposes four endpoints:

- `GET /orders/{id}` reads MongoDB.
- `GET /cache/products/{id}` reads Redis.
- `GET /events/{orderId}` reads Cassandra.
- `GET /recommendations/{customerId}` queries Neo4j.

The initial code exhibits the anti-pattern: each endpoint initializes a driver/client, runs one query, and closes it. Across 10 Pods, p99 spikes once request rates exceed 500 RPS and databases report surging connection counts.

### 17.1. Tasks

1. Identify for each endpoint which **client/pool must be reused** and which objects must be created/closed per request.
2. Move clients into singleton beans or bootstrap components with explicit lifecycles; inject them into all services.
3. MongoDB: reuse `MongoClient`, project only needed fields, close cursors on early exit.
4. Redis: choose `JedisPool` with try-with-resources or Lettuce connections per workload characteristics; isolate blocking commands.
5. Cassandra: reuse `CqlSession` and `PreparedStatement`, binding parameters per request.
6. Neo4j: reuse `Driver` while creating/closing `Session` per unit of work.
7. Set connection/pool budgets by Pod count, pool wait timeouts, query timeouts, retries, and DB capacity.
8. Instrument metrics for clients-created, connection active/idle/wait, reconnects, command latency, request p95/p99, and error rates.
9. Verify via exception-path, concurrency, failover, and graceful-shutdown tests.

### 17.2. Illustrative Measurement Scenario

| Phase | Offered Load | Condition | Verification Question |
|---|---:|---|---|
| A | 50 RPS | All nodes healthy | Does setup overhead appear even at low load? |
| B | 200 RPS | All nodes healthy | Do connections and p95 scale linearly with RPS? |
| C | 500 RPS | All nodes healthy | Do pools exhaust, queues grow, or servers hit limits? |
| D | 200 RPS | One slow/failed node | Do shared clients reconnect and time out within bounds? |
| E | 200 RPS | Graceful rolling deploy | Do new Pods trigger connection storms? |

Keep data, queries, indexes, Pod count, and arrival rates consistent between old and fixed versions. Never claim “optimized” if raising pool limits merely piles more work onto the server while goodput drops.

### 17.3. Self-Check Questions

1. Why is creating a `MongoClient` per request still costly even with try-with-resources?
2. Why is `JedisPool` shared while a borrowed `Jedis` must be closed after each operation?
3. Why does “Session per request” not apply identically to Neo4j `Session` and Cassandra `CqlSession`?
4. If 30 Pods each have a max pool of 100 connections, what database limit must be checked?
5. When `pool_wait_p99` climbs, why is opening extra clients not a sustainable fix?
6. What happens if one component calls `sharedDriver.close()` while other components are still serving requests?
7. Why do single-request sequential tests fail to expose resource leaks or excessive pool creation?

**Acceptance criteria:** Client/pool lifecycles are managed at application scope, short-lived sessions/resources are returned properly, client creations do not scale with request count, goodput and p95/p99 are measured under identical load, and network/timeout errors neither leak resources nor spawn uncontrolled pools.

## 18. Code Review Checklist

- [ ] No `new MongoClient/MongoClients.create`, `new JedisPool`, `CqlSession.builder().build()`, or `GraphDatabase.driver` inside request handlers.
- [ ] Shared clients/pools are configured via bootstrap/DI and closed on application shutdown.
- [ ] No duplicate beans created when the framework already auto-configures a client.
- [ ] Borrowed Redis `Jedis` instances are closed via `try-with-resources`; never shared contrary to thread-safety rules.
- [ ] MongoDB cursors and `ClientSession` objects are closed within their scope of use.
- [ ] Cassandra `CqlSession` and prepared statements are properly reused.
- [ ] Neo4j `Driver` is shared; `Session`/transactions live only for one unit of work.
- [ ] Pool sizes, acquisition timeouts, and deadlines align with workload and Pod count.
- [ ] Retries/circuit breakers do not turn dependency outages into connection storms.
- [ ] Metrics exist for connection counts, pool wait, reconnects, errors, and tail latency.
- [ ] Health checks neither spawn new clients nor trigger query storms.
- [ ] Graceful shutdown drains in-flight work before closing shared clients.
- [ ] Integration/load tests prove the fix and verify zero leaks.

## 19. Key Takeaways

The pitfall of **opening a new client or connection per request** hides easily under light load: code passes functionally while repeating handshakes, authentication, topology discovery, and pool setup nonstop. The fix depends on resource tiers: keep clients/drivers/pools shared, while closing transactional or borrowed resources promptly.

When accessing MongoDB, Redis, Cassandra, and Neo4j from Java, check **lifecycles, thread safety, pool bounds, and cluster-wide connection counts** before tweaking timeouts or enlarging pools. Measure latency, goodput, connection acquisition, reconnects, and database resources under real load to prove your system reduced connection overhead and recovers cleanly from faults.
