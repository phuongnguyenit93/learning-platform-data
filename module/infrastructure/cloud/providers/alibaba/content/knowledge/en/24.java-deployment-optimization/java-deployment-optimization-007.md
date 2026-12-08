# Handling SIGTERM and Closing Resources Before Stopping an Instance or Pod

In the **CLOUD_PROVIDERS_ALIBABA** module, learners build and operate applications on Alibaba Cloud—from accounts/RAM, VPC, ECS, OSS, and RDS to containers, serverless, and event integration—while focusing on security, scalability, monitoring, and cost. This lesson in the **Java Deployment and Optimization** chapter focuses on **shutting down applications cleanly when an ECS instance or Kubernetes Pod is requested to stop**.

Running example: a Spring Boot `enrollment-service` running on **Alibaba Cloud Container Service for Kubernetes (ACK)** behind **ALB Ingress**, using **ApsaraDB RDS for MySQL**, **Tair/Redis**, **ApsaraMQ**, the OSS Java SDK, and background workers. During a rolling update or scale-down, old Pods may receive `SIGTERM` while processing `POST /enrollments`. If the web server shuts down too early, ALB may still route traffic and return **502/504**; if the datasource closes before workers commit, progress is lost; if a message is ACKed before the DB write commits, business work can be dropped.

**Graceful shutdown is not merely catching `SIGTERM` and calling `System.exit(0)`.** It requires coordinating traffic draining, halting new work intake, completing or checkpointing in-flight work, closing resources in dependency order, and guaranteeing retries/idempotency if work cannot finish before the deadline.

> **Scope and versions:** Linux, Java 17+/21, Spring Boot 3.x, ACK/Kubernetes, ALB Ingress, and ECS/systemd. Spring Boot 3.5 docs state graceful web-server shutdown is **enabled by default**; older lines such as 3.3 generally require `server.shutdown=graceful`. Examples keep settings explicit. Kubernetes defaults to a **30-second termination grace period**, which workloads can adjust. ACK preStop docs updated June 2026 and ECS Stop docs April 2026; the 10-, 25-, and 75-second intervals here are **lab values**, not SLAs. Written 2026-11-29.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish `SIGTERM`, `SIGINT`, `SIGKILL`, process exit codes, and different termination triggers.
2. Explain why **JVM shutdown hooks do not run under SIGKILL, OOM kills, or forced power-off**.
3. Compare normal vs. Force ECS Stop, `systemctl stop`, `docker stop`, and ACK Pod delete/rollout/scale-down.
4. Trace **Pod Terminating → EndpointSlice `ready=false` → preStop → stop signal → cleanup → SIGKILL on expiry**.
5. Size `terminationGracePeriodSeconds` to cover **deregistration + graceful web + workers + resource cleanup + margin**.
6. Understand that `preStop` **runs before SIGTERM yet consumes the same grace budget**, without a separate timer.
7. Use **exec-form `ENTRYPOINT`** or `exec java` so the JVM runs as PID 1 and receives signals.
8. Configure `server.shutdown=graceful` and `spring.lifecycle.timeout-per-shutdown-phase` with proper semantics.
9. Distinguish `@PreDestroy`, `SmartLifecycle.stop(Runnable)`, and JVM shutdown hooks.
10. Stop accepting new requests/jobs and finish/checkpoint in-flight work before closing RDS pools, Redis, MQ, and SDKs.
11. Configure readiness/liveness/startup probes properly without restarting the whole cluster on transient RDS errors.
12. Design ACK Deployments / ALB Ingress with `preStop`, rolling updates, and connection draining.
13. Handle keep-alive, SSE, WebSockets, long polling, gRPC streams, and deadlines.
14. Preserve data integrity across termination via **idempotency, outbox/inbox, and ACK after DB commit**.
15. Order shutdown across schedulers, executors, HikariCP, Redis, HTTP SDKs, broker clients, and exporters.
16. Set `TimeoutStopSec` and `ExecStart` on ECS systemd and understand host Stop limits.
17. Test `SIGTERM` on local/test Pods or authorized ECS labs without disrupting production.
18. Measure shutdown elapsed time, in-flight requests, lost work, 502/504 errors, retries, consumer lag, and exit reasons.
19. Diagnose exit 143/137, PID 1 signal swallowing, failed/hung `preStop`, deadlocks, and double ACKs.
20. Build a rollout/rollback checklist, security controls, cost model, and GO/NO-GO criteria.

## 2. Comparing Termination Paths

| Event | Typical Mechanism | Cleanup Guaranteed? |
| --- | --- | --- |
| `systemctl stop` ECS service | systemd sends SIGTERM, waits `TimeoutStopSec`, then may SIGKILL | Grace window exists, **not infinite** |
| ECS Console **Stop** | OS shutdown; services stop per init/systemd | Graceful per OS; Stop may force-terminate after timeout |
| ECS **Force Stop** | Hard power cut roughly equivalent to pulling the plug | **No** Java hooks expected |
| `docker stop` | Stop signal to PID 1, then force kill after timeout | Depends on `ENTRYPOINT` and container runtime |
| ACK Pod delete/rolling update/scale-down | kubelet `preStop`/stop signal, `terminationGracePeriodSeconds` | Normal grace window, SIGKILL on expiry |
| ACK Pod forced delete | API deletes immediately; node cleanup is not awaited | **Do not** assume hooks run |
| `OOMKilled`, host crash, `SIGKILL` | Sudden kernel/host termination | **No** |
| `System.exit` | Normal JVM shutdown sequence | Hooks run if runtime is not killed |
| `Runtime.halt` | Bypasses normal JVM shutdown | **No** |

**Exit codes:** `143 = 128+SIGTERM(15)` and `137 = 128+SIGKILL(9)` commonly appear in Linux shells/containers; **137 alone does not prove OOM**—inspect Pod `terminated.reason` and events. Exit 143 does not prove all requests completed.

### 2.1. Shutdown Hooks Are Not a Durability Protocol

A JVM runs hooks when receiving TERM along a clean path, but cannot run them on SIGKILL, OOM, native crashes, or VM power loss. Hooks can also hang on deadlocks, network outages, or grace expiry. Therefore **DB transactions, MQ offsets, payment idempotency, and job checkpoints must be durable before termination occurs**.

### 2.2. End-to-End Mechanism Diagram

~~~mermaid
flowchart LR
  REQ["Controller/Operator requests stop"] --> CTRL["Kubelet or systemd"]
  CTRL --> ROUTE["Drain Service/ALB routing"]
  CTRL --> SIG["Stop signal to main Java PID"]
  ROUTE -.-> APP["Spring graceful lifecycle"]
  SIG --> APP
  APP --> HTTP["Reject new; complete in-flight HTTP"]
  APP --> JOB["Stop new jobs/messages; checkpoint"]
  HTTP --> CLOSE["Close DB, MQ, Redis, SDK, logging"]
  JOB --> CLOSE
  CLOSE --> DONE["Process exits"]
  CTRL -->|"Grace expired"| KILL["SIGKILL: no further cleanup"]
~~~

On ACK, routing updates and container termination run as **two parallel processes**. On ECS, traffic draining from ALB/server groups must be orchestrated before or alongside OS shutdown; `systemctl stop` alone does not make ALB stop sending requests immediately.

## 3. ACK Pod Termination Flow

### 3.1. Published Kubernetes Sequence

~~~mermaid
sequenceDiagram
  autonumber
  participant O as Deployment controller / operator
  participant K as API server + kubelet
  participant E as EndpointSlice / ALB
  participant P as Container Java PID 1
  O->>K: Delete Pod with grace period
  K->>K: Pod Terminating; timer starts
  par Routing changes
    K->>E: Endpoint terminating, ready=false
    E->>E: Remove backend / drain (async)
  and Container shutdown
    K->>P: Run preStop hook if configured
    Note over P: preStop uses same grace period
    K->>P: TERM / stop signal
    P->>P: Spring context shutdown
    P-->>K: Exit
  end
  alt Still running after grace
    K->>P: SIGKILL
  end
~~~

1. The Pod gets a deletion timestamp, and kubelet starts counting `terminationGracePeriodSeconds`.
2. `preStop` runs if configured and grace is non-zero; **TERM is sent after the hook finishes**.
3. The container runtime sends the stop signal to **PID 1**. The default is usually `SIGTERM`, though image `STOPSIGNAL` or Kubernetes lifecycle `stopSignal` (depending on version/feature gates) can alter it.
4. EndpointSlice marks the endpoint terminating with `ready=false` to exclude it from normal traffic; the `serving` condition supports advanced draining clients.
5. ALB/Ingress controllers update backends **non-instantaneously**, so requests can still reach a terminating Pod.
6. When grace expires, if the process is still alive, kubelet requests `SIGKILL`. Kubernetes documents a **small 2-second extension if `preStop` is still running when grace expires**—do **not** rely on this as normal buffer time.
7. Multi-container Pods do not guarantee arbitrary stop ordering across containers unless version-specific sidecar termination semantics apply.

### 3.2. Why Can `readiness=false` Alone Still Produce 502s?

An ALB backend may not deregister in time; existing TCP keep-alive connections, WebSockets, and gRPC HTTP/2 streams may remain open. If the JVM closes its listener before ALB finishes updating backends, upstream resets or connection refusals yield 502/504 errors. ACK documentation recommends a **`preStop` delay** plus **ALB health checks/readiness gates** to narrow the race, without promising zero errors across all failures.

**Do not drop readiness and immediately close all sockets** without accounting for ALB propagation or active responses. Conversely, do not wait indefinitely so one long-lived stream pins the Pod forever.

## 4. Calculating the Shutdown Budget

Let `T_route` = wait for deregistration/propagation, `T_http` = finish in-flight HTTP, `T_jobs` = finish/checkpoint jobs/consumers, `T_close` = close clients/pools/exporters, `T_margin` = GC/scheduling/network margin.

For sequential phases, a conservative formula is:

\[
T_{\mathrm{grace}} > T_{\mathrm{preStop}} + T_{\mathrm{http}} + T_{\mathrm{jobs}} + T_{\mathrm{close}} + T_{\mathrm{margin}}.
\]

Where steps genuinely run **in parallel**, substitute the critical path; **measure** in staging rather than guessing. `preStop` shares the **exact same** timer with SIGTERM. `spring.lifecycle.timeout-per-shutdown-phase` is the **maximum per Spring lifecycle phase**, **not necessarily a single global clock**.

| Example Phase | Budget |
| --- | ---: |
| `preStop` waiting for ALB update | 10s |
| Spring HTTP graceful drain | 25s |
| Worker/consumer finish + checkpoint | 15s |
| Close SDKs/pools/logging | 5s |
| Safety margin | 10s |
| **Conservative total** | **65s** |

