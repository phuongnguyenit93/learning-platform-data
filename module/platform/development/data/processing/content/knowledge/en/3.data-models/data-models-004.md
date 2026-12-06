# Distinguishing Change Events from Current State

> **Chapter:** Data Models  
> **Module:** DATA_PROCESSING  
> **Objective:** Distinguish data representing **a change that happened** from data representing **the current value**; choose the right input model for normalization, filtering, transformation, join, and aggregation pipelines with Java Collections/Stream API; materialize state from events and handle duplicates, out-of-order arrivals, late events, deletes, and replays across batch, streaming, and distributed systems.

An order can go through multiple steps: created, paid, cancelled, refunded. An event stream tells **what happened over time**; a state table shows **what status the order is currently in** at an observation point. Both forms are useful, yet confusing them easily causes double-counting, wrong revenue calculations, or lost change history.

For example, a system receives two messages:

- 09:00: Order O-01 is created, amount 120.000 VND.
- 09:05: Order O-01 is paid, amount 120.000 VND.

Those are **two events** but only **one order**. Summing the amounts of every event yields 240.000 VND — wrong if the goal is the value of currently paid orders. Looking at the order state table, O-01 has status PAID and amount 120.000 VND. If you want to analyze elapsed time from creation to payment, the final state table alone is usually insufficient; you need event history or equivalent historical data.

## 1. Two Models Answering Two Different Questions

### 1.1. Change Events

A change event is a record of **a change or business occurrence** in the system. In many designs, records are treated as immutable: if a business modification occurs, a new event is appended rather than overwriting the previous event.

Example:

| eventId | orderId | version | eventTime (UTC) | change | Post-change status |
| --- | --- | ---: | --- | --- | --- |
| E-01 | O-01 | 1 | 09:00 | OrderCreated | CREATED |
| E-02 | O-01 | 2 | 09:05 | OrderPaid | PAID |
| E-03 | O-02 | 1 | 09:06 | OrderCreated | CREATED |
| E-04 | O-02 | 2 | 09:10 | OrderCancelled | CANCELLED |

Common properties:

- **Has an event identity**, e.g. `eventId`, to help detect redeliveries.
- **Has an entity identifier**, e.g. `orderId`, indicating which object the record affects.
- **Has change semantics**: event name, operation type, before/after data, or delta; read the **payload contract** to know exactly.
- **Has time and order context**: event time, recorded time, sequence/version, or offset depending on the system.
- **One entity has many events**; event count does not equal entity count.
- **Can arrive duplicated or out of business order** across queues, retries, or multiple partitions.

Not every event carries full state. An event like "increase quantity by 2" carries a **delta**, whereas "new quantity equals 8" carries a **post-change value**. These two forms require different application rules.

### 1.2. Current State

Current state is the **latest confirmed view as of a specific scope/cutoff** for each entity. A simple state table might look like:

| orderId | latest version | status | total |
| --- | ---: | --- | ---: |
| O-01 | 2 | PAID | 120.000 |
| O-02 | 2 | CANCELLED | 80.000 |

Each `orderId` has **one active row** (or no row if deleted) after merging changes per rules. A row can be updated via an upsert operation rather than appending a new row.

State answers "what is order O-01's status right now?", "how many orders are currently paid successfully?", "what is current inventory?". It **does not by itself tell** how many transitions a state went through or when each transition occurred.

**Note:** "Current" depends on the **observation point**. A snapshot taken at 09:07 may show O-02 as CREATED; a snapshot at 09:12 may show O-02 as CANCELLED. The two results do not contradict if their timestamps differ.

### 1.3. Quick Comparison

| Criterion | Change events | Current state |
| --- | --- | --- |
| Primary question | What happened, when, in what order? | What value does each entity currently hold? |
| Data model | Multiple records per entity | One latest record per entity/key |
| Write pattern | Usually append; add corrective events | Upsert/replace or delete |
| Typical keys | `eventId`, `entityId`, `version` | `entityId`, current `version` |
| Used for | Audit, replay, changes over time, update signals | Lookups, joining latest info, status counts |
| Duplicates | An event may be replayed | Proper key/version upsert avoids extra state rows |
| Late data | Must evaluate ordering and history | Must not overwrite a newer version with an older one |
| Recovery | Replay from a sufficient log | Restore snapshot and apply subsequent updates |
| Limitations | Data can grow very large, needs retention | Hard to reconstruct history if only latest state is kept |

