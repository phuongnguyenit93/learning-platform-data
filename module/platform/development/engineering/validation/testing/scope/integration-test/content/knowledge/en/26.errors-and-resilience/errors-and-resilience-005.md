# Backpressure, Full Queues, and Job Rejection Behavior

## 1. The Problem: A System Keeps Accepting Work When Out of Capacity

Suppose a learning platform accepts automated grading requests. After HTTP `POST /api/submissions/{id}/grade`, a worker reads data, computes the score, writes to PostgreSQL, and publishes an event to Kafka. On a normal day there are 20 requests/second; when an exam ends, 5,000 learners submit simultaneously.

If the server simply pushes every request into an unbounded queue, HTTP initially returns `202 Accepted` very fast. Soon queued submissions wait longer and longer, the heap balloons, connection pools saturate, clients retry, and in-memory jobs vanish if the process restarts. If you add unbounded workers instead, PostgreSQL or the grading service overloads even faster. If you simply drop requests when the queue fills while still returning success, the system produces **false success** and silently loses work.

What must be tested is not merely speed, but the **overload contract**:

- When does the system allow work in?
- What are the maximum concurrency and queue capacity limits?
- When full, do producers **wait**, **slow down**, **get rejected**, **get intentionally dropped**, or **get durably persisted for later execution**?
- Who sees the rejection, and how is it surfaced over HTTP, Kafka, RabbitMQ, or internal APIs?
- Can an "accepted" record be saved with no worker ever picking it up?
- When load subsides, do queues drain and resources release?

This lesson belongs to the **Errors and Resilience** chapter of module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. The module focuses on integration tests across APIs, services, databases, messaging, and external systems using JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation for stable CI runs.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish backpressure, bounded queues, load shedding, rate limiting, bulkheads, and circuit breakers.
2. Explain why unbounded queues are not a sustainable overload strategy.
3. Design `AbortPolicy`, `CallerRunsPolicy`, discard policies, and HTTP `429/503` responses per business contract.
4. Configure a `ThreadPoolTaskExecutor` with deterministic pool sizes and queue capacity.
5. Write **deterministic** JUnit tests that fill queues using latches rather than `Thread.sleep`.
6. Verify endpoints return appropriate errors without losing work already confirmed accepted.
7. Test demand/cancel/overflow in Reactor/`Flux` and distinguish them from socket-level flow control.
8. Understand backpressure in Kafka consumers, Kafka producers, and RabbitMQ prefetch/queue limits.
9. Test overloaded queues alongside PostgreSQL, brokers, idempotency, retries, and restarts.
10. Observe metrics, resource cleanup, recovery, and diagnose failures in CI.

## 2. Backpressure vs. Work Rejection: Different Natures

**Backpressure** is a mechanism where a consumer signals capacity upstream so the producer slows its emission rate or limits in-flight items. **Rejection/load shedding** refuses or drops requests when configured limits cannot absorb more work. They are related, not identical.

| Mechanism | Effect | Example | Test Question |
| --- | --- | --- | --- |
| Demand-driven backpressure | Consumer requests how many items it can take | Reactive Streams `request(n)` | Does the producer honor demand? |
| Bounded queue | Caps queued items | `ArrayBlockingQueue(100)` | When full, does overflow/rejection occur? |
| Load shedding | Rejects new work | HTTP `503` when shared pool is saturated | Do rejected requests cause side effects? |
| Rate limiting | Caps rate per principal/key | `429 Too Many Requests` per tenant | Does Tenant A exhaust Tenant B's quota? |
| Bulkhead | Isolates resources by dependency/group | Separate pools for grading and email | Does slow email block grading? |
| Circuit breaker | Stops calling a failing downstream per policy | Trips open after repeated 503s | Are downstream calls stopped when OPEN? |
| Retry/backoff | Bounded re-attempts after failure | Retry with jitter and budget | Does it trigger a retry storm? |
| Durable queue | Persists work before execution | PostgreSQL `work_items`/outbox, Kafka topic | Does a restart lose accepted work? |

Crucial distinctions:

1. `Executor.execute(task)` returning without throwing proves only **the executor accepted the task into its queue/worker at that moment**—not that the task finished or survived a crash.
2. `Flux` supporting backpressure does not mean sinks, WebSockets, SSE, database queries, or Kafka producers at either end are bounded.
3. A Kafka topic retains backlog durably per retention; Kafka `pause()` pauses consumer fetching, **it does not** make remote producers slow down.
4. HTTP `429`/`503` are client rejection signals, not a Reactive Streams `request(n)`.

## 3. Guiding Formulas: Arrival Rate, Service Rate, and Wait Time

Let:

- `λ`: arrival rate (items/second).
- `μ`: average processing rate per worker (items/second).
- `c`: number of concurrent workers.
- `Q`: maximum queued items, excluding active items.

In a simplified steady model, approximate capacity is `c × μ`. When `λ > c × μ` persistently, backlog grows and any finite queue fills. Even when `λ < c × μ`, short bursts can fill the queue if too many requests arrive together.

Example: 4 workers each averaging 5 jobs/second give ~20 jobs/second capacity. If 100/second arrive steadily for 10 seconds, the backlog grows by hundreds of items. A queue capacity of 1,000 **only delays** the breaking point; it does not increase sustainable throughput.

**Little's Law** in steady state: `L = λ × W`, where `L` is the average number of items in the system and `W` is the average time spent in the system. This is an observed relationship under suitable assumptions, not an SLA guarantee during bursts or unstable transients.

### Why Larger Queues Can Make Things Worse

| Increasing Queue Capacity | Benefit | Trade-off |
| --- | --- | --- |
| Absorbs short bursts | Fewer immediate rejections | Increases queueing latency |
| Gives room for new tasks | Helpful if workers soon catch up | Retains objects/references in memory |
| Keeps HTTP 202 looking "successful" | Clients believe work was received | Volatile in-RAM work can vanish on restart |
| Pushes overload point later | Buys brief recovery window | Masks saturation from immediate symptoms |

Do not optimize queue size solely to drive `429/503` counts to zero. A system may need to **reject early and explicitly** to protect already-accepted work.

## 4. Boundary Diagram: Who Is Allowed to Accept Work?

```mermaid
flowchart LR
    Client["HTTP client / producer"] --> Admission["Admission control<br/>quota + capacity"]
    Admission -->|accepted| Queue["Bounded queue / durable work log"]
    Queue --> Pool["Limited worker pool"]
    Pool --> DB[("PostgreSQL")]
    Pool --> Broker[("Kafka / RabbitMQ")]
    Admission -->|rejected| Error["429 / 503 / NACK / error result"]
    Test["JUnit integration test"] -. "Capacity + status" .-> Admission
    Test -. "Count + timing" .-> Queue
    Test -. "Committed rows" .-> DB
    Test -. "Messages/ack" .-> Broker
```

Distinguish two architectures:

**A. In-memory bounded executor.** Admission calls `execute()`. Tasks sit in a RAM queue and can be lost if the process crashes. When full, `TaskRejectedException`/`RejectedExecutionException` must be handled. Never claim durability merely because the controller returned 202.

**B. Durable acceptance.** The API persists `PENDING` work into PostgreSQL or a broker before returning 202; background workers with bounded concurrency claim and process it. A full in-memory executor does not lose work: the `PENDING` row remains for another worker to claim later. Even so, the database/broker still needs quota/backlog limits and rejection policies **before promising acceptance**.

Scope your tests to the product's promise: "queued in RAM" is completely different from "durably persisted and retried".

## 5. Define Invariants That Must Never Break

Before choosing annotations or libraries, write the contract table:

| Scenario | Expected Behavior | Oracle |
| --- | --- | --- |
| Pool has capacity | Work accepted | One task runs, valid outcome |
| Worker busy, queue has room | Task queued | Concurrency limit not exceeded |
| Worker busy and queue full | Intentional rejection | Deterministic exception/status; 3rd task **never runs** |
| Client rejected | No fake "accepted" business record | DB/job state accurate |
| Client retries after rejection | Quotas and idempotency enforced | No duplicate side effects |
| Worker completes | Waiting task dequeued | Queue depth drops, no starvation |
| Running task fails | Resource/permit released | Active count drops, error observable |
| Client times out / cancels | Side effects follow policy | Never confuse cancelling HTTP wait with cancelling committed job |
| Process restarts | Durably confirmed work survives | DB/broker PENDING remains, worker processes it |
| One tenant bursts | Other tenants keep their capacity per policy | Fairness/quota/bulkhead tests |

**Negative assertions** like "task did not run" must follow an explicit terminal/rejected state, not merely waiting briefly and assuming it will never execute.

## 6. Choosing Bounded Queues for Java Executors

Java `ThreadPoolExecutor` supports several common queue types:

| Queue | Properties | Notes |
| --- | --- | --- |
| `ArrayBlockingQueue<>(N)` | FIFO, fixed capacity | Good for clear saturation verification |
| `LinkedBlockingQueue<>(N)` | FIFO, bounded when N is specified | Omitting N creates a huge default bound |
| `SynchronousQueue` | Holds no waiting items; direct handoff | When all workers are busy, scales workers or rejects |
| `PriorityBlockingQueue` | Comparator-ordered | Unbounded by default; enforce capacity separately |
| `DelayQueue` | Releases items on expiry | Unbounded; fits scheduled work per contract |

### `ThreadPoolExecutor` Decision Order

Typically:

1. If active workers < `corePoolSize`, spawn a new worker for the task.
2. Once at core, attempt to enqueue the task.
3. If the queue is full and active workers < `maximumPoolSize`, spawn a new worker.
4. If the queue is full **and** workers are at max (or executor is shutting down), invoke `RejectedExecutionHandler`.

Consequence: setting `core=2, max=20, queue=100_000` keeps 2 workers and queues up to 100,000 tasks before creating additional workers. Do not assume `maxPoolSize` scales immediately when core threads are busy.

In Spring `ThreadPoolTaskExecutor`, `queueCapacity > 0` typically creates a bounded `LinkedBlockingQueue`, while `queueCapacity <= 0` uses `SynchronousQueue` depending on implementation. Test the actual configuration rather than inferring from property names.

## 7. Spring `ThreadPoolTaskExecutor`: An Explicitly Bounded Pool

Illustrative application bean for grading workloads:

```java
import java.util.concurrent.ThreadPoolExecutor;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
class GradingWorkerConfiguration {

    @Bean(name = "gradingExecutor", destroyMethod = "shutdown")
    ThreadPoolTaskExecutor gradingExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(8);
        executor.setThreadNamePrefix("grading-worker-");
        executor.setRejectedExecutionHandler(
            new ThreadPoolExecutor.AbortPolicy());
        return executor;
    }
}
```

These capacities are illustrative, not production recommendations. Size pools based on CPU, DB connection pools, downstream latency, memory, quotas, and real load. Spring invokes **lifecycle initialization** for `@Configuration` beans, so do not manually call `initialize()` inside the factory method. `destroyMethod="shutdown"` expresses lifecycle cleanup (`ThreadPoolTaskExecutor` also supports Spring lifecycle/shutdown hooks). Never allocate a new pool per HTTP request; bind pools to context or service lifecycles. Conversely, in **unit/component tests constructing an executor via `new`** in section 11, call `initialize()` manually before submitting tasks.

With this config, when 2 tasks run, up to 8 more queue; once the queue fills, the pool can expand up to 4 workers. **Observed concurrency and capacity depend on submission order and timing.** Saturation tests should use minimal bounds like `core=max=1, queue=1` to lock down behavior deterministically.

### Resource Isolation

Never share one unconstrained executor across CPU-bound grading, network-bound email sending, and memory-heavy CSV exports. A workload- or dependency-scoped bulkhead prevents a slow email server from stalling all grading requests.

## 8. Rejection Policies: No One-Size-Fits-All Choice

| Policy | When Queue/Pool Full | Pros | Risks or Prohibitions |
| --- | --- | --- | --- |
| `AbortPolicy` | Throws `RejectedExecutionException`; Spring may wrap as `TaskRejectedException` | Explicit failure, easy to map to 503 | Caller must catch and handle |
| `CallerRunsPolicy` | Executes task on the calling thread if not shut down | Applies natural backpressure slowing producers | Can block HTTP/event-loop threads, causing timeouts or deadlocks |
| `DiscardPolicy` | Silently drops task | Prevents extra load | Loses work the caller may assume was accepted |
| `DiscardOldestPolicy` | Drops head of queue and retries enqueue | Crude prioritization of newer tasks | Loses older jobs, breaks FIFO/ordering |
| Custom handler | Records metric, returns domain error or durable fallback | Explicit business semantics | Must not block or silently drop work |

For workflows that **must not lose work**, explicit rejection (`AbortPolicy`) or durable persistence is safer than discard policies. If the domain **allows dropping stale progress snapshots**, coalescing/latest-only may be valid—never for payments, audit logs, or critical updates.

### `CallerRunsPolicy` Requires Checking the Actual Thread

`CallerRunsPolicy` does not "defer the request for later." It **runs the task immediately on the submitting thread**, which may be a Tomcat request thread, Kafka listener thread, or Reactor event loop. Consequences:

- The producer slows down—sometimes useful backpressure.
- HTTP latency spikes; timeouts can trigger retry storms.
- An event-loop blocked on JDBC/CPU work stalls unrelated requests.
- If the caller holds a lock needed by the task, deadlock can occur.

Once the executor is shut down, `CallerRunsPolicy` may drop tasks rather than running them per JDK semantics; never rely on it for durable delivery.

## 9. HTTP Status Codes When the Server Stops Accepting Work

Response status must reflect **rejection reason and API contract**, not one catch-all exception mapping.

| Cause | Usually Appropriate Status | What the Client Needs to Know |
| --- | --- | --- |
| Per-user/tenant quota or rate limit exceeded | `429 Too Many Requests` | Slow down, respect `Retry-After` if provided |
| Shared worker/service temporarily overloaded | `503 Service Unavailable` | May retry with backoff if operation is safe |
| Invalid schema/input | `400/422` per API contract | Do not retry same payload |
| Existing job / matching idempotency key | `200/202/409` per contract | Poll existing status; do not duplicate work |
| Accepted and durably stored | `202 Accepted` | Poll status or await completion event |
| Client times out after server accepted | Client sees network timeout | Do not assume work was rejected |

`Retry-After` carries delta seconds or an HTTP date. It is a hint, **not a guarantee** that capacity will be available at that exact second. APIs should return correlation/request IDs and contract-compliant errors or `ProblemDetail`, without exposing queue internals or other tenants' data.

### Example: Spring MVC Mapping Saturation to 503

```java
import org.springframework.core.task.TaskRejectedException;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class OverloadExceptionHandler {

    @ExceptionHandler(TaskRejectedException.class)
    ResponseEntity<ProblemDetail> overload(
            TaskRejectedException failure) {

        ProblemDetail problem = ProblemDetail
            .forStatusAndDetail(
                HttpStatus.SERVICE_UNAVAILABLE,
                "Worker capacity is temporarily exhausted");
        problem.setTitle("Capacity exhausted");

        return ResponseEntity
            .status(HttpStatus.SERVICE_UNAVAILABLE)
            .header("Retry-After", "3")
            .body(problem);
    }
}
```

This is an illustrative Spring MVC mapping: services/controllers must let `TaskRejectedException` propagate to the handler rather than catching it and returning `202`. In projects with multiple `@ControllerAdvice` beans, verify precedence and exception translation. For per-tenant quotas, map a dedicated `RateLimitExceededException` to 429; do not map every server saturation to 429.

## 10. RAM Acceptance vs. Durable Acceptance

This is the most critical failure boundary whenever an API returns `202`.

```mermaid
sequenceDiagram
    participant Client
    participant API as Admission API
    participant DB as PostgreSQL
    participant Pool as In-memory executor
    participant Worker
    Client->>API: POST /grade requestId=R
    alt In-memory enqueue only
        API->>Pool: execute(task)
        Pool-->>API: accepted in RAM
        API-->>Client: 202
        Note over Pool,Worker: JVM crash before task runs = work lost
    else Durable admission
        API->>DB: INSERT work_requests(PENDING,R)
        DB-->>API: COMMIT
        API-->>Client: 202 + workId
        Worker->>DB: claim PENDING
        Worker->>DB: update SUCCEEDED / FAILED
    end
```

If the product promises "accepted work completes even after restart," durable intake requires persisted state in PostgreSQL or a durable broker. When the executor is full, the dispatcher simply stops claiming new tasks; backlog stays safely in the DB/broker rather than vanishing from RAM. **Durable queues themselves must still be bounded by quotas, TTLs, retention, and disk budgets**; never accept unboundedly if storage cannot sustain it.

### Common Contract for Durable Intake

1. Validate request, auth, and quota.
2. Enforce idempotency key / unique business key.
3. Commit `work_requests` or broker publish ack **before** returning `202`.
4. Separate workers claim pending jobs up to concurrency caps.
5. On task failure, persist retry state, budget, and dead-letter status.
6. Clients poll `GET /work/{workId}` for durable status.

Returning `202` before the DB transaction commits is a risky promise: commit could fail after the client received acknowledgement. Tests should inject faults right inside that window.

## 11. JUnit: Deterministically Filling a Queue Without `sleep`

To test rejection, **pin one worker busy**, **fill one queue slot**, and then submit a third task. Use two `CountDownLatch` instances to control when the first task releases instead of firing three tasks and hoping they haven't finished yet.

### 11.1. Directly Testing an Executor with Real Configuration

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

import org.junit.jupiter.api.Test;
import org.springframework.core.task.TaskRejectedException;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

class BoundedExecutorIT {

