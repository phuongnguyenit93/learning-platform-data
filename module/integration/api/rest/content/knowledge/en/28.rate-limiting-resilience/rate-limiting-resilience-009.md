# Backpressure, bounded queues, and early rejection

## Learning objectives

After this lesson, you will be able to:

- Explain **backpressure**, **admission control**, **bounded queues**, and **load shedding** in a REST API, and distinguish them from rate limiting.
- Use arrival rate, processing capacity, active request counts, wait times, and Little's Law to explain why long queues inflate latency.
- Design **early rejection** policies before exhausting threads, connections, heap, or downstream quotas; choose `429`, `503`, and `Retry-After` properly.
- Implement concurrency limits and bounded queues in Java/Spring, understanding differences between Spring MVC and WebFlux.
- Test overload conditions, monitor metrics, and coordinate timeouts, retries, and idempotency to avoid error amplification.

## 1. The problem: the API keeps accepting requests it cannot finish in time

Suppose an ordering REST API follows this path:

```text
Browser/mobile client
    → CDN/API Gateway
    → Spring REST API
    → Thread/connection pool
    → Database, payment service
```

On a typical day, the API completes around 100 requests/second. When a promotional campaign starts, 250 requests/second arrive while the database still sustains only ~100 requests/second. If the system keeps **accepting every request into an unbounded queue**, a chain of failures unfolds:

1. Queued requests grow rapidly; `p95/p99` latency spikes even when CPU is not necessarily at 100%.
2. Threads wait on connections, connections wait on the database, and client deadlines expire.
3. Client retries generate even more requests, lengthening the queue further.
4. Heap, sockets, threads, or pools exhaust; both valid requests and health checks fail.

**The goal of resilience is not processing infinite requests.** The goal is keeping the system inside a serviceable region with predictable response times, rejecting excess work **as early as possible**, and signaling clients how to behave reasonably.

## 2. Four easily confused concepts

| Concept | Question answered | Example |
| --- | --- | --- |
| **Backpressure** | How does a slow consumer signal the producer to slow down or pause? | Reactive Streams uses `request(n)`; consumers pull items when ready |
| **Bounded queue** | How many work items may wait in line? | Executor with 8 workers and at most 32 queued tasks |
| **Admission control / load shedding** | When should new requests be rejected to keep the service alive? | When 16 requests are active, return `503` instead of waiting indefinitely |
| **Rate limiting** | How many calls may each client/tenant make over a time interval? | Max 60 requests/minute per API key; excess returns `429` |

These mechanisms work together. A tenant **within its quota** can still receive `503` when the backend is globally overloaded. Conversely, an idle backend still returns `429` to a client exceeding its quota. **Time-based rate limits do not replace concurrency limits**, because a single slow request can hold resources unusually long.

In traditional HTTP request/response, servers have no Reactive Streams `request(n)` signal to throttle arbitrary Internet clients directly. Thus API-boundary backpressure usually combines connection/concurrency caps, short queues, overload responses, timeouts, and retry guidance. TCP flow control only paces bytes on a single connection; **it does not protect** the number of active business transactions.

## 3. Modeling arrival rate and processing capacity

Notation:

- `λ` (lambda): request arrival rate, in requests/second.
- `μ` (mu): maximum sustainable completion rate, in requests/second.
- `L`: average number of requests present in the system (both running **and** waiting).
- `W`: average time a request spends in the system.

In a **steady-state** system, Little's Law states:

\[
L = \lambda \times W
\]

In steady state, `λ` in this formula is the **effective throughput leaving the system**; do not plug in an arrival rate above completion capacity when the queue is growing unboundedly.

For example, when the system steadily serves 80 requests/second with an average residence time of 0.25 seconds:

\[
L = 80 \times 0{,}25 = 20\ \text{requests}
\]

With 20 requests running/waiting, reducing residence time requires faster processing, shorter queuing, or lower input load. Merely enlarging queues never increases database capacity.

### When `λ > μ` during a traffic spike

