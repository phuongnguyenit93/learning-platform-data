# Provisional Results, Updated Results, and Finalization Timing

> **Time and Windows · DATA_PROCESSING** — In stream processing, data is often **incomplete** when computation begins. A revenue window might display early as 150,000 VND, increase to 170,000 VND when a delayed transaction arrives, and then be **finalized under a time policy**. Adding each publication together as new transactions doubles revenue; declaring "final" too soon drops valid transactions. This lesson builds a model for **provisional**, **updated/corrected**, and **finalized** results in normalization, filtering, transformation, joining, grouping, and aggregation pipelines using Java Collections/Stream API, while connecting batch, streaming, distributed processing, state, watermarks, backpressure, failures, and reconciliation.

## 1. Learning Objectives

After this lesson, you can:

1. Explain why a displayed result is **not automatically complete**, even when `SUM` or `COUNT` is exact over already-received records.
2. Distinguish **provisional results**, **updates before window close**, **corrections after event-time emission**, and **policy-finalized results**.
3. Clearly define **event time**, **processing time**, **watermark**, **trigger**, **allowed lateness**, **state retention/TTL**, and **business period close** without using them interchangeably.
4. Structure each output as a record with a **group/window key, version, and publication state** so sinks expose only the current version.
5. Write a Java 17 simulation of 5-minute windows with **early emissions, updates, late-event corrections, and finalization**, plus reconciliation checks.
6. Choose among **upserts**, **changelogs/retractions**, **staging + generations**, and **adjustment entries** based on report type and sink capabilities.
7. Explain the roles of checkpoints, replays, idempotency, CDC, distribution, backpressure, and rollbacks when data continues arriving or algorithms change.

## 2. Why Can't We Simply "Finish Computing and Return the Result"?

For a batch with a locked manifest of three files, the system knows when all three files are read and computation is complete **for that snapshot**. In an ongoing event stream, a program cannot wait for **every future record** before displaying data.

Example paid revenue report by `(windowStart, region)`:

```text
09:01  Receive E01, event time 09:01, Bắc, 100000
09:03  Receive E02, event time 09:03, Bắc,  50000
09:04  Dashboard displays provisionally: Bắc/[09:00,09:05) = 150000

09:05  Watermark reaches 09:05: emit ON_TIME = 150000
09:06  Receive E09, event time 09:02:30, Bắc, 20000
       → published figure must be corrected to 170000
09:08  Watermark reaches 09:08: 3-minute allowed lateness expires
       → finalize current version at 170000 per policy
```

This report has **four emissions for the same key**, yet only **one Bắc 09:00–09:05 window** and **one current value**. Doing:

```text
150000 (PRELIMINARY)
+ 150000 (ON_TIME)
+ 170000 (CORRECTION)
+ 170000 (FINAL)
= 640000  ← WRONG if treating four emissions as four transactions
```

adds **snapshots of the same metric** instead of transaction facts. To get it right, separate **input events**, **state contributions**, **output emissions**, and **current sink state**.

### 2.1. Four Levels That Must Not Be Equated

| Level | What does one record represent? | Example key |
|---|---|---|
| **Source event** | A business occurrence/change | `(sourceSystem,eventId)` |
| **Accepted contribution** | One event's effect on a group | `(metric,eventId,groupKey)` per contract |
| **Publication notification** | A snapshot/state transition of a group result | `(metric,groupKey,resultVersion)` |
| **Current result** | The latest version permitted for display | `(metric,groupKey,generation)` |

An event contributes once **under dedup policy**, whereas a group can have many publication notifications. How many notifications were emitted **does not determine** how many transactions occurred.

## 3. Vocabulary Used in This Lesson

| Term | Meaning | Do not misinterpret as |
|---|---|---|
| **PRELIMINARY / PROVISIONAL** | Early snapshot from data received so far | Does not mean all events arrived |
| **UPDATE** | Newer snapshot replacing an earlier one for the same group before `ON_TIME` | Not a new transaction |
| **ON_TIME** | Result emitted when watermark reaches window end per demo policy | Does not mean no late events remain |
| **CORRECTION** | Update after `ON_TIME` from permitted late data or edits | Must not be added directly to old result |
| **FINAL_BY_POLICY** | Window locked under this run's lateness/retention rules | Not a guarantee "numbers can never change again" |
| **Watermark** | Estimated event-time progress in the system | Not current wall clock or proof all events arrived |
| **Trigger** | Condition causing output emission at a point in time | Does not necessarily purge state |
| **Allowed lateness** | Scope/policy accepting late events after initial emission | Not identical to TTL of all state |
| **State TTL** | Retention duration for state per specific mechanism | Does not guarantee all history remains editable |
| **Business close** | Period lock per business/accounting contract | Does not happen automatically just from watermark progress |
| **Generation** | Report/result-set version built and published atomically | Different from `resultVersion` of a single window |

These status names are **explanatory conventions**. Real streaming engines vary in triggers, late panes, changelogs, and guarantees. Always specify exact transition conditions rather than relying on names alone.

## 4. A Window Has a Lifecycle, Not Just One Number

For a 5-minute tumbling window:

\[
W=[09{:}00,09{:}05).
\]

Suppose system policy is:

- Emit provisionally when early visibility is requested.
- Emit `ON_TIME` when **watermark reaches 09:05**.
- Continue accepting updates for **3 event-time minutes** past window end.
- When **watermark reaches 09:08** (window end + 3 minutes), emit `FINAL_BY_POLICY` and evict window state from direct editing.
- Events arriving past the close threshold enter the **TOO_LATE** branch rather than silently adding to a purged group.

```mermaid
flowchart LR
    A["Open state<br/>accepting events"] --> B["PRELIMINARY<br/>early display"]
    B --> C["UPDATE<br/>on more events"]
    C --> D["ON_TIME<br/>watermark >= windowEnd"]
    D --> E["CORRECTION<br/>accepted late event"]
    E --> F["FINAL_BY_POLICY<br/>watermark >= end+lateness"]
    D --> F
    F --> G["TOO_LATE → side output<br/>or backfill generation"]
```

**Important:** this is **one specific policy**, not a fixed sequence across all systems. A window might skip `PRELIMINARY`, emit many `UPDATE`/`CORRECTION`s, finalize under another rule, or get retroactively corrected via batch.

### 4.1. Distinguishing Processing Time from Event-Time Closure

`09:05` on a **worker's clock** does not prove every event prior to `09:05` has arrived. An event with `occurredAt=09:02` can arrive while a worker runs at `09:06`.

Therefore:

- **Processing-time triggers** can publish provisionals every 30 seconds without waiting for watermarks.
- **Event-time triggers** typically fire when the watermark meets or passes window end.
- **Business close** may occur at end-of-day plus a reconciliation cycle orchestrated outside the engine.

Never assume `Instant.now()` or `processedAt` supplies accurate watermark rules.

### 4.2. Half-Open Time Boundaries

Use `[start,end)`: include records at `start`, **exclude** records at `end` from the prior window. An event at exact `09:05:00` belongs to `[09:05,09:10)`.

