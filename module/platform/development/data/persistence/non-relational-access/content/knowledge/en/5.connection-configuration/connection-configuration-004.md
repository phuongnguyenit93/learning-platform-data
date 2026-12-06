# Thread Safety and Resource-Sharing Rules per Driver

## 1. Why Do Resource-Sharing Rules Differ Even Though All Are "NoSQL Connections"?

A Java application handles many concurrent requests: requests simultaneously read orders in MongoDB, fetch caches from Redis, query event history in Cassandra, and traverse relationships in Neo4j. If each request creates a new client, the application pays initialization overhead, opens too many connections, and loses load control. If all requests share an object that is **not thread-safe**, results can mix transaction states, return wrong data, or cause hard-to-reproduce bugs.

This is foundational material in the **Connection and Configuration** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module: examining how Java applications access document, key-value, wide-column, and graph NoSQL stores using MongoDB, Redis, Cassandra, and Neo4j drivers, while designing reads/writes with attention to indexing, consistency, transactions, scaling, and error handling.

Lesson objectives:

- Distinguish **driver object thread safety**, **resource lifecycle**, and **atomicity of business operations**.
- Know which objects should be shared application-wide and which must be created/borrowed per request or transaction.
- Use MongoDB Java Driver, Jedis/Lettuce, Cassandra Java Driver, and Neo4j Java Driver without improperly sharing cursors, sessions, or transactions.
- Configure and operate connection pools for real workloads, avoiding opening new connections per call or overloading pools.
- Handle timeouts, retries, async operations, and shutdown without leaking connections or corrupting data.

> **Opening principle:** "A client may be called concurrently from multiple threads" **does not mean** "every object created from that client may be shared across threads," nor does it mean two consecutive application operations automatically form an atomic transaction.

## 2. Which Object Categories Must Be Distinguished?

When reading driver documentation, classify objects clearly:

| Object Type | Responsibility | Typical Lifecycle |
|---|---|---|
| **Client / driver / cluster session** | Manages config, topology, connections, and database routing | Created at app startup, reused across requests, closed at shutdown |
| **Pool** | Holds and reuses physical connections; limits concurrent connections | Created once per endpoint group / corresponding configuration |
| **Connection / lease** | Command execution channel; may be self-managed or borrowed from a pool | Driver-dependent: some are shareable, others must be borrowed and returned |
| **Database / collection handle** | Reference object to a database, collection, or table | Usually reusable if driver docs confirm thread safety |
| **Logical session / transaction** | Holds read/write context state, bookmarks, transaction, or causality | Usually bound to one unit of work; must not be used concurrently by multiple threads |
| **Cursor / result stream / builder** | Iteration state over results or statement-building state | Usually local to one operation; do not share arbitrarily |

Two concepts that are often confused:

**Thread-safe:** an object supports concurrent access by multiple threads without corrupting its own internal state, within the guarantees of its API.

**Business-safe:** an entire workflow such as "read balance → check → deduct" or "read inventory → reserve stock" must still remain correct when two requests run in parallel. A thread-safe connection **does not automatically guarantee** this; conditional updates, transactions, idempotency, or explicitly designed consistency mechanisms are required.

For instance, a `MongoCollection` can be shared so two threads both call `updateOne`; however, if both threads "read version 7 and write version 8" without a version condition, they can still cause a lost update at the business level.

## 3. Quick Rule Table for the Four NoSQL Systems

The following rules apply to the **common Java APIs** of each driver and are not blanket claims for every version or custom wrapper.