    @Test
    void rejectsThirdTaskWhenWorkerAndQueueAreFull()
            throws Exception {

        ThreadPoolTaskExecutor executor =
            new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(1);
        executor.setMaxPoolSize(1);
        executor.setQueueCapacity(1);
        executor.setRejectedExecutionHandler(
            new ThreadPoolExecutor.AbortPolicy());
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(5);
        executor.initialize();

        CountDownLatch firstStarted = new CountDownLatch(1);
        CountDownLatch releaseFirst = new CountDownLatch(1);
        CountDownLatch secondRan = new CountDownLatch(1);
        AtomicBoolean rejectedTaskRan = new AtomicBoolean();

        try {
            executor.execute(() -> {
                firstStarted.countDown();
                try {
                    if (!releaseFirst.await(5, TimeUnit.SECONDS)) {
                        throw new IllegalStateException(
                            "test failed to release worker");
                    }
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                }
            });

            assertThat(firstStarted.await(
                5, TimeUnit.SECONDS)).isTrue();

            executor.execute(secondRan::countDown);

            assertThat(executor.getThreadPoolExecutor()
                .getQueue().size()).isEqualTo(1);

            assertThatThrownBy(() ->
                executor.execute(() ->
                    rejectedTaskRan.set(true)))
                .isInstanceOf(TaskRejectedException.class);

            assertThat(rejectedTaskRan.get()).isFalse();
        } finally {
            releaseFirst.countDown();
            executor.shutdown();
        }

        assertThat(secondRan.getCount()).isZero();
        assertThat(rejectedTaskRan.get()).isFalse();
    }
}
```

This is a component/integration test of the **real executor** (Spring `ThreadPoolTaskExecutor` wrapping JDK's pool), not a full API/DB test. `setWaitForTasksToCompleteOnShutdown(true)` and `setAwaitTerminationSeconds(5)` let the second task finish before asserting completion. On very slow CI runners, widen the 5-second waits as needed; never assert exact wall-clock timing.

**Why is this test non-flaky?**

1. `firstStarted` proves the first worker started running.
2. `releaseFirst` keeps the first worker occupied.
3. Queue capacity is 1, so the second task stays queued.
4. Because `max=1` and the queue is full, the third task is guaranteed to be rejected.
5. `finally` always releases the worker and shuts down the pool so the JVM never hangs.

### 11.2. Never Release the Latch Before the Third Submission

If the worker is released early, task 1 or 2 may finish before task 3 is submitted; the queue empties and the test passes by accident or fails intermittently. Using `Thread.sleep(1000)` leaves the outcome to CPU/scheduler speed. Control **synchronization state**, not estimated durations.

### 11.3. Additional Assertions

- `activeCount` never exceeds the limit while work is pinned.
- The second task eventually executes after the first worker is released.
- The third task never executes and the caller observes rejection.
- Once shut down, the executor refuses new tasks per policy.
- No fixture threads/tasks remain alive after the test.

Multi-task tests can use `Phaser`/barriers and correlation IDs to verify concurrency caps without relying on completion ordering across multiple workers.

## 12. Spring `@Async`: Submission Rejection vs. In-Task Exceptions

Spring `@Async` dispatches calls to an executor via a proxy. There are **two failures at two distinct points**:

1. **Submission rejection:** the executor cannot accept the task because the queue is full or shut down. The exception happens immediately on the caller thread at dispatch time.
2. **Execution failure:** the task was accepted and ran, but failed inside; when returning `CompletableFuture<T>`, the caller observes the failure via the future.

```java
import java.util.UUID;
import java.util.concurrent.CompletableFuture;

import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;

@Service
class GradingAsyncService {
    private final GradingEngine gradingEngine;

    GradingAsyncService(GradingEngine gradingEngine) {
        this.gradingEngine = gradingEngine;
    }

    @Async("gradingExecutor")
    public CompletableFuture<GradeResult> grade(UUID submissionId) {
        GradeResult result = gradingEngine.grade(submissionId);
        return CompletableFuture.completedFuture(result);
    }
}
```

`GradingEngine` and `GradeResult` are hypothetical application types. `@EnableAsync` must be active unless async is configured another way, and callers must invoke the method **through a Spring proxy from another bean**, not via `this.grade(...)` (self-invocation bypasses `@Async`).

### Test Both Branches

| Branch | Input | Assertion |
| --- | --- | --- |
| Submission rejected | Pool full when calling proxy | Caller gets expected rejection exception; no fake accepted state |
| Worker accepted then failed | Engine throws domain/DB exception inside task | Future completes exceptionally; job/DB state accurate |
| Worker succeeds | Engine returns result | Future completes with expected payload |
| Caller cancels future | Future cancelled | Do not assume task/DB rolled back; verify real cancellation semantics |

With `@Async void` methods, exceptions go to `AsyncUncaughtExceptionHandler` rather than returning a failed `Future` to the caller. Avoid `void` for work requiring error reporting, retries, or durable status unless an explicit status channel exists.

## 13. HTTP Integration Test Map: Quotas, Full Queues, and Side Effects

Testing the executor directly proves pool policy; HTTP tests must prove the **admission layer** handles rejections and returns the right protocol responses.

### Suggested Fixture

Suppose the controller is:

```java
@RestController
@RequestMapping("/api/grading")
class GradingController {
    private final TaskExecutor executor;
    private final GradingWork work;

    GradingController(
            @Qualifier("gradingExecutor") TaskExecutor executor,
            GradingWork work) {
        this.executor = executor;
        this.work = work;
    }

    @PostMapping("/{submissionId}")
    ResponseEntity<Void> request(
            @PathVariable UUID submissionId) {
        executor.execute(() -> work.grade(submissionId));
        return ResponseEntity.accepted().build();
    }
}
```

This illustrates **in-memory admission**, not durable acceptance. Do not use it in production if your `202` contract promises work survives crashes. `GradingWork` is an application interface; for HTTP admission tests, use a **latch-controlled fake worker** while keeping the real controller, executor, HTTP server, and exception mapping.

### `RANDOM_PORT` HTTP Scenario

```text
Given:
  Real Spring Boot HTTP server running on RANDOM_PORT.
  Test pool has core=max=1, queueCapacity=1, AbortPolicy.
  Fake GradingWork for request A is blocked on a latch.

When:
  POST A → 202; wait until worker A actually begins.
  POST B → 202; confirm B is sitting in the queue.
  POST C → 503 and Retry-After per contract.

Then:
  C never executes; no fake accepted work record exists for C.
  Release A; B runs and completes.
  POST D after capacity recovers → accepted.
  Worker/subscription/resource counters return to baseline.
```

**Distinction:** `POST C` returning 503 when the queue fills fits the demo configuration. If production uses durable intake, `POST C` may still return 202 because the row committed to the database. In that case, test durable backlog and persistent quotas rather than forcing worker-pool saturation into an HTTP rejection.

### Assert More Than Status Codes

Tests need three independent oracles:

1. **Response:** `202` or `503`, `Retry-After`, and error body match contract.
2. **Executor/worker:** executed/queued/rejected task counts match, and C never ran.
3. **Database:** an "accepted" status exists only when genuinely accepted under contract.

If an endpoint catches `TaskRejectedException` yet still persists `status=ACCEPTED`, asserting 503 alone misses the data bug; asserting DB alone misses the wrong HTTP status.

## 14. HTTP Client Retries: Overload Must Not Become a Retry Storm

A client receiving `429` or `503` may retry using `Retry-After`, exponential backoff, and jitter. However, **no API makes blindly retrying every POST safe**:

- The request may have been accepted/committed while the response was lost on the network.
- Generating a fresh idempotency key per attempt creates duplicate work.
- 1,000 clients retrying after exactly 3 seconds causes a **thundering herd**.
- Each retry holds HTTP threads, memory, and DB connections.
- Unlimited retries turn brief overload into prolonged outage.

### Client Test Matrix

| Response | Expected Client Behavior | Oracle |
| --- | --- | --- |
| `429 + Retry-After: 3` | Slow down / wait boundedly | No immediate retry |
| `503` without `Retry-After` | Bounded backoff if retryable | Max attempts, jitter policy |
| `400/422` validation | Do not retry bad payload | Single request |
| `202` after commit | Poll status instead of repeating POST | No duplicate created |
| Timeout after POST | Reconcile via idempotency key / work status | No two jobs created |
| Retry budget exhausted | Return terminal error / send to DLQ per policy | No false success |

To test HTTP client retries, use WireMock scenarios returning `503 → 202` or `429 → 202`; verify the request journal has bounded attempts and the **same idempotency key**. WireMock only shapes responses; it does not enable client retries by itself. Avoid real clocks/sleeps to assert tight backoff timing; isolate policy tests with a virtual/test clock when possible.

### `Retry-After` Is Not a Guaranteed SLA

`Retry-After` is advisory. The server may still be overloaded afterward. Tests should not assume the next attempt **must** succeed, but instead verify the client stays within budget and still handles continued rejection cleanly.

## 15. Reactor: Backpressure via Reactive Streams Demand

Project Reactor propagates demand upstream from subscribers. Subscribers call `request(n)`; compliant publishers emit no more than the granted demand.

### Illustrative `StepVerifier` Test

```java
import java.time.Duration;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class ReactiveDemandTest {

    @Test
    void emitsOnlyAccordingToRequestedDemand() {
        Flux<Integer> items = Flux.range(1, 3);

        StepVerifier.create(items, 0)
            .expectSubscription()
            .thenRequest(1)
            .expectNext(1)
            .thenRequest(2)
            .expectNext(2, 3)
            .expectComplete()
            .verify(Duration.ofSeconds(5));
    }
}
```

This is a **Reactor publisher component test**, not an HTTP/TCP test. `Flux.range` honors demand, validating basic mechanics. To verify a real pipeline with custom queues or sinks, test those components directly rather than inferring from `Flux.range` that the whole app supports backpressure.

### Operators with Distinct Semantics

| Operator / Approach | Effect | When Appropriate |
| --- | --- | --- |
| `onBackpressureBuffer(max,...)` | Buffers up to N items, handles overflow per strategy | Short burst buffering with explicit failure |
| `onBackpressureDrop(...)` | Drops items when downstream lags | Intentional data loss is acceptable |
| `onBackpressureLatest()` | Retains only the most recent item | Progress/telemetry snapshots |
| `limitRate(n)` | Splits upstream requests into prefetch batches | Internal demand pacing, not requests/sec rate limiting |
| `flatMap(mapper, concurrency)` | Caps concurrent inner publishers | Protecting downstream I/O |
| `concatMap(...)` | Processes inner publishers sequentially | Strict ordering required by contract |
| `buffer(n)` | Groups items into lists of size `n` | Does **not** bound total memory on infinite streams |

### Bounded Buffers Require Overflow Policies

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.BufferOverflowStrategy;

Flux<GradeEvent> bounded = incomingEvents
    .onBackpressureBuffer(
        32,
        dropped -> metrics.recordQueueOverflow("grading"),
        BufferOverflowStrategy.ERROR
    );
```

