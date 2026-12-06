# Designing Historical Data Ingestion and Backfills

An order analytics system processes fresh data every minute. Months later, the engineering team discovers an unconnected POS source, a batch of late-arriving transactions, and a category normalization bug in an older pipeline version. Today's reports can continue updating normally, yet numbers from earlier days remain wrong. To fix them, the system needs **historical ingestion** or **backfilling** without dropping new events, double-counting contributions, or breaking published summary tables.

This lesson belongs to the **Incremental Processing** chapter of **DATA_PROCESSING**. It connects normalization, filtering, transformation, joining, grouping, and aggregation pipelines using Java Collections and the Stream API with batch, streaming, distributed processing, state management, time windows, backpressure, failures, and verification. The focus is establishing **data boundaries, update contracts, and handoff procedures** between historical data and live incremental processing.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **backfill**, **replay**, **reprocessing**, **catch-up**, and regular incremental processing.
2. Select historical scope, identity keys, source versions, and data cuts to avoid gaps or duplicate processing.
3. Design a flow from a historical snapshot into a live CDC/event stream without losing changes occurring mid-run.
4. Handle **upserts**, record corrections, deletes/tombstones, and retroactive updates to already-computed aggregate groups.
5. Use Java 17, Collections, and the Stream API to demonstrate versioned state updates without double-counting on retries.
6. Choose between **rebuild + atomic publish** and **controlled delta merges** for historical data.
7. Design checkpoints, resource caps, partitioning, state bounds, and rollback plans for batch, streaming, and distributed systems.
8. Verify results via row-count invariants, final versions, monetary totals, time ranges, and reconciliation against the source of truth.

## 2. Which Problems Do Backfills Solve?

A backfill processes a **past data range** to fill missing gaps or reconstruct results under defined rules. It is needed when:

- A new source is integrated today yet holds valid transactions from months ago.
- An upstream system sends delayed transactions carrying old `eventTime` values that only just entered ingestion.
- Earlier pipeline runs had bugs in currency parsing, code normalization, filtering, or joins and published bad numbers.
- Schemas, lookup tables, or business rules change, requiring rebuilding historical results under **new logic versions**.
- A partition or batch failed and the unfinished slice must rerun.
- A system migrates from batch to streaming, needing initial state seeded before consuming live updates.

### Related Yet Distinct Concepts

| Concept | Purpose | Example |
|---|---|---|
| **Incremental processing** | Process only new data/changes since a known boundary | Read CDC events past a checkpointed LSN |
| **Backfill** | Fill in or reprocess a historical range | Load all missed October transactions |
| **Replay** | Re-read the same event stream, typically for recovery or testing | Re-read offsets 1000–2000 of a message log |
| **Reprocessing** | Recompute from raw data, often under new logic | Recompute category codes with mapping v2 |
| **Catch-up** | Close the gap of changes emitted while a backfill ran | Apply CDC from snapshot cut to current head |
| **Targeted backfill** | Reprocess only the affected slice | Recompute PHONE category for three days |

**Not every backfill can be done by "re-reading and appending."** If a target table holds revenue totals and an event was already counted, adding it a second time is wrong. When historical data contains edits or deletes, outputs must be **replaced or adjusted**, not merely appended.

## 3. Real-World Problem: Historical Data Meets Live Data

Suppose a canonical event table tracks revenue by `eventId`, while a live pipeline ingests CDC from the source system.

| Logical point | Event | Source revision | Value |
|---|---|---:|---|
| Historical data | E-01 | 1 | 1,000 cents, PHONE |
| Historical data | E-02 | 1 | 2,000 cents, LAPTOP |
| During backfill | E-01 edited | 2 | 1,200 cents, PHONE |
| During backfill | E-02 deleted | 2 | Tombstone |
| New live data | E-03 | 1 | 700 cents, PHONE |

If a backfill job loads version 1 of E-01 **after** the live pipeline applied version 2, an unguarded overwrite reverts revenue to 1,000. If the backfill treats E-02 version 1 as a new row after a tombstone, the deleted transaction reappears. If edits are processed as **additive deltas** instead of replacing old contributions, totals inflate or shrink wrongly.

You must therefore define two truths:

1. **Record-level source of truth:** for a given `eventId`, which version wins and how are deletes represented?
2. **Aggregate-level source of truth:** can aggregates rebuild from final record state, or must validated `-old + new` deltas apply?

### Event Time Is Not Ingestion Time

