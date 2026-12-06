# Initializing Clients per Application Lifecycle and Releasing on Shutdown

In a Java application, each request may need to read from or write to MongoDB, Redis, Cassandra, or Neo4j, yet **you should not create a new database client for every request**. Clients typically manage connection pools, topology, threads, and background resources. Conversely, sessions, cursors, and connections borrowed from a pool may need to be released immediately after an operation. Choosing the wrong scope for these objects leads to unbounded connection growth, pool exhaustion, incomplete transactions, and errors during application shutdown.

This lesson belongs to the **Connection and Configuration** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module. In the context of Java accessing NoSQL document (MongoDB), key-value (Redis), wide-column (Cassandra), and graph (Neo4j) models, we must manage client lifecycles alongside connection configuration, consistency, transactions, scaling, and error handling.

After this lesson, you will be able to:

- Distinguish resources that live for the **application lifecycle** from resources scoped to **a single request/transaction**.
- Initialize and close clients for the MongoDB Java Driver, Lettuce/Jedis, Cassandra Java Driver, and Neo4j Java Driver.
- Understand how **instantiating a client object** differs from **confirming an active connection**.
- Use try-with-resources, Spring Beans, and Dependency Injection with proper ownership.
- Plan **graceful shutdown** so in-flight work finishes before closing database clients.
- Test pool exhaustion, cursor/session leaks, timeouts, and uncertain state after writes.

## 1. Ownership Rule: The Component That Creates and Manages a Resource Is Responsible for Closing It

A primary client may need to open multiple sockets, refresh node metadata, authenticate, and maintain a connection pool. Creating a new one on every request both increases latency and forces the server to handle unnecessary connections.

Design rules:

1. The **bootstrap or application container** initializes the client and determines configuration/credentials.
2. **Services/adapters** receive the client via constructor or Dependency Injection and use it for reads/writes.
3. **Services/adapters** only close short-lived resources that they themselves open or borrow, such as cursors, sessions, or pooled connections.
4. The **bootstrap/container**—the owner—closes shared clients after stopping tasks that depend on them.

~~~mermaid
flowchart TD
    A["Application starts"] --> B["Load config and secrets"]
    B --> C["Initialize long-lived clients"]
    C --> D["Check readiness if needed"]
    D --> E["Receive request / message / job"]
    E --> F["Open or borrow short-lived resource"]
    F --> G["Query / transaction / process result"]
    G --> H["Close or return short-lived resource"]
    H --> E
    E -.->|"Receive shutdown signal"| I["Stop accepting new work"]
    I --> J["Drain or cancel in-flight work in a controlled way"]
    J --> K["Close long-lived clients / pools"]
    K --> L["Process exits"]
~~~

**One shared client** means one client per identical connection configuration within the application scope, not that all clusters and credentials must share a single instance. If the application accesses multiple clusters, tenants, or identities, multiple clients with separate owners may be required.

## 2. How Do Client, Connection, Session, and Cursor Differ?

| Resource | Role | Typical Lifecycle | How to Release |
| --- | --- | --- | --- |
| **Primary Client / Driver** | Manages config, routing, pools, background threads | Application singleton or one instance per target config | **close()** or **shutdown()** when the owner stops |
| **Physical connection** | Socket to the server | Reused by the driver/pool | Usually left to the driver/pool to manage |
| **Pooled connection** | Temporarily holds a connection for a task | One operation or unit of work | **close()** typically returns it to the pool, depending on API |
| **Session/transaction** | Tracks access/transaction state | One unit of work | Commit/rollback and close via the proper API |
| **Cursor / result stream** | Iterates over results, may hold server-side resources | While actively consuming results | Close when stopping iteration early or after consumption |
| **Spring Template/Repository** | Abstracts data operations | Spring-managed bean | Spring manages the underlying dependencies |

You cannot assume two classes both named **Session** or **Connection** share the same thread-safety rules. Check the documentation for the exact driver and Java type.

## 3. Lifecycle Matrix for MongoDB, Redis, Cassandra, and Neo4j

