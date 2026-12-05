# Health Indicators, Driver/Pool Metrics, and Slow Queries

## Lesson Objectives

A Spring Data Neo4j (SDN) application can start up successfully yet still experience connection failures later, exhaust its connection pool under load, or return slow responses due to certain Cypher queries. For stable operation, you must monitor connection health, query duration, connection acquisition capability, and Neo4j server load.

This lesson focuses on three observability layers:

- **Health indicator:** determines whether the application can connect to and execute a basic operation against Neo4j.
- **Driver and connection pool metrics:** monitors connection acquisition wait times, pool limits, application-side query observations, and server-side Bolt load.
- **Slow query diagnostics:** identifies slow queries, separates planning, execution, and lock-wait times, and inspects query plans.

The examples use Spring Boot Actuator, Micrometer, the Neo4j Java Driver, and the Neo4j Operations Manual. Some properties and instrumentation details change between Spring Boot 3.x, 4.x, and major versions of the Neo4j Java Driver; verify against your project's actual versions before applying them.

## 1. Three Observability Layers and Questions to Answer

No single metric fully describes data-layer health. Divide signals by where they originate:

| Layer | Signal | Question to Answer |
|---|---|---|
| Spring Boot Application | Health, HTTP latency, repository invocations | Can the application serve requests and reach Neo4j? |
| Neo4j Java Driver | Query observations, acquisition timeouts, pool configuration | Is the application waiting for connections or executing long-running queries? |
| Neo4j Server | Bolt connections, transactions, page cache, query log | Is the server overloaded, waiting on locks, or running resource-heavy queries? |

A slow request can have many causes:

- The application is waiting to acquire a connection from the pool.
- The network between the application and Neo4j has high latency or packet errors.
- Cypher spends excessive time planning or executing.
- The query is waiting for locks held by another transaction.
- The server lacks CPU, heap, page cache, or I/O capacity.
- SDN must hydrate a large graph or map many objects after the server returns results.
- A service keeps a transaction open while performing non-database work.

Therefore, during investigations, correlate timings across HTTP, repository/driver, and query log layers. Never conclude the server is slow solely from endpoint response times.

## 2. Neo4j Health Indicator in Spring Boot

Spring Boot Actuator exposes health endpoints for health monitors, load balancers, or deployment platforms to check application status.

When the Actuator dependency and Neo4j auto-configuration are active, Spring Boot automatically registers a Neo4j health contributor. `Neo4jHealthIndicator` verifies Neo4j status by executing a Cypher statement and retrieving server/database information. The application does not need to write a complex custom query just to check whether connectivity works.

Commonly used endpoints:

| Endpoint | Purpose |
|---|---|
| `GET /actuator/health` | Overall status and individual health components |
| `GET /actuator/health/neo4j` | Status specific to the Neo4j contributor |
| `GET /actuator/health/readiness` | Checks whether the application is ready to receive traffic |
| `GET /actuator/health/liveness` | Checks whether the application process is still alive |

For reactive applications, Spring Boot provides a corresponding reactive health indicator. Check whether your stack is imperative or reactive to know which contributor is auto-configured.

### Distinguishing Liveness and Readiness

These two probes have different operational meanings:

- **Liveness** answers whether the process is still running. External dependencies like Neo4j should not be included in liveness. If Neo4j briefly loses connectivity, Kubernetes could repeatedly restart every application instance, creating extra load and prolonging the outage.
- **Readiness** answers whether an instance is eligible to receive requests. If most of the application's requests strictly require Neo4j access, you can include the `neo4j` contributor in the readiness group.

Example configuration:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,metrics,prometheus
  endpoint:
    health:
      probes:
        enabled: true
      show-details: when-authorized
      roles: OPS
      group:
        readiness:
          include: readinessState,neo4j