The lab picks `terminationGracePeriodSeconds: 75` for 10s headroom. Do **not** treat 75s as a universal recommendation: streaming workloads may need isolation from standard deployments, multi-phase apps may take longer, and overly long grace slows rollouts and node drains. Measure p95/p99 of **route deregistration + app shutdown** on real infrastructure.

## 5. Docker PID 1 and JVM Shutdown Hooks

### 5.1. Correct Dockerfile: Exec-Form

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY app.jar /app/app.jar
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

**Avoid shell-form:**

~~~dockerfile
# /bin/sh -c runs as PID 1 and may not forward SIGTERM to the JVM.
ENTRYPOINT java -jar /app/app.jar
~~~

Docker docs state shell-form `ENTRYPOINT` wraps execution in `/bin/sh -c`, which does not automatically forward Unix signals. If a wrapper shell script is unavoidable:

~~~sh
#!/bin/sh
set -eu
# Prepare safe config here. Replace shell so Java receives stop signal.
exec java -jar /app/app.jar
~~~

To pass JVM options, use `JAVA_TOOL_OPTIONS` or a script that parses arguments safely—never interpolate raw user input into shell commands. When running multiple child processes, consider `tini` or `dumb-init` to forward signals and reap zombies; verify the PID tree after building.

### 5.2. Plain Java: Hooks Are Only for Bounded Cleanup

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public final class ShutdownDemo {
    private static final AtomicBoolean accepting = new AtomicBoolean(true);
    private static final ExecutorService workers = Executors.newFixedThreadPool(2);

    public static void main(String[] args) throws Exception {
        Runtime.getRuntime().addShutdownHook(new Thread(() -> {
            accepting.set(false);
            workers.shutdown();
            try {
                if (!workers.awaitTermination(12, TimeUnit.SECONDS)) {
                    // Interrupt is best effort; durable jobs require checkpoints.
                    workers.shutdownNow();
                }
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                workers.shutdownNow();
            }
            System.out.println("shutdown hook finished");
        }, "cleanup-hook"));

        // Lab only: block until signal to observe JVM termination.
        new CountDownLatch(1).await();
    }

    public static boolean isAccepting() { return accepting.get(); }
}
~~~

This example **does not** create a durable queue and **does not** guarantee `shutdownNow()` aborts blocking network I/O or rolls back committed writes. With Spring Boot, prefer framework-managed lifecycles (`SmartLifecycle`, `@PreDestroy`) over scattering independent JVM hooks with unpredictable ordering.

### 5.3. Common Shutdown Hook Bugs

- Hook A waits for Hook B, yet JVM does not guarantee hook ordering → **deadlock**.
- Calling `System.exit` inside a hook or blocking HTTP flushes without deadlines → hangs until SIGKILL.
- Closing Hikari datasource while workers are still committing → SQL errors.
- PID 1 shell swallows TERM so the JVM never sees the signal → killed by SIGKILL.
- Keeping work solely in RAM expecting "the hook will flush on exit" → SIGKILL/OOM loses work.
- Logging raw DB passwords, JWTs, or PII during shutdown debugging → security breach.

### 5.4. Verifying PID 1 Inside a Lab Pod

~~~bash
# Read-only diagnostics; requires a shell/ps in the image.
kubectl exec -n learning-lab deploy/enrollment-lab -- ps -o pid,ppid,comm,args -p 1
~~~

If a distroless/minimal image lacks `ps`, use an ephemeral debug container or verify image metadata with proper permissions. **Never install tools directly into production images just to run this check.**

## 6. Spring Boot Graceful Shutdown: HTTP, Context, and Timeouts

### 6.1. Explicit Configuration for Spring Boot 3.x

~~~yaml
# application.yml — Spring Boot 3.x, servlet or reactive app.
server:
  port: 8080
  shutdown: graceful
spring:
  lifecycle:
    timeout-per-shutdown-phase: 25s

management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: health,info,metrics
~~~

**Know your version accurately:** Spring Boot **3.5** docs note graceful shutdown is **enabled by default** for embedded Tomcat, Jetty, Reactor Netty, and Undertow; Spring Boot **3.3** docs require `server.shutdown=graceful`. Explicit configuration prevents surprises across upgrades. Spring graceful shutdown executes during **`ApplicationContext` close**, in the initial phase of stopping `SmartLifecycle` beans; the web server stops accepting new work per its implementation and awaits in-flight requests up to the timeout.

- **Tomcat, Jetty, and Reactor Netty** generally stop accepting new requests at the network layer.
- **Undertow** may continue accepting connections while returning **503** during the grace period per Spring docs.
- **HTTP keep-alive / HTTP/2 streams** behave according to server and proxy implementations.
- `timeout-per-shutdown-phase` does not guarantee the whole JVM exits in N seconds if there are multiple phases, blocking bean destructors, or other hooks.
- Pressing Stop in an IDE often force-kills rather than sending SIGTERM; never treat the IDE Stop button as a valid graceful SIGTERM test.

### 6.2. Spring Boot Readiness and Liveness States

Per Actuator 3.5, during graceful shutdown `ReadinessState` transitions to **`REFUSING_TRAFFIC`**, while liveness generally stays `CORRECT` while the process finishes active requests. Semantically this is right:

| Moment | Readiness | Liveness | What Should the Router Do? |
| --- | --- | --- | --- |
| App starting up | `REFUSING_TRAFFIC` | May be `BROKEN` until startup finishes | Do not route traffic before ready |
| App ready | `ACCEPTING_TRAFFIC` | `CORRECT` | Route requests |
| App in graceful shutdown | `REFUSING_TRAFFIC` | Usually still `CORRECT` | Remove backend from new traffic, keep in-flight |
| App stopped | No HTTP endpoint | No process | Kubelet handles container status |

**Never build a liveness probe that queries RDS, OSS, or ApsaraMQ every 5 seconds:** a dependency outage can make Kubernetes restart every Pod simultaneously and cause a cascading failure. Readiness may reflect truly mandatory dependencies, provided recovery timing, degraded modes, and flapping prevention are tested.

### 6.3. `@PreDestroy` Does Not Replace Graceful Web Draining

~~~java
import jakarta.annotation.PreDestroy;
import org.springframework.stereotype.Component;

@Component
public final class LocalMetricsCleanup {
    @PreDestroy
    public void stop() {
        // Shutdown of a local in-memory component only.
        // Keep this operation bounded and idempotent.
        System.out.println("Local metrics component is closing");
    }
}
~~~

`@PreDestroy` runs during Spring bean destruction—**not as a direct signal handler**. It suits closing simple local resources, but:

- Ordering is not coordinated with custom non-Spring JVM shutdown hooks.
- Do not flush millions of MQ messages, make unbounded REST calls, or run long DB transactions here.
- During bean destruction, upstream dependencies may already have stopped; enforce **ordering via `SmartLifecycle`**.
- Under `SIGKILL` or OOM, `@PreDestroy` never runs.
- Never call `System.exit(0)` inside a bean destructor or treat a "closing" log line as proof of clean shutdown.

### 6.4. `SmartLifecycle` for Controlling Worker Intake

`SmartLifecycle` lets a bean **stop asynchronously and invoke a completion callback**, using phases to control shutdown ordering. In Spring Framework, **higher phase numbers normally stop before lower phase numbers**; verify the exact phases of your web server, Kafka/MQ listeners, task executors, and beans.

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

import org.springframework.context.SmartLifecycle;
import org.springframework.stereotype.Component;

@Component
public final class BackgroundJobLifecycle implements SmartLifecycle {
    private final AtomicBoolean running = new AtomicBoolean(false);
    private final ExecutorService workerPool = Executors.newFixedThreadPool(2);

    @Override
    public void start() {
        running.set(true);
    }

    public void submit(Runnable job) {
        if (!running.get()) {
            throw new RejectedExecutionException("worker is draining");
        }
        workerPool.execute(job); // Queue must be bounded in production.
    }

    @Override
    public void stop(Runnable callback) {
        running.set(false);       // Stop accepting new jobs first.
        workerPool.shutdown();    // Allow queued/in-flight jobs to finish.
        try {
            if (!workerPool.awaitTermination(15, TimeUnit.SECONDS)) {
                // Need durable checkpoints/dedupe before interrupting work.
                workerPool.shutdownNow();
            }
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            workerPool.shutdownNow();
        } finally {
            callback.run();       // REQUIRED: notify lifecycle processor.
        }
    }

    @Override
    public void stop() {
        stop(() -> { });
    }

    @Override
    public boolean isRunning() {
        return running.get();
    }

    @Override
    public int getPhase() {
        return 100; // Example only; inspect real dependent beans/phases.
    }
}
~~~

**This is a skeleton**, not a production queue: `Executors.newFixedThreadPool` uses an **unbounded queue**, unsuitable for unthrottled volume. Production requires a bounded `ThreadPoolExecutor`, a rejection policy, a durable message broker, and metrics. `shutdownNow()` only interrupts threads; it does not guarantee killing JDBC/MQ transactions—data safety demands **checkpoints and idempotency**. The callback must run **exactly once** even on cleanup failure; otherwise the Spring phase blocks until timeout. A `SmartLifecycle` bean should not block longer than its **allocated budget**; consider an asynchronous stop callback with a bounded deadline if appropriate.

**Note:** `getPhase()=100` is illustrative and **does not guarantee ordering relative to embedded servers/containers across every Spring Boot version**. Verify actual sequence `server stops accepting → workers stop leasing → workers finish → resources close` with logs and traces before production.

### 6.5. `ThreadPoolTaskExecutor` and Scheduler Shutdown

When Spring manages `ThreadPoolTaskExecutor`:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
class WorkerExecutorConfig {
    @Bean
    ThreadPoolTaskExecutor businessExecutor() {
        ThreadPoolTaskExecutor exec = new ThreadPoolTaskExecutor();
        exec.setCorePoolSize(2);
        exec.setMaxPoolSize(4);
        exec.setQueueCapacity(64); // Bounded, avoid memory growth.
        exec.setThreadNamePrefix("enroll-work-");
        exec.setWaitForTasksToCompleteOnShutdown(true);
        exec.setAwaitTerminationSeconds(15);
        return exec;
    }
}
~~~

`setWaitForTasksToCompleteOnShutdown(true)` lets the executor finish queued/in-flight tasks during shutdown per Spring semantics; it is **unsuitable** if tasks depend on beans destroyed earlier or if work should shift to another consumer. Lifecycle integration varies across Spring versions, so verify shutdown ordering empirically. For scheduled tasks, stop **triggering new runs** before awaiting active ones; **never treat `@Scheduled` as a distributed singleton job** across multiple ACK Pods.

