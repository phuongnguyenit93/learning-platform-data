# Configuring Timeouts for Connect, Acquire, and Operation Execution

## 1. Why Must Timeout Types Be Distinguished?

In a Java application, a data-read request can be slow even when the query itself takes only a few milliseconds on the server. Latency also comes from DNS, TCP/TLS, finding the right server, waiting for a connection resource, request queueing, data transfer, and response decoding.

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java applications access document (MongoDB), key-value (Redis), wide-column (Cassandra), and graph (Neo4j) NoSQL models. Each driver structures resources differently, yet all must answer three core questions:

1. **Connect:** how long to wait to establish a network connection to a node?
2. **Acquire connection or execution capacity:** how long to wait for a resource ready to send the request when the pool or queue is full?
3. **Execute operation:** after sending the request, how long to wait for a response before the client stops waiting?

These three limits are only **components** of a latency policy. The application also needs an **overall deadline** for the business call, especially when multiple operations or retries are involved.

**Learning objectives:** after this lesson, learners can distinguish waiting phases, configure Java drivers according to their actual mechanisms, observe and classify timeouts, test slow scenarios, and design retry policies that do not corrupt data.

### Where Does a Slow Request Spend Time?

~~~mermaid
flowchart LR
    A[HTTP request] --> B[Select endpoint / node]
    B --> C[Establish TCP / TLS if needed]
    C --> D[Acquire connection or execution slot]
    D --> E[Send command and wait for server]
    E --> F[Read result / mapping]
    F --> G[HTTP response]
    H[Overall deadline] -. bounds time .-> B
    H -. bounds time .-> D
    H -. bounds time .-> E
    H -. bounds time .-> F
~~~

This diagram illustrates *logical* phases. In practice, a driver may hold pre-opened connections, select a node before acquiring a connection, connect in the background, or multiplex multiple requests on a single connection. Not every request goes through every step, nor does every driver expose a separate timeout for each step.

## 2. Vocabulary: Connect, Acquire, Execute, Deadline

| Limit | What Phase Does It Bound? | If Exceeded | Common Misconception |
|---|---|---|---|
| **Connect timeout** | Establishing a new network connection to host/port; additional sub-steps vary by driver | Fails to establish connection within allowed time | "Having connect timeout bounds the entire query too" |
| **Server selection / discovery timeout** | Selecting a suitable server by topology, role, and cluster state | Cannot find an eligible endpoint for the operation | Confused with TCP connect timeout |
| **Connection acquisition / pool wait timeout** | Waiting for an available connection in the pool or equivalent execution capacity | Pool out of resources or waited too long | Confused with query execution time |
| **Read/socket timeout** | Waiting on socket-level I/O per driver semantics | A network read exceeded the limit | Treating it as the deadline for the *entire* query |
| **Request/operation timeout** | Time the driver allocates to an operation or specific operation steps | Client stops waiting and reports an error | Assuming the server stopped executing |
| **Transaction timeout** | Transaction execution time per supported mechanism | Transaction is bounded/aborted per specific semantics | Assuming operations across all datastores share one transaction |
| **Overall deadline (end-to-end)** | Entire business flow: queueing, database calls, retries, mapping, and response | System stops waiting and returns a controlled outcome | Thinking configuring one driver timeout is enough |

A limit such as <code>connectTimeout=1s</code> does not mean the caller is guaranteed a response in exactly 1 second. The driver might try multiple addresses, switch nodes, wait on server selection, or perform additional retries. Conversely, an already-open connection means connect timeout may not participate in that request's latency at all.

### Connect Timeout and TLS Handshake

TCP connect, DNS resolution, and TLS handshake are distinct steps. Some libraries set a timeout specifically for socket connect, while others have separate handshake limits or fold them into another timer. Do not assume a property named <code>connectTimeout</code> covers the full DNS → TCP → TLS → authentication chain. Check the documentation for the exact driver and version, then verify via testing.

### Acquire Timeout and Pool Size

Setting a max pool of 20 connections is insufficient to bound latency under overload. A new request may have to wait for a connection to be returned; without a wait bound, the backlog of tasks grows. Some drivers instead support **multiplexing** multiple calls on one connection, so the relevant limit to control is **pending/in-flight operations** rather than strictly borrowed connections.

### Read Timeout Differs from Total Execution Time

Socket timeout usually applies to a single I/O read wait. A server can send data in multiple chunks so the overall operation exceeds a single read timeout, or the client can time out while the server keeps working. Thus, you need appropriate **operation/request** limits and an overall deadline when the business operation has an SLA.

## 3. Designing a Latency Budget from an SLA

Suppose an endpoint targets completion within **1,500 ms** under a defined target load. An illustrative budget could be:

| Item | Illustrative Max Budget |
|---|---:|
| Input handling and authorization checks | 100 ms |
| Server selection / waiting for connection resource | 250 ms |
| Query execution and receiving data | 700 ms |
| Reserve for one safe retry | 300 ms |
| Mapping, serialization, and sending response | 150 ms |
| **Total** | **1,500 ms** |

