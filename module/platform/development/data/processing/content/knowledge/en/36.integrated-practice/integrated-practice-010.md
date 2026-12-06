# Rate-Limiting Load When Enriching Data via External Services

A **DATA_PROCESSING** pipeline receives hundreds of thousands of orders per day. Each record has `orderId`, `customerId`, and `amount`; to analyze revenue by customer tier, the system must call an external service to look up `customerTier`. On small datasets, calling HTTP inside a Java loop looks simple. As volume grows, the pipeline can flood the service with requests, hit HTTP `429 Too Many Requests`, build unbounded queues, stall waiting for responses, and lose crash recoverability.

This integrated practice exercise focuses on **controlling load during external-service enrichment**. Learners combine Java Collections, concurrency, filtering/transformation, keyed joins, failure handling, batch/streaming, observability, and reconciliation. By the end, you must clearly distinguish **queued/pending tasks**, **concurrent calls**, **request rate over time**, **timeouts/deadlines**, and **the dependency's own quotas**.

> Core principle: **Never let input read speed dictate unbounded API call speed.** The pipeline must throttle at the service-call boundary; every record must receive an explicit outcome or processing state, even when the API slows down or rejects requests.

## 1. Problem Statement and Completion Criteria

Suppose an application reads orders, retrieves customer tiers from an external API, and aggregates revenue by `tier`.

Input data:

```json
[
  {"orderId":"O-101","customerId":"C-1","amountCents":12000},
  {"orderId":"O-102","customerId":"C-2","amountCents":9000},
  {"orderId":"O-103","customerId":"C-1","amountCents":5000}
]
```

Mock lookup API:

```text
GET /v1/customers/{customerId}/tier

200 OK                -> {"tier": "VIP"}
404 Not Found         -> customer absent from lookup system
429 Too Many Requests -> rate limit exceeded, may include Retry-After
503 Service Unavailable -> transient error
401/403               -> invalid authentication or unauthorized
```

Illustrative design constraints:

| Constraint | Value for exercise | Why it is needed |
| --- | --- | --- |
| Processing workers | 4 | Limits concurrent CPU/coordination work. |
| Submitted but uncollected tasks | Max 8 | Prevents unbounded queues when reading outpaces calling. |
| Tasks inside the remote-call zone | Max 2 | Protects connections, sockets, and external service resources. |
| API attempt start rate | Max 5/second in evenly spaced pacing model | Stays within the example's request budget. |
| Per-HTTP-attempt timeout | Max 400 ms | Prevents one I/O call from holding a worker too long. |
| Per-order deadline | 3 seconds from queue admission | Covers queuing, quota waiting, and retries. |
| Max HTTP attempts | 3 | Prevents infinite retries. |
| Final outcome | ENRICHED / NOT_FOUND / DEGRADED / FAILED | Preserves evidence and business decisions on missing data. |

These numbers **are hypothetical training settings**, not universal optimal limits. Production values must come from API contracts, SLAs, latency distributions, data volume, replica counts, and load tests. A service may enforce quotas per token, IP, tenant, API key, or entire account; adding more pods does not multiply total quota.

### Acceptance Criteria

1. Never submit every row of a huge list into an unbounded million-`Future` backlog.
2. Concurrency and rate limits apply to **every attempt**, including retries.
3. On `429`/`503`, retries are bounded and do not trigger request storms.
4. `404`, `401`, and `403` are not blindly retried like transient failures.
5. Every record retains its ID and status when enrichment fails; never silently report failed records as "succeeded."
6. Reconcile input, enriched, missing-data, and degraded record counts.
7. Include a plan for restart deduplication, sensitive-data protection, and output quality monitoring.

## 2. Distinguishing Four Types of Limits

Four distinct limits solve different problems:

| Limit | Typical unit | What does it protect? | If missing |
| --- | --- | --- | --- |
| **Concurrency limit** | Active in-flight requests | Connections, threads, concurrent dependency load. | API or pool exhausts resources during bursts. |
| **Rate limit** | Requests/sec or tokens/min | Service request budget over time. | Still hits `429` even at very low concurrency. |
| **Bounded queue / backpressure** | Pending or uncollected tasks | RAM, queuing latency, upstream backpressure. | Pending tasks grow without bound. |
| **Timeout / deadline** | Milliseconds/seconds | Maximum time spent on I/O and per item. | Workers hang too long, breaching SLAs. |

**A concurrency limit does not replace a rate limit.** For example, one connection handles 200 requests/second if each takes 5 ms; an API capped at 20 requests/second will still reject it.

**A rate limit does not replace a concurrency limit.** If the API stalls to 10 seconds per call, even sending 5 requests/second accumulates around 50 in-flight requests, plus queued and pending tasks.

**Timeouts do not automatically cancel side effects.** A caller timing out does not prove the server never processed the request. If an enrichment step were replaced with a mutating API, design idempotency before retrying.

### Little's Law for Capacity Estimation

In steady state, the approximate relation is:

\[
L \approx \lambda \times W
\]

Where `L` is average requests in flight, `λ` is throughput (requests/sec), and `W` is average request latency (seconds).

For example, if the API averages 0.2 s/request and the pipeline sends 10 req/s, average concurrent in-flight requests are roughly **2**. If latency degrades to 2 seconds while still sending 10 req/s, in-flight requests jump to roughly **20**. This is a capacity estimate, **not** a guarantee covering p99 tails, bursts, network jitter, or queuing effects.

To size configuration, measure p50, p95, p99, per-endpoint latency distributions, and provider quotas. Never size an I/O-heavy pool purely by CPU core count.

## 3. Reference Architecture for an Enrichment Pipeline

```mermaid
flowchart LR
    S[(Source: CSV / Kafka / DB)] --> R[Controlled read]
    R --> V[Validate + normalize]
    V --> B[Bounded queue / Backpressure]
    B --> W[Worker pool]
    W --> Q[Rate gate + Bulkhead]
    Q --> A[(External enrichment API)]
    A --> H[Classify HTTP + retry/deadline]
    H --> J[Re-attach result by recordId]
    J --> C[Reconcile + quality gate]
    C --> O[(Output / Staging)]
    H --> X[(Quarantine / DLQ if needed)]
    M[Metrics + structured logs] -. observe .-> B
    M -. observe .-> Q
    M -. observe .-> H
```