| Database System | Shared Long-Lived Component | Narrow-Scoped Component | When to Close? |
| --- | --- | --- | --- |
| **MongoDB** | **MongoClient**, thread-safe; MongoDatabase/MongoCollection are lightweight handles | **MongoCursor**, **ClientSession** for transactions/causal consistency | Close cursor/session after use; **MongoClient.close()** at application shutdown |
| **Redis + Lettuce** | **RedisClient**; **StatefulRedisConnection** can be shared for suitable operations | Dedicated connection when blocking/transactions/isolation are needed | Close owned connections, then **RedisClient.shutdown()** |
| **Redis + Jedis** | **JedisPool** or pooled client depending on API/version | **Jedis** borrowed from the pool for a scope | Close borrowed Jedis to return it to the pool, then close the pool |
| **Cassandra** | **CqlSession**, thread-safe, shared across requests | Paginated results, async operations that must finish before closing | **CqlSession.close()** after work finishes |
| **Neo4j** | **Driver**, thread-safe, shared | **Session** and transactions per unit of work; do not share Session arbitrarily across threads | Close session when done, close Driver at application shutdown |

In Lettuce, **StatefulRedisConnection** can be shared across many regular commands per the API characteristics, while connections with transaction state, blocking operations, or pub/sub need separate design. With traditional Jedis, **do not share a borrowed Jedis instance across multiple threads**; borrow and return it to the pool. With Neo4j, Driver and Session have distinctly different lifecycles.

## 4. Creating a Client Does Not Guarantee the Database Is Ready

Some clients only perform real network communication on the first command, or initialize connections asynchronously. For example:

~~~java
MongoClient client = MongoClients.create(uri);
~~~

This snippet creates a MongoDB client; **it is not proof** that collections, read/write permissions, indexes, transactions, or failover work. A basic check command:

~~~java
client.getDatabase("admin")
    .runCommand(new org.bson.Document("ping", 1));
~~~

A successful ping only proves the connectivity probe was served at that moment. Similarly, Redis has **PING**, Neo4j Driver has **verifyConnectivity()**, and Cassandra can confirm reachability via session creation/appropriate operations. For applications needing transactions, specific consistency, or particular queries, dedicated functional tests are still required.

### Choosing a Startup Policy

| Policy | When Is It Appropriate? | Things to Watch Out For |
| --- | --- | --- |
| **Fail-fast** | The database is mandatory for all functionality; want to detect wrong endpoints/credentials early | Transient errors can trigger restart loops; must cap timeouts and retries |
| **Start process then report unready via readiness** | Want the process running for observability and self-recovery when the DB returns | Health checks must not create abnormal load; must stop receiving traffic while unready |
| **Lazy initialization** | The database is used only by optional or rarely invoked features | The first request may be slow or fail late; handle concurrent initialization |

**Readiness** decides whether to accept new requests; **liveness** assesses whether the process is still running. Do not automatically kill/restart the application whenever a database temporarily drops connectivity, as this can add load to an already struggling database.

## 5. Plain Java: MongoClient Lives With the Program

The self-contained example below uses the synchronous MongoDB Java Driver. **main** creates the client and owns the responsibility for closing it; **CustomerStore** receives the client and only uses it.

~~~java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import org.bson.Document;

import static com.mongodb.client.model.Filters.eq;

public final class MongoApp {
    public static void main(String[] args) {
        String uri = System.getenv("MONGODB_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException("Missing MONGODB_URI");
        }

        // The owner closes the client when the program finishes or fails.
        try (MongoClient client = MongoClients.create(uri)) {
            client.getDatabase("admin")
                .runCommand(new Document("ping", 1));
            CustomerStore store = new CustomerStore(client);
            System.out.println(store.findEmail("cus-42"));
        }
    }
}

final class CustomerStore {
    private final MongoCollection<Document> collection;

    CustomerStore(MongoClient client) {
        this.collection = client
            .getDatabase("shop")
            .getCollection("customers");
    }

    String findEmail(String id) {
        Document doc = collection.find(eq("_id", id)).first();
        return doc == null ? null : doc.getString("email");
    }
}
~~~

**CustomerStore does not call client.close()** because it does not own the client. **try-with-resources** in **main** closes the client even if a query throws an error. In a long-running HTTP service, the owner is not each HTTP method, but the application's startup/DI container and shutdown phase.

Avoid this pattern inside a request handler:

~~~java
// Wrong lifecycle scope for a long-running web service:
try (MongoClient client = MongoClients.create(uri)) {
    return client.getDatabase("shop")
        .getCollection("customers")
        .find(eq("_id", id))
        .first();
}
~~~

