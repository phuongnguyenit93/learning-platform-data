# Handling Old Results on Reruns or Algorithm Changes

> **Chapter:** Output Publication  
> **Module:** DATA_PROCESSING  
> **Goal:** Distinguish data reruns from algorithm changes; decide when to retain, replace, retract, or amend published results; manage snapshots, versions, staging, validation, atomic publication, rollbacks, and audit trails so batch, streaming, and distributed systems never mix old and new results.

A system generates daily revenue reports. Initially, algorithm **v1** counts all `PAID` transactions, including `TEST` environment transactions per existing policy. Later, product requirements change: algorithm **v2** counts only `PAID` transactions on the `LIVE` channel. Given the same input dataset, v1 and v2 produce two different totals.

If the pipeline merely **appends** v2 results where v1 already sits, a `SUM` query can add both versions together, inflating revenue. If it overwrites group by group in place, readers can see part v2 alongside part v1. If it deletes old results before the new job completes, a mid-flight failure leaves the dashboard with no valid data to serve.

This lesson solves the core question: **When rerunning or changing algorithms, how should already-published results be handled so users observe one consistent, explainable, and recoverable version?**

## 1. Understanding "Old Results" and the Scope to Replace

A published result is not merely a table of numbers. It is a product of specific inputs and rules:

\[
O = F(I,V,D,C),
\]

where:

- **I:** Input snapshot, source scope, source offsets/file checksums, and event-identity rules.
- **V:** Version of code, algorithm, normalization, filtering, dedup, grouping, and aggregation.
- **D:** Reference data, catalogs, exchange rates, or dimension snapshots used during JOINs.
- **C:** Business configuration, timezone, units, decimal/rounding, and window/cutoff rules.
- **O:** Computed output for a clearly defined **dataset scope**.

Two old/new outputs O should be compared directly only after verifying **whether they serve the same business scope**.

Example of a dataset scope:

~~~text
dataset           = daily-revenue-usd
businessDate      = 2026-11-28 (UTC)
currency          = USD
tenant            = demo
outputGrain       = (businessDate, productId)
referenceVersion  = catalog-C17
~~~

Outputs sharing the same scope compete to become the **active revision**; outputs belonging to other dates, tenants, or currencies can coexist side by side.

### Four Concepts Not to Conflate

| Concept | Meaning | Example |
| --- | --- | --- |
| **Run/attempt** | One execution of a job | job-879, attempt 2 |
| **Algorithm version** | Computation rules applied | revenue-v1 or revenue-v2 |
| **Output revision** | Immutable, verifiable result snapshot | R101, R102 |
| **Active publication** | Pointer/manifest indicating which version consumers should read | active = R102 |

A run can fail without producing a valid revision. An algorithm can be rerun multiple times over the same snapshot; equivalent results do not necessarily require publishing a brand-new version. A created revision is not necessarily **published**.

## 2. Rerunning the Same Algorithm vs. Changing the Algorithm

There are at least five scenarios:

| Scenario | Inputs | Algorithm | How to Handle Old Results |
| --- | --- | --- | --- |
| **Same-attempt retry** | Unchanged | Unchanged | Create no extra business effect; check idempotency |
| **Full job rerun** | Same snapshot | Same version | Compare results; if identical, usually no need to switch active |
| **New-source backfill** | Different snapshot/range or late historical data | May stay same | Create a new revision or correction with provenance |
| **Algorithm migration** | Same snapshot | v1 → v2 | Compute full v2, diff, and replace old per policy |
| **Reference/rule correction** | Same facts, amended dimension or rule | Dependency changed | Create new revision, review affected groups |
| **Schema/output-grain migration** | Possibly same data | Keys/format changed | Replace whole data scope, handle legacy keys and compatibility |

**Rerun** means recomputing, not automatically **republishing**. Rerunning with the same inputs/rules can verify the system or recover staging after a crash without changing what users currently see.

**Algorithm changes** can cause intentional differences; never treat every number differing from v1 as a bug. Explain differences via `ruleVersion`, identical comparison scopes, and approved QA criteria.

### Why "Just Append the New Version" Fails Easily

Suppose old data has 250 USD revenue and recomputed data has 220 USD. If a consumer sums across both snapshots without filtering by revision:

\[
250+220=470\ \mathrm{USD}.
\]

This is not new revenue. It is the **same set of transactions expressed under two algorithms**. Hence outputs must carry revisions, with a mechanism to select strictly one active version or apply identified deltas/retractions.

## 3. Define the Publication Contract Before Writing to the Sink

A minimal output contract should state:

- **Dataset ID and grain:** What does one row represent? Day + product + currency, or one event?
- **Input scope:** SnapshotId, offsets/cutoff, rules for deleted/late data, and completeness.
- **Algorithm/rule version:** Normalization, filtering, joining, dedup, aggregation, rounding.
- **Reference version:** Catalog, FX rates, effective-date history, or enrichment data.
- **Output revision:** Immutable data snapshot with ID and fingerprint.
- **State:** `STAGED`, `VALIDATED`, `PUBLISHED`, `SUPERSEDED`, `REJECTED`, `ROLLED_BACK`, or `RETAINED` per publication semantics.
- **Publish policy:** Snapshot replacement, keyed upsert, delta/retraction, or append-log correction.
- **Consumer contract:** How do readers select the latest version? Are key deletions, rollbacks, and legacy schemas supported?
- **Retention and rollback:** How long are old versions kept, and is reverting permitted?
- **Validation:** Mandatory invariants before flipping the active pointer.

### Result States and Visibility

~~~mermaid
stateDiagram-v2
    [*] --> COMPUTING
    COMPUTING --> STAGED: Write isolated candidate
    STAGED --> VALIDATING: Reconcile counts, keys, sums
    VALIDATING --> VALIDATED: All required checks pass
    VALIDATING --> REJECTED: Quality gate fails
    VALIDATED --> PUBLISHED: Atomic publish decision
    PUBLISHED --> SUPERSEDED: New revision becomes active
    SUPERSEDED --> RETAINED: Keep for audit and rollback
    VALIDATED --> REJECTED: Cancel or obsolete before publish
    REJECTED --> [*]
~~~

**PUBLISHED** in the diagram means the revision became active at some point; later it may become `SUPERSEDED`. A **STAGED** snapshot must never be treated as official simply because staging files or tables exist.

### Publication Domain and Atomicity

Switching the active pointer can apply to:

- An entire dataset for a day.
- One tenant.
- An independently scoped set of partitions.
- One window/event-time key.

State the **atomic scope**. If the system swaps partition by partition, readers can see mixed versions within a multi-partition query. If a daily report requires whole-day consistency, use a whole-day publication transaction/manifest rather than 100 uncoordinated upserts lacking proper isolation.

## 4. Choosing Among Four Strategies for Handling Old Results

| Strategy | Mechanism | When Appropriate | Major Trap |
| --- | --- | --- | --- |
| **Snapshot replacement + atomic pointer** | Write new revision separately, validate, flip active pointer | Batch reports, multi-row dataset reads | Pointer and data must become visible consistently |
| **Keyed full-state upsert** | Write new values by `(scope,key,revision)` | Materialized views supporting keyed replace | Keys absent in v2 must be deleted/tombstoned |
| **Delta/retraction changelog** | Emit `new - old` diffs per key | Streaming aggregates, update-aware downstream | Duplicate deltas or out-of-order applies corrupt sums |
| **Append immutable revisions** | Keep all versions; consumers pick valid active/latest | Audits, data lakes, event-sourced/report snapshots | `SUM` across revisions multiplies revenue |

A system can **combine** immutable history appends with an active pointer: retain every revision for audit while exposing only one validated version to primary queries.

### Dangerous Approach: Delete First, Write Later

~~~text
DELETE old published rows
WRITE new rows, one partition at a time
~~~

