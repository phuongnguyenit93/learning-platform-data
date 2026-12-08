# Graceful Shutdown and Application Termination Deadlines

When a **Spring Boot application running embedded Apache Tomcat** is redeployed, an autoscaler scales down replicas, a server enters maintenance, or a container receives a termination signal, the JVM process should not be halted mid-flight while a request is writing data. On the other hand, waiting indefinitely until every connection closes on its own could let a multi-hour WebSocket connection or a hung background task prevent the application from ever exiting. **Graceful shutdown** coordinates the transition window from active serving to refusing new work, finishing or safely handing off in-flight work, releasing resources, and exiting within a bounded time limit.

This lesson belongs to the **Spring Boot** chapter of module **RUNTIME_SERVLET_CONTAINER_TOMCAT**. Its focus is how Spring Boot controls **embedded Tomcat's** lifecycle in coordination with Connectors, Servlets, requests/responses, WebSockets, thread pools, JNDI or database pools, and deployment environments such as systemd, Docker, and Kubernetes. Similar techniques apply to Spring Boot apps using other web servers, though **connection handling across Tomcat, Jetty, Undertow, and Reactor Netty is not identical**.

In the examples, the application uses a Spring Boot version supporting graceful shutdown configuration (introduced in the Boot 2.3 line) and a Tomcat version compatible with the selected Spring Boot release. Spring Boot 2 typically pairs with Java EE/Servlet namespace `javax`; Spring Boot 3 and matching Jakarta branches use `jakarta`. Never mix Tomcat, Servlet API, or config from mismatched major versions. **Configure shutdown mode explicitly rather than guessing a version's default.**

Lesson objectives:

1. Explain accurately what graceful shutdown **protects** and what it does not guarantee.
2. Trace the path from SIGTERM/JVM shutdown to Spring `ApplicationContext` and the Tomcat Connector.
3. Configure **`server.shutdown`** and **`spring.lifecycle.timeout-per-shutdown-phase`** with accurate semantics.
4. Calculate the shutdown budget across Spring, Kubernetes/systemd, proxies, and background work.
5. Design readiness, traffic draining, and handling for HTTP async, SSE, WebSockets, and background jobs.
6. Test shutdown under load, verify logs/metrics, and build a production incident runbook.

## 1. Graceful Shutdown Is Not Simply Calling `stop()`

Comparing the two termination modes:

| Criterion | Abrupt Stop | Graceful Shutdown |
|---|---|---|
| In-flight requests | May be severed before returning a response | Given a window to finish within the deadline |
| New requests | May still be routed to the node until it disappears | Must stop accepting/routing new requests cleanly |
| Transactions and data writes | May abort in an unsafe state | Needs timeouts, transaction semantics, and retry/idempotency handling |
| Long-lived WebSockets/streams | Connections can drop abruptly | Needs close/reconnect notifications; cannot wait forever |
| Background workers | Can be killed mid-job | Needs policy to pause intake, finish, or hand off |
| Connection pools, thread pools | Kernel cleans up after process death, yet app cannot coordinate | Has opportunity to run lifecycle callbacks and release resources |
| Exit duration | Usually fast yet disruptive | Bounded, followed by a forced-stop policy |

**Graceful shutdown does not automatically provide exactly-once processing**, does not replace database transactions, and does not guarantee every request succeeds. A request may have committed to the database yet the client missed the response before network disconnect; client retries can duplicate writes if operations are not idempotent. Design retry-sensitive endpoints with idempotency keys or equivalent business mechanisms.

### Four Goals to Meet Simultaneously

- **Stop accepting:** stop admitting new work onto the instance preparing to stop.
- **Drain:** give active work time to finish or terminate safely.
- **Release:** close connectors, sessions, executors, database pools, and releasable resources.
- **Bound:** the process must still exit within the infrastructure's **shutdown budget**.

A configuration with a long wait timeout that still allows proxies to route new requests to the node, or fails to stop background job producers, is **not yet a complete graceful shutdown system**.

## 2. Which Events Can Initiate Shutdown?

A Spring Boot application enters shutdown when:

- The process receives **SIGTERM** and the JVM runs registered shutdown hooks.
- A container runtime/Kubernetes requests container stop.
- systemd sends a stop signal on service stop/restart.
- Administrative code explicitly closes Spring `ApplicationContext` via a valid API.
- An orchestration tool initiates a rolling update or scale-down.
- Spring Boot finishes after non-web-server work (CLI/batch model differs).

Cases where **graceful shutdown should not be expected**:

- **SIGKILL**, such as `kill -9`, or a container being OOMKilled.
- Power loss, kernel panic, or hard JVM crash.
- Process forcefully terminated by container runtime/OS after grace period expiry.
- JVM halted directly bypassing shutdown hooks.
- Network partitions preventing a node from receiving timely orchestration decisions.

To recover cleanly from those events, rely additionally on **durable messaging, database transactions, idempotency, lease/visibility timeouts, and health checks**. Never pin all data correctness on a shutdown callback that may never execute.

## 3. Shutdown Flow from Infrastructure to Tomcat and Spring

~~~mermaid
flowchart TD
    X["SIGTERM / ApplicationContext.close()"] --> J["JVM/Spring shutdown lifecycle"]
    J --> S["Spring ApplicationContext begins closing"]
    S --> L["LifecycleProcessor stops SmartLifecycle beans by phase"]
    L --> T["Boot graceful web-server shutdown: Tomcat"]
    T --> N["Connector stops admitting new requests"]
    T --> D["In-flight requests given window to complete"]
    L --> B["Background consumers / schedulers / executors stop"]
    B --> R["Cleanup: clients, data sources, resources"]
    D --> Z["Tomcat stop/destroy, JVM exit"]
    R --> Z
    Z --> O{"Within infra deadline?"}
    O -->|Yes| OK["Normal exit"]
    O -->|No| K["Forced kill; incomplete work needs recovery"]
~~~

The diagram illustrates **responsibilities**, not that every arrow executes strictly sequentially. Spring processes `SmartLifecycle` phase groups, beans in the same phase can stop in parallel, and other cleanups have their own order. In some modes, web server shutdown sits in an early stop phase so requests finish before downstream dependencies close.

**Spring Boot coordinates web-server shutdown, while application code remains responsible for resources it creates.** A self-created `HttpClient`, message consumer, thread pool, or job scheduler does not automatically gain proper drain rules simply because graceful Tomcat is enabled.

### Conceptual Ordering

1. Infrastructure marks the instance ineligible for new traffic or begins draining.
2. Spring Boot/embedded Tomcat begins stopping admission and processing of new requests per version mechanics.
3. Active requests are allowed to continue until completion or timeout.
4. Spring continues stopping lifecycle components; cleanup beans run per lifecycle.
5. The process exits. If not exited before the OS grace period, the OS/runtime can force termination.

In production, **propagation delays across load balancers and Kubernetes endpoints** can let new requests reach a node right after it starts closing. Enabling graceful shutdown inside the JVM alone without a traffic-drain strategy can still produce connection refused/502 errors during rollouts.

