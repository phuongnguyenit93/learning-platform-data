# Graceful Application Shutdown and Session Closing in Spring Data Cassandra

When a **Spring Data Cassandra** application receives a shutdown signal, work does not end the instant the HTTP server stops accepting new connections. The application may still be writing data via `CassandraRepository`, reading multiple pages via `CassandraTemplate`, executing CQL via `CqlSession`, or processing queue messages. Closing the Cassandra session before these tasks finish can cause in-flight requests to fail, leave work half-done, and render write outcomes **indeterminate** from the application's perspective.

This lesson belongs to the **Observability and Operations** section and focuses on **graceful shutdown**, resource-closing order, Cassandra Java Driver lifecycle management, and how to test and monitor shutdown. Examples use Spring Boot 3.x, Spring Data Cassandra, and Cassandra Java Driver 4.x; verify exact API/configuration names against your project's actual versions.

## 1. Goals of a Safe Shutdown

During a new deployment, scale-down, or `SIGTERM`, a clean shutdown should meet these goals:

1. **Stop accepting new work:** new HTTP requests, messages, scheduled triggers, and background writes must stop entering the stopping instance.
2. **Give accepted work a chance to finish:** in-flight requests using Cassandra are drained within a bounded time window.
3. **Preserve recoverability:** incomplete operations must have mechanisms to resume or reconcile; never assume rollback merely because of a timeout.
4. **Close shared resources last:** close `CqlSession` only after components using it have stopped or transitioned to controlled error paths.
5. **Exit within the time budget:** the process exits before the deployment platform's forced-kill deadline.
6. **Leave observable signals:** logs, metrics, and traces record that the instance entered draining state, how many tasks remained, and why it exited.

Core mindset: **graceful shutdown is a multi-step process, not a single `session.close()` call**. Closing the driver properly is the final step of a chain of decisions around requests, messages, and data.

```mermaid
flowchart TD
    A[SIGTERM or Spring Context close request] --> B[Mark instance unready for traffic]
    B --> C[Stop accepting new HTTP requests and messages / schedules]
    C --> D[Drain in-flight work within deadline]
    D --> E{Completed within deadline?}
    E -->|Yes| F[Release workers, subscriptions, and dependencies]
    E -->|No| G[Record unfinished work for retry / reconciliation]
    G --> F
    F --> H[Spring closes CqlSession]
    H --> I[Process exits]
```

The diagram illustrates the **desired ordering**. Spring Boot supports graceful HTTP shutdown and bean lifecycle hooks, yet a Kafka listener, custom scheduler, or bespoke worker may need its own shutdown hook to complete all steps.

## 2. What Happens When a Cassandra Session Closes?

The Cassandra Java Driver's `CqlSession` is a long-lived resource managing cluster metadata, connection pools, request routing, statement execution, and internal resources. Spring Data Cassandra uses this session as the foundation for repositories and templates.

- `session.close()` closes the session and waits for shutdown to complete per driver behavior; afterward, no new requests may be sent through the session.
- `session.closeAsync()` offers asynchronous closing, useful when the application manages the lifecycle manually and needs to coordinate shutdown completion.
- Closing a session **does not roll back** requests already sent to Cassandra; a request may have already written data even if the client never received the ACK.
- Closing a session **does not automatically drain all business work**. If a reactive pipeline, HTTP handler, or message consumer still references the session, it will error when attempting to use the closed resource.

Never create a new `CqlSession` per request and never call `close()` inside repository/service methods after each query. The driver designs sessions to be shared so connections are reused; losing a Cassandra node is also not a reason to close and recreate the session after every exception.

### Who Owns the Session and Who Is Responsible for Closing It?

| How the session is created | Lifecycle owner | Proper closing approach |
|---|---|---|
| Spring Boot auto-configures `CqlSession` from `spring.cassandra.*` | Spring `ApplicationContext` | Let Spring manage and close it on context shutdown. |
| Application declares a singleton `@Bean` returning `CqlSession` | Spring `ApplicationContext` | Declare an explicit destroy callback, e.g., `@Bean(destroyMethod = "close")`. |
| Standalone code calls `CqlSession.builder().build()` outside Spring | The code creating the session | Use `try-with-resources` or close in `finally` at application lifecycle end. |
| A component only **injects** `CqlSession`, `CassandraTemplate`, or a repository | The component is a consumer, not the owner | Never close the session inside a request handler or listener. |

