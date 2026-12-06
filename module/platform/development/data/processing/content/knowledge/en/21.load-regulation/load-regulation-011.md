# Observing Queue Depth and Actual Wait Times

> **Chapter:** Load Regulation  
> **Module:** DATA_PROCESSING  
> **Focus:** Accurately measure pending record counts and real waiting durations at every pipeline stage; use measurements to distinguish congestion, backpressure, resource exhaustion, and business errors before resizing capacity.

## Learning Objectives

After this lesson, you can:

1. Distinguish **queue depth**, **in-flight**, **producer admission wait**, **queue wait**, **processing/service time**, **end-to-end latency**, **consumer lag**, and **event-time lag**.
2. Place measurement timestamps accurately **before enqueue, upon successful enqueue, before processing, after processing, and after sink commit**, without mixing intervals.
3. Compute **time-weighted mean queue depth**, arrival/departure rates, average wait time, p95/p99 percentiles, and verify **Little's Law** under valid conditions.
4. Explain why a low `queue.size()` sample, a low wait-time histogram, or idle CPU **does not suffice** to prove a pipeline is uncongested.
5. Design metrics for **bounded queues, backpressure, rejections, retries, windows/state, per-key routing**, and multi-worker systems with bounded label cardinality and data access controls.
6. Write **Java 17 examples using Collections and the Stream API** simulating 1/2 workers plus a real-time `System.nanoTime()` instrumentation example with bounded queues; reconcile admitted and completed counts.
7. Design load-testing methods and reaction rules when **queue length, age, or p99 wait** crosses thresholds without trading off data correctness.

## 1. Why Observe Both Queue Depth and Wait Time?

Suppose two systems have identical queue depth at observation time:

~~~text
System A: queueDepth = 20, consumer processes 5,000 records/second
System B: queueDepth = 20, consumer processes    10 records/second
~~~

Under simple conditions, 20 waiting records drain almost instantly in A yet take seconds in B. An **instantaneous depth** does not directly reveal how long each record waits.

Conversely, the same **p99 wait time = 2 seconds** can stem from very different causes:

- Consumers paused due to GC or a slow sink.
- One hot key caused backlog in a single partition.
- Producers blocked **before enqueueing**, hiding true delay from queue-wait measurements.
- Retries or huge records ate up processing capacity.
- Wrong timer placement: using upstream event creation time as queue entry time, folding decode/network time into queue wait.

Load regulation therefore requires **at least two complementary perspectives**:

1. **How much work is waiting and where?** Queue length, bytes, age, backlog, and in-flight counts.
2. **How long does one unit of work spend in each phase?** Admission wait, queue wait, service, output commit, and end-to-end.

**This lesson centers on measurement correctness**, not merely raising `threadCount` or queue capacity to make dashboards look pretty.

### 1.1. Context Within DATA_PROCESSING

A pipeline may include:

~~~mermaid
flowchart LR
    S["Source / broker"] --> Q1["Decode queue"]
    Q1 --> D["Decode, normalize, validate"]
    D --> Q2["Processing queue"]
    Q2 --> K["Dedup, filter, keyed state"]
    K --> Q3["Output write queue"]
    Q3 --> O["Group, aggregate, sink"]
    D -->|Invalid| X["Quarantine"]
    K -->|Replay / outside| Y["Count + reason"]
~~~

Here **Q1, Q2, and Q3 are three separate queues**. Delay observed at Q3 cannot be explained by `Q1.size()`. Tag every metric with **stage** and define each queue's boundaries.

## 2. From One Event to Six Time Intervals

Illustrative lifecycle timestamps for an event:

~~~text
t0  source creates event
t1  producer starts attempting queue admission
t2  queue ACCEPTS event successfully
t3  consumer dequeues event, starts work
t4  consumer finishes logic
t5  sink confirms commit (per specific contract)
~~~

Measured intervals:

| Interval | Formula | Interpretation |
| --- | --- | --- |
| **Upstream / ingress** | \(t_1-t_0\) | Source emission, network, decode pre-admission; requires synced clocks/tracing |
| **Producer admission wait** | \(t_2-t_1\) | Time producer waited on full queue, quota, semaphore, rate limit |
| **Queue wait** \(W_q\) | \(t_3-t_2\) | Time event sat **inside the queue** before a worker started |
| **Service / processing** \(S\) | \(t_4-t_3\) | Stage execution time; split further if it includes blocking I/O |
| **Sink completion wait** | \(t_5-t_4\) | Awaiting durable output ACK; avoid double-counting if sink is inside `service` |
| **Stage / application latency** | \(t_5-t_1\) | Total time from admission attempt to defined stage sink commit |

### 2.1. Place Measurement Timestamps Accurately

A very common measurement bug:

~~~java
long started = System.nanoTime();
queue.put(item); // put() can BLOCK when queue is full
// ... worker takes item
long queueWait = System.nanoTime() - started;
~~~

Using `started` as queue entry time folds **producer blocking inside `put()`** into queue wait. The number no longer measures time spent **inside the queue**.

With `BlockingQueue.put`, separate **admission wait** from **successful enqueue**. A minimal fix uses non-blocking `offer`: capture `System.nanoTime()` right before **the successful `offer` attempt** and store only that timestamp; track earlier failed-attempt delays separately.

Note: taking the timestamp right before `offer` still includes minor offer call overhead. If microsecond/nanosecond precision at the exact enqueue boundary is required, **instrument inside the queue or executor** rather than claiming accuracy beyond what the public API can observe.

### 2.2. Never Use `System.currentTimeMillis()` for Local Durations

Inside a single JVM, use:

~~~java
long start = System.nanoTime();
// operation to measure
long durationNanos = System.nanoTime() - start;
~~~

`System.nanoTime()` provides an **elapsed-time** clock inside the JVM, not a UTC timestamp. Only compute **differences** between readings from the same clock source; never treat its absolute value as calendar time.

`Instant.now()` and wall clocks suit UTC logs/traces and event-time processing; wall clocks can jump backward or forward, making them poor choices for short task durations.

### 2.3. An Event Can Traverse Multiple Queues

Across a multi-stage pipeline:

\[
T_{\mathrm{endToEnd}}=
T_{\mathrm{ingress}}+
\sum_i(W_{\mathrm{admission},i}+W_{q,i}+S_i)+
T_{\mathrm{other}}
\]

This equality holds only when intervals are **non-overlapping and exhaustively defined**. When stages run asynchronously, fan out into branches, or run parallel work, summing branch durations can **exceed a single record's actual latency** because branches overlap in time.

For joins/fan-ins, measure the **critical path** and actual completion milestone instead of blindly summing all worker durations.

## 3. Queue Depth, In-Flight, Backlog, and Queue Age

### 3.1. Instantaneous Queue Depth

\[
L_q(t)=\text{events enqueued but not yet started service at }t
\]

If workers dequeue from a `BlockingQueue` right before processing, `queue.size()` aligns closely. Broker-managed queues differ:

- **Ready messages** awaiting delivery.
- **Unacked / in-flight messages** delivered to consumers yet uncommitted.
- **Delayed / retry messages** stored elsewhere.
- **Prefetched messages** sitting in consumer client buffers, already gone from the broker's ready queue.

Thus **metric names alone do not define semantics**. Verify what each provider/connector counts.

### 3.2. In-Flight Is Not Queue Depth

With 2 workers actively processing and 5 queued events:

~~~text
queueDepth=5
inFlight=2
workInSystem=7    (within this stage boundary)
~~~

Monitoring only `queueDepth` misses bottlenecks where queues stay empty while **10,000 requests sit hung in service calls or downstream**. Always track `in_flight` and `service_time` too.

### 3.3. Broker Backlog

Brokers report `consumer_lag` by offsets or remaining messages. That **does not equal** `queue.size()` on a JVM `ArrayBlockingQueue`. Offset gaps do not always equal valid records to process either when compaction, transaction/control records, or filtered source ranges exist.

To estimate backlog age, read the **valid timestamp of the oldest unprocessed record** or equivalent metrics. Never convert offset counts into seconds without rate and payload context.

### 3.4. Queue Age and Head-of-Line Blocking

A queue with `depth=3` can hold one item **stuck for 90 seconds** behind a blocked lock while two newer items wait 1 ms.

Two distinct metrics:

- **Oldest queued age**: current age of the oldest item **still waiting**.
- **Queue wait distribution**: wait durations of items **that already started processing** in the window.

