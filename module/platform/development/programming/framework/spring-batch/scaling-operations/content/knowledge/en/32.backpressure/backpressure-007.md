# Adaptive Concurrency

## 1. From Static Worker Counts to Adaptive Load Control

In the **Backpressure** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, we learn how to scale Spring Batch for large data workloads using **multi-threaded steps, parallel steps, partitioning, and distributed processing models**, while measuring bottlenecks, ensuring thread safety, preserving retry/restart semantics, and running jobs within real resource limits.

A common scaling choice is hardcoding `threadPoolSize=32` or 32 worker JVMs. That works when component capacity stays constant. In production, however, the throughput of databases, HTTP APIs, object storage, and brokers varies by time of day, interactive user traffic, network incidents, or query volume. **The optimal worker count at 2:00 AM can cause congestion at 9:00 AM.**

**Adaptive concurrency** is a mechanism that adjusts **the number of operations allowed to execute simultaneously** based on system health signals: latency, timeouts, errors, queues, connection usage, throughput, and downstream saturation. When headroom exists, the controller increases concurrency in a controlled manner; when overload signals appear, it lowers the number of newly started operations.

Example job normalizing 8 million invoices:

```text
                             ┌──────────────────────┐
Spring Batch manager         │  Adaptive controller │
  40 logical partitions ─────┤  target permits:  12  │
                             └──────────┬───────────┘
                                        │ permit
            ┌───────────────────────────┼─────────────────────┐
            ▼                           ▼                     ▼
       Worker JVM A                 Worker JVM B          Worker JVM C
       4 HTTP calls                 4 HTTP calls          4 HTTP calls
            └───────────────────────────┼─────────────────────┘
                                        ▼
                                Risk-scoring API
                       quota 300 RPS; varying latency
```

These numbers are illustrative. **40 partitions does not mean 40 running HTTP calls**, and 12 permits **does not mean 12 requests/second**. Those are two limits measured in different units.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **concurrency**, **throughput**, **rate limit**, **queue length**, **latency**, and **backpressure**.
2. Explain why adding workers can reduce throughput once a downstream resource saturates.
3. Identify useful control signals: P50/P95 latency, queue wait, timeouts, 429/503s, DB pools, and useful throughput.
4. Design bounded control algorithms such as **AIMD** or gradient-based adaptive limiters.
5. Understand the roles of baseline latency, smoothing, hysteresis, cooldown, min/max bounds, sample size, and startup ramp-up.
6. Implement a **bounded permit gate** in Java 17 without unbounded queues or aborting already-active permits.
7. Integrate the controller with Spring Batch 5.x without assuming `gridSize` can be mutated mid-run to repartition.
8. Distinguish local limiters from **shared quotas across multiple worker JVMs**.
9. Coordinate retry/backoff, circuit breakers, transaction boundaries, idempotency, and checkpoints.
10. Test downstream degradation, redelivery, zombie workers, oscillating load, and recovery.

> **Core principle:** Adjust **newly permitted concurrency** instead of arbitrarily cancelling chunks mid-commit. When lowering the limit from 20 to 8, the 20 already-running requests can finish; the controller simply **stops granting new permits** until in-flight drops below 8.

## 2. Five Quantities Commonly Confused

| Quantity | Unit | Meaning | What Cannot Be Inferred |
| --- | --- | --- | --- |
| **Concurrency** | in-flight requests/tasks | Operations currently executing, including I/O waits | Not requests/second |
| **Throughput** | items/s, useful commits/s | Work actually completing | Does not prove all business effects are complete/correct |
| **Rate** | requests/s | Frequency of initiating requests to downstream | Does not show how many requests remain unfinished |
| **Latency** | ms/request, P95/P99 | Time to finish one operation | Does not pinpoint the cause: CPU, queue, or network? |
| **Queue/backlog** | items or seconds of age | Unserved pending work | Not a direct measure of execution capacity |

An 8-permit semaphore can generate 800 RPS if each request takes 10 ms and nothing else bottlenecks. Conversely, if each request takes 5 seconds, 8 permits support an average steady-state throughput of roughly 1.6 requests/s without failures.

### 2.1. Concurrency Limit Differs from Rate Limiting

```mermaid
flowchart LR
    IN["Work ready"] --> R["Rate limiter<br/>max request starts/s"]
    R --> C["Concurrency limiter<br/>max in-flight"]
    C --> API[("Downstream service")]
    API --> DONE["Completion / metrics"]
    DONE --> CTRL["Adaptive controller"]
    CTRL --> C
```

- **Rate limiters** such as token buckets cap how many requests **start** per unit time, optionally allowing bursts per policy.
- **Concurrency limiters** cap how many operations remain **unfinished** at once.
- **Adaptive controllers** adjust limits from measured feedback rather than substituting one mechanism for the other.
- **Backpressure** ensures the source slows or pauses generating/dispatching work when downstream falls behind; a limiter that merely rejects requests while upstream retries immediately can still trigger storms.

### 2.2. A Thread Pool Is Not System-Wide Concurrency

In local partitioning, a `TaskExecutor` capped at 8 threads only bounds execution within **one JVM**. Across 12 worker JVMs, total concurrency can reach nearly 96 tasks, not counting async HTTP calls each task may spawn. In remote chunking, outstanding messages and consumer threads are two different measurements. To enforce a cluster-wide concurrency budget, account for **every JVM, async client, broker prefetch, retry attempt, and ownership**.

## 3. Little's Law: Why Rising Latency Causes Requests to Pile Up

In a relatively steady-state system, Little's Law states:

\[
L = \lambda W,
\]

where:

- \(L\) is the average number of requests in the system (waiting and/or in service depending on the measurement boundary).
- \(\lambda\) is the average completion/arrival rate in requests/s.
- \(W\) is the average residence time within that same boundary, in seconds.

For example, an API handling roughly 100 requests/s with a mean service latency of 0.2 s has a mean in-flight count within that boundary of around 20 requests. If latency rises to 0.8 s while trying to maintain 100 requests/s, theoretical mean in-flight becomes roughly 80.

**Do not mechanically assume that a fourfold latency increase means you should quadruple concurrency.** If latency rose because the API saturated, adding in-flight requests only lengthens queues and pushes latency higher still.

### 3.1. Throughput Curve vs. Concurrency

```text
Throughput
  ^
  |                     __________
  |                  __/          \___  <- rising contention/timeouts
  |              ___/
  |          ___/
  |      ___/
  |  ___/
  +--------------------------------------------------> Concurrency
     too few       near optimal zone           too many
```

This is a conceptual illustration, not a universal curve for every system. Some workloads plateau; others drop sharply due to locks, context switching, GC, network retries, pool exhaustion, or database deadlocks.

**Goal of adaptive concurrency:** Find an operating region with **strong useful throughput, acceptable latency/timeouts, and sufficient downstream headroom**, without necessarily driving CPU or connection pools to 100%.

### 3.2. Why Watching CPU Alone Is Insufficient

An HTTP service can sit at 15% CPU while still overloaded by a 100%-full database pool, connection timeouts, or upstream API rate limits. A batch job can hit 95% CPU doing parallel parsing while the API is completely healthy. Controllers should therefore observe **the actual bottleneck** rather than letting a single worker CPU metric dictate everything.

## 4. Pick the Right Control Boundary Before Writing Algorithms

A Spring Batch job can have multiple layers:

```mermaid
flowchart TD
    MAN["Manager Job / PartitionStep"]
    MAN --> QUEUE["Pending partitions / chunks"]
    QUEUE --> EX["TaskExecutor or message broker"]
    EX --> WS["Worker StepExecution"]
    WS --> READ["Reader"]
    READ --> PROC["Processor calling HTTP"]
    PROC --> WRITE["Writer writing JDBC"]
    WRITE --> DB[("Database")]
    PROC --> API[("External HTTP API")]
```

You may want to control:

1. **Active partition count:** running worker `StepExecution`s.
2. **Active chunk count:** concurrent chunk transactions.
3. **Concurrent HTTP calls:** unfinished requests to a downstream.
4. **Concurrent JDBC operations:** operations holding connection/database resources.
5. **Outstanding remote messages:** dispatched `ChunkRequest`/`StepExecutionRequest`s without final outcomes.

These boundaries **are not equivalent**. One partition worker might issue one sequential HTTP request or fan out 10 async calls. If a risky API is the bottleneck, **controlling HTTP concurrency at the API client boundary** is usually far more surgical than throttling all workers/partitions indiscriminately.

### 4.1. Scope Selection Rules

| Observed Bottleneck | Appropriate Gate | Why |
| --- | --- | --- |
| Slow HTTP API, DB healthy | Concurrent calls to that HTTP service | Avoids over-throttling independent parsing/DB work |
| DB pool exhausted, high lock contention | Concurrent DB writes/chunks | Protects database transactions |
| Manager sends chunks faster than workers process | Outstanding chunk cap + broker prefetch | Backpressure before queues/brokers bloat |
| Too many active partitions | Dispatch/`PartitionHandler` capacity | Cuts coordination overhead and resource contention |
| Single output file | Single ordered final writer | Enforces ordering and ownership, not just load |
| One "hot key" account | Per-key serialization/sequence guard | Adding workers does not make causal events independent |

### 4.2. Place the Gate Before or Inside the Transaction?

**Ideally:** acquire permits **before opening long transactions or creating expensive work**. If `ItemProcessor` runs inside a chunk transaction and waits 20 seconds for a permit, the worker can hold a DB connection and locks while waiting, turning the DB itself into a new bottleneck.

When restructuring is not immediately possible, a gate inside the processor should be **non-blocking or use a very short bounded wait**, surfacing capacity unavailability to a bounded retry policy. Yet retrying inside a chunk transaction can still prolong transaction lifetime; benchmark and consider splitting enrichment into a staging step or gating dispatch from the manager.

## 5. Which Signals Are Worth Using for Adaptation?

Adaptive control relies on downstream feedback, yet every metric has traps.

