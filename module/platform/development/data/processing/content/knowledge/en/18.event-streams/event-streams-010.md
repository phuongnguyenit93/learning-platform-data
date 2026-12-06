# Bounding State in Joins and Consecutive Pattern Detection

A stream processing pipeline receives continuous events from multiple sources. When **joining** orders with payments, the processor must remember unpaid orders as well as payments arriving before their matching order records. When **detecting consecutive patterns**—such as three failed logins within ten minutes—the processor must remember prior failures and track whether a success event breaks the streak.

Keeping full history in a `HashMap` or `List` answers many queries, yet state grows unboundedly if the stream never ends. Arbitrary eviction of old items to save RAM risks missing valid matches or misdetecting event sequences. Therefore, **bounding state** is not merely a memory optimization: it is a contract decision about **time semantics, future matchability, latency, and correctness**.

This lesson belongs to the **Event Streams** chapter of **DATA_PROCESSING**. It connects to pipelines for normalization, filtering, transformation, grouping, joins, and aggregation using Java Collections/Stream API, while distinguishing batch, streaming, and distributed execution across state, time windows, backpressure, failures, and verification.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why stream–stream joins and complex event processing (CEP) require retaining **state across multiple records**.
2. Define join scope by **key and time interval**, along with policies for early, late, and unmatched records.
3. Distinguish **event time**, **processing time**, watermarks, allowed lateness, TTLs, and when state is safe to expire.
4. Determine when left-side or right-side state of an interval join can be pruned without dropping valid pairs.
5. Distinguish **strictly consecutive** patterns, skip-till-next patterns, overlapping matches, and timeouts.
6. Estimate state size from input rates, distinct keys, delays, windows, and open partial-match branches.
7. Write Java 17 examples using `Map`, `List`, `Deque`, and watermarks to demonstrate state bounding.
8. Choose safe reactions when state reaches capacity and design checkpoints, retries, observability, and tests for batch/streaming/distributed execution.

## 2. Two Problems That Must Remember the Past

### 2.1. Joining Two Event Streams

Suppose source A emits `OrderPlaced(orderId, eventTime)` and source B emits `PaymentCaptured(orderId, eventTime)`. Business contract:

> Match a payment with an order only when they share `orderId` and the payment occurs between order creation and at most five minutes afterward.

Condition:

```text
order.orderId = payment.orderId
AND order.eventTime <= payment.eventTime
AND payment.eventTime <= order.eventTime + 5 minutes
```

A payment can reach the worker **before** the order due to differing delays across sources/partitions, even though `payment.eventTime` is after `order.eventTime`. Discarding the payment immediately because the order isn't seen yet drops a valid match.

### 2.2. Detecting Event Sequences

A login source emits `LoginAttempt(userId, outcome, eventTime)`. Illustrative contract:

> Alert when a user has three **consecutive FAILED** logins within at most ten minutes, ordered by event time. Any intervening `SUCCESS` resets the streak. Within a continuous failure streak, emit only one alert; a new streak may start after expiration or a SUCCESS.

```text
Alice: FAILED 10:01 -> FAILED 10:03 -> FAILED 10:05
       => ALERT

Bob:   FAILED 10:01 -> SUCCESS 10:02 -> FAILED 10:03
       => NO ALERT YET
```

The processor cannot evaluate a single event without knowing prior attempts. Nor does it need to **keep every login since account creation**: if the contract covers ten minutes, state stays bounded by the horizon and alerting policy.

## 3. Distinguish State, Windows, Time, and Progress

| Concept | Meaning in Joins / Pattern Detection | Do Not Confuse With |
|---|---|---|
| **Keyed state** | Data retained per `orderId` or `userId` | One global shared variable across all keys |
| **Event time** | Business occurrence timestamp | When the worker received the message |
| **Processing time** | When code executes on the message | Business event order |
| **Watermark** | Event-time progress signal to finalize/free state per policy | Physical guarantee that no late event exists |
| **Allowed lateness** | How late old events may arrive and still be accepted/updated | A universal TTL formula for every engine |
| **TTL** | State expiration policy | Proof all valid matches occurred |
| **Join interval** | Allowed time gap between two matched events | Fixed aggregation window size |
| **Pattern horizon** | Maximum span from start to end of a pattern | Retention of all user history |
| **Checkpoint** | Recoverable state and source-progress snapshot | Dumping a `HashMap` to a temporary file |

### Records Can Arrive Out of Order

| Worker Receipt Order | Type | `eventTime` |
|---:|---|---|
| 1 | PaymentCaptured/O-7 | 10:04 |
| 2 | OrderPlaced/O-7 | 10:01 |
| 3 | PaymentCaptured/O-8 | 10:02 |

If the join matches solely by **arrival order**, O-7 fails to join despite being valid in event time. If CEP processes by arrival order instead of defined sequence, a late SUCCESS fails to break three earlier FAILED attempts.

**Pick one time axis and apply it consistently.** Event-time processing usually buffers/orders late arrivals until watermarks permit evaluation. Processing-time processing is simpler, yet outputs shift on replays, backlog changes, or worker scaling.

## 4. Bounding State in Interval Joins

Consider `orderTime <= paymentTime <= orderTime + 5 minutes`. We maintain two states keyed by `orderId`:

```text
ordersById[orderId]   -> OrderPlaced events still eligible to match
paymentsById[orderId] -> PaymentCaptured events still eligible to match
```

When an order arrives, scan stored same-key payments inside the interval. When a payment arrives, scan stored same-key orders satisfying the interval. A pair emits **when the second event arrives**, regardless of which side came first.

### 4.1. Never Blindly Use a Five-Minute Worker-Clock TTL