```

This configuration enables health probes, adds Neo4j to the readiness group, and exposes health details only to authorized roles. If the application can still serve some requests when Neo4j is temporarily unavailable, design readiness around real business capabilities rather than removing the entire instance from traffic.

Do not expose health, metrics, and administrative endpoints to the public network. Restrict access using Spring Security, network policies, or a dedicated management port. Health details may contain database names, server metadata, and connection error causes.

### Manual Health Check

After starting the application, run:

```bash
curl -i http://localhost:8080/actuator/health
curl -i http://localhost:8080/actuator/health/neo4j
curl -i http://localhost:8080/actuator/health/readiness
```

Responses typically include statuses such as `UP`, `DOWN`, `OUT_OF_SERVICE`, or `UNKNOWN`, depending on the health contributor and aggregated state. If the Neo4j contributor reports `DOWN`, inspect the root exception in application logs and verify the URI, authentication, database access privileges, TLS, and network reachability.

The health indicator confirms that a lightweight operation succeeded at check time. It does not prove every repository query is valid, measure business query latency, or guarantee the pool has sufficient capacity under higher load.

## 3. Avoiding Load Caused by Health Checks

Health endpoints can be polled repeatedly by orchestrators, load balancers, and monitoring systems. If each check runs multiple queries or hydrates a large graph, the health checks themselves generate load.

Follow these principles:

1. Use only lightweight, stable operations in health indicators.
2. Never query all nodes or relationships just to verify connectivity.
3. Set probe timeouts aligned with expected response times.
4. Avoid overly aggressive probe frequencies.
5. Do not put deep checks such as migrations, index scans, or business validations into readiness.
6. If the application uses multiple databases, identify which database is a mandatory request dependency before grouping health contributors.

You can call `Driver.verifyConnectivity()` at application startup to catch misconfigured connections early. However, that is a startup-time check; it does not replace health checks throughout the application lifecycle.

## 4. Enabling Actuator Metrics and Micrometer

Spring Boot Actuator uses Micrometer as its metrics facade. With an appropriate registry, metrics can be exported to Prometheus, OTLP, Datadog, New Relic, or other observability systems.

Common Gradle dependencies:

```groovy
dependencies {
    implementation "org.springframework.boot:spring-boot-starter-actuator"
    runtimeOnly "io.micrometer:micrometer-registry-prometheus"
}
```

Spring Boot manages Micrometer versions through dependency management. Do not pin a separate version manually when the project already uses the Spring Boot BOM.

Example enabling the endpoints:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,metrics,prometheus
  endpoint:
    metrics:
      access: read-only
    prometheus:
      access: read-only
```

Endpoints:

- `/actuator/metrics` to list available meter names.
- `/actuator/metrics/{name}` to inspect a specific meter.
- `/actuator/prometheus` to scrape metrics in Prometheus format.

Names shown on the `/actuator/metrics` endpoint are Micrometer meter names, which may differ from normalized names exported to a backend. For instance, Prometheus converts dots into underscores.

Do not assume every meter exists out of the box. The actual list depends on dependencies, Spring Boot version, Driver version, registry, and auto-configuration conditions.

## 5. Tracking Repository and Driver Observations

Spring Boot can automatically instrument Spring Data repository calls. The default metric typically uses the name:

```text
spring.data.repository.invocations
```

This metric shows repository call frequency and duration. It helps detect repository methods called too often or experiencing rising latency. However, repository metrics do not provide full details on the connection pool or Neo4j query plans.

For the Neo4j Java Driver, Spring Boot 4.x provides auto-configuration that registers `MicrometerObservationProvider` for the auto-configured Driver when both `ObservationRegistry` and the `MicrometerObservationProvider` class are on the classpath. The Driver 6.x Micrometer Observation module can be added via:

```groovy
runtimeOnly "org.neo4j.driver:neo4j-java-driver-observation-micrometer"
```

Select the same release line as the Neo4j Java Driver. If your project's dependency management does not yet manage this module, use the Neo4j Java Driver BOM matching your Driver version. The provider allows the Driver to emit observations so Micrometer exports metrics and traces when an appropriate registry/handler is present. Spring Boot auto-configuration is conditional on `ObservationRegistry` and `MicrometerObservationProvider`, so if either is missing, Driver observations will not be enabled via this path. The Driver 6.x observability API is currently marked Preview, so re-verify when upgrading major/minor versions.