This is a **hypothetical service snippet**: `incomingEvents` and `metrics` must be defined, and errors must map to typed failures or retry states rather than being swallowed. Reactor's buffer bounds only this stage; Kafka/Netty/DB buffers may still exist upstream. `BufferOverflowStrategy.ERROR` does not mean "zero work lost": if upstream already emitted without durable replay, items can be lost when the stream errors.

### Questions to Test

- Does upstream honor demand or keep emitting unchecked?
- When the 32-item buffer is full, what happens to item 33?
- When the subscriber cancels, are buffers, subscriptions, and scheduled tasks cleaned up?
- Under slow clients, are CPU, memory, and outbound request counts bounded?
- Are drop/latest strategies permitted by the business contract?

## 16. Sinks and Hot Publishers That Can Overflow Queues

When multiple threads emit into a `Sinks.Many`, `tryEmitNext` can return failure results such as `FAIL_OVERFLOW` or `FAIL_NON_SERIALIZED` depending on sink type and contention. If code ignores `EmitResult` and returns success, events vanish silently.

```java
Sinks.EmitResult emission = sink.tryEmitNext(event);

if (emission.isFailure()) {
    metrics.recordRejectedEvent(emission.name());
    throw new EventAdmissionException(emission.name());
}
```

This snippet illustrates handling the emission result; `sink`, `event`, `metrics`, and the custom exception are application-defined. With `emitNext(...)` and failure handlers, examine retry/serialization semantics carefully. Never spin in an infinite retry loop on an event loop when a sink is full.

### Broadcast vs. Work Queue

A hot multicast sink delivers the same event to every subscriber; one slow subscriber can fill buffers or trigger overflow depending on the sink variant. A work-stealing queue delivers each item to **one** worker. Never use a multicast sink as a sole job queue assuming only one worker processes each item.

### SSE and WebSockets

Browser `EventSource` consumes SSE unidirectionally and has no API to send Reactive Streams per-event demand. A server-side `Flux` supporting request/cancel **does not automatically provide** end-to-end network/memory/browser backpressure. For slow SSE clients, add explicit buffering policies, heartbeat/cancel cleanup, snapshot/latest semantics, or durable cursors/replay per data contract.

## 17. Cancellation and Timeouts: Stopping Waiting vs. Cancelling Work

An HTTP request can time out after the server durably accepted the job. Closing the client connection **does not automatically** cancel work persisted in PostgreSQL or Kafka. Likewise, `CompletableFuture.cancel(...)` does not substitute for business cancellation, compensation, or transaction rollback.

| Signal | What May Terminate | What Is Not Guaranteed |
| --- | --- | --- |
| HTTP client cancel | Client response read, client subscription | Server job stopped or DB rolled back |
| Reactor `doFinally(CANCEL)` | Subscription received cancel signal | Other background jobs stopped |
| Executor `shutdown()` | Stops accepting new tasks; handles queued tasks per policy | Durable pending jobs finished |
| Executor `shutdownNow()` | Best-effort interrupt and returns unstarted queued tasks | Running tasks obey interrupt or roll back |
| Kafka consumer `pause()` | Pauses fetching on assigned partitions | Broker producers stopped publishing |
| RabbitMQ consumer cancel | Stops new deliveries per protocol | In-flight/unacked messages finished |

### Testing Cleanup

Pin a worker with a latch, cancel the caller or close the HTTP connection, and inspect worker/job state per contract. If work was durably accepted, tests should see it remain `PENDING`/`RUNNING` or transition to cancelled via an explicit **business cancellation API**. For volatile tasks, shutdown must have a clear policy for unstarted tasks; never claim "all tasks finished" just because the executor terminated.

## 18. Kafka Producer: A Full Buffer Is Not Consumer Lag

Kafka producers buffer records locally before sending to brokers. Key settings:

| Setting / Concept | Meaning | Test Scenario |
| --- | --- | --- |
| `buffer.memory` | Approximate memory budget for unsent producer records | Slow broker saturates buffer |
| `max.block.ms` | Blocking limit for some producer calls when metadata/buffer is unavailable | Caller doesn't block forever on submit |
| `delivery.timeout.ms` | Configured record delivery deadline (spanning retries/linger/request timeout) | Future fails within finite time |
| `acks` | Broker acknowledgement level | Do not confuse ack with consumer applied |
| `batch.size`/`linger.ms` | Partition batching parameters | Throughput/latency tuning |
| `max.in.flight.requests.per.connection` | In-flight requests per connection | Ordering/retry semantics per producer settings |

`KafkaTemplate.send(...)` typically returns `CompletableFuture<SendResult<...>>` in Spring Kafka 3.x; failures may throw **synchronously on `send`** or later via the **future**. Calling `send` and ignoring the future turns producer failures into "accepted" work with no broker record.

### Test Boundaries

1. Test serializer/producer wiring and topic metadata with Kafka Testcontainers.
2. Simulate broker unavailability or throttle latency/producer buffers in an isolated test.
3. Verify the send future fails within the configured deadline and metrics record the rejection.
4. Once the producer recovers, emit no unintended duplicates; the outbox can retry with the same `eventId`.
5. If verifying downstream, use an isolated consumer group, wait for partition assignment, and inspect messages by key/`eventId`.

**Do not infer:** high Kafka consumer lag means the Java producer's `buffer.memory` is full. Consumer lag is broker backlog by group offset; a full producer buffer happens when the producer cannot send/ack fast enough or metadata is unavailable. The two are independent.

## 19. Kafka Consumer: Pause/Resume and Internal Work Throttling

A polling consumer forwards events to handlers and DB writes. If handlers are slow or the downstream executor is bounded, polling continuously into an unbounded queue causes memory pressure.

Levers:

- `max.poll.records` caps records returned per `poll()`, **not** total broker backlog.
- `max.poll.interval.ms` caps time between successful polls under the consumer group protocol; slow processing triggers rebalances.
- Listener concurrency and partition count bound parallel consumption.
- Spring Kafka listener containers support `pause()`/`resume()` to halt fetching on assigned partitions at poll boundaries.
- With manual acks, commit offsets only after side effects per policy; handle duplicates on replay.

### Pause-Based Backpressure Is Not an Exact Queue Cap

When an internal queue hits a high watermark, the consumer pauses; when it drops below a low watermark, it resumes. Using hysteresis (two thresholds) prevents rapid pause/resume oscillation. Even after requesting pause, already-fetched records and in-flight work remain; keep local queues bounded and monitored.

```text
Kafka topic/log (durable backlog)
    |
    v
Consumer poll (max.poll.records)
    |
    v
Bounded local work queue --[full]--> pause partitions / reject + retry policy
    |
    v
DB worker commits side effect
    |
    v
Ack/commit offset per contract
```

### A Useful Integration Test

With Kafka Testcontainers and a real consumer:

1. Create an isolated topic and consumer group; await partition assignment.
2. Hold the DB worker blocked with a latch.
3. Publish multiple events with unique `eventId`s.
4. Wait until the queue reaches high watermark and verify pause state / growing lag per policy.
5. Release the worker; verify queue drains, consumer resumes, and DB effects complete.
6. Verify each `eventId` produced exactly one business side effect, even across redeliveries.

Do not just assert `pause()` was called on a mock; for Kafka integration, observe the real listener container, offsets, and broker. Never try to prove zero data loss with a `Thread.sleep` while the consumer hasn't finished.

## 20. RabbitMQ: Prefetch and Queue Length Limits

RabbitMQ uses **prefetch** to cap unacknowledged deliveries held by a consumer/channel before acking. Prefetch controls consumer flow; it does not cap total messages sitting in the broker queue.

### Topology with Queue Limits

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;