If zero items dequeue for 60 seconds, the queue-wait histogram receives **zero new samples** and looks “healthy”, while oldest age keeps climbing — **survivorship/departure bias**.

Good backlog monitoring observes both **currently waiting** and **completed waits**.

## 4. Mean Queue Depth Must Be Time-Weighted

Suppose you track a queue over \([0,T]\). Time-weighted mean queue depth is:

\[
\bar L_q=\frac{1}{T}\int_0^T L_q(t)\,dt
\]

When depth changes at discrete instants \(t_0,t_1,\ldots,t_n\):

\[
\bar L_q=
\frac{\sum_i L_q(t_i)\,(t_{i+1}-t_i)}{T}
\]

**This does not necessarily equal the arithmetic average of a few `queue.size()` polls.**

### 4.1. Uneven Sampling Example

~~~text
t= 0 seconds: queueDepth=0
t= 1 second:  queueDepth=10
t= 9 seconds: queueDepth=10
t=10 seconds: queueDepth=0
~~~

Suppose the queue holds 10 items across 9 seconds (`t=1` to `t=10`) after being empty for `t=0..1`:

\[
\bar L_q=\frac{0\times1+10\times9}{10}=9
\]

Averaging three samples at `t=0, t=1, t=10`:

\[
\frac{0+10+0}{3}\approx3.33
\]

deviates far from the **time-weighted mean**. Therefore:

- Fixed-interval gauge polling shows trends, yet **can miss brief peaks**.
- Simulations or state-transition instrumentation can integrate exact area within the model.
- In distributed systems, averaging gauges requires accounting for **measurement intervals and instance/partition counts** rather than taking unweighted averages.

### 4.2. Peak Depth Differs From Mean Depth

Two queues can both average `mean depth=5`:

~~~text
Queue A: steady around 5
Queue B: 0 most of the time, occasionally spikes to 100
~~~

Queue B causes rejections and high tail waits even though the mean looks fine. Track:

- `queue_depth`: instantaneous gauge.
- `queue_depth_peak_observed`: max observed in window, documenting sampling method.
- `queue_depth_time_weighted_mean`: when reliable integration exists.
- `queue_capacity`: configured max slots.
- `queue_utilization`: depth/capacity when capacity is finite.

**Item-count capacity does not equal byte limits.** A 1 KB JSON event and a 20 MB event each occupy one slot in a count-only queue; add byte budgets when payloads vary.

## 5. Measuring Queue Wait and p95/p99 Percentiles Accurately

For event \(e\):

\[
W_q(e)=t_{\mathrm{startService}}(e)-
t_{\mathrm{enqueueSuccess}}(e)
\]

Record waits **per stage**, then aggregate:

| Metric | Interpretation |
|---|---|
| `queue_wait_seconds_count` | Items dequeued and started service |
| `queue_wait_seconds_sum` | Sum of queue waits across sampled items |
| Mean queue wait | `sum / count` over identical items and interval |
| p50/p95/p99 queue wait | Distribution quantiles requiring compatible histograms/summaries |
| `oldest_queued_age_seconds` | Age of oldest currently waiting item |
| `producer_admission_seconds` | Producer blocking pre-enqueue, **excluded** from queue wait |
| `service_seconds` | Stage worker execution time |

### 5.1. p95 Does Not Mean “95% Faster Than Average”

Given \(N=8\) sorted queue-wait samples:

~~~text
0, 3, 6, 9, 12, 15, 18, 21 (ms)
~~~

Using **nearest-rank** convention:

\[
p95=x_{\lceil0.95\times8\rceil}=x_8=21\text{ ms}
\]

On these same eight samples, **mean=10.5 ms**. Libraries use **different quantile interpolation rules**; document your method. With only 8 samples, p95/p99 is far too coarse for production SLOs; this tiny set is for learning only.

### 5.2. Never Add or Average Worker p95s

Wrong:

~~~text
worker A p95=10 ms
worker B p95=90 ms
system p95=(10+90)/2=50 ms  ← invalid
~~~

To get global p95 across all events, **merge compatible distributions/histograms or collect valid raw samples**. Histogram buckets across instances must share identical boundaries, units, and metric definitions. `mean` merges via **sum/count**; quantiles cannot simply be averaged.

### 5.3. Never Mix Success Samples With Dropped Traffic

If the queue fills and the producer **rejects 40% of events**, a queue-wait histogram covering only the admitted 60% may look tiny — which does not mean the system is healthy.

Track alongside:

~~~text
offered_total
admitted_total
rejected_total
dropped_total (if applicable)
started_total
completed_total
failed_total
retried_total
~~~

Achieving “low latency” by **silently dropping data** is invalid for pipelines requiring complete processing.

## 6. Little's Law: Linking Queue Length and Wait Time

For a steady-state system with consistent boundaries, Little's Law states:

\[
L=\lambda W
\]

where:

- \(L\): average work units **inside the system**.
- \(\lambda\): throughput passing through the system, in **units/second**.
- \(W\): average residence time inside that same system, in seconds.

For the **queue waiting zone alone**:

\[
L_q=\lambda W_q
\]

Assumptions and boundaries are critical. Never plug **attempted producer rate** as \(\lambda\) when part of traffic was **rejected/dropped** before entering the queue.

### 6.1. Practical Applicability Conditions

Little's Law helps validate or estimate when:

1. The system is near steady state over the observation window.
2. All three quantities use the exact same unit of work.
3. No arrivals/departures slip across mismatched stage boundaries.
4. No unbounded backlog growth prevents steady state.
5. Boundary items present at window start/end are accounted for in finite estimates.

When queues **grow continuously** because \(\lambda_{\mathrm{arrival}}>\mu_{\mathrm{service}}\), static ratios like \(W_q=L_q/\lambda\) poorly predict what the next arriving item will wait. Under drops, retries, or backpressure, clearly separate admitted, completed, and attempted rates.

### 6.2. Finite Equality in Simulations

In a finite batch simulation where **queues start and end empty** and every admitted item finishes queuing into service:

\[
\int_0^T L_q(t)\,dt=\sum_e W_q(e)
\]

This is the queue-area identity in the model: each item contributes **one depth unit for the exact duration it waited**.

Let:

\[
\lambda=\frac{N}{T},\qquad
\bar W_q=\frac{\sum_e W_q(e)}{N}
\]

then:

\[
\bar L_q=
\frac{\sum_e W_q(e)}{T}
=\lambda\bar W_q
\]

This argument does not require steady-state convergence because we integrate **over an entire empty-to-empty batch**. If a measurement window starts or ends mid-backlog, account for truncated area and still-queued items.

### 6.3. Never Mix Quantities From Different Boundaries

Invalid example:

~~~text
Lq = unacked messages in broker (includes in-processing)
Wq = wait inside JVM ArrayBlockingQueue
λ  = client requests sent before rate limiter rejections
~~~

These three numbers measure **different system boundaries**, so \(\lambda W_q\) need not equal \(L_q\). Before running Little's Law sanity checks, define **exactly what enters and leaves the measured zone**.

## 7. Hand-Calculation Example: One Worker vs. Two Workers

Suppose 8 events enter a queue on a virtual millisecond timeline:

~~~text
E1 arrives t=0 ms
E2 arrives t=1 ms
...
E8 arrives t=7 ms
~~~

Each event needs **4 ms CPU service**. Workers pull FIFO with zero retries/drops and unbounded queue capacity in this hand calculation.

### 7.1. One Worker

| Event | Arrival (ms) | Start Service (ms) | Finish (ms) | Queue Wait (ms) |
| --- | ---: | ---: | ---: | ---: |
| E1 | 0 | 0 | 4 | 0 |
| E2 | 1 | 4 | 8 | 3 |
| E3 | 2 | 8 | 12 | 6 |
| E4 | 3 | 12 | 16 | 9 |
| E5 | 4 | 16 | 20 | 12 |
| E6 | 5 | 20 | 24 | 15 |
| E7 | 6 | 24 | 28 | 18 |
| E8 | 7 | 28 | 32 | 21 |

\[
\sum W_q=84\text{ ms},\quad
\bar W_q=84/8=10.5\text{ ms}
\]

Span runs from **t=0 to t=32 ms**. Since every item entered and left the queue:

\[
\bar L_q=\frac{84}{32}=2.625
\]

Completion rate over the interval:

\[
\lambda=\frac{8}{32}=0.25\text{ events/ms}
\]

Check:

\[
\lambda\bar W_q=0.25\times10.5=2.625=\bar L_q
\]

Queue depth after grouping net changes at each integer timestamp peaks at **6 events** at t=7 ms.

### 7.2. Two Workers

Same arrivals and 4 ms/event service, now with two workers:

| Event | Arrival (ms) | Start Service (ms) | Finish (ms) | Queue Wait (ms) |
| --- | ---: | ---: | ---: | ---: |
| E1 | 0 | 0 | 4 | 0 |
| E2 | 1 | 1 | 5 | 0 |
| E3 | 2 | 4 | 8 | 2 |
| E4 | 3 | 5 | 9 | 2 |
| E5 | 4 | 8 | 12 | 4 |
| E6 | 5 | 9 | 13 | 4 |
| E7 | 6 | 12 | 16 | 6 |
| E8 | 7 | 13 | 17 | 6 |

Results:

\[
\sum W_q=24\text{ ms},\quad
\bar W_q=3\text{ ms}
\]

\[
\bar L_q=24/17\approx1.412,\qquad
\lambda=8/17\approx0.471\text{ events/ms}
\]

By nearest rank, p95 queue wait is **6 ms**; peak queue depth (after aggregating same-timestamp deltas) is **4 events**.

**This is an idealized model**, not a real benchmark: it omits CPU scheduling, contention, GC, network, data skew, I/O, and task dispatch overhead. Doubling workers from 1 to 2 in production **must never be assumed** to reproduce these exact numbers.

## 8. How Real Measurement Differs From Simulation

Discrete simulations illustrate formulas and establish hand-checkable **expected results**. In real Java apps:

- Threads don't receive CPU on idealized schedules.
- `offer/take` incur overhead and lock contention.
- Consumers can stall on sources or block at sinks.
- `System.nanoTime()` carries measurement overhead and isn't a UTC timestamp.
- GC/safepoints pause both producers and consumers.
- Large payloads spread service times across orders of magnitude.
- Slow vs. fast workers shape **latency tails** away from averages.
- Hot keys force long waits even with idle workers when state has one owner.

This drives two parallel requirements:

1. **Models/tests verifying metric math:** knowing exact expected figures for deterministic inputs.
2. **Real application instrumentation:** accurate timestamps, separating producer wait from queue wait, measuring histograms/age/capacity over time, and reconciling data.

The next sections use **Java 17** for both angles. Simulation numbers use **virtual time**; `nanoTime()` values in the instrumentation demo are **real measurements that vary per machine**.

## 9. Java 17: Simulating Queue Wait, Depth, and Little's Law

The first program gives each event a **virtual** arrival millisecond and fixed **4 ms** service time per worker, scheduling on the earliest available worker.

Goals:

- Produce **exact expected output** matching hand calculations.
- Compute per-item queue wait **excluding service**.
- Integrate **area under the queue depth curve** via `+1 at arrival` and `-1 at service start` deltas.
- Verify \(\text{area}=\sum W_q\) and \(\bar L_q=\lambda\bar W_q\) over the full batch.
- Use the Stream API to confirm SKU value totals remain **invariant** when worker counts change.

### 9.1. Complete Code: `QueueWaitSimulationDemo.java`

~~~java
import java.util.*;
import java.util.stream.Collectors;

public class QueueWaitSimulationDemo {
    record Event(
        String id, String sku, long amount,
        long arrivalMs
    ) {}

    record Sample(
        String eventId, long startMs, long finishMs,
        long queueWaitMs
    ) {}

    record Stats(
        int workers, int events,
        long durationMs, long sumWaitMs,
        long p95WaitMs, long maxQueueDepth,
        long queueAreaMs
    ) {
        double meanWaitMs() {
            return (double) sumWaitMs / events;
        }
        double avgQueueDepth() {
            return (double) queueAreaMs / durationMs;
        }
        double completionRatePerMs() {
            return (double) events / durationMs;
        }
    }

    static Stats simulate(
        List<Event> arrivals, int workers, long serviceMs
    ) {
        if (arrivals.isEmpty()
            || workers <= 0 || serviceMs <= 0) {
            throw new IllegalArgumentException(
                "INVALID_SIMULATION");
        }

        long firstArrival = arrivals.get(0).arrivalMs();
        long previousArrival = firstArrival;
        long[] freeAt = new long[workers];
        Arrays.fill(freeAt, firstArrival);

        List<Sample> samples = new ArrayList<>();

        // Deltas by timestamp: +1 on queue arrival,
        // -1 on service start. Combine same-timestamp changes.
        NavigableMap<Long, Long> depthChanges =
            new TreeMap<>();

        long lastFinish = firstArrival;
        for (Event e : arrivals) {
            if (e.arrivalMs() < previousArrival) {
                throw new IllegalArgumentException(
                    "ARRIVALS_NOT_SORTED");
            }
            previousArrival = e.arrivalMs();

            // Pick earliest available worker; tie-break by index.
            int choice = 0;
            for (int i = 1; i < workers; i++) {
                if (freeAt[i] < freeAt[choice]) {
                    choice = i;
                }
            }

            long start = Math.max(
                e.arrivalMs(), freeAt[choice]);
            long finish = Math.addExact(start, serviceMs);
            long wait = Math.subtractExact(
                start, e.arrivalMs());
            freeAt[choice] = finish;
            lastFinish = Math.max(lastFinish, finish);
            samples.add(new Sample(
                e.id(), start, finish, wait));

            depthChanges.merge(
                e.arrivalMs(), 1L, Math::addExact);
            depthChanges.merge(
                start, -1L, Math::addExact);
        }

        long sumWait = samples.stream()
            .mapToLong(Sample::queueWaitMs)
            .reduce(0L, Math::addExact);

        // Integrate depth over time.
        long queueArea = 0L;
        long depth = 0L;
        long maxDepth = 0L;
        long previousTime = firstArrival;

        for (Map.Entry<Long, Long> change :
                depthChanges.entrySet()) {
            long span = Math.subtractExact(
                change.getKey(), previousTime);
            queueArea = Math.addExact(
                queueArea,
                Math.multiplyExact(depth, span));
            depth = Math.addExact(
                depth, change.getValue());
            if (depth < 0L) {
                throw new IllegalStateException(
                    "NEGATIVE_QUEUE_DEPTH");
            }
            maxDepth = Math.max(maxDepth, depth);
            previousTime = change.getKey();
        }

        long duration = Math.subtractExact(
            lastFinish, firstArrival);
        queueArea = Math.addExact(
            queueArea,
            Math.multiplyExact(
                depth, lastFinish - previousTime));
        if (duration <= 0L
            || depth != 0L
            || queueArea != sumWait) {
            throw new IllegalStateException(
                "QUEUE_AREA_RECONCILIATION_FAILED");
        }

        List<Long> sortedWaits = samples.stream()
            .map(Sample::queueWaitMs)
            .sorted()
            .toList();

        // Nearest-rank percentile, N>0.
        int p95Index = (int) Math.ceil(
            0.95 * sortedWaits.size()) - 1;
        long p95 = sortedWaits.get(p95Index);

        Stats result = new Stats(
            workers, arrivals.size(), duration,
            sumWait, p95, maxDepth, queueArea);
        double predictedDepth =
            result.completionRatePerMs()
                * result.meanWaitMs();
        if (Math.abs(predictedDepth
                - result.avgQueueDepth()) > 1e-9) {
            throw new IllegalStateException(
                "LITTLE_LAW_CHECK_FAILED");
        }
        return result;
    }

    static void print(Stats s) {
        System.out.printf(Locale.ROOT,
            "workers=%d events=%d durationMs=%d"
              + " sumWaitMs=%d meanWaitMs=%.3f"
              + " p95WaitMs=%d maxQueueDepth=%d"
              + " avgQueueDepth=%.3f littleLaw=PASS%n",
            s.workers(), s.events(), s.durationMs(),
            s.sumWaitMs(), s.meanWaitMs(),
            s.p95WaitMs(), s.maxQueueDepth(),
            s.avgQueueDepth());
    }

