# Balancing Waiting for Late Data Against Publication Latency

> **Chapter:** Time and Windows  
> **Module:** DATA_PROCESSING  
> **Objective:** Choose when to publish window results based on event time, watermarks, tolerance for late arrivals, and freshness requirements; design provisional, revised, and finalized outputs without losing events, double-counting, or breaking verifiability across batch, streaming, and distributed systems.

A commercial system wants to display **revenue every 5 minutes**. Waiting until every single transaction is guaranteed present may take far too long—or you may never know for sure when all have arrived. Locking the report the instant the fifth minute ends drops any payment that occurred inside the window yet arrived late.

This is a trade-off among:

- **Freshness:** How soon do users see results?
- **Completeness:** What share of in-scope business events is included?
- **Stability:** How many times must published results be revised?
- **Cost:** How long must windows, dedup state, buffers, and output versions be retained?

No single wait duration fits every pipeline. An operational dashboard may show provisional numbers and revise them, whereas a financial settlement report may publish only a finalized version after a defined boundary. Over the same source data, two applications can require **different publication policies**, while preserving the same data contract and verifiability.

## 1. Three Time Milestones and Two Kinds of Latency

For a payment event, distinguish:

| Concept | Meaning | Example |
| --- | --- | --- |
| **Event time** | When the transaction actually happened per trustworthy source | 09:04:30 UTC |
| **Ingestion/arrival time** | When the pipeline received the message | 09:07:20 UTC |
| **Processing time** | When a worker processed the message or emitted output | 09:07:21 UTC |
| **Window end** | Upper boundary of the event-time window, usually exclusive | 09:05:00 UTC |
| **Output publish time** | When the result appears at the sink/consumer | 09:07:25 UTC |

An event occurring at **09:04:30** yet arriving at **09:07:20** still belongs to event-time window **[09:00, 09:05)**, rather than shifting into 09:05–09:10.

Two latency measures must be kept separate:

\[
\mathrm{arrivalLag}=
\mathrm{arrivalTime}-\mathrm{eventTime}
\]

\[
\mathrm{publicationLag}=
\mathrm{publishedAt}-\mathrm{windowEnd}.
\]

They are not identical: a source might deliver an event 3 minutes late while the engine emits an update just 1 second after receipt; processing is fast, yet an older window's result still had to change.

**Never use one catch-all timestamp column.** When timezones are missing or source clocks are untrustworthy, use a validation/correction policy instead of silently substituting processing time for event time without disclosure. All timestamps in this lesson's examples are UTC.

## 2. Event-Time Windows and Boundary Placement

A 5-minute UTC tumbling window can be expressed as:

\[
W_k=[t_k,t_k+5\text{ minutes}).
\]

The **[start, end)** brackets include `start` and exclude `end`. Thus:

- Event **09:04:59.999** belongs to `W0 = [09:00,09:05)`.
- Event **09:05:00.000** belongs to `W1 = [09:05,09:10)`.
- Event **09:10:00.000** belongs to `W2 = [09:10,09:15)`.

~~~mermaid
flowchart LR
    A["09:00"] --> B["09:05"]
    B --> C["09:10"]
    C --> D["09:15"]
    A --- E["W0: [09:00,09:05)"]
    B --- F["W1: [09:05,09:10)"]
    C --- G["W2: [09:10,09:15)"]
~~~

**Assigning an event to a window** can be a stateless mapping from `eventTime` to `windowStart`. However, **aggregating multiple events in a window** is stateful: you must track sum/count, seen identities, and emission timing decisions.

### Fixed-Window Mapping Formula

With `eventTime` in Unix seconds and period \(P=300\) seconds:

\[
\mathrm{start}(t)=
\left\lfloor\frac{t}{300}\right\rfloor\cdot300.
\]

Use floor division rather than truncation toward zero if pre-epoch timestamps must be supported. For local calendar-day windows, use `ZoneId` and calendar rules rather than assuming a day is always 86,400 seconds.

### Different Window Types Require Different Wait Policies

| Window | Example | Late-arrival considerations |
| --- | --- | --- |
| Tumbling | One window every 5 minutes | One event belongs to one fixed window |
| Hopping/sliding | 10-minute length, 2-minute slide | One event can affect multiple windows |
| Session | Closes after 30 minutes of inactivity | Late event can bridge two previously separate sessions |
| Global/unbounded | Continuous total without natural end | No "close" boundary without snapshots/cutoffs |
| Calendar day | One day per `ZoneId` | Timezones, DST, differing day lengths |

The main exercise uses **5-minute tumbling** to isolate the trade-off. Principles of watermarks, finality, and corrections apply to other windows too, though **session windows can also alter window keys/boundaries** when late events merge sessions.

## 3. Watermarks Signal Progress, Not Completeness

A **watermark** can be understood as an event-time progress mark indicating that the processor expects events with earlier timestamps to stop arriving regularly under the source/engine strategy. Different engines define different trigger semantics; state the contract explicitly.

This lesson adopts the convention:

- **WM ≥ windowEnd:** Emit the first version of the window, called *provisional/on-time result*.
- **WM ≥ windowEnd + L:** Consider the window **final under wait policy L**; stop adding late events directly to this window.
- Events arriving before the window is final can still revise results, even when their `eventTime` is **smaller than the watermark**.
- Once final, matching new arrivals go to a **late side output** or correction/backfill flow instead of being silently dropped.

This is an **illustrative policy** using `>=` at boundaries. Real frameworks differ in boundary inequalities, timers, allowed lateness, and update mechanics; verify against your exact engine version.

### Never Treat Watermarks as Absolute Proof

Watermarks are technical estimates/progress markers, not 100% proof that all prior events have arrived. Networks experience abnormal delays, sources go offline, a partition stalls, or historical records get backfilled hours later.

If business rules demand complete accuracy, rely on **source completeness evidence**, closed snapshots, reconciliation, or correction workflows—not merely bumping a watermark parameter and declaring late data eliminated.

### Out-of-Orderness Bound Differs from Allowed Lateness

Suppose an engine estimates a watermark roughly as:

\[
\mathrm{WM}=\max(\mathrm{eventTimeSeen})-D,
\]

where \(D\) is estimated out-of-orderness slack. Value **D** affects **when the watermark advances**, and thus trigger timing. This is a sample strategy, not a mandatory formula in every engine.

**Allowed lateness L** in this lesson's policy is how long a window stays open **past `windowEnd` according to the watermark**. It decides when late updates are still accepted and state stays alive for corrections.

The two parameters are distinct:

- Increasing **D** delays the first emission because the watermark advances more slowly.
- Increasing **L** delays finality/cleanup, without **necessarily delaying provisional emissions** if those still fire at `WM ≥ end`.
- Real publication timing also depends on throughput, queues, backpressure, source rates, and sinks.

## 4. Sample Dataset: A Window Revised After Publication

To compare options, consider a payment stream spanning two windows:

- **W0:** [09:00,09:05)
- **W1:** [09:05,09:10)

