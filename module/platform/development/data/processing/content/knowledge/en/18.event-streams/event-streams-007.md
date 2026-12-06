# Keyed Stateful Aggregation

## 1. From Batch GroupBy to Event-Stream Aggregation

In **DATA_PROCESSING**, pipelines read, normalize, filter, transform, join, and aggregate data using Java Collections, Stream API, or batch, streaming, and distributed platforms. When data is a finite set, you can group once and return results. When a source emits events continuously, the question changes:

> For each incoming event of a key, how do you update the **maintained result** without recomputing the entire history, without double-counting redeliveries, and while still recovering accurately after failures?

For example, a system tracks **active order value by region within each tenant**. Events may create an order, change its amount, move its region, or delete it. On every change, the active report must transition cleanly from the old state to the new state.

With a finalized batch:

~~~java
// Example over a current, cleaned, order-deduplicated record set.
Map<String, Long> totalByRegion = currentOrders.stream()
        .collect(java.util.stream.Collectors.groupingBy(
                Order::region,
                java.util.stream.Collectors.summingLong(
                        Order::amountCents)));
~~~

In **streaming**, `currentOrders` may be too large or never "finish." We typically retain **keyed state** and update incrementally per event. Yet updating accurately does not always mean calling `sum += event.amount`. If an event revises an already-counted order, you must **retract the old contribution** before applying the new contribution.

**Lesson objective:** distinguish entity keys from aggregation keys, determine which state to retain, design updates/retractions/idempotency, understand event time, windows, checkpoints, backpressure, and verify correctness in Java 17 as well as distributed processing.

## 2. What Is Keyed Stateful Aggregation?

**Keyed stateful aggregation** maintains state `S_k` per key `k`. Upon receiving an event `e` related to that key, the pipeline applies an update function:

\[
S_k^{new}=update(S_k^{old},e)
\]

For **independent events added once**, simple additive state can be:

\[
S_k=(sum_k,count_k)
\]

\[
(sum_k,count_k)
\xrightarrow{\ e.amount=v\ }
(sum_k+v,count_k+1)
\]

However, when an event represents an **entity state update**, value `v` may be the **new snapshot of the order** (*upsert*), not an incremental transaction. If order DH01 previously contributed 100 and is updated to 130, then:

\[
sum_{new}=sum_{old}-100+130
\]

not `sum_old + 130`.

### 2.1. Stateless vs. Stateful Aggregation

| Criterion | Snapshot Batch GroupBy | Stateful Stream Aggregation |
| --- | --- | --- |
| Input set | Finite, with finalized boundary | Potentially unbounded, continuously changing |
| Data storage | Collections, files/snapshots within one run | Keyed state persisting across events and checkpoints |
| Output | Usually computed once and emitted | Can emit continuous updates or per-window results |
| Duplicate events | Deduplicated pre-aggregation per contract | Needs remembered IDs/versions or idempotent sinks |
| Updates/deletes | Recompute snapshot or delta | Upsert/retraction/state updates |
| Time | Can bound a period before running | Event time, watermarks, late data, retention |
| Recovery | Re-read batch/parts from checkpoint | Restore state **aligned with source position**, then replay |
| Resources | Freed when job finishes | Must continuously govern key count, TTL, state size |

**Stateful does not require storing every raw event.** For pure sums, state may just be `(sum,count)` per key. Yet if a metric must revise/delete individual orders' contributions, the pipeline must also know **each entity's old contribution** or consume a change log carrying reliable `before` and `after` images.

## 3. Identifying Keys: Entities, Groups, and Windows

A system may need multiple key types simultaneously:

| Key Type | Example | Purpose |
| --- | --- | --- |
| **Event key** | `eventId = E103` | Detect redeliveries of the same event |
| **Entity key** | `(tenantId, orderId)` | Store active order state and applied revision |
| **Aggregation key** | `(tenantId, region)` | Store revenue totals and order counts per region/tenant |
| **Window key** | `(tenantId, region, windowStart)` | Aggregate within an event-time interval |
| **Source position key** | `(topic, partition, offset)` | Recover and reconcile read log ranges |

**Never swap these keys for one another.**

- If `orderId` is unique only within a tenant, grouping by `orderId` mixes entities across tenants.
- Using `orderId` to deduplicate events treats valid updates to the same order as duplicates.
- Using `eventId` as the revenue aggregation key puts each event in its own group instead of regional reports.
- Grouping by `region` without `tenantId` mixes data across tenants that must remain isolated.
- Computing 5-minute stats without `windowStart` in the key wrongly accumulates across windows.

### 3.1. Composite Keys Should Be Strongly Typed

In Java 17:

~~~java
record OrderKey(String tenantId, String orderId) {}
record GroupKey(String tenantId, String region) {}
record WindowKey(GroupKey group, java.time.Instant windowStart) {}
~~~

`record` types generate component-wise `equals()` and `hashCode()`, preventing string-concatenation collisions where `("AB","C")` and `("A","BC")` both yield `"ABC"`.

Keys must be **validated and normalized per source contract**. Never alter casing, strip leading zeros, or replace nulls with `"UNKNOWN"` if doing so can merge two distinct entities.

## 4. Two Input Models Lead to Two Update Styles

Before choosing state structures, clarify what each event means.

### 4.1. Append-Only Facts: Each Event Is an Independent Contribution

For `PaymentReceived(eventId, region, amountCents)`: if each valid payment is **a distinct economic event**, add its value once per `eventId`.

~~~text
E01: region=HCM, amount=10000 -> sumHCM += 10000, countHCM += 1
E02: region=HCM, amount=20000 -> sumHCM += 20000, countHCM += 1
E02: redelivery same eventId   -> DO NOT add again
~~~

