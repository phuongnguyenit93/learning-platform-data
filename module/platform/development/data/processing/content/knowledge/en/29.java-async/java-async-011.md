# Java `Flow` and the Demand-Driven Data Request Model

> **Chapter:** Java Async  
> **Module:** `DATA_PROCESSING` — Designing data processing pipelines through normalization, filtering, transformation, grouping, joining, and aggregation with Java Collections and the Stream API; distinguishing batch, streaming, and distributed processing while addressing state, time windows, load control, error handling, and result verification.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain the **demand-regulated push model**: Publishers emit `onNext` strictly within cumulative demand granted via `Subscription.request(n)`, rather than pushing unboundedly at source speed.
2. Distinguish the four interfaces in `java.util.concurrent.Flow`: `Publisher<T>`, `Subscriber<T>`, `Subscription`, and `Processor<T,R>`.
3. Describe the lifecycle `onSubscribe → onNext* → onComplete/onError`; how `cancel()`, protocol errors, and failing to call `request` affect progress.
4. Calculate **outstanding demand**, cumulative demand, delivered items, internal buffer queues, and backpressure boundaries; avoid confusing `request(1)` with a total buffer limit of one element.
5. Use Java 17's `SubmissionPublisher` for asynchronous publishing, distinguishing `submit`, `offer`, capacity, drop policies, `close`, and `closeExceptionally`.
6. Write a Java 17 program with a `Flow.Subscriber<Payment>` calling `request(1)` after each `onNext`, synchronizing completion with `CountDownLatch`, and reconciling per-customer `BigDecimal SUM/COUNT` against a Stream API oracle.
7. Design multi-stage `Processor`/pipeline flows so downstream demand propagates upstream; avoid accidentally calling `request(Long.MAX_VALUE)` or buffering unboundedly.
8. Distinguish **intra-JVM Java Flow** from distributed streaming engines: offsets, checkpoints, event-time windows, replay, idempotent sinks, retries, and output guarantees are not built into `Flow`.
9. Select metrics, fault injection, and test cases covering demand, ordering, cancellation, errors, buffer overflow, slow consumers, hot keys, and duplicate data.

## 2. The Problem: A Source Faster Than Downstream Processing

Suppose a service reads 6,000 payments/second while enrichment and revenue persistence sustain only 2,000 payments/second. If the source keeps pushing into an unbounded queue:

\[
\Delta Q = 6.000-2.000=4.000\ \mathrm{records/second}.
\]

After 30 seconds, the backlog grows by roughly **120,000 records**, excluding initial backlog, retries, and burst variations. If each record plus metadata averages 500 bytes:

\[
120.000\times500\approx60.000.000\ \mathrm{bytes}\approx60\ \mathrm{MB}.
\]

This is illustrative; real overhead includes object headers, queue nodes, references, keys, GC, batches, and state. Unbounded queues lead to `OutOfMemoryError`, severe latency spikes, slow checkpoints, and retry storms.

**The problem cannot be solved merely by adding threads.** Downstream needs a way to signal **how many items it is ready to accept** and send that signal back upstream. Java `Flow` defines a *protocol* for that coordination.

```mermaid
flowchart LR
    SRC["Payment source / upstream"] --> PUB["Flow.Publisher<Payment>"]
    PUB -->|onSubscribe(subscription)| SUB["Flow.Subscriber<Payment>"]
    SUB -->|"request(n): grant demand"| PUB
    PUB -->|"onNext(payment): up to granted count"| SUB
    SUB --> PROC["Validate → filter → SUM/COUNT"]
    PROC --> SINK["Idempotent sink / report"]
```

Data flows **from Publisher to Subscriber** via `onNext`, while throttling signals (*demand signals*) flow **from Subscriber to Publisher** via `request(n)`.

## 3. Demand-Driven Is Not "Subscriber Pulling Each Element via `next()`"

With `Iterator` or a standard Java `Stream`, the consumer invokes `next()` or a terminal operation to pull elements synchronously. With `Flow`:

- **Publisher** pushes `onNext(item)` signals to the Subscriber.
- **Subscriber** controls the **upper bound on new `onNext` signals** it is willing to receive via `Subscription.request(n)`.
- A Publisher may read, compute, or **buffer** items internally depending on implementation; demand primarily governs **delivery to the Subscriber**, without guaranteeing upstream I/O stopped at that exact count.
- `request(n)` **does not return an element** like `Iterator.next()`; items may arrive asynchronously afterward.

### Comparing Mechanisms

| Mechanism | Who Decides Delivery Timing | Load Throttling | Notes |
|---|---|---|---|
| `Iterator.next()` | Caller pulls elements | Paced by caller loop | No standard async callback protocol |
| `Stream.collect(...)` | Terminal op drives pipeline | Can be lazy/short-circuiting | No `Flow.Subscription` demand |
| `BlockingQueue.take()` | Consumer waits on queue | Capacity/`put` can block producer | Does not standardize Flow terminal/error signals |
| `CompletableFuture<T>` | Single async result | Has no multi-item demand itself | Fits one result or future chain |
| `Flow.Publisher<T>` | Publisher emits within demand | `Subscription.request(n)`, implementation-defined buffer | Async multi-element protocol |
| Distributed streaming engine | Source, network, operators, and sink coordinate | Backpressure + state/checkpoints/partitions | Can provide watermarks, failover, connectors |

Java `Flow` fits wiring **asynchronous components inside an application**, yet never replaces message brokers, database transactions, or streaming engines by default.

## 4. The Four Core Interfaces of `java.util.concurrent.Flow`

`Flow` arrived in Java 9 and is part of Java 17. Conceptually:

```java
import java.util.concurrent.Flow;

// Abbreviated signatures; DO NOT rewrite JDK interfaces.
interface Publisher<T> {
    void subscribe(Flow.Subscriber<? super T> subscriber);
}

interface Subscriber<T> {
    void onSubscribe(Flow.Subscription subscription);
    void onNext(T item);
    void onError(Throwable throwable);
    void onComplete();
}

interface Subscription {
    void request(long n);
    void cancel();
}

interface Processor<T, R>
        extends Flow.Subscriber<T>, Flow.Publisher<R> {
}
```

In real programs, use `Flow.Publisher`, `Flow.Subscriber`, `Flow.Subscription`, and `Flow.Processor` directly rather than redefining these illustrative interfaces.

| Component | Role | Key Responsibilities |
|---|---|---|
| `Publisher<T>` | Source emitting `T` items | Accepts `subscribe`, issues `Subscription`, never exceeds demand |
| `Subscriber<T>` | Receiver processing `T` | Retains `Subscription`, requests demand, handles `onNext` and terminal signals |
| `Subscription` | Link between one publisher and subscriber | `request(n)` adds demand; `cancel()` stops further interest |
| `Processor<T,R>` | Both input `Subscriber<T>` and output `Publisher<R>` | Transforms data and properly relays demand/terminal/cancel signals |

### Do Not Confuse `Publisher` with Durable Retained Storage

`Publisher` is a **data-emission interface**, not a durable log requirement. `SubmissionPublisher` is not a replay log. A subscriber joining after items were already emitted **does not automatically replay history** like a consumer reading a topic with retention.

Replay, checkpoints, and transactional sinks require dedicated storage and protocols outside `Flow`.

## 5. Proper Lifecycle: `onSubscribe`, `onNext`, and Terminal Signals

A valid Subscriber typically follows:

```mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Subscribed: onSubscribe(subscription)
    Subscribed --> Subscribed: request(n > 0)
    Subscribed --> Receiving: onNext(item) while demand remains
    Receiving --> Receiving: onNext(item) while demand remains
    Receiving --> Subscribed: request more / await data
    Subscribed --> Completed: onComplete()
    Receiving --> Completed: onComplete()
    Subscribed --> Failed: onError(error)
    Receiving --> Failed: onError(error)
    Subscribed --> Cancelled: cancel()
    Receiving --> Cancelled: cancel()
    Completed --> [*]
    Failed --> [*]
    Cancelled --> [*]
```

This is a **conceptual diagram**; `request` can be called inside `onSubscribe` and inside `onNext`. Key rules:

1. `onSubscribe(subscription)` is called **before** any `onNext/onError/onComplete` signals for that `Subscription`.
2. `onNext(item)` is emitted only within unused demand.
3. `onError(error)` and `onComplete()` are **mutually exclusive terminal signals**: once terminal, no further `onNext` may be delivered to that Subscriber.
4. `cancel()` indicates the Subscriber wants no further items. Cancellation **does not require** the Publisher to invoke `onComplete`; in-flight signals may still arrive depending on implementation/timing.
5. A Subscriber requesting no further demand causes the Publisher to stop delivering items **without error**; that is normal protocol waiting.
6. Signals to a single Subscriber must be **serialized per protocol**—a compliant Publisher never invokes two `onNext` calls concurrently on the same `Subscription`.

### Typical Timeline

```mermaid
sequenceDiagram
    participant P as Publisher
    participant S as Subscriber
    S->>P: subscribe(S)
    P->>S: onSubscribe(subscription)
    S->>P: subscription.request(2)
    P->>S: onNext(e-01)
    P->>S: onNext(e-02)
    Note over P,S: Demand exhausted; e-03 not emitted yet
    S->>P: subscription.request(1)
    P->>S: onNext(e-03)
    P->>S: onComplete()
```

No `onNext(e-03)` arrives when demand is 0. However, a buffered Publisher may **have already placed `e-03` in its internal queue** before permission to deliver it arrives.

## 6. The Math of Demand: Item-Count Credit Accounting

Let:

- `R` be the cumulative sum of valid `request(n)` calls since subscription, using saturating addition.
- `E` be the total `onNext` signals delivered on the `Subscription`.
- `D` be **outstanding demand**, the maximum new signals permitted for delivery.

Simple formula:

\[
D=\max(R-E,0),
\]

remembering that summing demand in `long` must saturate at `Long.MAX_VALUE` without wrapping negative.

When the Subscriber calls `request(3)`:

```text
Initially:
  requested = 0, emitted = 0, outstanding = 0

request(3):
  requested = 3, emitted = 0, outstanding = 3

onNext(A):
  requested = 3, emitted = 1, outstanding = 2

onNext(B):
  requested = 3, emitted = 2, outstanding = 1

request(2):
  requested = 5, emitted = 2, outstanding = 3

onNext(C), onNext(D), onNext(E):
  requested = 5, emitted = 5, outstanding = 0
```

### `request` Accumulates—It Does Not Overwrite

Calling `request(2)` followed by `request(3)` before receiving items gives a total demand of **5**, not 3:

```text
request(2) + request(3)
  => can receive up to 5 onNext signals until further demand is granted.
```

### `request(Long.MAX_VALUE)` Means Practically Unbounded

It typically signals effectively unlimited demand at the `Subscription` level. In a pipeline with a fast upstream and slow downstream, this disables per-item throttling. **Never request infinity just to unstick a hanging example**; design an explicit demand strategy first.

### `request(0)` and Negative Requests Are Protocol Violations

`Subscription.request(n)` requires `n > 0`. By contract, non-positive requests require the Publisher to signal `IllegalArgumentException` via `onError` (per protocol terminal/error rules). Never treat `request(0)` as a "safe pause"; to stop receiving temporarily, simply **refrain from calling `request`** and let outstanding demand reach zero.

### Avoiding Demand Overflow

A custom Publisher implementing `Subscription` must use **saturating addition** instead of:

```java
// WRONG: long can overflow to negative.
requested += n;
```

Safe arithmetic idea:

```java
static long saturatingAddPositive(long current, long increment) {
    // Assumes current >= 0, increment > 0.
    if (current >= Long.MAX_VALUE - increment) {
        return Long.MAX_VALUE;
    }
    return current + increment;
}
```

This illustrates only demand arithmetic; a concurrent `Subscription` must also guard atomicity, visibility, cancellation, terminal state, and drain coordination.

## 7. Demand-Based Backpressure Differs from Queue Capacity

**Demand and capacity are two valves at different layers.**

- `request(n)` governs how many `onNext` signals the Publisher may deliver to the Subscriber.
- Buffer capacity governs how many records the Publisher may hold while waiting for demand or slower Subscriber processing.
- Source rate and upstream queues dictate how much data keeps arriving at the Publisher.
- Subscriber latency, worker concurrency, and sink throughput dictate actual drain speed.

```mermaid
flowchart LR
    U["Upstream 6k events/s"] --> Q["Bounded Publisher buffer"]
    Q -->|"onNext per demand"| S["Subscriber 2k events/s"]
    S -->|"request(1), request(batchSize)"| Q
    Q --> X{"Buffer full?"}
    X -->|submit| B["Producer may block"]
    X -->|offer with policy| O["May drop / return status"]
    B --> U
    O --> U
```

A Subscriber calling `request(1)` **does not mean** the Publisher holds at most one item in RAM. `SubmissionPublisher` keeps an internal buffer; producers may `submit` multiple events before `onNext` consumes them, up to configured capacity and overflow policy.

### Limits to Monitor Independently

| Limit | Example | What It Protects |
|---|---|---|
| Outstanding demand | `request(1)` | `onNext` deliveries permitted |
| Publisher buffer | `maxBufferCapacity` | Pending items buffered per Subscription |
| Concurrent tasks | `maxInFlight=32` | CPU/threads/sockets and dependency latency |
| Bounded input queue | `ArrayBlockingQueue(1000)` | Memory before the Publisher |
| HTTP rate limit | 100 requests/second | External enrichment service |
| Batch size | 500 events/batch | Processing unit and checkpoint granularity |
| Sink throughput | 2,000 events/second | Sustainable effective write rate |
| Retry budget | 3 attempts/10s | Prevents overload amplification |

**Never inflate buffers endlessly to hide rate mismatches.** Doing so only moves failure from downstream into upstream out-of-memory crashes.

## 8. `SubmissionPublisher`: Built-In JDK Implementation

`java.util.concurrent.SubmissionPublisher<T>` is a built-in `Flow.Publisher<T>` available since Java 9. It uses an executor to deliver signals asynchronously to subscribers and maintains a configurable bounded buffer.

Common APIs:

```java
ExecutorService executor = Executors.newSingleThreadExecutor();

SubmissionPublisher<String> publisher =
    new SubmissionPublisher<>(executor, 8);

publisher.subscribe(subscriber);
publisher.submit("e-01");
publisher.submit("e-02");
publisher.close();
```

This is an **incomplete snippet**: `subscriber` must implement `Flow.Subscriber<String>`, and the application must manage terminal awaiting, executor shutdown, and error handling.

### Key Points to Remember

1. `subscribe` registers a Subscriber; callback delivery runs asynchronously on the executor.
2. `submit(item)` accepts the item and may **block** until buffer space frees up per contract when full.
3. `offer(...)` attempts non-blocking (or timed) submission with an overflow drop callback per overload.
4. `close()` signals normal termination after accepted items are processed per protocol; `onComplete` is not guaranteed to finish before `close` returns.
5. `closeExceptionally(error)` closes with an error, delivering `onError` to Subscribers per protocol.
6. `SubmissionPublisher` is a **fan-out publisher**: each item is delivered to every subscriber, each with its own demand/buffer; it is not a competing-consumer work queue where one item goes to one worker.
7. `SubmissionPublisher` is **not a durable message broker**; restarts lose unpersisted history unless the application designs durable source replay.

### Do Not Mistake `submit` Return Value for Business ACK

`submit` returns an estimated subscriber lag/buffer metric per the API, not confirmation that every subscriber succeeded, checkpoints persisted, or database sinks committed. **An event entering the buffer does not mean the payment is in the final report.**

## 9. Sample Dataset: Testing Both Demand and `SUM/COUNT` Reconciliation

This lesson uses seven normalized records:

| sourceOrdinal | eventId | customerId | status | amountUsd |
|---:|---|---|---|---:|
| 0 | e-04 | c-02 | PAID | 5.00 |
| 1 | e-01 | c-01 | PAID | 100.00 |
| 2 | e-05 | c-03 | PENDING | 999.00 |
| 3 | e-03 | c-02 | PAID | 40.00 |
| 4 | e-07 | c-03 | PAID | 7.50 |
| 5 | e-02 | c-01 | PAID | 20.50 |
| 6 | e-06 | c-03 | PAID | 12.50 |

Contract:

- Every event is validated; `PENDING` does not count toward revenue.
- Each event in the source snapshot has a unique `eventId`.
- `BigDecimal` has exact scale 2, non-negative amount, and non-blank `customerId`.
- `Flow.Subscriber` calls `request(1)` initially; only after processing one item successfully does it call `request(1)` for the next.
- After `onComplete`, compare results against an independent Java Stream API calculation.
- **No retries/duplicates** exist in this sample; idempotent sinks are analyzed separately.

Oracle:

| customerId | SUM(amountUsd) | COUNT(PAID) |
|---|---:|---:|
| c-01 | 120.50 | 2 |
| c-02 | 45.00 | 2 |
| c-03 | 20.00 | 2 |
| **Total** | **185.50** | **6** |

Total `onNext` delivered = **7**. `PAID` records = **6**, `PENDING` = **1**. These are three distinct metrics: **delivered**, **eligible**, and **filtered**.

## 10. Complete Java 17 Program: `SubmissionPublisher` and Item-by-Item Requests

This example uses a `SubmissionPublisher<Payment>` backed by a single-threaded executor for predictable callback ordering, plus a `Subscriber` computing `SUM/COUNT` and granting demand **one item at a time**. `CountDownLatch` awaits `onComplete/onError` before verification.

Save as `JavaFlowDemandExample.java`:

```java
import java.math.BigDecimal;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;
import java.util.stream.Collectors;

public class JavaFlowDemandExample {
    enum Status { PAID, PENDING }

    record Payment(
        String eventId,
        String customerId,
        Status status,
        BigDecimal amountUsd
    ) {}

    record Stats(BigDecimal sumUsd, long count) {
        Stats plus(Stats other) {
            return new Stats(
                sumUsd.add(other.sumUsd()),
                Math.addExact(count, other.count())
            );
        }
    }

    static void validate(Payment p) {
        if (p == null
                || p.eventId() == null || p.eventId().isBlank()
                || p.customerId() == null || p.customerId().isBlank()
                || p.status() == null
                || p.amountUsd() == null
                || p.amountUsd().signum() < 0
                || p.amountUsd().scale() != 2) {
            throw new IllegalArgumentException("INVALID_PAYMENT");
        }
    }

    static Payment p(
            String id, String customer, Status status, String amount) {
        return new Payment(
            id, customer, status, new BigDecimal(amount));
    }

    static final class RevenueSubscriber
            implements Flow.Subscriber<Payment> {

        private final CountDownLatch terminal = new CountDownLatch(1);
        private final AtomicReference<Throwable> failure =
            new AtomicReference<>();
        private final Map<String, Stats> totals = new HashMap<>();

        private Flow.Subscription subscription;
        private long received;
        private long paid;
        private long filtered;

        @Override
        public void onSubscribe(Flow.Subscription s) {
            if (subscription != null) {
                s.cancel(); // Never bind two subscriptions into one state.
                return;
            }
            subscription = s;
            s.request(1);  // Allow only 1 initial onNext.
        }

        @Override
        public void onNext(Payment payment) {
            try {
                validate(payment);
                received = Math.addExact(received, 1);
                if (payment.status() == Status.PAID) {
                    totals.merge(
                        payment.customerId(),
                        new Stats(payment.amountUsd(), 1),
                        Stats::plus
                    );
                    paid = Math.addExact(paid, 1);
                } else {
                    filtered = Math.addExact(filtered, 1);
                }

                // Grant next credit only after finishing this item.
                subscription.request(1);
            } catch (RuntimeException error) {
                failure.compareAndSet(null, error);
                subscription.cancel();
                terminal.countDown();
            }
        }

        @Override
        public void onError(Throwable error) {
            failure.compareAndSet(null, error);
            terminal.countDown();
        }

        @Override
        public void onComplete() {
            terminal.countDown();
        }

        boolean await(long timeout, TimeUnit unit)
                throws InterruptedException {
            return terminal.await(timeout, unit);
        }

        Throwable failure() { return failure.get(); }

        // Call only after terminal latch has completed.
        Map<String, Stats> snapshot() { return Map.copyOf(totals); }
        long received() { return received; }
        long paid() { return paid; }
        long filtered() { return filtered; }
    }

    public static void main(String[] args)
            throws InterruptedException {

        List<Payment> source = List.of(
            p("e-04", "c-02", Status.PAID, "5.00"),
            p("e-01", "c-01", Status.PAID, "100.00"),
            p("e-05", "c-03", Status.PENDING, "999.00"),
            p("e-03", "c-02", Status.PAID, "40.00"),
            p("e-07", "c-03", Status.PAID, "7.50"),
            p("e-02", "c-01", Status.PAID, "20.50"),
            p("e-06", "c-03", Status.PAID, "12.50")
        );
        source.forEach(JavaFlowDemandExample::validate);

        // Independent oracle using only Collection/Stream API.
        Map<String, Stats> expected = source.stream()
            .filter(p -> p.status() == Status.PAID)
            .collect(Collectors.toMap(
                Payment::customerId,
                p -> new Stats(p.amountUsd(), 1),
                Stats::plus
            ));

        ExecutorService executor = Executors.newSingleThreadExecutor();
        RevenueSubscriber subscriber = new RevenueSubscriber();

        try (SubmissionPublisher<Payment> publisher =
                new SubmissionPublisher<>(executor, 8)) {
            publisher.subscribe(subscriber);

            // Seven items fit in buffer capacity 8, yet producer
            // can still buffer before subscriber requests.
            for (Payment payment : source) {
                publisher.submit(payment);
            }
            publisher.close(); // Signal terminal after data submission finishes.

            if (!subscriber.await(10, TimeUnit.SECONDS)) {
                throw new IllegalStateException("FLOW_TIMEOUT");
            }
            if (subscriber.failure() != null) {
                throw new IllegalStateException(
                    "FLOW_SUBSCRIBER_FAILED",
                    subscriber.failure());
            }

            Map<String, Stats> actual = subscriber.snapshot();
            if (subscriber.received() != 7
                    || subscriber.paid() != 6
                    || subscriber.filtered() != 1
                    || !actual.equals(expected)
                    || !new Stats(new BigDecimal("120.50"), 2)
                        .equals(actual.get("c-01"))
                    || !new Stats(new BigDecimal("45.00"), 2)
                        .equals(actual.get("c-02"))
                    || !new Stats(new BigDecimal("20.00"), 2)
                        .equals(actual.get("c-03"))) {
                throw new AssertionError("FLOW_RECONCILIATION_FAILED");
            }

            System.out.println(
                "Received=" + subscriber.received()
                + " Paid=" + subscriber.paid()
                + " Filtered=" + subscriber.filtered());

            new TreeMap<>(actual).forEach((customer, stats) ->
                System.out.println(
                    customer
                    + " sum=" + stats.sumUsd().toPlainString()
                    + " count=" + stats.count()));

            System.out.println("Flow matches Stream oracle=true");
        } finally {
            executor.shutdownNow();
        }
    }
}
```

Expected output:

```text
Received=7 Paid=6 Filtered=1
c-01 sum=120.50 count=2
c-02 sum=45.00 count=2
c-03 sum=20.00 count=2
Flow matches Stream oracle=true
```

**Intentional limitations:** the example configures `SubmissionPublisher` with buffer capacity 8 and requests item-by-item; it does **not** prove the publisher holds only one item in memory at any instant, does not simulate an infinite source, and does not persist checkpoints. `CountDownLatch` synchronizes reading results after termination within the same JVM; it is not a broker ACK or sink transaction commit.

### Why Does the Program Wait for `onComplete`?

`SubmissionPublisher` dispatches callbacks asynchronously; code calling `submit` and `close` cannot immediately read `totals` assuming the subscriber already finished. `terminal.await(...)` ensures all pre-terminal callbacks were observed per protocol.

### Why Not Use `Thread.sleep(...)` to Guess Completion?

Fixed sleeps create no happens-before synchronization and do not guarantee `onComplete` fired. Slow machines, GC pauses, or CPU load make sleeps too short; fast runs waste time. `CountDownLatch` or proper completion/error signaling is exact. Timeouts serve as **failure bounds**, not normal completion detection.

### Why Doesn't This Code Need a Concurrent `HashMap`?

The example uses a single subscriber receiving serialized callbacks per contract on a single-threaded executor. The map is mutated only in `onNext` and read only after the latch releases; there are zero concurrent writes. If multiple subscribers update a shared map or multiple sources emit concurrently, enforce explicit ownership, aggregation, or thread safety.

### Why Catch `RuntimeException` Inside `onNext`?

If validation or aggregation fails, the subscriber records the error, calls `cancel()`, and releases the latch so `main` never hangs forever. Never treat an invalid record as a valid payment or keep calling `request(1)` after an unhandled error. This demonstrates **fail-fast** handling; production pipelines might route invalid records to durable quarantine before deciding source ACK per contract.

### Note on Subscriber Termination After `cancel`

