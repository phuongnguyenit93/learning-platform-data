# Speed Mismatch Between Source, Processor, and Sink

A payment service emits **12,000 events/second** into a Java pipeline. The normalization, filtering, and grouping stage processes **10,000 events/second**, but the database at the end can only durably write results equivalent to **7,000 events/second**. During the first few minutes, the system may appear to be running fine: CPU is not high yet, APIs still respond, and many events have been accepted into queues. However, **the amount of unfinished work is growing**. Without load regulation, queues will fill up, heap usage will rise, GC pauses will lengthen, timeouts will appear, and retries may amplify the load even further.

This scenario belongs to the topic **“Speed Mismatch Between Source, Processor, and Sink”** in the **Load Regulation** chapter of the **DATA_PROCESSING** module. In a pipeline that normalizes, filters, transforms, joins, groups, and aggregates using **Java Collections and the Stream API**, we need to distinguish speeds at each boundary, identify the real bottleneck, bound buffers, propagate **backpressure**, preserve correctness under retries, and reconcile received, processed, and committed events.

No optimization trick can simultaneously allow an unbounded source emission rate, keep the entire backlog in finite RAM, and force a slow sink to always keep up. If incoming load **exceeds serving capacity for a long enough period**, the system must **slow down the source, increase capacity, buffer durably within a budget, change the processing plan, or apply a documented rejection policy**.

## 1. Three Speeds Are Not One Speed

Consider a simple path:

```mermaid
flowchart LR
    A["Source / broker"] -->|"λ: offered events"| B["Bounded input queue"]
    B --> C["Validate → normalize → filter → group/join"]
    C -->|"μp: processing results"| D["Bounded output queue"]
    D --> E["Sink: DB / log / object storage"]
    E -->|"μs: durable writes"| F["Committed results"]
    D -. "Backpressure" .-> C
    B -. "Backpressure" .-> A
```

Notation over a fixed measurement interval:

- `λ` (*arrival rate*): the rate of events **the input source wants to offer**, for example 12,000 events/s.
- `μp` (*processing capacity*): the steady processing capacity of the processing stage, measured in **events/s for that exact workload**.
- `μs` (*sink capacity*): the durable output write capacity, converted to the **equivalent number of source events per second** under defined conditions.
- `q_in`: number of events waiting for the processor.
- `q_out`: number of decisions/results waiting for the sink.
- `B_in`, `B_out`: finite capacity of each queue, which should have both **record count and byte limits**.

**Unit note:** it is not always accurate to say “the sink writes 7,000 rows/s, equivalent to 7,000 events/s”. A source event might be filtered out, routed to a quarantine branch, joined into multiple results, or combined into a partial. Therefore, we must determine the conversion ratio **output records per input event**, as well as the cost per write. In the model above, `μs` has already been **converted to input events/second**; without conversion, rates in different units cannot be subtracted directly.

### 1.1. The Bottleneck Determines Long-Term Throughput

For a sequential pipeline path with steady cost, long-term completion throughput is approximately:

```text
effectiveThroughput <= min(
    sustainableSourceAdmission,
    processorCapacity,
    sinkEquivalentCapacity
)
```

This is a **directional upper bound**, not a throughput guarantee equation. In practice, there are also serialization, lock contention, I/O, errors/retries, commit overhead, and batching effects.

| Scenario | Source Rate | Processor | Equivalent Sink | Main Symptom |
| --- | ---: | ---: | ---: | --- |
| Balanced with spare capacity | 5,000/s | 8,000/s | 7,000/s | Queues can absorb bursts and drain back down |
| Slowest processor | 12,000/s | 7,000/s | 10,000/s | `q_in` grows first |
| Slowest sink | 12,000/s | 10,000/s | 7,000/s | `q_out` fills first; pressure propagates back to `q_in` |
| Source below capacity | 2,000/s | 10,000/s | 8,000/s | Workers have idle time; not necessarily an error |
| Complete sink failure | 6,000/s | 10,000/s | 0/s temporarily | Output queue fills, processor must stop/slow down, source is also throttled |

**Do not look only at processor CPU.** If the processor is waiting on the sink, low CPU may be a symptom of a write bottleneck, not a sign that worker count should be reduced or that processing is idle and useless.

### 1.2. Events Pass Through Multiple States

An event can be at one of the following milestones:

```text
SOURCE_BACKLOG  (source still holds it, not yet handed to consumer)
    ↓
ADMITTED        (placed into a queue or defined inbox)
    ↓
PROCESSED       (data decision / temporary result computed)
    ↓
SINK_COMMITTED  (decision/result and audit trail are durable)
    ↓
SOURCE_COMMITTED (corresponding source progress is committed)
```

**`PROCESSED` does not automatically mean `SINK_COMMITTED`.** The processor may have computed the correct total amount in RAM but crashed before writing to the database. **`ADMITTED` does not automatically mean durably stored**, unless the ingress contract explicitly states that admission is written to a durable inbox/log. Never declare “all processed” just because the number of polled rows equals the number of source-emitted rows.

## 2. How Does Speed Mismatch Create Backlog?

If the source offers at rate `λ` and the downstream tier can serve at `μ` during a steady period, when `λ>μ` and there is enough data to process:

```text
backlogGrowthRate ≈ λ - μ
backlogAfter(t)  ≈ backlogAtStart + (λ - μ) × t
```

Example:

```text
λ = 12,000 events/s
μp = 10,000 events/s
μs = 7,000 events/s
final bottleneck: μ = 7,000 events/s (converted)

backlog grows ≈ 5,000 events/s
after 60 seconds ≈ 300,000 unfinished events
after 5 minutes ≈ 1,500,000 unfinished events
```

If each waiting event takes **600 bytes** on average, 300,000 events correspond to about **180 MB of data** as a rough estimate, excluding queue overhead, `String`, buffers, objects, state, and GC headroom.

This is **unfinished work across the entire system**, **not necessarily** the number of events still inside the JVM. With proper backpressure, a large portion of the backlog can be held at the **broker or storage**, while RAM queues remain bounded.

### 2.1. Once the Queue Is Full, the Growth Moves Elsewhere

With a queue of capacity `B=10,000`, the producer stage must not keep adding items once the queue is full. If the processor/sink can only accept 7,000 events/s while the source wants to send 12,000, one of the following directions is needed:

1. **Slow down / pause feeding data** from a source capable of retaining backlog.
2. **Route data into a durable queue/spool** with capacity, retention, and recovery policies.
3. **Increase processing/write capacity** if the bottleneck can be scaled.
4. **Reject with feedback** so the producer retries according to contract.
5. **Drop or sample data** only for data types where loss is allowed by business rules and recorded by metrics.

Simply increasing `-Xmx` or raising RAM queue capacity from 10,000 to 100,000 during sustained `λ>μ` **only delays when the queue fills**. The sink's maximum completion rate remains unchanged.

### 2.2. Wait Time Usually Rises Before OOM Occurs

Even before hitting memory limits, customers may see data delayed by several minutes. The smaller the output rate is compared to the input rate, the longer events at the tail of the queue must wait.

In a **steady-state system** with a sufficiently long observation window and consistently defined boundaries, **Little’s Law** states:

```text
L ≈ λ_completed × W

L: average number of jobs in the system
λ_completed: average completion throughput
W: average time a job spends in the system
```

For example, if steady at 2,000 events/s and there are on average 6,000 events in the waiting/processing scope, the average time corresponds to about **3 seconds**. **Do not directly apply this steady-state formula to an unboundedly growing backlog**, because the system is not in steady state; nor should an average ratio be used to dismiss the p99 latency of stuck events.

### 2.3. Bursts Differ From Sustained Overload

| Load Pattern | Characteristics | Handling Approach |
| --- | --- | --- |
| **Short burst** | Source suddenly spikes 5× for a few seconds then drops | Bounded queue, batch write, absorb burst and measure drain time |
| **Sustained overload** | `λ>μ` for minutes/hours | Throttle source or increase sustainable throughput |
| **Temporary sink outage** | `μs≈0` during maintenance/failure | Pause upstream, durable storage within budget, retry with backoff |
| **Hot key** | One partition receives 80% of events, others idle | Partial combine, suitable keyed partitioning, avoid skew |
| **Long-tail payload** | A few very large/CPU-heavy records | Bound bytes/time, classify by size, test p99 |
| **Retry storm** | Failures cause attempt counts to surge | Backoff+jitter, retry budget, appropriate circuit breaker |

A system designed only around **daily average rate** easily fails under bursts, hot keys, or sink disconnections even when the daily total does not exceed capacity.

