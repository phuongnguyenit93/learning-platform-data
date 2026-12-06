# State Compatibility When Structures or Algorithms Change

> **Processing State · DATA_PROCESSING** — A data pipeline rarely keeps the same codebase forever. Today a system computes revenue from `PAID` events; tomorrow it must support refunds, add attributes, change group keys, or alter windowing logic. Meanwhile, batch and streaming pipelines may have persisted **processing state** from prior runs. **Not every old state can be read by a new program, and being readable does not guarantee accurate computation.** This lesson guides compatibility analysis, choosing between migration and recomputation, preserving idempotency, and reconciling results when upgrading data processing algorithms.

## 1. Learning Outcomes

After this lesson, you can:

1. Distinguish **serialization/format compatibility**, **schema/structural compatibility**, **semantic compatibility**, and **operational/recovery compatibility** of state.
2. Assess impact scope when changing field types, adding accumulators, altering group keys, modifying normalization, changing dedup algorithms, recomputing averages, or altering time windows.
3. Explain when **state V1 can migrate to V2**, when you must **recompute from raw/source events**, and when insufficient history prevents exact recovery.
4. Design Java 17 code with versioned state, state transition functions, and conditional migrations, using Collections/Stream API to cross-check against recomputed baselines.
5. Plan upgrades for batch, streaming, or distributed pipelines involving snapshots, checkpoints/savepoints, key mappings, state TTL, watermarks, replays, and idempotent sinks.
6. Establish pre-cutover verification checks and explicit rollback criteria to avoid overwriting unrecoverable state.

## 2. What Is Processing State?

In a **normalize → filter → transform → join → group → aggregate** pipeline, state is information the system must remember **across records or across executions** to keep computing accurately.

Examples:

- **Grouping state:** revenue totals, order counts, quantities, and valid-record counts by `(businessDate, region)`.
- **Deduplication state:** processed `eventId` sets or `eventId → fingerprint` maps to catch redeliveries and conflicts.
- **Window state:** per-interval accumulators, window closing marks, timers, and late-event tracking.
- **Join state:** records on both sides awaiting matches, reference snapshots, or effective-dated versions.
- **Extrema selection state:** minimum/maximum records; supporting cancellations or edits may require keeping runner-up candidates.
- **Operational state:** source progress/offsets, checkpoint metadata, result versions, and sink transaction records.

Not everything is the same kind of state. A local `HashMap` inside a one-shot Java Stream differs from **durable keyed state** in a streaming engine; business state differs from read-progress recovery state. When upgrading, you must know **exactly which components are stored, where, in what format, and how they restore**.

### 2.1. State Transition Model

Logic can be modeled as a function:

\[
(S_{t+1}, O_t)=F_v(S_t,E_t,C_v)
\]

Where:

- \(S_t\): state prior to processing a record/event;
- \(E_t\): the record/event and required metadata;
- \(C_v\): data contract, configuration, and rule version;
- \(F_v\): algorithm running at version `v`;
- \(S_{t+1}\): updated state;
- \(O_t\): emitted output, mutation, or error information.

When upgrading from `F1` to `F2`, the problem is not merely "reading V1 bytes into a V2 class." We must ensure the upgraded state **carries enough information to apply `F2` meaningfully**.

### 2.2. State Is Not Full History

For example, state `(count=2, sum=300)` could come from transactions `[100, 200]` or `[150, 150]`. From `(count, sum)` alone, the two original transactions cannot be reconstructed.

If the new algorithm needs the **median**, refund matching by `orderId`, or re-assigning regions by transaction timestamp, `count/sum` alone is **insufficient**. You need retained detailed records, changelogs/source events, or an evidence-backed rebuild strategy.

**Fundamental takeaway:** being able to *read state* does not equal being able to *recover lost information*.

## 3. Four Compatibility Layers to Verify

| Layer | Check Question | Examples |
|---|---|---|
| **1. Serialization / bytes** | Can the new program decode old checkpoint/state bytes? | Serializer layout changes, class names, schema registry, encoding |
| **2. Structure / schema** | Do old fields map cleanly to new fields with valid types and values? | Adding `refundedVnd`; widening `int` to `long`; renaming `total` |
| **3. Semantics / algorithm** | Does old state hold enough data for the new result definition? | Switching `gross` to `net`; switching UTC day keys to Vietnam business days |
| **4. Operations / recovery** | Do state, offsets, topology, sinks, and worker versions recover consistently? | Changing operator IDs, key partitions, TTL, checkpoints, commit protocols |

A change is **safe** only when every relevant layer is satisfied.

For example, adding a field to a Java `record`:

```java
record StateV1(long count, BigDecimal grossVnd) {}
record StateV2(long count, BigDecimal grossVnd,
               BigDecimal refundedVnd) {}
```

At the **Java source** level, adding a constructor parameter is easy. Yet if bytes were persisted with a position- or field-sensitive serializer, a V2 reader **may fail to decode** V1 snapshots. Even if the reader defaults `refundedVnd=0`, that is **semantically valid** only if zero eligible refunds existed before the upgrade. If historical refunds existed yet V1 ignored them, defaulting to 0 corrupts net reports.

### A Frequently Confused Term: "Backward Compatible"

In data systems, always specify **who reads whom**:

- **New reader reads old data/state:** commonly referred to as a form of backward compatibility.
- **Old reader reads new data/state:** commonly referred to as a form of forward compatibility.