It repeatedly creates and closes clients and pools on every request. **Try-with-resources itself is not wrong**; the problem is opening a long-lived resource in too narrow a scope. For a one-shot CLI tool, try-with-resources around the client is completely appropriate.

### Cursors and Transactions Have Their Own Scope

When iterating over MongoDB data, you can use **MongoCursor**:

~~~java
import com.mongodb.client.MongoCursor;
import org.bson.Document;

try (MongoCursor<Document> cursor = collection.find().iterator()) {
    while (cursor.hasNext()) {
        process(cursor.next());
    }
}
~~~

Here, **collection** is assumed to be injected and **process(Document)** handles each document. Closing the cursor frees resources even if iteration stops before exhausting the results. Similarly, **ClientSession** must be closed within the transaction scope; closing the application-wide client does not substitute for managing short-lived sessions.

## 6. Redis with Lettuce: Distinguishing RedisClient and Connection

A Lettuce client manages background resources; a connection can be shared for suitable commands or provisioned separately when isolation is needed.

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;

public final class RedisApp {
    public static void main(String[] args) {
        String uri = System.getenv("REDIS_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException("Missing REDIS_URI");
        }

        RedisClient client = RedisClient.create(uri);
        try (StatefulRedisConnection<String, String> connection =
                 client.connect()) {
            System.out.println(connection.sync().ping());
            connection.sync().setex("session:42", 1800, "active");
        } finally {
            client.shutdown();
        }
    }
}
~~~

This short program exits in the order **close StatefulRedisConnection → shutdown RedisClient**. In an API server, the owner keeps RedisClient and long-lived connections when appropriate, while requests just execute commands. If a task requires stateful transactions or blocking commands, do not automatically make it share the same connection used by all requests. Inspect Lettuce's capabilities and an appropriate pooling policy.

A note on semantics: a long-lived client does not automatically guarantee that **SETEX** is durable as required. Persistence, replication, failover, and write guarantees of the Redis engine depend on configuration. After a timeout, retrying non-idempotent commands requires a business policy.

## 7. Redis with Jedis: Borrowing and Returning Connections

Example using the traditional **JedisPool**:

~~~java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;
import java.net.URI;

public final class JedisApp {
    public static void main(String[] args) {
        String uri = System.getenv("REDIS_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException("Missing REDIS_URI");
        }

        try (JedisPool pool = new JedisPool(URI.create(uri))) {
            try (Jedis jedis = pool.getResource()) {
                System.out.println(jedis.ping());
            } // close() returns the borrowed resource to the pool.
        } // Closes the pool after all tasks have finished.
    }
}
~~~

Constructors and URI configuration options vary by Jedis version; choose a version compatible with the deployment's TLS/auth. The rule remains constant: **JedisPool lives for the application lifecycle**, and each unit of work borrows a **Jedis** instance and returns it to the pool via **close()**, even when an exception occurs. Forgetting to return a connection can exhaust the pool and cause subsequent requests to wait or time out.

## 8. Cassandra: CqlSession Is Shared Across Queries

**CqlSession** from the Apache Cassandra Java Driver is a long-lived component that manages cluster metadata and connections to nodes. It is designed to be shared across threads rather than created anew per CQL query.

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import java.net.InetSocketAddress;

public final class CassandraApp {
    public static void main(String[] args) {
        try (CqlSession session = CqlSession.builder()
                .addContactPoint(
                    new InetSocketAddress("127.0.0.1", 9042))
                .withLocalDatacenter("datacenter1")
                .build()) {

            PreparedStatement select = session.prepare(
                "SELECT event_id FROM activity.events_by_user "
                    + "WHERE user_id = ?"
            );
            ResultSet rows =
                session.execute(select.bind("user-42"));
            rows.forEach(row ->
                System.out.println(row.getUuid("event_id"))
            );
        }
    }
}
~~~

The code assumes an existing keyspace **activity**, a table **events_by_user** with **user_id** as an appropriate partition key, **event_id** as a UUID, and a real local datacenter named **datacenter1**. Other environments require configuring contact points, datacenter, TLS, and authentication. **PreparedStatement** instances should be prepared and reused for recurring queries; there is no need to create a new CqlSession to prepare statements.

**CqlSession.close()** must occur after operations using the session have completed or been canceled per policy. With paginated and async results, do not close the session while page fetches or futures are still running. The driver will not automatically fix a poorly designed partition key or wrong consistency level.

