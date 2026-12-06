# Stateless Transformations on Streams

> **Chapter:** Event Streams  
> **Module:** DATA_PROCESSING  
> **Objective:** Understand and build per-event transformations such as map, filter, flatMap, normalization, and routing; distinguish statelessness from purity, determinism, and delivery guarantees; apply Java Collections/Stream API to simulate a finite pipeline, then generalize properly to batch, streaming, and distributed systems.

A payment stream continuously receives incoming events. Whenever an event arrives, the pipeline must read its fields, normalize types, validate constraints, filter out statuses not yet due for processing, derive new attributes, and route it to the proper branch.

Many of those operations can execute **independently per event**, without remembering previous events or saving state for future events. These are **stateless transformations**.

However, "stateless" does **not** mean the system requires no offsets, checkpoints, buffers, retries, or write guarantees. It describes only the **logical state requirement of the transformation itself**: to compute output for the current event, the operator needs no history of other events.

## 1. Definition and Boundaries of a Stateless Operator

A stateless mapping typically has the form:

\[
f : E \longrightarrow R
\]

where **E** is an input record and **R** is the result record. The output for E under a fixed configuration version does not depend on which events were processed earlier.

Common operations:

- **map:** One input event produces one output record; e.g., normalizing amount into BigDecimal.
- **filter:** For each event, decide whether to keep or drop based strictly on its own properties.
- **flatMap:** One event produces 0, 1, or many records; e.g., splitting an event containing an item list into child line records.
- **project/select:** Select, rename, or restructure fields of an event.
- **derive/mapValues:** Compute a new field such as tier from amount or amountMinorUnits from amount.
- **route/branch:** Pick one or more output branches from current attributes, e.g., HIGH, STANDARD, INVALID.
- **assign key / timestamp:** Derive a routing key or event time from the current record's content.

If the transformation depends solely on input and pinned config, we can write:

\[
r_i=f(e_i,c_v)
\]

where **c_v** is configuration version v. There is no state-transition update of the form:

\[
(s_{i+1},r_i)=g(s_i,e_i)
\]

as in counting, deduplication, two-stream joins, or windowed aggregations.

**Statelessness is a property of data dependency, not the absence of local variables in code.** A parse helper still allocates temporary variables, new BigDecimal instances, or Optional wrappers, yet keeps no cross-invocation history.

### Three Concepts to Distinguish

| Concept | Question | Implied by "stateless"? |
| --- | --- | --- |
| Stateless | Does processing the current event need history of other events? | That is the definition |
| Pure | Does the function avoid external mutations, hidden dependencies, and side effects? | Not strictly required; strongly preferred |
| Deterministic | Do identical inputs and versioned context always yield equivalent outputs? | Not strictly required; essential for replay |

For example, calling an external API per event might **store no state inside the operator**, yet its result depends on the API's current state and call time. That is neither pure, deterministic, nor reproducibly replayable from the event alone.

A stateless operator calling Instant.now() to attach processing time can also emit different outputs on retry. Decide whether that timestamp is operational metadata or a business value requiring reproducibility.

## 2. Which Operations Are Stateless vs. Stateful?

| Operation | Usually Is | Why |
| --- | --- | --- |
| Trim ID fields per contract | Stateless | Inspects only the current field |
| Parse amounts, validate schema | Stateless | Needs no prior events |
| Keep only PAID events | Stateless | Per-event predicate |
| Assign HIGH tier if amount exceeds threshold | Stateless | Condition on amount and config |
| Expand event containing lines into line events | Stateless if all lines reside in the current event | Reads no data from other events |
| Attach productId as partition key | Stateless | Key comes from current event |
| Compute windowStart from eventTime | Stateless | Computes time bucket key only |
| Count events in a window | Stateful | Must accumulate across events |
| Sum(amount) per productId | Stateful | Must retain or merge partial aggregates |
| Distinct/dedup by eventId across stream | Stateful | Must remember seen IDs |
| Keep latest event per orderId | Stateful | Must compare versions against prior state |
| Temporal JOIN with dynamic reference | Usually stateful or externally state-dependent | Needs history/counterpart and time semantics |
| Sort entire stream by eventTime | Stateful and infeasible unboundedly without boundaries | Needs buffers and closure criteria |
| Compute running average | Stateful | Needs count and sum from prior events |

**Do not equate syntax with semantics.** A function named map implies per-element mapping, yet if its callback writes into a shared Map and consults earlier entries for the next event, the logic depends on state despite living inside a map call.

Conversely, extracting a window **key** can be stateless, while aggregating by key/window remains stateful. Both operators often sit side-by-side in a pipeline.

## 3. Sample Dataset for a Payment Stream

Suppose events come from a single source whose eventId remains stable across retries. The pipeline cares only about **PAID** payments in **USD**. Tiers are assigned by amount:

- HIGH if amount is greater than or equal to **100.00 USD**.
- STANDARD if 0 < amount < 100.00 USD.

Records with unparseable or non-positive amounts are **INVALID_INPUT**. PENDING status is valid yet outside payment metrics (**FILTER_STATUS**). EUR currency is valid yet outside the USD branch (**FILTER_CURRENCY**). These are illustrative routing rules, not a claim that EUR data is defective.

| Receipt Order | eventId | orderId | status | amountText | currency | Result |
| ---: | --- | --- | --- | --- | --- | --- |
| 1 | E01 | O01 | PAID | 120.00 | USD | HIGH |
| 2 | E02 | O02 | PAID | 40.00 | USD | STANDARD |
| 3 | E03 | O03 | PENDING | 80.00 | USD | FILTER_STATUS |
| 4 | E04 | O04 | PAID | 30.00 | EUR | FILTER_CURRENCY |
| 5 | E05 | O05 | PAID | abc | USD | INVALID_INPUT |
| 6 | E06 | O06 | PAID | 200.00 | USD | HIGH |
| 7 | E07 | O07 | PAID | 75.50 | USD | STANDARD |
| 8 | E02 | O02 | PAID | 40.00 | USD | STANDARD — **replayed copy** |
| 9 | E08 | O08 | PAID | 0.00 | USD | INVALID_INPUT |
| 10 | E09 | O09 | PAID | 110.00 | USD | HIGH |
| 11 | E10 | O10 | PAID | 10.25 | USD | STANDARD |

