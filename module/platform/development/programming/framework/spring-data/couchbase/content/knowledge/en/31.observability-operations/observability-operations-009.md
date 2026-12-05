# Controlled Application Shutdown and Closing SDK Resources

## 1. Why Is Shutdown Part of Data Correctness?

A Spring Boot application using **Spring Data Couchbase** has in-flight Order reads/writes, SQL++ queries, Inventory sync tasks, and reactive publishers. When Kubernetes performs a rolling deployment or a process receives a stop signal, calling `Cluster.disconnect()` immediately can sever active operations mid-flight.

Common scenarios:

- `POST /orders` dispatched a mutation to Couchbase, yet the process disconnects before receiving the ACK. The client does not know whether the order exists.
- SQL++ `findByCustomerId` takes a long time because the Index Service is busy; the web server is stopping, yet a worker tries to send a new query through an already-closed SDK.
- A transaction is updating Inventory and Order; uncoordinated shutdown leaves callers without a clear commit status.
- WebFlux created a `Mono` without subscribing yet; if an “in-flight” metric increments at Publisher creation, draining miscounts.
- A `@Scheduled` task running every few seconds keeps issuing SDK requests while HTTP stopped accepting traffic.
- The application built a custom `ClusterEnvironment` yet closes only `Cluster`, leaking application-owned resources.

The **Observability and Operations** chapter of the **SPRING_DATA_COUCHBASE** module must address the full resource lifecycle. This module covers building the data access layer with **document mapping, Repositories, `CouchbaseTemplate`, and SQL++**, designing buckets/scopes/collections, indexes, TTL, CAS, transactions, and reactive APIs to ensure performance, consistency, and operability.

**Lesson objectives:**

1. Explain controlled shutdown across HTTP, business workers, Repositories/Templates, and the Java SDK.
2. Distinguish **graceful shutdown**, **forced termination**, crashes, and network partitions.
3. Identify who owns `Cluster`, `ClusterEnvironment`, `Bucket`, and `Collection`, avoiding double-closes or leaks.
4. Stop accepting new tasks, track in-flight work, wait with a bounded budget, and handle timeouts without falsely reporting success.
5. Design Spring Boot `SmartLifecycle`, Actuator readiness, and Kubernetes `SIGTERM`/grace-period configuration.
6. Handle KV mutations, CAS, durability, SQL++/GSI, transactions, retries, and WebFlux cancellation properly during shutdown.
7. Record metrics/logs, write tests, and operate safe restarts/rolling updates.

> Principle: **Do not start new work on a closing client; do not close resources still used by existing work; and never treat disconnection as proof a write rolled back.**

## 2. Distinguishing Clean Shutdown, Forced Termination, and Connection Failures

| Situation | Does the App Get a Chance to Drain? | Key Point |
| --- | --- | --- |
| **Rolling deployment / `SIGTERM`** | Usually yes, if the process receives the signal and gets a grace period | Stop traffic, wait for in-flight, close SDK |
| **Operator-initiated stop** | Possibly, per runtime lifecycle | Cleanup must run in the right order |
| **Kubernetes grace period expires then `SIGKILL`** | No remaining chance to finish cleanup code | In-flight mutations may become ambiguous |
| **JVM crash, OOM kill, power loss** | No guarantee shutdown callbacks run | Must have idempotency/recovery after restart |
| **Network loss while process lives** | App keeps running while Couchbase requests fail/slow down | Timeout/retry/circuit breaker, not resource shutdown |
| **Couchbase failover/rebalance** | App usually does not need to shut itself down | SDK reroutes/refreshes topology; needs resilience |
| **Admin disables traffic / maintenance** | Can proactively enter draining | Do not restart all pods or drop capacity unnecessarily |

**Graceful shutdown** is a *time-bounded best-effort* plan, not a guarantee to finish every task regardless of network loss, OOM, or `SIGKILL`. Correctness must still hold even when shutdown hooks never run.

### 2.1. A Process Can Exit Cleanly While Business Workflows Remain Unfinished

If the Controller returned HTTP 202 while an email/payment job continues outside the request lifecycle, HTTP graceful shutdown does not prove the workflow finished. Manage **background work, message acknowledgments, persistent job state**, and recovery separately.

### 2.2. A Timeout Does Not Prove a Mutation Was Canceled

The SDK may have sent `insert`/`replace` to the server, the server applied it, and the response got lost while the app closed or the network cut. Idempotency keys and readback/reconciliation remain mandatory on order creation no matter how tidy shutdown is.

## 3. End-to-End Shutdown Sequence Overview

~~~mermaid
sequenceDiagram
    participant K as Kubernetes / Orchestrator
    participant HTTP as Spring Web Server
    participant APP as Orders Service
    participant BG as Schedulers / Consumers
    participant SDK as Couchbase Java SDK
    participant CB as Couchbase Cluster

    K->>HTTP: Initiate termination
    HTTP->>HTTP: Stop accepting new HTTP work
    APP->>APP: Enter draining mode / refuse new DB work
    BG->>BG: Pause intake, stop new jobs
    Note over APP,BG: Track and wait for bounded in-flight operations
    APP->>SDK: Existing KV / Query / transaction operations
    SDK->>CB: Complete requests when possible
    CB-->>SDK: ACK / result / error
    SDK-->>APP: Observed outcome
    BG->>BG: Persist checkpoint / ack according to contract
    APP->>APP: Drain finishes or deadline expires
    APP->>SDK: Release owned SDK resources
    SDK->>SDK: Disconnect / shutdown environment as owned
    HTTP-->>K: Process exits
~~~

This is a **target sequence**. How Spring callbacks execute depends on Spring Boot version, phases, bean dependencies, and how clients were constructed. Never assume shutdown callbacks run in the exact diagram order without testing.

### 3.1. Three Layers of “Stop Accepting New Work”

- **Ingress:** load balancer/Kubernetes stops routing new requests to the terminating pod.
- **Application gate:** business code rejects new work even if requests arrive over existing connections.
- **Background producers:** schedulers, queue consumers, event listeners, retry loops, and async executors stop issuing DB calls.

If you implement only one layer, the SDK can still be invoked after disconnect starts.

### 3.2. Two Layers of “Wait for Completion”

- **Web server drain:** active HTTP exchanges get time to finish per runtime configuration.
- **Business operation drain:** application-managed jobs/Publishers, transaction callbacks, message handlers, and SDK calls.

These two counts can differ; never use HTTP active request count alone as the metric for all in-flight DB work.

## 4. Resource Ownership: Who Is Responsible for Closing?

| Resource | Typical Creator | Closing Principle |
| --- | --- | --- |
| **Boot auto-configured `Cluster`** | Spring Boot/Spring Data context | Let Spring lifecycle manage it; verify actual destroy callback |
| **Manually created SDK `Cluster`** | Custom app code/bean factory | Owner must call `disconnect()` once no work remains |
| **Manually created `ClusterEnvironment`** | App building custom environment | Owner shuts down environment per SDK version, after clients |
| **SDK/implicitly managed environment** | SDK/Cluster configuration | Never double-close through a borrowed reference |
| **`Bucket`, `Scope`, `Collection` handles** | Obtained from `Cluster` | Do not treat as independent client/socket pools to close per handle |
| **Spring Data Repository/Template** | Spring container | Never call `disconnect()` from individual repositories/services |
| **Custom task executors/schedulers** | Application/Framework | Stop intake, drain, then shut down per ownership |
| **HTTP server/Actuator** | Spring Boot | Server graceful shutdown and framework lifecycle |
| **Message consumers** | Connector/messaging framework | Pause intake/ack/checkpoint per contract to avoid loss or bad replays |

### 4.1. One `Cluster` Typically Serves Many Collections

Never call `Cluster.connect` per request, per repository, per health probe, or per customer ID. Connecting per request inflates bootstrap/TLS overhead, holds resources, and triggers reconnect storms during rolling deploys. Share a lifecycle-managed cluster bean.

### 4.2. Never Borrow a Bean and Close It Yourself

A service injecting `Cluster` from Spring Boot is not automatically its **owner**. If that service calls `cluster.disconnect()` in its own `@PreDestroy` while other beans still use the client, destruction order can break final tasks.

### 4.3. Shared Environments Require Ownership Counting

If multiple SDK `Cluster` instances share one application-created `ClusterEnvironment`, the environment must outlive **every cluster using it**. Do not shut down the environment when only one client finishes. Conversely, if the SDK created the environment internally, never shut it down separately from another wrapper.

## 5. Closing Boundaries for `Cluster` and `ClusterEnvironment`

In Java SDK 3.x, an application-owned client can be released once tasks finish:

~~~java
// Illustration: use only if the current class owns the cluster.
cluster.disconnect();
~~~

When the app builds a custom SDK environment, the conceptual order is:

~~~text
Stop new requests / jobs
  -> bounded drain of in-flight work
  -> disconnect each application-owned Cluster
  -> shutdown application-owned ClusterEnvironment
  -> close remaining owned executors / exporters
~~~