For local-day reports, never assume one day equals 24 absolute hours. Compute the two `Instant` bounds via:

```java
LocalDate date = LocalDate.of(2026, 11, 2);
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
Instant start = date.atStartOfDay(zone).toInstant();
Instant end = date.plusDays(1).atStartOfDay(zone).toInstant();
```

`ZoneId` must follow the metric contract rather than `ZoneId.systemDefault()`. In DST zones, calendar days can span 23 or 25 hours.

## 5. "Counted" Differs from "Published"

Maintain two logical ledgers:

1. **Event-processing ledger:** each event parsed/validated, deduplicated, filtered, and decided for state inclusion.
2. **Result-version ledger:** each publication of a new group aggregate, with monotonically increasing `resultVersion` per key.

For example:

| Publication | Group key | Version | Status | Current revenue |
|---:|---|---:|---|---:|
| 1 | Bắc / 09:00 | 1 | PRELIMINARY | 150000 |
| 2 | Bắc / 09:00 | 2 | ON_TIME | 150000 |
| 3 | Bắc / 09:00 | 3 | CORRECTION | 170000 |
| 4 | Bắc / 09:00 | 4 | FINAL_BY_POLICY | 170000 |

This group's effective current value is **170000**, not the sum of all four rows. An output history table may keep all four **for auditing**, while dashboards must select the **currently effective version** or consume a changelog with proper update/retraction semantics.

### 5.1. Three Distinct Result-Emission Models

| Emission style | Payload | How consumers apply it |
|---|---|---|
| **Snapshot/upsert** | "Current total is 170000" | **Replace** prior result sharing the same key |
| **Delta/changelog** | "Increase by 20000" or `UPDATE_BEFORE/UPDATE_AFTER` | Apply change **once** by key/sequence |
| **Append-only event facts** | "One new transaction of 20000" | Add by `eventId` after dedup |

If the emitter sends snapshots while the consumer interprets them as deltas, figures inflate erroneously. If the emitter sends deltas while the sink overwrites the whole value with the delta, figures also break.

**The output contract must state explicitly whether payloads are snapshots, deltas, or changelogs.**

### 5.2. What Scope Does a Version Have?

`resultVersion=4` for `(Bắc,09:00)` does not compare directly against `resultVersion=5` for `(Nam,09:05)`; each group has its own history.

You can structure keys as:

```text
resultKey = (metric, region, windowStart, windowEnd, generation)
resultVersion = 4      // monotonic within the same resultKey
sourceCheckpointId = CP-27
algorithmVersion = revenue-v2
publicationState = FINAL_BY_POLICY
```

When changing the whole algorithm or input scope via backfill, create a **new generation/contractVersion** instead of bumping `resultVersion` and mixing incompatible report semantics.

## 6. Watermark and Allowed Lateness: Write Explicit Conditions

Suppose a window is:

```text
windowStart = 09:00
windowEnd   = 09:05
allowedLateness = 3 minutes
finalizationThreshold = 09:08
```

An illustrative rule (not a universal standard):

```text
If watermark < windowEnd:
    Window has not reached ON_TIME.
If windowEnd <= watermark < windowEnd + allowedLateness:
    ON_TIME emitted; can still receive late/corrections.
If watermark >= windowEnd + allowedLateness:
    Finalize per policy, clean up state, reject direct updates.
```

Upon receiving an event, verify:

- Has the event been validated and deduplicated?
- Which window does its event time belong to?
- What is the current watermark?
- Does the window still hold state and allow edits?
- If already published, does the sink support `resultVersion` or `changelog`?
- If finalized, where is the event routed so data is not silently lost?

### 6.1. Late Relative to Watermark Does Not Always Mean Past Finalization

Suppose the watermark is `09:08` and an event arrives with event time `09:07:30`. That event is **older than the watermark**, yet its window is `[09:05,09:10)`, which has not even reached `ON_TIME`. Under the illustrative policy, the event **is accepted** because the watermark is below `09:13` (window end plus allowed lateness).

Conversely, an event with event time `09:01:30` belongs to `[09:00,09:05)`, where watermark `09:08` already hit the close threshold, so it is classified **TOO_LATE** for this processing pass.

Hence distinguish:

- **Late relative to watermark:** `eventTime < watermark`.
- **Too late for its window policy:** `watermark >= windowEnd + allowedLateness`.

The two conditions **are not equivalent**. Real engines may define detailed lateness/closing thresholds differently; this lesson uses an explicit rule so tests stay concrete.

### 6.2. Watermarks Are Not Absolute Proof

An offline source can emit past events long after the watermark has advanced. Locking state means **the system refuses further direct edits under current config**, not that historical transactions cannot physically appear.

For critical data, record **TOO_LATE counts/amounts, `eventId`, source position, and reason codes** into a side output, quarantine, or backfill plan. Avoid silent drops.

### 6.3. Multi-Partition Watermarks and Idle Sources

A streaming operator reading multiple partitions may wait on slow partitions before advancing its watermark. A partition silent for a long time can stall windows from **finalizing**, even when other partitions emit fresh data.

Idle-partition detection or watermark alignment helps operations at a cost: if a silent source later emits old events, `TOO_LATE`/`CORRECTION` rates can rise. Watermark merging, idleness, and trigger rules belong to the engine/connector, not the Java Stream API.

## 7. Window Closure and Business Period Close Are Different Decisions

A real-time report and a financial reconciliation report may consume the same events yet have two kinds of "close":

| Level | Closing condition | What can still happen? |
|---|---|---|
| **Engine window close** | Watermark, allowed lateness, configured TTL/triggers | Late events may go to side output or require batch correction |
| **Business/accounting close** | Source reconciled, full period complete, financial rules approved | Retroactive adjustment entries or revised report versions can still arise |

For example, the engine closes a 5-minute window at watermark `09:08`, yet the sales system can still cancel an order or issue a refund tomorrow. Window closure **does not erase that business fact**; it merely defines **the processing path for handling it**.

A contract might state:

```text
processingClosePolicy:
  window: tumbling 5 minutes
  onTimeAt: watermark >= windowEnd
  allowedLateness: 3 minutes
  finalByPolicyAt: watermark >= windowEnd + 3 minutes
  afterFinal: side-output + correctionGeneration

businessClosePolicy:
  dailyReport: PROVISIONAL until source reconciliation
  finalReport: READY after snapshot, payment/refund ledger checks
  lateCorrection: emit new generation or adjustment entry
```

This is an **illustrative config**, not a built-in framework setting.

### 7.1. When Is the Word "Final" Appropriate?

Prefer qualified labels, such as:

- `FINAL_BY_WATERMARK_POLICY`: closed per event-time progress and configured lateness.
- `FINAL_BY_SOURCE_SNAPSHOT`: closed over a snapshot with proven scope and consistency.
- `BUSINESS_APPROVED`: passed reconciliation and business sign-off.

If a UI simply says "FINAL" without qualifying the policy, readers may falsely assume figures **can never change**. When corrections occur, display version and adjustment history.

