# Protecting Dependent Services Against Sudden Load Spikes

> **Chapter:** Load Regulation  
> **Module:** `DATA_PROCESSING` — Designing data processing pipelines through normalization, filtering, transformation, grouping, joining, and aggregation with Java Collections and the Stream API; distinguishing batch, streaming, and distributed processing while managing state, time windows, load regulation, errors, and result verification.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain why a data pipeline can inflict **sudden load spikes** on databases, HTTP APIs, brokers, or sinks even when the pipeline itself still has spare resources.
2. Distinguish and coordinate **rate limits**, **concurrency limits**, **queue bounds**, **backpressure**, **bulkheads**, **load shedding**, and **circuit breakers**.
3. Design a **token bucket** with burst capacity and refill rate, and explain the difference between limiting calls per second and limiting concurrent in-flight requests.
4. Implement a Java 17 simulation of payment enrichment using a token bucket, thread pool, and bounded in-flight work without queuing unbounded tasks.
5. Choose timeouts, backoff/jitter retries, and retry budgets so transient faults do not escalate into **retry storms**.
6. Reduce outbound calls via early filtering, semantically valid caching, batching, deduplication, and snapshot joins without corrupting figures.
7. Design for batch, streaming, and distributed pipelines; track unprocessed records, checkpoints, idempotency, and reconciliation under rejections or pauses.

## 2. Load Spikes Can Originate From an “Ordinary” Job

Suppose a revenue job reads **100,000 payments** from a file. Each `PAID` payment calls a profile service for `customerTier` before `groupBy(tier)` and `SUM(amount)`. File reading is very fast, whereas the profile service sustainably serves only a fixed requests/second and finite concurrent connections.

If the program uses:

```java
payments.parallelStream()
    .map(p -> profileClient.lookup(p.customerId()))
    .toList();
```

calling `parallelStream()` **does not** enforce `profileClient` quotas. On startup, many records fire requests almost simultaneously; other jobs or nodes might share the same API too.

Consequences can include:

- Service returns `429 Too Many Requests`, `503 Service Unavailable`, or drops connections.
- Slow responses make each call **hold slots longer**, increasing in-flight requests.
- Pipeline queues lengthen, holding many `Payment`s, `Future`s, and buffers on heap.
- Timeouts and unbounded retries amplify traffic right while the service is weakened.
- The job reads the source cleanly yet fails to enrich some payments; silently skipping them under-reports `SUM/COUNT` or assigns wrong tiers.
- When multiple partitions or nodes run concurrently, each node obeys its local limit while **cluster-wide total** breaches the shared service's limit.

**The goal is not merely “don't call too fast”.** You must protect the dependency, stabilize the pipeline, and maintain a business output that is **complete, explainable, and reconcilable**.

```mermaid
flowchart LR
    S[(Data source)] --> V["Parse / validate"]
    V --> F["Filter + dedup per contract"]
    F --> A["Admission + rate limit"]
    A --> Q["Bounded in-flight / bulkhead"]
    Q --> D[(Dependent service)]
    D --> E["Enrich"]
    E --> G["groupBy / aggregate"]
    G --> C["Reconcile + commit"]
    C --> O[(Report)]
    A -->|Cannot admit now| B["Backpressure / durable retry / fail batch"]
    D -->|Timeout / 429 / 503| R["Budgeted retry or classified error"]
    R --> A
```

The diagram shows **mechanisms that can work together**, not a requirement to add token buckets, circuit breakers, and caches to every project. Each safeguard should address an identified limit or failure mode.

## 3. Define Contracts and Capacity Before Optimizing

Suppose the `customer-profile` service has a confirmed contract:

| Item | Illustrative Value | Meaning |
|---|---|---|
| API call quota | 10 requests/second **for the whole application** | Do not configure 10 requests/second per worker |
| Permitted burst | Up to 2 accumulated tokens | Allows brief closely spaced calls without infinite burst |
| Target concurrency | At most 2 active requests calling service at once | Protects connections and downstream capacity |
| Stage in-flight cap | At most 4 submitted tasks awaiting results | Includes running tasks and queued tasks |
| Error classification | `404` differs from `429/503`; timeouts differ from bad data | Drives proper retry/quarantine/fail actions |
| Wait times | Request and stage-level deadlines | Prevents hanging a batch forever |
| Completeness | Every `PAID` payment must enrich validly, or job cannot publish “complete” report | Prevents silently losing transactions |
| Source scope | Fixed snapshot, `paymentId` deduplicated per contract | Enables recomputation and reconciliation |

These are **lesson figures**, not real-world API quotas. In practice, get limits from the provider and measure actual latency/throughput; account for tenants, endpoints, methods, and co-tenants sharing the service.

### “Refusing to Accept a Request” Does Not Mean “Deleting the Record”

In exact analytical pipelines, when no API slot is available, safe choices are:

1. **Slow reading/pushing data** (*backpressure*) until capacity opens.
2. Route work to a **bounded durable queue** with explicit ownership/checkpointing.
3. **Fail part or all of the job per contract**, log the reason, and allow rerunning from the snapshot.

**Dropping** is permitted only when business rules tolerate loss — such as certain samplable telemetry signals. Never apply that policy to reconcilable revenue without a compensation mechanism.

## 4. Three Distinct Limits: Rate, Concurrency, and Queue

| Mechanism | What It Bounds | Example Unit | If Missing |
|---|---|---|---|
| **Rate limiting** | How often requests may **start** over time | 10 requests/sec, burst 2 | Brief waves breach quotas even with fast calls |
| **Concurrency limiting / bulkhead** | How many requests **occupy** downstream simultaneously | 2 active requests | Slow calls hog connections and overload service |
| **Bounded queue / max in-flight** | Pending + running work kept in pipeline RAM | 4 in-flight tasks | Tasks/Futures/buffers can grow infinitely |

These are **three independent axes**. A 2-thread pool can hold millions of **queued** tasks if its queue is unbounded. A 10 req/s rate limiter still yields hundreds of concurrent calls if each takes several seconds. A concurrency cap of 2 does not prevent an ultra-fast endpoint from being called thousands of times per second.