Suppose the API has sustainable capacity `μ = 100` requests/second, while arrivals hit `λ = 180` requests/second. Accepting everything grows the backlog at roughly:

\[
\Delta Q \approx (\lambda - \mu)\times t = 80t
\]

After 5 seconds, ~400 extra requests accumulate unless capped or rejected. With a max queue of **40 requests**, the queue fills from empty in roughly `40/80 = 0.5` seconds (ignoring random variance and other layer caps).

Once the backlog hits 40 at 100 requests/second capacity, the last queued request waits roughly `40/100 = 0.4` seconds **just to begin processing**, excluding service time and downstream pools. Queues also suffer **head-of-line blocking**: one very slow task stalls every task behind it.

### Sizing a queue from a latency budget

If your SLA permits at most ~200 ms of queue wait and sustainable drain rate is 100 requests/second, a rough upper bound is:

\[
B \lesssim \mu \times W_{\text{queue budget}}
  = 100 \times 0{,}2 = 20\ \text{requests}
\]

This is **not** a formula guaranteeing `p99` or optimal queue size. Service-time variance, mixed request classes, heavy tails, and burstiness shift real behavior. Start with a short queue, measure queue wait and tail latency under realistic load, and tune accordingly.

## 4. Queues exist at multiple layers

A system can harbor many queues even if developers “never created a queue” in code:

| Layer | Example accumulation point | Risk when too large |
| --- | --- | --- |
| Gateway/load balancer | Requests not yet forwarded to backend | Long client waits; deadlines expire before the app ever sees the request |
| Web server/Servlet container | Pending connections and requests waiting for worker threads | Tomcat threads saturate, blocking other endpoints; TCP backlog is not a business queue |
| Application executor | Worker pool's `BlockingQueue` | Tasks wait too long, eat RAM, delay or expire requests |
| Outbound HTTP client | Pending connection acquisition / connection pool | Request threads sit idle just waiting for sockets |
| Database/JDBC pool | Waiting for connections and locks/queries | Slowness spreads to every endpoint sharing the pool |
| Broker/job queue | Pending messages/consumer lag | Stale data, rising storage cost, and higher processing delay |

Settings like Tomcat `maxThreads`, `maxConnections`, `acceptCount`, or HikariCP `maximumPoolSize` each serve distinct roles; **no single setting automatically bounds whole-business concurrency**. Raising `maximumPoolSize` from 20 to 200, for instance, can crush the database faster.

Across a multi-layer chain, set **concurrency, queue, and deadline budgets** at each hop. A bounded executor queue helps little if the gateway already buffered thousands of requests for tens of seconds before forwarding.

## 5. Three actions when approaching overload

### 5.1. Slowing down with backpressure when producers cooperate

In demand-aware pipelines, producers throttle or pause reading whenever consumers are busy. This fits Reactive Streams, message-broker consumers, and certain streaming protocols naturally.

```mermaid
flowchart LR
    P["Producer"] -->|"Emits per demand"| Q["Bounded buffer"]
    Q --> C["Consumer"]
    C -->|"request(n) / ack / flow signal"| P
```

Critical condition: **throttling signals must actually reach the load source**. If the system emits `429`/`503` yet clients immediately retry in bulk, that is not effective backpressure. If upstream is a hot event source ignoring demand, enforce buffer bounds and explicit overflow policies anyway.

### 5.2. Bounded queues for small bursts

A **short** queue helps absorb brief bursts when average throughput stays below capacity. A queue should have:

- Explicit maximum capacity and clear ownership boundaries.
- Alert thresholds and metrics for queue length/wait time.
- **Wait deadlines**: expired requests should be dropped/canceled before starting work.
- Overflow policy: reject new requests, or drop data per defined business rules (safe only for loss-tolerant streams).

**Never use an in-memory queue as proof of “order accepted.”** When business logic requires async acceptance, persist durably to a database/outbox/guaranteed broker before returning `202 Accepted`. Returning `202` before durable storage risks losing tasks on restart.

### 5.3. Rejecting early when budget is exhausted