### 6.6. Using `ContextClosedEvent` vs. `SmartLifecycle`

`ContextClosedEvent` is suited for recording "context closing started," whereas `SmartLifecycle.stop(Runnable)` coordinates **awaiting worker termination**. `@PreDestroy` suits closing local resources afterward. An application should have **one clear shutdown coordination scheme** across interdependent components rather than 10 beans running uncoordinated hooks racing to close datasources.

## 7. Resource Shutdown Order: Keep Dependencies Alive Until Last

### 7.1. Conditional Safe Ordering

~~~mermaid
flowchart TD
  TERM["Termination request"] --> ROUTE["Stop new routing/work intake"]
  ROUTE --> HTTP["Drain HTTP/gRPC/WebSocket"]
  ROUTE --> CON["Pause/stop new MQ polls and schedulers"]
  HTTP --> INFLIGHT["Finish or checkpoint in-flight business operations"]
  CON --> INFLIGHT
  INFLIGHT --> MQ["Commit/ACK durable work; flush bounded outbox producer"]
  MQ --> OUT["Close MQ producers/consumers and outbound HTTP SDK clients"]
  OUT --> DATA["Close Redis/RDS pools after no more business work"]
  DATA --> LOG["Flush telemetry/logs with short deadline"]
  LOG --> EXIT["Process exits"]
~~~

**This is a target dependency order**, not a rigid universal rule. If an MQ publisher queries the database for pending outbox rows, **do not close RDS before the publisher has stopped/checkpointed**. If DB shutdown emits metrics/spans, keep exporters alive until after the DB closes. Spring beans run at varying phases; verify real shutdown behavior.

### 7.2. Shutdown Checklist by Resource Type

| Resource | Before Stopping | During Stopping | Invariant to Guarantee |
| --- | --- | --- | --- |
| **HTTP/Tomcat/Netty** | In-flight counters/timeouts | Reject new, drain active requests | Never reset a post-DB-commit response without idempotency |
| **`ExecutorService`/`TaskExecutor`** | Bounded queue, task IDs | Stop submissions, bounded await, checkpoint | No job exists solely in RAM |
| **`@Scheduled`/Quartz** | Ownership, leader locks | Stop new triggers, finish/checkpoint | No duplicate jobs across Pods |
| **Spring Kafka/ApsaraMQ consumers** | Durable broker, inbox/offset strategy | Stop poll/lease, finish item, ACK/commit post-DB TX | At-least-once redelivery creates no duplicates |
| **MQ producers** | Stable event IDs, transactional outbox | Bounded flush/close if supported by SDK | Lost broker ACKs still deduplicate cleanly |
| **HikariCP/RDS** | DB TX timeouts, unique constraints | Close pool only after in-flight DB writes finish | Never assume closing a connection rolls back an unknown COMMIT |
| **Tair/Redis** | Separate cache vs. durable semantics | Stop callers, close client/event loop per SDK | Valid lock/lease TTLs and fencing if used |
| **OSS/Alibaba OpenAPI Java SDK** | Track pending uploads/calls | Await/cancel within budget, close if API supports | Handle unknown mutating API outcomes; never log tokens |
| **WebClient/Apache HttpClient** | Reuse shared connection pools | Stop new outbound calls; close owned transports | Do not dispose shared Reactor global resources prematurely |
| **Logs/traces (SLS/OTel)** | Bounded exporter buffers | Flush with short deadline | Never hang the process forever on log endpoint outages |
| **Temporary files** | Atomic write/rename/checkpoint | Delete safe scratch files only | Never delete un-uploaded data or shared mounted files |

### 7.3. Do Not Assume `close()` Looks Identical Across SDKs

- `HikariDataSource` exposes `close()`; when Spring Boot manages the bean, let the **Spring Context close it**, rather than invoking it randomly from a custom SIGTERM hook.
- Redis clients (Lettuce/Jedis, Tair SDK) differ in lifecycle ownership; verify who owns the connection factory and when it shuts down.
- Different generations of the OSS Java SDK use `shutdown()` vs. `close()`; Alibaba Cloud OpenAPI generated clients also vary in transport APIs. **Never invent `ossClient.close()` on an unchecked SDK version.**
- Reactor Netty's shared `HttpResources` may serve multiple beans/apps; never dispose global resources when stopping one small component.
- Kafka / Apache RocketMQ consumers have version-specific `shutdown`/`close` and ACK semantics; **do not assume "`consumer.close()` returned" implies exactly-once business effects**.
- Tracing/log exporters may drop buffered spans upon deadline expiry; emit signals/metrics for `flush_success`/`flush_timeout`.

### 7.4. RDS Transactions and Retry Semantics

Suppose `POST /orders` inserts an order and its transaction **commits right before the Pod receives SIGKILL**, before returning the HTTP response. The client retries on a new Pod:

- Enforce a **stable `Idempotency-Key`**, scoped to the authenticated tenant with a unique constraint in RDS.
- Retries reuse the **exact same business key**, looking up the authoritative row/operation status rather than generating a fresh ID for the same intent.
- Uncommitted JDBC transactions never migrate to another Pod; when a connection dies, the prior transaction cannot continue.
- With transactional outbox, write `orders` and `outbox` in the **same DB transaction**; another dispatcher can publish the event later.
- Consumers maintain a durable inbox / `processed_events` unique key to absorb duplicate broker deliveries.
- External payment calls require provider idempotency/ledgers; `@Transactional` and JVM shutdown hooks cannot roll back external charges.

## 8. HTTP Keep-Alive, WebSocket, SSE, and gRPC During Draining

### 8.1. Standard HTTP

In a Spring Boot app:

- **Already accepted requests:** aim to finish within the grace budget and return the real response.
- **New requests arriving after shutdown starts:** the server/gateway may reject or reset depending on implementation; clients must retry idempotent requests safely.
- **HTTP keep-alive:** existing idle connections should not accept new requests after shutdown begins; ALB drains or closes connections per annotations.
- **Streaming responses / large downloads:** time-to-last-byte may outlast grace; use OSS presigned URLs, object storage, or resumable downloads per API contract.
- **Uploads:** stage multipart/chunk integrity and idempotent completion rather than storing solely in ephemeral Pod filesystems.

To cut 502/504 errors, measure both **ALB backend deregistration latency** and **remaining in-flight application work**, rather than merely cranking up `terminationGracePeriodSeconds`.

### 8.2. WebSockets

For hour-long connections, **do not wait for all clients to disconnect naturally** within 75 seconds. Once shutdown starts:

1. Mark the server/connections as draining and refuse new sessions.
2. Send an application-level reconnect hint with jittered backoff if the protocol supports it.
3. Close using WebSocket code **1001 (Going Away)** when appropriate.
4. Keep session/resume tokens or event sequence cursors durable; never assume a client received the last message without an ACK.
5. Wait a **short bounded window**, close remaining sessions, and let clients reconnect to a new Pod.
6. Never log tokens or session secrets.

### 8.3. Server-Sent Events / Long Polling

SSE/long-poll requests stay open long. When draining, send a **meaningful final event/heartbeat**, close the stream cleanly, and let clients resume via `Last-Event-ID` or an application cursor if supported. Without an event replay/sequence store, reconnects can lose or duplicate data; longer timeouts do not fix consistency.

### 8.4. gRPC / HTTP/2

gRPC servers/clients require implementation-appropriate **graceful stop**, such as sending **GOAWAY** and blocking new streams while in-flight RPCs complete, followed by a deadline/force stop. Never equate an open TCP connection with "no new requests": HTTP/2 multiplexes concurrent streams on one socket. **Never force-cancel committed RPC transactions where the client lacks the outcome**; idempotency remains vital.

### 8.5. Background Work Triggered by HTTP

Wrong: returning `202 Accepted` after queuing a job **solely in local `ExecutorService` memory**. If the Pod gets SIGTERM/SIGKILL before completion, the user thinks the job was accepted while it is permanently lost.

Right: **persist the durable job/outbox to RDS or ApsaraMQ before returning 202**, with workers claiming jobs via valid leases/ACKs. Termination simply stops claiming new jobs and finishes/checkpoints the active item; another Pod picks up redelivery idempotently.

## 9. ApsaraMQ / Kafka / Redis Jobs: Stop Leasing, Protect In-Flight Work

### 9.1. Lifecycle for a Business Consumer

~~~mermaid
sequenceDiagram
  participant B as ApsaraMQ / Kafka
  participant C as Java consumer Pod
  participant DB as RDS MySQL
  participant N as New consumer Pod
  B->>C: Deliver event_id E
  C->>DB: Begin TX; dedupe E; update entitlement
  Note over C: SIGTERM / draining: stop new polls
  alt DB commits before grace ends
    DB-->>C: COMMIT
    C->>B: ACK/commit offset
  else Pod killed before ACK
    B-->>N: Redeliver E after lease/offset recovery
    N->>DB: Dedupe E and finish once
    N->>B: ACK after durable result
  end
~~~

**Never ACK a message immediately upon polling** before the business action commits; nor should you wait indefinitely on an external API inside `preStop`. In Kafka consumer groups, Pod stops trigger partition reassignments/rebalances; in RocketMQ and ApsaraMQ models, ACK and visibility-timeout semantics differ by client and version.

### 9.2. Spring Kafka Containers and Async Listeners

Spring Kafka has `shutdownTimeout` (current docs default to **10,000 ms**) and `stopImmediate` to control stop behavior. For **asynchronous listener results**, newer Spring Kafka versions (e.g., 4.2 docs) offer `awaitAsyncResultsOnStop` to await in-flight results; **do not enable this property on older Spring Kafka releases lacking the API**.

If interrupted after DB commit yet before Kafka offset commit, the record replays: **consumers must be idempotent**. Committing offsets before DB results can lose business updates. When brokers or DBs fail over simultaneously, rely on retries, DLQs, and reconciliation—never expect shutdown hooks to guarantee exactly-once across independent systems.

### 9.3. ApsaraMQ for RocketMQ

With RocketMQ clients, check consumption mode (push/simple/pull), **invisible duration**, ACK, and retry/DLQ semantics. On stop:

- Stop polling/leasing new messages before closing the client.
- Ensure processing is keyed by a **unique event ID / business key**.
- Persist durable DB effects before ACKing per the SDK contract.
- If the SDK fails to ACK in time, **accept redelivery**; never purge messages/DLQs to hide duplicates.
- Close the SDK per its exact version API; do not assume Spring Kafka's `shutdownTimeout` controls RocketMQ clients.
- Never spin up a fresh consumer inside a shutdown hook to "drain the queue."