In this example, `cancel()` does not necessarily cause the Publisher to invoke `onComplete`. Thus, error handling inside `onNext` **explicitly calls `terminal.countDown()`**. Waiting solely on `onComplete` after cancellation can hang an application.

## 11. Analyzing the Demand Flow of the Example

Suppose the Publisher initially submitted all seven `Payment` items into its buffer as the Subscriber registered. After `onSubscribe`, the Subscriber calls `request(1)`:

```text
T0: Subscriber onSubscribe → request(1)
    outstanding demand = 1

T1: Publisher emits onNext(e-04)
    outstanding demand before refill = 0
    Subscriber validates + aggregates c-02 += 5.00
    Subscriber calls request(1)

T2: Publisher emits onNext(e-01)
    Subscriber aggregates c-01 += 100.00
    Subscriber calls request(1)

T3: Publisher emits onNext(e-05 PENDING)
    Subscriber increments filtered += 1
    Subscriber calls request(1)

...
T7: Publisher emits onNext(e-06)
    Subscriber aggregates c-03 += 12.50
    Subscriber calls request(1)

T8: Publisher closed and buffer drained → onComplete
    CountDownLatch released
```

**This is a logical timeline**, not proof that `submit` runs only once per `request`. Producers can preload buffers. Here `request(1)` is called after finishing **every** item, including filtered `PENDING` ones: demand counts `onNext` items, not only `PAID` items.

### Why Request More After Processing?

Requesting at the start of `onNext` before heavy I/O or sink writes lets the Publisher treat downstream as ready even though the worker is still busy. Depending on design, that increases in-flight work or downstream buffering.

Still, calling `request` after processing **does not** guarantee durable persistence; this example merely updates an in-RAM `Map`. With real sinks, tie requests/ACKs to durable completion and concurrency budgets; see the checkpoint/effects section.

### Why Can Outstanding Demand Remain After the Last Item?

Calling `request(1)` after every `onNext` leaves one unused credit after the final item when the source ends. The Publisher can still emit `onComplete()` **without having to emit another `onNext` to consume that credit**. `request(n)` is an upper bound on deliverable items, not a promise that `n` items exist.

### Demand Is Not a Checkpoint

Receiving `onNext(e-02)` and calling the next `request(1)` does not mean the broker persisted `nextOffset=6`. If the sink commits while the source remains un-ACKed, replay can occur; handle with idempotency or transactions.

## 12. Producer Submissions: `submit` May Block, `offer` Uses Overflow Policies

`SubmissionPublisher.submit(item)` and `offer(item, ...)` serve different goals:

| API | When Buffer Is Full | Return Value / Meaning | Risk |
|---|---|---|---|
| `submit(item)` | May block caller waiting for slow subscriber space | Estimated lag metric, **not a business ACK** | Caller thread blocks if downstream stops requesting |
| `offer(item, onDrop)` | May reject/drop item per callback policy | Offer/lag result, negative if dropped | Data loss if policy drops items |
| `offer(item, timeout, unit, onDrop)` | Waits up to timeout, then handles overflow | Offer/lag or drop per API | Must handle timeout expiration |
| `close()` | Stops intake, emits normal completion | Does not prove DB sink committed | Calling too early omits events |
| `closeExceptionally(error)` | Closes with error | Subscribers receive `onError` per protocol | Does not roll back earlier side effects |

### Example Using `offer` with Drop Counting

```java
AtomicInteger dropCallbacks = new AtomicInteger();

int result = publisher.offer(
    payment,
    (subscriber, item) -> {
        dropCallbacks.incrementAndGet();
        return false; // Do not retry; allow drop.
    }
);

if (result < 0) {
    // Per API, at least one subscriber dropped the item.
    // This loses revenue data without replay.
}
```

This is an **illustrative snippet** requiring `import java.util.concurrent.atomic.AtomicInteger` and `publisher/payment` in scope. `onDrop` fires when the buffer cannot accept the item; returning `true` asks the API to retry once—**not** a durable retry mechanism or loss-free guarantee.

For financial data, never drop silently just to keep latency low. If sampling/dropping is permitted, define explicit rules and metrics; otherwise enforce backpressure, bounded durable handoffs, or source replay.

### Never Block an Executor Needed to Drain the Buffer

A classic design bug runs upstream `submit` on **the same single-thread executor** that the Publisher relies on to deliver `onNext` and receive `request`. When the buffer fills, `submit` blocks; no thread remains to run the downstream callback and drain the buffer → deadlock/starvation.

When wiring multi-stage `SubmissionPublisher` pipelines:

- Use separate executors or adequate thread allocation for potentially blocking calls.
- Avoid long blocking HTTP I/O inside callbacks of a tiny unthrottled executor.
- Add timeouts, cancellation, and queue/latency instrumentation.
- Never wire cyclic `submit` pipelines without preventing reentrant deadlocks.
- Stress-test with subscribers that never request or request very slowly.

## 13. Batch Throttling Model: `request(batchSize)`

`request(1)` is simple and tight, yet per-item signaling can add overhead at high throughput. Subscribers can maintain a **demand window**:

```text
onSubscribe:
  request(32)
  outstanding = 32

onNext(item):
  process item
  every 16 completed items:
    request(16) to replenish credit

=> outstanding demand stays bounded, never grows unboundedly
```

This is a conceptual replenishment loop; for async processing, distinguish **received** from **completed processing**. Refill only when downstream truly has capacity.

### Refilling on Completion vs. Refilling on Receipt

Suppose `onNext` simply enqueues an event for another worker. Requesting 1 immediately after enqueueing lets the queue outgrow sink capacity unless the queue itself enforces capacity/backpressure.

A sounder async pattern:

1. Cap downstream at `maxInFlight` operations.
2. When `onNext` arrives, **claim a slot**.
3. Only upon completion (covering both success and error policy) release the slot and call `request(1)`.
4. When saturated, stop issuing new demand; if demand was pre-granted, bound buffers/state for it.
5. On pipeline stop, `cancel` and settle/roll back in-flight items per contract.

### Item-Count Demand Does Not Bound Bytes or CPU

`request(32)` caps deliveries at 32 `onNext` signals, yet a single item could hold a 100 MB payload, a 1-million-child list, or compressed blobs. To protect RAM and CPU, add **byte, fan-out, time, and keyed-state budgets** alongside item counts.

### Adaptive Demand

Systems can tune `batchSize` dynamically based on p95 latency, queue depth, memory pressure, and rate limits. Avoid oscillation—ramping too fast after quiet periods or dropping too slowly under sink saturation. Adaptive pacing is custom control logic, not built into `Flow.request(n)`.

## 14. `Processor`: Receiving Upstream and Publishing Downstream

`Flow.Processor<T,R>` extends both `Flow.Subscriber<T>` and `Flow.Publisher<R>`. It typically models an intermediate stage:
- Receives `Payment` from an upstream Publisher.
- Validates/filters/normalizes or maps `Payment` to `Contribution`.
- Emits `Contribution` to the downstream Subscriber.
- Translates downstream demand into upstream demand.
- Propagates terminal/error/cancel signals properly.

```mermaid
flowchart LR
    A["Publisher<RawPayment>"] --> B["Processor<RawPayment, Payment>"]
    B --> C["Processor<Payment, Contribution>"]
    C --> D["Subscriber<Contribution>"]
    D -->|"request(n)"| C
    C -->|"appropriate upstream demand"| B
    B -->|"appropriate upstream demand"| A
    A -->|"onNext(raw)"| B
    B -->|"onNext(payment)"| C
    C -->|"onNext(contribution)"| D
```

### Cross-Stage Demand Is Not Always 1:1

A filtering `Processor` might read 10 `Payment` items and emit only 4 `PAID` ones; a `flatMap` `Processor` might receive 1 `Order` and emit 100 `OrderLine`s. Therefore:

\[
\mathrm{upstreamDemand}\neq\mathrm{downstreamDemand}
\]

in general.

**Filter example:** Downstream requests 3 contributions; the `Processor` may need to request more than 3 input `Payment` items when `PENDING` records appear. **Fan-out example:** Downstream requests 3 line items; one upstream `Order` yields 100 lines, so the `Processor` must retain unemitted lines or expand lazily with bounded buffers.

### Never Blindly Forward `request(n)` When Cardinality Changes

```text
Downstream request(2)
Upstream supplies 2 Orders
Order-1 has 1,000 lines
Order-2 has 0 lines
```