Suppose an order has event time 10:00, yet reaches the worker at 10:20 due to source congestion. A payment at event time 10:03 arrives at 10:22. A naive TTL measured from worker receipt at 10:21 would delete the order before the payment arrives. **Processing-time** gaps do not prove two events miss in **event time**.

Conversely, waiting only five event-time minutes while the payment stream's watermark is stalled makes eviction unsafe under late-event policies. Watermarks and allowed lateness must govern eviction.

### 4.2. Eviction Rules for Each Side

Assume watermarks `W_order` and `W_payment` follow: **any arriving event on that stream with `eventTime <= watermark` is too late and excluded from regular matching**. Both endpoints of the five-minute interval are inclusive.

| Stored Record | Which Opposite-Side Event Can Still Match? | Safe to Evict When? |
|---|---|---|
| Order at `tO` | Payment in `[tO, tO+5m]` | When `W_payment >= tO+5m` |
| Payment at `tP` | Order in `[tP-5m, tP]` | When `W_order >= tP` |

This is a subtle point: **order state expiry depends on payment stream progress**; payment state expiry depends on order stream progress. Never use a stream's own watermark to infer the opposite stream cannot deliver matching events.

If a framework allows **late arrivals up to `L` past the watermark**, adjust eviction bounds accordingly. Conservatively, keep orders until the payment watermark passes the match limit **plus framework-accepted lateness**. Exact `<` vs. `<=`, timer firing, and lateness definitions depend on the engine—never treat these formulas as a universal API across frameworks.

### Timeline Example

```text
event time: 10:00      10:03       10:05       10:08
             |-----------|------------|-----------|
Order O-7    ●
Payment P-1              ●   MATCH with O-7
Scope ends                            ↑
Payment P-2                                      ● NO MATCH
```

Once the payment watermark reaches 10:05 and events with event time `<= 10:05` are no longer accepted, the 10:00 order can never match again and can be evicted. If the payment watermark sits at 10:02, never evict the order merely because wall-clock time is 10:30.

### 4.3. Inner Joins vs. Outer Joins Differ

In an **inner join**, an order with no matching payment emits nothing. In a **left outer join** ("every order must emit even without payment"), the system must decide **when it is safe to conclude no payment exists**.

Emitting `(order, null)` right upon order receipt is provisional if payments can arrive later. Some frameworks emit provisional outputs then update/retract; others wait until watermarks confirm the time window closed. Define emission timing, final outputs, and sink updatability upfront.

### 4.4. Many-to-Many Matches and Deduplication

If one `orderId` has two order events and three payment events inside the interval, the join emits multiple pairs. **Bounding state does not alter cardinality semantics.** If business permits only one valid OrderPlaced or PaymentCaptured, enforce unique keys or dedup pre-join; never overwrite silently in `Map<String, Event>` to "save state."

When a payment message replays, join outputs can duplicate. Guard via event IDs, pair keys `(orderEventId, paymentEventId)`, or sink idempotency per contract. Watermarks and TTLs **never provide exactly-once**.

## 5. Bounding State in Consecutive Patterns (CEP)

**Pattern detection** is typically modeled as a state machine or a set of **partial matches**. A partial match is a matched prefix waiting for subsequent events.

Example: three consecutive FAILEDs:

```text
START --FAILED--> F1 --FAILED--> F2 --FAILED--> ALERT
   ^                 ^
   |---- SUCCESS -----|      (SUCCESS breaks the streak)
```

If every FAILED can spawn a new match branch, a hot key accumulates many partial matches. Patterns with alternation, repetition, or `A+`, `B*` can spawn **numerous candidate branches** over a single input sequence—growing rapidly unless explicitly bounded, depending on matching semantics and skip/overlap policies.

### 5.1. "Consecutive" Must Be Defined Precisely

| Question | Interpretations Producing Different Results |
|---|---|
| `PASSWORD_CHANGED` occurs between FAILEDs | Ignored by pre-filtering, or breaks streak? |
| `SUCCESS` arrives between two FAILEDs | Resets state, or searches subsequence skipping SUCCESS? |
| Four FAILEDs within ten minutes | One alert for the streak, or two overlapping 3-event alerts? |
| Two FAILEDs share a timestamp | Which secondary sequence determines order? |
| A FAILED is redelivered | Does it count as the next failure? |
| Late event inserts inside an emitted pattern | Retract/update the old alert or not? |

In this lesson, the illustrative rule is **strictly consecutive** over **login attempts of the same user**, ordered by `(eventTime, sourceSequence)`. Non-login events are filtered first; `SUCCESS` resets the streak; a continuous FAILED run emits one alert upon three failures within ten minutes. This is **one chosen contract**, not the default across all CEP libraries.

### 5.2. Bounding by Time Horizon and Branch Count

For a pattern spanning at most ten minutes:

- Each FAILED retains its timestamp and ID only while it can participate in a valid match.
- Failures older than `currentEventTime - 10 minutes` can be pruned once processed in event-time order.
- When tracking only three consecutive failures and one alert per streak, keeping at most the **three most recent timestamps** per user suffices in this demo state machine.
- For general patterns, cap **partial matches per key**, **active key count**, **wait duration**, and **emitted outputs**.
- Time-based state actually frees only when watermarks/timers advance. Quiet partitions or stalled watermarks hold state longer.

**Never equate "three consecutive FAILEDs" with "count >= 3 FAILEDs in a window."** An intervening SUCCESS can still leave 3 FAILEDs in ten minutes while violating consecutiveness.

### 5.3. Overlapping Match Policies

Given:

```text
FAILED, FAILED, FAILED, FAILED
```

There are at least two overlapping triples at indices `[1,2,3]` and `[2,3,4]`. Yet the "one alert per streak" contract emits **one** alert on the first triple, then waits for SUCCESS or expiration before starting a new streak. Emitting every triple requires tracking/transitioning branches and emits heavier downstream load.