| Signal | When Spiking Abnormally | Caveat |
| --- | --- | --- |
| HTTP P50/P95 latency | Queueing/service time may be rising | Small samples are noisy; separate by endpoint/operation |
| Connection/pool acquisition wait | Pool near exhaustion | Do not confuse internal pool wait with service latency |
| Timeout, 429, 503 rate | Overload/quota/outage | 429 may be a fixed quota not solved by concurrency alone |
| DB lock wait/deadlock | Multiple transactions contending | May be a hot row, not HTTP worker count |
| Worker queue age/backlog | Intake outpaces throughput | Rising queue age may reflect source bursts; pair with useful throughput |
| Useful commits/s | Productive processing rate | Counters can include retries unless keyed by business ID |
| In-flight requests | Permit utilization | High limit with low in-flight means lack of demand/input |
| Error budget consumed | Operational risk level | Tie thresholds to business SLAs |
| JVM heap/GC pauses | Local resource pressure | Does not necessarily mean downstream API saturation |

### 5.1. Baseline Latency and Queueing Delay

A common technique: estimate baseline latency when downstream is unqueued, called `baselineLatency`. During peak load, if observed latency is substantially above baseline, queueing or contention may be occurring:

\[
q_{\text{ratio}} =
\frac{L_{\text{observed}}}{L_{\text{baseline}}}.
\]

For example, baseline P50 is 120 ms and observed P50 climbs to 360 ms, giving a ratio of 3. However, **do not conclude with certainty that queue delay tripled**; the service may be handling heavier requests, network paths may have shifted, caches may be cold, or the request mix may differ.

For meaningful comparisons, group by **operation, tenant tier, payload size, and downstream instance pool**, avoiding a single baseline across lightweight GETs and heavy POSTs.

### 5.2. Baselines Must Be Learned and Updated Carefully

- Capture baselines from a period with sufficient samples, shallow queues, and low error rates.
- Use sliding/min filters or a policy-driven baseline TTL rather than locking in a "magical" minimum from a single cache hit forever.
- When a downstream deploy genuinely adds complexity, an old baseline may be too low, causing the controller to throttle unnecessarily.
- During a downstream outage, **never update the baseline to huge latencies** and treat the degraded state as normal.
- Use consistent histograms or quantiles; never compare a `P50` baseline against an `P99` observation without accounting for it.

### 5.3. Require Enough Samples Before Raising Limits

A window containing only two 50 ms requests does not justify raising the limit from 8 to 64. Enforce `minSamples`, a minimum window duration, stability/hysteresis periods, and a per-step increase cap. Conversely, **spiking timeouts/429s** are a safety signal requiring swift reduction rather than waiting for pretty statistics.

## 6. Components of an Adaptive Control Loop

```mermaid
flowchart LR
    SRC["Work source / Batch"] --> GATE["Bounded permit gate"]
    GATE -->|"Granted"| API[("Downstream")]
    GATE -->|"No permit"| DEF["Backpressure / defer"]
    API --> MET["Latency + errors + useful throughput"]
    MET --> AGG["Metrics window / smoothing"]
    AGG --> POL["Control policy:<br/>AIMD/gradient, min/max"]
    POL --> GATE
    DEF --> SRC
```

This is a **feedback control loop**:

1. **Actuator:** permitted concurrency, e.g., `targetConcurrency=12`.
2. **Plant:** workers, queues, network, and protected downstream.
3. **Sensors:** latency, errors, queue age, in-flight count, useful throughput.
4. **Controller:** decides whether to raise, lower, or hold permits per measurement window.
5. **Safety constraints:** `minConcurrency`, `maxConcurrency`, rate limits, hard capacity caps, timeouts, and circuit breakers.
6. **Work admission:** requests exceeding the limit are **deferred/boundedly queued/controlledly failed**, never retried blindly thousands of times.

A poorly tuned controller **oscillates**: cutting permits when slow, jumping aggressively as soon as latency recovers, saturating again, and dropping again. Therefore designs need **damping** via smoothing, cooldowns, and bounded step-ups.

### 6.1. Invariants

- Never issue more than `maxConcurrency` permits for the protected boundary.
- Never start a new request when `inFlight >= currentLimit`.
- When lowering the limit, **never abort an already-started HTTP request or JDBC transaction** just to reach the new target.
- Always return permits in `finally` / `try-with-resources`, even on exceptions, timeouts, or cancellations.
- Never raise the limit when **demand is absent** or sample count is too small.
- If the controller or sensors fail, fall back to a **safe default** such as a conservative cap or paused admission; never default to unlimited.
- A manual hard cap or downstream quota **always overrides** adaptive recommendations.

## 7. The AIMD Algorithm: Simple and Observable

**AIMD — Additive Increase, Multiplicative Decrease**:

- When measured healthy with active demand: step up slowly, e.g., `limit = limit + 1` after one or more windows.
- On overload: cut proportionally, e.g., `limit = max(minLimit, floor(limit × 0.7))`.
- When signals are ambiguous: **hold steady**; not every window needs a change.

```text
min = 2
max = 32
start = 4

healthy windows   -> 4, 5, 6, 7, 8
overload detected -> floor(8 * 0.7) = 5
stabilize         -> hold 5
healthy again     -> 6, 7 ...
```

### 7.1. Bounded Pseudocode

```text
every controlWindow:
    measure completed attempts, errors, latency, demand, inFlight
    if metrics invalid or sample count too low:
        hold (or decrease conservatively on clear overload)
    else if overload (429/503/timeouts or latency far above baseline):
        target = clamp(floor(target * 0.7), min, max)
        enter cooldown
    else if healthy && demand >= 80% && consecutiveHealthy >= 2
         && cooldown expired:
        target = clamp(target + 1, min, max)
    else:
        hold
    gate.updateLimit(target)
```

No single 80%, 0.7, or 2.0× P95 threshold fits every service. These are **illustrative starting heuristics**; calibrate them to latency SLOs, downstream quotas, tail behavior, and fault-injection results.

### 7.2. Why Multiplicative Decrease and Additive Increase?

During overload, the system must **shed pressure quickly**. Stepping from 32 down to 31 and waiting 10 seconds won't let an API throwing 503s recover. Conversely, upon recovery, jumping straight from 2 back to 32 can trigger a second storm. AIMD implements "cut fast, probe slowly."

### 7.3. Limitations of AIMD

- Sensitive to window lengths and thresholds; too short oscillates, too long reacts sluggishly.
- If latency shifts due to data complexity, it may throttle unnecessarily.
- When demand is low, low throughput does not mean downstream is weak.
- Does not enforce fairness across tenants or endpoints.
- Independent per-JVM controllers can **ramp up together**, pushing cluster totals past quota.
- With multiple bottlenecks, watching HTTP latency alone will not guard against database lock contention.

## 8. Gradient/Vegas-Style Controllers: Estimating Queueing from Latency

Beyond AIMD, some adaptive concurrency limiters use the ratio between **baseline latency and observed latency** to estimate queueing.

Illustrative heuristic:

\[
q_{\text{estimated}} =
C \left(1-\frac{L_{\text{baseline}}}
               {L_{\text{observed}}}\right),
\]

where `C` is target in-flight concurrency. If `C=20`, baseline is 100 ms, and observed is 200 ms, the heuristic estimates roughly 10 requests may be sitting in "queue/congestion."

**This is a simplified model**, not an exact count of queued requests or a mandatory formula from any library. If service time, payload distribution, or clocks shift, the estimate can mislead.

A controller may cut concurrency when `q_estimated` exceeds a threshold and raise it when queueing is minimal while demand persists. Specific implementations vary in EWMA smoothing, percentile/min latency, sampling windows, probes, and gradient step sizes.

### 8.1. Quick Comparison

| Approach | Primary Signal | Pros | Cons |
| --- | --- | --- | --- |
| Fixed limit | Manual configuration | Simple, auditable | Cannot adapt when load or capacity shifts |
| AIMD | Error/latency thresholds | Simple implementation, fast drop on errors | Threshold tuning, prone to oscillation |
| Gradient/Vegas-style | Baseline vs. observed latency | Can detect queueing before errors spike | Noisy baselines; requires careful measurement |
| CPU-based concurrency | CPU/heap/pool utilization | Useful for local resources | Misses complex API/DB dependencies |
| Load shedding + circuit | Health/overload state | Protects during clear outages | Doesn't replace smooth tuning as load varies |

**Never let multiple controllers adjust the same knob without precedence rules.** If AIMD wants to step from 8 to 9 while a circuit breaker is `OPEN`, the circuit breaker must block admission rather than letting real requests slip out.

## 9. Java 17: Non-Blocking Bounded Permit Gate

This section illustrates a **thread-safe, non-blocking** gate issuing one permit per HTTP call. One `AtomicInteger` tracks active requests; another holds the limit. When the target decreases, already-issued permits remain valid until their operations finish.

### 9.1. Gate Implementation

```java
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;

public final class AdaptivePermitGate {
    private final int minLimit;
    private final int maxLimit;
    private final AtomicInteger limit;
    private final AtomicInteger inFlight = new AtomicInteger();

    public AdaptivePermitGate(
            int minimum, int maximum, int initial) {
        if (minimum < 1 || minimum > maximum ||
                initial < minimum || initial > maximum) {
            throw new IllegalArgumentException("invalid permit bounds");
        }
        this.minLimit = minimum;
        this.maxLimit = maximum;
        this.limit = new AtomicInteger(initial);
    }

    // null means no more work can be admitted right now.
    public Permit tryAcquire() {
        while (true) {
            int active = inFlight.get();
            int allowed = limit.get();
            if (active >= allowed) {
                return null;
            }
            if (inFlight.compareAndSet(active, active + 1)) {
                return new Permit(this);
            }
        }
    }

    public void updateLimit(int requested) {
        int bounded = Math.max(
            minLimit, Math.min(maxLimit, requested));
        limit.set(bounded);
        // Never force-cancel already running requests.
    }

    public int currentLimit() {
        return limit.get();
    }

    public int inFlight() {
        return inFlight.get();
    }

    public static final class Permit implements AutoCloseable {
        private final AdaptivePermitGate owner;
        private final AtomicBoolean returned = new AtomicBoolean();

        private Permit(AdaptivePermitGate owner) {
            this.owner = owner;
        }

        @Override
        public void close() {
            if (returned.compareAndSet(false, true)) {
                owner.inFlight.decrementAndGet();
            }
        }
    }
}
```

### 9.2. Why Not Just Dynamically "Set Permits" on a `Semaphore`?

`Semaphore` works nicely when permit counts are static. Dynamically lowering permits without corrupting in-flight accounting requires explicit tracking: `Semaphore.reducePermits` is `protected`, and calling `release(n)` to raise capacity without tracking in-flight work can skew permit counts across rapid updates.