**API note:** The SDK exposes environment creation/shutdown methods per version. Verify methods like `environment.shutdown()`, shutdown completion semantics, and thread resources on your exact SDK version before copying to production. Never mix SDK 2.x instructions with Java SDK 3.x.

### 5.1. Never Close `Bucket` or `Collection` as Standalone Sockets

`Bucket`/`Scope`/`Collection` objects in Java SDK 3.x are handles backed by the client/context, not per-operation TCP connections to open and close. When `Cluster` closes properly, associated transport resources are released per the SDK lifecycle.

### 5.2. Verify Spring Boot Auto-Configuration

If a project uses `spring-boot-starter-data-couchbase`, the Spring context creates SDK/Spring Data beans. Verify bean ownership and destroy semantics on your exact Spring Boot/Spring Data version: **do not add a second destroy callback just because a code sample calls `disconnect()`**.

### 5.3. Closing the SDK Is Not “Flushing Every Pending Mutation”

`disconnect()` ends the client lifecycle; it cannot serve as proof that every request was ACKed, every transaction committed, or every GSI caught up. To guarantee workflow state, await operation-level results and persist domain state before closing.

## 6. Spring Boot Graceful Shutdown: The First Configuration to Have

On supported Spring Boot versions, configure:

~~~yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
~~~

**Meaning:**

- `server.shutdown=graceful` instructs the embedded web server to shut down gracefully rather than cutting active exchanges immediately.
- `spring.lifecycle.timeout-per-shutdown-phase` sets the wait budget **per phase** of the Spring lifecycle; it is not a promise that total JVM shutdown completes in 30 seconds.
- Exact behavior for stopping new connections and draining active requests varies across Tomcat, Jetty, Reactor Netty, Undertow, and versions.
- Background consumers, `@Async`, and tasks spawned outside the request lifecycle are **not automatically** counted as HTTP in-flight requests.

### 6.1. Align with the Kubernetes Grace Period

If one phase waits 30 seconds, worker drain takes 30 seconds, and SDK close also needs time, `terminationGracePeriodSeconds=30` will be too short. Design a **total budget** covering `preStop`, ingress propagation, app drain, SDK cleanup, and a safety margin.

### 6.2. Do Not Just Add YAML and Call It Done

A `@Scheduled` task still firing SQL++ queries while the web server stops HTTP, or a custom shutdown hook calling the SDK, can submit fresh requests right as the client closes. Audit all producers, consumers, and ownership.

### 6.3. Never Use Unbounded `Thread.sleep`

Sleeping in `@PreDestroy` does not prove tasks finished and wastes shutdown budget. **Count in-flight operations and wait with a timeout**, logging unfinished counts clearly.

## 7. Business-Level Execution Sequence

Recommended stop sequence:

1. Announce **DRAINING** state with timestamp, instance ID, and reason (deployment, maintenance, operator).
2. Stop routing new requests via readiness/ingress per design.
3. Reject new business DB operations at the app admission gate; return safe errors if needed.
4. Pause queue/message consumers and disable new scheduler triggers.
5. Stop starting new retries when insufficient time remains for the logical operation.
6. Track active KV reads, writes, SQL++ queries, transactions, and reactive subscriptions.
7. Wait for them to finish within the defined budget; handle real outcomes.
8. Save consumer checkpoints/offsets/acks only after processing satisfies contracts.
9. Mark ambiguous writes/transactions for reconciliation instead of falsely reporting rollback.
10. Stop background executors according to ownership.
11. Close application-owned `Cluster` and `ClusterEnvironment`; let Spring close Spring-managed beans.
12. Emit final shutdown metrics/logs if pipelines remain up, then close exporter/logging resources per framework.
13. Exit process before the orchestrator resorts to `SIGKILL`.

### 7.1. The Window for New Requests Is Never Literally Zero

Load balancers, kube-proxy, and endpoint controllers have propagation delays; keep-alive connections can also carry requests already in transit. Alongside readiness, an **application gate** must respond safely when `DRAINING` rather than accepting new DB work until the very end.

### 7.2. Avoid Deadlocks During Drain

If task A waits on task B submitted to the same executor that already refuses all tasks, “wait for all tasks” can deadlock. Stop top-level producers first while still allowing **continuation work needed to finish in-flight tasks** until drain ends; separate new top-level jobs from child tasks of active jobs.

## 8. Code: Synchronous Admission Gate Safely Counting In-Flight Work

The Java 17 example below is an **application gate**, not an SDK pending queue. It stops accepting new operations once `beginDrain()` is called and provides a bounded `awaitDrain`.

~~~java
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;

public final class OrderDbGate {
    private final AtomicBoolean accepting = new AtomicBoolean(true);
    private final AtomicInteger inFlight = new AtomicInteger();
    private final CompletableFuture<Void> drained =
            new CompletableFuture<>();

    public <T> T execute(Supplier<T> dbOperation) {
        if (!accepting.get()) {
            throw new DrainingException();
        }

        inFlight.incrementAndGet();

        // Double-check to close the race with beginDrain().
        if (!accepting.get()) {
            release();
            throw new DrainingException();
        }

        try {
            return dbOperation.get();
        } finally {
            release();
        }
    }

    public void beginDrain() {
        accepting.set(false);
        if (inFlight.get() == 0) {
            drained.complete(null);
        }
    }

    public boolean awaitDrain(Duration budget)
            throws InterruptedException {
        try {
            drained.get(budget.toMillis(), TimeUnit.MILLISECONDS);
            return true;
        } catch (TimeoutException exceeded) {
            return false;
        } catch (ExecutionException impossible) {
            throw new IllegalStateException(impossible);
        }
    }

    public int inFlight() {
        return inFlight.get();
    }

    public boolean accepting() {
        return accepting.get();
    }

    private void release() {
        int remaining = inFlight.decrementAndGet();
        if (remaining == 0 && !accepting.get()) {
            drained.complete(null);
        }
    }

    public static final class DrainingException
            extends RuntimeException {
        public DrainingException() {
            super("Application is draining");
        }
    }
}
~~~

**Scope and limitations:**

- Only counts operations actually running **through this gate**; any path bypassing the gate can still hit the SDK during shutdown.
- The double-check after increment prevents a task that read `accepting=true` before being counted as in-flight from hitting the SDK after drain reports empty.
- If drain started before increment, the request is rejected at the second check without hitting the DB.
- An operation already running when drain begins is allowed to finish; shutdown waits for it.
- `awaitDrain` returns `false` on timeout; **it does not cancel the operation** or prove the server rolled back.
- Never flip `accepting=true` back on after draining on the same instance without redesigning lifecycle and future state.
- This gate is synchronous; never pass `execute(Supplier<Mono<T>>)` to measure reactive I/O, because it only counts Publisher creation.

### 8.1. Do Not Turn the Gate into an Infinite Retry Waiting Room

If `execute` wraps a Repository method that retries for 10 minutes, the gate keeps seeing it as in-flight while shutdown times out. Enforce lower-level deadline/attempt budgets and stop new retries when `DRAINING` per domain policy.

### 8.2. Map `DrainingException` to a Meaningful Response

For brand-new requests arriving during the drain window, returning 503/`Retry-After` per API contract is appropriate; for mutation timeouts/unknown outcomes, return details preventing blind retries. Never catch `DrainingException` and return HTTP 200 or an empty list.

## 9. Wiring the Gate into Repositories/Services

Suppose a Spring Data Repository returns `Optional<OrderDocument>` by key:

~~~java
import java.util.NoSuchElementException;
import org.springframework.stereotype.Service;

@Service
public final class OrderReadService {
    private final OrderRepository repository;
    private final OrderDbGate gate;

    public OrderReadService(
            OrderRepository repository,
            OrderDbGate gate) {
        this.repository = repository;
        this.gate = gate;
    }

    public OrderDocument get(String id) {
        return gate.execute(() ->
                repository.findById(id)
                        .orElseThrow(NoSuchElementException::new));
    }
}
~~~

The `OrderDbGate` bean must be properly registered in the Spring context (e.g., via `@Bean` or `@Component`). `OrderRepository` is a concrete Spring Data interface for the matching entity.

### 9.1. A Domain Operation Is Larger Than One DB Call

If creating an Order involves validate → KV insert → publish event, wrapping only `insert` leaves publish/checkpoint time outside drain; wrap the **logical-work gate** around the full operation when required by business rules. You can expose separate `logicalInFlight` and `dbInFlight` metrics rather than sharing one number for two meanings.

### 9.2. Business Errors Must Not Be Counted as Shutdown Failures

A missing Order where `findById` returns empty can be a normal HTTP 404. The gate still decrements in-flight in `finally`, while metrics/error classifiers should distinguish not-found from timeouts/SDK unavailability.

## 10. `SmartLifecycle` to Stop Work Before Spring Destroys Beans

Spring provides `SmartLifecycle` so components can manage start/stop and **phases**. When the context closes, `stop(Runnable callback)` lets a component perform asynchronous shutdown and invoke the callback once done; the framework waits within its configured budget.

