# Environment-Specific Timeouts, Retries, and Resource Limits

A Spring Data Neo4j (SDN) application runs reliably when timeouts, retry policies, and resource limits follow a single unified operational budget. If each layer waits too long or retries independently, a request can hold sessions and connections longer than needed, create queues in the pool, and amplify database load right when the system is already degraded.

You must distinguish the configuration layers: connection timeout, pool acquisition timeout, Neo4j transaction timeout, Neo4j Java Driver retry budget, connection pool size, fetch size, and DBMS-side concurrency/memory limits. These values serve different purposes; they cannot be replaced by one generic timeout number.

This lesson focuses on organizing configuration across local development, test, staging, and production; setting ordered deadlines; bounding retries safely; and measuring load before increasing pool size or concurrency.

## 1. Map of Timeout and Limit Layers

A request invoking a repository passes through multiple layers before returning a result:

~~~mermaid
flowchart TD
    A["HTTP request / caller deadline"] --> B["Service deadline"]
    B --> C["Acquire connection from Driver pool"]
    C --> D["Open transaction on Neo4j"]
    D --> E["Run Cypher and read results"]
    E --> F["Commit / rollback"]
    F --> G["Return response"]
~~~

Each layer has its own boundary:

| Setting | What Does It Control? | What It Does Not Mean |
| --- | --- | --- |
| Request timeout | How long the caller waits for a response | That Neo4j has definitely stopped the query when the client times out |
| Connection timeout | Time to establish a network connection to the server per Driver configuration | How long a query is allowed to run |
| Connection acquisition timeout | How long to wait for the Driver to provide a usable connection from the pool | A cap on records or transactions |
| Transaction timeout | How long a transaction is allowed to run before Neo4j terminates it | Retry budget |
| Max transaction retry time | Maximum duration Driver managed transactions may retry on retryable errors | Timeout of a single query execution |
| Max connection pool size | Maximum number of connections in the pool | Maximum requests across the entire system |
| Fetch size | Number of records fetched per batch in certain synchronous session modes | Limit on total records returned |
| Transaction memory/concurrency limit | Transaction resources Neo4j permits to be consumed | Java application heap limit |

A practical deadline ordering is:

- Pool acquisition must be short so requests do not queue for too long.
- Transaction timeout must be smaller than the service deadline.
- Total time for connecting, running the transaction, and retrying must fit within the request deadline.
- Request timeout at the gateway or HTTP client should be slightly larger than the internal deadline so the application has time to return a controlled error.

For example, if an API has a 5-second deadline, do not allow the Driver to retry for 30 seconds before failing. Reserve budget for connection acquisition, transaction execution, and serialization/response.

## 2. Configuring the Driver with Spring Boot Properties

When using `spring-boot-starter-data-neo4j`, Spring Boot auto-configures the Neo4j Java Driver. Connection and pool properties typically sit under `spring.neo4j`:

~~~yaml
spring:
  neo4j:
    uri: bolt://localhost:7687
    authentication:
      username: neo4j
      password: from-local-secret
    connection-timeout: 5s
    max-transaction-retry-time: 3s
    pool:
      connection-acquisition-timeout: 2s
      max-connection-pool-size: 20
      max-connection-lifetime: 30m
      metrics-enabled: true
      log-leaked-sessions: false

  data:
    neo4j:
      database: neo4j
~~~

This example uses illustrative local values. In real environments, URI, username, password, and database should be supplied from environment variables or a secret manager. Never commit real passwords into the repository.

Properties to understand:

- `spring.neo4j.uri`: Bolt address or URI matching the Neo4j topology.
- `spring.neo4j.connection-timeout`: connection timeout per the binding and description of the Spring Boot version in use. In Spring Boot 3.4, the property appendix describes it as the timeout for borrowing a connection from the pool.
- `spring.neo4j.max-transaction-retry-time`: limits how long Driver managed transactions are retried.
- `spring.neo4j.pool.connection-acquisition-timeout`: limits how long to wait for a connection from the pool.
- `spring.neo4j.pool.max-connection-pool-size`: caps the number of connections in the pool.
- `spring.neo4j.pool.max-connection-lifetime`: maximum age of a connection before the Driver discards it.
- `spring.neo4j.pool.metrics-enabled`: enables pool metrics when supported by the Boot/Driver version.
- `spring.neo4j.pool.log-leaked-sessions`: helps investigate unclosed sessions.
- `spring.data.neo4j.database`: default database used by SDN.

Property names and Java packages can change across Spring Boot release lines. Check the configuration metadata and documentation for the exact version your project manages. Spring Boot 3.x and 4.x changed package locations for several Neo4j configuration APIs.

## 3. Distinguishing Connection Timeout and Connection Acquisition Timeout

These two timeouts address two different problems.

**Connection timeout** relates to establishing a network connection to Neo4j. If DNS, TCP, TLS, or the server handshake does not complete within the allowed window, connection establishment fails.

**Connection acquisition timeout** bounds how long the Driver waits for an available connection from the pool. If the pool has reached max size and all existing connections are busy, new requests must wait for a connection to be returned or hit the acquisition timeout.

For example:

- Server unreachable: a connection establishment timeout can occur.
- Server healthy but all connections busy: an acquisition timeout can occur.
- Connection acquired quickly yet Cypher runs slowly: this is a transaction/query timeout or query performance issue.

Do not increase the acquisition timeout to mask an under-provisioned pool. If the pool regularly exhausts, inspect session lifecycle, query latency, transaction duration, and concurrency before raising max pool size.

The Neo4j Java Driver provides distinct APIs such as `withConnectionTimeout(...)` and `withConnectionAcquisitionTimeout(...)`. In the Driver API, `withConnectionTimeout(...)` is the socket connection timeout, while `withConnectionAcquisitionTimeout(...)` is the wait time to acquire an appropriate connection. Spring Boot's property appendix describes `spring.neo4j.connection-timeout` separately; since bindings and descriptions can vary by Boot release line, check configuration metadata for your exact dependency when distinguishing socket open time from pool acquisition time.

## 4. Transaction Timeouts Must Be Set at the Transaction/Database Layer

HTTP request timeouts or connection pool timeouts do not replace transaction timeouts. If the client disconnects while a query is running, do not assume the server-side transaction terminates immediately.

Neo4j supports a default DBMS-level transaction timeout via:

~~~properties
db.transaction.timeout=15s
~~~

The default `0s` means transaction timeouts are disabled. Set a positive duration so Neo4j terminates transactions running past the allowed time.

You can inspect the settings:

~~~cypher
SHOW SETTINGS
YIELD name, value, defaultValue, isDynamic
WHERE name IN [
    'db.transaction.timeout',
    'db.transaction.concurrent.maximum',
    'db.memory.transaction.max',
    'db.memory.transaction.total.max'
]
RETURN name, value, defaultValue, isDynamic
ORDER BY name
~~~

If a per-transaction timeout is needed when using the Neo4j Java Driver directly, the Driver supports `TransactionConfig`:

~~~java
import java.time.Duration;

import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.TransactionConfig;

try (Session session = driver.session(
        SessionConfig.builder()
            .withDatabase("application")
            .build())) {

    var result = session.executeRead(
        tx -> tx.run("""
                MATCH (person:Person {id: $id})
                RETURN person.name AS name
                """,
                java.util.Map.of("id", personId))
            .single()
            .get("name")
            .asString(),
        TransactionConfig.builder()
            .withTimeout(Duration.ofSeconds(5))
            .withMetadata(java.util.Map.of(
                "application", "spring-data-neo4j",
                "operation", "find-person"
            ))
            .build()
    );
}
~~~

This example uses the Driver API directly. When working through SDN repositories and `Neo4jClient` inside Spring-managed transactions, use SDN's transaction manager and verify how your version applies transaction definitions/timeouts. Never open a standalone Driver transaction inside an SDN transaction expecting the two transactions to join automatically.