For `A → B → C` patterns with intervening events, specify policies such as **strict next**, **skip-till-next-match**, or **skip-till-any-match**. These directly govern partial-match branch counts and output volume.

## 6. Estimating Memory Cost and Causes of State Growth

Notation:

- `λO` and `λP`: rates of order/payment records **needing retention** per second.
- `H_O` and `H_P`: actual duration each side remains in state.
- `bO` and `bP`: average bytes per retained record, including overhead.
- `A`: active user/order key count.
- `q`: average partial matches per key in CEP.

Steady-state rough estimate:

```text
Join state entries ≈ λO × H_O + λP × H_P

Join state bytes ≈ λO × H_O × bO
                 + λP × H_P × bP

CEP partial state ≈ A × q × bytesPerPartialMatch
```

Example:

```text
Orders retained:   2,000 records/s × 300 s = 600,000 entries
Payments retained: 1,000 records/s × 300 s = 300,000 entries
Rough total: 900,000 entries

Assuming measured average 160 bytes/entry:
900,000 × 160 ≈ 144 MB
```

**This is not a guaranteed RAM ceiling.** One stream's watermark may stall, traffic may spike, keys may have huge match lists, records may store extra payloads or timers, and state backends add metadata/checkpoint overhead. Always benchmark on real workloads instead of trusting estimated object sizes.

### Multi-Dimensional Growth

| State Growth Driver | What to Monitor |
|---|---|
| High event/sec rate | Ingress rate, pending event count |
| Many distinct keys | Active keys, memory/key |
| Lagging watermark | Per-input/partition watermark lag |
| Hot keys | Max events/key, p95/p99 state size/key |
| High match fan-out | Join fan-out, matches/event, sink throughput |
| Branching CEP | Partial matches/key, timeouts, branch expansions |
| Many open windows | Open windows, timer count |
| Slow checkpoints | State bytes, snapshot duration, restore duration |

**Time-based TTL never bounds absolute memory** if volume within the valid window grows arbitrarily. Add entry/byte limits, key caps, match limits, and backpressure.

## 7. Policies When State Fills Up: Preserve the Contract

| Situation | Safe Actions to Consider | Why |
|---|---|---|
| Join buffer nearing RAM cap | Pause polling/throttle, spill to state backend, scale partitions | Avoid deleting still-matchable events |
| One key with millions of payments | Audit fan-out and cardinality contract; bound in-flight outputs | Could be anomalous source data or valid many-to-many |
| CEP partial matches exceed cap | Backpressure, larger state store, contract pattern limits, or quarantine | Silent branch pruning drops valid detections |
| Watermark stops advancing | Inspect idle/slow partitions; controlled idleness policy | Never bump watermarks arbitrarily just to free RAM and drop late events |
| Event past contract lateness | Side output/quarantine, metrics, backfill if needed | Cannot pretend the event never existed |
| Approximate structures | Only with approved error budget and business sign-off | Bloom false positives can drop matches or alerts |

Never silently evict unexpired records via LRU just to stay in RAM unless **the semantic change** is explicitly documented (e.g., "best-effort telemetry"). For critical domains, prefer throttling/halting with errors over silent drops.

## 8. Typical Pipeline Diagram

```mermaid
flowchart TD
    A[OrderPlaced stream] --> B[Parse & normalize orderId/eventTime]
    C[PaymentCaptured stream] --> D[Parse & normalize orderId/eventTime]
    B --> E[Partition by orderId]
    D --> E
    E --> F[Interval join: dual-sided keyed state]
    F --> G[Bounded by opposite stream watermark]
    G --> H[Matched / late / unmatched]
    H --> I[Result dedup + aggregate + sink]
    J[LoginAttempt stream] --> K[Normalize userId & event-time order]
    K --> L[CEP: keyed partial matches]
    L --> M[Timeout + watermark + state limits]
    M --> N[Alert / late / overflow policy]
    F --> O[Checkpoint state + source positions]
    L --> O
    O --> P[Failure recovery]
```

This diagram shows logical flow, not a claim that every framework executes operators in this exact physical order. Check actual watermark emission, dedup placement, sink semantics, and checkpoint mechanics.

## 9. Java 17: Interval Join with Bounded State

The example below implements an **inner equi-join on `orderId`** with `orderTime <= paymentTime <= orderTime + 5 minutes`. It receives **both streams' watermarks** externally rather than guessing watermarks from `Instant.now()` or the latest event.

Example-specific conventions:

1. Each watermark advances monotonically. Arriving events with `eventTime <= watermark` of their own stream classify as `TOO_LATE` and skip the join.
2. Join interval is inclusive on both endpoints; records prune once the opposite watermark reaches their latest possible match point.
3. One record can match multiple counterparts; the example **does not** dedup `eventId`. Pre-dedup inputs if required.
4. When retained records hit the cap, the code **throws a capacity error before mutating state/emitting matches**, signaling callers to apply backpressure or swap state backends.
5. `synchronized` protects only one instance in **one JVM**, not distributed workers or sinks.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.function.Predicate;

public class BoundedIntervalJoinDemo {
    record Order(String eventId, String orderId, Instant at) {}
    record Payment(String eventId, String orderId, Instant at) {}
    record Match(String orderEventId, String paymentEventId) {}

    enum Decision { ACCEPTED, TOO_LATE }
    record Result(Decision decision, List<Match> matches) {}

    static final class Joiner {
        private final Duration maxPaymentDelay = Duration.ofMinutes(5);
        private final int maxStoredEvents;
        private final int maxMatchesPerEvent;
        private final Map<String, List<Order>> orders = new HashMap<>();
        private final Map<String, List<Payment>> payments = new HashMap<>();

