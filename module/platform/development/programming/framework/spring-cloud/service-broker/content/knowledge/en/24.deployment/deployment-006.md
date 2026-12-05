# Readiness, Liveness, and Data Store Connectivity

A service broker can start up successfully yet still not be ready to accept OSB API requests. For example, Spring has started the web server, but the connection pool has not yet connected to the database, migrations have not completed, or workers cannot write operations to the data store. If the platform sends a provision request at this moment, the broker may accept the request while lacking the ability to persist the state needed for further processing.

When deploying **SPRING_CLOUD_SERVICE_BROKER**, distinguish three states: the application has started, the application is alive, and the application can accept traffic. Spring Boot Actuator provides health endpoints and probe groups; Kubernetes uses startup, readiness, and liveness probes to manage containers; Cloud Foundry has its own health check mechanism. The broker also needs to evaluate database connectivity and essential dependencies without turning a transient provider outage into a restart loop.

This lesson covers the meaning of readiness, liveness, and startup; how to design database health checks; configuring Spring Boot Actuator; deploying Kubernetes probes; choosing health checks on Cloud Foundry; managing connection pools, graceful shutdown, observability, and testing failure scenarios.

## 1. Three Distinct Questions About Application Health

Health checks should not answer a vague question like "is the app healthy?". During deployment, the platform needs to know precisely whether it should keep the container, route traffic, or restart it.

| State | Question | Meaning for the Service Broker |
|---|---|---|
| Startup | Has the application finished initializing? | Web server, configuration, internal dependencies, and required migrations are ready |
| Liveness | Is the process still alive and able to keep running? | The JVM is not deadlocked or stuck in an unrecoverable state |
| Readiness | Can this instance safely accept and process new requests? | The broker can authenticate, read/write state, persist operations, and return OSB responses per contract |

These three states are related but not interchangeable:

- An application may not have finished startup yet while the process is still alive.
- An application may be live but not ready because the database connection is down.
- An application may be ready right now and later lose the database or queue.
- A process may no longer be live even while the database continues running normally.

For a broker, readiness is especially critical because an accepted request typically must be authenticated, checked against service instances, written as an operation or outbox record, and dispatched to a provider. If the broker cannot perform those mandatory steps, accepting new traffic can produce inconsistent state.

## 2. Liveness Is Not a Check of Every Dependency

Liveness answers whether the process can keep running or needs to be restarted. It should check conditions that restarting the process has a realistic chance of fixing.

For example, liveness can be used to detect:

- A deadlocked JVM or application threads that are no longer responsive.
- An internal processing loop leaving the application unable to recover.
- A severe runtime state explicitly marked BROKEN by the application.
- The web server or core component no longer able to serve the health endpoint.

Do not include the shared database, message broker, cloud provider, or secret manager in default liveness checks. If the database suffers an outage, every broker replica may return liveness DOWN simultaneously. Kubernetes will restart pods en masse, increasing startup load, causing a connection storm, and failing to fix the database outage.

Example:

~~~text
Database goes down
        |
        v
Liveness checks database and returns DOWN
        |
        v
Platform restarts broker pod
        |
        v
New pod again cannot connect to database
        |
        v
Repeated restarts increase load and impede recovery
~~~

If the application is genuinely stuck and cannot recover through retries or reconnects, liveness can transition to BROKEN. That decision should be based on internal process state, not merely on an external dependency.

## 3. Readiness Reflects Ability to Accept OSB API Requests

Readiness answers whether an instance can accept new traffic and complete the portion of work the broker is responsible for.

For a service broker, conditions required for readiness may include:

- The Spring application context has initialized.
- The web server is serving requests.
- The broker database can execute required operations.
- Mandatory schema migrations have completed.
- The broker can write operations and outbox records if requests require async processing.
- Required configuration and internal identity are ready.
- The system has not entered shutdown or traffic-refusal mode.

Not every dependency belongs in readiness. Identify which dependencies are required to accept and persist requests safely.

For example, if the broker persists operations and outbox records in PostgreSQL before returning 202 Accepted, database write capability is a key readiness condition. If a cloud provider is temporarily unresponsive while the broker can still persist operations, return 202, and let workers retry, the provider does not need to drive readiness DOWN.

## 4. Classifying Dependencies by Role