## 2. Clearly Defining What a "Change" Message Means

Seeing an `after` field or `operation = UPDATE` is not enough to determine the algorithm. Distinguish these forms:

| Form | Example | Application rule |
| --- | --- | --- |
| **Business event** | OrderPaid, OrderCancelled | Interpret per business logic; may need to check prior state |
| **Full after-image** | `orderId=O-01, version=2, status=PAID, total=120000` | Can replace old projection when version is newer |
| **Partial patch** | `orderId=O-01, version=2, status=PAID` | Only update present fields; do not treat absent fields as null |
| **Delta** | `product=SP1, quantityDelta=-2` | Apply transformation to prior state; requires idempotency and exact order |
| **CDC before/after** | `before.status=CREATED, after.status=PAID` | Can update projection and adjust aggregates using old/new values |
| **Tombstone / delete** | `orderId=O-01, operation=DELETE, version=3` | Delete or mark deleted; retain version info to prevent resurrecting old data |

**CDC (Change Data Capture)** typically captures changes from a source database, recording INSERT/UPDATE/DELETE with before/after images depending on tool and configuration. It reflects storage operations; one table UPDATE is not necessarily an independent business event. Conversely, a business event "OrderPaid" has domain meaning even if the underlying storage action spans multiple SQL statements.

**Event sourcing** is a design pattern where events serve as the source of truth to reconstruct state according to business rules. Having a CDC stream does not mean an application uses event sourcing; nor does it guarantee all business events or prior versions are retained long enough to replay.

### Example Full After-Image Event

~~~json
{
  "eventId": "E-02",
  "orderId": "O-01",
  "version": 2,
  "eventTime": "2026-11-29T09:05:00Z",
  "type": "OrderPaid",
  "after": {
    "status": "PAID",
    "total": "120000"
  }
}
~~~

The contract in this example specifies that `after` always contains the **complete set of fields needed to build the current projection**: `status` and `total`. If the payload were only a patch, selecting the message with the highest version would **not suffice** to build the state because other fields could be missing.

## 3. From Change History to State: Materialization

**Materialization** transforms an event stream into a state table for fast lookup or calculation. Conceptually:

~~~mermaid
flowchart LR
    A["Append-only change stream"] --> B["Normalize and validate contract"]
    B --> C["Deduplicate eventId"]
    C --> D["Determine order/version per entityId"]
    D --> E["Apply change to state"]
    E --> F["State table by orderId"]
    E --> G["Update aggregates / projections"]
    B --> H["Error / quarantined events"]
    E --> I["Checkpoint and monitoring"]
~~~

Conceptually, for an order's event sequence:

\[
S_{n} = apply(S_{n-1}, e_n)
\]

Here \(S_n\) is the state after the \(n\)-th change and \(apply\) depends on the event kind. With full after-images, you can pick the latest projection by version. With deltas, you generally must apply **every valid change in exact order** to obtain the right state.

### Core Processing Rules

1. **Validate `eventId` and `entityId`.** If identity is missing, never guess which record is a redelivery.
2. **Validate schema.** Schema version, data types, units, currency, and required fields must be explicit.
3. **Deduplicate.** If an `eventId` reappears with an identical payload, ignore the redelivery; if the same `eventId` has conflicting content, flag a data error.
4. **Pick a reliable per-entity ordering.** Use a monotonically increasing source-controlled version or a log sequence with suitable guarantees. `eventTime` alone does not always establish business ordering.
5. **Apply payload semantics accurately.** Full after-images replace state; partial patches preserve omitted fields; deltas mutate state; deletes remove or mark deleted.
6. **Emit state and derived metrics.** Support rollback/correction if a different aggregate was previously published.
7. **Persist state and progress consistently.** After a crash, replay must neither double-apply nor drop confirmed changes.

## 4. Java 17 Example: Materializing Current State from After-Images