The gate above separates **target limit + inFlight**: when the limit drops from 16 to 8 while 15 requests are running, zero new requests are admitted; once 8 requests finish, `inFlight` drops to 7 and the next request can acquire a permit.

**Known boundary:** Because `limit.get()` and `inFlight.compareAndSet()` are not inside a single critical section, an `updateLimit` running **concurrently** with `tryAcquire` can allow one admission against the previous limit right at the boundary. The gate guarantees zero lost permits and drains down once the new limit takes effect—**not** a hard instantaneous nanosecond cutoff when shrinking. If strict nanosecond invariants are required, use locking/serialization under a matching protocol; never mistake an adaptive target for a security quota.

### 9.3. Using Permits Safely

```java
AdaptivePermitGate.Permit permit = gate.tryAcquire();
if (permit == null) {
    throw new DownstreamCapacityUnavailableException(
        "No HTTP permit available");
}
try (permit) {
    return callRiskService(invoice);
}
```

`DownstreamCapacityUnavailableException` is an application-defined exception, e.g., extending `RuntimeException`. `try-with-resources` returns the permit whether the HTTP call succeeds, times out, or throws.

Never hold a permit until the end of the entire job, or grant a permit before sending a message **without lease/timeout cleanup for orphaned slots**. An in-memory worker gate only governs its live process; distributed permits/leases require TTLs, fencing, and a recovery protocol.

## 10. Java 17: AIMD Controller Over Metrics Windows

Separating **policy** from the actuator allows deterministic unit testing with synthetic windows instead of waiting on real HTTP calls. Metrics infrastructure (Micrometer, custom recorders, broker consumer telemetry...) invokes `onWindow` periodically rather than embedding hard-to-test polling inside every `ItemProcessor`.

### 10.1. Measurement Window Contract

```java
public record CapacityWindow(
    int completedAttempts,
    double p95LatencyMillis,
    double overloadRate,   // 429/503/timeout ratio in [0,1]
    double utilization     // approx inFlight / currentLimit [0,1+]
) {
    public CapacityWindow {
        if (completedAttempts < 0
                || !Double.isFinite(p95LatencyMillis)
                || p95LatencyMillis < 0
                || !Double.isFinite(overloadRate)
                || overloadRate < 0 || overloadRate > 1
                || !Double.isFinite(utilization)
                || utilization < 0) {
            throw new IllegalArgumentException("invalid window");
        }
    }
}
```

A `CapacityWindow` must come from **the exact HTTP operation/downstream boundary**. `overloadRate` includes overload-signaling errors, never mixing 400/422 validation errors into the same bucket and lowering concurrency needlessly.

`p95LatencyMillis` should measure completed attempts consistently (typically successes + failures with clear classification), and must not omit timeouts just because they lacked an HTTP response. Dropping hung requests from the sample while raising limits creates **survivorship bias** where the controller sees only fast replies.

### 10.2. Illustrative Controller

```java
public final class AimdCapacityController {
    private final AdaptivePermitGate gate;
    private final double healthyP95Millis;
    private int consecutiveHealthy;
    private int cooldownWindows;

    public AimdCapacityController(
            AdaptivePermitGate gate, double baselineP95Millis) {
        if (!Double.isFinite(baselineP95Millis)
                || baselineP95Millis <= 0) {
            throw new IllegalArgumentException("invalid baseline");
        }
        this.gate = gate;
        this.healthyP95Millis = baselineP95Millis;
    }

    // Called once per steady window by a single controller owner.
    public synchronized int onWindow(CapacityWindow w) {
        int current = gate.currentLimit();

        // Clear burst of errors: reduce even with fewer samples.
        boolean severeOverload = w.completedAttempts() >= 10
            && w.overloadRate() >= 0.20;
        boolean ordinaryOverload = w.completedAttempts() >= 30
            && (w.overloadRate() >= 0.05
                || w.p95LatencyMillis() > 2.0 * healthyP95Millis);

        if (severeOverload || ordinaryOverload) {
            int reduced = Math.max(1,
                (int) Math.floor(current * 0.7));
            gate.updateLimit(reduced);
            cooldownWindows = 2;
            consecutiveHealthy = 0;
            return gate.currentLimit();
        }

        if (cooldownWindows > 0) {
            cooldownWindows--;
            consecutiveHealthy = 0;
            return current;
        }

        // Do not raise on small samples or lack of demand.
        boolean healthy = w.completedAttempts() >= 30
            && w.overloadRate() < 0.01
            && w.p95LatencyMillis() <= 1.3 * healthyP95Millis
            && w.utilization() >= 0.80;

        consecutiveHealthy = healthy ? consecutiveHealthy + 1 : 0;
        if (consecutiveHealthy >= 2) {
            gate.updateLimit(current + 1);
            consecutiveHealthy = 0;
        }
        return gate.currentLimit();
    }
}
```

**This is an educational algorithm example**, not a complete production controller:

- It uses a **pre-measured fixed** baseline. Production needs baseline lifecycle management, smoothing, and adaptation when request mixes shift.
- It tracks only P95, overload rate, and utilization; it does not directly incorporate DB/queue saturation, useful throughput, global rate limits, or fairness.
- `minLimit`/`maxLimit` are enforced by the gate; the controller only proposes targets.
- When zero requests complete because all are **hung**, an empty window leaves the controller unchanged. Production must combine **in-flight age, active timeouts, no-progress watchdogs, and circuit breakers** to cut or pause admission.
- `onWindow` must be driven by **a single owner** per gate. Two scheduler owners driving one gate cause oscillation.
- Across multiple independent JVMs, each JVM owns a local gate/controller; **it does not enforce a global cluster budget**.

### 10.3. Measurable Starting Configuration

```text
Downstream operation: GET /risk/{id}
baseline P95:            250 ms (measured while downstream healthy)
min local concurrency:    2
initial concurrency:      4
max local concurrency:   16
control window:           5 s
min samples/window:      30
severe overload:         >= 20% failures/429/503 (>= 10 samples)
ordinary overload:       >= 5% overload or P95 > 2 x baseline
decrease factor:          0.7
increase step:            +1 after 2 healthy windows
cooldown:                  2 windows
global service quota:     managed separately
```

These numbers are **examples for testing**. For multi-second I/O, a 5-second window may gather too few samples; for 10 ms operations, 5 seconds may react too slowly. Test under real load and real outages in staging.

## 11. Wiring the Gate into a Spring Batch Worker's HTTP Client

Suppose a worker step must call a risk-scoring API per invoice. We can **place the gate right before the HTTP call**, measure duration, and return the permit in `finally`. This caps active HTTP requests without assuming one thread always maps 1:1 to one HTTP call in every architecture.

### 11.1. DTOs and Capacity Exception

```java
import java.math.BigDecimal;

record Invoice(long id, BigDecimal amount) {}
record RiskScore(String grade) {}
record ScoredInvoice(
    long id, BigDecimal amount, String riskGrade) {}

class DownstreamCapacityUnavailableException
        extends RuntimeException {
    DownstreamCapacityUnavailableException(String message) {
        super(message);
    }
}
```

`DownstreamCapacityUnavailableException` means **the worker cannot accept more HTTP work right now**. It is not an invoice data error and **must not be skipped as if the record were processed**. Callers must have a bounded defer/retry path or fail the step cleanly.

### 11.2. HTTP Client with Timeouts

```java
import org.springframework.context.annotation.Bean;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Bean
RestClient riskRestClient() {
    SimpleClientHttpRequestFactory requestFactory =
        new SimpleClientHttpRequestFactory();
    requestFactory.setConnectTimeout(1_000);
    requestFactory.setReadTimeout(2_000);

    return RestClient.builder()
        .baseUrl("https://risk.internal.example")
        .requestFactory(requestFactory)
        .build();
}
```

This is an illustrative API example requiring **Spring Framework 6.1+** for `RestClient`; if your Spring Batch 5.x project uses an earlier Spring Framework version, substitute `RestTemplate` or your supported HTTP client. Production usually needs connection pooling, TLS, tracing, overall deadlines, and 429/503 status classification; `connectTimeout` and `readTimeout` alone **are not an end-to-end deadline**.

### 11.3. Processor Using try-with-resources

```java
import org.springframework.batch.item.ItemProcessor;
import org.springframework.context.annotation.Bean;
import org.springframework.web.client.RestClient;

@Bean
ItemProcessor<Invoice, ScoredInvoice> gatedRiskProcessor(
        AdaptivePermitGate riskGate,
        RestClient riskRestClient,
        CapacityRecorder recorder) {

    return invoice -> {
        AdaptivePermitGate.Permit permit = riskGate.tryAcquire();
        if (permit == null) {
            recorder.recordRejectedByGate();
            throw new DownstreamCapacityUnavailableException(
                "Risk API at concurrency capacity");
        }

        long started = System.nanoTime();
        boolean success = false;
        try (permit) {
            RiskScore response = riskRestClient.get()
                .uri("/score/{invoiceId}", invoice.id())
                .retrieve()
                .body(RiskScore.class);
            if (response == null || response.grade() == null) {
                throw new IllegalStateException("Invalid API response");
            }
            success = true;
            return new ScoredInvoice(
                invoice.id(), invoice.amount(), response.grade());
        } finally {
            double elapsedMs =
                (System.nanoTime() - started) / 1_000_000.0;
            recorder.recordAttempt(elapsedMs, success);
        }
    };
}

interface CapacityRecorder {
    void recordAttempt(double elapsedMillis, boolean success);
    void recordRejectedByGate();
    CapacityWindow snapshotAndReset();
}
```

**Integration point:** `CapacityRecorder` is an application interface needing a thread-safe implementation. `snapshotAndReset()` must produce a **consistent window** (dropping zero samples across window flips) and include HTTP status/timeout classification rather than a bare success boolean; `recordAttempt` here only illustrates duration and success tracking and is not enough on its own to separate 400s from 503s in `overloadRate`.

Failing to account for **hung** requests also skews data: combine the controller with in-flight age / per-attempt timeouts and a no-progress watchdog. **Never call `updateLimit` on every processor invocation**; let a dedicated scheduler/controller consume windowed metrics.

### 11.4. Initializing Shared Gate and Controller Within One JVM

```java
import org.springframework.context.annotation.Bean;

@Bean
AdaptivePermitGate riskGate() {
    return new AdaptivePermitGate(
        2, 16, 4); // min, max, initial local permits
}

@Bean
AimdCapacityController riskCapacityController(
        AdaptivePermitGate riskGate) {
    return new AimdCapacityController(
        riskGate, 250.0); // illustrative baseline P95 milliseconds
}
```