Minimal example using `OrderDbGate` from section 8:

~~~java
import java.time.Duration;

import org.springframework.context.SmartLifecycle;
import org.springframework.stereotype.Component;

@Component
public final class OrdersDrainLifecycle implements SmartLifecycle {
    private final OrderDbGate gate;
    private volatile boolean running;

    public OrdersDrainLifecycle(OrderDbGate gate) {
        this.gate = gate;
    }

    @Override
    public void start() {
        running = true;
    }

    @Override
    public void stop(Runnable callback) {
        gate.beginDrain();

        Thread drainThread = new Thread(() -> {
            try {
                boolean clean =
                        gate.awaitDrain(Duration.ofSeconds(20));
                // Record clean metric/log, gate.inFlight(),
                // and shutdown duration before invoking callback.
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
            } finally {
                running = false;
                callback.run();
            }
        }, "orders-drain");

        drainThread.start();
    }

    @Override
    public void stop() {
        gate.beginDrain();
        try {
            gate.awaitDrain(Duration.ofSeconds(20));
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
        } finally {
            running = false;
        }
    }

    @Override
    public boolean isRunning() {
        return running;
    }

    @Override
    public int getPhase() {
        return 0;
    }
}
~~~

**Implementation limits:**

- `start` here does not open connections: Spring already created/injected the client per context config.
- `stop(Runnable)` invokes the callback **after drain completes or budget expires**, without blocking the lifecycle caller thread indefinitely.
- On timeout, the callback must still run so the framework does not hang; **unfinished operations remain in an uncertain outcome state** requiring domain recovery.
- `getPhase=0` is illustrative only; `SmartLifecycle` stops higher phases before lower phases. Test actual phases of the web server, consumers, and SDK-owning beans on your real Spring Boot version.
- Never let multiple beans independently control the same gate without a single clear owner.
- Do not use this as a workaround if a framework/consumer already has graceful shutdown management; integrate cleanly to avoid races or double closes.

### 10.1. Phases Do Not Replace Dependency Ordering

Even though `SmartLifecycle` can stop certain producers early, Java bean destruction and `@PreDestroy` on custom `Cluster` wrappers still follow dependency/context ordering. Always verify with integration tests that **zero DB calls occur after the SDK closes**.

### 10.2. Never Spawn a Dedicated Thread Per Request

The thread in the example is created **once at shutdown**. Never spawn a thread per request “to wait on the SDK”; that consumes resources and makes draining uncontrollable. In large systems, use a managed lifecycle executor with a clear shutdown policy.

## 11. When Is `@PreDestroy` Appropriate?

`@PreDestroy` (Jakarta in Spring Boot 3+) runs during bean destruction and fits releasing resources **owned by that bean itself**.

~~~java
import jakarta.annotation.PreDestroy;

public final class OwnedResourceCleanup {
    private final SomeApplicationOwnedResource resource;

    public OwnedResourceCleanup(SomeApplicationOwnedResource resource) {
        this.resource = resource;
    }

    @PreDestroy
    public void closeOwnedResource() {
        resource.close();
    }
}

// SomeApplicationOwnedResource illustrates an application-owned
// resource, not a Cluster bean borrowed from Boot.
~~~

Here `SomeApplicationOwnedResource` is an application-supplied interface/class, not a Couchbase API. It illustrates ownership boundaries—**not** that every `@PreDestroy` should call SDK `disconnect()`.

### 11.1. When Should a Service Not Call `cluster.disconnect()` in `@PreDestroy`?

If `Cluster` is created by Spring Boot and shared by Repositories, Templates, health indicators, and workers, an individual service must not close the cluster when its bean is destroyed. Leave that to the owning bean/framework after lifecycle drain completes.

### 11.2. Never Assume Callbacks Run During a Crash or `SIGKILL`

`@PreDestroy` and JVM shutdown hooks are not guaranteed to run on kernel kills, host power loss, OOM kills, or forced process termination. Order operations must therefore remain safe under **at-least-once delivery**, duplicate retries, or unknown write outcomes even when cleanup never executes.

### 11.3. Avoid Registering the Same Cleanup Across Multiple Mechanisms

A resource wired with `@PreDestroy`, `DisposableBean.destroy`, `@Bean(destroyMethod=...)`, and a JVM shutdown hook can get closed repeatedly or in the wrong phase. Pick **one owner** and one closing contract; even if `close` is idempotent, never rely on that to mask ownership bugs.

## 12. Stopping Work Sources: Schedulers, Queue Consumers, and Async Workers

Stopping HTTP traffic closes only one input path. Real systems also have:

- `@Scheduled` tasks scanning expired Orders or aggregating reports.
- `@Async`/`ThreadPoolTaskExecutor` running background tasks.
- Kafka/RabbitMQ/queue listeners or custom pollers processing events.
- Continuous Reactor streams, retry loops, and interval timers.
- Transaction cleanup/reconciliation jobs.
- Application startup/shutdown listeners triggering auxiliary workloads.

**Proper sequence:**

1. Mark draining; stop accepting new **top-level jobs**.
2. Pause/stop polling/consumption using framework APIs.
3. Allow necessary subtasks of in-flight work to finish.
4. Wait with a timeout; record outstanding work and retry/cancel statuses.
5. Acknowledge/checkpoint only messages processed per contract.
6. Leave unprocessed messages redeliverable and rely on idempotency against duplicates.
7. Shut down application-owned executors/publishers/consumers before closing the SDK.

### 12.1. Never Ack a Message Before the Write Is Verified

If a consumer receives an Order event and acks the Kafka message before the KV write obtains proper ACK/durability, a crash loses the retry opportunity. If the write ACKed and the process dies before acking Kafka, the message redelivers; hence **idempotent writes** are the reliable default.

### 12.2. Do Not Wait on Some `CompletableFuture`s While Forgetting Child Tasks

Unmanaged futures, fire-and-forget `subscribe()` calls, or jobs on separate executors may exist. Before declaring “drain complete”, inventory all work-spawning paths and enforce structured ownership/ack tracking.

### 12.3. Stop Retries While Draining

Do not kick off additional application retries once the shutdown deadline is near; if a write's outcome is unknown, persist the logical command state for recovery rather than keeping the pod alive indefinitely.

## 13. Executor Shutdown and Deadlock Risks

For Spring `ThreadPoolTaskExecutor` or `TaskScheduler`, task-wait properties depend on Spring Boot and Spring Framework versions. Illustrative guidance—verify real properties/version:

~~~yaml
spring:
  task:
    execution:
      shutdown:
        await-termination: true
        await-termination-period: 20s
    scheduling:
      shutdown:
        await-termination: true
        await-termination-period: 20s
~~~

**Do not assume** these properties manage custom threads/executors you instantiated directly with `new`. When the app creates its own `ExecutorService`, the app owns it and must manage `shutdown`/`awaitTermination`/`shutdownNow` per contract.

### 13.1. `shutdownNow()` Only Requests Cancellation; It Never Cancels Remote Writes

Interrupting/canceling a thread waiting on the SDK does not guarantee the server has not applied the mutation. Never treat it as a rollback primitive. For transactions, rely on recovery and real SDK transaction semantics rather than asserting commit rolled back.

### 13.2. Avoid Deadlocks from Shutting Down Executors Too Early

An in-flight request awaiting a callback scheduled onto an already-shutdown executor will never complete. Stop **top-level new work** first while keeping resources serving active tasks alive long enough to finish draining.

### 13.3. Do Not Let Drain Exceed the Total Grace Period

Waiting 20 seconds on HTTP, another 20 seconds on schedulers, and 20 seconds on SDK close easily exceeds a 30-second Kubernetes grace period. Each phase has its own budget, yet you must calculate the **combined upper bound** and leave a margin.

## 14. In-Flight SQL++ Queries and Result Materialization at Shutdown

A `CouchbaseRepository.findByCustomerId` or `CouchbaseTemplate.findByQuery` runs SQL++ and maps entities. Define **when the DB operation is considered complete**:

| Milestone | Is the Full Logical Request Done? |
| --- | --- |
| Query dispatched to SDK | No |
| Query Service begins running | No |
| SDK receives partial rows | Not necessarily |
| API returns `QueryResult`, rows not materialized by caller | Depends on API/usage |
| Repository returns full entity list | DB call may be done; HTTP serialization may still run |
| HTTP response write finishes | Request complete per web server instrumentation |

### 14.1. Do Not Close the SDK While Row Streams Are Active

With streaming queries/reactive results, an HTTP exchange keeps reading rows after the controller method returns the Publisher. Gates must follow **the subscription lifecycle**, not just controller return.

### 14.2. Consistency Waits Are Not “Connection Leaks”

SQL++ `REQUEST_PLUS` may wait for GSI catch-up, especially after heavy writes or failover/rebalance. When drain times out, log query consistency mode and Index backlog/Query wait if available—do not blame every delay on the SDK failing to close sockets.

### 14.3. Never Run DDL or Heavy Scans in Shutdown Hooks