@Bean
Queue gradingQueue() {
    return QueueBuilder.durable("grading.work")
        .withArgument("x-max-length", 1000)
        .withArgument("x-overflow", "reject-publish")
        .deadLetterExchange("grading.dlx")
        .build();
}
```

This illustrates RabbitMQ queue arguments. Real setups must consider queue types, broker policies, versions, and DLX declarations; redeclaring an existing queue with different arguments fails. Many systems manage limits via **broker operator policies** instead of hardcoding application declarations.

### When the Queue Reaches Its Limit

RabbitMQ can enforce `drop-head` or `reject-publish` depending on config. With publisher confirms enabled, check broker rejections via **publisher confirm callbacks/futures**; `RabbitTemplate.convertAndSend` returning without error does not guarantee the message entered the queue or will be processed.

**A message rejected by the broker because the queue is full differs from one dead-lettered by consumer `nack`.** A DLQ test does not replace a producer rejection test.

### Prefetch and Ack

With prefetch=10, a consumer can hold up to the configured unacked deliveries per protocol semantics. When processing slows, remaining messages wait in the broker queue. If the worker writes to the DB and acks before commit, a crash loses the effect; acking after commit can cause duplicates/redeliveries, requiring idempotency.

### Testing Queue Saturation

1. Start RabbitMQ Testcontainer with the real topology: exchange, bounded queue, binding.
2. Hold the consumer from acking so the queue reaches its cap.
3. Publish additional messages with unique correlation IDs.
4. Wait for / inspect publisher confirms and queue metrics to verify rejection.
5. Confirm the client does not report false acceptance, and do not assume rejected messages went to the DLQ.
6. Release consumer/acks; confirm queue drains and producers can publish again per policy.

Note that queue count metrics have reporting lag and distinguish **ready messages** from **unacked messages**; never use a single queue-depth sample as the sole oracle for saturation.

## 21. Database Connection Pools Are Also Bounded Queues

Adding 200 worker threads will not raise throughput if PostgreSQL/HikariCP allows only 10 connections, each query takes 1 second, and transactions hold locks. Threads simply pile up waiting for connections, queues grow, and timeouts erupt.

| Resource | Limit to Understand | Consequence of Saturation |
| --- | --- | --- |
| HikariCP `maximumPoolSize` | Max pooled connections | Threads queue waiting to acquire |
| HikariCP `connectionTimeout` | Max wait to borrow a connection | SQL/connection timeout exception |
| DB server connections | Backend session limit | Broker/driver refuses connections |
| Transaction locks | Row/table locks, deadlocks/lock waits | Long transactions, rollbacks/retries |
| Downstream API connection pool | Socket/connection cap | In-flight I/O backlog |
| Threads/CPU | Context switching / CPU saturation | Latency rises even before queues fill |

### Sizing Capacity Around Dependencies

Suppose the PostgreSQL pool has 10 connections, workers hold a connection, and API endpoints also need the DB. Running 100 concurrent grading workers starves the entire application. Capping `gradingConcurrency=4` to reserve headroom for API endpoints is often far better than raising `maxPoolSize` indefinitely.

### Testing DB Saturation with PostgreSQL Testcontainers

An integration test can:

1. Start a PostgreSQL Testcontainer with a small HikariCP `maximumPoolSize` **in the test profile**.
2. Hold two transactions keeping connections busy inside a test-controlled latch.
3. Submit a third request/worker and verify timeout/rejection per policy.
4. Assert no partial business rows committed.
5. Release transactions in `finally` and wait for active pool connections to return to baseline.

**Caution:** exhausting the entire shared DB pool can block Spring Batch `JobRepository`, security filters, or health checks; that can expose cascading bugs, but breaks parallel tests. Narrow tests should use a dedicated DataSource/connection fixture or isolated scope to avoid disrupting concurrent tests.

### Fail-Fast Does Not Mean Full Rollback

If a worker commits part A, then tries to acquire another connection for part B and times out, part A remains committed. Tests must distinguish transaction boundaries rather than assuming an exception rolled back all side effects.

## 22. Durable Work Queues on PostgreSQL: Controlled Intake and Claiming

One way to prevent losing work when the RAM executor fills is persisting commands into `work_requests` before returning `202`, then having workers claim `PENDING` rows with explicit transactions/locks.

### 22.1. Illustrative Schema

```sql
CREATE TABLE work_requests (
    work_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    idempotency_key TEXT NOT NULL,
    submission_id UUID NOT NULL,
    status TEXT NOT NULL
        CHECK (status IN (
            'PENDING', 'RUNNING', 'SUCCEEDED',
            'RETRYABLE', 'FAILED', 'CANCELLED'
        )),
    attempt_count INTEGER NOT NULL DEFAULT 0,
    available_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    lease_until TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, idempotency_key)
);

CREATE INDEX idx_work_ready
    ON work_requests (available_at, created_at, work_id)
    WHERE status IN ('PENDING', 'RETRYABLE');
```

This is a learning schema, not a production migration. Production implementations map statuses to domain needs and may add `last_error_code`, `owner_token`, `lease_version`, retry budgets, and expiration. The unique constraint protects idempotency even when two API requests arrive simultaneously.

### 22.2. Claiming with PostgreSQL `SKIP LOCKED`

```sql
WITH picked AS (
    SELECT work_id
    FROM work_requests
    WHERE status IN ('PENDING', 'RETRYABLE')
      AND available_at <= now()
    ORDER BY available_at, created_at, work_id
    FOR UPDATE SKIP LOCKED
    LIMIT :claimLimit
)
UPDATE work_requests AS w
SET status = 'RUNNING',
    attempt_count = attempt_count + 1,
    lease_until = now() + interval '2 minutes',
    updated_at = now()
FROM picked
WHERE w.work_id = picked.work_id
RETURNING w.work_id, w.submission_id, w.attempt_count;
```

This PostgreSQL query executes in a short claim-and-commit transaction. `SKIP LOCKED` lets workers grab distinct rows instead of blocking on held locks; it **does not** guarantee strict fairness or remove the need for retries/idempotency. Keep `claimLimit` bounded to match available worker slots—never claim 10,000 rows into `RUNNING` when only one worker exists.

### 22.3. Leases, Reclaiming, and Fencing

If a process dies after claiming, rows can stay stuck in `RUNNING`. A lease reclaimer can move expired rows back to `RETRYABLE`. However, a paused old worker might wake up after another worker reclaimed the lease; enforce **fencing tokens/versions** or compare-and-set on owner/attempt to reject stale writes.

```text
Worker A claims work R, leaseVersion=10.
A suffers network pause; lease expires.
Worker B reclaims R, leaseVersion=11, finishes.
A wakes up with version=10.
→ A's commit must be rejected without overwriting B.
```

If business side effects live outside the DB (calling partner APIs), DB fencing alone will not stop A's outbound HTTP call. You also need partner idempotency keys, reconciliation, or compensation per contract.

### 22.4. Bounded Acceptance for Durable Queues

Even a `PENDING` table can grow without bound. Admission can enforce per-tenant quotas, age limits, priorities, and `maxPendingPerTenant`. **Never rely on `SELECT count(*)` followed by `INSERT` under concurrency:** two transactions can both read below the limit. Use atomic reservation counters, row locks, serializable transactions, or verified quota mechanisms.

### Key Tests

- 100 requests with the same idempotency key produce only one row.
- Two concurrent claimers never claim the same work row within a valid lease.
- Full executor: unclaimed rows stay `PENDING` rather than disappearing.
- Rejected submissions create no accepted row when quotas deny them.
- Crash after DB commit before ack: request can be queried by `workId`.
- Expired lease: reclaim and fencing prevent stale workers from overwriting newer results.

## 23. PostgreSQL Testcontainers and Spring TestContext for Overload Scenarios

When the business contract relies on `PENDING`/`RUNNING` states and real unique constraints, H2 cannot faithfully reproduce PostgreSQL locks, `SKIP LOCKED`, SQLSTATEs, and transaction semantics.

### 23.1. Integration Environment Setup

```java
import org.junit.jupiter.api.Tag;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.annotation.DirtiesContext;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Tag("integration")
@Tag("resilience")
@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
    properties = {
        "app.grading.scheduler.enabled=false",
        "app.grading.pool.core=1",
        "app.grading.pool.max=1",
        "app.grading.pool.queue-capacity=1"
    }
)
@ActiveProfiles("test")
@DirtiesContext(classMode =
    DirtiesContext.ClassMode.AFTER_CLASS)
class GradingCapacityIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void database(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username",
            postgres::getUsername);
        registry.add("spring.datasource.password",
            postgres::getPassword);
    }

    // Inject HTTP test client, JobAdmissionService, JdbcTemplate
    // and test-controlled GradingWork in this test class.
}
```

**Note:** `app.grading.*` properties represent an illustrative configuration contract; if production `GradingWorkerConfiguration` hardcodes values like in section 7, update the production bean to bind properties or override the bean in `@TestConfiguration`. Setting properties in annotations does not resize an executor that ignores those properties.

To run, the project needs the PostgreSQL driver, Testcontainers, Spring Boot Test, real migrations, and the corresponding application beans. `@DirtiesContext` is used intentionally because the class-scoped container stops while Spring's context cache might still hold the DataSource; suites sharing a context-scoped container can manage lifecycles differently to save startup time.

### 23.2. Given–When–Then Model for an HTTP + DB Test

```text
Given:
  PostgreSQL work_requests has unique(tenant_id,idempotency_key).
  HTTP server and admission service are real beans.
  Test-controlled worker A occupies executor; task B is queued.

When:
  Send request C from a real HTTP client.

Then:
  If policy is reject before durable acceptance:
    HTTP 503, Retry-After present;
    no row with status=ACCEPTED/PENDING for C.
  If policy is durable acceptance:
    HTTP 202 only after DB COMMIT;
    row C stays PENDING while executor is busy;
    after releasing workers, row C is claimed exactly once.
  No fake business result for C before worker runs.