## 8. Choosing Output Contracts to Prevent Double-Counting

### 8.1. Upsert by Result Key and Version

If the sink supports conditional updates, store **one current row per `resultKey`**:

```sql
-- Illustrative PostgreSQL; key columns have a matching UNIQUE constraint.
INSERT INTO window_current AS cur (
    metric, region, window_start, window_end, generation,
    result_version, publication_state, order_count, revenue_vnd
)
VALUES (
    :metric, :region, :window_start, :window_end, :generation,
    :result_version, :publication_state, :order_count, :revenue_vnd
)
ON CONFLICT (
    metric, region, window_start, window_end, generation
)
DO UPDATE SET
    result_version = EXCLUDED.result_version,
    publication_state = EXCLUDED.publication_state,
    order_count = EXCLUDED.order_count,
    revenue_vnd = EXCLUDED.revenue_vnd
WHERE cur.result_version < EXCLUDED.result_version;
```

The **sink-side** predicate prevents a delayed `v2` from overwriting `v4`. You still must handle **same version with differing payload** as a conflict; the statement above does not throw on that automatically. If any worker or API can write without this guard, the entire protocol breaks.

### 8.2. Changelog with Retractions

Some engines emit updates as:

```text
UPDATE_BEFORE key=(Bắc,09:00), revenue=150000
UPDATE_AFTER  key=(Bắc,09:00), revenue=170000
```

A changelog-aware sink replaces or subtracts/adds appropriately. Yet a consumer treating `UPDATE_BEFORE` and `UPDATE_AFTER` as two fresh sales and calling `SUM` produces wrong numbers.

When payloads are **deltas**:

```text
deltaRevenue = +20000
mutationId = (resultKey, changeSequence=3)
```

applying the delta must be **idempotent**: retrying `+20000` must not add it twice. Store mutation IDs/sequences with an appropriate commit mechanism.

### 8.3. Append-Only History Alongside Current Table

You can persist both publication history and the current snapshot:

```text
window_publications:
    (resultKey, resultVersion, state, count, revenue, publishedAt)

window_current:
    (resultKey, latestVersion, state, count, revenue)
```

The history table aids auditing, correction diffs, and latency analysis. Yet `SUM(revenue) FROM window_publications` is not a business revenue query.

If only an append-only log exists, readers must pick the **winning version per `resultKey`** with conflict rules for duplicate versions, or materialize a `current` view.

### 8.4. Generations for Major Changes

If logic changes from "paid revenue" to "revenue net of refunds," or overdue events need backfilling, bumping `resultVersion` on a few windows leaves other groups with old semantics.

Instead:

1. Capture an approved source + reference snapshot.
2. Rebuild **generation G2** in staging without overwriting live G1.
3. Catch up CDC/live traffic post-snapshot, deduplicating and applying updates.
4. Reconcile scope, numbers, and V2 semantics.
5. Atomically switch the `publishedGeneration` pointer from G1 to G2 via CAS/atomic swap.

A backfill finishing later **is not automatically newer** in business precedence. Enforce source positions, contract versions, and fencing so stale workers cannot overwrite published results.

## 9. Java 17 Example: Preliminary → Update → Correction → Final

We simulate a payment stream with **5-minute UTC tumbling windows** and **allowed lateness = 3 minutes**. This is an in-memory logic exercise, **not a streaming engine**; watermarks are driven manually for deterministic reproduction.

### 9.1. Data Contract and Processing Rules

- Each `RawEvent` has `eventId`, `orderId`, `customerId`, `status`, `amountVnd`, and offset-ISO `occurredAt`.
- The parser normalizes IDs/status and validates positive integer `amountVnd` and offset timestamps; invalid inputs go to `INVALID`.
- `eventId` identifies a logical event. Redeliveries with identical normalized payload are `DUPLICATE`; same ID with different content fails with `CONFLICT`.
- Only `PAID` counts, `CANCELLED` records as `FILTERED`; fixed lookup maps `C01→Bắc`, `C02→Nam`, `C99` unmatched.
- Each valid event contributes **1 order/event and amount** to one `(windowStart,region)` key. The example assumes each `PAID` event is an independent payment; do **not** apply this directly to multi-version order snapshots without versioned retraction logic.
- When a group has not emitted yet, `publishPreliminary()` can emit `PRELIMINARY`; updates before `ON_TIME` emit `UPDATE`; updates after `ON_TIME` emit `CORRECTION`.
- `ON_TIME` fires at `watermark >= windowEnd`; `FINAL_BY_POLICY` at `watermark >= windowEnd + 3 minutes`.
- Events with `occurredAt < watermark` count as `lateAccepted` **if** their window has not passed close; overdue events route to `tooLate` without mutating old state.
- `FINAL_BY_POLICY` outputs can still be corrected **outside the demo's scope** via a new generation/correction pipeline if business contracts require.

### 9.2. Sample Data Chunks

| Chunk | Event | Event time (UTC) | Region | Amount | Impact |
|---|---|---|---|---:|---|
| 1 | E01 | 09:01:00 | Bắc | 100000 | Group 09:00/Bắc |
| 1 | E02 | 09:03:00 | Bắc | 50000 | Group 09:00/Bắc |
| 1 | E03 | 09:04:00 | Nam | 70000 | Group 09:00/Nam |
| 1 | E04 | 09:06:00 | Bắc | 30000 | Group 09:05/Bắc |
| 1 | E05 | 09:07:00 | Nam | 90000 | Group 09:05/Nam |
| 1 | E06 | 09:02:00 | Bắc | 40000 | `CANCELLED`, business filtered |
| 1 | E07 | 09:08:00 | C99 | 20000 | `UNMATCHED` |
| 1 | E08 | 09:02:00 | Nam | `"bad"` | `INVALID` |
| — | — | — | — | — | **Emit PRELIMINARY for 4 groups, then watermark = 09:05** |
| 2 | E09 | 09:02:30 | Bắc | 20000 | Accepted late: CORRECTION 09:00/Bắc |
| 2 | E10 | 09:04:20 | Nam | 10000 | Accepted late: CORRECTION 09:00/Nam |
| 2 | E02 (dup) | 09:03:00 | Bắc | 50000 | `DUPLICATE` |
| 2 | E11 | 09:08:00 | Bắc | 40000 | UPDATE 09:05/Bắc |
| 2 | E12 | 09:09:00 | Nam | 20000 | UPDATE 09:05/Nam |
| — | — | — | — | — | **Watermark = 09:08: finalize 09:00 window** |
| 3 | E13 | 09:01:30 | Bắc | 15000 | `TOO_LATE`, does not update closed window |
| 3 | E14 | 09:07:30 | Nam | 10000 | Late relative to 09:08 WM, yet 09:05 window open |
| 3 | E15 | 09:08:00 | Bắc | 30000 | Event at exact watermark, accepted normally |
| — | — | — | — | — | **Watermark = 09:10, ON_TIME 09:05; then 09:13, FINAL 09:05** |

There are **16 deliveries**, **11 included events**, and **4 current result keys**. Because multiple lifecycle states emit, the log contains **18 publication notifications** — not 18 business transactions.