Exact compatibility rules depend on the serialization format (Avro, Protobuf, JSON, custom serializers), default rules, field tags, schema IDs, and resolver behavior. **Never assume an engine's state serializer is automatically compatible just because another schema API supports defaults.**

## 4. Common Changes and How to Evaluate Them

| Change | Directly Migratable? | Conditions or Rationale |
|---|---|---|
| Add field with default | **Conditional** | Default must be semantically true across **all history**; serializer/reader must support it |
| Rename field | **Conditional** | Requires name/tag mapping and identical meaning; unreadable if format keys by old name |
| `int` → `long` | **Conditional** | Lossless widening, yet needs serializer/migration support and overflow checks in new logic |
| `long` cents → `BigDecimal` VND | **Conditional** | Units, scale, and domains must be defined; convert accurately without rounding |
| `BigDecimal` → `double` | **Risky** | Risks decimal precision loss; never use implicitly for currency |
| Add `refundSum` total | **Conditional** | Defaulting 0 holds only if prior history had zero eligible refunds or was reconciled |
| Rename variables/methods without changing format or meaning | **Usually no data change** | Still verify operator mapping and recovery mechanics |
| `COUNT` → `COUNT(DISTINCT orderId)` | **Usually no** | Old `count` discarded the `orderId` set and cannot recover distinct counts |
| `AVG` → weighted average | **Usually no** | `sum/count` lacks weight totals and `sum(value*weight)` |
| `SUM/COUNT` → exact median/percentile | **Usually no** | Old state lacks distribution detail |
| Change key `region` to `(region, channel)` | **Usually no** | Regional totals cannot split by channel once `channel` was discarded |
| Change UTC day key → `ZoneId` local day | **Usually no** | One UTC day total may split across two local days |
| `eventId` → `(orderId,version)` for dedup | **Strictly conditional** | Needs historical mapping, versions, conflict handling, retention; `Set<eventId>` is insufficient |
| Change 5-min window → 15-min window | **Conditional** | Non-overlapping 5-min windows can merge **if** anchors, scopes, lateness rules, and state match; does not generalize to sliding/session |
| Change TTL from 7 days → 1 day | **Semantic risk** | Can break dedup/replay protection or late-data joins |
| Change job/topology/operator IDs | **Engine-dependent** | Verify state/savepoint/checkpoint mapping rules for the engine and connectors |

**Decision rule:** a migration is valid only when you can state **the old inputs, the mapping rules, preserved invariants, and what information is unrecoverable**. A parser finishing without errors is not proof that business numbers are right.

## 5. Hard Example: Switching Group Keys from UTC Day to Business Day

Suppose V1 groups orders by `LocalDate` in UTC, while V2 requires dates in `Asia/Ho_Chi_Minh`.

Two events:

| eventId | occurredAt (UTC) | UTC Date | Vietnam Date | Amount |
|---|---|---|---|---:|
| E01 | 2026-11-01T16:50:00Z | 2026-11-01 | 2026-11-01 | 100000 |
| E02 | 2026-11-01T17:10:00Z | 2026-11-01 | 2026-11-02 | 200000 |

State V1:

```text
key=(2026-11-01 UTC, North)
sum=300000
count=2
```

Correct State V2 must be:

```text
key=(2026-11-01 Asia/Ho_Chi_Minh, North)
sum=100000
count=1

key=(2026-11-02 Asia/Ho_Chi_Minh, North)
sum=200000
count=1
```

From **one total `300000` and count `2`**, you **cannot tell** how much occurred before versus after 17:00Z. You cannot simply "rename the key" `2026-11-01` and call migration done.

If old state retained **per-event `Instant`s**, you can regroup from details. Otherwise, **replay the raw/event log** at the proper scope and version. If history already aged out of retention, admit **exact reconstruction is impossible** or pick a cutover date with business-approved transitional reporting rules.

### A Tiny Code Change Can Change Semantics

Even if code only changes:

```java
// V1: UTC day
LocalDate dayV1 = event.occurredAt()
    .atZone(ZoneOffset.UTC).toLocalDate();

// V2: Vietnam business day
LocalDate dayV2 = event.occurredAt()
    .atZone(ZoneId.of("Asia/Ho_Chi_Minh")).toLocalDate();
```

the **state keys have changed meaning**. Monetary types and serializer bytes may look untouched, yet **reports break** if old state is restored under old keys.

## 6. Choosing Among State Upgrade Strategies

```mermaid
flowchart TB
    A["Schema or algorithm changes"] --> B{"Does State V1 hold enough info<br/>for V2's meaning?"}
    B -->|"Yes"| C{"Can Reader V2 decode<br/>V1's format?"}
    C -->|"Yes, verified"| D["Controlled restore/migration"]
    C -->|"No"| E["Convert state format<br/>or run migration tool"]
    B -->|"No"| F{"Is full raw/event log<br/>at matching version available?"}
    F -->|"Yes"| G["Rebuild/replay with V2<br/>and reconcile"]
    F -->|"No"| H["Cannot recover exactly;<br/>needs business fallback plan"]
    D --> I["Compare outputs + canary/shadow"]
    E --> I
    G --> I
    I --> J["Cutover with consistent<br/>sink/offsets"]
```

### 6.1. Keep State, Upgrade Code Only

Works when state schemas and algorithms remain **unchanged**, or changes are confirmed engine-compatible.

For instance, changing log formatting or refactoring a `filter` implementation without altering business outcomes, keys, serializers, TTL, snapshots, or operator mappings.

