# Connection Pooling, Fetch Size, and Backpressure Under High Concurrency

This lesson belongs to the **Performance** chapter of the **SPRING_DATA_NEO4J** module. When many requests access Neo4j concurrently, performance depends on how many connections are in use, how long each query holds a connection, how many records are pulled per batch, and how quickly the application processes results. Spring Data Neo4j uses the Neo4j Java Driver to manage connections; the Driver provides the connection pool, while the Bolt protocol and reactive APIs support batched result pulling and flow control.

Distinguish these three concepts:

- **Connection pool** caps how many Bolt connections a Driver can use simultaneously and how long callers wait when the pool is exhausted.
- **Fetch size** defines the number of records per pull batch for the Driver's synchronous/asynchronous APIs.
- **Backpressure** lets consumers control the rate at which records arrive in a reactive flow so the source does not push data faster than it can be processed.

These three mechanisms address different bottlenecks. Enlarging the pool does not speed up heavy queries; shrinking fetch size does not cap concurrent requests; and backpressure on a single `Flux` does not automatically limit total active requests across the application.

## 1. Resource Flow Under Concurrent Requests

A request using a repository typically flows through these steps:

1. A controller or service invokes the repository.
2. Spring Data Neo4j creates a session/transaction via the Driver.
3. The Driver borrows an eligible connection from the pool or opens a new one if capacity allows.
4. Cypher is sent to Neo4j and results return over the Bolt protocol.
5. The application maps and processes records.
6. Once the transaction/session and result complete, the connection returns to the pool for another request.

~~~text
HTTP requests
     |
     v
Spring service / repository
     |
     v
Neo4j Java Driver
     |
     +---- connection pool ----------------------+
     |     idle connections                      |
     |     in-use connections                     |
     |     waiters when the pool is full          |
     +--------------------------------------------+
     |
     v
Neo4j server
     |
     v
records in batches or by reactive demand
     |
     v
mapping / processing / HTTP response
~~~

If all connections are held by long-running queries or transactions, new requests must wait. If results are large and the application reads slowly, connections stay occupied longer. Therefore, examine pool configuration, query duration, and result consumption lifecycles together when investigating connection waits.

## 2. Driver, Session, and Connection Pool

`Driver` manages connection settings, routing, and pooling. The Neo4j Java Driver designs `Driver` to be shared across threads; it is thread-safe, immutable, and expensive to initialize. An application should share one `Driver` bean across its application context.

`Session` represents a logical channel to the database. Creating a session is lightweight, yet sessions are not thread-safe and must be closed after use. In imperative code, use try-with-resources when working directly with the Driver:

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;

public class PersonQuery {

    private final Driver driver;

    public PersonQuery(Driver driver) {
        this.driver = driver;
    }

    public long countPeople() {
        try (Session session = driver.session()) {
            return session.run("MATCH (p:Person) RETURN count(p) AS total")
                .single()
                .get("total")
                .asLong();
        }
    }
}
~~~

With Spring Data Neo4j, repositories and templates manage sessions via SDN infrastructure. Do not open extra `Driver` or `Session` instances per request without a clear reason. If you open a session manually, ensure both the session and its result are consumed and closed properly.

Do not store a `Session` in a singleton service field or share one session across multiple requests. Share the `Driver` bean; let each operation create its own session through SDN or the Driver.

## 3. Pools Hold In-Use and Idle Connections

The connection pool keeps Bolt connections for reuse. The pool has a maximum capacity covering both active and idle connections. When a query finishes and the session releases resources, the connection can return to the idle state for subsequent requests.

Neo4j Java Driver 6.3 uses these important defaults:

| Setting | Default | Meaning |
|---|---:|---|
| `maxConnectionPoolSize` | `100` | Maximum connections in the pool per endpoint/database scope |
| `connectionAcquisitionTimeout` | `60 seconds` | Maximum time to wait for an available connection |
| `connectionTimeout` | `30 seconds` | Timeout for establishing a socket connection |
| `maxConnectionLifetime` | `1 hour` | Maximum age of a connection before eviction upon acquisition |

With a `bolt://` URI, the pool limit applies to total connections to that direct endpoint. With a routing `neo4j://` URI, `maxConnectionPoolSize` applies per cluster member. Therefore, do not interpret `100` as the cluster-wide total connection cap across all topologies.

When the pool reaches capacity, the Driver waits for a connection to return up to `connectionAcquisitionTimeout`. If the timeout expires without acquiring a connection, the operation fails. Setting acquisition timeout to `0` disables the wait limit, which can leave requests waiting indefinitely under pool saturation.