All amounts are USD, and each `eventId` identifies a logical payment. Replays sharing `eventId` and payload must not be counted twice. There are **no** invalid records in this fixture; invalid cases are tested separately.

### 4.1. Event Arrival Order

| ID | eventTime UTC | arrivalTime UTC | productId | Amount | Interpretation |
| --- | --- | --- | --- | ---: | --- |
| E01 | 09:01:00 | 09:01:05 | A | 100.00 | W0, normal arrival |
| E02 | 09:03:00 | 09:03:04 | A | 50.00 | W0, normal arrival |
| E03 | 09:06:00 | 09:06:10 | B | 40.00 | W1 |
| E04 | 09:04:30 | 09:07:20 | A | 20.00 | W0, arrives after provisional publication |
| E05 | 09:08:00 | 09:08:05 | A | 30.00 | W1 |
| E02 replay | 09:03:00 | 09:08:30 | A | 50.00 | Redelivery of same payment E02 |
| E07 | 09:09:10 | 09:09:20 | B | 60.00 | W1 |
| E06 | 09:04:50 | 09:10:20 | A | 10.00 | W0, arrives after W0 finalized under L=2m |
| E08 | 09:07:10 | 09:11:20 | A | 20.00 | W1, arrives after provisional yet before final |

**9 total source messages:** 8 distinct `eventId`s (E01–E08) plus one E02 replay. Under `L=2 minutes`, E06 routes to late side output; the remaining 7 logical events add to their proper windows.

### 4.2. Watermarks Provided as Signals in the Simulation

In the example, watermarks are **separate signals** fed into the processor at these times, rather than derived from `arrivalTime` or an automatic formula:

| Processing/arrival timeline | System input | Observed state |
| --- | --- | --- |
| 09:01:05 | E01 | W0=100 |
| 09:03:04 | E02 | W0=150 |
| 09:06:10 | E03 | W1=40 |
| **09:07:00** | **WM=09:05:00** | Emit W0 provisional 150, revision 1 |
| 09:07:20 | E04 | Update W0=170, revision 2 |
| 09:08:05 | E05 | W1=70 |
| 09:08:30 | E02 replay | No change to sum |
| 09:09:20 | E07 | W1=130 |
| **09:10:00** | **WM=09:07:00** | W0 final=170, revision 3 |
| 09:10:20 | E06 | Too late relative to W0 final; side output 10 |
| **09:11:00** | **WM=09:10:00** | Emit W1 provisional=130, revision 1 |
| 09:11:20 | E08 | Update W1=150, revision 2 |
| **09:13:00** | **WM=09:12:00** | W1 final=150, revision 3 |

**With L=2 minutes**, W0 finalizes when WM reaches **09:07**, and W1 finalizes when WM reaches **09:12**. These are *event-time points on the watermark axis*, meaning both windows do not necessarily finalize exactly two wall-clock minutes later.

~~~mermaid
sequenceDiagram
    participant S as Source
    participant P as Window processor
    participant O as Sink revisions
    S->>P: E01 +100, E02 +50 (W0)
    S->>P: E03 +40 (W1)
    S->>P: WM = 09:05
    P->>O: W0 rev1 PROVISIONAL 150
    S->>P: E04 +20 (W0 late, accepted)
    P->>O: W0 rev2 CORRECTION 170
    S->>P: E02 replay (no change)
    S->>P: WM = 09:07
    P->>O: W0 rev3 FINAL 170
    S->>P: E06 +10 (W0 after final)
    P->>O: late side output E06
    S->>P: WM = 09:10
    P->>O: W1 rev1 PROVISIONAL 130
    S->>P: E08 +20 (W1 late, accepted)
    P->>O: W1 rev2 CORRECTION 150
    S->>P: WM = 09:12
    P->>O: W1 rev3 FINAL 150
~~~

### 4.3. Reconciliation

| Window | Included events | Sum (USD) | Count | Events after final |
| --- | --- | ---: | ---: | --- |
| W0 | E01, E02, E04 | 170.00 | 3 | E06 = 10.00 |
| W1 | E03, E05, E07, E08 | 150.00 | 4 | None |
| **Total accepted** | **7 logical events** | **320.00** | **7** | **1 logical event / 10.00 USD** |

By product: **A = 220.00 USD** (W0: 170, W1: 50) and **B = 100.00 USD** (W1). Total accepted = 320.00 USD. If a backfill later incorporates E06 from the full source, the logical total across all 8 `eventId`s is **330.00 USD**. The E02 replay is never counted twice under either reconciliation.

## 5. How Much Longer to Wait? Three Strategies on the Same Dataset

Let **L** be allowed lateness on the watermark after window end, keeping the watermark sequence from Section 4 fixed.

| Policy | E04 after WM 09:05 | E08 after WM 09:10 | E06 after WM 09:07 | Total accepted | Cost / trade-off |
| --- | --- | --- | --- | ---: | --- |
| **L=0 min** | Too late | Too late | Too late | **280.00 USD** | Early final, minimal revisions, misses both E04 and E08 |
| **L=2 min** | Accepted/corrected | Accepted/corrected | Too late | **320.00 USD** | Two corrections, longer state retention |
| **L=5 min** | Accepted/corrected | Accepted/corrected | Accepted/corrected | **330.00 USD** | Captures full fixture, later finalization, longest state retention |

With `L=0`, included amounts are `E01+E02=150` in W0 and `E03+E05+E07=130` in W1: total 280. With `L=5`, E06 is accepted because when it arrives the watermark is 09:07 while W0 finalizes at `WM≥09:10`; note that **this does not guarantee W1 is final** by the end of the timeline (`WM` only reaches 09:12, whereas W1 needs `WM≥09:15`).

**Never call L=5 "a guarantee of receiving all data."** It only sufficed for this observed sample. Another day may see events arriving 30 minutes, hours, or days late.

### Comparing by Output Goal

| Requirement | Recommendation |
| --- | --- |
| Ops dashboard needs numbers immediately | Early/provisional trigger; display mutable status label |
| Reports want minimal updates | Pick grace matching late distribution; separate final view |
| Computation has upsert-capable sink | Emit versioned revisions per window key as late events arrive |
| Append-only sink, consumer handles no corrections | Emit final only, or switch to changelog records with clear semantics |
| Financial reconciliation | Use snapshots/cutoffs and correction/backfill workflows; do not rely solely on watermarks |
| Bounded state/memory | Keep finite TTL, late side output with replay/rebuild |
| Source latency varies by day/partition | Measure lag distributions and set policy by SLA, not one example |

**Key takeaway:** Rather than forcing "fast OR accurate," you can publish **two tiers**: early provisionals for operational visibility and policy-finalized results for reporting—plus revisions so every change stays auditable.

## 6. Provisional, Correction, and Final Must Have a Sink Contract

A window aggregate should be identified by a stable logical key, e.g.:

~~~text
(windowSpecVersion, windowStart, windowEnd, productId, currency)
~~~