Separate responsibilities clearly:

1. **Reader:** reads in chunks or streams; never pushes unboundedly into worker queues.
2. **Validator/normalizer:** checks keys, timestamps, and types before HTTP calls; avoids wasting quota on guaranteed-invalid records.
3. **Admission controller:** accepts at most a bounded number of unresolved tasks. When full, blocks or applies backpressure per policy.
4. **Bulkhead:** caps units concurrently accessing an external dependency, isolating failures from the rest of the pipeline.
5. **Rate limiter:** paces HTTP attempt starts, including retries.
6. **Retry/deadline controller:** interprets status codes, `Retry-After`, backoff, and remaining time budget.
7. **Outcome/join:** rejoins enrichment outcomes to the original `orderId`, independent of HTTP completion order.
8. **Quality gate:** decides whether outputs may be published or held in staging/quarantine.
9. **Observability:** tracks backlog, in-flight calls, latency, timeouts, and degraded rates.

If one order requires multiple service calls, enforce quotas and deadlines **across the entire sequence** rather than giving each individual HTTP request an independent unbounded budget.

## 4. API Contract Design and Error Classification

Throttling works only when HTTP outcomes are interpreted accurately.

| Status / signal | Typical meaning | Baseline policy |
| --- | --- | --- |
| `200` | Lookup succeeded. | Validate schema, attach result to order. |
| `204` | No content. | Valid only if API contract allows; if tier is required, treat as data error. |
| `400`/`422` | Invalid input per contract. | Do not retry unchanged; fix data or quarantine. |
| `401`/`403` | Bad credentials or unauthorized. | Stop/mark FAILED and alert config; do not hammer retries. |
| `404` | Resource not found. | NOT_FOUND; fallback, quarantine, or custom policy—do not treat as server error. |
| `408`, `500`, `502`, `503`, `504` | Potentially transient depending on contract. | Bounded retry while within deadline. |
| `429` | Quota/rate limit exceeded. | Respect `Retry-After`, slow down globally; do not retry immediately. |
| I/O timeout / network reset | Incomplete response. | Bounded retry; for mutating APIs verify idempotency. |
| Invalid `200` schema | HTTP success but contract-breaking payload. | FAILED/quality gate; never treat as valid enrichment. |

**Distinguish fallback from skip.** If the API returns no tier, business rules might allow tagging `UNKNOWN` into a separate bucket, or **block certified publication** if tier is mandatory. Never replace errors with `VIP` or a default tier that makes metrics look clean while distorting truth.

### `Retry-After` and Rate-Limit Headers

The `Retry-After` header may contain **integer seconds** or an **HTTP date**. When receiving `429` or server wait hints, the client should:

- Parse supported formats and handle missing/malformed headers safely.
- Wait at least as long as valid server guidance when required by API policy.
- Enforce a maximum wait cap and **overall deadline**; if the wait exceeds remaining budget, stop retrying and return degraded.
- Add jittered backoff so replicas do not wake simultaneously.
- Respect **shared** quotas across workers sharing an API key/tenant.

Some APIs expose remaining quota or reset headers; header names and semantics vary by provider. Never assume all `X-RateLimit-*` headers share the same units.

## 5. Choosing Backpressure and Queue Bounds

Incident-prone pattern:

```java
// Avoid when orders is huge:
List<Future<EnrichedOrder>> futures = orders.stream()
        .map(order -> executor.submit(() -> enrich(order)))
        .toList();
```

With one million orders, a million futures and an unbounded executor queue consume massive RAM. Adding threads does not eliminate this; it only shifts accumulation speed.

Overload policies:

| Policy | Behavior | When to use |
| --- | --- | --- |
| **Block/Backpressure** | Reader waits once outstanding tasks hit cap. | Batch jobs needing all records where source can pause. |
| **Reject/Fail fast** | Rejects new items and signals overload. | Online APIs needing bounded latency and fast failure. |
| **Durable queue** | Persists keyed work items in broker/job store. | Survives service restarts with controlled retry/replay. |
| **Load shedding** | Drops low-priority work per policy. | Optional/secondary data, never arbitrarily for financial transactions. |
| **Pause source** | Pauses polling/consumption. | Streaming/brokers supporting pause/resume and offset control. |

In the Java example below, the outstanding limit covers **running tasks + queued uncollected tasks**. The caller drains one completed task before submitting another, applying direct backpressure at the read loop.

Be careful when the reader is a Kafka consumer: blocking too long inside the `poll` loop without maintaining heartbeat/poll intervals triggers consumer group *rebalance*. Prefer consumer pause/resume, bounded internal queues, and committing offsets only after outputs are durably recorded per contract. Never block indefinitely on the consumer control thread without accounting for broker semantics.

## 6. Complete Java 17 Example: Workers + Bulkhead + Rate + Retry

This example uses a **mock service** so it runs without a real API account. Inputs are orders; outputs preserve `orderId` and `amountCents` alongside enrichment results. The fake service simulates `404`, `429`, `503`, and `200`.

Demonstrated limits:

- `ThreadPoolExecutor` with **4 workers** and a **4-item queue**.
- `ExecutorCompletionService` allows at most **8 uncollected outstanding tasks**.
- `Semaphore(2)` limits **2 tasks in the API call zone**, including waiting for rate slots.
- `StartRateGate` enforces at least 200 ms spacing between permitted **HTTP attempt starts** (roughly 5 starts/second after warm-up; no bursts).
- Each order has a **3-second deadline from submission to the executor**.
- Each HTTP attempt gets at most **400 ms** or remaining budget if shorter; max **3 attempts**.
- `404` → `NOT_FOUND`; quota/server errors exhausting retries/deadline → `DEGRADED`; non-retryable errors → `FAILED`.