Once execution slots, queue space, or deadlines are spent, returning an overload error **before executing side effects** beats queuing requests only to fail late.

```mermaid
flowchart TD
    A["Request arrives at API"] --> B["Authenticate and basic validation"]
    B --> C{"Client quota exceeded?"}
    C -- "Yes" --> R["429 + Retry-After if appropriate"]
    C -- "No" --> D{"Capacity/slot and deadline left?"}
    D -- "No" --> S["503 + retry guidance"]
    D -- "Yes" --> E["Execute business logic"]
    E --> F["Return result, release slot"]
```

Exact ordering depends on architecture: gateways may rate-limit before forwarding to backends to avoid heavy auth cost; applications must still **authenticate and authorize** accepted requests. The key invariant is that expensive work and side effects never run once rejection is decided.

## 6. Designing HTTP responses on overload

### `429 Too Many Requests`: client/tenant policy exceeded

`429` fits when a caller exceeds allowed request limits by API key, user, IP, or tenant:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 5
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/rate-limit",
  "title": "Too Many Requests",
  "status": 429,
  "detail": "You have exceeded the allowed number of API calls."
}
```

`Retry-After` can be **wait seconds** or a **valid HTTP date**. Clients should apply exponential backoff with jitter and cap total attempts; do not treat `Retry-After: 5` as a guarantee the call will succeed in exactly 5 seconds.

### `503 Service Unavailable`: service overloaded or temporarily down

`503` is the standard choice when capacity is exhausted across saturated pools, downstreams, or queues:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 2
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/overloaded",
  "title": "Service Unavailable",
  "status": 503,
  "detail": "Service is overloaded, please try again later."
}
```

Not every `503` should auto-retry: clients must factor in **deadlines**, idempotency, and retry budgets. `Retry-After` is optional; if the server cannot predict recovery time, avoid fabricating false precision. Keep overload responses lightweight and free of internal topology details.

### Statuses you should not swap

| Code | When to use | Never use to |
| --- | --- | --- |
| `429` | Client/tenant exceeded limit | Replace general database errors |
| `503` | Server temporarily unavailable from overload/maintenance | Hide validation/authorization failures |
| `504` | Gateway/proxy did not get upstream response in time | Proactively reject an unqueued request |
| `408` | Server timed out receiving client's request | Signal a full business queue |
| `202` | Task was genuinely **accepted for deferred processing** | Signal success while task sits volatile in RAM |

When frontends need structured errors, use **Problem Details** (`application/problem+json`, RFC 9457) per OpenAPI contract. Gateway-emitted `503`s also need proper CORS headers if browser clients must read them, rather than surfacing opaque CORS errors.

## 7. Java/Spring MVC: limiting concurrency and returning `503` immediately

A straightforward guard for a blocking endpoint is **non-blocking `Semaphore.tryAcquire()`**. Each admitted request holds one permit during execution; if none remain, return `503`. Spring MVC example:

```java
import java.util.concurrent.Semaphore;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/reports")
public class ReportController {
    private final Semaphore slots = new Semaphore(16);
    private final ReportService reportService;

    public ReportController(ReportService reportService) {
        this.reportService = reportService;
    }

    @GetMapping("/{id}")
    public ResponseEntity<?> getReport(@PathVariable long id) {
        if (!slots.tryAcquire()) {
            ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.SERVICE_UNAVAILABLE,
                "Report processing capacity is full."
            );
            problem.setTitle("Service Unavailable");

            return ResponseEntity.status(HttpStatus.SERVICE_UNAVAILABLE)
                .header(HttpHeaders.RETRY_AFTER, "2")
                .cacheControl(CacheControl.noStore())
                .body(problem);
        }

        try {
            ReportDto report = reportService.findById(id);
            return ResponseEntity.ok(report);
        } finally {
            slots.release();
        }
    }
}
```

Assumes `ReportService` and `ReportDto` exist and Spring Boot/Framework supports `ProblemDetail`. Still map `404` when a report does not exist per endpoint contract. `Retry-After: 2` is illustrative; base it on real recovery policies.