| Field | Meaning |
|---|---|
| `eventTime` | When the business event happened; drives event-time reports/windows |
| `ingestedAt` | When data entered the pipeline; tracks lag and operations |
| `sourceRevision` or CDC sequence | Mutation order **for the same entity** per source guarantees |
| `sourceOffset` / LSN / cursor | Position in source log for checkpoints and catch-up |
| `processingTime` | When a worker processes it; does not determine business order |

An event with an October `eventTime` arriving in November still belongs to October's backfill or update. Filtering solely by `ingestedAt >= today` misassigns report dates. Conversely, reading only `eventTime < today` for live handoff can **miss late-arriving changes**; you need source/CDC positions and explicit overlap policies.

## 4. Mandatory Contract Before Backfilling

| Component | Must define | Risk if omitted |
|---|---|---|
| Source scope | Tables, tenants, partitions, dates, how far back | Incomplete runs or wrong scan range |
| Unique key | `(sourceSystem, eventId)` or proper business key | Wrong dedup, overwriting unrelated entities |
| Data grain | Immutable event, order line row, or entity latest state | Confusing append-only with upsert |
| Source version | Ordered revision/sequence and comparison rules | Stale historical record overwrites newer state |
| Deletion | Tombstone/delete events and marker retention | Deleted rows resurrect |
| Time | Event time, processing time, timezone, windows, lateness | Wrong date attribution, dropped late events |
| Transform logic | Parser version, normalization, mappings, joins, FX, rounding | Replaying identical inputs yields different results |
| Write strategy | Conditional upsert, partition replace, staging + publish | Duplicate appends and partial outputs |
| Progress | Source offsets/LSNs and per-partition checkpoints | Data loss during cutover |
| Verification | Record counts, totals, versions, acceptable tolerance | Publishing incomplete data |
| Rollback | Old tables/versions and replayable sources | Unable to recover from broken backfills |

**Clarify whether data is append-only or mutable.** For immutable events, `eventId` can act as a dedup key. For CDC from mutable tables, each entity key can span many revisions; keeping only the first seen drops valid updates. Both require completely different write logic.

## 5. Four Major Phases of a Safe Backfill Plan

```mermaid
flowchart TD
    A[Pin scope and source contract] --> B[Capture historical snapshot at CDC position C]
    B --> C[Backfill into versioned staging / state]
    C --> D[Read CDC changes starting at boundary C]
    D --> E[Merge by key and revision, handle tombstones]
    E --> F[Rebuild or update aggregate results]
    F --> G[Verify scope, row counts, and amounts]
    G --> H{Passes publish criteria?}
    H -->|Yes| I[Switch target pointer/version in controlled manner]
    H -->|No| J[Keep old output, investigate and rerun failed scope]
    I --> K[Hand off to live mode + monitor drift]
```

### 5.1. Pinning the CDC Start Point Alongside the Historical Snapshot

A common strategy when the source supports **CDC-consistent snapshots**:

1. Take a source snapshot at logical cut `C` while recording the matching CDC position (LSN/sequence/offset).
2. Scan that snapshot into staging or a new target table version.
3. Read and apply all changes **after position C** (or from the next position per connector semantics).
4. Once nearly caught up to live, transition to continuous consumption on the CDC stream and checkpoint.

**Follow the connector/DB boundary semantics**, because a CDC marker can mean "last read," "next to read," or a transaction boundary. Never blindly add 1 to an LSN/offset unless the source API explicitly specifies doing so.

If CDC-consistent snapshots are impossible, an alternative is **recording CDC first**, then scanning historical tables, buffering/merging changes by revision, and resolving overlaps. That is more complex: it requires deduplication, out-of-order handling, and proving zero gaps between streams.

### 5.2. Backfilling Into a Verifiable Staging Area Before Publishing

Instead of overwriting user-facing report tables immediately, load into:

- A **staging** table tagged with `jobId`, `backfillRunId`, and normalized data.
- A parallel versioned table `report_v2` alongside `report_v1`.
- Recomputed partitions that **replace** live partitions only after complete validation.

This lets you cross-check totals and catch missing FX rates, bad mappings, or overflows before switching readers. Publishing needs an appropriate boundary, such as a transactional view/pointer swap or atomic partition replacement on storage engines that support it. Never assume sequential write statements are atomic without a transaction.

### 5.3. Catching Up Changes Emitted During Backfill

Backfills can run for hours while new events, edits, and deletes keep arriving. During live catch-up:

- Change records must apply **effectively once in side effects** or idempotently by key and revision.
- Stale records arriving later must not overwrite newer ones.
- Every partition keeps its own position/progress; never use one shared timestamp as a global checkpoint.
- Tombstones need proper ordering and retention so older backfill chunks never resurrect deleted rows.
- Aggregates must derive from data **after** merging versions, rather than summing snapshot and CDC outputs separately.