## 4. Spring Boot's Two Central Properties

Example `application.yml`:

~~~yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
~~~

Or `application.properties`:

~~~properties
server.shutdown=graceful
spring.lifecycle.timeout-per-shutdown-phase=30s
~~~

| Property | Meaning | What Must Be Understood Correctly |
|---|---|---|
| `server.shutdown` | Selects web server stop mode, e.g., `graceful` or `immediate` per version | Does not automatically coordinate external load balancers or all background workers |
| `spring.lifecycle.timeout-per-shutdown-phase` | Wait duration for **each phase** of `SmartLifecycle` beans during stop | Not a total timeout for the entire JVM/process |

30s is only an example. An endpoint finishing in 1 second rarely needs 30 seconds; a system running 5-minute batches cannot just inflate timeouts and ignore Kubernetes termination deadlines. Choose timeouts from SLOs, p99 latency, workload type, resource dependencies, and external limits.

### "Per Shutdown Phase" Is Easily Misunderstood

If multiple `SmartLifecycle` phase groups must wait, **total Spring shutdown time can exceed 30 seconds** when `timeout-per-shutdown-phase=30s`. Afterward come bean destruction, log flushing, JVM exit, and other steps. Conversely, components invoking callbacks early can finish shorter than the cap.

**Never equate `Kubernetes terminationGracePeriodSeconds = 30` with `Boot timeout = 30s`.** Add room for `preStop`, deregistration, multiple phases, cleanup, and a safety margin.

### Do Not Rely Solely on `@PreDestroy` to Wait for Everything

`@PreDestroy` works well for releasing a specific resource, yet is not a general mechanism for pausing new job intake and waiting on in-flight jobs with deadlines. For components needing coordinated drain, consider **`SmartLifecycle`**, consumer pause controls, and explicit backpressure.

## 5. Illustrative Timeline and Different Types of Timeouts

~~~text
T = 0s      Kubernetes starts terminating Pod / systemd stop
T = 0..5s   preStop and endpoint propagation (if designed)
T = 5s      SIGTERM arrives at JVM
T = 5..30s  Tomcat and SmartLifecycle components drain
T = 30..35s Cleanup and process exit
T = 40s     Example deadline granted by infrastructure
~~~

This timeline is a **design model**, not guaranteed timing for every system. In Kubernetes, `preStop` runs **inside** the termination grace period; EndpointSlice/kube-proxy/ingress propagation delays vary rather than staying fixed at 5 seconds. In systemd, service stop timeouts follow their own semantics and signals.

A conservative budgeting approach:

~~~text
T_termination_budget
  > T_preStop + T_drain_app_max + T_cleanup + T_margin
~~~

If Spring has multiple shutdown phases, use the **actual total bound across phases** rather than a single `timeout-per-shutdown-phase`. When stages run in parallel, do not double-count time; observe the real timeline and take a realistic worst case.

### Request Timeouts Are Not Shutdown Timeouts

- **Server connection timeout** is not a deadline for every Servlet request.
- **JDBC/HTTP client read timeouts** affect how long resources remain held when calling downstream.
- **Transaction timeout** governs the corresponding business/database scope.
- **`spring.lifecycle.timeout-per-shutdown-phase`** is the lifecycle budget per Spring phase.
- **`terminationGracePeriodSeconds`** / **`TimeoutStopSec`** is the external budget granted by the runtime/OS.

A hung 120-second database query can blow past a 30-second drain limit even if all HTTP Connector settings look clean. Design timeouts around **one shared deadline model** instead of arbitrary numbers per layer.

## 6. How Does Tomcat Handle HTTP Requests Once Shutdown Starts?

When Spring Boot orchestrates graceful shutdown for embedded Tomcat, the goal is **stopping new request admission** while letting active requests finish within the granted time. Exact mechanics involve pausing/stopping the Connector and handling active connections; check the actual Tomcat and Spring Boot versions.

Distinguish these items:

| Item | Possible Behavior During Shutdown | How to Verify |
|---|---|---|
| Unopened TCP connection | Cannot connect; client/proxy may get connect refused/timeout | Upstream connect errors, socket state |
| New HTTP request on existing TCP connection | May be rejected/closed depending on protocol and timing | Test HTTP/1.1 keep-alive, HTTP/2 |
| HTTP request already inside Servlet | Given opportunity to return response if done within grace period | Status/body and request ID |
| Request arriving just as Connector pauses | Race between routing, accept, and shutdown | Access logs, proxy retries, 502/503 |
| Async Servlet request | Does not necessarily end when worker thread leaves Servlet method | Async completion/timeout listeners |
| WebSocket/SSE | Lifecycle outlives traditional request-response | Session close, reconnect, streaming timeouts |

Do not assume **every request sent after SIGTERM must return 503**. Depending on Tomcat/proxy and exact timing, clients may see connection reset, EOF, 503, or normal completion. A proper graceful shutdown test observes both **network behavior and business correctness**, not just one HTTP status.

### Keep-Alive and HTTP/2

HTTP/1.1 keep-alive permits multiple requests over one TCP connection; HTTP/2 multiplexes concurrent streams. "Stopping new TCP accepts" does not automatically specify whether **new requests on existing connections** are accepted. That depends on the Connector/protocol handler and how graceful shutdown is implemented in your version. Test real clients using HTTP/1.1, HTTP/2, and proxy termination to confirm the node truly stopped accepting new work.

### Servlet Completion Does Not Equal Transaction Success

A Servlet may have already flushed partial body bytes or committed a database transaction when shutdown starts. If the client loses the connection at the last step, HTTP timeouts cannot tell whether data was written. Design payments, order creation, and email dispatch with idempotency keys, clear transaction boundaries, and post-retry status lookup endpoints.

## 7. Spring Lifecycle Phases and `SmartLifecycle`

In Spring `ApplicationContext`, **`SmartLifecycle`** provides phase-ordered start/stop hooks. Higher-phase beans typically **stop before** lower-phase beans; within a phase, the lifecycle processor coordinates multiple callbacks. A bean implementing `stop(Runnable callback)` must invoke `callback` once its stop step truly completes so Spring knows it can proceed.

Common pitfalls:

- `getPhase()` is not a timeout in seconds.
- `stop(Runnable callback)` must never forget to call `callback`, even if cleanup fails.
- Never block indefinitely inside `stop`; enforce deadlines and recovery policies.
- Spring bean dependency destruction may run after `SmartLifecycle` phases; order phases so **databases/pools stay alive while requests drain**.
- Prevent background producers from submitting new jobs while consumers and resource pools are shutting down.

### Example In-JVM Background Worker Gate

The Java snippet below illustrates a small service using `SmartLifecycle` to **stop admitting new jobs, wait for submitted work, and signal completion**. The 15-second limit is this worker's own policy, not a Tomcat Connector timeout.

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import org.springframework.context.SmartLifecycle;
import org.springframework.stereotype.Component;