Emitting all 1,000 lines immediately **violates** downstream demand of 2. Holding 998 lines in memory requires capacity, backpressure, and cancellation plans. Dropping the excess loses data. A `Processor` must manage output buffering and outstanding demand accurately.

### A Naive Processor Requesting Infinity Breaks Backpressure

```java
// Warning pseudo-code:
@Override
public void onSubscribe(Flow.Subscription upstream) {
    this.upstream = upstream;
    upstream.request(Long.MAX_VALUE);
}
```

Upstream keeps pushing even if downstream stops requesting. A production `Processor` needs bidirectional demand accounting, bounded queues, terminal/cancellation handling, and error/replay design. Implementing four callbacks alone does not create true backpressure.

## 15. Async I/O and Completion Order: Demand Does Not Enforce Business Order

Inside `onNext`, you might call an async enrichment API:

```java
CompletableFuture<EnrichedPayment> future =
    enrichAsync(payment);
```

This is pseudo-code; `enrichAsync` and `EnrichedPayment` must be defined per project. Distinguish:

- **Delivery order:** order the Publisher calls `onNext` on the `Subscription`.
- **Completion order:** order in which `CompletableFuture` instances finish; can differ.
- **Business order:** event time, sequence/revision per `paymentId`, source partition/offset.
- **Publication order:** order in which results commit and consumers read them.

Example:

```text
Offset 40: starts enrichment, finishes in 100ms
Offset 41: starts enrichment, finishes in 5s
Offset 42: starts enrichment, finishes in 20ms

Completion order: 42, 40, 41
Source order:     40, 41, 42
```

Never checkpoint `max(completedOffset) + 1` while offset 41 is still pending. Source progress may advance only across the **contiguous completed prefix** unless another durable handoff exists:

```text
40 committed
41 pending
42 committed

safe nextOffset = 41, NOT 43
```

Once 41 commits safely, the coordinator can advance past 42 to 43. `Flow.request` throttles delivered items—it **does not track contiguous checkpoints** or serialize async completions.

### Preserving Order When Required

For CDC `(paymentId, revision)`, a slow older version must never overwrite a newer version. Options:
- Process per-key sequentially.
- Write using conditional version/fencing checks.
- Use a bounded reorder buffer.
- Structure stages so downstream receives results only once confirmed in order.

These require state and checkpoint designs outside `Flow`.

## 16. Handling Subscriber Errors and Responsibilities

`onError(Throwable)` signals a Publisher failure. Exceptions thrown inside `Subscriber.onNext` are the application's responsibility; never assume the Publisher will catch them and invoke `onError` as you expect.

In our example:
- `onNext` wraps logic in `try/catch(RuntimeException)`.
- Failure is stored in `failure`.
- `subscription.cancel()` stops further items.
- `CountDownLatch` counts down immediately for `main`.
- `main` observes the failure and **never reports `Reconciled=true`**.

### Error Categories to Separate

| Error Type | Example | Handling Approach |
|---|---|---|
| Data validation | Wrong amount scale, null `customerId` | Reject/quarantine or fail per policy |
| Business consistency | Duplicate event ID with conflicting payload | Flag conflict, never merge blindly |
| Transient I/O | HTTP 429/503 | Retry budget + backoff + jitter |
| Permanent I/O | 401, unsupported schema | Fail/quarantine/alert; no infinite retries |
| Publisher protocol | `request(0)`, `onNext` exceeding demand | Protocol violation, stop/fail |
| Callback exception | `Math.addExact` overflow, bug | Cancel, record error, never treat as complete |
| Sink commit uncertain | Timeout after sending request | Query status or retry with same idempotency key |
| Resource exhaustion | Buffer/queue full | Backpressure, bounded state, lower concurrency |
| Cancellation/shutdown | Job stopped | Reconcile in-flight items and checkpoint/rollback cleanly |
| Timeout awaiting terminal | Subscriber stalled | Diagnose demand/callback/producer/terminal; never guess completion |

### Signals After Terminal Are Illegal

Once `onComplete` or `onError` has fired for a Subscriber, the Publisher must not call `onNext` again. A custom Subscriber can track a terminal flag, assert against duplicate signals, and refuse further business side effects if an external implementation violates the protocol.

### Never Swallow Exceptions and Keep Requesting

A dangerous pattern:

```java
@Override
public void onNext(Payment p) {
    try {
        saveToDatabase(p);
    } catch (Exception ignored) {
        // Payment lost yet pipeline keeps going?
    }
    subscription.request(1);
}
```

This is pseudo-code; `saveToDatabase` would be application-defined. If saving fails yet the source is ACKed or processing continues without a durable handoff, data is lost. Define explicit retry/quarantine/fail policies and distinguish Flow `request` (accepting more items) from source ACK (confirming safe persistence).

## 17. Cancellation: Halting Demand While Settling In-Flight Work

When a Subscriber wants no more data, it calls:

```java
subscription.cancel();
```

Effects:
- Requests cancelling the `Subscription`, intending to stop further items.
- Already-scheduled or in-flight signals may still arrive briefly.
- Does not guarantee `onComplete()` will be called.
- Does not automatically abort already-dispatched HTTP calls, active DB transactions, or spawned async tasks.
- Does not create checkpoints or recover source state.

### Shutdown Needs Two Layers

1. **Dataflow:** cancel subscriptions, close Publishers cleanly, release executors/cursors/buffers.
2. **Effective work:** wait for or cancel in-flight tasks, roll back or commit per policy, verify sink state, and preserve source offsets for replay.

Cancelling and immediately discarding a queue holding broker-ACKed items loses payments. If the sink committed before offset ACK, replay must avoid double-counting.

### Do Not Confuse `cancel` with "Pause/Resume"

`cancel()` normally terminates the `Subscription`. To pause intake in demand-driven `Flow`, simply **stop issuing new requests** once outstanding demand hits zero, then call `request` again later on the live `Subscription`. Any items already requested must still be processed or buffered safely; you cannot revoke granted demand via `request(-n)`.

## 18. Multiple Subscribers: Broadcast Is Not a Work-Sharing Queue

`SubmissionPublisher` supports multiple registered subscribers; each published item is broadcast to **every Subscriber**, not load-balanced to a single worker as in a competing-consumer queue.

```mermaid
flowchart TD
    P["SubmissionPublisher<Payment>"] --> A["Subscriber A: realtime dashboard"]
    P --> B["Subscriber B: analytics metrics"]
    P --> C["Subscriber C: audit"]
    A --> R["request(32)"]
    B --> S["request(1)"]
    C --> T["request(8)"]
```

**Important consequences:**
- A, B, and C each have independent demand and buffers.
- One slow Subscriber can stall `submit` when its buffer fills.
- Under `offer` with a drop policy, one Subscriber may drop items while another receives them.
- `close`, errors, and cancellations are scoped per `Subscription`.
- `submit` returning does not guarantee every Subscriber persisted business effects.

### Fan-out and Exactly-Once

If both A and B run `revenue += amount` against the **same** sink without ownership partitioning, one payment gets counted twice even though each Subscriber received one `onNext`. Give each subscriber **distinct responsibilities/sinks** or route writes through a single authoritative coordinator by business key. Broadcast is not load balancing.

### Work Queue vs. Broadcast

To distribute payments across N workers so each processes one logical share:
- Use a bounded `BlockingQueue` with multiple consumers.
- Use a partitioned message broker / consumer group built for work sharing.
- Build a custom Publisher/Processor with explicit ownership, ACKs, and retries.

Never infer from "N Subscribers" that throughput scales N-fold or each event runs exactly once system-wide.

## 19. `Flow` and Slow Consumers: Using Metrics to Throttle

Production systems should track at least:

| Metric | Meaning |
|---|---|
| `submittedItems` | Items the producer attempted to feed the publisher |
| `acceptedItems` | Items accepted by the publisher per API |
| `droppedItems` | Items dropped by overflow/drop policies |
| `deliveredOnNext` | Number of `onNext` calls invoked |
| `validatedItems` | Items passing validation |
| `filteredItems` | Items excluded by business rules |
| `effectiveContributions` | New effects committed to the sink |
| `requestCalls` / `requestedItems` | Subscriber demand pattern granted |
| `outstandingDemand` | Remaining demand per Subscription |
| `publisherLagEstimate` | API estimate; **not a business ACK** |
| `bufferedBytes / queuedTasks` | Memory/queue depth at each stage |
| `inFlightTasks` | Unfinished processing operations |
| `onNextLatencyP95` | Callback / event processing duration |
| `sinkCommitLatencyP95` | Sink durability commit duration |
| `retryAttempts` | Retries/re-deliveries |
| `sourceLag` | Backlog remaining at upstream source |
| `checkpointSuccess/Failure` | Pipeline recoverability status |
| `terminalCompletion/Error/Cancel` | Terminal outcomes and causes |