Creating, dropping, or rebuilding indexes during app shutdown consumes load and stalls stops. Schema migrations belong to controlled deployment workflows, never `@PreDestroy`.

## 15. Timeouts, Deadlines, and the Shutdown Budget

When `SIGTERM` arrives, the app may be handling a request whose HTTP deadline exceeds what the orchestrator grants. Define a **total budget** rule.

~~~text
Kubernetes termination grace window    e.g. 70s
  Optional preStop/drain signal          portion
  Ingress/endpoints propagation          portion
  HTTP graceful stop                     up to framework limit
  Worker/DB in-flight drain              e.g. max 25s
  SDK close / environment shutdown       needs buffer
  Final logs/exit                        remainder
~~~

Numbers are illustrative only, not standard defaults. Budgets can **overlap** across phases, yet never configure phases independently and assume the sum fits termination grace.

### 15.1. Deadline Rules for In-Flight Work

- New work must be rejected when draining.
- Existing work continues only if it can plausibly complete within a reasonable deadline.
- Retries/backoff must honor **remaining total budget**, not restart a full timeout per attempt.
- If a write outcome cannot be verified before the deadline, persist uncertain state per workflow design.
- When budget expires, log outstanding counts/operation categories; never block the JVM forever.

### 15.2. `SIGKILL` Can Arrive Earlier Than Expected

Node crashes, pod evictions, operator force-deletes, or runtime failures can cut time short; no shutdown code covers every case. Business correctness must defend against duplicates/replays from the start.

## 16. Reactive WebFlux: Drain by Subscription, Not by Method Call

With `ReactiveCouchbaseRepository`/`ReactiveCouchbaseTemplate` or the reactive SDK, creating a `Mono`/`Flux` does not run I/O. The code below **miscounts**:

~~~java
// Wrong: counts only Mono creation, not actual I/O.
inFlight.incrementAndGet();
Mono<OrderDocument> publisher = repository.findById(id);
inFlight.decrementAndGet();
return publisher;
~~~

Subscription can happen after the Controller returns the Publisher, and HTTP clients can cancel before the Server operation finishes. Draining must span **the active subscription lifetime**.

### 16.1. Minimal Reactive Gate

Reuse the same `OrderDbGate` idea, placing in-flight acquisition/release inside `Mono.defer` and `doFinally`.

~~~java
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;

import reactor.core.publisher.Mono;

public final class ReactiveDbGate {
    private final AtomicBoolean accepting = new AtomicBoolean(true);
    private final AtomicInteger active = new AtomicInteger();
    private final CompletableFuture<Void> drained =
            new CompletableFuture<>();

    public <T> Mono<T> guard(Mono<T> source) {
        return Mono.defer(() -> {
            if (!accepting.get()) {
                return Mono.error(
                        new OrderDbGate.DrainingException());
            }

            active.incrementAndGet();

            if (!accepting.get()) {
                release();
                return Mono.error(
                        new OrderDbGate.DrainingException());
            }

            return source.doFinally(signal -> release());
        });
    }

    public void beginDrain() {
        accepting.set(false);
        if (active.get() == 0) {
            drained.complete(null);
        }
    }

    public boolean awaitDrain(Duration budget) throws Exception {
        try {
            drained.get(
                    budget.toMillis(), TimeUnit.MILLISECONDS);
            return true;
        } catch (java.util.concurrent.TimeoutException timeout) {
            return false;
        }
    }

    public int active() {
        return active.get();
    }

    private void release() {
        if (active.decrementAndGet() == 0 && !accepting.get()) {
            drained.complete(null);
        }
    }
}
~~~

**Boundary explanation:**

- `Mono.defer` checks the gate **on each subscription**, not when the Publisher is constructed.
- If drain started before subscription, new subscribers receive an error without touching the SDK.
- A subscription already active when drain begins gets a chance to finish.
- `doFinally` runs on complete, error, or cancel to decrement the count.
- On downstream cancel, `active` may drop to 0 without guaranteeing the remote write rolled back or the server stopped immediately.
- `awaitDrain` blocks **only on the shutdown management thread**, never on a Reactor Netty event loop.
- This example wraps **`Mono`**. For `Flux`, use `Flux.defer` with equivalent terminal/cancellation tracking.

### 16.2. Reactive Retries Change the Meaning of “Active”

If `guard` sits inside `retryWhen`, each retry attempt is counted individually; if `guard` wraps outside, it spans the logical operation and its retries. Decide whether drain awaits the **logical business workflow** or a single SDK attempt; for writes, business safety outweighs making a gauge drop to 0 quickly.

### 16.3. Never Call `block()` to “Make Sure It Finished”

~~~java
// Anti-pattern inside a WebFlux event loop:
OrderDocument order = reactiveRepository.findById(id).block();
~~~

Blocking neither makes transactions nor the SDK safer; it risks thread starvation, extends shutdown, and turns HTTP p99 into secondary failures.

## 17. Cancellation: Difference Between Client Cancellation and Couchbase Outcomes

An HTTP client closes the connection while `Mono<MutationResult>` has not emitted yet. Reactor emits cancel; the JVM stops waiting. However:

1. The request may already have been sent to the Data Service.
2. The server may already have applied the mutation.
3. The ACK may be in transit or lost.
4. SDK/framework cancellation semantics vary by operation.
5. The application may miss the mutation token or CAS result.
6. Transaction commit outcomes may likewise be unknown to the caller.

**Never interpret `doOnCancel` as “the mutation did not happen”.** For Orders/Inventory/Payments, persist a logical command ID and perform readback/reconciliation whenever possible, even if the HTTP request was canceled.

### 17.1. Streaming SQL++/Queries

If an endpoint streams a `Flux<Row>`, track:

- time-to-first-row,
- total stream duration,
- rows emitted/consumed,
- cancel/error/complete,
- SDK Query result/cursor lifecycle per actual API,
- downstream HTTP write completion.

A client canceling a stream after 5 rows does not mean the Query Service did no work on the rest; during drain, handle cancellation per your SDK/version contract.

### 17.2. Fire-and-Forget Creates “Orphaned Work”

Code to avoid:

~~~java
reactiveRepository.save(order).subscribe();
return Mono.just("saved");
~~~

HTTP returns success **before** the server confirms the write; drain cannot easily track whether this Publisher is still running. Return the Publisher properly to the framework or hand the job to a background system with ownership/persistent state—never call `subscribe()` and drop the result.

## 18. Retries and Circuit Breakers While Draining

Shutdown is a poor time to launch long retry chains:

| Situation | Policy to Consider |
| --- | --- |
| KV read transient failure, budget remains | Bounded retry if budget and operation semantics permit |
| New HTTP request while draining | Reject immediately; start no new DB operations |
| In-flight read already retried many times | Cap attempts to remaining shutdown/HTTP deadline |
| KV insert timeout, ambiguous outcome | Never create a new document ID; verify/reconcile |
| SQL++ `REQUEST_PLUS` waiting on GSI | May exceed drain budget; never silently downgrade consistency |
| Unknown transaction commit | Requires domain-state reconciliation |
| Breaker open from Query outage | Never half-open with heavy queries on a terminating pod |
| Queue consumer receiving final message | Ack/checkpoint strictly per contract to avoid data loss |

### 18.1. Do Not Mix Draining Errors with Database Outages

A `DrainingException` from the app gate means the application **intentionally refuses new work**. Give it a dedicated metric like `reason=draining`—never lump it into `couchbase_timeout` stats or “Data node DOWN” alerts.

### 18.2. Do Not Destroy Idempotency State on Shutdown

If the app keeps idempotency records in an in-memory map, restarts erase records of commands awaiting ACKs. For critical workflows, store persistent records/documents with domain-appropriate TTL and concurrency protection. Keep stable IDs across both retries and restarts.

### 18.3. Circuit Breakers Do Not Replace Gates

Breakers open/close based on health/error history. A `DRAINING` gate is a pod lifecycle decision. Never use a circuit breaker as the sole shutdown switch, since a breaker might half-open while the instance is terminating.

## 19. KV Writes, CAS, and Durability at Process Exit

Couchbase KV mutations carry distinct assurance layers:

| Mechanism | What It Helps With | What It Does Not Automatically Guarantee |
| --- | --- | --- |
| **ACK from SDK call** | Confirms result per API and chosen durability | That external non-DB side effects finished |
| **CAS/`@Version`** | Detects concurrent overwrites | Does not turn network timeouts into rollbacks |
| **Durability level** | Governs persistence/replication ACKs per cluster/version | Exactly-once business operations |
| **Idempotency key** | Identifies the same logical command across retries | Does not replace multi-resource transactions |
| **Transaction** | Coordinates atomicity/consistency within supported scope | Does not cover external payment/email systems |
| **GSI consistency** | Controls freshness on post-mutation SQL++ reads | Does not keep the app running after `SIGKILL` |

### 19.1. Case: “ACK Lost Right as the Process Closes”