If the application constructs its own `Driver` bean, verify that Driver's observability configuration. Auto-configuration for the Spring Boot-managed Driver does not mean manually instantiated Drivers are automatically instrumented. Spring Boot provides the `ConfigBuilderCustomizer` extension point to customize Driver configuration.

### Distinguishing Observations from Pool Gauges

A query observation measures the execution and timing of Driver operations. A pool gauge represents the instantaneous state of the connection pool, such as active or idle connections. These two signal types answer different questions.

Do not assume that merely adding Actuator exposes all pool metrics. Open `/actuator/metrics` and confirm the actual meters exposed by your Driver version.

An important difference across Spring Boot versions:

| Version | Observability Configuration / Path |
|---|---|
| Spring Boot 3.5.x | Has property `spring.neo4j.pool.metrics-enabled`, defaulting to `false`, in application properties |
| Spring Boot 4.2.x | Current documentation no longer lists that property; Neo4j auto-configuration uses `MicrometerObservationProvider` for the auto-configured Driver |

Do not copy `spring.neo4j.pool.metrics-enabled` from a Boot 3.5 configuration into Boot 4.2 and assume pool metrics are enabled. Confirm your Boot and Neo4j Java Driver versions before configuring.

Example enabling pool metrics in Spring Boot 3.5.x configuration:

```yaml
spring:
  neo4j:
    pool:
      metrics-enabled: true
```

With Neo4j Java Driver 6.x, the two observability modules serve distinct roles: `neo4j-java-driver-observation-metrics` contains the Driver's earlier experimental metrics set; `neo4j-java-driver-observation-micrometer` integrates with Micrometer Observation. These are separate modules, and Driver 6.x observability features are in Preview state. Do not assume the Micrometer provider automatically exports every pool gauge; verify actual meters and documentation for the release in use.

If you want to evaluate the native Driver 6.x metrics set, `neo4j-java-driver-observation-metrics` is a separate option. That module is also part of Preview observability; evaluate its meters and stability on your exact release before using it in production.

### Inspecting Repository Metrics

Example querying the meter:

```bash
curl "http://localhost:8080/actuator/metrics/spring.data.repository.invocations"
```

You can filter by tags if the meter publishes them:

```bash
curl "http://localhost:8080/actuator/metrics/spring.data.repository.invocations?tag=repository:CustomerRepository"
```

The `repository` tag defaults to the simple class name; other tags include `method`, `state`, and `exception`. You can annotate a repository interface or method with `@Timed` if you only want to time selected calls, or disable auto-timing via `management.metrics.data.repository.autotime.enabled`. Read `availableTags` in the response before building dashboards around tags.

Never attach emails, customer IDs, query parameters, or full Cypher strings as metric tags. High-cardinality values explode metric cardinality, storage costs, and can leak sensitive data. Use traces or controlled logs for per-request details.

## 6. Neo4j Java Driver Connection Pool

The Neo4j Java Driver manages connection pools and is designed to be shared application-wide. `Driver` is thread-safe; `Session` and `Transaction` have shorter lifecycles and must not be shared across threads.

A single `Driver` maintains a pool per remote Neo4j server. With a routing driver in a cluster, pools may exist for multiple servers the Driver communicates with. Therefore, the pool limit is not necessarily the total number of connections across the entire cluster.

Key pool properties in Spring Boot:

| Property | Meaning |
|---|---|
| `spring.neo4j.pool.max-connection-pool-size` | Maximum number of connections in the pool for a single server the Driver connects to; the Driver maintains a separate pool per remote server |
| `spring.neo4j.pool.connection-acquisition-timeout` | Maximum time the Driver waits to acquire a connection from the pool or create a new one |
| `spring.neo4j.pool.max-connection-lifetime` | Maximum age of a connection before the Driver discards it |
| `spring.neo4j.pool.idle-time-before-connection-test` | Idle duration before a connection undergoes a liveness check upon reuse |
| `spring.neo4j.pool.log-leaked-sessions` | Enables logging to detect sessions held too long or left unclosed |
| `spring.neo4j.connection-timeout` | Timeout for borrowing a connection from the pool per Spring Boot's description |

Illustrative example:

```yaml
spring:
  neo4j:
    pool:
      max-connection-pool-size: 80
      connection-acquisition-timeout: 3s
      max-connection-lifetime: 1h
      log-leaked-sessions: true
```

Values like `80` and `3s` are illustrative examples, not universal optimal defaults. Choose values based on application concurrency, connection hold times, number of application instances, and Neo4j server resource limits.

### Calculating Total Connections When Scaling the Application

Suppose each application instance runs one Driver with a max pool of 80 connections to the same Neo4j server. Running 6 instances means the maximum connections created by these pools is approximately:

\[
6 \times 80 = 480
\]

This excludes connections from other applications, admin tools, monitoring, or other pools. With a routing driver, each server can have its own pool; calculate based on topology and the number of servers the Driver actually connects to.

Do not increase pool size simply because requests look slow. A larger pool can push more concurrent queries onto Neo4j, increasing contention, CPU usage, and lock wait time. Before changing pool size, inspect connection acquisition, query execution time, and server Bolt load.

### Recognizing Signs of Pool Saturation

Common indicators:

- Slow requests increase as concurrency rises.
- The Driver throws connection acquisition timeout errors.
- The pool frequently hits its configured ceiling.
- Server query latency has not increased proportionally to application latency.
- Sessions or transactions are held longer than expected.
- Many connections are occupied by queries returning large payloads or streams not yet consumed/closed.

Check whether services open sessions directly and forget to close them. When using the Neo4j Java Driver directly, use `try-with-resources` or close sessions/transactions properly according to their lifecycle. With SDN repositories/templates, avoid keeping transactions open while making HTTP calls, awaiting user input, or performing non-graph work.

## 7. Distinguishing Client Pool Metrics from Server Bolt Metrics

Pool metrics live on the client side, whereas Bolt metrics live on the Neo4j server side. The server cannot tell how many idle connections remain in a specific application's pool when multiple clients connect to the same DBMS.

Neo4j Enterprise exposes Bolt metrics such as:

| Metric | Meaning |
|---|---|
| `neo4j.dbms.bolt.connections_opened` | Total Bolt connections opened since server startup |
| `neo4j.dbms.bolt.connections_closed` | Total Bolt connections closed |
| `neo4j.dbms.bolt.connections_running` | Number of connections currently executing Cypher or streaming results |
| `neo4j.dbms.bolt.connections_idle` | Number of idle Bolt connections |

Full metric names may carry a different prefix if the server configures `server.metrics.prefix`. These metrics reflect DBMS-wide numbers, not the private pool of a single Spring Boot instance.

When `connections_running` approaches the configured Bolt worker thread limit, the server may be overloaded. Correlate with CPU, transactions, query latency, and connected client count to pinpoint the cause.

### Enabling and Exporting Server Metrics

Built-in Neo4j metrics are controlled via server configuration, for example:

```properties
server.metrics.enabled=true
```

The Neo4j Operations Manual notes that these built-in metrics are an Enterprise Edition feature. Export options include Neo4j Ops Manager, JMX, CSV, or compatible monitoring tools. Consult the metric catalog and export settings for your exact server version.

Metric groups to monitor:

- Running/idle Bolt connections.
- Transactions started/committed/rolled back.
- Query execution latency.
- Page cache hit ratio and usage ratio.
- Heap, garbage collection, CPU, and disk.
- Cluster health and replication status if running a cluster.

Do not compare cumulative counters directly between two timestamps without calculating a rate or delta over the time interval. For gauges, read instantaneous sampled values; for histograms, inspect distributions and percentiles rather than averages alone.

## 8. Configuring Slow Query Logging in Neo4j

When hunting down slow queries, the server-side query log is a primary observability source. For Neo4j 5.x and later, current settings use the `db.logs.query.*` prefix. Neo4j 4.x may use the older `dbms.logs.query.*` names; check the documentation for your exact server version.

The query log supports multiple levels. Current Neo4j documentation notes `VERBOSE` as the default, meaning queries are logged at both start and completion. Configure it explicitly when you only want to record slow queries:

- `OFF`: disables query logging.
- `INFO`: logs a query after execution if duration exceeds `db.logs.query.threshold`.
- `VERBOSE`: logs both start and completion of every query.