This is an example of time allocation, **not a standard configuration** for every application. When a healthy connection is already open, connect time for that request is near zero, whereas during a failover wait times can climb significantly.

### Overall Deadline

At request arrival, set a completion deadline based on a monotonic clock:

~~~java
import java.time.Duration;

final class Deadline {
    private final long deadlineNanos;

    private Deadline(long deadlineNanos) {
        this.deadlineNanos = deadlineNanos;
    }

    static Deadline after(Duration budget) {
        if (budget.isZero() || budget.isNegative()) {
            throw new IllegalArgumentException("budget must be positive");
        }
        long now = System.nanoTime();
        return new Deadline(now + budget.toNanos());
    }

    Duration remaining() {
        long left = deadlineNanos - System.nanoTime();
        return Duration.ofNanos(Math.max(0L, left));
    }

    boolean expired() {
        return remaining().isZero();
    }
}
~~~

Measuring with <code>System.nanoTime()</code> avoids issues from system clock adjustments. This example fits small time budgets inside a single process; multi-service systems must also design deadline propagation over HTTP/messages and handle clock skew limits.

**Rule:** before every attempt or retry, check remaining time. The next attempt's timeout must not exceed the remaining budget; if no time remains, do not issue another database call only to produce a delayed failure.

~~~text
HTTP deadline 1500 ms
  |
  +-- validation 60 ms
  +-- acquire + execute 500 ms --> transient connection error
  +-- backoff 100 ms
  +-- remaining time ~840 ms
        |
        +-- retry only operations proven safe
        +-- bound the next call by remaining time
        +-- reserve time to send response
~~~

If you configure <code>connect=1s</code>, <code>acquire=1s</code>, and <code>execute=2s</code> without an overall deadline, actual duration can far exceed the SLA when phases occur sequentially or retry multiple times.

## 4. There Is No Single "Pool Timeout" Shared Across All Four Drivers

| Technology / Java driver | New Connection | Waiting for Resource | Operation and Execution Limits |
|---|---|---|---|
| **MongoDB Java Driver (sync)** | <code>SocketSettings.connectTimeout</code>; server selection has its own limit | <code>ConnectionPoolSettings.maxWaitTime</code> | Socket I/O timeout; operation/deadline limits depend on version and configuration |
| **Redis Lettuce** | <code>SocketOptions.connectTimeout</code> | Uses shared connections by default in many cases; if an external pool is configured, that pool has its own max wait | Lettuce command timeout; blocking commands need separate consideration |
| **Apache Cassandra Java Driver 4.x** | <code>advanced.connection.connect-timeout</code> | Driver multiplexes requests on connections; uses internal pools, pending requests, and throttling/backpressure rather than borrowing one JDBC connection per query | <code>basic.request.timeout</code> and statement-level timeouts |
| **Neo4j Java Driver** | <code>Config.withConnectionTimeout</code> | <code>Config.withConnectionAcquisitionTimeout</code> | Transaction/query timeouts per API and server configuration |

The table maps **conceptual locations** and does not equate exact parameter semantics across drivers. API names and defaults can change across major versions; pin library versions and verify against that version's documentation before release.

## 5. MongoDB: Server Selection, TCP Connect, Pool Wait, and Read/Write

### 5.1. Four Easily Confused Phases

With the synchronous MongoDB Java Driver, an operation may involve:

1. Selecting an eligible server role (primary/secondary per read preference and topology state).
2. Borrowing a connection from the selected server's pool; waiting if none is free.
3. Creating a new connection if the pool needs to expand, then performing TCP/TLS and authentication.
4. Sending the command and waiting for the server's response.

Because steps can interact and nest, do not infer from a single exception that all elapsed time was spent in only one phase.

### 5.2. Sync Driver Configuration Example

This example uses MongoDB Java Sync Driver classes; the URI is read from an environment variable that may specify hosts, TLS, and authentication:

~~~java
import com.mongodb.ConnectionString;
import com.mongodb.MongoClientSettings;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;

import java.util.concurrent.TimeUnit;

public final class MongoConnectionConfiguration {
    public static MongoClient create() {
        String uri = System.getenv("MONGODB_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException("MONGODB_URI is required");
        }

        MongoClientSettings settings = MongoClientSettings.builder()
                .applyConnectionString(new ConnectionString(uri))
                .applyToClusterSettings(builder ->
                        builder.serverSelectionTimeout(2, TimeUnit.SECONDS))
                .applyToSocketSettings(builder ->
                        builder.connectTimeout(1, TimeUnit.SECONDS)
                               .readTimeout(3, TimeUnit.SECONDS))
                .applyToConnectionPoolSettings(builder ->
                        builder.maxSize(40)
                               .maxWaitTime(500, TimeUnit.MILLISECONDS))
                .build();

        return MongoClients.create(settings);
    }
}
~~~

<code>MongoClient</code> is normally shared over the application lifecycle and closed at shutdown. The code above only creates the client; in many deployments, instantiating the object **does not prove connectivity succeeded**. When a readiness check is required, execute a bounded-time probe command.

Configuration meaning:

| Parameter | Role | When Too Low / Too High |
|---|---|---|
| <code>serverSelectionTimeout</code> | Wait to find an eligible server for the command | Too low: fails during brief failover; too high: requests hang when no eligible primary exists |
| <code>connectTimeout</code> | Limit for establishing a new network connection | Too low: false failures on jittery networks; too high: slow detection of unreachable nodes |
| <code>maxWaitTime</code> | Limit for waiting to borrow a connection from the pool | Too low: failures under traffic spikes; too high: queueing produces a long latency tail |
| <code>readTimeout</code> | Limit for waiting on socket I/O response reads | Does not replace an overall deadline across all operations |
| <code>maxSize</code> | Limit on connections in the pool | Setting too high puts pressure on the database and system resources |

If your application uses a driver version supporting **Client-Side Operation Timeout (CSOT)** or dedicated operation-timeout configuration, prioritize understanding how that mechanism measures time and interacts with legacy timeouts. Do not mix options without reading the exact version's contract.

### 5.3. What Do Read vs. Write Timeouts Indicate?

A read timeout can be treated as a failed call from the application's perspective, whereas a **write** timeout does not prove the server failed to write. For example, <code>insertOne</code> may have already succeeded before the response was lost.

If retrying writes, appropriate idempotency mechanisms are required, such as a stable <code>requestId</code> paired with a unique index, conditional updates, or retryable writes within their supported scope. Driver retryable writes do not automatically make every business workflow idempotent.

### 5.4. Signals to Observe

Track connection pool events (checkout started/succeeded/failed and wait durations), server selection errors, command durations, slow query rates, and replication lag when relevant. If pool wait time climbs while server-side query time stays flat, raising query timeouts will not address the root cause; inspect pool size, concurrency, and commands holding connections too long.

## 6. Redis Lettuce: Connect Timeout vs. Command Timeout and Optional Pooling

### 6.1. Lettuce Typically Uses Shared Connections

Lettuce supports stateful connections with synchronous, asynchronous, and reactive APIs. For normal commands, one connection can be shared across multiple threads; it does not necessarily get borrowed from a pool per request. Blocking operations, transactions, or connection-state changes may require separate connections by design.

Therefore, "Redis connection acquisition timeout" only has a clear meaning if the application **actually uses a pool** or some concurrency-limiting layer. Without a pool, monitor command timeout, queueing time, and reconnect delay.

### 6.2. Lettuce Example with Connect and Command Timeouts

~~~java
import io.lettuce.core.ClientOptions;
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisURI;
import io.lettuce.core.SocketOptions;
import io.lettuce.core.api.StatefulRedisConnection;
import java.time.Duration;

public final class RedisConnectionConfiguration {
    public static void main(String[] args) {
        String rawUri = System.getenv("REDIS_URI");
        if (rawUri == null || rawUri.isBlank()) {
            throw new IllegalStateException("REDIS_URI is required");
        }

        RedisURI uri = RedisURI.create(rawUri);
        RedisClient client = RedisClient.create(uri);

        client.setOptions(ClientOptions.builder()
                .socketOptions(SocketOptions.builder()
                        .connectTimeout(Duration.ofMillis(600))
                        .build())
                .build());

        client.setDefaultTimeout(Duration.ofSeconds(2));

        try (StatefulRedisConnection<String, String> connection =
                     client.connect()) {

            String value = connection.sync().get("order:ord-101");
            System.out.println(value == null ? "CACHE_MISS" : value);
        } finally {
            client.shutdown();
        }
    }
}
~~~

<code>connectTimeout</code> in socket options applies when establishing the connection. The client's default timeout governs command waiting depending on the API mode and Lettuce version. Values embedded in the Redis URI, per-command timeout settings, or application-level configuration can affect final behavior; inspect the effective configuration rather than just field names in code.

With the async API, the application must handle timed-out/canceled futures and pending resources rather than calling unbounded <code>get()</code>. A Java future timeout does not necessarily stop an already-dispatched command from continuing to run on Redis.

### 6.3. If Using a Redis Pool

Pools are typically added when isolating blocking commands, transactions, or enforcing explicit connection caps. When using a pool (such as an Apache Commons Pool-backed connection pool), configure:

- Maximum active and idle/waiting connections.
- **Max wait** when borrowing a connection; avoid waiting indefinitely.
- Validation conditions to check whether a connection is still usable.
- Handling when a connection fails or the pool is closed.
- Concurrency limits outside the pool so requests cannot pile up unboundedly.

Never take the Java pool's <code>maxWait</code> and call it <code>Redis connect timeout</code>: a borrow operation can wait simply because no idle connection is available even while Redis is completely healthy.

### 6.4. Redis-Specific Failures

- Cache <code>GET</code> timeout: can fall back to the primary source when load policy permits.
- <code>SET</code> timeout: cannot conclude on its own whether the data was updated or not.
- Blocking commands like <code>BLPOP</code> have a **command-semantic** wait time; command timeouts must be compatible so they do not cut off an intentional block early.
- During network drops, auto-reconnect and command queues can grow backlogs. Enforce queue limits, alerts, and do not treat reconnect as a guarantee every command succeeds.