| Technology / Object | Concurrent Sharing? | Usage Rule |
|---|---|---|
| **MongoDB `MongoClient`** (sync driver) | **Yes** | Create once per logical cluster/config and reuse; client manages pools internally |
| MongoDB `MongoDatabase`, `MongoCollection` | **Yes** | Can be stored in repositories and called from multiple requests |
| MongoDB `ClientSession`, transaction | **No** | Create a dedicated session per unit of work; never use one session concurrently on multiple threads |
| MongoDB `MongoCursor` | **No** | Iterate within the operation scope; close cursor if not fully exhausted |
| **Jedis `JedisPool`** | **Yes** | Share the pool; borrow a dedicated `Jedis` per unit of work and close to return to pool |
| Traditional Jedis `Jedis` | **No** | Never pass the same instance to multiple threads to run commands |
| Jedis `JedisPooled` | **Yes** | API managing an internal pool; share the object and close at shutdown |
| **Lettuce `RedisClient`, `RedisClusterClient`** | **Yes** | Share the client, centralize I/O resource management |
| Lettuce `StatefulRedisConnection` | **Yes, within standard API bounds** | Shareable for independent commands; transactions, blocking commands, and Pub/Sub require evaluating dedicated connections |
| **Cassandra `CqlSession`** (Java Driver 4.x API) | **Yes** | Create once per logical cluster/config; driver manages connections to nodes |
| Cassandra `PreparedStatement` | **Yes** | Prepare once and reuse; create separate bound values per execution |
| Cassandra `BoundStatementBuilder`, result iteration state | **Should not be shared** | Build statements and iterate results within the dedicated processing flow |
| **Neo4j `Driver`** | **Yes** | One shared `Driver`, holds the pool, closed at shutdown |
| Neo4j `Session`, `Transaction`, `Result` | **No** | Each request/unit of work creates its own session; consume results before closing transaction/session |

**Review the documentation for the exact driver version in use** when selecting async/reactive APIs, pool configs, and during major version upgrades. Thread safety in a driver is generally documented **per specific class**, not for MongoDB, Redis, Cassandra, or Neo4j as a whole product.

## 4. MongoDB Java Driver: Share `MongoClient`, Isolate `ClientSession`

### 4.1. `MongoClient` Already Manages Pools

With the **MongoDB Java Sync Driver**, `MongoClient` is a thread-safe shared object. It manages connections, topology, and routing; `MongoDatabase` and `MongoCollection` are also safe handles for repositories to retain and reuse.

~~~mermaid
flowchart TB
    A["Java application starts"]
    B["Shared MongoClient\nwith internal driver pools"]
    C["OrderRepository: MongoCollection"]
    D1["Request A: find/update"]
    D2["Request B: find/update"]
    D3["Request C: transaction + dedicated ClientSession"]
    P["MongoDB server / replica set"]
    A --> B --> C
    C --> D1
    C --> D2
    C --> D3
    D1 --> P
    D2 --> P
    D3 --> P
~~~

Example creating the client once at the composition root:

~~~java
import com.mongodb.ConnectionString;
import com.mongodb.MongoClientSettings;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;

import java.util.concurrent.TimeUnit;

public final class MongoResources {
    public static MongoClient createClient(String uri) {
        MongoClientSettings settings = MongoClientSettings.builder()
                .applyConnectionString(new ConnectionString(uri))
                .applyToConnectionPoolSettings(pool -> pool
                        .maxSize(80)
                        .maxWaitTime(2, TimeUnit.SECONDS))
                .build();

        return MongoClients.create(settings);
    }
}
~~~

The values `80` and `2 seconds` are **illustrative parameters only**, not recommended thresholds for every system. On a replica set or sharded cluster, pools/connections may be managed per corresponding server; do not treat one client's pool limit as "the total MongoDB connections across the whole cluster."

A repository can retain collection handles:

~~~java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import org.bson.Document;
import java.util.Optional;

import static com.mongodb.client.model.Filters.eq;

public final class OrderRepository {
    private final MongoCollection<Document> orders;

    public OrderRepository(MongoClient client) {
        this.orders = client.getDatabase("commerce").getCollection("orders");
    }

    public Optional<Document> findById(String orderId) {
        return Optional.ofNullable(
                orders.find(eq("_id", orderId)).first()
        );
    }
}
~~~

This repository can be called from multiple requests. For simple queries via `first()`, the driver handles resources for that operation. For long cursors or cursors that might not be fully exhausted, **close them explicitly**:

~~~java
import com.mongodb.client.MongoCursor;
import org.bson.Document;

try (MongoCursor<Document> cursor = orders.find().iterator()) {
    while (cursor.hasNext()) {
        Document order = cursor.next();
        // Process order within this scope.
    }
}
~~~

`MongoCursor` holds "current element position" state; do not pass the same cursor into multiple tasks to call `next()` concurrently. If parallel processing is needed, partition work via explicit queries/ranges and bound request concurrency rather than sharing a cursor.

### 4.2. Sessions/Transactions Have Dedicated Scope

`ClientSession` stores transaction state, causal consistency, and session metadata. **Never execute concurrent operations on the same session/transaction.** A request can create its own session, use it completely, and close it:

~~~java
import com.mongodb.client.ClientSession;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import org.bson.Document;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.inc;
import static com.mongodb.client.model.Updates.set;

