# Keeping the First, Last, or Highest-Version Record

## 1. Selecting a Representative Record Is a Business Decision

In the **DATA_PROCESSING** module, pipelines typically read data from files, databases, APIs, or event streams, then normalize, filter, transform, join, group, and aggregate using Java Collections and the Stream API. An entity such as an order can appear multiple times due to data redelivery, status updates, job reruns, network errors, or late-arriving events. Before aggregating, you must decide **which rows represent the same entity** and **which row is kept**.

For example, three records with the same `orderId = "DH01"`:

| Source Appearance Order | Version (`revision`) | Business Time | Total Amount (thousand VND) |
| ---: | ---: | --- | ---: |
| 10 | 1 | 09:00 | 100 |
| 11 | 3 | 09:30 | 130 |
| 12 | 2 | 09:15 | 120 |

Given the same three-row set:

- **Keep first by source order:** picks revision 1 (100).
- **Keep last by source order:** picks revision 2 (120).
- **Keep highest version:** picks revision 3 (130).
- **Keep record with latest business time:** also picks revision 3 in this example, yet that is **a fourth criterion**, not always synonymous with “last.”

If the pipeline sums all three rows, revenue becomes 350 instead of one order state. If it arbitrarily keeps the last row, a late-arriving old update can overwrite the newer state. You must explicitly agree on the **grouping key**, **record selection rule**, and **authoritative order** before coding.

> **Lesson goal:** understand when to use first-wins, last-wins, or highest-version strategies; build deterministic selectors, handle conflicts, and verify results across batch, streaming, or distributed execution.

## 2. Distinguishing Copies, Revisions, and Entities

The term “duplicate” often masks three different situations:

| Situation | Example | Usually Appropriate Handling |
| --- | --- | --- |
| **Physical copy of the same event** | Event `E17` delivered twice due to retry | Deduplicate by `eventId` or source identifier; produce no second side effect |
| **Two versions of the same entity** | Order `DH01` has revision 1 then revision 2 | Pick representative via first/last/max-version rule, or store history if needed |
| **Two distinct valid events** | Order `DH01` has “picked up” and “delivered” events | Do not collapse events if the problem tracks state-transition history |

The **grain** of observation must be defined first. A “one row per order” report can use key `orderId`; a “one row per delivery attempt” metric can use `deliveryAttemptId`; an event log typically uses `eventId`. Grouping by `orderId` on a history table does not mean all events are duplicates to be deleted.

For instance, a multi-tenant system may reuse code `DH01` across different tenants. The entity key must then be `(tenantId, orderId)`; taking only `orderId` will mistakenly merge unrelated orders. Conversely, a field like `region` may change across revisions and is usually **not** included in the key identifying the same order.

### 2.1. Three Questions to Answer Before Deduplicating

1. **Duplicate by which key?** Event key, entity key, or a key combined with period/version?
2. **First/last by what?** Deterministic appearance order in a snapshot, log offset, source sequence number, `eventTime`, or `ingestedAt`?
3. **Which record wins on equal version or timestamp?** Accept copies with identical payloads, reject conflicting payloads, or apply a business-approved tie-breaker?

Knowing only “keep the first row” or “keep the last row” without defining **which row is first/last** is not enough to form a processing contract.

## 3. Three Strategies and Their Meanings

### 3.1. Keep the First Record (First Wins)

For an entity key `k`, suppose each row has a source sequence number `sourceSequence`. **First wins** selects the row with the smallest `sourceSequence`:

\[
first(k) = \operatorname*{arg\,min}_{r:\,key(r)=k}
               sourceSequence(r)
\]

This can be appropriate when business rules require keeping the **initial registration**, **first accepted event**, or **value at creation time**. However, it is unsuitable for building the current state of an updated order: subsequent valid changes would be ignored.

With Java `Stream`:

~~~java
// Valid only when input is a List preserving committed source order
// and we want the first element matching the key.
Optional<OrderEvent> first = events.stream()
        .filter(e -> e.orderId().equals("DH01"))
        .findFirst();