        // Per-stream watermarks provided by source/engine.
        private Instant orderWm = Instant.MIN;
        private Instant paymentWm = Instant.MIN;
        private int stored = 0;

        Joiner(int maxStoredEvents, int maxMatchesPerEvent) {
            if (maxStoredEvents <= 0 || maxMatchesPerEvent <= 0) {
                throw new IllegalArgumentException("Limits must be positive");
            }
            this.maxStoredEvents = maxStoredEvents;
            this.maxMatchesPerEvent = maxMatchesPerEvent;
        }

        static void validate(String id, String key, Instant at) {
            if (id == null || id.isBlank() || key == null
                    || key.isBlank() || at == null) {
                throw new IllegalArgumentException("Event missing key/time");
            }
        }

        private void addMatch(List<Match> out, Match match) {
            if (out.size() >= maxMatchesPerEvent) {
                throw new IllegalStateException(
                        "Too many matches/event; throttle output");
            }
            out.add(match);
        }

        synchronized Result onOrder(Order order) {
            Objects.requireNonNull(order);
            validate(order.eventId(), order.orderId(), order.at());
            if (!order.at().isAfter(orderWm)) {
                return new Result(Decision.TOO_LATE, List.of());
            }

            List<Match> matches = new ArrayList<>();
            Instant latestPayment = order.at().plus(maxPaymentDelay);
            for (Payment payment : payments.getOrDefault(
                    order.orderId(), List.of())) {
                if (!payment.at().isBefore(order.at())
                        && !payment.at().isAfter(latestPayment)) {
                    addMatch(matches, new Match(
                            order.eventId(), payment.eventId()));
                }
            }

            // Retain order only if future matching payments are still possible.
            if (paymentWm.isBefore(latestPayment)) {
                if (stored >= maxStoredEvents) {
                    throw new IllegalStateException("Join state full");
                }
                orders.computeIfAbsent(order.orderId(),
                        k -> new ArrayList<>()).add(order);
                stored++;
            }
            return new Result(Decision.ACCEPTED, List.copyOf(matches));
        }

        synchronized Result onPayment(Payment payment) {
            Objects.requireNonNull(payment);
            validate(payment.eventId(), payment.orderId(), payment.at());
            if (!payment.at().isAfter(paymentWm)) {
                return new Result(Decision.TOO_LATE, List.of());
            }

            List<Match> matches = new ArrayList<>();
            for (Order order : orders.getOrDefault(
                    payment.orderId(), List.of())) {
                if (!payment.at().isBefore(order.at())
                        && !payment.at().isAfter(
                                order.at().plus(maxPaymentDelay))) {
                    addMatch(matches, new Match(
                            order.eventId(), payment.eventId()));
                }
            }

            // A valid late order may still have at <= payment.at.
            if (orderWm.isBefore(payment.at())) {
                if (stored >= maxStoredEvents) {
                    throw new IllegalStateException("Join state full");
                }
                payments.computeIfAbsent(payment.orderId(),
                        k -> new ArrayList<>()).add(payment);
                stored++;
            }
            return new Result(Decision.ACCEPTED, List.copyOf(matches));
        }

        private static <T> int removeExpired(
                Map<String, List<T>> buckets, Predicate<T> expired
        ) {
            int removed = 0;
            Iterator<Map.Entry<String, List<T>>> it =
                    buckets.entrySet().iterator();
            while (it.hasNext()) {
                List<T> values = it.next().getValue();
                int before = values.size();
                values.removeIf(expired);
                removed += before - values.size();
                if (values.isEmpty()) it.remove();
            }
            return removed;
        }

        synchronized void advanceOrderWatermark(Instant next) {
            Objects.requireNonNull(next);
            if (next.isBefore(orderWm)) {
                throw new IllegalArgumentException("Watermark went backwards");
            }
            orderWm = next;

            // Payment tP only needs to wait for orders with time <= tP.
            stored -= removeExpired(payments,
                    p -> !p.at().isAfter(orderWm));
        }

        synchronized void advancePaymentWatermark(Instant next) {
            Objects.requireNonNull(next);
            if (next.isBefore(paymentWm)) {
                throw new IllegalArgumentException("Watermark went backwards");
            }
            paymentWm = next;

            // Order tO only needs to wait for payments up to tO + 5 minutes.
            stored -= removeExpired(orders,
                    o -> !o.at().plus(maxPaymentDelay)
                            .isAfter(paymentWm));
        }

        synchronized int storedEvents() {
            return stored;
        }
    }