A broker often connects to multiple systems. Do not put all of them into the same health group.

| Dependency | Role | How to Treat in Readiness |
|---|---|---|
| Broker database | Stores instances, bindings, operations, and outbox | Usually an essential dependency if the request path reads/writes it |
| Message broker/queue | Receives asynchronous work | Essential if the broker can accept requests only when enqueued; if an outbox relay recovers it, evaluate per design |
| Secret manager | Reads provider/binding credentials | Depends on request path; may only be needed for certain operations |
| Cloud/Kubernetes provider | Creates and manages resources | Usually handled in workers; outages may queue/retry operations while broker stays ready |
| Identity provider | Authenticates workloads or obtains tokens | Depends on credential caching and token-issuance capabilities |
| Metrics/tracing backend | Emits telemetry | Usually should not drive readiness DOWN |
| SMTP/notifications | Sends auxiliary notifications | Should not block OSB requests if retryable independently |

Dependencies can be divided into three tiers:

1. **Critical for request acceptance:** missing this dependency prevents the broker from accepting and recording requests per contract.
2. **Critical for a specific operation:** only one operation type needs that dependency; failures should be represented in the operation rather than marking the entire pod unready if the design allows it.
3. **Best-effort/observability:** failures do not prevent the broker from executing core business logic.

This rule prevents a failing provider account from removing the entire broker from service endpoints even though the broker could still serve the catalog, poll operations, or handle other tenants.

## 5. Spring Boot Actuator Health Endpoints

Spring Boot Actuator provides health endpoints for the platform or monitoring systems to query application status. Adding the Actuator dependency lets the broker expose health endpoints over HTTP.

Example Maven dependency:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
~~~

The general endpoint is typically:

~~~http
GET /actuator/health
~~~

When health probes are enabled, Spring Boot exposes these groups:

~~~http
GET /actuator/health/liveness
GET /actuator/health/readiness
~~~

You can configure them explicitly to avoid relying on whether Spring Boot auto-detects the runtime environment as Kubernetes. Example:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info
  endpoint:
    health:
      probes:
        enabled: true
        add-additional-paths: true
      show-details: never
      group:
        liveness:
          include: livenessState
        readiness:
          include: readinessState,db
~~~

In this example:

- **livenessState** reflects Spring's liveness state.
- **readinessState** reflects Spring's readiness state.
- **db** is the database health contributor if the application is configured appropriately, such as DataSource and Actuator JDBC.
- **add-additional-paths** tells Spring Boot to expose additional probe paths on the main server port, typically /livez and /readyz.

Health contributor names depend on dependencies and application configuration. If using R2DBC or a custom health indicator, inspect the actual contributors and declare the exact names in the group.

Verify the configuration against your exact Spring Boot version. Some property names or probe behaviors may vary across versions.

## 6. Why Expose Probes on the Main Server Port?

Some applications configure the management server on a separate port, such as the application server on 8080 and Actuator on 8081. If Kubernetes checks health endpoints only on the management port, the management server can return UP while the main web server can no longer receive OSB requests.

When using additional probe paths, health endpoints can be served on the main application port:

~~~text
Main server port 8080
  /v2/catalog
  /v2/service_instances/...
  /livez
  /readyz

Management server port 8081 (if configured separately)
  /actuator/health
  /actuator/info
~~~

This lets probes test the same network listener the platform uses to send traffic. Still configure firewalls and management endpoint exposure properly; do not expose all Actuator endpoints to the Internet just so Kubernetes can read health.

If not using additional paths, ensure probes target the right port and the health endpoint reflects the serving capability of the main application server as well.

## 7. Health Status and HTTP Status Codes

Actuator health endpoints typically map health statuses to HTTP status codes:

| Health status | Common HTTP | Meaning |
|---|---:|---|
| UP | 200 | Component is working |
| DOWN | 503 | Component is unresponsive |
| OUT_OF_SERVICE | 503 | Component is temporarily out of service |
| UNKNOWN | Usually 200 by default mapping | Indeterminate state; configure appropriately if used in probes |

Status mappings can be customized. For readiness/liveness, ensure any state that should pull an instance out of traffic returns an HTTP code the platform recognizes as a probe failure.

Do not rely on text in the JSON response if platform probes inspect only the HTTP status. Conversely, when writing tests, assert both status codes and health bodies to catch misconfigured mappings.

