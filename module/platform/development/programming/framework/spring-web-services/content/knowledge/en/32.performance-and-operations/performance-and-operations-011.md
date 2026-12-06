# Graceful Shutdown, Connection Reclamation, and Handling In-Flight Requests

> **Chapter:** Performance and Operations  
> **Module:** SPRING_WEB_SERVICES — contract-first SOAP service development with Spring Web Services, XSD/WSDL design, JAXB mapping, building endpoints and SOAP clients; handling SOAP Faults, interceptors, XML security, WS-Security, certificates, and compatibility testing for stable enterprise integration.

## 1. Why Does a SOAP Service Need Graceful Shutdown?

A SOAP request passes through the HTTP connector, servlet container, `MessageDispatcherServlet`, XML parser, endpoint interceptors, JAXB, business service, database, and potentially outbound calls to SOAP partners. When a process stops abruptly, requests may be mid-way through parsing attachments, waiting on the database, calling a partner, or committing a transaction. A closed socket gives no indication of how far the business operation progressed.

Graceful shutdown is the process of stopping new work, giving already-accepted work time to finish, reclaiming resources in dependency order, and exiting cleanly before the platform's termination deadline. Multiple resource groups must coordinate:

- **Server:** stop accepting new requests, drain running requests, and finish or abort safely.
- **Client:** stop starting new outbound calls, wait for active calls, and close connection pools and executors.
- **Business workflow:** determine which requests committed, which were never processed, and which have uncertain outcomes.
- **Platform:** deliver the stop signal, allocate an adequate grace period, and avoid killing the process before the application finishes.

Stopping only the HTTP listener may leave executors keeping the JVM alive. Closing connection pools too early cuts off requests mid-call to partners. Waiting only on HTTP threads may abandon background jobs or temporary files.

After this lesson, you will be able to model shutdown lifecycles, configure Spring Boot graceful shutdown, use readiness probes to drain traffic, drain SOAP requests, stop workers, reclaim HTTP pools, handle retries/idempotency, and test `SIGTERM` behavior.

**Principle:** Graceful shutdown does not guarantee every request finishes. It provides a bounded window to complete running work cleanly so the remainder can retry or reconcile safely.

## 2. Shutdown Lifecycle Model

~~~mermaid
stateDiagram-v2
    [*] --> Starting
    Starting --> Ready
    Ready --> Quiescing: shutdown requested
    Quiescing --> Draining: reject new work
    Draining --> StoppingWorkers: drained or deadline
    StoppingWorkers --> ClosingClients
    ClosingClients --> ClosingContext
    ClosingContext --> Stopped
    Draining --> ForcedStop: deadline exceeded
    StoppingWorkers --> ForcedStop: deadline exceeded
    ClosingClients --> ForcedStop: deadline exceeded
    ForcedStop --> Stopped
~~~

| State | Behavior |
|---|---|
| `Starting` | Initializes context, server, pools, schemas, and keys |
| `Ready` | Accepts new traffic |
| `Quiescing` | Marks the instance as no longer accepting new traffic |
| `Draining` | Waits for accepted requests to finish |
| `StoppingWorkers` | Stops schedulers/consumers and drains queues |
| `ClosingClients` | Closes outbound clients and pools |
| `ClosingContext` | Closes the Spring application context |
| `ForcedStop` | Deadline expired; cancels remaining work per policy |
| `Stopped` | Process exits |

Actual ordering depends on container and framework. Identify which component gates new requests, which tracks in-flight requests, and which owns each resource.

## 3. Readiness Differs from Liveness

Readiness answers whether an instance should receive new traffic. Liveness answers whether the process is alive and making progress per health-check criteria. When shutdown starts, readiness normally transitions to `DOWN` before closing listeners, while liveness stays `UP` during draining.

Recommended sequence:

1. Receive shutdown signal.
2. Put the application into quiescing mode.
3. Transition readiness to `DOWN` so load balancers/orchestrators stop routing new traffic.
4. Wait for endpoint removal to propagate.
5. HTTP server stops accepting new connections and drains accepted exchanges.
6. Stop background producers and consumers.
7. Wait for in-flight SOAP operations and jobs.
8. Reclaim outbound clients, pools, and the application context.