~~~

`findFirst()` follows the **encounter order** of an ordered stream. If the source is a `HashSet`, an unordered parallel read, or data from multiple partitions without a total order, “first” can vary. It is better to have a source-supplied `sourceSequence` and select `min` by that field.

If the source **does not guarantee order** among rows sharing a key, first wins cannot automatically produce reproducible results just by turning a `List` into a stream.

### 3.2. Keep the Last Record (Last Wins)

**Last wins by source order** selects the row with the largest `sourceSequence`:

\[
last(k) = \operatorname*{arg\,max}_{r:\,key(r)=k}
              sourceSequence(r)
\]

This fits when the source guarantees updates for the same key are written in **authoritative order**, such as an ordered per-key log that never re-emits stale state as a new update. If the source only reflects **arrival order**, a late-arriving lower revision can still become the last row and regress state.

**Do not equate three kinds of “last”:**

- **Last in list:** the final element in a `List`.
- **Last by source:** the event with the highest position/sequence in a deterministically ordered source.
- **Latest by business time:** the record with the largest `eventTime`, with tie-breaking rules for equal timestamps.

In a delivery stream, an event occurring at 09:15 may arrive **after** an event at 09:30 due to slow connectivity. Last-by-arrival and max-by-event-time yield different results. The contract must state which one answers the business question.

### 3.3. Keep the Highest Version (Max-Version Wins)

If each entity update carries a **monotonically increasing revision** issued by an authoritative source system, select:

\[
maxVersion(k) = \operatorname*{arg\,max}_{r:\,key(r)=k}
                   version(r)
\]

This strategy is usually suited for building **current state** from out-of-order versions. In the opening example, revision 3 beats revision 2 even though revision 2 arrives later.

Essential conditions:

- Version must have clear meaning and scope: does it increment **per entity**, or system-wide? Does version reset when recreating an entity?
- If different systems concurrently write modifications, define who has authority to issue versions and how concurrent updates are resolved. You cannot assume version numbers from two independent sources are comparable.
- **Same key and same version with differing payloads is a conflict**, not “two identical duplicates.” Without a contract rule to resolve conflicts, reject or quarantine for inspection.
- **Tombstones/deletes** must also participate in version selection. If revision 4 is a delete command, filtering out delete records *before* selecting max-version can resurrect stale revision 3.

If the source does not supply reliable versions, you may need `eventTime`, log ordering, a global sequence, or another conflict resolution mechanism. **Do not arbitrarily treat ingestion time as a business version.**

### 3.4. Quick Decision Table

| Goal | Typical Criterion | Risks to Control |
| --- | --- | --- |
| Keep initially recorded info | First by source sequence | Ignores valid updates |
| Take final operation of a per-key ordered log | Last by source sequence | Late-arriving stale events or source duplicates |
| Build current state when updates arrive out of order | Max-version from authoritative source | Same version with conflicting payloads; tombstone handling |
| Find event occurring latest | Max-event-time with tie-breaker key | Clock skew, timestamp ties, late events |
| Count unique events | Dedup by `eventId` | Must not collapse distinct events merely due to same `orderId` |

## 4. Running Scenario: Orders with Late Updates

Suppose a snapshot of order events comes from **a single log with unique, increasing source sequence numbers**. Each row has `sourceSequence`, `revision`, `occurredAt`, `region`, `amountCents`, and `deleted`. Order IDs are treated as unique within the example's source; money is stored in **minor units** to avoid floating-point errors.

| sourceSequence | orderId | revision | occurredAt (UTC) | amountCents | deleted | Notes |
| ---: | --- | ---: | --- | ---: | --- | --- |
| 10 | DH01 | 1 | 20/11 09:00 | 10000 | false | Initial order creation |
| 11 | DH01 | 3 | 20/11 09:30 | 13000 | false | Latest update by revision |
| 12 | DH01 | 2 | 20/11 09:15 | 12000 | false | Older update received late |
| 20 | DH02 | 1 | 20/11 10:00 | 5000 | false | First record |
| 21 | DH02 | 1 | 20/11 10:00 | 5000 | false | Redelivery with same revision, same payload |
| 30 | DH03 | 1 | 20/11 11:00 | 9000 | false | Active record |
| 31 | DH03 | 2 | 20/11 11:30 | 9000 | true | Version marked deleted |

