# Setting Timeouts and Limits per Stage

> **Load Regulation · DATA_PROCESSING** — A data pipeline typically passes through multiple stages: source reading, normalization, validation, filtering, enrichment via joins, grouping/aggregation, and writing results. If one stage reads slowly, a reference service stalls, or the sink stops responding, pending tasks can grow until threads, connections, RAM, and state are exhausted. The fix is not setting **one huge timeout for the entire program**. You must design **wait timeouts, execution timeouts, deadlines, concurrency limits, queue sizes, and rate limits** per stage while ensuring failures and retries do not corrupt results. This lesson belongs to the **DATA_PROCESSING** module: designing normalization, filtering, transformation, join, and aggregation pipelines with Java Collections / Stream API, distinguishing batch, streaming, and distributed processing, while solving state, time windows, backpressure, errors, and result verification.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **queue wait timeout**, **execution timeout**, **end-to-end deadline**, **idle timeout**, **concurrency limit**, **rate limit**, **buffer limit**, and **retry budget**.
2. Build an **end-to-end time budget** and allocate wait/execution thresholds across stages without accidentally creating unbounded wait times.
3. Explain why increasing threads, queues, or timeouts can **worsen overload** if upstream keeps sending faster than downstream capacity.
4. Design **bulkheads**, bounded queues, admission control, token buckets, and backpressure with explicitly declared handling for rejected records.
5. Use Java 17 to express per-stage limit configs; build deterministic simulations for concurrent arrivals and reconcile success/failure branches.
6. Know the limits of `Future.get(timeout)`, `CompletableFuture.orTimeout(...)`, HTTP request timeouts, and `cancel(true)`; never equate expiring wait time with actually halting the underlying work.
7. Coordinate timeouts with **retries, idempotency, transactions, checkpoints, queue lag, and circuit breakers** without triggering retry storms or double counting.
8. Set appropriate limits for batch, streaming, window state, and distributed systems; monitor metrics to tune based on real data.

## 2. Scenario: One Slow Stage Stalls the Whole Pipeline

Consider a revenue pipeline:

```mermaid
flowchart LR
    S["Event source / file"] --> V["Parse + normalize<br/>+ validate"]
    V --> D["Dedup + filter"]
    D --> E["Enrich / join<br/>customer info"]
    E --> A["Group / aggregate<br/>by day + region"]
    A --> W["Write sink / publish"]
```

Normally:

- Normalization and validation take a few milliseconds per record.
- Enriching from cache or a customer service takes tens of milliseconds.
- In-memory grouping takes very little time.
- Writing to a database or broker takes tens of milliseconds.

However, the enrichment service can hang for 20 seconds, the sink can hit locks, or the source can suddenly spike tenfold.

If the pipeline spawns **a new thread per event** and waits on enrichment indefinitely, threads and connections get tied up. Trailing events queue up, memory grows, and checkpoints lengthen; past a threshold, workers themselves can stop serving. Poorly designed timeouts also trigger cascading failures:

```text
Downstream slow
  → in-flight rises
  → queues grow, waits lengthen
  → clients self-timeout
  → mass retries
  → downstream overloads further
  → records are duplicated or lose reconcilability
```

**Goal of load regulation:** keep the system within an operable resource envelope, report clear errors when SLAs cannot be met, and preserve data correctness even when delaying, rerunning, or compensating.

## 3. Seven Distinct Limits That Must Never Be Conflated

| Limit | Question Answered | Typical Unit | When Exceeded |
|---|---|---|---|
| **Queue wait timeout** | How long may an item wait for a processing slot? | ms, s | Reject or route to durable wait |
| **Execution timeout** | At most how long may one stage call/attempt run? | ms, s | Time out, request stop/cancel, and free resources |
| **End-to-end deadline** | By what timestamp must the entire event/request finish? | Timestamp, remaining budget | Skip unnecessary steps, report deadline exceeded |
| **Max in-flight / concurrency** | At most how many jobs execute inside a stage at once? | Request/task count | Wait in bounded queue or reject |
| **Rate limit** | How many jobs may be admitted/emitted per unit time? | records/s, requests/s | Slow down, queue, or reject per policy |
| **Buffer / batch / memory limit** | How many items/bytes/state may be retained? | items, bytes, MiB | Backpressure, spill, chunking, reject |
| **Retry budget** | How many retries may a failed item attempt within remaining budget? | count, duration, ratio | Halt retries, log error, coordinate recovery |

In addition:

- **Connection timeout:** bounds establishing a connection, distinct from executing the full HTTP request.
- **Read/idle timeout:** bounds gaps with no data/progress; not necessarily an **absolute deadline**.
- **Circuit breaker:** temporarily stops calling a failing component based on error statistics; distinct from rate limiters and timeouts.
- **Bulkhead:** isolates slots/connections across workload classes so one slow dependency cannot drain all resources.

A solid pipeline combines **multiple coordinated limits**, never substituting a single `timeoutMs` parameter for everything.

### 3.1. Distinguishing Timeout From Deadline

- **Timeout:** e.g., “an enrichment call may run at most 100 ms” measured from a specific attempt start.
- **Deadline:** e.g., “this record must complete the entire pipeline before absolute timestamp D”.

If a record already waited 70 ms in an earlier stage and only 40 ms remain until deadline, calling enrichment with a fixed 100 ms timeout **must not extend the pipeline by 100 ms**. Available budget is the smaller of the stage timeout and **remaining time until D**.

### 3.2. Waiting for a Slot Differs From Executing

An enrichment request might spend:

```text
12 ms waiting in queue for a slot
70 ms calling the actual service
15 ms waiting to write result at sink
20 ms writing sink
```

Measuring only the 70 ms enrichment call misses 47 ms of queuing and sink time. Measure **queue wait**, **active execution**, and **end-to-end latency** separately because each requires a different optimization.

## 4. Fix the End-to-End Deadline Before Picking Stage Timeouts

Suppose the operational target is processing an event within **180 ms** when resources and downstream are healthy. Set:

\[
D = t_{\mathrm{arrival}} + 180\ \mathrm{ms}.
\]

When a stage starts at `t`, remaining budget is:

\[
B_{\mathrm{remaining}}=\max(0,D-t).
\]

Available execution limit for that stage:

\[
B_{\mathrm{stage}}=
\min(B_{\mathrm{remaining}},T_{\mathrm{stage}}).
\]

If `B_remaining == 0`, do not start new work even if the stage's individual timeout looks non-zero.

### 4.1. Illustrative Policy Table

| Stage | Max Concurrent Slots | Max Queue Wait | Max Run Per Attempt | Potential Bottleneck Resource |
|---|---:|---:|---:|---|
| Validate/normalize | 2 | 10 ms | 30 ms | CPU and threads |
| Enrich/join customer data | 2 | 35 ms | 100 ms | HTTP/DB connections |
| Local group/aggregate | 1 | 15 ms | 30 ms | CPU / state locks |
| Sink write | 1 | 25 ms | 75 ms | Connections, transactions, I/O |
| **Entire pipeline** | — | Includes all queues | **Deadline 180 ms** | End-to-end SLA |

**Per-stage limits are upper ceilings, not guaranteed allocations.** The sum of execution ceilings 30+100+30+75 = 235 ms already exceeds the 180 ms deadline, even excluding queues. That is **not a contradiction**: each stage can consume only the remaining deadline. On any real path, a request cannot burn every maximum ceiling simultaneously and still meet its deadline.