public final class OrderCommand {
    private final MongoClient client;
    private final MongoCollection<Document> orders;

    public OrderCommand(MongoClient client) {
        this.client = client;
        this.orders = client.getDatabase("commerce").getCollection("orders");
    }

    public boolean markPaid(String id, long expectedVersion) {
        try (ClientSession session = client.startSession()) {
            return session.withTransaction(() -> {
                var result = orders.updateOne(
                        session,
                        and(eq("_id", id), eq("status", "PENDING"),
                            eq("version", expectedVersion)),
                        combine(set("status", "PAID"), inc("version", 1))
                );
                return result.getModifiedCount() == 1;
            });
        }
    }
}
~~~

This code illustrates **session scoping** and conditional updates; production systems also need to define retry behavior, business command idempotency, and handling for unknown commit outcomes. MongoDB transactions require a deployment supporting transactions; if updating only a single document, a single-document write is already atomic and may not need a multi-document transaction.

Do not store `ClientSession` in a singleton service field. If work must hop threads or use an async API, manage the entire execution chain per the driver contract; never share the same session across overlapping commands.

## 5. Redis: Jedis and Lettuce Have Two Different Sharing Models

### 5.1. Jedis: Borrow `Jedis` from the Pool and Return It

In traditional Jedis usage, `Jedis` represents a stateful connection and **should not be used concurrently by multiple threads**. If multiple requests call `get` and `set` on the same instance concurrently, protocol errors, mismatched responses, or unpredictable connection states can occur.

The proper model is to keep a `JedisPool` at the application level and borrow a resource per operation or unit of work:

~~~java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;

public final class RedisCache {
    private final JedisPool pool;

    // Pool is created once in application configuration.
    public RedisCache(JedisPool pool) {
        this.pool = pool;
    }

    public String get(String key) {
        try (Jedis jedis = pool.getResource()) {
            return jedis.get(key);
        } // close() returns the connection to the pool.
    }

    public void put(String key, String value) {
        try (Jedis jedis = pool.getResource()) {
            jedis.setex(key, 60, value);
        }
    }
}
~~~

**Do not close `JedisPool` after every operation**: close the pool only at shutdown or when reconfiguring resources. Here, `try-with-resources` closes the `Jedis` lease even when a command throws an exception, preventing connection leaks.

If using modern Jedis's `JedisPooled` API, the pooled object can be **shared** across threads and manages pooling internally; you then do not manually borrow a `Jedis` for each `get`. Distinguish `JedisPooled` (shareable) from a raw `Jedis` connection (not shareable).

### 5.2. Lettuce: Client and Stateful Connection Can Be Shared for Independent Commands

Lettuce is built on asynchronous I/O (Netty). `RedisClient` is designed to be thread-safe; `StatefulRedisConnection` can also be shared across threads for **ordinary independent Redis commands**, because the connection multiplexes commands.

~~~java
import io.lettuce.core.api.StatefulRedisConnection;

public final class LettuceCache {
    private final StatefulRedisConnection<String, String> connection;

    public LettuceCache(StatefulRedisConnection<String, String> connection) {
        this.connection = connection;
    }

    public String find(String key) {
        return connection.sync().get(key);
    }
}
~~~

However, "shareable connection" **does not mean every interleaved command sequence is independent**. For `MULTI/EXEC`, `WATCH`, blocking commands such as `BLPOP`, Pub/Sub, or special stateful modes, use a **dedicated connection** and the appropriate protocol handling for that mode. Commands from two requests sharing one connection can interleave inside a transaction sequence if the application does not isolate them.

For example, two arbitrary requests must not interleave like this:

~~~text
Request A: MULTI
Request B: SET session:B ...
Request A: INCR counter:A
Request A: EXEC
~~~

Here, transaction state belongs to the connection, so Request B's operation can affect or enter the wrong transaction context. Fix this with a dedicated connection for the transaction sequence, or use an appropriate script/atomic primitive when needed.

**I/O threads and blocking:** with Lettuce async/reactive, callbacks or processing pipelines must not block the event loop with `Thread.sleep`, blocking HTTP calls, or improper `Future.get()`. If an application uses the synchronous API, keep it off a reactive framework's event loop as well. Distinguish *thread-safe* from *non-blocking*: an API can be safe for concurrent sharing while still blocking the calling thread until a response arrives.