**Why `tryAcquire()` instead of `acquire()`?** `acquire()` blocks worker threads waiting for a slot; incoming requests keep piling up and exhaust the thread pool. `tryAcquire()` fails fast when out of capacity; `finally` releases the slot even if business logic throws.

**Limitations of this example:**

- `Semaphore` is **scoped to one JVM/controller singleton**. Across 5 replicas with 16 slots each, cluster concurrency reaches ~80. Cluster-wide or per-tenant limits require gateways, distributed limiters, or per-replica budget splitting.
- Slots only guard work **after entering the controller**; Tomcat, ingress, or connection pools can already queue upstream. Configure queue/connection limits at those layers too.
- On async endpoints, never release the permit upon returning `CompletableFuture` or starting a publisher: release **once when the real work finishes/cancels**. The `try/finally` above fits synchronous blocking execution only.
- Size limits around the scarcest resource: if requests block mostly on JDBC, concurrency budgets must respect `maximumPoolSize`, query times, and downstream quotas; 16 is purely illustrative.
- Continue enforcing authentication, authorization, and idempotency; concurrency limits are not security replacements.

### Bounded queues in Java executors

For tasks tolerating brief waits, `ThreadPoolExecutor` lets you cap workers and provide a bounded `BlockingQueue`:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor pool = new ThreadPoolExecutor(
    8, 8, 0L, TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(32),
    new ThreadPoolExecutor.AbortPolicy()
);

try {
    pool.execute(() -> processJob());
} catch (RejectedExecutionException overloaded) {
    // Translate into an appropriate rejection at the HTTP boundary.
    // Never claim the job was accepted if submission failed.
}
```

`8` workers + `32` queued items means this pool holds at most ~40 accepted tasks at once (excluding outer layers). `AbortPolicy` **throws `RejectedExecutionException`** when full or shut down. Handlers must map this to a meaningful outcome rather than letting an obscure `500` leak out.

**Warning:** `Executors.newFixedThreadPool(8)` defaults to an **application-unbounded queue**, allowing unbounded backlog growth. `CallerRunsPolicy` forces the submitting thread to execute the task when full—creating backpressure in internal pipelines, yet potentially blocking servlet threads and stalling the entire API. `DiscardPolicy`/`DiscardOldestPolicy` silently drop work; use only if data loss is acceptable and well-monitored.

With Spring's `ThreadPoolTaskExecutor`, explicitly set `corePoolSize`, `maxPoolSize`, `queueCapacity`, and rejected-execution handler. With `@Async`, handle `TaskRejectedException` at request entry and never return `202` unless durably stored. In-JVM bounded queues suit transient work that can tolerate restart loss, never replacing durable brokers/databases for guaranteed tasks.

## 8. Reactive Streams/WebFlux: how far does backpressure go?

Reactive Streams propagates `demand` from subscriber to publisher so producers **emit items only as fast as consumers can process them**. With `Flux` or `Mono` in WebFlux, this helps event streams, streaming responses, and reactive downstreams.

Example with a source faster than its reader:

```java
import reactor.core.publisher.Flux;

Flux<Event> bounded = eventSource
    .onBackpressureBuffer(128);