Each record also carries a UTC eventTime, shown in the Java code below.

**Note:** Because this pipeline uses only stateless transformations, two identical E02 deliveries produce **two STANDARD outputs**. That is not a bug in map/filter/route. **Eliminating redeliveries requires a dedicated dedup operator** or sink-side idempotency constraints.

Results when **counting deliveries**:

| Outcome Branch | Message Count | ACCEPTED Amount Sum (USD) |
| --- | ---: | ---: |
| HIGH | 3 | 430.00 |
| STANDARD | 4 | 165.75 |
| FILTER_STATUS | 1 | Not summed |
| FILTER_CURRENCY | 1 | Not summed |
| INVALID_INPUT | 2 | Not summed |
| **Total** | **11** | **595.75** |

If a subsequent exact dedup layer removes the replayed E02, **6 logical payments** remain accepted, totaling **555.75 USD**, i.e., 595.75 − 40.00. That result is **not** produced by the stateless pipeline alone.

## 4. Designing a Pipeline Without Silently Dropping Data

A reconcilable design classifies **every received message** into exactly one primary outcome:

~~~mermaid
flowchart TD
    A["Raw event"] --> B["Parse + validate + normalize"]
    B -->|"Invalid data"| X["INVALID_INPUT"]
    B -->|"Valid"| C{"status = PAID?"}
    C -->|"No"| D["FILTER_STATUS"]
    C -->|"Yes"| E{"currency = USD?"}
    E -->|"No"| F["FILTER_CURRENCY"]
    E -->|"Yes"| G{"amount >= 100.00?"}
    G -->|"Yes"| H["ACCEPT HIGH"]
    G -->|"No"| I["ACCEPT STANDARD"]
    H --> J["Downstream keyed/stateful processing"]
    I --> J
~~~

Two key design decisions:

1. **Validation precedes business filtering:** A message with amount = abc is classified INVALID_INPUT rather than dropped as filtered, even if status is PENDING. This is **the priority order chosen for this example**, not a universal default.
2. **Output is a decision value, not a side effect inside a callback:** Each event produces Accepted or Dropped with a reason. A downstream collector or sink routes it to the right destination.

Fixture invariant:

\[
N_{\mathrm{raw}}=
N_{\mathrm{high}}+N_{\mathrm{standard}}+
N_{\mathrm{filterStatus}}+N_{\mathrm{filterCurrency}}+
N_{\mathrm{invalid}}
\]

\[
11=3+4+1+1+2.
\]

A message is counted once under its **primary reason**, even if it has multiple issues. Secondary findings may be logged, yet must not inflate the primary classification denominator.

### Remember the Difference Between Filtering and Untracked Discarding

A Java Stream calls filter(predicate) and drops non-matching items. For production reconciliation, **classify first**, record the reason, and only then filter Accepted objects for the business path.

A flow like:

~~~text
raw -> parse -> Decision(accepted / dropped with reason)
    -> metrics and quarantine / side output
    -> accepted events -> next operator
~~~

helps measure filter rates, detect schema drift, and avoid mistaking parse errors for valid business exclusions.

## 5. Key Property: Reproducibility from Identical Data

For a well-designed stateless transformation, output must be a function of:

\[
\mathrm{output}=f(\mathrm{event},\mathrm{ruleVersion},\mathrm{schemaVersion}).
\]

Behaviors to avoid inside the function:

- Calling unseeded random generators to choose tiers or routes.
- Reading the system clock to decide which business day an event belongs to when eventTime is required.
- Reading mutable config variables updated mid-flight without versioning.
- Using global Sets/Maps to "remember seen events" inside callbacks advertised as stateless.
- Calling mutable external services and assuming replays return identical results.
- Mutating input records in place or sharing mutable accumulators across workers.
- Writing databases, sending emails, or acknowledging offsets directly inside map without an idempotency protocol.

**Determinism makes replays safer, yet is insufficient for an exactly-once effect.** The same E02 delivered twice produces two identical outputs; if downstream unconditionally appends both, totals double. Separate pure computation from delivery and sink-write guarantees.

## 6. Per-Event Normalization: Precise Without Losing Identity

Stateless steps can include:

| Field | Example Rule | Risk of Guessing |
| --- | --- | --- |
| eventId | Trim outer whitespace per contract | Lowercasing may merge two distinct IDs |
| orderId | Preserve case; check non-blank | Wrong normalization misjoins entities |
| status | Uppercase with Locale.ROOT if source declares case-insensitivity | "PAID" and "paid" may differ if contract is case-sensitive |
| currency | Uppercase ISO code in verified sources | Never sum USD and EUR |
| amount | Parse BigDecimal, require 2 decimal places at output | double introduces monetary representation errors |
| eventTime | Parse ISO 8601 into Instant | Ambiguous timezones corrupt windows |
| tier | Compare BigDecimal against 100.00 | Using float or early rounding flips boundary thresholds |

**Stateless validation** checks schemas, formats, and published regexes. Checking "eventId unseen so far" is **stateful** and cannot be solved by format validation alone.

### Transforming Monetary Fields

Given amountText = 75.50 and currency = USD:

- BigDecimal represents decimal values accurately.
- If the contract requires exact cents, use setScale(2, UNNECESSARY) to reject numbers with sub-cent digits; 75.5 normalizes to 75.50.
- A value like 75.505 must not silently truncate to 75.50 unless the contract allows rounding during parsing.
- Never fetch live spot exchange rates to "automatically" convert EUR to USD when reports require rates as of eventTime.

Normalization remains stateless even when allocating a new object per event. What matters is that results neither read nor update state from other events.

## 7. Java 17: Representing Decisions as Immutable Data

To avoid conflating "decided" with "written to sink," define:

- **RawEvent:** source message.
- **Payment:** canonical payment record after parse/validate.
- **Decision:** classified result, either Accepted or Dropped.
- **Tier:** HIGH or STANDARD branch for accepted records.
- **DropReason:** primary reason from a finite enum.