## 3. Distinguishing Queuing, Backpressure, Rate Limiting, and Load Shedding

These terms often go together but solve different problems.

| Mechanism | Action | Is Data Lost? | Things to Watch Out For |
| --- | --- | --- | --- |
| **Buffer/queue** | Temporarily holds work before a slow stage | No, if stored properly and not overflowing | RAM queues are bounded and not durable across crashes |
| **Backpressure** | Downstream signals upstream to slow/pause input | Not intended to drop data | Signal must propagate to a point that can slow down or hold the source |
| **Rate limiting** | Caps the rate of requests entering the system | Protocol-dependent, may reject | Producer must know how to retry/slow down |
| **Batching** | Groups multiple events into one operation | Not inherently | Can increase sink throughput but increases per-event latency |
| **Load shedding** | Proactively drops part of the work | **May lose data** | Only use when permitted, with transparent logging/responses |
| **Autoscaling** | Adds worker resources | Not directly | Useless if the sink or a hot key remains the bottleneck |
| **Durable spool/inbox** | Offloads backlog to more durable storage | No if retention/commit are guaranteed | Disk, I/O cost, and retention are still finite |

### 3.1. Backpressure Is an Upstream-Directed Signal

```mermaid
sequenceDiagram
    participant S as Source
    participant Q1 as Input queue
    participant P as Processor
    participant Q2 as Output queue
    participant DB as Sink
    S->>Q1: Send batch
    Q1->>P: Deliver event
    P->>Q2: Enqueue result
    Q2->>DB: Write
    DB-->>Q2: Slow write / no remaining capacity
    Note over Q2: Output queue reaches limit
    Q2-->>P: Reject new items / wait
    Note over P,Q1: Processor cannot drain input queue
    Q1-->>S: Input queue full, slow/pause intake
```

If you only place an `ArrayBlockingQueue` at Q1 while the processor keeps pushing unboundedly into an unbounded Q2, the problem is not solved; it **shifts location** to Q2. You must bound **every stage where work accumulates** or designate a durable storage stage with an explicit budget.

### 3.2. Do Not Equate “No Drops in RAM” With “No Loss Across Crashes”

`queue.put(event)` can wait until space is available and will not drop the event on its own. However, if an ACK was already returned to the producer while the event only resides in RAM, a crash can still lose data.

A safe ingestion path under a **no-loss-once-accepted** contract typically requires:

```text
Replayable source
    -> acknowledged durable inbox/log
    -> processor with state/checkpoint
    -> idempotent durable sink write
    -> commit source progress
```

**At-least-once delivery** can introduce duplicate records on retry, so a business event key and dedup/idempotent state are still needed. Backpressure signals **do not by themselves guarantee exactly-once effects**.

## 4. Three Bottleneck Locations and How to Diagnose Them

### 4.1. Source Faster Than Processor

```text
source: 10,000 event/s
processor: 6,000 event/s
sink: 9,000 event/s equivalent
```

`q_in` grows first, the processor is busy, and `q_out` may be low. Do not increase database connections if the bottleneck is JSON parsing, timestamp normalization, join lookup, or excessive object allocation. Measure each stage, reduce allocations, consider chunking, use a bounded worker pool, and check for hot locks/races/shared locks.

### 4.2. Processor Faster Than Sink

```text
source: 8,000 event/s
processor: 11,000 event/s
sink: 4,000 event/s equivalent
```

`q_out` fills up and then the processor must wait, causing `q_in` to grow as well. If the processor is busy waiting on sink `CompletableFuture.join()`, adding processing threads may only create **more results waiting to be written**. Focus on sink optimization: bulk writes, reasonable transaction batches, indexes/constraints, connection pools, IOPS limits, payload size, contention, and idempotency.

### 4.3. Stable Sink With Uneven Source Emission

A source might send 20,000 events in one second and pause for 9 seconds; average throughput is 2,000/s, but the queue still needs enough **burst absorption capacity** or throttling. Never infer from a 10-second average that a queue will never fill.

For multi-partition sources, measure **p95/p99 latency, queue depth, processing rate, and source lag per partition**, not only the system-wide average. A single stuck partition can hold all events for an important tenant.

## 5. Java Collections and Stream API: Where Are Bounds Needed?

Java collections serve different roles:

| Collection / Mechanism | Role | Warning |
| --- | --- | --- |
| `ArrayDeque<Event>` | Single-threaded FIFO queue for pipeline simulation | Not bounded automatically and not thread-safe |
| `ArrayBlockingQueue<Event>` | Multi-threaded queue with **fixed capacity** | Must handle `offer=false`, timeouts, shutdown |
| `LinkedBlockingQueue<Event>` | Multi-threaded queue, configurable capacity | Do not omit capacity; default is very large |
| `ThreadPoolExecutor` | Bounds worker count and customizes task queue | `newFixedThreadPool` can have an unbounded task queue |
| `Semaphore` | Limits total in-flight work or sink requests | Must always release permits even on exception/cancellation |
| `Map<GroupKey, Stats>` | Group state / partial aggregate | Key count can grow unboundedly without retention/spill |
| `CompletableFuture` | Coordinates asynchronous work | Creating unbounded futures still consumes RAM even with a bounded thread pool |
| `Stream` / `Collector` | Transforms, groups, aggregates a **finite set** | `sorted`, `distinct`, `groupingBy`, and `toList` can hold large state |

### 5.1. Queue Full: Do Not Ignore the Return Value

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.TimeUnit;

ArrayBlockingQueue<String> queue = new ArrayBlockingQueue<>(100);

boolean admitted = queue.offer("event-E1");
if (!admitted) {
    // Not admitted: keep at source/durable log or return retry per contract.
    throw new IllegalStateException("INPUT_BACKPRESSURE");
}

boolean admittedAfterWait =
    queue.offer("event-E2", 200, TimeUnit.MILLISECONDS);
if (!admittedAfterWait) {
    // Do not return an admission ACK if the event is not safely stored.
    throw new IllegalStateException("ADMISSION_TIMEOUT");
}
```

This example only shows how to **bound admission**, not a complete durability protocol. A successful `offer` only proves entry into the **RAM queue**. If a “durably received” ACK is required, a durable handoff must occur before sending the ACK.

### 5.2. Batching Can Speed Up the Sink, Not Cure Overload by Itself

Suppose each database call has a 4 ms round-trip and each event takes only a small fraction of serialization time. Writing events one by one can be dominated by round-trips; grouping 100 events in one transaction can significantly improve throughput. However:

- Larger batches increase **the wait time to fill a batch**, payload size, and rollback time.
- Batch writes must not hold the entire backlog in a `List` before sending.
- Databases can have **lock contention, WAL/fsync, indexes, quotas, and IOPS limits**; overly large batches can be slower than moderate ones.
- If one row in a batch fails, you must know whether **the whole batch rolls back** or partial success applies; never assume all 100 committed.
- On retry, there must be a `batchId`/`eventId` and sink upsert/idempotency so money is not added twice.

For aggregation pipelines, **partial aggregation before the sink** often reduces the number of rows to write: 10,000 events in the same group may produce a single `(GroupKey,count,sum)` record instead of 10,000 writes. However, partials must be merged correctly, duplicate partials after retry must be avoided, and this approach cannot be used if downstream requires storing **every detailed event**.

### 5.3. Distinguish Reading in Batches From Publishing Final Results

```java
// Finite batch example fitting in RAM: source must provide bounded batches.
var partial = batch.stream()
    .filter(e -> e.status().equals("PAID"))
    .collect(java.util.stream.Collectors.groupingBy(
        Event::group,
        java.util.stream.Collectors.reducing(
            java.math.BigDecimal.ZERO,
            Event::amountVnd,
            java.math.BigDecimal::add
        )
    ));