Spring often infers `close`/`shutdown` destroy methods for eligible beans, yet explicitly declaring `destroyMethod = "close"` when **manually defining a session bean** makes intent clear. When using Spring Boot auto-configuration, **do not manually create an extra session just to implement shutdown**.

## 3. Enabling Graceful Shutdown in Spring Boot

Example configuration for a Spring Boot application:

```yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 40s
  cassandra:
    contact-points: 127.0.0.1:9042
    local-datacenter: datacenter1
    keyspace-name: app_keyspace

management:
  endpoint:
    health:
      probes:
        enabled: true
```

In this configuration:

- `server.shutdown=graceful` tells the embedded web server to stop accepting new requests using its server-specific mechanism and allow active requests time to finish. Exact connection/request rejection behavior depends on Tomcat, Jetty, Undertow, or Reactor Netty.
- `spring.lifecycle.timeout-per-shutdown-phase` is the time Spring grants **per shutdown lifecycle phase**, not a guarantee the entire process exits in exactly 40 seconds.
- Actuator health probes let the deployment environment observe **readiness**; check endpoint exposure and access policies before using in production.
- `spring.cassandra.*` shows an example Cassandra configuration; replace contact points, datacenter, and keyspace per environment. Retrieve secrets and security configs from secure configuration stores rather than hardcoding them in docs or source code.

**Important limitation:** web server graceful shutdown primarily handles traffic arriving through that HTTP server. It does not automatically stop Kafka listeners from polling, keep `@Scheduled` from firing new tasks, wait out custom `ExecutorService` tasks, or finish a long-running `Flux`.

### Ordering Readiness and New Requests

When preparing to stop an instance behind a load balancer / Kubernetes:

1. Transition the instance to **unready for new requests** or initiate a shutdown sequence recognized by the orchestrator.
2. Give load balancers time to update endpoints; account for propagation delay and existing open connections.
3. Stop accepting new work from sources outside the HTTP load balancer, such as message brokers or schedulers.
4. Wait for accepted requests and tasks to complete within the allowed window.
5. Close the session and exit the process.

Spring Boot provides availability states and readiness probes. If you need to actively switch state inside the application, publish an `AvailabilityChangeEvent` with `ReadinessState.REFUSING_TRAFFIC`. Changing readiness **does not instantaneously halt** in-flight incoming requests already on the wire; you still need draining when the context actually stops.

## 4. Shutdown Order Between Workers and the Cassandra Session

An error-prone order:

```text
SIGTERM
  ├─ session.close()
  ├─ worker continues calling repository.save(...)
  └─ requests fail because session is closed; outcomes may be indeterminate
```

Desired order:

```text
SIGTERM
  ├─ reject new work / stop polling and scheduling
  ├─ drain active requests, async tasks, and ongoing writes
  ├─ record indeterminate tasks for retry/reconciliation
  ├─ release workers and components using the session
  └─ close CqlSession once via Spring ApplicationContext
```

### 4.1. Using Spring Bean Lifecycles

With Spring Boot auto-configuring `CqlSession`, a service typically just uses constructor injection:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import org.springframework.stereotype.Service;

@Service
public class OrderLookupService {
    private final CqlSession session;

    public OrderLookupService(CqlSession session) {
        this.session = session;
    }

    // Use the session while the application is active; do not call close() in this method.
}
```

Spring understands dependency relationships between beans consuming `CqlSession` and the session bean; it normally destroys dependent components before destroying the dependency. When a component owns asynchronous workers or externally created resources, **do not rely solely on dependency injection to assume all tasks finished**. The component must actively stop accepting work and await completion in its lifecycle hook.

If there is a specific reason to declare a manual session bean instead of auto-configuration:

```java
import java.net.InetSocketAddress;