Spring supports declaring a timeout in seconds on transactions:

~~~java
@Transactional(timeout = 8)
public Order createOrder(CreateOrderCommand command) {
    // Repository operations belong to this transaction.
}
~~~

This timeout is passed through Spring's transaction infrastructure. Verify via integration tests that your application's transaction manager and SDN/Driver version actually enforce it in Neo4j. Setting a database-wide default via `db.transaction.timeout` on the server remains an essential safety net.

A custom transaction timeout can override the server-side default timeout. Some older Neo4j versions follow different rules when a custom timeout exceeds the server default; check the documentation for your exact database version.

## 5. Retry Budget Is Not a Query Timeout

`spring.neo4j.max-transaction-retry-time` controls the maximum time the Driver permits retries for managed transactions. The Driver only retries errors classified as retryable, typically transient errors from temporary outages or cluster leader switches.

This property does not mean each query is allowed to run for that duration. A long-running query needs a transaction timeout or its own limit; the retry budget solely determines how long the Driver may continue retrying a managed transaction.

Also distinguish between two execution paths:

- Driver managed transactions such as `executeRead`/`executeWrite` include built-in retry behavior.
- Explicitly opened transactions or Spring-managed transactions via SDN should not be assumed to automatically replay the entire callback like the managed transaction API.

Therefore, do not treat `max-transaction-retry-time` as a universal retry policy for every repository method. Identify the exact API and transaction path your application uses.

## 6. Retries Must Be Safe and Bounded

A managed transaction callback can be re-executed when the Driver encounters a retryable error. Code inside the callback must therefore be idempotent and must not rely on side effects that are only allowed to happen once.

A `MERGE` statement keyed by a stable identifier can prevent repeated writes from creating duplicate nodes:

~~~cypher
MERGE (order:Order {id: $orderId})
ON CREATE SET
    order.createdAt = datetime(),
    order.status = 'PENDING'
RETURN order
~~~

If `orderId` is an idempotency key derived from the business request and backed by an appropriate uniqueness constraint, repeated attempts can resolve to the same `Order`. Update behavior when the node already exists must still be explicitly designed; `MERGE` does not automatically make every business operation idempotent.

Never place the following actions inside a callback that may be retried:

- Sending emails or SMS.
- Calling a payment provider.
- Publishing messages directly to a broker.
- Writing files or incrementing counters outside the transaction.
- Mutating global variables or shared state.

If side effects must happen after graph commit, use an appropriate event/outbox pattern. With an outbox, write the event in the same Neo4j transaction, and let a worker deliver messages with an idempotency key and its own retry policy.

Retry only transient errors or errors classified as retryable. Never endlessly retry Cypher syntax errors, authentication failures, authorization denials, constraint violations, or invalid inputs.

If the application also uses Spring Retry, Resilience4j, or HTTP client retries, avoid stacking multiple uncoordinated retry layers without a shared budget. For example, 3 Driver retries × 3 service retries × 3 gateway retries can produce up to 27 deep executions. Designate one primary retry owner, cap attempt counts, use exponential backoff with jitter, and stop when insufficient request deadline remains.

## 7. Designing the Connection Pool Around Concurrency

The Neo4j Java Driver manages the connection pool. Pool size should be calculated from actual concurrent database-accessing requests, connection hold duration, and Neo4j's serving capacity.

Guidelines:

- One `Driver` is normally shared across the application; do not create a new `Driver` per request.
- `Session` is lightweight but not thread-safe; never share a single `Session` across concurrent threads.
- Close sessions/resources properly per their lifecycle so connections return to the pool.
- Connection pool size is a per-Driver-instance limit, not a global limit across the whole deployment.
- Increasing pool size can raise concurrent transaction counts and overload the DBMS if the database lacks CPU, memory, or I/O.