Health endpoints should not return sensitive details to untrusted callers. Set show-details to never or when-authorized and permit only internal networks to access probes.

## 8. Checking Database Connectivity Properly

For a service broker, the database usually stores critical state: service instances, bindings, provider resource mappings, operations, idempotency keys, and outboxes. A useful health check must verify the ability to perform a lightweight operation over the application's actual connection path.

Options:

- Open or borrow a connection from the pool.
- Run a lightweight query such as SELECT 1.
- Enforce a short, bounded timeout.
- Check for connection errors, authentication failures, pool exhaustion, or timeouts.
- Never run heavy queries, scan large tables, or write business data inside a health check.

Checking only that the database TCP port is open does not tell the broker whether credentials are valid, the connection pool is working, or queries can execute. A lightweight query through the same DataSource/DatabaseClient reflects real accessibility much better.

### JDBC

With Spring JDBC, Spring Boot Actuator can auto-configure a DataSource health indicator when the appropriate dependencies are present. You can include the database contributor in the readiness group.

If a custom check is needed, for example:

~~~java
import org.springframework.boot.actuate.health.Health;
import org.springframework.boot.actuate.health.HealthIndicator;
import org.springframework.dao.DataAccessException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;

@Component
public class BrokerDatabaseHealthIndicator implements HealthIndicator {

    private final JdbcTemplate jdbcTemplate;

    public BrokerDatabaseHealthIndicator(JdbcTemplate jdbcTemplate) {
        this.jdbcTemplate = jdbcTemplate;
    }

    @Override
    public Health health() {
        try {
            jdbcTemplate.queryForObject("SELECT 1", Integer.class);
            return Health.up()
                    .withDetail("database", "reachable")
                    .build();
        } catch (DataAccessException exception) {
            return Health.down()
                    .withDetail("database", "unavailable")
                    .build();
        }
    }
}
~~~

This is an illustrative example. In real applications, catch appropriate exception categories rather than swallowing unclassified errors; never put exception messages, SQL, hostnames, or credentials into public health responses. Configure a query timeout and ensure health checks do not hang when the pool is exhausted.

### R2DBC

For applications using R2DBC, implement a ReactiveHealthIndicator for non-blocking queries:

~~~java
import java.time.Duration;

import org.springframework.boot.actuate.health.Health;
import org.springframework.boot.actuate.health.ReactiveHealthIndicator;
import org.springframework.r2dbc.core.DatabaseClient;
import org.springframework.stereotype.Component;

import reactor.core.publisher.Mono;

@Component
public class BrokerR2dbcHealthIndicator
        implements ReactiveHealthIndicator {

    private final DatabaseClient databaseClient;

    public BrokerR2dbcHealthIndicator(DatabaseClient databaseClient) {
        this.databaseClient = databaseClient;
    }

    @Override
    public Mono<Health> health() {
        return databaseClient.sql("SELECT 1")
                .map((row, metadata) -> row.get(0))
                .first()
                .then(Mono.fromSupplier(() -> Health.up().build()))
                .timeout(Duration.ofSeconds(2))
                .onErrorResume(error ->
                        Mono.just(Health.down().build()));
    }
}
~~~

The example uses a minimal query and a two-second timeout. Returned column types and mapping APIs must match the R2DBC driver in use. If the database fails to respond, the indicator returns DOWN without waiting indefinitely.

Do not call block() inside a reactive health indicator. Do not create side subscriptions just to run the query; return the publisher so Actuator manages its lifecycle.

## 9. Connection Pools Are Also Part of Readiness

The database may be reachable while the broker still cannot acquire a connection because the pool is exhausted. Causes can include:

- Connections held open too long.
- Unclosed transactions.
- Slow queries or lock contention.
- Pool size too small for concurrency.
- Workers spawning too many concurrent operations.
- Database max connections lower than the sum of connections across all replicas.
- Idle connections closed by the database or network before the pool detects them.

A health check that borrows a connection from the pool can detect pool exhaustion, though care is required: if probes run too frequently, the probes themselves add load when the system is already overloaded.

With HikariCP, you can observe active, idle, pending, and timeout metrics. Not every metric needs to be wired into readiness. Readiness should reflect the ability to serve required requests, while metrics warn on pool-exhaustion trends.