The unit of observation is a **payment**, not "an active order." If refunds exist, the contract may define an **independent negative transaction** or an adjustment event referencing the original payment.

### 4.2. Changelog/Upsert: Each Event Replaces Entity State

For `OrderUpdated(orderId, revision, region, amount, deleted)`: each event carries a **new image** of the same order. Retain entity state and replace old contributions:

~~~text
DH01 v1: HCM, 10000, active -> HCM (+10000, +1)
DH01 v2: HCM, 15000, active -> HCM (-10000, -1), then (+15000, +1)
DH01 v3: HN,  15000, active -> HCM (-15000, -1), HN (+15000, +1)
DH01 v4: HN,  15000, deleted -> HN (-15000, -1)
~~~

Running `sum += amount` on each revision counts one order multiple times. Filtering tombstones **before** picking the latest revision can "resurrect" stale active versions.

### 4.3. Decision Table

| Business Question | Unit of Observation | Typical State Needed |
| --- | --- | --- |
| Total amount of unique payment transactions | `eventId` | Event dedup, sum/count per group |
| Revenue of currently active orders | One active `orderId` | Current state per order, sum/count per region |
| Count of transitions to SHIPPED status | State-transition events | Event ID, transition rule, counters |
| Average orders per region per 5 minutes | Orders/events in defined window | `(region, window) -> (sum,count)`, late-event rules |
| Peak transaction value per customer | Valid events or active state | Per-key max, may need extra structure to handle deletes |

**Metric grain** must be fixed before designing maps or state stores. The same changelog can build current state or count update events, yet the two formulas differ.

## 5. Running Example: Current Revenue by Tenant and Region

Suppose the stream emits authoritative order snapshots per revision. `amountCents` is a non-negative integer in **the agreed smallest currency unit**; `deleted` marks removals from the active report. `revision` increases per **orderId within a tenant**.

| Receipt Order | eventId | Order Key | Revision | Region | amountCents | deleted | Meaning |
| ---: | --- | --- | ---: | --- | ---: | --- | --- |
| 1 | E01 | (A,DH01) | 1 | HCM | 10000 | false | Create DH01 |
| 2 | E02 | (A,DH02) | 1 | HCM | 20000 | false | Create DH02 |
| 3 | E03 | (B,DH01) | 1 | HN | 7000 | false | Other tenant's order |
| 4 | E04 | (A,DH01) | 2 | HCM | 15000 | false | Update amount |
| 5 | E05 | (A,DH02) | 2 | HN | 20000 | false | Move region |
| 6 | E06 | (A,DH01) | 3 | HCM | 15000 | true | Delete order |
| 7 | E02 | (A,DH02) | 1 | HCM | 20000 | false | Replay E02 |
| 8 | E07 | (A,DH01) | 2 | HCM | 15000 | false | Stale revision arriving later |
| 9 | E08 | (A,DH03) | 1 | HCM | **0** | false | Valid zero-value order |

After all events, current entity states:

| Order Key | Selected Revision | Status | Region | Active Contribution |
| --- | ---: | --- | --- | ---: |
| (A,DH01) | 3 | Deleted | HCM | None |
| (A,DH02) | 2 | Active | HN | 20000 |
| (A,DH03) | 1 | Active | HCM | 0 |
| (B,DH01) | 1 | Active | HN | 7000 |

Keyed aggregation result:

| Group Key | sumCents | count | Average when count > 0 |
| --- | ---: | ---: | ---: |
| (A,HCM) | 0 | **1** | 0 |
| (A,HN) | 20000 | 1 | 20000 |
| (B,HN) | 7000 | 1 | 7000 |
| **Overall** | **27000** | **3** | **9000** |

Note: `(A,HCM)` has one **zero-value order**, not an empty group; thus `count=1`. Old revision 2 arriving after revision 3 does not reactivate DH01. Replaying E02 does not add 20000 again.

### 5.1. Intermediate State Updates

| After Processing | A/HCM (sum,count) | A/HN (sum,count) | B/HN (sum,count) |
| --- | --- | --- | --- |
| E01 | (10000,1) | — | — |
| E02 | (30000,2) | — | — |
| E03 | (30000,2) | — | (7000,1) |
| E04 | (35000,2) | — | (7000,1) |
| E05 | (15000,1) | (20000,1) | (7000,1) |
| E06 | — | (20000,1) | (7000,1) |
| E02 replay | Unchanged | Unchanged | Unchanged |
| E07 stale revision | Unchanged | Unchanged | Unchanged |
| E08 | **(0,1)** | (20000,1) | (7000,1) |

`—` indicates the group state has no entries or was cleaned up at `count=0`. Keeping or pruning empty group state is an implementation choice; if reports need zero-activity groups from a catalog, emit `(0,0)` yet leave **average undefined** when count=0.

## 6. Designing State: What to Keep and Why?

The example pipeline maintains at least three state layers:

| State | Key | Value | Purpose |
| --- | --- | --- | --- |
| **Entity state** | `OrderKey` | Revision, region, amount, deleted | Know prior contribution for retraction/update |
| **Aggregate state** | `GroupKey` | `(sumCents,count)` | Answer group queries without scanning every order |
| **Dedup state** | `eventId` | Seen event content/fingerprint | Prevent side effects twice on retries |
| **Source progress** (external or checkpointed) | Partition/source ID | Next offset/commit position | Know where to re-read after failure |

Entity state and aggregate state **must update consistently**. Subtracting from HCM and crashing before advancing entity state to the new revision can subtract twice on replay. Updating entity state before aggregate state can drop the new contribution.

Across multiple sources or partitions, dedup IDs need a **scope**: if `eventId` is unique only per source, the proper dedup key is `(sourceId,eventId)`, not a bare global string.

