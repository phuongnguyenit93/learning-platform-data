# Testing That Reruns Do Not Inflate Counts or Side Effects

## 1. Why Must Rerun Safety Be Tested?

In a data processing pipeline, a single record can be processed multiple times even though the business event happened only once: a batch job restarts, a consumer receives redelivered messages after a disconnect, a distributed task retries, or a checkpoint/offset fails to commit in time. If each run blindly increments counters, adds quantities, or calls external services, data gets **double-counted** and the system can send duplicate notifications, ledger entries, or actions.

This lesson belongs to the **Testing** chapter of the **DATA_PROCESSING** module: designing pipelines to normalize, filter, transform, group, join, and aggregate using Java Collections/Stream API, alongside understanding batch, streaming, distributed processing, state, time windows, backpressure, failures, and verification. The focus here is producing **test evidence** that reprocessing the same input never inflates counts or business side effects.

After this lesson, learners should be able to:

- Distinguish input record counts, unique business events, total business quantities, and emitted side effects.
- Define event identity keys, duplicate-handling rules, and replay invariants.
- Write Java tests for reruns, out-of-order delivery, in-batch duplicates, and same-ID conflicting payloads.
- Spot vulnerabilities under failure retries, process restarts, concurrent execution, and external service calls.

## 2. Defining Exactly What Must Be Preserved

**Idempotency** means applying the same valid operation multiple times yields a business outcome equivalent to applying it once. Given processing state `S` and input batch `B`, we want:

~~~text
process(process(S, B), B) == process(S, B)
~~~

Here `==` means **equivalence in observable state and side effects**, not necessarily identical runtime duration, message read counts, or diagnostic log lines.

Example normalized input:

| eventId | sku | quantity | Notes |
| --- | --- | ---: | --- |
| E01 | A | 2 | First event |
| E02 | A | 3 | Second event |
| E03 | B | 1 | Third event |
| E02 | A | 3 | Replay of E02 |

Correct results after the first run and after any number of replays of the same batch:

| Business Metric | Correct Value | What to Check |
| --- | ---: | --- |
| Input rows read in one pass | 4 | Can keep increasing across retries; operational metric only |
| Unique accepted events | 3 | Must not increase on replay |
| Total quantity for SKU A | 5 | Must not become 10, 15… |
| Total quantity for SKU B | 1 | Must not rise from 1 to 2… |
| Notification requests created | 3 | No new requests when reprocessing the same ID |

Common confusion: **physical processing attempts** may rise on retry; what must stay protected are **business counts** and **business side effects**. A `messages_consumed_total` counter rising during a replay is not an idempotency bug; `orders_accepted_total` or business totals being incremented a second time is a bug.

### Event Identity Keys Must Be Stable

Typically the dedup key is `(source, tenant, eventId)` or an equivalent producer-assigned identifier that stays identical across redeliveries. Never use list position, ingestion timestamp, or a consumer-generated UUID: those change across retries.

The key identifies an **event**, not just an entity. Two separate purchases of the same SKU are two valid events; keying on `sku` drops real transactions. Conversely, two records with the same `eventId` yet different business payloads are a **data conflict** requiring explicit detection and handling. Before comparing keys or payloads, apply a consistent normalization contract: ID formatting, whitespace, numeric types, schema version, timezone, and units.

## 3. Implementation Patterns That Easily Corrupt Counts

Suppose a pipeline immediately adds each row into running totals:

~~~java
for (OrderEvent event : batch) {
    totals.merge(event.sku(), event.quantity(), Integer::sum);
    sendNotification(event.eventId());
}
~~~

On rerun, totals add again and notifications fire again because the code has no memory of previously accepted events. Moving the accumulation into `Stream.forEach` does not change the bug.

Another mistake is deduplicating **only within a single pass**:

~~~java
List<OrderEvent> uniqueInThisRun = batch.stream()
        .distinct()
        .toList();
~~~