Even when seemingly simple, still:

- Compare outputs on identical test snapshots/events.
- Confirm state readers and operator identifiers.
- Verify no unintended shifts in key normalization, `null` handling, or event ordering.

### 6.2. Direct V1 → V2 Migration

Works when a **deterministic mapping** exists between old and new state. For example, `totalCents: long` to `totalVnd: BigDecimal` at `100 cents = 1 currency unit`, or adding a counter proven historically 0 under a verified contract.

Migration requires:

1. Reading with the **exact V1 reader**.
2. Validating schema IDs, contract versions, value domains, and constraints.
3. Transforming to V2 via an explicit function checking overflow and units.
4. Writing under **V2's serializer** with source/snapshot version metadata.
5. Reconciling on boundary cases and permitted test datasets.

Never patch checkpoint bytes manually by swapping class names; state formats embed serializer metadata, partitions, timers, checksums, and backend-specific layouts.

### 6.3. Recompute from Source (*Rebuild / Replay*)

Needed when the new algorithm requires data discarded by old state—such as switching `SUM` to `COUNT DISTINCT`, changing timezone-based keys, or recalculating historical refunds.

Ensure:

- Raw/event logs cover the **required time span and granularity** without retention gaps.
- Parsing rules, IDs, order/versions, timezones, reference tables, and data contracts can be reproduced.
- Duplicates, updates/cancellations, and late arrivals follow V2 semantics.
- Rewriting outputs does not double-write or corrupt live user-facing sinks.
- You can reconcile **expected algorithmic differences** separately from unexpected discrepancies.

Replay is not just "hit rerun" if sources or reference data changed. Exact reproducibility requires pinned **snapshots/versions** and documented exception rules.

### 6.4. Parallel Run (*Shadow / Dual-Run*)

Run V1 and V2 over **identical source data** during validation, writing V2 to a **separate** sink/database or unpublished namespace.

Compare per key and version:

- Input, invalid, duplicate, and unmatched counts.
- Group counts, output row counts, and monetary totals.
- Expected semantic deltas (e.g., `gross` vs. `net`) via reconciliation formulas.
- Lag, watermarks, state size, checkpoint duration, and resource usage.

**Never write two undistinguished streams into one production sink.** If dual-writing, enforce output keys, versions, and explicit publishing permissions.

## 7. Java 17: Migrating Revenue State V1 to V2 When Adding Refunds

This example intentionally picks a change **migratable under verified preconditions**:

- **V1** handles only `PAID` events, storing `paidCount`, `grossVnd`, and processed `eventId` trails.
- **V2** adds `refundedVnd` and computes `netVnd = grossVnd - refundedVnd`. Each `REFUND` event is a separate entry with a positive amount; it does not overwrite a `PAID` record.
- **Critical precondition:** during the entire pre-upgrade period, **no eligible refund events occurred**. Under that condition, initializing `refundedVnd=0` is valid.
- **Demo scope:** a fixed reporting group, e.g., `(2026-11-01, North)`; group keys, timezones, VND units, and event fingerprinting **do not change**. For multiple groups, migrate each keyed state under the same preconditions.

If refunds occurred before the upgrade and V1 dropped them, you **must not** set `refundedVnd=0` and claim accurate migration. Backfill/replay those refunds or choose another strategy.

### 7.1. Difference Between "State Types" and "Policies"

| Component | V1 | V2 | What to Verify |
|---|---|---|---|
| Payment count | `paidCount` | `paidCount` | Identical definition for counting `PAID` |
| Payment gross | `grossVnd` | `grossVnd` | VND, valid records, consistent dedup |
| Refunds | Not stored | `refundedVnd` | Defaultable to 0 **only if historical refunds are absent** |
| Deduplication | `eventId → fingerprint` | Same rule preserved | Never re-accept old events post-cutover |
| Net amount | Absent | `grossVnd - refundedVnd` | Clear semantics for refund entries |
| Key, zone, window | Fixed | Preserved | If key/zone changes, demo migration is insufficient |

The fingerprint here is an illustrative canonical string, **not a cryptographic hash**. Real systems must store and control normalization, fingerprint algorithm versions, and uniqueness scopes.

### 7.2. Standalone Java 17 Program