If aggregating window-wide like the fixture, `productId` is unneeded in the key, yet outputs of different grains must never be mixed.

Each emitted result should contain at least:

~~~text
windowKey
revision
sum
count
finality: PROVISIONAL | CORRECTION | FINAL
computedFromInputCutoff / referenceVersion / ruleVersion
publishedAt
~~~

**PROVISIONAL** warns that figures can still change. **CORRECTION** supersedes the prior revision of the same `windowKey` (or acts as an explicitly contracted delta). **FINAL** signals the window closed under published policy—not that historical business corrections can never arise later.

### Full-State Upsert vs. Delta Are Two Different Models

Suppose W0 published 150, received E04=20, and then published W0=170:

**Upsert:** The sink stores the new record **sum=170, revision=2** under key W0; rev1 is superseded in the current view.

**Delta:** The sink receives **+20** for E04 with an `operationId`/revision to apply once; the W0 snapshot reaches 170 once the delta applies.

**Never do both simultaneously** or add 170 onto 150. A pure append-only sink lacking revision handling exposes two rows, and a naive `SUM` yields 320.

### When a Correction Moves a Contribution Between Groups

If an event initially belonged to category A and a retroactive dimension update shifts it to B, **retract `-amount` from A and add `+amount` to B**, or rebuild/upsert both affected groups.

Watermarks and allowed lateness are temporal bounds; they **do not automatically handle** update/delete events or dimension corrections. Retraction, idempotency, and versioning policies must be designed explicitly.

## 7. Latency Budget: Waiting for Late Data Is Not the Only Factor

Actual publication time is approximately:

\[
t_{\mathrm{publish}}
=
t_{\mathrm{trigger}}
+
t_{\mathrm{queue}}
+
t_{\mathrm{compute}}
+
t_{\mathrm{sink}}.
\]

Where:

- **Trigger latency:** When watermarks/timers allow emission.
- **Queue delay:** Time waiting due to backlog or backpressure.
- **Compute delay:** Time spent merging, serializing, and validating output.
- **Sink delay:** Time spent writing and acknowledging output.

A tight watermark policy still yields slow publication if the sink takes 30 seconds or workers lack CPU. Conversely, adding workers lowers compute lag yet **cannot compensate** for a partition not advancing watermarks or a long configured wait.

### Formula for Estimating Completeness from Source Lag

Let \(D_a\) be event delay from event time to arrival time. Given an empirical distribution of \(D_a\), the fraction arriving within threshold \(x\) can be estimated by:

\[
F(x)=P(D_a\leq x).
\]

Suppose p95 arrival lag = 30 seconds, p99 = 3 minutes, and p99.9 = 25 minutes. These numbers are **hypothetical measurement examples**; measure your real sources by tenant/region/peak hours.

**Do not infer that allowed lateness L=3 minutes will always capture 99% of events.** L is measured along watermark progression past `end`, not directly on `arrivalLag`; watermark slack `D`, trigger cadence, idle partitions, and throughput all participate. Arrival-lag distributions guide policy selection, yet you must test **on real event traces with watermarks and engine state**.

### Three Distinct SLA Levels

- **First-result SLA:** e.g., p95 initial windows display within 30 seconds of `end`.
- **Final-result SLA:** e.g., p99 windows finalize within 10 minutes of `end`.
- **Correction coverage:** e.g., events past grace enter side output for same-day backfill.

You cannot write one vague target like "latency < 2 minutes" and expect freshness, completeness, and finality to all align.

## 8. Java 17: Simulating Early Emission, Revisions, and Window Finalization

The following example is a **finite simulation** using Java Collections and the Stream API. It does not connect to Kafka/Flink or implement a watermark generator; `onWatermark` calls are supplied manually per Section 4's timeline.

Model components:

- **WindowState:** `sum`, `count`, `revision`, and provisional/final emission flags per window.
- **Seen eventIds:** Identifies replays so a payment is never counted twice.
- **Accepted events:** Events incorporated into state, used for end-of-run reconciliation.
- **Late side output:** Events arriving after policy finalization, excluded from aggregates.
- **WindowOutput:** Keyed, revisioned, and staged message enabling correct consumer upserts.

Illustrative policy:

\[
\mathrm{firstPublish}\iff\mathrm{WM}\geq end
\]

\[
\mathrm{final}\iff\mathrm{WM}\geq end+2\mathrm{\ minutes}.
\]

Events arriving once the watermark reaches the window's final boundary are recorded as `TOO_LATE`. If provisional has emitted yet final has not, the event updates state and emits `CORRECTION`. Replays are caught before updating state and create no new revisions.

~~~java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.*;
import java.util.stream.Collectors;

public class WindowLatenessPolicyDemo {
    static final Duration WINDOW = Duration.ofMinutes(5);
    static final Duration GRACE = Duration.ofMinutes(2);

    record Event(
        String eventId,
        String productId,
        Instant eventTime,
        BigDecimal amount
    ) {
        Event {
            Objects.requireNonNull(eventId);
            Objects.requireNonNull(productId);
            Objects.requireNonNull(eventTime);
            Objects.requireNonNull(amount);
            if (eventId.isBlank() || productId.isBlank()
                    || amount.signum() <= 0) {
                throw new IllegalArgumentException("Invalid event");
            }
        }
    }

    record WindowOutput(
        Instant windowStart,
        long revision,
        String stage,
        BigDecimal sum,
        long count
    ) {}

    static final class WindowState {
        BigDecimal sum = new BigDecimal("0.00");
        long count;
        long revision;
        boolean provisionalPublished;
        boolean finalPublished;
    }

    static final class Engine {
        // Simplified: all sources share one merged watermark.
        private Instant watermark =
            Instant.parse("2026-11-29T00:00:00Z");

        private final NavigableMap<Instant, WindowState> windows =
            new TreeMap<>();

        private final Map<String, Event> seen = new HashMap<>();
        private final List<Event> acceptedEvents = new ArrayList<>();
        private final List<Event> lateEvents = new ArrayList<>();
        private final List<WindowOutput> published = new ArrayList<>();

        private long received;
        private long replays;
        private long correctedLateEvents;

        static Instant startFor(Instant eventTime) {
            long startEpoch = Math.multiplyExact(
                Math.floorDiv(eventTime.getEpochSecond(), 300L),
                300L
            );
            return Instant.ofEpochSecond(startEpoch);
        }

        private void emit(
                Instant start, WindowState state, String stage) {
            state.revision++;
            WindowOutput output = new WindowOutput(
                start, state.revision,
                stage, state.sum, state.count
            );
            published.add(output);

            System.out.println(
                stage + " window=" + start
                + " rev=" + output.revision()
                + " sum=" + output.sum()
                + " count=" + output.count()
            );
        }

