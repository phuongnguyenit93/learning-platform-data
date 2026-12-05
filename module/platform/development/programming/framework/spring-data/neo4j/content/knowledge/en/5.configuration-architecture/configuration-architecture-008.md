# Managing the Lifecycle of Driver, Sessions, and Connection Resources

In a Spring Data Neo4j (SDN) application, the `Driver`, `Session`, transactions, and the connection pool each serve distinct roles. Understanding the lifecycle of each component helps the application reuse connections efficiently, avoid resource leaks, and ensure data operations execute within the proper transaction.

The standard operating principle is: create one shared `Driver` for the entire application, let Spring manage the driver's lifecycle, open sessions scoped to the required unit of work, and close sessions immediately once finished. For business logic using repositories or `Neo4jClient`, let Spring's transaction manager coordinate transactions. Only manage sessions and transactions manually when you genuinely need the low-level Java Driver API.

## 1. Connection Architecture in an SDN Application

An application can access Neo4j through repositories, `Neo4jTemplate`, `Neo4jClient`, or the Java Driver directly. All of these components rely on the `Driver` to communicate with the database.

```mermaid
flowchart TB
    APP["Spring service"]
    REPO["Neo4jRepository / Neo4jTemplate"]
    CLIENT["Neo4jClient"]
    TX["Spring transaction manager"]
    DRIVER["Shared Neo4j<br/>Driver"]
    POOL["Connection pool"]
    DB["Neo4j database"]

    APP --> REPO
    APP --> CLIENT
    REPO --> TX
    CLIENT --> TX
    REPO --> DRIVER
    CLIENT --> DRIVER
    TX --> DRIVER
    DRIVER --> POOL
    POOL --> DB
```

| Component | Role | Recommended Lifecycle |
|---|---|---|
| `Driver` | Manages connection settings, authentication, and the connection pool to Neo4j | Single shared application-wide instance; closed on application shutdown |
| `Session` | Establishes a work context, selects the database, and executes transactions | Short-lived per unit of work; closed after use |
| `Transaction` | Groups statements into a consistent unit of reads or writes | Starts and ends within the business scope |
| Connection pool | Reuses physical network connections to the Neo4j server | Managed by `Driver`; lives for the driver's lifetime |
| `Neo4jClient` / repository | Exposes data access APIs to the application layer | Managed and reused by Spring as beans |

`Driver` is not a single TCP socket. It is a high-level object managing configuration, authentication, and connections allocated from the pool. Likewise, a `Session` is not a dedicated, permanent network connection. A session is an execution context; whenever server communication is needed, the driver borrows an appropriate connection from the pool.

## 2. Driver: Create Once and Reuse

`org.neo4j.driver.Driver` is thread-safe and designed to be shared across multiple threads. Creating a driver carries overhead and owns a connection pool, so never create a new driver per request, per repository, or per service call.

In a Spring Boot application, the simplest approach is configuring connection properties so Spring Boot creates and manages the driver automatically:

```yaml
spring:
  neo4j:
    uri: ${NEO4J_URI:neo4j://localhost:7687}
    authentication:
      username: ${NEO4J_USERNAME:neo4j}
      password: ${NEO4J_PASSWORD}
    pool:
      max-connection-pool-size: 50
      connection-acquisition-timeout: 30s
      max-connection-lifetime: 1h
```

The application pulls the URI and credentials from environment variables or a secret management system. Never put real passwords into configuration files committed to source control. The default values in the example are strictly for development; deployed environments require dedicated configuration.

Common URIs include `neo4j://` for routed Bolt connections, `bolt://` for direct connections, and `neo4j+s://` or `bolt+s://` for TLS with trusted certificates. `+ssc` is an encrypted variant accepting self-signed certificates; use it only when permitted by infrastructure policy and when you understand how server identity is verified. Choose the URI based on your Neo4j cluster's actual topology and security setup.

Spring Boot auto-configuration provides the driver for SDN beans to use. Therefore, if you only need repositories, `Neo4jTemplate`, or `Neo4jClient`, there is typically no need to manually create a second driver.

### When Should You Declare a Driver Yourself?

Only create a `Driver` bean manually when you need specialized configuration not covered by existing auto-configuration, or when the application must manage multiple distinct Neo4j clusters. Manual configuration example:

```java
@Configuration
public class Neo4jDriverConfiguration {

    @Bean(destroyMethod = "close")
    Driver neo4jDriver(
            @Value("${app.neo4j.uri}") String uri,
            @Value("${app.neo4j.username}") String username,
            @Value("${app.neo4j.password}") String password) {

        Config driverConfig = Config.builder()
                .withMaxConnectionPoolSize(50)
                .withConnectionAcquisitionTimeout(30, TimeUnit.SECONDS)
                .withMaxConnectionLifetime(1, TimeUnit.HOURS)
                .build();

        return GraphDatabase.driver(
                uri,
                AuthTokens.basic(username, password),
                driverConfig);
    }
}
```