@Component
public final class BackgroundJobGate implements SmartLifecycle {
    private final AtomicBoolean running = new AtomicBoolean(false);
    private final ExecutorService workers = Executors.newFixedThreadPool(4);

    public boolean submit(Runnable task) {
        if (!running.get()) {
            return false;
        }
        try {
            workers.execute(task);
            return true;
        } catch (RejectedExecutionException rejected) {
            return false;
        }
    }

    @Override
    public void start() {
        running.set(true);
    }

    @Override
    public void stop(Runnable callback) {
        running.set(false);
        workers.shutdown(); // Reject new tasks into the pool.

        Thread waiter = new Thread(() -> {
            try {
                if (!workers.awaitTermination(15, TimeUnit.SECONDS)) {
                    // Interrupt only when work supports safe cancellation;
                    // durable jobs must be allowed to retry on another node.
                    workers.shutdownNow();
                }
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                workers.shutdownNow();
            } finally {
                callback.run();
            }
        }, "background-job-drain");
        waiter.setDaemon(true);
        waiter.start();
    }

    @Override
    public void stop() {
        running.set(false);
        workers.shutdown();
    }

    @Override
    public boolean isRunning() {
        return running.get();
    }

    @Override
    public int getPhase() {
        return 0;
    }
}
~~~

**Limitations of the example:** the task queue created by `Executors.newFixedThreadPool` is unbounded by default, making this example **unsafe to copy verbatim to production**. Use bounded queues, backpressure, tracking, and metrics. `shutdownNow` relies on cooperative interruption and **does not guarantee jobs finished or rolled back**; for jobs with side effects, use durable queues, idempotency, and lease/retry policies. The `running` flag here is a simple gate rather than an atomic barrier between `submit` and `stop`; test for races.

For apps with many managed executors/schedulers, prefer Spring-managed task execution components and configuration instead of writing custom thread management everywhere. If managing your own `ExecutorService`, its owner must handle startup, stop, timeouts, metrics, and closure.

### Distinguishing `stop` and `close`

`SmartLifecycle.stop` coordinates **shutdown phases**, whereas `@PreDestroy`/`DisposableBean` callbacks usually release resources during bean destruction. A component both consuming messages and owning a connection may need to pause message intake, wait for processing, and only then close connections. Closing a database pool inside `@PreDestroy` while active requests still need it can cause errors mid-grace-period.

## 8. `@PreDestroy`: Using It Within Its Proper Scope

Example cleaning up an external client held by a bean:

~~~java
import jakarta.annotation.PreDestroy;
import org.springframework.stereotype.Component;

@Component
public final class MyExternalClientHolder {
    private final MyExternalClient client;

    public MyExternalClientHolder(MyExternalClient client) {
        this.client = client;
    }

    @PreDestroy
    public void close() {
        client.close();
    }
}
~~~

Here `MyExternalClient` is an **illustrative type**, not a built-in Spring class. On corresponding Spring Boot 2/Java EE stacks, the annotation package may be `javax.annotation` or an equivalent dependency. Replace with a concrete client or defined interface to compile.

### What `@PreDestroy` Does Not Do

1. Does not automatically send `readiness = false` to Kubernetes.
2. Does not stop proxies from continuing to route requests to the Pod.
3. Does not wait for all HTTP requests or background jobs without separate coordination.
4. Is not guaranteed to run if the JVM gets SIGKILL or the host loses power.
5. Does not automatically roll back partially executed work outside the database.

If a resource only needs closing after request draining finishes, `@PreDestroy` fits well. If stopping requires multi-step sequencing (pause intake → await tasks → close client), organize it with `SmartLifecycle` or an equivalent lifecycle manager, with timeout/exception tests.

## 9. Database Transactions and Shared Dependencies

An in-flight HTTP request often relies on:

- JDBC `Connection`/JPA `EntityManager`.
- Kafka/RabbitMQ/NATS clients or producers.
- Redis/cache clients.
- Downstream HTTP/gRPC clients.
- Executors for callbacks and logging/tracing pipelines.

A request can finish only if **required dependencies stay alive until the request ends**. Wrong shutdown ordering breaks graceful shutdown:

~~~text
T=0    Request /pay is validating transaction
T=1    Spring begins graceful drain
T=2    Database pool closed prematurely
T=3    Request /pay throws error on commit
T=4    Client retries, creating uncertain duplicate risk
~~~

A sound sequence is typically:

1. Node stops accepting new work.
2. In-flight requests and accepted jobs are allowed to finish or hand off per policy.
3. Background consumers/producers stop in proper order.
4. Pools and resources close once no valid users remain.

This **does not prove every dependent bean automatically has the right phase**. Audit Spring lifecycle beans, custom components, frameworks, and your version. A single poorly written startup hook, `@PreDestroy`, or listener can break the order.

### Client Deadlines Must Fit the Shutdown Budget

If a REST request calls a downstream HTTP service with a 90-second read timeout while only 20 seconds of drain remain, it will likely fail to finish cleanly if downstream hangs. Use interactive deadlines, circuit breakers, fallbacks, and idempotency to cut shutdown cost. Still, never force a 20-second timeout onto every business workflow just because deployment drains last 20 seconds; long workflows belong in **durable asynchronous jobs** capable of resuming.

## 10. Background Work: Schedulers, Message Consumers, Batch, and Queues

Graceful shutdown of the **web server** does not mean a Spring Boot app safely stops non-HTTP work. Watch out for:

- `@Scheduled` jobs and scheduling thread pools.
- `@Async` and `Executor`/`TaskExecutor` beans.
- Kafka/RabbitMQ consumers, listeners, and handlers.
- Spring Batch jobs.
- Tasks running on application-managed threads.
- Periodic syncs, database polling, file watchers, cache refreshes.

For each category, define explicitly:

| Question | Required Decision |
|---|---|
| When to stop accepting new tasks? | At drain start, or pre-SIGTERM via readiness? |
| Must accepted jobs finish before exit? | Wait with a deadline, or hand off for another node to retry? |
| What if a mid-flight job is killed? | Checkpoints, idempotency, transactional outbox, or leases? |
| When to acknowledge a message? | Ack/commit only after side effects meet semantics |
| What if a task exceeds shutdown budget? | Safe cancellation, requeue, checkpoint, or externalize |
| Who still holds connections needed to finish? | Keep resources alive until work ends, then close |

A consumer can **pause polling**, wait for received messages to finish, and commit offsets/acks via the framework API. Never ack immediately when a message enters an in-memory JVM queue if the process could die before processing. For Spring Batch, inspect restartability, `JobRepository`, and checkpoints; never use a SIGTERM handler to "mark all jobs `COMPLETED`" when they did not actually finish.

### `@Scheduled` Can Still Spawn New Tasks During Drain

If scheduled tasks continue firing after the app stops accepting HTTP traffic, CPU/RAM and database connections stay occupied. Pick a mechanism to **pause schedulers, bound workers, and await termination** in the right order. For multi-minute syncs, use locks/leases or dedicated workers instead of stretching all shutdown timeouts indefinitely.