### 9.4. Schedulers, Distributed Leases, and Locks

A `@Scheduled` job deployed across multiple Pods can run twice during rollouts. Use **leader election, unique DB job keys, TTL/fencing-token leases, or clustered Quartz** depending on workload. On SIGTERM:

1. Stop scheduling/claiming new jobs.
2. Complete or write a transactional checkpoint.
3. Release the lease if safe; on crash, the lease **expires automatically** so another Pod takes over.
4. Fencing/version guards stop a slow stale worker from overwriting a newer worker's result.
5. Never delete a distributed lock owned by another job or whose ownership expired (stale owner).

### 9.5. Redis/Tair Is Not a Durable Queue by Default

If job IDs or offsets live only in local memory or eviction-prone Redis cache keys lacking persistence/durability contracts, even a clean shutdown cannot guarantee zero job loss. Use ApsaraMQ, RDS outbox, OSS checkpoints, or a proven durable store. **Never equate closing a Redis connection with job durability.**

## 10. ACK Deployment: Configuring Pod Termination and Rolling Updates

### 10.1. Sample Manifest for a Spring Boot Lab

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: enrollment-lab
  namespace: learning-lab
spec:
  replicas: 3
  revisionHistoryLimit: 5
  minReadySeconds: 5
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  selector:
    matchLabels:
      app: enrollment-lab
  template:
    metadata:
      labels:
        app: enrollment-lab
    spec:
      terminationGracePeriodSeconds: 75
      containers:
        - name: enrollment
          image: registry.example.invalid/learning/enrollment:lab-1
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: "250m"
              memory: "512Mi"
            limits:
              cpu: "1000m"
              memory: "1Gi"
          lifecycle:
            preStop:
              exec:
                command:
                  - /bin/sh
                  - -c
                  - "sleep 10"
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 3
            timeoutSeconds: 2
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
---
apiVersion: v1
kind: Service
metadata:
  name: enrollment-lab
  namespace: learning-lab
spec:
  selector:
    app: enrollment-lab
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

**Sample manifest only—do not deploy verbatim:** `registry.example.invalid` is a non-existent placeholder. Replace it with a built/scanned image, existing namespace, proper roles/Secrets/RDS configs, and policies. `/actuator/health/liveness`/`readiness` requires Actuator probes enabled with matching server/management ports. On distroless images **without `/bin/sh`**, `preStop.exec sleep` fails; use Kubernetes native `preStop.sleep` if supported by your ACK/K8s version or an allowed helper binary—**never install a shell into production images just for `sleep`**.

### 10.2. Explaining the Choices

| Field | Lab Value | Effect and Trade-Off |
| --- | --- | --- |
| `replicas: 3` | 3 | Keeps other backends up when 1 Pod terminates; no HA guarantee if co-located on one node/AZ |
| `maxUnavailable: 0` | 0 | RollingUpdate never intentionally drops available Pods below desired count |
| `maxSurge: 1` | 1 | Allows 1 extra Pod during rollout; needs node capacity/quota |
| `minReadySeconds: 5` | 5s | Requires new Pods to stay ready continuously before counting as available |
| `preStop sleep 10` | 10s | Gives ALB backend deregistration time to catch up with Pod deletion |
| `terminationGracePeriodSeconds: 75` | 75s | Covers `preStop` + Spring graceful + jobs + cleanup |
| `startupProbe` | Enabled | Stops liveness from killing slow-starting/warming apps |
| `readinessProbe` | Enabled | Keeps unready Pods out of Service traffic |
| `livenessProbe` | Enabled | Detects internal deadlocks/hangs only, avoiding external-dependency restart storms |

**RollingUpdate does not guarantee zero downtime by default:** backend readiness must align with ALB health checks; nodes need capacity for surge; and connection drain/proxy propagation still have races. A **`PodDisruptionBudget`** protects against **voluntary evictions** like `kubectl drain`, but **does not replace Deployment RollingUpdate settings**.

### 10.3. `preStop` Pattern A: Sleep Before SIGTERM

Alibaba ACK ALB Ingress docs illustrate:

~~~yaml
lifecycle:
  preStop:
    exec:
      command: ["/bin/sh", "-c", "sleep 10"]
terminationGracePeriodSeconds: 75
~~~

During those 10 seconds, the JVM has not yet received lifecycle SIGTERM; the app **can still serve requests already routed by ALB** while the controller deregisters the backend. After sleep ends, kubelet sends TERM and Spring Boot starts graceful shutdown.

**Trade-off:** background producers/consumers can keep polling new work during the sleep, making close times harder to bound. To halt worker intake earlier, consider Pattern B.

### 10.4. `preStop` Pattern B: Internal Drain Signal Before Sleep

An advanced strategy:

1. `preStop` hits an **internal loopback-only endpoint** or toggles a shared `draining=true` state.
2. That endpoint stops **MQ leasing, scheduled jobs**, and admission of **new long-running jobs**, while **keeping in-flight HTTP/DB operations** running.
3. Wait/sleep for ALB deregistration propagation, then kubelet sends SIGTERM so Spring closes the context.
4. The drain endpoint must be **non-public**, protected by auth/network restrictions, idempotent, and **must not** trigger `System.exit` before routers finish updating.
5. Images may lack `curl`/`wget`; use a supported exec binary/hook in the image and never expose Bearer tokens in Pod specs.
6. If already draining or invoked twice, the hook must be **idempotent**.

**Warning:** if internal draining immediately returns 503 to all HTTP requests **before** ALB deregisters, you simply swap 502s for 503s. Separate **new background job intake** from **HTTP requests already forwarded by ALB**, and test timings live.

### 10.5. Grace Period Does Not Extend ALB Drain Timeouts

In ACK, `terminationGracePeriodSeconds` primarily bounds **Pod lifecycle**, whereas ALB connection draining manages **backend connections** via its own setting. If ALB drain timeout is 90s while Pod grace is 30s, ALB **cannot keep the Pod alive for 90s**. Conversely, a 75s grace period does not force ALB to stop sending new traffic sooner. Align **both settings** using telemetry.

### 10.6. Scale-Down and Node Drain

- **Deployment scale-down** terminates Pods with the same grace period as rollouts.
- **HPA scale-down** can fire during low-traffic periods while a long upload/request is still active.
- **Node drain** triggers voluntary evictions honoring policies and PDBs; never shut down an ECS worker node before Kubernetes has drained/evicted workloads cleanly.
- **Node failure / OOM** skips `preStop` and TERM; durable work must still survive abrupt crashes.
- **Overly long `terminationGracePeriodSeconds`** stalls node maintenance/rollouts and leaves mixed versions running longer.
- When multiple Pods terminate simultaneously, watch **remaining available replicas** and capacity—do not assume PDB handles every disruption type.

## 11. ACK ALB Ingress: Backend Deregistration and Connection Draining

### 11.1. Sample Ingress Configuration

~~~yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: enrollment-lab
  namespace: learning-lab
  annotations:
    alb.ingress.kubernetes.io/connection-drain-enabled: "true"
    alb.ingress.kubernetes.io/connection-drain-timeout: "20"
spec:
  ingressClassName: alb
  rules:
    - host: enrollment-lab.example.invalid
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: enrollment-lab
                port:
                  number: 80
~~~

**Illustrative example only**, not a production-ready Ingress. Requires an ALB Ingress controller, ALB instance, domain, TLS, health checks, and RAM permissions configured; `example.invalid` is a placeholder. Check `connection-drain-timeout` against your **controller version and Region**; 2026 ACK docs cover `alb.ingress.kubernetes.io/connection-drain-enabled` and `-timeout`. The 20-second value is for lab use; **there is no promise ALB finishes draining before the Pod exits**.

### 11.2. Do Not Confuse These Four Timers

| Timer | Owner | Controls |
| --- | --- | --- |
| `preStop` sleep | kubelet/container | Wait before sending TERM, aiding deregistration propagation |
| `terminationGracePeriodSeconds` | Kubernetes/kubelet | Max graceful stop window before force kill |
| ALB `connection-drain-timeout` | Alibaba Cloud ALB | Drain window for existing backend connections per feature |
| Spring `timeout-per-shutdown-phase` | Spring `LifecycleProcessor` | Per-phase shutdown budget |

**Timers are independent—never add "Kubernetes 75 + ALB 20" assuming 95 seconds of process life.** Endpoint `ready=false` helps halt new traffic, yet ALB updates have propagation lag. ALB connection draining does not replace web-server draining, and Spring graceful shutdown does not replace ALB routing updates.

### 11.3. Readiness Gates and ALB Health Checks

**ACK ALB Ingress high availability best practices** recommend:

- Configuring a Pod **`readinessProbe`** on an appropriate endpoint.
- Ensuring **ALB health checks** target the right backend, port, and path; ALB checks are separate from kubelet probes.
- Using **`readinessGate`** when supported by the ALB controller and topology so Pods count as Ready only after the load balancer marks them ready for traffic.
- Adding **`preStop`** for backend deregistration and draining.
- Verifying rollout behavior on a **real cluster**; exact `readinessGate` condition/annotation names vary by controller version.
- Keeping liveness independent of RDS so a DB blip does not restart every Pod.

### 11.4. When Do 502/504 Errors Occur?

- **502:** ALB forwards a request to a backend that already closed or reset the connection during the Pod termination ↔ backend deregistration race.
- **504:** An in-flight request fails to complete before route/proxy/application timeouts—sometimes after DB side effects already committed.
- **503:** The app or ALB explicitly rejects traffic due to draining, unhealthy targets, or zero healthy backends.
- WebSocket/gRPC clients may suffer dropped connections; implement reconnect/resume logic.
- **Never blame every 5xx on SIGTERM**: check networking, RDS timeouts, TLS, health checks, or buggy releases.

Inspect **ALB access logs + controller logs + Pod `Terminating` timestamps + JVM shutdown start/end** to confirm races rather than guessing from HTTP status codes alone.

### 11.5. Conditions to Minimize Downtime (Though Zero Errors Cannot Be Guaranteed)

- At least one other **healthy ready backend** remains while the old Pod terminates.
- New Pods pass startup/readiness and ALB health checks **before** old Pods exit.
- The controller updates the server group within the `preStop` sleep window.
- The server has enough grace budget to complete already accepted requests.
- Callers execute **idempotent retries / status lookups** if responses drop.
- No unexpected node/network crashes occur outside normal termination.