    public static void main(String[] args) {
        List<Event> input = List.of(
            new Event("E1", "PEN", 100L, 0L),
            new Event("E2", "BOOK", 200L, 1L),
            new Event("E3", "PEN", 300L, 2L),
            new Event("E4", "BOOK", 50L, 3L),
            new Event("E5", "PEN", 400L, 4L),
            new Event("E6", "BOOK", 125L, 5L),
            new Event("E7", "PEN", 75L, 6L),
            new Event("E8", "BOOK", 250L, 7L)
        );

        Stats one = simulate(input, 1, 4L);
        Stats two = simulate(input, 2, 4L);

        // Verify against hand calculations.
        if (one.events() != 8
            || one.durationMs() != 32L
            || one.sumWaitMs() != 84L
            || one.p95WaitMs() != 21L
            || one.maxQueueDepth() != 6L
            || one.queueAreaMs() != 84L
            || two.durationMs() != 17L
            || two.sumWaitMs() != 24L
            || two.p95WaitMs() != 6L
            || two.maxQueueDepth() != 4L
            || two.queueAreaMs() != 24L) {
            throw new IllegalStateException(
                "EXPECTED_SCHEDULE_MISMATCH");
        }

        // Business values MUST NOT change when changing worker count.
        Map<String, Long> amountBySku = input.stream()
            .collect(Collectors.groupingBy(
                Event::sku,
                TreeMap::new,
                Collectors.reducing(
                    0L, Event::amount, Math::addExact)));

        long total = amountBySku.values().stream()
            .mapToLong(Long::longValue)
            .reduce(0L, Math::addExact);
        if (input.size() != one.events()
            || input.size() != two.events()
            || !amountBySku.equals(
                Map.of("BOOK", 625L, "PEN", 875L))
            || total != 1_500L) {
            throw new IllegalStateException(
                "BUSINESS_RECONCILIATION_FAILED");
        }

        print(one);
        print(two);
        System.out.println("amountBySku=" + amountBySku);
        System.out.println("businessTotal=" + total);
        System.out.println("reconciliation=PASS");
    }
}
~~~

Run with JDK 17:

~~~bash
javac QueueWaitSimulationDemo.java
java QueueWaitSimulationDemo
~~~

Expected output:

~~~text
workers=1 events=8 durationMs=32 sumWaitMs=84 meanWaitMs=10.500 p95WaitMs=21 maxQueueDepth=6 avgQueueDepth=2.625 littleLaw=PASS
workers=2 events=8 durationMs=17 sumWaitMs=24 meanWaitMs=3.000 p95WaitMs=6 maxQueueDepth=4 avgQueueDepth=1.412 littleLaw=PASS
amountBySku={BOOK=625, PEN=875}
businessTotal=1500
reconciliation=PASS
~~~

### 9.2. Why Are These Results Valid Within the Model?

| Component | Verified | Not Verified |
|---|---|---|
| `arrivalMs` | Eight pinned arrival instants | Real source/network delays |
| `serviceMs` | Fixed 4 ms per job in model | Production service distribution |
| `freeAt[worker]` | Worker starts when free with item | JVM CPU/GC/thread scheduling |
| `depthChanges` | +1 on arrival, −1 on start | Concurrent queue instantaneous sampling |
| `queueArea == sumWait` | Invariant confirming queue area | Steady-state of infinite arrivals |
| `p95Index` | Nearest-rank quantile on 8 items | Statistically significant p99 SLOs |
| `amountBySku` | Business sums invariant | Dedup, validation, real streaming sinks |

**Important note:** `maxQueueDepth` in the simulation is evaluated **after netting all changes at the same timestamp**. To observe sub-tick peaks within the same millisecond, define finer ordering rules between arrivals and service starts.

### 9.3. Why Never Use Simulation Code to Claim Speedups?

Both workers in code assume a **fixed 4 ms service time**. No threads run actual service work, so it ignores:

- Scheduling overhead, contention, GC, CPU caches.
- Downstream pipelines, serializers, networks, or databases.
- Hot keys forcing sequential work.
- Rejection/admission waits on finite queues.
- Retries, errors, late windows, or checkpoints.

It serves as an **oracle for queue metric math**. Measure actual performance on real workloads or instrumented test harnesses.

## 10. Java 17: Instrumenting a Bounded Queue With Real Time

This second example uses **two workers** and an `ArrayBlockingQueue` of capacity **3**. The producer uses non-blocking `offer()` with a tiny retry backoff when full. Each event records its timestamp **right before the successful `offer`**.

Two measurement groups stay separate:

- **Admission elapsed**: from when the producer first tries sending until `offer` succeeds, including retry/backoff; **never call this queue wait**.
- **Queue wait**: `System.nanoTime()` when the worker dequeues minus the timestamp right before the successful `offer`; this is a **close public-API estimate** of enqueue-boundary entry.

Workers push results into a concurrent collection rather than **mutating a shared `HashMap`** mid-run. Once all workers exit, the coordinator uses the Stream API to count branches and sum totals.

### 10.1. Complete Program: `BoundedQueueTimingDemo.java`

~~~java
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;
import java.util.stream.Collectors;

public class BoundedQueueTimingDemo {
    private static final int WORKERS = 2;
    private static final int QUEUE_CAPACITY = 3;

    enum Outcome { ACCEPTED, FILTERED, INVALID }

    record Event(int id, String sku, long amount) {}
    record Ticket(Event event, long offeredAtNanos) {}
    record Done(
        Event event, Outcome outcome,
        long queueWaitNanos, long serviceNanos
    ) {}

    static Outcome classify(Event e) {
        if (e.sku() == null || e.amount() <= 0L) {
            return Outcome.INVALID;
        }
        if ("SKIP".equals(e.sku())) {
            return Outcome.FILTERED;
        }
        return Set.of("A", "B", "C").contains(e.sku())
            ? Outcome.ACCEPTED : Outcome.INVALID;
    }