All seven rows have `region = "HCM"` in the example and are already normalized. There are **7 physical rows**, **6 unique `(orderId, revision)` pairs**, and **3 `orderId`s**.

Results of each strategy:

| orderId | First by sequence | Last by sequence | Max-version |
| --- | --- | --- | --- |
| DH01 | revision 1, 10000 | revision 2, 12000 | **revision 3, 13000** |
| DH02 | revision 1 at position 20 | revision 1 at position 21 | revision 1; pick canonical copy |
| DH03 | revision 1, active | revision 2, **deleted=true** | revision 2, **deleted=true** |

If the problem is **building the latest state snapshot**, max-version is chosen for this dataset. When summing `amountCents` of **active** orders, you must **select the version first, then exclude records marked deleted**: `DH01 = 13000`, `DH02 = 5000`, `DH03` is deleted. The total is **18000 cents**. Summing all 7 rows or filtering tombstones before version selection risks corrupting the report.

Notice how **the representative for DH02** is chosen: both deliveries have the same version and payload, but different source positions. When choosing max-version, add a deterministic tie-breaker rule (e.g., choose the smaller `sourceSequence`). Which copy is picked does not alter business data here, yet keeps output metadata from changing randomly across runs.

## 5. Defining the Record Selection Contract

Before writing code, specify:

| Contract Component | Illustrative Value | Purpose |
| --- | --- | --- |
| Output grain | One representative record per `orderId` | No multiple revisions of the same order remain |
| Entity key | Normalized `orderId`, unique within source | Defines grouping scope |
| Revision key | `(orderId, revision)` | Identifies the same revision |
| Source order | Increasing and unique `sourceSequence` in snapshot | Basis for first/last |
| Conflict rule | Same revision key, different payload → **reject/quarantine** | Avoids arbitrarily choosing an unauthoritative record |
| Tie-breaker rule | On equal revision and identical payload, prefer smaller sequence | Yields deterministic output |
| Delete flag | Tombstones participate in selection; filter only when projecting active records | Prevents resurrecting deleted data |
| Data scope | Source snapshot or committed offset set | Reproducible results |
| Rule version | `dedupRuleVersion` and source schema/version | Distinguishes retries from recomputing under new rules |
| Output quality | Rows read, duplicates, revisions, keys, conflicts | Reconciles drops/duplicates |

Across multiple partitions, `sourceSequence` in the example must be an **authoritative total order** or a per-key order provided by the source. A standalone Kafka offset **is ordered only within one partition**; never compare an offset from partition 0 with an offset from partition 1 to conclude which event is “last” system-wide. You can use `(topic, partition, offset)` to identify an event, but that triple does not itself establish business order across partitions.

### Key Invariants

- After selection, the number of representative records is at most the number of unique entity keys.
- Each key has **one** selected record, with an explicit tombstone policy.
- First selection picks the **smallest** source order in the group; last picks the **largest**; max-version picks the **highest** version.
- For the same key and version, valid copies must have consistent payloads. On conflict, the stage halts/quarantines per contract.
- Changing in-memory iteration order must not alter the result once comparison order and tie-breakers are fixed.
- Do not discard raw source rows needed for auditing or reconstructing history if traceability is required.

## 6. Java 17: Three Strategies Using `Comparator` and the Stream API

The following example uses Java 17. It fixes `sourceSequence` as a unique total order of **a closed log snapshot**. Two records sharing `(orderId, version)` are treated as a valid redelivery only when their **business payload matches**. Here the payload consists of business time, region code, amount, and delete flag; `sourceSequence` is transport metadata and does not participate in payload comparison.

~~~java
import java.time.Instant;
import java.util.*;
import java.util.function.Function;
import java.util.stream.Collectors;

