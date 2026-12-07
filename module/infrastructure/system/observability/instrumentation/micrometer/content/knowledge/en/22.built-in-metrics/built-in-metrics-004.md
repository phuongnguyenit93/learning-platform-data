# Monitoring Database Connection Pools and Limits of Exposed Data

A connection pool pre-allocates a group of database connections so the application can borrow and return connections without establishing a physical connection for every operation. Pools reduce connection setup overhead and cap concurrent connections to the database. However, a pool can also become a bottleneck: all connections are in use, no idle connections remain, and multiple threads end up waiting.

Micrometer can expose built-in measurements from connection pools through binders or framework integration. Figures such as active connections, idle connections, pending threads, acquisition time, and timeouts help assess pool health. They do not describe overall database activity and do not directly identify which SQL query is slow.

## 1. How Does a Connection Pool Work?

When the application needs database access, it requests a connection from the `DataSource`. If the pool has an idle connection, it hands that connection to the caller. When the caller closes the `Connection`, the pool typically returns it to the pool rather than closing the physical socket immediately.

A typical pool manages:

- **Active connections:** connections currently leased to the application and not yet returned.
- **Idle connections:** connections sitting in the pool ready to be leased to callers.
- **Pending threads:** threads waiting for a connection because none are idle.
- **Minimum size:** minimum number of connections the pool tries to maintain.
- **Maximum size:** upper limit on the number of connections the pool is allowed to create.

Borrow and return flow:

~~~mermaid
flowchart TD
    A[Application requests Connection] --> B{Pool has idle connection?}
    B -->|Yes| C[Lease connection to caller]
    B -->|No| D{Room to create connection?}
    D -->|Yes| E[Create new connection]
    D -->|No| F[Caller waits within timeout]
    E --> C
    F -->|Connection returned| C
    F -->|Timeout expired| G[Throw connection acquisition error]
    C --> H[Application uses Connection]
    H --> I[Close logical Connection]
    I --> J[Return Connection to pool]
    J --> B
~~~

The connection pool manages connection allocation and reuse. The database still executes queries, transactions, locks, and I/O; pool metrics reflect only one slice of application-side observability.

## 2. Common Connection Pool Metrics

With HikariCP, Micrometer can expose the following common measurements. Exact meter names and backend normalization can vary by Micrometer, Spring Boot, and registry version:

| HikariCP Metric | Meaning | Data Type |
| --- | --- | --- |
| `hikaricp.connections` | Total connections currently managed by the pool. | Gauge |
| `hikaricp.connections.active` | Connections currently leased to the application. | Gauge |
| `hikaricp.connections.idle` | Connections currently idle in the pool. | Gauge |
| `hikaricp.connections.pending` | Threads currently waiting for a connection. | Gauge |
| `hikaricp.connections.max` | Configured maximum connection limit. | Gauge |
| `hikaricp.connections.min` | Configured minimum connection target. | Gauge |
| `hikaricp.connections.acquire` | Time spent waiting to acquire a connection. | Timer |
| `hikaricp.connections.usage` | Time a connection is held after being leased to a caller. | Timer |
| `hikaricp.connections.creation` | Time required to create a physical connection. | Timer |
| `hikaricp.connections.timeout` | Number of connection requests that timed out. | Counter |

Some integrations publish only generic `DataSource` metrics such as active, idle, max, and min. Metrics for pending, acquire, usage, creation, or timeout may depend on pool-specific binders. Do not assume every `DataSource` exposes every field.

### Generic vs. pool-specific metrics

Spring Boot Actuator can automatically collect metadata from supported `DataSource` implementations and publish generic metrics, typically named `jdbc.connections.*`. HikariCP can also provide pool-specific metrics, typically prefixed with `hikaricp.*`.

Generic metrics are useful when an application uses multiple pool implementations and wants to compare them under one model. Pool-specific metrics are useful when you need additional insights exposed by a specific pool's API, such as pending thread counts or acquire latency.

When using Spring Boot auto-configuration, verify which metrics are already registered before configuring `MetricsTrackerFactory` manually. Spring Boot may auto-publish both generic `DataSource` metrics and HikariCP metrics; registering another tracker manually on the same pool can produce duplicate meters or configuration conflicts.

## 3. Integrating HikariCP Metrics with Micrometer