## 11. Servlet Async, `DeferredResult`, and Long Polling

An async endpoint can return control of the Tomcat worker thread before the request is marked complete. Example:

~~~java
@GetMapping("/reports/slow")
public DeferredResult<String> report() {
    DeferredResult<String> result = new DeferredResult<>(20_000L);
    reportService.calculateAsync(result); // Example: separately managed worker.
    return result;
}
~~~

This is a Spring MVC snippet; real classes/imports and service implementations are needed to compile. **Returning `DeferredResult` from the controller method does not mean the HTTP response finished.** The request retains an async lifecycle; once shutdown starts, know whether async processing completes, times out, or cancels.

### Required Rules

1. Set deadlines for both async processing and the response.
2. Provide timeout/error callbacks and release resources.
3. Never spawn unmanaged background tasks after the server stops accepting new requests.
4. Keep worker thread pools and downstream clients alive during drain.
5. Distinguish client disconnects from application completion.
6. Track an **active async requests** metric, not only Tomcat busy threads.

A 60-second HTTP request with a 30-second shutdown phase is not magically "extended" by `server.shutdown=graceful`; deadlines must align, or the workflow must move to a restart-resumable model.

## 12. Server-Sent Events, Streaming, and WebSockets

Streaming and WebSockets highlight the limits of graceful HTTP shutdown:

| Type | Lifecycle | Why It Needs a Dedicated Policy |
|---|---|---|
| Short REST request | Usually finishes in milliseconds/seconds | Can normally wait out within grace period |
| Long polling | Request waits for events or timeout | May outlive the grace period |
| SSE | Long-lived HTTP response stream | Connections can stay open for minutes/hours |
| WebSocket | HTTP Upgrade into bidirectional protocol | No longer a normal HTTP request-response |
| gRPC/HTTP2 streaming | Multiple streams with own deadlines | May require GOAWAY/drain policy per layer |

**Do not assume Spring Boot's graceful setting automatically sends a clean WebSocket close frame or waits for every WebSocket session to close cleanly.** For live chat or dashboards using WebSockets, define a policy:

1. Mark the instance draining and stop accepting new session registrations.
2. Where possible, send an application-level `server-shutting-down` notice to active sessions.
3. Close sessions per the WebSocket close protocol with appropriate codes/reasons at the deadline.
4. Have clients reconnect with exponential backoff + jitter and recover state/offsets afterward.
5. Use session stickiness, pub/sub, or shared state when sessions move between nodes.

For SSE, emit a reconnect hint event, close the stream intentionally, and let clients resume via `Last-Event-ID` or offsets if supported. For operations that must not be lost, persist state durably instead of holding the sole copy in the memory of a shutting-down node.

### Beware the Drain Storm

If a 100-Pod cluster simultaneously closes thousands of WebSocket sessions, clients may reconnect all at once, spiking CPU/TLS/DB on the remaining Pods. Rolling updates need bounded **`maxUnavailable`/`maxSurge`**, connection admission control, backoff, and reserve capacity. Simply adding 60 seconds of timeout will not save a reconnect flow lacking backpressure.

## 13. Kubernetes: When Does `terminationGracePeriodSeconds` Start?

When a Pod is requested to terminate, Kubernetes begins termination. **The termination grace period starts counting when Pod deletion begins**, not when Java receives SIGTERM. If a container runs a lifecycle `preStop` hook, **the hook consumes part of that exact same budget**. After the hook finishes, the container runtime sends the stop signal; if the process has not exited before expiration, it can be forcefully killed.

Illustrative timeline:

~~~text
Pod deletion starts      T = 0s
preStop hook             T = 0..5s
SIGTERM arrives          T ~= 5s
Spring graceful drain    T ~= 5..28s
Bean/resource cleanup    T ~= 28..33s
Process exited           T ~= 33s
Kubernetes grace period  T = 40s (deadline)
~~~

Real timings experience variance and races from kubelet/container runtime, EndpointSlice/proxy/ingress propagation, sidecar termination ordering, and node health. Hooks can be cut short or fail; **never rely on a fixed sleep to guarantee every load balancer updated**.

### Scoped Kubernetes Deployment Example

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      terminationGracePeriodSeconds: 50
      containers:
        - name: app
          image: registry.example.com/orders-api:1.0.0
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: 8080
            periodSeconds: 5
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /livez
              port: 8080
            periodSeconds: 10
            failureThreshold: 3
          lifecycle:
            preStop:
              exec:
                command: ["/bin/sh", "-c", "sleep 5"]
~~~

This is a **partial illustrative manifest**, omitting resource requests/limits, Service, `securityContext`, volumes, security policies, `startupProbe`, and constraints. `/readyz` and `/livez` **must actually be exposed** by the app on port 8080. The image also needs a shell and `sleep` for `preStop` exec; distroless images may lack them. A 5-second wait is just one option that must be measured and may be unnecessary when draining is handled properly.

**Never copy `terminationGracePeriodSeconds=50` as a universal threshold.** Compute it from workload, shutdown phases, `preStop`, pool cleanup, proxy propagation, and peak-traffic performance. If the runtime uses SIGKILL or PID 1 fails to forward SIGTERM, all Spring Boot shutdown settings become useless.

## 14. Readiness, Endpoint Propagation, and `preStop`

In Kubernetes, the readiness probe decides whether a Pod is eligible to receive Service traffic. Once shutdown starts, the Pod must be removed from the active endpoint pool, yet propagating that decision to kube-proxy, ingress, gateways, or external load balancers is **not strictly instantaneous**.

Spring Boot Actuator provides `ApplicationAvailability` with readiness/liveness states and probe health groups. Depending on version/config, endpoints can live on a separate management port or additional paths on the **main application port**.

Example `application.yml` for an app with compatible Spring Boot Actuator probes:

~~~yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
        add-additional-paths: true
~~~

In versions supporting `add-additional-paths`, Actuator can expose additional paths such as `/livez` and `/readyz` on the **main server port**. Verify actual URLs, security, and Actuator version rather than assuming YAML automatically enables identical paths across all Boot versions.

### Why Probe the Main Port?

If the management server runs on a separate port with its own connection pool, management readiness can return 200 even while the **main Tomcat Connector fails to accept requests**. Whenever possible, probe readiness on the main server port or enable framework-supported additional paths.

### Readiness Alone Does Not Solve Propagation Races

A coordination strategy may include:

1. Marking the instance not ready before sending SIGTERM if the orchestrator permits.
2. Waiting for endpoint removal propagation within measured bounds rather than arbitrary sleeps.
3. Sending SIGTERM so Spring initiates graceful HTTP drain.
4. Allowing active requests to complete within budget.
5. Closing resources, finishing shutdown, and monitoring connections/errors after rollout.

A `preStop` sleep is sometimes used to cut errors when endpoint removal and LB updates lag, yet **`preStop` time eats into the grace period** and does not guarantee every cache/route drained. If exposing a dedicated shutdown API to flip readiness false, secure it strictly so external users cannot trigger denial of service. Kubernetes also manages terminating endpoints; exact Service/LB behavior depends on versions and implementation.