Even when all hold, **forced deletions, host OOMs, or network partitions** can still cause errors. Track **SLOs/alerts** instead of promising absolute "zero downtime."

## 12. ECS Instances and systemd: SIGTERM Before Stop/Restart

### 12.1. Normal ECS Stop vs. Force Stop

**Elastic Compute Service: Stop an instance** docs specify:

- Normal **Stop** asks the OS to stop services and shut down cleanly.
- **Force Stop** cuts power immediately (like pulling the cord), risking loss of unflushed data.
- Instances stuck in **Stopping** can take time if OS services hang; docs note forced termination/restart can occur after roughly 10–20 minutes on hung shutdowns.
- Stop billing depends on **subscription / pay-as-you-go / standard / economical mode**; not every Stop stops all charges.
- **Spot instances** face reclamation without restart guarantees; never treat Shutdown Hooks as sole durability protection.

**Conclusion:** if an app must drain traffic before an ECS instance stops, integrate **ALB/server group/registry draining** ahead of the Stop command rather than relying on OS shutdown alone.

### 12.2. Sample systemd Service Unit

~~~ini
[Unit]
Description=Learning enrollment Spring Boot service
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=learning
Group=learning
WorkingDirectory=/opt/learning
EnvironmentFile=/etc/learning/enrollment.env
ExecStart=/usr/bin/java -jar /opt/learning/enrollment-service.jar
KillSignal=SIGTERM
KillMode=control-group
TimeoutStopSec=75s
Restart=on-failure
RestartSec=5s
SuccessExitStatus=143

[Install]
WantedBy=multi-user.target
~~~

**Example systemd unit only**; create the `learning` user, directory/JAR/env permissions, and verify OS version. `ExecStart` invokes `java` directly without a signal-swallowing `sh -c`. When `ExecStop` is omitted, systemd sends `SIGTERM` (or `KillSignal`) on stop and waits `TimeoutStopSec` before force-killing. If adding a custom `ExecStop`, beware **it consumes the shutdown budget**; never write a blocking `ExecStop` that triggers SIGKILL before Spring graceful cleanup finishes.

`SuccessExitStatus=143` handles setups returning exit 143 on signal; unnecessary if systemd already recognizes clean SIGTERM exit. `Restart=on-failure` does not restart after intentional administrative stops. During full ECS OS shutdown, global OS stop limits apply independently of a single unit's `TimeoutStopSec`; never assume 75s is guaranteed across whole-instance shutdowns.

### 12.3. Procedure Before Stopping an ECS Application Node

1. Confirm the ECS instance is **not a shared ACK worker node**; for ACK nodes, follow approved Kubernetes cordon/drain workflows.
2. Confirm the ALB/SLB server group has **other healthy backends**.
3. **Deregister/drain the node** from ALB/CLB/service registry and wait for routing propagation.
4. Halt new scheduled/leased jobs and fail over leader leases to another node.
5. Run `systemctl stop` via change procedure or use **normal ECS Stop** after pre-draining where operationally appropriate.
6. Watch `journalctl`, app shutdown logs, RDS/MQ in-flight counts, and thread counts.
7. After exit, verify no incomplete business side effects remain and broker redelivery works.
8. Stop the ECS instance per change plan; **never use Force Stop to rush labs**.
9. Verify billing, stop mode, and ephemeral data handling—Stop is not Release.
10. Start replacement/rollback and re-register healthy backends only after startup/readiness pass.

### 12.4. How systemd and Pods Differ

| Aspect | ECS / systemd | ACK Pod |
| --- | --- | --- |
| Signal issuer | systemd service stop / OS shutdown | kubelet / container runtime |
| Primary deadline | `TimeoutStopSec` + OS shutdown time | `terminationGracePeriodSeconds` |
| Route draining | Must explicitly coordinate ALB/registry | EndpointSlice/controller handles asynchronously |
| Spring graceful | Same JVM `SIGTERM`/context lifecycle | Same JVM `SIGTERM`/context lifecycle |
| Forced termination | Force Stop / host crash | SIGKILL / force delete / OOM |
| Process management | systemd main PID / cgroups | Container PID 1 / image `ENTRYPOINT` |
| Recovery | systemd restart / ASG replacement | ReplicaSet / Deployment rescheduling |
| Business durability | RDS/MQ/outbox/idempotency | RDS/MQ/outbox/idempotency |

**Never blindly port Pod `preStop` YAML to systemd or `TimeoutStopSec` to Pod specs**; respect each environment's controller.

## 13. Preventing Data Loss When the JVM Is Killed Mid-Operation

### 13.1. Four+ Failure Windows for `POST /enrollments`

| SIGTERM/SIGKILL Timing | DB/MQ State | Risk | Safeguard |
| --- | --- | --- | --- |
| Before receiving request | No work started | Client gets error and retries | Route to another healthy Pod |
| After receipt, before RDS commit | Transaction rolls back on connection drop | Partial attempt | Local DB TX + unique keys |
| After RDS commit, before HTTP response | Business row committed | Caller times out and retries duplicate | Stable idempotency key / status lookup |
| After DB commit, before MQ publish | Order row exists, event unsent | Lost enrollment event | Transactional outbox |
| After MQ processing, before broker ACK | DB effect committed | Broker redelivery duplicates work | Inbox / dedupe / event ID |
| After external PSP charge, before DB update | Payment succeeded | Double charge on new retry | Provider idempotency / ledger / reconciliation |

### 13.2. Minimal Lab Schema

~~~sql
-- For an approved LAB RDS MySQL instance.
CREATE TABLE enrollment_jobs (
  job_id VARCHAR(64) NOT NULL PRIMARY KEY,
  tenant_id VARCHAR(64) NOT NULL,
  idempotency_key VARCHAR(128) NOT NULL,
  status VARCHAR(24) NOT NULL,
  requested_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  UNIQUE KEY uq_job_attempt (tenant_id, idempotency_key)
) ENGINE=InnoDB;

CREATE TABLE event_outbox (
  event_id VARCHAR(128) NOT NULL PRIMARY KEY,
  aggregate_id VARCHAR(64) NOT NULL,
  type VARCHAR(64) NOT NULL,
  payload JSON NOT NULL,
  state VARCHAR(16) NOT NULL DEFAULT 'PENDING',
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  KEY ix_outbox_pending (state, created_at)
) ENGINE=InnoDB;
~~~

Within one local transaction, write and commit both `enrollment_jobs` and `event_outbox`; a dispatcher publishes events afterward. Because brokers deliver **at least once**, consumers need a durable processed-event table for deduplication. Do not try to "flush the entire outbox inside `preStop`" before allowing the Pod to exit; a new worker can continue. **Never store unique job IDs solely in RAM hoping a shutdown hook saves them before exit.**

### 13.3. Adding More Grace Time Does Not Solve Unknown Outcomes

If RDS committed yet the HTTP response died in a Pod SIGKILL, the client might retry 10 seconds, 1 minute, or a day later. Whether grace is **30 or 300 seconds**, you still need an idempotency key and state lookup endpoint. Longer grace only reduces lost responses on normal shutdowns—**it never eliminates host failures**.

### 13.4. Handing Off Long-Running Jobs Safely

For multi-minute video processing, course imports, or AI inference:

1. Persist a durable job with an idempotency key before returning 202.
2. Workers claim jobs using leases, visibility deadlines, and fencing.
3. Save step checkpoints and immutable OSS output keys incrementally.
4. On SIGTERM, **stop claiming new jobs** and finish or checkpoint within budget.
5. If time runs out, let the lease expire/redeliver with dedupe; never ACK before durable persistence.
6. New workers check completed steps/outputs before resuming work.
7. Use DLQs, reconciliation, and manual repair after max retries.
8. Never perform unguarded side effects like charging or notifying from a retryable step lacking a transaction key.

## 14. Lab A — Verifying SIGTERM with Local Spring Boot

### 14.1. Goal and Scope

This lab **needs no Alibaba Cloud account**: use Spring Boot 3.x, Java 17+/21, and Docker/Podman on a **private machine or sandbox**. Observe Java receiving `SIGTERM`, whether in-flight requests complete, Spring shutdown duration, and what changes when grace is too short. This **does not test RDS/ApsaraMQ durability**.

### 14.2. Slow-Request Simulation Endpoint

~~~java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public final class SlowLabController {
    private final AtomicInteger active = new AtomicInteger();

    @GetMapping("/lab/slow")
    public String slow() throws InterruptedException {
        int current = active.incrementAndGet();
        try {
            Thread.sleep(TimeUnit.SECONDS.toMillis(8));
            return "done; active-at-start=" + current;
        } finally {
            active.decrementAndGet();
        }
    }

    @GetMapping("/lab/active")
    public int active() {
        return active.get();
    }
}
~~~

**Lab use only:** `Thread.sleep` does not represent real DB transactions/commits. If interrupted, the HTTP response may fail. Never deploy this endpoint to production.

### 14.3. Sample Spring and Docker Config

~~~yaml
server:
  port: 8080
  shutdown: graceful
spring:
  lifecycle:
    timeout-per-shutdown-phase: 20s
management:
  endpoint:
    health:
      probes:
        enabled: true
~~~

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY enrollment-lab.jar /app/app.jar
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Build the JAR image via your lab workflow (**STEP 4 does not execute builds**). You may signal Java directly if Docker is unavailable.

### 14.4. Safe Operations on the Lab Container

~~~bash
# Terminal 1: only local owned image, loopback port.
docker run --rm -d --name graceful-lab -p 127.0.0.1:18080:8080 enrollment-lab:local

# Terminal 2: start slow 8s request and watch its response.
curl -v --max-time 20 http://127.0.0.1:18080/lab/slow

# Terminal 3: while request is in flight, stop with 30s grace.
docker stop --time 30 graceful-lab
~~~

**Never** run these against shared or production containers. Issue stop **after the slow request has actually started**. Because `docker stop` blocks until container exit, watch `curl`/logs in separate terminals.

### 14.5. Observations and Variations

| Test | Adjustment | Expected Behavior to Verify |
| --- | --- | --- |
| A1 | `server.shutdown=graceful`, stop time 30s | 8s slow request can return 200 within budget |
| A2 | `server.shutdown=immediate` | Request may reset or fail to finish |
| A3 | Stop timeout 1s | Container risks SIGKILL before request completes |
| A4 | Shell-form `ENTRYPOINT` | JVM may miss TERM due to PID 1 shell |
| A5 | Exec-form `ENTRYPOINT` | JVM receives stop signal and closes context |
| A6 | Uncheckpointed worker task | Exposes job loss on forced kill |