```java
import java.io.IOException;
import java.time.Duration;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.EnumMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ExecutorCompletionService;
import java.util.concurrent.Future;
import java.util.concurrent.Semaphore;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.ConcurrentHashMap;

public class ExternalEnrichmentLoadDemo {
    record Order(String orderId, String customerId, long amountCents) {}

    enum Status { ENRICHED, NOT_FOUND, DEGRADED, FAILED }

    record Outcome(
            Order order,
            String tier,
            Status status,
            int attempts,
            String reason) {}

    record Reply(int statusCode, String tier, Duration retryAfter) {}

    interface LookupClient {
        Reply lookup(String customerId, Duration requestTimeout)
                throws IOException, InterruptedException;
    }

    // No real network calls; simulates a service with transient failures.
    static final class FakeLookupClient implements LookupClient {
        private final Map<String, AtomicInteger> calls =
                new ConcurrentHashMap<>();

        @Override
        public Reply lookup(String customerId, Duration timeout)
                throws InterruptedException {

            int attempt = calls.computeIfAbsent(
                    customerId, ignored -> new AtomicInteger())
                    .incrementAndGet();

            TimeUnit.MILLISECONDS.sleep(30);

            if ("C-404".equals(customerId)) {
                return new Reply(404, null, Duration.ZERO);
            }
            if ("C-429".equals(customerId) && attempt == 1) {
                return new Reply(
                        429, null, Duration.ofMillis(250));
            }
            if ("C-503".equals(customerId) && attempt <= 2) {
                return new Reply(503, null, Duration.ZERO);
            }

            String tier = customerId.endsWith("1")
                    ? "VIP" : "REGULAR";
            return new Reply(200, tier, Duration.ZERO);
        }
    }

    // Paces when each HTTP attempt is permitted to start.
    static final class StartRateGate {
        private final long spacingNanos;
        private long nextSlotNanos;
        private boolean initialized;

        StartRateGate(int startsPerSecond) {
            if (startsPerSecond <= 0) {
                throw new IllegalArgumentException("rate must be positive");
            }
            spacingNanos =
                    TimeUnit.SECONDS.toNanos(1) / startsPerSecond;
        }

        private synchronized long reserveSlot() {
            long now = System.nanoTime();
            // nanoTime has an arbitrary origin and can even be negative:
            // never treat 0 as an uninitialized start time.
            long slot = !initialized
                    || nextSlotNanos - now <= 0
                    ? now : nextSlotNanos;
            nextSlotNanos = slot + spacingNanos;
            initialized = true;
            return slot;
        }

        void awaitSlot(long deadlineNanos)
                throws InterruptedException, TimeoutException {

            long slot = reserveSlot();
            long waitNanos = slot - System.nanoTime();
            if (waitNanos <= 0) {
                return;
            }

            long budgetNanos = deadlineNanos - System.nanoTime();
            if (budgetNanos <= 0 || waitNanos > budgetNanos) {
                throw new TimeoutException("No time for rate slot");
            }
            TimeUnit.NANOSECONDS.sleep(waitNanos);
        }
    }

    static Outcome enrich(
            Order order,
            long deadlineNanos,
            LookupClient client,
            StartRateGate gate,
            Semaphore remoteSlots)
            throws InterruptedException {

        int attempts = 0;
        for (int retryIndex = 0; retryIndex < 3; retryIndex++) {
            long left = deadlineNanos - System.nanoTime();
            if (left <= 0) {
                break;
            }

            if (!remoteSlots.tryAcquire(
                    left, TimeUnit.NANOSECONDS)) {
                break;
            }

            Reply reply;
            try {
                gate.awaitSlot(deadlineNanos);

                long requestBudget =
                        deadlineNanos - System.nanoTime();
                if (requestBudget <= 0) {
                    break;
                }

                Duration timeout = Duration.ofNanos(Math.min(
                        requestBudget,
                        TimeUnit.MILLISECONDS.toNanos(400)));

                attempts++;
                try {
                    reply = client.lookup(
                            order.customerId(), timeout);
                } catch (IOException io) {
                    // Route transient I/O errors to retry path.
                    reply = new Reply(503, null, Duration.ZERO);
                }
            } catch (TimeoutException timeout) {
                break;
            } finally {
                remoteSlots.release();
            }

            if (reply.statusCode() == 200) {
                if (reply.tier() == null || reply.tier().isBlank()) {
                    return new Outcome(
                            order, null, Status.FAILED,
                            attempts, "INVALID_RESPONSE_SCHEMA");
                }
                return new Outcome(
                        order, reply.tier(), Status.ENRICHED,
                        attempts, "OK");
            }

            if (reply.statusCode() == 404) {
                return new Outcome(
                        order, null, Status.NOT_FOUND,
                        attempts, "CUSTOMER_NOT_FOUND");
            }

            boolean retryable = reply.statusCode() == 429
                    || (reply.statusCode() >= 500
                        && reply.statusCode() < 600);

            if (!retryable) {
                return new Outcome(
                        order, null, Status.FAILED,
                        attempts, "HTTP_" + reply.statusCode());
            }

            if (retryIndex == 2) {
                break;
            }

            // Backoff + jitter; respect server Retry-After if longer.
            long baseMillis = Math.min(
                    800L, 100L << retryIndex);
            long jitterMillis =
                    ThreadLocalRandom.current().nextLong(0, 81);
            long serverMillis = reply.retryAfter() == null
                    ? 0
                    : Math.max(0, reply.retryAfter().toMillis());
            long delayMillis = Math.max(
                    baseMillis + jitterMillis, serverMillis);

            long delayNanos =
                    TimeUnit.MILLISECONDS.toNanos(delayMillis);
            long remaining =
                    deadlineNanos - System.nanoTime();
            if (remaining <= delayNanos) {
                break;
            }
            TimeUnit.NANOSECONDS.sleep(delayNanos);
        }

        return new Outcome(
                order, null, Status.DEGRADED,
                attempts, "DEADLINE_OR_RETRY_EXHAUSTED");
    }

    static void closeExecutor(ThreadPoolExecutor executor) {
        executor.shutdown();
        try {
            if (!executor.awaitTermination(4, TimeUnit.SECONDS)) {
                executor.shutdownNow();
                if (!executor.awaitTermination(1, TimeUnit.SECONDS)) {
                    System.err.println("Executor has unfinished tasks");
                }
            }
        } catch (InterruptedException interrupted) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }

    public static void main(String[] args) throws Exception {
        List<Order> input = List.of(
                new Order("O-1", "C-1", 12000),
                new Order("O-2", "C-2", 9000),
                new Order("O-3", "C-429", 3000),
                new Order("O-4", "C-3", 4500),
                new Order("O-5", "C-503", 6000),
                new Order("O-6", "C-404", 2500),
                new Order("O-7", "C-4", 1800),
                new Order("O-8", "C-5", 3200),
                new Order("O-9", "C-1", 700)
        );

        int workers = 4;
        int maxOutstanding = 8;

        ThreadPoolExecutor executor = new ThreadPoolExecutor(
                workers,
                workers,
                0L,
                TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<>(maxOutstanding - workers),
                new ThreadPoolExecutor.AbortPolicy());

        ExecutorCompletionService<Outcome> completed =
                new ExecutorCompletionService<>(executor);

        LookupClient client = new FakeLookupClient();
        StartRateGate rateGate = new StartRateGate(5);
        Semaphore remoteSlots = new Semaphore(2, true);

        List<Outcome> results = new ArrayList<>();
        int outstanding = 0;

        try {
            for (Order order : input) {
                // Never hold more than maxOutstanding uncollected Futures.
                if (outstanding == maxOutstanding) {
                    Future<Outcome> finished = completed.take();
                    results.add(finished.get());
                    outstanding--;
                }

                // Counted from submit time, including queue wait.
                long deadline = System.nanoTime()
                        + TimeUnit.SECONDS.toNanos(3);

                completed.submit(() ->
                        enrich(order, deadline, client,
                                rateGate, remoteSlots));
                outstanding++;
            }

            while (outstanding > 0) {
                results.add(completed.take().get());
                outstanding--;
            }
        } finally {
            closeExecutor(executor);
        }

        // Collected in completion order; sort by ID if deterministic order is desired.
        results.sort(Comparator.comparing(
                result -> result.order().orderId()));

        Map<Status, Integer> counts =
                new EnumMap<>(Status.class);

        long totalInputCents = 0;
        long totalOutputCents = 0;

        for (Order order : input) {
            totalInputCents =
                    Math.addExact(totalInputCents, order.amountCents());
        }
        for (Outcome result : results) {
            counts.merge(result.status(), 1, Integer::sum);
            totalOutputCents = Math.addExact(
                    totalOutputCents,
                    result.order().amountCents());

            System.out.printf(
                    "%s -> %s tier=%s attempts=%d reason=%s%n",
                    result.order().orderId(),
                    result.status(),
                    result.tier(),
                    result.attempts(),
                    result.reason());
        }

        System.out.println("Counts: " + counts);
        System.out.println("Input records: " + input.size()
                + ", output records: " + results.size());
        System.out.println("Amount reconciled: "
                + (totalInputCents == totalOutputCents));
    }
}
```