### 6.1. State Transition Function for an Update

Let `old` be the stored record and `next` the incoming snapshot:

1. Validate keys, schema, revision, and amount.
2. If `eventId` was already processed with identical payload: **no-op**.
3. If same eventId with a differing payload: **conflict**, abort/quarantine.
4. If new revision < current revision: **stale event**, do not overwrite.
5. If equal revision and identical content: **duplicate revision**, no-op.
6. If equal revision and differing content: **revision conflict**, quarantine or halt.
7. If higher revision: retract `old` contribution (if `old` active), add `next` contribution (if `next` active), persist new state, then acknowledge source per commit contract.

~~~mermaid
flowchart TD
    A["Receive event + entity key"] --> B["Validate schema/key/version"]
    B --> C{"eventId seen?"}
    C -- "Yes, same payload" --> D["No-op: duplicate"]
    C -- "Yes, different payload" --> X["Conflict / quarantine"]
    C -- "No" --> E{"Compare revision to entity state"}
    E -- "Lower" --> F["Stale: do not regress state"]
    E -- "Equal & identical" --> D
    E -- "Equal & different" --> X
    E -- "Higher / absent" --> G["Stage: retract old, apply next"]
    G --> H["Commit entity + aggregate + dedup state"]
    H --> I["Publish update per contract"]
~~~

Real systems may use changelogs carrying both `before` and `after` images, or transactional/checkpointed keyed state stores instead of looking up `old`. Either way, **never** fold first/last by arbitrary worker arrival order when an authoritative max revision is required.

## 7. Java 17: Keyed Aggregation Model with Updates and Retractions

The example below runs in **one JVM**, storing state in Java Collections. It updates an order's **current state snapshot** on every event. On amount changes, region moves, or deletions, regional totals adjust accordingly. Redeliveries and older revisions leave totals untouched.

Business assumptions:

- `(tenantId,orderId)` is the entity key; `(tenantId,region)` is the group key.
- `eventId` is assumed unique **across the illustrative source**.
- `revision` increases per entity; identical revisions must have **identical payloads**, including event time, region, amount, and deleted flag.
- Tombstones in the example still carry full fields; real CDC sources may use a different tombstone schema.
- Records are pre-normalized, amounts in `amountCents`, all in the same currency.
- The code intentionally retains all event IDs in a `HashMap` for easy verification on a small set; **unsuitable for unbounded streams without retention**.

~~~java
import java.time.Instant;
import java.util.*;

public final class KeyedStatefulAggregation {
    private KeyedStatefulAggregation() {}

    public record OrderKey(String tenantId, String orderId) {}
    public record GroupKey(String tenantId, String region) {}

    public record OrderUpdate(
            String eventId,
            OrderKey key,
            long revision,
            Instant occurredAt,
            String region,
            long amountCents,
            boolean deleted) {}

    public record Current(
            long revision,
            Instant occurredAt,
            String region,
            long amountCents,
            boolean deleted) {}

    public record Totals(long sumCents, long count) {
        public Totals {
            if (sumCents < 0 || count < 0
                    || (count == 0 && sumCents != 0)) {
                throw new IllegalArgumentException("Invalid totals");
            }
        }

        public Totals add(long value) {
            return new Totals(
                    Math.addExact(sumCents, value),
                    Math.addExact(count, 1L));
        }

        public Totals subtract(long value) {
            if (count == 0L) {
                throw new IllegalStateException("Cannot retract empty group");
            }
            return new Totals(
                    Math.subtractExact(sumCents, value),
                    Math.subtractExact(count, 1L));
        }
    }

    public static final class Processor {
        private static final Totals ZERO = new Totals(0L, 0L);
        private static final Comparator<GroupKey> GROUP_ORDER =
                Comparator.comparing(GroupKey::tenantId)
                          .thenComparing(GroupKey::region);

        // These two maps must stay aligned at the same commit boundary.
        private final Map<OrderKey, Current> orders = new HashMap<>();
        private final Map<GroupKey, Totals> totals = new HashMap<>();

        // Illustrative only: no TTL or persistent state.
        private final Map<String, OrderUpdate> seenEvents = new HashMap<>();
        private long applied = 0L;
        private long duplicates = 0L;
        private long stale = 0L;

        private static void requireId(String value, String name) {
            if (value == null || value.isBlank()) {
                throw new IllegalArgumentException("Missing " + name);
            }
        }

        private static Current checked(OrderUpdate update) {
            Objects.requireNonNull(update, "update");
            requireId(update.eventId(), "eventId");
            Objects.requireNonNull(update.key(), "order key");
            requireId(update.key().tenantId(), "tenantId");
            requireId(update.key().orderId(), "orderId");
            requireId(update.region(), "region");
            Objects.requireNonNull(update.occurredAt(), "occurredAt");

            if (update.revision() <= 0 || update.amountCents() < 0) {
                throw new IllegalArgumentException(
                        "Invalid version or amount");
            }
            return new Current(
                    update.revision(),
                    update.occurredAt(),
                    update.region(),
                    update.amountCents(),
                    update.deleted());
        }