The decide(RawEvent) function **holds no cross-call state**, mutates no input, and writes no sink. Java's Stream API runs over a **finite List** to simulate per-event transformation results. Later sections contrast the Stream API with unbounded streaming engines.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.DateTimeException;
import java.time.Instant;
import java.util.*;
import java.util.stream.Collectors;

public class StatelessEventTransformDemo {
    enum Tier { HIGH, STANDARD }

    enum DropReason {
        FILTER_STATUS,
        FILTER_CURRENCY,
        INVALID_INPUT
    }

    record RawEvent(
        String eventId,
        String orderId,
        String statusText,
        String amountText,
        String currencyText,
        String eventTimeText
    ) {}

    record Payment(
        String eventId,
        String orderId,
        Instant eventTime,
        BigDecimal amount,
        Tier tier
    ) {}

    sealed interface Decision permits Accepted, Dropped {
        String eventId();
    }

    record Accepted(Payment payment) implements Decision {
        public String eventId() {
            return payment.eventId();
        }
    }

    record Dropped(String eventId, DropReason reason)
            implements Decision {}

    static String required(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing " + field);
        }
        return value.trim();
    }

    static Decision decide(RawEvent raw) {
        Objects.requireNonNull(raw, "raw");

        // ID for tracing even when validation fails.
        String traceId =
            raw.eventId() == null ? "<missing>" : raw.eventId();

        try {
            String eventId = required(raw.eventId(), "eventId");
            String orderId = required(raw.orderId(), "orderId");
            String status = required(raw.statusText(), "status")
                .toUpperCase(Locale.ROOT);
            String currency =
                required(raw.currencyText(), "currency")
                    .toUpperCase(Locale.ROOT);

            Instant eventTime = Instant.parse(
                required(raw.eventTimeText(), "eventTime")
            );
            BigDecimal amount = new BigDecimal(
                required(raw.amountText(), "amount")
            ).setScale(2, RoundingMode.UNNECESSARY);

            if (amount.signum() <= 0 ||
                    !Set.of("PAID", "PENDING").contains(status)) {
                throw new IllegalArgumentException(
                    "Invalid amount or status"
                );
            }

            if (!status.equals("PAID")) {
                return new Dropped(
                    eventId, DropReason.FILTER_STATUS
                );
            }
            if (!currency.equals("USD")) {
                return new Dropped(
                    eventId, DropReason.FILTER_CURRENCY
                );
            }

            Tier tier = amount.compareTo(
                new BigDecimal("100.00")
            ) >= 0 ? Tier.HIGH : Tier.STANDARD;

            Payment value = new Payment(
                eventId, orderId, eventTime, amount, tier
            );
            return new Accepted(value);
        } catch (IllegalArgumentException |
                 ArithmeticException |
                 DateTimeException ex) {
            // In production: structured log/quarantine reason.
            return new Dropped(
                traceId, DropReason.INVALID_INPUT
            );
        }
    }

    static RawEvent e(
        String id, String order, String status,
        String amount, String currency, String time
    ) {
        return new RawEvent(
            id, order, status, amount, currency,
            "2026-11-29T" + time + ":00Z"
        );
    }

    public static void main(String[] args) {
        List<RawEvent> raw = List.of(
            e("E01","O01","PAID","120.00","USD","09:00"),
            e("E02","O02","PAID","40.00","USD","09:01"),
            e("E03","O03","PENDING","80.00","USD","09:02"),
            e("E04","O04","PAID","30.00","EUR","09:03"),
            e("E05","O05","PAID","abc","USD","09:04"),
            e("E06","O06","PAID","200.00","USD","09:05"),
            e("E07","O07","PAID","75.50","USD","09:06"),
            e("E02","O02","PAID","40.00","USD","09:01"),
            e("E08","O08","PAID","0.00","USD","09:08"),
            e("E09","O09","PAID","110.00","USD","09:09"),
            e("E10","O10","PAID","10.25","USD","09:10")
        );

        // Each input yields a Decision independent of history.
        List<Decision> decisions = raw.stream()
            .map(StatelessEventTransformDemo::decide)
            .toList();

        List<Payment> accepted = decisions.stream()
            .filter(d -> d instanceof Accepted)
            .map(d -> ((Accepted) d).payment())
            .toList();

        List<Dropped> dropped = decisions.stream()
            .filter(d -> d instanceof Dropped)
            .map(d -> (Dropped) d)
            .toList();

        Map<Tier, Long> countsByTier = accepted.stream()
            .collect(Collectors.groupingBy(
                Payment::tier,
                () -> new EnumMap<Tier, Long>(Tier.class),
                Collectors.counting()
            ));

        Map<Tier, BigDecimal> totalsByTier =
            accepted.stream().collect(Collectors.groupingBy(
                Payment::tier,
                () -> new EnumMap<Tier, BigDecimal>(Tier.class),
                Collectors.reducing(
                    BigDecimal.ZERO,
                    Payment::amount,
                    BigDecimal::add
                )
            ));

        Map<DropReason, Long> dropCounts = dropped.stream()
            .collect(Collectors.groupingBy(
                Dropped::reason,
                () -> new EnumMap<DropReason, Long>(
                    DropReason.class
                ),
                Collectors.counting()
            ));

        BigDecimal acceptedSum = accepted.stream()
            .map(Payment::amount)
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        long classified = countsByTier.values().stream()
            .mapToLong(Long::longValue).sum()
            + dropCounts.values().stream()
                .mapToLong(Long::longValue).sum();

        if (classified != raw.size()
                || accepted.size() != 7
                || dropped.size() != 4
                || acceptedSum.compareTo(
                    new BigDecimal("595.75")
                ) != 0) {
            throw new AssertionError("Decision invariant failed");
        }

        System.out.println("raw=" + raw.size());
        System.out.println(
            "accepted=" + accepted.size()
            + ", dropped=" + dropped.size()
        );
        System.out.println("countsByTier=" + countsByTier);
        System.out.println("totalsByTier=" + totalsByTier);
        System.out.println("dropCounts=" + dropCounts);
        System.out.println("acceptedSum=" + acceptedSum);
    }
}
~~~