### 9.3. Standalone Java 17 Code

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.format.DateTimeParseException;
import java.util.*;
import java.util.stream.Collectors;

public class WindowPublicationLifecycleDemo {
    enum Status { PAID, CANCELLED }
    enum PublicationState {
        PRELIMINARY, UPDATE, ON_TIME, CORRECTION, FINAL_BY_POLICY
    }

    record RawEvent(
        String eventId, String orderId, String customerId,
        String statusText, String amountText, String occurredAtText
    ) {}

    record Event(
        String eventId, String orderId, String customerId,
        Status status, BigDecimal amount, Instant occurredAt
    ) {}

    sealed interface ParseResult permits Accepted, Rejected {}
    record Accepted(Event event) implements ParseResult {}
    record Rejected(String eventId, String reason)
        implements ParseResult {}

    record WindowKey(Instant start, String region) {}
    record Totals(long count, BigDecimal revenue) {}

    record Publication(
        WindowKey key, int resultVersion,
        PublicationState state, Totals totals
    ) {}

    static String normalize(String value) {
        return value == null
            ? null : value.strip().toUpperCase(Locale.ROOT);
    }

    static ParseResult parse(RawEvent raw) {
        if (raw == null) return new Rejected("?", "NULL_RECORD");

        String id = normalize(raw.eventId());
        String orderId = normalize(raw.orderId());
        String customerId = normalize(raw.customerId());
        String status = normalize(raw.statusText());

        if (id == null || id.isBlank())
            return new Rejected("?", "MISSING_EVENT_ID");
        if (orderId == null || orderId.isBlank())
            return new Rejected(id, "MISSING_ORDER_ID");
        if (customerId == null || customerId.isBlank())
            return new Rejected(id, "MISSING_CUSTOMER_ID");
        if (!"PAID".equals(status) && !"CANCELLED".equals(status))
            return new Rejected(id, "INVALID_STATUS");
        if (raw.amountText() == null ||
                !raw.amountText().strip().matches("[0-9]+"))
            return new Rejected(id, "INVALID_AMOUNT");

        BigDecimal amount = new BigDecimal(
            raw.amountText().strip());
        if (amount.signum() <= 0)
            return new Rejected(id, "INVALID_AMOUNT");
        if (raw.occurredAtText() == null)
            return new Rejected(id, "MISSING_TIMESTAMP");

        try {
            Instant occurredAt = OffsetDateTime.parse(
                raw.occurredAtText().strip()).toInstant();

            return new Accepted(new Event(
                id, orderId, customerId,
                Status.valueOf(status), amount, occurredAt));
        } catch (DateTimeParseException ex) {
            return new Rejected(
                id, "INVALID_OR_MISSING_OFFSET");
        }
    }

    static RawEvent row(
        String id, String order, String customer, String status,
        String amount, String occurredAt
    ) {
        return new RawEvent(
            id, order, customer, status, amount, occurredAt);
    }

    static final class WindowAccumulator {
        long count;
        BigDecimal revenue = BigDecimal.ZERO;
        int version;
        boolean onTimePublished;

        void add(BigDecimal amount) {
            count = Math.addExact(count, 1L);
            revenue = revenue.add(amount);
        }

        Totals snapshot() {
            return new Totals(count, revenue);
        }
    }

    static final class Simulator {
        private static final long WINDOW_SECONDS = 300;
        private static final long LATENESS_SECONDS = 180;

        private final Map<String, String> regions;
        private final Map<String, Event> seenByEvent = new HashMap<>();
        private final Map<WindowKey, WindowAccumulator> open =
            new HashMap<>();

        // Two views: full emission history and latest per key.
        private final List<Publication> history = new ArrayList<>();
        private final Map<WindowKey, Publication> current =
            new HashMap<>();

        private Instant watermark = Instant.MIN;
        private long received, invalid, duplicates, filtered;
        private long unmatched, tooLate, lateAccepted, included;

        Simulator(Map<String, String> regions) {
            this.regions = Map.copyOf(regions);
        }

        static Instant windowStart(Instant t) {
            long start = Math.floorDiv(
                t.getEpochSecond(), WINDOW_SECONDS)
                * WINDOW_SECONDS;
            return Instant.ofEpochSecond(start);
        }

        static Instant windowEnd(WindowKey key) {
            return key.start().plusSeconds(WINDOW_SECONDS);
        }

        static Comparator<WindowKey> keyOrder() {
            return Comparator.comparing(WindowKey::start)
                .thenComparing(WindowKey::region);
        }

        // Publishes a SNAPSHOT, not an incremental sum.
        private void publish(
            WindowKey key,
            WindowAccumulator acc,
            PublicationState publicationState
        ) {
            int newVersion = Math.addExact(acc.version, 1);
            acc.version = newVersion;
            Publication next = new Publication(
                key, newVersion, publicationState, acc.snapshot());

            Publication previous = current.get(key);
            if (previous != null &&
                    previous.resultVersion() >= newVersion) {
                throw new IllegalStateException(
                    "STALE_RESULT_VERSION " + key);
            }

            current.put(key, next); // simulated single-JVM upsert
            history.add(next);     // history log: DO NOT SUM entries
            System.out.printf(
                "EMIT %s %s | %s | v%d | count=%d | revenue=%s%n",
                publicationState,
                key.start(), key.region(), newVersion,
                next.totals().count(),
                next.totals().revenue().toPlainString());
        }

        void accept(RawEvent raw) {
            received++;
            ParseResult parsed = parse(raw);
            if (parsed instanceof Rejected) {
                invalid++;
                return;
            }

            Event event = ((Accepted) parsed).event();
            Event old = seenByEvent.putIfAbsent(
                event.eventId(), event);
            if (old != null) {
                if (!old.equals(event)) {
                    throw new IllegalStateException(
                        "CONFLICTING_EVENT_ID " + event.eventId());
                }
                duplicates++;
                return;
            }

            if (event.status() != Status.PAID) {
                filtered++;
                return;
            }

            String region = regions.get(event.customerId());
            if (region == null) {
                unmatched++;
                return;
            }

            WindowKey key = new WindowKey(
                windowStart(event.occurredAt()), region);

            Instant finalAt = windowEnd(key)
                .plusSeconds(LATENESS_SECONDS);
            if (!finalAt.isAfter(watermark)) {
                tooLate++;
                return;
            }

            if (event.occurredAt().isBefore(watermark)) {
                // Late relative to watermark, yet window is still editable.
                lateAccepted++;
            }

            WindowAccumulator acc = open.computeIfAbsent(
                key, ignored -> new WindowAccumulator());
            acc.add(event.amount());
            included++;

            // If already published, emit new snapshot REPLACING old one.
            if (acc.version > 0) {
                publish(
                    key, acc,
                    acc.onTimePublished
                        ? PublicationState.CORRECTION
                        : PublicationState.UPDATE);
            }
        }

