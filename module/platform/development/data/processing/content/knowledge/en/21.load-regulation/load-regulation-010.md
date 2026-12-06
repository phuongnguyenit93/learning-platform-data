# Avoiding Mass Retries That Amplify Congestion

> **Chapter:** Load Regulation  
> **Module:** DATA_PROCESSING  
> **Goal:** Identify retry storms and overload feedback loops; distinguish retryable errors from data errors; design exponential backoff with jitter, retry budgets, timeouts/deadlines, concurrency limits, backpressure, and circuit breakers; preserve batch, streaming, and distributed pipeline correctness during retries and recovery.

A payment pipeline reads events from a broker, normalizes data, and writes to a database. Suddenly the database slows down. Each worker times out and **retries immediately**, while other workers keep polling new events. Already congested, the database receives even more queries. Response times climb, more requests time out, and even more retries fire.

This is a **retry storm**: trying to recover from transient errors inadvertently adds load, prolongs the outage, and can prevent recovery even after the root cause subsides.

Eliminating retries altogether is not the answer. Retries are necessary for brief network blips, leader failovers, or rate throttling. The challenge is **regulating attempt counts, retry timing, and blast boundaries** according to real recovery capacity.

## 1. How Retry Storms Form

~~~mermaid
flowchart TD
    A["Source keeps emitting data"] --> B["Workers send requests to sink"]
    B --> C["Sink exceeds capacity"]
    C --> D["Latency spikes; 429/503/timeouts"]
    D --> E["Workers retry immediately or in sync"]
    E --> F["Requests hitting sink keep rising"]
    F --> C
    C --> G["Queues and resources drain"]
    G --> H["More timeouts, slow checkpoints, rising lag"]
    H --> E
~~~

The amplification loop has three load sources:

1. **Primary load:** new events pushed by producers.
2. **Retry load:** failed events/tasks re-sent again.
3. **Indirect load:** longer-held connections, transaction rollbacks, replication lag, larger checkpoints, serialization/logging CPU, and retry timers.

If retries follow a fixed schedule, clients failing together **phase-synchronize**: all wait 1 second and fire the next wave together — a *thundering herd*. Raising backoff without jitter spaces out the waves without breaking synchronization.

### Retries Do Not Increase Sink Capacity

When a sink handles 800 operations/second, adding 200 retries/second will not make it complete 1,000 operations/second. Higher load usually worsens tail latency, timeouts, and self-recovery.

**Principle:** when seeing overload errors, do **less new work for a period**, not the same work faster.

## 2. Distinguish Logical Traffic, Attempts, and Successful Effects

A *logical operation* is a semantic state change meant to occur once, e.g., recording payment `eventId` E01. It may reach the sink across multiple **attempts**.

| Concept | Example | What to Track |
|---|---|---|
| Logical event | Payment E01 | One durable identity |
| Primary attempt | First transmission of E01 | One sink call |
| Retry attempt | Resending E01 after failure | Additional sink call |
| Successful delivery | Sink confirms operation | May have written prior to lost ACK |
| Idempotent business effect | E01 counted once | Final result matches `eventId` |
| Deferred operation | E01 unfinished, persisted for later | Must not be declared complete |
| Dead-letter / quarantine | Malformed input or exhausted policy | Reason and durable storage |

Over an observation window:

\[
A_{\mathrm{total}}=A_{\mathrm{primary}}+A_{\mathrm{retry}}.
\]

**Retry amplification ratio**:

\[
R=\frac{A_{\mathrm{total}}}{A_{\mathrm{primary}}}
=1+\frac{A_{\mathrm{retry}}}{A_{\mathrm{primary}}}.
\]

For instance, 1,000 new operations generating 240 retries gives `R = 1.24`. This measures outbound sink calls, **not** logically completed events.

### Simple Arithmetic Model

Suppose:

- **1,000** new logical operations arrive per second in steady state.
- Each attempt fails independently with probability \(p=0.20\), assumed solely for illustration.
- Each operation allows at most **3 attempts**: one primary and two retries.
- No retry budget exists; retries proceed whenever prior attempts fail.

Expected attempts per logical operation:

\[
E[A]=1+p+p^2=1+0.2+0.04=1.24.
\]

Average load hitting the sink is roughly **1,240 attempts/second**. If the sink handles only **1,100 attempts/second**, traffic exceeds capacity by ~**140 attempts/second**, even though 1,000 primary attempts/second sat comfortably below the limit.

Assuming constant \(p=0.2\) is usually **too optimistic**: as the sink clogs, failure probability climbs; failures trigger more retries in a positive feedback loop. These figures illustrate expected values, not predictions for a specific system.

### Average Rate Differs From Peak Load

Across a 1,000-operation cohort, roughly 200 first retries and 40 second retries occur. If every client retries at second 1 and second 2 simultaneously, they bunch into **spikes**, pushing peak QPS well above average. Jitter spreads attempts over time, yet **does not cut total 240 retries**. To cut total load, add retry limits, admission control, or workload reduction.

## 3. Diagnosing Retry Storms Before Raising Resource Limits

Common co-occurring symptoms:

| Symptom | Proper Interpretation |
| --- | --- |
| Retry attempts surge | More outbound calls without necessarily more logical work |
| Rising 429/503/timeout rates | Sink or intermediary overloaded/unavailable; classify causes |
| Rising p95/p99 sink latency | Long waits keep more requests in-flight |
| Growing queue depth and source lag | Pipeline cannot keep up with intake |
| Rising active connections and DB locks | Retries hold extra resources |
| Longer checkpoint/commit durations | State/sink struggling to finalize durable boundaries |
| Flat successful logical operations | Extra retries aren't producing more progress |
| Periodic QPS spikes | Likely multiple clients retrying on un-jittered schedules |
| Heavy message redeliveries | At-least-once delivery on failed ACKs / source commits |

**Never assume every HTTP 503 means overload.** Maintenance or downstream dependencies can also return 503. Likewise, timeouts can happen **after the sink already committed** when the ACK drops. Proper classification guides whether to retry, trip a circuit breaker OPEN, or reconcile an already-applied effect.

### Four Questions to Pinpoint Root Cause

1. **Did source logical event rate increase?** If not, rising QPS may come from retries.
2. **Did sink capacity drop?** Check goodput, latency, queues, and connection pools.
3. **How many attempts does each event generate?** Separate initial attempts, retries, and broker redeliveries.
4. **How many effects actually committed?** Reconcile unique `eventId`s, UPSERT row counts, and versions/corrections; never treat attempts as business throughput.

## 4. When to Retry and When to Stop

Retries make sense only for **potentially self-recovering errors on operations safe to replay**.