## 9. Neo4j: Application-Scoped Driver, Operation-Scoped Session

**Neo4j Driver** can be shared across threads; **Session** must not be shared arbitrarily across threads. Each request/unit of work can open a session, run queries or transactions, and close the session once results are consumed.

~~~java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;
import org.neo4j.driver.Session;
import org.neo4j.driver.Values;
import java.util.List;

public final class Neo4jApp {
    public static void main(String[] args) {
        String uri = System.getenv("NEO4J_URI");
        String user = System.getenv("NEO4J_USER");
        String password = System.getenv("NEO4J_PASSWORD");
        if (uri == null || user == null || password == null) {
            throw new IllegalStateException("Missing Neo4j configuration");
        }

        try (Driver driver = GraphDatabase.driver(
                uri, AuthTokens.basic(user, password))) {
            driver.verifyConnectivity();
            System.out.println(findContacts(driver, "user-42"));
        }
    }

    static List<String> findContacts(Driver driver, String personId) {
        try (Session session = driver.session()) {
            return session.executeRead(tx ->
                tx.run(
                    "MATCH (p:Person {id: $id})-[:KNOWS]->(f:Person) "
                        + "RETURN f.id AS id",
                    Values.parameters("id", personId)
                ).list(row -> row.get("id").asString())
            );
        }
    }
}
~~~

The session is closed after the transaction consumes the results; the Driver is only closed at the end of the program lifecycle. In a server, the Driver should be owned by the bootstrap or DI container. **verifyConnectivity()** helps detect connection errors at startup, though it does not verify all Cypher queries, access permissions, or traversal performance.

Note on Neo4j's retryable transaction API: the callback may be re-executed by the driver on transient errors. Do not perform side effects outside the database inside the callback (such as sending emails or charging payments) unless idempotency/reconciliation rules are in place.

## 10. Spring Boot: ApplicationContext Manages Clients

In a Spring Boot application, the appropriate starters/auto-configuration can create beans such as **MongoClient**, **RedisConnectionFactory**, **CqlSession**, or **Neo4j Driver**, depending on the module and version used. **MongoTemplate**, **StringRedisTemplate**, repositories, and adapters receive dependencies via injection. When the ApplicationContext stops, Spring manages the lifecycle of beans it owns.

Do not simultaneously enable auto-configuration and create separate custom clients in each service. Before declaring a bean yourself, check which clients the framework already owns and how they are configured.

### Example: Registering a MongoClient Bean Manually

~~~java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;

@Configuration(proxyBeanMethods = false)
public class MongoClientConfiguration {
    @Bean(destroyMethod = "close")
    MongoClient mongoClient(Environment environment) {
        String uri =
            environment.getRequiredProperty("app.mongodb.uri");
        return MongoClients.create(uri);
    }
}
~~~

Beans default to **singleton scope** within an ApplicationContext; when the context closes, Spring calls **close()** as configured. The adapter uses the client without closing it:

~~~java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import org.bson.Document;
import org.springframework.stereotype.Repository;

@Repository
public class CustomerMongoAdapter {
    private final MongoCollection<Document> customers;

    public CustomerMongoAdapter(MongoClient client) {
        this.customers = client.getDatabase("shop")
            .getCollection("customers");
    }

    // Read/write methods use customers.
    // Do not call client.close() here.
}
~~~

When using Spring Data Redis, **RedisConnectionFactory** typically manages connections; an application using **RedisTemplate** does not need to create a RedisClient per service. If you create a Lettuce RedisClient bean manually, you must configure the appropriate **shutdown()** call. For Cassandra CqlSession or Neo4j Driver, you can declare custom beans with the appropriate destroy callbacks if specialized configuration is needed. **Never close a resource owned by another component.**

### Spring Boot Graceful Shutdown

An illustrative configuration:

~~~yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
~~~

The 30-second duration is just an example; size it according to load, request duration, and the deployment environment's termination grace period. When graceful shutdown is enabled, the web server stops accepting new requests and waits for in-flight processing per policy. However, **message consumers, schedulers, background workers, CompletableFutures, or reactive streams** are not automatically guaranteed to finish solely by HTTP settings: they must be integrated into the lifecycle with an explicit draining mechanism.

If workers are still running when Spring begins destroying MongoClient or CqlSession, operations can fail because the client is already closed. Manage dependencies and lifecycle ordering so that **workers stop first, and clients close afterward**.