        void onEvent(Event event) {
            Objects.requireNonNull(event);
            received++;

            Event previous = seen.get(event.eventId());
            if (previous != null) {
                if (!previous.equals(event)) {
                    throw new IllegalStateException(
                        "Conflicting eventId: " + event.eventId()
                    );
                }
                replays++;
                return;
            }

            Instant start = startFor(event.eventTime());
            Instant end = start.plus(WINDOW);
            Instant finalBoundary = end.plus(GRACE);

            // Do not create new state for finalized windows.
            if (!watermark.isBefore(finalBoundary)) {
                lateEvents.add(event);
                System.out.println(
                    "TOO_LATE eventId=" + event.eventId()
                );
                return;
            }

            WindowState state = windows.computeIfAbsent(
                start, ignored -> new WindowState()
            );
            seen.put(event.eventId(), event);
            acceptedEvents.add(event);

            state.sum = state.sum.add(event.amount());
            state.count = Math.addExact(state.count, 1L);

            // Event arrives after on-time trigger but before final.
            if (state.provisionalPublished) {
                correctedLateEvents++;
                emit(start, state, "CORRECTION");
            }
        }

        void onWatermark(Instant nextWatermark) {
            Objects.requireNonNull(nextWatermark);
            if (nextWatermark.isBefore(watermark)) {
                throw new IllegalArgumentException(
                    "Watermark must not decrease"
                );
            }
            watermark = nextWatermark;

            for (Map.Entry<Instant, WindowState> entry
                    : windows.entrySet()) {
                Instant start = entry.getKey();
                Instant end = start.plus(WINDOW);
                WindowState state = entry.getValue();

                if (!state.provisionalPublished
                        && !watermark.isBefore(end)) {
                    state.provisionalPublished = true;
                    emit(start, state, "PROVISIONAL");
                }

                if (!state.finalPublished
                        && !watermark.isBefore(end.plus(GRACE))) {
                    state.finalPublished = true;
                    emit(start, state, "FINAL");
                }
            }
        }

        void printSummary() {
            long accepted = acceptedEvents.size();
            long late = lateEvents.size();

            BigDecimal total = windows.values().stream()
                .map(state -> state.sum)
                .reduce(BigDecimal.ZERO, BigDecimal::add);

            Map<String, BigDecimal> byProduct =
                acceptedEvents.stream().collect(
                    Collectors.groupingBy(
                        Event::productId,
                        TreeMap::new,
                        Collectors.reducing(
                            BigDecimal.ZERO,
                            Event::amount,
                            BigDecimal::add
                        )
                    )
                );

            long finalWindows = windows.values().stream()
                .filter(state -> state.finalPublished)
                .count();

            if (received != accepted + replays + late
                    || accepted != 7
                    || replays != 1
                    || late != 1
                    || correctedLateEvents != 2
                    || finalWindows != 2
                    || published.size() != 6
                    || total.compareTo(
                        new BigDecimal("320.00")
                    ) != 0
                    || byProduct.get("A").compareTo(
                        new BigDecimal("220.00")
                    ) != 0
                    || byProduct.get("B").compareTo(
                        new BigDecimal("100.00")
                    ) != 0) {
                throw new AssertionError(
                    "Window accounting mismatch"
                );
            }

            System.out.println(
                "received=" + received
                + ", accepted=" + accepted
                + ", replay=" + replays
                + ", tooLate=" + late
            );
            System.out.println("byProduct=" + byProduct);
            System.out.println("acceptedTotal=" + total);
            System.out.println(
                "finalWindows=" + finalWindows
                + ", outputRevisions=" + published.size()
            );
        }
    }

    static Instant at(String time) {
        return Instant.parse(
            "2026-11-29T" + time + "Z"
        );
    }

    static Event e(
            String id, String product,
            String eventTime, String amount) {
        return new Event(
            id, product, at(eventTime), new BigDecimal(amount)
        );
    }

    public static void main(String[] args) {
        Engine engine = new Engine();

        // Arrival sequence; watermark is an independent signal.
        engine.onEvent(e("E01","A","09:01:00","100.00"));
        engine.onEvent(e("E02","A","09:03:00","50.00"));
        engine.onEvent(e("E03","B","09:06:00","40.00"));

        // W0 first result = 150.00.
        engine.onWatermark(at("09:05:00"));

        // E04 late relative to watermark, still within grace.
        engine.onEvent(e("E04","A","09:04:30","20.00"));

        engine.onEvent(e("E05","A","09:08:00","30.00"));
        engine.onEvent(e("E02","A","09:03:00","50.00"));
        engine.onEvent(e("E07","B","09:09:10","60.00"));

        // W0 end + 2 minutes: finalizes 170.00.
        engine.onWatermark(at("09:07:00"));

        // E06 belongs to W0 yet arrives after W0 finalized.
        engine.onEvent(e("E06","A","09:04:50","10.00"));

        // W1 first result = 130.00.
        engine.onWatermark(at("09:10:00"));

        // E08 revises W1 to 150.00 before final.
        engine.onEvent(e("E08","A","09:07:10","20.00"));

        engine.onWatermark(at("09:12:00"));
        engine.printSummary();
    }
}
~~~

Key output lines:

~~~text
PROVISIONAL window=2026-11-29T09:00:00Z rev=1 sum=150.00 count=2
CORRECTION window=2026-11-29T09:00:00Z rev=2 sum=170.00 count=3
FINAL window=2026-11-29T09:00:00Z rev=3 sum=170.00 count=3
TOO_LATE eventId=E06
PROVISIONAL window=2026-11-29T09:05:00Z rev=1 sum=130.00 count=3
CORRECTION window=2026-11-29T09:05:00Z rev=2 sum=150.00 count=4
FINAL window=2026-11-29T09:05:00Z rev=3 sum=150.00 count=4
received=9, accepted=7, replay=1, tooLate=1
byProduct={A=220.00, B=100.00}
acceptedTotal=320.00
finalWindows=2, outputRevisions=6
~~~

### What Do We Learn from the Program?

1. **Window keys come from `eventTime`, not receipt time:** E04 still updates W0 despite arriving after 09:07.
2. **There are two watermark boundaries:** `WM≥end` triggers provisional; `WM≥end+grace` triggers final.
3. **Mutating state after publication must emit a revision:** E04 and E08 emit corrections instead of updating an internal `Map` while leaving the sink stale.
4. **Replays do not inflate sum/count:** E02 appears twice with identical `eventId`/payload, yet is counted only once.
5. **E06 does not vanish silently:** It enters the late side output for backfill or investigation.
6. **Stream API in `printSummary` operates over a finite set:** `groupingBy`/`reducing` reconcile by product; the engine simulates windows using a `Map` and sequential calls.
7. **Output revisions are not event counts:** There are 6 window-state publications yet 7 accepted events; never use revision count to count transactions.
8. **Final is policy-based, not absolute:** 330.00 USD across all 8 `eventId`s differs from the 320.00 USD finalized under `L=2 minutes`.

### Important Limitations