These `@Bean` methods belong in a worker `@Configuration` class. `CapacityRecorder` needs a registered implementation, such as a thread-safe recorder reading HTTP metrics/Micrometer and computing windowed histograms. **This example cannot run without that implementation**; scheduling must also be enabled for the periodic tick below. The 250 ms baseline must come from real measurements, never assuming every API shares the same latency.

### 11.5. Periodic Control Tick

```java
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
final class CapacityControllerTick {
    private final CapacityRecorder recorder;
    private final AimdCapacityController controller;

    CapacityControllerTick(
            CapacityRecorder recorder,
            AimdCapacityController controller) {
        this.recorder = recorder;
        this.controller = controller;
    }

    @Scheduled(fixedDelay = 5_000)
    void adapt() {
        CapacityWindow window = recorder.snapshotAndReset();
        controller.onWindow(window);
    }
}
```

`@Scheduled` requires scheduling enabled in the application context. `fixedDelay=5000` runs again after the prior invocation finishes plus the delay, rather than guaranteeing exact 5-second wall-clock windows. If ticks lag or metrics stop arriving, add a watchdog/fallback. Only one `CapacityControllerTick` should govern a given gate per JVM; across multiple instances, this remains a **local controller**.

### 11.6. Spring Batch 5.x Chunk Step

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.context.annotation.Bean;
import org.springframework.retry.backoff.ExponentialRandomBackOffPolicy;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.web.client.ResourceAccessException;

@Bean
Step riskWorkerStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<Invoice> invoiceReader,
        ItemProcessor<Invoice, ScoredInvoice> gatedRiskProcessor,
        ItemWriter<ScoredInvoice> scoredInvoiceWriter) {

    ExponentialRandomBackOffPolicy backoff =
        new ExponentialRandomBackOffPolicy();
    backoff.setInitialInterval(250);
    backoff.setMultiplier(2.0);
    backoff.setMaxInterval(2_000);

    return new StepBuilder("riskWorkerStep", jobRepository)
        .<Invoice, ScoredInvoice>chunk(100, transactionManager)
        .reader(invoiceReader)
        .processor(gatedRiskProcessor)
        .writer(scoredInvoiceWriter)
        .faultTolerant()
        .retry(DownstreamCapacityUnavailableException.class)
        .retry(ResourceAccessException.class)
        .retryLimit(3)
        .backOffPolicy(backoff)
        .build();
}
```

**This configuration illustrates wiring a gate into a worker, not an optimal production setup under a request storm.** An item denied a permit and retried immediately inside a chunk step still holds the worker slot and can hold the transaction open during backoff, especially if the reader already checked out a connection. When many items contend for the gate, they can exhaust `retryLimit` together and fail the job despite valid data.

At high load, **prefer admission control before tasks/chunks are dispatched**, or durable deferral/rescheduling, instead of having worker threads wait for permits inside transactions. If design forces retries inside the processor, use bounded backoff, deadlines, anti-loop guards, measure transaction duration, and never `skip` capacity exceptions.

**Exact semantics to keep in mind:**

- `retryLimit(3)` under standard policy allows up to **three attempts** including the initial attempt for retryable operations.
- `ExponentialRandomBackOffPolicy` applies a random multiplier—**it is not full jitter** and does not automatically honor `Retry-After`.
- `ResourceAccessException` covers diverse transport errors; classify by operation/idempotency and timeout outcome.
- Never use `.retry(Exception.class)` or `.skip(Exception.class)` in production without a proven exception taxonomy.
- `@StepScope` isolates state per `StepExecution`; it **does not** create separate scope per chunk thread.
- If `RestClient` has hidden retry interceptors, a single Spring Batch attempt can issue multiple HTTP calls; budget across layers.

## 12. Local Partitioning: Dynamic Tuning Without Breaking Checkpoints

A `PartitionStep` spawns worker executions from a `Partitioner`. The manager/`PartitionHandler` handles dispatch, while `StepExecution` and `ExecutionContext` store restart state.

### 12.1. Executors Enforce Hard Ceilings, Not Adaptive Targets

```java
import org.springframework.context.annotation.Bean;
import org.springframework.core.task.TaskExecutor;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Bean
TaskExecutor partitionWorkerExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(8);
    executor.setMaxPoolSize(8);
    executor.setQueueCapacity(16);
    executor.setThreadNamePrefix("risk-partition-");
    executor.initialize();
    return executor;
}
```

This executor caps concurrent worker tasks inside the **current JVM**. An adaptive HTTP permit gate can start at `4`, climb to `8`, or shrink to `2` while the executor enforces a hard max of `8`.

**Important:** Changing `gridSize` mid-`JobInstance` is **not** a valid way to scale concurrency up and down freely. `gridSize` is a hint to the `Partitioner`/handler; if the partitioner builds a new plan on restart, old mappings/cursors/checkpoints can break. Keep the partition manifest plan immutable and adjust **worker admission/executor/HTTP permits** rather than mutating logical partition identities.

### 12.2. Two Control Layers Should Coordinate

```text
JobInstance: immutable partition plan P0..P31
    |
    +-- PartitionHandler / executor: hard max active worker tasks = 8
    |
    +-- Per-downstream gate: adaptive HTTP calls = 2..8
    |
    +-- Global API quota: 200 requests/s (distributed)
    |
    +-- DB writer pool: bounded & monitored
```

A partition worker can be **active** without holding an HTTP permit. If workers merely wait inside transactions, changing the limiter won't deliver clean backpressure. A manager-side admission controller can launch additional partitions only when capacity is available; use a **version-compatible `PartitionHandler`/dispatch integration** and keep `JobRepository` consistent instead of editing worker state via SQL.

### 12.3. Is Dynamic Thread Pool Sizing Enough?

Some `ThreadPoolTaskExecutor` APIs allow runtime resizing. However:

- Resizing the pool does not cancel already-running tasks or HTTP calls.
- Already-queued tasks can shift **effective concurrency** away from expectations.
- A thread pool is **one layer**; it knows nothing about RPS, timeouts, or DB locks.
- In `TaskExecutorPartitionHandler`, already-submitted partitions and scheduling order affect resize behavior.
- Updating `corePoolSize` and `maxPoolSize` out of order can violate pool constraints.

Do not advertise `executor.setCorePoolSize(4)` as a complete adaptive concurrency solution. Choose **one primary control boundary** and test real handler/executor behavior.

## 13. Multi-Threaded Step: Bounding Concurrency Does Not Fix Thread Safety

In a multi-threaded chunk step, multiple threads execute chunks of **the same `StepExecution`**. An adaptive limit lowers concurrent calls, yet **does not make readers, writers, or checkpoints thread-safe**.

Example:

```text
Thread A: reader.next() -> item 101
Thread B: reader.next() -> item 102
Thread B: writer.commit(item 102) before thread A
Thread A: timeout, retry, rollback
```

If the reader holds a mutable cursor and `ExecutionContext` checkpoints position without proper synchronization, restarts can duplicate or skip data. `SynchronizedItemStreamReader` or locking `read()` serializes reads partially, yet **cannot restore ordering and checkpoints** when chunks commit out of order.

When scaling needs strong checkpoints, it is usually easier to govern with **partitioning using one dedicated reader/`StepExecution` per partition**, and an adaptive gate capping HTTP/DB concurrency at the right boundary.

### 13.1. Scenario: Shrinking the Limit Mid-Chunk

The example gate never aborts active requests. When the controller lowers the limit:

- Worker requests holding permits finish or time out naturally.
- New requests are rejected or deferred per policy.
- Business transactions still commit or roll back per framework rules rather than being force-completed because the limit dropped.
- `JobRepository` continues recording checkpoints for validly committed chunks.

Never call `Thread.interrupt` on a transaction writing to the DB solely because the adaptive limit shrank, unless your application and driver have a verified **cancellation/recovery contract**. Improper cancellation can leave uncertain outcomes that duplicate on retry.

## 14. Remote Partitioning: Adaptive Admission Across Multiple JVMs

In remote partitioning, the manager dispatches `StepExecutionRequest`s to workers. With 10 JVMs × 8 threads, nominal worker slots reach 80. If each worker raises local permits independently, the cluster as a whole can flood downstream.

### 14.1. Distinguish Three Admission Layers

| Layer | What Is Controlled | Watch Out For |
| --- | --- | --- |
| Manager dispatch | Active partitions / unacknowledged requests | Never conclude an old worker died solely from a timeout |
| Worker process | Partition/chunk slots per JVM | Never break `StepExecution` lifecycle while scaling |
| Downstream client | HTTP/DB in-flight + RPS | Local limits are not cluster quotas |

### 14.2. Replaying Requests Must Not Duplicate Business Effects

Worker A commits several chunks, then crashes before replying. The manager or broker sees a timeout/redelivery. Worker B rerunning the same logical partition can encounter items already committed earlier.

**Adaptive concurrency does not guarantee idempotency.** When handling failover, enforce:

- Stable logical `partitionKey` tied to dataset/version/range.
- Valid `StepExecution`/`JobInstance` lifecycle and checkpoints.
- Business item effect keys independent of message delivery IDs or `StepExecutionId`.
- Claims/leases/fencing if two owners might write concurrently.
- Never mark DONE merely because a request was sent or a reply timed out.

If an old worker stops heartbeating while still holding a connection to the target DB, **never auto-reassign** based on lease expiry alone unless the sink supports fencing or a workflow confirms it stopped.

### 14.3. Per-Worker Local AIMD vs. Global Budgets

Suppose 10 workers each have a local controller picking 8 permits. Combined concurrency can hit 80 in-flight requests. If downstream only tolerates 30, all workers may see rising latency together, cut together, and ramp up together in lockstep.

Two options:

1. **Global coordinator** allocates a 30-permit global budget and hands sub-quotas to workers based on cluster-wide health.
2. **Local limiters + global hard safety cap**: each worker runs local AIMD while still acquiring permits from a shared limiter before calling downstream.

Never let multiple independent controllers update a shared global `maxConcurrent` without leader election/CAS/versioning; they will overwrite each other's decisions.

## 15. Remote Chunking: Outstanding Chunks Are Another Form of Concurrency

In remote chunking, the manager holds the reader, dispatches `ChunkRequest`s to workers, and awaits `ChunkResponse`s. There is not a separate `StepExecution` per chunk by default; correlation/sequencing is managed by Spring Batch Integration's remote chunking protocol.

### 15.1. Queues Can Accumulate at Every Layer

```text
Manager input reader
    -> 100 chunks published
        -> 30 chunks received by consumers
            -> 12 chunks actively processing
                -> 6 HTTP calls in-flight
                    -> 4 JDBC writes holding connections