```

`partial` is the **batch figure**, not automatically the permanent total for the group. A `GroupKey` may appear in later batches, so the output needs a proper merge/update mechanism. On an unbounded stream, `collect(groupingBy(...))` cannot immediately produce final results; keyed state/windows and contract-defined triggers are required.

## 6. Java 17 Model: Slow Sink Causes Backpressure to Propagate Upstream

The following example is a **deterministic simulation by `tick` steps**, not a real-time per-second measurement. Each tick simulates three steps in order:

1. The sink completes at most **2 decisions** waiting in the output queue.
2. The processor handles at most **3 events** from the input queue, but **only when there is space in the output queue**.
3. The source attempts to supply at most **4 events**, advancing the source cursor only when an event is **actually admitted** to the input queue.

Configuration:

| Simulation Parameter | Value | Role |
| --- | ---: | --- |
| `SOURCE_PER_TICK` | 4 | Rate the source wants to offer per tick |
| `PROCESSOR_PER_TICK` | 3 | Maximum records the processor handles per tick |
| `SINK_PER_TICK` | 2 | Maximum outcomes the sink commits per tick |
| `INPUT_CAPACITY` | 5 | Maximum events waiting for the processor |
| `OUTPUT_CAPACITY` | 3 | Maximum outcomes waiting for the sink |

The source is a small immutable `List` of **14 deliveries**, to distinguish data **not yet placed into the queue** from data **already in the queue but not yet written to the sink**. In production, the source list must be replaced with a **replayable and durable** broker/log/inbox if the contract forbids event loss.

### 6.1. Data and Contract

Each delivery has `(tenantId,eventId,status,amountVnd,eventTime)`. VND amounts must be **non-negative integers**. The deduplication key is `(tenantId,eventId)`: the same key with identical normalized content is treated as a duplicate; the same key with a different amount is a conflict and is quarantined. The revenue group is `(businessDay,tenantId)`, with the day derived from `Instant` in `Asia/Ho_Chi_Minh`.

| Data Category | Deliveries | Meaning |
| --- | ---: | --- |
| 10 unique `PAID` transactions | 10 | Included in revenue |
| 1 valid `CANCELLED` | 1 | Accepted but excluded from revenue |
| 1 duplicate delivery of `T1/E2` | 1 | Does not add to revenue again |
| 1 negative amount for `T1/E12` | 1 | Rejected due to contract violation |
| 1 conflict for `T1/E1` (same key, different amount) | 1 | Rejected, does not overwrite accepted event |
| **Total deliveries** | **14** | **11 accepted unique + 1 duplicate + 2 rejected** |

Four final revenue groups:

| Business Day | Tenant | Count | Sum (VND) |
| --- | --- | ---: | ---: |
| 2026-11-28 | T1 | 1 | 250 |
| 2026-11-28 | T2 | 1 | 60 |
| 2026-11-29 | T1 | 5 | 580 |
| 2026-11-29 | T2 | 3 | 240 |
| **Total** | | **10** | **1,130** |

Key takeaway: **a slow sink does not alter the calculation**, because when queues fill up, the source retains unadmitted events and the processor only processes when there is room for the outcome. The program counts blocked ticks, peak queue sizes, and reconciles decisions.

### 6.2. Standalone Program

Save as `SourceProcessorSinkDemo.java` when practicing with Java 17:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.format.DateTimeParseException;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;

public class SourceProcessorSinkDemo {
    static final int SOURCE_PER_TICK = 4;
    static final int PROCESSOR_PER_TICK = 3;
    static final int SINK_PER_TICK = 2;
    static final int INPUT_CAPACITY = 5;
    static final int OUTPUT_CAPACITY = 3;
    static final ZoneId BUSINESS_ZONE =
        ZoneId.of("Asia/Ho_Chi_Minh");

    record EventKey(String tenant, String eventId) {}
    record GroupKey(LocalDate day, String tenant)
            implements Comparable<GroupKey> {
        @Override public int compareTo(GroupKey other) {
            int d = day.compareTo(other.day);
            return d != 0 ? d : tenant.compareTo(other.tenant);
        }
    }

    record Raw(String sourceRef, String tenant, String eventId,
               String status, String amountVnd, String eventTime) {}

    record Event(EventKey key, String status, BigDecimal amountVnd,
                 Instant eventTime, GroupKey group) {}

    record Decision(String sourceRef, String kind,
                    Event event, String reason) {}

    record Stats(long count, BigDecimal sum) {
        static Stats zero() {
            return new Stats(0, BigDecimal.ZERO);
        }
        Stats plus(Stats other) {
            return new Stats(
                Math.addExact(count, other.count),
                sum.add(other.sum)
            );
        }
    }

    static final class DataProblem extends RuntimeException {
        DataProblem(String code) { super(code); }
    }

    static String required(String value, String code) {
        if (value == null || value.isBlank()) {
            throw new DataProblem(code);
        }
        return value.trim();
    }

    static Event normalize(Raw raw) {
        String tenant = required(raw.tenant(), "MISSING_TENANT");
        String id = required(raw.eventId(), "MISSING_EVENT_ID");
        String status = required(raw.status(), "MISSING_STATUS")
            .toUpperCase(Locale.ROOT);
        if (!status.equals("PAID") && !status.equals("CANCELLED")) {
            throw new DataProblem("INVALID_STATUS");
        }

        String money = required(raw.amountVnd(), "MISSING_AMOUNT");
        if (!money.matches("[0-9]+")) {
            throw new DataProblem("INVALID_AMOUNT");
        }
        BigDecimal amount = new BigDecimal(money);

        Instant time;
        try {
            time = OffsetDateTime.parse(
                required(raw.eventTime(), "MISSING_EVENT_TIME")
            ).toInstant();
        } catch (DateTimeParseException ex) {
            throw new DataProblem("INVALID_EVENT_TIME");
        }
        GroupKey group = new GroupKey(
            time.atZone(BUSINESS_ZONE).toLocalDate(), tenant);
        return new Event(
            new EventKey(tenant, id), status, amount, time, group);
    }

    // Processor with in-RAM dedup state, for simulation only.
    static final class Processor {
        final Map<EventKey, Event> uniqueByKey = new HashMap<>();

        Decision decide(Raw raw) {
            Event event;
            try {
                event = normalize(raw);
            } catch (DataProblem ex) {
                return new Decision(
                    raw.sourceRef(), "REJECTED", null, ex.getMessage());
            }
            Event previous = uniqueByKey.putIfAbsent(event.key(), event);
            if (previous == null) {
                return new Decision(
                    raw.sourceRef(), "ACCEPTED", event, "VALID_UNIQUE");
            }
            if (previous.equals(event)) {
                return new Decision(
                    raw.sourceRef(), "DUPLICATE", null, "SAME_EVENT");
            }
            return new Decision(
                raw.sourceRef(), "REJECTED", null,
                "CONFLICTING_EVENT_ID");
        }
    }

    // "Commit" only writes to in-RAM state for demo; production
    // must use a durable sink / transaction and support reprocessing.
    static final class Sink {
        final Map<GroupKey, Stats> groups = new TreeMap<>();
        final List<String> audit = new ArrayList<>();
        long committed, accepted, duplicate, rejected, included, excluded;

        void commit(Decision decision) {
            audit.add(decision.sourceRef()
                + ":" + decision.kind() + ":" + decision.reason());
            committed++;
            switch (decision.kind()) {
                case "ACCEPTED" -> {
                    accepted++;
                    Event event = decision.event();
                    if (event.status().equals("PAID")) {
                        included++;
                        groups.merge(
                            event.group(),
                            new Stats(1, event.amountVnd()),
                            Stats::plus
                        );
                    } else {
                        excluded++;
                    }
                }
                case "DUPLICATE" -> duplicate++;
                case "REJECTED" -> rejected++;
                default -> throw new IllegalStateException(
                    "UNKNOWN_DECISION");
            }
        }

        long groupCount() {
            return groups.values().stream()
                .mapToLong(Stats::count).sum();
        }
        BigDecimal groupSum() {
            return groups.values().stream()
                .map(Stats::sum)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
        }
    }

    record Simulation(Sink sink, int ticks, int admitted,
                      int processed, int sourceBackpressureTicks,
                      int processorBackpressureTicks,
                      int peakInputQueue, int peakOutputQueue) {}

    static Simulation run(List<Raw> source) {
        // Single-threaded execution; ArrayDeque must not be used as a concurrent queue.
        ArrayDeque<Raw> input = new ArrayDeque<>();
        ArrayDeque<Decision> output = new ArrayDeque<>();
        Processor processor = new Processor();
        Sink sink = new Sink();
        int cursor = 0;
        int admitted = 0;
        int processed = 0;
        int ticks = 0;
        int sourceBlockedTicks = 0;
        int processorBlockedTicks = 0;
        int peakInput = 0;
        int peakOutput = 0;

        while (cursor < source.size()
                || !input.isEmpty() || !output.isEmpty()) {
            ticks++;

            // 1. Sink completes at most 2 waiting decisions.
            int toCommit = Math.min(SINK_PER_TICK, output.size());
            for (int i = 0; i < toCommit; i++) {
                sink.commit(output.removeFirst());
            }

            // 2. Process only if the output queue has space.
            int processedThisTick = 0;
            while (processedThisTick < PROCESSOR_PER_TICK
                    && !input.isEmpty()
                    && output.size() < OUTPUT_CAPACITY) {
                Raw event = input.removeFirst();
                output.addLast(processor.decide(event));
                processedThisTick++;
                processed++;
            }
            if (processedThisTick < PROCESSOR_PER_TICK
                    && !input.isEmpty()
                    && output.size() == OUTPUT_CAPACITY) {
                processorBlockedTicks++;
            }

            // 3. Source only advances cursor for admitted records.
            int desired = Math.min(
                SOURCE_PER_TICK, source.size() - cursor);
            int available = INPUT_CAPACITY - input.size();
            int actual = Math.min(desired, available);
            for (int i = 0; i < actual; i++) {
                input.addLast(source.get(cursor));
                cursor++;
                admitted++;
            }
            if (actual < desired) {
                sourceBlockedTicks++;
            }

            peakInput = Math.max(peakInput, input.size());
            peakOutput = Math.max(peakOutput, output.size());
            if (ticks > 1_000_000) {
                throw new IllegalStateException("NO_PROGRESS_GUARD");
            }
        }

        return new Simulation(
            sink, ticks, admitted, processed,
            sourceBlockedTicks, processorBlockedTicks,
            peakInput, peakOutput);
    }

    // Sequential verification path, without two-tier queues.
    static Sink recompute(List<Raw> raw) {
        Processor processor = new Processor();
        Sink reference = new Sink();
        for (Raw item : raw) {
            reference.commit(processor.decide(item));
        }
        return reference;
    }

    static void assertSame(Sink actual, Sink expected) {
        Set<GroupKey> keys = new TreeSet<>();
        keys.addAll(actual.groups.keySet());
        keys.addAll(expected.groups.keySet());
        for (GroupKey key : keys) {
            Stats a = actual.groups.get(key);
            Stats b = expected.groups.get(key);
            if (a == null || b == null
                    || a.count() != b.count()
                    || a.sum().compareTo(b.sum()) != 0) {
                throw new IllegalStateException(
                    "GROUP_RECONCILIATION_FAILED: " + key);
            }
        }
        if (actual.committed != expected.committed
                || actual.accepted != expected.accepted
                || actual.duplicate != expected.duplicate
                || actual.rejected != expected.rejected
                || actual.included != expected.included
                || actual.excluded != expected.excluded) {
            throw new IllegalStateException("COUNTER_MISMATCH");
        }
    }

    static Raw raw(int sequence, String tenant, String eventId,
                   String status, String amount, String time) {
        return new Raw(
            "events#" + sequence, tenant, eventId, status, amount, time);
    }

    public static void main(String[] args) {
        List<Raw> source = List.of(
            raw(1, "T1", "E1", "PAID", "100",
                "2026-11-29T00:01:00+07:00"),
            raw(2, "T1", "E2", "PAID", "200",
                "2026-11-28T17:02:00Z"),
            raw(3, "T2", "E3", "PAID", "150",
                "2026-11-29T00:03:00+07:00"),
            raw(4, "T1", "E4", "PAID", "250",
                "2026-11-28T23:59:00+07:00"),
            raw(5, "T2", "E5", "PAID", "50",
                "2026-11-29T00:05:00+07:00"),
            raw(6, "T1", "E6", "PAID", "75",
                "2026-11-29T00:06:00+07:00"),
            raw(7, "T1", "E7", "PAID", "125",
                "2026-11-29T00:07:00+07:00"),
            raw(8, "T2", "E8", "PAID", "60",
                "2026-11-28T23:58:00+07:00"),
            raw(9, "T2", "E9", "PAID", "40",
                "2026-11-29T00:09:00+07:00"),
            raw(10, "T1", "E10", "PAID", "80",
                "2026-11-29T00:10:00+07:00"),
            raw(11, "T1", "E11", "CANCELLED", "500",
                "2026-11-29T00:11:00+07:00"),
            // Same E2/tenant, same Instant, only status/time formatting differs.
            raw(12, "T1", "E2", " paid ", "200",
                "2026-11-29T00:02:00+07:00"),
            raw(13, "T1", "E12", "PAID", "-10",
                "2026-11-29T00:13:00+07:00"),
            raw(14, "T1", "E1", "PAID", "999",
                "2026-11-29T00:01:00+07:00")
        );

        Simulation result = run(source);
        Sink s = result.sink();
        assertSame(s, recompute(source));

        if (result.admitted() != source.size()
                || result.processed() != source.size()
                || s.committed != source.size()
                || s.committed != s.audit.size()
                || s.committed != s.accepted + s.duplicate + s.rejected
                || s.accepted != s.included + s.excluded
                || s.included != s.groupCount()
                || result.ticks() != 9
                || result.sourceBackpressureTicks() != 2
                || result.processorBackpressureTicks() != 5
                || result.peakInputQueue() > INPUT_CAPACITY
                || result.peakOutputQueue() > OUTPUT_CAPACITY
                || s.accepted != 11 || s.duplicate != 1
                || s.rejected != 2 || s.included != 10
                || s.excluded != 1
                || s.groups.size() != 4
                || s.groupSum().compareTo(
                    new BigDecimal("1130")) != 0) {
            throw new IllegalStateException(
                "DEMO_INVARIANT_FAILED");
        }

        System.out.printf(
            "ticks=%d admitted=%d processed=%d sinkCommitted=%d%n",
            result.ticks(), result.admitted(),
            result.processed(), s.committed);
        System.out.printf(
            "sourceBackpressureTicks=%d processorBackpressureTicks=%d%n",
            result.sourceBackpressureTicks(),
            result.processorBackpressureTicks());
        System.out.printf(
            "peakInputQueue=%d peakOutputQueue=%d%n",
            result.peakInputQueue(), result.peakOutputQueue());
        System.out.printf(
            "received=%d accepted=%d duplicate=%d rejected=%d "
            + "included=%d excluded=%d total=%s%n",
            s.committed, s.accepted, s.duplicate,
            s.rejected, s.included, s.excluded,
            s.groupSum().toPlainString());
        s.groups.forEach((key, stats) ->
            System.out.printf(
                "%s | %s | count=%d sum=%s VND%n",
                key.day(), key.tenant(),
                stats.count(), stats.sum().toPlainString()));
        System.out.println("RECONCILIATION=PASS");
    }
}
```