- This is a demonstration program; **it lacks brokers, watermark generators, networking, durable checkpoints, or transactional sinks**.
- The code keeps state for finalized windows for readability and verification. Production requires retention/cleanup and recovery policies.
- The code uses a single combined watermark. Distributed systems usually handle **multiple input partitions** with per-partition watermarks and idle states.
- E06 is kept in an in-memory `List`; production must durably commit late side outputs before advancing source progress.
- The lesson does not require running production Java QA at authoring time; code must still be verified in dedicated QA stages.

## 9. Early Results Can Meet Latency While Preserving Revision Capability

Multiple emission strategies exist:

| Strategy | Timing | Pros | Risks |
| --- | --- | --- | --- |
| Final only | `WM≥end+L` | Simple consumers, few revisions | Low freshness; struggles on real-time dashboards |
| Emit at `WM≥end`, then final | Two-phase | Viewers see early numbers, corrections supported | Sink must support overwrite/updates |
| Early processing-time triggers | e.g., every 30s during window | Near real-time | Many revisions; provisional numbers fluctuate |
| Count triggers | e.g., every 1,000 events | Bounds emissions by volume | Quiet sources update slowly |
| Hybrid triggers | By time or event count | Fits variable traffic | Complex policy; higher sink write load |
| Final plus historical revision backfill | Beyond grace | Stable latency with repair path | Audit workflow and revision consistency needed |

**Provisional is not a calculation error.** It is a product contract: "Current figures reflect received data and may update." When UIs/consumers respect that contract, display latency drops without discarding all late events.

### Labeling in Dashboards

A revenue widget can display:

~~~text
09:00–09:05 (UTC)
Current revenue: 170.00 USD
Status: PROVISIONAL
Revisions: 1
Observed watermark: 09:05:00 UTC
Revision: 2
~~~

Upon finalizing, status changes to `FINAL` with a new revision. Never hide provisional status or use wording like "locked" while the window still accepts corrections.

### Never Emit Both Types to an Unversioned Sink

If an API supports only appends, emitting provisional=150 and correction=170 as two independent rows makes a `SUM` report output 320. Solutions:

- Upsert by `windowKey`, keeping only the highest revision.
- Changelog with before/after images or deltas carrying an `operationId`.
- Append-only log with revision metadata where downstream materializes "latest per key" before calling `SUM`.
- Emit final-only to destinations unable to handle updates.

**Revisions must increase monotonically per logical key** or use an equivalent versioning/ordering mechanism. In distributed deployments, never rely solely on processing timestamps to pick the latest version when host clocks can drift.

## 10. Event-Time Lateness Differs from Applying Business Corrections

Delayed arrivals may be:

- **New unseen events:** e.g., E04 arriving past watermark yet before final.
- **Replays:** e.g., E02 reappearing; must not increment sum/count.
- **Updates/deletes to an existing fact:** must retract old contributions or swap current versions.
- **Dimension/reference corrections:** a JOIN changes the group of a historical fact.
- **Fixed invalid records:** a previously quarantined event receives a valid canonical version.

Lateness and validity are orthogonal axes. An early event can still fail schema checks. A very late replay is still the same logical event and must not be added twice merely because dedup state expired.

### Example: Editing Amount After Finalization

Suppose E01 initially had `amount=100`, and a valid correction later revises it to 90. If W0 finalized at 170, the true post-correction figure is **160**.

You cannot simply add 90 onto 170 to get 260. The system needs:

\[
\Delta=90-100=-10.
\]

Implementation depends on policy: reopen the window, emit a new revision of W0, record a separate adjustment, or run a batch rebuild and swap outputs by cutoff. **Streaming finality is an operational rule commitment**, neither prohibiting nor automatically resolving every historical business adjustment.

### Changing Window Keys or Grouping Dimensions

If a transaction's `eventTime` changes from 09:04:50 to 09:05:10, it moves from W0 to W1. **Retract the contribution from W0** and **add it to W1**, publishing both affected groups rather than appending only to W1.

If `productId`/`currency`/`category` changes at the authoritative source, do the same across old and new grouping keys. This is why entity-version state and lineage matter when late corrections occur past window TTL.

## 11. Choosing Wait Duration Based on Measurement, Not Guesswork

Observability data should separate lag types:

- **Event-time arrival lag:** delay from source occurrence to arrival.
- **Watermark lag:** event-time gap before the pipeline considers progress reached.
- **First-publish lag:** wall-clock time from `windowEnd` to initial emission.
- **Final-publish lag:** wall-clock time from `windowEnd` to final emission.
- **Correction count:** how many times a window updates after initial emission.
- **Late-rejected count:** events excluded from windows per policy.
- **Backfill delay:** time from detecting a late record until correction/rebuild takes effect.

A tuning plan for L should:

1. Collect arrival-lag histograms/quantiles by source, partition, tenant, or event type where meaningful.
2. Replay real event traces through the planned **watermark strategy**, sweeping values of D and L.
3. Measure lost monetary value/count from final outputs—**not event percentages alone**: one late high-value transaction can outweigh thousands of tiny ones.
4. Measure revisions per window, write amplification, and state footprint.
5. Measure p95/p99 publication lag for both provisional and final outputs.
6. Test idle sources, a single slow partition, traffic bursts, and backpressure.
7. Pick a policy meeting SLAs with a post-grace correction path.
8. Version the policy so historical reports remain explainable.

### Difference Between Late-Event Percentage and Value Skew

In the `L=2 minutes` fixture, only **1/8 eventIds** arrived past final (12.5%), yet its amount was **10/330 USD ≈ 3.03%** of total fixture logical value. You must not conclude "12.5% revenue lost" from event count ratio.

Real workloads can invert this: just 0.1% of events arrive late yet represent 30% of revenue. Track **count completeness** and **value completeness** separately over the same reconcilable snapshot/cutoff.

### Do Not Equate p99 with L as a Guarantee

A p99 arrival lag of 3 minutes and `L=3 minutes` **does not imply** final outputs capture exactly 99% of events. A message with 4-minute arrival lag can still arrive before WM reaches `end+L` if the stream lags; a message with 2-minute arrival lag can still miss the watermark if another partition pushes the watermark ahead or source clocks skew.

Draw conclusions from **policy simulations over actual traces** and source assumptions, not from an isolated quantile number.

## 12. Distributed Systems: Multi-Partition Watermarks and Idleness

In distributed execution, data arrives across multiple source partitions or input streams. Each partition has its own progression rate, late arrivals, and quiet spells.

A common watermark combination rule is:

\[
\mathrm{WM}_{\mathrm{operator}}
=
\min(\mathrm{WM}_1,\mathrm{WM}_2,\ldots,\mathrm{WM}_n)
\]

over **active inputs**, per engine semantics. This avoids closing windows prematurely while an input might still deliver older events.

Example:

| Input | Watermark | Status | Effect |
| --- | --- | --- | --- |
| Partition 0 | 09:12 | Active | Far ahead |
| Partition 1 | 09:06 | Active | May still receive older events |
| Partition 2 | 09:11 | Active | Far ahead |
| **Operator** | **09:06** | | W0 has not reached final 09:07 if L=2 |