## 4. Sizing Pools from Concurrency and Connection Hold Time

Pool size should be chosen from real workload characteristics and Neo4j's processing capacity, not simply web server thread counts.

A helpful estimate is Little's Law:

\[
L \approx \lambda \times W
\]

Where:

- `L` is the average number of concurrently active operations.
- `\lambda` is the number of database operations started per second.
- `W` is the average time in seconds an operation holds a connection.

For example, if an application averages 40 DB operations per second and each holds a connection for ~0.15 seconds, average concurrency is roughly 6 connections. This is only a mean estimate; peak bursts, latency variance, and long queries create higher demand. Measure p95/p99 and test peak load before choosing a cap.

Guiding principles:

- Too small a pool causes queuing and elevates acquisition latency.
- Too large a pool can push too many concurrent queries into Neo4j, raising CPU, memory, lock contention, and query latency.
- Slow queries hold connections longer, making the pool appear starved even when the root cause is a query plan or data skew.
- A transaction spanning multiple application steps holds connections longer than necessary.
- Scaling application replicas gives each replica its own Driver and pool; total connections scale with replica count.

For instance, 5 replicas each configured with a max pool of 80 can open far more connections than a single replica. With routing drivers, also account for limits per cluster member. Always compare aggregate connection demand against the limits and capacity of your Neo4j cluster.

## 5. Customizing the Pool Through Spring Boot

Spring Boot auto-configures `Driver` when `spring-boot-starter-data-neo4j` is on the classpath. You can preserve auto-configuration and tune `Config.ConfigBuilder` via a `ConfigBuilderCustomizer` bean.

The example below uses the Spring Boot 3.x package:

~~~java
import java.util.concurrent.TimeUnit;

import org.springframework.boot.autoconfigure.neo4j.ConfigBuilderCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class Neo4jDriverConfiguration {

    @Bean
    ConfigBuilderCustomizer neo4jPoolCustomizer() {
        return config -> config
            .withMaxConnectionPoolSize(80)
            .withConnectionAcquisitionTimeout(5, TimeUnit.SECONDS)
            .withConnectionTimeout(3, TimeUnit.SECONDS)
            .withFetchSize(500);
    }
}
~~~

The numbers `80`, `5 seconds`, `3 seconds`, and `500` merely illustrate configuration syntax, not universal production recommendations. Start from defaults, measure load, then change one parameter at a time and compare results.

Spring Boot 4 moves `ConfigBuilderCustomizer` to the `org.springframework.boot.neo4j.autoconfigure` package. Use the package matching your application's Spring Boot major version.

If instantiating `Driver` manually with `GraphDatabase.driver(...)`, pass a `Config` built from `Config.builder()` and take responsibility for closing the Driver. In standard Boot applications, prefer the customizer so you do not inadvertently replace the Driver bean SDN relies on.

## 6. Do Not Create a New Driver or Session Per Request

A common anti-pattern is creating a Driver per request:

~~~java
import java.util.Map;

import org.neo4j.driver.AuthToken;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;
import org.neo4j.driver.Session;

// Avoid: every call creates a brand-new Driver and pool.
public String findPersonName(String uri, AuthToken authToken, String id) {
    Driver driver = GraphDatabase.driver(uri, authToken);
    try {
        try (Session session = driver.session()) {
            return session.run(
                    "MATCH (p:Person {id: $id}) RETURN p.name AS name",
                    Map.of("id", id))
                .single()
                .get("name")
                .asString();
        }
    } finally {
        driver.close();
    }
}
~~~

Every Driver creates its own pool, event loops, and network resources. Repeatedly constructing Drivers drives up handshake overhead, connection churn, and open sockets. Inject a shared Driver bean instead:

~~~java
import org.neo4j.driver.Driver;
import org.springframework.stereotype.Repository;

@Repository
public class PersonLookup {

    private final Driver driver;

    public PersonLookup(Driver driver) {
        this.driver = driver;
    }
}
~~~

If you need to access multiple databases or users, configure session/database selection or impersonation via Driver/SDN APIs rather than creating a new Driver per request.

## 7. Sessions and Results Must Be Released

An active session ties up connection resources. Failing to close sessions can exhaust the pool or leak sockets. With synchronous APIs, always consume results within the session scope and close the session:

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Record;
import org.neo4j.driver.Result;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