Assume each `OrderChange` carries the **complete projection** of an order after the change: `status` and `total`. Each `orderId` has a monotonically increasing `version` and no two distinct valid payloads share the same version. Under this contract, current state can be obtained by selecting the highest version regardless of message arrival order.

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.*;
import java.util.function.Function;
import java.util.stream.Collectors;

public class CurrentOrderStateDemo {
    enum Status { CREATED, PAID, CANCELLED }

    record OrderChange(
            String eventId,
            String orderId,
            long version,
            Instant eventTime,
            Status afterStatus,
            BigDecimal total) {

        OrderChange {
            Objects.requireNonNull(eventId);
            Objects.requireNonNull(orderId);
            Objects.requireNonNull(eventTime);
            Objects.requireNonNull(afterStatus);
            Objects.requireNonNull(total);
            if (eventId.isBlank() || orderId.isBlank()
                    || version < 1 || total.signum() < 0) {
                throw new IllegalArgumentException("Invalid change");
            }
        }
    }

    static Map<String, OrderChange> materialize(
            List<OrderChange> changes) {

        // Step 1: redelivery with same eventId and same payload counts once.
        // Same eventId with different payload is a conflict.
        Map<String, OrderChange> unique = changes.stream()
            .collect(Collectors.toMap(
                OrderChange::eventId,
                Function.identity(),
                (a, b) -> {
                    if (!a.equals(b)) {
                        throw new IllegalStateException(
                            "Conflicting eventId: " + a.eventId()
                        );
                    }
                    return a;
                },
                LinkedHashMap::new
            ));

        // Step 2: full after-image, pick latest version per order.
        // Two distinct events with same order/version violate the contract.
        return unique.values().stream()
            .collect(Collectors.toMap(
                OrderChange::orderId,
                Function.identity(),
                (a, b) -> {
                    if (a.version() == b.version()) {
                        throw new IllegalStateException(
                            "Conflicting order/version: "
                                + a.orderId() + "/" + a.version()
                        );
                    }
                    return a.version() > b.version() ? a : b;
                },
                TreeMap::new
            ));
    }

    public static void main(String[] args) {
        List<OrderChange> changes = List.of(
            new OrderChange("E1", "O1", 1,
                Instant.parse("2026-11-29T09:00:00Z"),
                Status.CREATED, new BigDecimal("120.00")),
            new OrderChange("E4", "O2", 2,
                Instant.parse("2026-11-29T09:10:00Z"),
                Status.CANCELLED, new BigDecimal("80.00")),
            new OrderChange("E2", "O1", 2,
                Instant.parse("2026-11-29T09:05:00Z"),
                Status.PAID, new BigDecimal("120.00")),
            new OrderChange("E3", "O2", 1,
                Instant.parse("2026-11-29T09:06:00Z"),
                Status.CREATED, new BigDecimal("80.00")),
            new OrderChange("E5", "O3", 1,
                Instant.parse("2026-11-29T09:08:00Z"),
                Status.PAID, new BigDecimal("30.00")),
            // Queue redelivers E2: same eventId, identical full payload.
            new OrderChange("E2", "O1", 2,
                Instant.parse("2026-11-29T09:05:00Z"),
                Status.PAID, new BigDecimal("120.00"))
        );

        Map<String, OrderChange> current = materialize(changes);

        // Total value of orders currently in PAID status;
        // not yet a complete accounting revenue model.
        BigDecimal currentlyPaidTotal = current.values().stream()
            .filter(order -> order.afterStatus() == Status.PAID)
            .map(OrderChange::total)
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        long rawPaidChangeCount = changes.stream()
            .filter(e -> e.afterStatus() == Status.PAID)
            .count();

        System.out.println("Current orders = " + current.size());
        System.out.println("Raw PAID changes = " + rawPaidChangeCount);
        System.out.println("Paid current total = " + currentlyPaidTotal);
    }
}
~~~

Output:

~~~text
Current orders = 3
Raw PAID changes = 3
Paid current total = 150.00
~~~