```

These two branches are **mutually exclusive by contract**—do not write a test expecting both `202` and `503` for the same policy. In PostgreSQL tests, read committed rows via `JdbcTemplate` or a repository in an independent transaction. Never wrap the JUnit method in `@Transactional` when the app handles HTTP on another thread and fixtures haven't committed.

### 23.3. Testing Real Concurrent Claimers

Have two `TransactionTemplate` instances on separate threads/connections invoke the claim query simultaneously via a latch, then assert the two returned `workId`s differ. If only one row exists, one claimer gets the row and the other gets zero rows. To force contention deterministically, pause transaction A right after selecting/locking the row, let B run claim and assert B skips that row per PostgreSQL semantics, then release A in `finally`.

Verify **zero duplicates** via committed DB business state, not just Java method invocation counts: at-least-once retries can invoke handlers twice while idempotency prevents duplicate side effects.

## 24. Outbox and Brokers: Decoupling Intake Pressure from Downstream Speed

A pipeline may look like:

```mermaid
flowchart LR
    HTTP["HTTP POST"] --> AC["Admission + quota"]
    AC --> DB[("PostgreSQL work_requests")]
    DB --> CLAIM["Bounded claim workers"]
    CLAIM --> RESULT[("Result + outbox in one DB transaction")]
    RESULT --> PUB["Limited outbox publisher"]
    PUB --> BROKER[("Kafka / RabbitMQ")]
    BROKER --> CON["Downstream consumer"]
    AC --> REJ["429 / 503 if acceptance quota full"]
```

Here the dispatcher's RAM queue holds only a few tasks while `work_requests` serves as the source of truth. If downstream Kafka slows down, outbox rows accumulate; monitor `outbox_age`, backlog depth, and disk/storage quotas. Never let the API return `202` forever until PostgreSQL runs out of disk space.

### Commit Boundaries Requiring Separate Tests

| Boundary | Under Overload | Oracle |
| --- | --- | --- |
| HTTP → DB acceptance | Quota exceeded | Explicit 429/503 and no fake accepted row |
| DB pending → executor | Executor full | Row remains `PENDING`, not lost |
| Worker → DB result/outbox | Constraint/transaction rollback | Result/outbox atomic |
| Outbox → Kafka | Producer buffer full / broker unavailable | Outbox stays retryable, never falsely marked published |
| Outbox → RabbitMQ | Broker rejects publish on full queue | Publisher confirm fails; outbox unmarked |
| Broker → consumer | Consumer prefetch/lag / slow DB | Backlog visible, ack/offset per policy |

### Idempotency Across Retries

If the producer emits an event successfully but the process crashes before updating outbox `published_at`, the message may be sent again. Consumers must deduplicate by `eventId`/business key and unique DB constraints. Exactly-once guarantees within one component do not create a shared ACID transaction across PostgreSQL + Kafka/RabbitMQ + HTTP.

## 25. Bulkheads and Rate Limits: Prevent One Tenant from Starving All Others

Suppose Course A submits 2,000 grading requests while Course B submits 10. A single shared FIFO queue without quotas forces B to wait behind thousands of A's tasks.

### Fairness Strategies

- Per-tenant quotas: at most N active + M pending.
- Weighted fair queues: prioritize by class/tenant with starvation bounds.
- Dedicated pools/queues separating critical work from background batch jobs.
- Resource admission tokens (semaphores) using `tryAcquire` rather than unbounded blocking.
- Priority-based load shedding when allowed by policy; never drop durably confirmed work.

### Fairness Test

```text
Given:
  Tenant A reached active+pending quota.
  Tenant B has remaining quota and shared capacity reserved per policy.

When:
  A sends one more request and B sends one request.

Then:
  A receives 429 (or contract domain rejection).
  B is still accepted without being starved by A.
  Metrics/rejected-counts segment by tenant class,
  without emitting raw tenant IDs as high-cardinality labels.
```

If the system uses only a **global shared queue with no reservations**, you cannot claim B will always be accepted when A filled the queue. Tests must match the actual designed and configured fairness/bulkhead policy rather than asserting unimplemented guarantees.

### Bulkheads Are Not Circuit Breakers

Bulkheads protect **concurrency/capacity**; circuit breakers avoid calling dependencies with high failure/slow-call rates past a threshold. In Resilience4j, semaphore/thread-pool bulkheads throw bulkhead-full exceptions, an OPEN breaker throws `CallNotPermittedException`, and exhausted rate limiters throw their own exception. Map metrics, statuses, and retry behavior per cause instead of lumping everything into "queue full".

## 26. Resilience Under Incidents: Overload, Timeouts, and Recovery

Testing only that a full queue rejects misses what happens next: rejected requests must be handled cleanly, and the system must recover once load drops.

### Recovery Test Sequence

```text
Phase 1 — Normal:
  Queue depth=0; one request succeeds.

Phase 2 — Saturate:
  Pin active workers with latch; fill bounded queue.
  Excess requests are rejected or durably queued per policy.

Phase 3 — Fault:
  Workers hit DB timeout / HTTP partner 503 / broker unavailable.
  Errors recorded; permits/connections do not leak;
  retries remain bounded without tight loops.

Phase 4 — Recover:
  Release latches / restore downstream.
  Queue drains; pending durable work completes;
  new requests are accepted up to capacity.

Phase 5 — Verify:
  No duplicate side effects; no durable work lost;
  active/queued counters return to baseline;
  retry/DLQ/final statuses accurate.
```

### Circuit Breakers Need Half-Open Recovery

For external dependencies, when a circuit opens due to faults, new requests fail fast without tying up workers waiting on timeouts. Upon entering HALF_OPEN after the wait duration, only limited probe calls run. Test with fake clocks/controlled responses or WireMock rather than tight millisecond CI assertions. Never confuse `CircuitBreaker OPEN` with `ThreadPoolExecutor` rejections; track distinct metrics and exceptions.

### Do Not Retry Discarded Tasks Automatically

`DiscardPolicy` and `DiscardOldestPolicy` drop tasks without informing callers. If the application wants retries, it must persist a durable record or handle ack/nack; a `queueRejected` counter cannot reconstruct dropped payloads.

## 27. Spring Batch and Scheduled Jobs: Planned Concurrency Limits

Background jobs can be launched by `@Scheduled`, `@Async`, or Spring Batch partitioned steps. Backpressure applies beyond HTTP APIs.

### 27.1. Duplicate Scheduler Runs

Suppose every instance runs a scheduler polling `work_requests` every second. If three instances scan and enqueue `PENDING` rows without atomic claiming, the same job gets enqueued multiple times. Enforce DB claim/lease locking, unique constraints, and `JobRepository`/business job identity.

An integration test can fire **two concurrent scheduler triggers** across two Spring contexts/claimers sharing a PostgreSQL Testcontainer, asserting no two workers claim the same valid work item. Never test `@Scheduled` solely by calling the method directly and skipping concurrency.

### 27.2. Spring Batch Partitions

Spring Batch supports partitioned/parallel steps via an executor. Raising concurrency beyond connection pool capacity or reader/writer thread-safety limits breaks jobs and ordering. In tests:

- Bound the pool and limit active partitions/steps.
- Provide fixture data large enough to span multiple partitions.
- Assert each business key processes exactly once in the database.
- Verify partition failures propagate accurately to `StepExecution`/`JobExecution` status.
- Verify restarts create no duplicate effects.

**Not every `ItemReader`/`ItemWriter` is thread-safe.** Sharing one un-synchronized reader across threads causes skipped or duplicated rows. Real database tests catch this far better than mock invocations.

### 27.3. Full Batch Queues

When the partitioned-step pool saturates, `TaskRejectedException` can fail the Job/Step or trigger framework handling. Never catch the exception and mark the batch `COMPLETED`. For file- or DB-backed inputs, restarts and checkpoints must safely reprocess unfinished work.

## 28. Measuring Properly: Queue Depth Alone Does Not Mean Healthy

Monitor these metrics together:

| Metric | Purpose | Notes |
| --- | --- | --- |
| Active workers / pool max | Concurrency saturation | Not equivalent to CPU usage |
| Queue depth / queue capacity | In-RAM backlog | Zero-capacity queues still saturate on direct handoff |
| Rejection count/rate | Refused work | Tag by reason: quota, full pool, shutdown |
| Queue wait age (p50/p95/p99) | Time spent waiting | Critical for SLAs |
| Execution latency/error rate | Processing time and business failures | Separate from queue wait |
| Durable pending count and oldest age | PostgreSQL/broker backlog | Risk of SLA breach or retention expiry |
| Kafka consumer lag | Group position behind log head | Not producer buffer usage |
| Rabbit ready/unacked | Queued vs. in-flight deliveries | Must be read together |
| DB pool active/pending | Resource contention | Tied to worker concurrency |
| Retry attempts/DLQ | Recovery behavior | Watch for infinite retry storms |
| Memory/GC/thread count | Process health | Bounded queues do not guarantee bounded heap |

Micrometer/Spring Actuator tracks several executor, HTTP, Hikari, and JVM metrics out of the box; workload-specific or queue-wait metrics may need custom instrumentation. Avoid unbounded-cardinality labels like `tenantId`, `userId`, or `workId`; keep correlation IDs in controlled logs and traces.

### Defining Units of Measurement

A request is received at the API, enqueued, claimed, started, hits the DB, and finishes. Measure segments separately:

```text
receivedAt
acceptedAt
queuedAt
claimedAt
startedAt
finishedAt

