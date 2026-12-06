# Reusing Clients and Tuning Connection Pools or In-Flight Concurrency

## 1. Context and Objectives

When a Java application accesses MongoDB, Redis, Cassandra, or Neo4j, latency does not depend solely on queries and indexes. Each time a network connection is created, it may perform DNS resolution, TCP handshake, TLS negotiation, authentication, topology discovery, and driver resource initialization. If the application creates a new client for each HTTP request, this cost repeats, causing high short-lived connection churn, increased server load, and unpredictable latency.

Conversely, keeping a single shared client is not enough to guarantee performance: a high volume of concurrent requests can still fill the connection pool, accumulate queues, consume memory, or overload the data server.

This lesson belongs to the **Performance** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module. Its scope covers Java applications working with NoSQL document, key-value, wide-column, and graph models. After this lesson, learners can:

- Distinguish **long-lived clients/drivers**, **physical connections**, **short-lived sessions/transactions**, and **in-flight requests**.
- Design appropriate resource lifecycles for MongoDB, Redis, Cassandra, and Neo4j.
- Choose reasonable starting points for pool size, concurrency limits, wait times, and queues, then tune using metrics.
- Recognize when increasing connection counts helps and when it only increases resource contention or hides slow queries.

## 2. Reusing the Right Objects

A system typically has a processing flow like this:

~~~text
HTTP / message consumers
        |
        v
Concurrent request limit (admission control)
        |
        v
Client/driver reused over application lifecycle
        |
        +-- Connection pool / multiplexed connections
        |
        v
MongoDB / Redis / Cassandra / Neo4j
~~~

A **client** typically holds configuration and expensive resources such as I/O threads, cluster metadata, TLS state, and connections. A **connection pool** manages reusable physical connections. A **session/transaction** represents a unit of work or transactional context and does not inherently follow the same thread-sharing rules. An **in-flight request** is an operation that has been accepted but not yet completed; it may be executing, waiting for a connection, or awaiting a response.

| Java technology | Resources to create rarely and share | Per-operation resources | Connection notes |
| --- | --- | --- | --- |
| MongoDB Java Driver | **MongoClient**, MongoDatabase/MongoCollection handles | Cursors and transactions/sessions as needed, with explicit lifecycle management | Pool per server address; synchronous driver operations typically check out a connection |
| Redis with Lettuce | **RedisClient** and potentially a shared **StatefulRedisConnection** for regular commands | Transaction contexts or dedicated connections for blocking commands | Multiple commands can be multiplexed over one connection; pooling does not always increase throughput |
| Cassandra Java Driver 4.x | **CqlSession** | Statements and query results per operation | Multiple requests can concurrently share a connection via multiplexed protocol |
| Neo4j Java Driver | **Driver** | **Session** and transactions created per unit of work, closed after use | Driver maintains the pool; Session must not be shared concurrently across threads |

Objects with similar names do not necessarily share the same semantics. For example, Cassandra's **CqlSession** is long-lived, whereas Neo4j's **Session** is short-lived. Do not apply a blanket rule like "every Session is a singleton" across different drivers.

In web applications, the typical pattern is to create a client/driver via dependency injection at application startup, reuse it across services, and close it on shutdown. Avoid creating a new client inside controllers, repository methods, or every message consumption.

## 3. Pools and In-Flight Limits Solve Two Different Problems

### 3.1. Connection Pool

A pool bounds the number of physical connections a client can open while saving re-initialization cost. Common parameters include:

- **max pool size**: upper connection limit of a pool. Depending on the driver, this limit may apply **per node/server**.
- **min pool size**: minimum connections kept warm; setting it too high consumes resources even during low traffic.
- **max connecting**: number of new connections being established concurrently, preventing connection storms during traffic spikes.
- **connection acquisition / checkout timeout**: maximum time a request is allowed to wait for a connection.
- **idle time / lifetime**: policies for evicting idle or aged connections, depending on the driver and infrastructure.

Keeping the pool too small can force requests to wait for connections even when the database has spare capacity. Making the pool too large can increase sockets, memory, context switching, and concurrent operations hitting the database. **Max pool size is a ceiling, not the guaranteed number of open connections**; min size, traffic, and driver behavior determine the actual open count.

### 3.2. In-Flight Limits and Backpressure

With asynchronous drivers or multiplexed protocols, a single connection can serve many unfinished operations. In that case, **connection count does not equal running request count**. If operations are accepted faster than the system completes them, queues grow; even when the pool is not full, p95/p99 latency can still become very high.