Query logging is an Enterprise Edition feature. For environments focused on finding slow queries, `INFO` combined with a threshold is typically much more suitable than logging every query at `VERBOSE`.

Example configuration:

```properties
db.logs.query.enabled=INFO
db.logs.query.threshold=250ms
db.logs.query.parameter_logging_enabled=false
db.logs.query.obfuscate_literals=true
```

Here, only queries taking longer than 250 ms are written to the query log. The `250ms` value is an illustrative threshold; set it according to your system's SLO and actual latency distribution.

If the threshold is `0s`, every query exceeds the threshold, which can produce massive log files. Do not use a `0` threshold in production if your goal is simply capturing slow queries.

### Protecting Sensitive Data in the Query Log

According to current Neo4j documentation:

- `db.logs.query.parameter_logging_enabled` defaults to `true`.
- `db.logs.query.obfuscate_literals` can mask literals in the query text.
- Obfuscating literals does not mask parameter values.
- `db.logs.query.plan_description_enabled` can log query plans, at extra processing cost.

Therefore, if parameters contain emails, tokens, customer names, or sensitive business data, consider disabling parameter logging:

```properties
db.logs.query.parameter_logging_enabled=false
db.logs.query.obfuscate_literals=true
```

Keep query log read access restricted to authorized operations personnel. Logs can contain statements, database names, usernames, timings, and connection details. Also verify obfuscation settings against your actual server version.

Some newer versions additionally support `db.logs.query.obfuscate_errors` to mask sensitive information in errors written to the query log. Use it only when supported by your deployed Neo4j version.

## 9. Reading the Query Log to Find Slowness Causes

A query log entry contains much more than total execution time. The table below lists field names in the JSON query log; in plain-text layout, the same information appears as structured parts of the log message.

| Field | Diagnostic Meaning |
|---|---|
| `elapsedTimeMs` | Total query duration |
| `planning` | Query planning time |
| `cpu` | CPU time spent executing the query |
| `waiting` | Time waiting for locks or other queries |
| `allocatedBytes` | Memory allocated during execution |
| `pageHits` | Number of page cache hits |
| `pageFaults` | Number of pages that had to be read from storage |
| `database` | Database executing the query |
| `executingUser` | Executing user |
| `query` | Cypher query text |
| `queryParameters` | Parameters if parameter logging is enabled |

Common diagnostic patterns:

- **High planning time:** the query plan is expensive to plan; examine query shape, label/type counts, statistics, and query cache.
- **High CPU:** the query is processing large amounts of data or performing heavy computation.
- **High waiting time:** the query is blocked waiting for locks or resources held by other transactions.
- **High page faults:** data must be read from disk/storage instead of hitting the page cache.
- **High allocated bytes:** the query builds large intermediate state or large result sets.
- **High elapsed time yet low CPU:** likely waiting, I/O, or contention; check the remaining fields.

Never draw conclusions from a single log line. Gather multiple executions of the same query shape, inspect percentiles, and correlate with server load over the same timeframe.

## 10. Monitoring Long-Running Open Transactions

A query can finish quickly while the enclosing transaction stays open for a long time. For example, a service reads from Neo4j, then calls a payment API or waits on another task before committing. Connections and locks can remain held unnecessarily.

Neo4j Enterprise supports transaction logging in the query log:

```properties
db.logs.query.transaction.enabled=INFO
db.logs.query.transaction.threshold=2s
```

This configuration records transactions open longer than 2 seconds once the transaction completes. The 2-second threshold is an example; choose one fitting your workload characteristics.

When the query log shows short individual queries inside long transactions, check:

- Does the service wrap external HTTP calls or file processing inside `@Transactional`?
- Is it reading the entire result before processing?
- Is it processing records one by one inside an oversized transaction?
- Is there lock contention from concurrent transactions?
- Is a session or cursor held open longer than necessary?

Keep transaction boundaries tight around the graph operations that must commit together. Avoid holding transactions while waiting on external resources.

## 11. Using `EXPLAIN` and `PROFILE` to Analyze Queries