### Reading the Program's Design

**Never creates a million `Future`s:** the read loop pauses to take one result whenever outstanding hits 8. The executor also uses a bounded queue. With the sample settings, active + queued uncollected items never exceed 8 in this loop.

**Worker limit differs from service limit:** 4 executor threads can concurrently prepare and process results; `Semaphore(2)` permits at most 2 tasks into the rate-wait/API-call zone. Once a permit is released, the next task proceeds.

**Rate limit applies to retries:** every `lookup` call passes through `rateGate.awaitSlot`. Spawning retries on a separate thread bypassing the rate gate would blow the quota.

**Deadline includes queuing:** the deadline is captured **before `submit`**, not when a worker picks up the task. Records waiting too long in the queue can return `DEGRADED` without sending an HTTP request.

**Out-of-order collection:** `ExecutorCompletionService` yields tasks in completion order. When joining back to the original record, `Outcome` carries `Order`; never match results to `input.get(i)` by list index.

**Fake client is not a production HTTP client:** the mock sleeps `30 ms` and simulates status codes without enforcing the passed I/O timeout. Production HTTP clients must honor per-request timeouts and clean up connections properly. Libraries or calls ignoring interrupts can still keep workers busy past caller deadlines.

**Rate gate is a conservative local limiter:** holding the `Semaphore` while awaiting a rate slot can keep actual concurrency below 2 active calls. It issues **evenly spaced time slots**; OS thread scheduling can delay actual execution so two calls start closer together than their slots. Therefore, do not treat it as proof of strict sliding-window compliance under all conditions, nor as a shared quota across JVMs. If a reserved slot expires on deadline/cancellation, that slot is wasted—an intentional trade-off here. Production needs a limiter whose semantics match the API contract.

**`DEGRADED` does not mean completed enrichment:** the record is preserved for reconciliation rather than inventing an unverified tier. Before publishing revenue reports by tier, define policies for `NOT_FOUND`, `DEGRADED`, and `FAILED`.

## 7. Connecting Real HTTP: Timeouts, Authentication, and Responses

In production, replace `FakeLookupClient` with an `HttpClient` adapter. Java 17 provides `java.net.http.HttpClient`, supporting connect and request timeouts. The snippet below is an **illustrative adapter** implementing Section 6's `LookupClient` and `Reply`:

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