### 5.3. Quick Comparison

| Question | Traditional Jedis | JedisPooled | Lettuce |
|---|---|---|---|
| Primary shared object | `JedisPool` | `JedisPooled` | `RedisClient`; standard stateful connection |
| How each request gets a connection? | `pool.getResource()`, then `close()` | Pooled API borrows/returns internally | Can share one connection for independent commands; use dedicated ones for stateful modes |
| Typical I/O model | Synchronous | Synchronous via pool | Sync, async, reactive |
| Characteristic risks | Sharing raw `Jedis`; forgetting to return resource | Closing pooled client too early; overloaded pool | Blocking event loop; sharing connection for transactions/blocking |

Do not choose between Jedis and Lettuce based solely on "which driver is more thread-safe." Evaluate the framework model (servlet vs. reactive), concurrency level, pooling needs, command types, and resource management.

## 6. Cassandra Java Driver: Shared `CqlSession`, Per-Request Statements

### 6.1. One `CqlSession` Serves Many Concurrent Requests

In **Apache Cassandra Java Driver 4.x API**, `CqlSession` is thread-safe and supports multiple threads calling `execute` or `executeAsync` in parallel. The driver manages connections and request multiplexing to nodes. Creating a `CqlSession` per HTTP request incurs topology discovery and connection setup costs and causes uncontrolled resource growth.

`PreparedStatement` instances can be prepared at repository startup and shared. Each invocation creates a `BoundStatement` with its own parameter set; if using a builder, create a **separate `BoundStatementBuilder` per request** rather than mutating one builder from multiple threads.

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

import java.util.Optional;
import java.util.UUID;

public final class EventRepository {
    private final CqlSession session; // Injected at application level.
    private final PreparedStatement findById; // Prepared once.

    public EventRepository(CqlSession session) {
        this.session = session;
        this.findById = session.prepare(
                "SELECT payload FROM events_by_id WHERE event_id = ?"
        );
    }

    public Optional<String> findPayload(UUID eventId) {
        Row row = session.execute(findById.bind(eventId)).one();
        return row == null
                ? Optional.empty()
                : Optional.ofNullable(row.getString("payload"));
    }
}
~~~

The example assumes table `events_by_id` has primary key `event_id`. The driver and table must be configured in the application beforehand. Data mapping, retries, and logging belong to the actual program.

### 6.2. Async Does Not Mean Sharing Request State Arbitrarily

`session.executeAsync(...)` returns results asynchronously, enabling the application to coordinate multiple operations without tying up a thread just waiting for I/O. Still, you must:

- Keep `CqlSession` alive until tasks using it finish; do not close it mid-flight while requests still have active tasks.
- Never share a builder whose parameters are being mutated across tasks.
- Never pass stateful result-iteration objects across threads assuming pagination is automatically thread-safe.
- Cap concurrent operations and buffered pages; handle timeouts, cancellations, and error states.

Async only changes how I/O is awaited; it does not turn `INSERT`/`UPDATE` operations from multiple requests into a multi-partition transaction.

### 6.3. One Shared Session Does Not Mean One Physical Connection

The Cassandra driver can open connections to multiple nodes and send multiple requests over each connection. Pool size, connection count, in-flight request limits, and queues depend on driver version/configuration. Thus, never assume "100 concurrent requests require 100 `CqlSession` instances."

Before increasing pool size, check whether queries hit the proper partition key, read/write limits, replication factor, consistency level, node response times, and pending operation counts. Sharing a session reduces connection overhead; query efficiency still depends on wide-column data modeling and partition distribution.

## 7. Neo4j Java Driver: Share `Driver`, Create `Session` per Unit of Work

### 7.1. Driver vs. Session

`org.neo4j.driver.Driver` is thread-safe and manages the connection pool. Applications typically create one `Driver` per database endpoint/security config and retain it until shutdown.

Conversely, `Session` is a **non-thread-safe** logical context. It is lighter than the driver and created per request or unit of work. `Transaction` and `Result` are also scoped to the execution; never hand the same session/transaction to two threads concurrently.

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Result;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

import static org.neo4j.driver.Values.parameters;

public final class ProductGraphRepository {
    private final Driver driver; // Shared across the entire application.

    public ProductGraphRepository(Driver driver) {
        this.driver = driver;
    }