If 4 application replicas each configure a max pool size of 30, each replica can hold up to 30 pooled connections to a corresponding target/database. Total potential connections from the application can reach 120, excluding other clients. With a routing driver in a cluster, pools also depend on which server members the Driver connects to.

Do not treat a default max pool size of 100 as mandatory. Measure active connections, connection acquisition latency, active transactions, and query latency before increasing it.

## 8. Fetch Size, Streaming, and Bounding Returned Data

The Neo4j Java Driver uses fetch size to control how many records are pulled per batch in certain synchronous session modes. Modern Drivers typically default to a fetch size of 1000 records; this can be adjusted via `ConfigBuilder` or `SessionConfig`.

Fetch size does not cap the total number of records returned by a query. If a query produces one million records and the application calls `list()` or `collectList()` to hold them all in memory, a smaller fetch size only changes batch transport; the application will still materialize all one million records.

With the reactive driver, data flow is regulated by Reactor demand/subscription rather than synchronous session fetch size. Nevertheless, an application can still create memory pressure by calling `collectList()` on a large stream or setting `flatMap` concurrency too high.

Bound data at the query level:

~~~cypher
MATCH (person:Person)
WHERE person.tenantId = $tenantId
RETURN person.id AS id, person.name AS name
ORDER BY person.id
SKIP $skip
LIMIT $limit
~~~

Return only needed properties, paginate, or stream results as appropriate. Never load a massive entity graph when a use case needs only a few fields.

For large write operations, split work into finite-sized batch transactions. Neo4j retains change state within a transaction until completion; an oversized write transaction can consume significant memory. For imports or bulk updates, consider batch processing or appropriate Cypher subquery transactions instead of packing millions of mutations into one transaction.

## 9. Neo4j-Side Concurrency and Memory Limits

Driver-side pool size only constrains connections from one application. The DBMS enforces its own transaction and memory limits.

Key operational settings:

| Setting | Scope | Meaning |
| --- | --- | --- |
| `db.transaction.concurrent.maximum` | Database | Maximum concurrently executing transactions; current default is 1000 |
| `db.transaction.timeout` | Database | Default maximum transaction duration; `0s` disables timeout |
| `db.memory.transaction.max` | Database | Memory limit for a single transaction; `0` means no per-transaction limit |
| `db.memory.transaction.total.max` | Database | Total transaction memory limit within the database; `0` means no limit on this setting |
| `dbms.memory.transaction.total.max` | DBMS | Total transaction memory limit across databases; defaults to a fraction of DBMS heap |

Memory and concurrency settings must be tuned based on heap, page cache, number of databases, workload, and Neo4j edition/version. Never copy numbers from another machine without measuring.

You can reduce transaction pressure by:

- Splitting write batches into smaller transactions.
- Bounding concurrent requests at the application/service layer.
- Bounding `flatMap` concurrency in reactive pipelines.
- Avoiding holding transactions open while calling external APIs or waiting on users.
- Optimizing Cypher to reduce intermediate nodes/relationships.
- Limiting hydrated graph size and returned payloads.

## 10. Application-Layer Concurrency Limits

An application may receive more requests than its connection pool or Neo4j transactions can serve. When that happens, requests queue on the pool, driving up latency. Enforce deliberate concurrency limits at the application layer.

For example, in a reactive flow, cap concurrent repository operations:

~~~java
Flux<Person> loadPeople(Flux<String> personIds) {
    return personIds.flatMap(
        personRepository::findById,
        8
    );
}
~~~

The parameter `8` bounds concurrent inner publisher subscriptions within this operator. It is not an application-wide limit if multiple requests execute simultaneously. Combine it with a bulkhead/semaphore or web-layer request throttling for a global budget.

For imperative applications, use an executor with a bounded queue or an appropriate bulkhead. An unbounded queue merely turns overload into rising memory usage and latency.

Do not size concurrency solely by application CPU count. Graph queries can hold connections long due to traversals, locking, transactions, or large data transfers. Size using observed connection hold times and real throughput.

## 11. Differing Configurations by Environment