~~~mermaid
sequenceDiagram
    participant APP as Orders API
    participant SDK as Java SDK
    participant KV as Couchbase Data Service
    APP->>SDK: insert stable Order key
    SDK->>KV: mutation
    KV->>KV: apply mutation
    KV--xSDK: ACK never reaches client
    APP->>APP: termination deadline reached
    Note over APP,KV: Operation outcome unverified
~~~

Once restarted, when the client resends **the same idempotency key**, the app should read/verify the document or retry insert with the same key under its designed policy—never generate a brand-new UUID.

### 19.2. A CAS Conflict After Retry May Mean the Prior Write Ran

An initial `replace` succeeded while the response was lost. Retrying with the old CAS reports a conflict—either from that same operation's prior write or another writer. Read back state/command fingerprints and resolve by business logic; never overwrite CAS blindly.

### 19.3. Durability Does Not Turn `Cluster.disconnect()` into Commit

Closing the client does not substitute for an unreceived durability acknowledgment. Completed mutations or transactions must be handled via results/contracts at the **operation boundary** before closing resources.

## 20. In-Flight Transactions: Callback Replay and Unknown States

With Couchbase Transactions, the SDK may retry transaction attempts or callbacks where appropriate per API/version. During shutdown:

1. Never start new transactions when the gate is `DRAINING`.
2. Give active transactions a chance to finish within a bounded budget.
3. Track transaction duration, outcomes, and retry counts per actual API.
4. Never place non-idempotent emails, card charges, or external webhooks inside a replayable callback.
5. Never treat commit-time exceptions as guaranteed rollbacks.
6. If the outcome is unknown, keep persistent command/state for reconciliation.
7. Do not close/disconnect the SDK while callbacks still run if drain budget remains.
8. When the deadline expires, log an unknown outcome rather than fabricating success.

### 20.1. Logical Operation Differs from a Transaction Attempt

One transaction can issue multiple KV reads/writes and multiple attempts. Dashboards must separate logical-order completions, transaction completions, SDK attempts, and domain-state confirmations. Never report “processed 5 Orders” simply because 5 attempts occurred.

### 20.2. Outboxes and Consumer Shutdown

When an Order commits and must publish an event, an outbox or state machine lets the event replay after restart. When a consumer shuts down, ack only after the proper confirmation step; a stopped consumer may receive redeliveries and must deduplicate.

### 20.3. Never Run Unbounded Manual Transaction Cleanup

The Transaction SDK and server maintain their own cleanup/metadata mechanisms. A `@PreDestroy` scanning thousands of docs to “fix pending transactions” causes overload and blows past the grace period. Run bounded recovery workflows post-startup outside request teardown.

## 21. TTL, Caches, and Read-After-Write Around Restarts

An “Order not found” after restart does not always stem from dirty SDK shutdown:

- The document's TTL may genuinely have expired.
- `NOT_BOUNDED` SQL++ queries may temporarily miss the mutation in the GSI.
- Caffeine/Redis/HTTP/frontend caches may serve stale data.
- A session may read from a replica with different freshness semantics.
- An Order ID may have been regenerated on retry, looking up the wrong key.
- RBAC/collection mapping may differ between two app versions during a rolling update.

### 21.1. Never Swap `REQUEST_PLUS` to `NOT_BOUNDED` Just to Drain Faster

A workflow requiring newly written Orders to appear in lists must not silently weaken consistency. If a query cannot meet its freshness SLO before the deadline, return a contract-compliant error/uncertain state instead of trading correctness for speed.

### 21.2. Cache Invalidation Can Span Restarts

If shutdown happens between a mutation and publishing a cache-eviction event, the system may serve stale cache entries post-restart. Use transactional/outbox/invalidation replay or clear TTL/consistency policies—not merely closing the SDK cleanly.

## 22. Kubernetes Deployment: Grace Period, Probes, and Rolling Updates

Illustrative PodSpec configuration excerpt:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      terminationGracePeriodSeconds: 75
      containers:
        - name: orders-api
          image: registry.example.invalid/orders-api:TAG
          ports:
            - containerPort: 8080
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: 8080
            periodSeconds: 2
            failureThreshold: 30
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: 8080
            periodSeconds: 10
            failureThreshold: 3
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            periodSeconds: 5
            failureThreshold: 3
~~~

**Numbers are examples only**, not optimal settings for every pod. Verify `timeoutSeconds`, expected startup, HTTP drain, SDK cleanup, and traffic patterns.

### 22.1. What Happens When a Pod Terminates?

In principle, orchestration initiates pod termination. Kubernetes runs lifecycle hooks, sends `SIGTERM` to the process, and grants a grace period before forced kill. Endpoint routing/Ingress/service mesh updates are not instantaneous; already-admitted requests and keep-alive connections remain.

### 22.2. `preStop` Is Optional, Not Magic

A `preStop` hook can signal the app to start draining via a **secured internal** endpoint, yet the hook itself eats into the termination grace period; avoid habitually running `sleep 30` assuming the load balancer dropped the endpoint.

If using a hook, verify:

- The endpoint is reachable while the process is alive on the right address/port.
- Only kubelet/operators can invoke it, with auditing/authorization as needed.
- It flips the app gate/readiness to the appropriate state **before** task drain.
- It has a timeout and returns quickly without blocking `SIGTERM` forever.
- Lifecycle/termination semantics align with your service mesh and cluster setup.

### 22.3. Readiness `REFUSING_TRAFFIC` and Gates Are Different Things

Spring Boot provides `ApplicationAvailability`/readiness states. An app can publish the corresponding event when drain starts, e.g., via `AvailabilityChangeEvent` per Spring Boot version. However, **readiness false does not instantaneously stop all in-flight HTTP calls**, so gates and deadlines remain essential.

### 22.4. Rolling Updates Must Preserve Capacity

If `maxUnavailable` is too high or new pods bootstrap slowly, the system can lose capacity even with clean old-pod shutdowns. Tune rolling strategies, `maxSurge`, resource headroom, dependency startup, and new-pod readiness. Never stop all old pods before new pods can reach Couchbase.

## 23. Separating Process Shutdown from Couchbase Node Failures

In multi-pod environments:

| Observation | Likely Explanation | First Action |
| --- | --- | --- |
| One pod `DRAINING` and brief 503 rise during rollout | Coordinated shutdown | Check endpoints / rolling config |
| Many pods time out on KV with no rollout | Data/network outage | SDK diagnostics, vBucket/topology, routes |
| KV healthy, SQL++ times out | Query/Index issue | Query Service/Index state/plans |
| DB calls still generated after shutdown starts | Unstopped scheduler/consumer | Find overlooked work source |
| HTTP requests at 0 while DB in-flight > 0 | Background job/transaction | Check ownership and deadlines |
| SDK disconnected before workers finished | Broken lifecycle order | Fix bean phases/ownership |
| `SIGKILL` before cleanup finishes | Grace period too short or hung work | Measure durations / reconcile |
| Pod NotReady while liveness keeps restarting it | Bad health policy | Decouple process health from dependencies |
| Outbound network restored, app still fails | Endpoint discovery/secrets/trust | Compare pod diagnostics and config |
| Duplicate Order appears after restart | Broken idempotency/retries | Inspect logical IDs and DB state |

Do not explain away every timeout during deployment as a Couchbase Server bug. Inspect rollouts, traffic shifts, JVM GC, and dependency health in the same time window.

## 24. Resource Ownership with a Custom `ClusterEnvironment`

An application should pick **one clear model**:

**Model A: Spring Boot/Spring Data auto-configuration.** The Spring container creates and manages SDK clients/beans. Never create an extra client inside services and never call `disconnect` from a borrowed `Cluster` consumer.

**Model B: Application-managed SDK cluster/environment.** The owner closes them only after producers and drain finish.

Conceptual example in Java SDK 3.x:

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.ClusterOptions;
import com.couchbase.client.java.env.ClusterEnvironment;

ClusterEnvironment environment =
        ClusterEnvironment.builder().build();

Cluster cluster = Cluster.connect(
        "couchbases://couchbase.internal.example",
        ClusterOptions.clusterOptions(
                "YOUR_COUCHBASE_USERNAME",
                "YOUR_COUCHBASE_PASSWORD")
            .environment(environment));

try {
    // Run application-owned SDK operations.
} finally {
    try {
        cluster.disconnect();
    } finally {
        environment.shutdown();
    }
}
~~~

**Example limits:**

- Never embed literal passwords in production code; use a secret manager.
- Verify environment creation/shutdown APIs on your exact Java SDK version; method names and lifecycle semantics can change across releases.
- The code illustrates **ownership and ordering**; a web server needs a long lifetime and graceful drain before `finally`, not creating a client inside one HTTP request.
- If an environment is shared by multiple `Cluster`s, shut it down only after **all borrowers have stopped**.
- If the SDK/Boot created the environment, never close it twice.
- Handle partial connect/bootstrap failures with matching cleanup.

### 24.1. A `@Bean` Cluster Can Use Spring's Destroy Method

When defining a custom `@Bean`, you can declare the SDK client's destroy method, while avoiding duplicate `@PreDestroy` hooks. Verify Spring context behavior and connection ownership rather than doubling callbacks.