When Redis acts purely as a cache, fallback must be paired with rate limiting to prevent pushing the entire load onto the primary datastore during a cache outage.

## 7. Cassandra Java Driver: Connect, Request Timeout, Pools, and Queues

### 7.1. Cassandra Connections Serve Multiple Requests

Apache Cassandra Java Driver 4.x manages connections to nodes and can execute multiple requests over one connection. Rather than the "each request borrows one connection and holds it until finished" model of some JDBC pools, the Cassandra driver must manage:

- Connections to nodes and session initialization.
- In-flight or queued requests per connection/node.
- Request throttling, queueing, and backpressure if configured.
- Per-request response wait time, including coordinator selection and policy-driven retries.

Hence, there is no reason to force JDBC's "connection acquisition timeout" onto Cassandra. Under overload, relevant metrics may be in-flight requests, pool saturation, queueing, and request timeouts, depending on driver configuration.

### 7.2. Example Program Configuring Driver 4.x

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.config.DefaultDriverOption;
import com.datastax.oss.driver.api.core.config.DriverConfigLoader;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

import java.net.InetSocketAddress;
import java.time.Duration;
import java.util.UUID;

public final class CassandraConnectionConfiguration {
    public static void main(String[] args) {
        DriverConfigLoader loader =
                DriverConfigLoader.programmaticBuilder()
                        .withDuration(
                            DefaultDriverOption.CONNECTION_CONNECT_TIMEOUT,
                            Duration.ofSeconds(2))
                        .withDuration(
                            DefaultDriverOption.REQUEST_TIMEOUT,
                            Duration.ofSeconds(3))
                        .build();

        try (CqlSession session = CqlSession.builder()
                .addContactPoint(
                    new InetSocketAddress("127.0.0.1", 9042))
                .withLocalDatacenter("datacenter1")
                .withKeyspace("shop")
                .withConfigLoader(loader)
                .build()) {

            SimpleStatement query = SimpleStatement.builder(
                    "SELECT status FROM order_by_id WHERE order_id = ?")
                    .addPositionalValue(UUID.fromString(
                        "550e8400-e29b-41d4-a716-446655440000"))
                    .setTimeout(Duration.ofMillis(900))
                    .build();

            session.execute(query).one();
        }
    }
}
~~~

The localhost, datacenter, and keyspace values in the example are lab assumptions. Replace them with real topology and authentication/TLS settings in actual deployments. <code>CqlSession</code> should be reused at the application level.

Here:

- <code>CONNECTION_CONNECT_TIMEOUT</code> bounds driver-level connection establishment.
- <code>REQUEST_TIMEOUT</code> sets the default limit when executing requests.
- <code>setTimeout</code> on a statement sets a custom limit for a specific query.
- Bootstrap/initialization settings, request throttler, speculative execution, and retries (if used) must be evaluated independently.

A write query that times out may still have been accepted by the coordinator; unknown outcomes must be handled via idempotency and reconciliation. Do not raise timeouts to mask partition designs that trigger wide scans or excessive tombstones.

### 7.3. Setting Concurrency and Timeouts per Query

An API reading 20 customer activities by partition can have a tight deadline. A background batch job has a different budget. Never apply a single 30-second timeout to every query just because one aggregation job needs long execution.

In Cassandra, repeated low-latency timeouts can stem from:

- Oversized partitions or skewed load distribution.
- Queries misaligned with partition/clustering keys.
- Tombstones and compaction slowing down reads.
- Overloaded nodes, network issues, or a consistency level unattainable at that moment.
- Excessive concurrent requests with inadequately bounded queues.

For conditional writes using lightweight transactions (LWT), measure latency and contention rates separately because their cost differs from regular writes.

## 8. Neo4j: Connection Acquisition Timeout and Transaction Timeout

### 8.1. The Connection Acquisition Phase Is Prominent

The Neo4j Java Driver manages a connection pool. A Session is a lightweight work scope, yet an operation/transaction requires an actual connection; when the pool hits its limit, requests may have to **wait to borrow** a connection.

Especially with clusters, the driver also selects servers based on routing, refreshes topology info, or opens new connections. Rising pool wait signals that connection capacity is falling behind concurrency or queries/transactions are holding connections too long.

### 8.2. Example Configuring Connection and Transaction Timeouts

~~~java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Config;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.TransactionConfig;

import java.util.Map;
import java.util.concurrent.TimeUnit;

public final class Neo4jConnectionConfiguration {
    public static void main(String[] args) {
        Config config = Config.builder()
                .withConnectionTimeout(1, TimeUnit.SECONDS)
                .withConnectionAcquisitionTimeout(
                        500, TimeUnit.MILLISECONDS)
                .withMaxConnectionPoolSize(40)
                .build();

        try (Driver driver = GraphDatabase.driver(
                System.getenv("NEO4J_URI"),
                AuthTokens.basic(
                    System.getenv("NEO4J_USER"),
                    System.getenv("NEO4J_PASSWORD")),
                config)) {

            driver.verifyConnectivity();

            try (Session session = driver.session(
                    SessionConfig.forDatabase("neo4j"))) {

                TransactionConfig txConfig =
                        TransactionConfig.builder()
                                .withTimeout(2, TimeUnit.SECONDS)
                                .build();

                long count = session.executeRead(tx -> {
                    var result = tx.run(
                            "MATCH (p:Product {id: $id}) " +
                            "RETURN count(p) AS n",
                            Map.of("id", "p-101"));
                    return result.single().get("n").asLong();
                }, txConfig);

                System.out.println(count);
            }
        }
    }
}
~~~