Record timestamps: `request_started`, `TERM_received/shutdown_started`, `last HTTP success`, `context_closed`, `process_exit`, exit reason, and total elapsed. **Never fabricate numbers**, and do not claim A1 always returns 200 across every runtime/server timing.

## 15. Lab B — ACK Rolling Update with ALB Ingress

### 15.1. Mandatory Prerequisites

| Component | Requirement |
| --- | --- |
| ACK | Approved cluster/namespace `learning-lab` |
| Deployment | `enrollment-lab`, ≥3 ready Pods if node capacity permits |
| ALB | Controller, lab Ingress, healthy backends, and logs |
| Spring | Graceful 25s, probes active |
| Pod | `preStop` 10s, `terminationGracePeriodSeconds` 75s |
| Traffic | Few requests/s, 8s slow endpoint, **never stress production** |
| Data | Test IDs only, zero real PII/payments |
| Cleanup | Only lab-owned resources |

### 15.2. Step 1 — Verify Baseline

- Check actual image/revision, `ENTRYPOINT`, Spring Boot version, and probes.
- Verify `kubectl get pods` Ready and ALB target group healthy.
- Verify Ingress `connection-drain-enabled` and ALB timeouts per supported features.
- Record timestamps/trace IDs, 200/502/503/504 rates, and current Pod in-flight counts.
- Confirm `maxSurge=1` has node capacity and a rollback plan exists.

### 15.3. Step 2 — Controlled Rolling Restart

~~~bash
# Only on ACK lab context; never run on shared production namespaces.
kubectl config current-context
kubectl -n learning-lab get deployment enrollment-lab
kubectl -n learning-lab get pods -l app=enrollment-lab -o wide
kubectl -n learning-lab rollout restart deployment/enrollment-lab
kubectl -n learning-lab rollout status deployment/enrollment-lab
kubectl -n learning-lab get pods -l app=enrollment-lab -w
~~~

As Pods terminate, record:

~~~text
T0        deletionTimestamp/EndpointSlice terminating
T0+...    ALB removes backend after asynchronous reconciliation
T0+10s    preStop sleep completes; container receives TERM
T0+...    Spring graceful shutdown / workers checkpoint
T0+...    DB/MQ/Redis/SDK clients close in dependency order
T0+...    Pod exit, or SIGKILL on grace expiry
~~~

**Timestamps are an observation framework, not pre-measured metrics.** EndpointSlice `ready=false` does not mean ALB removed the backend at T0.

### 15.4. Step 3 — Inspect Evidence

- ALB access/error logs per backend, latency, and 502/504 counts.
- Kubelet/events/Pod `lastState.terminated.reason` and exit code.
- Spring shutdown timestamps, phase timeouts, and active HTTP requests.
- MQ in-flight/unacked/redeliveries, RDS TX counts, pending outbox rows.
- New Pod readiness and ALB health prior to old Pod exits.
- For WebSocket/gRPC, test reconnect/resume separately.

**PASS only when** rollout stays stable, zero business effects are lost or duplicated, healthy backends remain throughout, and the app finishes/checkpoints per contract. Never claim "zero downtime" just because `kubectl rollout status` succeeded.

### 15.5. Step 4 — Vary One Variable at a Time

| Trial | `preStop` | Grace | What to Measure |
| --- | ---: | ---: | --- |
| Baseline | 0s | 30s | 502/504 errors before routing updates |
| B | 10s | 45s | ALB deregistration lag |
| C | 10s | 75s | Job and resource cleanup duration |
| D | 20s | 75s | Whether overly long sleep starves JVM budget |
| E | 10s | 75s | Durable outbox vs. RAM-only jobs |

Compare only inside a **lab environment** with representative traffic; tiny samples cannot predict production p99. Afterward, clean up **only** authorized lab Deployment/Ingress/ALB resources and check SLS/ACK/ALB billing.

## 16. Lab C — Spring Boot systemd on a Test ECS Instance

### 16.1. Preparation

A **dedicated** ECS instance (not an ACK worker node), unit `enrollment-lab.service` from section 12, lab JAR/configs, private endpoints, least-privilege IAM/RAM, backup/rollback plan, and approver. Force Stop is never needed in labs.

### 16.2. Inspecting the Unit and Sending SIGTERM via systemd

~~~bash
# Only on an authorized LAB ECS.
systemctl status enrollment-lab.service
systemctl show enrollment-lab.service -p MainPID -p TimeoutStopUSec
journalctl -u enrollment-lab.service -n 100 --no-pager

# Normal service stop sends TERM; waits up to configured TimeoutStopSec.
sudo systemctl stop enrollment-lab.service
journalctl -u enrollment-lab.service -n 150 --no-pager
~~~

**Measure** expectations: Java receives TERM, web drains, workers stop/checkpoint, dependencies close, and systemd marks the service stopped within `TimeoutStopSec`. If using a custom `ExecStop`, check whether it consumes budget. Never use `kill -9` or ECS Force Stop to "save time."

### 16.3. Optional: Normal ECS Stop After ALB Deregistration

Only when the instance **can stop without impacting others** and is authorized: drain from ALB/server group, wait for in-flight requests, and trigger **normal ECS Stop** in the Console. Distinguish stopping the instance from stopping one service; the OS stops multiple services with separate global limits. After restart, check readiness/HA, MQ redelivery, absence of duplicate orders, and network/TLS access. Without full permissions, **a `systemctl stop` lab on the service suffices**.

### 16.4. Acceptance Evidence

| Item | Evidence |
| --- | --- |
| Correct Main PID | Process tree / `systemd show` |
| Signal | Spring shutdown log timestamps |
| Deadline | `TimeoutStopSec` + elapsed time |
| Routing | ALB backend deregistered prior to stop |
| Data | Durable jobs/outbox/replay, zero duplicate effects |
| Dependencies | DB/MQ/SDKs closed after in-flight completion |
| Restart | Startup + readiness + functional smoke test |
| Security | Zero public DB/secret/log leaks |
| Cost | ECS stop mode, storage/ALB/SLS billing verified |

## 17. Monitoring and Troubleshooting

### 17.1. Minimum Dashboard

| Layer | Metrics to Measure | Meaning |
| --- | --- | --- |
| ACK/ECS | Terminating timestamps, exit reasons, grace, restarts | Normal stop vs. kill/OOM |
| ALB | Backend dereg latency, draining connections, 502/503/504 | Traffic routing races |
| Spring HTTP | In-flight count, accepted/rejected new requests, p95 | Graceful request handling |
| Lifecycle | Shutdown start/end, elapsed phases, hook failures | Bean/resource stop order |
| Executors | Active/queued, checkpoint age, rejections | Work durability |
| MQ | In-flight/unacked/offset lag/retries/DLQ | At-least-once redelivery |
| RDS/Hikari | Active/idle/pending, open TXs, errors | Closed pool too early? |
| Redis/OSS | In-flight jobs/lease TTL/upload state | Checkpoints/recovery |
| SLS/APM | Last export/flush, traces with Pod UID | Observability intact |
| Business | Duplicate order/payment counts, oldest outbox age | End-to-end correctness |
| Cost | ACK surge capacity, ALB, log retention | Rollout cost |

### 17.2. Structured Shutdown Log (Reference Schema)

~~~json
{
  "event": "graceful_shutdown",
  "service": "enrollment-service",
  "pod_uid": "pod-lab-21",
  "reason": "SIGTERM",
  "phase": "workers_drain",
  "shutdown_elapsed_ms": 13200,
  "inflight_http": 0,
  "inflight_jobs": 1,
  "mq_unacked": 1,
  "db_transactions_open": 0,
  "status": "CHECKPOINT_PENDING"
}
~~~

This is not auto-generated by an SDK. Never log raw JWTs, database passwords, RAM/STS tokens, user PII, or payment payloads. **Missing a `shutdown_complete` log may mean SIGKILL or an interrupted log exporter**; cross-check kubelet, systemd, RDS, and MQ.

### 17.3. Symptoms and Root Causes

| Symptom | Hypothesis | How to Investigate / Fix |
| --- | --- | --- |
| Exit 137 | Grace expired / SIGKILL / OOM | Pod `lastState`/events, node OOM |
| Exit 143 with 502s | TERM reached JVM before ALB dereg | `preStop` delay, backend logs |
| `preStop` failed | Missing shell / command permission | Image command/version, kubelet events |
| `preStop` hung | Hook made unbounded network call | Bound waits, avoid external calls |
| Missing Spring shutdown logs | PID 1 shell, SIGKILL, JVM crash | `ENTRYPOINT`, process tree |
| Shutdown phase exceeds grace | Hanging bean stop / many sequential phases | Measure lifecycle phases, bound awaits |
| `@PreDestroy` logged yet job lost | RAM-only task / early ACK | Durable queue / inbox / outbox |
| Hikari closed before workers | Wrong lifecycle ordering | `SmartLifecycle` phases / bean dependencies |
| MQ duplicates after rollout | Lost offset/ACK | Stable event ID, consumer dedupe |
| Payment/order duplicate | HTTP response lost post-commit | Stable idempotency key / state lookup |
| ALB sends requests after `ready=false` | Controller lag / keep-alive connections | ALB drain, readiness, `preStop` |
| WebSocket drops | No graceful close/reconnect | Close 1001, resume tokens |
| gRPC errors | GOAWAY / stream cancellation / deadlines | Proper gRPC graceful stop |
| Probe restart storm | Liveness depends on external DB | Decouple liveness from readiness |
| Rollout stuck | Surge capacity / readiness / overly long grace | Deployment events / quotas |
| systemd times out | `ExecStop` hangs / worker deadlock | Journal, `TimeoutStopSec` |
| SLS misses final logs | Exporter flush interrupted | Timeout alignment and external evidence |
| Cost spike | Surging Pods/ALB/logs | Resource inventory and billing |

### 17.4. 14-Step Runbook

1. Identify Region, ACK cluster/namespace/Pod UID, or ECS instance/unit.
2. Classify normal TERM, force delete, `OOMKilled`, ECS Force Stop, or JVM crash.
3. Collect Terminating/`preStop`/SIGTERM/app exit timestamps.
4. Verify JVM PID 1 or systemd `MainPID`/`KillSignal`.
5. Check Boot version, `server.shutdown`, and phase timeouts.
6. Correlate ALB backend deregistration with 502/504 errors.
7. Check remaining healthy Pods and readiness/liveness/startup probes.
8. Inspect in-flight HTTP/gRPC/WebSocket/SSE and deadlines.
9. Check workers/`@Scheduled`/MQ consumer unacked counts and checkpoints.
10. Verify RDS/Redis/SDK clients closed *after* business work, not before.
11. Audit unknown commits, idempotency ledgers/outbox/inbox, and external payments.
12. Check Pod grace vs. `preStop` and phase budgets; avoid bumping timeouts blindly.
13. Roll back the release/config in lab or per production change workflow on regression.
14. Write postmortem: root cause, business impact, error budget, lost/duplicate effects, cost, and preventive tests.