If the live pipeline keeps writing to the old table during backfill, define a **dual-write** strategy, CDC replay into the new version, or a controlled cutover phase. Dual-writing to two destinations is not automatically atomic; monitor lag and enforce idempotency on each side.

### 5.4. Cutover and Post-Publish Monitoring

Switch users or downstream jobs to the new output version only after reconciliation and catch-up meet criteria. Retain the prior snapshot/version for rollback. Post-cutover, keep monitoring recent figures, watermarks, queue lag, ignored stale revisions, and write failures.

"Job finished" does not equal "backfill complete": verify all source partitions were read, fresh changes applied, outputs pass invariants, and no stray workers still write using old rules.

## 6. Choosing the Write Mode: Append, Upsert, Replace, or Retraction?

| Scenario | Typically appropriate strategy | Note |
|---|---|---|
| Immutable events, unique ID | Append to event table + dedup by ID | Never double-add on replay |
| Versioned entity records | Conditional upsert by revision | Older versions cannot overwrite newer ones |
| Editing an amount already summed | Subtract old contribution, add new contribution | Must know old contribution or rebuild from facts |
| Deleting event/entity | Tombstone + retract old contribution | Retain deletion marker long enough to block stale events |
| Month-wide logic change | Rebuild partition/report_v2 then replace | Avoids missing multi-level group edits |
| Historical join mapping change | Recompute per chosen mapping/version snapshot | Reading new CDC alone misses old unchanged facts that switched groups |

### Aggregate Adjustment Formula

If a record previously contributed `old` and its new version contributes `new`:

```text
newAggregate = oldAggregate - oldContribution + newContribution
```

When deleted, `newContribution = 0`. When moved from PHONE to LAPTOP or from day 27 to day 28, **subtract from the old group** and **add to the new group**.

This is not always plain arithmetic subtraction: `COUNT(DISTINCT)`, medians, top-k, or complex joins require retaining state to invert/adjust or **rebuilding** affected groups/windows. You cannot take an old average and "subtract a record's average."

### Logic Changes Do Not Increment Source Revisions

A record may still hold `sourceRevision = 3` while a new pipeline version classifies it differently due to an updated mapping table. **`sourceRevision` and `transformationVersion` are two orthogonal version axes.** Upserts keyed solely on source revision fail to update unchanged source rows when pipeline logic evolves. When backfilling for logic changes, write outputs under the new transformation version and reconcile before publishing.

## 7. Java 17: Demonstrating Revision-Based Merge Backfill and Re-Aggregation

This example simulates a historical dataset alongside changes arriving during backfill. Each record has a unique `eventId`, per-ID increasing `sourceRevision`, business date, category, amount in cents, and a deletion flag. Assumed contract:

1. For any `eventId`, higher revision is always newer; equal revisions must carry **identical business payloads**.
2. Tombstones carry ID and revision and are retained to block older versions from reappearing.
3. Non-deleted records require valid `businessDate` and `categoryCode`, and non-negative `amountCents`.
4. Each surviving non-deleted record contributes exactly once to `(businessDate, categoryCode)`.
5. All changes in a batch apply to **a state copy**, returning new state only if the batch succeeds; external source/sink transactions are not simulated.