final class RealLookupClient
        implements ExternalEnrichmentLoadDemo.LookupClient {
    private final HttpClient http = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    @Override
    public ExternalEnrichmentLoadDemo.Reply lookup(
            String customerId, Duration timeout)
            throws IOException, InterruptedException {

        // Allow only IDs matching the agreed path-safe format.
        if (!customerId.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("Invalid customerId");
        }

        URI uri = URI.create(
                "https://api.example.test/v1/customers/"
                        + customerId + "/tier");

        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(timeout)
                .header("Accept", "text/plain")
                .GET()
                .build();

        HttpResponse<String> response = http.send(
                request, HttpResponse.BodyHandlers.ofString());

        // Demo supports only numeric seconds in Retry-After.
        long seconds = 0;
        String retryAfter = response.headers()
                .firstValue("Retry-After").orElse("");
        if (retryAfter.matches("[0-9]{1,5}")) {
            seconds = Math.min(Long.parseLong(retryAfter), 300L);
        }

        String tier = response.statusCode() == 200
                ? response.body() : null;

        return new ExternalEnrichmentLoadDemo.Reply(
                response.statusCode(),
                tier,
                Duration.ofSeconds(seconds));
    }
}
```

Integration notes:

- `api.example.test` is an example placeholder, not a real endpoint. Load URLs from approved configuration and restrict hosts/paths to prevent SSRF if inputs can influence URLs.
- This demo assumes `200` returns a plain-text tier string. If a real service returns JSON, parse strictly against a schema and bound body size rather than taking raw body strings as tiers.
- This demo parses only integer-second `Retry-After` headers; HTTP-date headers require a standard parser per contract. Missing/malformed headers do not mean unlimited immediate retries.
- `HttpRequest.timeout` caps request duration on the client; connection setup may use a separate `connectTimeout`. Coordinate both with total deadlines, connection pools, DNS/proxies, and client library behavior.
- If the API requires bearer tokens or mTLS, fetch secrets from a trusted secret store—never hardcode or log tokens. Connections must verify certificates and hostnames.
- The sample adapter throws `IllegalArgumentException` on invalid IDs. Production pipelines should **validate upfront** or classify such exceptions as data errors rather than letting `Future.get()` crash the collector loop unlogged.
- Bound response body sizes and protect contents. When enrichment needs one field, avoid fetching and storing an entire customer profile containing sensitive data.

### Production Involves More Than Status Codes

Beyond status codes, verify `Content-Type`, schema, application-level error codes inside payloads, response times, cache headers, correlation IDs, and pagination if applicable. A `200` with an empty tier or unexpected schema must be handled per contract, never saved as valid analytics data.

## 8. Responsible Retries: Avoiding Retry Storms and Deadline Overruns

A common strategy is **exponential backoff + jitter + deadline**. With `retryIndex` starting at 0:

\[
\text{backoff} = \min(\text{maxDelay},\ \text{baseDelay}\times 2^{\text{retryIndex}})
\]

Add jitter so clients do not wake up in lockstep. If the server returns a valid `Retry-After`, ensure wait time complies with that directive.

```mermaid
flowchart TD
    A[Start attempt] --> B{Deadline and quota left?}
    B -->|No| G[DEGRADED / HOLD]
    B -->|Yes| C[Call API with timeout]
    C --> D{Response}
    D -->|200 + valid schema| OK[ENRICHED]
    D -->|404| NF[NOT_FOUND]
    D -->|401/403 or bad schema| FAIL[FAILED]
    D -->|429 / 5xx / transient I/O| E{Retries and deadline left?}
    E -->|Yes| W[Backoff + jitter / Retry-After]
    W --> B
    E -->|No| G
```

Non-negotiable rules:

1. **Rate-limit every attempt**, not just initial calls.
2. **Never retry permanent data errors** like invalid `customerId` or bad JSON schemas.
3. **Never retry infinitely** while a dependency is down; retry storms worsen outages.
4. **Enforce a total time budget**, spanning queuing, calls, timeouts, and backoff; never grant a fresh unbounded deadline per retry.
5. **Jitter reduces synchronization**, not global quota consumption.
6. During widespread `429` responses, use **adaptive rate control** or circuit breakers driven by service signals; retrying item by item can still overload the service.
7. If the service mutates state, timeouts do not prove the previous request failed. Use idempotency keys or read state before retrying.

**Trade-off in the sample code:** during backoff sleeps, worker threads sit idle instead of handling other items; if retries spike, throughput drops and queues fill. At large scale, use asynchronous schedulers or delayed retry queues keyed by `nextAttemptAt`, still enforcing bounded capacity and deadlines. Switching to `CompletableFuture` alone does not automatically add backpressure, cancel in-flight I/O on timeout, or enforce rate limits.

## 9. Caching, Batching, and Reducing Calls Before Asking for More Quota

Load management is not only throttling requests; **eliminate redundant calls** wherever the contract allows.

### Deduplicating Lookups by Key

Suppose a day has 500,000 orders across only 30,000 distinct `customerId` values. If `tier` is invariant within a snapshot, instead of calling the API per order you can:

1. Extract distinct `customerId` values.
2. Look up each `customerId` against a consistent snapshot/version.
3. Build `Map<CustomerKey, LookupOutcome>`.
4. Join results back to each order by key while keeping reconciliation metrics.

```java
// Illustrates key extraction; unsuitable as-is for unbounded streams.
List<String> customerIds = orders.stream()
        .map(Order::customerId)
        .filter(id -> id != null && !id.isBlank())
        .distinct()
        .toList();