Expected key output:

~~~text
raw=11
accepted=7, dropped=4
countsByTier={HIGH=3, STANDARD=4}
totalsByTier={HIGH=430.00, STANDARD=165.75}
dropCounts={FILTER_STATUS=1, FILTER_CURRENCY=1, INVALID_INPUT=2}
acceptedSum=595.75
~~~

**Explanation:**

- E01, E06, and E09 belong to HIGH; sum 430.00.
- E02 twice, E07, and E10 belong to STANDARD; sum 165.75.
- E03 filtered due to PENDING; E04 filtered because EUR is outside USD branch.
- E05 failed amount parsing; E08 has amount 0.00; both classified INVALID_INPUT.
- 11 messages were classified; the count of **unique logical events** is not decided by this map step.

### Boundaries of the Java Example

Java Stream API operates over a **finite collection** and does not handle broker connections, offset tracking, checkpoints, watermarks, or exactly-once effects. The groupingBy/reducing collectors at the end are purely for **batch verification statistics**; they aggregate across multiple records and are therefore **not stateless transforms over an unbounded stream**.

The decide function intentionally does not remember seeing E02. If exact revenue per logical event is required, add a dedup layer before aggregation or sink-side idempotency. Never modify decide to stash IDs in a static HashSet and claim the whole pipeline remains stateless.
## 8. flatMap: One Event Can Yield Multiple Records and Stay Stateless

Stateless **does not always mean one-to-one**. If a single event already embeds everything needed to emit multiple child records, flatMap processes it independently without inspecting earlier events.

Suppose OrderPlaced contains two order lines:

~~~text
OrderPlaced:
  eventId = OEV01
  lines:
    - lineId = L01, quantity = 2, unitPrice = 10.00
    - lineId = L02, quantity = 1, unitPrice = 25.00
~~~

A flatMap can produce:

~~~text
LineEvent(OEV01, L01, lineTotal=20.00)
LineEvent(OEV01, L02, lineTotal=25.00)
~~~

Java 17 illustration over a collection:

~~~java
import java.math.BigDecimal;
import java.util.List;

record OrderLine(
    String lineId, int quantity, BigDecimal unitPrice
) {}

record OrderPlaced(
    String eventId, List<OrderLine> lines
) {}

record LineEvent(
    String parentEventId, String lineId, BigDecimal lineTotal
) {}

List<OrderPlaced> source = List.of(
    new OrderPlaced("OEV01", List.of(
        new OrderLine("L01", 2, new BigDecimal("10.00")),
        new OrderLine("L02", 1, new BigDecimal("25.00"))
    ))
);

List<LineEvent> result = source.stream()
    .flatMap(order -> order.lines().stream()
        .map(line -> new LineEvent(
            order.eventId(),
            line.lineId(),
            line.unitPrice().multiply(
                BigDecimal.valueOf(line.quantity())
            )
        ))
    )
    .toList();
~~~

The output has two items corresponding to the two input lines. The transform remains stateless **with respect to other events**, since the line list sits inside the current event itself.

### Output Identity After Fan-Out

If OEV01 retries, flatMap regenerates both L01 and L02. For idempotent sink writes, a logical key can be:

~~~text
(parentEventId, lineId)
~~~

Precondition: lineId is unique and stable within each OrderPlaced; if upstream allows duplicate lineIds with different meanings, another guaranteed identity component is needed.

Never generate random indices or fresh UUIDs per child output on every retry. Unstable child keys stop sinks from recognizing two emissions as the same logical effect.

### Verifying Record Count Changes

For one-to-one map, we have:

\[
N_{\mathrm{output}}=N_{\mathrm{input}}.
\]

For flatMap, the proper invariant is:

\[
N_{\mathrm{output}}
=
\sum_{e\in\mathrm{input}}N_{\mathrm{children}}(e).
\]

Never force a one-to-one reconciliation formula onto every flatMap. Similarly, filter may produce **0 outputs** for an event, yet should record a reason if business reconciliation tracks every message.

### When Does flatMap Become Stateful?

If the input carries only orderId while lines must be joined from **separate OrderLine events** or looked up in a versioned table, the operator needs state or external dependencies. It is no longer a purely per-event stateless flatMap.

## 9. Routing: One Primary Result, Multiple Technical Branches

An event may go to several branches for distinct purposes:

- Accepted payments branch for further processing.
- Out-of-scope yet valid records branch.
- Invalid/quarantine branch for source remediation.
- Monitoring/audit branch per policy.

However, **one message sent to two different sinks** must not be counted as two source messages. Distinguish:

- **Input decision count:** One primary reason per classified event.
- **Output delivery count:** Actual sends to each sink, which can exceed 1 and include retries.
- **Logical business effect:** Committed business effects after dedup/idempotency.

For instance, a HIGH event routed to both the payment processor and an alert system has **one ACCEPT_HIGH decision**, yet **two delivery targets**. If one target fails and retries, delivery attempts rise while input decision count stays fixed.

### Difference Between Filter and Reject

**FILTER_STATUS** in the fixture is a valid PENDING record excluded from PAID metrics; it is not bad data.

**FILTER_CURRENCY** is a valid EUR record outside the USD branch. It may feed an EUR branch or go to a side output for global reporting.

**INVALID_INPUT** fails schema/amount contracts. It requires investigation or quarantine.

Never lump all three into one dropped_total counter and claim the source lost malformed data. Conversely, never assume every dropped message is normal and discard reasons altogether.

### Controlling Reason Precedence

A record with both amount = abc and currency = EUR gets INVALID_INPUT because the example **validates before filtering**. If business requires checking currency before parsing amount, define a different policy, version it, and verify counts per reason when changing policies.

Precedence rules belong to the **processing contract**: counts and stats can shift when validation/filter order changes, even if Accepted row counts stay constant.

## 10. Event Time: Timestamp Extraction Can Be Stateless