| Situation | Suggested Policy | Why |
| --- | --- | --- |
| HTTP 429 / rate limit | Retry after `Retry-After` if given, plus jitter and quota | Server explicitly asked to slow pace |
| Transient HTTP 503 | Backoff + jitter, cap attempts/deadline | Recoverable, currently lacks capacity |
| Connection reset | Retry if safe/idempotent; query outcome on ambiguous ACK | Uncertain whether receiver processed it |
| HTTP 408 or timeout | Check request semantics/deadline, idempotent retry | Client timeout doesn't prove server failure |
| HTTP 400 bad schema | Do not retry same payload/config | Deterministic data error |
| HTTP 401/403 auth | Fix credentials/permissions; no retry loop | Repeating calls won't grant permissions |
| `EventId` payload conflict | Quarantine / investigate | Never pick one mutation arbitrarily |
| Missing mandatory dimension | Wait for dependency or hold pending per policy | Never coerce null into valid business value |
| Worker canceled / shut down | Stop retries, propagate cancellation | Stop generating load once authority ends |
| Oversized input past contract | Quarantine or special handling | Do not resend broken oversized payload forever |
| Sink committed, ACK lost | Lookup by idempotency key or idempotent retry | Prevent double effects |

Some APIs use custom error codes outside standard HTTP; read the dependency's error contract. Never write “retry any exception three times”, which triggers storms and masks data bugs.

### `Retry-After` Is Not an Invitation to Stampede

If a server returns `Retry-After: 10 seconds` to 5,000 clients, never let all 5,000 fire exactly 10 seconds later. Treat `Retry-After` as the **minimum wait before retrying**; add jitter past it while honoring deadlines and retry budgets.

If required wait exceeds remaining deadline, **defer/fail per policy** instead of holding a thread asleep for an expired result.

## 5. Bounded Exponential Backoff and Jitter

A standard exponential backoff schedule:

\[
b_k=\min(b_{\mathrm{max}},b_{\mathrm{base}}\times2^{k-1}),
\]

where \(k=1\) is the first retry, \(b_{\mathrm{base}}\) is base delay, and \(b_{\mathrm{max}}\) is the backoff ceiling.

Example with base=200 ms, cap=3,200 ms:

| Retry k | Backoff Cap b_k | Without Jitter |
| ---: | ---: | --- |
| 1 | 200 ms | All clients retry in lockstep |
| 2 | 400 ms | Synchronized wave |
| 3 | 800 ms | Synchronized wave |
| 4 | 1,600 ms | Synchronized wave |
| 5 | 3,200 ms | Synchronized wave |
| 6 | 3,200 ms | Cap reached |

**Full jitter** chooses:

\[
d_k\sim U(0,b_k)
\]

(integer implementations pick `[0, b_k]` milliseconds), spreading client retry times apart. Equal jitter and decorrelated jitter variants also exist; pick and measure under real load.

### What Backoff Does Not Solve by Itself

- Does not lower retry volume if **every operation still runs all allowed attempts**.
- Does not prevent duplicate business effects when ACKs drop.
- Does not replace admission control or sink quotas.
- Does not break hangs lacking I/O timeouts.
- Does not fix parsing bugs or data conflicts.
- Does not free connections if attempts leak unclosed connections.

**You need max attempts, deadlines, retry budgets, cancellation, and idempotency** — not just a delay calculation.

### Avoiding Integer Overflow in Backoff

Never multiply a `long` by 2 repeatedly without bounds; large retry counts overflow negative. Cap before bit-shifting, restrict max retry counts, or use checked arithmetic. The Java code below caps via a bounded loop so delays never exceed configured limits.

## 6. Retry Budgets: Prioritizing New Work Over Failing Work

A **retry budget** caps retries relative to primary traffic — e.g., total retries may not exceed **5% of primary attempts** over a controlled measurement window.

With 1,000 primary attempts/second, the budget grants ~**50 retries/second**. Total permitted attempts stay around **1,050/second**, below the 1,100/second sink ceiling from Section 2. This illustrates steady-state math; it does not guarantee every event succeeds and must still account for latency, bursts, and other resources.

### Token Bucket for Retries

Common design:

- Tokens **refill boundedly** at a permitted rate, e.g., proportional to primary attempts or verified successes.
- Each retry **spends one token**.
- The bucket has a **capacity cap** so quiet periods don't accumulate massive retry reserves.
- When empty, operations **defer** to durable queues, reject, or route to failure policies — never spawning unbounded waiting threads.
- Scope token buckets **broadly enough** to guard total dependency load. Per-worker budgets fail if workers scale 10×.

A fixed per-batch budget makes testing straightforward; production needs time-based refills and cluster-wide limits or fair slicing so scaling workers doesn't multiply retries.

### Two Mistakes to Avoid

1. **Exhausted retry budget** does not mean the business event is invalid; it means the pipeline currently lacks capacity/time to try again. Mark it `RETRY_DEFERRED` or recoverable failure.
2. **Skipping retries must not lose data.** Under at-least-once sources, never advance cursors past incomplete events unless atomically handed off to a durable retry queue per contract.

## 7. Deadlines, Timeouts, and Concurrency Limits Are Three Separate Guardrails

| Guardrail | What It Prevents | Example |
|---|---|---|
| Per-attempt I/O timeout | One call hanging forever | Single write waits max 800 ms |
| Overall operation deadline | Whole retry chain running past useful value | Must finish in 3 seconds |
| Max attempts | One event retrying excessively | Max 3 attempts |
| Retry budget | Many events retrying together | 5% of primary rate |
| Concurrency limit | Too many simultaneous in-flight calls | Max 64 calls to sink |
| Bounded queue | Unbounded RAM growth | Max 10,000 events or byte cap |
| Circuit breaker | Calling a clearly failing dependency | OPEN for a probe interval |
| Load shedding / admission | Accepting work past system capacity | Block new work by contracted priority |

Too **short** a timeout cuts healthy calls, creating false retries. Too **long** a timeout ties up connections/threads, inflating tail latency and queues. Measure p95/p99 latency alongside SLAs instead of guessing timeouts.

### Little's Law for Reasoning About In-Flight Work

In steady state with completion rate \(\lambda\) requests/second and mean time \(W\) seconds:

\[
L\approx\lambda W,
\]

where `L` is average in-system requests (queued/active per boundary). Completing 800 req/s at 0.2 s average latency averages ~**160** in-flight. If latency spikes to 1 s while holding 800 req/s, in-flight demand jumps toward **800**, risking connection pool exhaustion.

Little's Law describes **steady-state relationships**, not that raising concurrency boosts throughput. Once a sink is bottlenecked, higher in-flight counts usually worsen waits and timeouts.

### Never Retry by Spawning a New Thread Each Time

Anti-pattern:

~~~java
// Do not use in production:
while (failed) {
    new Thread(() -> callRemoteSinkAgain()).start();
}
~~~

This spawns unbounded threads while the dependency is down. Use bounded executors/schedulers, bounded queues, deadlines, and retry budgets; never block worker threads indefinitely waiting for retries.

## 8. Fixture: Bounded Retries Without Losing Track of Events

Suppose a source emits **7 messages** with `eventId`s stable across redeliveries. Workers normalize and write only valid `PAID` payments, while the sink persists **at most one effect per `eventId`**.