```java
import java.math.BigDecimal;
import java.util.*;

public class StateCompatibilityDemo {
    enum Kind { PAID, REFUND }

    // Each Event belongs to the same (day, region) group in this demo.
    record Event(String eventId, String orderId, Kind kind,
                 BigDecimal amountVnd) {
        Event {
            eventId = normalizeId(eventId);
            orderId = normalizeId(orderId);
            Objects.requireNonNull(kind, "kind");
            Objects.requireNonNull(amountVnd, "amountVnd");
            if (amountVnd.signum() <= 0
                    || amountVnd.stripTrailingZeros().scale() > 0) {
                throw new IllegalArgumentException("INVALID_AMOUNT_VND");
            }
        }
    }

    record StateV1(long paidCount, BigDecimal grossVnd,
                   Map<String, String> fingerprintByEventId) {
        StateV1 {
            Objects.requireNonNull(grossVnd);
            fingerprintByEventId = Map.copyOf(fingerprintByEventId);
        }

        static StateV1 empty() {
            return new StateV1(0L, BigDecimal.ZERO, Map.of());
        }
    }

    record StateV2(long paidCount, BigDecimal grossVnd,
                   BigDecimal refundedVnd,
                   Map<String, String> fingerprintByEventId) {
        StateV2 {
            Objects.requireNonNull(grossVnd);
            Objects.requireNonNull(refundedVnd);
            fingerprintByEventId = Map.copyOf(fingerprintByEventId);
        }

        static StateV2 empty() {
            return new StateV2(
                0L, BigDecimal.ZERO, BigDecimal.ZERO, Map.of());
        }

        BigDecimal netVnd() {
            return grossVnd.subtract(refundedVnd);
        }
    }

    static String normalizeId(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("MISSING_ID");
        }
        return value.strip().toUpperCase(Locale.ROOT);
    }

    static String fingerprint(Event event) {
        return event.orderId() + "|" + event.kind().name()
            + "|" + event.amountVnd()
                .stripTrailingZeros().toPlainString();
    }

    static void checkExisting(
        Map<String, String> seen, Event event
    ) {
        String old = seen.get(event.eventId());
        if (old != null && !old.equals(fingerprint(event))) {
            throw new IllegalStateException(
                "CONFLICTING_EVENT_ID: " + event.eventId());
        }
    }

    // V1 understands only PAID. Returns new state without mutating caller's.
    static StateV1 applyV1(StateV1 state, Event event) {
        if (event.kind() != Kind.PAID) {
            throw new IllegalArgumentException(
                "V1_ONLY_SUPPORTS_PAID");
        }
        checkExisting(state.fingerprintByEventId(), event);

        if (state.fingerprintByEventId()
                .containsKey(event.eventId())) {
            return state; // identical redelivery, do not double-count
        }

        Map<String, String> seen =
            new HashMap<>(state.fingerprintByEventId());
        seen.put(event.eventId(), fingerprint(event));

        return new StateV1(
            Math.addExact(state.paidCount(), 1L),
            state.grossVnd().add(event.amountVnd()),
            seen);
    }

    // Valid only when V1 contract guarantees zero historical refunds.
    static StateV2 migratePaidOnly(StateV1 oldState) {
        return new StateV2(
            oldState.paidCount(),
            oldState.grossVnd(),
            BigDecimal.ZERO,
            oldState.fingerprintByEventId());
    }

    // V2 accepts PAID and REFUND using the same eventId definition.
    static StateV2 applyV2(StateV2 state, Event event) {
        checkExisting(state.fingerprintByEventId(), event);

        if (state.fingerprintByEventId()
                .containsKey(event.eventId())) {
            return state;
        }

        Map<String, String> seen =
            new HashMap<>(state.fingerprintByEventId());
        seen.put(event.eventId(), fingerprint(event));

        if (event.kind() == Kind.PAID) {
            return new StateV2(
                Math.addExact(state.paidCount(), 1L),
                state.grossVnd().add(event.amountVnd()),
                state.refundedVnd(), seen);
        }
        return new StateV2(
            state.paidCount(),
            state.grossVnd(),
            state.refundedVnd().add(event.amountVnd()),
            seen);
    }

    // Compare monetary amounts with compareTo to ignore BigDecimal scale.
    static boolean sameBusinessState(StateV2 a, StateV2 b) {
        return a.paidCount() == b.paidCount()
            && a.grossVnd().compareTo(b.grossVnd()) == 0
            && a.refundedVnd().compareTo(b.refundedVnd()) == 0
            && a.fingerprintByEventId()
                .equals(b.fingerprintByEventId());
    }

    static Event event(String id, String order, Kind kind, String vnd) {
        return new Event(id, order, kind, new BigDecimal(vnd));
    }

    public static void main(String[] args) {
        Event e01 = event("E01", "O-101", Kind.PAID, "120000");
        Event e02 = event(" E02 ", "O-102", Kind.PAID, "80000");
        Event e03 = event("E03", "O-103", Kind.PAID, "50000");
        Event r01 = event("R01", "O-101", Kind.REFUND, "20000");

        // Snapshot V1 after processing 2 PAID events.
        StateV1 old = StateV1.empty();
        for (Event event : List.of(e01, e02)) {
            old = applyV1(old, event);
        }

        // Migration happens right at the checkpoint/cutover boundary.
        StateV2 upgraded = migratePaidOnly(old);

        // E02 is redelivered post-upgrade; E03 and R01 are new events.
        for (Event event : List.of(e02, e03, r01)) {
            upgraded = applyV2(upgraded, event);
        }

        // Independent check: replay entire history from empty V2 state.
        StateV2 replayed = StateV2.empty();
        for (Event event :
                List.of(e01, e02, e02, e03, r01)) {
            replayed = applyV2(replayed, event);
        }

        System.out.printf("V1 paid=%d gross=%s seen=%d%n",
            old.paidCount(), old.grossVnd().toPlainString(),
            old.fingerprintByEventId().size());

        System.out.printf(
            "MIGRATED paid=%d gross=%s refund=%s net=%s seen=%d%n",
            upgraded.paidCount(),
            upgraded.grossVnd().toPlainString(),
            upgraded.refundedVnd().toPlainString(),
            upgraded.netVnd().toPlainString(),
            upgraded.fingerprintByEventId().size());

        System.out.printf(
            "REPLAY paid=%d gross=%s refund=%s net=%s seen=%d%n",
            replayed.paidCount(),
            replayed.grossVnd().toPlainString(),
            replayed.refundedVnd().toPlainString(),
            replayed.netVnd().toPlainString(),
            replayed.fingerprintByEventId().size());

        System.out.println(
            "BUSINESS_STATE_EQUAL="
            + sameBusinessState(upgraded, replayed));
    }
}
```