**Explanation:** O2 version 2 arrived before version 1, yet the final status remains CANCELLED. E2 arrived twice; the duplicate does not create a second order. `Raw PAID changes` equals 3 because E2 appears twice and E5 once, whereas the PAID value from **each order's current state** is only 120.00 + 30.00 = 150.00.

The example handles **full after-images with reliable versions** over a finite list. It does not infer missing versions; if the latest message is lost, state may remain stale even though the function returns a valid result. Nor can it build projections with missing fields if events are partial patches or deltas.

### Notes When Using Java Collections and the Stream API

- **`Collectors.toMap`** invokes a merge function on duplicate keys. Specify clear policies for duplicate `eventId` with differing payloads, and for same `orderId`/different versions.
- **`TreeMap`** in the example merely orders output by `orderId` for printing/testing; key sort order is not event chronological order.
- **Stream API** provides map, filter, groupingBy, and reducing over finite collections; by itself it does not provide checkpoints, durable state, watermarks, or streaming delivery guarantees.
- **`BigDecimal`** preserves decimal values, yet applications still need currency/scale/rounding contracts for real money.
- **Total of currently PAID orders** is not identical to recognized accounting revenue in a ledger: refunds, status transitions, revenue recognition, or adjusting transactions may have separate rules. Use payment/refund events or a normalized ledger when accounting accuracy is required.

## 5. Why Can't You Just Pick the Highest Version for Deltas?

Suppose an item's initial inventory is 10. The system emits:

| Version | Delta | Meaning | Stock after applying |
| --- | ---: | --- | ---: |
| 1 | +5 | Restock 5 | 15 |
| 2 | -3 | Issue 3 | 12 |
| 3 | -2 | Issue 2 | 10 |

Taking **only version 3** and treating delta -2 as the final state is meaningless. You must start from a verified base snapshot and apply deltas in exact order, each exactly once:

\[
quantity_{\text{final}} = quantity_{\text{base}} + \sum_{v=1}^{3}\Delta_v
\]

With deltas:

- Missing versions cannot be skipped; if version 2 is still missing, the value after version 3 cannot be verified as correct.
- The same delta event must not be re-applied on retry; otherwise inventory is subtracted/added again.
- For **non-commutative** transformations—such as "set selling price to x", "apply 10% discount", and "round"—order matters even more than for addition.
- If version 3 arrives before version 2, buffer/wait for the missing event, request recovery from the source, or read a newer snapshot. Never blindly apply version 3 onto current state unless rules allow it.
- To compute state at version 3, you can use **snapshot at version 2 + delta version 3**. Snapshots must record their version/cutoff, not just the quantity value.

This is the fundamental difference between **full state replacement** and **state transition**.

## 6. A State Change Can Alter Published Aggregates

Suppose a dashboard displays the total value of orders **currently PAID**. When O1 transitions from CREATED to PAID, the total adds 120. When another order transitions from PAID to CANCELLED, the total must subtract that order's old value. Simply adding 120 every time a message with status PAID arrives can fail due to redeliveries or subsequent transitions.

Safe update formula by **old state → new state** for the currently-PAID order aggregate:

\[
\Delta A =
\begin{cases}
-amount_{old} & \text{if old.status=PAID}\\
0 & \text{otherwise}
\end{cases}
+
\begin{cases}
amount_{new} & \text{if new.status=PAID}\\
0 & \text{otherwise}
\end{cases}
\]

This approach is called **retraction + addition**: retracting the old effect and adding the new effect to the total. With other keys, such as totals by product, changing `productId` must also retract from the **old group** and add to the **new group**.

| Old state | New state | Adjustment to PAID order total |
| --- | --- | --- |
| Does not exist | PAID 120 | +120 |
| CREATED 120 | PAID 120 | +120 |
| PAID 120 | PAID 150 | -120 + 150 = +30 |
| PAID 120 | CANCELLED 120 | -120 |
| CANCELLED 120 | PAID 120 | +120 |
| PAID 120 | PAID 120 (duplicate event) | 0, duplicate ignored |
| PAID 120 | Deleted | -120 and process delete marker |

Here the policy "cancelled order → no longer counted in currently PAID total" is an **example definition**. Real financial systems may keep recognized revenue intact and emit refund/reversal entries. Do not substitute this formula for an accounting contract.