If you want a stage chain to **always** finish under the deadline under clear resource assumptions, size budgets so wait + execution + overhead sums fit; real systems typically tune against latency distributions and fail fast once budget runs out.

### 4.2. Never Reset the Full Deadline at Each Stage

**Wrong:**

```text
validate  → timeout 180 ms
enrich    → timeout 180 ms
aggregate → timeout 180 ms
sink      → timeout 180 ms

Total could reach 720 ms + queue waits!
```

**Right in principle:**

```text
on ingress:
    deadline = arrival + 180 ms

before every stage:
    remaining = deadline - now
    if remaining <= 0 → DEADLINE
    effectiveStageTimeout = min(configuredStageTimeout, remaining)
```

Splitting a deadline into four equal slices is rarely optimal. Local CPU stages, external joins, and sinks have very different latency distributions, failure impacts, and retry needs.

### 4.3. Choosing the Time Source

- For **elapsed time inside one JVM**, `System.nanoTime()` fits well because it is unaffected by calendar shifts.
- `Instant.now()` fits logs/metadata and calendar timestamps; wall clocks can jump, making them unsuitable for short task durations.
- When propagating deadlines across **multiple machines**, account for clock skew, network transit, and protocol semantics. You can pass remaining budget in metadata and enforce via local monotonic clocks.
- **Event time (`occurredAt`)** is business occurrence time, **not** a clock for execution timeouts.

Never use last week's transaction event time as the baseline for today's worker execution timeout.

## 5. Concurrency Limits and Queue Wait Limits: Preventing Unbounded Queues

Suppose enrichment has **2 concurrent slots**. At one instant, 5 requests arrive together:

```text
Slot 1: E01 running
Slot 2: E02 running
Queue: E03, E04, E05 waiting
```

If waiting requests are unbounded, a spike can stack millions of items. Even if every request eventually runs, tail items wait **past the SLA before execution even begins**.

Coordinate five controls:

1. **Max in-flight:** requests currently holding expensive resources.
2. **Queue capacity:** maximum elements allowed to wait.
3. **Queue wait timeout:** items must enter a slot before this wait expires.
4. **End-to-end deadline:** even if admitted to a queue, enough useful time must remain.
5. **Rejection policy:** where rejected records go and whether they can retry.

**Queue wait timeout differs from queue capacity.** A huge queue may have free slots while new arrivals face unacceptable waits; a tiny queue may be full even when actual wait time is only a few milliseconds.

### 5.1. Little's Law for Estimation, Not SLA Guarantees

In a relatively steady system, a common relation is:

\[
L \approx \lambda W,
\]

where `L` is average work items inside the system, `λ` is average throughput, and `W` is average residence time. For instance, at 100 requests/second averaging 0.2 seconds in the system, ~**20 concurrent requests** are present.

This is a **steady-state estimate** over a consistent scope. It does not determine p99, queue limits, or burst capacity. Sizing slots also requires latency distributions, CPU/I/O ratios, downstream quotas, connection counts, and traffic variance.

### 5.2. Failing Fast Can Be Safer Than Waiting Forever

When downstream is saturated:

- **Rising wait times** leave requests with too little deadline when their turn comes.
- **Retries surge** as clients assume requests were lost.
- **Resources are wasted** executing expired work that no longer has value.
- **Critical SLAs degrade** behind low-priority work.

Failing fast with clearly classified error codes often beats “admitting everything only to fail en masse”. For zero-loss business events, **fail-fast does not mean dropping data**: keep originals in a durable broker/queue, withhold ACKs until commit, or route to a contracted retry/DLQ stream.

## 6. Rate Limits and Concurrency Limits Are Different Mechanisms

### 6.1. Rate Limiting

Suppose the customer service allows **200 requests/second**. Even with 50 idle worker slots, firing 1,000 requests at once breaches the quota. A rate limiter caps **how many calls start** per interval or average/burst rate.

Common options:

- **Token bucket:** tokens refill steadily; bucket capacity permits bounded bursts.
- **Leaky bucket:** smooths outbound pacing in certain implementations.
- **Fixed/sliding-window counters:** count requests in intervals and reject excess.
- **Adaptive limiters:** adjust based on downstream latency, errors, or load signals.

Define **what entity** a rate limit scopes to: one JVM, one tenant, one API key, or the entire cluster. A 200 req/s limit per worker **does not equal** 200 req/s at the service if 10 workers run.

### 6.2. Concurrency Limiting (*Bulkhead*)

For example, allowing at most **8 running enrichment HTTP requests** bounds **active resource-occupying calls**, not requests/second directly.

If each call takes 20 ms, 8 slots deliver vastly different throughput than when calls take 2 seconds. You need both **rate limits** and **concurrency limits** when downstream enforces both QPS quotas and connection limits.

### 6.3. Batch Size and Memory Limits

Additional caps often needed:

- `maxRecordsPerBatch`: stops one batch from overflowing RAM.
- `maxBytesPerBatch`: few rows with huge payloads still pressure memory.
- `maxPendingFutures`: bounds tasks awaiting results.
- `maxOpenConnections`: caps DB/HTTP sockets.
- `maxStateEntries` or `maxStateBytes`: bounds keyed/window/dedup state.
- `maxJoinMatchesPerKey` or fan-out alerts: stops 1:N joins from turning one record into thousands.
- `maxRetries` and total retry window: avoids amplifying load on failing sources.

**Limits must guard the truly scarce resource.** Bounding event count alone while ignoring payload bytes or fan-out still permits overload.

## 7. Enforcing Limits at the Exact Stage Boundaries

Illustrative design:

```mermaid
flowchart TB
    I["Source / broker"] --> Q1{"Ingress admission<br/>rate + buffer"}
    Q1 -->|Within budget| V["Validate/normalize<br/>2 slots, queue 10ms"]
    Q1 -->|Overloaded| R["Nack / durable wait<br/>or DLQ with reason"]
    V --> D["Dedup + filter"]
    D --> Q2{"Enrich bulkhead<br/>2 slots, queue 35ms"}
    Q2 -->|Admitted| E["Enrich/join<br/>exec ≤100ms"]
    Q2 -->|Over limit| R
    E --> A["Aggregate/state<br/>1 slot, queue 15ms"]
    A --> Q3{"Sink admission<br/>1 slot, queue 25ms"}
    Q3 -->|Within budget| W["Sink/commit<br/>exec ≤75ms"]
    Q3 -->|Over limit| R
    W --> C["Ack/checkpoint per<br/>commit semantics"]
```

**Do not treat the numbers above as recommended production defaults.** They merely illustrate mechanics; real values must come from measured SLAs, latencies, traffic, and component quotas.

### 7.1. What Must the System Record When a Stage Rejects?

Example:

```text
eventId: E08
failureStage: ENRICH
failureReason: QUEUE_LIMIT
attempt: 1
sourcePosition: topic-2/partition-1/offset-390
remainingDeadlineMs: 145
retryable: true (per policy)
```

Metadata must answer: **was the record lost**, **was it written to the sink**, **can it retry without double counting**, and **was the cause bad data or overload**.

Never write a catch-all `catch (Exception) { return null; }` that lumps invalid data, full queues, timeouts, and transaction failures into “filtered rows”.

## 8. Retry Budgets: Prevent Failures From Creating Traffic Storms

Simple retries look harmless:

```text
enrich call fails → retry immediately
enrich call fails → retry immediately
enrich call fails → retry immediately
...
```

Yet when 1,000 requests fail together due to an overloaded dependency, retrying each five times immediately multiplies traffic, preventing recovery.