    public String findProductName(String productId) {
        try (Session session = driver.session(
                SessionConfig.forDatabase("neo4j"))) {
            return session.executeRead(tx -> {
                Result result = tx.run(
                        "MATCH (p:Product {id: $id}) " +
                        "RETURN p.name AS name",
                        parameters("id", productId)
                );
                return result.hasNext()
                        ? result.next().get("name").asString()
                        : null;
            });
        }
    }
}
~~~

`executeRead` / `executeWrite` are managed transaction APIs in Neo4j Java Driver 5.x; the driver may **re-run** the callback when encountering retryable transient errors. Therefore, the callback must not trigger non-idempotent external side effects (such as sending emails or charging external systems) without retry-safe mechanisms.

Additional notes:

- For queries needing consistency after a write in a prior session, consider a **bookmark manager** or appropriate causal consistency mechanism; do not assume a read from an arbitrary new session automatically sees every recent write.
- Results can be streamed. Returning a `Result` after its session/transaction has closed may prevent the caller from reading it as intended. Materialize needed results within the scope.
- When using async/reactive calls, the session must live until the futures/streams finish. A blocking `try-with-resources` cannot wrap an async operation and close immediately before the future completes.
- Explicitly specify the target database when multiple databases exist to avoid accessing the wrong one or incurring unnecessary routing overhead.

### 7.2. Why Not Use `ThreadLocal<Session>`?

`ThreadLocal` fails to guarantee per-request lifecycles with async servlets, thread pools, virtual threads, or reactive flows. A worker thread can serve multiple consecutive requests, leaving an uncleaned session reused in the wrong context; execution flow can also hop threads.

A more controllable pattern is **scoping the session to a method or an explicit unit of work**, closed once data/results are fully processed.

## 8. Resource Lifecycle Model in a Java Application

Suggested structure:

~~~mermaid
flowchart TD
    START["Application startup"]
    RES["Resource registry / Dependency Injection"]
    M["MongoClient"]
    R["JedisPool / JedisPooled\nor RedisClient + Lettuce connection"]
    C["CqlSession"]
    N["Neo4j Driver"]
    SERVICE["Shared Repository / Service"]
    REQ["Request or task"]
    SCOPE["Local resources: Jedis lease,\nMongo ClientSession, Neo4j Session,\ncursor, transaction, builder"]
    END["Graceful shutdown"]
    START --> RES
    RES --> M
    RES --> R
    RES --> C
    RES --> N
    M --> SERVICE
    R --> SERVICE
    C --> SERVICE
    N --> SERVICE
    SERVICE --> REQ --> SCOPE
    RES --> END
~~~

Operational mindset:

1. **Startup:** load URIs, credentials, TLS, timeouts, pool settings; create and verify shared clients/sessions. Never log passwords or URIs containing credentials.
2. **Request:** services/repositories use shared clients/pools; only borrow or create short-lived objects required by the driver.
3. **Completion/failure:** close cursors/sessions/leases in `finally` or `try-with-resources`, even on exceptions; for async, close only after futures/streams complete.
4. **Shutdown:** stop accepting new work, allow in-flight work to finish within a configured deadline, then close shared clients, pools, and sessions **once**.

If using Spring, register `MongoClient`, `JedisPool`/`JedisPooled` or `RedisClient`, `CqlSession`, and `Driver` as singleton beans with appropriate shutdown hooks. **Dependency injection singleton scope only means one instance in the container**: it does not magically make `ClientSession` or `Neo4j Session` thread-safe. Never register those objects as singletons.

### 8.1. Example: Managing a Jedis Pool with Spring

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import redis.clients.jedis.HostAndPort;
import redis.clients.jedis.JedisPool;

@Configuration
public class CacheConfiguration {
    @Bean(destroyMethod = "close")
    public JedisPool jedisPool() {
        // localhost:6379 is only a local execution example;
        // production requires URI/credentials/TLS from secure configuration.
        return new JedisPool(new HostAndPort("localhost", 6379));
    }
}
~~~

In real deployments, configure hosts, credentials, TLS, pool size, and connect/read timeouts via the system's configuration/secret mechanism. Never hardcode production endpoints in source code. When using Spring Data or another framework, an abstraction layer may manage pools on the app's behalf; understand ownership to avoid unintentionally creating parallel drivers.

### 8.2. Sizing Pools for the Workload

An approximation from Little's Law:

\[
\text{Average concurrent in-flight requests}
\approx
\text{throughput (requests/second)}
\times
\text{processing time (seconds)}
\]