import com.datastax.oss.driver.api.core.CqlSession;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class CassandraSessionConfig {
    @Bean(destroyMethod = "close")
    CqlSession cqlSession() {
        return CqlSession.builder()
            .addContactPoint(new InetSocketAddress("127.0.0.1", 9042))
            .withLocalDatacenter("datacenter1")
            .withKeyspace("app_keyspace")
            .build();
    }
}
```

This is an **alternative way to define the session**, not an extra bean running alongside existing auto-configuration. Supply appropriate environment settings and credentials. For a Spring-owned bean, avoid calling `close()` again inside another service's `@PreDestroy`.

### 4.2. Example: Stopping a Synchronous CQL Write Worker

Suppose the application creates its own pool to process write tasks. The example below shows how to reject new submissions, drain tasks already in the pool, and let Spring close the session **after** the dependent component. This example covers **synchronous tasks in an executor**; if code invokes `executeAsync()` and returns immediately, you must track the driver futures themselves rather than merely waiting for the executor to empty.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import jakarta.annotation.PreDestroy;
import org.springframework.stereotype.Component;

@Component
public class CassandraWriteWorker {
    private final CqlSession session;
    private final ExecutorService workers = Executors.newFixedThreadPool(4);
    private final AtomicBoolean accepting = new AtomicBoolean(true);

    public CassandraWriteWorker(CqlSession session) {
        this.session = session;
    }

    public CompletableFuture<Void> submit(BoundStatement statement) {
        if (!accepting.get()) {
            return CompletableFuture.failedFuture(
                new RejectedExecutionException("Instance is draining"));
        }
        try {
            return CompletableFuture.runAsync(
                () -> session.execute(statement), workers);
        } catch (RejectedExecutionException ex) {
            // Race when shutdown begins between flag check and enqueue.
            return CompletableFuture.failedFuture(ex);
        }
    }

    @PreDestroy
    public void stop() {
        accepting.set(false);
        workers.shutdown(); // Reject new tasks; let already accepted tasks continue.
        try {
            if (!workers.awaitTermination(20, TimeUnit.SECONDS)) {
                // Track and reconcile unfinished tasks according to business rules.
                workers.shutdownNow();
            }
        } catch (InterruptedException ex) {
            workers.shutdownNow();
            Thread.currentThread().interrupt();
        }
        // Do not close session: Spring manages the injected resource.
    }
}
```

**Caveat for this example:** `shutdownNow()` only interrupts running tasks and returns unstarted tasks; it does not guarantee CQL was canceled on the server or work was durably persisted. To survive crashes or forced kills, worker inputs need a replayable source (such as a message broker with proper acks) or a state table/idempotency key to resume processing. An in-memory-only queue can lose work when the process is killed. If tasks remain running past the drain deadline, never report all of them as succeeded.

### 4.3. Coordinating Multi-Phase Shutdown

Spring provides `SmartLifecycle` with `start()`, `stop(Runnable callback)`, `isRunning()`, and `getPhase()`. Beans with higher phase values are typically stopped **before** beans with lower phase values; beans sharing the same phase may stop concurrently. When implementing asynchronous shutdown, invoke `callback.run()` after the bean finishes its shutdown duties, otherwise the coordinator waits until the phase timeout expires.

You can structure shutdown as:

| Component | Action during shutdown | Notes |
|---|---|---|
| HTTP server | Stop accepting new requests; wait for in-flight requests | Use Spring Boot graceful shutdown. |
| Listeners / schedulers | Stop polling; stop issuing new work | Use Kafka/Rabbit/Scheduler lifecycles, not just closing the session. |
| Workers using Cassandra | Reject new enqueues; drain tasks/futures | Finish before session closes; enforce deadlines and error handling. |
| `CqlSession` | Release connection pools and driver resources | Handled by Spring destroy callback or explicit owner. |

Do not hardcode a "magic" phase number assuming it always matches the web server's phase across every Spring Boot version. Verify actual shutdown ordering via logs in integration tests, since messaging libraries and web servers manage their own lifecycles.

## 5. Reactive, Paging, and Asynchronous Tasks During Shutdown

### 5.1. Reactive Cassandra

With `ReactiveCassandraTemplate` or `ReactiveCassandraRepository`, constructing a `Mono` / `Flux` usually **does not execute the query** until subscription occurs. An active reactive request may perform multiple CQL fetches, page transitions, or chained writes.