```

If the API supports multi-key batch lookups, network round trips drop further; verify batch endpoint limits on ID count/bytes/request and partial-failure semantics.

### Conditional Caching

| Mechanism | Benefit | Risk |
| --- | --- | --- |
| Per-run cache | Cuts repeated lookups inside one batch. | Lost on restart; must ensure consistency within the run. |
| TTL cache | Cuts load for fairly stable data. | Tier may change; stale values corrupt joins/aggregates. |
| Versioned cache | Keys tier by data version or effective time. | More complex, but accurate for historical reports. |
| Negative cache | Reduces repeated `404` calls. | New customers may appear; TTL must be short and contracted. |
| Single-flight | Concurrent calls for the same key share one in-flight lookup. | Must handle errors, timeouts, and independent caller cancellation. |

**Never use an unbounded global cache** in long-running streaming workers: customer cardinality can grow forever. Separate cache memory from core processing state, and track hit ratio, evictions, entry size, and age.

### Time-Varying Reference Data

If `tier` changes during the day and reports require the tier at order time, caching only by `customerId` with current state **gives wrong answers**. Key caches by `customerId + effectiveAt/version`, perform historical lookups, or use a proper dimension snapshot. Request optimization must never alter temporal-join semantics.

## 10. Output Policy: Enrichment Failures Must Not Become Silent Data Loss

A crucial part of the exercise is **what happens to outcomes after responses arrive**. Common options:

| Outcome | Meaning | Suggested handling per contract |
| --- | --- | --- |
| `ENRICHED` | Valid tier retrieved. | Eligible for revenue aggregation by tier. |
| `NOT_FOUND` | Customer absent in lookup service. | Quarantine, tag clearly as UNKNOWN, or check secondary source per contract. |
| `DEGRADED` | Lookup could not finish within budget. | Flag as needing later enrichment; never treat blank `tier` as valid. |
| `FAILED` | Non-retryable auth/schema or input error. | Block publication as needed, alert config, or quarantine bad inputs. |

An example policy: **tier-based reports publish only when at least 99.5% of eligible orders are enriched and zero auth/schema failures occurred**. Remaining orders go to a separate `needs_enrichment` table, never mixed into guessed tiers.

```text
input_orders              = 100000
validation_rejected       =    100
eligible_for_enrichment   =  99900
enriched                  =  99450
not_found                 =    250
degraded                  =    200
failed                    =      0

enriched_rate = 99450 / 99900 = about 99.55%
```

These numbers are illustrative. Passing a threshold **does not** prove joins or aggregations are bug-free; verify monetary totals, duplicate keys, percentage formulas, and output quality.

### Reconciling Record Counts and Monetary Values

Common invariants:

```text
input_count = validation_rejected + eligible_count

eligible_count =
    enriched_count + not_found_count + degraded_count + failed_count

input_amount =
    rejected_amount + enriched_amount +
    not_found_amount + degraded_amount + failed_amount
```

These equalities hold only when each record **is classified exactly once**, without replay duplicates, and amounts follow consistent rules. For money, use smallest integer units or `BigDecimal` and verify overflow/rounding.

**Note:** Section 6's illustrative Java code reconciles record counts and amounts by **retaining failed orders**; it does not yet enforce a tier-publication quality gate. If you aggregate only `ENRICHED` outcomes, tier revenue will be **less than** total input; report that gap per policy rather than hiding it by filtering rows away.

## 11. Batch, Streaming, and Distributed: Total Load Limits

### Batch Can Wait, But Not Forever

In batch ETL, when the API slows down, the reader can throttle back and extend runtime; track overall batch deadlines and checkpoints. If the SLA cannot be met, policy may pause the job, preserve staging, and backfill later.

Avoid rerunning an entire batch when only a slice of enrichments failed. Persist progress by `orderId`, lookup status, input version, attempt count, and written outputs; retry only unresolved items when eligible. When joining a stable dimension table, consider **preloading a dimension snapshot** and joining locally instead of calling an API inside a loop.

### Streaming Needs Backpressure Matched to Source Rate

A Kafka topic may ingest 20,000 events/second while an external API permits 50 requests/second. That is a **massive capacity mismatch** that queues and RAM alone cannot fix sustainably:

- Eliminate duplicate calls via caching/snapshots or batch lookups.
- Limit consumer polls and manage broker backlogs per policy.
- Prioritize critical events, separating streams needing enrichment from those that do not.
- If enrichment is not needed immediately, write to a `pending_enrichment` table and emit updates asynchronously later.
- Track event-time lag, throughput, and window completion times; delayed data may update state/windows later.
- With **watermarks** and event-time windows, specify whether slow enrichment results update emitted windows or route to a correction stream; HTTP timeouts alone do not govern watermarks.
- Have a plan when backlogs cannot catch up: negotiate higher API quotas, redesign, narrow enrichment scope, or publish declared latency degradation.

Backpressure protects JVM heap from OOM, yet **does not increase the downstream API's capacity**. When sustained input exceeds sustainable enrichment throughput, backlog must accumulate somewhere or inputs must be throttled/dropped per policy.

### Multiple Replicas and Global Quotas

Suppose the shared API quota is 100 requests/second. Deploying 10 worker pods each configured with a 100 req/sec local limiter yields up to **1,000 req/sec** combined. Local limiters cannot enforce global quotas.

Architectural options:

- Divide the budget across replicas by count, keeping headroom for scaling events.
- Use a distributed rate-limiting service/token bucket with atomic updates or centralized quota allocation.
- Route requests through a shared rate-limiting gateway.
- Isolate quotas per tenant/API key with priority tiers and fairness.
- Coordinate with the provider for higher quotas or batch endpoints.

Distributed rate limiters must account for network partitions, clock skew, lease durations, and limiter failures. If a token cannot be acquired, **fail closed / wait / degrade** per contract rather than bypassing the quota.

## 12. Protecting External Services with Circuit Breakers and Bulkheads

`Semaphore` in the example acts as a **bulkhead**: capping how many calls can share an external dependency at once. A **circuit breaker** addresses a different failure mode: when a dependency fails persistently, temporarily halt requests so it can recover and your own workers do not stall.

Three conceptual states:

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Failure rate exceeds threshold
    OPEN --> HALF_OPEN: Cooldown elapsed
    HALF_OPEN --> CLOSED: Probe succeeds
    HALF_OPEN --> OPEN: Probe fails
```

- **CLOSED:** permits requests normally; measures errors over a window.
- **OPEN:** fails fast or invokes fallback; stops sending futile traffic.
- **HALF_OPEN:** lets a limited number of probes through to decide whether to close again.

Circuit breakers must define which errors count (`5xx`, timeouts; `429` often indicates quota exhaustion rather than an outage; `404` is usually not a service failure), thresholds, minimum sample sizes, and open duration. Too small a sample causes flapping; too large delays reaction.

**Never trip a circuit breaker because of a single bad input record.** Bulkheads cap concurrency, rate limiters cap request rate, and circuit breakers shed load during outages; all three complement one another. If adopting a library like Resilience4j, compose them carefully so **retries still pass through quotas** without unintentionally multiplying load.