Readiness does not replace server-side graceful shutdown. Requests can still arrive during propagation or over existing keep-alive connections. If both readiness and liveness fail immediately, the orchestrator may kill the process before draining finishes.

## 4. Graceful Shutdown in Spring Boot

Modern Spring Boot versions support graceful shutdown for embedded web servers. Typical configuration:

~~~yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
~~~

`server.shutdown` tells the embedded web server to stop accepting new requests and give active requests time to complete. `spring.lifecycle.timeout-per-shutdown-phase` caps the duration of each Spring lifecycle shutdown phase. Check documentation for your exact Spring Boot version, embedded container, and deployment model; behavior varies across Tomcat, Jetty, and Undertow versions.

### 4.1. Phase Timeouts vs. Overall Deadline

A Spring lifecycle phase timeout does not automatically equal the total time the orchestrator grants the process. The platform grace period must also cover readiness propagation, HTTP draining, background workers, outbound calls, cleanup, and context destruction.

Do not allow sequential components to each wait up to 30 seconds if the platform only grants 30 seconds total. Set the overall platform deadline larger than internal phases with sensible headroom.

### 4.2. Embedded vs. External Servlet Containers

With an embedded server, Spring Boot manages the web server lifecycle. With WAR deployments inside an external servlet container, the container owns more of the lifecycle; Boot properties do not control every external behavior. Test the exact production deployment model.

## 5. Readiness and Draining in Kubernetes

A deployment must coordinate readiness, `SIGTERM`, `preStop`, and `terminationGracePeriodSeconds`. Readiness `DOWN` removes the instance from routing; `SIGTERM` triggers shutdown hooks and framework lifecycles; `preStop` (if used) must not eat up the grace period; termination grace must cover draining and cleanup; and load balancers need time to propagate endpoint removal.

Example 60-second budget breakdown:

| Phase | Illustrative Budget |
|---|---:|
| Readiness propagation | 5 seconds |
| Drain SOAP requests | 35 seconds |
| Stop workers and client pools | 10 seconds |
| Context cleanup / headroom | 10 seconds |
| Total | 60 seconds |

This is a planning example, not a default. Base budgets on p99 request duration, downstream timeouts, and real platform behavior.

Do not put a long hardcoded sleep in `preStop` if readiness/drain signals can handle it cleanly. When a delay is needed, measure propagation latency and ensure ample time remains for process cleanup.

## 6. Rejecting New Requests

Readiness is an external signal; the application may also need an internal quiescing flag to block traffic from other sources or background producers.

~~~java
import java.util.concurrent.atomic.AtomicBoolean;
import org.springframework.stereotype.Component;

@Component
public class ShutdownGate {
    private final AtomicBoolean accepting = new AtomicBoolean(true);

    public boolean isAccepting() {
        return accepting.get();
    }

    public void stopAccepting() {
        accepting.set(false);
    }
}
~~~

Admission filters/interceptors can check this state. For SOAP, define the appropriate response when new requests arrive after quiescing: HTTP service unavailable or a contracted SOAP Fault. Never return fake success.

Blocking early at ingress/container is better than checking only inside the endpoint, since requests may otherwise burn parser/heap capacity before hitting business methods.

### 6.1. In-Flight Request Counter

~~~java
import java.util.concurrent.atomic.AtomicInteger;

public final class InFlightRequests {
    private final AtomicInteger active = new AtomicInteger();

    public void entered() {
        active.incrementAndGet();
    }

    public void completed() {
        int remaining = active.decrementAndGet();
        if (remaining < 0) {
            throw new IllegalStateException(
                    "Unbalanced request accounting");
        }
    }

    public int current() {
        return active.get();
    }
}
~~~

This is only a building block. `completed()` must run exactly once in a `finally` block after request completion, including parse errors, Faults, timeouts, and exceptions. Do not count solely inside endpoints if requests can fail upstream. Spring and the container already provide graceful shutdown behavior; add custom counters only for explicit measurement or coordination needs.