### Lag Monitoring Does Not Replace Result Reconciliation

A subscriber processing all 7 items yet summing wrong amounts is still a broken job. Reconcile:

\[
\mathrm{received}=\mathrm{paid}+\mathrm{filtered}
\]

when all items are validated and only those two statuses exist per the sample contract.

\[
\sum_k\mathrm{groupCount}[k]=\mathrm{paid}
\]

\[
\sum_k\mathrm{groupSum}[k]
=\sum_{\mathrm{PAID\ input}}\mathrm{amountUsd}.
\]

When error records, duplicates, CDC revisions, late events, and 1:N joins exist, expand the equations explicitly by stage counts instead of hiding anomalies inside `filtered`.

### Metric Cardinality

Never attach `eventId`, `customerId`, or full payloads to time-series metric labels at scale. Keep granular IDs in access-controlled audits/debug logs; tag metrics with bounded dimensions like stage, partition, outcome, error code, and service version.

## 20. `Flow`, `Stream`, `CompletableFuture`, and Reactive Engines: Choosing the Right Layer

These Java APIs often coexist, each with a distinct contract.

### `Stream<T>`

`java.util.stream.Stream<T>` models data transformation/aggregation pipelines:

```java
Map<String, Stats> result = payments.stream()
    .filter(p -> p.status() == Status.PAID)
    .collect(Collectors.toMap(
        Payment::customerId,
        p -> new Stats(p.amountUsd(), 1),
        Stats::plus
    ));
```

This snippet reuses `Payment/Status/Stats` from Section 10. `Stream` excels for finite in-memory sets or lazily iterable sources; it lacks `Flow`'s `Subscription.request(n)`, `onNext`, and `onComplete` protocol.

### `CompletableFuture<T>`

`CompletableFuture` represents one asynchronous result composed via `thenApply`, `thenCompose`, and `handle`. When each payment needs async I/O enrichment:

```java
// Pseudo-code:
CompletableFuture<EnrichedPayment> future =
    enrichAsync(payment);

future.thenAccept(this::handleEnriched);
```

A future chain does not by itself limit **how many events flow downstream**. Calling `enrichAsync` unboundedly in a loop still overwhelms dependencies; add semaphores, queues, demand, or limiters.

### `Flow.Publisher<T>`

`Flow` standardizes a **protocol** for multi-signal asynchronous streams with demand, completion, errors, and cancellation. It fits wiring intra-JVM components or compliant adapters. Standard `Flow` lacks built-in `map/filter/window/groupBy` operators like the Stream API; use a `Processor`, a compliant reactive library, or custom code.

### Distributed Streaming Engines

Systems combining Kafka sources, keyed state, event-time windows, checkpoints, and transactional sinks address problems outside JDK `Flow`:
- Durable source replay/offsets and checkpoints.
- Operator partitioning, shuffling, and rescaling.
- Watermarks, allowed lateness, and timers.
- Fault tolerance and synchronized state recovery.
- Output commits, manifests, and idempotent sinks.

**Match tools to contracts:** Java Streams process sets; `CompletableFuture` models single async results; `Flow` regulates multi-item signals; distributed engines manage state, recovery, and networking at scale.

## 21. Designing Stages with Fan-out or Filtering: Compute Demand from Actual Outputs

In `DATA_PROCESSING`, a `PAID` `Payment` maps to one `Contribution`, whereas `PENDING` yields zero:

```text
Flow.Publisher<Payment>
  → Validate/Filter Processor<Payment, Contribution>
  → Flow.Subscriber<Contribution>
```

If downstream requests **3 Contributions**, upstream may have to supply **more than 3 Payments** to yield enough `PAID` items. Conversely, one `Order` with 10 lines produces 10 Contributions from 1 input, so upstream demand may be **smaller than** downstream demand.

### Pseudo-Code State for a Bounded-Buffer `Processor`

```text
state:
    upstreamSubscription
    downstreamDemand   // saturating long
    outputBuffer       // bounded
    upstreamInFlight   // bounded
    terminalStatus
    cancelled

onDownstreamRequest(n):
    validate n > 0
    addSaturating(downstreamDemand, n)
    drain outputBuffer while demand > 0
    request more from upstream if capacity remains

onUpstreamNext(input):
    validate input
    produce 0..N outputs per business rule
    if outputs cannot emit immediately:
        buffer within bounds or throttle/block source
    drain per downstreamDemand
    request upstream only when capacity permits

onUpstreamError / Complete:
    transition to terminal at the right moment per contract
    never lose accepted pending outputs

onDownstreamCancel:
    cancel upstream if no subscribers still need it
    release buffers/in-flight work per policy
```

This is **design pseudo-code**, not a production-ready `Flow.Processor`. Production implementations require serialized/atomic state, reentrant `request` safety, callback error handling, multi-subscriber support, single-shot terminal delivery, and zero-drop policies.

### Single Inputs Larger Than Buffer Capacity

If one `Order` contains 1 million lines while `outputBuffer` holds 100 items, never flatten everything and force the Publisher to retain 1 million objects. Maintain a **child-expansion iterator/offset** and emit lazily on downstream demand, under defined cancellation, retry, and source-snapshot rules.

### RAM State Is Not Durable

A `Processor` holding `outputBuffer` in RAM can crash after upstream ACKed yet before the sink committed. The demand protocol does not make the source replay automatically. Use durable handoffs or tie progress strictly to persisted outputs.

## 22. Finite Batches: Using `Flow` for Throttling, Not Replacing Chunk Manifests

For large batch files, a Publisher can emit **chunks** rather than individual payments:

```mermaid
flowchart LR
    S[(Input snapshot)] --> C["Reader builds bounded chunks"]
    C --> P["Publisher<Chunk>"]
    P -->|"onNext per demand"| W["Subscriber/Worker"]
    W --> V["Validate + partial SUM/COUNT"]
    V --> K["Staging partial / transactional sink"]
    K --> M["Manifest & reconciliation"]
    M --> PUB["Publish report version"]
    W -->|"request more when capacity permits"| P
```

If a chunk holds 500 payments in one `onNext(chunk)`, `request(1)` grants **one chunk**, not one payment. Chunk sizes and memory footprints vary, requiring dedicated byte/row quotas.

### Chunks Differ from Events

- `sourceRange` or `chunkId` identifies scope.
- `attemptId` identifies a retryable run attempt.
- `partialStats` holds intermediate aggregates.
- `checksum`/`recordCount` verifies outputs.
- `manifest` selects exactly one **winner per chunk** before merging.

If a worker retries, producing two partials for one chunk, never merge both simply because `Flow` delivered both via `onNext`. **`Flow` governs signaling; the coordinator/sink governs valid effects.**

### When to ACK a Chunk

Never mark a chunk `COMPLETED` right after `onNext(chunk)` or enqueuing in RAM. Tie completion to:
1. Validation/error handling per policy.
2. Durable commit or durable handoff of partial output.
3. Verified checksum and source coverage.
4. Recording one winning attempt in the manifest.
5. Safely persisting source/chunk progress for restarts.

If a sink response is lost after commit, retry idempotently under `(jobId, chunkId, reportVersion)`; never create a duplicate business effect.

## 23. Event-Time Streaming: `request` Is Not a Watermark

Flow demand measures **item acceptance capacity**, not event-time progression. A payment stream from a broker carries:

```text
offset 100 → eventTime=10:04
offset 101 → eventTime=10:01
offset 102 → eventTime=10:07
```

Even when the Subscriber sees offsets in order, `eventTime` is non-monotonic. With 5-minute tumbling windows `[10:00, 10:05)`, the first two events fall in one window and the third in `[10:05, 10:10)`.

### Four Distinct Progress Signals

| Progress Signal | Example | Who Supplies/Defines It? |
|---|---|---|
| Flow demand | `subscription.request(32)` | Subscriber |
| Source progress | `partition-0, nextOffset=103` | Source connector / coordinator |
| Event-time watermark | `watermark=10:05` | Streaming engine / operator |
| Sink commit/publication | `reportVersion=v5` | Sink / transaction / manifest |

**Never infer watermarks from `requestedItems`**, source ACKs from `receivedOnNext`, or sink commits from `publisher.submit`.

### Late Events and Corrections