public final class SelectOrderRevision {
    private SelectOrderRevision() {}

    public enum Choice { FIRST, LAST, HIGHEST_VERSION }

    public record Event(
            String orderId,
            long version,
            Instant occurredAt,
            long sourceSequence,
            String region,
            long amountCents,
            boolean deleted) {}

    private record RevisionKey(String orderId, long version) {}

    private record Payload(
            Instant occurredAt, String region,
            long amountCents, boolean deleted) {}

    // Guard source assumptions before choosing a representative.
    private static Collection<Event> validateAndDedupSource(
            List<Event> input) {

        Map<Long, Event> bySourceSequence = new HashMap<>();
        Map<RevisionKey, Payload> byRevision = new HashMap<>();

        for (Event e : input) {
            Objects.requireNonNull(e, "event");
            if (e.orderId() == null || e.orderId().isBlank()
                    || e.version() <= 0
                    || e.sourceSequence() < 0
                    || e.occurredAt() == null
                    || e.region() == null || e.region().isBlank()
                    || e.amountCents() < 0) {
                throw new IllegalArgumentException("Invalid event: " + e);
            }

            // Rereading the exact event at the same position creates no new event.
            Event atPosition =
                    bySourceSequence.putIfAbsent(e.sourceSequence(), e);
            if (atPosition != null && !atPosition.equals(e)) {
                throw new IllegalArgumentException(
                        "Conflicting source sequence: " + e.sourceSequence());
            }

            // Same entity/version must carry the same business content.
            RevisionKey key = new RevisionKey(e.orderId(), e.version());
            Payload payload = new Payload(
                    e.occurredAt(), e.region(),
                    e.amountCents(), e.deleted());
            Payload earlier = byRevision.putIfAbsent(key, payload);
            if (earlier != null && !earlier.equals(payload)) {
                throw new IllegalArgumentException(
                        "Conflicting revision: " + key);
            }
        }
        return bySourceSequence.values();
    }

    private static Comparator<Event> ranking(Choice choice) {
        return switch (choice) {
            // Best record is the one with the smallest sequence.
            case FIRST -> Comparator
                    .comparingLong(Event::sourceSequence)
                    .reversed();

            // Best record is the one with the largest sequence.
            case LAST -> Comparator
                    .comparingLong(Event::sourceSequence);

            // Highest version wins; if version and payload match,
            // choose smaller sequence for deterministic tie-breaking.
            case HIGHEST_VERSION -> Comparator
                    .comparingLong(Event::version)
                    .thenComparing(Comparator
                            .comparingLong(Event::sourceSequence)
                            .reversed());
        };
    }

    public static SortedMap<String, Event> select(
            List<Event> input, Choice choice) {

        Objects.requireNonNull(input, "input");
        Objects.requireNonNull(choice, "choice");

        Comparator<Event> rank = ranking(choice);
        SortedMap<String, Event> selected =
                validateAndDedupSource(input).stream()
                .collect(Collectors.toMap(
                        Event::orderId,
                        Function.identity(),
                        (a, b) -> rank.compare(a, b) >= 0 ? a : b,
                        TreeMap::new));

        return Collections.unmodifiableSortedMap(selected);
    }

    public static long activeAmountCents(
            SortedMap<String, Event> selected) {
        return selected.values().stream()
                .filter(e -> !e.deleted()) // Filter only after selection.
                .mapToLong(Event::amountCents)
                .sum();
    }