### 7.3. Expected Output

```text
V1 paid=2 gross=200000 seen=2
MIGRATED paid=3 gross=250000 refund=20000 net=230000 seen=4
REPLAY paid=3 gross=250000 refund=20000 net=230000 seen=4
BUSINESS_STATE_EQUAL=true
```

**Explanation:**

- `E01` and `E02` contributed **200000 VND** to V1; both IDs are preserved to block duplicates after the upgrade.
- `migratePaidOnly` retains `paidCount=2`, `gross=200000`, the fingerprint map, and initializes `refund=0` under the **verified precondition**.
- `E02` arriving again post-cutover is recognized as a duplicate and **does not add another 80000**.
- `E03` increments paid count to 3, `gross=250000`.
- `R01` adds a `20000` refund entry, making `net=230000`; `paidCount` stays 3 because it counts **payment events**, not "currently unrefunded orders."
- Replaying the same history through V2 from scratch matches in counts, amounts, and fingerprint sets.

**Critical limitation:** this proves conversion logic **in Java memory**, not automatic compatibility of checkpoint serializers or snapshots in any streaming engine. Never just add a field to a class and assume an engine will read legacy state properly.

### 7.4. When Is This Migration Strategy No Longer Valid?

1. **V1 encountered refunds and dropped them:** old state lacks refund totals → requires source replay or backfill.
2. **V1 kept only `Set<eventId>`, V2 compares fingerprints for conflicts:** recognizes "seen" yet cannot check differing payloads; requires history or a transition policy.
3. **V1 stored `grossVnd` in cents while V2 expects VND:** must convert units accurately rather than keeping raw numbers.
4. **V1 grouped by UTC, V2 by local timezone:** must regroup from individual transactions/`Instant`s if state only holds daily sums.
5. **V2 must cap refunds at each order's paid amount:** V1 held only an overall sum without per-order payment history; must add a ledger/per-order state or rebuild.
6. **Event identity changed:** if old `eventId` identified messages while V2 uses `(orderId,version)`, old ID maps cannot enforce the new dedup rule.
7. **Same ID moves to a different group key after an edit:** per-`GroupKey` dedup risks counting in both groups; requires update/retraction handling and a consistent ID scope.

## 8. State Compatibility with Group Keys, Windows, and Timers

For a streaming pipeline, **state is more than just values**. Conceptually:

```text
StateIdentity = (
    operatorId,
    stateName,
    keySerializer,
    key,
    namespace / window,
    stateValueSerializer
)

StateContents = (
    aggregates,
    dedupKeys,
    pendingJoinRecords,
    timers,
    retentionMetadata
)
```

This is a **mental model**, not a universal engine format. Engines organize keys/namespaces, timers, and operators differently in their state backends.

### 8.1. Changing Keys Changes Partitioned Data Structures

V1:

```text
key = customerId
state = sumRevenue
```

V2:

```text
key = (customerId, currency)
state = sumRevenue
```

If V1 summed USD and VND together, V1 lacks the detail to split into per-currency sums. Changing key serialization cannot untangle commingled numbers. You must replay records retaining `currency` under proper filtering/conversion rules.

If moving from `(region, channel)` to `region` with associative sums, you **can** merge sub-groups when disjoint under identical units and rules. Being able to collapse from finer keys to coarser keys **does not mean** you can expand in reverse.

### 8.2. Changing Windowing Algorithms

A window is defined not only by length, but also by:

- Event time vs. processing time.
- Window alignment anchor and timezone.
- Tumbling, sliding, or session window.
- Half-open boundaries, allowed lateness, and closing behavior.
- Triggers, timers, retention, and update/retraction policies.

For example, **aligned, non-overlapping** 5-minute tumbling windows can merge into 15-minute windows via `SUM`/`COUNT` if all constituent windows exist and late-event rules haven't changed. A 15-minute window cannot split into three 5-minute windows from a single total.

Switching to **session windows** based on inactivity gaps generally cannot be recomputed accurately from tumbling totals that discarded individual event timestamps.

### 8.3. TTL, Watermarks, and Timers Also Carry Semantics

- **TTL** decides when old state is evicted. Shrinking TTL can cause replays to be treated as new or cause late joins to miss matches.
- **Watermarks** express estimated event-time progress and govern window emissions; changing watermark policies can change which records count.
- **Timers/triggers** govern when outputs emit or revise. Restoring aggregates without their timers can prevent windows from ever publishing on schedule.
- **Source/event-log retention** is the hard physical bound on replayability—not just an engine setting.

Evaluate state alongside **time metadata and read progress**, rather than checking only `sum` and `count`.

## 9. Upgrading Deduplication or Join State

### 9.1. Dedup State Must Fit the New Key

Suppose V1 kept:

```text
seenEventIds = {E01, E02, E03}
```

V2 wants to deduplicate by `(orderId, version)`. From `Set<eventId>` alone, you cannot derive each event's `orderId` and `version` once discarded.

Options:

- Replay logs containing `eventId/orderId/version` to rebuild new state.
- Migrate using a trustworthy mapping table **persisted at the matching version**, checking for conflicts.
- Cut over at an explicit boundary and enforce **both identification policies** during a transition period; document bounds and late-arrival risks for old events.
- If history is unavailable, never promise lifetime dedup under the new key.