| Order | eventId | status | amountText | Sink Write Behavior |
| ---: | --- | --- | ---: | --- |
| 1 | E01 | PAID | 100.00 | Sink fails transiently twice then succeeds |
| 2 | E02 | PAID | 40.00 | Sink always returns 429 in fixture; must defer |
| 3 | E03 | PAID | abc | Parse error, never retry same input |
| 4 | E04 | PENDING | 80.00 | Valid data, excluded by business filter |
| 5 | E05 | PAID | 50.00 | Writes successfully immediately |
| 6 | E01 | PAID | 100.00 | E01 replay; sink recognizes already written |
| 7 | E06 | PAID | 25.00 | Writes successfully immediately |

Demo **policy**:

- Max 3 sink calls per event.
- **3 retry tokens for the whole demo batch**, non-refilling.
- Exponential backoff cap + full jitter per retry; HTTP 429 enforces a `Retry-After` floor.
- 2-second deadline per logical operation.
- Events failing due to exhausted budget return **DEFERRED**, never `INVALID` or `SUCCESS`.
- Already-written events upsert by `eventId` so replays never double-add.

Deterministic sink schedule independent of random sleep jitter:

| Processed Event | Sink Calls | Retry Tokens Spent | Outcome |
| --- | ---: | ---: | --- |
| First E01 | 3 | 2 | COMMITTED |
| E02 | 2 | 1 | DEFERRED (budget exhausted) |
| E03 | 0 | 0 | INVALID |
| E04 | 0 | 0 | FILTERED |
| E05 | 1 | 0 | COMMITTED |
| E01 replay | 1 | 0 | REPLAY / ALREADY_APPLIED |
| E06 | 1 | 0 | COMMITTED |
| **Total** | **8 calls** | **3 retries** | **7 decisions** |

Reconciliation:

\[
7\ \mathrm{messages}
=3\ \mathrm{committedNew}+1\ \mathrm{replay}
 +1\ \mathrm{deferred}+1\ \mathrm{invalid}+1\ \mathrm{filtered}.
\]

Sink holds three unique committed payments (E01, E05, E06):

\[
100+50+25=175.00\ \mathrm{USD}.
\]

E02=40.00 is **DEFERRED**, so it is excluded from 175.00. If E02 succeeds later, the four unique `PAID` payments total **215.00 USD**, though this fixture makes **no** claim of post-recovery completeness yet.

**Source-progress warning:** the demo continues to E03–E06 after deferring E02 to illustrate all outcomes. A linear-cursor consumer **must not commit past E02** unless moving E02 to a retry/deferred queue is **durable and atomic with cursor advancement**. Without a real retry queue here, outcomes live in RAM only, not as proof of safe commits.

## 9. Java 17: Jittered Retries, Budgets, and Idempotent Effects

This **self-contained** Java 17 program uses Collections and the Stream API to summarize decisions after processing.

- **normalize** is stateless per message; parse failures never retry.
- **DemoSink** simulates 503s, 429s, and deduplicates by `eventId`.
- **RetryBudget** caps total batch retries (a miniature model of cluster budgets).
- **RetryingWriter** runs at most 3 attempts with jittered exponential backoff, `Retry-After`, and per-operation deadlines.
- **DEFERRED** returns when retries exhaust; it is not a successful commit.
- **In-RAM DemoSink is non-durable**: demonstrates single-run idempotency only, not crash recovery.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.*;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.Collectors;

public class RetryStormProtectionDemo {
    enum Outcome {
        COMMITTED, REPLAY, FILTERED, INVALID, DEFERRED
    }

    record Raw(
        String eventId, String status,
        String productId, String amountText
    ) {}

    record Payment(
        String eventId, String productId,
        BigDecimal amount
    ) {}

    static Payment normalize(Raw raw) {
        Objects.requireNonNull(raw);
        String id = Objects.requireNonNull(raw.eventId()).trim();
        String product =
            Objects.requireNonNull(raw.productId()).trim();
        String status = Objects.requireNonNull(
            raw.status()
        ).trim().toUpperCase(Locale.ROOT);

        if (id.isEmpty() || product.isEmpty()
                || !Set.of("PAID", "PENDING").contains(status)) {
            throw new IllegalArgumentException(
                "Invalid identity or status"
            );
        }

        // Validate amount even for PENDING before applying filter.
        BigDecimal amount = new BigDecimal(
            Objects.requireNonNull(raw.amountText()).trim()
        ).setScale(2, RoundingMode.UNNECESSARY);
        if (amount.signum() <= 0) {
            throw new IllegalArgumentException("Invalid amount");
        }

        return new Payment(id, product, amount);
    }

    static boolean isPaid(Raw raw) {
        return "PAID".equalsIgnoreCase(
            Objects.requireNonNull(raw.status()).trim()
        );
    }

    static final class RetryableSinkException
            extends Exception {
        private final long retryAfterMs;

        RetryableSinkException(
                String message, long retryAfterMs) {
            super(message);
            this.retryAfterMs = retryAfterMs;
        }

        long retryAfterMs() {
            return retryAfterMs;
        }
    }

    interface Sink {
        // true = newly written; false = identical record already existed.
        boolean upsert(Payment payment)
                throws RetryableSinkException;
    }

    static final class DemoSink implements Sink {
        private final Map<String, Payment> committed =
            new LinkedHashMap<>();
        private final Map<String, Integer> calls =
            new HashMap<>();

        @Override
        public synchronized boolean upsert(Payment payment)
                throws RetryableSinkException {
            int call = calls.merge(
                payment.eventId(), 1, Integer::sum
            );

            // E01 fails transiently twice, then succeeds.
            if (payment.eventId().equals("E01")
                    && call <= 2) {
                throw new RetryableSinkException(
                    "503 temporary unavailable", 0L
                );
            }

            // E02 remains rate-limited in fixture.
            if (payment.eventId().equals("E02")) {
                throw new RetryableSinkException(
                    "429 rate limited", 10L
                );
            }

            Payment previous = committed.putIfAbsent(
                payment.eventId(), payment
            );

            if (previous != null
                    && !previous.equals(payment)) {
                throw new IllegalStateException(
                    "Conflicting eventId: "
                    + payment.eventId()
                );
            }
            return previous == null;
        }

        synchronized int totalCalls() {
            return calls.values().stream()
                .mapToInt(Integer::intValue)
                .sum();
        }

        synchronized Map<String, Payment> snapshot() {
            return Map.copyOf(committed);
        }
    }

    static final class RetryBudget {
        private int tokens;

        RetryBudget(int initialTokens) {
            if (initialTokens < 0) {
                throw new IllegalArgumentException(
                    "Negative retry tokens"
                );
            }
            tokens = initialTokens;
        }

        synchronized boolean tryTake() {
            if (tokens == 0) {
                return false;
            }
            tokens--;
            return true;
        }

        synchronized int remaining() {
            return tokens;
        }
    }