queueWait   = startedAt - queuedAt
serviceTime = finishedAt - startedAt
endToEnd    = finishedAt - receivedAt
```

Do not cite HTTP `202` latency to claim grading jobs are fast. A 20 ms `202` followed by a 30-minute queue wait still breaches the product SLA.

### Thresholds and Alerts

Alerts can trigger on oldest pending age, rejection rate, sustained queue saturation, backlog growth, and error budget burn. Base capacity planning on production telemetry rather than treating small JUnit fixtures as cluster throughput benchmarks.

## 29. Boundary-Based Integration Test Matrix

| Scenario | Real Components | What Is Verified |
| --- | --- | --- |
| Bounded executor | Spring `ThreadPoolTaskExecutor` | 1 running + 1 queued, 3rd task rejected |
| HTTP admission overload | HTTP server, admission/executor | 503/429, `Retry-After`, no fake acceptance |
| Per-tenant quota | HTTP/security/quota | Tenant A rejected while B is unblocked per policy |
| Reactor demand | `Flux`/`StepVerifier` | Emits only up to demand and cancels cleanly |
| Reactor overflow | Real sink/queue | Excess items error/drop per contract |
| Full DB connection pool | Spring + Hikari + PostgreSQL | Acquire timeout, rollback/cleanup |
| Durable DB acceptance | HTTP + PostgreSQL Testcontainer | `202` only after commit, `PENDING` preserved |
| Two-worker claim race | Real PostgreSQL transactions | `SKIP LOCKED`/lease prevents double claims |
| Process/worker restart | Durable queue + worker | Work remains and retries idempotently |
| Kafka producer overload | `KafkaTemplate` + broker | Future fail/ack policy, outbox state |
| Kafka consumer pause/resume | Kafka broker + listener | Queue high watermark, pause/resume, lag |
| Rabbit queue max length | RabbitMQ container + publisher confirms | Broker rejects/drops per config |
| Rabbit prefetch/unacked | RabbitMQ + listener | Bounded in-flight items, accurate ack/requeue |
| Outbox retry | PostgreSQL + broker | No fake published mark, duplicate-safe |
| Circuit breaker overload | Resilience layer + HTTP stub | OPEN/HALF_OPEN and recovery |
| Shutdown | Managed executor/worker | Queued/durable semantics and resource release |

### Test Isolation

When sharing a broker/container, use dedicated topic/group/queue namespaces or unique IDs and owner-scoped cleanup. For executors, reset counters/latches and do not share static pools across parallel test classes trying to saturate them. For PostgreSQL, use unique `tenantId`, `submissionId`, and `workId` values and never `TRUNCATE` tables used by other tests.

## 30. Common "False Green" Anti-Patterns

| Anti-Pattern | Why It Is Dangerous | Replace With |
| --- | --- | --- |
| Submitting 3 fast tasks and asserting rejection | Task 1 may finish before task 3 arrives | Latches pinning active workers |
| `Thread.sleep(2000)` then checking queue size | Depends on CI speed and races | Bounded readiness/terminal conditions |
| Using unbounded queues to avoid errors | Masks saturation while memory balloons | Explicit capacity and overflow policy |
| `DiscardPolicy` for critical work | Tasks vanish silently | Explicit rejection or durable fallback |
| `CallerRunsPolicy` on an event loop | Blocks thread serving all requests | Separate admission/worker pools; verify thread |
| Catching all exceptions and returning HTTP 202 | False success | Map rejections/errors to accurate statuses |
| Asserting `executor.execute` didn't throw means job succeeded | Task was only accepted | Await terminal job/DB state |
| HTTP 202 before DB commit | Crash loses accepted work | Durable ack after commit |
| Testing mocked service and claiming overflow verified | Bypasses real executor/admission | Real executor/controller beans |
| Asserting queue size=1 without holding worker | Queue drains before assertion | Block worker and inspect state |
| Disabling timeouts on race tests | Suite can hang forever | Bounded await/latch deadlines |
| Treating Kafka `pause()` as producer backpressure | Kafka log still accepts records | Broker backlog/retention/lag oracle |
| Treating consumer lag as full producer buffer | Two distinct metrics | Separate metrics |
| Rabbit prefetch=10 assumed to cap queue at 10 | Prefetch does not bound broker queues | Dedicated queue max-length/policy tests |
| Mocking `KafkaTemplate.send` to return success | Ignores broker ack/buffers | Kafka Testcontainer + future |
| Asserting Rabbit `convertAndSend` didn't throw | Does not prove routed or persisted | Publisher confirms/returns and consumer probe |
| Unlocked `SELECT count` then `INSERT` quota check | Concurrent requests bypass limit | Atomic reservation / concurrency tests |
| Retrying POST with a new key | Can create duplicate work | Same idempotency key + status lookup |
| Infinite retries on full queue | Thundering herd, never recovers | Budgets, backoff, jitter, DLQ |
| Cleanup only on success | Leaks permits/listeners on error/cancel | `finally`/`doFinally`, cleanup oracle |
| Asserting from test-managed transaction | Sees uncommitted rows | Read outside transaction per real boundary |
| Setting max workers > DB pool arbitrarily | Shifts bottleneck to DB pool | Measure pool saturation and quotas |
| Tight nanosecond timestamps as SLA assertions | CI load varies | Test behavior; benchmark separately |
| Conflating accepted vs. processed | API success masks stalled jobs | Track work state and completion metrics |

## 31. Diagnostic Workflow When Queues Fill

```mermaid
flowchart TD
    A["Work slow / rejected / lost"] --> B{"Did admission accept and commit?"}
    B -->|No| C["Check 429/503, quotas,<br/>idempotency, and transactions"]
    B -->|Yes| D{"Where is the work?"}
    D -->|In-memory| E["ThreadPool size/queue/rejection,<br/>shutdown, heap"]
    D -->|PostgreSQL| F["Pending/claim/lease/locks,<br/>SKIP LOCKED, DB pool"]
    D -->|Broker| G["Producer confirm/future,<br/>topic/queue, lag/prefetch"]
    E --> H{"Did worker finish processing?"}
    F --> H
    G --> H
    H -->|No| I["Timeouts, retries, downstream<br/>circuit/bulkhead, dead letters"]
    H -->|Yes| J{"Side effects committed?"}
    J -->|No| K["Rollback, outbox, ack/offset,<br/>idempotency/reconciliation"]
    J -->|Yes| L["Check oracles, metrics,<br/>recovery, and test timing"]