```

Each number represents **a different scope**. Capping HTTP in-flight at 6 protects the API, yet if the manager keeps publishing `ChunkRequest`s without bound, the broker queue keeps growing. For end-to-end backpressure, bound **outstanding requests** from the manager or throttle chunk reading/emission.

### 15.2. Danger of Slow Responses

```mermaid
sequenceDiagram
    participant M as Manager
    participant Q as Broker
    participant W as Worker
    participant API as HTTP API
    M->>Q: ChunkRequest 71
    Q->>W: Deliver chunk 71
    W->>API: Call API, waiting on permit / slow
    Note over M: Reply timeout
    M->>Q: May redeliver/retry chunk 71
    Q->>W: Duplicate chunk 71
    W->>API: May issue extra calls for same items
    Note over API: Request storm without budget/idempotency
```

Actual timeout/reply redelivery depends on your broker and handler version; the diagram illustrates the failure window. **A timeout does not prove the worker failed to commit or died.**

### 15.3. Limits That Must Stay Aligned

| Control | Unit | Effect |
| --- | --- | --- |
| Manager outstanding cap | Sent-but-unresolved chunk requests | Prevents unbounded backlog |
| Broker consumer prefetch | Delivered-but-unACKed messages | Reduces gap between consumers and queue |
| Worker active chunk cap | Concurrent chunk handlers | Prevents excessive concurrent chunk transactions |
| HTTP adaptive permit gate | In-flight HTTP requests | Protects the API specifically |
| JDBC pool/write cap | Database operations | Protects the DB specifically |
| Retry/backoff budget | Logical item/chunk/request | Prevents retry amplification |
| Circuit breaker | Downstream call permission | Stops hammering an outage |

**Never use `gridSize` alone as a remote-chunking throttle knob.** `gridSize` belongs to partitioning; remote chunking has its own writer/middleware/correlation and outstanding message semantics.

### 15.4. When the Controller Drops the Limit from 16 to 4

Workers processing 16 HTTP requests must be allowed to finish or time out; the manager **must stop emitting new chunks** that bloat broker backlog. You can pause dispatch based on returned capacity signals while avoiding two bugs:

1. **Operational deadlock:** manager holds a DB transaction/cursor lock while waiting indefinitely for a slot.
2. **Premature ACK:** worker ACKs a chunk before business results are durable and then crashes, losing data even though the adaptive limiter worked properly.

Backpressure must align with transaction/ACK checkpoint contracts; it does not replace designing for exactly-once business effects.

## 16. Cluster-Wide Throttling: Shared Permits and Dynamic Allocation

A local `AtomicInteger` gate is only accurate within one JVM. Across a multi-pod cluster, a global concurrency budget requires its own protocol.

### 16.1. Quota-Allocating Coordinator Model

```mermaid
flowchart TD
    MET["Aggregated metrics: HTTP, DB,<br/>queues, useful throughput"] --> CTRL["Single controller owner<br/>computes globalTarget"]
    CTRL --> REG[("Quota registry / lease store")]
    REG --> WA["Worker A: quota 5"]
    REG --> WB["Worker B: quota 4"]
    REG --> WC["Worker C: quota 3"]
    WA --> API[("Shared downstream")]
    WB --> API
    WC --> API
```

With a global target of 12, quotas might split 5/4/3 by demand. Yet you must solve:

- Worker A dies: is its quota of 5 reclaimed **immediately**? Lease-based quotas need TTLs and orphan reclamation protocols.
- New worker joins: must not exceed the global cap just because it hasn't fetched updated config.
- Network partition: a worker using cached stale quotas may keep running, causing **double spending**.
- Coordinator outage: fail-open vs. fail-closed depending on downstream risk.
- Controller leader failover: prevent two leaders from bumping quotas concurrently.
- Clock/lease expiry: prefer database/provider clocks and monotonic generations/epochs.

If downstream has critical side effects, shared slot leases also require **fencing at the sink** or business idempotency depending on the threat model. Concurrency limits mainly guard load—**they are not transaction locks**.

### 16.2. A Naive Distributed Counter Is Not Enough

A pattern like:

```text
GET activeCount
if activeCount < limit:
    SET activeCount = activeCount + 1
    call API
SET activeCount = activeCount - 1
```

is **race-prone** if `GET`/`SET` are not atomic. Worse, if a worker crashes before decrementing, `activeCount` stays stuck, permanently shrinking throughput.

A real implementation requires:

- Atomic acquire/release or leases via proper primitives (CAS, transactions, atomic scripts, gateways).
- TTLs, token identities, idempotent retries/releases, and guards against releasing another owner's permit.
- Metrics for orphan permits, renewal failures, and recovered permits.
- Permit bounds and a degradation policy when the coordinator is unavailable.
- Multi-JVM concurrency and network-partition tests, not just unit tests.

### 16.3. Global Concurrency Limit Differs from RPS Quota

Suppose downstream enforces a **hard 100 RPS limit** and the controller sets **max 40 concurrent calls**. When the API responds fast at 50 ms:

\[
\text{Potential RPS}\approx \frac{40}{0.05}=800.
\]

This is a very simple steady-state estimate ignoring overhead/bursts. It proves **a concurrency limit of 40 does not enforce 100 RPS**. Pair it with a global rate limiter/token bucket **if the service contract caps request rate**.

Conversely, a 100 RPS rate limit when responses take 10 seconds can pile up roughly 1,000 in-flight requests without a concurrency cap. Hence **rate and concurrency usually need two independent guards**.

## 17. Fairness, Priority, and Protecting Critical Tenants

Adaptive concurrency measuring "cluster health" can cause **starvation**: one tenant sending a massive job can monopolize permits while another tenant gets zero slots.

### 17.1. Two Types of Fairness

- **Per-tenant/per-job fairness:** grant minimum reserved quotas or weighted fair sharing so one batch job cannot starve the API.
- **Per-request-type fairness:** separate lightweight GETs from heavy POSTs, or isolate endpoints with different service times and budgets.

A global controller might allocate:

```text
Global adaptive limit: 20 concurrent HTTP calls

Tier critical   : reserved min 5, weighted max 10
Tier standard   : reserved min 2, weighted max 8
Batch backfill  : opportunistic remainder, cap 6
```

This is an illustrative policy. Unused reserved slots may be borrowed per protocol, but must be gently reclaimable so backfill never degrades critical traffic latency when demand rises.

### 17.2. Head-of-Line Blocking

Suppose one queue mixes 100,000 30-second I/O chunks with 10 latency-sensitive 100 ms requests. Under FIFO when batch tasks hold all permits for long periods, short requests wait indefinitely despite tiny resource needs.

Mitigations:

1. Separate queues/worker pools or bulkheads per workload class.
2. Priority scheduling with anti-starvation bounds.
3. Bounded queues + audited admission policies.
4. Separate adaptive controllers per endpoint/resource instead of one global limiter for everything.
5. Preserve job restart/idempotency: if a partition is deferred, never invent a new `JobInstance` or drop checkpoints.

## 18. Retries, Circuit Breakers, and Adaptive Concurrency

### 18.1. Three Mechanisms Solving Three Problems

| Mechanism | Question It Answers | Does Not Replace |
| --- | --- | --- |
| **Retry + backoff** | Should a transient failure be retried, and after how long? | Capacity limits |
| **Circuit breaker** | Is downstream too broken to keep attempting calls right now? | Transactions/idempotency |
| **Adaptive concurrency** | How many requests should run concurrently right now? | Rate limits and retry budgets |

When downstream returns 503s continuously:

- The circuit may `OPEN` and block real HTTP calls.
- The adaptive controller shrinks permits, though **not necessarily to 0** if `minLimit >= 1`.
- The retry coordinator must honor `OPEN` circuits instead of retrying "call not permitted" exceptions every 100 ms.
- Source backpressure must cut new dispatch/chunk backlog instead of letting every rejected request instantly requeue in the broker.

### 18.2. Retry Amplification Without a Combined Budget

Suppose:

```text
HTTP SDK:             2 attempts
Spring Batch:         3 attempts
Broker redelivery:    4 deliveries
Worst-case nested:    2 * 3 * 4 = 24 downstream calls/logical item
```

This is a theoretical worst case **when layers truly nest and every attempt reaches HTTP**. In remote chunking, the broker redelivers an entire chunk rather than one exact item, so actual HTTP attempt counts may differ. The core danger is **each layer thinking it only retries "a little"**, compounding into a storm.

Assign a single primary owner per failure class. For example:

- HTTP SDK max attempts = 1 for operations whose retries are managed by Spring Batch.
- Spring Batch retries transient exceptions with bounded attempts and jittered backoff.
- Broker redelivery handles lost ACKs/process crashes with bounded quotas/TTLs, avoiding infinite poison-message loops.
- Schedulers do not restart the entire job every second during a downstream outage.
- Every attempt must still acquire **global permits/rate tokens**; never bypass gates just because "this is only a retry."

### 18.3. HTTP 429 and Retry-After

`429 Too Many Requests` often requires waiting until a timestamp or duration specified in `Retry-After`. Reducing concurrency helps, yet **does not replace honoring quotas and wait times**.

If an API returns `Retry-After: 10`, never retry after 100 ms simply because a new permit opened. Instead:

1. Parse the header validly (seconds or HTTP-date).
2. Compare against the overall deadline.
3. Coordinate via rate limiters/cooldowns so retries never fire earlier than requested.
4. Never let retry queues grow unboundedly.
5. Reuse idempotency keys on `POST` if the API contract permits retries.

### 18.4. Fault-Tolerant Steps and Open Transactions

Backoff inside `ItemProcessor`/`ItemWriter` can hold chunk transactions open. A controller trying to ease API load while holding database connections longer can **shift the outage from the API to the DB**.

Measure transaction duration, pending DB connections, and lock waits. For slow HTTP enrichment, consider a separate stage, an outbox/work queue, or pre-transaction admission to shed load; do not assume `faultTolerant().retry(...)` is ideal for prolonged request throttling.

## 19. Idempotency and Batch State Under Dynamic Adjustment

**Adaptive concurrency changes when a request starts or finishes**, not the business identity of that request.

### 19.1. Which Keys Must Remain Stable?

```text
Logical partition:
  normalize|snapshot-v8|range:100001-125000