        // synchronized for single-JVM demo safety;
        // does NOT replace durable transactions/checkpoints.
        public synchronized void onEvent(OrderUpdate update) {
            Current incoming = checked(update);

            OrderUpdate priorEvent = seenEvents.get(update.eventId());
            if (priorEvent != null) {
                if (!priorEvent.equals(update)) {
                    throw new IllegalStateException(
                            "Conflicting eventId: " + update.eventId());
                }
                duplicates = Math.addExact(duplicates, 1L);
                return;
            }

            Current old = orders.get(update.key());
            if (old != null) {
                if (incoming.revision() < old.revision()) {
                    seenEvents.put(update.eventId(), update);
                    stale = Math.addExact(stale, 1L);
                    return;
                }
                if (incoming.revision() == old.revision()) {
                    if (!incoming.equals(old)) {
                        throw new IllegalStateException(
                                "Conflicting revision for " + update.key());
                    }
                    seenEvents.put(update.eventId(), update);
                    duplicates = Math.addExact(duplicates, 1L);
                    return;
                }
            }

            // Stage affected group states BEFORE mutating main maps,
            // so arithmetic overflow never leaves one group half-updated.
            Map<GroupKey, Totals> affected = new HashMap<>();

            if (old != null && !old.deleted()) {
                GroupKey oldGroup = new GroupKey(
                        update.key().tenantId(), old.region());
                Totals oldTotals = totals.getOrDefault(oldGroup, ZERO);
                affected.put(oldGroup,
                        oldTotals.subtract(old.amountCents()));
            }

            if (!incoming.deleted()) {
                GroupKey newGroup = new GroupKey(
                        update.key().tenantId(), incoming.region());
                Totals base = affected.getOrDefault(
                        newGroup, totals.getOrDefault(newGroup, ZERO));
                affected.put(newGroup,
                        base.add(incoming.amountCents()));
            }

            // Logical commit in RAM: all arithmetic checks PASSED.
            // A durable datastore requires an explicit transaction.
            for (var entry : affected.entrySet()) {
                if (entry.getValue().count() == 0L) {
                    totals.remove(entry.getKey());
                } else {
                    totals.put(entry.getKey(), entry.getValue());
                }
            }
            orders.put(update.key(), incoming);
            seenEvents.put(update.eventId(), update);
            applied = Math.addExact(applied, 1L);
        }

        public synchronized SortedMap<GroupKey, Totals> snapshot() {
            SortedMap<GroupKey, Totals> copy =
                    new TreeMap<>(GROUP_ORDER);
            copy.putAll(totals);
            return Collections.unmodifiableSortedMap(copy);
        }

        public synchronized Current current(OrderKey key) {
            return orders.get(key);
        }

        public synchronized long appliedCount() { return applied; }
        public synchronized long duplicateCount() { return duplicates; }
        public synchronized long staleCount() { return stale; }
    }

    private static Instant at(String time) {
        return Instant.parse("2026-11-29T" + time + "Z");
    }

    public static void main(String[] args) {
        var a1 = new OrderKey("A", "DH01");
        var a2 = new OrderKey("A", "DH02");
        var a3 = new OrderKey("A", "DH03");
        var b1 = new OrderKey("B", "DH01");

        List<OrderUpdate> input = List.of(
                new OrderUpdate("E01", a1, 1, at("09:00:00"),
                        "HCM", 10000, false),
                new OrderUpdate("E02", a2, 1, at("09:01:00"),
                        "HCM", 20000, false),
                new OrderUpdate("E03", b1, 1, at("09:02:00"),
                        "HN", 7000, false),
                new OrderUpdate("E04", a1, 2, at("09:03:00"),
                        "HCM", 15000, false),
                new OrderUpdate("E05", a2, 2, at("09:04:00"),
                        "HN", 20000, false),
                new OrderUpdate("E06", a1, 3, at("09:05:00"),
                        "HCM", 15000, true),
                new OrderUpdate("E02", a2, 1, at("09:01:00"),
                        "HCM", 20000, false), // Retry E02.
                new OrderUpdate("E07", a1, 2, at("09:03:00"),
                        "HCM", 15000, false), // Old revision.
                new OrderUpdate("E08", a3, 1, at("09:06:00"),
                        "HCM", 0, false));     // Zero is valid.

        Processor processor = new Processor();
        input.forEach(processor::onEvent);

        processor.snapshot().forEach((key, value) ->
                System.out.println(key + " => " + value));

        System.out.println("Applied=" + processor.appliedCount());
        System.out.println("Duplicate=" + processor.duplicateCount());
        System.out.println("Stale=" + processor.staleCount());
        System.out.println("DH01 deleted="
                + processor.current(a1).deleted());
    }
}
~~~

Expected output (in ascending `GroupKey` order):

~~~text
GroupKey[tenantId=A, region=HCM] => Totals[sumCents=0, count=1]
GroupKey[tenantId=A, region=HN] => Totals[sumCents=20000, count=1]
GroupKey[tenantId=B, region=HN] => Totals[sumCents=7000, count=1]
Applied=7
Duplicate=1
Stale=1
DH01 deleted=true
~~~

### 7.1. Key Takeaways in the Code

**Two distinct keys:** `OrderKey` looks up entity state for old contributions; `GroupKey` holds aggregated totals. When DH02 moves HCM → HN, the code subtracts from the old group and adds to the new group.

**Immutable records:** `Current` and `Totals` are records; map entries are never mutated in place. Updates compute new values and swap them in, reducing aliasing bugs.

**Separate redeliveries from stale revisions:** Replayed E02 with identical event ID/payload is duplicate; E07 is a distinct event whose version lags the stored version, marked stale. Neither changes totals.

**Same revision with differing payload:** the code rejects it rather than arbitrarily picking "last arrived." Reusing an event ID with different content is likewise rejected.

**Zero-amount orders:** `add(0)` increments count while keeping sum, distinguishing a valid 0-cent order from an empty group.

**Avoid partial updates on arithmetic failures:** `affected` precomputes affected group states; main maps update only after all additions/subtractions succeed. Still, this gives only **single-process in-memory consistency**; it does not guard against crashes mid-write or ensure external store transactions.

**No durable source:** the code stores no offsets, writes no sink, and keeps `seenEvents` forever. It claims neither end-to-end exactly-once nor unbounded stream safety. Subsequent sections cover the missing pieces.