Example pool configuration:

~~~yaml
spring:
  datasource:
    hikari:
      maximum-pool-size: 20
      minimum-idle: 5
      connection-timeout: 2000
      validation-timeout: 1000
      idle-timeout: 600000
~~~

These values are only examples. Calculate them from replica count, concurrency, transaction duration, and database connection limits. Total maximum connections across all broker pods must not exceed database capacity after reserving connections for workers, migrations, admins, and other apps.

## 10. Do Not Include Every Provider in Readiness

Service brokers frequently dispatch requests to cloud providers or the Kubernetes API. A provider may experience throttling, timeouts, or outages while the broker can still accept requests and durably persist operations.

Example:

~~~text
Platform sends provision request
        |
        v
Broker authenticates and persists instance + operation + outbox
        |
        v
Broker returns 202 Accepted
        |
        v
Worker calls provider
        |
        +--> Provider UP: continue provisioning
        |
        +--> Provider DOWN: retry/reconcile operation
~~~

In this architecture, a provider outage does not necessarily make the broker unready. The platform can still submit requests and track operations; workers will process them once the provider recovers.

Conversely, if the broker lacks an operation store or queue/outbox and requests must call the provider synchronously right away, the provider may be a direct dependency of the request path. Decide based on the actual architecture rather than applying a fixed dependency list to every broker.

Do not call every provider API from every readiness probe. Doing so generates repetitive traffic, consumes quotas, slows down probes, and allows an outage on one account to impact the entire broker.

## 11. Separating Liveness and Readiness Health Groups

Typical configuration:

~~~yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
      group:
        liveness:
          include: livenessState
        readiness:
          include: readinessState,db
~~~

**Liveness** contains only the application's runtime state. **Readiness** contains readiness state along with the database contributor if the database is essential for request acceptance.

Do not put db into liveness just so the platform restarts the app when the database errors. Do not put metrics exporters or tracing backends into readiness if the broker can still fulfill business requests while those systems are briefly disrupted.

If the broker has multiple endpoint types or workloads, you can define additional health groups, keeping each group's purpose distinct. For example, a worker health group is not necessarily the HTTP API's readiness.

## 12. Kubernetes startupProbe, readinessProbe, and livenessProbe

Kubernetes provides three probe types:

- **startupProbe:** gives the application time to start up; until it succeeds, liveness and readiness probes are not executed.
- **readinessProbe:** when it fails, the pod is removed from matching Service traffic endpoints.
- **livenessProbe:** after the configured failure threshold, kubelet may restart the container.

Example Deployment:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: service-broker
spec:
  replicas: 3
  selector:
    matchLabels:
      app: service-broker
  template:
    metadata:
      labels:
        app: service-broker
    spec:
      containers:
        - name: broker
          image: example/service-broker:1.0.0
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
~~~

In this example, the startup probe allows a longer boot window. Only after the startup probe succeeds does Kubernetes begin evaluating readiness and liveness. Tune values based on real startup times, probe durations, and SLAs.

If using default Actuator paths instead of additional paths, point to /actuator/health/liveness and /actuator/health/readiness on the matching port. Ensure paths and ports in the manifest match the application configuration.

### Impact of Probe Failures

| Probe | Platform Action | When Used |
|---|---|---|
| Startup | Keeps waiting within configured limit; restarts container if exceeded | Initialization is too slow or cannot complete |
| Readiness | Stops routing new traffic to the unready pod | Database or request-acceptance conditions are not met |
| Liveness | Restarts container after configured number of failures | Process can no longer self-recover |

A readiness failure does not restart the pod. A liveness failure can trigger restarts. Thus, a misconfigured health check can turn a database outage into a restart storm.

## 13. Spring AvailabilityState in Startup and Shutdown

Spring Boot provides the **AvailabilityState** concept to represent readiness and liveness across the application lifecycle. Events can mark the application as refusing traffic when shutdown begins or when an unrecoverable internal state occurs.

Example transitioning readiness to refuse traffic:

~~~java
import org.springframework.boot.availability.AvailabilityChangeEvent;
import org.springframework.boot.availability.ReadinessState;
import org.springframework.context.ApplicationContext;
import org.springframework.stereotype.Component;

@Component
public class BrokerAvailabilityManager {

