# Connection Pools, Listener Threads, Timeouts, and Saturation

Spring Session introduces a shared state store into the request-processing path. Every request may need to read or write sessions in Redis/JDBC; events such as session creation, deletion, or expiration may flow through listeners; cleanup tasks also use connections to the store. As traffic grows, bottlenecks often appear not only in controllers, but also in connection pools, connection acquisition wait times, listener thread pools, data store latency, and background task queues.

For stable operation, you must observe the entire path: how long requests wait for a connection, how long connections are held, how long Redis/JDBC takes to process commands, how listeners receive and process events, whether queues grow continuously, and how the system behaves when a resource hits its limit. Blindly increasing pool sizes usually shifts the queue from the application down to the database/Redis, making saturation worse.

## 1. Resource groups along the session processing path

### 1.1. Request and repository flow

In the Servlet stack, `SessionRepositoryFilter` wraps `HttpSession` and uses `SessionRepository` to load and save sessions. The Redis repository uses `RedisConnectionFactory`; the JDBC repository uses `DataSource`/`JdbcTemplate`. Depending on flush/save configuration and request behavior, a session may be read early in the request and saved when the request finishes or when changes are flushed.

```mermaid
flowchart TD
    Req[HTTP request] --> Filter[SessionRepositoryFilter]
    Filter --> Repo[SessionRepository]
    Repo --> Redis[(Redis / Lettuce)]
    Repo --> DB[(JDBC / DataSource pool)]
    Filter --> App[Controller / Spring Security]
    App --> Filter
    Filter --> Resp[HTTP response]
    Redis --> Events[Redis expiration / pub-sub events]
    Events --> Container[Message listener container]
    Container --> Executor[Listener executor]
    Executor --> Handler[Session event handlers]
    DB --> Cleanup[JDBC cleanup task]
```

The diagram shows the main resource groups. An application typically chooses either Redis or JDBC as its primary session repository; it does not mean every request writes to both stores simultaneously.

### 1.2. Distinct pools and executors

| Component | Resource managed | Saturation signs |
|---|---|---|
| JDBC `DataSource` pool | Database connections | Active hits maximum, pending rises, acquire timeouts |
| Redis client/connection factory | Connections or native connections to Redis | Command latency, connection wait, reconnects, maxclients |
| Redis Pub/Sub listener | Subscription connection and message receive loop | Listener disconnects/reconnects, event lag |
| Listener task executor | Threads executing callbacks/events | Active threads hit max, queue grows, tasks rejected |
| HTTP server executor | Threads/workers handling requests | Request queue, thread saturation, p95/p99 spikes |
| JDBC cleanup scheduler | Threads and connections running cleanup | Delayed cleanup, long-running queries, contention with requests |
| Redis command/event executor | Client tasks and callbacks | Growing queue/latency, slow callbacks |

Do not lump everything together as "the connection pool." The JDBC connection pool, Redis command connection, Pub/Sub subscription connection, and listener thread pool have distinct lifecycles, usage patterns, and metrics.

### 1.3. A single request can trigger multiple store accesses

A request can read the session, update one or more attributes, update last-access time, save `SecurityContext`, and trigger secondary operations. Repository and flush-mode settings determine the actual command count. Therefore, 1,000 requests/second does not necessarily equal 1,000 Redis/SQL commands per second.

Measure command/query rates and processing durations under real workloads. Never extrapolate store capacity from HTTP request counts alone.

## 2. JDBC connection pool

### 2.1. Role of the DataSource pool

`JdbcIndexedSessionRepository` accesses session and attribute tables over JDBC. A `DataSource` pool keeps open connections ready so requests do not establish a new TCP/database session every time.

Pools are bounded because the database also has limits on connections, memory, workers, locks, and I/O. When all connections are busy, new requests must wait until a connection is returned or `connectionTimeout` elapses.

### 2.2. Illustrative HikariCP configuration

Spring Boot typically uses HikariCP when the dependency is present. Example starting configuration for one instance:

```yaml
spring:
  datasource:
    hikari:
      maximum-pool-size: 20
      minimum-idle: 5
      connection-timeout: 1500
      validation-timeout: 500
      idle-timeout: 600000
      max-lifetime: 1500000
```