Useful rules:

1. **Retry only transient-likely errors:** network timeouts, contracted 429/503s; never endlessly retry an unparseable amount.
2. **Cap attempts** and **total time**, including backoff, queuing, and calls.
3. **Exponential backoff + jitter** to desynchronize retry waves.
4. **Honor `Retry-After`** when downstream provides it and deadline allows.
5. **Do not retry if remaining budget is too small** for a meaningful attempt.
6. **Idempotency keys** or unique sink constraints so server commits after client timeouts don't duplicate writes.
7. **Circuit breakers** when failures cluster, stopping all events from hammering a crippled service.
8. **Manage retries at one owning layer** where possible to avoid multiplicative retries across stacked layers.

### 8.1. Deadlines Span Across Retries

```text
Pipeline deadline: 180ms

Enrich attempt 1: 80ms → timeout
Backoff:          20ms
Prior stages:     25ms

Max remaining time: 180 - 80 - 20 - 25 = 55ms
```

Attempt 2 **must not receive a fresh 100 ms timeout** if that breaches the deadline. Budget must also remain for aggregation and sink writes, so failing early or routing to durable retry may be more sensible.

### 8.2. Cancellation Does Not Mean Execution Stopped

When a `Future` times out, the underlying worker thread or network call **may still be running**:

- `Future.get(timeout)` only limits how long **the caller thread waits**.
- `future.cancel(true)` **requests** interruption if the task honors interrupts; it cannot forcefully abort all I/O or side effects.
- `CompletableFuture.orTimeout` completes the future exceptionally on timeout; it **does not guarantee** the underlying RPC is aborted.
- An HTTP server that already received the request can finish and commit after the client timed out.

Therefore, enforce resource caps at the library/downstream boundary and guarantee **idempotent/transactional** writes. A client timeout never guarantees no server transaction occurred.

## 9. Java 17: Simulating Deadlines and Per-Stage Limits

This practice example uses a **virtual clock** to observe a pipeline receiving concurrent arrivals **without relying on real schedulers or `Thread.sleep`**. The simulation produces reproducible numbers and illustrates boundaries, yet **does not implement thread pools, HTTP clients, real queues, or forced I/O cancellation**.

Pipeline:

```text
VALIDATE (10ms per record)
    → parse/normalize, filter, dedup
ENRICH (per-record duration)
    → join snapshot customerId → region
AGGREGATE (8ms per record)
    → prepare contribution by (day, region)
SINK (per-record duration)
    → only when commit succeeds is item added to included set
```

Enforced ceilings:

| Stage | Concurrency | Queue Wait Limit | Execution Limit |
|---|---:|---:|---:|
| VALIDATE | 2 | 10 ms | 30 ms |
| ENRICH | 2 | 35 ms | 100 ms |
| AGGREGATE | 1 | 15 ms | 30 ms |
| SINK | 1 | 25 ms | 75 ms |
| **End-to-end** | — | Included overall | **180 ms** |

An item can result in:

- `QUEUE_LIMIT` if the earliest free slot opens **after** the wait ceiling.
- `STAGE_TIMEOUT` if modeled work exceeds the stage's own execution ceiling.
- `DEADLINE` if too little time remains to finish despite fitting within the stage's individual ceiling.
- `INVALID` for bad source data, `FILTERED` if excluded from KPI, `UNMATCHED` for missing reference, or `DUPLICATE`.
- `COMMITTED` if all stages succeed within budget.

### 9.1. Sample Dataset

All `arrivalMs` values are milliseconds on a **virtual clock**, not transaction `eventTime`.

| Event | arrivalMs | enrichCostMs | sinkCostMs | Test Intent |
|---|---:|---:|---:|---|
| E01 | 0 | 40 | 20 | Success, North |
| E02 | 0 | 40 | 20 | Success, South |
| E03 | 0 | 40 | 20 | Success, bounded wait for enrich slot |
| E04 | 0 | **160** | 20 | ENRICH exceeds 100ms ceiling |
| E05 | 0 | 40 | 20 | VALIDATE queue exceeds 10ms |
| E06 | 120 | 80 | 20 | Success, South |
| E07 | 120 | 80 | 20 | Success, North |
| E08 | 120 | 40 | 20 | ENRICH queue exceeds 35ms |
| E09 | 120 | 40 | 20 | ENRICH queue exceeds 35ms |
| E10 | 300 | 40 | 20 | Amount `"bad"` → INVALID |
| E11 | 300 | 40 | 20 | CANCELLED → FILTERED |
| E12 | 300 | 40 | 20 | C99 has no region → UNMATCHED |
| E13 | 300 | 40 | 20 | Replay of E01 → DUPLICATE |
| E14 | 700 | 40 | **90** | SINK exceeds 75ms ceiling |
| E15 | 900 | **95** | **75** | SINK has less than 75ms left before deadline |
| E16 | 1100 | 40 | 20 | Success, South |

Revenue values are **integer VND**. Succeeding items: E01=100000 (Bắc), E02=80000 (Nam), E03=50000 (Bắc), E06=70000 (Nam), E07=30000 (Bắc), E16=120000 (Nam). Running total is **450000 VND** across **6 valid committed events**.

### 9.2. Standalone Java 17 Program

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.*;
import java.util.stream.Collectors;

public class StageBudgetsDemo {
    enum Decision {
        COMMITTED, INVALID, FILTERED, DUPLICATE, CONFLICT,
        UNMATCHED, QUEUE_LIMIT, STAGE_TIMEOUT, DEADLINE
    }
    enum StageCode { OK, QUEUE_LIMIT, STAGE_TIMEOUT, DEADLINE }

    record RawEvent(
        String eventId, String orderId, String customerId,
        String statusText, String amountText, String occurredAtText,
        long arrivalMs, long enrichCostMs, long sinkCostMs
    ) {}

    record Event(
        String eventId, String orderId, String customerId,
        String status, BigDecimal amount, Instant occurredAt
    ) {}

    record GroupKey(LocalDate day, String region) {}
    record Totals(long count, BigDecimal amount) {
        static Totals combine(Totals a, Totals b) {
            return new Totals(
                Math.addExact(a.count(), b.count()),
                a.amount().add(b.amount()));
        }
    }
    record Included(Event event, String region) {}
    record RowResult(Decision decision, String stage) {}
    record StageResult(StageCode code, String stage, long finishedAtMs) {}

    static final class VirtualStage {
        final String name;
        final long maxQueueWaitMs;
        final long maxExecutionMs;
        final long[] availableAtMs;

        VirtualStage(
            String name, int maxInFlight,
            long maxQueueWaitMs, long maxExecutionMs
        ) {
            if (maxInFlight <= 0 || maxQueueWaitMs < 0 ||
                    maxExecutionMs <= 0) {
                throw new IllegalArgumentException("INVALID_LIMIT");
            }
            this.name = name;
            this.maxQueueWaitMs = maxQueueWaitMs;
            this.maxExecutionMs = maxExecutionMs;
            this.availableAtMs = new long[maxInFlight];
        }