## 7. Draining In-Flight SOAP Requests

A request may be reading HTTP bodies/MIME attachments, verifying WS-Security, validating XSD, unmarshalling JAXB, running transactions, calling downstreams, or serializing responses. Not every stage can stop mid-way safely. A committed transaction cannot be treated as undone merely because the response socket closed.

| Operation Type | Drain Policy |
|---|---|
| Fast read-only query | Let complete within drain window |
| Short write transaction | Wait for commit/rollback |
| Long-running synchronous | Cap duration; consider async design |
| Large upload/attachment | Reject new ones; complete or abort/clean up active ones |
| Outbound partner call | Keep timeout inside shutdown budget |
| Background job | Stop claiming new jobs; honor lease/finish active job |

Never close datasources/connection pools while requests still hold active transactions. Close dependencies only after their consumers have stopped.

## 8. Background Executors and Schedulers

SOAP systems often run audit tasks, outbox publishers, attachment scanners, partner pollers, reconciliation, or cleanup jobs. Shutdown must stop spawning new tasks, halt scheduler triggers, drain bounded queues, await workers within budget, and let durable queues/leases recover remaining work after restart.

~~~java
@Bean
ThreadPoolTaskExecutor documentExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(8);
    executor.setQueueCapacity(100);
    executor.setThreadNamePrefix("document-worker-");
    executor.setWaitForTasksToCompleteOnShutdown(true);
    executor.setAwaitTerminationSeconds(20);
    return executor;
}
~~~

Verify shutdown setter behavior against your actual Spring Framework version. Bounded queues matter because unbounded queues retain request/attachment references and stall shutdown.

Never wait indefinitely on a task blocked in a network call or scanner. Enforce dependency timeouts, finite termination waits, and clear retry/requeue rules. Stop scheduler triggers before worker executors so tasks are not submitted after executors close. Use distributed leases/locks when scheduled tasks must run at most once across a cluster.

## 9. Reclaiming `WebServiceTemplate` and Outbound HTTP Connections

`WebServiceTemplate` is a client abstraction. HTTP connections belong to the message sender and underlying HTTP client/pool. Closing a template does not necessarily close the pool if another bean owns or shares it.

Determine explicitly:
- Which sender does the template use?
- Which HTTP client/connection manager does the sender use?
- Is the pool shared across multiple templates?
- Which bean owns closing responsibility?
- Are there eviction/housekeeping threads?
- Do interceptors hold separate resources?

Client shutdown order: quiesce gateways against new calls; wait for in-flight calls up to deadline; cancel/abort stragglers per policy; let the owner close the pool; stop housekeeping threads; then close the context.

If multiple templates share a pool, only the pool owner should close it after all callers have stopped. Pool shutdown APIs differ across Apache HttpComponents, JDK `HttpClient`, and custom senders; wire version-appropriate lifecycle callbacks. Never close a shared pool prematurely.

### 9.1. Keep-Alive and Stale Connections

Clients may keep persistent connections open to a shutting-down instance. Server graceful shutdown must reject new exchanges while draining existing ones. Load balancers and clients must handle connection closures and reconnect to healthy instances. Test behavior with real keep-alive, proxies, and TLS termination.

## 10. Fitting Timeouts Inside the Shutdown Budget

A partner call with a 90-second read timeout cannot be guaranteed to finish inside a 30-second platform grace period. Outbound deadlines must be shorter than remaining drain time, leaving room for serialization, DB commits, and response flushing.

~~~text
Platform termination deadline
  ├─ readiness propagation
  ├─ in-flight SOAP drain
  │    ├─ downstream connect timeout
  │    ├─ downstream response timeout
  │    └─ business commit + response write
  ├─ worker drain
  └─ client pool + context cleanup
~~~

Configure per-operation timeouts, deadline propagation where supported, graceful cancellation, and metrics tracking remaining requests. Never raise timeouts endlessly to "protect" requests; doing so prevents shutdown from finishing cleanly.

## 11. Incomplete Requests and Uncertain Outcomes

When a connection drops, the client cannot tell how far the server got:

1. Request never reached the server or failed before business execution.
2. Server was processing and had not committed yet.
3. Server committed, but the response never reached the client.

Clients cannot infer business state from socket resets or timeouts alone.

### 11.1. Idempotency

For write operations:
- Carry a stable request ID / idempotency key across retries.
- Scope keys by authenticated partner/tenant and operation.
- Persist processing/completed state alongside the result.
- Same key + same payload returns the stored prior result.
- Same key + different payload rejects with a conflict error.
- Retries after timeouts query status before re-executing.

Never use SOAP `MessageID` as an idempotency key unless the contract explicitly guarantees uniqueness, persistence, and retention.

### 11.2. Retry Classification

Never retry every failure:
- SOAP Sender/Client Faults are normally request/contract errors.
- Receiver/Server Faults are retryable only when fault codes and operation policies permit.
- Connection resets/timeouts yield uncertain outcomes requiring idempotency/status lookups.
- HTTP 429/503 should honor retry hints if allowed by contract.
- TLS/certificate failures must never be retried repeatedly as transient errors.

When the local app is quiescing, avoid starting fresh retries that add load. Retries must stay within the caller's deadline.

## 12. Database Transactions, Outboxes, and Background Jobs

An operation might commit to the database and then publish an event or call a partner. Shutting down between those two steps leaves partial state.

Use the outbox pattern to commit business state and message records in the same transaction. Publishers stop claiming new jobs on shutdown; active jobs finish or expire their leases so another instance can reclaim them. Downstream consumers must be idempotent per job/event ID. Reconciliation detects committed state whose notifications were never dispatched.

| State | Shutdown Behavior |
|---|---|
| `PENDING` | Leave in durable queue |
| `CLAIMED`/`LEASED` | Finish within budget or allow lease to expire |
| `PROCESSING` | Record checkpoint/idempotency; do not assume rollback |
| `COMPLETED` | Do not re-run unnecessarily |
| `FAILED_RETRYABLE` | Retry per schedule |
| `FAILED_TERMINAL` | Retain diagnostics and handle per policy |

Never rely solely on an in-memory queue for work that cannot be lost.

## 13. Uploads, MTOM, and Temporary Files

An MTOM request may be streaming an attachment to disk when shutdown starts. Decide whether to reject new uploads, let active uploads finish or abort, mark/delete partial files, preserve ownership for async scanners, check durable storage commits, and prevent duplicate files on retries.

Never delete temporary files in the HTTP request's `finally` block if an async worker still uses them. Transfer ownership to the job/storage lifecycle. Orphan cleanup must recognize files belonging to jobs with active leases so they are not deleted prematurely.

## 14. Spring Lifecycle and Shutdown Ordering

Spring provides `Lifecycle`, `SmartLifecycle`, bean destroy methods, and context close callbacks. Use them for application-owned resources; avoid building custom shutdown frameworks when Boot/embedded servers already manage the web server lifecycle.

`SmartLifecycle` lets components participate in start/stop with explicit phases. Higher phases generally start later and stop earlier than lower phases. Use phases to halt producers before workers or close clients after workers. Verify phase ordering for your Spring version.

~~~java
@Component
public class PartnerPollingLifecycle implements SmartLifecycle {
    private volatile boolean running;

    @Override
    public void start() {
        running = true;
        // Start polling trigger.
    }

    @Override
    public void stop(Runnable callback) {
        running = false;
        // Cancel trigger and stop scheduling new polls.
        callback.run();
    }

    @Override
    public void stop() {
        running = false;
    }

    @Override
    public boolean isRunning() {
        return running;
    }

    @Override
    public int getPhase() {
        return 100;
    }

    @Override
    public boolean isAutoStartup() {
        return true;
    }
}
~~~

Simplified example. In production implementations, invoke `callback` only after the component finishes stopping—not immediately if async work remains. Implement all lifecycle methods per your interface/version. Avoid closing the same resource in multiple non-idempotent callbacks.

## 15. Logging, Metrics, and Readiness During Draining