## 13. Observability: Knowing When the System Is Throttling

Counting only HTTP `200` responses is insufficient. Operational dashboards should separate source load, dependency pressure, and final outcomes.

| Group | Suggested metrics | Meaning |
| --- | --- | --- |
| Ingress | `input_rows_total`, `input_rate` | Incoming volume by source/partition. |
| Queue | `outstanding_tasks`, `queue_depth`, `queue_wait_seconds` | Pending records and wait time before worker pickup. |
| Concurrency | `remote_inflight`, `remote_slots_wait_seconds` | Pressure on the bulkhead. |
| Rate | `http_attempts_total`, `rate_wait_seconds` | Actual attempt rate and time spent waiting for quota slots. |
| HTTP | `http_responses_total{status}`, `http_duration_seconds` | `200/404/429/5xx` breakdown and latency percentiles. |
| Retry | `retry_attempts_total`, `retry_delay_seconds` | Retry amplification and sleep delays. |
| Quality | `enrichment_outcomes_total{status}` | ENRICHED/NOT_FOUND/DEGRADED/FAILED counts. |
| Deadline | `record_deadline_exceeded_total` | Budget breaches measured from item admission. |
| End-to-end | `enrichment_pipeline_lag_seconds`, `publish_delay_seconds` | Business SLA lag, beyond just HTTP latency. |
| Correctness | `record_count_mismatch_total`, `amount_mismatch_total` | Post-processing reconciliation checks. |

Metric names are illustrative, not a rigid schema. Labels should have low cardinality such as `service`, `endpoint`, `status`, and `environment`; never put `customerId`, `orderId`, or `requestId` directly into time-series labels due to cardinality explosion and privacy risks.

### Structured Logs

```json
{
  "event": "enrichment_finished",
  "pipeline": "order-enrichment",
  "runId": "batch-2026-11-29",
  "recordId": "O-103",
  "dependency": "customer-tier",
  "status": "DEGRADED",
  "attempts": 3,
  "reason": "DEADLINE_OR_RETRY_EXHAUSTED",
  "queueWaitMs": 180,
  "elapsedMs": 2800
}
```

Numbers above illustrate log format. Even order IDs may be sensitive, so enforce access controls, retention, and masking per policy. Never log bearer tokens, cookies, emails, PII payloads, sensitive response bodies, or secret keys.

### Useful Alert Signals

- `429` spiking → throttle rate down, check shared quota / `Retry-After` and retry amplification.
- `remote_inflight` pinned at cap while `queue_depth` rises → dependency is the bottleneck or bulkhead is too tight for SLA.
- `p99 HTTP duration` climbing → inspect timeouts, networking, API degradation.
- `DEGRADED` exceeding quality threshold → halt publication or route to an uncertified report.
- `input_rate` persistently above sustainable enrichment speed → backlog will grow; adjust capacity or design.
- Post-incident retry storm → verify jitter, circuit breakers, and retry budgets.

## 14. Testing Load Limits and Correctness

A practice solution passes only with **evidence** that limits hold, not just scattered `429` logs.

### Minimum Scenario Matrix

| Test | Data / setup | Required assertion |
| --- | --- | --- |
| Happy path | 10 valid IDs, fake API returns `200`. | All 10 ENRICHED, no `orderId` lost. |
| Concurrency | Fake API deliberately holds requests briefly. | Peak concurrent calls never exceed bulkhead cap. |
| Rate | Record start timestamps of every HTTP attempt. | Every attempt (including retries) obeys the defined limiter. |
| Bounded outstanding | Feed 10,000 items against a slow API. | Uncollected outstanding items stay bounded; RAM stays flat. |
| HTTP `429` | First response `429` with `Retry-After`, then `200`. | Respects wait and reaches ENRICHED if deadline permits. |
| HTTP `503` | Transient errors followed by recovery. | Retries with backoff up to max attempt cap. |
| HTTP `404` | Nonexistent ID. | NOT_FOUND without futile retries. |
| HTTP `401`/`403` | Invalid credentials or forbidden. | FAILED/alert without retrying like quota errors. |
| I/O timeout | Adapter stalls past request timeout. | Honors overall order deadline; explicit final status. |
| Queuing deadline | Item waits nearly its full deadline before pickup. | Starts zero attempts once budget is exhausted. |
| Replay after restart | Same `orderId` redelivered. | No duplicate outputs where idempotency is required. |
| Cache staleness | Customer tier changes across versions. | Uses proper snapshot/effective time, never stale cache. |
| Reconciliation | Mix of ENRICHED, NOT_FOUND, DEGRADED, FAILED. | Record counts and amounts classified exactly once. |

### Fake Service Measuring Concurrent Calls

To test `LookupClient`, track `inFlight` in the mock adapter:

```java
AtomicInteger inFlight = new AtomicInteger();
AtomicInteger peak = new AtomicInteger();

Reply lookup(String id, Duration timeout)
        throws InterruptedException {

    int active = inFlight.incrementAndGet();
    peak.accumulateAndGet(active, Math::max);
    try {
        TimeUnit.MILLISECONDS.sleep(100);
        return new Reply(200, "VIP", Duration.ZERO);
    } finally {
        inFlight.decrementAndGet();
    }
}
```

This snippet shows only the method body inside a fake client carrying the fields, imports, and `Reply` record from Section 6. Feed 50–100 items and assert `peak.get() <= 2`. Never treat a single run as a universal performance proof across hardware; this verifies a **safety invariant** under test conditions. For rate tests, capture per-attempt timestamps and use controllable clocks/schedulers to avoid flaky `sleep()` tests.

### Two-Tier Testing

- **Unit tests:** status classification, retry decisions, deadlines, rate-slot reservation, fallback policies, count/sum reconciliation. Inject fake clocks/schedulers for timing logic where suitable.
- **Integration/load tests:** real HTTP client against a mock server simulating `429`/`Retry-After`, closed connections, latency, TLS, multiple replicas, and output/checkpoint persistence. Measure throughput, p95/p99, backlog, degraded rate, and recovery.