        // Simulate scheduling on earliest free slot.
        StageResult call(long readyAt, long costMs, long deadline) {
            if (costMs < 0) {
                throw new IllegalArgumentException("NEGATIVE_COST");
            }

            int slot = 0;
            for (int i = 1; i < availableAtMs.length; i++) {
                if (availableAtMs[i] < availableAtMs[slot]) {
                    slot = i;
                }
            }

            long start = Math.max(readyAt, availableAtMs[slot]);
            long queueWait = start - readyAt;

            if (queueWait > maxQueueWaitMs) {
                return new StageResult(
                    StageCode.QUEUE_LIMIT, name, readyAt);
            }
            if (start >= deadline) {
                return new StageResult(
                    StageCode.DEADLINE, name, start);
            }

            long remaining = deadline - start;
            long permittedRun = Math.min(maxExecutionMs, remaining);

            if (costMs > permittedRun) {
                // Virtual clock assumes slot is reclaimed on budget expiry.
                // In real I/O, cancellation may NOT stop the task.
                availableAtMs[slot] = start + permittedRun;

                StageCode why =
                    maxExecutionMs <= remaining
                        ? StageCode.STAGE_TIMEOUT
                        : StageCode.DEADLINE;
                return new StageResult(
                    why, name, start + permittedRun);
            }

            long end = start + costMs;
            availableAtMs[slot] = end;
            return new StageResult(StageCode.OK, name, end);
        }
    }

    static String normalize(String value) {
        return value == null
            ? null : value.strip().toUpperCase(Locale.ROOT);
    }

    static Event parse(RawEvent raw) {
        String id = normalize(raw.eventId());
        String order = normalize(raw.orderId());
        String customer = normalize(raw.customerId());
        String status = normalize(raw.statusText());

        if (id == null || id.isBlank() ||
                order == null || order.isBlank() ||
                customer == null || customer.isBlank()) {
            throw new IllegalArgumentException("MISSING_KEY");
        }
        if (!"PAID".equals(status) && !"CANCELLED".equals(status)) {
            throw new IllegalArgumentException("INVALID_STATUS");
        }
        if (raw.amountText() == null ||
                !raw.amountText().strip().matches("[0-9]+")) {
            throw new IllegalArgumentException("INVALID_AMOUNT");
        }

        BigDecimal amount = new BigDecimal(raw.amountText().strip());
        if (amount.signum() <= 0) {
            throw new IllegalArgumentException("INVALID_AMOUNT");
        }

        Instant time;
        try {
            time = Instant.parse(raw.occurredAtText());
        } catch (RuntimeException ex) {
            throw new IllegalArgumentException(
                "INVALID_EVENT_TIME", ex);
        }
        return new Event(id, order, customer, status, amount, time);
    }

    static RowResult fail(StageResult result) {
        Decision decision = switch (result.code()) {
            case QUEUE_LIMIT -> Decision.QUEUE_LIMIT;
            case STAGE_TIMEOUT -> Decision.STAGE_TIMEOUT;
            case DEADLINE -> Decision.DEADLINE;
            case OK -> throw new IllegalArgumentException(
                "NOT_A_FAILURE");
        };
        return new RowResult(decision, result.stage());
    }

    static final class Pipeline {
        private static final long E2E_BUDGET_MS = 180L;

        private final VirtualStage validate =
            new VirtualStage("VALIDATE", 2, 10L, 30L);
        private final VirtualStage enrich =
            new VirtualStage("ENRICH", 2, 35L, 100L);
        private final VirtualStage aggregate =
            new VirtualStage("AGGREGATE", 1, 15L, 30L);
        private final VirtualStage sink =
            new VirtualStage("SINK", 1, 25L, 75L);

        private final Map<String, String> regions =
            Map.of("C01", "Bắc", "C02", "Nam");

        // "Committed" differs from "attempted read": failures can retry.
        private final Map<String, Event> committedByEvent =
            new HashMap<>();
        private final List<Included> included = new ArrayList<>();

        RowResult process(RawEvent raw) {
            long deadline = Math.addExact(
                raw.arrivalMs(), E2E_BUDGET_MS);

            StageResult checked = validate.call(
                raw.arrivalMs(), 10L, deadline);
            if (checked.code() != StageCode.OK) {
                return fail(checked);
            }

            Event event;
            try {
                event = parse(raw);
            } catch (IllegalArgumentException ex) {
                return new RowResult(
                    Decision.INVALID, "PARSE");
            }

            if (!"PAID".equals(event.status())) {
                return new RowResult(
                    Decision.FILTERED, "BUSINESS_FILTER");
            }

            Event previous = committedByEvent.get(event.eventId());
            if (previous != null) {
                return new RowResult(
                    previous.equals(event)
                        ? Decision.DUPLICATE : Decision.CONFLICT,
                    "DEDUP");
            }

            StageResult joined = enrich.call(
                checked.finishedAtMs(), raw.enrichCostMs(),
                deadline);
            if (joined.code() != StageCode.OK) {
                return fail(joined);
            }

            String region = regions.get(event.customerId());
            if (region == null) {
                return new RowResult(
                    Decision.UNMATCHED, "REFERENCE_JOIN");
            }

            StageResult calculated = aggregate.call(
                joined.finishedAtMs(), 8L, deadline);
            if (calculated.code() != StageCode.OK) {
                return fail(calculated);
            }

            StageResult written = sink.call(
                calculated.finishedAtMs(),
                raw.sinkCostMs(), deadline);
            if (written.code() != StageCode.OK) {
                return fail(written);
            }

            // Demo adds to state only after SINK succeeds.
            // Production requires transactions / outbox / idempotent sink.
            committedByEvent.put(event.eventId(), event);
            included.add(new Included(event, region));
            return new RowResult(Decision.COMMITTED, "SINK");
        }

        Map<GroupKey, Totals> report() {
            ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
            return included.stream().collect(Collectors.toMap(
                row -> new GroupKey(
                    row.event().occurredAt()
                        .atZone(zone).toLocalDate(),
                    row.region()),
                row -> new Totals(
                    1L, row.event().amount()),
                Totals::combine,
                TreeMapByKey::newMap
            ));
        }

        int committedCount() {
            return committedByEvent.size();
        }
    }

    static final class TreeMapByKey {
        static Map<GroupKey, Totals> newMap() {
            return new TreeMap<>(
                Comparator.comparing(GroupKey::day)
                    .thenComparing(GroupKey::region));
        }
    }

    static RawEvent row(
        String id, String order, String customer,
        String status, String amount, long arrival,
        long enrichMs, long sinkMs
    ) {
        return new RawEvent(
            id, order, customer, status, amount,
            "2026-11-01T09:00:00Z", arrival, enrichMs, sinkMs);
    }