    public static void main(String[] args) {
        Joiner joiner = new Joiner(1000, 100);
        Order order = new Order("O-E1", "O-7",
                Instant.parse("2026-11-29T10:00:00Z"));
        Payment p1 = new Payment("P-E1", "O-7",
                Instant.parse("2026-11-29T10:03:00Z"));
        Payment p2 = new Payment("P-E2", "O-7",
                Instant.parse("2026-11-29T10:08:00Z"));

        System.out.println(joiner.onOrder(order).matches().size());
        System.out.println(joiner.onPayment(p1).matches().size());
        System.out.println(joiner.onPayment(p2).matches().size());

        joiner.advancePaymentWatermark(
                Instant.parse("2026-11-29T10:05:00Z"));
        joiner.advanceOrderWatermark(
                Instant.parse("2026-11-29T10:09:00Z"));

        System.out.println(joiner.storedEvents());
        System.out.println(joiner.onOrder(order).decision());
    }
}
```

Expected output:

```text
0
1
0
0
TOO_LATE
```

Initially the order has no payment, giving 0 matches. P-E1 at 10:03 validly matches the 10:00 order; P-E2 at 10:08 exceeds five minutes and does not match. Payment watermark reaching 10:05 prunes the order; order watermark reaching 10:09 prunes stored payments. Re-sending the 10:00 order yields `TOO_LATE` per demo policy.

### Example Limitations

- This is a **single-JVM event-time inner join** over normalized inputs. It lacks snapshots/checkpoints, durable state backends, multi-worker key partitioning, and transactional sinks.
- It enforces **zero allowed lateness** beyond supplied watermarks. Real frameworks vary in lateness/timers; update acceptance and eviction conditions together rather than copying blindly.
- `maxStoredEvents` caps only **retained event count**, ignoring key/payload byte sizes, map/list overhead, key count, in-flight sink outputs, and checkpoint cost.
- `maxMatchesPerEvent` caps matches returned per event by throwing instead of **silently truncating** valid matches. Production needs streaming emission/backpressure and retry handling to avoid partially emitting pairs before failing.
- `removeExpired` scans every key on watermark updates for simplicity. Large systems use **per-key timers** or expiry-indexed state backends.
- The code **does not dedup eventId**. Replayed orders/payments require dedup and sink guarantees separate from expiring unmatchable state.
- Inputs may contain multiple Orders/Payments per `orderId`. If business requires one-to-one, validate cardinality explicitly rather than dropping silently.

## 10. Java 17: State Machine for Three Consecutive FAILEDs

The CEP example below assumes upstream **emits events ordered by `(eventTime, sourceSequence)`** via buffering/watermarks or a sorted finite batch. Each user retains at most the three latest FAILED timestamps plus a flag marking whether the current streak already alerted. SUCCESS breaks the streak. Watermarks prune users with no surviving partial state.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.Deque;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

public class ConsecutivePatternDemo {
    enum Outcome { FAILED, SUCCESS }

    record Login(
            String eventId,
            String userId,
            Instant at,
            long sourceSequence,
            Outcome outcome
    ) {}

    record Alert(String userId, Instant first, Instant third) {}

    static final class Detector {
        private final Duration horizon = Duration.ofMinutes(10);
        private final int maxActiveUsers;
        private final Map<String, Deque<Instant>> failures =
                new HashMap<>();
        private final Set<String> alerted = new HashSet<>();
        private Instant lastProcessedEventTime = Instant.MIN;
        private Instant watermark = Instant.MIN;

        Detector(int maxActiveUsers) {
            if (maxActiveUsers <= 0) {
                throw new IllegalArgumentException("maxActiveUsers");
            }
            this.maxActiveUsers = maxActiveUsers;
        }

        List<Alert> onEvent(Login event) {
            if (event == null || event.eventId() == null
                    || event.userId() == null || event.userId().isBlank()
                    || event.at() == null || event.outcome() == null) {
                throw new IllegalArgumentException("Invalid event");
            }
            if (event.at().isBefore(lastProcessedEventTime)) {
                throw new IllegalArgumentException(
                        "Upstream not sorted by event time");
            }
            if (!event.at().isAfter(watermark)) {
                throw new IllegalArgumentException(
                        "Event already too late for watermark");
            }

            // If state cannot accept a new key, fail so caller applies
            // backpressure instead of silently dropping events.
            if (event.outcome() == Outcome.FAILED
                    && !failures.containsKey(event.userId())
                    && failures.size() >= maxActiveUsers) {
                throw new IllegalStateException("CEP state full");
            }
            lastProcessedEventTime = event.at();

            if (event.outcome() == Outcome.SUCCESS) {
                failures.remove(event.userId());
                alerted.remove(event.userId());
                return List.of();
            }

            Deque<Instant> recent = failures.computeIfAbsent(
                    event.userId(), k -> new ArrayDeque<>());
            Instant cutoff = event.at().minus(horizon);
            while (!recent.isEmpty()
                    && recent.peekFirst().isBefore(cutoff)) {
                recent.removeFirst();
            }
            if (recent.size() < 3) {
                alerted.remove(event.userId());
            }
            recent.addLast(event.at());
            while (recent.size() > 3) recent.removeFirst();

            if (recent.size() == 3
                    && alerted.add(event.userId())) {
                return List.of(new Alert(event.userId(),
                        recent.peekFirst(), event.at()));
            }
            return List.of();
        }

        void advanceWatermark(Instant next) {
            if (next == null || next.isBefore(watermark)) {
                throw new IllegalArgumentException("Watermark went backwards");
            }
            // Caller invokes only after processing all accepted events
            // with eventTime <= next.
            watermark = next;
            Instant cutoff = watermark.minus(horizon);
            var it = failures.entrySet().iterator();
            while (it.hasNext()) {
                var entry = it.next();
                Deque<Instant> recent = entry.getValue();
                while (!recent.isEmpty()
                        && recent.peekFirst().isBefore(cutoff)) {
                    recent.removeFirst();
                }
                if (recent.isEmpty()) {
                    alerted.remove(entry.getKey());
                    it.remove();
                } else if (recent.size() < 3) {
                    alerted.remove(entry.getKey());
                }
            }
        }

        int activeUsers() {
            return failures.size();
        }
    }

    public static void main(String[] args) {
        List<Login> input = List.of(
                new Login("E-3", "alice",
                        Instant.parse("2026-11-29T10:05:00Z"),
                        3, Outcome.FAILED),
                new Login("E-1", "alice",
                        Instant.parse("2026-11-29T10:01:00Z"),
                        1, Outcome.FAILED),
                new Login("E-4", "bob",
                        Instant.parse("2026-11-29T10:06:00Z"),
                        4, Outcome.SUCCESS),
                new Login("E-2", "alice",
                        Instant.parse("2026-11-29T10:03:00Z"),
                        2, Outcome.FAILED)
        );

        // Simulates finite batch only. Unbounded streams need
        // event-time buffers + watermarks, NEVER stream-wide sort.
        List<Login> ordered = input.stream()
                .sorted(Comparator.comparing(Login::at)
                        .thenComparingLong(Login::sourceSequence))
                .toList();
        Detector detector = new Detector(1000);
        List<Alert> alerts = new ArrayList<>();
        for (Login event : ordered) {
            alerts.addAll(detector.onEvent(event));
        }
        System.out.println(alerts.size()); // 1
        System.out.println(alerts.get(0).userId()); // alice

        detector.advanceWatermark(
                Instant.parse("2026-11-29T10:30:00Z"));
        System.out.println(detector.activeUsers()); // 0
    }
}
```