- Stop accepting **new subscriptions** from traffic sources that stopped serving.
- Track **active subscriptions** and grant time to finish, or cancel them per a designed policy.
- Never assume `cancel()` or `timeout()` rolls back an already-dispatched Cassandra command.
- When retrying with Reactor, keep request keys constant and retry only idempotent operations; a write that lost its response may have succeeded.
- To count active operations, track from subscription start until terminal signal/cancel (e.g., via `doFinally`), not just publisher creation time.

### 5.2. Multi-Page Paging

An export task may traverse hundreds of CQL pages. If shutting down mid-way:

1. Stop fetching new pages once the drain deadline expires.
2. Save an appropriate checkpoint if the workflow supports resuming; never treat paging state as a forever-valid token.
3. Do not close the session while in-flight page futures are still treated as "must-complete".
4. Record export progress so reruns neither duplicate nor drop records.

Cassandra paging state is tied to the query and execution context; resuming after restart must account for compatibility, access control, and concurrent data changes. For long-running jobs, checkpointing by clustering key or business watermark is often safer than relying on opaque tokens.

### 5.3. Message Consumers and Schedulers

For message consumers, clearly define what counts as "completed": Cassandra write finished, offset/ack committed, or downstream result published. Acking before durable persistence risks losing work on shutdown. Writing successfully while losing the ack causes broker redelivery, so handlers must tolerate **at-least-once delivery** via idempotency keys.

For `@Scheduled`, custom executors, or `@Async`, never assume they stopped simply because the HTTP server stopped accepting requests. Configure shutdown/await-termination settings on Spring-managed executors and shut down custom executors in their own bean lifecycles.

## 6. Indeterminate Write Outcomes and Their Meaning in Shutdown

A common scenario:

```mermaid
sequenceDiagram
    participant L as Load balancer
    participant A as Spring application
    participant D as Cassandra Driver
    participant C as Cassandra coordinator
    L->>A: POST create order, requestId=R1
    A->>D: INSERT with requestId R1
    D->>C: CQL write
    C-->>D: Response in transit
    Note over A,D: Shutdown starts or network drops
    D--xA: Timeout / lost response
    A-->>L: Unable to confirm outcome
    Note over A,C: Cannot conclude Cassandra rolled back
```

In distributed Cassandra, the coordinator may have already received enough ACKs for the requested consistency level while the response never reached the client in time. Therefore:

- **Record `UNKNOWN` outcomes:** timeouts, disconnects, or process kills do not mean the write did not happen.
- **Use a fixed request ID:** retries after restart must not mint new order IDs or duplicate side effects.
- **Reconcile by partition key:** verify state with a targeted primary-key query, not a full table scan.
- **Avoid blind retries:** counter increments, billing calls, or writes regenerating keys on every attempt can double effects.
- **Do not misuse LWT/batches:** LWT `IF NOT EXISTS` helps claim the same key; logged batches have their own rules and do not create cross-system transactions.

**Closing the session never replaces business recovery workflows after failures.** That is why a resilient application both drains cleanly and accepts that forced kills or unexpected network drops will always happen.

## 7. Designing a Shutdown Time Budget

In containers/Kubernetes, processes typically get a **grace period** after a stop signal before forced termination. Application shutdown duration must fit inside that budget, leaving margin for load-balancer endpoint removal lag and resource cleanup.

Example **reference budget** (not a universal default for every system):

| Item | Planned budget share |
|---|---:|
| Signal readiness / drain traffic from endpoint | 10 seconds |
| Drain active HTTP and Cassandra tasks | 40 seconds |
| Stop workers, close session, and release other resources | 20 seconds |
| Safety buffer before forced kill | 10 seconds |
| **Total** | **80 seconds** |

With a budget like this, ensure the platform's termination deadline **exceeds the planned total** (e.g., 90 seconds). Spring lifecycle phases may execute sequentially or concurrently depending on configuration; `timeout-per-shutdown-phase` does not automatically cap total time. Additionally, `preStop` hooks and orchestrator readiness transitions consume part of the grace period.

Measure **p99 request/job duration** to pick drain limits. If a valid job takes several minutes, a shutdown allowing only tens of seconds will always interrupt it. The right fix is splitting long jobs with checkpoints and resumability, or allocating a suitable budget if the platform permits.