Once you locate a slow query, inspect its execution plan rather than guessing in Java code.

- `EXPLAIN` plans the execution without running the query.
- `PROFILE` executes the query and collects runtime statistics such as rows and database hits.

Example:

```cypher
EXPLAIN
MATCH (c:Customer {email: $email})
RETURN c;
```

After verifying the query and choosing a safe environment, you can run:

```cypher
PROFILE
MATCH (c:Customer {email: $email})
RETURN c;
```

`PROFILE` actually executes the statement. For write queries such as `CREATE`, `MERGE`, `SET`, or `DELETE`, running it can modify data. Run it against test/staging data or inside a rolled-back transaction under a controlled testing workflow.

When reading a plan, inspect:

- Are node/relationship scans reading excessive unnecessary data?
- Is an index seek used when filter predicates allow it?
- Does the intermediate row count explode at a specific operator?
- Is the query expanding across relationships with high cardinality?
- Are sorts, aggregations, or `collect` running over overly large data sets?
- Are database hits disproportionately high compared to returned records?

Not every scan is a bug. A query returning most of the graph may legitimately scan. Evaluate plans against query intent, data volume, and SLOs.

## 12. Correlating Application and Server Latency

A useful way to narrow down bottlenecks is comparing three timestamps/durations:

1. HTTP request duration.
2. Repository/Driver observation duration.
3. Query execution time in the Neo4j query log.

Example:

| HTTP | Repository/Driver | Query Log | Direction to Investigate |
|---:|---:|---:|---|
| High | High | High | Query plan, server load, locks, page cache |
| High | High | Low | Pool acquisition, network, result fetching, or mapping |
| High | Low | Low | Service logic, downstream HTTP, serialization |
| Low | High | High | Request may not reflect slow async/background query or timeout/retry |
| Sudden spike | Acquisition timeout | No matching query | Pool exhausted or server unable to accept connections |

This serves as an initial triage guide. One request can execute multiple queries, retries, or parallel queries, so use trace IDs, timestamps, and query metadata to correlate signals accurately.

If server query time is low while the repository method remains slow, check:

- Connection acquisition and network latency.
- Whether results return too many records or excessive graph depth.
- Whether SDN is hydrating large numbers of entities and relationships.
- Whether expensive converters or callbacks are running.
- Whether the service calls repositories repeatedly inside a loop.

If server query time is high, focus on query plans, indexes, locks, and server resources.

## 13. Attaching Metadata to Identify Business Queries

When a service runs many distinct queries, you need to know which query belongs to which business flow. You can attach metadata/annotations to transactions if your Neo4j version and Driver API support it, then use that metadata in the query log.

Example using transaction metadata via the corresponding Driver API:

```java
import java.util.Map;

import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.TransactionConfig;

try (var session = driver.session(
        SessionConfig.builder()
                .withDatabase("neo4j")
                .build())) {

    session.executeRead(
            tx -> tx.run(
                    "MATCH (c:Customer {customerId: $id}) RETURN c",
                    Map.of("id", customerId)
            ).list(),
            TransactionConfig.builder()
                    .withMetadata(Map.of(
                            "operation", "customer-profile-read",
                            "component", "customer-service"
                    ))
                    .build()
    );
}
```

API overloads and how `TransactionConfig` is passed may differ across Driver major versions. The snippet above illustrates the transaction metadata concept; verify the exact method signatures of your Driver version before placing it into production code.

Metadata should consist of bounded business labels, such as `operation=customer-profile-read`. Never put access tokens, emails, customer IDs, or sensitive data into metadata. The goal is filtering logs by use case, not creating another store of personal data.