## 8. Time-Based Aggregation: Keys Also Include Windows

Not every metric is an **unboundedly accumulated current-state total**. Computing "valid events per 5 minutes" requires adding an **event-time window** to the key.

A 5-minute UTC tumbling window can use:

\[
W(t)=\left\lfloor\frac{epochSeconds(t)}{300}\right\rfloor\cdot300
\]

The key becomes `(tenantId, region, windowStart)`. Events at `09:00:00` and `09:04:59` fall into `[09:00,09:05)`, while `09:05:00` enters the next window.

~~~java
import java.time.Instant;

static Instant fiveMinuteWindowStart(Instant eventTime) {
    long seconds = eventTime.getEpochSecond();
    long startSeconds = Math.floorDiv(seconds, 300L) * 300L;
    return Instant.ofEpochSecond(startSeconds);
}
~~~

This snippet uses UTC epochs at second resolution; if nanosecond precision is needed, **window identification** still works since sub-second fractions fall within the same 5-minute bucket, though raw `Instant` must be kept for boundary comparisons. In real projects, also pin the **calendar window timezone** for local-day rules, especially under DST.

### 8.1. Tumbling, Sliding, and Session Windows

| Window Type | Characteristics | Example |
| --- | --- | --- |
| **Tumbling** | Non-overlapping, equal-length intervals | `[09:00,09:05)`, `[09:05,09:10)` |
| **Sliding/hopping** | One event may contribute to multiple windows | 10-minute length sliding every 5 minutes |
| **Session** | Boundaries depend on per-key inactivity gaps | Session closes after 30 minutes idle |
| **Global/unbounded** | State accumulates continuously per key | Current revenue by region |

Under sliding windows, **one event can validly belong to multiple windows**. Never assert that summing counts across all windows equals unique source events, because windows deliberately overlap.

Under session windows, a late event can **merge two previously separate sessions**; state must support merging windows and updating prior emissions. A simple per-minute counter cannot solve session semantics.

### 8.2. Per-Window State Differs from Current-Entity State

"Revenue of **active** orders" in Section 7 uses `OrderKey` state and `GroupKey` totals. "Total **events** occurring per window" uses `WindowKey` state.

Computing **active entity snapshots at each window end** requires more than grouping events by event time: it demands version selection, point-in-time snapshots, out-of-order handling, and historical window revisions on late corrections.

## 9. Event Time, Processing Time, and Watermarks

Three clocks to distinguish:

- **Event time:** business occurrence time, which may arrive late.
- **Ingestion time:** when the analytics ingestion tier receives the event.
- **Processing time:** when the worker actually processes the event.

For instance, E10 occurred at 09:03 yet is processed at 09:09. Grouped by **event time**, E10 enters `[09:00,09:05)`. Grouped by **processing time**, it enters `[09:05,09:10)`. Both have valid meanings under distinct contracts, yet never switch between them without versioning the metric.

### 9.1. What Question Does a Watermark Answer?

A watermark signals estimated **event-time** progress of the stream, governed by engine and lateness policies. It drives **when to emit window results, evict state, or classify a late event as expired**.

Example application policy:

~~~text
window:       [09:00, 09:05)
watermark:    09:07
allowedLate:  03 minutes past window end

eventTime=09:04:50 arrives at watermark=09:07
    -> can update window result if policy still permits

eventTime=09:03:30 arrives at watermark=09:12
    -> outside state retention in this demo policy
    -> side output / quarantine / correction workflow
~~~

This is an **illustrative policy**, not every engine's default. How engines combine watermarks, grace periods, triggers, and state TTL varies; verify against the actual runtime. Once state is evicted, old windows cannot be recomputed accurately from newly arriving events alone.

### 9.2. Watermarks Do Not Replace Source Checkpoints

Example:

~~~text
Committed Kafka next-offset (partition 0): 1200
Current watermark: 2026-11-29T09:05:00Z
Processing time:  2026-11-29T09:10:30Z
~~~

These three values serve three purposes: **where to resume reading**, **how far windows have progressed**, and **wall-clock processing time**. Offset 1201 can still carry event time 09:02. Never use watermark 09:05 to skip uncommitted source offsets, nor use offset 1200 to assert all events before 09:05 arrived.

## 10. State TTL, Retention, and Unbounded Data Growth

Stateful aggregation has no natural size bound when new keys keep appearing. `seenEvents` retains every ever-seen event ID. At 10 million IDs, memory includes not just characters, but object headers, hash buckets, payloads, table capacity, and GC overhead.

Define lifecycles per state type:

| State | When can it be pruned? | Safety Condition |
| --- | --- | --- |
| Dedup event ID | Past finalized dedup horizon | Retries/replays older than horizon follow another policy |
| Entity current state | Once entity expires and needs no old-revision guard | Adequate tombstone/version retention or alternative source guard |
| Non-windowed group aggregate | When group empties or business resets | Avoid deleting queried state |
| Windowed aggregate state | Past watermark/grace and finalized publish point | Tracked late correction or logged discard policy |
| Pending join state | Per join window and dual-stream retention | Unmatched/late-match handling defined |
| Source checkpoint | Per job/source generation lifecycle | Compatible with source retention and replay |

**TTL does not guarantee "no more late events."** If dedup TTL is 24 hours while a source can retry after 3 days, redeliveries look new. Pruning DH01's tombstone too early allows an old revision 2 to be accepted as a new entity and **resurrect a deleted order**.

Mitigations include longer retention, sink version guards, fuller checkpoints/snapshots, or backfill/reconciliation jobs. No single TTL fits every business.

## 11. Structured State and Memory Cost