Each environment serves a different goal. The values below are illustrative starting points, not mandatory defaults or universal production sizing.

| Environment | Connection / Acquisition | Retry Budget | Transaction Timeout | Pool |
| --- | --- | --- | --- | --- |
| Local development | Short, around 2–3 seconds | 0–2 seconds so errors surface quickly | Around 10–15 seconds | Small, around 5–10 |
| Automated test | Short, around 1–2 seconds | 0–1 second so tests do not stall | Around 5–10 seconds | Small, around 3–5 |
| Staging | Near production | Same rules as production | Near production | Sized to load tests |
| Production | Based on real latency and network | Fits inside request deadline | Based on use-case SLO | Load-tested and capacity-planned |

**Local development** should fail fast when Neo4j is not running. Enable leak logging if needed to catch unclosed sessions. Avoid long retry configurations that make local attempts hang for tens of seconds.

**Automated tests** need short, predictable timeouts so tests fail fast when a container is not ready. Overly long retries can mask environment failures or hang CI. Use isolated databases/containers for parallel tests.

**Staging** should mirror production in topology, pooling, security, transaction timeouts, and resource limits. Use staging to test load, failover, pool exhaustion, and retries before releasing.

**Production** requires budgets derived from SLOs, p95/p99 latency, request deadlines, replica count, pool capacity, and Neo4j capacity. Never increase retries or pool size just to reduce visible error rates; sometimes failing fast helps the system recover sooner.

## 12. Example Configuration by Spring Profiles

A base configuration can hold shared defaults and read connection details from the environment:

~~~yaml
spring:
  neo4j:
    uri: bolt://localhost:7687
    authentication:
      username: neo4j
      password: from-secret-store
    connection-timeout: 5s
    max-transaction-retry-time: 3s
    pool:
      connection-acquisition-timeout: 2s
      max-connection-pool-size: 20
      max-connection-lifetime: 30m
      metrics-enabled: true
  data:
    neo4j:
      database: application
~~~

Local development profile:

~~~yaml
spring:
  neo4j:
    connection-timeout: 3s
    max-transaction-retry-time: 1s
    pool:
      connection-acquisition-timeout: 1s
      max-connection-pool-size: 5
      log-leaked-sessions: true
~~~

Test profile:

~~~yaml
spring:
  neo4j:
    connection-timeout: 2s
    max-transaction-retry-time: 0s
    pool:
      connection-acquisition-timeout: 1s
      max-connection-pool-size: 4
      log-leaked-sessions: true
~~~

Production profile:

~~~yaml
spring:
  neo4j:
    connection-timeout: 5s
    max-transaction-retry-time: 2s
    pool:
      connection-acquisition-timeout: 1s
      max-connection-pool-size: 40
      max-connection-lifetime: 30m
      metrics-enabled: true
      log-leaked-sessions: false
~~~

These numbers only illustrate profile overrides. A pool size of 40 only makes sense if total replicas, other clients, and DBMS capacity have been load-tested. A `0s` retry setting in tests should also be verified against your Driver version; when testing retry behavior, write dedicated tests rather than relying on default retries across every test.

Do not duplicate the entire configuration across profile files when only a few values change. Keep a base configuration and override only environment-specific values to prevent drift.

## 13. Customizing the Driver with `ConfigBuilderCustomizer`

If you need to adjust a Driver option not exposed as a Spring Boot property, use `ConfigBuilderCustomizer` instead of defining a brand-new `Driver` bean.

Example with Spring Boot 3.x:

~~~java
import java.util.concurrent.TimeUnit;

import org.springframework.boot.autoconfigure.neo4j.ConfigBuilderCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class Neo4jDriverConfiguration {

    @Bean
    ConfigBuilderCustomizer neo4jDriverCustomizer() {
        return config -> config
            .withFetchSize(500)
            .withConnectionLivenessCheckTimeout(
                5,
                TimeUnit.MINUTES
            )
            .withLeakedSessionsLogging();
    }
}
~~~