### Example When Downstream Slows Down

Suppose normal requests average 0.2 seconds. With 2 active slots, ideal concurrency-bounded throughput is `2/0.2 = 10 requests/second` under full load before overhead.

If latency climbs to **2 seconds**, the same 2 slots sustain only ~`2/2 = 1 request/second`. The rate limiter still permits 10 requests/second at admission, so **bulkheads and backpressure** must stop queues from growing indefinitely.

This capacity calculation is an approximation, not an SLA guarantee; latency has variance, timeouts, jitter, and contention.

## 5. Saturation and Queuing Fundamentals

Let `λ` be input rate and `μ` be downstream capacity. If a source steadily pushes `λ=200 requests/second` while downstream finishes `μ=50 requests/second`, queues grow roughly at:

\[
\Delta Q/\Delta t = \lambda-\mu=150\ \text{requests/second}.
\]

After 20 seconds without backpressure or bounds, ~**3,000 requests** accumulate. Each holds metadata, payloads, futures, timeout state, and retry context; 3,000 is not a harmless number.

In steady state, **Little's law** approximates:

\[
L=\lambda W
\]

where `L` is average items in the system, `λ` is the appropriate average completion/arrival rate, and `W` is average system residence time. Never apply this formula mechanically when queues grow unboundedly or the system is unstable.

### Must Measure Tail Latency in Practice

A service averaging 100 ms with a 5-second p99 holds slots abnormally long. Never size concurrency from averages alone: inspect p95/p99, timeout rates, open connections, queue waits, and downstream-confirmed throughput.

**Raising concurrency while downstream is overloaded often makes things worse:** more hung requests, more retries, worse p99, and lower successful throughput.

## 6. Token Bucket: Allowing Small Bursts While Controlling Long-Term Rate

A **token bucket** holds up to `B` tokens, refills at `r` tokens/second, and spends one token per request. When empty, the system waits, rejects, or routes to retry per contract.

```text
                refill r tokens/second
                          ↓
                ┌────────────────┐
                │ token bucket   │ ← capacity B
                │  ● ●           │
                └────────┬───────┘
                         │ take 1 token/request
                         ↓
                    Send request
```

For `B=2` and `r=10/s`:

- When full, **two requests** acquire tokens back-to-back.
- When idle, tokens refill **never exceeding 2**.
- When empty, ~100 ms must pass to refill one token at 10/s.
- Over long windows, admitted calls are bounded by refill rate plus initial tokens — not “strictly at most 10 calls in every sliding 1-second window”.

### Token Bucket Differs From Concurrency Limit

Acquiring a token authorizes **starting a call under rate quota**, not guaranteeing a free connection. Conversely, having an idle connection slot does not authorize exceeding rate quotas.

### Other Rate Limiter Options

| Mechanism | Properties | Considerations |
|---|---|---|
| Token bucket | Controlled bursts, long-term pace | Pick `B` and `r`; sync across multiple workers |
| Leaky bucket / paced admission | Smooths request cadence | May add latency to valid bursts |
| Fixed-window counter | Counts calls in fixed intervals | Can spike around boundary transitions |
| Sliding window | Closer adherence over rolling windows | Extra state/estimation cost by algorithm |
| Adaptive limiter | Tunes from latency/error/capacity | Complex; avoid oscillation and policy conflicts |

Never treat algorithms as interchangeable when a service specifies rolling-window quotas or endpoint/tenant combinations. Token buckets fit best when contracted quotas permit configured bursts.

## 7. Bulkhead: Isolating Connections and Blast Radius

**Bulkheads** borrow from ship watertight compartments: flooding one compartment does not sink the whole ship. In software, separate:

- Pools or semaphores for the customer profile API.
- Dedicated pools or semaphores for the tax API.
- Separate queues and deadlines for report writes.
- Quotas per tenant or priority tier.

If the profile API stalls, it must not tie up **every system thread** and halt stages that do not even depend on that API.

```mermaid
flowchart TD
    P["Shared pipeline"] --> A["Bulkhead A: profile, max 2"]
    P --> B["Bulkhead B: tax, max 3"]
    P --> C["Bulkhead C: reporting, max 1"]
    A --> DA[(Profile API)]
    B --> DB[(Tax API)]
    C --> DC[(Reporting sink)]
```

In Java, `Semaphore` often caps calls using a resource:

```java
Semaphore permits = new Semaphore(2, true);
if (!permits.tryAcquire(200, TimeUnit.MILLISECONDS)) {
    throw new IllegalStateException("PROFILE_CAPACITY_EXHAUSTED");
}
try {
    // Call dependency with real HTTP/DB client timeout.
} finally {
    permits.release();
}
```

This is an **illustrative snippet** requiring imports of `java.util.concurrent.Semaphore` and `TimeUnit`. `tryAcquire(timeout)` limits only **waiting for a permit**; it does not replace network request timeouts inside `try`.

Fair semaphores (`fair=true`) reduce barging in some cases at a coordination cost; they are neither rate limiters nor cluster-wide quota guards.

## 8. Bounded Queues, Backpressure, and Load Shedding

When immediate processing capacity runs out, three primary responses exist:

| Response | Meaning | When to Use |
|---|---|---|
| **Backpressure** | Slow/pause upstream while awaiting downstream slots | Source permits throttling; reports cannot miss data |
| **Bounded durable buffer** | Persist work for later with offsets/ACKs/versions | Need to decouple source and processing; replay exists |
| **Load shedding / fail-fast** | Reject new work, return errors, or reroute | Strict SLAs and priorities; explicit error policies |

**Backpressure sends feedback to the load creator**, not merely calling `Thread.sleep` inside workers. If the producer still loads millions of payments into an `ArrayList` while workers sleep, heap still grows.

### Bounding by Both Task Count and Bytes

If `maxInFlight=4` and each task holds at most `B` input bytes, retained input is roughly `4×B`. However, each task also allocates output buffers, metadata, and potential join expansions; account for **real footprint**.