    public static void main(String[] args) {
        List<RawEvent> input = List.of(
            row("E01", "O101", "C01", "PAID", "100000",
                0, 40, 20),
            row("E02", "O102", "C02", "PAID", "80000",
                0, 40, 20),
            row("E03", "O103", "C01", "PAID", "50000",
                0, 40, 20),
            row("E04", "O104", "C02", "PAID", "150000",
                0, 160, 20),
            row("E05", "O105", "C01", "PAID", "20000",
                0, 40, 20),

            row("E06", "O106", "C02", "PAID", "70000",
                120, 80, 20),
            row("E07", "O107", "C01", "PAID", "30000",
                120, 80, 20),
            row("E08", "O108", "C01", "PAID", "25000",
                120, 40, 20),
            row("E09", "O109", "C02", "PAID", "15000",
                120, 40, 20),

            row("E10", "O110", "C01", "PAID", "bad",
                300, 40, 20),
            row("E11", "O111", "C02", "CANCELLED", "60000",
                300, 40, 20),
            row("E12", "O112", "C99", "PAID", "40000",
                300, 40, 20),
            row(" e01 ", "O101", "C01", " paid ", "100000",
                300, 40, 20),

            row("E14", "O114", "C01", "PAID", "45000",
                700, 40, 90),
            row("E15", "O115", "C02", "PAID", "65000",
                900, 95, 75),
            row("E16", "O116", "C02", "PAID", "120000",
                1100, 40, 20)
        );

        Pipeline pipeline = new Pipeline();
        EnumMap<Decision, Long> counts =
            new EnumMap<>(Decision.class);
        for (Decision d : Decision.values()) {
            counts.put(d, 0L);
        }

        Map<String, Long> stageFailures = new TreeMap<>();
        for (RawEvent raw : input) {
            RowResult result = pipeline.process(raw);
            counts.merge(result.decision(), 1L, Long::sum);
            if (result.decision() == Decision.QUEUE_LIMIT ||
                    result.decision() == Decision.STAGE_TIMEOUT ||
                    result.decision() == Decision.DEADLINE) {
                String key = result.decision() + "@"
                    + result.stage();
                stageFailures.merge(key, 1L, Long::sum);
            }
        }

        Map<GroupKey, Totals> report = pipeline.report();
        long reportCount = report.values().stream()
            .mapToLong(Totals::count)
            .sum();
        BigDecimal reportRevenue = report.values().stream()
            .map(Totals::amount)
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        System.out.printf(
            "input=%d committed=%d invalid=%d filtered=%d " +
            "duplicate=%d conflict=%d unmatched=%d " +
            "queueLimit=%d stageTimeout=%d deadline=%d%n",
            input.size(), counts.get(Decision.COMMITTED),
            counts.get(Decision.INVALID),
            counts.get(Decision.FILTERED),
            counts.get(Decision.DUPLICATE),
            counts.get(Decision.CONFLICT),
            counts.get(Decision.UNMATCHED),
            counts.get(Decision.QUEUE_LIMIT),
            counts.get(Decision.STAGE_TIMEOUT),
            counts.get(Decision.DEADLINE));

        stageFailures.forEach((reason, count) ->
            System.out.println(reason + "=" + count));

        report.forEach((key, totals) ->
            System.out.printf(
                "%s | %s | count=%d | revenue=%s%n",
                key.day(), key.region(), totals.count(),
                totals.amount().toPlainString()));

        System.out.printf(
            "reportCount=%d reportRevenue=%s " +
            "committedIds=%d%n",
            reportCount, reportRevenue.toPlainString(),
            pipeline.committedCount());

        long explained = counts.values().stream()
            .mapToLong(Long::longValue).sum();
        if (explained != input.size() ||
                reportCount != counts.get(Decision.COMMITTED) ||
                reportRevenue.compareTo(
                    new BigDecimal("450000")) != 0) {
            throw new AssertionError("RECONCILIATION_FAILED");
        }
    }
}
```

### 9.3. Expected Output

```text
input=16 committed=6 invalid=1 filtered=1 duplicate=1 conflict=0 unmatched=1 queueLimit=3 stageTimeout=2 deadline=1
DEADLINE@SINK=1
QUEUE_LIMIT@ENRICH=2
QUEUE_LIMIT@VALIDATE=1
STAGE_TIMEOUT@ENRICH=1
STAGE_TIMEOUT@SINK=1
2026-11-01 | Bắc | count=3 | revenue=180000
2026-11-01 | Nam | count=3 | revenue=270000
reportCount=6 reportRevenue=450000 committedIds=6
```

### 9.4. Explaining Each Result Branch

- **E01, E02, E03:** the first three events pass validation, enrich, aggregate, and sink. E03 waits for an enrich slot within the queue wait limit.
- **E04:** enrichment takes 160 ms, exceeding the 100 ms ceiling → `STAGE_TIMEOUT@ENRICH`.
- **E05:** five events arrive at virtual time 0 against only two validate slots; by E05, the earliest slot wait exceeds 10 ms → `QUEUE_LIMIT@VALIDATE`.
- **E06, E07:** arrive at 120 ms, enrich in 80 ms, and still have enough deadline left to commit.
- **E08, E09:** would wait over 35 ms for an enrich slot → `QUEUE_LIMIT@ENRICH`.
- **E10:** invalid amount → `INVALID`, skips enrich.
- **E11:** `CANCELLED` is valid, yet KPI counts `PAID` only → `FILTERED`.
- **E12:** enrichment finishes, but customer C99 is absent from snapshot → `UNMATCHED`.
- **E13:** replay of E01 with different ID/status casing yet identical normalized payload → `DUPLICATE`, not written to sink twice.
- **E14:** sink needs 90 ms, exceeding its 75 ms ceiling → `STAGE_TIMEOUT@SINK`.
- **E15:** 95 ms enrich fits under 100 ms, yet after validate + aggregate, sink has only 67 ms left before deadline while needing 75 ms → `DEADLINE@SINK`.
- **E16:** arrives after load drops and commits successfully.

**Note:** the simulation frees slots when permitted budget expires. In real systems, an uninterruptible I/O call can **still hold a connection or thread after caller timeout**. Never use simulation outputs to claim real cancellation or throughput.

### 9.5. Input and Revenue Reconciliation

```text
16 input
 = 6 committed
 + 1 invalid
 + 1 filtered
 + 1 duplicate
 + 0 conflict
 + 1 unmatched
 + 3 queue limit
 + 2 stage timeout
 + 1 deadline

QUEUE_LIMIT = 1 VALIDATE + 2 ENRICH = 3
STAGE_TIMEOUT = 1 ENRICH + 1 SINK = 2

Bắc:
 E01 100000 + E03 50000 + E07 30000
 = 180000 (3 events)

Nam:
 E02 80000 + E06 70000 + E16 120000
 = 270000 (3 events)

SUM(report.count) = 3+3 = 6
SUM(report.revenue) = 180000+270000 = 450000 VND
```

**This is in-model reconciliation:** only records succeeding through SINK enter `included`. Production needs transactions/outboxes and durable idempotency constraints; never treat “the client got no error” as proof that a unique commit happened.

### 9.6. Example Limitations to Remember

1. `VirtualStage` uses **virtual slot times** and assumes per-stage durations are known upfront. It builds no real queues, measures no real latency, and models no multi-host scheduler.
2. Inputs are ordered by `arrivalMs` and list order; the model lacks real reordering or partition concurrency.
3. Queue limits illustrate **admission by projected slot availability**, not real tasks waiting in a timer-governed queue.
4. `Pipeline` state lives in RAM; there are no checkpoints, source offsets, TTLs, or recovery.
5. `committedByEvent` dedup tracks only “committed” events in the simulation. Uncommitted retries can re-run. Real systems need journals/transactions to catch **same `eventId` with differing payloads** across attempts even before prior publishing.
6. The simulation omits retries, DLQs, circuit breakers, and token buckets. Those are additional mechanisms required in production.
7. `aggregate` uses virtual CPU cost while `Collectors.toMap` runs post-simulation; this checks eligible contributions and grouped sums rather than modeling when the database computes totals.
8. Reporting day comes from **event time** in `Asia/Ho_Chi_Minh`; deadlines measure from **pipeline ingress time**, not event time. Never confuse these two clocks.
9. If sources emit **multiple versions of the same order**, handle business versions and retractions; the example models independent payments, not a full financial ledger.
10. The code illustrates logic within STEP 4 scope; compiling, real load runs, and specialized QA belong to subsequent verification steps.

## 10. Java 17 in Production: Real Timeouts and Bounded Executors

The simulation does not replace real configurations. Below are API patterns showing **where to place limits**.

### 10.1. Bounded Thread Pool With Clear Rejection Policy

```java
import java.util.concurrent.*;