## 11. In What Order Should a Long-Running Service Shut Down?

When an application receives a termination signal (such as SIGTERM), a shutdown sequence should include:

1. **Stop accepting new work:** transition readiness per the deployment mechanism, stop polling messages or stop the HTTP listener; account for load-balancer update propagation delay.
2. **Drain in-flight work:** wait with a bounded timeout for HTTP requests, batches, messages, and async tasks that have already started.
3. **Complete transactions/cursors:** commit or roll back cleanly; close ClientSession, Neo4j Session, MongoCursor, and return borrowed connections to the pool.
4. **Close long-lived resources:** close connections/pools owned by the application and call **close()** or **shutdown()** on MongoClient, RedisClient, CqlSession, and Neo4j Driver per their APIs.
5. **Exit the process:** verify processing state and resource-closure metrics/logs; ensure no remaining tasks depend on closed clients.

~~~mermaid
sequenceDiagram
    participant O as Orchestrator
    participant A as Java App
    participant W as Worker / Request
    participant C as DB Client
    participant DB as Database
    O->>A: SIGTERM
    A->>A: Stop accepting new work
    A->>W: Wait or cancel in a controlled way
    W->>C: Final transaction / query
    C->>DB: Operation
    DB-->>C: Result
    W->>W: Close session, cursor, borrowed connection
    W-->>A: Completed
    A->>C: close() / shutdown()
    C-->>A: Release resources
    A-->>O: Process exits
~~~

Never wait indefinitely. If a task takes longer than the allowed shutdown window, design **checkpoints**, repeatable message handling, idempotent retries, or compensating mechanisms. For write operations, timeouts or disconnections can happen **after the server has executed the command**; blind retries can create duplicate data.

## 12. Startup Failures, Timeouts, and Reconnects

| Situation | What to Do | What Not to Assume |
| --- | --- | --- |
| Client created, yet queries fail | Verify DNS/network/TLS/auth, node selection, permissions, and timeouts | Constructor returning proves the DB is ready |
| Startup fails after creating some clients | Close previously initialized resources via try/finally or container lifecycle | Process exit will always clean up resources properly |
| Pool exhausted under load | Check pool wait, leased connections, missing close calls, slow queries | Simply increasing pool size will fix the problem |
| Timeout during a write | Classify the operation and verify state when possible; design idempotency | Timeout means the server did not write |
| Database failover | Let the driver refresh topology/reconnect as supported; cap retries and timeouts | Auto-reconnect guarantees every request executes exactly once |
| Credentials rotated | Evaluate refresh mechanisms or controlled client recreation, draining the old client | Updating environment variables updates every live connection |
| Client closed while workers still run | Inspect shutdown ordering and in-flight tasks | Closing the pool before workers does not affect requests |

Distinguish these timeouts: **connect timeout**, **server selection/discovery timeout**, **acquire-from-pool timeout**, and **request/command timeout**. Names and behaviors differ by driver. Set bounds based on real latency budgets, combined with metrics such as p95/p99, pool wait, and retry rate. Too large a pool can overload the DB; too small a pool creates a bottleneck in Java.

### Async/Reactive-Specific Issues

When an API returns a **CompletableFuture**, **CompletionStage**, **Mono**, **Flux**, or Publisher, the Java method returning **does not mean the database operation has finished**. Do not close the client while futures/streams are still in-flight. The proper shutdown sequence is to stop issuing new tasks, await completion/cancellation per policy, and close resources last. Avoid running blocking DB commands directly on the event loop.

## 13. Verifying Lifecycle with Realistic Scenarios

| Test Case | What to Observe |
| --- | --- |
| 10,000 consecutive requests on the same instance | Client and socket counts do not grow with request count |
| Concurrent load near peak | Pool wait and connection counts stabilize rather than growing indefinitely |
| Exception mid-transaction/query | Session/cursor/borrowed connection is closed or returned |
| Cancel mid-iteration | Cursor/result does not hold resources beyond its scope |
| Brief database disconnect | Bounded timeouts, bounded retries, application recovers per policy |
| SIGTERM mid-request | Stops accepting new work; in-flight requests finish/cancel cleanly before closing clients |
| Partial startup failure | Already-created clients are released; the original error is not masked |