This example tunes fetch size for synchronous sessions and enables leaked session logging for investigation. Connection liveness checks balance detecting dead idle connections against the cost of extra network round trips upon checkout; do not set it too short without evidence it is needed.

Spring Boot invokes `ConfigBuilderCustomizer` beans when constructing the auto-configured `Driver`. Multiple customizers can be declared and are applied in configuration order. In Spring Boot 4, the package of `ConfigBuilderCustomizer` changes; import according to the API version you use.

If you declare a `Driver` bean manually, Spring Boot may back off from creating the auto-configured `Driver`. In that case, `spring.neo4j.*` properties may no longer apply as expected. Only manage `Driver` manually when you truly need full configuration control, and ensure every SDN component shares that same `Driver` instance.

## 14. Measuring to Size Pools and Timeouts

You cannot choose production values merely by reading defaults. Measure representative workloads.

Metrics to monitor:

| Metric | Signal to Observe |
| --- | --- |
| Connection acquisition latency | Elevated values can indicate pool exhaustion or slow connection creation |
| Connections in use / idle | Distinguishes undersized pools from connections held too long |
| Connection creation/failures | Reveals network, TLS, DNS, or server unavailability issues |
| Transaction duration | Identifies long transactions and queries needing optimization |
| Retry count and retry duration | Detects transient failures or retry storms |
| Query latency p50/p95/p99 | Compare against API SLOs |
| Active transactions | Detects unexpected concurrency surges |
| Transaction memory | Identifies memory-heavy queries or batches |
| Application heap/GC | Detects excessive graph hydration or result materialization |
| Error rate by category | Separates timeouts, auth, constraints, query syntax, and database unavailable |

Neo4j can inspect currently running transactions:

~~~cypher
SHOW TRANSACTIONS
YIELD transactionId, username, database, currentQuery,
      elapsedTime, status
RETURN transactionId, username, database, currentQuery,
       elapsedTime, status
ORDER BY elapsedTime DESC
~~~

Use query logs, transaction metadata, and application traces to link requests to queries. Avoid writing passwords, tokens, personal data, or full sensitive parameters into logs.

For pool metrics, enable the metrics support appropriate for your Spring Boot/Driver version and feed the data into your monitoring system. Alert on trends in acquisition latency, pool saturation, and retry rate rather than alerting only after exceptions appear.

## 15. Distinguishing Pool Saturation from Slow Queries

When requests slow down, determine where time is spent:

- If connection acquisition latency rises while query latency stays low, the pool or session lifecycle is likely the cause.
- If acquisition is low while transaction duration is high, investigate Cypher, indexes, traversals, lock contention, or hydrated graph size.
- If retry rate climbs alongside service-unavailable errors, inspect the network, cluster topology, and Neo4j health.
- If application heap spikes on queries returning many records, inspect fetch/streaming, projections, and full result materialization.
- If transaction memory climbs, inspect batch sizes, write volume, and how long transactions remain open.

Never enlarge the pool while queries are slow. More connections can allow more heavy queries to run concurrently, worsening database CPU and memory overload.

## 16. Common Configuration Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using retry time as a query timeout | Long queries can still run too long | Configure an explicit transaction timeout |
| Pool acquisition timeout too long | Requests queue up and hold resources | Keep it short relative to the request deadline |
| Raising max pool size without load testing | DBMS receives too many concurrent transactions | Size based on replicas and DBMS capacity |
| Retrying across multiple layers | Retry amplification and sudden load spikes | Maintain one bounded retry budget |
| Retrying every exception | Syntax/auth/constraint errors repeat fruitlessly | Retry only transient/retryable errors |
| Side effects inside transaction callbacks | Retried callbacks can send duplicate emails/messages | Use idempotency and an outbox |
| Using pool size to cap total requests | Fails to control deployment-wide concurrency | Add application-level bulkheads or rate limits |
| Fetch size too large | Increases memory and network pressure | Tune batch size and stream data |
| Fetch size too small | Increases pull rounds and network round trips | Benchmark with realistic workloads |
| Calling `collectList()` on huge streams | Application heap spikes sharply | Stream, paginate, or batch |
| Holding transactions open across external API calls | Locks and connections held too long | End transactions before side effects |
| Setting timeouts only on the HTTP client | Server-side queries can keep running | Set Neo4j-side transaction timeouts |
| Creating separate `Driver` instances per service | Overlapping pools and connections | Share one context-managed `Driver` |