    private final ApplicationContext applicationContext;

    public BrokerAvailabilityManager(ApplicationContext applicationContext) {
        this.applicationContext = applicationContext;
    }

    public void refuseTraffic() {
        AvailabilityChangeEvent.publish(
                applicationContext,
                ReadinessState.REFUSING_TRAFFIC);
    }

    public void acceptTraffic() {
        AvailabilityChangeEvent.publish(
                applicationContext,
                ReadinessState.ACCEPTING_TRAFFIC);
    }
}
~~~

This example illustrates the availability API. In practice, do not switch to ACCEPTING_TRAFFIC immediately when the constructor runs. Mark ready only after mandatory startup steps finish.

During shutdown:

1. Transition readiness to REFUSING_TRAFFIC.
2. Stop receiving new requests via the load balancer/platform.
3. Wait for in-flight requests within the termination grace period.
4. Stop claiming new operations.
5. Finish or checkpoint running workers.
6. Close connection pools and resources per lifecycle.

If the application uses async workers, HTTP readiness and worker readiness may need separate management. Do not mark the entire pod unready merely because a worker pauses if the HTTP broker can still serve the catalog and polling; conversely, do not accept new provisions if there is no durable path to persist work.

## 14. Health Checks on Cloud Foundry

Cloud Foundry supports app instance health checks with types such as process, port, or HTTP, depending on the platform and CLI version. An HTTP health check requires the app to return a successful response at the configured endpoint.

Example manifest:

~~~yaml
applications:
  - name: service-broker
    memory: 1G
    instances: 2
    health-check-type: http
    health-check-http-endpoint: /actuator/health/liveness
~~~

When choosing an HTTP health check for Cloud Foundry to decide whether to restart an app instance, the liveness endpoint is usually more appropriate because it does not depend on a shared database. Readiness can be monitored separately or integrated with routing mechanisms if supported by the platform/version. Check the actual Cloud Foundry version and health check types; do not assume every environment shares Kubernetes's exact separation of startup/readiness/liveness semantics.

If an HTTP health check failure causes Cloud Foundry to restart the app instance, avoid tying it to a shared dependency that may suffer prolonged outages such as the database. When the database is temporarily unavailable, the broker may need to stop accepting traffic through routing/maintenance controls or appropriate readiness, yet continuous restarts will not fix the database.

You can select a process or port health check if the goal is simply confirming the process/listener is alive, while using separate monitoring for readiness and database health. Align the choice with platform capabilities and how the broker persists operations.

## 15. Readiness During Database Migrations

Database migrations are a critical part of startup. If a broker boots before the schema is compatible, requests may query missing tables or unadded columns.

A safe startup sequence:

1. Verify database connectivity.
2. Execute migrations according to the chosen strategy.
3. Verify schema version compatibility with the broker version.
4. Initialize repositories, queue/outbox publishers, and workers.
5. Transition readiness to ACCEPTING_TRAFFIC.
6. Begin accepting OSB API requests.

In multi-replica rolling deployments, do not let all pods simultaneously run migrations not designed for concurrency. Use a dedicated migration job or the locking mechanism of tools like Flyway/Liquibase. Schema changes should follow expand-and-contract so old and new versions can run side by side during the rollout.

If migration fails, the broker must not report ready. However, the process may remain live so the platform can continue observing or collecting logs.

## 16. Connection Recovery and Database Outages

Readiness does not replace reconnection mechanisms. The broker must recover when the database temporarily loses connectivity.

Common scenarios:

- Database failover invalidates existing connections.
- DNS or network routes change.
- TLS certificates are rotated.
- Connection pools retain stale connections.
- The database rejects connections due to overload.
- Passwords or secret versions are rotated.
- The database restarts after maintenance.

Configure the pool to detect broken connections, bound connection wait times, and avoid holding connections too long. When credentials rotate, the application needs a pool refresh mechanism or a controlled restart depending on the driver and secret provider.

During a database outage:

- Readiness can transition DOWN if the broker cannot safely accept and record requests.
- Liveness remains UP if the process is still healthy.
- Workers should stop claiming new work if they cannot write checkpoints.
- Running operations should keep an inconclusive state if the provider outcome is unknown.
- When the database recovers, the pool must reconnect and readiness must return UP.
- Reconciliation checks interrupted operations before retrying side effects.