    public static void main(String[] args)
            throws InterruptedException, ExecutionException {
        List<Event> source = List.of(
            new Event(1, "A", 100),
            new Event(2, "B", 200),
            new Event(3, "A", 300),
            new Event(4, "SKIP", 400),
            new Event(5, "A", -50),
            new Event(6, "B", 150),
            new Event(7, "B", 50),
            new Event(8, "SKIP", 10),
            new Event(9, "C", 500),
            new Event(10, "A", 75),
            new Event(11, "C", 0),
            new Event(12, "C", 25)
        );

        BlockingQueue<Ticket> queue =
            new ArrayBlockingQueue<>(QUEUE_CAPACITY);
        ConcurrentLinkedQueue<Done> done =
            new ConcurrentLinkedQueue<>();
        ConcurrentLinkedQueue<Long> admissionElapsed =
            new ConcurrentLinkedQueue<>();
        AtomicInteger offerRetries = new AtomicInteger();
        AtomicInteger started = new AtomicInteger();
        AtomicInteger maxObservedDepth = new AtomicInteger();

        ExecutorService pool =
            Executors.newFixedThreadPool(WORKERS);
        List<Future<?>> workerFutures = new ArrayList<>();
        try {
            for (int worker = 0; worker < WORKERS; worker++) {
                workerFutures.add(pool.submit(() -> {
                    try {
                        while (true) {
                            Ticket ticket = queue.take();
                            if (ticket.event() == null) {
                                return; // One poison pill per worker.
                            }

                            long serviceStart =
                                System.nanoTime();
                            long queueWait = Math.max(
                                0L, serviceStart
                                    - ticket.offeredAtNanos());
                            started.incrementAndGet();

                            Outcome outcome =
                                classify(ticket.event());

                            // Load illustration only: NOT a benchmark.
                            Thread.sleep(12L);

                            long serviceTime = Math.max(
                                0L, System.nanoTime()
                                    - serviceStart);
                            done.add(new Done(
                                ticket.event(), outcome,
                                queueWait, serviceTime));
                        }
                    } catch (InterruptedException ex) {
                        Thread.currentThread().interrupt();
                    }
                }));
            }

            for (Event event : source) {
                long admissionStart = System.nanoTime();
                while (true) {
                    long nearEnqueue = System.nanoTime();
                    Ticket ticket =
                        new Ticket(event, nearEnqueue);
                    if (queue.offer(ticket)) {
                        admissionElapsed.add(Math.max(
                            0L, System.nanoTime()
                                - admissionStart));
                        // size() is only a sample in a concurrent system.
                        int observed = queue.size();
                        maxObservedDepth.updateAndGet(
                            old -> Math.max(old, observed));
                        break;
                    }
                    offerRetries.incrementAndGet();
                    Thread.sleep(1L); // Demo backoff.
                }
            }

            // Poison enqueued AFTER all real events:
            // FIFO queue ensures workers consume all events first.
            for (int i = 0; i < WORKERS; i++) {
                queue.put(new Ticket(null, 0L));
            }

            pool.shutdown();
            if (!pool.awaitTermination(
                    10L, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "WORKER_TIMEOUT");
            }
            // Never swallow exceptions from submit().
            for (Future<?> future : workerFutures) {
                future.get();
            }
        } finally {
            // Ensure workers interrupt if anything fails.
            pool.shutdownNow();
        }

        List<Done> completed = List.copyOf(done);
        long accepted = completed.stream()
            .filter(d -> d.outcome() == Outcome.ACCEPTED)
            .count();
        long filtered = completed.stream()
            .filter(d -> d.outcome() == Outcome.FILTERED)
            .count();
        long invalid = completed.stream()
            .filter(d -> d.outcome() == Outcome.INVALID)
            .count();

        long amountTotal = completed.stream()
            .filter(d -> d.outcome() == Outcome.ACCEPTED)
            .mapToLong(d -> d.event().amount())
            .reduce(0L, Math::addExact);

        Set<Integer> ids = completed.stream()
            .map(d -> d.event().id())
            .collect(Collectors.toSet());

        long[] sortedQueueWaits = completed.stream()
            .mapToLong(Done::queueWaitNanos)
            .sorted()
            .toArray();
        if (sortedQueueWaits.length == 0) {
            throw new IllegalStateException(
                "NO_QUEUE_WAIT_SAMPLES");
        }
        long p95QueueWait = sortedQueueWaits[
            (int) Math.ceil(
                0.95 * sortedQueueWaits.length) - 1];
        double meanQueueWait = completed.stream()
            .mapToLong(Done::queueWaitNanos)
            .average().orElse(0.0);
        double meanService = completed.stream()
            .mapToLong(Done::serviceNanos)
            .average().orElse(0.0);
        long maxAdmissionElapsed =
            admissionElapsed.stream()
                .mapToLong(Long::longValue)
                .max().orElse(0L);

        if (admissionElapsed.size() != source.size()
            || started.get() != source.size()
            || completed.size() != source.size()
            || ids.size() != source.size()
            || accepted != 8L || filtered != 2L
            || invalid != 2L || amountTotal != 1_400L
            || accepted + filtered + invalid != source.size()
            || queue.size() != 0
            || maxObservedDepth.get() > QUEUE_CAPACITY) {
            throw new IllegalStateException(
                "RECONCILIATION_FAILED");
        }

        System.out.printf(Locale.ROOT,
            "admitted=%d started=%d completed=%d"
                + " accepted=%d filtered=%d invalid=%d"
                + " amountTotal=%d queueDepthAtEnd=%d%n",
            admissionElapsed.size(), started.get(),
            completed.size(), accepted, filtered, invalid,
            amountTotal, queue.size());

        System.out.printf(Locale.ROOT,
            "meanQueueWaitMs=%.3f p95QueueWaitMs=%.3f"
                + " meanServiceMs=%.3f"
                + " maxAdmissionElapsedMs=%.3f"
                + " failedOfferAttempts=%d"
                + " maxObservedDepth=%d%n",
            meanQueueWait / 1_000_000.0,
            p95QueueWait / 1_000_000.0,
            meanService / 1_000_000.0,
            maxAdmissionElapsed / 1_000_000.0,
            offerRetries.get(), maxObservedDepth.get());
        System.out.println("reconciliation=PASS");
    }
}
~~~

Run:

~~~bash
javac BoundedQueueTimingDemo.java
java BoundedQueueTimingDemo
~~~

Output (**deterministic in business numbers**):

~~~text
admitted=12 started=12 completed=12 accepted=8 filtered=2 invalid=2 amountTotal=1400 queueDepthAtEnd=0
meanQueueWaitMs=<varies by machine> p95QueueWaitMs=<varies by machine> meanServiceMs=<varies by machine> maxAdmissionElapsedMs=<varies by machine> failedOfferAttempts=<varies by machine> maxObservedDepth=<0..3>
reconciliation=PASS
~~~

Values inside `<...>` are **illustrative placeholders**, not literal strings printed by the program. It prints floating-point/integer numbers; **you cannot predict exact p95, failed `offer` counts, or observed peak depth in a concurrent run**.

### 10.2. Why Does the Example Use `offer()` Instead of `put()`?

Non-blocking `offer()` lets the producer:

1. Grab a timestamp right before attempting.
2. When no slot is free, **avoid enqueueing**, count retry attempts, and back off.
3. On admission, save on `Ticket` **only the successful attempt's timestamp**.
4. Let workers measure duration from near successful enqueue to service start.

This separates **admission elapsed** from **queue wait**, at the cost of polling/backoff. Production can use timed `offer`, semaphores, admission controllers, or executor-internal instrumentation; **a `sleep(1)` spin loop is not recommended as a general pattern**.

### 10.3. Why Treat `queue.size()` Carefully?

This is a real concurrent `BlockingQueue`. Calling `size()` **after** `offer` might miss the item because a worker already popped it. `maxObservedDepth` is only the **peak among observed samples**, possibly lower than true peaks between samples.

To track exact queue depth timelines, instrument `enqueue/dequeue` events via synchronized state/counters with clear measurement timing. Hand-rolled depth counters also break easily if you:

- Increment before enqueue succeeds.
- Forget to decrement on cancel/reject/drop.
- Let consumer exceptions skip decrementing after dequeue.
- Retry the same item without clear identity/dedup.

**Never replace a thread-safe queue with a buggy counter and treat the counter as truth.**

### 10.4. Why Use `done` Instead of a Shared Result `Map`?

`ConcurrentLinkedQueue<Done>` collects **each individual result**, summing **after** all workers finish, avoiding shared mutable accumulators in the demo. Holding every record in RAM does not suit infinite streams: production emits metrics into **resource-bounded histograms/aggregators** and writes outputs via durable sink protocols.

`Thread.sleep(12)` merely introduces artificial delay to observe queuing; it **does not measure CPU capacity** or benchmark Collections/Stream API throughput.

### 10.5. Why Check the IDs of All 12 Events?

In the example, each event has a unique ID. Reconciling:

~~~text
admitted = started = completed = 12
accepted + filtered + invalid = 12
uniqueCompletedIds = 12
~~~

catches coordination drops in the demo. Yet it **does not prove post-restart exactly-once**. Under source replays, ID namespaces, retention, and sink idempotency must still match business contracts.

## 11. What to Measure at Which Layer?

| Layer | Example Metrics | Questions Answered |
|---|---|---|
| Source / broker | Publish rate, consumer lag, oldest unACKed age | Is the consumer keeping up with the source? |
| Rate limiter / admission | Offered, admitted, rejected, blocked duration | How much load is blocked **before the queue**? |
| In-JVM queue | Depth, capacity, time-weighted mean, oldest waiting | How long does already-queued work sit? |
| Worker | Busy/idle threads, service histogram, timeouts | What keeps workers busy? |
| Keyed state / window | Key count, state bytes, pending gaps, watermark lag | Is delay from ordering/late events or resources? |
| Fan-in / aggregation | Missing partitions, merge duration, partial queues | Which tasks hold up the final result? |
| Sink | Commit latency, failures, in-flight writes, throttling | Is downstream exerting backpressure? |
| End-to-end | Source-to-commit latency, output freshness, reconciliation | Are results accurate, complete, and on time? |

### 11.1. Define Metric Labels Before Collecting

Clean metric naming structure:

~~~text
data_processing_queue_depth{stage="decode",partition="p0"}
data_processing_queue_capacity{stage="decode",partition="p0"}
data_processing_queue_wait_seconds_bucket{stage="decode",le="0.1"}
data_processing_queue_oldest_age_seconds{stage="decode"}
data_processing_admission_retries_total{stage="decode"}
data_processing_worker_busy{stage="decode"}
data_processing_pipeline_completed_total{result="accepted"}
~~~

These are **suggested metric names**, not mandatory APIs or framework defaults. Standardize **units**, source/sink relationships, and label meanings before building dashboards.

Never put `eventId`, `userId`, exact file paths, or customer IDs in metric labels: high cardinality overloads the **observability system** and exposes sensitive info.