Compile and run when practicing with Java 17:

```text
javac SourceProcessorSinkDemo.java
java SourceProcessorSinkDemo
```

**Expected output:**

```text
ticks=9 admitted=14 processed=14 sinkCommitted=14
sourceBackpressureTicks=2 processorBackpressureTicks=5
peakInputQueue=5 peakOutputQueue=3
received=14 accepted=11 duplicate=1 rejected=2 included=10 excluded=1 total=1130
2026-11-28 | T1 | count=1 sum=250 VND
2026-11-28 | T2 | count=1 sum=60 VND
2026-11-29 | T1 | count=5 sum=580 VND
2026-11-29 | T2 | count=3 sum=240 VND
RECONCILIATION=PASS
```

### 6.3. Why Are There 9 Ticks and Backpressure Events?

Initially, queues are empty. Since each tick runs in the order **sink → processor → source**, the sink has no outcomes to write in tick 1.

| Tick | Sink Writes in Tick | Processor Handles in Tick | Source Admits | End of Tick: Input/Output Queue | Source Admitted Total |
| ---: | ---: | ---: | ---: | --- | ---: |
| 1 | 0 | 0 | 4 | 4 / 0 | 4 |
| 2 | 0 | 3 | 4 | 5 / 3 | 8 |
| 3 | 2 | 2 | 2 | 5 / 3 | 10 |
| 4 | 2 | 2 | 2 | 5 / 3 | 12 |
| 5 | 2 | 2 | 2 | 5 / 3 | 14 |
| 6 | 2 | 2 | 0 | 3 / 3 | 14 |
| 7 | 2 | 2 | 0 | 1 / 3 | 14 |
| 8 | 2 | 1 | 0 | 0 / 2 | 14 |
| 9 | 2 | 0 | 0 | 0 / 0 | 14 |

- Ticks 3 and 4: the source **wanted to add 4**, but the input queue only had **2 slots free**, so the rest waited at the source. Those are **2 source backpressure events**, not 4 dropped events.
- Ticks 3 through 7: the sink frees only **2 slots per tick** in the output queue, preventing the processor from using its full budget of 3 records even though the input queue still has data. Those are **5 processor backpressure events**.
- `peakInputQueue=5` and `peakOutputQueue=3` equal the exact capacities without exceeding limits.
- Tick 9: all 14 decisions have finally been recorded by the simulated sink. Thus `admitted=processed=sinkCommitted=14` holds after the system **finishes draining**, not at every intermediate tick.