    static final class RetryingWriter {
        private final Sink sink;
        private final RetryBudget budget;
        private final AtomicInteger retries =
            new AtomicInteger();

        RetryingWriter(Sink sink, RetryBudget budget) {
            this.sink = sink;
            this.budget = budget;
        }

        Outcome write(Payment payment)
                throws InterruptedException {
            long deadline = System.nanoTime()
                + TimeUnit.SECONDS.toNanos(2);

            for (int attempt = 1; attempt <= 3; attempt++) {
                if (Thread.currentThread().isInterrupted()) {
                    throw new InterruptedException(
                        "Cancelled before sink attempt"
                    );
                }

                try {
                    boolean inserted = sink.upsert(payment);
                    return inserted
                        ? Outcome.COMMITTED : Outcome.REPLAY;
                } catch (RetryableSinkException ex) {
                    if (attempt == 3) {
                        return Outcome.DEFERRED;
                    }

                    // Backoff cap: 10 ms, 20 ms.
                    long capMs = Math.min(
                        80L, 10L << (attempt - 1)
                    );
                    long jitterMs =
                        ThreadLocalRandom.current()
                            .nextLong(capMs + 1);

                    // Retry-After is a minimum wait:
                    // add jitter to avoid synchronized retries.
                    long waitMs = Math.addExact(
                        ex.retryAfterMs(), jitterMs
                    );

                    long remainingMs =
                        TimeUnit.NANOSECONDS.toMillis(
                            deadline - System.nanoTime()
                        );
                    if (remainingMs <= waitMs) {
                        return Outcome.DEFERRED;
                    }

                    // Do not spend a token if budget is empty.
                    if (!budget.tryTake()) {
                        return Outcome.DEFERRED;
                    }

                    Thread.sleep(waitMs);
                    retries.incrementAndGet();
                }
            }
            throw new AssertionError("Unreachable");
        }

        int retryCount() {
            return retries.get();
        }
    }

    static Outcome handle(
            Raw raw, RetryingWriter writer)
            throws InterruptedException {
        Payment payment;
        try {
            payment = normalize(raw);
        } catch (IllegalArgumentException
                 | ArithmeticException ex) {
            return Outcome.INVALID;
        }

        if (!isPaid(raw)) {
            return Outcome.FILTERED;
        }
        return writer.write(payment);
    }

    static Raw row(
            String id, String status,
            String product, String amount) {
        return new Raw(id, status, product, amount);
    }

    public static void main(String[] args)
            throws InterruptedException {
        List<Raw> source = List.of(
            row("E01", "PAID", "A", "100.00"),
            row("E02", "PAID", "B", "40.00"),
            row("E03", "PAID", "A", "abc"),
            row("E04", "PENDING", "B", "80.00"),
            row("E05", "PAID", "A", "50.00"),
            row("E01", "PAID", "A", "100.00"),
            row("E06", "PAID", "B", "25.00")
        );

        RetryBudget budget = new RetryBudget(3);
        DemoSink sink = new DemoSink();
        RetryingWriter writer = new RetryingWriter(
            sink, budget
        );

        List<Outcome> decisions = new ArrayList<>();
        for (Raw raw : source) {
            decisions.add(handle(raw, writer));
        }

        Map<Outcome, Long> counts =
            decisions.stream().collect(
                Collectors.groupingBy(
                    value -> value,
                    () -> new EnumMap<Outcome, Long>(
                        Outcome.class
                    ),
                    Collectors.counting()
                )
            );

        Map<String, BigDecimal> amounts =
            new TreeMap<>();
        sink.snapshot().forEach(
            (eventId, payment) ->
                amounts.put(eventId, payment.amount())
        );

        BigDecimal total = amounts.values().stream()
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        if (decisions.size() != 7
                || counts.get(Outcome.COMMITTED) != 3
                || counts.get(Outcome.REPLAY) != 1
                || counts.get(Outcome.FILTERED) != 1
                || counts.get(Outcome.INVALID) != 1
                || counts.get(Outcome.DEFERRED) != 1
                || writer.retryCount() != 3
                || budget.remaining() != 0
                || sink.totalCalls() != 8
                || total.compareTo(
                    new BigDecimal("175.00")
                ) != 0) {
            throw new AssertionError(
                "Retry or reconciliation failed"
            );
        }

        System.out.println("raw=" + source.size());
        System.out.println("decisions=" + counts);
        System.out.println(
            "sinkCalls=" + sink.totalCalls()
            + ", retries=" + writer.retryCount()
            + ", budgetLeft=" + budget.remaining()
        );
        System.out.println("stored=" + amounts);
        System.out.println("committedTotal=" + total);
    }
}
~~~

Expected output:

~~~text
raw=7
decisions={COMMITTED=3, REPLAY=1, FILTERED=1, INVALID=1, DEFERRED=1}
sinkCalls=8, retries=3, budgetLeft=0
stored={E01=100.00, E05=50.00, E06=25.00}
committedTotal=175.00
~~~

### Why Does This Example Avoid Retry Storms?

- Caps each event at **3 attempts**, never retrying endlessly.
- Caps batch-wide retries at **3 tokens**; E02 defers once the last token spends.
- Delays use jitter, and E02 honors a `Retry-After` minimum wait on 429.
- Deadlines and interrupt checks halt calls when tasks expire or cancel.
- E03 fails data validation and never reaches the sink.
- E04 is valid `PENDING` outside `PAID` metrics and never calls the sink.
- E01 arrives twice yet applies **one logical effect** via `eventId` keying.
- Outcomes aggregate via Stream API over a finite collection rather than billing by attempt counts.

### Limitations You Must Not Ignore

1. **Fixed 3-token budget is illustrative.** Production needs refilling buckets, per-worker/tenant fairness, and dependency-wide caps.
2. **In-RAM `DemoSink`** does not survive crashes; production requires DB unique constraints/upserts, sink idempotency keys, or reliable delivery protocols.
3. **`Thread.sleep` blocks threads** while waiting; for thousands of events use schedulers/timers or retry queues instead of unbounded sleeping workers.
4. **Sink calls in the demo are instantaneous.** Real calls need connect/read timeouts and I/O cancellation support.
5. **DEFERRED is not durably persisted:** advancing a coordinator cursor past E02 breaks at-least-once safety. Keep source offsets uncommitted or hand off to a durable retry queue atomically.
6. **Single `eventId` uniqueness scope** fits this toy source. Multi-tenant/source systems often require `(sourceId, tenantId, eventId)`.
7. **175 USD is the committed portion, not the full total of all 7 messages.** E02 remains pending; completeness-requiring reports must mark that clearly.

## 10. Operating Retry Queues Instead of Sleeping Thousands of Threads

Workers should not hold connections and threads asleep per event during backoff. A decoupled model:

~~~mermaid
flowchart TD
    A["Main event intake"] --> B["Validate / normalize"]
    B --> C["Admission + concurrency gate"]
    C --> D["Attempt sink write"]
    D -->|"Success / idempotent replay"| E["Commit decision + safe progress"]
    D -->|"Retryable, budget remains"| F["Schedule durable retry task"]
    F --> G["Due-time queue with bounded workers"]
    G --> C
    D -->|"Budget/deadline exhausted"| H["Deferred or failure policy"]
    B -->|"Invalid data"| I["Durable quarantine decision"]
    H --> J["Keep source uncommitted OR persist handoff"]
~~~

A retry task can record:

~~~text
logicalOperationKey
sourceName / partition / sourceOffset
inputSnapshotId or immutablePayloadReference
algorithmVersion / schemaVersion
attemptCount
firstAttemptAt
deadlineAt
nextEligibleAt
lastFailureCode
idempotencyKey
taskStatus: PENDING | IN_FLIGHT | COMMITTED | DEFERRED | FAILED
~~~

When using a durable retry queue, never **write to the retry queue and ACK the source before the queue durably commits**. Handoffs need transactions/inbox/outbox or at-least-once + idempotent replay.

### Schedulers Must Bound Due-Time Dispatches

Even when `nextEligibleAt` is jittered, after a long outage millions of retries become due together. Schedulers should:

- Cap retries dequeued/second by dependency and priority.
- Enforce concurrency limits and balance primary vs. retry traffic.
- Apply fair scheduling or per-tenant quotas so one customer never hogs the sink.
- Respect business deadlines: expired tasks may belong in batch backfill/correction rather than live API calls.
- Avoid dequeuing flood waves when the circuit is OPEN only to fail immediately.
- Monitor retry backlog age and deferred operation counts, not attempt counts alone.

**Never turn a retry queue into a silent graveyard.** Long-lived tasks need explicit status, owners, deadlines, backlog metrics, and escalation paths when they cannot complete.

## 11. Circuit Breakers, Load Shedding, and Admission Control

A persistently failing dependency cannot recover while workers keep pushing both primary and retry traffic. **Circuit breakers** halt new calls once failure evidence crosses thresholds.

~~~mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Error rate / latency exceeds threshold
    OPEN --> HALF_OPEN: Cooldown ends
    HALF_OPEN --> CLOSED: Probes sufficient and healthy
    HALF_OPEN --> OPEN: Probe fails
~~~

- **CLOSED:** passes requests while tracking error rates and latency.
- **OPEN:** skips dependency calls temporarily; defers or fails fast per contract.
- **HALF_OPEN:** lets a tiny probe volume test recovery.
- **Back to CLOSED:** once probes prove stable, ramps load up gradually instead of dumping the entire backlog.

| Mechanism | Purpose |
|---|---|
| Retry budget | Caps total extra attempts |
| Circuit breaker | Stops calling an obviously failing dependency |
| Concurrency limiter | Bounds in-flight requests |
| Rate limiter | Controls call pace per interval |
| Bounded queue | Caps waiting items in RAM |
| Backpressure | Signals upstream to slow down |
| Load shedding | Rejects per policy under overload |
| Bulkhead | Isolates resources across workloads |

Never pair a circuit breaker with dropping source data. For payment events, an OPEN breaker does not authorize deleting source-ACKed events; retain in durable brokers/queues or hand off safely to a retry queue.

### Half-Open Must Not Flood Everything at Once

If a breaker stays OPEN for 60 seconds, millions of pending events can accumulate. Letting everything fire at second 60 triggers another *thundering herd*. `HALF_OPEN` must limit probes, confirm latency/goodput, and ramp quotas gradually based on real sink health.

**Load shedding depends on data criticality.** Samplable telemetry may shed per contract; source-confirmed transactions must never drop silently. Dashboards may display labeled stale/provisional views, whereas end-of-day reports must hold publish gates until complete.

## 12. Batch: Retry Chunks Instead of Rerunning Whole Files

A job with four chunks:

| Chunk | Source Range [start,end) | Status |
| --- | --- | --- |
| C0 | [0,500) | COMMITTED |
| C1 | [500,1000) | RETRY_DEFERRED |
| C2 | [1000,1500) | COMMITTED |
| C3 | [1500,2000) | STAGED |

Taking **max end=1500** as the committed cursor skips C1. The **contiguous commit frontier** remains **500**, even though C2 committed and can be reused. C3 is merely STAGED and not yet validated/published.

### Boundaries to Preserve

1. Pin input snapshot/checksum, `schemaVersion`, and `ruleVersion`.
2. Identify logical chunks by `(snapshotId, start, end, ruleVersion)`, not `attemptId`.
3. Persist distinct task states: `PLANNED`, `IN_FLIGHT`, `RETRY_DEFERRED`, `COMMITTED`, `FAILED`.
4. Retry with jitter, budgets, and deadlines; never restart all failed chunks in lockstep.
5. Write idempotent staging per output key to avoid re-appending committed chunk results.
6. Publish the batch-wide report only after mandatory chunks complete and validation passes.
7. Quarantine invalid data per contract; never retry poison records forever.
8. Reconcile raw, accepted, duplicate, invalid, and deferred counts against the exact same snapshot.

### Overly Large Chunks Worsen Retry Storms Too

If one chunk holds 100,000 rows and a single late failure rolls back the transaction, retrying the whole chunk wastes huge CPU/I/O. Split into smaller chunks or subtransactions with commit metadata, **without breaking business atomicity**.

Conversely, tiny chunks incur heavy commit/network round-trips. Size chunks using committed throughput, p95/p99 commit latency, memory, locks/WAL, and replay cost — not call count alone.

**Never retry an entire job whenever one chunk fails.** Even with an idempotent sink, redundant retries burn capacity and prolong outages.

## 13. Streaming: Backpressure First, Retries Second, Offsets Last

~~~mermaid
flowchart LR
    A["Broker / CDC source"] --> B["Bounded intake"]
    B --> C["Normalize + validate"]
    C --> D["Dedup / keyed state"]
    D --> E["Rate + concurrency gate"]
    E --> F["Idempotent sink"]
    F --> G["Safe checkpoint/ack"]
    E --> H["Durable retry scheduler"]
    H --> E
    C --> I["Durable invalid side output"]
~~~

Streaming sources retain unACKed messages inside the broker. You need not keep sleeping threads per retrying event in consumer RAM. When the sink clogs, slow polling or reduce in-flight counts and rely on durable source retention within guaranteed limits.

### Fetched, Processed, and Committed Are Three Separate Levels

- **Fetched:** received into memory.
- **Processed:** ran validate/map/aggregate, possibly non-durable.
- **Committed:** mandatory state/side effects and source progress confirmed under a safe protocol.

If E02 hits a rate limit and becomes **DEFERRED**, never advance `nextOffset` past E02 unless transferring E02 to a replayable retry queue is durably persisted and coordinated with the cursor.

**Timeouts do not prove the sink didn't write.** Databases can commit right as ACKs drop; retries require stable idempotency keys, transactional inbox/outboxes, or ambiguity-resolution protocols.