ThreadPoolExecutor enrichExecutor = new ThreadPoolExecutor(
    4,                        // corePoolSize
    4,                        // maximumPoolSize
    30L, TimeUnit.SECONDS,
    new ArrayBlockingQueue<>(100),  // bounded queue
    new ThreadPoolExecutor.AbortPolicy()
);

try {
    enrichExecutor.execute(() -> {
        // Call enrich with dedicated timeout and idempotency policy.
    });
} catch (RejectedExecutionException rejected) {
    // Log ENRICH_QUEUE_FULL, do not ACK uncommitted event.
}
```

This sets **worker count** and **max queued items**, yet **does not enforce a queue wait timeout on its own**. To reject tasks queued longer than 35 ms, record enqueue time and check before executing, or use a semaphore/admission controller.

A task can be rejected for a full queue **immediately upon submit** without waiting 35 ms. Those are two separate conditions.

### 10.2. `Future.get(timeout)` Bounds Only Caller Wait Time

```java
ExecutorService pool = Executors.newFixedThreadPool(4);
Future<Customer> future = pool.submit(
    () -> customerClient.fetch(customerId));

try {
    Customer customer = future.get(
        100, TimeUnit.MILLISECONDS);
    useCustomer(customer);
} catch (TimeoutException timeout) {
    future.cancel(true);  // requests interrupt, does not guarantee stop
    // Route to timeout/circuit-breaker/retry path.
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    future.cancel(true);
    // Stop coordinator thread per policy.
} catch (ExecutionException failed) {
    // Classify real call failure (inspect failed.getCause()).
}
```

This is an **illustrative snippet** assuming `Customer`, `customerClient`, `customerId`, and `useCustomer` exist. It is not standalone.

Crucially, if a task sits in the queue for 90 ms and runs 10 ms, `future.get(100ms)` can time out relative to caller wait start; code inside the task does not know how much deadline remains. To bound **queue time and active execution separately**, implement two distinct timestamps/checks.

### 10.3. `CompletableFuture.orTimeout` Does Not Cancel RPCs

```java
CompletableFuture<Customer> fetch = fetchCustomerAsync(customerId);

CompletableFuture<Customer> bounded = fetch.orTimeout(
    100, TimeUnit.MILLISECONDS
);
```

`orTimeout` completes the future exceptionally on timeout if still incomplete, yet **does not guarantee cancelling the underlying network call or freeing its resources**. Inspect HTTP/DB client APIs, cancellation tokens, interrupt support, and connection/request limits.

### 10.4. Java HTTP Client Timeouts

```java
import java.net.URI;
import java.net.http.*;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofMillis(300))
    .build();

HttpRequest request = HttpRequest.newBuilder()
    .uri(URI.create("https://example.invalid/customers/C01"))
    .timeout(Duration.ofMillis(800))
    .GET()
    .build();
```

- `connectTimeout` bounds **establishing a new connection** per client semantics; it is not an overall request ceiling.
- `HttpRequest.timeout` is the **per-request timeout**; it does not replace the pipeline-wide deadline.
- The numbers 300/800 ms are **API illustrations**, unrelated to the simulation's 180 ms deadline.
- In production, compute `min(requestTimeoutConfig,remainingDeadline)` and re-check across preceding/subsequent steps. Reused connections or multi-phase requests can have specific timeout semantics — read the documentation for your client version.

`example.invalid` is an illustrative domain, **not a real endpoint to call**.

### 10.5. Bulkheads With `Semaphore`

```java
import java.util.concurrent.*;

Semaphore externalSlots = new Semaphore(8);

boolean admitted = externalSlots.tryAcquire(
    20, TimeUnit.MILLISECONDS);