Track shutdown request timestamp/reason, readiness state, in-flight SOAP requests, rejected new requests, active/queued jobs, outbound calls, pool active/idle connections, temp files/bytes, phase durations, deadline expirations, forced cancellations, and uncertain outcomes.

Use low-cardinality labels. Never log SOAP bodies, tokens, private keys, or PII. Log request/correlation IDs alongside phase and outcome for investigation.

## 16. Testing Graceful Shutdown

### 16.1. Baseline Test

1. Start the server on a random port.
2. Send a slow SOAP request and hold it with a latch/barrier.
3. Put the application into quiescing mode or trigger shutdown.
4. Verify readiness flips to `DOWN` and new requests are routed away or rejected.
5. Release the latch so the active request finishes within the deadline.
6. Verify response and transaction outcomes.
7. Verify executors and client pools close.
8. Verify context and process terminate cleanly.

### 16.2. Deadline-Exceeded Test

Simulate a downstream call longer than the shutdown budget. Verify the process does not hang indefinitely, requests cancel/close per policy, no fake success is returned, uncertain outcomes are logged, clients can query/retry idempotently, and metrics record timeouts.

### 16.3. Background Worker and Outbound Pool Tests

Hold a job in processing state and initiate shutdown. Verify no new jobs are claimed, the job completes or transfers cleanly via lease without duplicate side effects. For outbound clients, hold a partner response open; verify shutdown closes the pool only after calls drain or cancel.

### 16.4. Real `SIGTERM` Test

Closing an `ApplicationContext` in a unit test does not fully mirror a container receiving `SIGTERM`. For critical releases, run a process/container test, send `SIGTERM`, and measure exit time, readiness transition, refusal of new calls, active request handling, and confirm the process is not prematurely `SIGKILL`ed.

## 17. Deployment Runbook and Case Study

### 17.1. Before Rolling Deployment

1. Confirm new replicas are `Ready` with sufficient capacity.
2. Remove old replicas from routing before terminating.
3. Verify termination grace period exceeds total shutdown budget.
4. Watch drain duration, in-flight requests, and connection pools.
5. Watch for error, timeout, and retry spikes.
6. Confirm durable jobs/outbox items resume on new replicas.
7. Mark deployment complete only after old instances exit cleanly.

During rollbacks, do not delete jobs/outbox rows needed by the older version; keep idempotency records long enough; reconcile uncertain outcomes; and never delete attachments tied to active jobs.

### 17.2. Case Study: Lost Response After `SubmitOrder` Commit

During a rolling deployment, a client sends `SubmitOrder`. The old instance commits the order to the database but gets terminated before the SOAP response reaches the client. The client sees a connection reset and retries against a new instance. Without idempotency, two orders get created.

Root causes may include readiness failing to go `DOWN`, an undersized drain window, a grace period shorter than summed shutdown phases, missing stable client request identity, or closing the DB pool too early.

Fix with readiness-first draining, graceful shutdown with aligned deadlines, draining HTTP requests, keeping datasources open until in-flight transactions finish, persisting idempotency keys/results inside the transaction, and having clients retry with the same key. Add an integration test sending `SIGTERM` while a request awaits its response.

Closure criteria: new requests do not enter quiescing instances; committed requests with lost responses do not duplicate; in-flight operations complete within budget or get classified as uncertain; workers/outboxes resume; pools close after draining; temp files do not leak beyond cleanup policy.

## 18. Exercises and Acceptance Checklists

### 18.1. Exercises

**Exercise 1 — Readiness:** When shutdown begins, should liveness fail immediately?

**Answer:** Usually no. Readiness goes `DOWN` to shed traffic; liveness stays `UP` while the process drains normally.

**Exercise 2 — Graceful property:** Does enabling `server.shutdown=graceful` guarantee all async jobs finish?

**Answer:** No. Embedded web server request handling and background executors have separate lifecycles.

**Exercise 3 — Lost response:** When a client sees a connection reset, does it know whether the server committed?

**Answer:** No. Idempotency, status lookups, and reconciliation are required.

**Exercise 4 — Client pool:** Should the pool close immediately upon receiving `SIGTERM`?