Events carry eventTime. Parsing the timestamp, converting to Instant, and deriving a **window key** from eventTime are per-element transforms.

Example 5-minute fixed UTC windows:

\[
\mathrm{windowStart}(t)
=
\left\lfloor\frac{\mathrm{epochSecond}(t)}{300}\right\rfloor\times300.
\]

Events at 09:00:00 and 09:04:59 belong to **[09:00,09:05)**; an event at 09:05:00 belongs to **[09:05,09:10)**.

Java 17:

~~~java
import java.time.Instant;

static Instant windowStartUtc(Instant eventTime) {
    long startEpochSeconds = Math.multiplyExact(
        Math.floorDiv(eventTime.getEpochSecond(), 300L),
        300L
    );
    return Instant.ofEpochSecond(startEpochSeconds);
}
~~~

**Math.floorDiv** preserves floor semantics even for negative epochSeconds (before 1970), and **Math.multiplyExact** catches overflow; choosing epoch-based fixed windows is a specific time contract. For local calendar-day windows, use ZoneId and proper daylight-saving rules rather than dividing epochSeconds by 86,400 across time zones.

### Assigning a Window Key Differs from Window Aggregation

Mapping an event to:

~~~text
(eventId=E01, productId=A, windowStart=09:00)
~~~

can be stateless since it uses only the current event.

Yet:

~~~text
windowTotals[(productId=A, windowStart=09:00)] += amount
~~~

is **stateful**, because it must remember the sum across processed events. Closing the window further depends on watermarks, allowed lateness, retention, late corrections, and publish policies.

### Event Time and Processing Time Differ

An event occurring at 09:04 may arrive at 09:12. Under event-time windowing, it still belongs to 09:00–09:05. Calling Instant.now() inside map moves it to the current interval and shifts groups on replay.

Watermarks are **unnecessary** to extract eventTime per event; they are progress markers in windowing runtimes. Supporting late data lives in downstream stateful operators, never in the map function itself.

## 11. Clearly Separating Stateless and Stateful Stages

A real pipeline combines both operator kinds:

~~~mermaid
flowchart LR
    A["Source events"] --> B["Stateless: decode + normalize"]
    B --> C["Stateless: validate + route"]
    C --> D["Stateful: dedup eventId"]
    D --> E["Stateless: map business fields"]
    E --> F["Stateful: join/window aggregate"]
    F --> G["Sink: upsert/revision"]
~~~

This keeps responsibilities clear:

- **Stateless stage:** Re-runnable per event, easy to unit test, straightforward to distribute and scale horizontally.
- **Stateful dedup:** Must retain seen identities over the replay/TTL horizon.
- **Stateful join:** May store or query versions of counterparts and pending events.
- **Stateful aggregate:** Holds sums/counts or window states.
- **Sink:** Needs idempotency/transactions or upserts to handle retries.

### Never Substitute productId for eventId in Dedup

In the fixture, many payments share a product or order; grouping/routing by product does not prove duplicates. Dedup must rely on source-guaranteed logical event identity.

Similarly, a stateless transform can build the key:

~~~text
(source, eventId)
~~~

yet **checking whether that key was already seen** still requires state or an external unique index.

### Stateful Downstream Can Revise Results on Late Data

If a window aggregate emitted 100.00 and later a valid payment arrives for the same event-time window, adjust it per revision policy. The stateless mapper emits the same canonical record; it does not decide whether the window is final or editable.

## 12. Batch Java Stream API Is Not a Streaming Engine

Java's **Stream API** works over Collections, arrays, or generators; lazy intermediate operations run only upon a terminal operation. It is a pipeline-processing tool inside a JVM.

A production **streaming engine** also handles:

- Connecting continuous sources like brokers/CDC.
- Tracking partitions, cursors, source offsets, and consumer ownership.
- Serialization/deserialization and schema evolution.
- Keyed state, state stores, and checkpoints.
- Event-time windows, watermarks, and allowed lateness.
- Load regulation, backpressure, batching, and retries.
- Crash recovery, rebalancing, and failover.
- Sink semantics and commit protocols.

Thus:

~~~java
List<Decision> decisions =
    rawEvents.stream().map(StatelessEventTransformDemo::decide).toList();
~~~

is a reasonable simulation for **finite sets**. It does not turn a List into a Kafka topic, add automatic watermarks, or persist progress across restarts.

### Lazy Evaluation and Side Effects

In Java Streams, intermediate operations like map/filter are lazy and do not execute without a terminal operation. Embedding DB writes or emails inside map/peek yields unpredictable behavior when pipelines change or parallelize.

**Proper pattern:** Transform data into immutable Decision/command values describing intended effects, and hand them to a sink layer with explicit write and retry logic. Separate **defining outcomes** from **executing side effects**.

### Collectors Are Accumulating Operations

Collectors.groupingBy, counting, and reducing in the demo **build intermediate state** to compute summary tables. They belong to batch verification, not proof that pure map/filter chains are stateful. An individual function can be stateless even when its surrounding driver uses stateful collectors.

## 13. Distributed Systems: Stateless Scales Easily, Not Without Constraints

When no cross-event history is needed, processors can run map/filter independently across partitions:

~~~mermaid
flowchart TB
    S["Source partitions"] --> W1["Worker 1: same pure transform"]
    S --> W2["Worker 2: same pure transform"]
    S --> W3["Worker 3: same pure transform"]
    W1 --> O["Outputs / sinks"]
    W2 --> O
    W3 --> O
~~~

Requirements remain:

1. **Same ruleVersion/schemaVersion:** If worker 1 uses threshold 100 and worker 2 uses 200, outputs diverge even though both functions are stateless.
2. **Thread safety:** Never share unsafe formatters or mutable caches across threads.
3. **Order semantics:** Workers can finish events out of source order even when each function is independent.
4. **Stable routing keys:** If downstream aggregates by productId, contributions must merge cleanly after shuffling.
5. **Idempotent outputs:** Messages may be reprocessed on worker crashes or rebalances.
6. **Bounded queues/buffers:** Having no business state does not mean the runtime uses zero RAM for in-flight records.
7. **Config consistency:** During rollouts, plan transitions or manifests specifying which version governs which events.