public void streamNames(Driver driver) {
    try (Session session = driver.session(
            SessionConfig.builder()
                .withDatabase("neo4j")
                .build())) {

        Result result = session.run("""
            MATCH (p:Person)
            RETURN p.name AS name
            ORDER BY name
            """);

        while (result.hasNext()) {
            Record record = result.next();
            consumeName(record.get("name").asString());
        }
    }
}
~~~

Do not return an unconsumed `Result` outside and immediately close the session. Read the entire result or use reactive APIs with resource lifecycles bound inside the publisher. For large results, avoid calling `list()` unless you genuinely need all records in memory.

In Spring Data Neo4j, let repositories/templates manage sessions. You do not need to manually close internal resources managed by SDN.

## 8. What Is Fetch Size?

Since Bolt 4, the Driver can pull records in batches rather than requesting the entire result at once. `fetchSize` specifies the maximum number of records requested per batch for results from `Session` and `AsyncSession` APIs.

Neo4j Java Driver 6.3 defaults `fetchSize` to `1000`. You can change the default with `Config.ConfigBuilder.withFetchSize(...)` or override it per session via `SessionConfig.Builder.withFetchSize(...)`.

Fetch size affects:

- Number of network exchanges required to consume the full result.
- Number of records buffered by the Driver while the consumer processes prior ones.
- Client-side memory held for unconsumed records.
- Latency and throughput when queries return many records.

Fetch size does not cap total returned records, does not cap concurrent queries, and does not reduce Cypher work on the server. A query can still scan or expand many nodes before emitting its first record.

## 9. Choosing a Large vs. Small Fetch Size

Fetch size introduces a trade-off:

| Fetch Size | Benefits | Costs / Risks |
|---|---|---|
| Small | Smaller client buffer; consumer throttles data more granularly | More pulls/round trips, higher network overhead on large results |
| Large | Fewer pulls; can raise throughput when network and consumer are fast | Larger buffer, higher memory; may prefetch many records before processing finishes |
| `-1` (sync/async) | Driver pulls all results immediately after query run | Disables fetch-size batching/backpressure; risky for large results under limited memory |

No single value is optimal for every query. Results of a few dozen records rarely need tuning. For hundreds of thousands of records, measure memory, consumption time, round trips, and downstream processing speed.

A safe rule is starting at the default `1000`, then testing lower or higher values with representative datasets. Do not set `-1` to "speed things up" without knowing result sizes and heap limits.

## 10. Setting Fetch Size Driver-Wide or Per Session

Set the Driver-wide default:

~~~java
import org.neo4j.driver.Config;

Config config = Config.builder()
    .withFetchSize(500)
    .build();
~~~

Override on a synchronous session:

~~~java
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

try (Session session = driver.session(
        SessionConfig.builder()
            .withDatabase("neo4j")
            .withFetchSize(200)
            .build())) {
    // Results from this Session use a fetch size of 200.
}
~~~

Session-level fetch size overrides the Driver default for that session. This is useful when certain batch jobs read huge volumes while typical request queries need different behavior.

Important note: `withFetchSize` applies to results from `Session` and `AsyncSession`. With reactive sessions, batch pulling is governed by subscription demand; do not treat fetch size as a reactive backpressure knob.

## 11. Backpressure in Reactive Streams

In a reactive flow, the subscriber signals how many items it is ready to receive via demand. The Driver paces record requests to Neo4j according to that demand. If downstream processing slows down, the source pauses pulling subsequent batches instead of flooding client memory with unbounded records.

Conceptual flow:

~~~text
Reactor subscriber
      |
      | request(n)
      v
Spring Data Neo4j reactive publisher
      |
      v
Neo4j Driver ReactiveSession
      |
      | pull records by demand
      v
Neo4j server
      |
      v
onNext(record) -> process -> request next
~~~

Backpressure is especially helpful when reading many records where each record requires slow downstream processing. Consumers pull data at their own processing pace instead of receiving the entire result immediately.

Reactive sessions do not use `fetchSize` the way synchronous sessions do. Reactive batch sizes and pull cadence are controlled through subscription requests.

## 12. Keeping ReactiveSession Lifecycle Inside the Publisher

When using `ReactiveNeo4jRepository`, `ReactiveNeo4jTemplate`, or `ReactiveNeo4jClient`, SDN manages sessions and resources. If integrating directly with the Neo4j Java Driver reactive API, the session must be created upon subscription and closed upon completion, error, or cancellation.