Alice's three FAILEDs at 10:01, 10:03, and 10:05 trigger **one** alert. When the watermark advances to 10:30, that failure streak exceeds ten minutes and is pruned. Bob had only SUCCESS and leaves zero retained state.

### Limitations to State Explicitly

- `input.stream().sorted()` simulates ordering only on a **finite set**. Unbounded streams cannot sort everything; use bounded buffers, watermarks, and too-late policies.
- If events share the **same timestamp** and SUCCESS/FAILED order changes the match, use a semantically meaningful source order, such as a monotonic sequence **per user**. `sourceSequence` breaks ties here; never infer business order from `eventId`.
- `Detector` assumes **upstream deduplicated eventId**. Replaying a FAILED before watermark closure can count it as another failure. Dedup needs dedicated state and retention.
- `maxActiveUsers` caps users holding state, with at most three timestamps each. Still, user count can hit the ceiling before watermarks advance; the demo throws instead of silently dropping, and does not track actual heap bytes.
- Richer CEP engines must retain **multiple partial matches per key**; keeping three timestamps works **only for the stated one-alert-per-three-consecutive-FAILEDs contract**, not arbitrary CEP patterns.
- Emitted alerts may need idempotency/retractions if late data alters results. The demo lacks transactional sinks or correction emission.
- In real multi-partition streams, combined watermarks depend on slow/idle partitions; callers must never advance watermarks to 10:30 while valid 10:05 data waits unreleased.

## 11. When Events Arrive Late or Out of Order

### 11.1. Event-Time Buffering

For strictly ordered CEP, a common architecture is:

```text
Event source (potentially out-of-order)
  -> normalize time/sequence
  -> dedup if needed
  -> buffer by key + eventTime/sequence
  -> watermark advances and releases eligible events
  -> CEP state machine processes in defined order
  -> emit matches/timeouts
```

This buffer is also **state** and must be bounded. When watermarks stall, buffered events accumulate before CEP may consume them. Using a `PriorityQueue` buffer adds queue, key metadata, serialization, and checkpoint overhead.

### 11.2. Late-Event Policies

| Scenario | Handling | Impact |
|---|---|---|
| Late yet still accepted | Match/update state per policy | May emit late match or revise provisional output |
| Too late past final boundary | Side output, quarantine, batch correction if needed | Does not alter final main-path outputs |
| Late SUCCESS lands among 3 alerted FAILEDs | Re-evaluate and retract/update if contract supports; or mark alerts provisional | Otherwise alerts may be false positives in event time |
| Late payment after order state evicted | Excluded from main path; route to reconciliation/backfill per SLA | Never claim full historical join accuracy |
| Event with anomalous far-future timestamp | Validate/quarantine per policy | Prevent one corrupt record from dragging watermarks and evicting valid state |

**Watermarks do not automatically recognize bogus future timestamps.** If engines derive watermarks from maximum event times without outlier/partition checks, one bad timestamp can mark other valid records too late.

### 11.3. Two Types of Time Limits

- **Business validity window:** e.g., payments match only within five minutes after order creation.
- **Late-arrival tolerance:** e.g., the payment stream may lag watermarks by two extra minutes.

Consider both **together** when pruning state; never confuse "five-minute join window" with "keep state for five minutes of processing time."

## 12. How Streaming, Batch, and Distributed Execution Differ

### 12.1. Finite Batch

Given complete left and right datasets:

- Sort each side by `(key, eventTime)` and run a time-bounded merge join.
- Sort login logs by `(userId, eventTime, sequence)` before detecting sequences.
- If RAM suffices, `HashMap`/`ArrayList` are straightforward; otherwise use external sort or partitioning.
- Because input ends, **flush** state and identify unmatched records at end-of-input per business policy.

Even so, splitting batches into daily files still requires preserving **boundary records** whenever join intervals or pattern horizons span midnight. Running each day independently and wiping state at 00:00 drops valid boundary matches.

### 12.2. Continuous Streaming

Streaming has no global end-of-input. State clears via watermarks/timers/TTLs and late policies. Decide when to emit provisional outputs, when results finalize, and whether sinks support **upserts or retractions** on late data.

Relying solely on **processing-time TTLs** causes post-outage replays to yield different results. When event-time reproducibility matters, base logic on event time and restore aligned state/progress.

### 12.3. Distributed Processing and Key Partitioning

Events joining on `orderId` must reach **the same state owner** or a coordinated lookup/storage layer. CEP events for the same `userId` also need one ordered processing lane. Repartition by key:

```text
Order stream   -- keyBy(orderId) --> keyed join state
Payment stream -- keyBy(orderId) --> keyed join state

Login stream   -- keyBy(userId)  --> keyed CEP state
```

Still, **partitioning by key does not enforce event-time order**; buffers/watermarks remain necessary. If one key emits millions of events, it overloads one worker (**hot key**). Evaluate:

- Can one key split across workers while preserving exact **join pairs** and pattern order?
- With local partial state, does merging keep all live partial matches?
- Should time buckets overlap cleanly with output deduplication?
- Does many-to-many fan-out overwhelm downstream sinks?

For a strictly consecutive per-user sequence, scattering attempts arbitrarily across workers and stitching alerts **is not equivalent** to processing one ordered per-user stream. Range splitting/state handoffs require explicit boundaries and ordering.