### Retries in Event-Time Windows

Suppose window W0 holds `sum=100.00`; event `E09=20.00` processes, yet the sink revision write times out. On replay, never add `20.00` again to produce `W0=140.00`.

Dedup by `eventId`, align state checkpoints with source positions, and enforce `windowKey`/revision or `operationId` semantics at the sink. If an event lands past watermark/finality, route to late side outputs or policy-driven corrections/backfills — **do not let successful backoff automatically reopen finalized windows**.

### Poison Messages Are Not Transient Failures

`amount=abc` should never resend thousands of times hoping the parser suddenly fixes it. Quarantine with source identity/reason and advance progress only after durable quarantine commits — or halt the shard if record skipping is forbidden.

## 14. Distributed: Retry Limits Must Coordinate System-Wide

Suppose each worker grants itself 100 retries/second. Scaling from 5 to 50 workers jumps combined local retries from **500 to 5,000 retries/second** while sink capacity stays flat.

| Scope | Purpose | Risk If Used Alone |
|---|---|---|
| Per-operation | Max attempts/deadline | Millions of operations still retry together |
| Per-worker | Bounds local CPU/connections | Total load multiplies with worker count |
| Per-tenant | Fairness across customers | Doesn't guard global sink ceiling |
| Per-dependency | Protects shared DB/API | Requires coordinated quota issuance |
| Global retry budget | Caps system-wide amplification | Needs fault tolerance and fair allocation |

Combine **dependency-wide total quotas**, **local concurrency caps**, retry tokens, and per-tenant fair scheduling. Every event need not hit a synchronous central limiter (which can become a bottleneck): lease epoch-scoped token budgets with total limits and expirations instead.

### Nested Retries Across Tiers

A logical request traverses tiers:

~~~text
Client -> Service A -> Service B -> Database
~~~

If **all three tiers** allow 3 attempts and each upper attempt re-triggers all 3 below, worst-case database hits reach:

\[
3\times3\times3=27
\]

per single logical request. This illustrates worst-case **three nested retry loops**, not average load.

**Never let every tier retry the exact same failure independently.** Pick the owning tier with proper context, and propagate deadlines plus retry budgets down call trees so the entire tree stays bounded rather than multiplying attempts per hop.

### Two Workers Retrying the Same Task

Worker A holds chunk K and loses its heartbeat. The coordinator reassigns K to B, then A regains network access. If both write, duplicates or stale overwrites happen.

- **Logical task key K:** stable across attempts.
- **AttemptId:** distinguishes attempts.
- **Lease/epoch/fencing token:** identifies the currently authorized writer.
- **Sink/state store:** checks epochs or uses unique/upsert/version guards to reject stale writers.
- **Cancellation:** frees stale worker resources, yet never replaces fencing.
- **Checkpoints:** restore source positions and operator state from one consistent snapshot.

Backoff changes only **when** retries fire; it cannot fix ownership races.

## 15. Priority Policies and Avoiding Forgotten Deferred Backlogs

| Workload | Under Overload | What Must Hold |
|---|---|---|
| Payment events | Keep source unACKed or durable queue | Zero lost payments |
| End-of-day batch reports | Hold staging, block final publish | Complete chunks and validation |
| Dashboards | Show labeled stale/provisional data | Never mislabel stale data as real-time |
| Telemetry sampling | Downsample per contract | Record coverage |
| Optional enrichment | Defer optional branch, log metadata | Never fabricate lookup values |
| Background backfill | Throttle quota during peak traffic | Catch-up schedule, no starvation |

### Prioritize New Traffic or Retries?

Usually protect primary throughput so retries don't starve fresh traffic. Yet some flows must drain pending transactions before admitting new work to uphold business invariants.

Schedulers need policies for:

- Minimum reserved quotas for primary vs. retry traffic so neither starves the other.
- Pending age and remaining deadlines.
- Business priority and tenant fairness.
- Task cost and prior attempts spent.
- Routing expired work to correction/backfill rather than useless live calls.
- Ramping retry quotas up gradually when breakers recover.

Always favoring primary permanently leaves E02 **DEFERRED forever** even after recovery. Always favoring retries can time out new arrivals and trigger fresh storms. Track both new logical throughput and **oldest deferred age**.

### Capacity Planning Remains Essential

If long-term arrival rates outpace sustainable capacity, backlogs grow under every backoff curve. Add capacity, optimize normalize/filter/join/bulk writes, trim redundant work per contract, or throttle ingress.

Adding workers helps CPU shortages yet hurts DB contention. Bigger batches cut round-trips yet hold locks longer and raise rollback costs. Measure **end-to-end committed goodput** and tail latency, not raw events read/second.

## 16. Post-Commit Failures and Idempotent Effects

Tricky scenario:

1. Worker sends payment E01 to the database.
2. Database **commits successfully**.
3. Connection drops before the ACK returns.
4. Worker sees a timeout and retries.

If code runs:

~~~sql
UPDATE daily_summary
SET total_amount = total_amount + 100.00
WHERE summary_date = :day;
~~~

E01 gets added twice. **Exponential backoff and jitter cannot fix exactly-once semantics**; idempotency is required.

### Recording Facts by Logical Identity

Protocol sketch:

~~~text
BEGIN TRANSACTION
  check/insert canonical payment by stable event identity
  if identical event already exists:
      confirm replay; do not apply second effect
  if same event identity but different payload:
      record conflict; do not silently overwrite
  if event is new:
      apply derived aggregate or record outbox event
  record durable source decision/progress where feasible
COMMIT
~~~

This is pseudocode; exact syntax, transaction scope, and uniqueness depend on your DB. For corrections/updates/deletes, track business versions, deltas/retractions, and history rather than treating all updates as replays.

Persisting immutable facts by `eventId` and rebuilding/merging aggregates from unique facts avoids repeated additive updates. Stateful streaming additionally needs consistent checkpoints and safe output revisions.

### Transactional Outbox

When writing to a DB and emitting a downstream message, write an **outbox row inside the same transaction**. An independent publisher dispatches outbox rows using budgets/jitter and tracks delivery.

If the publisher delivers and loses the ACK, it resends; consumers must stay idempotent by `operationId`. **Never hold DB transactions open across HTTP retries**, as long locks and connections worsen congestion.

Idempotency keys must stay constant across attempts with explicit source/tenant/operation scope; never mint fresh UUIDs per retry or key solely by amount (two distinct valid payments can share the same amount).

## 17. Metrics, Alerts, and Tuning Retry Policies

A system boasting “90% retry success” can still choke the sink: track outbound attempts, actual completed logical operations, and latency growth.