### 17.5. What Never to Do

- Never Force Stop ECS or delete Pods with `--force --grace-period=0` just to speed up rollouts with non-idempotent jobs.
- Never call `System.exit(0)` while requests or transactions are active.
- Never strip auth/TLS or open public endpoints for `preStop` or internal draining.
- Never ACK brokers before DB commits or wipe DLQs just to turn dashboards green.
- Never wait on hour-long video jobs inside Pod grace; use durable jobs.
- Never close Hikari/Redis/MQ before business workers have actually stopped.
- Never put unbounded network calls inside `preStop` or create circular waits between shutdown hooks.
- Never treat exit code 143 as proof that all data flushed cleanly.

## 18. Security, Cost, and Operational Criteria

### 18.1. Permissions and Securing Shutdown Operations

- `preStop` runs with the container's process privileges; never use it to fetch secrets from public sources or invoke commands needing RAM admin rights.
- If exposing `/internal/drain`, keep it **non-public**, protected by authentication/authorization and network policies; bind to loopback only if the hook runs in the same container.
- Never embed DB passwords, RAM AccessKeys, STS tokens, or bearer tokens inside `lifecycle.exec.command`, because Pod specs/events are readable by anyone with workload view permissions.
- Enforce ACK namespace isolation, least-privilege ServiceAccounts/Cloud RAM, and Secrets Manager / Kubernetes Secrets per policy.
- When closing Java OSS/OpenAPI SDKs, never log full signed URLs, `Authorization` headers, credential chains, or learner PII.
- When cleaning up Kubernetes resources, delete only lab-owned IDs; **never delete shared ALBs, namespaces, VPCs, RDS instances, or log projects**.
- Never run privileged init containers or `hostPath` scripts to signal another Pod's PIDs just to "force graceful shutdown."
- Prevent callers from choosing arbitrary `Idempotency-Key`s outside verified tenant scopes: unique keys must bind to server-verified tenant/user identity.

### 18.2. Cost and Latency Impact of Longer Grace Periods

\[
C_{\text{rollout}} \approx C_{\text{extra Pods/nodes during surge}}+
C_{\text{ALB/ingress connections}}+
C_{\text{MQ/RDS/Redis overlap}}+
C_{\text{monitoring logs}}+
C_{\text{operator time}}.
\]

This is a **decision model**, not an Alibaba Cloud price list. On ACK, `maxSurge=1` keeps an extra Pod consuming CPU/memory during rollouts; if nodes lack capacity, nodes must scale out or Pods stay Pending. Long `terminationGracePeriodSeconds` and `preStop` sleeps keep old Pods lingering, lengthening rollouts and extending connection/log overlap.

Yet overly short grace causes **502/504 errors, lost work, and support incidents** that cost far more. Base timers on **p95/p99 of actual request durations, ALB deregistration, MQ lease/ACK, and lifecycle phases**, tested via failover—not billing seconds alone.

### 18.3. Pre-Production GO/NO-GO Checklist

| Check | GO Condition |
| --- | --- |
| Container process | Exec-form `ENTRYPOINT`/signal forwarding, right PID 1 |
| JVM/Boot version | Explicit graceful settings, phase timeouts verified |
| Kubernetes lifecycle | `preStop` + grace + margin sufficient; no forced deletions |
| Traffic routing | ALB health checks / readiness gates / draining verified |
| Capacity | ≥ desired healthy replicas across `maxUnavailable`/`maxSurge` |
| Long connections | SSE/WebSocket/gRPC reconnect/resume designed |
| In-flight HTTP | Bounded operation deadlines + idempotency |
| Job durability | Accepted jobs saved to RDS/MQ before 202 |
| MQ consumers | ACK after durable effect; redelivery/inbox tested |
| DB/Redis/SDK | Resource closure follows business worker completion |
| Shutdown order | Phases measured, deadlock-free, callback invoked |
| Metrics/logs | Start/end, errors, Pod reason, 502/504, business state tracked |
| ECS path | systemd `TimeoutStopSec` + ALB pre-drain |
| Security | No exposed internal drain or credential leaks |
| DR | Survives SIGKILL/OOM via data recovery and replay |
| Billing | Surge Pods/ALB/logs/extra nodes budgeted |
| Rollback | Version and config revert rehearsed |

**NO-GO** if any critical operation lives solely in RAM after returning 202, if `preStop + shutdown phases` exceed grace, or if pipelines confuse lost `COMMIT` responses with rollbacks.

## 19. Case Study: Updating `enrollment-service` During Peak Hours

### 19.1. Assumptions

An online learning platform:

- ACK Deployment has **4 Pods**, each Spring Boot handling enrollments via **ALB Ingress**.
- RDS MySQL stores orders/outbox; RocketMQ consumers grant entitlements; Tair holds caches.
- `POST /enrollments` typically takes **200 ms**, though p99 hits **12 seconds** on hot inventory rows.
- A batch processing job takes **35 seconds**, previously queued only in `ThreadPoolExecutor` RAM.
- ALB server group rollout propagation has p95 **6 seconds**, p99 **14 seconds** (assumed numbers).
- Deployment uses `preStop sleep 10` and `terminationGracePeriodSeconds=30`.
- Spring phase timeout is `25s` and a worker cleanup can need `15s`.
- `server.shutdown=graceful` was just enabled, yet the Docker image still uses shell-form `ENTRYPOINT java -jar ...`.
- Clients receiving 504 auto-retry `POST` with a **new `orderId`**, risking duplicate enrollments.

All case numbers are **hypothetical design-practice figures**, not Alibaba Cloud benchmarks.

### 19.2. Why Is the Current Configuration Unsafe?

Budget-wise, if phases run sequentially:

\[
10_{\mathrm{preStop}}+
25_{\mathrm{HTTP}}+
15_{\mathrm{worker}}+
5_{\mathrm{close}}+
10_{\mathrm{margin}}=65\ \mathrm{seconds}.
\]

Grace is only **30 seconds** ⇒ kubelet can SIGKILL before Spring or worker cleanup finishes. Moreover, ALB p99 propagation **14s** > `preStop` **10s**, so a tail of requests still reaches backends already receiving TERM. Shell-form `ENTRYPOINT` risks the JVM **never receiving TERM**; the 35s RAM-only job cannot survive Pod termination. Client retries with fresh keys create duplicate orders regardless of 30s vs. 75s grace.

### 19.3. Options to Compare

| Solution | Effect | Drawback |
| --- | --- | --- |
| Raise grace 30→90s and `preStop` 10→17s | Adds budget for ALB and request drain | Longer rollouts; still cannot save OOM/SIGKILL |
| Move 35s job to durable ApsaraMQ/RDS outbox, checkpoint in 10s | Lets Pods stop fast and safely while another worker resumes | Needs inbox/dedupe, queue monitoring, retry semantics |
| Combine both with measurement | Cuts 502s and protects long jobs | Added complexity and cost |
| Only bump Spring phase 25→60s | Gives Spring more time (if Pod survives) | **Ineffective** while Pod grace stays 30s |

The sound design usually **combines both**: exec-form Docker, Pod grace sized to measured ALB + web drain + cleanup, and durable queues/outbox for long jobs. Never stretch grace indefinitely as a substitute for queues and replay.

### 19.4. Improved Design

~~~mermaid
flowchart LR
  USER["Client with stable Idempotency-Key"] --> ALB["ALB Ingress, drain"]
  ALB --> API["Spring Boot Pods on ACK"]
  API --> TX["RDS TX: order + outbox"]
  TX --> DB["RDS MySQL"]
  TX --> PUB["Outbox dispatcher"]
  PUB --> MQ["ApsaraMQ message"]
  MQ --> WORKER["Consumer with durable dedupe"]
  WORKER --> ENT["Enrollment entitlement"]
  K8S["Pod Terminating"] -.-> PRE["preStop and TERM"]
  PRE -.-> API
  OBS["CloudMonitor/SLS"] -.-> ALB
  OBS -.-> API
  OBS -.-> WORKER
~~~

- Exec-form image so TERM reaches the JVM.
- Explicit Spring graceful shutdown and tested lifecycle phase ordering.
- `preStop` delay backed by ALB metrics, Pod grace with sufficient margin.
- `maxUnavailable: 0` / `maxSurge: 1` where capacity and healthy replacements exist.
- Never keep 35s batch jobs in RAM after returning 202; use durable queues/outbox.
- Consumers ACK post-DB commit using stable event IDs and idempotent redelivery.
- Stable enrollment keys on `POST`; when HTTP responses drop, look up existing orders.
- WebSocket/gRPC endpoints use reconnect/resume instead of waiting on infinite streams.
- Dashboards track Pod exits 137/143, 502/504 rates, and business duplicate counts.

### 19.5. Exercises for Learners

1. Compute total stop time if `preStop`=17s, HTTP=25s, worker checkpoint=10s, close=5s, margin=10s.
2. If total is 67s, should grace be 70s or 90s? What else must be verified?
3. How does Docker shell-form `ENTRYPOINT` affect signals reaching the JVM? Propose the fixed Dockerfile.
4. Why cannot Spring `@PreDestroy` replace ALB draining?
5. Distinguish EndpointSlice `ready=false` from ALB server-group deregistration.
6. When 504 occurs after an RDS commit, why is retrying with a new `orderId` dangerous?
7. Design the unique key and outbox for an enrollment attempt.
8. Diagram RocketMQ redelivery when a consumer is killed before ACK.
9. Choose shutdown order across HTTP, workers, MQ clients, RDS, and logs.
10. Compare cost and availability across 30s, 75s, and 90s grace periods.
11. Design readiness/liveness without cascading restarts during RDS outages.
12. Define pre/post-rollout alert metrics to detect regressions.
13. Explain why Pod exit 137 alone is insufficient to conclude OOM.
14. If a `preStop` script takes 50s and grace=60s, how much max time remains for Java?
15. During ECS Force Stop, what still protects work?
16. List lab evidence required to approve production rollout.

### 19.6. Exercise Rubric