### 24.2. Do Not Confuse `Cluster.disconnect()` with Stopping the Server Cluster

Calling `disconnect` closes the **application-side SDK client**—it does not shut down Couchbase Server nodes, delete data, or trigger rebalance/failover. Closing an SDK client in pod A does not directly touch pod B's connections beyond shifting aggregate load.

## 25. Logging, Metrics, and Tracing for Shutdown

Useful landmarks:

~~~text
event=shutdown.begin reason=rolling_deploy
event=traffic.drain_started
event=consumer.pause_requested
event=drain.inflight service=kv count=8
event=drain.inflight service=query count=3
event=drain.timeout remaining=2
event=sdk.disconnect.begin
event=sdk.disconnect.complete
event=shutdown.end clean=false
~~~

This is an **application-defined format**, not an SDK default. Never log `customerId`, order bodies, secrets, or raw SDK diagnostics on public channels.

### 25.1. Metrics to Instrument

| Suggested App Metric | Type | Meaning |
| --- | --- | --- |
| `app.shutdown.started` | Counter | Number of times drain started |
| `app.shutdown.duration` | Timer | From start to cleanup/exit phase completion |
| `app.shutdown.clean` | Counter/finite boolean tag | Clean vs. deadline exceeded |
| `app.db.inflight` | Gauge | DB operations currently inside wrapper |
| `app.workers.active` | Gauge | Active jobs/consumers |
| `app.workers.rejected` | Counter | Work rejected while draining |
| `app.write.ambiguous` | Counter | Mutations with unclear outcomes |
| `app.reconciliation.pending` | Gauge | Logical commands awaiting verification |
| `app.sdk.disconnect.duration` | Timer | Client cleanup duration from app viewpoint |

**Never invent SDK/Server metric names.** The names above are **application suggestions** to register with Micrometer or your observability stack.

### 25.2. Do Not Misreport Duration When Killed by `SIGKILL`

If a process is killed before final callbacks run, `shutdown.duration` may never emit. Track **orchestrator events/termination reasons**, pod status, startup reconciliation, and incomplete-shutdown metrics—never take “no error log” as proof of clean shutdown.

### 25.3. Tracing and Correlation

An HTTP request carries its own trace ID. KV/SQL++ calls have spans or client context IDs if instrumentation supports them. During drain, attach lifecycle state in logs/scopes, never putting trace IDs or Order IDs into Prometheus labels due to cardinality/PII.

## 26. Protecting Logs and Credentials During Shutdown

When an app errors and stops, developers may want full SDK `DEBUG` or `cluster.diagnostics()` dumps. Keep controls strict:

1. Never log raw connection strings with passwords/TLS secrets.
2. Never return raw error contexts, hostnames/private IPs, or `QueryResult` bodies to public HTTP.
3. Never log full SQL++ parameters or document JSON.
4. Never put idempotency keys or command fingerprints into metric labels.
5. Allow only authorized operators to view deep diagnostics or alter log levels.
6. Keep `DEBUG`/`TRACE` time-boxed, narrowly scoped to a few pods/categories, with sampling.
7. Store trace/request IDs in systems with RBAC and clear retention.
8. Audit observability exporters at shutdown: never block the JVM forever flushing logs.
9. Never bake secrets into Docker images or unprotected ConfigMaps.
10. Never leave an unprotected `/internal/drain` endpoint that lets outsiders force pods to refuse traffic.

### 26.1. Logs Must Reflect Actual Outcomes

Log `outcome=shutdown_timeout` when deadlines expire—never `outcome=success` merely because `finally` ran. `Cluster.disconnect()` returning does not prove all mutations/transactions finished.

## 27. Unit Tests: Verify the Admission Gate Actually Waits for In-Flight Work

A gate is only trustworthy if tests cover critical races: rejecting new work after drain, not reporting drained while work remains, and always decrementing in-flight even on exceptions.

JUnit 5 example testing `OrderDbGate` from section 8, without needing Couchbase Server:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;

class OrderDbGateTest {

    @Test
    void rejectsNewWorkAndWaitsForExistingWork()
            throws Exception {

        OrderDbGate gate = new OrderDbGate();
        CountDownLatch entered = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);

        ExecutorService executor =
                Executors.newSingleThreadExecutor();

        try {
            Future<String> oldWork = executor.submit(() ->
                    gate.execute(() -> {
                        entered.countDown();
                        try {
                            release.await();
                        } catch (InterruptedException e) {
                            Thread.currentThread().interrupt();
                            throw new RuntimeException(e);
                        }
                        return "OK";
                    }));

            assertTrue(entered.await(2, TimeUnit.SECONDS));
            assertEquals(1, gate.inFlight());

            gate.beginDrain();

            assertFalse(gate.accepting());
            assertFalse(gate.awaitDrain(
                    Duration.ofMillis(20)));

            assertThrows(
                    OrderDbGate.DrainingException.class,
                    () -> gate.execute(() -> "NEW"));

            release.countDown();

            assertEquals(
                    "OK", oldWork.get(2, TimeUnit.SECONDS));
            assertTrue(gate.awaitDrain(
                    Duration.ofSeconds(1)));
            assertEquals(0, gate.inFlight());
        } finally {
            release.countDown();
            executor.shutdownNow();
        }
    }
}
~~~

**Additional assertions worth adding:**

1. `beginDrain()` with zero active work reports drained immediately.
2. An operation throwing `RuntimeException` still decrements in-flight in `finally`.
3. Multiple concurrent tasks completing never push the count negative.
4. A task starting right at the `DRAINING` transition never enters the SDK if it did not pass the gate.
5. `awaitDrain` returns `false` on budget expiry without assuming tasks rolled back.
6. Calling `beginDrain()` repeatedly does not reopen the gate.
7. Tests create no unnecessary SDK `Cluster` or network calls.

### 27.1. Avoid Flaky Race Tests

A test calling `Thread.sleep(500)` and assuming a worker entered the gate flakes under CI CPU load. Use `CountDownLatch`, futures, and bounded waits to synchronize asserted states.

### 27.2. `DRAINING` Is a One-Way State

A terminating instance must not flip `accepting=true` upon receiving a late callback. If you need an independent admin pause/resume feature, build a separate state machine instead of reusing a completed `drained` future.

## 28. Reactive Unit Tests: Subscribe, Cancel, and Terminal Cleanup

For `ReactiveDbGate` in section 16, test these cases:

| Test | Expected Outcome |
| --- | --- |
| Create `Mono`, do not subscribe | `active=0` |
| Subscribe to `Mono.never()` | `active=1` until cancel |
| Call `beginDrain()` while subscription is active | New subscriptions rejected |
| Cancel subscription | `doFinally` drops `active` back to 0 |
| Upstream `Mono.error(...)` | Error propagates, `active` returns to 0 |
| Upstream success | Result preserved, `active` returns to 0 |
| Deadline expires before subscription finishes | Shutdown logs drain timeout, no fake success |
| `retryWhen` resubscribes | Attempt vs. logical operation counts clearly defined |
| Nested service calls | Logical in-flight not arbitrarily double-counted |

Example with `StepVerifier` (Reactor Test dependency) using fake publishers:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class ReactiveDbGateTest {

    @Test
    void subscriptionAfterDrainIsRejected() {
        ReactiveDbGate gate = new ReactiveDbGate();

        Mono<String> publisher =
                gate.guard(Mono.just("OK"));

        assertEquals(0, gate.active());

        gate.beginDrain();

        StepVerifier.create(publisher)
                .expectError(
                        OrderDbGate.DrainingException.class)
                .verify();

        assertEquals(0, gate.active());
    }
}
~~~

**Note:** This tests subscription gating, not SDK remote cancellation. To prove in-flight writes after client cancel are reconciled, run integration/fault tests with stable idempotency keys.

### 28.1. A Reactive Gate Only Protects Properly Wrapped Publishers

If a background service calls `reactiveRepository.save(order).subscribe()` directly without the gate, `active` may read 0 while the SDK operation is running. Never rely on that gauge to allow SDK disconnect without inventorying all I/O-spawning paths.

## 29. Integration Tests: Shutdown Ordering and SDK Close

In a Spring Boot **test application** with a fake SDK adapter or authorized Testcontainers / test Couchbase cluster, test the entire shutdown path:

1. Send an HTTP request held inside the service under latch control.
2. Verify the request passed the admission gate.
3. Trigger Spring context close / graceful stop.
4. Verify the app rejects **new top-level work**.
5. Verify the existing request finishes when the latch/fake DB call releases.
6. Verify the SDK owner calls `disconnect` **only after** the existing request finishes.
7. Verify schedulers/consumers produce no new work while draining.
8. Verify there is no double-close of `Cluster`/`ClusterEnvironment`.
9. Verify shutdown does not hang if a fake operation never completes.
10. Verify termination reason and clean/timeout metrics match contracts.

### 29.1. Recording Order with a Fake Resource

A fake owned resource can append events to a thread-safe list:

~~~text
shutdown.begin
admission.closed
workers.paused
existing.order.done
sdk.disconnect.begin
sdk.disconnect.complete
shutdown.end
~~~

Assert **happens-before order** instead of fragile millisecond timestamps. Use futures/latches and bounded timeouts for async callbacks.

### 29.2. Distinguish Spring Context Close from Kubernetes `SIGTERM`

A test calling `context.close()` tests Spring lifecycle, yet does not reproduce kubelet routing, ingress propagation, `preStop`, and `SIGKILL`. Run an end-to-end test in a lab cluster to verify the real PodSpec/Service config.

### 29.3. Avoid Uncontrolled Absolute Timing Assertions

A test asserting “pod must stop within 500 ms” flakes under CI load/GC. Set upper bounds from defined budgets, log shutdown duration and failure reasons if exceeded, and never turn performance benchmarks into unit tests.

## 30. Testing Rolling Updates and Termination in the Lab

In a **non-production** environment with test Order workloads and a suitable Couchbase cluster:

| Phase | Controlled Action | Metric / Criterion |
| --- | --- | --- |
| Baseline | Run GET/POST/SQL++ with test data | Baseline p95/p99, 5xx, in-flight, errors |
| Normal drain | Roll out a pod | Pod accepts no new work after drain |
| Long KV request | Hold one KV read/fake SDK call | Drain waits boundedly, no early close |
| Slow SQL++ | Run a slow test Query | HTTP/server budget honored, no new queries |
| Background consumer | One message mid-processing | Intake pauses, ack after valid state |
| Reactive cancellation | Client drops stream | Never reports write rolled back |
| Write timeout | Simulate lost ACK | Retry with same idempotency key, zero duplicates |
| Force kill | Grace expires in lab | Startup reconciliation handles pending work |
| Recovery | New pod Ready, traffic stable | SLOs restored, zero unintended duplicates |

### 30.1. Scope Failure Injection Properly

Never kill Couchbase Server, cut production networks, run massive synthetic writes/deletes, or inject partitions in production to “test shutdown”. Run only in authorized lab clusters with rollback and fixture cleanup.

### 30.2. Never Verify Exactly-Once Merely by Counting HTTP 2xx

A create command might be written twice under two keys while the Controller returns one response. Check **post-recovery domain state**, idempotency records, duplicate detection, and inventory/payment side effects—not just HTTP statuses.

### 30.3. Test Readiness + Ingress Propagation

After readiness flips false, in-flight requests or keep-alive connections from load balancers can still arrive. Verify the gate handles them cleanly. Never assume a failed probe instantaneously stops all TCP packets.

## 31. Incident A: Rolling Deploy Closes the SDK Before Schedulers Stop

**Hypothetical timeline:**

~~~text
14:00:00  Pod receives SIGTERM
14:00:01  HTTP server begins graceful stop
14:00:02  Bean owning Cluster calls disconnect()
14:00:03  Still-running @Scheduled task calls Repository.findById
14:00:04  SDK operation fails because client is already closed
14:00:05  Scheduler retries continuously, flooding logs
14:00:20  Pod gets SIGKILL with executor threads still alive
~~~

**Why did it happen?**

- No explicit lifecycle ordering between schedulers/workers and the SDK owner.
- Spring web-server drain does not cover `@Scheduled` tasks.
- The task never checked the `DRAINING` gate.
- Possible duplicate or premature cleanup callback/`destroyMethod`.
- Retry loop unaware of the shutdown deadline.

**Fix direction:**

1. Register one gate used across all critical DB workloads.
2. At shutdown start, pause scheduler/consumer intake.
3. Keep the SDK alive until in-flight work drains within budget.
4. Let only the owner/framework close `Cluster` and environment, once.
5. Test lifecycle ordering with fake client logs and latches.
6. Measure outstanding tasks, SDK disconnect duration, and shutdown timeouts.
7. If a worker cannot finish, persist/checkpoint state for restart instead of waiting forever.

**Recovery criteria:** Zero SDK calls after disconnect, zero messages acked before processing, pods exit within grace, and unfinished jobs resolve post-restart under the idempotency contract.

## 32. Incident B: `SIGKILL` Mid-Order Creation

**Hypothetical timeline:**

~~~text
15:10:00  POST /orders with idempotencyKey=K17
15:10:01  KV insert sent to Couchbase
15:10:02  Server may have saved the Order
15:10:03  Termination grace expires, process killed
15:10:04  HTTP client never receives success/ACK
15:10:10  Client retries the same command
~~~

**Crux:** At 15:10:04 the client alone cannot know whether the server created the Order.

Safe workflow:

1. Use a stable `idempotencyKey` from the logical request.
2. Resolve the corresponding document key and verify state/command fingerprint after app recovery.
3. If the matching document exists, return verified details per the API contract.
4. If absent, consider retrying insert with **the same key** per policy.
5. If payment/Inventory sit outside the Order document, reconcile side effects/outbox/transactions.
6. If state remains unverifiable, keep a pending/unknown status and a repeatable reconciliation job.
7. Monitor pending counts older than SLO; alert when unverified items linger.

**Never do this:** “Saw no HTTP 201 so the Order definitely wasn't created; generate a new UUID and charge the card again.”

### 32.1. Why Is Drain Helpful Yet Insufficient?

Graceful shutdown lowers the odds of cutting a write mid-flight during rolling deploys, yet cannot stop OOMs, crashes, or node kills. Idempotency and domain-state verification protect even when `@PreDestroy` never runs.

## 33. Incident C: SQL++ Stream Unfinished While HTTP Stopped New Requests

**Hypothetical symptoms:**

~~~text
16:00:00  GET /orders/export starts Flux<Row>
16:00:01  Pod enters DRAINING
16:00:02  HTTP server rejects new requests
16:00:03  Query stream still has unread rows
16:00:04  Cluster.disconnect() called too early
16:00:05  HTTP response severed, exporter receives truncated file
~~~

**Possible causes:**

- Logic counted only controller `Flux` creation, not subscription.
- Lifecycle closed the SDK before the reactive stream reached terminal state.
- Export lacked size/page/cancellation/error semantics.
- HTTP graceful shutdown timeout was shorter than needed for huge exports.
- App lacked resumable exports/cursor checkpoints, forcing restarts from scratch.

**Improvements:**

1. Measure time-to-first-row, total stream duration, and cancellations.
2. Place the reactive gate from subscription through complete/error/cancel.
3. Design large exports as background jobs with persistent state and stored file artifacts instead of holding long HTTP streams when appropriate.
4. Keep the SDK alive until drain or deadline; do not promise every giant export beats `SIGKILL`.
5. If a stream is severed, treat the response as failed or resumable per contract—never log “export success”.
6. Test client cancellations and rolling deploys under concurrent Query/Index load.

## 34. Operational Runbook for Unclean Shutdowns

~~~mermaid
flowchart TD
    A["Pod shuts down with errors or SIGKILL"] --> B{"Was there an app draining event?"}
    B -->|No| C["Crash/OOM/force kill; inspect pod termination reason"]
    B -->|Yes| D["Check intake pause and in-flight counters"]
    D --> E{"Any unfinished DB operations?"}
    E -->|Yes| F["Classify KV write, Query, transaction"]
    E -->|No| G["Check SDK ownership / disconnect"]
    F --> H["Ambiguous outcome? Verify / reconcile"]
    G --> I["Phase order, executors, environment cleanup"]
    C --> H
    H --> J["Recover and verify data/SLOs"]
    I --> J
~~~

**On-call sequence:**

1. Identify pod, rollout revision, termination start time, and termination reason (`SIGTERM`/`SIGKILL`/OOM/crash).
2. Compare `terminationGracePeriodSeconds`, `preStop`, startup/liveness/readiness, and Spring graceful settings.
3. Inspect lifecycle logs: drain begin, HTTP stop, consumer pause, in-flight counts, SDK disconnect, end.
4. Check whether new DB requests fired after drain started; hunt down schedulers, message listeners, and fire-and-forget Publishers.
5. Verify ownership: Spring-managed vs. custom `Cluster`/`ClusterEnvironment`, premature or double closes.
6. Separate unfinished **KV reads**, **ambiguous KV writes**, **Query streams**, and **unknown transaction commits**.
7. For writes, keep logical command IDs and verify idempotency fingerprints/state; never retry with a new ID.
8. For Queries, inspect Index/Query health, consistency waits, and non-terminal Publishers.
9. Check executor shutdowns/deadlocks, excessive retries, or non-cancelable tasks.
10. Compare Kubernetes traffic drain and readiness propagation for late HTTP requests.
11. If the pod was force-killed, check startup reconciliation/outboxes and message redelivery.
12. Tune budgets/ordering/gates based on evidence and re-test in the lab.
13. Post-rollout, verify HTTP SLOs, error rates, pending commands, duplicate Orders, and data freshness.
14. Archive a redacted postmortem and add regression tests for similar cases.

### 34.1. Temporary Mitigations vs. Long-Term Fixes