The Neo4j Driver guides using `Flux.usingWhen(...)` to bind session lifetime to the reactive chain:

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.reactivestreams.ReactiveResult;
import org.neo4j.driver.reactivestreams.ReactiveSession;
import org.neo4j.driver.Record;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public Flux<Record> streamPeople(Driver driver) {
    return Flux.usingWhen(
        Mono.fromSupplier(() -> driver.session(
            ReactiveSession.class,
            SessionConfig.builder()
                .withDatabase("neo4j")
                .build()
        )),
        session -> Mono.fromDirect(
                session.run("MATCH (p:Person) RETURN p.name AS name"))
            .flatMapMany(ReactiveResult::records),
        ReactiveSession::close
    );
}
~~~

Do not create a `ReactiveSession` outside the pipeline and hold it open waiting for a subscription. An open idle session still ties up resources and can exhaust available sessions/connections. In SDN applications, favor `ReactiveNeo4jClient` or reactive repositories so the framework handles lifecycles.

Cancellation must also be handled: when an HTTP client disconnects or a subscriber cancels, reactive resource cleanup must run to release the session and connection.

## 13. Backpressure Does Not Cap Total Requests

Backpressure operates per reactive subscription. If 500 concurrent HTTP requests each subscribe to a query, every pipeline can still issue database demand. Backpressure prevents a single pipeline from receiving records faster than its consumer handles them, yet does not throttle 500 pipelines down to 50 concurrent queries.

To cap fan-out inside a pipeline, set concurrency on `flatMap`:

~~~java
import com.example.graph.domain.Person;
import reactor.core.publisher.Flux;

public Flux<Person> loadPeople(Flux<String> ids) {
    return ids.flatMap(
        id -> personRepository.findById(id),
        32
    );
}
~~~

The parameter `32` caps how many inner publishers are subscribed to concurrently within this pipeline. It is not a global cap across all HTTP requests in the application.

If you need to cap total queries across a service, use a bulkhead/semaphore or concurrency limit at the ingress/service layer. Set limits based on database capacity and real load tests.

## 14. limitRate, Buffering, and collectList

`limitRate(n)` shapes how Reactor requests elements upstream in chunks. It is helpful for regulating demand on a single pipeline:

~~~java
import com.example.graph.domain.Person;
import reactor.core.publisher.Flux;

public Flux<Person> streamPeople() {
    return personRepository.findAll()
        .limitRate(128);
}
~~~

`limitRate` does not replace pool size and does not enforce a global request limit across the application.

`onBackpressureBuffer()` creates a buffer when downstream lags behind. Buffers can grow memory usage if the source continuously outpaces the consumer; configure bounds and an overflow policy if buffering is truly necessary. Since the Neo4j reactive driver respects demand, prefer propagating backpressure upstream to the source rather than buffering unboundedly.

Avoid collecting a large `Flux` into a `List`:

~~~java
Mono<List<Person>> allPeople = personRepository.findAll()
    .collectList();
~~~

`collectList()` waits for the entire result and holds every entity in the heap. For large result sets, process records incrementally, paginate, or stream responses. If an API must return a massive JSON array, evaluate memory and connection hold times; streaming responses or paginated endpoints are usually better fits.

## 15. Fetch Size Does Not Replace LIMIT or Pagination

Fetch size governs how the Driver pulls batches of records. It does not limit how many total records a query returns. If an endpoint only needs 50 results, limit directly in Cypher or use pagination:

~~~cypher
MATCH (p:Person)
WHERE p.active = true
RETURN p
ORDER BY p.id
LIMIT $limit
~~~

For large datasets, use keyset pagination on a stable property instead of large `SKIP` offsets:

~~~cypher
MATCH (p:Person)
WHERE p.id > $afterId
RETURN p
ORDER BY p.id
LIMIT $pageSize
~~~

Pagination shrinks returned record counts and resource hold times. Fetch size then simply controls how batches are pulled within that bounded result.

## 16. Long Transactions Exhaust the Pool Quickly

A transaction typically holds a connection for the entire duration needed to execute and finish. If a transaction wraps business logic, external HTTP calls, or user waits, the pool stays occupied far longer than necessary.

Example to avoid:

This snippet illustrates transaction boundaries; dependencies are injected into the service:

~~~java
@Transactional
public void processOrder(Order order) {
    orderRepository.save(order);
    paymentGateway.charge(order);  // External I/O inside the database transaction
    notificationClient.send(order); // Waiting on another remote service
}
~~~