```

Here `eventSource` is an existing `Flux<Event>`. The buffer caps at **128 elements**; if the producer outruns consumption and fills it, the operator signals an overflow error **rather than** buffering infinitely. `onBackpressureError()` is an alternative when zero buffering is desired.

Understand three boundaries:

1. **Cooperating publishers** honoring `request(n)` can throttle; a “hot source” ignoring demand can still overflow despite reactive operators.
2. WebFlux **does not automatically cap inbound HTTP requests** just because handlers use `Flux`; you still need admission control, timeouts, connection limits, and downstream budgets.
3. Calling blocking JPA/JDBC inside WebFlux event loops prevents `Flux` backpressure from making them non-blocking; use reactive drivers or isolate blocking work on a bounded scheduler.

Once the server begins streaming a response, sending a clean HTTP `503` may no longer be possible. **Check capacity before committing responses**, and define how mid-stream overflows terminate or report protocol-level errors.

## 9. Deadlines, retries, and idempotency must work together

**Timeout** caps time; **queue capacity** caps waiting tasks; **concurrency capacity** caps active tasks. All three address distinct dimensions and must align.

Example request with an 800 ms total deadline:

| Phase | Illustrative budget |
| --- | ---: |
| Gateway, auth, routing | 80 ms |
| Short slot/queue wait | 100 ms |
| REST service + database/downstream | 550 ms |
| Network/serialization slack | 70 ms |
| **Total** | **800 ms** |

If a request waited 650 ms in a queue, starting a 500 ms business flow is usually futile against an 800 ms client deadline. Drop expired requests before side effects wherever possible; when canceling running work, know JDBC/HTTP cancellation limits and transaction boundaries.

### Retry storms

Suppose 1,000 clients get `503 Retry-After: 2` and all retry together exactly 2 seconds later. The new spike can rival the original one. Clients must enforce:

- **Exponential backoff with jitter**, while honoring `Retry-After` when provided.
- Max attempts, **overall deadline**, and per-layer retry limits.
- Retrying only safe methods/operations or endpoints with backend-guaranteed **idempotency**.
- Never multiplying retries across gateway, Service A, and Service B for one request.

For example, `GET /api/products` is HTTP-safe and normally retryable within budget. With `POST /api/orders`, a timeout can occur **after order creation but before the response reaches the client**. Retrying without an idempotency key can create two orders.

```http
POST /api/orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: 8a1b5db1-8e62-4d0b-9304-96cb8ca9dc40

{"productId":42,"quantity":1}
```

The backend must scope keys (user/tenant + key), enforce retention TTLs, verify payload equivalence, and persist results atomically with side effects or via an equivalent guarantee. `Idempotency-Key` headers only work when **the API actually implements those semantics**. Prefer rejecting early before side effects; once business execution begins, track clear status/replayability.

## 10. Observability, operations, and verification

Every limit needs metrics and alerts to tell “successfully protected” apart from “under-provisioned”:

| Metric | Meaning |
| --- | --- |
| Request arrival rate, completion rate | Shows whether incoming load exceeds sustainable throughput |
| In-flight requests by endpoint/tenant | Shows proximity to concurrency budgets |
| Queue depth, queue wait `p50/p95/p99` | Reveals how much latency hides in queues |
| `429`, `503` rejection counts/rates by cause | Distinguishes client quota limits from true overload |
| Request latency `p95/p99` split by success/failure | Evaluates real response quality beyond averages |
| Pool active/idle/pending (HTTP/JDBC/executor) | Pinpoints the true bottleneck |
| Timeouts, cancellations, retry attempts, downstream errors | Detects failure amplification |
| Accepted async jobs, completed jobs, age/lag | For `202`, confirms queued jobs actually drain |

Do not blindly enlarge queues when `503`s rise. Inspect actual throughput and bottlenecks (CPU, database, locks, third parties, connection pools), then scale capacity, cut service time, cache, shard load, shed traffic, or throttle tenants. Limits set too low trigger needless rejections; set too high, latency and cascading errors spike. Measure the **latency–throughput–rejection** curve under controlled load.

### HTTP and load test scenarios

1. **Sub-capacity load:** endpoint stays healthy, emits zero spurious `429/503`, `p95` meets target.
2. **Short burst:** queue stays within configured bounds; latency stays in budget and recovers after the burst.
3. **Sustained load > capacity:** in-flight and queue plateau at limits with fast `503` responses; no heap/thread exhaustion.
4. **One client over quota while system is idle:** `429` targets only the offending caller; other tenants stay unaffected.
5. **Slow or unresponsive downstream:** timeouts and circuit/bulkhead policies contain damage; expired requests stop waiting.
6. **Retries and idempotency:** repeated attempts with the same `Idempotency-Key` create zero duplicate side effects; retries stay within budget.
7. **Multiple replicas:** measure total cluster concurrency and load balance; local semaphores do not create cluster-wide caps.

`curl` helps check status codes and headers, yet is **not a concurrent load-testing tool**. Use k6/Gatling/JMeter or equivalents with ramp-up, spike, and soak profiles, reporting both rejection rates and client-side latency. Never mistake fast `503` rejections for successful business throughput.

### Unit test: proving a bounded queue rejects the third task

This JUnit 5 example verifies real `ThreadPoolExecutor` behavior: one running task, one task waiting in a capacity-1 queue, and the third task rejected.

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class BoundedQueueTest {
    @Test
    void rejectsWhenWorkerAndQueueAreFull() throws Exception {
        CountDownLatch started = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);
        ThreadPoolExecutor pool = new ThreadPoolExecutor(
            1, 1, 0L, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(1),
            new ThreadPoolExecutor.AbortPolicy()
        );

        try {
            pool.execute(() -> {
                started.countDown();
                try {
                    release.await();
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                }
            });
            assertTrue(started.await(5, TimeUnit.SECONDS));

            pool.execute(() -> { /* second task waiting in queue */ });
            assertThrows(RejectedExecutionException.class,
                () -> pool.execute(() -> { /* third task */ }));
        } finally {
            release.countDown();
            pool.shutdownNow();
        }
    }
}
```