| Criterion | Passing Evidence |
| --- | --- |
| Signals | Understands TERM/KILL/PID 1; never promises hooks on SIGKILL |
| Lifecycle | `preStop` and Spring phases accounted inside shared grace |
| Traffic | EndpointSlice/ALB propagation and drain measured |
| Spring | Accurate graceful shutdown and readiness vs. liveness |
| Resource order | Workers finish/checkpoint before DB/MQ close |
| Durability | Stable keys, outbox/inbox, redelivery |
| Failure handling | Unknown commit outcomes never retried blindly |
| ECS | systemd `TimeoutStopSec` and normal vs. forced Stop |
| Observability | Exit reasons + metrics + business invariants |
| Safety | Approved labs only; zero secret leaks |
| Economics | Quantitative RTO/rollout/cost trade-offs |

## 20. Self-Check Questions

1. How does `SIGTERM` differ from `SIGKILL` regarding cleanup?
2. Why is exit code 137 alone insufficient to conclude `OOMKilled`?
3. What is the default grace period for normal Pod deletion?
4. Does `preStop` run before or after the stop signal?
5. Does `preStop` have an independent budget outside `terminationGracePeriodSeconds`?
6. When `preStop` is still running at grace expiry, can Kubernetes grant a slight extension, and should you rely on it?
7. What `ready` condition does a Terminating EndpointSlice carry?
8. Does EndpointSlice `ready=false` mean ALB stops sending traffic immediately?
9. Why can shell-form Docker `ENTRYPOINT` block Java from receiving TERM?
10. What does an exec-form Docker `ENTRYPOINT` for a JVM look like?
11. Do JVM shutdown hooks run on host power loss?
12. Do `@PreDestroy` and JVM shutdown hooks share lifecycle ordering?
13. What must `SmartLifecycle.stop(Runnable)` do with its callback?
14. In Spring `SmartLifecycle`, do higher phases normally stop before or after lower phases?
15. What is Spring Boot 3.5's default for graceful shutdown?
16. Is `spring.lifecycle.timeout-per-shutdown-phase` the total JVM shutdown timeout?
17. When Undertow shuts down gracefully, what status code may new requests receive?
18. Should a liveness probe query RDS on every check?
19. How do liveness and readiness differ in purpose?
20. Are `preStop sleep 10` and 25s Spring drain sufficient inside `grace=30s`?
21. Does ALB connection drain timeout force Kubernetes to keep a Pod alive?
22. What capacity does `maxSurge: 1` require?
23. Does a PDB replace `maxUnavailable` on a Deployment RollingUpdate?
24. How should HTTP keep-alive be handled while draining?
25. Which WebSocket close code fits a server Going Away?
26. Which cursor prevents lost events on SSE reconnect?
27. What HTTP/2 mechanism supports graceful gRPC stream termination?
28. Why not return 202 when a job is only submitted to an in-memory queue?
29. Should an MQ consumer ACK before or after committing to the business DB?
30. After a lost ACK, can redelivery cause duplicate side effects?
31. Should `HikariDataSource.close()` run before MQ workers finish committing?
32. With Spring `ThreadPoolTaskExecutor`, does shutdown wait guarantee all network writes are safe?
33. When SIGTERM hits a Pod processing a payment, what is the idempotency key for?
34. Why does a longer grace period fail to eliminate lost `COMMIT` responses from host crashes?
35. How does normal ECS Stop differ from Force Stop?
36. What does systemd `TimeoutStopSec` control?
37. When an ECS instance is an ACK worker node, what should happen before stopping it?
38. Why is having `preStop` call a public HTTP endpoint with a token dangerous?
39. Which metrics confirm 502s came from delayed ALB deregistration?
40. What lab evidence proves graceful shutdown worked?
41. How should termination be designed for a 35s job whose checkpoint takes 8s?
42. Should `--force --grace-period=0` be used to speed up production rollouts?
43. Why might the `shutdown_complete` log be missing on SIGKILL?
44. Which resources should close only after business jobs finish?
45. Why does a Pod exiting with 143 not guarantee zero duplicate orders?

**Answer hints:** (1) TERM allows normal cleanup, KILL does not; (2) could also be timeout/forced kill; (3) 30s; (4) before; (5) no; (6) slight extension in specific cases, never rely on it; (7) false; (8) no; (9) shell parent doesn't forward; (10) `ENTRYPOINT ["java","-jar","/app/app.jar"]`; (11) no; (12) not guaranteed; (13) invoke exactly once after stop; (14) normally before; (15) enabled; (16) no, per phase; (17) 503; (18) no; (19) traffic admission vs. process recovery; (20) no; (21) no; (22) node CPU/memory/quota; (23) no; (24) drain/stop accepting new within budget; (25) 1001; (26) `Last-Event-ID`/event sequence; (27) GOAWAY/resume/deadline; (28) lost on SIGKILL; (29) after; (30) yes; (31) no; (32) no, durable checkpoints needed; (33) prevent double charges; (34) crashes bypass hooks; (35) graceful OS shutdown vs. hard power-off; (36) service stop wait before kill; (37) cordon/drain per K8s/PDB; (38) token leakage/auth bypass; (39) Pod TERM vs. ALB backend removal vs. HTTP 502 timestamps; (40) app logs + in-flight completion + no duplicate effects, not exit code alone; (41) durable job + checkpoint; (42) no; (43) exporter/process killed; (44) owned datasources/SDKs/MQ clients; (45) response may be lost after commit.

## 21. Summary and Official References

### 21.1. Ten Core Principles

1. **SIGTERM is an opportunity, not a guarantee.** SIGKILL, OOM, and forced power-offs bypass JVM shutdown hooks.
2. **Get PID 1 right.** Use exec-form `ENTRYPOINT` or a signal-forwarding init wrapper.
3. **Follow the ACK sequence:** `Terminating`, async EndpointSlice/ALB updates, `preStop`, TERM, Spring close, SIGKILL on expiry.
4. **One shared budget:** `preStop`, HTTP drain, worker checkpoints, closes, and margin all fit inside `terminationGracePeriodSeconds`.
5. **Graceful Spring Boot** requires checking versions and per-phase timings; `@PreDestroy` does not replace routing updates.
6. **ALB connection draining and readiness** narrow races but do not prevent every lost request; monitor 502/504s.
7. **Close in dependency order:** halt new intake, finish/checkpoint, MQ commit/ACK, close outbound clients and RDS/Redis, flush logs last.
8. **Never trust RAM-only jobs:** durable outbox/MQ + idempotent consumers and checkpoints defend against SIGKILL.
9. **Normal ECS Stop differs from Force Stop**; systemd `TimeoutStopSec` does not replace ALB pre-draining or business recovery.
10. **Measure business correctness:** track in-flight requests, exit reasons, ALB logs, unknown commits, and duplicate effects—not just that the JVM exited.

### 21.2. Official Kubernetes and Docker Docs

- [Kubernetes — Pod termination: grace, preStop, TERM/KILL, and terminating EndpointSlice](https://kubernetes.io/docs/concepts/workloads/pods/pod-termination/)
- [Kubernetes — Container lifecycle hooks](https://kubernetes.io/docs/concepts/containers/container-lifecycle-hooks/)
- [Kubernetes — Deployments, RollingUpdate, maxUnavailable/maxSurge](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)
- [Kubernetes — Liveness, readiness and startup probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/)
- [Kubernetes — Pod and Endpoint termination flow](https://kubernetes.io/docs/tutorials/services/pods-and-endpoint-termination-flow/)
- [Docker — Dockerfile ENTRYPOINT exec vs shell form and signal forwarding](https://docs.docker.com/reference/dockerfile/)
- [Docker — JSON arguments recommended for signal handling](https://docs.docker.com/reference/build-checks/json-args-recommended/)

### 21.3. Spring Boot, Spring Framework, and Spring Kafka

- [Spring Boot 3.5 — Graceful shutdown, embedded servers, and per-phase timeout](https://docs.spring.io/spring-boot/3.5/reference/web/graceful-shutdown.html)
- [Spring Boot 3.5 — Actuator availability, readiness/liveness, and graceful shutdown](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html)
- [Spring Boot 3.3 — Graceful shutdown explicit configuration](https://docs.spring.io/spring-boot/3.3/reference/web/graceful-shutdown.html)
- [Spring Framework — SmartLifecycle.stop(Runnable) and phases](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/context/SmartLifecycle.html)
- [Spring Kafka — Listener container properties, shutdownTimeout/stopImmediate](https://docs.spring.io/spring-kafka/reference/kafka/container-props.html)
- [Spring Kafka — Async listener results during shutdown](https://docs.spring.io/spring-kafka/reference/kafka/receiving-messages/async-returns.html)

### 21.4. Alibaba Cloud ACK, ALB, and ECS

- [Alibaba Cloud ACK — preStop reduces 502/504 during ALB Ingress rolling updates (2026-06-16)](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/use-prestop-hook-to-implement-smooth-offline-pods-during-the-rolling-upgrade-of-alb-ingress-backend-pods)
- [Alibaba Cloud ACK — ALB Ingress high availability best practices (2026-06-17)](https://help.aliyun.com/en/ack/ack-managed-and-ack-dedicated/user-guide/alb-ingress-high-availability-best-practices)
- [Alibaba Cloud ACK — ALB Ingress advanced settings and connection draining](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/advanced-alb-ingress-configurations)
- [Alibaba Cloud ECS — Stop vs Force Stop, OS shutdown, and billing (2026-04-28)](https://www.alibabacloud.com/help/en/ecs/user-guide/stop-an-instance)
- [Alibaba Cloud ECS — Troubleshoot instance stuck in Stopping](https://www.alibabacloud.com/help/en/ecs/support/troubleshooting-and-resolution-to-instance-issues-in-the-stopping-state)
- [systemd — TimeoutStopSec, KillSignal and service stop semantics](https://www.freedesktop.org/software/systemd/man/255/systemd.service.html)
- [Alibaba Cloud ApsaraMQ for RocketMQ](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/)
- [Alibaba Cloud CloudMonitor](https://www.alibabacloud.com/help/en/cloudmonitor/)
- [Alibaba Cloud Simple Log Service (SLS)](https://www.alibabacloud.com/help/en/sls/)
- [Alibaba Cloud Container Service for Kubernetes (ACK)](https://www.alibabacloud.com/help/en/ack/)

**Before production:** verify **Kubernetes/ACK/ALB controller/Boot/JDK/image versions, lifecycle settings, readiness/health checks, MQ/DB/SDK shutdown APIs, and regional billing**, then run an **authorized rolling update / instance drain lab** measuring **shutdown elapsed + ALB error rates + business invariants**. **Never run force kills or production Stops just to test material from this lesson.** Content belongs to STEP 4, prior to STEP 6 testing/Content QA.