### Completion Order Differs from Receipt Order

Suppose E01 takes 20 ms to parse and E02 takes 2 ms. Under parallel execution, E02 can finish before E01. Each event's output remains valid, yet if the sink or business requires ordering, add **explicit ordering guarantees**.

Sequence concatenation, first/last, or order-sensitive state updates are never guaranteed by free-running stateless map workers alone.

### Keyed Repartitioning

Computing productId from an event can be stateless; shipping same-productId events to one keyed operator triggers a **network shuffle** and potential hot keys. Account for throughput, key distribution, and downstream stateful load; never call an entire pipeline stateless just because stage one is map.

## 14. Replay, Checkpoints, and Sinks: The Runtime Still Has State

When a worker crashes, the source may redeliver unacknowledged messages. decide still returns the same output for the same event, yet an unconditional append sink can double business totals.

Scenario:

~~~text
E02 at source position 101
  -> decide(E02) = ACCEPT STANDARD 40.00
  -> append 40.00 at sink
  -> crash before acknowledging position 101
  -> replay E02
  -> decide(E02) = ACCEPT STANDARD 40.00 again
  -> append 40.00 again
~~~

Both decide runs are **accurate and stateless**, yet the sink total breaks without idempotency or dedup.

### Handling Strategies

| Strategy | Effect | Boundary to Watch |
| --- | --- | --- |
| Dedup by eventId | Blocks logical reprocessing | Must maintain state/TTL/namespace properly |
| Unique constraint at sink | One logical key has one active record | Handle conflicting payloads and migrations |
| Upsert by eventId + version | Replays overwrite with same result | Unsuited for append-only side effects |
| Transactional output | Ties outputs to progress if platform supports | Confirm sink actually participates |
| Outbox/inbox | Records business effect and outbox mark in DB transaction | Delivery attempts may still repeat |
| Atomic batch replacement | Re-running same snapshot avoids accumulation | Needs publish gate and revisions |

**Operator statelessness does not eliminate the engine's need for checkpoints.** The source still tracks which partitions, offsets, or cursors finished safely. Downstream may hold keyed state, windows, and join history. The sink still needs durable commit tracking.

### Ack and Actual Persisted State

Acking the source before sink commit risks losing effects on crash. Committing the sink before acking risks replays; idempotency is required. Sound design specifies ordering, transaction scope, and retry state—never inferred from the word "map" or "stateless."

**Exactly-once effect** is a property of the end-to-end path from source through state to sink within a defined scope, never an intrinsic trait of a stateless transform function.
## 15. Data Errors: Classify Properly Before Retry or Quarantine

A stateless transform can fail due to invalid inputs or failing external dependencies. Crucially, **separate errors unfixable by retrying from transient system errors recoverable via retry**.

| Scenario | Error Type | Recommended Action |
| --- | --- | --- |
| amount = abc | Malformed schema | INVALID_INPUT, quarantine with reason |
| amount = 0 when policy requires > 0 | Business contract violation | INVALID_INPUT or explicit business rejection |
| eventTime bad ISO format | Parse error | Record row/event identity for remediation |
| currency EUR outside USD branch | Valid out-of-scope record | FILTER_CURRENCY/separate route, never error-quarantine |
| status PENDING | Outside PAID metric | FILTER_STATUS, never count as lost data |
| Missing eventId | Cannot logically identify | INVALID_INPUT and trace source position |
| Broker unreachable | Infrastructure error | Retry/reconnect with backoff |
| Sink timeout | Unknown whether effect committed | Query idempotency key or retry safely |
| Config rule failed to load | Deployment dependency error | Never fall back to arbitrary rules |
| Unsupported new JSON/schema | Possible schema evolution | Side output/blocked; deploy versioned parser |

In the Java demo, decide maps parse errors to Dropped(INVALID_INPUT). This **separates data decisions from infrastructure failures**: the code does not swallow arbitrary RuntimeExceptions as if everything were bad input.

### Never Retry a Poison Message Infinitely

A record with amount = abc will not become a valid number after 1,000 retries with the same parser and input. Define quarantine/dead-letter policies recording:

~~~text
source name + partition/offset or file/row
eventId (if readable)
schemaVersion / ruleVersion
reasonCode
receivedAt or attempt metadata
raw payload reference with controlled access
~~~

When quarantine writes are mandatory, never ack the source before the **reject/quarantine decision** is durably saved. If the quarantine sink fails, marking the input processed destroys evidence.

### Do Not Expose Sensitive Data in Error Messages

Messages can carry customer IDs or PII. In logs/metrics, record reasonCode, policy-compliant eventId, and traceId; keep full payloads in encrypted, access-controlled storage with explicit retention. Never put raw payloads into metric labels.

## 16. Backpressure: Zero Business State Still Needs Queues

A common fallacy: "map/filter holds no state, so the stream runs forever with zero memory." In reality, systems allocate:

- Broker/network receive buffers.
- Unparsed input batches.
- Worker CPU queues.
- Sink-write buffers.
- In-flight requests, retries, and progress trackers.
- Temporary canonical objects.

If source rate \(\lambda\) exceeds end-of-pipeline capacity \(\mu\), backlog grows roughly as:

\[
\frac{dQ}{dt}=\lambda-\mu,\quad\text{when }\lambda>\mu.
\]

Suppose a source sends **15,000 events/s** while the sink commits **12,000 events/s**. Without throttling, backlog rises **3,000 events/s**. After 60 seconds:

\[
Q(60)\approx 3{,}000\times60=180{,}000\ \text{events}.
\]

At **1 KiB raw** per message on average, raw payloads alone hit ~**175.8 MiB**, excluding object overhead, queue nodes, decoders, and copies. This is an **illustrative estimate**, not a fixed memory limit.

### Regulation Measures