```java
import java.time.LocalDate;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

public class IncrementalBackfillDemo {
    record Fact(
            String eventId,
            long sourceRevision,
            LocalDate businessDate,
            String categoryCode,
            long amountCents,
            boolean deleted
    ) {}

    record GroupKey(LocalDate day, String categoryCode) {}

    record State(
            Map<String, Fact> latestById,
            Map<GroupKey, Long> totalCentsByGroup
    ) {
        State {
            latestById = Map.copyOf(latestById);
            totalCentsByGroup = Map.copyOf(totalCentsByGroup);
        }

        static State empty() {
            return new State(Map.of(), Map.of());
        }
    }

    static void validate(Fact fact) {
        if (fact == null || fact.eventId() == null
                || fact.eventId().isBlank()
                || fact.sourceRevision() <= 0) {
            throw new IllegalArgumentException("Invalid ID/revision");
        }
        if (!fact.deleted()
                && (fact.businessDate() == null
                    || fact.categoryCode() == null
                    || fact.categoryCode().isBlank()
                    || fact.amountCents() < 0)) {
            throw new IllegalArgumentException(
                    "Non-deleted record has invalid fields");
        }
    }

    static void adjust(
            Map<GroupKey, Long> totals, Fact fact, boolean add
    ) {
        if (fact.deleted()) return;

        GroupKey key = new GroupKey(
                fact.businessDate(), fact.categoryCode());
        long previous = totals.getOrDefault(key, 0L);
        long next = add
                ? Math.addExact(previous, fact.amountCents())
                : Math.subtractExact(previous, fact.amountCents());
        if (next == 0L) {
            totals.remove(key);
        } else {
            totals.put(key, next);
        }
    }

    static State applyBatch(State current, List<Fact> changes) {
        Map<String, Fact> latest = new HashMap<>(current.latestById());
        Map<GroupKey, Long> totals =
                new HashMap<>(current.totalCentsByGroup());

        for (Fact incoming : changes) {
            validate(incoming);
            Fact old = latest.get(incoming.eventId());
            if (old != null) {
                if (incoming.sourceRevision() < old.sourceRevision()) {
                    continue; // Stale history; do not resurrect/regress.
                }
                if (incoming.sourceRevision() == old.sourceRevision()) {
                    if (!incoming.equals(old)) {
                        throw new IllegalStateException(
                                "Same revision with differing payload");
                    }
                    continue; // Duplicate retry; do not double-count.
                }
                adjust(totals, old, false); // Retract old contribution.
            }

            adjust(totals, incoming, true); // Add new if not deleted.
            latest.put(incoming.eventId(), incoming);
        }
        return new State(latest, totals);
    }

    static Fact fact(
            String id, long revision, String day,
            String category, long cents
    ) {
        return new Fact(
                id, revision, LocalDate.parse(day),
                category, cents, false);
    }

    static void printTotals(State state) {
        Comparator<GroupKey> byDayAndCategory =
                Comparator.comparing(GroupKey::day)
                        .thenComparing(GroupKey::categoryCode);
        Map<GroupKey, Long> sorted = new TreeMap<>(byDayAndCategory);
        sorted.putAll(state.totalCentsByGroup());
        sorted.forEach((key, cents) ->
                System.out.println(key.day() + " | "
                        + key.categoryCode() + " | " + cents));
    }

    public static void main(String[] args) {
        List<Fact> historical = List.of(
                fact("E-01", 1, "2026-11-27", "PHONE", 1000),
                fact("E-02", 1, "2026-11-27", "LAPTOP", 2000),
                fact("E-03", 1, "2026-11-28", "PHONE", 500)
        );

        // Changes arriving during backfill, including edits,
        // deletes, new records, and stale/duplicate replays.
        List<Fact> catchUp = List.of(
                fact("E-01", 2, "2026-11-27", "PHONE", 1200),
                new Fact("E-02", 2, null, null, 0, true),
                fact("E-04", 1, "2026-11-28", "PHONE", 700),
                fact("E-03", 2, "2026-11-27", "LAPTOP", 500),
                fact("E-01", 2, "2026-11-27", "PHONE", 1200),
                fact("E-01", 1, "2026-11-27", "PHONE", 1000)
        );

        State afterHistory = applyBatch(State.empty(), historical);
        State afterCatchUp = applyBatch(afterHistory, catchUp);
        printTotals(afterCatchUp);
    }
}
```

Output:

```text
2026-11-27 | LAPTOP | 500
2026-11-27 | PHONE  | 1200
2026-11-28 | PHONE  | 700
```

Final total equals **2,400 cents**. Step-by-step explanation:

- Historical data starts at `1,000 + 2,000 + 500 = 3,500` cents.
- E-01 is edited from 1,000 to 1,200: total rises by 200.
- E-02 is deleted: total drops by 2,000; **tombstone revision 2** is retained.
- E-04 arrives: total rises by 700.
- E-03 moves from `(2026-11-28, PHONE)` to `(2026-11-27, LAPTOP)`; grand total stays flat while **two groups** change.
- E-01 revision 2 replays: not added again.
- E-01 revision 1 arrives late afterward: does not overwrite revision 2.

Thus `3,500 + 200 - 2,000 + 700 = 2,400`. Each final group holds only the contributions of **surviving records at their highest revision** per contract.

### Example Limitations

This demo uses an in-RAM `Map<String, Fact>` to explain the algorithm. It **lacks** CDC connectors, database transactions, durable checkpoints, multi-worker coordination, tombstone retention, and sink output. Those belong in real production systems.

Specifically:

- Revisions are meaningful only if the source provides **reliable ordering per `eventId`**. Machine-generated timestamps are not monotonic revisions by default.
- `State.applyBatch()` is an in-memory transformation; it does not ensure atomicity across new state, source offsets, and destination databases.
- `latestById` grows with distinct IDs; unbounded streams require persistent state stores/retention and tombstone policies rather than unlimited heap growth.
- When schemas or classification logic change without incrementing `sourceRevision`, reports must recompute under the new transformation version; the demo does not automate that.
- When two records share a revision with differing content, the code throws to avoid arrival-order bias rather than adding money arbitrarily.
- Using `long` cents simplifies totals; real financial data may need currencies/units, `BigDecimal`, and overflow guards.