    public static void main(String[] args) {
        Instant t0900 = Instant.parse("2026-11-20T09:00:00Z");
        Instant t0915 = Instant.parse("2026-11-20T09:15:00Z");
        Instant t0930 = Instant.parse("2026-11-20T09:30:00Z");
        Instant t1000 = Instant.parse("2026-11-20T10:00:00Z");
        Instant t1100 = Instant.parse("2026-11-20T11:00:00Z");
        Instant t1130 = Instant.parse("2026-11-20T11:30:00Z");

        List<Event> source = List.of(
                new Event("DH01", 1, t0900, 10, "HCM", 10000, false),
                new Event("DH01", 3, t0930, 11, "HCM", 13000, false),
                new Event("DH01", 2, t0915, 12, "HCM", 12000, false),
                new Event("DH02", 1, t1000, 20, "HCM", 5000, false),
                new Event("DH02", 1, t1000, 21, "HCM", 5000, false),
                new Event("DH03", 1, t1100, 30, "HCM", 9000, false),
                new Event("DH03", 2, t1130, 31, "HCM", 9000, true));

        for (Choice choice : Choice.values()) {
            SortedMap<String, Event> result = select(source, choice);
            System.out.println(choice + ": " + result.values().stream()
                    .map(e -> e.orderId() + "=v" + e.version()
                            + "@" + e.sourceSequence())
                    .toList());
        }

        var current = select(source, Choice.HIGHEST_VERSION);
        System.out.println(activeAmountCents(current)); // 18000
    }
}
~~~

### 6.1. Explaining How the Selector Works

- `validateAndDedupSource` validates data and removes **identical rereads at the same `sourceSequence`**. A redelivery at a **different source position** with the same revision and payload still exists physically; it does not increase the entity count in the output.
- `ranking(FIRST)` reverses the sequence comparator so `rank.compare(a,b) >= 0` chooses the **lower sequence**. `LAST` chooses the higher sequence.
- `ranking(HIGHEST_VERSION)` prefers the highest version. If two rows share the same version and payload, it selects the smaller source position as a tie-breaker. If the same version has differing payloads, the code **throws an error before selection**.
- `Collectors.toMap` groups by `orderId` and uses a deterministic winner function driven by the comparator. The result is a `TreeMap` for stable iteration by `orderId`; **map key order does not decide which record wins**.
- `activeAmountCents` excludes tombstones **only after** choosing records by strategy. When deletion is represented by the latest revision, this order prevents “resurrecting” an older record.

Expected output:

~~~text
FIRST:           [DH01=v1@10, DH02=v1@20, DH03=v1@30]
LAST:            [DH01=v2@12, DH02=v1@21, DH03=v2@31]
HIGHEST_VERSION: [DH01=v3@11, DH02=v1@20, DH03=v2@31]
18000
~~~

**Intentional limitations of the example:** `Event` requires all fields even for tombstones; many real-world CDC systems emit tombstones with minimal or null payloads. In those cases, design dedicated event schemas and delete handling. `sourceSequence` must be unique and ordered within the selected dataset; when reading multiple independent logs, those numbers cannot be used directly as a unified order. The code does not write to a database, manage checkpoints, or guarantee idempotent sink writes; those responsibilities belong to the pipeline's operational contract.

### 6.2. Why Not Use a Simple Merge Function?

These two idioms look concise but are error-prone:

~~~java
// (a, b) -> a: keeps the first encountered record when merging.
// (a, b) -> b: keeps the last encountered record when merging.
Map<String, Event> result = source.stream()
        .collect(Collectors.toMap(
                Event::orderId,
                Function.identity(),
                (a, b) -> b));
~~~

If you have only a sequential `List` and the contract defines **the `List`'s order as authoritative**, `(a,b) -> b` can satisfy last wins. However, with inputs read from a `HashMap`, `unordered()`, multiple partitioned sources, or merges across workers, encounter order can change. A rerun might retain a different record without any business data changing. When reproducibility is needed, externalize order **into a field with clear provenance** and compare explicitly.

## 7. Select Before or After Normalize, Filter, and Join?

### 7.1. Normalized Keys and Duplicate Detection

If `orderId` is allowed to have surrounding whitespace, `" DH01 "` and `"DH01"` can represent the same entity **only when the contract permits that normalization**. Conversely, arbitrarily changing case or removing hyphens can merge two distinct IDs. Keep both the raw source key and normalized key when auditing conflicts.