        // Early trigger: emit current snapshot for unpublished groups.
        void publishPreliminary() {
            open.keySet().stream()
                .sorted(keyOrder())
                .forEach(key -> {
                    WindowAccumulator acc = open.get(key);
                    if (acc != null && acc.version == 0) {
                        publish(
                            key, acc, PublicationState.PRELIMINARY);
                    }
                });
        }

        void advanceWatermark(Instant next) {
            if (next.isBefore(watermark)) {
                throw new IllegalArgumentException(
                    "WATERMARK_MOVED_BACKWARDS");
            }
            watermark = next;

            List<WindowKey> keys = open.keySet().stream()
                .sorted(keyOrder()).toList();

            for (WindowKey key : keys) {
                WindowAccumulator acc = open.get(key);
                if (acc == null) continue;

                // ON_TIME at event-time window end.
                if (!acc.onTimePublished &&
                        !windowEnd(key).isAfter(watermark)) {
                    publish(key, acc, PublicationState.ON_TIME);
                    acc.onTimePublished = true;
                }

                // FINAL past allowed lateness, purge accumulator.
                Instant finalAt = windowEnd(key)
                    .plusSeconds(LATENESS_SECONDS);
                if (!finalAt.isAfter(watermark)) {
                    publish(
                        key, acc, PublicationState.FINAL_BY_POLICY);
                    open.remove(key);
                }
            }
        }

        void summary() {
            long finalCount = current.values().stream()
                .mapToLong(p -> p.totals().count())
                .sum();

            BigDecimal finalRevenue = current.values().stream()
                .map(p -> p.totals().revenue())
                .reduce(BigDecimal.ZERO, BigDecimal::add);

            BigDecimal naiveHistorySum = history.stream()
                .map(p -> p.totals().revenue())
                .reduce(BigDecimal.ZERO, BigDecimal::add);

            System.out.printf(
                "received=%d invalid=%d duplicates=%d " +
                "filtered=%d unmatched=%d tooLate=%d " +
                "included=%d lateAccepted=%d " +
                "publications=%d currentKeys=%d openKeys=%d%n",
                received, invalid, duplicates, filtered,
                unmatched, tooLate, included, lateAccepted,
                history.size(), current.size(), open.size());

            current.entrySet().stream()
                .sorted(Map.Entry.comparingByKey(keyOrder()))
                .forEach(entry -> {
                    Publication p = entry.getValue();
                    System.out.printf(
                        "CURRENT %s | %s | v%d | %s " +
                        "| count=%d | revenue=%s%n",
                        p.key().start(), p.key().region(),
                        p.resultVersion(), p.state(),
                        p.totals().count(),
                        p.totals().revenue().toPlainString());
                });

            System.out.printf(
                "currentCount=%d currentRevenue=%s " +
                "naiveHistorySum=%s%n",
                finalCount, finalRevenue.toPlainString(),
                naiveHistorySum.toPlainString());

            if (received != invalid + duplicates + filtered
                    + unmatched + tooLate + included
                    || finalCount != included
                    || finalRevenue.compareTo(
                        new BigDecimal("470000")) != 0
                    || history.size() != 18
                    || current.size() != 4
                    || !open.isEmpty()) {
                throw new AssertionError(
                    "RECONCILIATION_FAILED");
            }
        }
    }