### 11.2. Metrics Need Explicit Units and Types

Examples:

- `queue_depth`: **gauge**, unit items.
- `queue_bytes`: **gauge**, unit bytes if measurable.
- `admitted_total`: **counter**, unit events.
- `queue_wait_seconds`: **histogram/summary** in seconds.
- `oldest_queued_age_seconds`: **gauge** in seconds.
- `service_seconds`: histogram; never mix directly into queue wait.
- `watermark_lag_seconds`: matches source/engine event-time semantics.

Align histogram bucket boundaries with SLAs. If the queue SLO is 200 ms yet buckets jump across 1s, 10s, 60s, you cannot evaluate the 200 ms threshold accurately.

### 11.3. Sampling Traces for Selected Events

A trace should show:

~~~text
event E-032
  queue(decode)  : enqueue → start: 12 ms
  parse+validate:                   4 ms
  queue(state)  : enqueue → start: 81 ms
  state update  :                   3 ms
  queue(sink)   : enqueue → start:  2 ms
  sink commit   :                  37 ms
~~~

Trace sampling helps pinpoint slow stages, while respecting data privacy and limiting instrumentation overhead. **Per-event traces never replace full-distribution histograms**, especially if sampling under-represents high-latency outliers.

## 12. From Observation to Load Regulation and Backpressure

Queue depth and queue wait are **control signals**, not mere dashboard decorations. Actions must target **root causes**.

### 12.1. Three Typical Operating Regimes

| Observed State | Likely Interpretation | Actions to Evaluate |
|---|---|---|
| Low depth and wait, steady throughput | Consumer keeps up with source | Maintain, monitor trends |
| Continuously rising depth, rising wait/oldest age | Intake outpaces drain or a stage is congested | Backpressure, scale the right bottleneck, shed permitted load |
| Low depth yet high admission wait | Producer blocked before queue or permit-limited | Check rate limiters, semaphores, capacity, admission policy |
| Low depth yet high p99 service time | Many items hung in-flight/processing | Check I/O, locks, GC, sink, hot keys |
| Depth near capacity, rising rejections | Bounded queue protecting memory | Throttle source, jittered retry, transparent reject policy |
| High depth yet low oldest age | Recent burst arrived, consumer keeping up | Watch trend before scaling out |
| Low depth yet very high oldest age | Stuck item, starvation, or head-of-line blocking | Inspect key/priority, hung tasks, fairness |
| Zero new queue-wait samples while oldest age climbs | Consumer may have stopped dequeuing entirely | Dedicated progress/age alert |

**Never add workers reflexively.** If the database sink hit its connection limit or quota, more workers worsen sink congestion and trigger more retries.

### 12.2. Flow-Balance Model

For a single queue ignoring cancellations/drops under consistent identity:

\[
Q(t_2)-Q(t_1)=
N_{\mathrm{enqueued}}[t_1,t_2]-
N_{\mathrm{dequeued}}[t_1,t_2]
\]

Including active worker execution:

\[
\Delta InFlight=
N_{\mathrm{started}}-N_{\mathrm{completed}}
\]

Sustained average arrival \(\lambda\) above departure capacity \(\mu\) causes unbounded backlog growth if unchecked:

\[
\frac{\Delta Q}{\Delta t}\approx \lambda-\mu
\]

These are **simple models**. With retries, priorities, broadcasts, fan-outs, joins, batches, and drops, one input can produce 0, 1, or many downstream work items. Track **identity/volume at each boundary** instead of subtracting blindly.

### 12.3. Bounded Queues Protect Memory

Unbounded queues let producers keep pushing when consumers lag, causing:

- Rising live heap.
- Longer GC pauses.
- Long tail waits.
- OOM crashes during temporary downstream glitches.

With bounded queues:

~~~text
capacity = 1000 events
producer offer()
  success: event admitted, queue-wait clock starts
  failure: event NOT admitted, must backpressure/retry/reject
~~~

**Capacity is a resource-safety policy, not a throughput guarantee.** Raising capacity from 1,000 to 100,000 events without changing service rate merely keeps backlog longer and postpones full-queue errors while worsening latencies for new events.

When payload sizes vary, add **byte budgets** or source/tenant quotas; `ArrayBlockingQueue<>(1000)` bounds **item count**, not total bytes across referenced objects.

### 12.4. End-to-End Backpressure

~~~mermaid
flowchart TD
    S["Data source"] --> R["Admission / rate limit"]
    R --> Q["Bounded queue"]
    Q --> W["Workers"]
    W --> K["State / join / aggregate"]
    K --> O["Sink"]
    O -->|Slow| K
    K -->|Reduce demand| W
    W -->|Slow dequeue| Q
    Q -->|Full: block / NACK / quota| R
    R -->|Pause / throttle| S
~~~

Define clearly **whether the source can be paused**:

- Durable brokers let consumers pause while keeping backlog on broker; monitor retention and consumer lag.
- Direct HTTP clients receive explicit overload codes and retry/backoff rules.
- Non-retryable devices lose data on drops/rejections; use durable buffers or proper ingestion protocols.
- For keyed stateful ops, shifting work across workers must never break ordering or state ownership.

## 13. Analyzing Thresholds and SLOs Without Misrepresenting Results

An illustrative **example SLO** for an order-processing stage:

~~~text
SLO: 99% of admitted events start processing within 200 ms
SLO: 99.9% of accepted events commit to sink under 3 seconds
Alert: oldestQueuedAge > 5 seconds for 2 minutes
Alert: admission rejections > 0 on zero-loss streams
~~~

**These thresholds are examples**, not default DATA_PROCESSING recommendations. Pick thresholds from business needs, load variance, and source recovery characteristics.

### 13.1. When the SLO Is p99 Queue Wait

Answer:

1. Is the **measured population** admitted items or all attempts?
2. Does it measure from **successful enqueue** to **service start**, or from source arrival?
3. Are retries/redeliveries tracked as **separate samples**?
4. Over what window and minimum sample size is p99 computed?
5. Are all partitions weighted appropriately by traffic?
6. When consumers stall and emit zero new samples, what alert catches it?
7. Are **rejects/drops/timeouts** reported separately so lost traffic isn't hidden?

### 13.2. When to Use Oldest Queued Age

`oldestQueuedAge` excels at catching:

- Long-stuck items despite small backlog counts.
- Batches mixing few huge tasks among tiny tasks.
- Starved partitions/keys.
- Frozen consumers where dequeue latency histograms stop updating.

Never compute queue wait age from **event time** when measuring queue residence: yesterday's event **just enqueued now** has near-zero queue age despite huge event-time lag.

### 13.3. Avoiding Flapping Alerts on Single Samples

If `queueDepth` jumps from 5 to 100 for 10 ms then drains, alerting on **a single sample** causes noise. Conversely, waiting 10 minutes of sustained `depth=100` is too slow for a 200 ms SLO.

Combine:

- **Backlog growth rate** over short windows.
- **Oldest age** to catch stuck work.
- **p95/p99 wait** from well-populated histograms.
- **Sustained capacity utilization** and admission blocking.
- **Rejection/timeout/error rates** as completeness guards.

Never equate empty data with “healthy no-alert state”; separate missing signals from healthy idle states.

## 14. Same High Queue Depth, Different Root Causes and Fixes

### 14.1. CPU-Bound Consumers

Likely symptoms:

- CPU busy near allocated limits.
- Relatively steady service times while queue waits rise.
- High queue depth, in-flight matching worker slots.
- Low I/O wait proportion.

Optimize parse/validate/aggregate, trim allocations, or scale workers/partitions **when CPU and memory bandwidth allow**. Verify concurrency safety first, especially shared state and deduplication.

### 14.2. I/O-Bound Consumers or Slow Sinks

Symptoms:

- Workers spend most time waiting on DB, object storage, or APIs.
- Sink commit latency climbs alongside upstream queue depth.
- Adding workers spikes sink errors/timeouts.

Batch writes, limit connections, tune sink parallelism, use bounded in-flight async I/O, or optimize downstream. **Never scale workers endlessly** against an unyielding sink.

### 14.3. Hot Keys and Per-Key Ordering

Suppose 90% of events share one `customerId` while 10% spread evenly. If per-key sequence ordering applies, that single owner bottlenecks.

~~~text
Worker P0: HOT key    → high queueAge
Worker P1: keys A, B  → idle
Worker P2: keys C, D  → idle
~~~