If the job stops halfway, users see missing or mixed data. Within a wide-enough transaction, delete+insert can be atomic; across broad file stores/partitions, transactions rarely span everything. Writing candidates separately and switching the manifest/pointer **after** completeness is far safer.

### Dangerous Approach: Upserting Only Keys Present in v2

Suppose algorithm v1 produced groups X, Y, Z. Algorithm v2 eliminates group Y entirely. If you upsert only X and Z, the old Y record **remains** and gets counted in the new report.

You must handle the **removed key set**:

\[
K_{\mathrm{removed}}=K_{\mathrm{old}}\setminus K_{\mathrm{new}}.
\]

In keyed views, these keys need properly versioned tombstones/deletes. With full snapshot replacement, readers switch cleanly to the new keyset so Y disappears from the active view.

## 5. Sample Dataset: Same Facts, Two Revenue Rules

We use 2026-11-28 UTC, currency USD, and two algorithms:

- **v1:** Sum transactions with status **PAID** (both `LIVE` and `TEST` channels).
- **v2:** Sum transactions that are **PAID and LIVE**; exclude `TEST` per the new rule.

Both rules are explicit; moving from v1 to v2 is a **contract change**, not an automatic conclusion that v1 was buggy.

### 5.1. Input Snapshot S42

| Row | eventId | productId | status | channel | Amount USD | Notes |
| ---: | --- | --- | --- | --- | ---: | --- |
| 1 | E01 | A | PAID | LIVE | 100.00 | Unique |
| 2 | E02 | A | PAID | LIVE | 40.00 | Unique |
| 3 | E03 | B | PAID | LIVE | 50.00 | Unique |
| 4 | E04 | B | PAID | TEST | 30.00 | v1 includes, v2 excludes |
| 5 | E05 | C | PAID | LIVE | 20.00 | Unique |
| 6 | E06 | A | PAID | LIVE | 10.00 | Unique |
| 7 | E07 | C | PENDING | LIVE | 25.00 | Both exclude |
| 8 | E03 | B | PAID | LIVE | 50.00 | Replay E03 |
| 9 | E06 | A | PAID | LIVE | 10.00 | Replay E06 |

There are **9 raw messages, 7 unique eventIds, 2 replays**. Same ID with a differing canonical payload must raise a conflict or follow an explicit version rule—never pick first-arrival arbitrarily.

### 5.2. Comparing Results

| productId | v1 SUM USD | v1 COUNT | v2 SUM USD | v2 COUNT | Delta SUM (v2−v1) |
| --- | ---: | ---: | ---: | ---: | ---: |
| A | 150.00 | 3 | 150.00 | 3 | 0.00 |
| B | 80.00 | 2 | 50.00 | 1 | -30.00 |
| C | 20.00 | 1 | 20.00 | 1 | 0.00 |
| **Total** | **250.00** | **6** | **220.00** | **5** | **-30.00** |

- **R101:** Result snapshot for algorithm v1, total 250.00 USD.
- **R102:** Result snapshot for algorithm v2, total 220.00 USD.
- The -30.00 USD diff equals E04=30.00 on channel TEST.

**A report delta is not a new payment transaction.** If downstream is a fact/ledger table, never insert a synthetic -30 USD payment. If downstream is a delta-aware materialized aggregate, emit an adjustment carrying key, version, and `operationId`, applied once.

### 5.3. An Identical Rerun Can Be a No-Op

Rerunning v1 on S42 with identical schema, normalization, reference data, and `ruleVersion` must yield the same Map A/B/C and total 250.00. If canonical results match, no new business publication effect is needed. If they differ, investigate unpinned inputs/references, floating-point drift, wall-clock/randomness, or orchestration races—never blindly overwrite serving data.

## 6. Stage First, Validate, Then Publish Atomically

~~~mermaid
flowchart TD
    I["Pin S42, v2, reference version"] --> C["Compute candidate for full scope"]
    C --> S["Write isolated staging R102"]
    S --> V["Validate row counts, keys and totals"]
    V --> D{"Quality gate passed?"}
    D -- "No" --> F["Reject candidate, keep R101 active"]
    D -- "Yes" --> P["Atomic CAS publish pointer"]
    P --> R["Readers choose R102"]
    R --> H["Retain R101 for audit / rollback"]
    F --> Q["Repair / rerun with versioned evidence"]
~~~

Key steps:

1. **Staging isolation:** Never expose unfinished candidates to consumers.
2. **Completion barrier:** All required shards/partitions completed; no mandatory data missing.
3. **Quality gate:** Reconcile raw, unique, filtered, per-group sum/count, currency, and reference snapshot.
4. **Manifest:** Complete list of partitions/files and checksums for the new revision.
5. **Visibility:** Both manifest and data are durable/readable before switching active.
6. **Atomic publication:** Flip pointer only when expected generation and revision match.
7. **Retention:** Retain old version for audit and rollback; never delete data still read by active readers.
8. **Failure isolation:** A failing R102 job must never make R101 vanish.

### Atomicity Depends on the Storage System

A filesystem may offer atomic renames within constraints. Object storage has different semantics; databases offer transactions/CAS; table formats use transaction logs/manifests to swap snapshots. Never assume uploading the last file automatically publishes the whole dataset atomically.

**Consumer contracts** must ensure each query reads **one complete revision**. If whole-day atomicity is needed, do not settle for per-`productId` atomicity that lets multiple versions coexist in one query.

## 7. Readers Must Pin the Active Revision for an Entire Read Session

Example layout:

~~~text
revision_store/
  R101/manifest + immutable data
  R102/manifest + immutable data

publication_pointer:
  datasetScope = demo/2026-11-28/USD
  generation   = 2
  active       = R102
~~~

Readers fetch the pointer **once**, open the manifest, and read all groups/partitions belonging to that revision. If the pointer changes mid-query, the reader finishes on its pinned version or restarts the entire query per policy—**never combining half R101 and half R102**.

### Generation Differs from Revision ID

On an approved rollback, the pointer can revert to R101's data, yet **generation must never decrease**:

~~~text
generation=1 active=R101
generation=2 active=R102
generation=3 active=R101  (recorded rollback)
~~~

Revision ID identifies immutable data; generation identifies the **sequence of publish decisions**. This blocks stale writers via compare-and-swap and documents rollback as a new action rather than turning back time.

### Consumer Caching and TTLs

Some dashboards cache the active version for 30 seconds. Right after pointer switch, one user may see R101 and another R102 briefly. Define clear contracts for cache invalidation, propagation lag, displayed UI version, and session consistency.

Never claim "all consumers see R102" at pointer commit time if caches, replicas, or async materialized views sit in front. Distinguish **publication committed** from **consumer convergence confirmed**.

## 8. Java 17: Computing Two Revisions, Checking Diffs, and Safely Switching Active

The Java 17 example below uses **Collections, Stream API, and immutable records** to demonstrate:

- Reading finite snapshot S42 and normalizing every event.
- Deduplicating by `eventId` post-canonicalization; duplicate IDs with differing payloads conflict.
- Computing v1 and v2 independently, **never mutating R101 while building R102**.
- Aggregating by `(businessDate, productId)` with `BigDecimal` and `(sum,count)`.
- Computing per-group deltas and reconciling totals/counts before publication.
- Staging both revisions and switching the **active pointer** solely via generation-checked compare-and-swap.
- Testing a stale writer with an outdated expected generation, which must be rejected.
- Rolling back to R101 with a **new generation**, then reactivating R102.
- Recomputing the same S42/v1 must match R101 without creating extra logical effects.

The program uses zero external libraries; this is an **in-RAM simulation**, not a full transactional publication protocol for production object stores or databases.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.util.*;
import java.util.function.Function;
import java.util.stream.Collectors;

public class VersionedOutputPublicationDemo {
    record Raw(
        String eventId,
        String businessDate,
        String productId,
        String status,
        String channel,
        String amount,
        String currency
    ) {}