`distinct()` relies on object `equals/hashCode` and forgets records processed in prior runs. Even when it deduplicates properly within one batch, it cannot guarantee idempotency across reruns, restarts, or multiple workers.

Similarly, `containsKey(id)` followed by `put(id, event)` is two separate steps subject to races across threads. In distributed environments, a unique constraint in the state store (such as `UNIQUE (tenant_id, event_id)`), transactions, and proper coordination must ensure only one record wins acceptance for an event.

## 4. A Test Example Using Java 17 and JUnit 5

The following example uses a `Map` to remember accepted events and the Java Stream API to **recompute totals from the unique event set**. `effectLog` simulates notification requests emitted upon first accepting an event, allowing side-effect counting without sending real emails or hitting APIs in unit tests.

To keep scope clear, `Processor` below runs **single-threaded in memory**; it models business rules for unit testing rather than providing crash safety or multi-process guarantees.

~~~java
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.Collection;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class ReplaySafetyTest {

    record OrderEvent(String eventId, String sku, int quantity) {}

    static final class Processor {
        private final Map<String, OrderEvent> accepted = new HashMap<>();
        private final List<String> effectLog = new ArrayList<>();

        void process(Collection<OrderEvent> events) {
            for (OrderEvent event : events) {
                if (event == null
                        || event.eventId() == null || event.eventId().isBlank()
                        || event.sku() == null || event.sku().isBlank()
                        || event.quantity() <= 0) {
                    throw new IllegalArgumentException("Invalid event");
                }

                OrderEvent previous =
                        accepted.putIfAbsent(event.eventId(), event);

                if (previous == null) {
                    // Emit side-effect request only on first acceptance.
                    effectLog.add("notify:" + event.eventId());
                } else if (!previous.equals(event)) {
                    throw new IllegalStateException(
                            "Conflicting payload for " + event.eventId());
                }
            }
        }

        int uniqueEvents() {
            return accepted.size();
        }

        Map<String, Integer> totalsBySku() {
            return accepted.values().stream()
                    .collect(Collectors.groupingBy(
                            OrderEvent::sku,
                            TreeMap::new,
                            Collectors.summingInt(OrderEvent::quantity)));
        }

        List<String> effects() {
            return List.copyOf(effectLog);
        }
    }

    @Test
    void replayAndReorderingDoNotIncreaseTotalsOrEffects() {
        OrderEvent e1 = new OrderEvent("E01", "A", 2);
        OrderEvent e2 = new OrderEvent("E02", "A", 3);
        OrderEvent e3 = new OrderEvent("E03", "B", 1);

        Processor processor = new Processor();
        List<OrderEvent> batch = List.of(e1, e2, e3, e2);

        processor.process(batch);
        assertEquals(3, processor.uniqueEvents());
        assertEquals(Map.of("A", 5, "B", 1), processor.totalsBySku());
        assertEquals(3, processor.effects().size());

        Map<String, Integer> firstTotals = processor.totalsBySku();
        List<String> firstEffects = processor.effects();

        processor.process(batch);                   // Retry whole batch.
        processor.process(List.of(e3, e2, e1, e2)); // Retry reordered.

        assertEquals(3, processor.uniqueEvents());
        assertEquals(firstTotals, processor.totalsBySku());
        assertEquals(firstEffects, processor.effects());
    }

    @Test
    void aGenuinelyNewEventChangesTotalsExactlyOnce() {
        Processor processor = new Processor();
        OrderEvent e1 = new OrderEvent("E01", "A", 2);
        OrderEvent e2 = new OrderEvent("E02", "A", 4);

        processor.process(List.of(e1));
        processor.process(List.of(e1, e2, e2));
        processor.process(List.of(e2));

        assertEquals(2, processor.uniqueEvents());
        assertEquals(Map.of("A", 6), processor.totalsBySku());
        assertEquals(List.of("notify:E01", "notify:E02"), processor.effects());
    }

    @Test
    void sameIdWithDifferentPayloadIsReportedAsConflict() {
        Processor processor = new Processor();
        processor.process(List.of(new OrderEvent("E01", "A", 2)));

        assertThrows(IllegalStateException.class, () ->
                processor.process(List.of(new OrderEvent("E01", "A", 99))));

        assertEquals(Map.of("A", 2), processor.totalsBySku());
        assertEquals(1, processor.effects().size());
    }
}
~~~