This example illustrates Neo4j Java Driver 5.x APIs; verify method signatures for other major versions. The client is created for the application lifecycle, not re-instantiated on every HTTP request.

- <code>withConnectionTimeout</code>: bounds establishing new connections.
- <code>withConnectionAcquisitionTimeout</code>: bounds waiting for an available connection.
- <code>withMaxConnectionPoolSize</code>: caps pool size, balanced against server resources.
- <code>TransactionConfig.withTimeout</code>: bounds the transaction per driver/server mechanisms; it does not automatically encompass HTTP request receipt, pool wait, and response transmission.

**Note on managed transactions:** the callback of <code>executeRead</code>/<code>executeWrite</code> may be retried by the driver under its transient-error policy. Do not place external side effects outside the database—such as sending emails, recording payments, or publishing messages—directly inside the callback without deduplication mechanisms.

### 8.3. When Should You Increase Acquire Timeout?

If all 40 connections are busy serving slow queries and queues are growing, raising max wait from 500 ms to 10 seconds only makes requests wait longer. Simultaneously measure:

1. Query latency percentiles and connection hold times.
2. Pool wait latency, active connection count, and CPU/RAM/page cache utilization.
3. Incoming requests per second and concurrent transactions.
4. Queries with large traversals, Cartesian products, or missing indexes.
5. Routing/cluster issues and new connection setup.

Setting pool size too high can overload the server. Better choices are usually optimizing queries, shortening transactions, capping concurrency, or tuning the pool from empirical measurements.

## 9. Comparing One Scenario Across All Four Datastores

Suppose endpoint <code>GET /orders/ord-101</code> has a 1.2-second deadline, and the data layer appears slow. Locate the exact bottleneck:

| Real-World Situation | MongoDB | Redis Lettuce | Cassandra | Neo4j |
|---|---|---|---|---|
| No reachable node | Server selection / connect failure | Connect / reconnect failure | No eligible coordinator, connect failure | Routing / connect failure |
| Excess concurrent load | Connection pool checkout wait | Command queue / app-level pool or concurrency cap | In-flight, throttling, pending queue | Connection acquisition wait |
| Query itself runs slowly | Command/read/operation timeout | Command timeout; watch blocking commands | Request timeout | Transaction/query timeout |
| Record written yet client timed out | Write outcome may be uncertain | Command outcome may be uncertain | Mutation may have applied | Transaction may have committed or rolled back depending on timing; verify |
| Client retries unboundedly | Piles up server selection/pool | Command backlog grows during reconnect | Coordinator and nodes get overloaded | Pool and transactions pile up |

Never decide which parameter to increase based solely on a log saying "timeout after 1000ms." First identify **which phase exceeded its budget** and **whether the operation might have already applied**.

## 10. Designing a Unified Error and Retry Policy

### 10.1. Different Errors Require Different Handling

| Error Category | Core Meaning | Handling Approach |
|---|---|---|
| Connect timeout | Could not establish connection to endpoint within allowed time | Check address, DNS/TLS/network, cluster health; bounded retries when safe |
| Server selection / discovery timeout | Could not find a server capable of serving the operation | Inspect topology, leader/primary role, routing, and network |
| Pool acquisition timeout | Could not acquire a resource due to contention | Inspect pool, long-lived queries holding resources, concurrency, and queues |
| Operation/request timeout | No result within limit | Check query/index, load, network, partitions; establish safety before retrying |
| Validation / permission error | Invalid parameters, insufficient permissions | Fix input/config; never auto-retry |
| Conflict / conditional write not applied | State changed or condition not satisfied | Return conflict/not-applied; do not treat as a connection failure |

**Some drivers automatically retry or run rediscovery.** The application must know this before adding retries at the HTTP/service layer. If every layer retries three times, database operations can grow exponentially.

### 10.2. Write Timeout Scenarios

Consider this sequence:

~~~mermaid
sequenceDiagram
    participant A as Java Service
    participant D as Driver
    participant S as Database

    A->>D: Write order(requestId=R1)
    D->>S: INSERT / UPDATE
    S->>S: Apply change
    S--xD: Response lost / slow network
    D-->>A: Timeout
    Note over A,S: Client timeout does not prove the write failed
    A->>D: Look up by operation ID or idempotent retry
    D->>S: Check written state
    S-->>D: Current data
    D-->>A: Reconciliation result
~~~

This case is called an **unknown outcome**. To handle it:

1. Generate a stable <code>requestId</code> or operation ID before writing.
2. Design idempotency using unique indexes/constraints, conditional writes, or dedicated processing state.
3. On timeout, look up by the stable ID or route the task to reconciliation; avoid generating a fresh ID on each retry.
4. Only retry operations proven safe, within the remaining deadline and configured retry budget.
5. Return a status reflecting actual certainty to the user; never assert "not written" when all you know is that it timed out.

With a payment operation through an external service outside the database, safety is even harder; idempotency must be designed on the payment service side because MongoDB/Redis/Cassandra/Neo4j transactions do not span external systems.

### 10.3. Backoff, Jitter, and Load Limiting

If a node is slow, 10,000 immediate retries can worsen congestion. Use exponential backoff with jitter and **cap attempt counts**. Any backoff delay consumes the overall deadline. Never retry when remaining time is less than what is needed to return a useful result.

Illustrative policy:

~~~text
Read operation, deadline 1200 ms:
- Attempt 1: max timeout 650 ms (or less if remaining time is smaller)
- If transient error and budget remains:
    sleep 50-120 ms (with jitter)
- Attempt 2: timeout bounded by remaining budget minus response reserve
- Do not retry further if deadline is nearly exhausted

Write operation:
- Allow retry only when proven idempotent
- If timeout produces an uncertain outcome: reconcile or return pending state
~~~

Numbers must be tuned to real workloads, networks, and SLAs. Too small a timeout increases false failures; too large holds queues and threads/connections too long.

## 11. Timeout Configuration Architecture in Java

### 11.1. Separate Business Policies from Driver Settings

A service-level configuration object can define high-level constraints:

~~~java
import java.time.Duration;

record DataAccessPolicy(
        Duration overallDeadline,
        Duration singleAttemptBudget,
        Duration maximumBackoff,
        int maximumAttempts) {

    DataAccessPolicy {
        if (overallDeadline.isNegative()
                || overallDeadline.isZero()
                || singleAttemptBudget.isZero()
                || singleAttemptBudget.isNegative()
                || maximumBackoff.isNegative()
                || maximumAttempts < 1) {
            throw new IllegalArgumentException(
                    "Invalid data access policy");
        }
    }
}
~~~

Driver configuration lives in infrastructure/composition root; business policies can live in the application layer. Keep domain services unaware of types like <code>MongoClientSettings</code>, <code>RedisURI</code>, <code>DriverConfigLoader</code>, or <code>org.neo4j.driver.Config</code> unless there is a clear architectural reason.

Example project layout:

~~~text
application/
  OrderReader.java
  DataAccessPolicy.java
  DataAccessDeadline.java

ports/
  OrderAccess.java

infrastructure/
  mongo/MongoOrderAdapter.java
  mongo/MongoClientFactory.java
  redis/RedisCacheAdapter.java
  redis/RedisClientFactory.java
  cassandra/CassandraActivityAdapter.java
  cassandra/CassandraSessionFactory.java
  neo4j/Neo4jGraphAdapter.java
  neo4j/Neo4jDriverFactory.java

configuration/
  DataAccessProperties.java
~~~

The application manages client lifecycles and determines deadlines, while adapters map them to timeouts the driver actually supports. If a driver cannot cancel an already-sent command, the adapter should document that limitation in its behavior and logs.

### 11.2. When One Request Touches Multiple Datastores

Suppose an API reads from Redis cache, and on cache miss reads MongoDB. That is **one** deadline, even though there are two calls:

~~~mermaid
flowchart TD
    A[HTTP GET order, deadline 900ms] --> B[Read Redis]
    B -->|valid hit| C[Return response]
    B -->|miss or cache unavailable| D[Read MongoDB with remaining time]
    D --> E{Result found?}
    E -->|Yes| F[Return and optionally refresh cache]
    E -->|No| G[NOT_FOUND or appropriate error]
~~~

Do not let Redis wait 800 ms and then give MongoDB 800 ms if the request only has 900 ms total. Cache timeouts must generally be shorter than the overall deadline, leaving headroom for the authoritative store.

When reading multiple datastores in parallel, total latency is not simply the sum of individual timeouts, yet you still must bound fan-out, concurrency, and deadlines. On client timeout, in-flight secondary operations may need explicit cancellation or safeguards so they do not keep generating wasted load, depending on driver API support.

### 11.3. Environment Configuration Without Hiding Rationale

Thresholds are commonly externalized to application config files or environment variables; illustrative example:

~~~yaml
data-access:
  order-read:
    overall-deadline: 1200ms
    max-attempts: 2
  mongo:
    server-selection-timeout: 2s
    connect-timeout: 1s
    pool-max-wait: 500ms
  redis:
    connect-timeout: 600ms
    command-timeout: 300ms
  cassandra:
    connect-timeout: 2s
    request-timeout: 900ms
  neo4j:
    connect-timeout: 1s
    acquisition-timeout: 500ms
    transaction-timeout: 2s
~~~

This is an **application-defined configuration schema**, not a default format natively parsed by all drivers. Each adapter/factory must accurately map properties to the corresponding APIs. Values may apply to different request paths, so there is no rule that every timeout in the same file must be smaller than a single read endpoint's deadline.