## 8. Database Backfills: Staging and Conditional Upsert

Illustrative **PostgreSQL**-style SQL for a versioned fact table:

```sql
-- Normalized and deduplicated staging table:
-- each (source_system, event_id) has at most one final row
-- in this batch, with a trustworthy source_revision.

INSERT INTO canonical_event AS current_event (
    source_system,
    event_id,
    source_revision,
    business_date,
    category_code,
    amount_cents,
    is_deleted
)
SELECT
    source_system,
    event_id,
    source_revision,
    business_date,
    category_code,
    amount_cents,
    is_deleted
FROM backfill_staging
WHERE TRUE
ON CONFLICT (source_system, event_id)
DO UPDATE SET
    source_revision = EXCLUDED.source_revision,
    business_date = EXCLUDED.business_date,
    category_code = EXCLUDED.category_code,
    amount_cents = EXCLUDED.amount_cents,
    is_deleted = EXCLUDED.is_deleted
WHERE current_event.source_revision < EXCLUDED.source_revision;
```

`ON CONFLICT` requires a matching **unique constraint or unique index**. Before running, `backfill_staging` must contain **at most one row per key** per command: PostgreSQL errors if `INSERT ... ON CONFLICT DO UPDATE` attempts to affect the same target row twice in one statement.

Preparation steps must detect differing payloads sharing the same `sourceRevision` instead of silently skipping them. The `WHERE` clause prevents stale revisions from overwriting newer ones; it **does not detect same-revision content conflicts** automatically.

Persisting tombstones as `is_deleted = TRUE` with the new revision blocks older historical snapshots from "resurrecting" deleted rows. Never purge tombstones immediately after applying CDC if stale historical snapshots/backfills might still arrive.

### Writing Facts Correctly Does Not Guarantee Correct Aggregates

If `canonical_event` updates from 1,000 to 1,200, a pre-materialized daily sales table that previously summed 1,000 **does not automatically become 1,200** unless explicitly updated. Two options:

1. **Rebuild affected partitions/groups:** read surviving merged facts, recompute sum/count, and publish replacement outputs.
2. **Incremental deltas:** know old/new versions and apply `-old + new` within an appropriate transaction or idempotent mechanism so each change contributes once.

Example SQL rebuilding subtotals from merged facts:

```sql
-- Read from a consistent snapshot / transaction.
SELECT
    business_date,
    category_code,
    COUNT(*) AS event_count,
    SUM(amount_cents) AS total_cents
FROM canonical_event
WHERE is_deleted = FALSE
  AND business_date >= DATE '2026-11-27'
  AND business_date < DATE '2026-11-29'
GROUP BY business_date, category_code;
```

**Do not** `DELETE` old results and `INSERT` piecemeal while users query the table if storage lacks snapshot transactions or versioned publication. Use staging and swap versions using mechanisms supported by the target store.

## 9. Logic-Driven Backfills: When Must You Rebuild the Entire Scope?

A pipeline updates its `categoryAlias` normalizer or category lookup table. No new source events arrive; every event's `sourceRevision` stays identical. Yet transactions formerly grouped into `OTHER` must now move to `PHONE`.

Running incremental CDC alone leaves historical data **unfixed**. The right workflow is typically:

1. Pin the affected scope: all events using that alias within the mapping's effective range.
2. Pin the new logic version, mapping snapshot, and needed reference tables.
3. Reprocess from **authoritative raw data** or facts retaining enough attributes to re-transform.
4. Write into newly versioned output tables/partitions; reconcile counts and totals over the same scope.
5. Publish atomically or swap pointers per rules without mixing two logic versions in one report.

**Blast radius can exceed one partition:** if a fix shifts `eventTime` from day 27 to day 28, recompute **both day 27 and day 28**. If historical effective mappings change, older events can switch groups without emitting any fact CDC events.

Never confuse **recomputing existing data under new logic** with **processing new source revisions**. Both can occur in one backfill campaign, yet each needs separate verification and versioning.

## 10. Slicing Historical Scope and Orchestrating Work

Multi-month backfills must be sliced for resource control and retryability:

| Slicing axis | Example | Key caution |
|---|---|---|
| Event-time day/month | `[2026-10-01, 2026-10-02)` | Late events or date edits require updating older partitions |
| ID key range | `eventId` A through F | Suits uniform keys; requires non-overlapping bounds |
| Source partition | CDC partitions 0–N, file buckets | Track per-partition progress to avoid skipped ranges |
| Tenant/source | POS region A, POS region B | Dedup keys can collide across tenants; namespace fully |
| Shard + day | `(day, hash(eventId) mod P)` | Enables parallelism yet needs clean result merging |

**Slicing ranges does not make every computation independent.** If deduplication spans across days, processing days independently can double-count boundary events. If effective-range joins or session windows cross midnight, slices need **overlaps** or boundary state, then must avoid emitting overlapping outputs twice.

### Boundaries and Checkpoints

Use **half-open** intervals `[start, end)` so adjacent slices neither overlap nor leave gaps:

```text
Day 1: [2026-11-27T00:00Z, 2026-11-28T00:00Z)
Day 2: [2026-11-28T00:00Z, 2026-11-29T00:00Z)
```

If daily contracts use Vietnam time or customer timezones, compute boundaries via the proper `ZoneId` and convert to `Instant` when needed. Never assume every day is exactly 24 hours in DST-observing timezones.

A slice manifest might record:

```text
backfillRunId
sourceId / snapshotId / sourcePosition
rangeStart, rangeEnd, timezone
transformationVersion, mappingVersion
targetVersion / outputPartition
attempt, status, rowCount, checksum/summary
completedAt
```

Mark a slice `COMPLETED` only after data and writes are verified per contract. If a worker dies after writing yet before marking success, rerunning must **not duplicate outputs**.

## 11. Batch, Streaming, and Distributed Systems

### 11.1. Batch

In batch, pin source snapshots, process ranges systematically, and record per-partition checksums/counts. Backfill tasks should carry `backfillRunId` and **idempotent outputs**: retrying a slice replaces its exact version rather than appending another partial chunk to live tables.

When reading multiple files, never rely on directory listing order to decide which record is newest; use keys and source versions. With the Java Stream API, `groupingBy` and `sum` run strictly within a JVM; large volumes require chunked reads or distributed engines.

### 11.2. Active Streaming

Live streams continue ingesting while backfills run. Guard the **overlap boundary** between historical loads and new changes:

- Take a CDC-position-consistent snapshot if supported by the platform.
- Retain or replay all changes past the snapshot cut and apply using trusted revisions.
- Update appropriate event-time windows for late records per late-data policy via upserts/retractions.
- When transformation logic changes, coordinate versions between backfill and live; prevent v2 backfill from running while v1 live keeps writing into v2 targets.
- Shift traffic only after live state/offsets restore or sync to the new version.

Watermarks manage **event-time** progress and window emission; they **do not replace CDC offsets** to prove full source coverage. An event with an old `eventTime` newly appearing in CDC must follow historical policies rather than being assumed already in the snapshot.

### 11.3. Distributed

Across multiple workers:

- Partition consistently by key so all revisions of an entity merge cleanly.
- Maintain separate per-partition checkpoints; never let one shared `lastProcessedTimestamp` represent all sources.
- Ensure each slice commits **effectively once** or via idempotent replacement.
- Enforce `sourceRevision` checks at durable storage, not only in worker RAM.
- Monitor key skew, join fan-out, spilling, and DB load during historical scans.
- When scaling workers, preserve key/state mappings and retryability for unfinished slices.

Adding workers does not speed up backfills if the source caps connections or throughput. Scanning months of history can starve live streams by saturating table locks, I/O, or sinks.

## 12. Throttling, State Bounds, and Backpressure

Running backfills as fast as possible **is not always optimal**. Starving live streams or exhausting production DB connections builds backlogs and breaches SLAs.

| Load source | Mitigation |
|---|---|
| Source DB reads | Cap query concurrency, scan indexed ranges, read replicas/snapshots where appropriate |
| Network & shuffle | Sensible partitioning, partial aggregation, bounded batch bytes |
| Reference tables | Versioned snapshots/caches, avoid N+1 remote lookups |
| Sink | Cap write concurrency, keyed batch/upserts, watch deadlocks/transactions |
| Dedup/aggregate state | Contracted TTLs/retention, proper state backends, measure cardinality |
| Live streaming | Prioritize live resources, monitor consumer lag and watermarks |
| Failure retries | Exponential backoff with jitter, max attempts, avoid retry storms |

When backfills exceed heap capacity for retaining all `eventId`s, offload state to durable indexed storage or controlled partitions. Purge tombstones and revision metadata only when confident no older backfill/replay can overwrite newer state; saving memory must never resurrect deleted records.

### Capacity Estimation