```

### Symptoms → Investigation Path

| Symptom | Possible Cause | Primary Evidence |
| --- | --- | --- |
| Third task occasionally accepted | First task finished before submission | Latch state, queue/pool config |
| Request returns 500 instead of 503 | Rejection unmapped | `TaskRejectedException`, controller advice |
| Request returns 202 but never runs | In-memory work lost on restart | Work source-of-truth DB/broker |
| Low active pool yet long queue | Small core, huge queue, idle downstream | Core/max/queue settings |
| High active pool, low CPU | Threads blocked on DB/I/O/locks | Hikari pending, thread dumps |
| Widespread DB timeouts | Worker concurrency exceeds pool connections | Pool metrics, SQL durations |
| Kafka lag grows while CPU idle | Consumer paused/slow or partition assignment | Group offsets, listener logs |
| Rabbit queue fills despite low prefetch | Producer outpaces consumer | Ready/unacked counts, queue policy |
| Publisher unaware broker rejected | Publisher confirms/returns disabled | Broker config and future/callback |
| Retry queue never shrinks | Infinite retry / poison messages | Attempts, DLQ, next available time |
| Two workers claim same row | Non-atomic claim / missing lease fencing | SQL transaction logs and versions |
| Passes alone, fails in parallel suite | Shared pool/latch/topic/group/table | Resource namespaces, lifecycles |
| Test times out during shutdown | Executor never released | Threads, unfinished tasks, `finally` |
| Worker B overwrites A after lease | Missing fencing token | Lease version, conditional updates |

**Rule:** locate where the backlog sits before increasing pool sizes. If the broker is full, growing a RAM queue fixes nothing; if the DB pool is bottlenecked, adding worker threads makes failures worse.

## 32. Designing Overload Tests for CI Stability

### 32.1. Procedure for Setting Up an Overload Test

1. Pick **a single boundary** to saturate (executor, producer buffer, Rabbit queue, or DB pool).
2. Provision an isolated test resource with small, consistent capacity.
3. Add a readiness latch confirming the worker/subscriber is active.
4. Hold downstream unfinished with a test-controlled signal, **never `sleep`**.
5. Fill the exact configured slot count.
6. Submit an overflow request and observe status/exception/queue state.
7. Confirm **no erroneous side effects** from the rejected request.
8. Release all latches in `finally` and await processing/recovery with a timeout.
9. Verify no resource leaks, queue drains, and new requests succeed.
10. Tear down brokers/containers/test DBs according to ownership.

### 32.2. Place Blocking Fixtures at the Right Spot

For pool saturation, a test fake/controlled latch blocking inside the worker is appropriate because the target is the executor + HTTP admission, not real grading-engine latency. For PostgreSQL connection pools, use **real containerized connections** and hold transactions/connections deterministically. For Kafka producer buffers, use a real producer/broker or a network fault proxy at the boundary; mocks do not test buffers.

### 32.3. Avoid Abusing Real Time

`CountDownLatch.await(5, SECONDS)` is not `Thread.sleep`: it awaits a **concrete event** with an upper bound. Reactor's `StepVerifier.withVirtualTime` tests backoff/retry inside publishers built for virtual schedulers, but does not fast-forward clocks on sockets, PostgreSQL, or Kafka Testcontainers.

### 32.4. Separate Heavy Load from Contract Tests

A test with 1 running + 1 queued + 1 rejected task catches capacity/rejection bugs cleanly. Throughput testing with 100,000 tasks, multiple tenants, and p99 latency under load is a **load/soak benchmark** needing dedicated environments and thresholds. Never gate every commit on tight absolute timings on shared CI runners.

### 32.5. Test Discovery and Tagging

```java
@Tag("integration")
@Tag("resilience")
class GradingCapacityIT {
    // ...
}
```

JUnit tags are just metadata; Gradle/Maven must be configured to discover and execute them. Check reports for executed/skipped counts, test resource logs, and error indicators. Prevent application schedulers, Kafka listeners, or auto-started jobs from firing prematurely before fixtures are ready.

## 33. Lab: "A Busy System Must Reject Transparently"

### Context

The grading platform exposes:

```http
POST /api/grading/{submissionId}
Idempotency-Key: request-123
```

Assumed contract:

- Each tenant has at most 2 active and 4 pending tasks.
- Exceeding tenant quota returns `429` with a bounded `Retry-After`.
- When the global executor runs out of capacity before durable acceptance, return `503`.
- Once persisted in `work_requests`, return `202` with `workId`; jobs can finish even if the caller disconnects.
- Workers claim `PENDING` rows from PostgreSQL, process, and write terminal state.
- Upon completion, an outbox publisher emits `GradeCompleted` to Kafka.
- Downstream consumers process idempotently by `eventId`.

### Requirements

1. Create a test executor with `core=max=1, queue=1`; write a latch test proving rejection.
2. Call `RANDOM_PORT` with a real HTTP client to verify `503` and the response body.
3. Write a tenant-quota test where Tenant A gets `429` while Tenant B stays unaffected per isolation design.
4. Implement durable admission in `work_requests` with a unique tenant/idempotency key.
5. Run two concurrent claimers against PostgreSQL Testcontainers to prove zero colliding claims.
6. Pin Worker A, queue Request B, simulate worker crash/restart, and confirm durable pending work is not lost.
7. When Kafka is unavailable, keep outbox rows `PENDING` and bound publisher retries.
8. Attach a slow subscriber and verify Reactor overflow policy and cancellation cleanup.
9. Configure a RabbitMQ queue max length and verify publisher confirms on publish rejection.
10. Release workers, restore the broker, and observe queues draining and `workId`s reaching terminal states.

### Given–When–Then Test Table

| Test | Given | When | Then |
| --- | --- | --- | --- |
| `rejectsWhenFull` | 1 running, 1 queued | Submit 3rd task | `TaskRejectedException`, task never runs |
| `mapsRejectionTo503` | HTTP admission pool full | POST new work | 503/`Retry-After`, no fake accepted record |
| `limitsTenantQuota` | Tenant A exhausted quota, B has room | Submit A and B | A=429, B accepted per contract |
| `keepsAcceptedWorkDurable` | DB commit succeeded | Process restarts | Work stays `PENDING`/`RUNNING` recoverable |
| `rejectsBeforeCommitOnQuota` | Quota full | POST with new `requestId` | No accepted DB row |
| `claimersDoNotCollide` | Two PostgreSQL transactions | Claim concurrently | Never claim the same row |
| `recoveryAfterQueueDrain` | Pool full then released | Submit new request | Capacity recovers, request processes |
| `retriesOutboxAfterBrokerFail` | Kafka unavailable | Publisher attempts | Outbox not falsely marked published |
| `rabbitRejectsWhenQueueFull` | Bounded Rabbit queue | Publish past limit | Confirm/error per policy |
| `cancelDoesNotDeleteDurableJob` | Client disconnects after 202 | Worker continues | Final DB status accurate |

### Manual Mutation Testing

On a temporary branch, deliberately introduce each defect one at a time:

- Replace `queueCapacity=1` with an unbounded queue.
- Switch `AbortPolicy` to `DiscardPolicy`.
- Catch `TaskRejectedException` and return `202`.
- Drop the unique constraint on `(tenant_id, idempotency_key)`.
- Check quota with unlocked `SELECT count(*)` followed by `INSERT`.
- Have the client retry every POST with a brand-new idempotency key.
- Mark the outbox published **before** broker ack.
- Remove `finally` releasing permits/worker latches.
- Set concurrency far above Hikari pool size without a bulkhead.

For each mutation, at least one test must **turn red on the violated invariant**. Revert all mutations afterward; never keep broken mutations on main branches.

## 34. Self-Assessment Questions

1. How does `request(n)` backpressure differ from HTTP 503?
2. Why don't unbounded queues increase sustainable throughput?
3. What is the priority order of core threads, queue, and max threads in `ThreadPoolExecutor`?
4. With `core=max=1, queueCapacity=1`, why use latches to test rejection?
5. How does `AbortPolicy` differ from `CallerRunsPolicy` when the caller is an HTTP request thread?
6. Why is `DiscardPolicy` dangerous for work that must not be lost?
7. When should you return HTTP 429 vs. HTTP 503?
8. Does `Retry-After` guarantee the next retry will succeed?
9. Why can't an in-memory `202` act as a durable guarantee across JVM restarts?
10. How does `@Async` submission failure differ from execution failure via `CompletableFuture`?
11. Why might calling `this.methodAnnotatedAsync()` fail to execute asynchronously?
12. How does `Flux.limitRate` differ from a requests-per-second rate limiter?
13. When `Sinks.tryEmitNext` returns `FAIL_OVERFLOW`, what must the producer do?
14. Why doesn't an SSE `Flux` automatically guarantee end-to-end browser backpressure?
15. How does a full Kafka producer buffer differ from consumer lag?
16. Does Kafka consumer `pause` force producers to stop sending?
17. Does RabbitMQ prefetch cap the total number of messages in a queue?
18. Which signal verifies a full RabbitMQ queue using `reject-publish`?
19. When the worker pool exceeds the Hikari pool, what bottleneck appears?
20. What does `FOR UPDATE SKIP LOCKED` solve, and what does it not solve?
21. Why do durable workers need leases and fencing tokens?
22. Why can a `count`-then-`insert` quota check exceed limits under concurrency?
23. Does client cancellation after `202` automatically cancel committed work?
24. Which risk does an outbox solve when Kafka is overloaded?
25. Which oracle proves a system truly recovered after overload?

## 35. Pre-CI Checklist for Overload Integration Tests

- [ ] Explicit definitions exist for "accepted", "queued", "running", "rejected", "processed", and "durable".
- [ ] Thread pools and queue capacities are finitely bounded with stable test values.
- [ ] Rejection policies fit business rules; critical work is never silently discarded.
- [ ] Tests use latches/readiness signals rather than `Thread.sleep` to force saturation.
- [ ] A `core=max=1, queue=1` test guarantees the 3rd task is rejected.
- [ ] Rejected tasks never execute or produce business side effects.
- [ ] `TaskRejectedException`/domain errors map accurately to HTTP `429`/`503`.
- [ ] `Retry-After` and error bodies are asserted if part of the contract.
- [ ] HTTP `202` returns only after the promised acceptance level; durable acceptance has a commit oracle.
- [ ] Idempotency keys / unique constraints protect retries and concurrent duplicate requests.
- [ ] Tenant quotas and bulkheads prevent one group from monopolizing shared resources.
- [ ] `@Async` submission errors are tested separately from future execution failures.
- [ ] Reactor subscriber demand, buffer overflow, and cancellation are verified at real boundaries.
- [ ] Hot sink/`tryEmitNext` failures are never ignored.
- [ ] Slow SSE/WebSocket clients follow explicit buffer/replay/drop contracts.
- [ ] Kafka producer send futures and broker acks are verified when in scope.
- [ ] Consumer pause/resume, poll settings, and offset commits are tested per policy.
- [ ] RabbitMQ queue max-length, overflow, and publisher confirms are tested separately from prefetch.
- [ ] Hikari/DB connection pools cannot be exhausted by unconstrained workers.
- [ ] PostgreSQL Testcontainers runs real schemas, transactions, and unique constraints.
- [ ] `SKIP LOCKED` claims, lease expirations, and fencing have concurrency tests where needed.
- [ ] Outbox keeps pending rows when the broker is unavailable without falsely marking published.
- [ ] Rejections, retries, and timeouts have finite budgets without causing retry storms.
- [ ] Recovery is tested: queues drain, pending jobs complete, and capacity returns.
- [ ] Cleanup executes even on test failure/cancellation; pools/latches/subscriptions never leak.
- [ ] Fixture IDs, topics, groups, queues, and DB namespaces are isolated for parallel runs.
- [ ] Spring TestContext caching and Testcontainers lifecycles are coordinated properly.
- [ ] Metrics measure rejection reasons, queue wait, pending age, active workers, and DB/broker lag.
- [ ] CI discovers and runs the suite, reporting test counts, diagnostics, and secret-redacted logs.

## 36. Summary

**Backpressure and work rejection are not merely about picking a queue size.** They are part of the system contract: when resources saturate, who gets admitted, who waits, who gets rejected, how errors are reported, and how confirmed work is preserved.

With `ThreadPoolTaskExecutor`, enforce finite capacity and test rejections using deterministic latches; over HTTP, separate `429`, `503`, and committed `202`; in Reactor, verify demand, bounded buffers, overflow, and cancellation. With Kafka/RabbitMQ, separate producer buffers, broker backlogs, prefetch, consumer lag, and acks; with PostgreSQL, verify connection pools, quotas, atomic claiming/leases, and idempotency. Never assume one backpressure layer automatically protects every downstream component.

Finally, a strong test **proves recovery after overload**, not merely errors when queues fill. Combining JUnit, Spring TestContext, Testcontainers, deadline-bounded synchronization, independent HTTP/DB/broker oracles, and owner-scoped resource lifecycles enables integration suites to reliably catch dropped work, retry storms, resource leaks, and false successes in CI.