When changing configuration, record the build version, driver version, modified fields, before/after metrics, and rollback plan. Never silently raise every timeout to a larger value without measuring the impact.

## 12. Observing Which Phase Timeouts Occur In

### 12.1. Collecting Signals Across Layers

| Layer | Required Metrics or Traces | Question to Answer |
|---|---|---|
| HTTP / use case | p50/p95/p99, request timeouts, deadline exceeded, retry counts | Which endpoints are slow for users? |
| Connect / topology | Connection setup times, DNS/TLS/connect errors, node switches, server selection failures | Are there node reachability issues? |
| Pool / queue | Pool in-use/available, checkout latency, waiters, acquire timeouts, in-flight requests | Are requests queueing due to resource limits? |
| Command / query | Operation durations, timeout counts, query plans, read/write outcomes | Which commands are slow and why? |
| Datastore server | CPU, memory, storage, network, replication/cluster health, slow queries | Is the issue due to queries, nodes, or replication? |
| Retry / fallback | Retry rate, attempt counts, cache fallbacks, unknown outcomes | Are retries amplifying load or creating data uncertainty? |

Never use user IDs, order IDs, or full queries containing sensitive data as metric labels, as they cause high cardinality and exposure risks. Use fixed operation names like <code>order.findById</code> and a trace ID to correlate events.

### 12.2. Example of a Meaningful Log Entry

~~~json
{
  "operation": "order.findById",
  "datastore": "mongo",
  "phase": "pool_acquire",
  "durationMs": 523,
  "deadlineRemainingMs": 310,
  "attempt": 1,
  "outcome": "acquisition_timeout",
  "traceId": "example-trace-id"
}
~~~

This log is an application-normalized format; real drivers do not necessarily emit these exact fields. Without checkout events from the driver, do not guess "pool_acquire" solely from total command duration.

### 12.3. Symptom-Based Diagnosis

**Symptom 1:** pool wait times climb before slow queries appear. Check concurrency, transactions holding connections open too long, and pool size. Adjusting capacity can help, provided the server can handle more connections.

**Symptom 2:** connect timeouts spike after deploying to a new network zone. Check DNS, TLS, firewalls, routing, node counts, and topology. Simply raising operation timeouts cannot fix an unreachable host.

**Symptom 3:** connections are fast, yet Cassandra request timeouts rise. Inspect partitions, consistency levels, tombstones, compaction, and node load.

**Symptom 4:** Redis command latency is low on the server, yet the application still times out. Check command queues, event loops, networking, thread starvation, blocking operations, and sharing one connection across commands with different profiles.

**Symptom 5:** Neo4j acquire timeouts rise after deploying a multi-hop graph query. Inspect transaction duration, result sizes, and execution plans; shorten transactions and bound traversals before considering raising pool size.

## 13. Testing Timeouts with Reproducible Scenarios

### 13.1. Test Matrix

| Scenario | How to Trigger | Expected Result |
|---|---|---|
| Unreachable endpoint | Connect to an unlistened port or block network path | Bounded exit, accurate connect/discovery error classification |
| Saturated pool | Hold enough connections/transactions, send additional requests | Bounded acquire timeout; queue does not grow unboundedly |
| Slow statement | Use a test environment with slow queries or controlled network delay | Client respects deadline; logs distinguish execute timeout |
| Unresponsive Redis cache | Disconnect Redis during cache-aside requests | Falls back per policy or returns a controlled error |
| Slow Cassandra node | Test in a test cluster with network latency/CPU pressure | Request timeouts and retries do not amplify load unexpectedly |
| Neo4j transaction holding connections | Hold transactions in tests to create contention | Clear acquire latency and pool limit measurements |
| Write succeeds yet response is lost | Drop response after server receives write | Retries do not create duplicate records; reconcilable |
| Retry budget exhausted | Trigger consecutive transient errors | Does not significantly exceed deadline due to extra retries; finite attempts |
| Configuration change | Run identical workload before/after lowering/raising a threshold | p95/p99 and error-rate data available for evaluation |
| Shutdown | Stop application while tasks are active | Resources close and in-flight processing is bounded |

At the integration-test level, use Testcontainers with real datastores and a tool to simulate disconnects, latency, or packet drops. Unit tests using a fake clock/adapter can verify retry decisions, yet **do not prove** that driver socket, pool, or transaction timeouts work as intended.

### 13.2. Assertions to Include

1. Calls are time-bounded: after timeout, requests complete per API contract without hanging indefinitely.
2. Errors are classified accurately, never turning a timeout into <code>NOT_FOUND</code>.
3. On acquire timeout, queued requests and thread/connection counts remain controlled.
4. When an attempt times out, retries occur only if budget remains and the operation is safe.
5. For writes with a stable <code>requestId</code>, business side effects after retries occur exactly once.
6. Expiring a request deadline never assumes the database rolled back.
7. Shutdown completes cleanly without leaking clients/sessions/connections.

During testing, record driver/server versions, node counts, network setup, workload, timeout configuration, connection counts, assertion outcomes, and measured metrics. When injecting network faults, pinpoint the break point to know whether the error occurred **before sending**, **during sending**, or **after server processing**.