    record Payment(
        String eventId,
        LocalDate day,
        String productId,
        String status,
        String channel,
        BigDecimal amount,
        String currency
    ) {}

    record GroupKey(
        LocalDate day, String productId
    ) implements Comparable<GroupKey> {
        @Override
        public int compareTo(GroupKey other) {
            int d = day.compareTo(other.day);
            return d != 0
                ? d : productId.compareTo(other.productId);
        }
    }

    record Stats(BigDecimal sum, long count) {
        Stats {
            Objects.requireNonNull(sum);
            if (count < 0) {
                throw new IllegalArgumentException(
                    "Negative count"
                );
            }
        }

        static Stats zero() {
            return new Stats(new BigDecimal("0.00"), 0L);
        }

        static Stats from(Payment p) {
            return new Stats(p.amount(), 1L);
        }

        Stats plus(Stats other) {
            return new Stats(
                sum.add(other.sum),
                Math.addExact(count, other.count)
            );
        }
    }

    record ReportRevision(
        String revisionId,
        String inputSnapshotId,
        String algorithmVersion,
        int rawCount,
        int uniqueCount,
        SortedMap<GroupKey, Stats> groups
    ) {
        ReportRevision {
            groups = Collections.unmodifiableSortedMap(
                new TreeMap<>(groups)
            );
        }

        long acceptedCount() {
            return groups.values().stream()
                .mapToLong(Stats::count)
                .sum();
        }

        BigDecimal total() {
            return groups.values().stream()
                .map(Stats::sum)
                .reduce(
                    new BigDecimal("0.00"),
                    BigDecimal::add
                );
        }

        int replayCount() {
            return rawCount - uniqueCount;
        }
    }

    static String nonblank(String raw) {
        if (raw == null || raw.isBlank()) {
            throw new IllegalArgumentException(
                "Missing required field"
            );
        }
        return raw.trim();
    }

    static Payment normalize(Raw r) {
        String eventId = nonblank(r.eventId());
        LocalDate day = LocalDate.parse(
            nonblank(r.businessDate())
        );
        String product = nonblank(r.productId())
            .toUpperCase(Locale.ROOT);
        String status = nonblank(r.status())
            .toUpperCase(Locale.ROOT);
        String channel = nonblank(r.channel())
            .toUpperCase(Locale.ROOT);
        String currency = nonblank(r.currency())
            .toUpperCase(Locale.ROOT);

        if (!Set.of("A", "B", "C").contains(product)
                || !Set.of("PAID", "PENDING").contains(status)
                || !Set.of("LIVE", "TEST").contains(channel)
                || !"USD".equals(currency)) {
            throw new IllegalArgumentException(
                "Unsupported canonical field"
            );
        }

        BigDecimal amount = new BigDecimal(
            nonblank(r.amount())
        ).setScale(2, RoundingMode.UNNECESSARY);

        if (amount.signum() <= 0) {
            throw new IllegalArgumentException(
                "Amount must be positive"
            );
        }

        return new Payment(
            eventId, day, product,
            status, channel, amount, currency
        );
    }

    static Payment identicalOrFail(
            Payment first, Payment second) {
        if (!first.equals(second)) {
            throw new IllegalStateException(
                "Conflicting eventId: " + first.eventId()
            );
        }
        return first;
    }

    static ReportRevision compute(
            List<Raw> source,
            String revisionId,
            String algorithmVersion) {
        if (!Set.of("v1", "v2")
                .contains(algorithmVersion)) {
            throw new IllegalArgumentException(
                "Unknown algorithm version"
            );
        }

        // Dedup entire input snapshot before aggregating.
        Map<String, Payment> unique =
            source.stream()
                .map(VersionedOutputPublicationDemo::normalize)
                .collect(Collectors.toMap(
                    Payment::eventId,
                    Function.identity(),
                    VersionedOutputPublicationDemo::
                        identicalOrFail,
                    TreeMap::new
                ));

        // The two versions differ only by predicate, without mutating facts.
        SortedMap<GroupKey, Stats> grouped =
            unique.values().stream()
                .filter(p -> p.status().equals("PAID"))
                .filter(p -> algorithmVersion.equals("v1")
                    || p.channel().equals("LIVE"))
                .collect(Collectors.toMap(
                    p -> new GroupKey(
                        p.day(), p.productId()
                    ),
                    Stats::from,
                    Stats::plus,
                    TreeMap::new
                ));

        return new ReportRevision(
            revisionId,
            "S42",
            algorithmVersion,
            source.size(),
            unique.size(),
            grouped
        );
    }

    // Demo simulates atomic pointer; does not span multiple JVMs.
    static final class Repository {
        private final Map<String, ReportRevision> staged =
            new HashMap<>();

        private String activeRevisionId;
        private long generation;

        void stage(ReportRevision candidate) {
            ReportRevision old = staged.putIfAbsent(
                candidate.revisionId(), candidate
            );
            if (old != null && !old.equals(candidate)) {
                throw new IllegalStateException(
                    "Revision ID reused with different data"
                );
            }
        }

        synchronized boolean publish(
                String revisionId,
                long expectedGeneration) {
            if (generation != expectedGeneration) {
                throw new IllegalStateException(
                    "STALE_PUBLICATION_GENERATION"
                );
            }

            if (!staged.containsKey(revisionId)) {
                throw new IllegalArgumentException(
                    "Revision not staged"
                );
            }

            if (Objects.equals(
                    activeRevisionId, revisionId)) {
                return false; // Already active, skip write.
            }

            // In production, validation must pass prior to this step.
            activeRevisionId = revisionId;
            generation = Math.addExact(generation, 1L);
            return true;
        }

        synchronized ReportRevision active() {
            return activeRevisionId == null
                ? null : staged.get(activeRevisionId);
        }

        synchronized long generation() {
            return generation;
        }
    }

    static Raw r(
            String id, String product,
            String status, String channel, String amount) {
        return new Raw(
            id, "2026-11-28", product,
            status, channel, amount, "USD"
        );
    }

    static void printDifferences(
            ReportRevision oldRevision,
            ReportRevision newRevision) {
        SortedSet<GroupKey> keys = new TreeSet<>();
        keys.addAll(oldRevision.groups().keySet());
        keys.addAll(newRevision.groups().keySet());

        for (GroupKey key : keys) {
            Stats before = oldRevision.groups()
                .getOrDefault(key, Stats.zero());
            Stats after = newRevision.groups()
                .getOrDefault(key, Stats.zero());

            BigDecimal delta = after.sum()
                .subtract(before.sum());
            long countDelta = Math.subtractExact(
                after.count(), before.count()
            );

            System.out.println(
                "DIFF " + key.day() + "/" + key.productId()
                + " amount=" + delta
                + " count=" + countDelta
            );
        }
    }