## 13. Checkpoints, Retries, and Idempotent Sinks

Suppose a join emits `(Order O-7, Payment P-1)`, then crashes before checkpointing. On recovery:

1. Sources may replay the order and payment.
2. Restored state reflects an older checkpoint.
3. If the sink already wrote the pair pre-crash, uncontrolled replays emit a duplicate pair.

In CEP, alert `alice/10:01–10:05` can likewise re-fire on replay.

Checkpoint state must capture more than buffered events:

| Component | Why Needed |
|---|---|
| Dual-sided keyed join state | Preserve unresolved pairings |
| CEP partial matches/flags | Avoid forgetting streaks or firing spurious alerts |
| Watermarks and timers | Keep exact expiration decisions |
| Per-partition source offsets/sequences | Replay consistent data prefixes |
| Rule/schema/reference versions | Restore identical semantics |
| Emitted results or idempotency keys | Prevent duplicates when sinks aren't transactional |

A join result key can be `(orderEventId, paymentEventId, joinRuleVersion)`; an alert key can be `(userId, patternVersion, episodeStartEventId)` when contracts define episodes cleanly. Ensure practical uniqueness and keep idempotency markers as long as replays can occur.

**Writing state to disk does not equal exactly-once.** Checkpoints must align with source offsets and sink transactions/idempotency; distributed engines provide specific guarantees that must be verified against real data and configurations.

## 14. How Can Bounding State Affect Correctness?

Three policy styles should be explicit in design docs:

| Policy | Behavior | Accuracy |
|---|---|---|
| **Exact within horizon** | Never evict before watermark/timeout; enforce RAM ceilings via backpressure/state backends | Preserves contract for accepted events |
| **Bounded best effort** | When full, drop older/lower-priority state and label outputs degraded | May drop matches/alerts; use only if business agrees |
| **Approximate** | Use Bloom filters/sketches/sampling to cut memory | Probabilistic error; cannot directly replace exact join/CEP state |

**Never replace join state with Bloom filters**: Blooms tell only "key might exist," lacking payloads/timestamps needed to emit pairs. Using them to skip "possibly seen" keys risks false positives. For high-impact security alerts, never let hidden probabilistic errors drive account lockouts without exact verification and risk sign-off.

Demanding simultaneously "never lose any valid match," "fixed tiny RAM ceiling," and "unbounded lateness with unbounded traffic" is **mutually impossible** without extra storage/throughput or contract bounds. Bound input rates, delays, time horizons, or use durable storage instead of overpromising.

## 15. Verification and Operational Observability

### 15.1. Join Invariants

For finite, deduplicated sources under consistent time policies:

```text
ExpectedPairs =
  { (o, p) |
      o.orderId = p.orderId
      AND o.time <= p.time <= o.time + 5 minutes }

ObservedPairs (after full processing and finalization)
  must equal ExpectedPairs as a multiset
```

Never check only `outputCount`, since wrong pairs can share the same count. In inner joins, every valid pair must match **input multiplicity**; if source IDs can repeat, clarify whether comparison uses raw occurrences or deduplicated event IDs.

### 15.2. CEP Invariants

Under three consecutive FAILEDs within ten minutes and one alert per streak:

- Any `SUCCESS` **between** three FAILEDs in defined order must block alerting on that triple.
- Four consecutive FAILEDs in ten minutes **must not** emit two alerts under one-alert-per-streak rules.
- FAILEDs spaced more than ten minutes from first to third cannot form a valid triple.
- Changing **worker arrival order** while keeping logical order and watermark/late policy must yield equivalent results once all eligible data arrives.
- Too-late events, retries, and corrections follow policy/metrics without silently adding alerts.

### 15.3. Test Matrix

| Test Case | Expected Result |
|---|---|
| Order arrives before valid payment | Emits pair when payment arrives |
| Payment arrives before order with valid event time | Emits pair once order arrives |
| Payment at exact `orderTime + 5m` | Joined under closed interval |
| Payment past `orderTime + 5m` | Not joined |
| Payment watermark hits order expiry | Prunes order; rejects old payments per policy |
| Order watermark hits payment event time | Prunes unmatchable payment |
| One stream's watermark stalls | Opposite state keeps waiting; lag monitored |
| One key with many matches | Emits exact pair count or triggers output limit cleanly |
| State hits ceiling | Backpressure/safe failure; zero silent drops |
| FAILED–FAILED–FAILED | One alert |
| FAILED–SUCCESS–FAILED–FAILED | No alert if only two consecutive FAILEDs post-SUCCESS |
| FAILED–FAILED–FAILED–FAILED | One alert for the streak |
| FAILED older than horizon | Old timestamp pruned from partial state |
| Late SUCCESS after alert | Retraction/side-output per policy |
| Replay same event ID | Dedup/idempotency blocks duplicate pairs or alerts |
| Checkpoint/restore mid-pattern | Preserves partial matches, no spurious re-alerts |
| Worker scale and repartition | Keyed state preserved and outputs match |
| Invalid timestamp/key input | Quarantined/errored, never joined on blank key |

### 15.4. Metrics to Monitor

| Group | Metrics | Meaning |
|---|---|---|
| Join state | `orders_buffered`, `payments_buffered`, `active_join_keys` | State growth by input/key |
| Pattern state | `active_pattern_keys`, `partial_matches`, `timeouts` | CEP pressure and expirations |
| Watermarks | `watermark_lag_left`, `watermark_lag_right`, `idle_partitions` | Which side blocks state eviction |
| Outputs | `join_pairs_emitted`, `matches_per_event`, `alerts_emitted` | Fan-out or alert spikes |
| Late/errors | `too_late_count`, `invalid_count`, `capacity_rejections` | Dropped or blocked records |
| Resources | `state_bytes`, `checkpoint_duration`, `restore_duration` | Memory and recovery cost |
| Load | `backpressure_time`, `queue_depth`, `sink_latency` | Pipeline bottlenecks |
| Correctness | `duplicate_output_rejected`, `reconciliation_diff` | Retries or business drift |