A 100-task queue can still crash if each task loads a 1 GB file. Bound max record bytes, chunk bytes, and total pending bytes — not item counts alone.

### When Load Shedding Is Permitted

- **Samplable telemetry:** if contracted, drop with counters and declare sampling ratios.
- **Exact payments/revenue:** never drop silently. Rejections must convert into failed jobs, durable queues, or reconcilable compensation.
- **Multi-tenant traffic:** isolate quotas/priorities so one tenant cannot exhaust capacity for everyone else.

## 9. Routing and Shedding Load Before Calling Dependencies

Often the best safeguard is **not issuing unnecessary requests**:

1. **Validate** and filter records by status prior to lookups when predicates don't depend on enriched fields.
2. **Dedup** by `paymentId/eventId/version` per contract to avoid calling again on replay duplicates.
3. **Distinct lookup keys:** multiple payments sharing `customerId` can share one profile if freshness/tenant/authorization rules allow.
4. **Batch APIs:** send bounded key lists when supported instead of N single calls.
5. **Caching:** cache reference data by key, version, tenant, and proper TTL; apply negative caching carefully.
6. **Snapshot/local joins:** when customer data syncs via snapshot/as-of tables, join locally instead of remote lookups per row.

For example, 100,000 payments might belong to only 2,000 customers. If the contract permits using the same profile snapshot, distinct key lookups drop sharply compared to per-payment calls. However, **never** cut requests by reading today's profile for historical transactions if reports require tiers **as of payment time**.

### Caching Is Not “Always Correct”

Cache hits cut load, yet wrong data versions corrupt results. Pin down:

- Which tenant, authorization, and business fields belong in the cache key?
- What is the max tolerable TTL/freshness lag?
- When `customerTier` changes, must previously emitted totals be invalidated/backfilled?
- When `404` means “not found”, how long is it cached, and how does it differ from timeouts/`503`s?
- Is **single-flight** needed so concurrent misses on the same key don't stampede?

Never cache a 503 error as a valid profile just to reduce calls.

## 10. Multi-Tier Admission Workflow

Well-structured enrichment workflow:

```text
Source snapshot / stream
  ↓
Validate → Dedup → Filter PAID
  ↓
Check task admission (max in-flight)
  ↓
Rate limiter / token bucket
  ↓
Bulkhead / connection pool
  ↓
Call profile with request timeout
  ↓
Classify outcome and errors
  ├─ success → Enrich → Partial aggregate
  ├─ retryable error → retry budget + backoff/jitter → re-admit
  └─ permanent error → quarantine or fail job per contract
  ↓
Merge + reconciliation + commit output
```

**Exact ordering** can vary by implementation, yet never let a request **occupy a worker thread and huge queues** just while waiting unboundedly for tokens. Throttle at admission or run a non-blocking scheduler that doesn't hold workers while waiting on quotas.

Every retry is **a new dependency call**: it must pass through rate limits, concurrency limits, and deadlines — never “exempt from quotas” simply because it failed before.

## 11. Complete Java 17 Example: Limiting Rate, In-Flight, and Workers

This Java SE 17 example simulates eight payments. After validating and filtering `PAID`, each eligible payment calls a **simulated service** for customer tier. No real HTTP is used so load regulation stays in focus.

Example contract:

- `Rate` = **10 lookups/second**, bucket holds at most **2 tokens**.
- `ThreadPoolExecutor` has **2 workers** and **at most 2 waiting tasks in queue**.
- Coordinator bounds **4 in-flight tasks**, covering running and queued.
- Each `lookup` simulates work with `Thread.sleep(35)`; this is a **blocking worker**, not non-blocking I/O.
- Each `PAID` payment must resolve to `GOLD` or `SILVER`; `PENDING` skips lookup yet still undergoes validation.
- After all tasks succeed, the program compares `SUM/COUNT` against an **independent reference oracle** before printing the report.
- On error or timeout, it never returns a “successful” `Summary` for downstream to treat as complete.

Save as `ProtectDownstreamExample.java` and run with Java 17:

```java
import java.math.BigDecimal;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ExecutorCompletionService;
import java.util.concurrent.Future;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicInteger;

public class ProtectDownstreamExample {
    enum Status { PAID, PENDING }

    record Payment(
        String paymentId,
        String customerId,
        Status status,
        BigDecimal amountUsd
    ) {}

    record Enriched(Payment payment, String tier) {}

    record Stats(BigDecimal sum, long count) {
        Stats plus(Stats other) {
            return new Stats(
                sum.add(other.sum()),
                Math.addExact(count, other.count())
            );
        }
    }

    record Summary(
        int read,
        int eligible,
        int skipped,
        int lookedUp,
        Map<String, Stats> byTier
    ) {}

    // Token bucket using monotonic time; refills r tokens/second.
    // Only coordinator calls acquire() in this example.
    static final class TokenBucket {
        private final int capacity;
        private final double refillPerNanosecond;
        private double tokens;
        private long lastRefillNanos;

        TokenBucket(int burstCapacity, double requestsPerSecond) {
            if (burstCapacity <= 0
                    || !Double.isFinite(requestsPerSecond)
                    || requestsPerSecond <= 0) {
                throw new IllegalArgumentException("INVALID_RATE");
            }
            capacity = burstCapacity;
            tokens = burstCapacity;
            refillPerNanosecond =
                requestsPerSecond / 1_000_000_000.0;
            lastRefillNanos = System.nanoTime();
        }

        synchronized void acquire() throws InterruptedException {
            while (true) {
                long now = System.nanoTime();
                long elapsed = Math.max(0L, now - lastRefillNanos);
                lastRefillNanos = now;
                tokens = Math.min(
                    capacity,
                    tokens + elapsed * refillPerNanosecond
                );
                if (tokens >= 1.0) {
                    tokens -= 1.0;
                    return;
                }
                long nanosToOne = (long) Math.ceil(
                    (1.0 - tokens) / refillPerNanosecond
                );
                long waitMillis = Math.max(
                    1L, (long) Math.ceil(nanosToOne / 1_000_000.0)
                );
                wait(waitMillis); // Blocks admission, not workers.
            }
        }
    }

    static final class FakeDependency {
        private final AtomicInteger active = new AtomicInteger();
        private final AtomicInteger peak = new AtomicInteger();

        String lookup(String customerId)
                throws InterruptedException {
            int current = active.incrementAndGet();
            peak.accumulateAndGet(current, Math::max);
            try {
                Thread.sleep(35); // Simulates blocking I/O.
                return switch (customerId) {
                    case "c-01", "c-03" -> "GOLD";
                    case "c-02" -> "SILVER";
                    default -> throw new IllegalArgumentException(
                        "UNKNOWN_CUSTOMER");
                };
            } finally {
                active.decrementAndGet();
            }
        }

        int peakActive() {
            return peak.get();
        }
    }

    static void validate(Payment p) {
        Objects.requireNonNull(p, "payment");
        if (p.paymentId() == null || p.paymentId().isBlank()
                || p.customerId() == null
                || p.customerId().isBlank()
                || p.status() == null
                || p.amountUsd() == null
                || p.amountUsd().scale() != 2
                || p.amountUsd().signum() < 0) {
            throw new IllegalArgumentException("INVALID_PAYMENT");
        }
    }

    static final class Accumulator {
        private final Map<String, Stats> totals = new HashMap<>();
        private int read;
        private int eligible;
        private int skipped;
        private int lookedUp;

        void onSource(Payment p) {
            read = Math.addExact(read, 1);
            if (p.status() == Status.PAID) {
                eligible = Math.addExact(eligible, 1);
            } else {
                skipped = Math.addExact(skipped, 1);
            }
        }

        void accept(Enriched result) {
            if (!"GOLD".equals(result.tier())
                    && !"SILVER".equals(result.tier())) {
                throw new IllegalStateException("INVALID_TIER");
            }
            lookedUp = Math.addExact(lookedUp, 1);
            totals.merge(
                result.tier(),
                new Stats(result.payment().amountUsd(), 1L),
                Stats::plus
            );
        }

        Summary snapshot() {
            return new Summary(
                read, eligible, skipped, lookedUp,
                Map.copyOf(totals)
            );
        }
    }

    static void consume(
            Future<Enriched> future, Accumulator accumulator)
            throws Exception {
        if (future == null) {
            // Wait timeout for task completion; does not abort real HTTP.
            throw new TimeoutException("COMPLETION_WAIT_EXPIRED");
        }
        accumulator.accept(future.get());
    }

    static Summary protectedBatch(
            List<Payment> source, FakeDependency dependency)
            throws Exception {
        TokenBucket limiter = new TokenBucket(2, 10.0);
        ThreadPoolExecutor pool = new ThreadPoolExecutor(
            2, 2, 0L, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(2),
            new ThreadPoolExecutor.AbortPolicy()
        );
        ExecutorCompletionService<Enriched> completed =
            new ExecutorCompletionService<>(pool);
        Accumulator accumulator = new Accumulator();
        int inFlight = 0;
        final int maxInFlight = 4;

        try {
            for (Payment p : source) {
                validate(p); // Validates PENDING too.
                accumulator.onSource(p);
                if (p.status() != Status.PAID) {
                    continue;
                }

                // Pause admission if maxInFlight tasks already exist.
                if (inFlight == maxInFlight) {
                    consume(completed.poll(3, TimeUnit.SECONDS),
                        accumulator);
                    inFlight--;
                }

                // Throttle at coordinator; never hold workers waiting for tokens.
                limiter.acquire();
                completed.submit(
                    () -> new Enriched(
                        p, dependency.lookup(p.customerId())
                    )
                );
                inFlight++;
            }

            while (inFlight > 0) {
                consume(completed.poll(3, TimeUnit.SECONDS),
                    accumulator);
                inFlight--;
            }
            return accumulator.snapshot();
        } finally {
            // Request interruption of remaining tasks on error;
            // production also needs deadlines and awaitTermination.
            pool.shutdownNow();
        }
    }

    // Simple oracle: no pool, token bucket, or fake I/O.
    static Summary reference(List<Payment> source) {
        Accumulator accumulator = new Accumulator();
        for (Payment p : source) {
            validate(p);
            accumulator.onSource(p);
            if (p.status() != Status.PAID) {
                continue;
            }
            String tier = switch (p.customerId()) {
                case "c-01", "c-03" -> "GOLD";
                case "c-02" -> "SILVER";
                default -> throw new IllegalArgumentException(
                    "UNKNOWN_CUSTOMER");
            };
            accumulator.accept(new Enriched(p, tier));
        }
        return accumulator.snapshot();
    }

    static Payment p(
            String id, String customer, Status status, String amount) {
        return new Payment(
            id, customer, status, new BigDecimal(amount)
        );
    }

    public static void main(String[] args) throws Exception {
        List<Payment> payments = List.of(
            p("p-01", "c-01", Status.PAID, "10.00"),
            p("p-02", "c-02", Status.PAID, "20.00"),
            p("p-03", "c-01", Status.PENDING, "900.00"),
            p("p-04", "c-03", Status.PAID, "30.00"),
            p("p-05", "c-01", Status.PAID, "15.00"),
            p("p-06", "c-02", Status.PAID, "25.00"),
            p("p-07", "c-03", Status.PAID, "5.00"),
            p("p-08", "c-01", Status.PAID, "5.00")
        );

        FakeDependency dependency = new FakeDependency();
        Summary actual = protectedBatch(payments, dependency);
        Summary expected = reference(payments);

        if (!actual.equals(expected)
                || actual.read() != 8
                || actual.eligible() != 7
                || actual.skipped() != 1
                || actual.lookedUp() != 7
                || dependency.peakActive() > 2
                || !new Stats(new BigDecimal("65.00"), 5L)
                    .equals(actual.byTier().get("GOLD"))
                || !new Stats(new BigDecimal("45.00"), 2L)
                    .equals(actual.byTier().get("SILVER"))) {
            throw new AssertionError("RECONCILIATION_FAILED");
        }

        System.out.println("Read=" + actual.read()
            + " Eligible=" + actual.eligible()
            + " Skipped=" + actual.skipped()
            + " Lookups=" + actual.lookedUp());
        new TreeMap<>(actual.byTier()).forEach((tier, stats) ->
            System.out.println(
                tier + " sum=" + stats.sum().toPlainString()
                + " count=" + stats.count()
            )
        );
        System.out.println(
            "Peak dependency concurrency <= 2: "
            + (dependency.peakActive() <= 2));
        System.out.println("Reconciled=true");
    }
}
```