    public static void main(String[] args) {
        Simulator sim = new Simulator(
            Map.of("C01", "Bắc", "C02", "Nam"));

        // Chunk 1: populates all four groups for early preview.
        List<RawEvent> chunk1 = List.of(
            row("E01", "O101", "C01", "PAID", "100000",
                "2026-11-01T09:01:00Z"),
            row("E02", "O102", "C01", "PAID", "50000",
                "2026-11-01T09:03:00Z"),
            row("E03", "O103", "C02", "PAID", "70000",
                "2026-11-01T09:04:00Z"),
            row("E04", "O104", "C01", "PAID", "30000",
                "2026-11-01T09:06:00Z"),
            row("E05", "O105", "C02", "PAID", "90000",
                "2026-11-01T09:07:00Z"),
            row("E06", "O106", "C01", "CANCELLED", "40000",
                "2026-11-01T09:02:00Z"),
            row("E07", "O107", "C99", "PAID", "20000",
                "2026-11-01T09:08:00Z"),
            row("E08", "O108", "C02", "PAID", "bad",
                "2026-11-01T09:02:00Z")
        );

        List<RawEvent> chunk2 = List.of(
            row("E09", "O109", "C01", "PAID", "20000",
                "2026-11-01T09:02:30Z"),
            row("E10", "O110", "C02", "PAID", "10000",
                "2026-11-01T09:04:20Z"),
            row(" e02 ", "O102", "C01", " paid ", "50000",
                "2026-11-01T09:03:00Z"),
            row("E11", "O111", "C01", "PAID", "40000",
                "2026-11-01T09:08:00Z"),
            row("E12", "O112", "C02", "PAID", "20000",
                "2026-11-01T09:09:00Z")
        );

        List<RawEvent> chunk3 = List.of(
            row("E13", "O113", "C01", "PAID", "15000",
                "2026-11-01T09:01:30Z"),
            row("E14", "O114", "C02", "PAID", "10000",
                "2026-11-01T09:07:30Z"),
            row("E15", "O115", "C01", "PAID", "30000",
                "2026-11-01T09:08:00Z")
        );

        chunk1.forEach(sim::accept);
        sim.publishPreliminary(); // 4 v1 snapshots
        sim.advanceWatermark(
            Instant.parse("2026-11-01T09:05:00Z"));

        chunk2.forEach(sim::accept);
        sim.advanceWatermark(
            Instant.parse("2026-11-01T09:08:00Z"));

        chunk3.forEach(sim::accept);
        sim.advanceWatermark(
            Instant.parse("2026-11-01T09:10:00Z"));
        sim.advanceWatermark(
            Instant.parse("2026-11-01T09:13:00Z"));

        sim.summary();
    }
}
```

### 9.4. Expected Output

Below is the publication history in processing order. Each `EMIT` line is a **versioned group snapshot**, not a source event:

```text
EMIT PRELIMINARY 2026-11-01T09:00:00Z | Bắc | v1 | count=2 | revenue=150000
EMIT PRELIMINARY 2026-11-01T09:00:00Z | Nam | v1 | count=1 | revenue=70000
EMIT PRELIMINARY 2026-11-01T09:05:00Z | Bắc | v1 | count=1 | revenue=30000
EMIT PRELIMINARY 2026-11-01T09:05:00Z | Nam | v1 | count=1 | revenue=90000
EMIT ON_TIME 2026-11-01T09:00:00Z | Bắc | v2 | count=2 | revenue=150000
EMIT ON_TIME 2026-11-01T09:00:00Z | Nam | v2 | count=1 | revenue=70000
EMIT CORRECTION 2026-11-01T09:00:00Z | Bắc | v3 | count=3 | revenue=170000
EMIT CORRECTION 2026-11-01T09:00:00Z | Nam | v3 | count=2 | revenue=80000
EMIT UPDATE 2026-11-01T09:05:00Z | Bắc | v2 | count=2 | revenue=70000
EMIT UPDATE 2026-11-01T09:05:00Z | Nam | v2 | count=2 | revenue=110000
EMIT FINAL_BY_POLICY 2026-11-01T09:00:00Z | Bắc | v4 | count=3 | revenue=170000
EMIT FINAL_BY_POLICY 2026-11-01T09:00:00Z | Nam | v4 | count=2 | revenue=80000
EMIT UPDATE 2026-11-01T09:05:00Z | Nam | v3 | count=3 | revenue=120000
EMIT UPDATE 2026-11-01T09:05:00Z | Bắc | v3 | count=3 | revenue=100000
EMIT ON_TIME 2026-11-01T09:05:00Z | Bắc | v4 | count=3 | revenue=100000
EMIT ON_TIME 2026-11-01T09:05:00Z | Nam | v4 | count=3 | revenue=120000
EMIT FINAL_BY_POLICY 2026-11-01T09:05:00Z | Bắc | v5 | count=3 | revenue=100000
EMIT FINAL_BY_POLICY 2026-11-01T09:05:00Z | Nam | v5 | count=3 | revenue=120000
received=16 invalid=1 duplicates=1 filtered=1 unmatched=1 tooLate=1 included=11 lateAccepted=3 publications=18 currentKeys=4 openKeys=0
CURRENT 2026-11-01T09:00:00Z | Bắc | v4 | FINAL_BY_POLICY | count=3 | revenue=170000
CURRENT 2026-11-01T09:00:00Z | Nam | v4 | FINAL_BY_POLICY | count=2 | revenue=80000
CURRENT 2026-11-01T09:05:00Z | Bắc | v5 | FINAL_BY_POLICY | count=3 | revenue=100000
CURRENT 2026-11-01T09:05:00Z | Nam | v5 | FINAL_BY_POLICY | count=3 | revenue=120000
currentCount=11 currentRevenue=470000 naiveHistorySum=1900000
```

### 9.5. Explaining Publication Milestones

| Milestone | Watermark | 09:00 Groups | 09:05 Groups |
|---|---|---|---|
| After chunk 1 | Not yet advanced | PRELIMINARY: Bắc 150000, Nam 70000 | PRELIMINARY: Bắc 30000, Nam 90000 |
| After `09:05` | 09:05 | ON_TIME, not yet final | Still accepting data |
| Receive E09/E10 | 09:05 | CORRECTION: Bắc 170000, Nam 80000 | Unchanged |
| Receive E11/E12 | 09:05 | Unchanged | UPDATE: Bắc 70000, Nam 110000 |
| After `09:08` | 09:08 | FINAL_BY_POLICY, clean up state | Before ON_TIME |
| Receive E13/E14/E15 | 09:08 | E13 TOO_LATE, unchanged | E14/E15 UPDATE: Nam 120000, Bắc 100000 |
| After `09:10` | 09:10 | Finalized | ON_TIME |
| After `09:13` | 09:13 | Finalized | FINAL_BY_POLICY, clean up state |

Specifically:

- `E09` and `E10` arrive **after** watermark 09:05 yet within the 09:00 window's 3-minute grace → **CORRECTION**, no data lost.
- `E13` arrives at watermark 09:08, equal to the 09:00 window's close threshold → **TOO_LATE** under the demo's half-open rule.
- `E14` has event time 09:07:30, behind watermark 09:08, yet its 09:05–09:10 window has not reached close → `lateAccepted` and `UPDATE`.
- `E15` has event time equal to watermark 09:08 → **not** late under `eventTime < watermark`.
- `ON_TIME` and `FINAL_BY_POLICY` can emit identical numbers when no intervening events arrive; they differ in **status/contract**, not necessarily in amount.

### 9.6. Reconciling Row Counts, Amounts, and Versions

```text
received
  = invalid + duplicates + filtered + unmatched + tooLate + included
  = 1 + 1 + 1 + 1 + 1 + 11 = 16

lateAccepted = 3
  (E09, E10, E14; this is a SUBSET of included, never add twice)

CURRENT [09:00,Bắc]  = 100000 + 50000 + 20000 = 170000 (3)
CURRENT [09:00,Nam]  = 70000 + 10000          = 80000  (2)
CURRENT [09:05,Bắc]  = 30000 + 40000 + 30000 = 100000 (3)
CURRENT [09:05,Nam]  = 90000 + 20000 + 10000 = 120000 (3)

SUM(current.count)   = 3 + 2 + 3 + 3 = 11
SUM(current.revenue) = 170000 + 80000 + 100000 + 120000
                     = 470000 VND

publicationCount = 18 output notifications,
yet only 4 current resultKeys exist.

If summing history.revenue as if summing transactions:
  340000 (previews)