## 17. Configuration Workflow for a New Environment

1. Define the API's request deadline and SLO.
2. Choose a transaction timeout smaller than the service deadline.
3. Choose a connection acquisition timeout so requests do not wait too long on the pool.
4. Set a connection timeout suited to the network and topology.
5. Determine whether the Driver API uses managed transaction retries.
6. Set a retry budget smaller than the remaining request time and retry only transient errors.
7. Size the pool based on replica count, database topology, and other clients.
8. Bound concurrency and batch sizes at the application layer.
9. Verify transaction timeout, concurrent maximum, and memory guardrails on the Neo4j side.
10. Load-test with production-like queries, graph sizes, and traffic distributions.
11. Monitor acquisition latency, transaction duration, retry rate, memory, and p95/p99.
12. Adjust one group of settings at a time and record benchmark results.
13. Test failover, database unavailable, pool exhaustion, and query timeouts.
14. Repeat the workflow when scaling replicas, changing topology, or altering workloads.

## 18. Self-Check Exercise

1. How does connection timeout differ from connection acquisition timeout?
2. Why is a retry budget not a query timeout?
3. Which kind of Driver transactions does `spring.neo4j.max-transaction-retry-time` apply to?
4. Why should you not assume every repository method automatically retries an entire transaction?
5. Under what condition must a managed transaction callback be idempotent?
6. Why must you not send emails or call payment providers inside a retryable transaction callback?
7. What does a pool size of 40 per replica mean when running four application replicas?
8. How does fetch size bound batches, and why does it not bound total record count?
9. How does reactive Driver backpressure differ from synchronous fetch size?
10. What do `db.transaction.timeout` and `db.transaction.concurrent.maximum` control?
11. Why should large write transactions be split into batches?
12. How do you distinguish pool saturation from a slow Cypher query?
13. Why does an HTTP client timeout not replace a Neo4j transaction timeout?
14. Which metrics should be monitored before increasing pool size?

Upon completing this lesson, you should be able to design a consistent timeout budget, distinguish Driver retries from application-layer retries, cap connections/concurrency/memory to match each environment's capacity, and use metrics to justify your configuration. This forms the foundation for keeping Spring Data Neo4j applications stable during traffic spikes or transient database disruptions.

## References

- [Spring Boot – Common Application Properties (Neo4j)](https://docs.spring.io/spring-boot/3.4/appendix/application-properties/index.html)
- [Spring Boot – Working with Neo4j](https://docs.spring.io/spring-boot/reference/data/nosql.html)
- [Spring Boot – ConfigBuilderCustomizer API](https://docs.spring.io/spring-boot/3.4/api/java/org/springframework/boot/autoconfigure/neo4j/ConfigBuilderCustomizer.html)
- [Neo4j Java Driver – Config](https://neo4j.com/docs/api/java-driver/current/org.neo4j.driver/org/neo4j/driver/Config.html)
- [Neo4j Java Driver – ConfigBuilder](https://neo4j.com/docs/api/java-driver/current/org.neo4j.driver/org/neo4j/driver/Config.ConfigBuilder.html)
- [Neo4j Java Driver – Transactions and retry behavior](https://neo4j.com/docs/java-manual/current/transactions/)
- [Neo4j Operations Manual – Database transactions](https://neo4j.com/docs/operations-manual/current/database-internals/transaction-management/)
- [Neo4j Operations Manual – Transaction and memory settings](https://neo4j.com/docs/operations-manual/current/configuration/configuration-settings/)