### When the Shutdown Timeout Is Exceeded

A sound fallback sequence:

1. Never reopen work intake just to "try finishing in time".
2. Log active task counts and unfinished task types while avoiding sensitive data in logs.
3. Stop launching new attempts; hand off indeterminate work to durable retry/reconciliation mechanisms.
4. Let lifecycle callbacks finish in a controlled state; handle exceptions and thread interruptions cleanly.
5. Allow the orchestrator to complete remaining termination per policy, and monitor the next startup.

Never set infinite timeouts that hang an instance forever when Cassandra is unreachable. At the same time, never declare business completion right after calling `shutdownNow()`.

## 8. Observability: What Must Be Visible During Shutdown?

### 8.1. Structured Logs Aligned with Lifecycle Milestones

Events to emit:

```text
shutdown.start         reason=SIGTERM instance=app-7
readiness.draining     accepting_requests=false
consumer.pause         source=order-queue
drain.progress         in_flight=23 remaining_budget_ms=18000
drain.complete         in_flight=0 duration_ms=12400
cassandra.session.close.start
cassandra.session.close.complete duration_ms=730
shutdown.complete      duration_ms=13700
```

These are **illustrative application-emitted event names**, not logs automatically guaranteed by Spring Boot/the driver. Share `instance_id`, `trace_id` (where appropriate), and deadline info across components to trace shutdown ordering. Never log passwords, credentials, full statements with sensitive data, or paging tokens.

### 8.2. Metrics to Track

| Suggested metric | Meaning | Anomaly signal |
|---|---|---|
| `app.shutdown.duration` | Total time from stop signal to process exit | Approaches grace period ceiling. |
| `app.shutdown.inflight` | Remaining active tasks/HTTP requests | Fails to drop after stopping new intake. |
| `app.shutdown.unfinished` | Tasks not confirmed completed | Spikes after deploy; requires reconciliation. |
| `app.cassandra.session.close.duration` | Time driver takes to release resources | Deviates sharply from baseline. |
| `app.cassandra.request.timeout` | Timeouts during draining | Spikes on premature close or cluster overload. |
| `app.consumer.replayed` | Messages redelivered after restart | Abnormally high or causing duplicate effects. |
| Readiness state | Whether instance still accepts traffic | Still receiving routed requests while draining. |

Names prefixed with `app.` are **suggested custom metric names**. When enabling Micrometer / driver metrics, use the exact names emitted by your library version and configure bounded tags; never put `orderId`, `requestId`, raw partition keys, or full CQL into metric labels due to high cardinality.

### 8.3. Readiness and Liveness Serve Distinct Purposes

- **Readiness** reflects whether the instance can accept new work. Draining instances should report unready.
- **Liveness** indicates whether the process must restart to recover. Never couple liveness directly to second-by-second Cassandra availability: a transient Cassandra blip could restart every pod simultaneously, worsening the outage.

If exposing `/actuator/health/readiness`, verify actual probe behavior, group configuration, and access restrictions before wiring orchestrator probes.

## 9. Testing Graceful Shutdown Against Real Cassandra

Unit tests on `@PreDestroy` can confirm a worker stops accepting submissions, yet they do not prove the Cassandra driver finishes requests cleanly with real connection pools and nodes. Therefore, run **integration tests against real Cassandra** (e.g., Testcontainers for functional checks) and staging tests resembling production for draining, load balancers, and `SIGTERM`.

### Test Scenario Matrix

| Scenario | What to verify |
|---|---|
| Idle, zero requests | Session closes exactly once, process exits, all milestone logs appear. |
| Active HTTP request reading Cassandra | Request gets a chance to finish within grace period; session is not closed mid-request. |
| Multiple concurrent write requests | Instance rejects new work; in-flight drops to 0 or remaining tasks are flagged unfinished on schedule. |
| Background worker with queued tasks | Worker accepts no new tasks; accepted tasks drain or preserve clear checkpoints/retries. |
| Message written to Cassandra before ack | Redelivery after restart works cleanly; idempotency prevents duplicate side effects. |
| Active reactive stream or multi-page fetch | Stops fetching endlessly past deadline; cancel/timeout is not treated as rollback. |
| Slow or disconnected Cassandra node during drain | Does not hang forever; logs timeouts/unknown outcomes and triggers reconciliation. |
| Duplicate shutdown signals | Cleanup is idempotent; no exceptions from double-closing or rerun callbacks. |
| Forced kill before grace period ends | Accepted work is not treated as "succeeded"; broker/checkpoints/request keys recover it. |