    public static void main(String[] args) {
        List<Raw> input = List.of(
            r("E01", "A", "PAID",    "LIVE", "100.00"),
            r("E02", "A", "PAID",    "LIVE", "40.00"),
            r("E03", "B", "PAID",    "LIVE", "50.00"),
            r("E04", "B", "PAID",    "TEST", "30.00"),
            r("E05", "C", "PAID",    "LIVE", "20.00"),
            r("E06", "A", "PAID",    "LIVE", "10.00"),
            r("E07", "C", "PENDING", "LIVE", "25.00"),
            r("E03", "B", "PAID",    "LIVE", "50.00"),
            r("E06", "A", "PAID",    "LIVE", "10.00")
        );

        ReportRevision oldRevision =
            compute(input, "R101", "v1");
        ReportRevision newRevision =
            compute(input, "R102", "v2");
        ReportRevision sameRerun =
            compute(input, "R101", "v1");

        if (!oldRevision.equals(sameRerun)
                || oldRevision.rawCount() != 9
                || oldRevision.uniqueCount() != 7
                || oldRevision.replayCount() != 2
                || oldRevision.acceptedCount() != 6
                || newRevision.acceptedCount() != 5
                || oldRevision.total().compareTo(
                    new BigDecimal("250.00")
                ) != 0
                || newRevision.total().compareTo(
                    new BigDecimal("220.00")
                ) != 0) {
            throw new AssertionError(
                "Unexpected revision values"
            );
        }

        Repository repository = new Repository();
        repository.stage(oldRevision);
        repository.stage(newRevision);
        repository.stage(sameRerun); // Idempotent staging.

        // First publication.
        repository.publish("R101", 0L);

        // Migration switches pointer only after validation.
        repository.publish("R102", 1L);

        // Old worker cannot overwrite newer revision.
        boolean staleRejected = false;
        try {
            repository.publish("R101", 1L);
        } catch (IllegalStateException ex) {
            staleRejected = true;
        }

        // Rollback mints a new generation without deleting history.
        repository.publish("R101", 2L);
        // After verification, R102 can be reactivated.
        repository.publish("R102", 3L);

        if (!staleRejected
                || repository.generation() != 4L
                || !repository.active().equals(newRevision)) {
            throw new AssertionError(
                "Publication CAS / rollback failed"
            );
        }

        System.out.println(
            "raw=" + oldRevision.rawCount()
            + " unique=" + oldRevision.uniqueCount()
            + " replay=" + oldRevision.replayCount()
        );
        System.out.println(
            "R101 accepted=" + oldRevision.acceptedCount()
            + " total=" + oldRevision.total()
        );
        System.out.println(
            "R102 accepted=" + newRevision.acceptedCount()
            + " total=" + newRevision.total()
        );
        printDifferences(oldRevision, newRevision);
        System.out.println(
            "staleWriterRejected=" + staleRejected
        );
        System.out.println(
            "active=" + repository.active().revisionId()
            + " generation=" + repository.generation()
        );
    }
}
~~~

Key output:

~~~text
raw=9 unique=7 replay=2
R101 accepted=6 total=250.00
R102 accepted=5 total=220.00
DIFF 2026-11-28/A amount=0.00 count=0
DIFF 2026-11-28/B amount=-30.00 count=-1
DIFF 2026-11-28/C amount=0.00 count=0
staleWriterRejected=true
active=R102 generation=4
~~~

### Points Demonstrated by the Code

1. **Unchanged normalized facts:** Both algorithms start from the exact same unique `eventId` set. Never modify raw source data while computing v2.
2. **Rule version governs filtering:** v1 accepts PAID; v2 accepts PAID+LIVE.
3. **BigDecimal preserves exact currency:** `setScale(2, UNNECESSARY)` catches values exceeding contract precision rather than rounding silently.
4. **Immutable revisions:** Records and the result `SortedMap` cannot be mutated by other workers after staging.
5. **Guarded revision ID reuse:** Reusing R101 with differing data fails instead of overwriting.
6. **Pointer CAS:** Publishing generation 1 is blocked once active moves to generation 2.
7. **Rollback:** Reactivating R101 does not delete R102; generation keeps advancing.
8. **Diff over key union:** If a group vanishes in v2, v2 defaults to zero so deletions/tombstones are spotted.
9. **Stream API used only over finite collections:** No real connectors, durable state, distributed checkpoints, or transactional sinks.

### Limitations of the `Repository` Class

`Repository` holds staging and the publication pointer in RAM; it uses `synchronized` on the publish path and **does not prove multi-machine atomicity** or atomicity between distributed data and an object-storage pointer. Production needs real atomic CAS/transactions/leases/fencing from a proper metadata manager, plus verified durable manifests/data prior to publication.

The program calls `stage` without durable QA status; in production, only revisions carrying `PASS` validation records and complete shard manifests may publish.

## 9. Comparing Two Revisions: Full-State, Delta, and Tombstone

Differences between old and new versions can be expressed per output key:

\[
\Delta(k)=O_{\mathrm{new}}(k)-O_{\mathrm{old}}(k).
\]

On our fixture:

\[
\Delta(A)=0,\quad
\Delta(B)=-30,\quad
\Delta(C)=0.
\]

When storing **full-state** in a materialized view, R102's value for B must be **50.00**, not adding -30 as if it were a payment. When storing **deltas**, write \(-30\) with an operation ID and guarantee it applies strictly once.

### Full-State Updates vs. Change Deltas Are Distinct Contracts

~~~text
FULL_STATE_UPSERT:
  key       = (2026-11-28, B, USD)
  revision  = R102
  sum       = 50.00
  count     = 1

AGGREGATE_DELTA:
  key             = (2026-11-28, B, USD)
  fromRevision    = R101
  toRevision      = R102
  operationId     = R101-to-R102-B
  deltaSum        = -30.00
  deltaCount      = -1
~~~

Full-state consumers must **replace**; delta consumers must **apply once** on the right parent state. Never upsert 50 and also subtract 30, which leaves B wrongly at 20.

### Deltas Require Preconditions

If a consumer sits at R100 instead of R101, applying an R101 -> R102 delta can corrupt state because the delta assumes a different baseline. Include:

- Source revision and target revision.
- Operation ID for dedup.
- Before/after fingerprint or expected current revision.
- Logical group key and metric schema.
- Policy for out-of-order arrivals.

A protocol can enforce **compare-and-swap** on key/revision, or let consumers rebuild from full snapshot R102 when delta chains have gaps.

### Tombstones When a Group No Longer Exists

Suppose in a v3 variant, product B moves entirely into a new product bucket or has only excluded events. Then \(K_{\mathrm{new}}\) no longer contains key B.

For an updated-in-place view:

~~~text
UPSERT new revision rows
TOMBSTONE old keys absent from new revision
VALIDATE materialized view has exactly expected keys
ACTIVATE revision
~~~

Operations need a consistent publication boundary. If readers see UPSERT before TOMBSTONE, they can still add old B. Full snapshot replacement handles this naturally because the new pointer excludes B.

### Multiple Metrics Under One Key

If a group stores sum, count, average, and uniqueCustomers, update them together per revision. Updating only sum while leaving old count breaks averages. For averages, persist **sum+count** and derive average after updating—never adjust averages via deltas without proper merge state.

## 10. When Algorithm Changes Alter Keys, Schemas, or Output Units

Changing a predicate like v1 -> v2 is fairly simple because the grain remains `(day, productId)`. Algorithm migrations can also change:

- Product aliases/canonicalization: `SKU-OLD` to `SKU-NEW`.
- Grouping: from by-product to by-category.
- Windows: from UTC hours to `Asia/Ho_Chi_Minh` days.
- Currency: from original currency to converted currency.
- Rounding: from per-event rounding to post-aggregate rounding.
- JOINs: from current catalog to event-time as-of catalog.
- Top-K thresholds, approximate sketches, dedup identities.
- Output fields, nullability, numeric scale, and format.

In these cases, **you cannot run an `UPDATE amount` over old keys** when the keyspace or schema changed. Define a clear migration plan for historical datasets and consumers.

### Example of a Grain Change

~~~text
v1:
  key=(date, productId)
  A=150, B=80, C=20

v2:
  key=(date, categoryId)
  CATEGORY_1=230, CATEGORY_2=20
~~~

These numbers merely illustrate folding A+B/C under a fixed mapping. Never let both keyspaces appear simultaneously as if belonging to one fact table. Use distinct namespaces, schema versions, or dataset IDs, and publish the new materialized view via a manifest.

### Consumer Compatibility