**Sink idempotency keys** also need review when keys change. If V1 keyed by `eventId` and V2 keys by `(orderId,version)`, previously written outputs may re-write under a different key, creating unwanted duplicates.

### 9.2. Join State and Reference Versions

V1 may join against a customer's **current region**; V2 switches to **the region effective at transaction time**. If old state stored only `customerId → currentRegion` without `validFrom/validTo` history, past orders cannot be retroactively re-assigned regions.

Furthermore, changing a reference table from **one row per customer** to **multiple versions per customer** shifts cardinality from N:1 to N:M if the join still matches solely on `customerId`. Post-join totals can multiply. Update both temporal predicates and uniqueness checks—not just record schemas.

In stream–stream joins, state holds unmatched records and expiration timers. Changing windows or TTL requires handling **currently buffered records** at cutover; migrating final aggregates alone is insufficient.

## 10. Checkpoints, Savepoints, and Reality About Compatibility

A **checkpoint** is typically an automatic recovery point bundling state and aligned progress per engine rules. A **savepoint** in some platforms is an operator-initiated snapshot for upgrades/migrations. However, **names, formats, and guarantees vary by engine and version**.

Never claim generally that:

- All checkpoints are portable across engines or versions.
- Serializers or operator IDs can be changed freely and still restore.
- Checkpoints hold complete historical raw events.
- Restoring state guarantees every database, HTTP API, or sink committed exactly once.
- One state backend can read another backend's raw bytes without dedicated tooling.

For safe upgrades, consult your running engine's docs and actual behavior regarding **serializer compatibility, operator identity, key-group/partition mapping, state backends, window/timer state, source offsets, and sink transactions**.

### Pre-Restore Technical Checklist

| Item to Verify | Question to Answer |
|---|---|
| Serializer | Can the V2 reader decode V1 bytes, or is a converter tool needed? |
| Key/namespace | Do old keys and windows map cleanly onto new keys? |
| Operator topology | Do operator names/IDs and state names still bind to the right state? |
| Version | Which snapshot version, run, and contract produced it? |
| Source progress | Which state corresponds to the committed offsets/sequences? |
| Timers & watermarks | How do late events, timers, and window closures behave post-restore? |
| Sink | Could V1 and V2 double-write or overwrite shared namespaces? |
| Rollback | Are the V1 snapshot and V1 reader/processor redeployable? |

Never test only with empty state: a pipeline starting cleanly from zero **proves nothing** about restoring from real legacy checkpoints.

## 11. Verifiable Upgrade Process

A phased general procedure:

### Phase A — Design and Classify Changes

1. **Freeze V1 contract:** document keys, value schemas, serializers, source offsets, windows/timezones, dedup, state TTL, and sinks.
2. **Specify V2:** which fields, algorithms, metrics, and reference tables change?
3. **Build compatibility matrix:** classify each state as preserve, migrate, restructure, or replay.
4. **Verify source recoverability:** do raw/event logs cover required history and metadata?
5. **Define reconciliation formulas:** which differences are expected (e.g., V2 net is lower than V1 gross by total refunds)?

### Phase B — Prepare and Test

6. Take a **verified** V1 snapshot; record version metadata and checksums if applicable.
7. Test the V2 reader/migration on a **copy**, never overwriting the original snapshot.
8. Run replay/shadow jobs on identical inputs, comparing per-key state and outputs.
9. Test edge cases: `null`s, malformed rows, duplicates, same-ID payload conflicts, late events, deletes/updates, open windows, and large-state groups.
10. Measure memory/CPU budgets, restore duration, state footprint, lag, and backpressure.

### Phase C — Cutover

11. Pick an auditable cutover boundary: offset/sequence, checkpoint/savepoint, or business cutoff.
12. Stop/drain the legacy writer per engine mechanics, preventing **two version-blind consumers from publishing concurrently**.
13. Restore or build V2 state via the tested path; ensure zero gaps between snapshot and V2's resume point.
14. Run reconciliation invariants, gating output publication on defined quality thresholds.
15. Publish V2 to sinks using explicit keys/namespaces/`resultVersion`; preserve V1 audit trails and rollback procedures.

### Phase D — Post-Cutover

16. Monitor counts, sums, invalids, duplicates, unmatched joins, state growth, checkpoint failures, watermark lag, and sink errors.
17. Reconcile key groups across multiple cycles to spot drift or late data.
18. Delete V1 snapshots/state only per approved retention policies once rollback/replay is no longer needed or alternatives exist.

**Rollback is not always "redeploy the old binary."** If V2 persisted state under a new schema or wrote outputs incompatible with V1, the V1 binary may fail to read it. Keep **an untouched V1 snapshot**, record matching offsets, and plan how to handle events V2 already processed in the interim.

## 12. Reconciling Before Enabling a New Algorithm

### 12.1. Compare V1 and V2 Under Their True Definitions

Do not expect `grossV1 == netV2` once V2 adds refunds. Proper reconciliation:

\[
\mathrm{netV2}=\mathrm{grossV2}-\mathrm{refundV2}
\]

and when historical `refund=0` is proven:

\[
\mathrm{grossV1}=\mathrm{grossV2\_at\_cutover},
\qquad
\mathrm{paidCountV1}=\mathrm{paidCountV2\_at\_cutover}.
\]

After processing additional events:

\[
\mathrm{grossV2}
=\mathrm{grossV1}+\sum\mathrm{PAID}_{\text{new}},
\qquad
\mathrm{refundV2}
=\sum\mathrm{REFUND}_{\text{processed}}.
\]

In the demo:

```text
before cutover: paidCount=2, gross=200000, seen=2
after cutover : paidCount=3, gross=250000, refund=20000
                net=230000, seen=4

2 old PAID + 1 new PAID + 1 new REFUND
= 4 distinct eventIds

A redelivered E02 leaves paidCount/gross/seen unchanged.
```

This reconciles **one reporting group** without parse errors, missed joins, or retroactive adjustments. Real pipelines must reconcile per `GroupKey` across all pipeline branches.

### 12.2. Minimum Counters and Metrics

| Metric | Why It Is Needed |
|---|---|
| `input_events`, `valid_events`, `invalid_events` | Detect parser/schema shifts dropping records |
| `duplicates`, `conflicting_event_ids` | Verify dedup state and keys post-migration |
| `paid_count`, `refund_count` | Confirm intended business logic changes |
| `gross_sum`, `refund_sum`, `net_sum` | Reconcile monetary amounts per definition |
| `matched`, `unmatched`, join row expansion | Detect reference snapshot or cardinality shifts |
| `group_count`, added/missing groups | Spot rekeying, timezone, or window shifts |
| `state_keys`, `state_bytes`, timer counts | Catch missing state migrations or abnormal growth |
| `watermark_lag`, `consumer_lag`, `checkpoint_duration` | Spot slow recovery or late data |
| `sink_write_conflicts`, `result_version` | Catch V1/V2 concurrent writes or retry duplicates |
| `source_snapshot_id`, `contract_version`, `algorithm_version` | Reproduce and explain discrepancies |

Where financial records must never vanish, enforce reconciliation gates **before publishing**. For intentional changes, differing group counts or totals may be valid—yet require a **V2 rule-based explanation**, never a vague "difference within tolerance."

### 12.3. Mandatory Tests

1. **Empty and populated V1 schemas:** load empty, single-key, and multi-key state; check nulls, defaults, and versions.
2. **Numeric boundaries:** `int` to `long`, `long` to `BigDecimal`, huge totals, negative numbers, high-precision decimals.
3. **Post-restore duplicates:** event already in V1 arrives again; V2 totals must stay unchanged.
4. **Post-restore conflicts:** same `eventId` with differing payload must raise conflict rather than silently adopting the new one.
5. **Replay equivalence:** compare migration + new events against full V2 replay across history under **valid migration preconditions**.
6. **Key changes:** UTC vs. Vietnam dates near midnight; never reassign old daily totals without detail.
7. **Window changes:** `[start,end)` bounds, late events, open windows, and pending timers.
8. **Updates/deletes:** refunds or edits reduce/compensate old outputs accurately without double-counting.
9. **Worker scaling:** verify partition/key-group mappings, skew, and state completeness post-rescale.
10. **Mid-cutover failures:** crash after state writes yet before/after sink commits; confirm idempotency and recovery.
11. **Shadow outputs:** V1 and V2 write to distinct namespaces without contaminating production data.
12. **Rollback:** restart compatible binaries from preserved V1 snapshots, realign source progress, and block bad publishes.

## 13. Batch, Streaming, and Distributed: Where Do They Differ?

| Aspect | Batch | Streaming | Distributed |
|---|---|---|---|
| **State boundary** | Snapshot/chunk/run, sometimes rerun from start | Continuous per-key/window state and offsets | State split across workers/partitions |
| **Schema upgrade** | Can re-read raw batch if still available | Must restore from checkpoints/savepoints or replay | Requires consistent state mapping and serializers across nodes |
| **Algorithm upgrade** | Rebuild reports on V2 snapshot | Replay history/changelog and handle late data | Requires key-aligned partitioning/combining post-change |
| **Reconciliation** | Compare by `runId`/snapshot | Compare by window, watermark, offset, result version | Compare by partition, key group, and global totals |
| **Failure blast radius** | May emit bad report / rerun batch | May keep accumulating corrupt state over time | Errors propagate via shuffles, retries, and multiple sinks |
| **Resource constraints** | CPU, RAM, disk spill, snapshot size | State TTL, watermark lag, checkpoints, backpressure | Shuffles, skew, network, rescaling, recovery |

### 13.1. Batch Does Not Mean Always Stateless

A batch job may persist intermediate results, lookup caches, chunk checkpoints, or per-key `Map` totals for crash recovery. Switching algorithms mid-run while reusing old accumulators mixes **two rule versions**. Pin run/snapshot boundaries and either rerun completely or migrate with verified correctness.

### 13.2. Streaming Has No Default "Data Finished"

Results may publish repeatedly per window. When switching algorithms, decide how to handle **currently open windows**, **published windows still within lateness bounds**, and **TTL-expired windows**.

A controlled rollout might restrict V2 to windows after a cutoff timestamp while historical periods stay under V1. When users compare pre- and post-cutoff metrics, disclose **differing metric definitions** rather than pretending the series is uniform.

### 13.3. Distributed Adds Partitioning and Shared-State Challenges

If V1 partitioned by `customerId` and V2 partitions by `(region,windowStart)`, old state cannot move by raw file placement—it must repartition by the **new key**. For aggregated state, rekeying may be **impossible** if old keys discarded attributes needed by new keys.