### Staging Environment Test Procedure

1. Start Spring Boot connected to Cassandra and seed representative data via repositories/templates/CQL.
2. Generate mixed load: short requests, multi-page reads, and intentionally slow or held writes.
3. Trigger instance shutdown matching production deployment (`SIGTERM` / scale down) while requests are active.
4. Observe readiness transitions, in-flight counts, worker vs. `CqlSession` close log order, request outcomes, and process exit time.
5. Start a replacement instance, reconcile unacknowledged requests using **fixed request IDs**, and verify zero lost or duplicate data.
6. Repeat under slow Cassandra, single-node loss (if multi-node cluster available), and exhausted shutdown budgets.

**Pass criteria:** no unbounded intake while draining; remaining tasks complete or remain recoverable; session is closed by its true owner; process exits within budget; metrics/logs clearly reconstruct how the shutdown unfolded.

## 10. Common Pitfalls

**"Calling `session.close()` early to free connections and waiting for tasks afterward."** Active tasks will lose their underlying transport. Stop intake, drain, and release tasks before closing the session.

**"Setting `server.shutdown=graceful` automatically stops Kafka/`@Scheduled`/`@Async`."** HTTP graceful shutdown does not govern every worker lifecycle; inspect configuration and lifecycle hooks for each source.

**"Client `timeout()` or cancellation means Cassandra canceled the write."** Replicas may already have applied the write. Preserve idempotency keys and reconcile indeterminate outcomes.

**"Using `try (CqlSession session = ...)` per request is safer."** That churns connection pools continuously, raising latency and error rates. Sessions are shared application-lifecycle resources.

**"Waiting for the executor to empty means all async Cassandra requests finished."** If tasks call `executeAsync()` and return immediately, driver futures may still be active. Track driver futures or reactive subscriptions directly.

**"Closing the session automatically commits all prior commands."** Cassandra has no global flush/commit meaning "closing the client completes all business state". Each statement has its own outcome and consistency level.

**"Setting a huge shutdown timeout prevents any data loss."** Processes can still be killed, hosts can fail, and networks can drop. Data and workflows must be designed to survive restarts.

## 11. Pre-Deployment Operations Checklist

- [ ] A single shared `CqlSession` is scoped to the `ApplicationContext` with a clearly defined close owner.
- [ ] Graceful shutdown is enabled for the HTTP server and readiness transitions cleanly during draining.
- [ ] All listeners, schedulers, executors, and reactive workflows have procedures to stop accepting new work.
- [ ] Tracking covers **in-flight requests, futures, and subscriptions**, not merely submitted task counts.
- [ ] Workers stop/drain before the `CqlSession` bean is destroyed; ordering is verified in logs/tests.
- [ ] Shutdown budget aligns with the platform grace period, including safety margins and hard bounds.
- [ ] On timeout or forced kill, requests carry idempotency keys, checkpoints, broker redelivery, or reconciliation hooks.
- [ ] Blind retries are disabled for side-effecting writes, counters, or operations minting new keys per attempt.
- [ ] Logs capture start/drain/close/complete milestones; metrics track duration, in-flight, unfinished, and errors.
- [ ] Liveness/readiness reflect their distinct roles without triggering mass restarts on transient Cassandra blips.
- [ ] Tested across idle, in-flight HTTP, messaging, reactive streams, slow Cassandra, `SIGTERM`, and forced kills.
- [ ] Clear handling exists for tasks still unfinished when the drain deadline expires.

**Key takeaway:** In a **Spring Data Cassandra** application, the safe shutdown sequence is **stop intake → drain or record in-flight work → stop Cassandra-using components → close `CqlSession` → exit process**. Spring-managed sessions should close through Spring's lifecycle; business correctness across shutdowns, timeouts, and node failures still depends on idempotency, consistency levels, and reconciliation over a distributed data model.