## 15. Example Shutdown Budget Calculation for Kubernetes

Suppose measurements under real load show:

| Component | Tested Worst-Case Estimate |
|---|---:|
| `preStop` and routing propagation buffer | 6 seconds |
| HTTP request drain | 18 seconds |
| Background job handoff / other lifecycle | 8 seconds |
| Database/client/log buffer cleanup | 4 seconds |
| Safety margin | 8 seconds |

Total buffer:

~~~text
6 + 18 + 8 + 4 + 8 = 44 seconds
~~~

If steps safely overlap, real duration can be shorter; if Spring has additional shutdown phases or anomalous timeouts, it can be longer. Setting `terminationGracePeriodSeconds=50` makes sense only when **assumptions have been verified**. Do not pick 50 simply because a Spring property says 30s.

Matching configuration:

~~~yaml
server:
  shutdown: graceful
spring:
  lifecycle:
    timeout-per-shutdown-phase: 25s
~~~

Kubernetes:

~~~yaml
spec:
  terminationGracePeriodSeconds: 50
~~~

`timeout-per-shutdown-phase: 25s` **does not cap the whole process at 25 seconds**, while termination grace 50s is the hard outer ceiling. Observe actual shutdown durations and confirm they stay inside the deadline even during p99 requests or downstream latency spikes while nodes leave the cluster.

## 16. Docker: Does the Signal Reach the JVM?

Docker normally sends the stop signal to **PID 1 inside the container** before killing the process on timeout. If an entrypoint script spawns Java as a child process without forwarding signals, the JVM may **never receive SIGTERM**.

A cleaner shell entrypoint example:

~~~sh
#!/bin/sh
set -eu
exec java -jar /app/orders-api.jar
~~~

`exec` replaces the shell process with Java, making Java PID 1 in a simple setup. If an init process is required to reap children or manage multiple processes, choose an init/supervisor that forwards signals and manages lifecycles cleanly. Never assume `docker stop` always invokes Spring shutdown hooks regardless of entrypoint.

### Testing in Authorized Environments

~~~bash
# On a test container:
docker stop --time 50 orders-api

# Inspect logs and exit status after stopping.
docker logs --tail 200 orders-api
docker inspect orders-api --format '{{.State.ExitCode}}'
~~~

This command actually stops a container; **run it only on test containers or per approved runbooks**, never arbitrarily on production. Docker stop timeout and Kubernetes `terminationGracePeriodSeconds` operate at different layers; do not assume setting one covers the other.

## 17. systemd: `TimeoutStopSec` and Service State

On Linux VMs, Spring Boot executable JARs may be managed by systemd. systemd enforces a service stop deadline **independently of Spring Boot**.

Example unit file:

~~~ini
[Unit]
Description=Orders API (Spring Boot + embedded Tomcat)
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=orders
Group=orders
WorkingDirectory=/opt/orders
ExecStart=/usr/bin/java -jar /opt/orders/orders-api.jar
KillSignal=SIGTERM
TimeoutStopSec=60s
Restart=on-failure

[Install]
WantedBy=multi-user.target
~~~

This is an educational example, omitting security hardening, environment/secrets, resource quotas, logging, and full service dependencies. `TimeoutStopSec=60s` gives the service a stop window before systemd escalates signals per `KillMode`/`FinalKillSignal`. **Never set systemd stop timeout below worst-case drain and cleanup** if active requests must finish.

### Inspecting the Exact Unit Before Stopping

~~~bash
systemctl status orders-api.service
journalctl -u orders-api.service --since "2026-11-28 10:00:00" --no-pager
systemctl show orders-api.service -p TimeoutStopUSec -p KillSignal
~~~

These are read-only inspection commands. Only stop in test environments or authorized maintenance windows:

~~~bash
sudo systemctl stop orders-api.service
~~~

If the node remains in a reverse proxy's upstream pool when the service stops, coordinate **deregistration/traffic draining** beforehand. systemd does not automatically notify every load balancer or session router. An app co-located with a proxy on the same VM must also account for connection reuse and upstream failure handling.

## 18. Multi-Node Rolling Updates and Load Balancers

In a multi-replica cluster, one node can drain while healthy nodes continue serving, **provided capacity and routing are ready**.

~~~mermaid
sequenceDiagram
    participant LB as Load balancer
    participant A as Old Tomcat A
    participant B as Healthy Tomcat B
    participant D as Deployment
    D->>A: Mark terminating / readiness false
    LB->>B: Route new traffic to healthy instances
    D->>A: SIGTERM after preStop if configured
    Note over A: In-flight requests drain
    A->>A: Spring cleanup + process exit
    A-->>D: Exit
    D->>LB: Rollout continues
~~~

Never conclude from `maxUnavailable: 0` that **502/503 errors can never occur**. A node may leave the pool late, traffic may exceed remaining nodes' capacity, or network/proxy connection pools may retain old upstream sockets. Measure the HTTP error budget and traffic distribution before, during, and after rollout.

### Session State and WebSocket Sessions

If `HttpSession` lives solely in one Tomcat instance's heap, clients moving nodes lose sessions. Graceful shutdown **does not synchronize `HttpSession`**. Consider an external session store, architectural replication, stateless auth, or app-level recovery. WebSocket sessions cannot move raw TCP sockets to a new node; clients must reconnect, fetch state/offsets, and apply backoff.

### Proxy Retries Can Duplicate Operations

When an old upstream drops, proxies sometimes retry against a new instance. For idempotent GETs this can help; for POSTs creating orders/payments with side effects, retrying without knowing whether the old attempt committed can duplicate transactions. Test disconnects between commit and response; enforce idempotency keys or workflow status checks rather than assuming automatic retries are safe under graceful shutdown.

## 19. Readiness, Liveness, and Startup Do Not Replace Each Other

| Probe | Question | During Drain |
|---|---|---|
| Readiness | Should this node receive new traffic? | Should turn not-ready or leave routing |
| Liveness | Is the process broken enough to require restart? | Never deliberately fail liveness just to drain |
| Startup | Has the app finished booting so other probes can start? | Not a shutdown tool |
| Application-level smoke test | Does the business path function properly? | Useful to verify post-rollout |

If readiness couples to every downstream dependency and a shared DB glitches across all Pods, infrastructure may pull every endpoint out of rotation. Decide which dependencies are mandatory to serve traffic, and never put network-dependent checks inside liveness without strict controls.

Spring Boot provides `ApplicationAvailability` with states such as `ReadinessState.ACCEPTING_TRAFFIC` and `REFUSING_TRAFFIC`, exposable via the Actuator readiness health group. An active drain workflow can flip state before stopping the server **if the app and orchestrator support it**, while restricting who can trigger it, SIGTERM timing, and keeping HTTP probe paths alive.

**Never expose a public API allowing users to toggle `readiness=false`.** If admin-triggered draining is needed, require authentication/authorization, auditing, and network restrictions; avoid turning a drain endpoint into a denial-of-service vector.