What the tests confirm:

1. The first batch contains four rows yet accepts only three events.
2. Re-running the entire batch and changing order leaves aggregated totals and notification requests unchanged.
3. A **genuinely new** event increases totals exactly once.
4. Reusing an ID with a conflicting payload throws a clear error instead of silently overwriting or adding.

In this code, `accepted.putIfAbsent` deduplicates only within one process's `HashMap`. Creating `new Processor()` and running again loses state and regenerates notification requests. Hence, unit tests on **the same instance** do not prove restart safety.

## 5. Designing Tests Across Failure Classes

Start with a dataset whose expected results can be hand-calculated, fixing IDs, payloads, and intended order. Snapshot outputs after the first pass, then trigger replays and compare **all business metrics**, not just HTTP status or job exit codes.

| Scenario | How to Provoke in Tests | Invariant to Hold |
| --- | --- | --- |
| Rerun entire batch | Invoke processing on batch B two or more times | Accepted ID set, totals, and side-effect count stay unchanged |
| Duplicates within same batch | Plant repeated `eventId` directly in input | Each ID contributes only once |
| Reordering and varying chunk splits | Split B into chunks or permute | Final aggregation matches if order-independent |
| Same ID, different payload | Keep ID, alter `quantity` or `sku` | Reports conflict; does not silently accumulate |
| New event after replay | Add an unseen ID | Increases only by the new ID's contribution |
| Crash before commit | Halt prior to persisting event acceptance | Retry processes it for the first time without data loss |
| Crash after commit, before ACK/offset | Persist successfully, then redeliver message | No extra business writes or new side effects |
| Crash after external send, before send ACK | Simulate timeout with unknown send outcome | No duplicate business action at target system |
| Two workers process same ID concurrently | Use a barrier to force a race | Accepted only once via atomic storage mechanism |
| Restart / checkpoint recovery | Create new instance and reload durable state | Post-replay output matches pre-restart output |
| Dedup expiration in streaming | Replay event past TTL or inside late-event window | Behavior aligns with ID retention policy and latency guarantees |

Specifically, order-dependent operations—such as keeping “first record,” non-associative floating-point arithmetic, or windows with late-arrival rules—may not yield byte-for-byte identical results under reordering. Lock down sorting contracts, data versions, numeric types, and window-closing rules before asserting equivalence.

### Injecting Faults Right at Business Boundaries

For stateful pipelines, use test doubles or fault injection to halt at three points: **before writing state**, **after writing state yet before confirming the message**, and **after sending the side-effect request yet before recording send completion**. After each simulated crash, restart from committed state, replay input, and inspect both final data stores and side-effect history at the receiving system.

A test checking only that `process()` throws no exceptions is inadequate. Double-counting bugs routinely return success.

## 6. Guarantees with Databases, Message Brokers, and External Systems

A viable design for batch jobs or consumers stores each normalized event in a table with a unique key `(tenant_id, event_id)`. That table becomes the source of truth for accepted events; reports or totals are computed from that unique set or updated atomically inside **the same transaction** that accepts the ID.

~~~text
Receive message with eventId
        |
        v
Normalize + validate payload
        |
        v
Transaction: INSERT eventId if absent
        |
        +-- Exists, same payload -----> Skip business work, valid ACK
        |
        +-- Exists, different payload -> Report conflict / quarantine
        |
        +-- Insert succeeded ---------> Write outbox row in same transaction
                                             |
                                             v
                                       Commit transaction
                                             |
                                             v
                                 ACK / commit offset after commit
~~~

**Side effects** include sending emails, charging payment gateways, deducting inventory, posting ledger entries, and publishing downstream events. Sending directly before transaction commit risks crashing after the external action ran while DB rolled back; replay fires it again. Marking “sent” before actually sending risks losing the side effect on crash. Separate two concerns:

- **Accepting the event once in business state**: use unique keys and transactions to avoid double accumulation.
- **Emitting external requests safely across retries**: write an outbox record in the same transaction; an outbox worker can retry, while the receiver accepts a stable `idempotencyKey` and deduplicates within its promised window. An outbox alone does not guarantee the partner executes only once.

In streaming, checkpoints, watermarks, state store retention, and offset commits all affect replay behavior. A framework's “exactly-once” usually applies only inside the **boundary** of sources, state, and sinks it controls; it does not magically give external emails or APIs exactly-once semantics. Similarly, broker retries typically yield **at-least-once** delivery; the application must actively make business outcomes idempotent.

For full-reload batch pipelines, another strategy computes a **new snapshot** from normalized sources and overwrites or upserts by business key instead of running `UPDATE total = total + delta` on every run. Verify that snapshots read a consistent input version, drop no data, and swap atomically at the required boundary.

## 7. Invariants and Test Observability

To give tests strong bug-detection power, put these assertions into your regression suite:

- **Unique ID set**: `acceptedIds(after replay) = acceptedIds(after first pass)`.
- **Aggregations**: `totalsByKey(after replay) = totalsByKey(after first pass)` for the same source data and window rules.
- **Business side effects**: actions **executed** by the target system per `idempotencyKey` never exceed one; send attempt counts may exceed one.
- **Do not swallow new events**: adding a new ID changes outputs by exactly the new data; dedup must never block valid new events.
- **Identity conflicts**: same ID with different payloads must surface via errors, quarantine queues, or published version rules.
- **Recovery**: replaying after restart from checkpoint/DB remains consistent with committed state.

This extends naturally to property-based testing: generate a valid event set, randomly duplicate elements, split into chunks and shuffle, and compare business output against the original unique set. With time windows, also generate out-of-order arrivals, late events, watermark boundaries, and IDs replayed after dedup state expiration.

Diagnostic metrics and logs: `input_read_total`, `duplicate_dropped_total`, `accepted_unique_total`, `payload_conflict_total`, `outbox_pending`, `effect_attempt_total`, `effect_success_unique_total`. Define metric names and semantics clearly so retry attempts are never mistaken for unique business successes. In integration tests, query the event source table, aggregation tables, outbox, and target system directly rather than trusting only in-process counters.

## 8. Process for Applying to Data Pipelines

1. **Pick the business unit** to count (events, orders, order lines, or item quantities) and a stable identity key across retries.
2. **Build an oracle** from a small dataset containing duplicates, new records, and conflicting IDs; state expected results per aggregation key.
3. **Test the initial run** to confirm normalize/filter/join/group/aggregate produce exact counts, including validly excluded records.
4. **Rerun** the full batch, partial replays, reordered inputs, and simulated redeliveries; compare pre/post state against invariants.
5. **Inject faults and restart** at transaction, checkpoint, ACK, and side-effect send boundaries; verify post-recovery outcomes.
6. **Test concurrency and integration** with real storage, brokers, or redelivery simulators, verifying unique constraints, outbox, and receiver deduplication.
7. **Track regressions** using the same fixtures plus window/TTL variants, high load, and schema changes as the pipeline evolves.

### Self-Check Questions

- When a replay increases `messages_consumed_total` while total order count stays flat, is that a bug? Why or why not?
- Why is `stream().distinct()` on the current batch insufficient to protect a consumer across restarts?
- If the same `eventId` arrives with a different `quantity`, how should it be handled so data discrepancies are not hidden?
- What does an outbox guarantee, and why does the receiver still need an `idempotencyKey`?
- What extra tests are needed when moving from the single-process `HashMap` example to a multi-worker pipeline with durable state?

**Lesson completion criterion:** Learners can write tests proving replays do not inflate business counts or target-side actions, while clearly identifying the guarantee boundaries of in-memory examples versus production implementations.