## 14. Process for Selecting Production Timeout Values

There is no single optimal set of numbers for all NoSQL models. Choose values via this process:

1. **Measure baseline:** normal connect latency, acquire times, query percentiles, peak concurrency, and server load.
2. **Define SLA/SLO:** which requests must respond in what time? Are stale reads, retries, or pending states acceptable?
3. **Choose overall deadline:** include app processing, network hops, cache lookup, backoff, and response.
4. **Cap pools/queues:** prevent requests from waiting unboundedly when arrivals exceed capacity.
5. **Set per-layer timeouts:** align them with real driver phases and resources, checking for overlapping timers.
6. **Test rare failures:** node failover, TLS delays, high latency, lost responses, and concurrent overload.
7. **Monitor production:** timeout rates, retry rates, pool waits, p99, throughput, CPU/memory, and error budgets.
8. **Tune with evidence:** adjust one parameter group at a time, verify impact, and have a rollback plan.

### Analyzing Two Example Configurations

**Configuration A: pool max wait = 10 seconds, HTTP deadline = 1 second.** Most of the pool wait outlives the caller's budget. Tasks past the HTTP timeout may keep holding resources if not properly canceled or bounded. Align pool wait/concurrency control with the deadline.

**Configuration B: TCP connect timeout = 50 ms over cross-region links, 5 consecutive retries.** On jittery networks, the app easily produces false failures and injects extra retry load. Measure real connectivity, failover behavior, RTT distributions, and total retry budgets.

In both cases, reducing observed timeout counts is not the sole goal: latency, data correctness, and resource efficiency must all stay within desired bounds.

## 15. Capstone Exercise: Configuring and Proving Timeouts

**Context:** a Java API reads orders from MongoDB and uses Redis as a cache. The application also has two independent read modules: customer activity on Cassandra and product relationships on Neo4j. Each module already has a working driver; the task is to design time bounds and prove behavior under faults.

**Part A — Analysis:**

- Build a table per driver: connect, discovery/server selection (if any), acquire/queue, command/request/transaction, overall deadline.
- Set an illustrative deadline for <code>GET /orders/{id}</code>, a cache timeout shorter than the remaining budget for the authoritative store, and state how cache timeouts are handled.
- Specify the mechanism preserving correctness when <code>PATCH /orders/{id}</code> times out after sending the write.
- State retry-limiting rules and stopping conditions when the deadline is exhausted.

**Part B — Implementation:**

1. Externalize timeout configuration (environment/properties) and validate values.
2. Initialize each client/session with the proper lifecycle; close resources at application shutdown.
3. Configure supported timeouts per driver; document library versions and APIs used.
4. Attach operation name, trace ID, attempt count, and latency to sanitized metrics/logs.
5. Write one integration test for connect failure, one for acquire/queue pressure, and one for request timeout.
6. Simulate an unknown outcome on a write and prove no duplicate business side effects occur.

**Part C — Report:**

| Question | Evidence to Submit |
|---|---|
| Which timeout triggers in each phase? | Configuration table, driver versions, logs/traces |
| Do connections or pools bottleneck? | Pool occupancy, queue, in-flight charts or corresponding metrics |
| Do retries breach the deadline? | Attempt count, per-attempt duration, total duration |
| Do write timeouts corrupt data? | Idempotency test and reconciliation results |
| Did changes improve the SLO? | Before/after comparison of p95/p99, errors, and throughput under the same workload |

**Pass criteria:** learners identify where timeouts are configured on each driver, distinguish acquire from connect times, enforce an overall deadline, handle write timeouts according to actual uncertainty, and provide tests/metrics proving the system meets its committed behavior.

## 16. Self-Assessment Questions

1. Why does <code>connectTimeout=1s</code> not guarantee every NoSQL operation finishes within one second?
2. What is the difference between MongoDB <code>serverSelectionTimeout</code> and <code>maxWaitTime</code>?
3. In Lettuce using a shared connection, does a per-request pool-borrow step necessarily exist?
4. Cassandra can send multiple requests over one connection; under overload, what quantities should be inspected besides connection count?
5. Can Neo4j connection acquisition timeout rise even when TCP connect times remain stable? Why?
6. Does a client-side timeout prove that a server-side transaction or mutation has stopped?
7. When calling Redis then MongoDB in one request, why shouldn't each driver be allowed to consume the entire HTTP deadline?
8. When retrying an order-creation write after a timeout, what condition prevents duplicate creation?
9. When all queries slow down together, how do you distinguish connection starvation from overloaded server CPU or poor query plans?
10. Why must driver versions and effective timeout mechanisms be documented when building production configurations?

**Conclusion:** effective timeout configuration starts by understanding **which phase consumes the time**. Connect timeouts govern connection establishment; acquire timeouts bound resource waiting (where applicable); request, command, or transaction timeouts limit operation waits per driver mechanisms; and overall deadlines protect caller experience. Combining these limits with observability, backpressure, conditional retries, and idempotency creates a reliable Java NoSQL access layer.