| Change | Risk | Options |
| --- | --- | --- |
| Add optional field | Old readers ignore or fail strict parsing | Schema compatibility tests |
| Remove/rename required field | Old readers break | Versioned endpoints/tables or dual reads |
| Switch USD to cents | All values differ by factor of 100 | Change field/type and semantic version |
| Change key product -> category | Consumers querying old keys find nothing | Migration adapter or new dataset |
| Change timezone/cutoff | Events shift across days/windows | Rebuild entire affected range |
| Change NULL semantics | `COUNT/SUM` changes | Golden datasets and quality gates |
| Change metric to estimate | Exact equality assertions fail | Declare tolerance and algorithm version |

**Schema-compatible does not mean semantic-compatible.** Two releases sharing the field `totalAmount` can compute under different rules. Always pin both the data schema and the **business metric definition**.

### Dual-Publishing During Gradual Consumer Migration

You can publish **two independent dataset namespaces** in parallel (e.g., `daily-revenue-v1` and `daily-revenue-v2`) as consumers migrate. This is not publishing two revisions of one metric and summing them.

Steps:

1. Clearly define each version's endpoints/datasets and scope.
2. Ensure every consumer selects one consistent semantic version.
3. Track migrated consumers, compatibility tests, and cutoff dates.
4. Deprecate the old version per retention/migration schedule.
5. Never delete the old version while consumers still depend on it or rollback windows remain open.

## 11. Streaming: Provisional, Final, and Historical Corrections

Streaming aggregates commonly publish **multiple revisions of the same window**:

~~~text
windowKey = (2026-11-28T09:00Z, 5m, productId=B)

rev1 PROVISIONAL sum=50.00 count=1
rev2 CORRECTION  sum=80.00 count=2
rev3 FINAL       sum=80.00 count=2
~~~

These are three state versions of **one** key, not three transactions to sum to 210.

### Algorithm Migration on Streaming Windows

Suppose `rev3 FINAL` was computed under v1 and included `TEST` payment 30.00. After migrating to v2, backfilling the window over the same source snapshot yields B=50.00.

Distinguish:

- **Late-event update under same algorithm:** Raises/lowers sums per event-time allowed lateness and revision contract.
- **Algorithm-change update:** Recomputed under v2, creating a new `algorithmVersion` and lineage-tracked output revision/correction.
- **Input change from business correction:** Approved source update/delete requiring retraction or rebuild.
- **Reference snapshot change:** New JOIN/lookup shifts facts across groups; may affect multiple keys.

Do not blindly "reopen" every finalized window solely upon deploying new code without a migration plan and state lineage. Streaming engines often need a dedicated backfill followed by switching serving views to the new revision.

### Watermarks Are Not Eternal Correctness Proof

Window finality means "closed under current policy", not necessarily immune to backfills/corrections days later. If a late event was excluded from v1 because it fell outside allowed lateness, when migrating to v2 decide **whether that event should now be included**.

Two runs reconciling the same input must pin:

- Input event IDs and source offsets/ranges.
- EventTime/window spec and timezone.
- Watermark trace/cutoff if acceptance depended on it.
- Allowed lateness, dedup horizon, and late-event side decisions.
- Rule/algorithm/reference versions.

Never compare a full batch reprocess of every event against a streaming final that intentionally dropped late events and label the difference a "migration bug" when the input scopes differ.

### Changelogs and Update Ordering

If the sink receives rev4 before rev3 due to network reordering, rev3 must not overwrite rev4. Use `(windowKey, algorithmVersion, revision, writerEpoch)` with a defined ordering to accept only valid updates.

**`algorithmVersion` v2 must not be compared lexicographically against v1.** Use a migration plan, publication generation, or metadata defining which version is authorized to become active in that scope.

## 12. Batch Reruns, Incremental Backfills, and Replacement Scope

A daily batch report for November 28 may be partitioned by product, tenant, or source chunk. Reruns do not always recompute every day, yet you must know the **impacted output scope**.

### Common Strategies

| Scenario | Recompute Scope | Publication Boundary |
| --- | --- | --- |
| Timeout retry of one chunk | That chunk, same inputs/rules | Keep staging idempotent; never publish partials |
| Single-day backfill | Affected day | Replace whole day if report requires consistency |
| Fix product dimension for one group | Days/groups with dependent facts | Rebuild affected scopes and retracted keys |
| Filter change v1 -> v2 | All dates/scopes governed by the filter | Versioned migration/canary then publish |
| Business timezone change | Windows near day/timezone boundaries | Repartition by new day; verify source coverage |
| Dedup identity change | Potentially entire history within replay horizon | Rebuild canonical facts; do not just patch locally |
| FX rate change | Facts using old rate version | Pin reference version then recompute |

### Committed Chunks Do Not Mean the Dataset Is Published

Suppose there are four chunks:

| Chunk | R102 Status | Allowed Action |
| --- | --- | --- |
| C0 | STAGED_VALID | Reuse if same snapshot/rules/checksum |
| C1 | FAILED | Retry by logical chunk key |
| C2 | STAGED_VALID | Reuse after validation |
| C3 | PENDING | Not yet eligible |

Never publish R102 as complete while C1 and C3 remain unfinished. If R101 is still valid per serving policy, keep it active until R102 clears the quality gate.

### Source Cursor and Output Revision Are Separate Progressions

A batch can finish reading files before writing staging, or finish staging before publishing. Separate:

1. Fetched/processed source ranges.
2. Durable validated chunk outputs.
3. Complete candidate manifest.
4. Published active generation.

**Never mark the entire source range as published** just because the cursor reached EOF. On recovery, metadata must show which step committed so nothing is dropped or double-counted on rerun.

### Backfills Must Protect the Serving Version

A backfill R102 can take hours while R101 continues serving. Stage R102 chunks in an isolated namespace; once complete, verify counts and activate only after the publication decision.

When backfilling a single day, check whether that day feeds weekly/monthly cumulative metrics. You may need to rebuild derived scopes along the dependency graph or mark them stale pending rebuild.

## 13. When JOIN/Reference Snapshots Change: Update Both Old and New Groups

The algorithm may stay identical while enrichment/JOIN reference tables change. The same payment E100 can shift from category A to B due to a reference fix, affecting two groups at once.

Example:

~~~text
Fact: E100 amount=40.00 USD, product=SKU-7
R101 reference snapshot C17:
  SKU-7 -> CATEGORY_A
R102 reference snapshot C18:
  SKU-7 -> CATEGORY_B
~~~

For materialized daily revenue by category, you must:

- Retract 40.00 from CATEGORY_A.
- Add 40.00 to CATEGORY_B.
- Record the new `referenceVersion` for both groups.
- Verify the day/currency grand total stays unchanged if only category moved.
- Record lineage from E100 and the reference correction source.

**Upserting CATEGORY_B without retracting from CATEGORY_A doubles the impact in reports.**

### Reference Snapshots and Effective Time

A temporal/as-of JOIN can use:

\[
\mathrm{match}(product,t)=
\{d\mid d.product=product,\ d.validFrom\leq t<d.validTo\}.
\]

Specify whether dimensions match by **event time**, publication date, or catalog snapshot version. Unpinned live reference lookups can cause two workers to produce different outputs solely because they queried an API at different times.

If dimensions have overlapping valid-time intervals, one fact can JOIN into two rows. Never label the new number "expected under the new algorithm" before checking join cardinality; it may be dirty reference data.

### Dependent Materialized Views

~~~mermaid
flowchart TD
    F["Canonical payment facts"] --> D["Daily revenue by product"]
    F --> C["Revenue by category"]
    D --> W["Weekly revenue"]
    C --> H["Category dashboard"]
    W --> M["Monthly report"]
~~~

If daily revenue updates to v2 while the weekly report still reads v1, multi-tier dashboards contradict themselves. A publication plan must specify:

- Which derived datasets are rebuilt.
- Whether readers may see differing versions across dashboards and reports.
- Whether atomic activation via a multi-dataset **release manifest** is required, or eventual consistency with `STALE` labels suffices.
- SLAs for downstream materialized views to catch up.
- Which consumers need read-after-publish vs. eventual convergence.