**Do not use the entire record as the entity deduplication key** if the goal is “one selected revision per `orderId`”: two revisions with differing content will never be equal. Likewise, do not use only `orderId` to deduplicate events when change history must be preserved.

### 7.2. Filter Status After Selection

Suppose `DH03` has active revision 1 and tombstone revision 2. If you write:

~~~java
// Wrong if the goal is to build current state:
source.stream()
        .filter(e -> !e.deleted())
        .collect(/* select highest version */);
~~~

then revision 2 is dropped too early; revision 1 may be kept as if the order were never deleted. To build the latest state snapshot, **include tombstones during revision selection**, then decide whether to project the entity in the active list.

Similarly, if an older order version has `status = ACTIVE` while a newer version has `status = CANCELLED`, filtering `ACTIVE` before choosing max-version will leave a cancelled order in the report. Clarify whether the metric measures **current state** or **all events that were ever ACTIVE**; the two questions require different processing orders.

### 7.3. Deduplicate Before Join and Aggregate

If an order has three revisions and a region table has two effective versions, joining directly can produce six rows. Aggregating `SUM(amount)` will be multiplied, even though the addition itself is accurate. For a current-state report:

1. Normalize and validate schema/keys.
2. Deduplicate physical repeats and handle revision conflicts.
3. Select one effective record per entity per contract.
4. Apply tombstone, status, and business filters.
5. Join reference tables at the right version or effective timestamp.
6. `GroupBy` and aggregate, verifying row counts and invariants.

For a statistic like “number of updates per day,” **do not collapse valid revisions**: deduplicate repeats by `eventId`, while retaining every distinct update event. Step ordering must follow **the grain of the output**.

## 8. Batch, Streaming, and Distributed Processing

### 8.1. Batch: Reproducible Results

Batch jobs usually process a finite dataset, grouping by `orderId` to pick a record. For deterministic reruns, fix:

- Source snapshot/manifest, schema, and lookup-table versions.
- Entity key, normalization rule version, and first/last/max-version strategy.
- Authoritative ordering field, tie-breaker rules, and conflict handling.
- Time range, tombstone policy, and output version.

When rerunning on the same data, selection must be **invariant to read-order permutations** if the contract relies on `sourceSequence` or `version` rather than encounter order. If input data changes due to a backfill, the new output may legitimately differ and should receive a new publication version.

### 8.2. Streaming: Out-of-Order Updates and State Retention

Streaming typically uses **at-least-once delivery**, meaning events can arrive again after retries or restarts. Under max-version, keyed state can store `maxVersion` and the selected payload. A lower-version event arriving later must be recognized as **stale** without overwriting current state; equal version with identical payload is a duplicate; equal version with differing payload becomes a conflict.

Conceptual per-entity logic:

~~~text
event.version > state.version
    -> update state with event (including tombstones)

event.version == state.version and payload matches
    -> leave state unchanged (duplicate)

event.version == state.version and payload differs
    -> detect conflict, quarantine/alert

event.version < state.version
    -> stale event; do not overwrite current state
~~~

Under **first wins**, keyed state retains the smallest sequence; under **last wins**, it retains the largest sequence under the agreed order. If the source lacks a stable total order, “first/last received” can depend on scheduling and retries. Decide whether provisional results may be revised when late records arrive.

Long-term state retention faces memory limits. If a 24-hour TTL expires and forgets a seen key, a duplicate arriving after 48 hours may be treated as new. Thus, **dedup capability is guaranteed only within the committed retention/state window**. For event-time windows, specify window key, `eventTime`, watermark, allowed lateness, and update policy when late events appear. Watermarks **do not replace** versions or event IDs.

### 8.3. Distributed: Merge Rules Must Be Worker-Order Independent

When multiple partitions execute in parallel, the order in which workers finish is nondeterministic. A merge `(a,b) -> b` based on result arrival order can alter the retained record depending on execution timing. If the winner is chosen using **a stable total order**, intermediate sets can be merged in any order and still produce the same outcome.