### Joins May Need Historical State

Suppose a transaction event is recorded at 09:00, the product changes category at 10:00, and the report by category is recomputed at 11:00. Joining with the **current category** table may assign the 09:00 transaction to the new category. If the requirement asks for "category at the time of transaction", you need a **temporal/as-of join** using validity intervals or an appropriate snapshot.

The question to settle: does the report describe "orders belonging to their *current* category" or "orders belonging to the category *when placed*"? Either can be valid under its own contract, but never choose implicitly.

## 7. Ordering, Time, and Late-Arriving Data

A change event can carry multiple timestamps:

| Field | Meaning | Used for |
| --- | --- | --- |
| `eventTime` / `occurredAt` | Business time of occurrence | Event-time windows, historical reporting |
| `recordedAt` | When source recorded it | Auditing recording latency |
| `ingestedAt` | When pipeline accepted it | Tracking transport, ingest lag |
| `processing time` | When worker processes it | Measuring processing latency, timeouts |
| `version`/`sequence` | Per-entity change order provided by source | Selecting/applying latest state |
| `offset`/`partition` | Position in partitioned log | Replay, checkpointing, progress tracking |

**Do not assume `eventTime` determines the "latest update".** Source clocks can drift, records can be logged late, `eventTime` values can collide, or retroactive corrections can occur. For state, a guaranteed per-entity `version`/`sequence` is typically more reliable. If the source lacks needed ordering, design a conflict resolution policy and document the limitations.

### Event-Time Windows Differ from Current State Tables

These two questions require two different calculations:

1. **"How many times did orders transition to PAID during [09:00, 10:00)?"** Count valid transition events occurring in the window, with deduplication and correction policies.
2. **"As of the end of 10:00, how many orders are PAID?"** Materialize state **at cutoff 10:00** and count PAID orders, accounting for creations, cancellations, and transitions before the cutoff.

Counting events in a window does not equal counting state at window end. One order could become PAID twice after being reopened; event count = 2, currently PAID orders = 1.

In streaming, a **watermark** is an estimate of event-time progress used to trigger/finalize windows per policy, not proof that all changes have arrived. If a late event alters past state, reports may need to emit revisions, perform upserts, or write to a separate correction stream.

## 8. Deleting Data: Deletion Is Not Merely "Row Not Seen"

When an order or customer is deleted at the source, downstream systems may need a **tombstone** — a keyed signal indicating the entity was deleted.

Example:

~~~json
{
  "eventId": "E-10",
  "orderId": "O-02",
  "version": 3,
  "operation": "DELETE",
  "eventTime": "2026-11-29T09:12:00Z"
}
~~~

If you immediately delete row O-02 without keeping version/cutoff metadata, a late-arriving UPDATE version 2 can **resurrect** the old row. Store a **deletion marker with version 3** long enough to block this, or rely on suitable ordering/compaction guarantees. Tombstone TTL must be sized for replay horizons and possible delays.

In compacted log systems, a **tombstone record** may also have a dedicated representation such as a null value for a key; exact meaning and retention must be read from the source system's contract. Never assume one delete representation across systems without verifying.

If personal data deletion policies apply, retaining historical events, snapshots, and recovery copies must also follow appropriate retention/erasure rules. Deleting only from the current state table is insufficient to remove traces across downstream stores.

## 9. Batch and Streaming: Different Ways to Build Projections

### 9.1. Batch: Rebuilding from a Finite Set of Changes

A batch job can:

1. Select an initial snapshot at a known version/cutoff.
2. Read change events in the corresponding scope, validate schemas, and filter invalid records.
3. Deduplicate by `eventId`, validate `version`/`sequence`, and apply each event type accurately.
4. Build current state or point-in-time state.
5. Join references with the right current/historical semantics, then group and aggregate.
6. Reconcile read, valid, duplicate, error, deleted counts, and output entity counts.
7. Write the new snapshot in a safely re-runnable manner.

**Results are reproducible** given identical inputs, initial snapshot, normalization rules, reference data, and cutoff. Rebuilding current state from only a partial event log without a base snapshot is usually insufficient.