Never put every `orderId` or `userId` in metric labels due to high cardinality. Sample hot keys, top fan-out offenders, and policy-compliant audit logs for debugging.

## 16. Common Mistakes

1. **Setting TTLs solely by processing time** when joins use event time; late arrivals lose matches.
2. **Evicting order state using the order watermark** instead of payment stream progress while payments can still arrive.
3. **Evicting payment state when the order watermark reaches `paymentTime - 5m`**, when orders inside that window can still arrive late.
4. **Treating watermarks as absolute guarantees of zero late data**, omitting late-event policies.
5. **Picking a fixed TTL without modeling rates, cardinality, and watermark stalls**; RAM still overflows.
6. **Dropping valid live partial matches when state fills** without documenting accuracy loss or alerting.
7. **Confusing three FAILEDs in a window with three consecutive FAILEDs**, ignoring intervening SUCCESS events.
8. **Omitting tie-breakers for equal timestamps**, making CEP results shift across partitions.
9. **Leaving optional/repeating pattern branches uncapped**, exploding state and output.
10. **Overwriting in `Map<orderId, Event>`** when multiple records per key can match, losing valid pairs.
11. **Assuming `keyBy` sorts by event time automatically**, even though partitions/streams arrive skewed.
12. **Assuming checkpointing a `HashMap` suffices**, forgetting source offsets, timers, watermarks, and sinks.
13. **Using unapproved approximations** in financial matching or high-impact security alerts.
14. **Verifying only output counts** rather than comparing matched pair sets or semantically accurate alerts.

## 17. Practice Exercises

**Exercise 1 — Join interval.** Order O-1 has event time 10:00. Three same-key payments have event times 09:59:59, 10:05:00, and 10:05:01. Under closed interval `[orderTime, orderTime + 5m]`, which payments match?

**Exercise 2 — Dual-stream watermarks.** A 10:00 order remains buffered. Order watermark = 10:20, payment watermark = 10:03. Can the order be deleted yet? If the payment watermark advances to 10:05, how does that change?

**Exercise 3 — Payment arrives before order.** Payment O-7 (`eventTime=10:04`) reaches the worker before Order O-7 (`eventTime=10:01`). Describe retained state, when output emits, and which order watermark allows pruning the payment.

**Exercise 4 — Consecutive definition.** Given events for one user in event time: FAILED 10:01, FAILED 10:02, SUCCESS 10:03, FAILED 10:04, FAILED 10:05, FAILED 10:06. How many alerts fire under this lesson's contract? How does counting FAILEDs in a 10-minute window differ?

**Exercise 5 — Overlapping matches.** A sequence of five consecutive FAILEDs within two minutes. Compare emitting one alert per streak vs. emitting every consecutive triple; predict impact on state/output.

**Exercise 6 — RAM estimation.** Order stream has 5,000 events/s retained for 400 s on average; payment stream has 4,000 events/s retained for 200 s. Estimate entry counts and bytes assuming 192 bytes/entry measured. Why is headroom needed if one partition's watermark lags?

**Exercise 7 — Hot keys.** One `orderId` appears 100,000 times on both sides, all pairs inside the interval. Estimate output pairs and explain why adding RAM alone won't completely solve it.

**Exercise 8 — Out-of-order CEP.** Worker receives FAILED 10:05, FAILED 10:01, SUCCESS 10:03, FAILED 10:04. Why must strict consecutive state machines not run in arrival order? Outline handling via event time, watermarks, and tie-breakers.

**Exercise 9 — State full.** CEP tracks up to 10,000 active users and a new user emits FAILED while watermarks stall. Compare backpressure, off-heap state backends, and LRU eviction regarding correctness.

**Exercise 10 — Recovery.** Join emits `(O-E1, P-E1)` then crashes before checkpointing; on restart both events replay. Design an idempotency key and persisted metadata to avoid duplicate sink effects.

**Exercise 11 — Changing patterns.** Change the rule to "FAILED → PASSWORD_RESET → SUCCESS within 30 minutes." What state is needed? What changes if multiple PASSWORD_RESETs can intervene or multiple partial matches coexist?

**Exercise 12 — Late data.** A payment satisfies event-time conditions yet arrives after watermarks already pruned the order. Propose side-output, reconciliation/backfill policies, and how to communicate SLAs to consumers.

### Hint for Exercise 2

You cannot prune the 10:00 order merely because **order watermark** reached 10:20: the payment side is only at 10:03, so a payment with event time 10:04 can still arrive and match. Under the example's zero-lateness policy, once the **payment watermark** reaches 10:05, no payment with event time `<= 10:05` will be accepted, allowing safe order eviction.

## 18. Key Takeaways

**Proper state bounding does not mean deleting as early as possible.** In stream–stream joins, each record can be evicted only when the **opposite stream** can no longer deliver an accepted match under key, interval, and watermark/lateness contracts. In CEP, define "consecutive," streak-breaking events, maximum horizon, overlapping match handling, and per-key partial-match limits explicitly.

In DATA_PROCESSING, both joins and CEP are **stateful** operations; RAM pressure comes from ingestion rates, cardinality, hot keys, branching, lagging watermarks, and unclosed windows. Use timers/state backends and backpressure to protect correctness instead of silently dropping data; verify state/offsets/timers on checkpoints and reconcile join pair sets, alert sequences, late events, and retries. A reliable pipeline **honors time contracts** with controlled resource usage, even under out-of-order arrivals or crash recovery.