Expected business output (without asserting fixed runtime):

```text
Read=8 Eligible=7 Skipped=1 Lookups=7
GOLD sum=65.00 count=5
SILVER sum=45.00 count=2
Peak dependency concurrency <= 2: true
Reconciled=true
```

## 12. Correctly Interpreting What the Java Example Guarantees

1. `TokenBucket.acquire()` grants tokens on the **coordinator thread**. It may block the coordinator until a token refills, without tying up either worker while waiting.
2. `ThreadPoolExecutor` permits at most **2 running tasks** and **2 queued tasks**; `maxInFlight=4` avoids unbounded queue submissions. `ExecutorCompletionService` drains results in **completion order**.
3. `FakeDependency.peakActive()` records live concurrency at the mock service; the final check proves **in this run** it never exceeded 2. The rate limiter obeys its coded algorithm, though the program does not verify every real-world rolling quota window.
4. `PENDING` is validated without firing lookups. `Read=8`, `Eligible=7`, `Skipped=1`, and `Lookups=7`; final groups sum to `5+2=7` payments.
5. `BigDecimal` keeps exact scale-2 amounts; `Map.copyOf`, `record`s, and updating `Accumulator` solely on the coordinator avoid shared mutable aggregation races.
6. Completion order does not affect tier `SUM/COUNT`; if downstream needs source-ordered output, attach `sourceOrdinal` or business-ordered `paymentId` and add a reorder step.
7. If `poll(timeout)` expires or `Future.get()` throws, no `Summary` returns. Partial sums reside only in RAM with no sink publish; `shutdownNow()` **does not guarantee background I/O stops instantly**.
8. `reference()` computes results independent of execution scheduling; assertions also check explicit sums `65.00` and `45.00`, catching errors even if both paths shared a subtle bug.

### Intentional Limitations

- The demo dependency is **simulated** without `429`, `503`, circuit breakers, caches, or retries — covered in later sections.
- `TokenBucket` lives in **one JVM/instance**. Multiple nodes running this code get independent buckets and **do not** enforce a shared cluster quota.
- Using `System.nanoTime()` avoids wall-clock jumps during refills. This illustrative token bucket is not a production library with full fairness, non-blocking scheduling, dynamic config, or cluster coordination.
- `poll(3, TimeUnit.SECONDS)` is the coordinator's **wait deadline for one completed task**, not a per-request timeout. Real HTTP/DB calls need per-call connect/request/query timeouts and deadlines.
- The program assumes payments are already deduplicated by contract key, reference data is properly versioned, and no `UPSERT/DELETE` mutations occur mid-run. Otherwise, add matching stages.
- Never treat an 8-transaction simulated-latency demo as a production quota or performance benchmark.

## 13. Timeouts and Retries: Avoid Triggering a Second Traffic Storm

Timeouts need **layered budgets**:

| Level | Meaning |
|---|---|
| Connection timeout | Time limit to establish a connection |
| Request/read timeout | Time limit awaiting a response on one call |
| Per-attempt deadline | Max time a single attempt may consume |
| Overall operation deadline | Total time across all attempts, backoff, and processing |
| Job/window deadline | When a batch/window is too late and must fail/compensate |

Never configure three retries of 30 seconds each inside a stage that only has a 10-second total deadline without budgeting.

### Classify Errors Before Retrying

| Result | Retry? | Reason |
|---|---|---|
| `200` and valid payload | No | Processed successfully |
| `404` customer missing | Usually no, per lookup contract | Classify missing reference; differs from timeout |
| `400` invalid request | Never with same payload | Must fix data/schema |
| `401/403` | Never endlessly | Fix auth/permissions/config |
| `408` or network timeout | Possibly, if safe and within budget | Server commit status may be unknown |
| `429` | Possibly after `Retry-After`, throttled | Do not burst immediately |
| `500/502/503/504` | Possibly per policy, quota, and health | Downstream may be overloaded |
| Invalid response schema | Usually fail/quarantine instead of retrying | Repeating same call rarely fixes schema |

For side-effecting operations like writing payments, **retries can re-execute the action**. Use idempotency keys or guaranteed API semantics; never assume every HTTP call is safe to repeat without a contract.

### Exponential Backoff With Jitter

Outline delay between retries:

\[
\mathrm{cap}_n=\min(\mathrm{maxDelay},
\mathrm{baseDelay}\times 2^n)
\]

and pick a random delay in `[0, cap_n]` (*full jitter*) so workers don't retry at the exact same instant.

For instance, `baseDelay=100 ms`, `maxDelay=2 s`, max 3 retries after the initial attempt. These are **illustrative parameters**; enforce attempt caps, overall deadlines, `Retry-After`, and rate limits on every attempt.

**Never stack unbounded multi-layer retries.** If the HTTP client retries 3×, a wrapper retries 3×, and the workflow retries 3×, physical calls multiply sharply. Assign retry budget ownership to one layer and propagate remaining deadlines.

## 14. Circuit Breakers: Stop Calling Failing Dependencies

Circuit breakers typically have three states:

```mermaid
flowchart LR
    C["CLOSED: allow requests through"] -->|Errors/timeouts exceed window threshold| O["OPEN: fail-fast"]
    O -->|Cooldown expires| H["HALF-OPEN: probe with few requests"]
    H -->|Probes meet recovery criteria| C
    H -->|Probes fail again| O
```