In a Java application configuring HikariCP manually, you can attach HikariCP's `MetricsTrackerFactory` to `MeterRegistry`:

~~~java
import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;
import com.zaxxer.hikari.metrics.micrometer.MicrometerMetricsTrackerFactory;
import io.micrometer.core.instrument.MeterRegistry;

public final class DatabasePoolFactory {

    public HikariDataSource create(MeterRegistry registry) {
        HikariConfig config = new HikariConfig();
        config.setJdbcUrl("jdbc:postgresql://localhost:5432/orders");
        config.setUsername("app");
        config.setPassword("change-me");
        config.setPoolName("primary");
        config.setMaximumPoolSize(20);
        config.setMetricsTrackerFactory(
                new MicrometerMetricsTrackerFactory(registry));

        return new HikariDataSource(config);
    }
}
~~~

HikariCP provides a dedicated `MetricsTrackerFactory` for Micrometer. Configuring the factory before creating `HikariDataSource` lets the pool instantiate the tracker and register its specialized meters into the registry. Keep the registry alive longer than the pool and close the `DataSource` according to the application lifecycle.

In Spring Boot, Actuator can auto-configure metrics for supported `DataSource` beans. Before creating a manual binder bean, check the metrics endpoint or meter list to avoid duplicate registration. If manual configuration is needed, use a single registration path and keep the `DataSource` managed by Spring.

Example Prometheus endpoint configuration in Spring Boot:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,metrics,prometheus
~~~

This configuration exposes the endpoints only if the Prometheus registry dependency is present and security rules permit access. In real environments, never expose metrics endpoints publicly if they reveal internal operational details.

## 4. Naming Pools and Controlling Tags

When an application has multiple `DataSource` instances, distinguish pools with a stable tag such as `name` or `pool`. For example:

- `pool=primary`
- `pool=reporting`
- `pool=warehouse`

Pool names should be configured explicitly in the application. Do not use user ID, tenant ID, request ID, or dynamically derived database names as tags. Every tag combination creates a separate series and can rapidly inflate cardinality.

If a service has three fixed pools, the `pool` tag lets dashboards compare active, idle, and pending across all three pools. If a system spins up thousands of per-tenant `DataSource` instances, aggregating metrics by pool type or workload group is usually more appropriate than creating a separate series for each tenant.

## 5. Interpreting active, idle, and pending

These three measurements should be read together:

| Observation | Possible Interpretation | What to Check Next |
| --- | --- | --- |
| Low active, high idle, pending equals 0 | Pool has spare capacity at sampling time. | Peak-hour usage and min/max configuration. |
| Active near max, idle equals 0, pending rising | Pool is under pressure; callers are waiting for connections. | Acquire latency, timeouts, request rate growth, and Connection hold time. |
| Sustained high active with pending equal to 0 | Many connections are in use, yet the pool can still satisfy current demand. | Long transactions, code holding Connections too long, slow queries, or background load. |
| Low active with high pending | Pool may be slow to create connections, connections may be failing, or metric snapshots are non-atomic. | Creation time, connection errors, database availability, and pool logs. |
| Idle equals 0 in a single sample | Pool had no free connections at read time. | Check trends across multiple samples and pending; one isolated sample does not prove saturation. |

Active near max does not automatically mean the pool is bottlenecked. If pending is 0 and acquire latency remains low, the pool may simply be utilizing its capacity efficiently. Clearer signs of pressure are active pinned at the limit, idle exhausted, persistent pending threads, and rising acquire times or timeouts.

### Estimating total connections

In a snapshot, total connections managed by the pool can often be approximated by `active + idle`. However, Gauges are read individually; the pool can change between reads, so the sum is not always an atomic snapshot. In addition, certain implementations or transitional states can introduce discrepancies.

Do not infer total database connections by inspecting a single pool. A database may receive connections from multiple application instances, background jobs, admin tools, and other services.

## 6. Acquire Time Is Not SQL Execution Time

Acquire time reflects how long a caller waited for the pool to supply a `Connection`. This duration can include:

- Waiting for an in-use connection to be returned.
- Waiting for the pool to open a new connection.
- Connection validation or initialization steps.
- Synchronization and thread scheduling overhead inside the pool.

It does not measure SQL execution time after the `Connection` is granted. For example:

- Acquire takes 5 ms, SQL takes 2 seconds: the pool supplies connections quickly, but the query or database is slow.
- Acquire takes 800 ms, SQL takes 20 ms: the application may be starved for idle connections or holding Connections too long elsewhere.
- Both acquire and SQL are slow: both pool saturation and database slowness may be occurring simultaneously.
- Long usage despite short SQL spans: inspect application logic or other waits occurring while the `Connection` remains held.

For complete analysis, combine pool metrics with Timers on repository/service execution, per-span tracing, and database-side metrics. Never conclude a SQL query is slow solely from the acquire timer.

HikariCP also provides a `usage` metric measuring how long a `Connection` is held from lease until return to the pool. Long usage can reflect long transactions, multiple SQL statements per lease, or code holding a `Connection` while doing unrelated work. It is still not pure SQL time, because it spans the entire duration the caller holds the `Connection`.

## 7. Creation Time and Timeout Count

Creation time measures how long the pool takes to open a new physical connection. If this rises, check DNS, TCP/TLS, authentication, database connection limits, or database load. Since pools reuse connections, creation time does not apply to every request.

Timeout count increments when a caller fails to obtain a `Connection` within the configured wait timeout. This is a stronger signal than high active count alone, though it still needs to be read alongside pending, acquire latency, and exception logs.

A timeout can occur because:

- The pool has reached maximum size and connections are not being returned.
- Transactions or operations hold Connections too long.
- The database is slow or refusing new connections.
- The pool fails to open new connections due to network or authentication errors.
- Traffic surges exceed pool and database capacity.

Do not immediately raise `maximumPoolSize` upon seeing timeouts. Expanding the pool can increase concurrent connections hitting the database, causing CPU, memory, or lock contention—or exceeding the database's connection limit. First investigate why Connections are held so long and assess actual database capacity.

## 8. Limits of Data Exposed by Pool Metrics

Pool metrics are valuable, yet they only describe the pool's perspective inside the application. Key limitations:

1. **Not SQL query metrics:** active only tells you a `Connection` is leased, not which SQL query is running.
2. **Do not fully measure transaction duration:** a `Connection` may be held while the application runs business logic, makes HTTP calls, or waits on locks.
3. **Do not represent the entire database:** each instance sees only its own pool; the database serves other clients too.
4. **Not an atomic snapshot:** active, idle, and pending may be sampled at very close but slightly different instants.
5. **Can miss short spikes:** Prometheus scrapes periodically; a brief pending spike between scrapes may not appear.
6. **Implementation-dependent:** different pools expose different APIs and metrics; generic `DataSource` metrics may omit pending or timeout.
7. **Initialization-state-dependent:** metrics may not exist before pool initialization or may no longer be meaningful after pool shutdown.
8. **Do not explain root cause:** metrics reveal symptoms; logs, traces, database telemetry, and configuration checks are needed to find the root cause.

Consequently, pool metrics should be treated as one part of database access observability rather than a complete database diagnostic suite.

## 9. Gauges Are Snapshots at Scrape Time

Active, idle, pending, max, and min are typically published as Gauges. A Gauge reflects the value the pool returns when Micrometer reads it. It does not record fluctuations between scrapes.

For example, pending might jump to 20 for 2 seconds and drop back to 0 while Prometheus scrapes every 15 seconds. If both scrapes land when pending is 0, dashboards may miss the spike entirely.

When you need to catch brief waiting periods:

- Shorten the scrape interval if cost and series volume allow.
- Monitor the `acquire` Timer to observe wait-time distributions.
- Monitor the `timeout` Counter so timeout events are never missed.
- Use logs or traces to investigate specific slow requests.

Do not apply `rate()` to active or pending Gauges as you would for Counters. Use `max_over_time`, `avg_over_time`, or direct queries depending on the question. For Timer counts and timeout Counters, use `rate()` or `increase()` as appropriate.

## 10. PromQL Queries for Observing the Pool

Actual metric names depend on the registry and version. With Prometheus, Micrometer names are typically normalized to lowercase with underscores. Check the exposition endpoint before copying queries.

### Active connections

~~~promql
hikaricp_connections_active{pool="primary"}
~~~

### Pool utilization relative to maximum limit

If `active` and `max` metrics share the same `pool` label:

~~~promql
hikaricp_connections_active{pool="primary"}
/
hikaricp_connections_max{pool="primary"}
~~~