Re-reading `N` events at a safe sustained rate `r` events/sec sets a minimum runtime floor driven by `N/r`, excluding joins, network, retries, checkpoints, and publishing. State footprint scales with **distinct keys**, not just batch size. Estimate key cardinality, join fan-out, WAL/CDC retention size during catch-up, and backlog recovery time after throttling.

## 13. Post-Backfill Verification

### 13.1. Record-Set Invariants

Under latest-revision + tombstones, let `E` be the distinct IDs observed in scope, and `latest(e)` be the highest valid revision for ID `e`. Once caught up:

```text
expectedActiveFacts
  = { latest(e) | e in E and latest(e).deleted = false }

expectedTotals[group]
  = SUM(contribution(fact) for each fact in expectedActiveFacts
        belonging to group)
```

For mutable fact tables, avoid checking `rowCount` alone because tombstones may stay stored to block resurrection. Distinguish **retained keys/versions for recovery** from **active contributing facts**.

### 13.2. Aggregate Reconciliation

For identical scope and logic version:

```text
Aggregate(rebuild from latest active facts)
   == Aggregate(after applying delta changes)
```

In the Java example:

```text
Historical total: 3,500 cents
Corrected total:  2,400 cents

27/11 LAPTOP:  500 cents
27/11 PHONE:  1,200 cents
28/11 PHONE:    700 cents
Total:        2,400 cents
```

If both sides differ, check rejected records, revision conflicts, tombstones, group/day moves, mappings/FX, join duplicates, missing offsets, and rounding rules. With multi-currency amounts, reconcile totals **within identical currencies or verified conversion bases**.

### 13.3. Required Test Suite

| Scenario | Expectation |
|---|---|
| Run the same slice twice | Business output unchanged |
| Old snapshot overlaps new CDC | Latest revision retained, no lost updates |
| Lower revision arrives after higher revision | Newer record not overwritten |
| Same revision, differing payload | Conflict raised; never chosen arbitrarily |
| Tombstone arrives before old history | Historical record does not resurrect entity |
| Correction edits amount | Old contribution subtracted, new added |
| Correction edits date/category | Old group subtracted, new group added |
| Change redelivered via retry | Affects total only once |
| Backfill fails mid-batch | Resumes from checkpoint/manifest without duplicate appends |
| Logic v1 and v2 differ | Builds separate v2 output without faking `sourceRevision` |
| Late event in published window | Handled per late-data policy; sink adjusted if permitted |
| Unexpected 1-to-many mapping join | Fan-out blocked/reconciled prior to aggregate |
| Dual-version read | Never mix `report_v1`/`report_v2` data in one response |
| Scale workers up/down | Retries and keyed state preserve results |
| CDC log lost to retention | Gap detected; catch-up never falsely reported complete |

### 13.4. Operational Observability

Essential metrics:

- `backfill_rows_scanned`, `rows_valid`, `rows_rejected`, and `partitions_completed`.
- `cdc_lag`, `source_offsets`, `last_completed_checkpoint`, and source snapshot age.
- `upsert_inserted`, `upsert_updated`, `stale_revision_ignored`, `duplicate_revision_ignored`, and `revision_conflict`.
- `tombstones_seen`, `late_events`, `retractions_applied`, and `aggregate_diff`.
- Live job throughput and latency during backfill; queue backlog, DB I/O, write latency, state size.
- Per-worker logic/mapping versions, verified staging partition counts, and publish state.

Never use raw `eventId` as a metric label due to extreme cardinality. Investigate individual IDs via audit logs or access-controlled queries.

## 14. Release and Rollback Plan

A deployment plan typically follows:

1. **Prepare:** document bug/scope, size affected data, lock schema and versions; confirm source history/CDC suffices for replay.
2. **Build:** create staging/report v2, backfill by slice, record per-slice checkpoints and stats.
3. **Catch-up:** consume CDC from source cut, merge by revision/tombstone, bring lag down to acceptable limits.
4. **Validate:** compare new facts and aggregates against source snapshots and expectations; explain all discrepancies.
5. **Publish:** switch queries/consumers to the new version via clean boundaries; align live writers.
6. **Monitor:** track fresh data, late events, and v1/v2 parity during stabilization.
7. **Rollback:** revert pointers to old output **only if** the old version stayed updated or can catch up accurately; never treat rollback as a simple table rename once live writes moved on.
8. **Retire:** after monitoring and retention windows pass, purge old staging/checkpoints/versions per policy.

**When atomic publish is unavailable:** configure downstream pipelines to read explicit versions or guard against readers seeing half-old, half-new data. Document the exact consistency limits your target storage actually supports.