The simulation uses **ticks as computation steps**, not directly representing one wall-clock second, so you cannot infer from `ticks=9` that a real system takes 9 seconds. It illustrates **upstream propagation of load congestion** and invariants; real-world throughput/latency must be benchmarked with real workloads.

### 6.4. What the Example Does Not Guarantee Yet

1. `ArrayDeque` is a **single-threaded** queue in the demo; do not use it as a shared queue across unsynchronized producers/consumers.
2. `Sink.commit` only updates an **in-RAM Map and List**. The name `committed` represents a simulated step, **not a durable commit** across power loss.
3. `Processor.uniqueByKey` is also in RAM only. A crash/restart loses dedup state; production needs durable state/checkpoints or another inbox/idempotency mechanism.
4. The source is a finite `List` kept intact until the run finishes; a real source must ensure retention of events **not yet admitted**, as well as admitted events not yet ACKed/committed per contract.
5. Queues bound **element count**, not **bytes**; real payloads can be huge. `Sink.audit` and `Processor.uniqueByKey` still grow with the number of events/keys, so **the simulation does not have a system-wide memory budget**.
6. `recompute` uses the same normalization function as the pipeline; it catches differences caused by queuing/flow but does not rule out **shared logic bugs**. Golden datasets and independent reconciliation remain necessary.
7. It does not simulate sink errors, partial batch commits, or real retries. When errors occur, you cannot simply resume from an in-RAM `cursor` after a restart and claim exactly-once.

## 7. When Filtering, Joining, and Grouping Change Load Units

In a DATA_PROCESSING pipeline, each incoming event does not always produce exactly one output row.

### 7.1. Filters Change the Number of Downstream Records

For example, the source receives 10,000 events/s:

```text
10,000 received / second
  -> 9,800 valid
  -> 9,300 unique
  -> 6,000 PAID included
  -> 3,300 valid but excluded
```

If the sink step only writes **PAID revenue records**, the business write load may be 6,000 rows/s instead of 10,000. Conversely, if **every event requires an audit log row**, the sink still carries 10,000 rows/s plus revenue rows.

Filtering before expensive steps often saves resources, but must uphold the contract:

- **Validation/normalization** must record the rejection reason and origin, never silently dropping bad records.
- **Dedup** must eliminate duplicate deliveries before revenue aggregation, yet another valid revision is not a duplicate of an older version.
- **Filter rules** must match the metric: if only PAID generates revenue, CANCELLED may be valid yet excluded from this metric, not a data error.
- **Audit/quarantine** must have an appropriate durable write path; diverting all error records into unbounded waiting memory only shifts the bottleneck.

### 7.2. Joins Can Amplify Row Counts

For an inner join on key `k`:

```text
joinOutputPairs = sum_k (leftCount(k) × rightCount(k))
```

If 100 payments with the same `customerId=C1` match **3 reference rows** for C1, the number of pairs is **300**, not 100. If the goal is one customer segment at a point in time, fix **uniqueness / as-of join**, rather than merely scaling sink capacity to absorb tripled data.

**Conversely**, a hash aggregate `(count,sum)` can collapse thousands of events down to a few dozen partials. However, output compression depends on **group cardinality**, detail retention requirements, corrections, and merge capability. You cannot take last week's ratio of “1 row written per 10,000 events” and apply it to a day with millions of new keys.

### 7.3. Write Cost Also Depends on Content

A 100-byte row and a row containing 100 KB of JSON have different costs. Two workloads both doing “100 rows/s” may differ in:

- Serialization, compression, encryption, and network bytes;
- WAL/fsync, commits, indexes, and constraints;
- Contended keys and concurrent transactions;
- Upsert/retraction versions;
- Batch and row size distributions;
- Configured retention, replication, and durability conditions.

Therefore, beyond **events/s**, measure **input bytes/s, output bytes/s, write transactions/s, sink latency p95/p99, and storage IOPS**.

## 8. Choosing Buffer Placement and Durability Boundaries

### 8.1. RAM Buffers: Fast but Must Be Small With an Exit Path

RAM queues are useful for absorbing short-lived jitter and reducing round-trips between stages. However, a RAM queue:

- Has a fixed design capacity to avoid OOM;
- Must be monitored for `queueDepth`, `queueBytes`, `oldestAge`;
- Can be lost if the process crashes;
- Does not by itself guarantee uncommitted sources can replay;
- Does not replace a DLQ or durable inbox if proof of ingestion is required.

In Java, `ArrayBlockingQueue` can be part of a multi-threaded design. Still, you must control **executor task queues, futures, retries, state maps, and held batches**; one bounded queue is insufficient if other buffers remain unbounded.

### 8.2. Broker / Durable Log: Decouples Speeds but Is Not Infinite

A broker can ingest data quickly and let consumers pull more slowly, preventing the source from waiting on the processor every time. However, data must be retained long enough:

```text
source -> durable log -> processor -> sink
           backlog ↑ if consumer < producer
```

If the average source rate is **12,000 events/s** and final sustainable rate is **7,000 events/s**, after 10 minutes the backlog grows by roughly **3 million events**. At 600 bytes/event, the payload alone equals **1.8 GB** (decimal units), excluding overhead, replicas, indexes, and metadata.

A broker with 30-minute retention **does not** mean the consumer is guaranteed to catch up after 30 minutes; that depends on **backlog/age, catch-up capacity, and outage duration**. Measure `oldestUnprocessedAge` and the risk threshold for exceeding retention, not just the event count in a queue.

### 8.3. Buffer Storage Selection Table

| Stage | Work to Hold | Recommended Policy |
| --- | --- | --- |
| Ingress push | Validated request, not yet processed by worker | Durable inbox before ACK if durable receipt is promised |
| Consumer pull | Unfinished offset/partition | Do not commit past durable effects; source retains replay |
| Processor queue | Events waiting for normalize/join | Bound records/bytes and send upstream feedback |
| Pending join | Events waiting for reference data | Durable pending, deadline, watermark, audit |
| Output queue | Results or decisions waiting for sink | Bound in-flight, idempotent writes, retry policy |
| Partial/spill | Batch/partition aggregates | Run ID, attempt/commit status, checksum, exactly-once merge |
| DLQ/quarantine | Policy-rejected error records | SourceRef, reason, retention, replay, and access control |

**Committing ACK/offset too early** risks data loss when downstream fails. **Committing too late** can cause replays, which are only safe if dedup/state/sink apply **one logical effect**.

## 9. Preventing Retry Amplification Effects

When the database slows down, clients time out. If every worker immediately retries and increases concurrency, the database sees **more requests for the same amount of work**, worsening the bottleneck.

A sound retry policy needs:

1. **Error classification:** network/timeout/disconnect errors may be retried; permanently malformed schema records require audit/quarantine, not endless retries.
2. **Exponential backoff with jitter:** prevents all clients from retrying at the exact same instant.
3. **Retry budget:** caps attempts, total duration, and concurrent requests.
4. **Idempotency:** retries do not create a second financial entry; persist logical event ID / output key / version.
5. **Circuit breaker** where appropriate: reduces calls to a failing service while still retaining or halting work per contract.
6. **Dead-letter and replay:** after a threshold, route to a dedicated handling path rather than silently dropping unreconciled transactions.

### 9.1. Distinguishing Data Errors From Infrastructure Errors

| Situation | Handling | Should Retries Be Increased Immediately? |
| --- | --- | --- |
| `amountVnd=-10` under a non-negative schema | REJECTED with durable audit | No; data will not fix itself |
| Reference not found yet while dimension loads slowly | Bounded PENDING/retry or join state | Do not prematurely conclude permanent data error |
| Sink times out, unknown whether committed | Check idempotency key/transaction status then retry | Controlled, avoid double writes |
| Broker cannot read a partition | Pause/wait with backoff, report lag | Avoid tight polling loops |
| Payload exceeds byte limit | Reject per contract, log reason | Do not hold unboundedly in RAM |
| Database reports quota/429 | Slow down, honor retry-after if present | Do not burst immediately |

**If a timeout occurs after the sink actually committed**, retrying a non-idempotent `INSERT` can create duplicate rows. Likewise, retrying `UPDATE total = total + 100` will add twice. Design keyed events/partials with once-only effect application, or use versioned transactions/upserts.