A `Clock.fixed` controls only code reading that injected clock; it **does not accelerate `Thread.sleep`, `HttpClient` timeouts, or `System.nanoTime()`**. For deterministic timing unit tests, abstract monotonic time sources and schedulers instead of relying on wall-clock sleeps.

## 15. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `parallelStream()` to "call APIs faster." | Uncontrolled call rate, shares common pool with other tasks, blows quotas. | Dedicated executor/queue/rate/bulkhead per dependency. |
| Limiting only thread count. | Fast responses still exceed per-second quotas. | Explicit rate limiter covering retries. |
| Limiting only rate. | Latency spikes accumulate concurrent I/O. | Bulkhead and deadlines. |
| Creating `Future`s for the whole file upfront. | Unbounded queues, RAM, and latency. | Bounded outstanding tasks and backpressure. |
| Retrying `429` immediately. | Triggers retry storms and more rejections. | `Retry-After`, backoff + jitter, shared quota. |
| Retrying `401`/`403` or schema errors. | Wastes quota, masks config/contract bugs. | Classify non-retryable failures explicitly. |
| Granting a fresh timeout per retry without an overall deadline. | Single item stalls beyond SLA. | Track deadline from admission across queue/backoff. |
| Assuming caller timeout means server did nothing. | Duplicates if API has side effects. | Idempotency/status check before retrying. |
| Caching tiers without version/TTL. | Wrong tier revenue when tiers change. | Cache matching freshness/effective-time contract. |
| Treating `DEGRADED` like `ENRICHED`. | Corrupted tier reports without audit trail. | Separate status, quality gate, and quarantine. |
| Giving 10 replicas each the full quota. | Combined traffic exceeds account limit. | Partition quota or use a shared limiter. |
| Infinite retries on a small thread pool. | Workers block sleeping, starving the queue. | Retry budgets and dedicated delay/retry queues. |

## 16. Extension Exercises and Self-Check Questions

**Exercise 1 – Capacity sizing:** The API allows 60 req/sec at 500 ms p95 latency, and 600,000 orders arrive daily. Estimate initial concurrency, minimum call duration at ideal quota, and headroom for retries, skew, and incidents. Never lock in a single back-of-the-envelope number without load testing.

**Exercise 2 – Idempotency:** Each order has a stable `orderId`, input version, and `customerId`. Design an `enrichment_result` table so post-restart replays never write duplicates, attempt history is preserved, and failed lookups can be reprocessed selectively.

**Exercise 3 – Caching:** 1,000,000 orders span only 20,000 customers. Compare request counts across no cache, per-run cache, single-flight, and a 100-ID/request batch API. Identify when each is valid or invalid if tiers change intraday.

**Exercise 4 – Quality gates:** Suppose 98.8% are ENRICHED, 0.5% NOT_FOUND, and 0.7% DEGRADED. Official reporting policy requires at least 99.5% ENRICHED. What is the publication decision? How do you retain data for reprocessing without losing original orders?

**Exercise 5 – Multi-replica quotas:** One API key allows 100 req/sec across 5 concurrent pods. Design quota partitioning or centralized throttling, then trace what happens when a 6th pod scales up mid-run.

**Exercise 6 – Testing retry policy:** Make the fake HTTP client return `503`, `429` with `Retry-After: 2`, then `200`. With a 1-second deadline, how must the program behave? Why must it not wait the full 2 seconds just to finish the third attempt?

**Exercise 7 – Streaming:** Events arrive at 5,000/sec, API quota is 200 req/sec, and multiple records share `customerId`. Design dedup/cache/batch lookup, bounded backlogs, and event-time window handling when enrichment results arrive late.

### Concluding Questions

- Why can 2 concurrent requests still exceed a 5 req/sec quota?
- When an API returns `Retry-After` longer than remaining deadline budget, what outcome status should be returned?
- When `ExecutorCompletionService` yields results out of input order, what binds each result back to its input?
- Why is an `HttpClient` request timeout alone insufficient to guarantee batch SLAs?
- When is `404` an acceptable `NOT_FOUND`, and when is it a quality failure that should halt publication?
- Why can caching current customer tiers corrupt temporal joins on historical orders?
- Why are local per-pod limiters insufficient when multiple pods share one API key's quota?

## 17. Production Deployment Checklist

Before deploying an enrichment pipeline to production, verify evidence for each point:

1. **Contract:** provider quotas (per key/tenant/second) and batch lookup support confirmed?
2. **Capacity:** bounds in place for outstanding tasks, queues, workers, remote concurrency, and rate across all attempts?
3. **Latency:** deadlines measured from admission, covering queue, backoff, and network?
4. **Failure:** `429`/`503`/I/O timeouts, `404`, `401`/`403`, and invalid schemas classified distinctly?
5. **Retry:** attempts bounded, `Retry-After`/backoff/jitter honored, retries halted on budget exhaustion?
6. **Data correctness:** every order preserves its key, outcomes are complete, counts/amounts reconcile, and quality gates exist?
7. **State/recovery:** checkpoints, output versions, idempotency keys, and selective reprocessing supported?
8. **Caching:** TTL/versioning, single-flight, negative caching, and time-varying data rules defined?
9. **Distributed quota:** aggregate traffic across all replicas stays within the shared quota?
10. **Security:** TLS, proper auth, protected secrets, and no PII/sensitive payloads in logs?
11. **Observability:** metrics for queues/inflight/rate/retries/429s/timeouts/degraded plus SLA alerts?
12. **Testing:** burst load, slow dependencies, reduced quotas, restarts, retry storms, and post-run reconciliation tested?

**Remember:** load-limiting external enrichment is **a coordination problem across rate, concurrency, queues, deadlines, and data quality**. Java Collections/Stream API normalize, filter, and rejoin outcomes; `ExecutorService`, semaphores, and rate limiters bound resources; retries and circuit breakers handle degradation; checkpoints, idempotency, and quality gates keep results verifiable. **A reliable pipeline does more than dodge HTTP 429s—it knows precisely which records were enriched, which were not, and when results are safe to publish.**