if (!admitted) {
    // ENRICH_SLOT_WAIT_TIMEOUT
} else {
    try {
        // Call external client with its own execution timeout
        // and remaining deadline budget.
    } finally {
        externalSlots.release();
    }
}
```

`Semaphore` can cap **concurrent calls**, yet permits must align with **actual resource occupancy duration**. Releasing a permit on caller timeout while the RPC continues running in the background lets live RPCs exceed the cap. Place limits at the layer owning the resource or wait for cancellation/cleanup completion.

## 11. Load Regulation Across Batch, Micro-Batch, and Streaming

### 11.1. Finite Batch: Coordinating Work Units

A multi-file manifest batch can set:

```text
maxFilesInFlight = 8
maxRecordsPerChunk = 10000
maxBytesPerChunk = 16 MiB
maxRetriesPerPartition = 3
stageTimeouts = ...
runDeadline = ...
```

Numbers are illustrative. If a partition is huge, split into chunks or spill to disk; preserve boundaries, `eventId`s, and source snapshots so retries neither duplicate nor skip files.

When a task exceeds its deadline:

- Do not declare the batch **COMPLETED** just because sibling workers succeeded.
- Persist `partitionId`, attempt, reason, and source position.
- Rerun the exact manifest range; never multiply partial results.
- Publish only once contracted partitions succeed and reconcile.

A batch job can run for a long time, so **run deadlines** differ from per-record or HTTP call deadlines. Never reuse 180 ms across every level.

### 11.2. Micro-Batch: Per-Batch Quotas With Continuous State

Micro-batches are consecutive finite slices. Bound:

- Input size and execution time per batch.
- Concurrent partitions/tasks.
- Allowed processing window before the next micro-batch arrives.
- State/stores, checkpoints, and sink commits across batches.
- Queued events waiting admission after a micro-batch fails.

Never let a **micro-batch timeout** lose offsets or re-add committed aggregates on retry. For updates/cancellations, adding new partials is insufficient; subtract or supersede prior contributions.

### 11.3. Streaming: Source Backpressure Can Matter More Than Timeouts

In streaming, sources emit continuously even when workers slow down. At `5000 events/s` arriving vs. `3000 events/s` processed for 10 minutes, idealized backlog grows by:

\[
(5000-3000)\times600=1\,200\,000\ \text{events}.
\]

At 1 KiB average payload, **raw payload** backlog alone reaches ~1.2 GB (decimal), excluding metadata/overhead/retries. This is an estimate, not exact RAM usage; real storage depends on compression, queue structures, and storage engines.

Common strategy: let durable sources/brokers hold messages, pause/throttle consumer polling per API, cap in-flight work, optimize or spill state, or scale resources where viable. If broker retention is shorter than catch-up time, events expire before being read; monitor **lag relative to retention**.

### 11.4. Late Data and Window State

Processing timeout **is not** a watermark. If event time is `09:02` yet workers process it at `09:20` due to queue backlog, the event belongs to event-time window `[09:00,09:05)`. Whether it updates already-emitted outputs depends on watermarks, allowed lateness, and correction policies — **not** simply waiting 18 minutes in a queue.

Pipelines handle late events via:

- Upserts/retractions to published results if state remains and contracts permit.
- Side outputs for backfilling.
- Historical regeneration from raw event logs/snapshots.
- Next-period adjustment entries per accounting rules.

Never swap processing time for event time just to “dodge” backlog-induced lateness.

## 12. Special Cases With Joins and Group State

### 12.1. External Service Joins

Each event looks up `customerId → region`. When the reference service slows:

- **Caching** cuts calls, but must be versioned/TTL-bound per reference contract.
- **Bulkheads and request rate limits** protect both upstream and downstream.
- **Circuit breakers** stop hammering a failing service.
- **Timeouts** bound individual calls.
- **Fallbacks** are valid only when semantics allow. Assigning unknown customers to “North” just to keep throughput is wrong.

A fallback cache can yield **STALE_REFERENCE** data. If KPIs require exact snapshot versions, quarantine or backfill against the right version instead of silently accepting stale lookups.

### 12.2. Stream–Stream Joins

Joining two streams means one side can arrive first and wait for the other:

```text
OrderCreated(O1, eventTime=09:00)
PaymentCaptured(O1, eventTime=09:03)
```

At least two limits apply here:

1. Business **event-time match window**, e.g., payment within 10 minutes of order creation.
2. **State/timer retention duration** awaiting the matching event, including lateness policies.

Never confuse “100 ms HTTP timeout” with “10-minute join window”. Evicting join state too early turns valid payments into unmatched records even when the system is not overloaded.

### 12.3. Group / Aggregation State

A `SUM`/`COUNT` aggregation keeps compact state per `(windowStart,region)`. With millions of keys or exact `COUNT DISTINCT`, state swells dramatically.

Bound by:

- Key cardinality and open window counts.
- State backend memory/disk budgets.
- TTLs matching allowed lateness, source replay, and correction needs.
- Checkpoint sizes and durations.
- *Hot-key* partitioning and contention.

**Truncating state when hitting quotas** corrupts outputs if required history disappears. Never solve it by random eviction; spill, scale, use side outputs, rebuild, or adopt contracted approximation algorithms with declared error bounds.

## 13. Distributed: Cluster-Wide Quotas vs. Per-Worker Quotas

Suppose enrichment permits **200 requests/second** total across a **10-worker** cluster. If each worker sets `rateLimit=200/s`, theoretical cluster load reaches **2000/s**, blowing past the real quota.

Options include:

- **Centralized/distributed quotas:** coordinator or token service with consistency and failover policies.
- **Per-partition/tenant quota slicing:** each worker gets a slice adjusted upon rescaling.
- **Adaptive concurrency:** tunes from downstream latency/errors with safety bounds.
- **Centralized bulkheads** when shared resources cannot be controlled per process.

Changing worker count without updating quotas causes overloads even while each worker “obeys its own config”.

### 13.1. Cross-RPC Deadlines and Clock Skew

Passing an absolute deadline across two hosts:

```text
Worker A: clock 200ms fast
Worker B: clock 300ms slow
```

causes the two machines to compute **different remaining budgets** from the same timestamp. Sync clocks, use protocol-supported relative deadline propagation, subtract transit/overhead margins, and enforce via local monotonic elapsed timers. Never assume host clocks match perfectly.

### 13.2. Cancelling a Stage May Leave Side Effects Intact

A sink write times out on the client after the database **committed**. A retry from another worker duplicates revenue if using unkeyed `INSERT`s. Enforce:

- Stable `eventId`/`mutationId`.
- Unique keys / conditional upserts, transactions, or outboxes.
- Idempotent changelog/aggregate delta application.
- Worker-epoch fencing when state ownership moves.
- Commit-status checks on retry rather than assuming “timeout means uncommitted”.

### 13.3. Processing Order and Per-Key In-Flight Limits

If `orderId` emits versions 1, 2, 3, parallel execution can finish **v3 before v1**. A sink applying last-write-wins by **completion timestamp** regresses state.

Enforce business version/sequence checks at the sink or partition sequentially by `orderId`, never mistaking timeouts or worker completion order for business order.

## 14. Metric Suite for Choosing Timeouts and Limits

### 14.1. Per Stage

| Metric | Purpose |
|---|---|
| `stage_active_tasks` | Tasks currently holding slots |
| `stage_queue_depth` | Queue depth |
| `stage_queue_wait_ms_p50/p95/p99` | Diagnose whether slowness comes from queuing or execution |
| `stage_execution_ms_p50/p95/p99` | Execution-time distribution |
| `stage_admission_rejected_total{reason}` | Separate queue full, wait limit, rate limit, deadline |
| `stage_timeout_total{stage}` | Identify SLA-breaking stage |
| `stage_inflight_limit_usage` | Slot usage vs. ceiling |
| `stage_rate_limited_total` | Throttling rate |
| `stage_retry_total` | Detect retry storms |
| `stage_cancellation_pending` | Tasks still running after caller timeout |
| `stage_open_connections` | Monitor real HTTP/DB client resources |
| `stage_state_bytes` | Memory/disk size of state |
| `sink_commit_conflict_total` | Concurrent commit / version conflicts |
| `event_end_to_end_ms_p99` | Evaluate end-to-end pipeline SLA |

Never lump all failures into `timeout_total`: **queue rejections**, **stage timeouts**, **deadlines**, **invalid data**, and **missing references** require distinct diagnoses.

### 14.2. Source and Output Tracking

- `source_input_total`, `committed_total`, `invalid_total`, `filtered_total`, `duplicate_total`, `unmatched_total`.
- `retry_pending_total` and DLQ/quarantine counts.
- `consumer_lag` and time remaining before broker retention expires.
- `watermark_lag`, `late_accepted_total`, `too_late_total`.
- `checkpoint_duration_ms`, `checkpoint_failures_total`.
- `aggregate_count` and `aggregate_amount` by `(metric,window,region)`.
- `result_generation` and `sink_result_version` to detect stale output overwrites.

Monitor by **tenant/partition/stage**, avoiding high-cardinality labels like `eventId`. Put `eventId` in retention-bounded, access-controlled logs/traces rather than millions of Prometheus time series.

### 14.3. Tuning Parameters From Measurements, Not p99 Alone

Suppose enrichment p99 is 90 ms; setting a 90 ms timeout **won't guarantee** a 99% success rate if queue wait isn't counted, retries occur, latency shifts with traffic, or the end-to-end SLA is tighter.

An iterative tuning loop:

1. Measure each stage's **queue wait** and **execution time** distributions.
2. Pin end-to-end SLAs, priorities, downstream quotas, and retry capabilities.
3. Set time, slot, queue, and rate ceilings matching the **global budget**.
4. Load test with bursts, tail latency, network faults, and slow sinks.
5. Verify zero event loss and zero result duplication under timeouts/retries.
6. Monitor rejection rates, p95/p99, consumer lag, checkpoints, state, and costs.
7. Roll out changes via canaries with rollback paths rather than cranking up every timeout at once.

## 15. Mandatory Pre-Production Tests

| Scenario | How to Trigger | What to Verify |
|---|---|---|
| Full queue | Send burst exceeding slots + queue | Reasoned reject/backpressure, no OOM |
| Long slot wait | Hold all slots busy | `QUEUE_LIMIT` classified distinctly |
| Stage timeout | Slow downstream past stage ceiling | Wait stops with proper cleanup/cancellation |
| E2E deadline | Multiple near-limit stages exceed deadline | Remaining stages skipped past expiry |
| Client timeout after server commit | Drop ACK after commit | Retry does not apply mutation twice |
| Retry storm | Downstream returns 503/429 en masse | Backoff, jitter, retry budget, and circuit breaker hold |
| Non-interruptible cancel | Non-interruptible request | Permits/connections never leak past quota |
| Multi-worker rate limits | Vary worker/partition counts | Total requests/s stay under cluster quota |
| Invalid payload | Bad amount/time | Data rejected cleanly, never retried as transient |
| Duplicate/replay | Same eventId/payload arrives again | Never double-counted |
| Same-ID conflict | Same ID, differing payload | Blocked/quarantined, never arbitrarily picked |
| Missing join reference | C99 absent | Never assigned arbitrary region; logged unmatched |
| Slow sink | Throttle DB throughput | Backpressure propagates, no silent event drops |
| Crash after side effect | Kill worker near commit | Offsets/state/sink recover consistently |
| Post-watermark late event | Send old eventTime after delay | Clear late/correction handling |
| Expired state TTL | Replay very old event | Contracted dedup/correction behavior |
| Batch retry | Rerun partition that already committed partial | Coordinator merges valid partial once |
| Scaling | Scale workers up/down | Quotas don't multiply; key order holds |
| Hot key | Majority of traffic hits one order/region | Skew detected; state/latency stay bounded |
| Performance regression | Larger payloads, join fan-out | Byte/state quotas still protect system |

### 15.1. Reconciling Data Under Rejections and Timeouts

In the Java example:

```text
input = committed
      + invalid + filtered + duplicate + conflict + unmatched
      + queueLimit + stageTimeout + deadline