- **Closed:** requests pass normally while measuring errors/latency.
- **Open:** skips dependency calls to shed load fast. The pipeline records unprocessed status and applies backpressure, deferred retries, or contracted failures.
- **Half-open:** permits only a few probe requests; recovers gradually if healthy, or trips back to open.

**Circuit breakers do not replace rate limiters.** Rate limiters enforce quotas even when APIs are healthy; breakers react to error/latency evidence of dependency failure. Bulkheads bound simultaneously occupied resources.

### Never Use Breakers to Fake Missing Data

When open, never assign `tier="UNKNOWN"` to payments and publish normal reports if `tier` is a mandatory grouping key. Instead, hold unfinished work, emit clear errors, or publish a `PARTIAL` report **only when** users and downstream explicitly accept partial status.

Misconfigured breakers can flap open/closed rapidly. Track sample sizes, error ratios, p95/p99, cooldowns, and separate valid `404`s from service failures.

## 15. Prioritizing Combined Safeguards

Practical decision table:

| Symptom | Preferred Safeguards | What Not to Do |
|---|---|---|
| Repeated lookups for same customer | Distinct keys, batching/cache/snapshot | Raising concurrency to re-query the same key |
| API enforces requests/sec quota | Rate limiter, cluster-wide if needed | Lowering workers without measuring request rate |
| Slow API, long-held connections | Bulkhead, per-call timeout, bounded in-flight | Queuing unbounded tasks |
| Ingest outpaces downstream | Upstream backpressure, bounded durable queue | Holding infinite payloads/futures on heap |
| Frequent `429` responses | Honor `Retry-After`, slow down, backoff/jitter | Retrying all calls immediately |
| Spiking `503`s / timeouts | Circuit breaker, retry caps, watch downstream | Adding more threads |
| One tenant generates most load | Per-tenant quotas/fairness, isolation | Letting that tenant hog all permits |
| Outputs missing on rejection | Fail/replay/quarantine with reconciliation | Silently dropping transactions |
| Workers burst in sync | Global/shared quotas, token slicing, jitter | Letting each node claim full cluster quota |

**First optimization rule:** eliminate **unnecessary** requests and throttle at the source before tuning concurrency. Sometimes a clean client with backpressure, timeouts, and scoped error handling doesn't even need a circuit breaker.

## 16. Finite Batches: Slowing Down Without Losing Results

In batches, split sources into chunks and process incrementally:

```text
Source snapshot → bounded chunk reader → validate/filter/dedup
                → batch lookup or rate-limited enrichment
                → partial SUM/COUNT
                → merge
                → reconciliation
                → publish versioned result
```

When dependencies overload, the coordinator **stops fetching new chunks**, waits for slots, or fails the job. Finished work can stage under `(jobId,chunkId,attemptId)`, publishing the final report only once every mandatory chunk finishes and merges **exactly once**.

### Retrying Does Not Create New Revenue

Suppose chunk `C-07` completed lookups and computed partial `sum=100,count=2`, then the worker dies before checkpointing. Retrying that chunk produces the same partial. If the sink runs `UPDATE total = total + 100` for **both attempts**, reports double-count.

Use:

- Stable `chunkId` tied to snapshot and source range.
- Unique `attemptId` per execution attempt.
- Staging or manifests so the coordinator selects **one** valid attempt per chunk.
- Transactions or idempotent upserts when publishing absolute totals.
- Reconciliation of `recordsRead/valid/rejected/duplicates` and `sum(groupCount)` prior to publish.

Adding batch workers also scales dependency traffic. Tune `workerCount` and API quotas **together**; never optimize local stages into crashing a remote dependency.

## 17. Streaming: Backpressure, Windows, and Late Data

For unbounded streams, overload doesn't merely lengthen a job — it causes **continuously growing lag**. When lookups slow down:

- Events keep reading from brokers without finishing enrichment; in-flight state swells.
- Checkpoints hold large pending requests/state; recovery slows down.
- Watermarks and window triggers can stall depending on engine async I/O handling.
- Events with older `eventTime` finish enriching late; apply late-event policies rather than bucketing by **completion time**.

### Time-Window Example

A payment with `eventTime=10:04` belongs to tumbling window `[10:00,10:05)`. The customer service replies at 10:08. **Under event-time reporting**, the payment still belongs to the old window. Decide:

1. May events finishing enrichment after window emission update it?
2. If late updates are allowed, does the sink receive `UPSERT`s/retractions or append rows?
3. If the window is closed, is there a side output, backfill, or correction?
4. Are pending async requests and source offsets checkpointed consistently?

Backpressure slows source reads and raises lag, yet **that is an observable state**, unlike silent drops. Allowed lateness, state TTLs, and latency budgets must come from the data contract.

### Queues and State Must Stay Bounded

A keyed stream may hold large `(customerId,windowStart)` state plus pending lookups per key. Bound queues/in-flight work, use TTL caches, checkpoints, disk-backed state where appropriate, and track per-partition lag. For ordered per-key CDC streams, never parallelize revisions and apply completion-order `last-write-wins`.

## 18. Distributed: Service Quotas Are Shared Resources

If a dependency allows **100 requests/second total**, a 20-worker cluster where each worker sets a local `10 requests/second` token bucket can emit **200 requests/second**, breaching the global quota even though every bucket works properly.

Quota-management options:

| Approach | Pros | Challenges |
|---|---|---|
| Static quota split per worker | Simple, low coordinator dependency | Idle workers waste quota; rescaling needs reallocation |
| Distributed / shared rate limiter | Enforces global cluster quota | Synchronization, latency, token-store faults, availability |
| Coordinator token leasing | Allocates tokens by group demand | Needs TTL/lease/reclaim and dead-node handling |
| Per-tenant/priority quota slicing | Stops big tenants crowding small ones | Fairness, starvation, SLA changes |
| Central admission proxy/gateway | Centralized policy control | Gateway can become bottleneck / single point of failure |

**Never assume node clocks are perfectly synchronized** for real-time rate limiting. Distributed leases/tokens require defined validity windows and handling potential double-issuance during network faults.

### Avoiding Synchronized Retry Herds