## 17. Avoiding Heavy or Misleading Health Checks

A good health check is lightweight, bounded by timeouts, and reflects true dependencies.

Common mistakes:

**Overly heavy queries.** Running queries that scan the operations table or count all bindings slows down readiness and adds database load.

**Missing timeouts.** A health request can hang indefinitely, causing kubelet timeouts and unnecessary restarts.

**Checking only the TCP port.** An open port does not prove credentials, the connection pool, and queries are working.

**Sharing liveness and readiness.** A database outage can trigger restart loops.

**Always returning UP.** The broker can accept traffic when it cannot persist operations or read instance state.

**Checking every provider on every probe.** Multiplies requests, burns quotas, slows probes, and lets a single provider failure affect every replica.

**Exposing infrastructure details.** Responses may leak database hostnames, schemas, accounts, or exception messages.

**Not checking on the main server port.** The management port stays alive while the main HTTP listener has failed.

**Not testing recovery.** Health transitions DOWN but never returns UP after database recovery due to a broken pool or cached state.

## 18. Observability for Readiness and Databases

Beyond probes, metrics are needed to know why a broker is unready and how dependencies are degrading.

Metrics to monitor:

| Metric | Meaning |
|---|---|
| application.ready or readiness state | Whether the instance is accepting traffic |
| hikaricp.connections.active | Number of connections currently in use |
| hikaricp.connections.idle | Number of idle connections |
| hikaricp.connections.pending | Number of requests waiting for a connection |
| hikaricp.connections.timeout | Number of connection acquisition timeouts |
| jdbc.connections.max / active | Connection utilization if metrics are exported |
| Database query latency | Execution time of health or business queries |
| Health probe duration | Response time of health endpoints |
| broker_operations_queued | Number of pending operations |
| Outbox backlog | Number of unpublished events |
| Provider failure rate | Provider errors by category and account |

Metric names depend on Micrometer version, pool implementation, and configuration. Verify the metrics actually exported rather than assuming every metric exists.

Set alerts for actionable symptoms:

- All replicas simultaneously unready.
- Prolonged readiness DOWN.
- Steadily increasing connection pool pending count.
- Connection timeouts exceeding thresholds.
- Abnormally rising database query latency.
- Rapidly growing outbox backlog or operation queue.
- Broker ready while workers cannot write checkpoints.

Do not include secrets, passwords, raw SQL parameters, or high-cardinality tenant IDs in metric labels.

## 19. Testing Readiness, Liveness, and Database Connectivity

Tests must verify behavior during startup, database failure, and database recovery. Do not test only that endpoints return 200 when all dependencies are healthy.

| ID | Scenario | Liveness | Readiness | Expected Outcome |
|---|---|---|---|---|
| PROBE-001 | Normal app startup, DB UP | UP | UP after startup | Pod receives traffic |
| PROBE-002 | Startup incomplete | Not yet evaluated for conclusion | OUT_OF_SERVICE/REFUSING | Startup probe keeps waiting |
| PROBE-003 | DB disconnected | UP | DOWN if DB is critical | Pod removed from traffic, no restart solely for DB |
| PROBE-004 | DB recovers | UP | Returns to UP | Pod receives traffic once pool recovers |
| PROBE-005 | JVM deadlock or BROKEN state | DOWN | May be DOWN | Platform restarts per liveness policy |
| PROBE-006 | Metrics backend error | UP | UP if metrics are non-critical | Broker keeps accepting requests |
| PROBE-007 | Provider API outage, operation queue working | UP | Usually UP | Operations persisted and workers retry |
| PROBE-008 | Connection pool exhausted | UP | DOWN if unable to acquire connection | Pool saturation alert fires |
| PROBE-009 | Migration failed | UP if process still running | DOWN | Does not accept requests |
| PROBE-010 | Graceful shutdown begins | UP during stop window | REFUSING_TRAFFIC | Stops accepting new requests |
| PROBE-011 | Main server unresponsive while management port alive | Main port probe fails | DOWN | Listener failure detected |
| PROBE-012 | Health check timeout | Per probe policy | Per probe policy | Does not hang indefinitely or generate high load |

Tests should cover:

- Unit tests for custom HealthIndicator/ReactiveHealthIndicator implementations.
- Integration tests with a real database or Testcontainers.
- Controlled connection pool exhaustion and timeout tests.
- Database restart/failover tests where supported by the environment.
- HTTP status and JSON assertions for liveness/readiness groups.
- Kubernetes manifest/probe path validation in a test environment.
- Shutdown and readiness transition tests.
- Verification that health responses contain no sensitive information.

## 20. Example Health Endpoint Test with WebTestClient

WebTestClient can be used to verify health endpoints while the application runs in a test context.

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest
@AutoConfigureWebTestClient
class BrokerHealthEndpointTest {

    @Autowired
    WebTestClient webTestClient;

    @Test
    void livenessEndpointIsAvailable() {
        webTestClient.get()
                .uri("/actuator/health/liveness")
                .exchange()
                .expectStatus().isOk()
                .expectBody()
                .jsonPath("$.status").isEqualTo("UP");
    }

    @Test
    void readinessEndpointIsAvailableWhenDatabaseIsReady() {
        webTestClient.get()
                .uri("/actuator/health/readiness")
                .exchange()
                .expectStatus().isOk()
                .expectBody()
                .jsonPath("$.status").isEqualTo("UP");
    }
}
~~~

This test requires a ready database fixture. To test DB outages, use Testcontainers, drop network connectivity, or configure a mock health contributor; do not rely on a shared developer database to induce flaky failures.

In readiness DOWN tests, verify that the HTTP status is 503 per mapping and that JSON does not expose exceptions. In liveness tests, verify that a database outage does not drive liveness DOWN when policy keeps liveness independent of the DB.

## 21. Production Deployment Checklist

Before deploying the broker to Kubernetes or Cloud Foundry, verify:

- Startup, liveness, and readiness are clearly defined.
- Liveness does not depend on shared databases/providers.
- Readiness checks the exact dependencies needed to accept OSB requests.
- Database health checks use a lightweight query with a bounded timeout.
- Connection pools have limits aligned with total replica count.
- Migrations complete before readiness transitions to ACCEPTING_TRAFFIC.
- Actuator exposes only required endpoints.
- Health details do not leak hostnames, SQL, credentials, or exceptions.
- Kubernetes startupProbe, readinessProbe, and livenessProbe point to the right paths/ports.
- Probes check the main server port when needed.
- Cloud Foundry health checks match the platform's semantics.
- Provider outages are handled by operation retries when the broker can still persist work.
- Graceful shutdown transitions readiness to REFUSING_TRAFFIC.
- Workers stop claiming new operations and checkpoint running tasks.
- Metrics exist for pools, DB latency, readiness, and outbox backlogs.
- Tests cover DB downtime, recovery, timeouts, pool exhaustion, and shutdown.

## Conclusion

Readiness, liveness, and startup are three distinct signals serving three distinct platform decisions. For Spring Cloud Service Broker, readiness must reflect the ability to accept requests and persist operations safely, typically including database connectivity if the database is an essential dependency. Liveness should focus on the process's ability to self-recover and should not be dragged down merely because a shared database or provider is experiencing an outage. Spring Boot Actuator health groups, Kubernetes probes, and Cloud Foundry health checks must be configured according to each environment's semantics. By combining timeouts, right-sized connection pools, controlled migrations, graceful shutdown, and recovery testing, the broker avoids accepting traffic too early as well as restart loops during dependency incidents.

## References

- [Spring Boot Actuator — Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html) — configuring and exposing Actuator endpoints.
- [Spring Boot Actuator — Kubernetes Probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes) — liveness/readiness health groups and additional paths.
- [Spring Boot Application Availability](https://docs.spring.io/spring-boot/reference/features/spring-application.html) — readiness and liveness states in the application lifecycle.
- [Kubernetes — Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/) — probe behavior and container configuration.
- [Cloud Foundry — Health Checks](https://docs.cloudfoundry.org/devguide/deploy-apps/healthchecks.html) — process, port, and HTTP health checks.
- [Spring Boot DataSource Health Indicator](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html) — auto-configured health contributors for dependencies.
- [HikariCP Configuration](https://github.com/brettwooldridge/HikariCP#configuration-knobs-baby) — connection pool timeouts and connection limits.
- [Testcontainers for Java](https://java.testcontainers.org/) — integration testing with containerized databases.