### 9.2. Do Not Turn One Processing Event Into Multiple Contributions

A transaction `T1/E1` may arrive as:

```text
delivery attempt #1 -> sink timeout
delivery attempt #2 -> sink retry
delivery attempt #3 -> producer resends event
```

If business rules require each `(tenantId,eventId)` to contribute once, **three deliveries do not mean three transactions**. Track:

```text
logicalBusinessKey = (tenantId, eventId)
sourceRef / deliveryAttempt
processingDecision
outputKey / outputVersion
checkpoint / committedPosition
```

When an event has a **revision**, `(tenantId,orderId)` is the state key and revision distinguishes valid changes; deduplicating by eventId alone is then insufficient for proper retractions/corrections. The idempotency policy must match the source type and metric semantics.

## 10. Batch, Streaming, and Distributed Systems View Load Differently

### 10.1. Finite Batch

With a fixed batch of 1 million events, you can process in 10,000-row chunks, compute partial `count/sum`, and bulk write. If the sink is slow, the job can **reduce concurrent batches** instead of spawning unbounded futures. The goal is to finish **the entire snapshot** within memory and I/O budgets.

A proper batch strategy needs:

- Pin the source set/file version, never mixing outputs across runs;
- Bound `chunkSize` by **records and bytes**;
- Reconcile count/sum before and after partial merges;
- Publish output only after required partials have committed;
- Use `runId`/`attemptId` and versioned overwrite/upsert so retries do not double-count;
- If final group count exceeds RAM, use external merge or a state backend instead of an unbounded `TreeMap`.

**Changing batch size must not change business results.** If fees must be rounded after grouping, do not round per chunk and then sum; the same snapshot must yield the same total.

### 10.2. Continuous Streaming

For streaming:

- There is no natural end, so queues and keyed state must have **bounds/lifecycles**;
- Pull consumers can **reduce polling/in-flight** while backlog grows in the broker if the source is fast;
- Push ingress must have **admission control** and durable handoffs per contract;
- Event time must be preserved during long waits, never switching to processing time just because of backlog;
- Window state is finalized by watermark/allowed lateness, not simple system ticks;
- The sink may emit **upserts** and **retractions** when late events/corrections arrive;
- Checkpoints combine state and source progress so replays do not inflate counts.

An event with `eventTime=10:03` might be processed at `10:20` after the sink recovers. If metrics use `[10:00,10:05)` windows, the event still semantically belongs to that window, regardless of whether it is **accepted after cleanup** or routed to a late-event/backfill path. Watermarks are assumed event-time progress, not an absolute guarantee that no older events remain.

### 10.3. Distributed Processing

A cluster with 20 workers against a sink capable of only 50,000 writes/s does not automatically scale to 1 million writes/s. Capacity must be analyzed at **every shared resource**:

| Resource | Risk When Scaling Workers | What to Check |
| --- | --- | --- |
| Database | Increased connection and write contention | Pool/transaction/WAL/locks and bulk writes |
| Broker | Consumer throughput, partition skew | Per-partition lag, retention, and quotas |
| Network shuffle | Data multiplication from joins/windows | Partial combine, key partitioning, bytes |
| State backend | More checkpoints and state writes | State size, compaction, checkpoint duration |
| Shared API join lookup | Rate limits/timeouts | Versioned cache, batching, lookup quota |
| Hot key | One partition receives most input | Valid partials/salting with merge and state consistency |

With a hot `GroupKey` receiving 80% of events, a single key owner can become congested while other workers sit idle. For `sum/count`, upstream partial aggregation followed by merging works as long as each logical event is counted once and partials commit consistently. **Do not arbitrarily salt ordered revision streams of the same order** if state transitions require ordering.

### 10.4. Propagating Backpressure Across Multiple Tiers

```text
Source → Parse/Validate → Join lookup → Window state → Sink
          |               |              |            |
       Q_parse         Q_pending      Q_window      Q_sink
```

If `Q_sink` is full, `Window state` cannot emit new results; if it keeps accepting unboundedly from `Join lookup`, `Q_window` will grow. A safely operating pipeline must have **bounds at every boundary** and a policy to **slow/pause** when downstream cannot accept more.

Queues and pending state may reside on **different machines**; end-to-end observability is required, not just one JVM. A rising `sink p99` in the cluster can cause `source lag` to climb at the broker minutes later, making root-cause diagnosis difficult without linked metrics.

## 11. Checkpoints, Commits, and Replays When the Sink Is Slow

Consider the following case:

```text
1. Consumer fetches batch offsets [100,150).
2. Processor computes partial revenue P100_150.
3. Sink writes P100_150 but the ACK/response is lost.
4. Consumer crashes before committing nextOffset=150.
5. After restart, batch [100,150) is read again.
```

Simply executing `UPDATE revenue = revenue + delta` again counts those 50 records twice. Speed mismatches are no excuse for losing correctness; **retries under high load** demand consistent protocols even more.

### 11.1. Milestones to Persist Together

| Metadata | Meaning |
| --- | --- |
| `sourceSnapshot/partition/startOffset/endOffset` | Range of processed data |
| `batchId` or `partialId` | Logical identity of the partial, stable across retries |
| `attemptId` | Identity of a specific run attempt, may change |
| `schema/ruleVersion` | Normalization, filter, join, grouping, rounding rules |
| `stateCheckpointId` | Committed durable state |
| `sinkOutputVersion` / `commitStatus` | Which effect is published |
| `checksum/count/sum` | Partial reconciliation and range proof |

Two common approaches:

1. **Atomic/transactional commit** where supported by the engine/sink: updating output/state and progress via a consistent protocol.
2. **Idempotent effect**: the sink applies a `partialId/outputVersion` at most once, while the source may retry from an old offset; on replay, the same logical operation does not add money again.

You cannot claim exactly-once effects merely by calling `commitOffset()` after `db.write()`, because a crash can occur **between the two actions**. Correctness depends on an actual transactional boundary or true idempotency.

### 11.2. When the Sink Fails Mid-Batch

Suppose a batch has 100 rows, and the database confirms 70 rows before returning errors for 30. If the application retries all 100 rows without knowing what committed, 70 duplicates may occur. The policy must be clear:

- **All-or-nothing transaction**, or
- **Per-row idempotent upsert** with key/version, or
- **Partial success result** listing written rows, updating progress, and retrying selectively.

Do not treat a partially successful `executeBatch()` as “the entire batch committed” unless the API/sink guarantees that. Every failure must carry `sourceRef`, `batchId`, and processing status for recovery or quarantine.

## 12. Resource Budgeting and Throttling Thresholds

A reliable backpressure design is more than setting `new ArrayBlockingQueue<>(1000)` and calling it a day. You must define **capacities by records, bytes, throughput, latency, retention, and acceptable error limits**.

### 12.1. Sizing Queues for Bursts and Drain Time

Suppose a pipeline has steady serving capacity `μ=7,000 events/s`, the source normally sends 5,000 events/s, but can burst to 12,000 events/s for 10 seconds. During the burst, maximum backlog growth under steady assumptions is:

```text
excessDuringBurst = (12,000 - 7,000) × 10
                  = 50,000 events
```

If after the burst the source returns to 5,000 events/s while the sink still serves 7,000/s, the drain capacity is:

```text
drainRate = 7,000 - 5,000 = 2,000 events/s
drainTime ≈ 50,000 / 2,000 = 25 seconds
```

**50,000 events is an estimate of the system-wide backlog** without source throttling, not an instruction to allocate a 50,000-slot RAM queue. If you want to bound memory to 10,000 records, the extra 40,000 events must **wait at the source or durable storage**, or real capacity must be increased. When choosing settings, add headroom for size distributions, latency, checkpoints, and load variance, and test with real bursts.

### 12.2. Record Limits Differ From Byte Limits

```text
queueCapacityRecords = 10,000
avgBytesPerRecord    = 500 B
estimatedPayload     = 5 MB (decimal)
```

This is only an **average estimate**. If p99 record size is 50 KB, 10,000 records will be far worse than the average suggests; not to mention queue nodes, JSON objects, `String`, `BigDecimal`, metadata, and GC cost.

You should enforce:

- `maxQueuedRecords` and `maxQueuedBytes`;
- `maxEventBytes` and field length limits;
- `maxConcurrentBatches` and `maxPendingSinkRequests`;
- `maxStateKeys`, `maxStateBytes` (dedup, join, window);
- `maxRetryPending` and `maxRetryAge`;
- `minFreeDiskBytes` for durable spool / temp spill.