Therefore, enforce a concurrency limit aligned with capacity, such as a semaphore, bounded executor, max in-flight messages, or reactive stream backpressure. When capacity is exhausted, the system must have an explicit policy: bounded short wait, controlled rejection, or throttling consumption. Do not enqueue work unboundedly to create the illusion that the application is still accepting requests.

### 3.3. Timing Budget Based on Total Deadline

An operation can spend time in multiple places:

~~~text
Total latency
  = wait to be admitted for processing
  + wait to acquire connection / wait in driver
  + network transfer
  + database processing time
  + receiving and decoding results
~~~

For example, an endpoint with an 800 ms deadline might allocate: up to 50 ms waiting on a semaphore, 150 ms waiting for a connection, around 300 ms executing the query, and the remainder for network, application processing, and buffer. Timeouts must align with the overall request deadline; do not treat these illustrative numbers as standard settings for every system.

Server-side query timeouts (such as MongoDB's **maxTimeMS**) have a different scope from socket timeouts, checkout timeouts, and HTTP request deadlines. When retrying, include waiting time and retry attempts within the total budget; only retry operations that are safe under business semantics, with limits and backoff.

## 4. Estimate Capacity Before Tuning

By Little's Law, in steady state:

**Average requests in system = average throughput × average time in system**

\[
L = \lambda W
\]

Where **L** is the average number of unfinished operations, **λ** is operations per second, and **W** is average latency in seconds. Use the same measurement scope and use the **mean**; do not substitute p95/p99 for W.

Suppose each instance generates an average of **250 data operations/second**, with an average completion time of **60 ms**:

\[
L = 250 \times 0.060 = 15
\]

At that load, roughly 15 operations are concurrent on average. You can try an in-flight limit around **24–32 operations/instance** as a starting point, then run load tests to tune. This is not an automatic formula for sizing connection pools: with the MongoDB synchronous driver, operations typically check out a connection while running; with Redis and Cassandra, many operations can share one connection.

Calculate by **operations sent to the database**, not just HTTP requests. If one HTTP request queries the database three times, database workload can be much larger than API workload. Also calculate **per instance** and cluster-wide: eight instances each configured with a limit of 32 can generate up to 256 in-flight operations across the application, excluding background jobs or other services.

An example connection budget: if eight application instances access one MongoDB server and each instance has a max pool size of 120, those pools alone could require up to **8 × 120 = 960 connections to that server** if all reach their ceiling. In a replica set, the driver may maintain pools and monitoring connections to multiple members, so verify against each server's actual metrics.

## 5. Implementation in Java

### 5.1. Create MongoClient Once and Configure the Pool

Example with Spring and the MongoDB synchronous Java Driver:

~~~java
import com.mongodb.ConnectionString;
import com.mongodb.MongoClientSettings;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import java.util.concurrent.TimeUnit;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;

@Configuration
public class MongoConnectionConfig {
    @Bean(destroyMethod = "close")
    MongoClient mongoClient(Environment environment) {
        String uri = environment.getRequiredProperty("app.mongodb.uri");

        MongoClientSettings settings = MongoClientSettings.builder()
            .applyConnectionString(new ConnectionString(uri))
            .applyToConnectionPoolSettings(pool -> pool
                .maxSize(40)
                .minSize(4)
                .maxConnecting(4)
                .maxWaitTime(150, TimeUnit.MILLISECONDS))
            .build();

        return MongoClients.create(settings);
    }
}
~~~

Here, **40**, **4**, and **150 ms** are illustrative values showing how to configure settings. The URI should be supplied through the application's secure configuration. Spring manages the singleton bean and calls **close()** when the context stops; multiple repositories can share that client. Never call **close()** after each query.

Pool limits only protect connection counts; to cap concurrent tasks accessing the resource, you can add an in-flight limit at the service layer:

~~~java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import org.bson.Document;
import org.springframework.stereotype.Service;

@Service
public class OrderReader {
    private final MongoCollection<Document> orders;
    private final Semaphore permits = new Semaphore(32);

    public OrderReader(MongoClient client) {
        this.orders = client.getDatabase("app").getCollection("orders");
    }

    public Document findByOrderId(String orderId) {
        boolean acquired;
        try {
            acquired = permits.tryAcquire(50, TimeUnit.MILLISECONDS);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Interrupted while waiting for capacity", e);
        }
        if (!acquired) {
            throw new RejectedExecutionException("Database concurrency limit reached");
        }

        try {
            return orders.find(Filters.eq("orderId", orderId))
                .maxTime(250, TimeUnit.MILLISECONDS)
                .first();
        } finally {
            permits.release();
        }
    }
}
~~~

**Key point:** the semaphore limits to at most 32 concurrent calls **through this service in one instance**. Other access paths to MongoDB must still be accounted for in the budget. For APIs, translate capacity exhaustion into an appropriate response or load-shedding mechanism; do not swallow errors and keep waiting indefinitely. If using WebFlux/reactive drivers, do not call blocking **tryAcquire** on the event loop; use asynchronous concurrency/backpressure operators and release permits on completion, error, or cancellation.

**maxTime(...)** in the example sets a MongoDB server-side query execution limit at an appropriate level; it does not replace end-to-end deadlines, pool wait limits, or network controls. Queries by **orderId** need an index matching the workload; otherwise increasing the pool only lets more full-scan queries run concurrently.

### 5.2. Redis: Consider Multiplexing Before Adding a Pool

With Lettuce, **RedisClient** and a **StatefulRedisConnection** used for regular Redis commands can be shared across threads:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;

public final class RedisLookup implements AutoCloseable {
    private final RedisClient client;
    private final StatefulRedisConnection<String, String> connection;

    // Initialize once at application startup.
    public RedisLookup(String redisUri) {
        this.client = RedisClient.create(redisUri);
        this.connection = client.connect();
    }

    public String get(String key) {
        return connection.sync().get(key);
    }

    @Override
    public void close() {
        connection.close();
        client.shutdown();
    }
}
~~~

For regular commands, Lettuce can send multiple commands awaiting responses over a single connection. Tune **in-flight commands**, queue growth, command execution time, payload size, and timeout limits before concluding multiple connections are needed. Blocking operations (such as **BLPOP**) or transaction contexts should consider dedicated connections; sharing indiscriminately can stall connections or affect other threads. If using Jedis or another library, verify thread-safety and pooling rules for that exact version rather than copying assumptions from Lettuce.

### 5.3. Cassandra: One CqlSession, Many Requests Over Connections

With Cassandra Java Driver 4.x, **CqlSession** is typically created once and shared. The driver supports asynchronous execution, manages connections per node, and can send multiple concurrent requests per connection.

~~~java
// Create CqlSession in application configuration and share across repositories.
// PreparedStatement should also be prepared and reused.
CompletionStage<AsyncResultSet> future =
    cqlSession.executeAsync(boundStatement);
~~~

Measure in-flight requests, request timeouts, queue/overload, and per-node latency before increasing pool size. Limit the number of tasks awaiting **CompletionStage** or cap message-processing concurrency, because opening more connections does not automatically enable Cassandra servers to process more operations. Ensure asynchronous operations are tracked to completion and do not accumulate an unbounded list of futures.

### 5.4. Neo4j: Shared Driver, Short-Lived Session

Example with Neo4j Java Driver 5.x:

~~~java
// driver is a singleton created by the application and closed on shutdown.
try (Session session = driver.session(SessionConfig.forDatabase("neo4j"))) {
    String name = session.executeRead(tx ->
        tx.run(
            "MATCH (u:User {id: $id}) RETURN u.name AS name",
            Values.parameters("id", userId))
          .single()
          .get("name")
          .asString()
    );
    return name;
}
~~~

**Driver** is shared and manages the pool; **Session** is created for a unit of work and closed early with **try-with-resources**. A Session is not safe for multiple threads to execute operations concurrently. Watch how long transactions hold connections, connection acquisition timeouts, and application concurrency limits. **executeRead** includes the driver's transaction retry mechanism according to API semantics; callbacks must be safe to re-execute.

## 6. Data-Driven Tuning Workflow

Optimal pool or concurrency values cannot be chosen solely from CPU count or HTTP thread count. Measure at the actual bottleneck:

1. **Define the workload.** Record database operations/second, read/write ratio, common queries, result sizes, instance count, cluster topology, and p95/p99 plus error targets per API.
2. **Establish a baseline.** Start with one long-lived client per connection configuration, finite timeouts, and conservative in-flight limits. Use indexed queries and production-like payloads.
3. **Run controlled step-load tests.** Compare steady traffic levels, measuring both warm-up and steady state. Hold the workload constant while changing one parameter at a time; do not increase pool size, concurrency, and instance count simultaneously.
4. **Find the saturation point.** Observe where throughput stops increasing while p95/p99, wait times, or errors begin rising. Lower concurrency back into the stable operating zone, leaving headroom for spikes.
5. **Test under faults.** Measure behavior when the database responds slowly, drops connections, fails over, or deploys multiple instances; verify queues, timeouts, and retries all finish within budget.

Metric groups to observe together:

| Measurement point | Useful metrics | Purpose |
| --- | --- | --- |
| Application | Throughput, in-flight operations, rejections, queue depth, p50/p95/p99 | Shows whether concurrency limits match traffic |
| Pool/driver | In-use/idle/connecting connections, waiter count, checkout duration, connection acquisition timeouts | Detects connection shortages or pool waiting |
| Async driver | Pending commands/requests, request timeouts, per-node queues | Detects over-multiplexing even when connection count is low |
| Database | CPU, memory, network, active operations, slow queries, locks/contention, connection count | Identifies whether the server is saturated or queries have issues |
| Distributed system | Pod/instance count, topology, per-node errors, retry rate | Checks the total resource budget across the entire cluster |

### Interpreting Symptoms and Making Decisions

| Observation | Hypothesis to verify | Experimental action |
| --- | --- | --- |
| Database has spare capacity; checkout wait is high; pool is always full | Pool is the bottleneck | Increase pool in small steps and re-measure, while checking if connections are held too long |
| Pool has many idle connections; p99 still rises, database CPU is high | Queries or server is the bottleneck | Optimize indexes/queries, reduce concurrency, inspect server resource limits |
| Redis/Cassandra has few connections, yet pending requests keep growing | Command queue is swelling, possibly due to slow downstream | Limit in-flight, inspect server latency and payloads; do not rush to enlarge the pool |
| Timeouts spike during scale-out | Many instances creating connections simultaneously or traffic ramping too fast | Sum total pool sizes, rate-limit connection creation, warm up, and adjust retries |
| Throughput barely rises when increasing concurrency while p95/p99 worsen | System has reached saturation | Lower concurrency, fix the bottleneck, or scale the right layer |

A practical rule: **if increasing the pool reduces pool wait time without increasing throughput, while the database gets hotter and tail latency worsens, the pool was merely masking a queue rather than adding processing capacity**.

## 7. Common Pitfalls

- **Creating a new MongoClient/RedisClient/CqlSession/Driver per request:** causes socket, thread, and resource churn; reuse over the application lifecycle.
- **Sharing every object named "session":** leads to thread-safety bugs; distinguish Neo4j `Session` from Cassandra `CqlSession` and MongoDB `ClientSession`.
- **Setting a huge pool to eliminate timeouts:** can saturate the database faster, especially across multiple instances.
- **Allowing unbounded queues or future counts:** backlog, memory, and response times grow until the system collapses.
- **Using p95 as W in Little's Law:** the calculation no longer represents the average number of operations in the system.
- **Lacking deadlines and waiting indefinitely on pools:** when the database slows down, requests and threads are held too long, cascading failures to other components.
- **Closing a shared client when one request finishes:** breaks other concurrent requests; close clients only on container/application shutdown.
- **Applying single-machine settings to a cluster:** total connections and in-flight work scale with instances, nodes, background jobs, and other services.

## 8. Hands-On Exercise: Choosing Limits for an Order Service

A Java service runs **6 instances**, each handling **100 HTTP requests/second**. Each HTTP request triggers an average of **2 MongoDB queries**, executed sequentially. Average latency of one query is **40 ms**.

**Step 1 — Calculate concurrency demand:** each instance sends about 200 MongoDB queries/second. By Little's Law, the average number of executing queries is **200 × 0.04 = 8**. This is the theoretical steady-state average, excluding traffic bursts and queuing.

**Step 2 — Propose a starting point:** try a limit of around **16–24 in-flight queries/instance** and a MongoDB max pool size around **24–32 connections** to the relevant server, with a finite acquisition timeout. This is an experimental configuration, not a final optimum. Six instances can generate six times the demand and connection count of a single instance.

**Step 3 — Verify:** increase load 1.5–2×, tracking checked-out connections, p95/p99, query execution time, CPU, and slow queries. If results show high pool wait while the database has spare capacity, try increasing the pool in steps. If database CPU is already high and latency rises with concurrency, lower in-flight limits and optimize queries first.

**Step 4 — Test adverse conditions:** simulate a group of queries taking 400 ms or one node becoming unavailable. Verify that wait limits engage, requests are rejected according to policy, retries do not amplify load unboundedly, and other operations still have resources to complete.

### Self-Check Questions

1. Why can a single Redis connection serve multiple in-flight commands, whereas increasing the connection pool on the MongoDB synchronous driver often directly affects how many operations can check out a connection?
2. Why can a Neo4j **Driver** be a singleton while a **Session** is typically created fresh per operation?
3. If throughput does not increase while p99 and database CPU rise together after doubling the in-flight limit, what will you check or change?
4. In a 10-instance cluster, why does configuring a max pool size of 100 not mean the entire cluster uses at most 100 connections?

**Key takeaway to apply:** reuse clients/drivers over the proper lifecycle, keep pools within the cluster-wide budget, proactively cap in-flight operations, and tune using throughput, latency, queues, and database resources. The goal is stable throughput below the saturation point, not the largest connection or concurrency numbers.