- **Bounded queues:** Cap pending event counts/bytes with full-queue policies.
- **Upstream backpressure:** Pause/slow reading when downstream lags, if supported.
- **Bounded concurrency:** Cap worker threads and concurrent sink writes.
- **Measured batching:** Group writes by row/byte/time to cut overhead without oversized transactions.
- **Rate limiting:** Respect quotas on reference APIs and sinks.
- **Retry with backoff:** Prevent retry storms during outages.
- **Contracted load shedding:** Drop data only under explicit policy; payments cannot silently drop for throughput.

**Backpressure is not a stateful per-event transformation.** It is an operational mechanism regulating pace and in-flight work. Decisions returned by map must stay invariant as processing speeds vary.

### Results Can Be Accurate Yet Still Miss SLAs

A pipeline transforming every event accurately yet lagging 15 minutes behind the source still fails real-time reporting. Monitor end-of-pipe throughput, source-to-sink lag, queue depth, p95/p99 latency, sink errors, and recovery times—not just decide call counts.

## 17. Property Testing for Stateless Transformations

Beyond fixed fixtures, verify properties matching stateless semantics.

### 17.1. Same Input, Same Rule, Same Result

For event E01:

\[
f(E01,c_v)=f(E01,c_v).
\]

Across two runs with identical data and configuration, Accepted(HIGH, 120.00) must match. If results differ, hunt hidden dependencies: clocks, randomness, locales, external lookups, or mutable configs.

**Never read this formula as proving the sink wrote once.** Calling the function twice produces **two identical outputs**; deduplicating effects belongs to another layer.

### 17.2. Per-Event Results Are Independent of Receipt Order

For truly independent functions, reordering inputs may change **output order**, yet the **multiset of Decisions** must match under the same config version.

For instance, raw = [E01, E02, E03] and raw = [E03, E01, E02] yield identical Decisions by key/value despite differing list positions. This is a strong regression test when moving from serial to parallel workers.

**Never compare with a Set if fixtures include replays**, as a Set collapses duplicates and hides bugs. Compare multisets or Maps of decision fingerprints to multiplicities.

### 17.3. Cardinality of map, filter, and flatMap

| Type | Correct Invariant | Example |
| --- | --- | --- |
| One-to-one map | One Decision per input | 11 raw → 11 Decisions |
| filter | Accepted + Dropped = classified inputs | 7 accepted + 4 dropped = 11 |
| flatMap | Output = sum of children per input | One 2-line order → 2 LineEvents |
| Multi-sink routing fan-out | Total deliveries can exceed inputs | One HIGH sent to payment + alert |
| Dedicated dedup | Logical uniques can be fewer than deliveries | Replayed E02 appears twice |

Never enforce "raw = accepted + invalid" when valid filtered branches, duplicates, and other routes exist.

### 17.4. Composition and Versioning

Given two stateless transforms \(f\) and \(g\), composition \(g(f(e))\) can also be stateless, provided neither hides cross-event state. Yet **swapping order** from \(g(f(e))\) to \(f(g(e))\) is usually invalid because types and semantics differ.

A small change such as filtering before validation shifts primary drop reasons. Pin ruleVersion and run regression tests whenever pipeline topology changes.

### 17.5. Idempotent Transform Does Not Mean Stateless Transform

Normalization like trim can be **idempotent**:

\[
trim(trim(s))=trim(s).
\]

Yet many normal map functions are not idempotent. For instance, adding 10 to amount on every call yields \(f(f(x))\ne f(x)\), even though each call sees only the current input. Never demand that every stateless function be idempotent in the sense \(f(f(x))=f(x)\).

In streaming, replay requires **the same logical event to produce equivalent output**, while sinks/dedup ensure **final effects** do not multiply.

## 18. Comprehensive Test Matrix for Fixtures and Error Scenarios

| Test | Input / Condition | Expected Result |
| --- | --- | --- |
| HIGH at threshold | amount=100.00, PAID, USD | HIGH |
| STANDARD near threshold | amount=99.99 | STANDARD |
| Minimal valid amount | amount=0.01 | STANDARD |
| Zero amount | amount=0.00 | INVALID_INPUT |
| Negative amount | amount=-1.00 | INVALID_INPUT per example contract |
| Extra significant decimals | 75.505 | INVALID_INPUT, no silent rounding |
| Non-numeric amount | abc | INVALID_INPUT |
| Status PENDING | Valid data | FILTER_STATUS |
| Currency EUR | Status PAID, valid amount | FILTER_CURRENCY |
| Lowercase currency | usd | USD after normalize if contract permits |
| Missing eventId | null or whitespace only | INVALID_INPUT |
| Malformed timestamp | Unparseable Instant string | INVALID_INPUT |
| E02 exact redelivery | Two messages | Two STANDARD Decisions, no auto-dedup |
| Same eventId, different payload | Two differing messages | Stateless map emits two Decisions; dedup layer must flag conflict |
| Permuted input order | Same event multiset | Same Decision multiset |
| Parallel execution | Same input/rule | Equivalent per-Decision values; output order per contract |
| Changed rule threshold | 100.00 → 200.00 | Output reflects recorded ruleVersion |
| flatMap two-line order | L01, L02 | Two child events with stable identities |
| flatMap empty list | No lines | Zero child events, input decision still tracked if audited |
| Worker crash before ack | Reprocessed event | Function yields same Decision, sink protects effect |
| Transient sink error | Timeout | Retry/backoff, never assign INVALID_INPUT |
| Quarantine sink error | Failed to persist rejected decision | Do not ack as processed if reject logging is mandatory |
| Out-of-order EventTime | 09:04 arrives after 09:06 | windowStart from eventTime unchanged |
| Window aggregate | Multiple events sharing key | Requires downstream state; map alone isn't enough |
| Backpressure | Sink slower than source | Bounded buffers, monitored lag |
| Partition/rebalance | Event moves workers | Same decision per ruleVersion |
| Machine locale change | Run on different node | Stable parsing/canonicalization |
| Null input | Null RawEvent | Contract-defined error/handling, never mask system bugs |
| Output schema evolution | New field added | Clear version mapping and consumer compatibility |

### Arithmetic Invariants

Across the 11 classified messages:

\[
11=7\ \mathrm{Accepted}+4\ \mathrm{Dropped}.
\]