Raising the grace period reduces forced kills yet cannot fix a worker that never exits, double SDK closes, or infinite retries. A proper fix bounds work, enforces lifecycle order, and reconciles domain state.

### 34.2. Do Not Restart Every Pod to Fix One Pod's Bug

A rollout leaving too few available pods requires reviewing deployment strategy/capacity. During a shared Couchbase outage, restarting the whole fleet can spark a bootstrap storm; distinguish app shutdown bugs from dependency outages.

## 35. Common Mistakes

1. Closing `Cluster` immediately upon `SIGTERM` without draining in-flight DB operations.
2. Enabling `server.shutdown=graceful` and assuming background jobs stopped too.
3. Putting `@PreDestroy` calling `cluster.disconnect()` inside every service borrowing the shared client.
4. Closing a `ClusterEnvironment` while other clients still use it.
5. Failing to shut down an app-owned environment, leaking resources.
6. Calling `Cluster.connect` on every request or health probe.
7. Treating `Bucket`/`Collection` handles as per-handle sockets to close.
8. Forgetting to stop schedulers/consumers so they fire SQL++ after SDK close.
9. Using fixed `Thread.sleep` instead of real in-flight tracking.
10. Waiting indefinitely during shutdown until `SIGKILL` strikes unexpectedly.
11. Treating `HTTP active = 0` as proof zero background DB operations remain.
12. Measuring a `Mono` as “completed” before subscription.
13. Calling fire-and-forget `subscribe()` inside services.
14. Treating `doOnCancel` as a guarantee the KV write never committed.
15. Treating ambiguous timeouts as “server definitely didn't write”.
16. Retrying `POST /orders` with a new UUID.
17. Assuming a CAS conflict after retry is definitely another writer.
18. Putting payment/email calls inside replayable transaction callbacks.
19. Acking queue messages before confirming write outcomes.
20. Shutting down executors before child tasks they serve finish.
21. Putting heavy `REQUEST_PLUS` queries into readiness probes.
22. Binding Couchbase health to liveness so shared outages trigger restart storms.
23. Assuming readiness false instantly stops requests over keep-alive connections.
24. Adding a long `preStop sleep` without budgeting it inside Kubernetes grace period.
25. Setting grace period shorter than total drain + cleanup capacity.
26. Closing the SDK via both `@PreDestroy` and a separate `destroyMethod`.
27. Not logging shutdown stages or outstanding counts.
28. Printing raw SDK diagnostics, credentials, or customer IDs into public logs.
29. Skipping index freshness/cache checks after rolling deployments.
30. Treating process exit code 0 as proof there are no duplicate or pending Orders.

## 36. Hands-On Exercises

### A. `Cluster.disconnect()` Called Before `@Scheduled` Task Finishes

**Task:** Redesign the lifecycle.

**Solution guide:** Route scheduler/DB operations through the gate, pause new triggers, drain tasks boundedly, and only then let the owner/framework close `Cluster`; test phase ordering.

### B. Reactive `Mono` Created at 10:00, Subscribed at 10:01

The pod started draining at 10:00:30. Should I/O execute upon subscription?

**Solution guide:** If the subscription-time gate checks `DRAINING`, the new request is rejected. Count in-flight at subscription, not `Mono` creation.

### C. HTTP Requests at 0, Yet `inFlightDb = 5`

**Task:** Find the 5 running operations.

**Solution guide:** Likely schedulers, queue consumers, transactions, or detached async/`Flux` work. Track work outside HTTP and do not close the SDK just because the web server is empty.

### D. `SIGKILL` Before Receiving Order Insert ACK

**Solution guide:** Unknown whether the server wrote; retry with the same idempotency key, read back/verify fingerprint, and reconcile transaction/payment side effects. Never generate a new UUID.

### E. Two Beans Both Call `disconnect()`

**Solution guide:** Establish one owner; keep a single `destroyMethod`/`@PreDestroy` per Spring context. Test close counts.

### F. Kubernetes Readiness Is DOWN Yet New Requests Still Arrive

**Solution guide:** Ingress propagation/keep-alive connections; the application gate must reject new top-level DB work with a proper HTTP error contract.

### G. `preStop sleep 60s`, Grace Period 30s

**Solution guide:** The hook burns the entire budget and the process gets killed before cleanup. Design a total budget using a controlled drain signal instead of blind sleep.

### H. Transaction Callback Sends Email Twice After Retry

**Solution guide:** Remove external side effects from callbacks; use an outbox/job with idempotency and verified commit state.

### I. SQL++ `REQUEST_PLUS` Waits on GSI During Pod Shutdown

**Solution guide:** Check Index backlog/freshness SLO, use bounded drain, and return contract-compliant errors; never silently weaken consistency.

### J. `context.close()` Test Passes, Real Rollout Fails

**Solution guide:** Run integration tests in a Kubernetes lab covering kubelet `SIGTERM`/`preStop`/Service endpoint propagation, grace periods, ingress, message consumers, and SDK ownership.

## 37. Production Checklist: Clean Shutdown and Closing SDK Resources

- [ ] Lifecycle diagram covering ingress → business/workers → SDK → observability/exporters?
- [ ] Distinguished graceful shutdown, `SIGKILL`, crashes, and network partitions?
- [ ] `server.shutdown=graceful` and phase budgets configured for your Spring Boot version?
- [ ] Kubernetes termination grace covers total drain/cleanup with margin?
- [ ] Readiness/ingress routing coordinated with an application gate, not just a probe?
- [ ] Gate rejects new DB operations when `DRAINING`?
- [ ] In-flight work counted accurately for both sync calls and reactive subscriptions/`Flux` terminal signals?
- [ ] `@Scheduled`, `@Async`, queue consumers, and retry loops stop new top-level work?
- [ ] Child tasks of in-flight work allowed to finish before executor shutdown?
- [ ] Zero fire-and-forget `subscribe()` calls on business write paths?
- [ ] Background message acks/checkpoints strictly follow verified write outcomes?
- [ ] Pending/retry budgets capped and aware of remaining shutdown deadlines?
- [ ] `Cluster` ownership clearly defined (Spring Boot-managed vs. custom-owned)?
- [ ] Zero duplicate destroy callbacks closing the same client?
- [ ] Custom `ClusterEnvironment` shuts down only after all borrowers disconnect?
- [ ] Never closing `Bucket`/`Collection` handles as standalone sockets?
- [ ] Never opening new SDK connections per request or shutdown probe?
- [ ] SDK close starts only after drain finishes or deadline expires?
- [ ] Cleanup never falsely claims all writes/transactions committed?
- [ ] Ambiguous KV writes have stable idempotency keys and reconciliation?
- [ ] CAS/`@Version` conflicts distinguished from timeouts?
- [ ] Durability policy documented per business contract and topology?
- [ ] Transaction callbacks free of non-idempotent external side effects?
- [ ] Query/Index `REQUEST_PLUS`/freshness never downgraded during shutdown?
- [ ] HTTP deadlines, worker drain, SDK cleanup, and Kubernetes grace balanced?
- [ ] Client cancellations never treated as mutation rollbacks?
- [ ] Kubernetes `preStop` (if used) secured, bounded by timeout, and counted in grace period?
- [ ] Graceful stop verified on the serving port, not only management port?
- [ ] Rolling strategy keeps enough Ready replicas to prevent capacity loss?
- [ ] Logs/metrics track drain start, in-flight, timed-out work, and disconnect duration?
- [ ] Never logging PII, credentials, raw Query parameters, or private topology?
- [ ] Tests use latches to verify SDK never closes before in-flight completion?
- [ ] Tests cover cancellation, ambiguous writes, retries, and double-close scenarios?
- [ ] Lab rollouts test end-to-end `SIGTERM`/`SIGKILL`/traffic drain?
- [ ] Consumer redelivery/idempotent replay/reconciliation verified post-restart?
- [ ] Runbook verifies SLOs, data freshness, and duplicate prevention post-rollout?

## 38. Conclusion

**Controlled shutdown is far more than calling `Cluster.disconnect()` when the JVM exits.** It is a coordinated sequence across the HTTP server, readiness/ingress, service admission, schedulers/consumers, active tasks, transaction/SQL++/KV operations, SDK clients, and owner-managed environments. The goal is accepting zero new work on a closing client while giving existing work a **bounded budget** to finish.

With **Spring Data Couchbase**, pair **Spring Boot graceful shutdown** with an **admission gate/`SmartLifecycle`**, track reactive work from **subscription to terminal signal**, separate Spring-owned from application-owned `Cluster`/`ClusterEnvironment` lifecycles, and prevent double closes. For writes, always preserve **stable idempotency keys, CAS/`@Version`, durability, and transaction/outbox semantics**: cancellation, timeouts, or `SIGKILL` never prove the server did not apply a mutation.

An operationally ready system both **shuts down in the right order** and **recovers data and business state accurately when an unexpected failure breaks that order**. Consider a rollout successful only after post-restart availability, p95/p99, backlogs, pending/ambiguous commands, and Order correctness are all verified.