For multi-table financial reporting, you may need a **shared release boundary**; never assume per-table CAS suffices for an entire report page.

## 14. Distributed Publication: Keeping One Generation When Workers Compete

In multi-worker systems, a job may lose its heartbeat and be restarted as a new attempt. The old worker can still finish staging or fire a late publish request.

~~~mermaid
sequenceDiagram
    participant A as Worker A (old attempt)
    participant B as Worker B (new attempt)
    participant C as Publication coordinator
    participant S as Revision storage
    participant R as Reader
    A->>S: Stage candidate R102
    A--xC: Heartbeat timeout
    C->>B: Assign new attempt, epoch=13
    B->>S: Stage validated R103
    B->>C: Publish R103 expected generation=1
    C->>C: Check epoch, validation, CAS
    C->>R: Active generation=2, R103
    A->>C: Late publish R102 expected generation=1
    C-->>A: Reject stale generation/epoch
    R->>S: Read only R103 manifest
~~~

Two complementary safeguards:

- **Generation CAS:** Once active changes, a writer carrying a stale `expectedGeneration` cannot overwrite.
- **Lease/epoch/fencing:** Only the current owner may publish, even if a stale writer calls before another pointer commits.

Using CAS without owner fencing lets an old worker win CAS before the new worker publishes even after the coordinator canceled the old worker. The publication coordinator must check **job validity/lease and validation**, not merely `expectedGeneration`.

### Per-Shard Manifests and Pre-Commit Barriers

Revision R102 computed across three shards:

~~~text
R102:
  shard-A -> immutable data + checksum PASS
  shard-B -> immutable data + checksum PASS
  shard-C -> FAILED or missing
~~~

When shard C is missing, never publish R102 labeled "FULL" for the dataset. If business permits `PARTIAL`, use a separate scope/quality label reporting coverage; never silently swap full R101 for an unlabeled partial.

Publication barrier checks:

1. List of required `shardIds` from the pinned task plan.
2. Exactly one valid output per logical shard, regardless of attempt count.
3. Totals of raw/accepted/filtered/replayed records and sums matching invariants.
4. Output schema, checksums, encryption/accessibility, and manifest.
5. Consistent versions and reference snapshots across shards.
6. No pending retries/quarantine capable of altering data under strict contracts.
7. Publication still operating under an authorized epoch/generation.

### File Stores and Orphan Staging

Old workers can still write staging files after being fenced. Never let readers discover files via directory listing and stitch them together. Readers must follow the **official file list from the active revision's manifest**, not list prefixes blindly.

Orphan staging can be purged after retention once guaranteed no readers or recovery reference it. Wildcard deletion immediately upon cancellation can wipe valid attempt outputs if keys do not isolate `runId/attemptId`.

## 15. Failure Windows When Writing New Versions and Switching Active Pointers

Every gap in a publication flow needs a recovery plan.

| Failure Point | Possible Remaining State | Recovery Mechanism |
|---|---|---|
| Before staging writes | R101 stays active | Recompute R102 from S42 |
| Mid-write of one shard | Incomplete staging | Idempotent shard retry; do not publish |
| After staging, before validation | Candidate exists, not yet PASS | Run validation from manifest; do not expose |
| After validation, before pointer CAS | R102 VALIDATED, R101 active | Verify generation/lease then attempt publish |
| After CAS success, before ACK | R102 may already be active | Read pointer to check outcome; never blind publish |
| After CAS, before notify/cache invalidation | Readers/caches may still hold R101 | Idempotent notification retry, monitor convergence |
| After R102 active, before R101 cleanup | Both revisions exist | **Valid**; retain history |
| Mid-rollback | Need new publication decision | CAS with new generation; never overwrite history |
| Stale worker continues staging/publishing | Stale attempt candidate exists | Fencing blocks activation |
| R102 manifest has missing/unreadable file | R102 risks failing reads | Block publish beforehand; if already live, incident + controlled rollback |

### CAS Succeeded Yet Client Lost the ACK

Suppose the coordinator issues CAS from generation 1/R101 to generation 2/R102. The DB commits, then the connection drops before ACK. The client sees only **UNKNOWN_COMMIT**.

Do not immediately issue CAS from generation 2 to generation 3 pretending the prior attempt never happened. Read the authoritative pointer:

- If `active=R102`, `generation=2`, and metadata matches, treat publication as succeeded.
- If still `R101/generation=1`, retry CAS per policy.
- If `active=R103` from another job, report conflict/obsolete candidate without overwriting.
- If metadata store is unavailable, hold `UNKNOWN_OUTCOME` and investigate or perform an idempotent retry with `operationId`.

**A timeout does not mean the commit failed.** This is the same rule as writing to a payment sink, applied to publication decisions.

### Never Use "Best-Effort Replace" Across Multiple Files

A job can upload 50/100 data parts before the worker dies. Promoting that prefix to active leaves readers missing 50 parts. Publication must wait for **completeness evidence**: required shard list, data part checksums, row counts, and manifest validation.

### Crash Recovery Must Not Multiply Effects

Each publish attempt can carry:

~~~text
publicationOperationId
datasetScope
sourceRevision
targetRevision
expectedGeneration
writerEpoch
validationRecordId
runId
attemptId
~~~

On retry, keep **`operationId` and `targetRevision`** stable for the same logical decision. Never mint a brand-new revision on every timeout without a lineage plan; that bloats history and confuses consumers about which version was approved.

## 16. Rollback: Reactivating an Old Version Differs from Undoing All Side Effects

A rollback is normally a **new serving decision** pointing back to a previously published revision:

~~~text
R101 v1 -> generation 1
R102 v2 -> generation 2
rollback R101 -> generation 3 (active R101, keep R102 history)
~~~

This switches only **which output is served**; it does not automatically undo:

- Emails/notifications already sent while R102 was active.
- Batch exports already downloaded or delivered via FTP.
- Paper reports printed using v2 figures.
- Downstream databases that materialized deltas without rewind support.
- API consumers that made business decisions off R102.

Evaluate **reversibility per sink** and handle external effects via separate correction/compensation workflows.

### Conditions for Safe Rollback

1. R101 remains available with intact manifest/data and valid checksums.
2. R101's schema is still supported by current consumers.
3. Authorized person/process approves reverting to v1 metrics.
4. CAS on current generation blocks late writers.
5. Audit log records reason, actor, timestamp, lineage, and before/after versions.
6. Never reuse old generation numbers.
7. Flag exports/downstream artifacts derived from R102 that may need corrections.
8. Monitor cache invalidation and read consistency.
9. Reconcile post-rollback against expected active values.
10. Plan how to promote a fixed version forward if rollback is only temporary.

### Rollback Algorithm May Be Incompatible with Newer Consumers

If v2 added required fields or changed the keyspace, upgraded readers may no longer parse v1. Simply flipping the pointer to R101 is insufficient; you may need an adapter/schema compatibility layer or a **hotfix R104** matching the new interface with approved business logic.

**There is not always a "one-second rollback button".** Rehearse real scenarios before relying on rollback for SLAs.

### Preserve History Rather Than Destroying Evidence

Never overwrite R102's bytes with R101 during a rollback. Retain audit history explaining why reports showed 220.00 before reverting to 250.00. Superseded revisions remain essential for audits, comparisons, and remediating consumers that already processed them.

## 17. Metrics, Audits, and Observing Version Transitions

When a new revision is created, tracking only whether a job reported `SUCCESS` is insufficient. You need visibility into **computed**, **validated**, **published**, **consumer caught up**, or **rolled back**.