Business effect:
  invoice:INV-2026-843|operation:SAVE_SCORE_V1

Attempt/owner:
  worker-B|generation:12
```

When the adaptive controller lowers concurrency, a worker may defer an item or partition; upon resuming, **logical identity and business effect keys stay unchanged**. Only attempt/owner generation changes on failover.

**Never generate a fresh UUID on every retry as a business idempotency key.** If a worker's `POST` succeeded before the response timed out, a retry using a new key creates a double effect.

### 19.2. Never Mark "Completed" Because of Throttling

An item rejected by the gate **has not been processed**, not invalidated by bad input. Never `return null` from `ItemProcessor` just to shed HTTP calls and treat it as a valid filter. Returning `null` increments `FILTER_COUNT`, letting a job finish green while missing risk scores.

Contract-aligned options:

- Durable defer/requeue with the same logical key and attempt budget.
- Controlled step fail/stop, restarting the same `JobInstance` once capacity recovers.
- Persist an audited `PENDING_ENRICHMENT` business status if permitted, guarded by a publish gate.

Never use `skip(DownstreamCapacityUnavailableException.class)` as "backpressure" unless the business truly permits dropping that data with explicit reconciliation.

### 19.3. Commit/Checkpoint and Failure Windows

If a worker commits the business DB but its reply is lost, the broker can redeliver. If the new adaptive limit is 2, the redelivery arrives more slowly yet **can still arrive**. Correctness relies on:

- Chunk transactions, checkpoints, and `JobRepository`.
- Idempotent business writers or a unique effect ledger.
- Claims/leases/fencing when multiple owners are possible.
- Immutable partition plans and input snapshots.
- Message correlation, reply handlers, and bounded recovery.

The controller cannot know whether an item committed from `inFlight` alone; a released permit **does not prove the business transaction succeeded**.

## 20. Metrics and Dashboards for Adaptive Concurrency

A controller can make autonomous decisions, yet without knowing **why it scaled up or down**, debugging and proving effectiveness becomes hard.

### 20.1. Minimum Metrics

| Metric | Unit / Scope | Answers |
| --- | --- | --- |
| `adaptive_limit` | permits/downstream/JVM | How much in-flight does the controller currently allow? |
| `adaptive_inflight` | active requests | Are permits actually being utilized? |
| `adaptive_rejected_total` | request attempts | How often were permits denied? |
| `adaptive_decision_total{action=...}` | increase/decrease/hold | Is the controller oscillating? |
| `adaptive_target_change` | permits per window | Are ramp-up/down step sizes sensible? |
| `http_request_duration_seconds` | latency histogram | How do P50/P95/P99 shift? |
| `http_outcomes_total{kind=...}` | status/timeout/budget | Actual 429/503/timeout rates |
| `http_requests_started_total` | requests/s | Does real RPS exceed quota? |
| `useful_business_commits_total` | effect keys/s | Is useful work advancing? |
| `batch_stage_rows_total` | rows staged | Is continuous progress occurring? |
| `batch_partition_active` | worker executions | How do active partitions differ from HTTP in-flight? |
| `batch_partition_age_seconds` | duration | Are there hot partitions or stragglers? |
| `broker_queue_age_seconds` | oldest message | Is backpressure aging the backlog too far? |
| `broker_outstanding_chunks` | chunks | Are dispatches exceeding worker capacity? |
| `db_pool_pending_connections` | connections | Did API tuning shift congestion onto the DB? |
| `retry_attempts_total` | attempts | Is backpressure triggering retry amplification? |
| `circuit_breaker_state` | state | Are `OPEN`/`HALF_OPEN` states interacting cleanly? |

A good dashboard plots on the same timeline: **adaptive limit**, **in-flight**, **P95 latency**, **429/503/timeouts**, **useful commits/s**, and **queue age**. Viewing charts in isolation can drive bad optimizations:

- P95 drops when limit shrinks from 16 to 2, yet useful commits/s falls from 1,000 to 50 and queue age spikes: likely **over-throttling**.
- Throughput rises when limit grows from 8 to 16, yet P99 latency breaches SLA and timeouts climb: likely **pushing too close to saturation**.
- HTTP latency looks fine while DB lock waits rise: the bottleneck likely shifted to the writer/transaction.

### 20.2. Controllers Must Measure "Useful Work"

Never treat raw `processor invocation count` as business throughput when retries and duplicate deliveries happen. One request may execute three times while committing **only one business effect**. Compare:

\[
\text{usefulEfficiency} =
\frac{\text{unique useful business effects}}
     {\text{physical request attempts}},
\]

ensuring numerator and denominator cover the exact same dataset scope and observation window. On short dashboard windows, events starting in one window and committing in the next cause ratios to jitter; evaluate over longer windows or correlate by logical request.

### 20.3. Observing JobRepository with SQL

```sql
SELECT
    STEP_EXECUTION_ID,
    JOB_EXECUTION_ID,
    STEP_NAME,
    STATUS,
    READ_COUNT,
    WRITE_COUNT,
    FILTER_COUNT,
    COMMIT_COUNT,
    ROLLBACK_COUNT,
    READ_SKIP_COUNT,
    PROCESS_SKIP_COUNT,
    WRITE_SKIP_COUNT,
    START_TIME,
    END_TIME,
    LAST_UPDATED
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = ?
ORDER BY STEP_EXECUTION_ID;
```

This is **`StepExecution` metadata**, not a standard adaptive-controller metric table. Spring Batch does not store `adaptive_limit` or individual HTTP attempts in `BATCH_STEP_EXECUTION`. Instrument those separately.

In partitioning, the manager `StepExecution` may aggregate worker counters; never **add manager counters to summed worker counters** and treat that as unique records.

### 20.4. Chunk Latency and Checkpoints

```sql
SELECT STEP_NAME, STATUS,
       READ_COUNT, WRITE_COUNT,
       COMMIT_COUNT, ROLLBACK_COUNT,
       START_TIME, END_TIME, LAST_UPDATED
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = ?
  AND STEP_NAME LIKE 'riskWorkerStep:%'
ORDER BY ROLLBACK_COUNT DESC, LAST_UPDATED ASC;
```

`LAST_UPDATED` **is not a periodic heartbeat**; a chunk blocked on I/O may not update it. To detect stalls, also track `inFlightAge`, last successful commit timestamp, worker liveness, and broker queue age. When a worker dies abnormally leaving `STARTED` in the repository, recover through controlled lifecycle actions rather than blindly altering `STATUS`/`VERSION` in SQL.

### 20.5. Bounding Telemetry Cardinality

Never use `invoiceId`, `partitionKey`, `messageId`, or URLs with varied path parameters as metric labels. Use low-cardinality tags like `downstreamService`, `operation`, `statusClass`, `workerPool`, and `decision`. Store granular business keys and correlation IDs in access-controlled, properly retained and redacted logs/traces.

## 21. Testing in Java 17: Bounded Controller Without Permit Leaks

The classes in sections 9–10 are standalone Java classes, so they can be unit tested **without booting Spring Batch**, avoiding broker/database timing dependencies in control logic.

### 21.1. Test: Lowering Limit Drains In-Flight Without Cancelling

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class AdaptivePermitGateTest {

    @Test
    void loweringLimitDrainsExistingPermitsWithoutCancel() {
        AdaptivePermitGate gate =
            new AdaptivePermitGate(1, 8, 3);

        var p1 = gate.tryAcquire();
        var p2 = gate.tryAcquire();
        var p3 = gate.tryAcquire();

        assertNotNull(p1);
        assertNotNull(p2);
        assertNotNull(p3);
        assertNull(gate.tryAcquire());
        assertEquals(3, gate.inFlight());

        gate.updateLimit(1);
        assertEquals(1, gate.currentLimit());
        assertEquals(3, gate.inFlight());
        assertNull(gate.tryAcquire());

        p1.close();
        p2.close();
        assertEquals(1, gate.inFlight());
        assertNull(gate.tryAcquire());

        p3.close();
        assertEquals(0, gate.inFlight());
        try (var next = gate.tryAcquire()) {
            assertNotNull(next);
            assertEquals(1, gate.inFlight());
        }
        assertEquals(0, gate.inFlight());
    }
}
```

This test proves **draining after lowering the limit**, not multi-JVM claims/fencing. In production, `try (var next = gate.tryAcquire())` is only safe once verified `next != null` before use; Java allows a null resource in try-with-resources, yet real request handling should never rely on that.

### 21.2. Test: Permit Releases Exactly Once

```java
@Test
void permitIsReleasedExactlyOnceEvenIfClosedTwice() {
    AdaptivePermitGate gate =
        new AdaptivePermitGate(1, 4, 1);

    var permit = gate.tryAcquire();
    assertNotNull(permit);
    assertEquals(1, gate.inFlight());

    permit.close();
    permit.close();

    assertEquals(0, gate.inFlight());
    var again = gate.tryAcquire();
    assertNotNull(again);
    again.close();
    assertEquals(0, gate.inFlight());
}
```

**Test hygiene note:** Always close every acquired permit in tests. Leaving out `again.close()` leaves unreturned in-flight counts in the fixture and can mask ownership bugs in longer test suites.