Suppose `[10:00, 10:05)` already published `100.00`. Later, a valid late event with `eventTime=10:04` raises the total to `120.00`.

A pipeline may:
- Wait for allowed lateness and emit only final results.
- Emit **absolute upserts** with increasing version numbers.
- Emit changelogs/retractions when a contribution updates.

`Flow` can transport those events and window updates, yet time policies, keyed state, and retractions must be engineered explicitly.

### Never Collect an Unbounded Stream into a `List`

A continuous Publisher has no "all done" point for calling `toList()` like a finite batch. Reports require bounded windows, micro-batches, or snapshots alongside state retention and checkpoints—never an endlessly growing queue.

## 24. Source ACK, Sink Commit, and Exactly-Once Effects

A common mistake conflates three steps:

```text
(A) Subscriber receives Payment via onNext
(B) Database sink commits contribution
(C) Source ACKs/checkpoints processed offset
```

To prevent data loss, **(C) must never advance ahead of durable handoff or safe effects**. If (B) committed while (C) failed before running, the source may replay the Payment: the sink must deduplicate or share a transaction/checkpoint protocol.

```mermaid
sequenceDiagram
    participant SRC as Source / broker
    participant F as Flow Subscriber
    participant DB as Idempotent sink
    SRC->>F: Deliver event e-01
    F->>DB: Commit contribution(e-01)
    DB-->>F: Commit succeeds
    Note over F: Crash before source ACK
    SRC->>F: Redeliver e-01
    F->>DB: Retry with same idempotency key
    DB-->>F: Duplicate, no double count
    F-->>SRC: Safe ACK/checkpoint
```

### Java `Flow` Has No Source ACK Method

`Flow.Subscription.request` and `Flow.Subscription.cancel` **are not broker ACK methods**. Wiring `Flow` to Kafka, JMS, or paginated HTTP requires a dedicated source-acknowledgment adapter mapping:
- Source ID / offset / chunk.
- Processing / sink commit state.
- Contiguous safe prefix per partition.
- Recovery / retention / replay horizon.
- Idempotency keys and conflict policies.

### Exactly-Once Effect Does Not Mean `onNext` Runs Once

An event may be redelivered or re-handled after a crash. The true guarantee is **each business contribution commits exactly once within the target sink scope**, not that `onNext` physically fires only once.

### Transactions and Outbox

If sink data and progress tracking live in the same ACID database, commit the processed-event marker, `SUM/COUNT`, and source cursor atomically. Across separate brokers or services, use transactional outbox/inbox or idempotent consumers. `Flow` does not coordinate transactions across two systems.

### Cancelling a `Subscription` Neither ACKs Nor Rolls Back

Cancelling a subscription stops dataflow signaling. In-flight items or committed side effects must be reconciled via sink/source protocols to avoid both data loss and double-counting.

## 25. Multi-Threading, Thread Safety, and Resources

### Never Assume Any Subscriber Safely Mutates a Shared `Map`

`Flow` requires serialized signals on **a single `Subscription`**, yet:
- Multiple Subscriptions or Subscribers may execute concurrently.
- Async tasks spawned inside `onNext` can complete concurrently.
- Multiple instances writing to the same database/key can race.
- Alternative Publisher implementations may differ in threading behavior from the single-threaded `SubmissionPublisher` demo.

If concurrent workers mutate an unsynchronized shared `HashMap<String, Stats>`, `SUM/COUNT` loses updates. Use key partitioning, partial collectors/mergers, state stores, or proper synchronization. `ConcurrentHashMap.merge` protects single map mutations, yet does **not** make multi-update business transactions or source-sink pairs atomic.

### Never Block Critical Coordinator Threads

If `onNext` executes blocking DB calls on a tiny executor, publishers, processors, and terminal callbacks can stall. For heavy I/O:
- Use bounded thread pools with bounded queues.
- Enforce timeouts and retry budgets.
- Never call `Future.join()` on the sole thread needed for that future to complete.
- Separate CPU-bound work from blocking I/O.
- Apply circuit breakers and rate limits.
- Propagate cancellation to I/O where supported.

### Managing `ExecutorService` Lifecycles Cleanly

In the demo, the publisher closes and the Subscriber reaches terminal state before `executor.shutdownNow()`. In production, normally perform graceful shutdown waiting on in-flight work if business rules require it, rather than forcibly interrupting tasks on minor errors.

Use `try-with-resources` for `SubmissionPublisher` and close files, cursors, and HTTP clients per their contracts to avoid subscription/executor leaks when jobs stop.

### Never Retain Callbacks or Subscriptions Indefinitely

Subscriptions retain queues, subscribers, and resources. Cancel/close per design when finished, and clear long-lived references to avoid memory leaks. Still, GC alone **never** notifies upstream of cancellation or writes checkpoints.

## 26. Test Matrix for Demand and Results

| Case | How to Test | Expectation |
|---|---|---|
| Never call `request` | Subscriber receives `onSubscribe` only | Zero `onNext` before demand; publisher may buffer |
| `request(1)` | Multi-item source | Never delivers past outstanding demand |
| `request(2)` then `request(3)` | Sequential calls | Cumulative demand reaches 5 |
| `request(0)` | Protocol violation | `onError(IllegalArgumentException)` per contract |
| `request(-1)` | Protocol violation | Invalid request error reported |
| `request(Long.MAX_VALUE)` | Very large demand | Demand does not overflow |
| Two `request`s near `Long.MAX_VALUE` | Test saturating addition | Never wraps negative |
| Item-by-item Subscriber | Section 10 example | 7 received, 6 `PAID`, 1 `PENDING` |
| Slow Subscriber | Controlled sleep/slow sink | Buffer/producer exhibits backpressure, no unbounded growth |
| Full buffer with `submit` | Small publisher capacity | May block; never drops silently |
| Full buffer with `offer` | Policy returns false | Drop counted; never claims full data |
| Publisher `close()` | After submissions | Single `onComplete` after accepted items |
| Publisher `closeExceptionally` | Error injected | `onError` with cause, no success report |
| Subscriber `cancel()` | Cancel mid-stream | Does not hang expecting `onComplete` |
| Validation error in `onNext` | Bad scale payment | Records failure, cancels, releases waiter |
| Throw in `onNext` | `RuntimeException` | Never assume Publisher converts to `onError` as desired |
| Missing terminal | Publisher never closes/errors | Await times out; never prints `Reconciled` |
| Two Subscribers | A requests 1, B requests 8 | Independent demand; fan-out is not work-sharing |
| Slow Subscriber B | B stops requesting | B can fill its buffer and stall `submit` |
| Single-executor misuse | Blocking `submit` inside callback on same pool | Test detects deadlock risk |
| Filtering `Processor` | Many `PENDING` items | Input demand exceeds output demand |
| `flatMap` `Processor` | One Order, many lines | Never exceeds downstream demand |
| Out-of-order async completion | Offsets 40, 41, 42 | Checkpoint never skips gap 41 |
| Hot keys | One customer dominates | Skew measured, keyed state bounded |
| Duplicate payment on replay | Same `eventId` | Sink commits only one effect |
| Same `eventId`, different payload | Conflict | Flagged, never silently skipped |
| Sink commits before source ACK | Crash between steps | Idempotent replay avoids double count |
| Error after RAM enqueue only | Crash before commit | Never ACKs source as succeeded |
| Old `eventTime` in stream | Late arrival | Routed by watermark/allowed lateness, not processing time |
| Backfill with changed `ruleVersion` | Re-run snapshot | New report version, never double-counted |
| Two distributed partitions | One slow partition | Per-partition progress, no global max |
| Per-key Java demo | c-01/c-02/c-03 | `SUM` 120.50/45.00/20.00 and `COUNT` 2 per group |

### Testing Subscribers with a "Fake Subscription"

To test exactly when a Subscriber issues `request(1)` without scheduler nondeterminism, use a recording `Flow.Subscription` stub:

```java
// Test pseudo-code: does not replace Publisher protocol tests.
class RecordingSubscription implements Flow.Subscription {
    List<Long> grants = new ArrayList<>();
    boolean cancelled;

    public void request(long n) { grants.add(n); }
    public void cancel() { cancelled = true; }
}
```

After `subscriber.onSubscribe(fake)`, assert `grants=[1]`. After each valid `onNext`, assert another `1`. When `onNext` fails, assert cancellation and **no** completed output. Under concurrency, synchronize the recording stub as well.

### Unit, Stress, and Fault Injection Testing