### 9.2. Streaming: Continuously Updating Projections

Streaming typically maintains a **state store keyed by `entityId`**. Each new event updates state and can emit a change to an upsert-capable sink.

~~~mermaid
flowchart TB
    A["Source: CDC / business events"] --> B["Parse, schema validation"]
    B --> C["Dedup + version check"]
    C --> D["State store by entityId"]
    D --> E["State changelog"]
    E --> F["Upsert sink: current state"]
    E --> G["Update aggregates via old → new"]
    C --> H["Late/conflict/dead-letter"]
    D --> I["Checkpoint / snapshot"]
~~~

Pay special attention to:

- **At-least-once delivery:** An event can be replayed on retry. Deduplication/state versions and idempotent sinks prevent repeated effects.
- **Checkpoints:** State and read positions must recover consistently; if output was written before committing offsets, restarting must not apply the same effect twice.
- **Backpressure:** When the sink slows down, queues/state can grow. Bound buffers and throttle sources within system capacity.
- **Retention and TTL:** Keeping deduplication state too briefly allows old replays to re-apply. With full after-images, version checks can reject stale events; with deltas, you must also protect exactly-once application.
- **Late arrivals:** Policies must distinguish "an after-image older than current state" from "a missing delta in sequence".
- **Partitioning:** When per-`orderId` ordering is required, choose partition keys/ordering so updates to the same order are processed consistently; distributed systems do not provide global ordering by default.

### 9.3. Snapshot + Changelog

A snapshot at version \(v\) plus **changes after \(v\)** can reduce state reconstruction cost. However, the boundary between taking the snapshot and starting the changelog read must be **consistent**, so changes occurring right at the transition are neither missed nor double-applied.

A snapshot only holds **state at cutoff**. A changelog holds **changes after cutoff**. If historical state prior to cutoff or transition timestamps are needed, retain history/temporal tables or events long enough to meet requirements.

## 10. Deduplication, Replay, and Correctness Verification

Never conflate these three keys:

- **`eventId`:** unique identifier of a logical change message, used to deduplicate redeliveries.
- **`entityId`:** identifier of an entity undergoing multiple changes, used to materialize state.
- **`version`/`sequence`:** change order **within an entity or source with clear conventions**, used to block stale records, detect conflicts, or apply sequential deltas.

To verify a pipeline:

| Case | Expected with full after-image | Expected with delta |
| --- | --- | --- |
| Duplicate `eventId`, identical payload | No extra entity or aggregate change | Do not add/subtract a second time |
| Duplicate `eventId`, different payload | Report conflict | Report conflict |
| Version 3 arrives before version 2 | Do not overwrite version 3 with 2 | Wait/recover missing version or replay in order |
| Two differing payloads for same entity/version | Report data conflict | Report data conflict |
| Record missing schema field | Quarantine or apply schema/version rule | Quarantine; do not treat as delta 0 |
| DELETE newer than UPDATE | Preserve deleted state; do not resurrect | Apply delete per contract and guard version |
| Crash after sink write | Replay does not double effect | Replay does not re-apply delta |
| Old snapshot only, missing changelog | Result not sufficiently fresh; mark incomplete | Do not claim final state is accurate |

### Verification Exercise with Sample Data

Use the Java events in Section 4 as a **baseline dataset**. Invariants to verify:

- 6 input messages, 5 unique `eventId`s, 3 unique `orderId`s.
- Final state: O1 = PAID/v2, O2 = CANCELLED/v2, O3 = PAID/v1.
- Total value of orders in PAID status in the projection = 150.00.
- Changing receipt order of after-images (without altering `eventId`/payload) yields the exact same projection.
- Re-sending E2 does not increase the total; altering E2's payload while keeping `eventId` must be detected.
- Replacing O2 version 2 with a valid version 3 updates state to the new version.
- Adding a DELETE version 4 for O2 prevents a late UPDATE version 3 from making O2 reappear.

In production pipelines, reconciliation should include messages read, valid, duplicates, conflicts, quarantined, state inserts/updates/deletes, per-partition lag, event latency, and pending version gaps. **Total events do not have to equal total entities**; correctness lies in how each event impacts state under the contract.