### 21.3. Test: Controller Ramps Up Slowly, Drops Fast

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class AimdCapacityControllerTest {

    @Test
    void increasesAfterTwoHealthyWindowsThenDropsOnOverload() {
        AdaptivePermitGate gate =
            new AdaptivePermitGate(2, 16, 4);
        AimdCapacityController controller =
            new AimdCapacityController(gate, 200);

        CapacityWindow healthy =
            new CapacityWindow(100, 220, 0.00, 0.95);

        assertEquals(4, controller.onWindow(healthy));
        assertEquals(5, controller.onWindow(healthy));

        CapacityWindow overloaded =
            new CapacityWindow(100, 700, 0.10, 1.0);

        assertEquals(3, controller.onWindow(overloaded));
        assertEquals(3, controller.onWindow(healthy));
        assertEquals(3, controller.onWindow(healthy));
        assertEquals(3, controller.onWindow(healthy));
        assertEquals(4, controller.onWindow(healthy));
    }

    @Test
    void noDemandDoesNotCauseUnlimitedGrowth() {
        AdaptivePermitGate gate =
            new AdaptivePermitGate(2, 16, 4);
        AimdCapacityController controller =
            new AimdCapacityController(gate, 200);

        CapacityWindow idle =
            new CapacityWindow(0, 0, 0.0, 0.0);
        for (int i = 0; i < 20; i++) {
            controller.onWindow(idle);
        }
        assertEquals(4, gate.currentLimit());
    }
}
```

These tests are deterministic because they feed `CapacityWindow` directly. They do not yet prove the controller can **estimate P95 from live traffic**, handle hung timeouts, or enforce exact global quotas. Those require the integration and fault tests below.

### 21.4. Contended Acquire/Release Test

Launch 50 threads racing on `tryAcquire` against a hard limit of 8; record peak observed `inFlight` and assert it never exceeds 8 under a **fixed limit**. Use `CountDownLatch` or barriers instead of `Thread.sleep` for deterministic contention.

Then run a thread updating the limit from 8 → 2 → 5 while requests are active; verify zero negative permit counts or leaks, and `inFlight=0` once all tasks finish. Because `updateLimit` and CAS can interleave, **do not assert an absolute cap against the new limit at an ambiguous timestamp**; define an explicit linearization contract if strict cutoffs are needed.

### 21.5. Testing Malformed or Missing Metrics

- Insufficient samples: controller holds or shrinks conservatively, never increases.
- `NaN` or negative latency reported: validator rejects it.
- Controller misses ticks for 30 seconds: watchdog/fallback triggers clear action.
- All requests hang with zero completions: **no-progress protection** must engage, since the simple example controller would just hold steady.
- Metric source upgrades/flips units between milliseconds and seconds: tests catch it before rollout.
- Stale baseline after a downstream deploy: policy recalibration test avoids extreme over/under-throttling.

## 22. Fault Injection: Proving the Controller Does Not Trigger Load Storms

Policy unit tests cannot replace **integration testing under load**. Use a finite-capacity mock downstream, a real Spring Batch job, real or equivalent test database/broker, and a test harness capable of varying latency and error rates cleanly.

### 22.1. Test Matrix

| Test ID | Scenario | What Must Be Verified |
| --- | --- | --- |
| A01 | Healthy downstream, low latency | Limit ramps up slowly under demand without exceeding max |
| A02 | Zero input | Limit does not climb endlessly just because latency is 0 |
| A03 | P95 climbs from queueing | Limit drops or holds; useful throughput recovers |
| A04 | Cluster-wide HTTP 429s | Global quota and `Retry-After` are honored |
| A05 | 80% HTTP 503s for 30 seconds | Cuts fast, avoids retry storms, loses zero data |
| A06 | All requests hang before timeout | No-progress watchdog/circuit handles it; never raises limit from lack of samples |
| A07 | API recovers in stages | Hysteresis-governed ramp-up, zero thundering herd |
| A08 | One of two endpoints slows down | Bulkhead: healthy endpoint keeps progressing |
| A09 | Broker queue grows 10× | Manager dispatch/backpressure keeps backlog bounded |
| A10 | Worker JVM crashes holding permits | Local resources free on process exit; global leases are reclaimed cleanly |
| A11 | Worker loses route to quota coordinator | Fails open/closed per policy without breaching hard budget |
| A12 | Two controller leaders update quota concurrently | Only one valid generation/owner succeeds |
| A13 | Controller cuts limit from 16 to 4 while in-flight=16 | Never aborts transactions recklessly; admits no new requests until drained |
| A14 | HTTP POST commits then response times out | Retry with business idempotency key never duplicates effects |
| A15 | Broker redelivers chunk after commit before ACK | Effects do not duplicate; manager correlation stays intact |
| A16 | One hot partition, others small | No starvation of other work; skew is detected |
| A17 | DB pool exhausts while HTTP latency stays good | Controller does not ramp blindly; DB guard protects writer |
| A18 | 100 requests release from backoff together | Jitter + rate limiter avoid synchronized load spikes |
| A19 | Worker pods deploy simultaneously | Startup ramp-up stays within quota |
| A20 | Restart same `JobInstance` after crash | Manifest, checkpoints, idempotency, and outputs stay correct |

### 22.2. Measurable Load-Test Profile

Build a fake risk-scoring service:

```text
Seconds  0..20:
  latency P50 ~= 120 ms, 1% HTTP 503
  supported concurrency ~= 20

Seconds 20..50:
  60% requests HTTP 503
  remaining latency P50 ~= 650 ms
  supported concurrency ~= 6

Seconds 50..80:
  10% HTTP 503
  latency P50 ~= 200 ms
  supported concurrency ~= 12

Seconds 80..120:
  healthy again, P50 ~= 120 ms
  supported concurrency ~= 20