**Unit:** demand math, terminal state transitions, failed/filtered `onNext`, buffer accounting, and `SUM/COUNT` accuracy.

**Stress:** upstream faster than downstream, multiple subscribers, tiny buffers, timeouts, varying thread schedules, memory/GC, cancellation, and resubscription.

**Fault injection:** sink commits yet ACK drops, Publisher calls `closeExceptionally`, worker crashes mid-flight, partition rescaling, duplicate events, and failed checkpoints. Verify durable state rather than merely logging "received."

## 27. Design Workflow for a Java `Flow` Pipeline

1. **Fix the item unit:** one `Payment`, one 500-payment batch, or one 1M-line `Order`? Demand counts items, not bytes.
2. **Fix the source of truth:** list snapshot, file chunk, broker partition, or HTTP cursor; is it replayable?
3. **Define API boundaries:** `Flow.Publisher<T>`, `Subscriber<T>`, `Processor<T,R>`, data types, and business keys.
4. **Design initial demand:** `request(1)` for simplicity, or batched requests bounded by `maxInFlight` and clean replenishment.
5. **Bound every buffer:** source queues, publisher capacity, processor output buffers, task queues, and in-flight sink calls.
6. **Never drop items to hide overload:** `offer` drops are allowed only by explicit policy with metrics; financial flows need replay/quarantine.
7. **Handle terminal/cancel:** distinguish success, error, and cancellation; never block waiting for `onComplete` after `cancel`.
8. **Keep data valid:** validate/normalize/filter before `SUM/COUNT`; error records keep source locators.
9. **Coordinate out-of-order async completions:** preserve source offsets/sequences, gaps, and revisions.
10. **Protect state and precision:** `BigDecimal`/minor units, clear accumulator ownership, pinned reference/rule snapshots.
11. **Separate demand from source ACK:** ACK/checkpoint only after durable handoffs or committed effects.
12. **Ensure idempotency:** sinks reject duplicate replays; flag conflicts with identical IDs and differing payloads.
13. **Reconcile:** accepted, rejected, delivered, filtered, effective, per-key `SUM/COUNT`, and source coverage.
14. **Test slowness and faults:** slow subscribers, full buffers, `n <= 0`, cancel, terminals, deadlocks, crash after sink commit before ACK.
15. **Instrument observability:** queues, demand, lag, callback latency, sink commits, drops/retries, and checkpoints.
16. **Publish outputs:** consistent report manifests/transactions/versions; never expose half-baked output to readers.

### Pre-Production Architecture Checklist

| Question | Verifiable Answer Required |
|---|---|
| What if Subscriber never requests? | Publisher stays within demand; buffer stays bounded |
| What if downstream slows down 10x? | Backpressure triggers; queues stay bounded |
| What if the buffer fills? | Blocking/retry/drop follows policy and emits metrics |
| What if `offer` drops records? | Business permits loss or durable replay recovers them |
| What if Subscriber throws in `onNext`? | Error reported/cancelled properly; incomplete totals never published |
| What if `cancel` triggers without `onComplete`? | Waiters and cleanup never hang |
| What if multiple Subscribers share a sink? | Explicit ownership and idempotency prevent double counting |
| What if async completions finish out of order? | Checkpoints track contiguous safe prefixes/versions |
| What if crash occurs after sink commit before ACK? | Replay is idempotent with zero duplicate effects |
| What if event time arrives late? | Watermarks/allowed lateness/corrections apply per policy |
| What if the source cannot replay? | ACK only after durable handoff, or document exact guarantee limits |
| What if multiple partitions/chunks exist? | Source coverage, partition progress, and winning manifest are clear |
| What if Java `Flow` signals complete? | Separate from published report; reconciliation precedes success |

## 28. Practice Exercises

**Exercise 1 — Credit math.** A Subscriber calls `request(3)`, receives two `onNext` items, calls `request(2)`, and receives three `onNext` items. Compute outstanding demand after each step and explain why `request` accumulates.

**Exercise 2 — Fixing demand violations.** Inside `onSubscribe`, a Subscriber calls `request(0)` to "pause." Explain the protocol error and fix it by refraining from requesting until capacity exists or issuing positive demand. Contrast with `cancel()`.

**Exercise 3 — Running Java 17.** Run `JavaFlowDemandExample`. Add a `PAID` payment `e-08,c-02,4.50` and update received, paid, filtered, `c-02` `Stats`, and oracle assertions. Experiment with buffer capacities and explain why `request(1)` does not mean the publisher holds only one buffered item.

**Exercise 4 — Batched requests.** Replace `request(1)` with initial `request(8)`, then `request(4)` after every 4 completed items. Write strict state/counter logic and compute remaining demand after 7 inputs. Ensure errors stop further demand growth.

**Exercise 5 — `submit` vs. `offer`.** With a producer at 1,000 events/s, consumer at 100 events/s, and a small buffer, contrast blocking `submit` with dropping `offer`. Design metrics distinguishing `submitted`, `accepted`, `delivered`, `dropped`, and `effective`.

**Exercise 6 — Single-thread deadlock.** A producer calls `submit` while running on the same single-thread executor the Publisher needs to dispatch `onNext`. Explain how deadlock occurs when the buffer fills, and restructure executors/callbacks to break the cycle.

**Exercise 7 — Multiple subscribers.** A Publisher feeds 2 Subscribers that both update `customer_totals`. Why can a Payment be added twice even when each Subscription receives only one `onNext`? Design valid fan-out and sink write ownership.

**Exercise 8 — Filtering `Processor`.** Downstream requests 3 `PAID` contributions; upstream emits `PENDING, PENDING, PAID, PAID, PENDING, PAID`. Count how many inputs must arrive to emit 3 outputs, and explain why forwarding `request(3)` once upstream may stall.

**Exercise 9 — Fan-out `Processor`.** One `Order` holds 1,000 lines while downstream requests 2 contributions. Design child-iterator state, bounded output buffering, and demand replenishment without emitting more than 2 items until requested.

**Exercise 10 — Out-of-order async completion.** Offsets 40 and 42 committed; 41 is still pending. What `nextOffset` may be checkpointed? Once 41 commits safely, how far can the checkpoint advance? Contrast `onNext` delivery order with future completion order.

**Exercise 11 — Errors in `onNext` and cancellation.** Inject a Payment with invalid scale into the example. Observe how `RevenueSubscriber` records the failure, cancels the `Subscription`, and counts down the latch. Why not wait solely on `onComplete`, and why must incomplete reports never count as success?

**Exercise 12 — Streaming windows.** An event with `eventTime=10:04` is processed at `10:08` while watermarks and allowed lateness change. Assign the right 5-minute window; explain late updates/retractions and why Flow demand does not advance watermarks.

**Exercise 13 — Retries and sinks.** A worker processes `e-01`, commits `100.00` to DB, and crashes before broker ACK. On restart, the source replays `e-01`. Design idempotent keys/transactions/progress tracking, explaining why `Subscription.request(1)` does not prevent double counting.

**Exercise 14 — Memory budgeting.** Each item carries 10 MB, Subscriber initially calls `request(128)`, and Publisher buffers 256 items. Compute worst-case potential byte retention across both layers (assuming 10 MB per item) and explain why byte budgets are needed beyond item-count demand.

**Exercise 15 — Comparing APIs.** On the same `List` of payments, compute `SUM/COUNT` via the Stream API and via `Flow.Subscriber`. Contrast lifetime, return types, exception handling, terminal signals, thread safety, and manual synchronization needs.

**Exercise 16 — Full architecture.** Design `source → Flow.Publisher → Processor(validate/enrich/filter) → Subscriber(aggregate/sink)` with `maxInFlight`, bounded queues, retries, error records, source offsets, watermarks, idempotent sinks, and output versioning. Draw two crash timelines—before sink commit, and after commit before ACK—and specify what guarantees hold after testing.

### Key Takeaway

**Java `Flow` is an asynchronous, demand-regulated data-delivery protocol: Subscribers grant credit via `request(n)`, Publishers emit `onNext` within that credit, and `onError/onComplete` terminate the `Subscription`.** `SubmissionPublisher` handles executors, buffering, and `submit/offer` policies, yet buffers, demand, and durability remain three distinct concerns. In `DATA_PROCESSING`, enforce backpressure, cap in-flight work, handle errors and cancellation, verify state/sink commits before checkpointing, and reconcile keyed `SUM/COUNT` totals. **`Flow` throttles data flow; it never replaces replayable sources, event-time watermarks, transactions, idempotency, or safe report publication.**