Even though two partitions are far ahead, Partition 1 holds the operator watermark at 09:06 and delays finalizing W0. That may be **correct data preservation**, not necessarily an algorithm bug.

### When a Partition Stops Sending Data

If Partition 1 receives no messages for hours, the min watermark can stall indefinitely. Some engines offer **idle detection** to temporarily exclude an idled source from the min. When the partition resumes, the engine must apply late policies to older event times.

**Marking idle too early finalizes windows too early.** Marking too late raises publication latency and state retention. Thus, idle timeout is also a parameter in the freshness-completeness trade-off.

### Repartitioning and Scaling Out

When scaling worker counts up or down:

- Keyed state for `(product,window)` must migrate to new owners or restore accurately.
- Source positions, watermark state, and pending timers must align with checkpoints.
- Two workers contesting ownership must never emit conflicting revisions with the same sequence number.
- Source partitions can move across workers, yet window finalization must follow valid progress.

Associativity of `sum/count` permits local aggregation, yet **finality and revision ordering** still require coordination. Even an exact partial-sum merge yields wrong final outputs if a partition was dropped due to faulty idleness/fencing or emits late events after premature cleanup.

## 13. State TTL, Dedup Retention, and the Cost of Waiting

When allowing window updates for L extra watermark minutes, a processor may need to retain:

1. **Aggregate state:** current `sum/count` and revision per window.
2. **Dedup state:** seen `eventId`s so replays do not double-count.
3. **Pending timer state:** conditions to fire provisional and final.
4. **Sink coordination:** tracking which revisions committed successfully.
5. **Lineage/correction metadata:** ability to reconstruct results when edits occur past grace.

These components have **different lifecycles**. Do not blindly set every TTL equal to L without analysis.

### Memory Estimation

Suppose:

- **2,000 new group keys/minute** belonging to unfinalized windows.
- Provisional aggregate state takes **200 bytes/key** (illustrative assumption).
- Effective wall-clock retention equals **10 minutes** under steady load.

Approximate provisional state keys:

\[
K \approx 2{,}000 \times 10=20{,}000.
\]

Raw state value memory is roughly:

\[
20{,}000\times200=4{,}000{,}000\ \mathrm{bytes}
\approx3.81\ \mathrm{MiB}.
\]

This excludes key objects, indexes, RocksDB/storage overhead, timers, checkpoints, output versions, serialization, or **dedup IDs**. With hopping windows placing one event into multiple windows, total state keys can be significantly higher.

**Do not interpret this formula as meaning every system retains exactly 10 real minutes:** watermarks can stall, keeping a window alive much longer on the wall clock. Monitor **active windows**, **oldest pending window age**, and **state bytes**, not just L.

### Dedup TTL Is a Separate Problem

If E02 can replay 24 hours later while `seenEventIds` expires after 2 minutes, the demo's dedup filter cannot catch that redelivery if the window remains open or reopens.

Options include:

- Retaining dedup state across the committed replay horizon.
- Durable idempotency keys at the sink paired with proper retention.
- Snapshots/changelogs for accurate post-TTL recovery.
- A backfill path checking event identity across historical data.

**Window finality does not mean dedup state can immediately be deleted in every pipeline.** State eviction must account for impacts on all downstream outputs.

### What If the Late Side Output Is Also Full?

An event excluded from a window yet not durably written to the late/quarantine sink must not be marked "done" merely because the aggregate ignored it. Side-output writes must be monitored, retried, or failed safely per contract.

## 14. Batch Reconciliation and Streaming Provisional Views Can Coexist

A practical architecture often separates two computation paths over **the same logical data**:

~~~mermaid
flowchart TD
    A["Event log + immutable snapshots"] --> B["Streaming processor"]
    A --> C["Batch reconciliation"]
    B --> D["Provisional windows"]
    C --> E["Validated historical totals"]
    D --> F["Serving / dashboard"]
    E --> F
    E --> G["Corrections + audit"]
~~~

**Streaming path:** Rapidly updates unfinalized windows using watermarks, allowed lateness, revisions, and state stores. Serves dashboards or operational alerts.

**Batch path:** Reads fixed snapshots/cutoffs, deduplicates by `eventId`, applies corrections and versioned reference joins, and reconstructs exact contracted totals. After validation, it can publish a reconciled revision for older windows.

### Comparing on the Same Fixture

With Section 4's data:

- Streaming `L=2`: policy-finalized window sum is **320.00 USD**.
- Batch over all **8 unique eventIds** (including E06) totals **330.00 USD**.
- The **10.00 USD** gap is fully explained by late side event E06—not a "mystery bug" or unidentified payment.
- If batch applies **the same cutoff/late policy** as streaming, the reference oracle must mirror that policy; never demand identical sums from two different input scopes.

When reporting results, record **as-of input snapshot**, **ruleVersion**, **referenceVersion**, **event-time cutoff**, and **watermark/allowed lateness policy**. Otherwise, 320 and 330—both valid within their respective scopes—look contradictory.

### Backfill Is Not Rewinding the Primary Consumer's Offset

A correction job should have its own source snapshot/range and output revision. Never arbitrarily reset the live pipeline's committed offsets back to the beginning without a protocol preventing duplicates or disrupting live traffic.

## 15. Backpressure Affects Both Freshness and Finality

Source, operator, and sink speeds can diverge. When sources outpace downstream, queues grow, delaying event arrival at processors and inflating publication latency even when watermark policies aim for early publication.

Suppose:

- Source delivers **10,000 events/s**.
- Pipeline and sink process/commit **8,000 events/s**.
- No throttling, load distribution, or contracted event dropping is active.

Backlog grows roughly by:

\[
10{,}000-8{,}000=2{,}000\ \mathrm{events/s}.
\]

After 5 minutes:

\[
Q\approx2{,}000\times300=600{,}000\ \mathrm{events}.
\]

Such a backlog makes events late relative to **processing time**, even though the source emitted them promptly. Increasing L to mask an overloaded system swells state further without fixing the bottleneck.

### Operational Controls

| Control | Effect | Note |
| --- | --- | --- |
| Bounded queues | Caps RAM used by in-flight events | Needs backpressure or durable spill when full |
| Backpressure to source | Slows ingress to match downstream | Increases source lag; monitor broker retention |
| Local combine | Cuts shuffle for associative/mergeable aggregates | Does not replace window/correction semantics |
| Keyed repartition | Distributes grouping workload | Hot keys can still bottleneck |
| Sink batching | Cuts per-write overhead | Balance against transaction/latency caps |
| Retry with backoff | Prevents retry storms on sink errors | Must be idempotent |
| Isolate late side output | Avoids blocking main path with separate durable channel | Never drop data if side output fills |
| Alert on lag / watermark stalls | Surfaces delays before SLAs breach | Separate source problems from wait policy |

**Never artificially advance watermarks to make dashboards look faster.** That prematurely finalizes windows and shunts valid events into late side outputs. Address throughput, idle partitions, event-time quality, or sink lag directly.

## 16. Recovery, Checkpoints, and Exactly-Once Effect