**Answer:** No, if in-flight calls still use it. Quiesce, drain/cancel active calls, then let the owner close it.

**Exercise 5 — Executor queue:** What risks do unbounded queues create?

**Answer:** They retain task/request references, inflate heap, and drag out shutdown. Use bounded queues or durable jobs.

**Exercise 6 — Timeout:** What happens if downstream timeouts exceed the platform grace period?

**Answer:** Requests may be killed before timing out cleanly; keep deadlines inside the shutdown budget.

**Exercise 7 — Temporary files:** An async scanner is reading a file when the HTTP request finishes. Delete immediately?

**Answer:** No. Transfer ownership to the job lifecycle.

**Exercise 8 — Database:** Should the datasource close before HTTP draining finishes?

**Answer:** No. In-flight transactions will fail; close dependencies after their consumers stop.

**Exercise 9 — `preStop`:** Is a fixed 30-second sleep always safe?

**Answer:** No. It consumes grace period; measure readiness propagation and budget accordingly.

**Exercise 10 — Background job:** What if a job is leased when an instance dies?

**Answer:** Lease expiry/reclaim, checkpoints, and idempotent processing allow a new instance to resume safely.

**Exercise 11 — Retries:** Should Sender/Client SOAP Faults be retried?

**Answer:** Usually not automatically, as they are typically request/contract errors; classify per operation policy.

**Exercise 12 — Shutdown testing:** Does closing `ApplicationContext` prove container `SIGTERM` behavior?

**Answer:** Not completely. Run a real process/container test sending `SIGTERM` and measuring readiness, draining, and exit.

### 18.2. Admission and Readiness Checklist
- [ ] Explicit quiescing state implemented.
- [ ] Readiness goes `DOWN` before the server stops.
- [ ] Liveness does not fail merely because draining is underway.
- [ ] Ingress/load balancer has enough time to deregister endpoints.
- [ ] New requests arriving during quiescing are rejected per contract.

### 18.3. HTTP/SOAP Drain Checklist
- [ ] Graceful shutdown enabled and verified for your Spring Boot/container version.
- [ ] `MessageDispatcherServlet` and active exchanges drain cleanly.
- [ ] In-flight request metrics instrumented.
- [ ] Uploads/MTOM enforce abort and cleanup policies.
- [ ] DB/dependencies remain open until request consumers finish.
- [ ] Shutdown deadlines fit inside the platform grace period.

### 18.4. Workers and Clients Checklist
- [ ] Schedulers stop firing before worker shutdown.
- [ ] Executor queues are bounded with finite termination waits.
- [ ] Durable jobs/outboxes support leases and recovery.
- [ ] Client gateways block new outbound calls on quiescing.
- [ ] In-flight `WebServiceTemplate` calls drain or cancel cleanly.
- [ ] HTTP pools are closed by their owner after draining.
- [ ] Housekeeping threads terminate cleanly.

### 18.5. Consistency, Testing, and Observability Checklist
- [ ] Write requests carry idempotency keys.
- [ ] Timeouts and connection resets map to uncertain status.
- [ ] Retries classify Fault, transport, and business semantics.
- [ ] DB commits and outboxes coordinate atomically.
- [ ] Temporary files enforce ownership, retention, and orphan cleanup.
- [ ] Tests cover readiness, in-flight completion, deadlines, and cancellation.
- [ ] Tests cover background worker lease/resume and outbound pool draining.
- [ ] Real `SIGTERM` process/container test executed.
- [ ] Metrics track drain duration, in-flight counts, forced stops, and uncertain outcomes.
- [ ] Logs exclude SOAP secrets/PII; deployment and rollback runbooks verified.

**Key Takeaway:** Graceful shutdown is a lifecycle protocol across the application, HTTP server, background workers, outbound clients, storage, and platform. Pull the instance out of traffic via readiness first, drain accepted requests within a finite deadline, stop producers before workers, close connection pools after in-flight calls, and keep databases/storage open long enough for active transactions to finish. For requests with uncertain outcomes, idempotency and reconciliation protect data integrity—a closed socket never proves an operation did not commit.