Single-JVM `parallelStream()` provides neither durable state migration, checkpoints, source recovery protocols, timers, nor transactional sinks. Pure Java functions like `applyV2` and `migratePaidOnly` excel at testing **logic**, while orchestration layers must manage serializers, repartitioning, checkpoints, and publication.

## 14. Example State Versioning Contract

To avoid relying solely on class names, define metadata (conceptual example, not a mandatory engine schema):

```yaml
stateSchemaVersion: 2
algorithmVersion: "revenue-net-v2"
contractVersion: "sales-v3"
sourceSnapshotId: "orders-snapshot-2026-11-01"
referenceSnapshotId: "customers-ref-2026-11-01"
reportingZone: "Asia/Ho_Chi_Minh"
groupKeyDefinition: "businessDate,region"
unit: "VND"
dedupKeyDefinition: "sourceSystem,eventId"
windowDefinition: "daily-business-zone"
migration:
  fromSchemaVersion: 1
  precondition: "historical-refunds-absent"
  method: "paid-only-v1-to-v2"
```

**Meaning:** metadata helps **detect** mismatches and verify preconditions; it does not magically make a migration correct. In production, store snapshot IDs, serializer versions, operator IDs, checkpoint IDs, sink transactions, and cutover timestamps per your platform.

When `precondition` cannot be proven from trustworthy sources, never rely on a comment string to permit automatic upgrades. Enforce it as a **verifiable hard constraint** or switch to rebuild/replay.

## 15. Common Misconceptions

- **"Adding a field with a default is automatically compatible"**: defaults may satisfy types while violating historical business truth.
- **"Checkpoint loads cleanly means numbers are right"**: serializer compatibility does not prove algorithmic compatibility.
- **"Renaming `sum` to `net` completes the upgrade"**: gross does not automatically account for refunds.
- **"Changing timezone only changes display"**: if timezone forms date keys, grouping outcomes change too.
- **"Having `SUM` lets us compute median or `COUNT DISTINCT`"**: old aggregation likely discarded required detail.
- **"Changing `Key` automatically re-routes state"**: repartitioning may need raw events to regroup.
- **"Saving only new state without keeping V1 snapshots is fine"**: rollback becomes impossible.
- **"Checkpoints hold all historical events"**: checkpoints normally hold state/progress, not raw event logs.
- **"Running V1 and V2 in parallel writing to one table is safe"**: risks duplicates or overwriting conflicting metric definitions.
- **"Changing TTL never alters results"**: duplicates or late events past TTL can be miscalculated.
- **"Dedup state only ever needs a `Set`"**: same-`eventId` payload conflicts and key changes may need fingerprints/versions.
- **"Having exactly-once means external APIs execute once"**: verify source, state, sink, and retry boundaries.
- **"Missing historical fields can just default to 0"**: defaults cannot replace lost records.
- **"Checking only the global revenue total suffices"**: opposing regional/daily errors can cancel out; check **per key**.
- **"Java tests passing on fresh state are enough"**: test **restoring from genuine old state** and verify end-to-end.

## 16. Questions and Practice Exercises

1. V1 stores `(count,sum)`, while V2 wants an exact median. Why can't you migrate from those two numbers? What source data is needed to recompute?
2. V1 groups revenue in UTC, V2 in `Asia/Ho_Chi_Minh`. Use two events at `16:50Z` and `17:10Z` to prove renaming date keys is wrong.
3. V1 state `long totalCents` changes to V2 `BigDecimal totalVnd`. Write the exact conversion function, detailing overflow, scale, and unit checks.
4. If V1 dropped refund events while V2 needs net revenue, can you set `refundedVnd=0`? What evidence is required before cutover?
5. After restoring, `E02` arrives again with the same fingerprint. Explain why `applyV2` keeps state unchanged. What happens if the same ID carries a different amount?
6. Why might changing dedup keys from `eventId` to `(orderId,version)` force a replay even when the serializer can still decode `Set<String>`?
7. A pipeline computes averages via `(sum,count)`, and V2 switches to weighted averages. Identify what intermediate data is missing for direct migration.
8. When changing 5-minute tumbling windows to 15-minute windows, under what conditions can old state be merged? When is replay mandatory?
9. Why can pending join records and their timers break recovery even when `SUM` totals migrated properly?
10. Design a canary checklist: which record counts, state keys, sink versions, lags, checkpoints, and algorithm-delta checks must be reconciled?
11. V2 is writing to a table V1 still reads. What versioning/namespace or cutover strategy prevents mixing metrics?
12. Write a Java test building V1 from `E01/E02`, migrating, then processing `E02/E03/R01`; compare against full V2 replay and assert `net=230000`.
13. If raw logs for a period expired yet you want to repartition by a per-transaction attribute, state the practical limits instead of assuming recovery is possible.
14. Create a table defining state contracts for three cases: **keep as-is**, **migratable**, and **mandatory rebuild**, stating preconditions and rollback strategy for each.

**Key Takeaway:** State compatibility is more than decoding classes or bytes. A sound upgrade ensures **types, keys, windows, serializers, algorithms, business semantics, source progress, and sinks** stay aligned. When old state retains enough detail, migrate conditionally with reconciliation; when detail is lost, **replay/rebuild from retained sources** or explicitly acknowledge recovery limits. In `DATA_PROCESSING`, separating state transition logic from I/O, tracking versions/snapshots, preparing rollbacks, and reconciling per group keep Java Collections/Stream API, batch, streaming, and distributed pipelines accurate across changes.