```

These values are **test conditions only**. If the mock server injects errors based on concurrency, document the exact error/latency formula and seed randomness for repeatability. If the server returns 503 regardless of load, cutting concurrency reduces harm but cannot make requests succeed; tests should assert **safe behavior** rather than forcing the controller to "fix" an unrecoverable outage.

### 22.3. Comparing Three Configurations

| Scenario | Admission Control | Controller | Expected Outcome |
| --- | --- | --- | --- |
| **Static-low** | Fixed concurrency 4 | None | Very safe, but may underutilize healthy capacity |
| **Static-high** | Fixed concurrency 32 | None | Strong healthy throughput, overloaded during degradation |
| **Adaptive** | Hard max 32, target 2..32 | AIMD or gradient | Better balance of throughput, latency, and overload protection |

**Never assume adaptive always beats static.** When service capacity is very steady, a well-tuned static limit can be simpler and more efficient. Adaptive control trades off complexity, metrics overhead, and controller oscillation risk.

### 22.4. Core Assertions

1. `actualInFlight <= hardLimit` when limit is not concurrently decreasing, or per the defined admission contract.
2. `targetLimit` stays within `[minLimit, maxLimit]`.
3. After overload starts, target drops within the specified maximum windows.
4. After recovery, target **does not jump straight to max** unless policy intentionally specifies otherwise.
5. Queues/outstanding chunks do not grow unboundedly; sustained source excess triggers fail/defer policy.
6. Timeout/429/503 rates and P95/P99 latency remain within team-accepted SLO baselines.
7. Useful commits/s is measured by **unique business effects**, not retry attempts.
8. Reprocessing the same logical item after crash/restart creates zero duplicate outputs.
9. Zero lost permits, orphaned distributed leases, or unalerted stuck `StepExecution`s.
10. Zero silent skips/filters merely due to lack of capacity.

### 22.5. Why Two Test Levels Are Needed

**Standalone controller tests:** feed synthetic `CapacityWindow`s to verify deterministic decision logic quickly.

**Real system tests:** run jobs across multiple partitions/workers, PostgreSQL, brokers, and fake downstreams. Inject failures **after commit before reply/ACK** to prove idempotency, and test source backpressure so broker backlogs never explode.

A passing `onWindow` unit test does not prove metric classification, thread-safe recording, Spring scheduling, listener ACKs, global permits, or real checkpoints.

## 23. Runbook When Adaptive Limiting Unexpectedly Cuts Throughput

### Phase 1 — Identify Which Limit Is Binding

1. Inspect `adaptive_limit`, `adaptive_inflight`, gate rejections, and controller decisions.
2. Check **hard executor limits**, global rate limits, distributed concurrency permits, HTTP client pools, and broker outstanding caps.
3. Compare **request attempts/s** against **useful commits/s**; is retry amplification occurring?
4. Identify which downstream, endpoint, or tenant is limited. Never apply a blanket global cut across every dependency when only one endpoint is failing.

### Phase 2 — Distinguish Over-Throttling from Downstream Overload

5. If latency is low, errors are low, in-flight hugs the limit, and queue age rises: likely **under-admitting**; consider stepping up gradually after verifying resources.
6. If latency/429/503/timeouts rise while in-flight hugs the limit: likely **over-admitting**; hold or cut, and trip the circuit during outages.
7. If HTTP latency is fine while DB pool pending/lock waits climb: bottleneck is the DB; throttle writers/chunks and inspect transaction spans.
8. If the limit refuses to climb due to missing `minSamples` despite demand: inspect recorder, sample windows, timeouts, and histogram validity.
9. If the limit oscillates continuously (4→16→4): inspect cooldowns, smoothing, control windows, and whether two controllers fight over one gate.

### Phase 3 — Shed Load Safely

10. Adjust the **manual max cap** or pause dispatch per runbook rather than recklessly aborting partially committed chunks.
11. If an API returns 429 with `Retry-After`, honor wait times and shared quotas; never bypass them for throughput.
12. During service outages, `OPEN` the circuit + backoff/defer; never let gate rejections turn into infinite instant broker requeues.
13. When multiple workers restart together, ramp up in waves; monitor queue age and HTTP/DB pools.
14. Keep remote outstanding requests bounded; never purge broker queues or ACK unprocessed messages just to shrink backlog charts.

### Phase 4 — Recover and Reconcile

15. Once downstream is healthy, raise concurrency gradually while watching useful commits/s, P95/P99, and DB lock waits.
16. Inspect `JobRepository`, `FAILED`/`STOPPED`/`COMPLETED` partitions, and any executions hung after crashes.
17. Restart the same `JobInstance`/manifest via valid lifecycle transitions; confirm old workers stopped or are fenced.
18. Reconcile source records, intentional filters, quarantined rows, business outputs, and duplicate effects.
19. Publish results only after quality gates pass; a limiter never proves data completeness.
20. Record root cause: downstream capacity shift, retry storm, limiter bug, bad metric classifier, quota coordinator outage, or missing end-to-end backpressure.

**Emergency halt condition:** If you see signs of double business effects, lost checkpoints, stale owners still writing, or admissions bypassing hard downstream quotas, fail/hold the job and protect data integrity before prioritizing throughput.

## 24. Common Mistakes

| Misconception | Problem | Fix |
| --- | --- | --- |
| "Adaptive concurrency means dynamically raising `gridSize`." | Grid size/partition plan ties to identity and restart | Keep plan fixed; throttle admission/permits |
| "`Semaphore(8)` means 8 RPS." | Only bounds in-flight count | Add a rate limiter when RPS quotas exist |
| "Each worker caps at 10, so cluster caps at 10." | 12 JVMs can hit 120 in-flight | Global coordinator / hard quota |
| "Lowering limit 16→4 must cancel 12 requests." | Can corrupt transactions and outcomes | Drain permits; stop new admissions |
| "Retrying immediately on gate rejection is backpressure." | Triggers retry storms, spikes CPU/queues | Durable defer/backoff or manager admission |
| "HTTP 503 always drops if we add workers." | Worsens overload | Lower concurrency / open circuit; watch capacity |
| "Low latency means keep ramping forever." | May simply reflect zero demand or tiny samples | Enforce `minSamples` + utilization |
| "Zero completions means the API must be healthy." | Every request may be hung | In-flight age / timeouts / no-progress watchdog |
| "Rising P95 is always caused by concurrency." | Payload mix, caches, or networks may have shifted | Segmented baselines + multi-signal checks |
| "One baseline works for every endpoint." | Request complexity differs | Maintain per-resource/operation baselines |
| "Worker CPU alone suffices to tune API calls." | API may be bottlenecked on DB or quotas | Use downstream health metrics |
| "Circuit breakers protect the retry budget automatically." | HTTP SDKs and brokers may still retry | Cross-layer budgets and admission control |
| "A token bucket alone suffices without a concurrency cap." | Slow requests accumulate in-flight | Enforce both rate and concurrency |
| "`@StepScope` isolates each chunk thread." | Scopes to `StepExecution` | Thread safety / partition isolation |
| "Manager timeout means the old worker died." | Zombie workers can still write | Ownership/fencing, controlled recovery |
| "Broker redelivery is a brand-new item." | Same business effect can repeat | Stable keys / idempotent writers |
| "Job `COMPLETED` means data is complete." | Capacity rejections might have been skipped/filtered | Reconciliation and publish gates |
| "Adaptive limiters guarantee exactly-once." | Limiters only guard load | Transactions/ledgers/ACKs/restarts |
| "Multiple independent controllers make better decisions." | Overwrite each other and oscillate | Single owner/epoch and clear scope |
| "Metric labels by `invoiceId` give better detail." | Explodes cardinality and leaks data | Low-cardinality labels, separate traces |

## 25. Lab Exercise: Adaptive Concurrency for a Partitioned Job

**Scenario:** Nightly, a job processes 6 million invoices. The input snapshot is split into 24 logical partitions running across six worker JVMs, each with up to four worker threads. Each item calls a risk-lookup API and writes results to PostgreSQL. When interactive user load rises, API capacity drops from roughly 24 concurrent requests to 8. The broker provides at-least-once delivery. Requirements: strong throughput when healthy, load shedding when the API degrades, zero missing/duplicate data, and safe restarts.

### Part A — Identify Bottlenecks and Scopes

1. List distinct limits: active partitions, active chunks, HTTP in-flight, HTTP RPS, JDBC pool, broker outstanding messages.
2. Explain why 24 partitions does not equal 24 concurrent HTTP requests.
3. Lock down identifying `JobParameters`, input snapshot, and immutable partition names/ranges.
4. Identify latency SLAs and API quotas, measuring healthy P50/P95 baselines.
5. Decide whether the adaptive limiter lives at the HTTP client boundary or manager dispatch; justify using transaction spans.

### Part B — Build Controller and Gate

6. Implement `AdaptivePermitGate(2,16,4)`; write unit tests proving zero permit leaks.
7. Implement AIMD over metrics windows with `minSamples`, cooldowns, and bounds.
8. Build a thread-safe recorder tracking latency histograms, overload rates, and utilization; ensure timed-out requests are not dropped.
9. Configure a hard executor cap and verify the gate keeps in-flight within bounds steadily.
10. Add a safe fallback when controller ticks stop or metrics sources disappear.

### Part C — Wire Spring Batch

11. Use Spring Batch 5.x `PartitionStep`, `TaskExecutorPartitionHandler`, or an executor-backed builder; keep `Partitioner` fixed.
12. Provide `@StepScope` readers per `ExecutionContext` and writers idempotent by business effect key.
13. Call the API with per-attempt timeouts, acquiring/returning permits via `try-with-resources`.
14. Configure bounded retry/backoff for transient 503s/timeouts; **never** skip items merely for missing permits.
15. Measure chunk transaction duration and pending connection pool waits when the controller lowers limits.

### Part D — Test Overload and Recovery

16. Mock API healthy 20s, overloaded 30s, recovering 30s; log target limit, in-flight, P95, 503s, and useful commits/s.
17. Compare static concurrency 4/24 against adaptive 2..24 under identical input snapshots and mock server capacity.
18. Inject 429s with `Retry-After`; verify the controller coordinates with rate limiters rather than retrying early.
19. Run six JVMs raising local limits together; prove the **global concurrency/rate cap** is never breached.
20. Sever the quota coordinator; verify fail-open/fail-closed matches policy.
21. In remote chunking, intentionally delay replies and trigger chunk redelivery; observe manager outstanding counts and item idempotency.
22. In remote partitioning, make worker A stop heartbeating while still alive; verify fencing before worker B may write.
23. Kill a worker after business commit before ACK/reply; restart with the same logical keys and reconcile zero missing/duplicate effects.
24. Spike source intake 10× for 10 seconds; verify bounded queues and source backpressure instead of mere gate rejections.

### Part E — Technical Report

25. Plot on one shared timeline: adaptive limit, in-flight, P95, HTTP errors, queue age, and useful commits/s.
26. Measure recovery time, retry amplification, lock waits, and duplicate delivery rates.
27. Reconcile snapshot `source_id` sets against staging/business outputs; separate intentional filters and quarantines.
28. Document constraints: local vs. global permits, rate quotas, fallbacks, controller ownership, and data correctness.
29. Write runbooks for load shedding on API 503s, rollback/restart on worker crashes, and post-recovery ramp-up.
30. Conclude appropriate limits per endpoint; never pick tuning values from CPU alone or a single fault-free run.

### Self-Check Questions

1. In what units and mechanisms does adaptive concurrency differ from rate limiting?
2. How does Little's Law relate concurrency, latency, and throughput?
3. Why doesn't rising latency automatically mean you should raise concurrency?
4. Which signals indicate downstream overload, and which signals can mislead a controller?
5. How does AIMD differ from latency-gradient control?
6. Why are fast multiplicative cuts and slow additive increases usually helpful during outages?
7. Why are `minSamples`, smoothing, cooldowns, and hysteresis necessary?
8. What risk comes from basing baseline P95 on an ultra-fast cache hit?
9. When zero completions arrive because all requests are hung, how does a completion-only controller go wrong?
10. Why shouldn't lowering a limit from 16 to 4 cancel 12 already-running HTTP/JDBC operations?
11. When dynamically changing `Semaphore` permits, what must be designed to avoid corrupt permit accounting?
12. Should a failed `tryAcquire` inside `ItemProcessor` `return null` to drop the item?
13. Why can retrying permit exhaustion directly inside a chunk transaction slow the database further?
14. Is `gridSize` a safe control knob for rebalancing partitions of the same `JobInstance`?
15. Does `@StepScope` guarantee one bean per chunk thread?
16. Do local limiters across 12 JVMs enforce global concurrency?
17. Why are both global rate limits and global concurrency limits often needed?
18. What lease/fencing or fallback does a partitioned quota coordinator require?
19. Why must remote chunking bound outstanding `ChunkRequest`s in addition to HTTP permits?
20. Does a manager timeout in remote partitioning prove the old worker is dead?
21. Does AIMD lowering permits guarantee idempotent side effects?
22. When an HTTP `POST` committed before a client timeout, what makes retrying safe?
23. Why can't you infer HTTP retry counts from `BATCH_STEP_EXECUTION.ROLLBACK_COUNT`?
24. Which metrics must be inspected together to detect over-throttling?
25. If P95 drops while queue age spikes and useful throughput falls, what do you investigate?
26. Why doesn't a circuit breaker replace adaptive permits or retry budgets?
27. Why might each tenant/job need its own quota instead of sharing one global FIFO queue?
28. When should concurrency stay static instead of adaptive?
29. Which fault-injection test proves the system never duplicates business effects after broker redelivery?
30. What conditions must pass before publishing processed data after an outage/restart?

## 26. References

- [Spring Batch 5.2 — Scaling and Parallel Processing / Partitioning](https://docs.spring.io/spring-batch/reference/5.2/scalability.html).
- [Spring Batch 5.2 — Chunk-oriented Processing](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing.html).
- [Spring Batch 5.2 — Configuring Retry Logic](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/retry-logic.html).
- [Spring Batch 5.2 — Late Binding / Step Scope](https://docs.spring.io/spring-batch/reference/5.2/step/late-binding.html).
- [Spring Batch 5.2 — ItemStream](https://docs.spring.io/spring-batch/reference/5.2/readers-and-writers/item-stream.html).
- [Spring Batch 5.2 — JobRepository](https://docs.spring.io/spring-batch/reference/5.2/job/configuring-repository.html).
- [Spring Batch 5.2 — Batch Meta-Data Schema](https://docs.spring.io/spring-batch/reference/5.2/schema-appendix.html).
- [Spring Batch 5.2 — Remote Chunking and Remote Partitioning](https://docs.spring.io/spring-batch/reference/5.2/scalability.html).
- [Spring Retry — BackOffPolicy](https://docs.spring.io/spring-retry/docs/current/reference/html/).
- [Spring Framework — RestClient](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html).
- [Spring Integration — Message Channels](https://docs.spring.io/spring-integration/reference/channel.html).
- [Micrometer — Concepts and Instrumentation](https://docs.micrometer.io/micrometer/reference/).
- [Netflix concurrency-limits — Adaptive concurrency control patterns](https://github.com/Netflix/concurrency-limits).
- [AWS Builders' Library — Timeouts, retries and backoff with jitter](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/).

**Key takeaway:** Adaptive concurrency is **a feedback loop adjusting how many new operations may run concurrently**, not dynamically mutating `gridSize` or replacing rate limiters. Pick the right resource boundary, measure latency and saturation signals alongside useful throughput, apply AIMD/gradient control with min/max bounds, smoothing, and cooldowns, and protect APIs with cluster-wide quotas, circuit breakers, retry budgets, and source backpressure. In Spring Batch, adjusting permits must never break `StepExecution`, checkpoints, transactions, or ownership. Test slow requests, broker redeliveries, and post-commit crashes; ultimately prove **complete data, zero duplicates, and downstream recovery without retry storms**.