Meaning:

- `maximum-pool-size`: maximum simultaneous connections the pool can issue.
- `minimum-idle`: target number of idle connections kept ready.
- `connection-timeout`: maximum milliseconds a caller waits to obtain a connection from the pool.
- `validation-timeout`: maximum time to validate a connection.
- `idle-timeout`: duration an idle connection may stay before eviction when the pool exceeds the minimum.
- `max-lifetime`: maximum lifetime of a connection before the pool replaces it.

The numbers above are examples only. Choose `max-lifetime` safely below the database/proxy connection lifetime limit; do not copy values blindly if your infrastructure imposes different limits.

### 2.3. Pool size is not thread count

If an HTTP server has 200 worker threads, it does not mean you need 200 JDBC connections. Many active requests may not access the database at the same instant. Conversely, a transaction holding a connection across multiple steps keeps that connection occupied longer.

Rough estimate using Little's Law:

\[
L = \lambda \times W
\]

Where:

- `L`: average number of concurrent requests/connections being served.
- `λ`: arrival rate of work, e.g., connection acquisitions per second.
- `W`: average connection hold duration, in seconds.

For example, if a workload performs 120 DB accesses per second and holds a connection for 20 ms on average, the simple average concurrency is `120 × 0.02 = 2.4`. A real pool needs headroom for bursts, long queries, transactions, and background tasks; this calculation does not replace load testing.

### 2.4. Do not hold connections while calling external services

A transaction that opens a connection and then makes an HTTP call, awaits a message, or runs heavy CPU work extends connection hold time. That cuts throughput even if the SQL itself is very fast.

Keep transactions tight around DB operations requiring consistency. Avoid placing slow network calls inside a transaction merely for convenience. Monitor connection usage/hold duration and leak detection to spot code paths holding connections too long.

### 2.5. Calculate total connections across the entire cluster

The configured per-instance pool size must be multiplied by the number of instances:

\[
C_{total} = N_{instances} \times C_{pool/node} + C_{jobs} + C_{admin}
\]

For instance, 8 instances each with a pool of 20 connections can already open up to 160 connections, excluding migrations, monitoring, batch jobs, and other apps. This total must stay below the database's connection budget and leave room for administration/failover.

If autoscaling doubles instance count while keeping pool size fixed, the database can overload even though individual nodes are not saturated. Capacity planning must account for the maximum replica count.

## 3. Redis connections and Lettuce

### 3.1. `RedisConnectionFactory` does not mean one independent connection per request

Spring Data Redis commonly uses Lettuce in Spring Boot. With `LettuceConnectionFactory`, by default a native connection can be shared across standard non-blocking/non-transactional operations. Blocking commands, transactions, or Pub/Sub may require dedicated connections.

Thus, do not infer that 100 concurrent HTTP requests will always consume 100 Redis connections. Understand command types, native connection sharing mode, client configuration, and the Spring Data Redis version in use.

### 3.2. When is a Redis connection pool used?

Lettuce can be configured with Commons Pool to manage connections in certain modes, such as when native connection sharing is disabled or when dedicated connections are needed for specific operations. Adding `commons-pool2` or setting `spring.data.redis.lettuce.pool.*` does not automatically mean every ordinary Redis command uses its own pooled connection.

Inspect your actual `LettuceConnectionFactory` and `LettuceClientConfiguration`. If `shareNativeConnection=false`, pooling becomes much more critical; when keeping sharing enabled by default, measure actual connections and do not inflate pool settings solely based on HTTP thread counts.

### 3.3. Configuring Redis timeouts

Example connect and command timeout configuration in Spring Boot 3:

```yaml
spring:
  data:
    redis:
      connect-timeout: 500ms
      timeout: 300ms
```

Property names may differ in older Spring Boot versions (e.g., `spring.redis` prefix). `connect-timeout` bounds TCP connection establishment; `timeout` is the operation timeout per client/configuration. Check property metadata for your running version instead of copying verbatim.