This ratio is only an instantaneous utilization signal at scrape time. Handle cases where max is 0 or missing, and do not rely on this ratio alone as a saturation alert.

### Pending threads

~~~promql
hikaricp_connections_pending{pool="primary"}
~~~

### Timeout rate

~~~promql
rate(hikaricp_connections_timeout_total{pool="primary"}[5m])
~~~

### p95 acquire time from histogram

If the `acquire` Timer is configured to export histograms:

~~~promql
histogram_quantile(
  0.95,
    sum by (pool, le) (
    rate(hikaricp_connections_acquire_seconds_bucket{pool="primary"}[5m])
  )
)
~~~

If the registry publishes only count/sum or client-side percentiles, the bucket query above will return no data. Verify histogram configuration and actual metric names.

### Comparing across instances

~~~promql
max by (pool, instance) (hikaricp_connections_pending)
~~~

Keeping the `instance` label helps locate which pod or JVM is experiencing pressure. When aggregating across an entire service, confirm pools are independent and each series is scraped only once to avoid double-counting.

## 11. Combining Pool Metrics with Other Telemetry

A useful database pool dashboard places metrics side by side:

| Group | Measurements | Question |
| --- | --- | --- |
| Pool capacity | active, idle, pending, max, min | Is the pool running out of connections? |
| Acquisition | acquire count, acquire duration, timeout count | Are callers waiting long or timing out? |
| Connection creation | creation duration, creation failures if available | Is the pool struggling to open new connections? |
| Application | request rate, latency, error rate | Is pool pressure impacting requests? |
| Database | CPU, active sessions, locks, wait events, query latency | Is the database the bottleneck? |
| Tracing/logs | connection hold time, transactions, SQL spans | Which component or query is holding connections long? |

Examples:

- Pending rising alongside acquire latency and timeouts while database CPU is low: check long transactions, connection leaks, pool limits, and connection-holding logic.
- Pending rising alongside database CPU and query latency: the database may be overloaded or queries are consuming excessive resources.
- Creation time rising and timeouts rising: check network connectivity, TLS, authentication, and the database's ability to accept new connections.
- High active with zero pending and normal request latency: the pool may simply be efficiently utilized and does not yet need a higher limit.

These are investigative directions, not definitive conclusions. Verify against database and application telemetry.

## 12. Limits to Watch with Multiple Instances

Each JVM typically maintains its own pool. With 8 instances each allowing up to 30 connections, the service's potential connection footprint can reach 240—before counting background jobs or other services.

Pool sizing must therefore be evaluated at the system level:

- Total max connections across all instances.
- Connections reserved for admin tasks, migrations, background workers, and other services.
- Database connection limits.
- Concurrent query capacity.
- Instance scaling during autoscaling events.

Scaling out pods can raise total connection count even when each pool's maximum size stays unchanged. Dashboards showing only per-instance active connections can hide aggregate pressure on the database.

Example limit calculation:

\[
8\ \text{instances} \times 30\ \text{connections} = 240\ \text{connections}
\]

This represents the service's potential maximum in the example configuration, not the number of connections currently open. To estimate current total active connections, aggregate the active Gauges across all instances with proper distinguishing labels.

## 13. Checking Metrics in Spring Boot Actuator

When the metrics endpoint is exposed, you can list available metrics:

~~~text
GET /actuator/metrics
~~~

Then query a specific metric:

~~~text
GET /actuator/metrics/jdbc.connections.active
~~~

Exact names vary by pool and version. Actuator's metrics endpoint reports measurements in Micrometer's internal structure; the Prometheus endpoint outputs scrape-formatted exposition.

When verifying, confirm:

- Does the meter appear after the `DataSource` initializes?
- Does the meter have the expected `pool`/`name` tags?
- Do active/idle values change as the application borrows and returns `Connection` instances?
- Does the timeout metric increment when intentionally exhausting the pool in an isolated test?
- Are metrics still exposed or cleaned up as expected after the pool closes?

Never run pool-exhaustion tests against a shared database or production environment. Use a dedicated database and pool for testing.

## 14. Example Testing Pool Behavior

An integration test can create a small `HikariDataSource`, borrow a `Connection`, and assert the active Gauge:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;
import com.zaxxer.hikari.metrics.micrometer.MicrometerMetricsTrackerFactory;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import java.sql.Connection;
import org.junit.jupiter.api.Test;