For example, max-version with a deterministic tie-breaker allows computing a local best per partition and then taking the **max under the same comparator** across local winners. However, detection of **conflicting payloads at the same version** must be preserved across partitions; keeping only a local representative while dropping conflict info can hide errors forever. Partition by entity key and check conflicts in one place, or add a global reconciliation stage.

If `sourceSequence` order is meaningful **only within each partition**, do not merge by comparing disconnected offset numbers. Require a source-provided per-key sequence or another business rule. During repartitioning, rebalancing, or retries, checkpoints must align with dedup state and source positions; never re-consume an event and add revenue a second time.

**Backpressure** and downstream errors must not alter selection criteria. If the representative store is slow, workers may throttle ingestion, checkpoint at the proper boundary, or route bad events to quarantine per contract; never silently drop revisions that are “inconvenient to process.”

## 9. Verifying Data, Outputs, and Errors

### 9.1. Test Matrix

| Scenario | Expected Outcome |
| --- | --- |
| Key appears only once | All three strategies keep that row |
| Same `orderId`, multiple revisions | First/last/max-version select accurately by source/version |
| Old update arrives late | Last-by-arrival may differ from max-version; do not equate them |
| Same `sourceSequence` and identical payload | Can be treated as rereading the same position |
| Same `sourceSequence` but differing payload | Reject source conflict |
| Same `orderId + revision`, identical payload, different sequence | Recognized as valid redelivery; select by strategy and tie-breaker |
| Same `orderId + revision`, differing payload | Error or quarantine per contract |
| Highest revision is a tombstone | Do not resurrect old revision when projecting state |
| Two tenants share `orderId` | Do not merge if the true key is `(tenantId, orderId)` |
| Record missing key or invalid version | Do not silently select; route to error handling |
| Reversed `List` order | Same result when using authoritative sequence/version |
| Parallel execution or changed partitioning | Same representative under stable total comparator |
| State TTL expires then redelivery arrives | Reflects exact dedup limits; assess duplicate risk |
| Replay after crash | No duplicate updates/additions in sink; state and checkpoint consistent |
| Count states after selection | Order count and total amount not multiplied by revisions |

### 9.2. Reconciliation Counts to Measure

For the dataset in Section 4:

\[
N_{\text{physical}} = 7,\quad
N_{\text{unique revisions}} = 6,\quad
N_{\text{entity keys}} = 3
\]

Under max-version:

\[
N_{\text{selected}} = 3,\quad
N_{\text{active}} = 2,\quad
N_{\text{deleted}} = 1
\]

Verify `N_selected = N_active + N_deleted` in the snapshot when each entity has one representative, and `N_selected = N_entity keys` if every valid key retains a representative, including tombstones. Also log `duplicateDeliveryCount`, `conflictingRevisionCount`, stale-dropped count, deleted count, and source version.

**Do not treat row-count reduction after dedup as the sole measure of success.** A pipeline can reduce 7 rows to 3 while still keeping the wrong revision for `DH01` or resurrecting `DH03`. Verify **correct keys, correct winners, correct business statuses, and correct post-selection aggregates**.

### 9.3. Property-Based Testing

For every valid, conflict-free input set:

- **Permutation:** reordering elements does not alter selected records when the criterion is authoritative sequence/version.
- **Chunking:** splitting input into groups and merging with the same comparator does not alter the winner; conflict detection must be preserved.
- **Idempotent rereads:** replaying exact events (same ID/sequence and payload) does not alter the representative set.
- **Max-version monotonicity:** adding a revision *lower* than the selected one must not change current state; adding a valid higher revision updates the result.
- **Tombstone:** after selecting a highest-version delete revision, older active records must not appear in the current-state report.
- **Rerun:** same source cut and rule version yield identical output; sink does not append duplicates on retry.

An illustrative check on the Java code above:

~~~java
import java.util.*;

List<SelectOrderRevision.Event> reordered =
        new ArrayList<>(source);
Collections.reverse(reordered);