## 14. Common Mistakes When Monitoring Driver and Pool

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `/actuator/health/neo4j` does not exist | Missing Actuator or health auto-configuration not active | Check dependencies and auto-config conditions |
| Health is `DOWN` right after startup | Wrong URI, credentials, TLS, database permissions, or network | Check root exception and `verifyConnectivity()` |
| Health is `UP` yet endpoints are slow | Health check only runs a tiny operation | Monitor repository, Driver, and query logs |
| No Neo4j meters in `/actuator/metrics` | Driver not instrumented or registry missing | Check Driver auto-config, Observation, and registry |
| `spring.neo4j.pool.metrics-enabled` has no effect | Property belongs to Boot 3.5, removed in Boot 4.2 | Use the observability path for your exact version |
| Connection acquisition timeout | Pool exhausted, queries holding connections too long, or server unresponsive | Check pool, session lifecycle, query latency, and Bolt |
| Increasing pool size worsens latency | Server pushed into excessive concurrency | Reduce contention, optimize queries, and assess capacity |
| High server Bolt connections | Many clients or oversized pools connected | Sum across app replicas and per-server pool sizes |
| Query log contains sensitive data | Parameter/literal logging not restricted | Disable parameter logging, obfuscate literals, restrict log read access |
| Query log grows too large | `VERBOSE` mode or threshold set too low | Switch to `INFO` and set an appropriate threshold |
| Slow query with low CPU | Likely waiting on locks or I/O | Inspect `waiting`, `pageFaults`, and transaction logs |
| Fast queries inside long transactions | Service keeps transactions open during unrelated work | Tighten transaction boundaries |
| `PROFILE` modified data | `PROFILE` executed a write statement | Profile only on test data or inside a safe rollback workflow |

## 15. Slow Query Incident Troubleshooting Workflow

When alerted on rising latency, proceed in order:

1. Identify start time, blast radius, and affected endpoints.
2. Check application and Neo4j health.
3. Compare HTTP latency against repository/Driver observations.
4. Check connection acquisition timeouts and pool configuration.
5. Locate matching query log entries by timestamp, database, user, and query shape.
6. Read `elapsed`, `planning`, `cpu`, `waiting`, `allocatedBytes`, `pageHits`, and `pageFaults`.
7. Use `EXPLAIN` to inspect the plan; use `PROFILE` in a controlled environment if runtime statistics are needed.
8. Inspect indexes, cardinality, relationship expansions, and returned record counts.
9. Check for long-running open transactions and lock contention.
10. Change one factor at a time, then re-measure latency and server load.
11. Document query shape, test data, plan, and before/after measurements.

Do not start by blindly increasing pool size or adding indexes in bulk. An evidence-free change can increase load or slow down write paths without fixing the root cause.

## 16. Designing Dashboards and Alerts

An operational dashboard should organize separate panels for the application and the database.

| Group | Suggested Metrics | Alert When |
|---|---|---|
| Health | Neo4j health, readiness | Contributor stays `DOWN` |
| Request | HTTP p95/p99, error rate | Latency or error rate breaches SLO |
| Repository | Invocation count, duration, errors | A repository exhibits abnormal latency spikes |
| Driver | Query observations, acquisition timeouts | Acquisition timeouts appear or trend upward |
| Pool | Pool gauges actually exposed by Driver/version | Pool repeatedly hits its limit |
| Bolt | Running/idle connections | Running approaches server worker limit |
| Database | Transactions, query latency | Throughput drops or latency rises |
| Storage/memory | Page cache, heap, GC, disk | Page cache hit ratio drops; heap/GC anomalies |
| Slow queries | Query log grouped by query shape | Queries breach threshold or recur continuously |

For counters, plot rates or deltas over time. For timers, track p95/p99 and histograms when supported by the backend. For gauges, track trends and duration spent in abnormal states.

Alerts need sustained evaluation windows to avoid false positives from brief spikes. Also bound metric cardinality: never create separate metrics or tags per raw query text, parameter, email, or ID.

## 17. Protecting Observability Endpoints and Telemetry Data

Actuator, metrics, and query logs can all expose operational details. Apply these safeguards:

- Expose only required endpoints.
- Restrict access to `/actuator/metrics` and `/actuator/prometheus` to administrative networks.
- Show health details only to authorized roles.
- Do not log sensitive parameters unless explicitly approved for an investigation.
- Apply obfuscation and retention policies to query logs.
- Never put tokens, credentials, or identifying data into metric tags.
- Enforce role-based read access on logs and dashboards.
- Do not ship raw query logs to external systems without auditing what data they contain.