For example: 250 requests/second where each Redis-dependent operation averages 0.04 seconds gives roughly `250 × 0.04 = 10` average in-flight operations. This is **not** a formula for setting `maxPoolSize=10`: burstiness, p99, blocking, commands per request, multiplexing, and application instance count can change requirements significantly.

Before changing pool configuration, inspect:

- **Pool wait time:** how long operations wait to borrow a connection; are there timeouts or rejected requests?
- **Active/idle connections:** are connections wasted or leaking?
- **In-flight commands / queues:** are commands piling up or exceeding downstream capacity?
- **Instance count and node count:** 20 instances, each maintaining pools to multiple nodes, can produce far more total connections than expected.
- **Latency percentiles:** enlarging a pool when the database is already slow can just push more load onto the database and reduce stability.

Never raise pool sizes unboundedly to avoid timeouts. Simultaneously tune application concurrency limits, request rate, timeouts, caching, queries/indexes, and database capacity.

## 9. Common Resource-Sharing Mistakes

| Anti-pattern | Why It Is Risky | Better Pattern |
|---|---|---|
| Calling `MongoClients.create(...)` per HTTP request | Continuously creates pools/topology monitors, increases connections and startup cost | Create `MongoClient` once and inject into repositories |
| Holding `ClientSession` as a singleton field | Multiple requests may concurrently share one session/transaction | Dedicated session per transaction or unit of work |
| Using the same raw `Jedis` across all threads | Raw instance is not safe for concurrent use | Share `JedisPool`, borrow `Jedis` per operation; or use `JedisPooled` |
| Borrowing `Jedis` but forgetting `close()` on error | Lease leaks, pool exhausts, and requests stall | Wrap scope in `try-with-resources` |
| Sharing one Lettuce connection to run `MULTI/EXEC` across requests | Commands can interleave inside the connection's transaction state | Dedicated connection or atomic alternative |
| Running blocking calls in event-loop callbacks | Blocks unrelated I/O processing | Stay async/non-blocking end-to-end or offload to an appropriate executor |
| Creating a new `CqlSession` per CQL statement | Excessive connections/topology handshakes | Create one long-lived shared session |
| Reusing a `BoundStatementBuilder` across requests | Two threads mutating builder parameters corrupt data | Local bound statement/builder per call |
| Storing a `Neo4j Session` as a repository field | Session is not thread-safe; transactions collide | Share `Driver`, open new session per unit of work |
| Returning `Neo4j Result` after closing the session | Result still depends on session/transaction to stream records | Map to DTOs/collections within the scope |
| Closing shared client/pool after every operation | Cuts off connections used by other active requests | Close shared resources only during graceful shutdown |
| Retrying all writes on timeout | May write duplicates if the prior attempt already succeeded | Idempotency keys, version conditions, semantic error handling |

## 10. Threads, Connections, and Transactions Are Three Separate Boundaries

### 10.1. One Request Can Span Multiple Threads

Modern Java frameworks execute requests across servlet threads, worker pools, virtual threads, or reactive event loops. A request starting on thread A is not guaranteed to finish on thread A. Therefore, manage resource lifecycles by **logical scope** (request, transaction, async pipeline) rather than assuming a thread permanently represents a request.

A multi-threaded executor increases concurrency, but it does not make a non-thread-safe driver object safe. Conversely, a thread-safe client can be shared even as execution switches threads.

### 10.2. A Transaction Requires Atomicity, Not Just Thread Safety

For example, a service executes:

~~~text
1. GET stock:SKU-42 -> 5
2. If >= 1 then subtract 1
3. UPDATE stock:SKU-42 -> 4
~~~

Two requests can both read `5` and both write `4`, losing one decrement even when every network client is thread-safe. The fix depends on the authoritative store: MongoDB `updateOne` with a stock condition and `$inc`, Redis Lua/atomic primitives for suitable operations, Cassandra conditional updates when needed while accepting LWT cost, or Neo4j transactions with required concurrency rules.

**Never infer:** "I use a thread-safe `MongoClient`, so this entire workflow is safe." Thread safety protects the state of **Java objects**, while business invariants are enforced by the **database's write contract**.

### 10.3. Calling Multiple Databases Does Not Form a Joint Transaction

MongoDB `ClientSession` does not cover Redis, Cassandra, or Neo4j. A Neo4j transaction does not automatically roll back a Cassandra statement that just succeeded. A Java service sharing four drivers has four separate commit mechanisms.