+ 220000 (09:00 on-time)
+ 250000 (09:00 corrections)
+ 180000 (first 09:05 updates)
+ 250000 (09:00 final)
+ 220000 (second 09:05 updates)
+ 220000 (09:05 on-time)
+ 220000 (09:05 final)
= 1900000 VND  ← WRONG for actual revenue
```

**True reconciliation** verifies: every valid `PAID` event contributes **once**, each group's state equals the sum of accepted contributions, and the sink displays only the latest version per key. Counting 18 publications never substitutes for counting 11 included events.

### 9.7. Code Limitations

- `Map`, `List`, and watermarks are a **single-JVM simulation**, non-durable across crashes and lacking real brokers/offsets.
- `seenByEvent` holds IDs unboundedly; production needs bounded-retention dedup state and idempotent sinks.
- `current` uses `WindowKey` and incrementing versions in RAM; multi-writer databases require **sink-side CAS/transactions/fencing**.
- The demo does not handle multi-version updates for the same `orderId` or refunds: order-state snapshots must **retract old contributions**, while financial ledgers apply accounting entries.
- `history` keeps all emissions to illustrate the naive-summing pitfall; production needs retention, access control, and read-model separation.
- Each region creates **a window only when events occur**; empty windows are not synthesized. Emitting zeros requires dimension keys and a window schedule.
- Finalized status here means **watermark + 180 seconds**; it is neither an accounting requirement nor proof the source delivered all transactions.
- Sample output has **not yet undergone dedicated QA/compilation** during content authoring; logic is presented for verification in subsequent stages.

## 10. Updating or Deleting an Already-Contributed Event

Late arrivals are not the only changes. An order can transition from `PAID` to `CANCELLED` or revise its amount.

If current state holds:

```text
O101/v1, PAID 100000, group=(Bắc,09:00)
```

and the source emits a new state:

```text
O101/v2, CANCELLED, group=(Bắc,09:00)
```

the result must **decrement 1 order and 100000 VND** if the report contract counts currently `PAID` orders. You cannot just add `CANCELLED=0` while forgetting to retract the old contribution.

Group-level formula:

\[
\mathrm{AggregateNew}
= \mathrm{AggregateOld}
- \mathrm{oldContribution}
+ \mathrm{newContribution}.
\]

If the order moves from Bắc to Nam, decrement **Bắc** and increment **Nam**. If `occurredAt` changes across windows, decrement the old window and increment the new window.

### 10.1. Once FINAL, Where Do You Retract From?

Once window state is cleaned up, you cannot assume granular data remains to compute deltas. Options:

1. Retain entity/ledger state longer than window state to support corrections.
2. Recompute from raw/event logs into a **new generation**.
3. Issue an adjustment entry in the current period per financial policy.
4. Quarantine out-of-window edits for manual approval workflows.

Published `FINAL_BY_POLICY` outputs must not be overwritten recklessly by stale workers with partial data; post-final corrections need a **dedicated versioned/generational path with stronger consistency**.

## 11. Provisional Results in Batch and Micro-Batch

Batch jobs can also have provisional results:

- Worker A processes 40% of closed files, producing a partial sum of 200000.
- Worker B processes the rest and has not finished yet.
- Progress dashboards may show `200000 (PARTIAL)`.
- Once all partitions finish and global dedup and joins reconcile, the final version for **that snapshot** can publish.

Never promote partial outputs to official reports merely because a database write succeeded.

### 11.1. "Batch Finished Reading" Differs from "Source Has No More Late Data"

A file manifest locked at `T1` can be complete for snapshot `S1`, while the source receives additional older transactions at `T2`. Report `S1` is **accurate for scope S1** yet lacks later-arriving history if the goal is everything up to T2.

When additions are needed, create a **new run/snapshot or generation** rather than silently mutating an already-published run's manifest.

### 11.2. Micro-Batches Are Slices, Not Final Results

Each micro-batch finishes at its own offset cut, yet event-time window state spans **across multiple micro-batches**. Partials from batch N update in batch N+1 when late events arrive. Checkpoints must record **both state and source progress**, not merely "batch run finished."

## 12. Distributed Streaming: Never Close by One Worker's Clock

### 12.1. Partitions Advance at Different Speeds

Suppose:

```text
Partition A: event time at 09:20
Partition B: event time only at 09:04
Partition C: temporarily silent
```

If a worker uses A's `max(eventTime)` to close the 09:00 window system-wide, B's transactions get wrongly rejected. Merged watermarks must follow engine rules across partitions, accounting for idleness.

### 12.2. Every Key Needs State Ownership Rules

Two workers both writing `(Bắc,09:00)` could emit conflicting `v3` records if they just increment local counters. Require:

- Keyed partitioning or a state ownership protocol.
- Checkpoints/changelogs with consistent sequences.
- Idempotent sinks or conditional transactions.
- State and timer migration rules during rescale/rebalance.
- **Fencing tokens** preventing stale workers from writing after failover/cutover.

Using Java `parallelStream()` alone provides none of these guarantees.

### 12.3. Fan-Out and State Additivity

After a 1:N or N:M join, row counts multiply. If each order has three items joined with two promos, one order produces six rows; calling `SUM(order.amount)` on the cross-multiplied output is wrong.

This directly corrupts **published results**, not just performance. Pin down grain before joining, deduplicate by business key, and aggregate at the proper unit. For weighted averages, retain `(weightedSum,weightSum)` rather than averaging pre-rounded partition averages.

## 13. Checkpoints, Replay, and Output Idempotency

Suppose a worker processes a late event, emits `CORRECTION v3`, and crashes before committing offsets. On restart:

- If state persisted the event yet the source replays it and dedup state disagrees, it can be double-counted.
- If offsets committed yet state missed the event, the contribution is lost.
- If the sink committed `v3` yet state/offsets rolled back, `v3` can re-emit.
- If a worker emits `v2` from stale state **after** the sink holds `v3`, older data risks overwriting newer data.

Coordinate **source position, state/checkpoint, publication version, and sink** within the engine's guarantee scope. Generally:

```text
eventId → dedup state (or unique constraint)
(windowKey → aggregate state, resultVersion, timers)
checkpoint ↔ source position
publication → idempotent UPSERT/changelog sink
sink → check resultVersion and writer epoch
```

**Exactly-once** applies only across compatible source/state/sink boundaries. It does not guarantee external HTTP APIs, emails, or arbitrary side effects execute once. Non-transactional side effects require idempotency keys, outboxes, sagas, or reconciliation.

## 14. When Closure Timing Cannot Be Reliably Determined

Sometimes good watermarks are unavailable because sources disconnect or timestamps arrive erratically. Options:

- Keep results **provisional longer**, transparently publishing latency and coverage metrics.
- Use operational timeouts to emit results **by processing time**, clearly marked incomplete on event time.
- Close by **source manifest/snapshot** if combining batch + CDC.
- Schedule verification windows once sources can guarantee completeness.
- Enforce a dedicated business cutoff with a post-close adjustment channel.

Never "force watermarks faster" just so dashboards display `FINAL`; that raises `TOO_LATE`, creates missing figures, and inflates backfill costs.

### 14.1. Backpressure Compounds the Problem

Suppose ingress is 5,000 events/s while processing capacity is 3,000 events/s for 10 minutes. With no drops and sufficient buffer space, idealized backlog grows by:

\[
(5000-3000)\times600=1{,}200{,}000 \text{ events}.
\]

As queue lag grows, events can reach operators after closure deadlines. Monitor:

- **Ingress rate** and **processing rate**.
- **Consumer lag** / backlog and queued event age.
- **Watermark lag** and idle partition count.
- Counts and amounts of `lateAccepted`, `tooLate`.
- State size, TTL evictions, checkpoint duration/failures.
- Correction frequency, sink retries, writer conflicts.
- Time from event occurrence to `ON_TIME`/`FINAL` publication.

Backpressure throttles load; watermarks support event-time decisions. They are **distinct mechanisms**; never replace event time with processing time to hide lag.

## 15. Data Verification and Published Output Reconciliation

### 15.1. Stage-by-Stage Reconciliation

Typical counters:

| Metric | Meaning |
|---|---|
| `received` | Record deliveries received |
| `invalid` | Payload/schema/amount/timestamp errors |
| `duplicates` | Recognized redeliveries |
| `conflicts` | Same ID/version with conflicting content |
| `filtered` | Valid yet excluded from business KPI |
| `unmatched` | Missing join reference |
| `lateAccepted` | Past watermark yet accepted; **subset of `included`** |
| `tooLate` | Excluded from direct update past finalization |
| `included` | Events actually contributing to state |
| `publicationCount` | Result snapshots emitted, not event count |
| `currentKeys` | Current groups with published output |
| `finalByPolicyCount` | Groups closed under policy |
| `correctionCount` | Result revisions after `ON_TIME` |
| `sourceCheckpoint` | Source position matching state |
| `resultVersionConflict` | Same version with differing payload at sink |

For the sample dataset:

```text
16 received
 = 1 invalid + 1 duplicate + 1 filtered
 + 1 unmatched + 1 tooLate + 11 included

11 included
 = 3 (09:00/Bắc) + 2 (09:00/Nam)
 + 3 (09:05/Bắc) + 3 (09:05/Nam)