Adding global workers while keeping the HOT key pinned to one worker **never breaks sequential constraints**. Options:

- Parallelize stateless steps ahead of keyed state.
- Use partial aggregation when operations and dedup allow.
- Optimize state stores or per-key batching.
- Alter business models only when proven equivalent.

Never split `SET/UPDATE/DELETE` streams for the same entity across workers and combine additively.

### 14.4. Retry Storms and Bad Data

If a sink fails transiently and producers retry without backoff, queues fill with **repeated copies of identical work**:

- `offered_total` climbs while **unique logical events** stay flat.
- `queueDepth` and wait climb.
- CPU/DB burn cycles on replays instead of new work.
- Once healthy, sinks risk **double counting** without idempotency.

Enforce retry budgets, jittered exponential backoff, DLQs/quarantine for non-retryables, and clear identities/versions.

## 15. Batch, Streaming, and Distributed: Different Observation Needs

| Aspect | Finite Batch | Continuous Streaming | Multi-Worker / Cluster |
|---|---|---|---|
| Input scope | Closed manifest/file/range | Unbounded stream, offset/LSN | Partitions at differing progress |
| Queue depth | Waiting chunks/tasks | Continuously shifting backlog | Total and distribution across workers |
| Queue wait | Scheduler enqueue to task start | Broker/local queue to start | Consistent units and boundaries |
| Completion | All tasks done, merged, published | Per window/checkpoint/epoch | Partition barriers/fan-ins |
| Latency | Affected by job stragglers | Event lag, watermark lag, output freshness | Network shuffle, hot keys, retries |
| Backpressure | Bound chunks/staging | Pause source, bound state/queues | Source quotas, remote worker throttling |
| Correctness | Reconcile input vs. output counts | Dedup, replay, late events | Idempotent fan-in, ownership/epochs |

### 15.1. Batch: Large-Task Wait Differs From Per-Event Queue Wait

In batches, a scheduler might hold **one task representing 100,000 events** for 30 seconds before execution. Reporting `queueWait=30s` per event confuses scope when events haven't even been split into individual work items at that boundary.

Distinguish:

- `task_queue_wait`: time the task sat in the scheduler.
- `event_queue_wait`: when events are individually enqueued and timestamped.
- `batch_processing_duration`: batch execution duration.
- `job_completion_latency`: from manifest pinning to committed publish.

A task backlog of 10 could mean 1,000 or 100 million events depending on partitioning; pair with **estimated queued records/bytes**.

### 15.2. Streaming: Local Queue Wait Differs From Event-Time Lag

Example:

~~~text
eventTime=10:00
broker append=10:02
local enqueue=10:07
start processing=10:07:01
~~~

Local queue wait is only **1 second**, yet data is already **7 minutes 1 second** behind event time due to ingest or upstream lag. Showing only local waits misleads users into thinking outputs are fresh.

For windows, monitor:

- `event_time_lag` and `watermark_lag` for business-time progress.
- `queue_wait` to locate local stage stalls.
- `allowed_lateness` to govern late window updates vs. drops.
- `state_size` and open windows for memory pressure.

**Never advance watermarks just to “drain queues”** without source guarantees; that marks previously acceptable events `TOO_LATE` and corrupts results.

### 15.3. Distributed: Aggregated Metrics Must Preserve Distributions

A 10-worker cluster:

~~~text
9 workers queueDepth=0
1 worker  queueDepth=1000
~~~

Total depth=1000, per-worker mean=100, yet **the cause may be one hot partition**. Scaling the whole cluster won't unblock the skewed worker.

Dashboards should show:

- Cluster-wide backlog and growth rate.
- p95/p99 queue wait **merged from event-weighted histograms**.
- Top partitions by `oldest_queued_age`/lag.
- Worker busy/idle, checkpoint state, retries.
- Stage IDs and partition assignment epochs to follow backlog moves across rebalances.

Never dump every `customerId` into metric labels to hunt hot keys; use **access-controlled top-k reports** or safe sampling instead.

## 16. Observing Without Breaking Pipeline Correctness

Instrumentation runs inside business code. Poor or heavy instrumentation in hot paths becomes a bottleneck itself.

### 16.1. Never Block Workers to Emit Detailed Metrics

Easy mistake:

~~~java
for (Event event : events) {
    process(event);
    remoteMetricsServer.writeFullEventPayload(event);
}
~~~

Synchronously sending full payloads over the network per event:

- Inflates service time and trailing queue waits.
- Introduces a new failure point in the pipeline.
- Leaks sensitive fields.
- Measures **observability overhead** instead of business processing capacity.

Use **cost-bounded** counters/histograms/aggregations, periodic exports, controlled trace sampling, and monitor observability overhead itself.

### 16.2. Never Alter Business Classification for Metrics

Even when raising concurrency or queue size boosts `processed/s`, reconcile:

\[
N_{\mathrm{received}}=
N_{\mathrm{accepted}}+
N_{\mathrm{filtered}}+
N_{\mathrm{invalid}}+
N_{\mathrm{duplicate}}+
N_{\mathrm{conflict}}+
N_{\mathrm{pending}}
\]

Branches must match **real pipeline contracts**. If `rejectedBeforeAdmission` or `sourceDropped` exist, never omit them from accounting; maintain a separate equation at the **admission boundary**.

Likewise, `completed=1000` does not mean `committed=1000` while records still await sink ACKs.

### 16.3. Sequencing, Retries, and Checkpoints

For stateful processing:

- `queueDepth` can hit 0 while **pending version gaps** remain in state stores.
- Source offsets might advance while sink outputs remain uncommitted.
- Completed worker events can replay after crashes.
- One event may dequeue multiple times across retries yet contribute **once** to aggregates.

Metrics must separate **attempt counts** from **logical event counts**, backed by idempotency/transactions.

## 17. Load Testing and Verification Plan

### 17.1. Verify Instrumentation Before Measuring Capacity

| Test | Input / Condition | Required Observation |
|---|---|---|
| Empty queue | No events | Depth 0, no spurious wait samples |
| Single event, idle worker | Enqueue then immediate processing | Small queue wait, need not equal literally 0 ns |
| Blocked producer | Bounded queue full | Admission elapsed/retries rise; excluded from queue wait |
| Paused worker | Events keep entering until full | Depth / oldest age rise |
| Zero dequeues | Stuck consumer | Queue-wait histogram stops sampling while oldest age climbs |
| Two workers, simulated data | 8 events, 4 ms service | SumWait=24 ms, avgDepth≈1.412 |
| One worker, simulated data | 8 events, 4 ms service | SumWait=84 ms, avgDepth=2.625 |
| Retried event | Two deliveries, same ID | Attempts counted separately; business result not doubled |
| Invalid/filtered items | Multiple branches | Branch totals reconcile to input |
| Burst shift | Producer outpaces service | Depth and waits shift for matching reasons |
| Load drop | Sufficient capacity to drain | Depth / oldest age fall, zero dropped data |
| Sink error | Slow commit / timeout | Queue/in-flight rise, contracted backpressure and retries |
| Restart after dequeue | Pre-sink commit | Consistent replay/ACK, no lost logical event |
| Partition/worker shift | Keyed state rebalance | Preserves order; instrumentation tracks owner/epoch |

### 17.2. Test Multiple Arrival and Service Distributions

Never test solely with uniform streams:

1. **Steady load:** \(\lambda < \mu\), confirm queues stay bounded.
2. **Bursts:** short surges exceeding \(\mu\), check peak depth and drain recovery.
3. **Sustained overload:** persistent \(\lambda > \mu\), check transparent backpressure/rejection.
4. **Heavy-tailed service:** occasional very slow items, check p99 and oldest age.
5. **Hot keys:** most events hit one ordered key, check skew.
6. **Large payloads:** few items yet huge total bytes.
7. **Retry storms:** failing downstream, check bounded retries/queues.
8. **Idle partitions:** ensure watermarks/metrics don't misreport healthy vs. stalled.

Collect results under pinned JDK, JVM, CPU, GC, queue capacity, worker count, and sink configs. Run repeated warmed-up trials and document load-generator effects.

### 17.3. Requirements for a Valid Benchmark Report

A meaningful benchmark reports:

- Workload: event counts, payload sizes, invalid/replay rates, key counts.
- Boundaries: exact latency start and end points.
- Admission: offered, admitted, rejected, and queue retries.
- Throughput: admitted, started, completed, and committed rates.
- Distribution: mean, p50, p95, p99, max, oldest age; sample counts and window duration.
- Resources: queue items/bytes, CPU, memory, GC, contention, and network.
- Correctness: source coverage, per-key/window reconciliation, duplicate/failed/pending counts.
- Failures: timeout/retry/crash handling and whether sink committed.

**Never report “p99 is 100 ms” if un-enqueued requests were dropped**, or if samples cover only completed requests while thousands sit stuck.

## 18. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Plotting only instantaneous `queue.size()` | Misses time-weighted length and short peaks | Combine mean, peak, and oldest age |
| Averaging sparse gauge polls | Diverges from time-weighted mean | Integrate or sample rigorously |
| Starting queue timer before `put()` | Mixes producer blocking into queue wait | Separate admission wait from in-queue residence |
| Using `currentTimeMillis()` for microseconds | Skewed by wall-clock shifts and coarse resolution | Use `nanoTime` for elapsed intervals |
| Using event time as enqueue time | Confuses upstream lag with local queue wait | Track create, receive, enqueue, and start separately |
| Assuming `queueDepth=0` means idle | Workers may all be blocked in-flight | Measure in-flight, service, and sink |
| Trusting low wait histograms during zero dequeues | No new samples while consumers stall | Monitor oldest queued age |
| Averaging p95 across instances | Wrong system-wide quantiles | Merge compatible distributions/histograms |
| Plugging offered rate into Little's Law despite rejections | Mismatched system boundaries | Use admitted/completed under valid steady state |
| Applying Little's Law to infinitely growing backlogs | Wrong tail-latency forecasts | Detect overload, throttle source, track trend |
| Growing queue capacity to hide full queues | Lengthens waits and memory retention | Fix service bottleneck or admission |
| Adding workers against an overloaded sink | Spikes timeouts and retries | Apply rate limits, batching, and in-flight caps |
| Splitting a hot key across workers to cut wait | Corrupts state order | Keep per-key order; parallelize stateless steps |
| Silently dropping records to shrink queues | Pretty throughput, wrong data | Classify, contractually reject, or buffer durably |
| Counting items without tracking bytes | Huge payloads OOM even at low depth | Enforce byte budgets and payload-size histograms |
| Putting event IDs in metric labels | Cardinality explosion, data leaks | Use bounded stage/worker/partition labels |
| Counting retry attempts as unique events | Inflates input or revenue numbers | Separate logical IDs, dedup, and attempts |
| Ignoring instrumentation cost | Metrics themselves become bottleneck | Bounded sampling/aggregation, track overhead |
| Reconciling only grand totals | Offsetting per-key/window bugs escape | Reconcile branches, keys, periods, and source manifests |

## 19. Self-Check

### Questions

1. Distinguish `queueDepth`, `inFlight`, and `broker lag` when workers have received messages not yet committed.
2. If a producer blocks in `put()` for 100 ms and the item sits in the queue for 20 ms, which is admission wait and which is queue wait?
3. Why does `System.nanoTime()` suit in-JVM durations better than `System.currentTimeMillis()`?
4. Given eight waits `0,3,6,9,12,15,18,21` ms, compute mean and nearest-rank p95.
5. With 8 events over 32 ms totaling 84 ms queue wait, compute \(\lambda\), \(\bar W_q\), and \(\bar L_q\).
6. With two workers, total wait is 24 ms across 17 ms. What are mean wait and time-weighted mean depth?
7. How can a queue have instantaneous depth 0 yet huge end-to-end latency?
8. A consumer stops dequeuing for 1 minute. What happens to the dequeued-item wait histogram vs. oldest queued age?
9. Why can't you average two workers' p95s to get system p95?
10. If 40% of requests reject and the admitted 60% see tiny p99 wait, can you declare the system meets SLO for all requests?
11. How must \(L,\lambda,W\) align in scope for Little's Law?
12. When queue depth grows continuously, which additional rates should you inspect and what does that say about steady state?
13. Why can an item-bounded queue fail to protect heap when payload sizes vary widely?
14. One hot key creates backlog on one worker while others sit idle. Why might adding workers fail to help?
15. When the sink slows, why can queue wait rise in upstream stages too?
16. Why can `queue.size()` return 0 immediately after a successful `offer`?
17. In the real-time demo, why shouldn't you assert `meanQueueWaitMs == 10.5` or `maxObservedDepth == 3`?
18. Distinguish `event-time lag`, `queue wait`, and `output freshness`.
19. A batch scheduler holds 10 pending tasks of 100,000 events each. Why is describing it simply as “queue depth 10 events” misleading?
20. If a worker crashes after dequeueing before sink commit, what do completion metrics and replay strategies need to prevent data loss?

### Answer Hints

1. `queueDepth` counts items awaiting service in the defined queue; `inFlight` counts items handed to workers not yet done; broker lag sits in the log/broker domain and can differ from both.
2. **Admission wait = 100 ms**, **queue wait = 20 ms**; never combine both into one queue-wait metric.
3. `nanoTime()` measures elapsed time immune to wall-clock adjustments; only subtract readings from the same clock source.
4. **Mean = 10.5 ms**, **p95 = 21 ms** by nearest rank for N=8.
5. \(\lambda=8/32=0.25\) events/ms; \(\bar W_q=84/8=10.5\) ms; \(\bar L_q=84/32=2.625\) events.
6. Mean wait = **3 ms**; mean depth = \(24/17\approx1.412\) events.
7. Workers may block in service/sink, producers may block pre-admission, or another queue bottlenecks.
8. The **departed-item** histogram stops receiving samples while oldest queued age keeps climbing.
9. Quantiles do not combine by averaging; merge compatible histograms/distributions sharing units and buckets.
10. **No**. Rejections are a distinct outcome of offered load and must be measured and governed by SLAs per contract.
11. \(L,\lambda,W\) must cover the **exact same system boundary** and work population, under steady state or properly bounded finite intervals.
12. Check admitted arrival rate, dequeue/completion rate, and \(\Delta Q/\Delta t\) trend. Under sustained overload without throttling, queues never reach steady state.
13. One slot can reference a multi-MB object; track and bound bytes alongside item counts.
14. Keys enforce ordering/state ownership; arbitrary splitting breaks business semantics. Address the per-key/operator bottleneck directly.
15. Upstream workers wait on downstream, lowering dequeue rate and propagating backpressure to upstream queues.
16. A consumer can pop the item between `offer` succeeding and `size()` executing — it's only a point-in-time sample.
17. Thread scheduling, CPU/GC, backoff, and real clocks vary; assert only contracted business invariants and structural bounds.
18. Event-time lag tracks delay vs. business timestamp; queue wait tracks time inside a specific queue; output freshness tracks how current published outputs are.
19. The queue's unit is **tasks**, not events; report task count, estimated queued events/bytes, and wait times at both levels.
20. Consistent state/offsets/ACKs and sink commits, or replay/idempotency; never confuse `completed` with `committed`.

## Takeaways

- **Queue depth shows how many items wait; queue wait shows how long each admitted item waited.** Measure both to understand congestion.
- **Producer admission wait, queue wait, service time, and end-to-end latency are distinct intervals.** Misplacing timestamps ruins load-regulation decisions.
- **Time-weighted mean depth** rarely equals the average of a few `size()` samples; p95/p99 require merging valid distributions rather than averaging quantiles.
- **Little's Law** links \(\bar L_q,\lambda,\bar W_q\) when boundaries and conditions hold; in empty-to-empty finite batches, queue area equals total wait time.
- **Low depth doesn't prove health**: producers may be blocked, workers hung in-flight, old events stuck, or upstream lag massive.
- **Bounded queues and backpressure protect resources**, yet require reject/retry/pause policies to avoid silently losing data.
- **Batch, streaming, and distributed pipelines** contain layered queues, state, and offsets; monitor per stage, key/partition, and commit milestone.
- **Never trade correctness for lower queue wait.** Reconcile inputs, error classes, replays, window state, per-key totals, and sink commits before and after tuning workers, queue bounds, or source rates.

In **DATA_PROCESSING**, accurate queue observation underpins safely regulating pipelines that **normalize, filter, transform, join, group, and aggregate**. A useful dashboard answers: **“Where is work waiting, how long has it waited, why hasn't it cleared, and under load regulation are data and final results still accurate?”**