If the business requires synchronizing derived data across stores, use patterns like transactional outbox, CDC, queues, idempotent consumers, and reconciliation; accept and monitor synchronization lag by design. Sharing a client/pool **does not replace** cross-system consistency design.

## 11. Timeouts, Retries, Backpressure, and Shutdown

### 11.1. Distinguishing Timeout Types

| Situation | Meaning | How to Handle |
|---|---|---|
| **Connect timeout** | Could not establish connection to server | Inspect network/TLS/DNS/availability; cap retry window |
| **Pool acquisition timeout** | Waited too long to borrow a connection | Look for lease leaks, pool exhaustion, or excess concurrency |
| **Request/read timeout** | Command sent, no response within limit | Distinguish slow query, network fault, overloaded server; never assume write did not occur |
| **Application deadline** | Whole request has no remaining time budget | Halt prolonged retry chains; cancel/release tasks as API supports |
| **Graceful shutdown deadline** | Application has bounded time to stop | Stop accepting new requests, drain work, then close shared resources |

**A write timeout does not tell you whether the write occurred.** The server may have committed the command while the response was lost. Blind retries can duplicate orders or charge payments multiple times.

### 11.2. Retries Are Only Safe When Operation Semantics Are Clear

Key principles:

- For **reads**, bounded retries are usually easier to control, though load, consistency level, and deadlines still apply.
- For **writes**, use idempotency keys, version conditions, or driver retryable writes/transaction retries within their supported scope.
- Do not arbitrarily wrap an outer retry loop around callbacks that the driver already retries internally; understand total execution counts and external side effects.
- Use backoff with jitter, cap attempt counts, and maintain a shared deadline; avoid "retry storms" when the database is already overloaded.
- If the pool is saturated, rejecting or shedding concurrency at the application layer is usually safer than growing an unbounded queue.

### 11.3. Managing Async Lifecycles With Clear Ownership

In Java, the following is a **lifecycle bug** when using short-lived resources:

~~~java
// Conceptually broken: the future keeps running after the scope closes.
try (Session session = driver.session()) {
    return startAsyncWorkUsing(session);
}
~~~

Upon leaving `try`, the session closes while the async work may not have finished. The right approach is managing the session in the async chain's completion/finalizer handler, closing it upon completion/error/cancellation, using the driver's async/reactive APIs and matching cleanup hooks. With Neo4j's synchronous `Session`, avoid running parallel tasks on it across multiple threads.

If bridging between blocking and reactive code, establish clear boundary adapters and ownership of resource release; never hold a pool-borrowed connection inside an unbounded async queue.

## 12. Designing Safe Configuration and Operations

### 12.1. Centralize Configuration by Resource, Not Scattered Across Repositories

Configurations should use clear names and units:

~~~yaml
# Conceptual example: application-defined keys, not a standard
# configuration shared natively by all drivers.
nosql:
  mongo:
    uri: "${MONGO_URI}"
    pool-max-size: 80
    pool-wait-timeout-ms: 2000
  redis:
    uri: "${REDIS_URI}"
    operation-timeout-ms: 1000
  cassandra:
    contact-points: "${CASSANDRA_CONTACT_POINTS}"
    local-datacenter: "${CASSANDRA_DC}"
  neo4j:
    uri: "${NEO4J_URI}"
    database: "neo4j"
    acquisition-timeout-ms: 2000
~~~

Time/pool values only illustrate how to express **configuration units**. To apply them, map each key to the exact driver configuration API, verify the version, and load-test. In particular, drivers use different timeout names and may require configuring connect, request, acquisition, and overall deadlines together.

Protect URIs, usernames, passwords, TLS certificates, and authentication tokens via a secret manager or secure configuration mechanism; never print full connection strings in logs or API error payloads. Shared resources must align with the right **authentication/tenant scope**: a broadly privileged client can be misused if business-layer authorization checks are missing.

### 12.2. Metrics to Verify Effective Resource Sharing