When encountering a single record larger than the limit, do not allocate unboundedly and hope GC handles it: there must be a **rejection/quarantine rule, out-of-band large-payload linking, or an updated payload contract**. Byte limits must be checked **before or during parsing** per the source mechanism to avoid loading entire oversized payloads into RAM before rejecting them.

### 12.3. Soft Thresholds, Hard Thresholds, and Hysteresis

An illustrative policy:

```text
Queue usage < 60%:
    admit normally if sink is healthy

Queue usage 60–85%:
    reduce prefetch/batch admission, monitor trend

Queue usage 85–100%:
    pause or sharply throttle input, hold data at source

Queue hits hard limit:
    do not admit more into RAM; hold/retry at source

Queue drops below reopen threshold:
    ramp up admission gradually to avoid on/off oscillation
```

The **60/85% marks are only examples**, not universal settings. Base thresholds on `queueBytes`, waiting event age, latency, and throughput rather than `queue.size()` alone. Use **hysteresis** (higher close threshold than reopen threshold) and rate-of-change limits to prevent rapid “wide open – full – shut” flapping.

### 12.4. Rate Limiters and Controlling Sink Request Counts

A **token bucket** rate limiter can cap sink requests per second while allowing small bursts up to `bucketCapacity`. However, if requests vary widely in event count or size, tokens must be weighted by cost (**requests, rows, bytes, or units of work**), rather than mechanically assuming “one request = one token”.

A `Semaphore` can bound concurrent sink calls, but:

- Many small requests are not necessarily better than a moderate batch;
- Too low a concurrency limit wastes sink capacity;
- Too high a limit causes lock contention/timeouts;
- Permits must be released in `finally`;
- When the service errors, lowering concurrency can help, though backlog and retries must still be protected.

Use **p95/p99 sink latency, error rate, and committed throughput** to tune rates, instead of increasing concurrency endlessly while latency climbs.

## 13. Observing Load at Every Boundary

A single overall `eventsPerSecond` metric is not enough to find bottlenecks. At minimum, you need a **throughput – backlog – latency – error** matrix for each stage.

| Metric | Purpose | Sign Requiring Investigation |
| --- | --- | --- |
| `source_offered_rate` | How fast the source wants to emit | Spiking suddenly or exceeding long-term capacity |
| `admission_rate` | How much the pipeline accepts from the source | Lower than offered due to backpressure |
| `processor_completed_rate` | Rate of data decisions produced | Lower than admission, input queue growing |
| `sink_committed_rate` | Effects durably written | Lower than processor, output queue growing |
| `source_backlog_records/bytes` | Unadmitted data remaining at source | Growing even while JVM queues look stable |
| `input_queue_records/bytes` | Events waiting for processor | Near capacity or waiting age increasing |
| `output_queue_records/bytes` | Outcomes waiting for sink | Blocked by database/storage |
| `oldest_unprocessed_age` | How long the oldest unfinished event has waited | Risk of exceeding retention/SLO |
| `sink_latency_p50/p95/p99` | Write latency including distribution tail | Rising when DB hits locks or I/O limits |
| `sink_errors/timeouts/retries` | Load amplified by failures | Retry storm, duplicate effects |
| `retry_queue_depth` | Work needing retry | Growing unboundedly even as new input drops |
| `checkpoint_age/duration/failures` | Durability and recovery time | Slow commits, heavy replays |
| `dedup_state_bytes` / `active_group_keys` | Whether state grows with keys | OOM despite bounded queues |
| `source_lag` / `watermark_lag` | Progress between source and event-time results | Windows not closing, late corrections rising |
| `rejected_by_reason` / `quarantine_failures` | Completeness of the error branch | Errors swallowed or unable to commit |
| `reconciliation_diff_count/sum` | Does output match source at the same cutoff? | Loss, duplication, join fanout, or bad rounding |

### 13.1. Distinguish “In-Flight” From “Completed”

```text
admitted > processed > sinkCommitted
```

is not always a bug — it can simply mean the pipeline has **in-flight work**. However, if those gaps grow indefinitely, inspect capacity, queues, backlog, and recovery capability.

In the Java example, during intermediate ticks, `admitted` exceeds `sinkCommitted`; after draining finishes, they match. **Comparing counters at the same tick/stage without accounting for waiting queues** can trigger false data-loss alerts.

### 13.2. Metrics and Units Must Be Consistent

- `events/s` measures logical events, not automatically equal to `deliveries/s` due to retries.
- Sink `rows/s` must clarify whether rows are published outputs, audit rows, or partials.
- `bytes/s` reflects actual payload size, useful when payloads vary.
- `queueDepth` counts records while `queueBytes` counts bytes; track both.
- `sourceLag` tracks offsets or record counts, whereas `eventTimeLag` measures delay relative to business event time.
- `commitLatency` differs from `processLatency`: a quickly parsed event can still wait minutes for the sink.

For financial reports, separately display **data freshness** and **source completeness**; a responsive dashboard with a large remaining backlog must not be treated as fully up to date.

## 14. End-to-End Pipeline Reconciliation

Suppose every safely received event has exactly one final decision (`ACCEPTED`, `DUPLICATE`, or `REJECTED`), and all decisions are durably written to the sink/audit:

```text
sinkCommittedDecisions
    = acceptedUnique + duplicateDeliveries + rejected

acceptedUnique = includedByRule + excludedByRule
sum(group.count) = includedByRule
sum(group.sum)   = sum(amountVnd of included logical events)
```

These are invariants **for the same source scope and checkpoint after completion**. While queues still hold waiting items, also account for:

```text
admitted = processed + inputQueueSize
processed = sinkCommitted + outputQueueSize

sourceSnapshotSize = admitted + sourceNotYetAdmitted
```

The two queue equations in the example assume **each input produces exactly one outcome**, with no retries/requeues and no tasks in-flight outside the two queues at **tick end**. A real engine has in-flight tasks, pending joins, output fanout, and batched commits, so the equations must be extended to cover all those states.

### 14.1. Do Not Compare Different Source Scopes

Proper reconciliation typically requires:

```text
sourceSnapshot / topic-partition-offset vector
schemaVersion / filterRuleVersion / joinReferenceVersion
businessTimezone / eventTimeWindowConfig
checkpointId / sinkOutputVersion
```

Do not compare a full rebuild reading up to offset 10,000 with an incremental run committed only up to offset 9,000 and conclude 1,000 events were lost. If a source has multiple partitions, a single global offset does not accurately describe the scope. With event-time windows, late data and retractions must be reconciled at **the same window version**.

### 14.2. Matching Counts Do Not Prove Correct Sums

A job might drop a 100 VND event and duplicate a different 100 VND event: both `count` and `sum` match, yet **logical identity is wrong**. Verify:

- `eventId` manifest/list or source-scoped checksums;
- Missing/extra `GroupKey`s or keys shifted by wrong timezone/segmentation;
- Per-group `count/sum`, not just system totals;
- Rejected/duplicate/pending records by `reasonCode`;
- `runId`/`partialId` and commit status to avoid merging multiple attempts.

With sliding windows, one logical event may contribute to multiple window groups: `sum(group.count)` equals **valid window memberships**, not automatically event count. With one-to-many joins, also verify whether output multiplicity matches the contract.

## 15. Test Suite for Speed, Durability, and Correctness

| Scenario | Required Expectation |
| --- | --- |
| Source slower than processor/sink | System idles proportionally, no busy-spinning or infinite polling |
| Source faster than processor | Input queue hits limit then applies clear backpressure |
| Sink slower than processor | Output queue fills and congestion propagates upstream, no unbounded queues |
| Sink down for 60 seconds | Data held/retried per contract, no false ACKs |
| 10× source burst for 5 seconds | Within RAM budget, lag recovers if long-term capacity suffices |
| Very large record | Byte limit enforced and oversized case handled |
| Retry after sink wrote but timed out | Effect is not applied twice |
| Crash after sink write before offset commit | Replay handled idempotently |
| Partial batch succeeds partially | Retry only uncommitted portion or use transactions |
| Resent event with same key | Logical event not double-counted |
| Malformed schema record | Durable quarantine/audit before advancing progress |
| Temporary reference join failure | Pending/retry, do not turn infra errors into bad data |
| 90% hot key | Skew detected, do not blindly add workers |
| Lateness grows after backlog | Event time preserved with update/correction path |
| Increase processor count with slow sink | Do not assume throughput rises; measure sink and queues |
| Change batch size/concurrency | Same snapshot gives same per-group count/sum |
| Drain and shutdown | No loss of in-flight events; correct checkpoint/ACK |
| Broker backlog near retention | Alert and catch-up/backfill plan before replay capability expires |