Do not set timeouts shorter than normal Redis latency under peak load. Overly short timeouts cause requests to fail and retries to amplify load; overly long timeouts keep request workers/threads tied up when Redis is already degraded.

### 3.4. Redis-side connection limits

Redis enforces a client connection limit. Monitor `connected_clients`, `blocked_clients`, rejected connections, CPU, network, and latency. Include application nodes, Pub/Sub listeners, monitoring, admin tools, backups, and other services.

Do not reuse one Redis connection for all long-lived tasks if the client library requires separate connections. Pub/Sub, blocking commands, and transactions each have distinct semantics.

## 4. Listener connections and Redis Pub/Sub

### 4.1. Why does Spring Session need a listener?

The Redis repository can use expiration events to detect expired sessions and clean up auxiliary data such as indexes. `RedisMessageListenerContainer` manages subscriptions and dispatches messages to listeners. Spring Session can auto-configure listener infrastructure when Redis session support is enabled.

The listener receiving events is not the primary request validation path. When a request arrives with an expired session ID, the repository must still reject the session based on timestamp/TTL. Events assist cleanup and lifecycle notifications; never rely on an event having arrived to decide whether a session is still valid.

### 4.2. Subscription connections differ from command connections

A Redis Pub/Sub connection is normally dedicated to subscriptions and should not be treated like a regular command connection. Lettuce can open a separate native Pub/Sub connection. The listener container manages this connection and reconnection if Redis briefly disconnects.

When counting Redis connections, count listener containers per application context/instance. Accidentally declaring multiple containers for the same purpose or creating a separate listener when Spring Session already registers an internal one can unnecessarily increase subscriptions and connections.

### 4.3. Keyspace notifications must be configured properly

Spring Session Redis requires expiration notifications per configuration and version to emit events like `SessionExpiredEvent` and clean up related indexes. Redis keyspace notifications may be restricted on managed services or misconfigured.

Verify:

- Whether Redis emits expiration events under the required flags.
- Whether the listener container subscribes to the right channel/pattern.
- Whether the listener reconnects after failover.
- Whether the application logs listener disconnect/reconnect events.
- Whether event lag and processing errors are observed.

Do not change `notify-keyspace-events` on a shared Redis instance without assessing impact on other applications. If managed Redis disables the `CONFIG` command, configure notifications via the service's control plane and use `ConfigureRedisAction.NO_OP` when required by Spring Session docs.

## 5. Listener thread pools and event handling

### 5.1. Separate message-receiving threads from business work

Listener callbacks should do minimal work: inspect event type, extract needed identifiers, and hand work off to an appropriate executor. Never run long DB queries, slow HTTP calls, or synchronous email sending on the Pub/Sub receiver thread.

If a listener processes slowly, callback queues grow, event lag increases, and other events can be impacted. Use a bounded executor with thread/queue limits and metrics; do not spawn a new thread per event.

### 5.2. Example asynchronous event handler

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
@EnableAsync
public class SessionEventExecutorConfiguration {

    @Bean("sessionEventExecutor")
    ThreadPoolTaskExecutor sessionEventExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(500);
        executor.setThreadNamePrefix("session-event-");
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(20);
        return executor;
    }
}
```

```java
import org.springframework.scheduling.annotation.Async;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;
import org.springframework.session.events.SessionDeletedEvent;
import org.springframework.session.events.SessionExpiredEvent;

@Component
public class SessionLifecycleListener {

    @Async("sessionEventExecutor")
    @EventListener
    public void onSessionExpired(SessionExpiredEvent event) {
        // Record metrics or dispatch idempotent work to the right service.
        // Do not log raw session IDs or sensitive session attributes.
    }