## 11. Extended Practice in DATA_PROCESSING

### Exercise 1 — Model Identification

Given three sources: an `Orders` table holding only the latest row, a CDC log with UPDATE before/after images, and an `OrderPaid` business stream. For each source, specify keys, ordering, state-reconstruction capability, historical analysis capability, and join policy. Give an example question that cannot be answered from the current state table.

**Passing criteria:** Distinguishes "current row", "DB update operation", and "business event", without collapsing all three into one kind.

### Exercise 2 — Implementing a Materializer

Extend the Java example to output the list of PAID orders, CANCELLED orders, and total amount. Add timestamp checks, `orderId` normalization, and invalid-data quarantine. Test shuffling message order and redeliveries. Ensure the program clearly explains why each version was selected per order.

**Passing criteria:** Includes expected results, conflict checks, and does not treat message count as order count.

### Exercise 3 — Shifting from After-Image to Delta

Design an inventory table based on a snapshot and versioned `+n/-n` events. When version 4 arrives before version 3, do not add immediately; build a wait queue or replay request mechanism. Verify correctness when an event is delivered twice.

**Passing criteria:** Final stock matches sequential calculation from the snapshot and remains accurate across retries.

### Exercise 4 — Aggregation with State Corrections

Create an event-time window and a table of total amounts for orders currently PAID by `productId`. Transition an order from PAID to CANCELLED after the initial value was published. Emit accurate updates/retractions rather than blindly summing every event. Measure re-emission counts and label provisional vs. final results.

**Passing criteria:** Post-update figures match a batch materializing state at the same cutoff and late-event policy.

### Exercise 5 — Simulating Restarts and Distribution

Partition events by `orderId` across two partitions; trigger a crash after sink write but before offset commit; recover from snapshot/checkpoint. Verify current state and aggregates remain accurate. Explain how to prevent stale data from another partition/worker from overwriting a newer version.

**Passing criteria:** Replay creates no extra orders, does not inflate totals, and documents evidence for versions, offsets, checkpoints, and backpressure.

## 12. Checklist for Choosing Input Data per Operation

| Pipeline need | Use | Questions to settle |
| --- | --- | --- |
| "How many status changes happened today?" | Change events | Event time, `eventId`, dedup, correction/delete events |
| "Which orders are currently PAID?" | Current state | Cutoff, version, status definition |
| "Total value of currently PAID orders?" | Current state or projection from events | How retractions work on edit/cancel |
| "Recognized financial revenue?" | Normalized ledger/financial events | Refunds, reversals, recognition, reconciliation |
| "Inventory at point in time T?" | Historical snapshot + matching changelog | Delta ordering, gaps, cutoff, late events |
| "Time from order creation to payment?" | Event history or temporal history table | Timezone, event time, repeated statuses |
| "Join orders with current product name?" | Product current state | Is retroactive category shift acceptable? |
| "Join orders with category at purchase time?" | Product history/temporal join | Validity intervals, retroactive data fixes |
| "Count clicks per minute?" | Events after dedup by `eventId` | Event time, windows, watermarks |
| "Currently active customer count?" | Per-customer state or session model | Definition of active, timeout, and TTL |

### Self-Assessment

Before putting a pipeline into production, be able to answer:

1. Does the record carry **what happened**, a **delta**, a **patch**, or **full state**?
2. Which key identifies the **entity**, which identifies the **event**, and which field dictates **update order**?
3. If the same event is redelivered, if an older version arrives late, or if a delete occurs, what happens to state?
4. Is the aggregate **counting occurrences** or **counting entities at a point in time**? Must old contributions be retracted when state changes?
5. After a restart or repartition, can results be reconciled against a reference batch using the same snapshot/cutoff?

**Lesson conclusion:** Event streams and state tables are **two complementary views** of the same data domain. In `DATA_PROCESSING`, normalization, filtering, transformation, joins, and aggregation are only right when you know whether you are processing **occurrences** or **current values**. Choosing the right model along with versioning, dedup, event time, snapshots, watermarks, state, and recovery ensures results remain valid from Java Collections/Stream API through batch, streaming, and distributed systems.