If all 20 workers hit 503 and retry exactly 1 second later, the dependency suffers an even bigger second wave. Jitter, retry budgets, and shared quotas spread peaks. Count retries inside rate-limited traffic rather than exempting them.

### Layering Limits Across Tiers

A multi-node pipeline can enforce:

```text
Per-instance worker/queue budget
        ↓
Per-dependency concurrency budget
        ↓
Global quota across cluster
        ↓
Remote dependency
```

Each tier guards a distinct bottleneck and should be monitored under consistent endpoint/tenant/job tags.

## 19. Preserving Correctness Under Overload

**Load regulation must never silently alter the dataset.** For revenue enrichment, specify:

- **Input grain:** each current payment or each immutable event?
- **Lookup grain:** one call per payment, per customer, or batched multi-customer?
- **Filter rule:** `PAID` only or additional business predicates?
- **Reference version:** current profile or tier at event time?
- **Final output:** totals by `customerTier` and day, or an intermediate table?
- **Failure policy:** fail batch, quarantine, side output, explicitly labeled partial report, or durable retry?

### Reconciliation Equations

If every input payment validates and classifies exclusively:

\[
\mathrm{recordsRead}
=\mathrm{recordsAccepted}+\mathrm{recordsRejected}.
\]

If accepted records deduplicate completely:

\[
\mathrm{recordsAccepted}
=\mathrm{recordsUnique}+\mathrm{recordsDuplicate}.
\]

If only `PAID` payments enrich:

\[
\mathrm{recordsUnique}
=\mathrm{recordsPaid}+\mathrm{recordsOther}.
\]

Where each `PAID` payment enters exactly one group:

\[
\sum_k\mathrm{groupCount}[k]
=\mathrm{recordsPaid}.
\]

**Request counts need not equal payment counts.** Caching or batching yields `requestsSent < recordsPaid` while outputs stay complete. Instead, verify `paymentsEnriched + paymentsFailed/Deferred` by business state, unfinished records, and each payment's final contribution.

In the Java example:

```text
Read            = 8
Eligible PAID   = 7
Skipped PENDING = 1
Lookups sent    = 7   (no cache/batch)
groupCount      = 5 + 2 = 7
groupSum USD    = 65.00 + 45.00 = 110.00
```

Switching to batching/caching lowers `Lookups sent`, yet `groupCount=7` and `groupSum=110.00` must hold identically for the same snapshot and enrichment contract.

### Distinguish “Read From Source” From “Result Committed”

An event read yet awaiting a token **must not** be ACKed/checkpointed in a way that prevents source replay unless safely persisted in another durable queue/state. This boundary separates load regulation from losing data during crashes.

## 20. System Observability and Overload Indicators

| Metric | What It Reveals |
|---|---|
| `sourceRecordsPerSecond` / `sourceLag` | Gap between arrival rate and processing capacity |
| `dependencyRequestsPerSecond` | Quota breaches or sudden call spikes |
| `dependencyInFlight` / `connectionActive` | Active occupied slots |
| `rateTokensAvailable` / `rateWaitMs` | How much time rate limiting blocks progress |
| `queueDepth` / `queuedBytes` / `inFlightTasks` | Heap/queue growth risks |
| `queueWaitP95` / `requestLatencyP95/P99` | Whether delays stem from queuing vs. downstream |
| `429Count` / `503Count` / `timeoutCount` | Dependency rejections or degradation |
| `retryAttempts` / `retryBudgetUsed` | Whether retries amplify load |
| `circuitState` / `openDuration` / `halfOpenProbes` | Whether breakers stay open or flap |
| `cacheHitRate` / `batchSize` / `lookupKeysUnique` | Whether optimizations truly cut requests |
| `enrichmentPending` / `quarantineCount` | Unenriched records missing from aggregations |
| `recordsInput` / `sumGroupCount` / `mismatchCount` | Output completeness |
| `sinkCommitFailures` / `checkpointAge` | Data loss or post-restart duplication risk |
| `dependencyQuotaGlobal` / `quotaPerTenant` | Whether one node/tenant breaches global budgets |

### Signals Requiring Action

**Queues grow and downstream latency rises:** throttle admission; do not blindly raise concurrency.

**High rate wait while downstream sits idle:** check if quotas are overly conservative or batching/caching can improve; never raise quotas past agreements.

**429s climb alongside retries:** likely a retry storm; slow down, cap retries, and honor dependency responses.

**Low CPU yet slow job:** likely waiting on tokens, HTTP, or sink; confirm via metrics instead of blaming Java Streams.

**Missing revenue despite “green” job:** inspect whether failed/timed-out paths map to `UNKNOWN` or drop without tracking `enrichmentPending`.

## 21. Test Matrix for Load, Faults, and Correctness

| Test Case | Condition | Expected Outcome |
|---|---|---|
| Zero payments | Empty source | Zero dependency calls, empty report |
| Only `PENDING` | Non-eligible payments | Validated, zero lookup calls |
| Large burst | Many `PAID` arriving together | Stays within configured rate/burst and in-flight caps |
| Slow dependency | Latency jumps from 100 ms to seconds | Concurrency stays bounded, upstream gets backpressure |
| Queue full | No free slots | Waits/fails/defers per policy, no unbounded RAM |
| Request timeout | No response before deadline | Classified failure, no fake success published |
| `429 Retry-After` | Temporary API rejection | Waits and retries within budget through limiter |
| Continuous `503` | Dependency unavailable | Breaker opens per policy with recovery probes |
| Valid `404` | Customer not found | Does not retry endlessly or invent tiers |
| Concurrent misses on same key | 100 payments for same customer | Single-flight/batching avoids 100 redundant lookups |
| Customer tier changes | Old cache vs. new snapshot | Follows rule version/as-of, invalidates/backfills |
| Retry after checkpoint failure | Same chunk re-delivered | Sink sums/counts never double |
| Multi-node shared quota | Per-node token buckets | Cluster total remains within global quota |
| Heavy tenant | Skewed tenant traffic | Does not starve other tenants past SLAs |
| Token/permit expiry | Zero available capacity | Doesn't stall workers forever or breach quotas |
| Request cancellation | Caller timeout or canceled task | Never assumes remote side effects stopped |
| Late events | Enrich finishes after window end | Bucketed by event time and late policy |
| Out-of-order completion | Mixed fast/slow calls | Accurate aggregates; required order restored |
| Malformed data | Null amount/tier or wrong scale | Rejected/quarantined; never coerced to 0 |
| Vary workers/maxInFlight | 1, 2, 4 workers and configs | Identical business results on same snapshot |
| Compare baseline | Unthrottled vs. throttled runs | Identical group keys, SUM/COUNT, and coverage |