## 20. Logs and Metrics Needed During Shutdown

Record a consistent sequence of milestones:

~~~text
shutdown.requested_at
readiness.refusing_traffic_at
webserver.drain_started_at
active_http_requests
active_async_requests
active_websocket_sessions
background_jobs_in_flight
background_jobs_handed_off
webserver.drain_completed_at
beans.cleanup_completed_at
process.exited_at
~~~

These are **suggested custom instrumentation event/metric names**, not default metrics emitted out of the box by every Spring Boot/Tomcat version. Once a Pod exits, local metrics can vanish; use centralized logging/metrics for post-incident analysis. Never log access tokens, `JSESSIONID`, or sensitive data in lifecycle logs.

Illustrative log sample:

~~~text
2026-11-28T10:00:00Z INFO shutdown state=STARTING node=orders-2
2026-11-28T10:00:01Z INFO readiness state=REFUSING_TRAFFIC
2026-11-28T10:00:06Z INFO tomcat drain=STARTED activeRequests=17
2026-11-28T10:00:22Z INFO tomcat drain=COMPLETE activeRequests=0
2026-11-28T10:00:25Z INFO shutdown state=COMPLETE elapsedMs=25000
~~~

These lines are not verbatim framework output. Place on one timeline: p95/p99 latency, 502/503s, upstream connection failures, Tomcat busy/current threads, active jobs, WebSocket reconnects, JVM CPU/GC, Pod reason/exit status, readiness transitions, and endpoint removal timestamps. A `COMPLETE` log **cannot appear after SIGKILL**, so never cite its absence as proof Spring callbacks never started.

## 21. Testing Graceful Shutdown with a Slow Request

In staging, create a test endpoint responding after a fixed delay. **Never deploy an endpoint sleeping on worker threads into production without protection.**

~~~java
import org.springframework.context.annotation.Profile;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@Profile("shutdown-test")
@RestController
public class ShutdownTestController {
    @GetMapping("/test/slow")
    public String slow() throws InterruptedException {
        Thread.sleep(8_000L); // Test use only.
        return "completed";
    }
}
~~~

With Spring Boot profile `shutdown-test` and:

~~~yaml
server:
  shutdown: graceful
spring:
  lifecycle:
    timeout-per-shutdown-phase: 20s
~~~

The experiment must:

1. Start the exact Java process in staging.
2. Send `GET /test/slow` and **confirm the request entered the controller** via log/metric/barrier.
3. Send SIGTERM to the exact Java PID while the request is still running.
4. Measure HTTP response/body, client errors, and process exit duration.
5. Send a new request during the drain window and record the actual HTTP status or network error.
6. Test with HTTP/1.1 keep-alive, HTTP/2, and environment-appropriate proxies.

Shell test sketch:

~~~bash
# Run only on staging against the exact test Java process.
curl --silent --show-error \
  --max-time 20 \
  --output /tmp/slow-result.txt \
  --write-out 'code=%{http_code} elapsed=%{time_total}s\n' \
  http://127.0.0.1:8080/test/slow &
client_pid=$!

# Synchronize first: verify the request actually started on the server.
# JAVA_TEST_PID must be verified by the test harness, never guessed.
kill -TERM "$JAVA_TEST_PID"
wait "$client_pid"
~~~

This is an **outline**, not a production-ready copy-paste script. If SIGTERM fires before the request actually enters Tomcat, the test proves nothing about draining in-flight requests. Build a test harness with synchronization, log markers, or a barrier.

### Testing a Request Longer Than the Grace Period

Change the delay to 60 seconds when phase timeout is only 20 seconds. Observe what happens at expiration: does the request succeed, time out, or get severed; did the transaction or side effect commit; did the process exit inside the external budget? An 8-second happy-path test does not prove long-running requests are safe.

## 22. Kubernetes Testing Matrix

| Test | Scenario | Verification Criteria |
|---|---|---|
| Rolling update | Image swap under traffic | SLO holds; remaining replicas have enough capacity |
| Scale down | Replica reduction | In-flight requests can finish and process exits on time |
| Slow HTTP | Long request active | Deadline, HTTP status, and data correctness |
| SSE/long polling | Open streams | Disconnect/reconnect follows policy |
| WebSocket | Active sessions before termination | Reconnect with backoff, no unrecoverable state loss |
| Background job | Consumer processing message | Commit/ack or handoff follows semantics |
| Downstream timeout | Simulated slow DB/API | Shutdown does not hang forever |
| SIGKILL/OOM test | Process killed with no callbacks | Recovery/idempotency succeeds |
| Load balancer lag | Traffic sent while Pod drains | Upstream routes cleanly, retries do not amplify |
| Multi-phase shutdown | Multiple `SmartLifecycle` beans | Total duration fits within external grace |

Do not look solely at `Deployment rollout success` and conclude zero disruption. Measure **5xx, request IDs, duplicate/lost operations, active jobs, drain duration, and endpoint removal timestamps**.

### Measuring New Requests Arriving After Readiness False

During the transition window, ingress/proxies may still reuse old TCP connections or stale routing caches. Track **new requests received after `REFUSING_TRAFFIC`** on that exact Pod. If traffic does not drop as expected after the propagation interval, inspect stale upstream connections/EndpointSlice/LB rather than merely raising Spring timeouts.

## 23. Shutdown Failure Troubleshooting Matrix

| Observation | Primary Hypothesis | Verification |
|---|---|---|
| JVM exits almost immediately | Graceful disabled/unsupported or signal bypassed Spring | Boot version, `server.shutdown`, exit logs |
| In-flight requests severed early | Proxy/client timeout, dependency closed early, JVM killed | Trace client, proxy, and Tomcat together |
| Pod killed before cleanup finishes | Long `preStop`, multiple phases, short external grace | `terminationGracePeriodSeconds` and timeline |
| Readiness 200 yet main port rejects traffic | Separate management port differs from app port | Probe the main server port |
| Readiness false yet requests keep arriving | Endpoint propagation/connection reuse | Ingress routing, TCP connections |
| 502/503 rises during scale-down | Insufficient remaining capacity or bad retries | CPU, p99, `maxSurge`/`maxUnavailable` |
| Process hangs holding WebSockets/SSE | Long-lived resources never closed | Session metrics, close/reconnect code |
| Background workers keep JVM alive | Threads/executors not stopped, callback skipped | `SmartLifecycle`, thread dump, queue metrics |
| Jobs duplicate after restart | Early ack, non-idempotent retries | Message semantics and business IDs |
| OOMKilled with no shutdown logs | Kernel SIGKILL; hooks never ran | Pod reason, `memory.events` |
| Raising `timeout-per-phase` still ends in kill | Total shutdown exceeds outer deadline | systemd/Kubernetes budget |

An `upstream prematurely closed connection` error at the proxy does not prove Tomcat ignored graceful shutdown. Identify **which layer severed the connection first** and correlate all timeouts on one timeline.