class HikariPoolMetricsTest {

    @Test
    void reportsAnActiveConnection() throws Exception {
        try (MeterRegistry registry = new SimpleMeterRegistry()) {
            HikariConfig config = new HikariConfig();
            config.setJdbcUrl("jdbc:h2:mem:poolmetrics;DB_CLOSE_DELAY=-1");
            config.setPoolName("test");
            config.setMaximumPoolSize(2);
            config.setMetricsTrackerFactory(
                    new MicrometerMetricsTrackerFactory(registry));

            try (HikariDataSource dataSource = new HikariDataSource(config)) {
                try (Connection ignored = dataSource.getConnection()) {
                    double active = registry.get("hikaricp.connections.active")
                            .tag("pool", "test")
                            .gauge()
                            .value();

                    assertThat(active).isEqualTo(1.0);
                }
            }
        }
    }
}
~~~

This example demonstrates HikariCP with H2; the H2 dependency must be present on the test runtime classpath. HikariCP creates the metrics tracker when the pool starts. If your project uses Spring Boot auto-configuration that already configures a tracker, do not set another factory on the same pool.

Tests should also verify state after the `Connection` is returned. Because pool state and metrics update concurrently, avoid assuming every Gauge updates synchronously to the exact nanosecond.

## 15. Common Mistakes When Interpreting Pool Metrics

| Misconception | Why It Is Wrong | Appropriate Interpretation |
| --- | --- | --- |
| Active equal to max means the pool has failed | All connections may be busy with zero waiting threads. | Check pending, acquire latency, and timeouts together. |
| Acquire latency is SQL execution time | Acquire measures time to obtain a `Connection` from the pool. | Use JDBC instrumentation, tracing, or database query metrics to measure SQL. |
| Idle equal to 0 is always an incident | The pool may be using all connections while still meeting demand. | Check pending and acquire latency. |
| High active proves a connection leak | Long transactions or high concurrent load also raise active count. | Check connection hold times, leak detection logs, and traces. |
| Timeouts happen only because the pool is too small | Database or network issues can prevent creating connections. | Check creation time, DB availability, network, and workload. |
| Pool max is the number of open connections | Max is a configured upper bound. | Inspect `active + idle` and pool state at sampling time. |
| One pool metric represents all DB clients | Each pool observes only one `DataSource`. | Aggregate all pools and other clients at the database level. |
| Zero pending means no waiting ever occurred | Scrapes can miss brief spikes. | Inspect the acquire Timer and timeout Counter. |
| Missing metric means value is 0 | Binder may not have run, meter may be filtered, or pool not yet initialized. | Check endpoints, registry config, and `DataSource` lifecycle. |

## 16. Deployment Checklist

- [ ] Identified the actual `DataSource` and connection pool implementation.
- [ ] Verified which metrics Spring Boot auto-provides and which require separate binders.
- [ ] Ensured the same binder is not registered twice in one registry.
- [ ] Pool has a stable name and tags contain no dynamic data.
- [ ] Observed active, idle, pending, max, and min where supported by the pool.
- [ ] Monitored acquire duration and timeouts where provided by the binder.
- [ ] Avoided interpreting acquire duration as SQL execution time.
- [ ] Calculated total connection limits across all instances and workloads.
- [ ] Correlated pool metrics with request latency, tracing, and database telemetry.
- [ ] Accounted for scrapes potentially missing short Gauge fluctuations.
- [ ] Verified Actuator/Prometheus endpoints and actual metric names.
- [ ] Tested in an isolated environment without exhausting production pools.

Connection pool metrics help answer whether the application is running short on idle connections, waiting for allocation, or hitting timeouts. They offer visibility into the application-side connection layer; determining root cause requires combining them with connection hold times, SQL queries, transactions, tracing, and database-side metrics.

## References

- [Spring Boot Actuator - DataSource metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [HikariCP MicrometerMetricsTrackerFactory API](https://javadoc.io/static/com.zaxxer/HikariCP/7.1.0/com/zaxxer/hikari/metrics/micrometer/MicrometerMetricsTrackerFactory.html)
- [HikariCP MetricsTrackerFactory API](https://javadoc.io/static/com.zaxxer/HikariCP/7.1.0/com/zaxxer/hikari/metrics/MetricsTrackerFactory.html)