### Deterministic Token Bucket Testing

To test burst/rate rules without `Thread.sleep` or scheduler flakiness, inject a **fake clock** and verify token grants at simulated timestamps:

```text
B = 2 tokens; r = 10 tokens/second
t =   0 ms: request A → takes token 1
t =   0 ms: request B → takes token 2
t =   0 ms: request C → no token available
t = 100 ms: request C → acquires 1 token
t = 200 ms: request D → acquires 1 token
```

Real-clock runs suffer timing jitter; never write CI assertions like “must finish in exactly 100 ms”. Assert **quota/burst invariants**, peak in-flight counts, completeness, and recovery across varied execution orders.

## 22. Design Process for Protecting Dependencies

1. **Pin business rules:** which records need enrichment, which skip, and which outputs forbid missing data.
2. **Audit the dependency:** per-second/window quotas, bursts, concurrency, timeouts, payload limits, per-tenant/endpoint limits, and overload behavior.
3. **Profile workloads:** peak arrivals, p95/p99 latency, duplicate lookup rates, cache hit ratios, batchability, errors, and lateness sensitivity.
4. **Cut unnecessary calls:** validate, filter, dedup, and use versioned caches/batches/snapshots.
5. **Design admission:** rate limits, bulkheads, bounded in-flight/queues, byte caps, and pre-resource timeouts.
6. **Throttle upstream:** apply backpressure or bounded durable queues; never hoard unbounded sources on heap.
7. **Design failure policies:** error classification, retry budgets, jitter, breakers, fail-fast, and side outputs; never fabricate missing profiles.
8. **Design checkpoints/commits:** preserve ownership of incomplete work, retry idempotency, and conditional output publishing.
9. **Account for cluster scale:** global quotas, tenant fairness, hot keys, per-node bounds, and node restarts.
10. **Verify and observe:** compare against baselines by keys, counts, pending/errors; validate bursts, timeouts, restarts, and metrics pre-launch.

A complete design answers: **“When 10,000 payments arrive at once, who gets to call the service, how many wait, when does the source slow down, where do records go if the dependency fails, and how do we prove the report isn't missing money?”**

## 23. Practice Exercises

**Exercise 1 — Distinguishing Three Limits.** A service allows 50 requests/second and 8 concurrent connections; the pipeline holds 20 in-flight tasks. Explain why one limiter cannot replace all three, then propose an admission order and key metrics.

**Exercise 2 — Burst Simulation.** With token bucket `B=3` and `r=5 tokens/second`, 6 requests arrive together when full. Identify how many admit immediately and the earliest times the remaining three admit with no other traffic. Contrast with a 5 req/s fixed-window limiter.

**Exercise 3 — Java 17.** Run `ProtectDownstreamExample` with 2, 4, and 8 workers, adjusting queue/in-flight bounds accordingly. Keep the same rate limit, compare `Summary` to `reference`, and inspect peak active calls. Add a high-latency mock request to observe rate vs. concurrency behavior.

**Exercise 4 — Backpressure.** Source generates 400 requests/s while dependency sustains 100 requests/s. Compute unregulated backlog growth rate, propose max queue/in-flight limits, and design source pause mechanics. Explain why `Thread.sleep` inside workers fails to protect upstream queues.

**Exercise 5 — Retry Storm.** A 20-worker cluster hits `503` simultaneously, each retrying three times immediately. Analyze amplification risk, then design exponential backoff + jitter, retry budgets, and shared limiters. How should `Retry-After` integrate?

**Exercise 6 — Caching and Correctness.** 100,000 payments cover 2,000 customers, yet customer tiers can change daily. Design cache/batch lookups to cut calls while accurately reporting **tier at `eventTime`**; list cache key fields and snapshot/as-of join rules.

**Exercise 7 — Circuit Breaker.** Design closed/open/half-open transitions for a profile service failing for 2 minutes. While open, how are new payments routed for **zero loss**? Upon recovery, how do you avoid dumping the entire backlog at once?

**Exercise 8 — Streaming Windows.** An event has event time 10:04, yet the enrichment API replies at 10:08. Identify its 5-minute tumbling window and propose watermarks/allowed lateness, side outputs, and post-emission upserts/retractions.

**Exercise 9 — Cluster-Wide Quotas.** An API permits 100 requests/s globally across 10 nodes each running a 20 requests/s local limiter. Prove how this exceeds quota and propose two fixes: static splitting vs. distributed limiting. Analyze trade-offs when nodes sit idle or lose connectivity.

**Exercise 10 — Reconciliation Under Overload.** A batch reads 10,000 rows: 200 bad schemas, 300 duplicates, 1,000 `PENDING`, and the rest `PAID`. Among `PAID`, 100 await enrichment after a `429` wave. Write reconciliation equations across validation/dedup/filter/enrich and explain why the report cannot publish as “complete” while 100 payments lack tiers.

### Key Takeaways

**Protecting dependent services from load spikes requires coordinating call rates, active concurrency, and pending queues.** Rate limiters guard quotas; bulkheads contain slow calls; bounded queues and backpressure stop infinite backlogs; timeouts, jittered retries, and circuit breakers handle degradation. Eliminating calls via filtering, dedup, batching, and caching stays safe only when respecting data contracts. In `DATA_PROCESSING`, load regulation is correct only when zero records are lost, retries never double contributions, and batch, streaming, or distributed outputs still reconcile with the source of truth.