### 15.1. Repeatable Load-Testing Process

1. Pin a **data snapshot**, amount/status distribution, payload bytes, cardinality, join fanout, and duplicate rate.
2. Measure **baseline** when `λ<μ`: throughput, p95/p99 latency, CPU, heap, sink I/O.
3. Step up load **incrementally** and hold long enough to detect continuous backlog growth.
4. Inject a burst then drop below capacity to measure **drain time**.
5. Throttle simulated sink capacity, verify output queue saturation and **backpressure to source**.
6. Inject timeouts/retries/crashes **before and after sink commits**, reconciling for zero loss or duplication.
7. Run with **high cardinality, hot keys, large p99 payloads, and late events** rather than uniform workloads only.
8. Compare all post-drain/catch-up results against a **full recompute from the same snapshot/offset/ruleVersion**, verifying by keys and identities.

Do not measure throughput for 30 seconds and claim the system can sustain that load **all day** if queues are still growing. A benchmark only establishes sustainable capacity when **input and output are balanced over the scope**, backlog does not grow unboundedly, and latency/error/durability requirements hold.

## 16. Common Pitfalls

| Pitfall | Why It Is Dangerous | Right Approach |
| --- | --- | --- |
| Measuring `processor_rate` instead of end-to-end completion | Sink may be much slower | Measure `sink_committed_rate` and source lag |
| Subtracting sink `rows/s` from source `events/s` | The two numbers may have different units | Convert using selectivity, fanout, and write cost |
| Only increasing `-Xmx` and queue capacity | Delays OOM, does not increase throughput | Backpressure, durable backlog, optimize bottleneck |
| Using fixed thread pools and assuming task queues are bounded | Many executors default to unbounded queues | Bound queued tasks, in-flight records/bytes |
| Ignoring `offer=false` | Silently drops data when queue is full | Signal source, retry / durable handoff |
| Returning ACK before durable storage | Crash loses events reported as successful | Commit per durable ingress contract |
| Committing offset right after poll | Crash before sink loses results | Coordinate state–sink–source progress |
| Unbounded retries of `UPDATE total=total+amount` | Double-counting on post-commit timeout | Idempotent upsert/transaction by event/partial ID |
| Adding workers when sink is slow | Increases connection/lock pressure | Measure sink, batching/IOPS/DB quotas |
| Buffering entire backlog in RAM | OOM during sustained overload | Bounded durable storage, throttle source |
| Overly large batching | Increases p99 latency, batch rollbacks, and RAM | Benchmark size/bytes/maxWait |
| Monitoring only queue depth | Misses large payloads/age/retention | Track queue bytes and oldest age |
| Using processing time when events arrive late | Corrupts business windows | Event time, watermark, allowed lateness |
| Assuming broker source lag means lost data | Backlog may still be safely retained | Measure retention and catch-up capacity |
| Dropping events indiscriminately to keep speed | Uncontracted data loss | Load shedding only when allowed and audited |
| Treating matching final totals as sufficient | Groups or offsetting IDs may be missing/duplicated | Verify keys, counts, sums, sourceRef, and versions |

## 17. Practice Exercises

**Exercise 1 — Compute Backlog.** Source sends 12,000 events/s, processor handles 10,000/s, sink durably writes 7,000/s equivalent. After 60 seconds and 5 minutes, by how many events can the backlog grow without load regulation? At an average of 600 bytes/event, roughly how many MB (decimal) is the 60-second backlog payload?

**Exercise 2 — Diagnose Bottleneck.** `q_in` is growing while `q_out` is low and processor CPU is near maximum. Which stage should be inspected first? What changes if `q_out` is always full, the processor waits on the sink, and CPU is only 20%?

**Exercise 3 — Compute Drain Time.** Source bursts at 12,000/s for 10 seconds, sink handles only 7,000/s, then source returns to 5,000/s. Roughly how large is the excess backlog and how long is the drain time if assumptions hold?

**Exercise 4 — Proper Admission.** A source sends event E1 into a full `ArrayBlockingQueue`. `offer(E1)` returns `false`. Why can you not return HTTP `200` meaning “safely received” without a durable inbox? Name two safe responses or handling paths per contract.

**Exercise 5 — Batch/Sink Rate.** Of 10,000 events/s, only 60% are PAID, yet all events require auditing. A sink writing 6,000 revenue rows/s and 10,000 audit rows/s requires how many row operations/s if outputs are written separately? Can aggregation/batching reduce this, and what are the correctness constraints?

**Exercise 6 — Join Fanout.** 100 facts for the same customer C1 match 3 dimension rows. Compute the number of inner join pairs. If the contract allows only one dimension row at transaction time, at which step should the fix be applied instead of merely scaling the sink?

**Exercise 7 — Java Demo.** Why does the program have `sourceBackpressureTicks=2`, `processorBackpressureTicks=5`, and `ticks=9`? What are `peakInputQueue` and `peakOutputQueue` respectively? What prevents the queues from ever exceeding capacity?

**Exercise 8 — Data Reconciliation.** Given the 14 deliveries in the example, compute `acceptedUnique`, `duplicate`, `rejected`, `included`, `excluded`, group count, and total VND. Why does duplicate delivery E2 not increase revenue, whereas E1 with the same ID and a different amount is treated as a conflict?

**Exercise 9 — Retry After Sink Commit.** A worker writes partial `P=[offset 100,150)` successfully, but a timeout causes it to retry. How do you use `partialId`, `attemptId`, and `commitStatus` to avoid adding the partial twice?

**Exercise 10 — Large Records.** A queue is bounded to 10,000 events with a 500 B average size, yet some payloads can reach 20 MB. Why is bounding item count alone insufficient? Where should limits be placed to stop the parser from reading full payloads into RAM before rejecting?

**Exercise 11 — Streaming and Lateness.** Event time is 10:03, and due to a slow sink it is processed at 10:20. If reporting `[10:00,10:05)` windows by event time, which window does the event belong to? What watermark/allowed lateness and compensation mechanism are needed if the window has already been cleaned up?

**Exercise 12 — Proper Load Testing.** A system receives 20,000 events/s for 30 seconds while committing only 12,000/s. Can you claim it “handles 20,000/s”? Describe how to run a sustainable load test and check backlog/retention before drawing conclusions.

**Self-Check Hints:** Exercise 1 after 60 seconds ~**300,000**, after 5 minutes **1,500,000 events**, 60-second payload ~**180 MB**; Exercise 2 processor is the bottleneck in the first case, sink in the second; Exercise 3 burst backlog **50,000**, drain ~**25 seconds**; Exercise 4 never ACK falsely, hold at source or write durable inbox / reject with retry; Exercise 5 separate writes equal **16,000 rows/s** before checkpoints/metadata, aggregation can cut revenue rows but audit must still be guaranteed; Exercise 6 **300 pairs**, fix uniqueness / as-of join; Exercise 7 first two ticks source is not full, ticks 3/4 lack slots, max queues **5 and 3**, slow final sink blocks processor; Exercise 8 `14=11+1+2`, `11=10+1`, **4 groups, total 1,130 VND**; Exercise 9 apply each logical partial once and read only committed attempts; Exercise 10 enforce byte limits at ingress/parser; Exercise 11 still belongs to window 10:00–10:05 and may require backfill/correction; Exercise 12 backlog grows **8,000 events/s**, a sustainable test must prove queue/lag do not grow unboundedly.

### Key Takeaways

- **Source, processor, and sink have three distinct capacities**. Completion throughput is constrained by the bottleneck after aligning units; fast processing does not mean results are durably written to the sink.
- When `λ>μ` persists, **backlog must reside somewhere**. RAM queues and JVM memory are finite, requiring backpressure, budgeted durable buffering, bottleneck optimization, or explicit rejection policies.
- **Backpressure is load regulation, not data loss.** Admission, ACKs, retries, checkpoints, and source progress must align with durability promises and business effects.
- **Batching, partial aggregation, partitioning, and adding workers** can improve throughput, but must account for selectivity, join fanout, hot keys, bytes, sink capacity, and commit costs; every optimization must preserve exact counts/sums per key.
- In **batch, streaming, and distributed processing**, measure offered/admitted/processed/committed rates, queue bytes, backlog age, event-time lag, and p99 sink latency, and reconcile on the **same snapshot/offset/version** to sustain load while preserving pipeline correctness.