| Metric | Meaning | Pitfall to Avoid |
|---|---|---|
| `primary_attempts_total` | Initial send per defined delivery/operation | Don't confuse with unique business events |
| `retry_attempts_total` | Extra attempts generated | Don't confuse with successful retries |
| `retry_amplification_ratio` | `(primary+retry)/primary` | Guard against 0 denominator |
| `retry_budget_tokens_available` | Remaining tokens | Per-worker counts miss global view |
| `retry_budget_rejected_total` | Retries denied due to empty budget | Don't classify as invalid input |
| `retry_queue_depth` | Pending/deferred tasks | Pair with oldest age |
| `retry_oldest_age_seconds` | Longest-unresolved event | Detects starvation |
| `dependency_request_rate` | Requests/s hitting sink | Separate primary vs. retry |
| `dependency_goodput` | Logical operations committed/s | Differs from attempt QPS |
| `dependency_error_rate{reason}` | 429, 503, timeout, conflict... | Keep reason cardinality bounded |
| `dependency_latency_seconds` | p50/p95/p99 request latency | Separate queue vs. service time |
| `dependency_inflight_requests` | Calls waiting/running | Prevent unbounded growth |
| `circuit_breaker_state` | CLOSED/OPEN/HALF_OPEN | Not a business status |
| `concurrency_limit` / `queue_capacity` | Active enforced caps | Compare against demand/load |
| `source_lag` / `committed_next_offset` | Source progress | Never measure only fetched offset |
| `checkpoint_duration_seconds` | Time to snapshot state/progress | Long checkpoints worsen stalls |
| `outbox_pending_count` | Committed effects awaiting dispatch | Retry with controls |
| `dead_letter_total{reason}` | Policy-rejected unprocessable items | Must stay traceable and fixable |
| `deferred_operations_total` | Unfinished events due to budget/deadline | Never declare job complete |

### Reconciling Attempts in the Fixture

Across Section 8's 7 messages:

- **5** valid `PAID` deliveries reached the sink at least once (initial E01, E02, E05, replay E01, E06).
- **3 retries** called the sink.
- Total calls = **5 + 3 = 8**, giving a fixture retry amplification ratio of:

\[
R=\frac{8}{5}=1.6.
\]

- There are **4** valid `PAID` business IDs (E01, E02, E05, E06), yet only **3** newly committed at simulation end; E02 stays pending.
- 1 replay was confirmed at the sink; E01's logical effect did not double-count.

This cleanly separates **traffic attempts**, **message deliveries**, and **business effects**. The fixture's 8/5 ratio is not a target metric: it illustrates how bounded retries still raise call volume while pending events must never count as succeeded.

### When to Alert

Alerts should not fire solely on a static `retry_count`. Watch combined signals:

1. Error/429/503 rates rise **and** committed goodput drops.
2. Retry amplification ratio rises **and** latency/queues grow.
3. Circuit stays OPEN too long or HALF_OPEN probes fail repeatedly.
4. Deferred backlog age breaches SLA even after primary throughput recovers.
5. Source lag climbs rapidly due to sink slowdown.
6. Connection pools saturate, checkpoint durations jump, and timeouts persist.

When alerted, inspect upstream arrival rates, sink capacity, and how retries reshape total QPS before blindly adding workers or widening pools.

### Cardinality and Privacy

Never use `eventId`, `orderId`, `customerId`, or raw payloads as metric labels, which explodes cardinality and leaks data. Record `logicalOperationKey` details in access-controlled logs/audits; use bounded `reasonCode`, dependency, stage, tenant tier, or partition tags for metrics.

## 18. Test Suite for Preventing Congestion Amplification

### 18.1. Data and Retry Policy Tests

| Test Case | Simulated Fault | Required Result |
|---|---|---|
| E01 fails twice then succeeds | 503, 503, OK | 3 calls; 2 retries; 1 effect |
| E02 always returns 429 | Has Retry-After | Honors budget/deadline; DEFERRED when exhausted |
| E03 `amount=abc` | Deterministic parse error | INVALID, 0 sink calls |
| E04 `PENDING` | Valid outside metric | FILTERED, 0 sink calls |
| Exact E01 replay | Same eventId and payload | REPLAY, no extra payment written |
| Same eventId, different amount | Conflict at sink/inbox | Reports conflict, never treats as duplicate |
| Max attempts=3 | Sink always returns 503 | Never issues 4th attempt |
| Budget=0 | Primary fails once | Zero retries, zero lost events |
| Retry-After exceeds deadline | 429 demands long wait | Defers instead of sleeping past deadline |
| Synchronized Retry-After | 10,000 rate-limited clients | Jitter/rate limiter avoids simultaneous wave |
| Timeout after DB commit | Lost ACK | Idempotent retry, one logical effect |
| HTTP 400 schema error | Same payload | Never retries same error infinitely |
| Source event redelivery | Lost ACK | Dedup/unique key, zero double counting |
| Quarantine sink fails | Error writing INVALID | Doesn't ACK as safely stored |
| Input snapshot changes | Retrying stale chunk | Blocked or replanned by version |
| Worker interrupted in wait | Cancel/shutdown | Halts attempts, preserves safe progress |
| Circuit OPEN | Unhealthy dependency | Skips unnecessary calls, keeps deferred |
| HALF_OPEN single probe | Dependency just recovered | Never flushes whole backlog at once |
| Scale workers 5→50 | Old per-worker budgets | Global rate doesn't scale 10× past quota |
| 3-tier nested retries | 3 attempts per tier | Budget controlled across call tree |
| Two workers on same `taskKey` | Lease transfers owner | Stale epoch fenced out |
| Batch C1 fails, C2 commits | Disjoint commit ranges | Frontier stays behind C1 |
| Late event after window finality | Retry succeeds with old eventTime | Late side output/correction, never mutates finalized window |
| Sink recovers with huge deferred backlog | Millions of due tasks | Throttled drain, quotas, and fairness |
| Poison event in DLQ | Broken payload | Never loops endlessly back to sink |

### 18.2. Phased Fault Injection

To verify post-crash outputs:

1. Crash before first sink attempt.
2. Crash after partial sink write prior to transaction commit.
3. Crash after COMMIT before ACK.
4. Crash after writing retry queue before committing source cursor.
5. Crash after committing cursor before writing retry queue in an intentionally flawed design: test must **expose event-loss risk**.
6. Crash while worker sleeps in backoff.
7. Timeout while circuit is HALF_OPEN.
8. Rebalance leaving old and new tasks overlapping.
9. Sustained 503 sink failures followed by recovery.
10. Replay same input snapshot and compare logical outcomes before/after.

### 18.3. Count and Monetary Invariants

For the fixture:

\[
N_{\mathrm{raw}} =
N_{\mathrm{committedNew}}+
N_{\mathrm{replay}}+
N_{\mathrm{filtered}}+
N_{\mathrm{invalid}}+
N_{\mathrm{deferred}}
=3+1+1+1+1=7.
\]

\[
N_{\mathrm{sinkCalls}}
=
N_{\mathrm{primarySinkCalls}}+
N_{\mathrm{retrySinkCalls}}
=5+3=8.
\]

\[
\mathrm{committedValueUSD}=100+50+25=175.
\]