| Metric/Field | What It Measures | Notes |
| --- | --- | --- |
| `output_candidate_created_total` | Candidate revisions built | Not the count of serving revisions |
| `output_candidate_validation_failures_total` | Candidates failing quality gate | Bounded `reasonCode` labels |
| `output_revision_published_total` | Successful active swaps | CAS retries must not count as new publishes |
| `output_revision_superseded_total` | Versions replaced from active | Do not immediately delete history |
| `output_rollback_total` | Decisions reverting to older content | Log approver and scope |
| `active_publication_generation` | Current generation of scope | Detects stale writers |
| `publication_cas_conflicts_total` | CAS mismatches against expected state | Distinguish valid concurrent updates |
| `publication_unknown_outcome_total` | Lost ACKs with uncertain commit | Track reconciliation |
| `candidate_incomplete_shards` | Required shards missing output | Blocks full publish |
| `candidate_row_count / key_count` | Candidate rows and groups | Compare against manifest and baseline |
| `candidate_input_coverage` | Reconciled source scope | Never call 90% equal to 100% |
| `old_vs_new_sum_delta` | Metric diff across revisions | Per scope/currency; never mix currencies |
| `old_vs_new_count_delta` | Logical event count diff | Explain filters/duplicates |
| `removed_output_keys_total` | Keys in old absent from new | Alerts on missing tombstones |
| `added_output_keys_total` | Newly added keys | May reflect grouping/join changes |
| `manifest_checksum_mismatch_total` | Read/verification failures on parts | Do not publish |
| `publish_latency_seconds` | Validated to active time | Does not mean consumers saw it |
| `consumer_convergence_lag_seconds` | Time until consumers/caches catch up | Where architecturally measurable |
| `stale_snapshot_reads_total` | Queries reading older pinned revisions | Not inherently wrong when pinned |
| `orphan_staging_bytes` | Bytes of failed/abandoned candidates | Clean up without touching active |
| `revision_retention_age_days` | History retention duration | Supports rollback and audit |
| `idempotent_publish_retries_total` | Retries recognized as already done | Creates no extra publication effect |

### Minimal Audit Record

~~~text
publicationOperationId
datasetScope
inputSnapshotId
sourceRange/cutoff
algorithmVersion
normalizationVersion
referenceVersion
schemaVersion
oldActiveRevision
newActiveRevision
oldGeneration
newGeneration
validationRecordId
manifestFingerprint
businessDeltaSummary
actor / approvalReference
publishReason: ALGORITHM_CHANGE
publishOutcome: COMMITTED | REJECTED | UNKNOWN
publishedAt
rollbackOfPublicationId (optional)
~~~

Never put full payment payloads or customer identities into metric labels. When event-level diffs need tracing, write separate access-controlled and retention-managed lineage/audit logs.

### Detecting Abnormal Differences

In our fixture, v1 -> v2 yields:

\[
\mathrm{sumDelta}=-30,\quad
\mathrm{countDelta}=-1,\quad
\mathrm{removedKeys}=0.
\]

All three groups A/B/C remain. If a real migration meant to drop only TEST traffic instead jumps total revenue by 4,000%, stop publication and investigate—never rubber-stamp "validation PASS" merely because schemas parse.

When business rules change substantially, large deltas can be legitimate; compare against **policy expectations and the exact events causing the delta**, rather than applying a single percentage threshold across every algorithm.

## 18. Test Suite: One Old Version, One New Version, Neither Mixed Nor Double-Counted

Testing only that `compute()` returns 220.00 is not enough. Test readers, versioning, staging, CAS, rollbacks, and mid-step failures.

### 18.1. Golden Fixture and Invariants

With 9 raw messages from snapshot S42:

\[
N_{\mathrm{raw}}=N_{\mathrm{unique}}+N_{\mathrm{replay}}
=7+2=9.
\]

V1:

\[
T_{v1}=150+80+20=250.00\ \mathrm{USD},
\quad C_{v1}=6.
\]

V2:

\[
T_{v2}=150+50+20=220.00\ \mathrm{USD},
\quad C_{v2}=5.
\]

Diff:

\[
T_{v2}-T_{v1}=-30.00,\quad C_{v2}-C_{v1}=-1.
\]

Here, the entire diff is explained by **E04=30.00 USD on TEST**. If E04 were processed twice due to replay, the diff would break; deduplicate before running either algorithm.

### 18.2. Functional Test Matrix

| Scenario | Condition / Action | Expected Outcome |
| --- | --- | --- |
| Compute v1 | S42, v1 | A=150,B=80,C=20, total=250 |
| Compute v2 | S42, v2 | A=150,B=50,C=20, total=220 |
| Recompute v1 | Same source/rules | Canonical result matches R101 |
| Rerun same revision ID | Same payload | Idempotent staging |
| Duplicate revision ID with different payload | R101 improperly reused | Conflict, no overwrite |
| Raw duplicate events | E03/E06 appear twice | Single business effect per eventId |
| EventId conflict | E03=50 and E03=60 | Halt/route conflict per policy |
| Same key in v1/v2 | Group B changes | Delta -30, count -1 |
| Key only in old | Group completely removed | Tombstone or snapshot replacement |
| Key only in new | Group added | Upserted in proper scope |
| Different currency | EUR present in same source | Never summed with USD |
| Missing algorithm version | Unclear filter | Do not publish |
| Different reference version | C17 vs C18 | Dependency change recognized |
| Shard C unfinished | Missing required partition | R102 not published FULL |
| Missing staging file | Manifest references nonexistent file | Validation FAIL |
| Checksum mismatch | Corrupted data part | Active unchanged |
| R102 validation FAILS | R101 active | Keep R101 |
| R102 validation PASSES | Expected gen=1 | CAS moves active to R102/gen2 |
| Stale writer | expected gen=1 after gen2 | Rejected |
| Republish R102 | Already active, same op | No-op/idempotent per contract |
| Lost CAS ACK | Pointer already R102 | Re-read authoritative state, no blind publish |
| Two jobs same scope | R102 vs R103 racing | Single valid commit per policy |
| Reader reading R101 | Pointer switches to R102 mid-query | Reader finishes on R101 or restarts completely |
| New reader | Post-activation | Selects R102 and full manifest |
| Unconverged cache | Consumer still sees R101 | Track lag/label; never mix in one query |
| Approved rollback | Gen2/R102 -> R101 | Gen3/R101, history preserved |
| Schema-incompatible rollback | Reader supports v2 only | Halt/adapter/hotfix, no blind pointer revert |
| Keyspace change | product -> category | Two grains never summed together |
| Late window correction | rev3 FINAL, backfill v2 | Revision/correction with lineage |
| Out-of-order output update | rev4 arrives before rev3 | Do not overwrite with rev3 |
| Crash during staging | Incomplete data parts | Active R101 unchanged |
| Crash after CAS before ACK | Ambiguous outcome | Reconcile, do not wrongly bump generation |
| Stale worker publishes after revoke | Stale epoch | Rejected |
| Retry committed job | Same publicationOpId | No duplicate effects |
| History cleanup | Reader pinning R101 | Do not delete R101 before retention |
| Multi-dataset release | Daily and weekly out of sync | Mark STALE or atomic release boundary |
| Incremental backfill | Single day fixed | Recompute affected scopes including monthly dependencies |

### 18.3. Chronological Fault Injection

1. **Before staging:** Job fails in normalization or parsing; R101 stays active.
2. **After one data part:** Crash after writing one of three shards; manifest R102 is never `VALIDATED`.
3. **After all data parts, before manifest:** Orphan files exist, yet readers must not list and use them.
4. **After manifest, before validation:** Candidate exists, not yet eligible for activation.
5. **After validation, before CAS:** Window where another job can publish; CAS checks expected generation/epoch.
6. **CAS succeeds, then ACK lost:** Worker reads pointer and recognizes commit succeeded.
7. **After CAS, before cache invalidation:** Data is right in authoritative store while consumers lag; monitor convergence.
8. **Reader reading during pointer switch:** Must not pull A from R101 and B from R102.
9. **Stale worker finishes late:** Must not overwrite newer revision.
10. **Rollback after an export was sent:** Serving view reverts, yet external exports do not vanish automatically.
11. **Staging cleanup during concurrent retry:** Must not delete data parts of a valid run.
12. **Source record replay:** Never duplicate payments or aggregates when the same `eventId` recomputes.