\[
7=3\ \mathrm{HIGH}+4\ \mathrm{STANDARD}.
\]

\[
4=1\ \mathrm{FILTER\_STATUS}
+1\ \mathrm{FILTER\_CURRENCY}
+2\ \mathrm{INVALID\_INPUT}.
\]

Accepted branch amount sum **by delivery count**:

\[
430{,}00+165{,}75=595{,}75\ \mathrm{USD}.
\]

After true downstream dedup of E02:

\[
595{,}75-40{,}00=555{,}75\ \mathrm{USD}.
\]

These are **two distinct metrics**: sum over stateless-accepted deliveries vs. sum over unique logical events. Name metrics clearly to avoid publishing 595.75 as actual revenue.

### Verifying with Full Batch vs. Mini-Batches

Split the same 11 rows into segments [1–3], [4–7], [8–11], and run decide independently per segment. Concatenate Decisions and compare against mapping all 11 rows at once.

With ruleVersion and inputs unchanged, Decision values must match. Yet if you keep an eventId Set **scoped only inside each mini-batch**, E02 across two segments still gets counted twice: proving you **cannot** implement cross-stream dedup inside a local stateless function.

## 19. Progressive Practice Exercises

### Exercise 1 — Classify Stateless vs. Stateful

Label each operation as stateless or stateful: parse Instant, filter PAID, compute tier, dedup eventId, compute windowStart, sum per product/window, select latest version, flatMap inline order lines.

**Pass when:** You can explain why computing windowStart is stateless while summing the window requires state.

### Exercise 2 — Run the Java 17 Demo

Run StatelessEventTransformDemo with the 11 fixture rows. Add E11=PAID, 99.99 USD and E12=PAID, 100.00 USD. Check results on both sides of the threshold.

**Pass when:** Reconciles raw = accepted + dropped with deterministic reason classification and no unapproved monetary rounding.

### Exercise 3 — Implement One-to-Many flatMap

Create OrderPlaced with 3 order lines; flatMap into LineEvents with stable parentEventId + lineId. Replay the same OrderPlaced.

**Pass when:** Child counts match, and you explain why replay re-emits child events and where idempotency applies.

### Exercise 4 — Permute Order and Run in Parallel

Shuffle an event set and run map/filter both sequentially and via parallelStream. Compare multisets rather than assuming fixed list order when reordering is allowed.

**Pass when:** Identical inputs and ruleVersion yield equivalent Decisions without any shared mutable Map inside map.

### Exercise 5 — Compute Window Keys Without Aggregating

Write windowStartUtc for fixed 5-minute windows. Feed two events with eventTime 09:04:59 and 09:05:00, both having processingTime 09:10.

**Pass when:** First maps to window 09:00, second to 09:05, without confusing processing time for event time.

### Exercise 6 — Add the Required Stateful Layer

After stateless decide, add a dedup layer by eventId over a finite batch using Java Collections. Reconcile 595.75 pre-dedup and 555.75 post-dedup, flagging conflicts on same eventId with differing payloads.

**Pass when:** Both layers are separated semantically, without putting cross-event Sets inside decide.

### Exercise 7 — Simulate Crash and Idempotent Sink

Suppose E02 writes to the sink yet the worker crashes before acking the source. Reprocess the event, design a payment idempotency key, and persist via upsert or unique constraint.

**Pass when:** Two attempts produce one logical effect; attempt counters remain separate from unique payment counts.

### Exercise 8 — Backpressure and Fault Injection

Source 15,000 events/s, sink 12,000 events/s. Compute backlog after 60 seconds, propose bounded queues and concurrency limits, then inject sink timeouts or quarantine failures.

**Pass when:** You explain why stateless mappers don't solve memory/lag on their own and when advancing source offsets is safe.

## 20. Pre-Deployment Checklist for Stateless Transformations

- [ ] Identified exact per-event operations suitable for independent processing.
- [ ] Distinguished stateless from pure, deterministic, and idempotent.
- [ ] Contracted schemas for ID, status, currency, amount, and eventTime.
- [ ] Normalized types, units, timezones, decimals, and casing per contract.
- [ ] Never hid mutable cross-event state inside map/filter while calling it stateless.
- [ ] Never used wall-clock time or unversioned mutable config for replayable business outputs.
- [ ] Returned explicit Decisions/commands instead of writing sinks inside callbacks.
- [ ] Classified accepted, filtered, and invalid records with clear reason precedence.
- [ ] Provided quarantine/error paths for invalid inputs, never dropping silently.
- [ ] Verified flatMap cardinality and stable child identities across retries.
- [ ] Recognized key/windowStart mapping differs from keyed/window aggregation.
- [ ] Distinguished finite Java Stream API from broker/checkpoint streaming runtimes.
- [ ] Delegated dedup, joins, counts, sums, and latest state to proper stateful layers.
- [ ] Never treated replays as unique events just because map emits identical outputs.
- [ ] Paired sinks and source progress with retry/ack/idempotency strategies.
- [ ] Defined ordering and partitioning rules across multiple workers.
- [ ] Synchronized schemaVersion/ruleVersion across workers during rollouts.
- [ ] Configured bounded buffers, rate limits, backpressure, and latency metrics.
- [ ] Tested determinism, input permutation, and Decision multiset equivalence.
- [ ] Tested invalid inputs, retries, DLQ failures, late events, and sink timeouts.
- [ ] Reconciled input deliveries, logical unique events, and committed effects separately.
- [ ] Never claimed end-to-end exactly-once solely from stateless transform functions.

**Core takeaway:** Stateless transformations convert each event based strictly on **its own content and pinned rules**. They excel at normalization, map, filter, flatMap, routing, and time-key derivation, keeping DATA_PROCESSING pipelines easy to test, reproduce, and scale horizontally. Yet **stateless operators do not mean a stateless system**: dedup, joins, grouping, windows, checkpoints, sources, and sinks still need progress contracts, backpressure, idempotency, and recovery. Sound engineering separates layer responsibilities clearly, preserves data, and verifies results even under late, out-of-order, or replayed streams.