## 24. Scenario A: Payment Request Interrupted During Rollout

**Context:** A `POST /payments` takes 12 seconds calling a third-party provider. During a rolling update, the client gets 502 after 5 seconds and retries; duplicate transactions appear.

~~~text
Proxy timeout               5s
Payment call                12s
Spring shutdown phase       30s
Kubernetes grace period     45s
~~~

**Analysis:** Even though Tomcat gives the active request 30 seconds, **the client/proxy cuts off at 5 seconds**. The retry can arrive after downstream committed; graceful shutdown does not guarantee exactly-once.

Remediation: use idempotency keys and a transaction status lookup API; align proxy/client/downstream timeouts; keep resources alive until completion; test SIGTERM after commit but before response. For long business work, return accepted/job ID and process via durable workers rather than holding HTTP open for 12 seconds everywhere.

## 25. Scenario B: `preStop` Consumes the Entire Shutdown Budget

**Context:** A Pod has `terminationGracePeriodSeconds=30`, a `preStop` shell `sleep 25`, and a 30-second Boot graceful phase. During peak hours, Kubernetes kills the JVM while requests are still unfinished.

**Root Cause:** `preStop` duration **counts inside the termination grace period**, not added on top of it. When SIGTERM arrives at 25 seconds, very little time remains for HTTP draining, lifecycle cleanup, and process exit.

Remediation:

1. Measure actual LB/ingress propagation lag instead of guessing a sleep duration.
2. Calculate worst-case drain plus all `SmartLifecycle` phases.
3. Shorten `preStop` where possible, improve readiness/endpoint routing, and justify raising the external grace period.
4. Confirm SIGTERM reaches the JVM (PID 1/entrypoint).
5. Retest under p99 latency and peak concurrency, not idle load.

Do not set `preStop` sleep to 0 and declare victory if load balancers keep routing to departing nodes too long; address both **routing lag and shutdown duration**.

## 26. Scenario C: WebSockets Held Open for Hours

**Context:** A chat application runs Spring Boot with embedded Tomcat. Each node holds thousands of WebSocket sessions. When scaling down a Pod, some users lose connectivity and resend previously sent messages.

**Hypotheses to Verify:**

- WebSockets outlive HTTP requests; Connector draining does not handle all long-lived sessions automatically.
- The app sends neither reconnect hints nor intentional close frames.
- Clients reconnect simultaneously with no backoff/jitter.
- Messages/sequence numbers existed only in the old node's heap.
- Session affinity bound clients to one node without shared recovery state.

**Remediation:**

1. Monitor active WebSocket sessions and open/close rates over time.
2. Track draining state so new sessions are refused.
3. Before the deadline, emit app-level notices or policy-driven WebSocket close frames prompting clients to reconnect.
4. Implement exponential backoff and jitter on clients to prevent reconnect storms.
5. Keep state/messages/offsets in storage or event logs reachable from new nodes.
6. If an exactly-once-like experience is needed, enforce message IDs/deduplication and business-layer acks.
7. Test multi-Pod rolling updates while maintaining p99 and CPU/TLS headroom.

Never inflate `terminationGracePeriodSeconds` to hours hoping WebSockets close naturally; unbounded exits make rollouts, scale-ins, and failure handling unpredictable.

## 27. Scenario D: Consumers Keep Pulling Messages After the Web Server Stops

**Context:** A service serves a REST API and consumes Kafka messages. On scale-down, HTTP drains cleanly, yet the Kafka consumer keeps polling, picks up new work, and has jobs killed mid-flight when the Pod hits its deadline.

**Analysis:** `server.shutdown=graceful` primarily coordinates the **web-server request lifecycle**. Application consumers, schedulers, and Executors still need dedicated pause/stop, offset/ack, handoff, and checkpoint policies.

**Remediation:**

1. Track consumer lag, in-flight messages, and active thread/queue counts across shutdown milestones.
2. Use Kafka/RabbitMQ/Spring integration lifecycle controls to stop fetching new messages.
3. Wait for received jobs to finish within a deadline or let durable queues redeliver.
4. Commit/ack only after side effects succeed; avoid acking upon in-memory queueing where SIGKILL loses work.
5. Keep database/HTTP client pools alive while workers drain.
6. Test SIGTERM, SIGKILL, and restarts with message IDs to catch duplicate/lost actions.

**Lesson:** "HTTP requests hit zero" does not prove the app has no remaining work. In multi-role services, capacity and shutdown budgets must cover HTTP, messaging, and background jobs together.

## 28. Scenario E: Kubernetes `OOMKilled` Right Before Shutdown

**Context:** A Tomcat replica holds many HTTP/WebSocket connections. During a rolling update, the old node is `OOMKilled` instead of exiting cleanly within the grace period. No Spring shutdown `COMPLETE` log appears.

**Possible Failure Causes:**

- Native RSS plus Java heap exceeded the cgroup memory limit.
- Retry/reconnect bursts or extra logging during drain spiked memory/CPU.
- Unflushed data and buffers/queues backed up behind slow downstream calls.
- The kernel/cgroup killed the process before JVM shutdown hooks finished.

**Remediation:**

1. Confirm `OOMKilled` Pod reason, exit status, and cgroup `memory.events`/host events where available.
2. Inspect process RSS, JVM heap/GC, direct buffers, thread counts, and active connections **prior to death** in centralized monitoring.
3. Check for drain-time spikes: retries, WS reconnects, queue depths, event fan-outs.
4. Add admission control, bounded queues, workload headroom, or justified scaling.
5. Test hard-kill recovery to prove durable recovery and idempotency work.

Graceful shutdown is no cure for `OOMKilled`: callbacks cannot finish when the OS forcefully terminates the process. Never reflexively raise `-Xmx` when container memory hits its cap; that can starve native memory even further.

## 29. Production Runbook: Stopping a Node Safely

### Before Any Change

Record service, cluster/region, image/build commit, replica count, active connections, p95/p99 latency, 5xx rate, active jobs, and readiness state. Confirm remaining nodes have sufficient CPU/RAM/FD/network headroom to absorb shifted traffic.

**Never** deliberately kill production JVMs to test `graceful` properties when controlled staging and rolling deployments can verify them safely.

### Step 1 — Verify Config and Signal Path

- Boot/Tomcat/JDK versions, embedded vs. external Tomcat.
- Is `server.shutdown` actually `graceful`?
- `spring.lifecycle.timeout-per-shutdown-phase` and count of `SmartLifecycle` phases.
- Kubernetes `terminationGracePeriodSeconds`, `preStop`, readiness/liveness paths.
- Docker entrypoint/PID 1 signal forwarding, or systemd `TimeoutStopSec` on VMs.
- Proxy/LB timeouts, endpoint propagation, and client retries.

### Step 2 — Measure Timeline on One Canary Instance

~~~text
T0    Pod/service marked for termination
T1    Readiness false / upstream removal initiated
T2    SIGTERM received by JVM
T3    Tomcat graceful shutdown begins
T4    HTTP in-flight requests drained or timed out
T5    Background jobs handed off / completed
T6    Spring bean cleanup ends
T7    Process exit observed
~~~