If external service calls take several seconds, the Neo4j transaction may hold resources the entire time. Shrink transactions to the graph reads/writes requiring atomicity; execute external I/O at appropriate boundaries and use retries/outbox patterns when business rules require reliability.

With reactive transactions, keep atomic database operations inside one pipeline while avoiding chaining slow unrelated tasks into the same transaction. Backpressure can slow record consumption; if a transaction stays open throughout slow processing, the connection can also remain held longer.

## 17. Multiple Application Replicas and Total Cluster Connections

Each Driver instance in each application process owns a pool. When scaling horizontally, every replica has its own pool:

~~~text
Application replica A -> Driver A -> pool A
Application replica B -> Driver B -> pool B
Application replica C -> Driver C -> pool C
                         |
                         v
                    Neo4j cluster
~~~

With a routing `neo4j://` URI, a Driver may maintain connection pools per cluster member. Hence total potential connections depend on:

- Number of application replicas.
- `maxConnectionPoolSize` per Driver.
- Number of cluster members each Driver connects to.
- Member roles and query types (read/write).
- Other applications, workers, and tools accessing Neo4j simultaneously.

Do not raise per-replica pool sizes without calculating the total. For example, 10 replicas with a pool of 100 can generate substantial potential connection load; with a routing driver, connections may multiply per member. Cross-check against connection limits, CPU, memory, and capacity on each server.

## 18. Shedding Load Under Heavy Concurrency

The connection pool is the final boundary at the connection layer. To protect the database during traffic spikes, also enforce concurrency controls at the request layer:

- Cap concurrent DB tasks per endpoint or use case.
- Use bulkheads so one heavy query cannot starve capacity for critical requests.
- Align request timeouts with acquisition timeouts and query timeouts.
- Rate-limit or queue batch/import jobs instead of firing thousands of queries at once.
- Return controlled overload errors once limits are reached instead of queuing requests indefinitely.
- Isolate heavy analytical reads, reporting, or exports from low-latency interactive workloads when architecture demands it.

Do not set an overly long acquisition timeout merely to hide errors. Longer waits keep requests and threads holding resources longer, creating cascading failures as load rises.

## 19. Monitoring Pools, Queries, and Consumers

When investigating performance, monitor at least three layers:

| Layer | Metrics to Watch | Bottleneck Signs |
|---|---|---|
| Application | Request rate, concurrency, p95/p99 latency, timeouts, queue/bulkhead rejections | Requests arrive faster than they complete |
| Driver/pool | Telemetry/logs for active/idle connections (if enabled), acquisition latency, acquisition timeouts, session leaks | Pool frequently hits cap or waits grow long |
| Neo4j/query | Query duration, CPU, memory, lock waits, record counts, execution plans | Slow queries or server saturation |
| Consumer | Per-record processing time, buffer size, cancellations, items buffered in memory | Slow downstream, growing buffers, or long-held results |

Do not assume the pool is too small just because acquisition timeouts occur. Check how long queries hold connections, whether sessions are leaking, whether `collectList()` buffers huge data, or whether transactions stay open too broadly. One slow query missing an index can saturate the pool even when request volume hasn't changed.

Using `EXPLAIN`/`PROFILE`, inspect query plans before raising concurrency. Optimizing Cypher, indexes, traversal scope, and projections usually yields far greater gains than simply enlarging the pool.

## 20. Load Testing and Choosing Configuration

A tuning workflow can follow these steps:

1. Measure a baseline with default pool and fetch size settings.
2. Run a realistic workload mixing simple reads, multi-hop graph queries, and multi-record queries.
3. Record throughput, p50/p95/p99 latency, acquisition latency, timeouts, CPU, memory, and heap.
4. Identify whether the bottleneck is query/server, pool acquisition, network, mapping, or consumer.
5. Change only one parameter at a time: pool size, acquisition timeout, fetch size, or concurrency.
6. Re-run the exact same workload and compare results.
7. Test replica scaling and concurrent batch jobs running alongside interactive traffic.

A helpful test matrix:

| Test | Pool | Fetch Size | Consumer | What to Observe |
|---|---|---:|---|---|
| Baseline | Default | 1000 | Fast processing | Baseline throughput and latency |
| Small pool | Lower than baseline | 1000 | Fast processing | Acquisition waits and timeouts |
| Large pool | Higher than baseline | 1000 | Fast processing | Whether server CPU/latency rises |
| Small batch | Unchanged | 200 | Slow processing | Memory, round trips, and total completion time |
| Large batch | Unchanged | 2000 | Slow processing | Buffer/heap usage and throughput |
| Reactive demand | Unchanged | Subscription-driven | Chunked requests | Backpressure, cancellations, and session lifetime |