Window W0 published `sum=150`, then received `E04=20`, preparing `revision 2 = 170`. Worker crashes can occur:

1. Before updating state.
2. After updating state, before checkpointing.
3. After the sink commits revision 2, before source offset confirmation.
4. After checkpointing, before the sink writes revision 2.
5. After final output, before cleaning up state.

Without proper coordination, failures cause:

- **Double-counting:** Replaying E04 raises sum from 170 to 190.
- **Lost update:** Source position advances past E04 while state/sink remain at 150.
- **Out-of-order revisions:** Sink at 170 gets overwritten by 150 from an old worker.
- **Corrupted window closure:** On restore, engine re-emits FINAL and consumer appends another total row.
- **Lost late event:** E06 was routed too-late yet its side output never committed.

### Minimum Protocol Requirements

- **Source identity/position:** Which data was read—partition/offset or file/cursor.
- **State checkpoint:** Sum, count, seen `eventId`s, window timers, watermarks, and revisions bound to the same cut.
- **Sink operation:** Version-checked upsert `(windowKey, revision)` or a transactional/append-log protocol.
- **Side output:** Late/invalid records committed via a retry-safe mechanism.
- **Recovery:** Resume from matching checkpoint without overwriting newer revisions with older ones.
- **Fencing/lease:** Stale workers losing ownership cannot keep publishing from stale state.

**Associativity of `sum` does not yield an exactly-once effect.** Adding E04 twice still yields a mathematically sound sum of the **wrong** set. Event-identity deduplication and sink idempotency are separate requirements.

### Sink Options

| Sink type | Proper write pattern | Pitfall |
| --- | --- | --- |
| Key-value / database | Upsert by `windowKey`, increasing revision | Old revision overwriting new revision |
| Changelog stream | Key + before/after or delta + `operationId` | Consumer applying delta twice |
| Append-only data lake | Partition/revision + materialized latest view | Summing every revision as transactions |
| Dashboard API | `PUT`/replace value by key, provisional/final status | Retried request inflating figures |
| Alerting | Distinct trigger events with dedup/rules | Firing duplicate alerts on corrections |

For financial systems, **revisions only amend computed outputs**; they must never arbitrarily alter original amounts. Keep traceability back to `eventId`s, source snapshots, and business rules behind every revision.

## 17. Metrics to Tune Wait Policies

Separate **event metrics**, **window metrics**, and **operational health**:

| Metric | Unit / meaning | Note |
| --- | --- | --- |
| `events_received_total` | Messages received | Includes retries/replays |
| `events_unique_accepted_total` | Logical events added to state | Post-dedup |
| `events_replay_total` | Redelivered duplicates | Not revenue |
| `events_too_late_total` | Events outside grace | Needs side output |
| `events_too_late_value` | Monetary value of late events per currency | Do not mix currencies |
| `windows_provisional_published_total` | Provisional emissions | Not unique window count |
| `windows_corrections_total` | Correction revisions | Can occur multiple times/window |
| `windows_finalized_total` | Windows closed per policy | Does not prove 100% source completeness |
| `window_first_publish_lag_seconds` | Actual latency of first result | Compare p95/p99 against SLA |
| `window_final_publish_lag_seconds` | Actual latency of final result | Affected by WM and sink |
| `window_state_bytes` | Retained memory/state size | Track per key/window |
| `watermark_lag_seconds` | Event-time WM lag per engine definition | Differs from source offset lag |
| `oldest_open_window_age_seconds` | Age of oldest unclosed window | Detects WM stalls |
| `backfill_correction_total` | Historical edits outside grace | Per policy |
| `checkpoint_failures_total` | Failed checkpoints | Per runtime |
| `sink_retry_total` | Write retries | Can exceed logical emissions |

**Never use high-cardinality `eventId` or `productId` as arbitrary metric labels.** Detailed traces belong in logs/lineage or access-controlled audit tables. Group metrics by source/partition, window policy version, and currency where appropriate to avoid cardinality explosions.

### Policy Evaluation Report

An evaluation summary might report:

~~~text
policyVersion: window-5m-grace-2m-r1
eventTimeZone: UTC
windowType: tumbling
windowSize: PT5M
firstTrigger: watermark >= windowEnd
finalTrigger: watermark >= windowEnd + PT2M
rawMessages: 9
uniqueEventIds: 8
acceptedEvents: 7
replayMessages: 1
tooLateEvents: 1
acceptedValueUSD: 320.00
tooLateValueUSD: 10.00
finalWindowCount: 2
publishedWindowRevisions: 6
oracleAllUniqueValueUSD: 330.00
~~~

This is an **illustrative fixture**. Production reports must add data sources, snapshots/cutoffs, measured latency distributions, lateness distributions, watermark generator versions, and validation evidence.

## 18. Boundary, Lateness, Replay, and Recovery Test Suite

| Test | Input / scenario | Expected result |
| --- | --- | --- |
| Window start | `eventTime=09:00:00` | Belongs to W0 |
| Just before end | `eventTime=09:04:59.999` | Belongs to W0 |
| Exact end | `eventTime=09:05:00` | Belongs to W1 |
| On-time trigger | WM reaches 09:05 | Emits W0 provisional |
| E04 arrives after provisional | 09:04:30 at WM=09:05, L=2 | Accepted and updates W0 150→170 |
| L=0 | WM=09:05 already finalized W0 | E04 goes to late side output |
| L=2: final W0 | WM=09:07 | W0 FINAL=170 |
| E06 after W0 final | EventTime 09:04:50, WM=09:07 | TOO_LATE, does not add 10 |
| E08 after W1 provisional | EventTime 09:07:10, WM=09:10 | Accepted and updates W1 130→150 |
| Final W1 | WM=09:12 | W1 FINAL=150 |
| Replay E02 | Same `eventId` + payload | Does not raise sum/count or emit revision |
| Same `eventId` conflict | Different payload | Raises conflict, never picks blindly |
| Empty window | No events in window | No output unless engine emits empty windows; contract must state |
| Stalled WM | One partition slow/idle | Final delayed, lag observed |
| WM jumps over end+grace | Intermediate WMs skipped | Engine emits/closes deterministically; never drops active windows |
| Decreasing WM | New watermark smaller than old | Logical time must not regress arbitrarily |
| Side-output write failure | TOO_LATE E06, side sink fails | Do not commit completion without durable decision |
| Two workers same key | Rebalance/fencing race | Only one latest revision wins |
| Crash after sink write before ACK | Replay output/event | Not counted twice |
| Sink gets rev 1 after rev 2 | Out-of-order outputs | Latest revision stays 2 |
| Amount correction after final | E01 100→90 | Revision/backfill W0 170→160 |
| EventTime edit switches window | 09:04:50→09:05:10 | Retract W0, add W1 |
| Timezone change | Calendar days/windows | Apply right `ZoneId` and boundaries |
| Varying L | 0→2→5 minutes | Accepted trace total goes 280→320→330 |
| Multi-partition distributed | WM = min active inputs per engine | Never finalizes while an active partition hasn't crossed boundary |
| Backpressure | Sink 8k/s, source 10k/s | Lag/queues monitored, never "jump" WM |
| Batch reconciliation | All 8 unique `eventId`s | Total 330 USD, 10 USD gap explained |