If T7 exceeds the orchestrator deadline, reduce synchronous stop work, tune budgets, and fix background tasks instead of inflating timeouts blindly. If T1 → T2 is too short in slow-propagation setups, adjust routing/`preStop`. If T2 never arrives, fix process supervision/entrypoint.

### Step 3 — Analyze Failed Requests

1. Correlate using request ID/trace ID and pod name, not timestamps alone.
2. Inspect client timeouts, upstream retries, statuses, and actual responses.
3. Verify whether the request entered Tomcat before or after drain began.
4. Inspect database transactions, downstream calls, executors, and async completions.
5. For requests with side effects, confirm commit/idempotency status before replaying.
6. For WebSockets/SSE, verify close/reconnect behavior and missing/duplicate events.

### Step 4 — Mitigate Impact

Depending on root cause and change policy: pause rollout, maintain sufficient healthy replicas, roll back the recent deploy, slow drain rate, tune LB routing, or increase shutdown budgets with evidence. You can drain a failing node out of traffic before a controlled restart; never terminate all replicas simultaneously when long-lived connections exist.

### Step 5 — Post-Fix Verification

- Short and medium in-deadline requests complete cleanly across multiple rollouts.
- New request acceptance on draining instances drops as expected.
- 502/503s, connection resets, and p99 stay within SLOs.
- No lost or duplicated side-effect jobs.
- WebSocket reconnects succeed without CPU/RAM spikes.
- Processes exit before external deadlines with headroom.
- Forced SIGKILLs are no longer needed routinely to finish rollouts.
- Centralized monitoring and logs retain data after Pod/VM disappearance.

## 30. Pre-Production Configuration and Verification Checklist

1. Confirm embedded Tomcat is Spring Boot-managed; never spin up an extra external-to-framework Tomcat instance.
2. Confirm the Spring Boot branch supports graceful shutdown and set `server.shutdown` explicitly.
3. Understand `spring.lifecycle.timeout-per-shutdown-phase` is a **per-phase** budget, not total JVM lifetime.
4. Calculate termination budget from `preStop`, drain, phases, cleanup, routing lag, and margin.
5. Set `terminationGracePeriodSeconds` or `TimeoutStopSec` above total empirically tested requirement.
6. Verify SIGTERM reaches the exact Java process; avoid non-forwarding shell wrappers.
7. Readiness removes traffic when a node prepares to stop; liveness is never abused as a drain switch.
8. If using a separate management port, verify health/probes on the main application port too.
9. Measure endpoint propagation lag through ingress/Service/LB; use `preStop` only when justified.
10. Ensure remaining replicas carry enough headroom during rolling updates/scale-downs.
11. Test both in-flight requests and new requests during Connector drain.
12. Test HTTP/1.1 keep-alive, HTTP/2, or whichever protocols the app serves.
13. Verify real proxy/client/downstream timeouts align with deadlines.
14. Keep data sources/external client resources open until in-flight work no longer needs them.
15. Every `SmartLifecycle.stop(Runnable)` guarantees invoking the callback with bounded completion.
16. Verify `SmartLifecycle` phase ordering across consumers, producers, and dependencies.
17. Executors, schedulers, and message consumers define pause/stop + retry/handoff policies.
18. Never ack/commit jobs before processing semantics are satisfied.
19. Long tasks use checkpoints/idempotency or durable queues rather than holding the JVM indefinitely.
20. Dedicated completion/timeout/close strategies exist for async Servlets/SSE/WebSockets.
21. WS clients use reconnect backoff/jitter and recover state after node replacement.
22. Session state does not live solely in an exiting node's heap if cross-node continuity is required.
23. Business operations with side effects carry idempotency keys or commit-detection checks.
24. Measure shutdown timelines, active requests/jobs, Pod reasons, LB errors, and process exits.
25. Run staging tests for both SIGTERM and forced SIGKILL/OOM recovery.
26. Test rolling updates, scale-downs, rollbacks, and peak traffic with request IDs.
27. Alert when shutdown durations near external grace limits or forced kills rise.
28. Protect drain/readiness admin endpoints; never leak secrets in logs.
29. Change one config group at a time and record rollback criteria.
30. Verify post-rollout that latency, error budgets, and business correctness all hold.

## 31. References

- Spring Boot — Graceful Shutdown: https://docs.spring.io/spring-boot/reference/web/graceful-shutdown.html
- Spring Boot — Application Availability: https://docs.spring.io/spring-boot/reference/features/spring-application.html#features.spring-application.application-availability
- Spring Boot Actuator — Kubernetes Probes: https://docs.spring.io/spring-boot/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes
- Spring Framework — SmartLifecycle API: https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/context/SmartLifecycle.html
- Spring Framework — DefaultLifecycleProcessor API: https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/context/support/DefaultLifecycleProcessor.html
- Apache Tomcat 10.1 — HTTP Connector Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/http.html
- Apache Tomcat 10.1 — Monitoring and Management: https://tomcat.apache.org/tomcat-10.1-doc/monitoring.html
- Kubernetes — Pod Termination: https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/#pod-termination
- Kubernetes — Container Lifecycle Hooks: https://kubernetes.io/docs/concepts/containers/container-lifecycle-hooks/
- Kubernetes — Deployment Rolling Update: https://kubernetes.io/docs/concepts/workloads/controllers/deployment/
- systemd — systemd.service: https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html
- Docker — docker container stop: https://docs.docker.com/reference/cli/docker/container/stop/

These links are references for verifying **documentation matching your exact deployed version**, not confirmation that every feature, default, property, or endpoint exists across all Spring Boot/Tomcat/Kubernetes releases. When using Boot 2.x, 3.x, or newer versions, verify Servlet namespaces, lifecycle behavior, Actuator probe paths, and how Connectors handle new vs. in-flight requests on real protocols. Before deploying to production, verify in staging/canary against real proxies and container runtimes.

## Conclusion

**Graceful shutdown in Spring Boot + embedded Tomcat is a time-bounded process, not a flag guaranteeing every request succeeds.** `server.shutdown=graceful` gives Tomcat the window to stop accepting new requests and wait on in-flight work; `spring.lifecycle.timeout-per-shutdown-phase` governs per-phase Spring lifecycle timeouts. Ultimately, effectiveness also depends on **SIGTERM reaching the JVM, readiness/LBs draining traffic, Kubernetes/systemd granting sufficient termination budget, and the app managing background jobs, async requests, WebSockets, and external resources**.

When shutdown exceeds deadlines or requests are severed, align the timeline from client/proxy through Tomcat, `ApplicationContext`, container, and downstream. Design deadlines, idempotency, and handoff/recovery for SIGKILL or OOMKilled events instead of simply extending timeouts. A production service with sound graceful shutdown **exits predictably, stops admitting work at the wrong time, finishes or safely hands off partial work, frees resources, and preserves service quality as the cluster changes**.