If E02 later delivers **once logically**, confirmed unique `PAID` payments reconcile to:

\[
\mathrm{reconciledValueUSD}=175+40=215.
\]

**Never compare today's 175 simulation output against the 215 oracle and call it a calculation bug**: the 40 gap is explained by DEFERRED. Conversely, **never mark the report complete** while E02 remains pending.

### 18.4. Load Testing Under Faults

Phased load test plan:

| Phase | Control | Measure |
|---|---|---|
| Baseline | Healthy sink, few errors | Goodput, p95, queues |
| Degradation | Cut sink capacity, inject 429/503s | Retry ratio, breaker, deadlines |
| Sustained outage | Sink unavailable | Bounded memory, budgets, source lag |
| Partial recovery | Sink returns at 30% capacity | HALF_OPEN probes and ramp-up |
| Full recovery | Initial capacity restored | Drain time, fairness, oldest deferred |
| Fault injection | Lost ACKs, crashes, duplicate tasks | Zero loss / zero double counting |
| Long-term capacity overload | Arrival > sustainable goodput | Backpressure/admission holds, never claims completeness |

A safe system intentionally throttles short-term throughput to protect sinks and source progress. **Success is not peak attempts**, but logically committed goodput, SLA latency, and post-recovery correctness.

## 19. Lab Exercises: From Model to Implementation

### Exercise 1 — Compute Amplification

Given 1,000 logical operations/second, 20% independent per-attempt failure probability, and max 3 attempts: compute expected total attempts and compare against a 1,100 attempts/second sink capacity.

**Pass when:** you report 1,240 attempts/second, 140 excess load, and explain why fixed error probability understates overload feedback loops.

### Exercise 2 — Compare Backoff With and Without Jitter

Suppose 100 clients all hit 503. With base 200 ms and cap 3,200 ms, simulate 5 retries. Compare resend distributions without jitter vs. full jitter.

**Pass when:** you explain why jitter cuts synchronized peaks without reducing total attempts on its own.

### Exercise 3 — Run the Java 17 Fixture

Run `RetryStormProtectionDemo` with 3 retry tokens. Raise budget to 4 and observe E02 (still returning 429) makes more attempts yet still does not count as COMMITTED.

**Pass when:** outcomes, attempts, and logical effects stay distinct, and total money never scales with sink call count.

### Exercise 4 — Switch Retryable to Permanent

Modify the sink so E02 returns `INVALID_SCHEMA` instead of 429. Adjust error classification to stop retrying bad payloads.

**Pass when:** retry count drops and the event quarantines or fails terminally rather than deferring on budget exhaustion.

### Exercise 5 — Deadlines and Retry-After

Given `Retry-After=10 seconds` yet 2 seconds remaining on the operation deadline: design a DEFERRED branch and durable retry queue so threads don't sleep 10 seconds on expired calls.

**Pass when:** no retry token is spent on attempts impossible before the deadline, and source is never ACKed without durable handoff.

### Exercise 6 — Batch With Failed Middle Chunk

Given C0 and C2 COMMITTED, C1 DEFERRED, and C3 STAGED: compute the contiguous frontier and design a retry plan avoiding re-running valid chunks.

**Pass when:** frontier is 500, C1 is not skipped, and incomplete reports are blocked from publishing.

### Exercise 7 — Streaming and Late Events

A `20`-amount event for window W0 arrives before finality yet hits repeated sink timeouts. When retries succeed after finality, design late handling/correction alongside checkpoints and idempotent outputs.

**Pass when:** the event never double-counts and event-time window policies hold.

### Exercise 8 — Distributed Budgets and Circuit Breakers

Implement 20 workers sharing one dependency cap, using per-worker semaphores, a dependency-wide retry budget, and a HALF_OPEN breaker with tiny probes. Trigger an outage then recover.

**Pass when:** scaling worker counts does not multiply total retry QPS, and deferred backlogs drain controllably without starvation.

### Exercise 9 — Lost ACK After Commit

Simulate DB committing E01 followed by a client timeout. Retry with the same idempotency key and verify unique constraints/transactions. Test same ID with a different amount.

**Pass when:** identical replays don't add money again, while differing payloads trigger conflict detection.

## 20. Checklist to Prevent Retry Storms in DATA_PROCESSING

- [ ] Separate logical operations, primary attempts, retry attempts, and committed effects.
- [ ] Classify errors: retryable, permanent, business rejection, cancellation, and unknown outcome.
- [ ] Never retry schema errors or poison messages endlessly.
- [ ] Enforce per-operation max attempts and overall deadlines.
- [ ] Align connect/read/request timeouts with remaining deadlines.
- [ ] Use exponential backoff **with caps and jitter**.
- [ ] Treat `Retry-After` as a minimum floor to avoid client waves colliding.
- [ ] Enforce retry budgets capping total extra load.
- [ ] Scope budgets broadly by dependency so scaling workers doesn't multiply retries.
- [ ] Enforce concurrency limits, bounded queues, and backpressure.
- [ ] Use OPEN/HALF_OPEN/CLOSED circuit breakers with limited probes and gradual ramp-up.
- [ ] Never unleash the entire backlog at once upon recovery.
- [ ] Use fair scheduling, primary/retry quotas, and anti-starvation rules.
- [ ] Persist retry queues / deferred tasks with status, deadlines, aging, and durable storage.
- [ ] Never commit source progress past DEFERRED events without safe durable handoffs.
- [ ] Quarantine bad inputs with durable reasons and source identities.
- [ ] Keep `eventId` / `taskKey` / idempotency keys stable across every attempt.
- [ ] Handle lost ACKs via sink upserts/transactions without double counting.
- [ ] Fence worker handoffs via leases/epochs to block stale writers.
- [ ] Retry batches by chunk/range instead of rerunning partially committed jobs.
- [ ] Keep streaming state checkpoints and source positions consistent with the sink.
- [ ] Handle late events, watermarks, window finality, and corrections per policy.
- [ ] Never hold DB transactions/locks/connections open across retry backoff sleeps.
- [ ] Stop attempts on cancellation/interrupts and close owner resources cleanly.
- [ ] Monitor retry amplification, goodput, latency, backlog age, 429/503s, and circuit state.
- [ ] Test outages, recoveries, post-commit timeouts, worker rebalances, and source replays.
- [ ] Reconcile by `eventId` and output revisions, not attempt counters.
- [ ] When long-term arrivals exceed capacity, plan capacity/admission instead of expecting retries to save the system.

**Key takeaway:** Retries recover **transient errors**, yet unchecked retries turn minor hiccups into **congestion amplification loops**. In DATA_PROCESSING, coordinate **jittered backoff, retry budgets, deadlines, circuit breakers, bounded concurrency, backpressure, and durable retry queues** while preserving **event identity, checkpoints, source progress, and idempotent sinks** so throttling never loses data or double-counts. A sound pipeline maximizes **accurately committed business outcomes**, not attempt counts — with measurable, verifiable latency, completeness, and recovery.