### 18.4. Determinism Tests Across Topologies

With the same S42/v2, split events across 1, 2, 3, and 5 partitions; permute arrival and partial merge orders. Using **exact `BigDecimal`**, deduplicate by `eventId` and merge `(sum,count)`. Canonical output must always have 5 events and 220.00 USD.

With `double`, merge order changes bit-level results. Specify tolerances or deterministic reduction strategies, especially when cent-exact accounting is required.

### 18.5. Do Not Compare Only Global Totals

Two reports can share total 220.00 yet misclassify groups: A inflated by 10, B deflated by 10. Therefore compare:

- Raw counts, distinct eventIds, replay/conflict counts.
- Accepted/filtered/quarantined/deferred counts.
- Old/new key sets and deleted groups.
- Sums/counts per **each** day/product/currency.
- Grand totals, group totals, and schemas/units.
- `InputSnapshot`, `ruleVersion`, `referenceVersion`, `outputRevision`.
- Publication pointer/generation and consumer read paths.

A quality gate checking only monetary totals misses JOINs shifting revenue across groups or stale groups lingering in the sink.

## 19. Practice Exercises from Rerun to Publication Deployment

### Exercise 1 — Rerun Same Algorithm

Run the Java 17 demo twice on S42/v1 using the same snapshot and normalized facts. Compare `ReportRevision` and verify staging R101 again does not multiply rows.

**Pass when:** Canonical result remains 250.00 USD; the second run is not treated as a new payment or appended for another 250 USD.

### Exercise 2 — Migrate Algorithm v1 to v2

Using the fixture, compute per-product sums/counts, diffs, and explain E04=30.00. Draft a one-page consumer release note covering the metric definition.

**Pass when:** v1=250, v2=220; B drops by 30; no synthetic negative payment is emitted.

### Exercise 3 — Handle a Completely Removed Group

Make E05 the only TEST transaction for product C; under v2, group C has zero valid events. Design tombstones or full snapshot replacement so old C does not linger in the active view.

**Pass when:** You do not merely upsert A/B leaving old C behind; readers see strictly the v2 keyset.

### Exercise 4 — Change Grain from Product to Category

Using reference snapshot C17, merge A+B into `CATEGORY_1` and C into `CATEGORY_2`. Produce a schema v3 manifest, versioned endpoint, or adapter.

**Pass when:** Product-level and category-level results are never summed together as the same grain; consumer compatibility tests exist.

### Exercise 5 — Two Workers Racing to Publish

Worker A stages R102 then loses its lease; worker B stages R103 and becomes the new owner. Have A attempt a late publish with its old generation.

**Pass when:** R103 is not overwritten; guards include CAS, lease/epoch, and job-state validation.

### Exercise 6 — Crash After CAS Before ACK

Simulate the pointer switching to R102 while the coordinator loses confirmation. Write the recovery algorithm reading the authoritative pointer and `publicationOperationId`.

**Pass when:** No duplicate generation/data mutation occurs when the commit had already succeeded.

### Exercise 7 — Batch Backfill Missing One Shard

R102 has three shards A/B/C where C fails. Design the staging manifest and quality gate so R101 stays active.

**Pass when:** Partial output is never published as FULL, and a chunk-identity retry plan exists.

### Exercise 8 — Streaming Windows and Algorithm Corrections

Window B is already FINAL=80.00 under v1. After migrating to v2, B=50.00. Design a correction/upsert or snapshot replacement carrying revision, cutoff, and `ruleVersion`.

**Pass when:** 80 and 50 are never summed; delta -30 is never mistaken for a payment transaction.

### Exercise 9 — Reverting to an Old Version

After R102 becomes active at generation 2, simulate rolling back to R101 and re-activating R102 as in the Java demo. Describe impacts on caches and an export already sent while R102 was active.

**Pass when:** Generations advance `1 -> 2 -> 3 -> 4`; revisions remain immutable; external exports require separate correction notices.

### Exercise 10 — Design a Production Migration Runbook

Plan a rule change affecting 365 days of reports: specify data snapshots, affected scopes, staging capacity, validation, canary/dual-publish, atomic activation, monitors, rollback, and retention.

**Pass when:** Versions never mix across unintended days/tenants; clear handling exists for incompatible consumers and mid-flight job failures.

## 20. Checklist for Handling Old Results on Reruns or Algorithm Changes

- [ ] Distinguish run/attempt, algorithm version, output revision, and publication generation.
- [ ] Define dataset scope and grain so replacement boundaries are unambiguous.
- [ ] Pin input snapshot/source cutoff and reference data versions on recomputes.
- [ ] Pin schema, normalization, dedup, currency, rounding, timezone, and window rules.
- [ ] Reruns over identical scope/rules reconcile canonical results before republishing.
- [ ] Same output revision ID with different payloads raises a conflict.
- [ ] Never sum results from multiple revisions as independent payment events.
- [ ] Explicitly choose full snapshot replacement, keyed upsert, delta, or changelog.
- [ ] For deltas, include `operationId` and expected from/to revisions for single application.
- [ ] For keyed upserts, emit tombstones for keys eliminated in the new version.
- [ ] When grain/keyspace changes, provide schema/endpoint migration for consumers.
- [ ] Never delete old results before the new candidate has a complete manifest and PASS validation.
- [ ] Write staging to isolated namespaces by run/revision/attempt when needed.
- [ ] Manifests list all required shards, data parts, row counts, and checksums.
- [ ] Activate revisions only after all required shards and side decisions pass criteria.
- [ ] Publish via appropriate CAS/transactions, explicitly defining the atomic scope.
- [ ] Readers pin one active revision and read only that revision's manifest.
- [ ] Record monotonically increasing publication generations, even when reverting content to an old version.
- [ ] Enforce leases/epochs/fencing so stale workers cannot late-publish.
- [ ] Inspect current state when CAS loses an ACK; never blindly publish a new version.
- [ ] Never assume pointer commit means every cache/consumer has converged.
- [ ] Monitor cache invalidation and consumer convergence lag.
- [ ] Retain revision history with lineage, validation records, actor/reason, and timestamps.
- [ ] Never delete data parts still referenced by readers, rollbacks, or audits.
- [ ] Rollback checks schema compatibility and external side effects.
- [ ] Reference-version changes plan updates for both old and new groups.
- [ ] Batch backfills identify affected scopes and dependent derived datasets.
- [ ] Streaming corrections distinguish late events from algorithm/reference migrations.
- [ ] Sinks write outputs via idempotent keys/revisions, avoiding duplicate effects on replay.
- [ ] Reconcile raw, unique, accepted/filtered, groups, sums/counts, and keysets.
- [ ] Compare canonical semantic values; if byte-for-byte equality is needed, use canonical serialization.
- [ ] Test crashes before/after staging, manifests, validation, CAS, ACK, and rollbacks.
- [ ] Test stale workers, concurrency, partial shards, missing tombstones, and mixed-revision reads.
- [ ] Maintain runbooks for canarying, dual-publish, approvals, rollbacks, monitoring, and retention.

**Core takeaway:** Results from a rerun must never simply **add onto** already-published data. Algorithm changes can validly produce new figures for the exact same facts; choosing which version is active must be an **explicit publication decision with clear scope, lineage, validation, and atomicity**. In DATA_PROCESSING, combining **immutable snapshots, staging, manifests, diffs/tombstones, idempotent revisions, CAS/fencing, checkpoints, rollbacks, and reconciliation** enables batch, streaming, and distributed pipelines to replace old results cleanly without losing data, inflating figures, or confusing consumers.