    @Async("sessionEventExecutor")
    @EventListener
    public void onSessionDeleted(SessionDeletedEvent event) {
        // Perform business cleanup if needed; operations must be idempotent.
    }
}
```

This is a skeleton example. Import the exact Spring Session event classes and ensure event publication is configured for your repository. If an executor/async setup already exists, reuse it rather than creating unnecessary pools.

### 5.3. Queues must be bounded

An unbounded queue can turn a slow listener into continuous heap growth. An overly tiny queue rejects tasks quickly under bursts. Size capacity from processing time, expected burst, and acceptable delay; measure queue depth and oldest task age.

Choose the rejection policy deliberately:

- For telemetry/metric-only events, you may drop with a counter and alert if loss is acceptable.
- For business processing that requires guaranteed delivery, do not rely on ephemeral Pub/Sub as the sole durable queue; use an outbox, durable queue, or Redis Streams/message broker with proper acknowledgements.
- Do not blindly use `CallerRunsPolicy` on a listener thread: when the queue fills, it can run slow work directly on the event-receiving thread and stall the subscription.

### 5.4. Event handlers must be idempotent

Redis expiration events may arrive late, or handlers may be re-invoked after reconnects/retries. Processing the same event multiple times must not produce harmful duplicate side effects. Use event IDs/correlation, unique constraints, or upsert/idempotent operations.

Do not assume global event ordering across multiple nodes. If business logic depends on ordering, use sequence/version numbers and durable persistence.

### 5.5. JDBC repository and event semantics

Do not assume Redis expiration events and JDBC cleanup share the same mechanism. Redis has Pub/Sub/keyspace notifications; JDBC typically relies on expiry data and cleanup tasks. Exact lifecycle event emission depends on repository/version and the session deletion path. If reliable business events are needed across both repositories, emit events/outbox at the business layer rather than depending on physical cleanup.

## 6. Timeouts: budgeting per layer

### 6.1. Timeout types are not interchangeable

| Timeout | What it protects | Example configuration point |
|---|---|---|
| Connection acquire timeout | Wait time for a free connection in the pool | Hikari `connection-timeout`, Redis pool `max-wait` if pooled |
| Connect timeout | Time to establish TCP/TLS to Redis/database | Redis client, JDBC driver/socket |
| Command/query timeout | Allowed execution time for a Redis command or SQL query | Redis client timeout, JDBC statement/query timeout |
| Transaction timeout | Maximum DB transaction duration | Spring transaction manager/transaction definition |
| Listener task timeout | Allowed callback duration or processing deadline | Executor/task handler/application policy |
| Request deadline | Total request processing time | Servlet container, application, gateway |
| Load balancer/client timeout | Time caller waits for response | Ingress, reverse proxy, client |

A request can time out waiting on the pool before the query even starts; a query timeout does not bound pool acquisition wait. Configure every layer.

### 6.2. Nested timeouts

Design an end-to-end budget. Illustrative example:

```text
Pool acquire          <= 150 ms
Redis command         <= 250 ms
DB query              <= 500 ms
Application deadline  <= 2 s
Gateway timeout       >= 2.5 s
```

These are not universal recommended numbers; substitute your own SLOs and measured latencies. The idea is that downstream calls must fail early enough for the application to return a controlled response before the gateway/client disconnects.

If the gateway timeout is shorter than the request deadline, the client gives up while the server still holds threads and connections doing wasted work. If internal timeouts are too long, hung requests occupy workers and grow queues.

### 6.3. Cleanup and background task timeouts

Cleanup jobs should not hold transactions/connections indefinitely. Set query/transaction timeouts, batch sizes, and run duration caps. If a job does not finish within its interval, record the backlog and enforce overlap prevention.

### 6.4. Retries must not amplify outages

When Redis/JDBC slows down, immediate unbounded retries increase load further. Only retry transient errors, cap attempts, use exponential backoff with jitter, and enforce an overall deadline. Only retry idempotent operations or operations guarded against duplicate execution.

Never retry authentication failures, schema errors, unrecoverable serialization errors, or misconfigurations as if they were temporary network glitches.

## 7. Recognizing saturation

### 7.1. JDBC pool saturation

Signs:

- Active connections stay pinned at `maximumPoolSize`.
- Pending/waiting threads climb.
- Connection acquisition time and timeouts rise.
- DB query latency, lock waits, or I/O rise.
- HTTP request p95/p99 spikes even while application CPU remains low.

Distinguish pool saturation from database saturation. If active pool count is high because transactions hold connections too long, enlarging the pool may send even more concurrent queries to the database and worsen things. Inspect slow queries, locks, transaction durations, and connection leaks before raising pool size.

### 7.2. Redis saturation

Monitor:

- Command latency and timeout rates.
- `connected_clients`, `blocked_clients`, and rejected connections.
- CPU, network throughput, memory, evictions, and replication lag.
- Reconnect counts and connection acquisition waits if pooled.
- Redis slow log/latency monitor per operational policy.

If Redis CPU is high, enlarging a connection pool will not make Redis faster. Look for expensive commands, oversized keys, improper scans, hot keys, large session payloads, or request patterns causing excessive round trips.

### 7.3. Listener saturation

Signs include rising listener callback duration, executor active threads hitting max, continuously growing queue depth, rejected tasks, event lag, or repeated reconnects. If messages arrive but handlers are slow, adding listener threads only helps if downstream still has capacity.

If a listener handler calls JDBC and the JDBC pool is already full, adding listener threads can simply pile more tasks onto DB waits. Bound listener concurrency to downstream capacity.

### 7.4. HTTP saturation caused by dependencies

Request threads can be blocked waiting on connections or commands. When many requests wait simultaneously, the HTTP worker pool exhausts even at low CPU. Inspect thread dumps, request queues, dependency wait times, and per-layer timeouts.

## 8. Methodical pool and executor sizing

### 8.1. Start from dependency budgets

For JDBC, check max connections with your DBA, accounting for other workloads and reserves for admin/replication. For Redis, check `maxclients`, connection usage from other services, memory/CPU headroom, and managed-service limits.

Allocate the cluster-wide budget first, then divide by maximum instance count. Never set every node's maximum pool to the database's entire capacity.

### 8.2. Measure resource hold times

Measure:

- Connection acquire wait.
- Connection hold duration.
- Query/command duration.
- Transaction duration.
- Listener queue wait and callback duration.

If acquire wait is high while hold duration is short, the pool may be too small or bursts too steep. If hold duration is high, look for long transactions, slow queries, or code holding connections during other work.

### 8.3. Scale incrementally and inspect the throughput curve

Run load tests across multiple concurrency levels and pool sizes. Record throughput, p95/p99, error rate, DB/Redis CPU, queue depth, and connection waits. Once enlarging the pool stops improving throughput while latency/DB load increases, you have passed the optimal zone.

Do not optimize solely for peak throughput. Pick a concurrency level that keeps latency within SLO and preserves headroom when a node or dependency degrades.

### 8.4. Reserve capacity for critical tasks

If cleanup or listeners share the same JDBC pool as requests, request bursts can consume every connection and starve cleanup/event handling. You can use a separate pool for background work if the database budget allows; otherwise, cap background concurrency and run duration so they do not compete for all request resources.

Do not duplicate pools without counting total database connections. Separate pools only partition contention within the application; they do not create extra database capacity.

## 9. Configuring bounded listener executors

### 9.1. Size queue capacity by latency

Suppose a listener averages 20 ms per event and the executor has 4 workers. Theoretical capacity is roughly 200 events/second with no downstream wait. A queue of 1,000 events could represent several seconds of backlog; if events must be processed within 1 second, that queue is too large.

Evaluate queue capacity by maximum acceptable wait time, not count alone. The metric `oldest queued task age` is often more useful than raw queue depth.

### 9.2. Separate work types

Do not share one general-purpose executor across:

- Fast listener callbacks.
- Remote service calls.
- Database write tasks.
- Cleanup batches.

When workloads have different profiles, separate executors or use distinct queues/brokers with matched concurrency. Avoid spawning too many small unmonitored executors.

### 9.3. Graceful shutdown

During deployment or shutdown:

1. Stop accepting new requests via readiness/draining.
2. Allow in-flight requests to finish within a deadline.
3. Stop accepting new events or close listeners in proper order.
4. Wait for active tasks within a configured timeout.
5. Account for remaining queued tasks per semantics: drop expendable telemetry tasks, or move critical work to a durable queue/outbox.
6. Close Redis/JDBC resources.

Never assume an in-memory queue survives `kill -9`. Work requiring delivery guarantees must be persisted durably before acknowledging/marking completion.

## 10. Metrics and tracing to monitor

### 10.1. JDBC/DataSource

Useful metrics:

- Active, idle, maximum, and minimum connections.
- Pending/waiting threads.
- Connection acquire duration and timeout count.
- Connection usage/hold duration.
- Query duration, transaction duration, and slow query count.
- Database lock waits, CPU, IOPS, and total connection count.

Spring Boot Actuator/Micrometer can expose pool metrics when instrumentation is enabled. Metric names depend on the pool and version; inspect `/actuator/metrics` or Prometheus scrapes in test environments. Do not expose sensitive metrics endpoints publicly on the Internet.

### 10.2. Redis

Monitor command latency, command rate, connected clients, blocked clients, reconnects, timeouts, memory, evictions, CPU, network, and replication/failover. With Spring Data Redis, add client-side metrics such as command duration and connection errors where instrumentation supports them.

### 10.3. Listeners

Monitor:

- Events received by type.
- Event-to-handler-start lag.
- Handler duration.
- Executor active count, queue depth, oldest task age.
- Rejected tasks and exception counts.
- Subscription connection state and reconnect count.
- Skipped or deduplicated event counts.

Do not put session IDs, usernames, or sensitive payloads in metric labels. Use event type, outcome, application, environment, and node.

### 10.4. Requests and correlation

Propagate correlation/request IDs across the gateway, application, and dependency logs. When a request slows down, you need to tell whether it waited on a pool, waited on a query, or waited on a listener side effect. Distributed tracing helps separate application time from dependency time.

Do not log cookies or raw session IDs for correlation. Use trace IDs/request IDs and a masked technical identifier if truly required.

## 11. Load and saturation test scenarios

### 11.1. Baseline

Measure the system under normal load: throughput, p50/p95/p99, error rate, pool active/idle, acquire wait, Redis command latency, DB query latency, listener queue, and event lag. Record instance count and pool settings.

### 11.2. Burst session reads/writes

Ramp up requests that read/write sessions. Check repository latency, serialization time, and connection metrics. Test small and large session payloads to observe effects on network and write duration.

### 11.3. JDBC pool exhaustion

In an isolated test environment, lower `maximum-pool-size` or create transactions that hold connections in a controlled manner. Verify requests wait up to `connectionTimeout`, fail cleanly, and the pool recovers once connections are released. Never run exhaustion tests against a shared production database.

### 11.4. Redis latency and reconnect

Simulate latency or brief Redis outages in a test environment. Verify connect/command timeouts, retry budgets, error handling, and recovery. Never silently fall back to local in-memory sessions, as that diverges state across nodes.

### 11.5. Listener bursts and slow downstream

Emit a burst of session expiration/deletion events while slowing the handler deliberately, and observe queue depth, oldest task age, rejections, and event lag. Verify listener threads are not blocked by long DB/HTTP work and that the system enforces its policy for backlogged events.

### 11.6. Cleanup contending with requests

For JDBC, generate many expired sessions so cleanup has substantial work. Measure cleanup duration, rows deleted, DB locks, pool waits, and request latency. Tune cron/batch/concurrency so cleanup does not monopolize the pool.

### 11.7. Scale-out

Increase instance count while holding per-node pool size fixed. Verify total connections stay within budget. Test rolling deploys and shutdown while listener queues are non-empty; confirm tasks complete or follow the durability policy.

## 12. Common troubleshooting

| Symptom | Possible cause | Remediation |
|---|---|---|
| Hikari active always equals maximum | Pool too small, long transactions, slow queries, or connection leaks | Check acquire/hold duration, slow queries, and transaction boundaries |
| Pending threads rise while DB CPU is low | Connections held too long or poor pool/lock sizing | Find transactions waiting on locks, network calls inside transactions, and leaks |
| Enlarging pool slows the DB further | Database already saturated on CPU/IO/locks | Lower concurrency, tune queries, and enforce cluster-wide budgets |
| Redis connections climb unexpectedly | Multiple factories/containers, misconfigured pool, or reconnect loops | Inspect client topology, listener containers, and connection lifecycles |
| Redis timeouts despite low CPU | Network, connection wait, proxy, or misconfigured timeouts | Separate connect, acquire, and command timeouts |
| `SessionExpiredEvent` not arriving | Keyspace notifications or listener subscription misconfigured | Check Redis event flags, listener state, and reconnects |
| Listener queue grows continuously | Slow handler or saturated downstream | Cap concurrency, separate executors, and optimize handler |
| Events lost on restart | Relying on Pub/Sub or in-memory queues for durable work | Use an outbox or durable message broker |
| Listener thread blocked | Handler runs long synchronous DB/HTTP calls | Offload to a bounded executor with queue limits |
| Cleanup slows down requests | Job runs too often or batch size is too large | Adjust cadence/batch size and cap background resource use |
| Gateway times out before application | Misaligned nested timeout budgets | Align dependency/request deadlines to SLOs with headroom |
| Retries worsen the outage | Unbounded retries or missing jitter | Cap attempts, add backoff, enforce deadlines, and ensure idempotency |
| Shutdown drops events | In-memory-only queue or shutdown lacks draining | Use durable queues/outbox and graceful lifecycle handling |

## 13. Workflow for diagnosing a slow session request

1. Identify the request ID, handling node, and time window where p95/p99 climbed.
2. Check whether the request thread was waiting on a connection.
3. For JDBC, inspect Hikari active/pending/acquire wait, transaction duration, DB locks, and slow queries.
4. For Redis, distinguish connection/reconnect delays, command latency, Redis CPU/network, and client timeouts.
5. Inspect session payload size, attribute count, and repository read/write counts.
6. If the request awaits side effects/events, check listener executor queue and handler duration; avoid running listener business logic synchronously on the request path.
7. Compare total pool capacity across all instances against dependency limits.
8. Check retries, timeouts, and gateway deadlines for cumulative wait times.
9. Change one variable at a time and re-run load tests.
10. Record throughput, latency, errors, and headroom to confirm the bottleneck is resolved.

## 14. Operational checklist

- [ ] Size pools based on maximum instance count and Redis/JDBC connection budgets.
- [ ] Separate JDBC pools, Redis command connections, Pub/Sub connections, and listener executors.
- [ ] Measure connection acquire wait and hold duration, not just connection counts.
- [ ] Set distinct connect, acquire, command/query, transaction, and request timeouts.
- [ ] Keep transactions short and avoid external calls while holding DB connections.
- [ ] Configure listener executors with bounded queues and concurrency matched to downstream capacity.
- [ ] Make listener handlers idempotent, fast, and free of logged session credentials.
- [ ] Never use Pub/Sub or in-memory queues for work requiring guaranteed delivery.
- [ ] Monitor listener lag, queue depth, rejected tasks, and subscription reconnects.
- [ ] Monitor Redis/JDBC saturation alongside p95/p99 and HTTP thread utilization.
- [ ] Test pool exhaustion, Redis latency, listener bursts, cleanup contention, and scale-out.
- [ ] Implement graceful shutdown and policies for remaining queued tasks.

Connection pools, listener threads, timeouts, and saturation form a tightly coupled system. Plan capacity at cluster scale, measure wait and hold durations, align timeouts to a unified budget, and bound listener queues. When saturation occurs, pinpoint exactly where work is waiting before growing pools; adding application concurrency cannot create extra capacity in an already saturated Redis or database.

## References

- [Spring Session — Redis Configuration](https://docs.spring.io/spring-session/reference/configuration/redis.html)
- [Spring Session — JDBC Configuration](https://docs.spring.io/spring-session/reference/configuration/jdbc.html)
- [Spring Data Redis — Redis Connection](https://docs.spring.io/spring-data/redis/reference/redis/connection-modes.html)
- [Spring Data Redis — Pub/Sub](https://docs.spring.io/spring-data/redis/reference/redis/pubsub.html)
- [Spring Framework — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html)
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [HikariCP — Configuration](https://github.com/brettwooldridge/HikariCP)
- [Redis — Client handling](https://redis.io/docs/latest/develop/reference/clients/)