With N entities, G groups, and E retained event IDs, a simple model estimates footprint:

\[
Memory \approx N\cdot bytesPerEntity
       + G\cdot bytesPerAggregate
       + E\cdot bytesPerDedup
       + buffer/queue/overhead
\]

This is a **conceptual model**, not an exact Java heap formula. Actual sizes depend on object headers, Strings, map buckets, GC, partitions, serialization, and state replicas.

Just to visualize: if 2 million entity states actually measure 180 bytes each on average, that part alone is `360000000 bytes ≈ 343 MiB`, excluding dedup, aggregates, queues, other overhead, and GC headroom. Size RAM by **measuring under real workloads**, never treating 180 bytes as universal.

### 11.1. Hot-Key Updates

If 70% of events hit the same `(tenantId, region)`, the partition owning that key bottlenecks. Conditional optimizations:

- **Local pre-aggregation** when the operation is associative.
- Split aggregate keys into shards (`salt`) and re-merge, **only when ordering and old-contribution retraction are preserved**.
- Partition by **entity key** so updates/retractions for one order hit a single owner, then emit deltas to a `GroupKey` aggregation stage.
- Replace `long` sums with `BigDecimal`/`BigInteger` if overflow threatens and arithmetic rules require.

**Never salt `orderId` keys** when revisions must compare against one entity; splitting two versions of the same order across independent owners risks double-adding without seeing each other's state.

## 12. Keyed State and Distributed Processing

### 12.1. Partitioning by the Right Key

In distributed stream engines, keyed state resides on the worker owning that partition. To feed all revisions of an order to one state instance, **keyBy(OrderKey)** before building entity state, then **keyBy(GroupKey)** after emitting group deltas:

~~~mermaid
flowchart LR
    A["Event stream / partitions"] --> B["Validate + normalize"]
    B --> C["Partition by OrderKey"]
    C --> D["Entity state: version, old contribution"]
    D --> E["Emit delta (-old, +new)"]
    E --> F["Repartition by GroupKey"]
    F --> G["Aggregate state: sum, count"]
    G --> H["Upsert/changelog output"]
~~~

In a two-stage pipeline, one entity update can emit **two deltas**: subtract from old group, add to new group. Ensure emitting deltas, updating entity state, consuming deltas downstream, and sink checkpoints/commits stay **consistent** within engine bounds. Persisting one delta while losing the other breaks cross-group totals even when every map is bug-free.

### 12.2. Local State Is Not Automatically Shared Across Workers

A `HashMap` in worker A's JVM is invisible to worker B. During rebalances or scaling:

1. Finalize state and source positions at a coordinated checkpoint boundary.
2. Transfer key/partition ownership and state to the new worker.
3. Prevent the old worker from committing after losing ownership (fencing/epoch).
4. Restore and resume from the exact source position.
5. Verify no updates were lost or duplicated across handoff.

Stream engines provide state backends, repartitioning, and coordinated checkpoints; **exactly-once still depends on the specific connectors, sources, and sinks**. Never assume safety solely because `keyBy` is used.

### 12.3. Consistent Multi-Key Snapshots

`ConcurrentHashMap.compute` protects single-key updates in one JVM, not **two-key transactions** or atomic global snapshots. Moving an order from HCM to HN adjusts two group states; readers must never observe "deducted HCM but not yet added HN" as a committed report.

Use single-owner state with snapshot cuts, state-store transactions, or idempotent changelogs published at verified commit boundaries. In distributed streams, correctness also hinges on delta delivery and multi-stage checkpoint ordering.

## 13. Checkpoints, Replay, and Exactly-Once Are Related Concepts

A processor can receive events at least once (**at-least-once delivery**). After failures, sources may replay events while local state was either restored or not. Prevent double-counting via suitable mechanisms:

- **EventId dedup** in state within a pinned retention horizon.
- **Revision guards** on entity updates.
- **Idempotent upserts** at outputs by authoritative key.
- **Coordinated checkpoints/transactions** spanning source positions, operator state, and sinks where supported.

Example checkpoint state:

~~~text
source next offset  = 120
entity state        = DH01 version 3, deleted=true
aggregate A/HCM     = sum=0, count=1
dedup state         = event IDs within horizon
sink commit         = output version 19
~~~

After a crash, **restore all aligned parts**. If the source committed offset 120 while aggregate state reflects only 116, contributions from 117–119 are lost. If aggregate state already holds 117–119 while the reader rewinds to 116 without dedup/version guards, items get double-counted.

**Checkpoints must never overtake committed state/outputs.** Reading an event or queueing it is not safe completion. If the sink writes yet checkpoints fail to commit, replays must produce no duplicate side effects. Test transactions or idempotent sinks with fault injection right across that boundary.

## 14. Backpressure, Data Errors, and Rate Limits

If a source sends 1,000 events/s while a keyed operator processes 700 events/s, idealized backlog grows `300 events/s` under steady rates. An initially empty 3,000-slot queue fills in roughly **10 seconds** in this simplified model.

Bounded queues establish **backpressure**; they do not speed up pipelines by themselves. Never respond by growing queues infinitely or **dropping events** just to keep dashboard lag low.

Event errors arise across layers:

| Error | Example | Required Policy |
| --- | --- | --- |
| Schema/type | Non-numeric amount or missing key | Reject/quarantine with reason; never coerce to 0 |
| Duplicate ID, differing payload | E01 with two contents | Conflict, alert source/quarantine |
| Invalid revision | Zero or negative revision | Do not apply to state; classify error |
| Same revision, differing payload | Two conflicting states | Never randomly pick later arrival |
| Addition overflow | `long` exceeds bounds | Halt/emit error or upgrade numeric type per contract |
| State store failure | Read/write/checkpoint error | Safely retry from checkpoint, do not advance progress |
| Sink error | State updated yet unpublished | Recover/rewrite per commit protocol |
| Too-late event | Arrives after window state evicted | Side output, correction, or tracked discard per policy |