18 output publications
→ 4 currentKeys
→ 470000 VND current
```

Checking only total `470000` without verifying status/versions per window leaves you blind if one region shows `PRELIMINARY` while another shows `FINAL`.

### 15.2. Essential Tests

1. **Early trigger:** a group with two events emits one `PRELIMINARY` covering both, not "final."
2. **UPDATE before final watermark:** adding an event after `PRELIMINARY` bumps version while keeping `resultKey`.
3. **ON_TIME at exact boundary:** `watermark = windowEnd` emits `ON_TIME`, keeping state if allowed lateness remains.
4. **Late within deadline:** event time behind watermark before final emits `CORRECTION` if `ON_TIME` already emitted.
5. **Late before ON_TIME:** event time behind watermark while window still open; demo policy emits `UPDATE`.
6. **Too late at exact threshold:** `watermark = windowEnd+lateness` refuses updating old state.
7. **Window boundary:** `eventTime = windowEnd` enters the next window.
8. **Duplicate:** same `eventId`/payload resent never re-adds money even after publication.
9. **Conflict:** same `eventId` with different amount blocks/quarantines instead of picking the latest arrival.
10. **Cancelled/unmatched/invalid:** each branch keeps its own counter; no silent losses.
11. **Overlapping counters:** `lateAccepted` is a subset of `included`, not added again in the `received` equation.
12. **Sink history vs. current:** 18 historical outputs vs. 4 current groups; `SUM(history)` is wrong.
13. **Out-of-order versions:** `v2` arriving after `v4` leaves `v4` intact at sink.
14. **Rescale/restart:** state/timers/watermarks and source progress restore consistently.
15. **Business correction post-FINAL:** never overwrite old generation arbitrarily; run correction workflow.
16. **Ingress exceeding capacity:** verify lag, backpressure, state growth, and `tooLate` counts.

### 15.3. Distinguishing Computational Correctness from Observability Completeness

A result can be exact **for the data received**, yet wrong **for all events that actually occurred** if sources dropped records, timestamps erred, reference snapshots differed, or events arrived past deadlines.

Attach metadata to reports:

```text
metric: paidRevenueVnd
timeBasis: EVENT_TIME
window: [2026-11-01T09:00Z, 2026-11-01T09:05Z)
region: Bắc
count: 3
revenue: 170000
publicationState: FINAL_BY_POLICY
resultVersion: 4
allowedLateness: PT3M
sourceSnapshotOrCheckpoint: ...
algorithmVersion: ...
publishedAt: ...
```

The `...` placeholders must be populated by real system metadata rather than taken as automatic proof that all sources reconciled.

## 16. Common Pitfalls

- **"Emitted means finished."** Early triggers emit provisionals, proving nothing about completeness.
- **"Once watermark passes window end, no older events can arrive."** Late events still happen.
- **"Watermark FINAL equals accounting close."** They are two separate contracts.
- **"Just append every output and SUM."** Snapshots/corrections double-count into fake revenue.
- **"A higher version on the same key is a new transaction."** Versions track re-emissions of **the same metric**.
- **"Allowed lateness equals TTL for all state."** Retention, dedup, and join state have distinct lifecycles.
- **"Late relative to watermark guarantees too late."** Check against **window end + grace**.
- **"Finalized results never need revision."** Business corrections can still be required post-final.
- **"Call `Instant.now()` to close event-time windows."** Worker clocks cannot substitute for proper watermarks.
- **"Key only by date and omit `windowStart`, region."** Causes cross-group overwrites.
- **"Change algorithm within the same generation."** Mixes results with incompatible semantics.
- **"Checkpoint means sink committed once."** Requires source/state/sink coordination.
- **"One `HashMap` works across workers."** Ignores concurrency and distributed recovery.
- **"One partition's watermark represents all."** Slow/idle partitions cause premature closures.
- **"Ignore overdue items if few rows."** A few high-value events can skew reports dramatically.
- **"Check only final money total."** Windows, regions, version numbers, and publication states can all be wrong.

## 17. Questions and Practice Exercises

1. A window emitted `PRELIMINARY 150000`, `ON_TIME 150000`, `CORRECTION 170000`, and `FINAL 170000`. What is current revenue, and why is it not `640000`?
2. Contrast **snapshot/upsert**, **delta**, and **UPDATE_BEFORE/UPDATE_AFTER changelog**. What breaks if a consumer mistakes snapshots for deltas?
3. Window `[09:00,09:05)`, allowed lateness 3 minutes, watermark `09:06`, event time `09:02`: is an edit allowed under this lesson's policy?
4. At watermark `09:08`, how is an event with event time `09:01:30` handled? Why is it overdue in the demo?
5. Watermark `09:08`, event time `09:07:30`: why is this event late relative to the watermark yet still accepted in `09:05–09:10`?
6. When updating an already-emitted `PRELIMINARY`, should you emit a **new snapshot** or a **delta**? How does that depend on the sink contract?
7. Explain why `lateAccepted=3` must not be added as a seventh term to the `received=16` equation.
8. From the 18 publications in the example, select the latest version of each of the four `resultKey`s and verify `SUM=470000`.
9. A finalized window receives `OrderCancelled` for a prior order. What data is needed to retract the old contribution? When is a rebuild required?
10. Design an output schema with `windowStart,windowEnd,region,resultVersion,publicationState,generation,sourceCheckpoint` and explain the unique key.
11. A backfill job G2 runs over an old snapshot while live G1 keeps ingesting. How do you stop G2 from publishing incomplete data or overwriting G1?
12. If the watermark stalls on an idle partition, what happens to window state and resources? What is the trade-off of enabling idle detection?
13. Why might a `CORRECTION v3` already written to the sink need replay after a worker crash? How do you prevent retries from inflating totals?
14. Diagram a tumbling window lifecycle with early trigger, `ON_TIME`, `CORRECTION`, and `FINAL_BY_POLICY`; specify `TOO_LATE` handling.
15. A daily report in New York observes DST. Why shouldn't you use `start+24h` as day end or `[start,end]` intervals?
16. Compare KPIs "events processed by workers per minute" and "revenue per minute by transaction time." Which suits processing time, and which event time?
17. Under sustained backpressure, processing time lags behind event time; what happens to queues, watermark lag, too-late events, and publication SLAs?
18. Add a test to the Java example where an already-counted event changes amount and region. Why is old state or replay needed to compute retraction?
19. If publishing `ON_TIME` per region when some regions are ready and others lag behind, how should UIs display completeness and per-key status?
20. Propose criteria for **business close** of an accounting report distinct from streaming **`FINAL_BY_POLICY`**.

**Takeaway:** **Provisional results** give users early visibility, **updated results** incorporate late or revised contributions, and **finalization timing** sets permissible change boundaries under a given contract. One window can emit **multiple versions** yet has only **one current result per key and generation**. When processing with Java Collections/Stream API, batch, streaming, or distributed systems in **DATA_PROCESSING**, align event time, watermarks, allowed lateness, state/TTL, checkpoints, idempotency, sink versioning, and backfills—while reconciling **received events, counted contributions, published versions, and displayed results**.