### Invariant 1: Conservation of Messages Across Decisions

For the fixture and `L=2 minutes`:

\[
N_{\mathrm{received}}
=
N_{\mathrm{accepted}}+
N_{\mathrm{replays}}+
N_{\mathrm{tooLate}}
=7+1+1=9.
\]

Never count replays in `accepted`, and never drop a too-late event from the accounted message total.

### Invariant 2: Totals by Window and by Product

\[
\mathrm{sum}(W0)+\mathrm{sum}(W1)
=170+150=320.
\]

\[
\mathrm{sum}(A)+\mathrm{sum}(B)
=220+100=320.
\]

### Invariant 3: Provisional and Final Are Revisions of One Key

For W0, there are rev1=150, rev2=170, rev3=170 FINAL. The final value is **170**, not 150+170+170. Same reconciliation for W1: 130→150→150 FINAL.

### Invariant 4: Comparison with Oracle Over the Same Input Set

A batch oracle over all 8 unique `eventId`s returns **330**. Streaming `L=2` returns **320** while the late side output holds E06=10. Combining accepted outputs and late side output (excluding replays):

\[
320+10=330.
\]

This identity holds within the single-currency fixture without other edits. It proves **no data trail was lost** even though streaming policy barred mutating the window after finalization.

## 19. Hands-On Practice from Concepts to Operations

### Exercise 1 — Separate Three Time Types

For E04 `eventTime=09:04:30` and `arrivalTime=09:07:20`, identify the event window and arrival lag. Name W0's first-publish lag at 09:07:00 accurately.

**Pass criteria:** E04 belongs to W0, arrival lag = 2 minutes 50 seconds; W0 first-publish lag = 2 minutes on the simulated clock.

### Exercise 2 — Compare L=0, 2, and 5

Using the exact watermark and arrival sequence in Section 4, determine accepted, replay, and too-late sets for each L; indicate which windows are final at `WM=09:12`.

**Pass criteria:** Accepted totals 280, 320, 330 USD respectively; `L=5` has not yet finalized W1 at `WM=09:12`.

### Exercise 3 — Run the Java 17 Example

Compile and run `WindowLatenessPolicyDemo`. Add an event in W0 just before final WM, then another just after final WM; inspect revision counts.

**Pass criteria:** The pre-final event updates state and triggers a correction once provisional; the post-final event routes to side output.

### Exercise 4 — Render Provisional Values in a Dashboard

Design W0's view with `windowKey`, `revision`, `sum`, and status. Simulate the sink receiving rev2 before rev1 over the network.

**Pass criteria:** Consumer keeps `sum=170`, rejects overwriting with rev1, and never sums snapshots together.

### Exercise 5 — Multi-Partition Watermarks

Given `WM0=09:12`, `WM1=09:06`, `WM2=09:11`. Compute operator WM with all three active. Then simulate Partition 1 going idle and discuss effects if it later emits old events.

**Pass criteria:** Initial operator WM is 09:06; idle detection is enabled only with clear policy and late-arrival handling.

### Exercise 6 — State TTL and Deduplication

Simulate an E02 replay arriving 24 hours later after window state has cleaned up. Design how the sink or backfill recognizes it as an old logical event rather than new revenue.

**Pass criteria:** Does not conflate window retention with identity/replay retention.

### Exercise 7 — Micro-Batch, Late Data, and Backpressure

Suppose source rate is 10k events/s while sink rate is 8k events/s, and one partition stalls watermarks. Choose row/byte/time caps and describe how queues/backpressure impact first/final publish lag.

**Pass criteria:** Does not use chunk boundaries to "fix" event-time windows or force watermarks past undelivered data.

### Exercise 8 — Post-Final Reconciliation

Using the 8 unique events fixture (batch oracle 330), design a correction job processing `E06=10` after streaming finalized W0 at 170, publishing a new historical revision `W0=180`.

**Pass criteria:** Includes snapshot/cutoff, `ruleVersion`, revision, and sink idempotency; post-correction `W0+W1` equals 330 without double-counting E06.

## 20. Checklist for Balancing Late Data and Publication Latency

- [ ] Distinguished event time, ingestion time, and processing time; verified timestamp sources and timezones.
- [ ] Defined `[start,end)` windows, tumbling/hopping/session type, and boundary rules.
- [ ] Defined watermark strategy and multi-partition input semantics.
- [ ] Distinguished watermark out-of-orderness bound `D` from allowed lateness `L`.
- [ ] Locked down first-result trigger, correction policy, and finalization trigger.
- [ ] Established separate SLAs for first-publish and final-publish latency.
- [ ] Measured completeness by count **and business value**, not just one percentage.
- [ ] Measured arrival lag, watermark lag, source lag, sink lag, and queue delay separately.
- [ ] Never treated watermarks or TTL as certificates of absolute source completeness.
- [ ] Tagged provisionals with status labels, revisions, and stable output keys.
- [ ] Verified sinks handle upsert/retraction/delta semantics without summing snapshots as new events.
- [ ] Aligned `eventId` dedup and retention with the replay horizon.
- [ ] Durably persisted too-late side outputs to enable backfill/correction.
- [ ] Provided post-grace repair paths for business updates/deletes and JOIN/reference changes.
- [ ] Handled `eventTime`/group edits by retracting from old groups and adding to new ones.
- [ ] Set clear resource bounds on state TTL, pending windows, timers, and checkpoints.
- [ ] Tested multi-partition watermarks, idle detection, and rebalancing.
- [ ] Ensured backpressure, bounded queues, and sink retries lose no messages.
- [ ] Coordinated checkpoints (state/progress/watermarks) with sink idempotency/transactions.
- [ ] Tested crashes before/after outputs, checkpoints, ACKs, and finalization.
- [ ] Reconciled batch oracle against streaming over **identical input scope and policy**.
- [ ] Maintained traceability for `ruleVersion`, `referenceVersion`, input cutoff, `windowKey`, and output revision.
- [ ] Assessed historical impact and report explanations whenever changing `L` or watermark strategy.
- [ ] Never declared "absolute finality" where reconciliation or business corrections can still occur.

**Key point:** **Waiting longer** lets windows absorb more late events at the cost of state and delayed finality; **closing earlier** reduces publication latency at the cost of more side-output records or corrections. Instead of treating this as an all-or-nothing choice, DATA_PROCESSING pipelines can emit **early provisionals**, store **updatable revisions**, **finalize by policy**, and run **batch reconciliation** for data outside grace. Trustworthy results depend not just on picking a few wait minutes, but on separating event time from processing time, watermarks from completeness proof, late arrivals from replays, and coordinating state, checkpoints, sinks, backpressure, and verification invariants.