Imports are omitted in this example. `@Bean` registers a driver in the application context; `destroyMethod = "close"` instructs Spring to close the driver when the bean is destroyed, releasing the pool and network resources. When manually configuring a driver for SDN, ensure `Neo4jClient`, the template, and the transaction manager all use that same instance. Avoid accidentally letting auto-configuration and custom config create two unnecessary pools.

## 3. Session: Short-Lived Work Context

The Java Driver creates sessions from the driver. A session can specify the database, access mode, bookmarks, and execution options. Sessions are not thread-safe, so never share an active session across multiple requests or concurrent threads.

The standard pattern is opening a session for the scope of an operation, doing the work, and closing it with `try-with-resources`:

```java
try (Session session = driver.session(
        SessionConfig.forDatabase("neo4j"))) {

    List<String> titles = session.executeRead(tx ->
            tx.run(
                    "MATCH (m:Movie) RETURN m.title AS title ORDER BY title")
              .list(record -> record.get("title").asString()));

    titles.forEach(System.out::println);
}
```

`try-with-resources` guarantees `Session.close()` is called even if a query throws an exception. The database name in the example is `neo4j`; replace it with a database the application has permission to access. If using the default database, you can omit the database name setting depending on the environment.

Creating a session is much lighter than creating a driver, yet sessions must still be closed promptly. Do not store a session in a singleton service field, cache a session, or pass a session across request boundaries. If a background task needs multiple steps, define an appropriate transaction boundary and create a session scoped to that task; never turn a session into a long-lived shared resource.

### How Does a Session Differ from a Connection?

A single session can execute multiple sequential transactions. Along the way, the driver handles borrowing and returning connections from the pool. A connection pool serves many sessions over time, and a session should not be thought of as exclusively owning a fixed socket for its entire lifetime.

This distinction matters under concurrent load: increasing the number of sessions does not mean creating the same number of drivers or opening the same number of physical connections. The number of active connections is governed by concurrent operations and pool limits.

## 4. Transaction: Defining Business Boundaries

A transaction groups statements that must execute as an atomic unit. For example, creating a movie rating may require creating a `Rating` node, linking it to a `Viewer`, and linking it to a `Movie`. If any step fails, the application usually wants all changes rolled back.

When working through Spring Data Neo4j, place transaction boundaries at the service layer with `@Transactional`:

```java
@Service
public class RatingService {

    private final RatingRepository ratingRepository;

    public RatingService(RatingRepository ratingRepository) {
        this.ratingRepository = ratingRepository;
    }

    @Transactional
    public Rating createRating(Rating rating) {
        validate(rating);
        return ratingRepository.save(rating);
    }

    private void validate(Rating rating) {
        if (rating.getScore() == null
                || rating.getScore() < 1
                || rating.getScore() > 10) {
            throw new IllegalArgumentException("Score must be between 1 and 10");
        }
    }
}
```

This is a concise example; association mappings on `Rating` and validation of related nodes depend on the application's domain model. `@Transactional` directs SDN's transaction manager to coordinate transactions for repository operations. Repository calls join the active transaction when they share the same transaction configuration and driver infrastructure.

In a Spring Boot application with SDN, auto-configuration normally supplies the appropriate transaction manager once the driver is configured. With manual configuration, register `Neo4jTransactionManager` for imperative applications. Reactive applications use `ReactiveNeo4jTransactionManager` and Reactor's transaction context.

Key notes when using `@Transactional`:

- Place the annotation on a service method representing a complete business operation, rather than starting a separate transaction for each tiny statement.
- Under Spring's default proxy model, internal calls from one method to another on the same object bypass the proxy; do not rely on self-invocation to start a new transaction.
- Imperative transactions are typically bound to the current execution thread. When offloading work to an executor or `@Async`, design transaction handling for the new execution flow.
- Do not keep transactions open while waiting on user input, slow external service calls, or non-database work.
- With the reactive stack, keep processing non-blocking and use reactive transactions; do not call blocking APIs inside reactive flows.

### Manual Transactions with the Java Driver

When you need the Driver API directly, choose `executeRead` or `executeWrite`:

```java
try (Session session = driver.session()) {
    Integer created = session.executeWrite(tx -> {
        Result result = tx.run(
                "CREATE (m:Movie {id: $id, title: $title}) RETURN count(m) AS total",
                Values.parameters("id", "movie-42", "title", "Graph Stories"));
        return result.single().get("total").asInt();
    });
}
```

Transaction functions manage transaction lifecycles and can automatically retry on transient errors the driver deems recoverable. Because the callback may be retried, never place external side effects (outside Neo4j) inside the callback—such as sending emails—unless the action is idempotent or handled via an appropriate mechanism like an outbox. Callback return values should be derived from transaction data.

Do not open a manual transaction nested inside a method already annotated with `@Transactional` just to perform the same business operation. Pick one consistent transaction coordination mechanism per execution flow; if you must combine multiple APIs, verify whether they participate in the same transaction.

## 5. The Connection Pool and Key Limits

The Driver manages a connection pool to reuse network connections. When an operation needs to reach Neo4j, the driver borrows an available connection; once done, the connection returns to the pool for another operation. Pooling avoids the cost of repeatedly opening new connections and caps resource usage on both the application and the server.

Settings commonly requiring review:

| Setting | Meaning | How to Choose |
|---|---|---|
| `maxConnectionPoolSize` | Maximum connections in the pool per driver/server address | Base on concurrent load, Neo4j limits, and number of app instances |
| `connectionAcquisitionTimeout` | Maximum time to wait for a connection | Enough for reasonable peak load; timeouts surface pool saturation |
| `maxConnectionLifetime` | Maximum lifetime of a connection before replacement | Align with network, proxy, and database infrastructure policies |
| `maxConnectionIdleTime` | Maximum idle time before a connection is evicted | Useful when infrastructure drops idle connections |
| `connectionLivenessCheckTimeout` | Threshold to test an idle connection before reusing it | Balance validation cost against network stability |

Configuration property names may differ between the Java Driver API and Spring Boot properties. When using Spring Boot, set values under the `spring.neo4j.pool` namespace; when building a `Config` object directly, use the builder methods of your project's driver version.

Avoid setting an enormous pool size merely to silence timeouts. With multiple application instances, total connections can approach the instance count multiplied by each instance's pool limit. For example, 8 instances with a limit of 50 connections can demand up to around 400 connections against a single server address. Check against server limits, real load, and other applications sharing Neo4j.

### Recognizing Pool Saturation

Common symptoms include:

- Requests wait a long time before Cypher statements begin executing.
- Timeout errors when acquiring a connection from the pool.
- Concurrency rises without a corresponding increase in throughput.
- Many sessions or transactions stay open too long due to unclosed resources or slow queries.

When these symptoms appear, distinguish connection acquisition wait time from Cypher execution time. Verify that sessions are closed, transactions are not held open, queries are not returning excessive data, and connection counts match total load. Increasing pool size only helps if Neo4j and underlying infrastructure still have spare capacity.

## 6. Closing Resources at the Right Time

Resource closing rules depend on who owns the resource:

| Resource | Who Owns It? | When to Close? |
|---|---|---|
| `Driver` auto-configured by Spring Boot | Spring application context | When the application stops or context closes |
| `Driver` declared by the app via `@Bean` | Spring application context | Declare `destroyMethod = "close"` or equivalent bean destruction hook |
| `Session` created directly via `driver.session()` | The code block creating the session | Immediately after completion; prefer `try-with-resources` |
| Manual transaction | Session / transaction function | Commit or roll back within the operation scope |
| Repository, `Neo4jClient`, `Neo4jTemplate` created by Spring | Spring application context | Reused as beans; never close after individual calls |

Never call `driver.close()` after every request or inside a `finally` block of a service method. Doing so shuts down the shared pool and breaks other requests. Only the application-level owner of the driver is responsible for closing it—typically Spring on shutdown.

For manual sessions, if you cannot use `try-with-resources`, always call `close()` in a `finally` block. Ensure exception paths also close the session. Never close the driver while services or background workers might still use it.

When the application receives a shutdown signal, Spring closes the application context and invokes bean lifecycle callbacks. The driver is closed at this stage to release the connection pool and sockets. In-flight tasks need reasonable time to finish before context teardown; if the system runs background jobs, coordinate graceful shutdown of job executors with the datasource/driver lifecycle.

## 7. Database Selection, Authentication, and Connection Security

One driver can create sessions targeting specific databases. In multi-database environments, explicitly specify the database in session configuration or SDN configuration to avoid relying on the default database.

Sessions can also be configured with read or write access modes. Access mode is a routing hint to the driver in topologies supporting routing; it does not replace Neo4j account permissions or transaction semantics. Database users must still be granted appropriate privileges.

Connection security principles:

- Use application accounts with least-privilege permissions rather than administrative accounts for every service.
- Store passwords and tokens in a secret manager or protected environment variables.
- Use appropriate TLS URIs over untrusted networks; manage trust chains and certificates properly.
- Never log passwords, tokens, credentials, or sensitive data.
- Never disable certificate verification just to make a connection work in a deployed environment.
- Separate development, testing, and production connection details; never let local configuration accidentally point to a production database.

## 8. Connectivity Checks and Troubleshooting

Constructing a `Driver` object does not necessarily prove the Neo4j server is reachable. The Driver can initialize lazily and open network connections only when an operation requires the network. If you want to catch misconfiguration at startup, proactively call `verifyConnectivity()` in an appropriate health check or startup step:

```java
@Component
public class Neo4jConnectivityCheck implements ApplicationRunner {

    private final Driver driver;

    public Neo4jConnectivityCheck(Driver driver) {
        this.driver = driver;
    }

    @Override
    public void run(ApplicationArguments args) {
        driver.verifyConnectivity();
    }
}
```

This snippet illustrates an eager connectivity check; applications may instead rely on a health indicator rather than checking inside `ApplicationRunner`. Decide your policy when Neo4j is temporarily unavailable: fail startup or allow startup while reporting an unhealthy status. Avoid running connectivity checks excessively on every request.

Common errors and what to inspect:

| Symptom | Possible Cause | What to Check |
|---|---|---|
| Authentication failure | Incorrect username/password or locked account | Secrets, user, and database privileges |
| Service unavailable / connection refused | Neo4j stopped, wrong host/port, or blocked network | Server status, DNS, firewall, and URI |
| TLS handshake failure | Incompatible certificate or trust configuration | URI scheme, certificate chain, and trust settings |
| Connection acquisition timeout | Pool exhausted or operations holding connections too long | Transaction duration, slow queries, and pool sizing |
| Transaction timeout / transient failure | High load, write contention, or transient outage | Server logs, queries, retry policy, and idempotency |
| Resource leak warning | Session not closed or held too long | Locate session creation sites and ensure closing on all paths |

## 9. Lifecycle Design Mistakes to Avoid

| Anti-Pattern | Consequence | Better Approach |
|---|---|---|
| Creating a `Driver` on every request | Spawns multiple pools, wastes sockets and resources | Use one shared driver bean |
| Storing `Session` in a singleton service field | Session gets shared concurrently across threads | Open short-lived sessions per operation |
| Not closing manual sessions | Leaks resources and can starve the pool | Use `try-with-resources` |
| Closing the driver after every query | Breaks connections for other requests | Let Spring close the driver on shutdown |
| Opening overly broad transactions | Holds connections long, increases contention and latency | Scope transaction boundaries to business units |
| Calling external APIs inside a retryable transaction callback | Side effects may execute multiple times | Separate side effects or use idempotent/outbox designs |
| Increasing pool size without checking total instances | Can overload Neo4j | Calculate total connections and measure actual load |
| Mixing Spring transactions with manual Driver transactions | Unpredictable consistency and commit boundaries | Use one clear coordination mechanism per flow |

## 10. Operational Checklist

Before deploying, review the following questions:

1. Does the application have only one shared driver bean for the target Neo4j cluster?
2. Is the Driver managed by Spring with a clear shutdown lifecycle?
3. Is every directly created session guaranteed to close even when an exception occurs?
4. Are any sessions shared across threads or stored in singleton services?
5. Do transactions wrap atomic business units and finish quickly?
6. Is pool sizing aligned with instance count, concurrent load, and Neo4j limits?
7. Do URI, TLS, secrets, and database permissions match the target deployment environment?
8. Do health checks detect connectivity failures without creating excessive probe load?
9. Do logs and metrics provide enough signal to distinguish network errors, auth failures, pool timeouts, and slow queries?

## 11. Self-Check

1. Why should `Driver` be a shared bean while `Session` should be short-lived?
2. Is a `Session` a fixed TCP connection? Where does the connection pool fit in?
3. What can happen if a single session is shared between two concurrent requests?
4. Why is `try-with-resources` well suited when creating a session directly with the Java Driver?
5. When using a repository in a `@Transactional` service, which component coordinates the transaction?
6. Why should you never call `driver.close()` after each repository call?
7. Which parameters affect connection allocation capacity as load grows?
8. Why should `executeWrite` callbacks avoid external side effects that could repeat?

Once you master these lifecycles, you can configure Neo4j connectivity in Spring Boot, define proper transaction boundaries, manage manual sessions safely, and size connection pools based on the real workload of your Spring Data Neo4j application.