| Metric | How to Interpret |
|---|---|
| Connection/pool utilization | How many connections are active/idle, and how many requests are waiting? |
| Connection acquisition time | If rising, the pool may be undersized, leaking connections, or backend is slow |
| Command latency p50/p95/p99 | Measure distribution, not just averages |
| Error/timeout/retry counts | Separates infrastructure errors, query bugs, and retry storms |
| Cassandra in-flight requests / node latency | Pinpoints node vs. client bottlenecks instead of creating extra sessions |
| MongoDB pool checkout wait / command metrics | Tracks per-pool behavior and wait times alongside server metrics |
| Redis slowlog/latency, active leases | Diagnoses heavy commands and connection starvation |
| Neo4j connection acquisition / query profile | Correlates pool waits with long-running queries/transactions |
| Resource leak / shutdown errors | Catches unclosed cursors/sessions/leases or clients closed prematurely |

Alongside client metrics, monitor server metrics: connection counts, CPU, memory, slow queries, saturation, and replication errors. **A pool is a resource-control mechanism, not an accelerator that fixes slow queries.**

## 13. Practice Scenarios and Answers

**Scenario 1 — MongoDB:** A Spring singleton `OrderService` holds a `MongoCollection` field and a `ClientSession` field, and multiple requests invoke it concurrently. Which part is inappropriate?

**Answer:** `MongoCollection` can be shared; `ClientSession` must be created locally within the scope of a unit of work/transaction and never held as a concurrently shared singleton.

**Scenario 2 — Jedis:** 100 threads call `cache.get` against one `JedisPool`. Each call obtains `Jedis` via `getResource()` and closes it via try-with-resources. Is this sound?

**Answer:** Sound in terms of lifecycle and thread safety for this API style. Still verify max pool size, wait timeout, queue limits, and server latency; 100 threads can queue behind a small pool.

**Scenario 3 — Lettuce:** One `StatefulRedisConnection` is used for independent `GET` commands while another thread starts `MULTI`. Does anything need to change?

**Answer:** Yes. Independent commands can share a connection, whereas transactions maintain state on the connection; use a dedicated connection for the transaction so commands from other requests cannot interleave.

**Scenario 4 — Cassandra:** Every HTTP request calls `CqlSession.builder().build()` and then `close()` after one `SELECT`. Is this optimal?

**Answer:** No. `CqlSession` is a thread-safe shared object managing connections and topology; create it once at startup, reuse it, and close it at shutdown.

**Scenario 5 — Neo4j:** A singleton repository holds `Driver`, and each method creates its own `Session` using `try-with-resources`. Is this valid?

**Answer:** Valid for synchronous execution flows. Results must be read/mapped within the session scope, and transaction callbacks may be retried so non-idempotent external side effects must be avoided.

**Scenario 6 — Transactions:** Two requests both call `stock = read(); write(stock - 1)` over a thread-safe client. Is the result always correct?

**Answer:** No. Client thread safety does not guarantee atomic read–modify–write. Conditional updates or appropriate atomic operations, retry management, and business invariants are required.

### Practical Exercise

Build a Java service with four repositories (MongoDB, Redis, Cassandra, Neo4j) and verify:

1. Create clients/drivers/pools only at startup and close them at shutdown; invoke repositories across many requests without creating extra pools.
2. Send 200 concurrent read requests using MongoDB and Cassandra; observe connection counts, timeouts, and p95/p99 response times.
3. With Jedis, verify every `getResource()` calls `close()` even when exceptions are thrown; with Lettuce, keep normal commands separate from transaction connections.
4. With Neo4j, create a separate session per call; intentionally throw exceptions inside a transaction and verify resource closure and expected retry behavior.
5. Simulate temporary disconnections, observe acquisition timeouts, retries, and shutdown duration; verify no async tasks attempt to use already-closed resources.

Do not copy fixed request counts or pool sizes from examples straight into production. Set targets according to real SLAs, traffic, and environment constraints.

## 14. Key Takeaways

- **MongoDB:** share `MongoClient`, `MongoDatabase`, and `MongoCollection`; scope `ClientSession` and `MongoCursor` locally.
- **Redis Jedis:** share `JedisPool` or `JedisPooled`; borrow and return raw `Jedis` per operation. **Redis Lettuce:** client and normal connections can be shared, while transactions/blocking/Pub-Sub require dedicated management.
- **Cassandra:** share `CqlSession` and `PreparedStatement`; create bound values/builders per request rather than creating sessions per CQL statement.
- **Neo4j:** share `Driver`; open `Session`/`Transaction` per unit of work and consume `Result` before closing.
- **Thread safety, connection pooling, and transactions are three distinct responsibilities.** Building a correct, scalable Java NoSQL layer requires designing all three: resource scope, load bounds, and business consistency rules.