Do not pick a configuration solely for peak throughput. Prioritize steady latency, resource headroom, and predictable behavior under overload.

## 21. Common Mistakes

| Symptom | Possible Cause | Fix |
|---|---|---|
| `Connection acquisition timed out` | Pool full, slow queries holding connections, long transactions, or session leaks | Inspect acquisition latency, query duration, and session lifecycle before enlarging pool |
| Enlarging pool makes queries even slower | Neo4j receives too many concurrent queries | Lower concurrency, optimize queries, and measure server capacity |
| Heap spikes on large graph reads | Fetch size too high, `collectList()`, or holding results in memory | Shrink batches, stream, or paginate |
| Excessive round trips reading results | Fetch size too small relative to record size and network | Test larger fetch sizes alongside memory metrics |
| Reactive requests still exhaust the pool | Per-subscription backpressure does not limit total requests | Add bulkheads or concurrency caps at the application layer |
| Leaked sessions | Unclosed sessions or missing cleanup in reactive pipelines | Use try-with-resources or `usingWhen` |
| Query results fail to complete | Result not fully consumed or cancellation mishandled | Consume/close results according to lifecycle |
| Adding replicas causes connection spikes | Each replica creates its own Driver and pool | Calculate total pools across replicas and cluster members |
| `fetchSize` has no effect on reactive queries | Reactive sessions pull batches via subscription demand | Tune Reactor demand/operators instead of `withFetchSize` |
| Long wait ending in request timeout | Acquisition timeout exceeds request latency budget | Align timeouts and shed load earlier |

## 22. Key Principles to Remember

- Share one `Driver` bean; never create a Driver per request.
- Never share a `Session` across threads or requests; always release sessions and results.
- The pool caps concurrent connections; Driver 6.3 defaults to 100.
- Default acquisition timeout is 60 seconds; a full pool waits up to the timeout and then errors.
- With `bolt://`, pool size limits total connections to the endpoint; with `neo4j://`, it applies per cluster member.
- Size pools from concurrency and connection hold time, and compute totals when scaling replicas.
- `fetchSize` defaults to 1000 for Session/AsyncSession results and can be overridden per session.
- `fetchSize` does not limit total records, concurrent queries, or server work.
- `fetchSize = -1` disables batching/backpressure for sync/async APIs; avoid on large results.
- Reactive sessions pace record pulling via subscription demand; do not use fetch size for reactive backpressure.
- Per-pipeline backpressure is not a global request cap; apply concurrency caps/bulkheads as needed.
- Keep transactions short, tune Cypher, and avoid buffering huge results into heap.
- Measure pool acquisition, query duration, consumer speed, and Neo4j resources before tuning.

When many requests access Neo4j concurrently, the pool governs how many connections operate simultaneously, fetch size tunes how the Driver pulls result batches, and backpressure lets reactive consumers pace incoming data. Keeping these three mechanisms distinct, managing session lifecycles properly, and capping concurrency to match database capacity keeps latency stable under rising load.

## References

- [Neo4j Java Driver 6.3 – Config.ConfigBuilder API](https://neo4j.com/docs/api/java-driver/current/org.neo4j.driver/org/neo4j/driver/Config.ConfigBuilder.html)
- [Neo4j Java Driver 6.3 – SessionConfig.Builder API](https://neo4j.com/docs/api/java-driver/current/org.neo4j.driver/org/neo4j/driver/SessionConfig.Builder.html)
- [Neo4j Java Driver Manual – Control results flow with reactive streams](https://neo4j.com/docs/java-manual/current/reactive/)
- [Neo4j Java Driver Manual – Run your own transactions and close sessions](https://neo4j.com/docs/java-manual/current/transactions/)
- [Neo4j Java Driver Manual – Connection and Driver lifecycle](https://neo4j.com/docs/java-manual/current/connect/)
- [Neo4j Java Driver Manual – Performance recommendations](https://neo4j.com/docs/java-manual/current/performance/)
- [Spring Boot 3.5 – Working with Neo4j](https://docs.spring.io/spring-boot/3.5/reference/data/nosql.html)
- [Spring Boot 3.5 – ConfigBuilderCustomizer API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/autoconfigure/neo4j/ConfigBuilderCustomizer.html)