Health endpoints used for probes may need reachability from orchestrators; that does not mean detailed health diagnostics should be public.

## 18. Self-Check

1. What does `Neo4jHealthIndicator` verify?
2. Why does a health status of `UP` not prove every repository query is fast?
3. What is the difference between liveness and readiness?
4. Why should Neo4j not be included in the liveness probe?
5. What roles do Spring Boot Actuator and Micrometer play in metrics?
6. What kind of information does `spring.data.repository.invocations` provide?
7. How do Driver observations differ from connection pool gauges?
8. How do Spring Boot 3.5 and 4.2 differ in pool metrics configuration?
9. Why should a single `Driver` be shared across the entire application?
10. What does `connection-acquisition-timeout` mean?
11. Why does increasing `max-connection-pool-size` not always improve latency?
12. How do server-side Bolt metrics differ from client-side pool metrics?
13. How do Neo4j query log levels `INFO` and `VERBOSE` differ?
14. Why should parameter logging be disabled when parameters contain sensitive data?
15. What do the `planning`, `cpu`, `waiting`, and `pageFaults` fields help diagnose?
16. Why can a transaction stay open long even when individual queries are fast?
17. What is the difference between `EXPLAIN` and `PROFILE`?
18. Why should query text or customer IDs never be placed in metric tags?

Enable Actuator on an SDN application, inspect the Neo4j health contributor, and add Neo4j to the readiness group. Record the actual meter names in `/actuator/metrics`. Next, inspect pool configuration and simulate concurrent requests to observe acquisition timeouts. In a Neo4j Enterprise test environment, enable query logging at `INFO` with an appropriate threshold and disable parameter logging. Create a controlled slow query, read the query log, run `EXPLAIN`/`PROFILE` in the test environment, optimize the query, and compare before/after latency.

## References

- [Spring Boot — Actuator Health](https://docs.spring.io/spring-boot/reference/actuator/health.html)
- [Spring Boot — Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/)
- [Spring Boot 3.5 — Common Application Properties](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/)
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html)
- [Spring Boot API — Neo4jHealthIndicator](https://docs.spring.io/spring-boot/api/java/org/springframework/boot/neo4j/health/Neo4jHealthIndicator.html)
- [Spring Boot API — Neo4jObservationAutoConfiguration](https://docs.spring.io/spring-boot/api/java/org/springframework/boot/neo4j/autoconfigure/observation/Neo4jObservationAutoConfiguration.html)
- [Neo4j Java Driver — Driver API](https://neo4j.com/docs/api/java-driver/current/org.neo4j.driver/org/neo4j/driver/Driver.html)
- [Neo4j Java Driver — Config API](https://neo4j.com/docs/api/java-driver/current/org.neo4j.driver/org/neo4j/driver/Config.html)
- [Neo4j Java Driver — ConfigBuilder API](https://neo4j.com/docs/api/java-driver/current/org.neo4j.driver/org/neo4j/driver/Config.ConfigBuilder.html)
- [Neo4j Java Driver — Session API](https://neo4j.com/docs/api/java-driver/current/org.neo4j.driver/org/neo4j/driver/Session.html)
- [Neo4j Java Driver — ObservationProvider API](https://neo4j.com/docs/api/java-driver/current/org.neo4j.driver/org/neo4j/driver/observation/ObservationProvider.html)
- [Neo4j Java Driver — Micrometer Observation module](https://central.sonatype.com/artifact/org.neo4j.driver/neo4j-java-driver-observation-micrometer)
- [Neo4j Java Driver — Metrics observation module](https://central.sonatype.com/artifact/org.neo4j.driver/neo4j-java-driver-observation-metrics)
- [Neo4j Java Driver — Official repository and observability release notes](https://github.com/neo4j/neo4j-java-driver)
- [Neo4j Operations Manual — Logging](https://neo4j.com/docs/operations-manual/current/monitoring/logging/)
- [Neo4j Operations Manual — Metrics Reference](https://neo4j.com/docs/operations-manual/current/monitoring/metrics/reference/)
- [Neo4j Operations Manual — Essential Metrics](https://neo4j.com/docs/operations-manual/current/monitoring/metrics/essential/)