This proves bounded queuing at the JDK level; it does **not** prove the HTTP API returns `503` or stays fast under load. At the Spring integration level, verify handlers map rejections to `503`, rejected calls cause zero side effects, and failing services never leak permits. For concurrency tests, use latches and controllable fake downstreams for repeatability rather than relying solely on `Thread.sleep()`.

## 11. Practice exercises

**Exercise 1 — Calculating backlog.** An endpoint sustains 60 requests/second while arriving load holds at 150 requests/second for 4 seconds. If all requests are accepted, roughly how much backlog accumulates? With a max queue of 45, how fast does it fill from empty (ignoring random jitter)? With a 300 ms wait budget, what queue size does the drain rate suggest?

*Answer hints:* Backlog grows by `(150 - 60) × 4 = 360` requests; a queue of 45 fills in ~`45/90 = 0.5` seconds; a 300 ms budget suggests `B ≲ 60 × 0.3 = 18` requests, to be validated via load testing.

**Exercise 2 — Choosing HTTP status.** Classify each case: (a) API key exceeded 100 requests/minute, (b) all database connections are saturated, (c) gateway receives no response from helper service before timeout, (d) export task was durably persisted for deferred execution. Specify status, key headers, and proper client behavior.

*Answer hints:* (a) `429`, (b) `503`, (c) `504`, (d) `202` with a job status tracking URI if the API models job resources.

**Exercise 3 — Protecting a Spring REST API.** Use `Semaphore` to cap concurrent report-generation requests at 8. The 9th immediately returns `503` when no slot is free; both success and exception paths release the slot once. Write a test with a latched fake downstream verifying rejected requests never invoke the service.

**Exercise 4 — Avoiding retry storms.** A client calls `POST /api/orders` through a gateway, occasionally hitting timeouts and `503`. Propose a retry policy using deadlines, exponential backoff + jitter, `Retry-After`, and `Idempotency-Key`. State where idempotency records live and how to handle mismatched payloads reusing the same key.

**Self-assessment criteria:** You can explain why **bounded queues + early rejection** protect user experience better than unbounded queues, choose accurate HTTP statuses, size limits around real bottlenecks, and verify with metrics, load tests, and idempotency tests.

## References

- [RFC 9110 — HTTP Semantics (503, Retry-After)](https://www.rfc-editor.org/rfc/rfc9110)
- [RFC 6585 — Additional HTTP Status Codes (429)](https://www.rfc-editor.org/rfc/rfc6585)
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457)
- [Reactive Streams Specification](https://www.reactive-streams.org/)
- [Project Reactor — Reference Guide](https://projectreactor.io/docs/core/release/reference/)
- [Java — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html)
- [Spring Framework — Web MVC](https://docs.spring.io/spring-framework/reference/web/webmvc.html)