## 15. Common Mistakes

1. **Reading history and appending to aggregate tables.** Previously counted records get summed again.
2. **Using only `eventTime` for history–live handoff.** Drops late updates carrying old event times.
3. **Not keeping the CDC position tied to the source snapshot.** Creates gaps between backfill and live.
4. **Overwriting newer records with older historical ones.** Unguarded upserts lacking reliable revisions or source order.
5. **Purging tombstones too early.** Stale backfill data resurrects deleted records.
6. **Adding edited amounts directly to totals.** Fails to subtract prior contributions.
7. **Forgetting the old group when date or category changes.** Old group keeps phantom amounts while new group adds.
8. **Assuming every metric supports delta subtraction.** Distinct counts, percentiles, and complex joins may need rebuilds.
9. **Using `sourceRevision` to signal pipeline logic changes.** Fails to reprocess records unchanged at the source.
10. **Backfilling directly into production tables while users read.** Exposes half-old, half-new numbers.
11. **Splitting days independently when dedup/joins/windows cross midnight.** Drops needed state or double-counts overlaps.
12. **Scaling parallelism blindly to "go faster."** Starves databases, live streams, and sinks.
13. **Checking job exit status without checking data.** Duplicates or gaps still get published.
14. **Omitting mapping/FX/rule versions.** Backfills become irreproducible and incomparable to prior reports.
15. **Rolling back without considering live writers.** Un-updated old tables miss recent events.

## 16. Practice Exercises

**Exercise 1 — Snapshot/CDC boundary.** A source snapshot pins at LSN C; the backfill takes 3 hours. During those 3 hours, 20,000 updates and 500 deletes happen. Describe how to catch up without losing them, and explain why `eventTime >= snapshotTime` is insufficient.

**Exercise 2 — Versioned upsert.** E-01 version 2 is already in the target table. A backfill worker later sends E-01 version 1. Specify the proper update condition and what happens if the source lacks trustworthy revisions.

**Exercise 3 — Tombstones.** E-02 was deleted at revision 5. An old snapshot carrying E-02 revision 3 loads late. Why retain deletion metadata and revision instead of physically deleting E-02 from the target table?

**Exercise 4 — Recomputing totals.** A PHONE transaction of 1,000 cents on day 27 is corrected to LAPTOP 1,400 cents on day 28. List all adjustments across both groups and related subtotals; state the error if you simply add 1,400 to day 28.

**Exercise 5 — New-logic backfill.** Normalization for category `"DT"` shifts from OTHER to PHONE without incrementing `sourceRevision`. Design a v2 backfill so older orders reclassify cleanly and reports never mix v1/v2.

**Exercise 6 — Retries.** A job processes slice `[2026-11-27, 2026-11-28)`, writes half its output, then crashes before marking completion. Propose staging/transaction/replacement mechanics for safe retries plus manifest fields to track.

**Exercise 7 — Streaming.** A late event belongs to an already-published window and arrives two days late. When should the system update published results vs. route to separate reconciliation? Which parameters for watermarks, allowed lateness, and reporting policies must be defined upfront?

**Exercise 8 — Resources.** A campaign backfills 500 million rows while live consumers have tight CPU/I/O headroom. Design worker caps, batch sizes, write throttling, live priority, checkpoints, and alerts; explain why maximizing backfill throughput is not always optimal.

**Exercise 9 — Verification.** A backfill has 1 million source IDs, 950,000 active facts after picking final revisions, and 50,000 tombstones. Distinguish state key count from aggregated fact count, define invariants, and describe total reconciliation against an independent rebuild.

**Exercise 10 — Partitioning.** Two jobs process consecutive days, yet a new revision of `eventId` moves `businessDate` from day 1 to day 2. Why isn't rebuilding day 2 alone sufficient? What is required to fix day 1's output as well?

## 17. Takeaways

**A backfill is not merely "rerunning old data."** It is the controlled convergence of history and live changes toward **one consistent final state**, followed by verified publication. Sound designs align source keys and revisions, CDC-bound snapshots, overlap handling, tombstones, corrections, and time boundaries; while strictly separating **source data versions** from **transformation logic versions**.

In DATA_PROCESSING, historical data touches every stage: normalization, filtering, deduplication, joins, `groupBy`, aggregations, and event-time windows. Prefer **staging + verification + controlled publish**, or **idempotent deltas** when state and transaction support exist. Throttle resources to protect live streams, checkpoint every slice, and verify via **independent rebuilds from latest active facts**. Declare a backfill complete only when zero source gaps remain, zero duplicate contributions exist, post-publish numbers reconcile, and rollback plans are confirmed.