Monitor **active/idle pool counts**, open connections, pool wait time, background threads, in-flight requests, unclosed sessions/transactions, reconnect counts, and **client closed** errors. Combine Java and database metrics to separate application resource leaks from server bottlenecks.

### Common Error Example with Neo4j Session

~~~java
// BUG: Session is not closed if the query or result processing fails.
Session session = neo4jDriver.session();
return session.run(
    "MATCH (p:Person) RETURN count(p) AS total"
).single().get("total").asLong();
~~~

Fix with an explicit scope:

~~~java
try (Session session = neo4jDriver.session()) {
    return session.run(
        "MATCH (p:Person) RETURN count(p) AS total"
    ).single().get("total").asLong();
}
~~~

Here, **neo4jDriver** is a client initialized by an external owner. The method is only responsible for closing its own session, even if an exception occurs.

## 14. Choosing by Deployment Environment

| Environment | Appropriate Lifecycle |
| --- | --- |
| One-shot CLI tool | Create client in **main**, use try-with-resources, close when the command finishes |
| Spring Boot REST API | Application-scoped client/connection factory beans, injected into adapters, graceful shutdown |
| Continuous message consumer | Shared client; stop consuming messages, finish in-flight work, acknowledge appropriately, then close |
| Multi-batch job | Initialize client before the loop; reuse across batches; close after all batches/futures complete |
| Multiple clusters or multiple credentials | Separately named and owned clients; each client has a clear lifecycle |
| Serverless with runtime reuse | Reuse clients across invocations if platform/driver permits, while tolerating abrupt runtime termination |

In an application already using Dependency Injection, there is no need to invent a new **global mutable singleton** solely to hold MongoClient or Neo4j Driver. The key boundary is **who owns it, who uses it, and when it closes**.

## 15. Self-Check Exercises

**Scenario 1.** Every HTTP request calls **MongoClients.create(...)** inside try-with-resources. The code closes the client, yet latency and socket counts still rise. What is the cause and how do you fix it?

**Scenario 2.** Three services are each injected with **Neo4j Driver**. Each method opens a **Session** and closes it when done. Should you close the Driver after each method or store a single Session in a singleton service?

**Scenario 3.** A worker uses **JedisPool.getResource()** and exits via an exception without calling close on Jedis. Why can the pool become exhausted?

**Scenario 4.** A Cassandra consumer receives SIGTERM and closes CqlSession while write futures are still running. What risks arise?

**Scenario 5.** MongoClient is created successfully, but the ping command fails. What is proven? If every endpoint requires MongoDB, how should readiness reflect this?

**Scenario 6.** After a Redis failover, the application loses the response to an **INCR** command. Should it retry indefinitely because the client supports reconnect?

**Scenario 7.** An application uses **StringRedisTemplate**, yet each service also creates its own RedisClient. Which ownerships and pools need to be investigated?

### Suggested Answers

1. Every request is creating and destroying a new pool. Move the client to bootstrap or a singleton bean, inject it into adapters, and close it only at application shutdown.
2. The Driver lives for the application and is closed by its owner at shutdown. Sessions are short-lived and not arbitrarily shared across multiple threads.
3. The resource is never returned to the pool, so subsequent requests wait or time out. Use try-with-resources for borrowed Jedis instances.
4. In-flight writes can fail or have uncertain commit status. Stop consuming new messages, drain/await futures, acknowledge or retry based on idempotency, then close the session.
5. Client instantiation does not prove database availability. A failed ping indicates the readiness check did not pass; if the DB is mandatory, readiness generally should not report ready.
6. No. **INCR** is not idempotent; the command may have executed even if the response was lost. Mechanisms to avoid duplication or business decisions for uncertain outcomes are needed.
7. Verify the Spring-created RedisConnectionFactory, connection/pool counts, which component owns each RedisClient, why direct access is needed, and the shutdown order.

## Key Takeaways

**Primary clients live for the application; sessions, cursors, or borrowed connections live for a unit of work.** MongoClient, RedisClient/JedisPool, CqlSession, and Neo4j Driver are typically reused. In Spring, prefer clients managed by ApplicationContext and closed during the destroy phase; in plain Java, the owner uses try-with-resources or try/finally at the appropriate scope. When stopping a service, stop accepting new work, finish or cleanly cancel in-flight operations, release short-lived resources, and only then close long-lived clients. This rule keeps NoSQL applications stable under high load, failovers, or new deployments.