16 = 6 + 1 + 1 + 1 + 0 + 1 + 3 + 2 + 1

SUM(report.count) = 6
SUM(report.revenue) = 450000
```

**Never fold “uncommitted due to timeout” into business-filtered counts.** With durable sources, infrastructure failures typically remain **pending retry**. Long-term reconciliation requires:

```text
sourceSeen
 = committed + permanentlyRejected + pendingRetry
   + deferred + otherMutuallyExclusiveOutcomes
```

Buckets must be explicitly defined and mutually exclusive; metrics like `lateAccepted` or `retried` are usually **tags/subsets** of a branch rather than extra counts to add on top of source totals.

## 16. Common Pitfalls

1. **“A 10-second timeout on every stage is safe.”** Total latency can blow past SLA many times over.
2. **“Future timeout means the task definitely stopped.”** Underlying I/O or servers may keep running and commit.
3. **“Bigger queues are always better.”** Deep queues inflate latency, RAM, and retries.
4. **“Adding threads fixes slow downstream.”** Exhausts connection pools and API quotas.
5. **“200/s rate limit per worker means 200/s cluster-wide.”** Total quota multiplies by workers.
6. **“Queue wait and stage execution share one timeout.”** Obscures where congestion lives and prevents targeted tuning.
7. **“Just retry on timeout.”** Immediate retries trigger load storms.
8. **“Timed-out requests definitely never wrote to DB.”** Side effects may already be committed.
9. **“Drop old event-time items to cut volume.”** Corrupts historical reports.
10. **“Return a default region when HTTP enrichment fails.”** Fallbacks corrupt group keys.
11. **“In-RAM dedup suffices across restarts.”** Non-durable state is lost on crashes.
12. **“Row limits alone suffice without byte/size caps.”** One huge row can consume massive RAM.
13. **“A bounded thread pool includes a queue wait timeout.”** Queue capacity and wait timeout are distinct.
14. **“Timeout == watermark.”** Processing deadlines differ from event-time progress.
15. **“Each partition succeeded, so the whole batch succeeded.”** Full-scope reconciliation is still mandatory.
16. **“Every exception is retryable.”** Permanent data errors and infra faults need different paths.
17. **“One `AtomicLong` makes a parallel pipeline correct.”** Ignores dedup, versions, and transactions.
18. **“Look only at average latency.”** Tail latency, queue waits, and saturation expose bottlenecks.
19. **“Measure only succeeded events.”** Misses rejections, timeouts, pending items, and impacted money.
20. **“Raise wait times until errors disappear.”** Masks outages and tanks throughput.

## 17. Practice Exercises

1. Explain the difference between `queueWaitTimeout=20ms`, `executionTimeout=100ms`, and `endToEndDeadline=180ms`; if a task already waited 90ms, may it still run for 100ms?
2. A stage has 2 slots, each request takes 80ms, and 5 requests arrive together. Sketch the wait timeline and identify which tasks exceed `queueWaitLimit=35ms`.
3. Why can the sum of individual stage timeouts exceed the pipeline deadline? What guard prevents actually exceeding the deadline?
4. A client times out at 100ms while the server commits to the DB at 0.12 seconds. What constraints must retries obey to avoid double writing?
5. With 5,000/s arriving and 3,000/s processed for 10 minutes, compute idealized backlog growth and state the assumptions behind that calculation.
6. Distinguish requests/s rate limiting from in-flight concurrency limiting. When are both required?
7. An external service permits 200 requests/s cluster-wide across 10 workers. Design quota management that does not multiply when scaling out.
8. In the Java program, why is E05 rejected at VALIDATE while E08/E09 are rejected at ENRICH?
9. Why does E15 fail with `DEADLINE@SINK` even though `sinkCostMs=75` fits within the sink's individual ceiling?
10. Recompute North/South revenue from the six committed events. Which events may retry due to infrastructure faults without contributing to the report yet?
11. If ENRICH's `maxQueueWaitMs=35` drops to 15ms, how do committed results change? Rebuild the timeline.
12. If E14 hits a sink timeout while the real DB actually committed, why does omitting E14 from the simulation's `included` set not fully capture production state?
13. Classify `INVALID_AMOUNT`, `QUEUE_LIMIT`, `STAGE_TIMEOUT`, and `UNMATCHED_REFERENCE` as retryable, permanent, or deferred, and explain exceptions driven by source contracts.
14. Propose row, byte, key-cardinality, and fan-out limits for a pipeline joining orders–items–promotions.
15. Write pseudocode propagating one deadline across `validate→enrich→aggregate→sink`, ensuring every call receives `min(stageLimit,remaining)`.
16. Design metrics separating p99 queue wait from p99 active execution, and state remedies when each metric spikes.
17. On `Future` timeout, how can `cancel(true)` fail to stop an HTTP call? Should semaphore permits release before the real RPC completes?
18. A 20-partition batch has 1 partition time out while 19 write partials. What must happen before publishing the report?
19. A stream receives a late event with an old event time and current processing time. Is it dropped by pipeline timeouts or watermarks? Which clock does each use?
20. Design a stress test with 10× bursts, 503s, slow sinks, retries, and failover. Which metrics/invariants prove zero OOM, zero data loss, and zero duplication?
21. If dedup state TTL is 24 hours yet backfills can re-run after 7 days, what extra mechanism preserves idempotency?
22. A hot key stalls one partition while the cluster has plenty of idle CPU. Why might adding global threads fail to help? What strategies preserve key/state correctness?
23. Build a policy table for all four stages: queue ceiling, execution ceiling, max in-flight, retry budget, failure action, and metrics.
24. If a job groups revenue using `ZoneId.systemDefault()`, how does moving workers to a host in another timezone affect reconciliation?
25. Why do timeout, queue, and rate limits only solve **operational stability**, whereas data correctness still requires dedup, join cardinality control, retractions, checkpoints, and versioned sinks?

**Takeaway:** **Setting timeouts and limits per stage** means separately managing slot wait times, execution durations, concurrent work, intake rates, buffers/state, and retries — all governed by an **end-to-end pipeline deadline**. Caller timeouts do not prove tasks or side effects stopped, requiring genuine cancellation, idempotency, and consistent commit protocols. In **DATA_PROCESSING**, from Java Collections / Stream API to batch, streaming, and distributed pipelines, bound load at exact boundaries, propagate backpressure where needed, separate event time and window semantics from processing deadlines, classify errors transparently, and reconcile **source counts, pending retries, committed records, and published aggregates**.