Never swallow bad events with `catch(Exception ignored)`. To move forward, confirm the event was **resolved** via a sufficiently durable error branch before advancing source progress past it.

## 15. Sum, Count, Mean, and Hard-to-Retract Operations

Aggregations vary widely in update/retraction cost:

| Aggregation | Suggested State | Add Value | Retract Old Value |
| --- | --- | --- | --- |
| Sum | `sum` | `sum += v` | `sum -= v` if old v known |
| Count | `count` | `count += 1` | `count -= 1` |
| Mean | `(sum,count)` | Update both | Retract both, then divide `sum/count` |
| Min/Max | Current extreme, optionally multiset | Update extreme | **Hard** if deleted value was the current extreme |
| Distinct count | ID set or estimator | Mark ID | Needs delete/multiplicity tracking; many sketches lack simple retraction |
| Top-K | Heap or ordered index | Insert candidate | Must find, update/remove, and backfill replacements |

**Storing only the average** cannot merge unequally sized groups. Keep `(sum,count)`, dividing only when `count > 0`. When `count = 0`, mean is **undefined**, never silently 0.

With `double`, varying addition order across partitions introduces rounding drift because binary floating point is non-associative. For currency, use **integer smallest units** with overflow checks or `BigDecimal/BigInteger`, rounding only at defined boundaries.

### 15.1. Merge Functions Must Match Algebra

For **non-overlapping** event sets and exact addition:

\[
(S_1,N_1)\oplus(S_2,N_2)
=(S_1+S_2,N_1+N_2)
\]

Associativity supports local pre-aggregation followed by distributed merging. Yet **mathematically valid merging does not remove duplicates**. If two partitions count the same event due to retries, `sum/count` still doubles.

For versioned entity state with retractions, merging is not simply summing all order images: first select **one active snapshot** or apply valid deltas exactly once.

## 16. Observing Stateful Pipelines in Production

Measure and tag metrics with `job/streamId`, source generation, partition, rule version, and checkpoints where appropriate:

| Metric | Question to Answer |
| --- | --- |
| `input_events_per_second` | How fast is the source feeding events? |
| `processed_events_per_second` | How many is the operator truly processing? |
| `source_lag` | How many events/bytes remain uncommitted? |
| `state_key_count` | How many entities/groups/windows sit in state? |
| `state_size_bytes` | How much RAM/disk is the state backend using? |
| `dedup_hits` | How many redeliveries were caught? |
| `stale_revision_count` | How many older events were prevented from overwriting? |
| `revision_conflict_count` | Are same-version conflicts occurring? |
| `retraction_count` | How often are prior contributions retracted? |
| `window_late_count` | How many late events arrive in event time? |
| `too_late_count` | How many events missed grace/retention? |
| `watermark_lag` | Event-time progress relative to source/processing? |
| `checkpoint_duration` / `checkpoint_age` | Are state and sources checkpointing quickly enough? |
| `queue_depth` / `backpressure_time` | Is downstream keeping pace? |
| `quarantine_count` / `sink_retry_count` | Are data errors or output retries happening? |
| `aggregate_reconciliation_error` | How far do sums/counts drift from reference snapshots? |

**Never watch throughput alone**: a pipeline can process 10,000 events/s yet compute wrong numbers if every revision adds as a brand-new order. Reconcile per entity key, per group, and against finalized snapshots whenever possible.

If `state_key_count` grows unboundedly despite closed windows, TTL or cleanup may be missing. If `watermark_lag` grows, inspect slow partitions or intermittent sources; configure engine idle-partition handling instead of forcibly advancing watermarks and dropping state.

## 17. Testing Correctness of Stateful Aggregation

### 17.1. Test Matrix

| Scenario | Pass Condition |
| --- | --- |
| Create new order | Sum increases by amount, count increases by 1 |
| Valid order with amount = 0 | Sum unchanged, count increases by 1 |
| Update amount in same region | Subtract old amount, add new; count unchanged |
| Move region | Subtract sum/count from old region, add to new |
| Delete/tombstone | Retract active contribution; older versions cannot resurrect |
| Same eventId, same payload | No-op, optionally increments duplicate metric |
| Same eventId, different payload | Conflict detected, never applied arbitrarily |
| Lower revision arriving late | Does not overwrite higher-revision state |
| Same revision, different payload | Reject/quarantine |
| Two tenants sharing orderId | Entities and aggregates stay isolated |
| Permuted order across versions | Final authoritative max-version wins regardless of arrival order |
| Late event inside open window | Updates window per event time |
| Too-late event past evicted state | Tracked late policy executes |
| Expired dedup TTL | Do not falsely promise infinite dedup |
| Crash recovery retry | Committed side effects are not doubled |
| Rebalance across workers | State/offsets and key ownership stay consistent |
| Multi-partition execution | Merged results accurate when non-overlapping |
| Sum exceeds `long` bounds | Overflow caught, no silent wrap-around |
| Full backpressure queue | Valid events never silently dropped |
| Re-run same source cut/rules | Business-key results match |

### 17.2. Critical Invariants

For reports where **each active, non-deleted order contributes exactly once**, verify:

1. **Sum of group counts** equals the count of active entity states, assuming disjoint groups covering the set.
2. **Sum of group sums** equals the sum of `amountCents` across active entities.
3. Each `OrderKey` has **at most one Current**; current revision never decreases on stale arrivals.
4. Each active entity contributes to **exactly one GroupKey** per current region.
5. Deleted entities contribute nothing to active groups, yet keep versions/tombstones per retention.
6. Replaying identical event IDs/payloads leaves `orders` and `totals` unchanged.
7. Conflicting same eventId/revision payloads never partially mutate state.
8. Moving regions keeps **tenant-wide** sum/count unchanged when amount stays unchanged.
9. Updating amounts yields new total equal to old total **minus old amount plus new amount**.
10. After checkpoint restore, identical source positions and state yield identical outcomes; operational metrics never substitute for correctness proof.

### 17.3. Illustrative Java Test

~~~java
// Place in a test method using KeyedStatefulAggregation.
var processor = new KeyedStatefulAggregation.Processor();
var key = new KeyedStatefulAggregation.OrderKey("A", "DH01");

var v1 = new KeyedStatefulAggregation.OrderUpdate(
        "E01", key, 1,
        java.time.Instant.parse("2026-11-29T09:00:00Z"),
        "HCM", 10000, false);
var v2 = new KeyedStatefulAggregation.OrderUpdate(
        "E02", key, 2,
        java.time.Instant.parse("2026-11-29T09:01:00Z"),
        "HN", 15000, false);
var deleted = new KeyedStatefulAggregation.OrderUpdate(
        "E03", key, 3,
        java.time.Instant.parse("2026-11-29T09:02:00Z"),
        "HN", 15000, true);

processor.onEvent(v1);
processor.onEvent(v2);
processor.onEvent(v2);      // Retry same event ID.
processor.onEvent(deleted);
processor.onEvent(v1);      // Retry after deletion.

if (!processor.snapshot().isEmpty()
        || !processor.current(key).deleted()
        || processor.current(key).revision() != 3L
        || processor.duplicateCount() != 2L) {
    throw new AssertionError("Wrong keyed state or replay behavior");
}
~~~

In real testing, add **property-based tests**, varied receipt orders, same-revision conflicts, arithmetic overflows, partition changes, simulated crashes, and checks that state/checkpoints/sinks share commit boundaries. The snippet above **demonstrates in-memory processor behavior**, not dedicated Content QA or system-wide exactly-once proof.

## 18. Self-Check Exercises

A stream pipeline handles orders for tenant T:

| Event | orderId | Revision | Region | amountCents | Status |
| --- | --- | ---: | --- | ---: | --- |
| E01 | DH01 | 1 | HCM | 10000 | Active |
| E02 | DH02 | 1 | HCM | 20000 | Active |
| E03 | DH01 | 2 | HN | 12000 | Active |
| E04 | DH02 | 2 | HCM | 20000 | Deleted |
| E05 | DH01 | 1 | HCM | 10000 | Active (late arrival) |

**Question 1.** After E01 and E02, what is the state of `(T,HCM)`? — `sum=30000,count=2`.

**Question 2.** When E03 arrives, do you simply add 12000 to HN and leave HCM untouched? — **No**. Retract DH01 from HCM (`-10000,-1`) and add to HN (`+12000,+1`). Then HCM is `(20000,1)` and HN is `(12000,1)`.

**Question 3.** When E04 deletes DH02, what remains in HCM? — `sum=0,count=0`, which can be pruned if empty. HN stays `(12000,1)`.

**Question 4.** E05 is revision 1 of DH01 arriving after revision 2. Should DH01 move back to HCM? — **No**. Stale revision 1 cannot beat revision 2 per source contract.

**Question 5.** If E05 reuses an already-processed `eventId` with the same payload, should it be added again? — **No**. Redelivery is a no-op. Same eventId with differing payload triggers conflict handling.

**Question 6.** If we must compute "event count every 5 minutes," is the active-order state above sufficient as-is? — **Insufficient**. You must define event unit, `eventTime`, `windowStart`, duplicates, and late-event handling.

**Question 7.** If dedup state keeps IDs for only 24 hours yet events can replay after 3 days, is duplicate prevention guaranteed? — **Not from that dedup state alone**. Adjust retention or pair with idempotent sinks/version guards and recovery mechanisms.

**Question 8.** A worker writes aggregate state then crashes before committing source offsets: what must happen on restart? — Restore from a consistent checkpoint and replay safely without re-adding already-published contributions. Requires a concrete state/checkpoint/sink protocol.

## 19. Keyed Aggregation Design Checklist

Before deploying keyed stateful aggregation, verify:

- **Grain:** Counting events, current entities, or windowed results?
- **Keys:** Do event IDs, entity keys, group keys, and window keys include tenant/source?
- **Updates:** Are events independent deltas, after-images, or before/after pairs? What do updates/deletes retract?
- **Versions:** Which source issues authoritative revisions? How are stale/conflicts handled?
- **Time:** Event time, ingestion time, watermarks, allowed lateness, and window boundaries?
- **State:** How long do entity, aggregate, and dedup states live, and where are they stored?
- **Resources:** Are RAM/disk limits, TTLs, hot keys, and backpressure accounted for?
- **Distribution:** Are key partitioning, owner handoffs, state snapshots, checkpoints, and sink commits aligned?
- **Correctness:** Are sum/count invariants, replays, late events, deletes, cross-tenant, and snapshot reconciliations tested?
- **Outputs:** Are outputs append, upsert, or changelog? Do consumers handle corrections properly?

**Conclusion:** **Keyed stateful aggregation** enables event-stream pipelines to update results continuously without re-scanning all history. Yet accuracy holds only when you properly separate **event keys, entity keys, aggregation keys, and window keys**, keep enough state to **add, update, and retract contributions**, and align **state with checkpoints, retention, and outputs**. With clear contracts and verified invariants, Java Collections/Stream API or distributed streaming platforms can aggregate reliably without drops, double-counts, or business-state regressions.