for (SelectOrderRevision.Choice choice
        : SelectOrderRevision.Choice.values()) {
    var original = SelectOrderRevision.select(source, choice);
    var reversed = SelectOrderRevision.select(reordered, choice);
    if (!original.equals(reversed)) {
        throw new AssertionError("Non-deterministic choice: " + choice);
    }
}

var selected = SelectOrderRevision.select(
        source, SelectOrderRevision.Choice.HIGHEST_VERSION);
if (selected.get("DH01").version() != 3
        || !selected.get("DH03").deleted()) {
    throw new AssertionError("Wrong winning revision");
}
~~~

This snippet belongs inside a method where `source` is declared as in Section 6; in production projects, implement it with a testing framework and broader test data. Add same-revision conflict cases and window/state conditions if the pipeline runs in streaming mode.

## 10. Common Implementation Pitfalls

**Using `distinct()` to pick the latest version.** `Stream.distinct()` relies on `equals()/hashCode()`, typically removing identical rows rather than **picking the highest version per entity key**. For records containing both version and amount, two distinct revisions remain two distinct elements. Define a grouping key and an appropriate comparator or collector.

**Using `(old, current) -> current` on order-unstable sources.** Under distributed execution or sources without deterministic encounter order, the winner can vary across runs. Compare by authoritative sequence/version instead.

**Assuming a higher version always wins even across incompatible sources.** Independent revision numbers do not form a global order. Establish a cross-source merge contract or an arbitration system.

**Filtering out delete records before determining latest state.** This resurrects older versions. Tombstones must participate in selection before deciding visible output.

**Grouping by the wrong ID grain.** Two valid deliveries of the same order collapse into one if the needed grain is delivery attempt; two tenants merge if `tenantId` is missing from the key.

**Automatically picking one payload when the same version conflicts.** Picking by “arrived last” can hide source bugs and produce varying results on retry. Detect and resolve conflicts per approved policy.

**Assuming in-memory dedup prevents duplicate writes.** If a crash happens after writing to the sink but before checkpointing, the same event can rerun. Use upsert/idempotent sinks, transactions, or proper commit boundaries.

**Not explicitly bounding state retention.** Once dedup state expires by TTL, old events can still return. Align TTL with source retry duration, latency, and log retention.

## 11. Self-Check Exercises

A system tracking order `DH09` receives the following rows ordered by `sourceSequence`:

| Sequence | Revision | Status | Business Time |
| ---: | ---: | --- | --- |
| 50 | 1 | CREATED | 08:00 |
| 51 | 4 | SHIPPED | 09:30 |
| 52 | 3 | PACKED | 09:00 |
| 53 | 4 | SHIPPED | 09:30 |

Assume both revision 4 rows have identical payloads and all data is valid.

**Question 1:** Which row does first-by-sequence select? — **Revision 1 at sequence 50**.

**Question 2:** Which row does last-by-sequence select? — **Revision 4 at sequence 53**, even though it is a redelivery of existing content.

**Question 3:** Which row does max-version select? — **Revision 4**; if the tie-breaker chooses the smallest sequence among same-version duplicates, it selects **sequence 51**.

**Question 4:** If row at sequence 53 has the same revision 4 yet status `CANCELLED` instead of `SHIPPED`, how should it be handled? — **Same-revision conflict**. Do not automatically pick 53; handle via a source- and business-confirmed resolution path.

**Question 5:** If revision 5 is a tombstone arriving late, what is required to build current state? — Include the tombstone in max-version selection, then emit deleted status or exclude it from the active list. Do not filter tombstones before selection.

**Question 6:** If the problem counts state transitions from `CREATED` to `PACKED` to `SHIPPED`, can all rows be collapsed into one before counting? — **No**. That is **event-history analysis**, requiring retention of valid state transitions while deduplicating only redeliveries by event or revision identity.

When designing a **deduplication** step, lock down **which entities count as one, which field defines first/last, which version source is authoritative, how conflicts and tombstones are handled, and whether results remain reproducible after retries**. Only when those rules are captured in contracts and tests can Java Stream, batch, streaming, or distributed pipelines remove duplicates while preserving accurate history and business state.
