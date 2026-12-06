# Using Run IDs or Result Versions for Reconciliation

> **Output Publication · DATA_PROCESSING** — A data processing pipeline may run hourly, retry after crashes, backfill late data, or evolve business definitions. Storing only a final revenue number makes it hard to tell **which run produced the result, from which source set, under which algorithm, and whether it should replace what is currently displayed**. Run IDs, generation IDs, and result versions provide a traceability chain to **reconcile from source to output**, detect stale versions, spot abnormal computations, and publish under control. This lesson sits in **DATA_PROCESSING**: normalization, filtering, transformation, grouping, joining, and aggregation with Java Collections/Stream API; distinguishing batch, streaming, and distributed processing while managing state, time windows, backpressure, failures, and result verification.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **runId**, **attemptId**, **sourceSnapshot/offset**, **generation**, **resultVersion**, **eventId**, **mutationId**, and **business version** within their proper scopes.
2. Build a **result publication contract** carrying report identity, data scope, algorithm, reference snapshot, states, windows, group keys, versions, and reconciliation evidence.
3. Verify **reproducibility**: two runs over the same source and contract must produce identical groups, row counts, monetary amounts, and normalized fingerprints.
4. Diff two runs across **different snapshots** to identify added/removed/changed groups and revenue deltas rather than comparing grand totals alone.
5. Understand why a **new runId does not mean new data**, and why a **higher resultVersion does not automatically prove correctness**.
6. Publish a generation via **staging -> validation -> READY -> conditional publish**, retaining history without double-summing generations.
7. Use Java 17, `record`, `BigDecimal`, the `Stream API`, and SHA-256 to simulate three runs, a single-group delta, versioned updates, and a rejected stale publish request.
8. Determine how to handle retries, node failures, checkpoints, replays, CDC, event-time windows, and late corrections using idempotency/fencing principles.
9. Establish multi-layer reconciliation: **source coverage -> parse/validate -> dedup -> filter -> join -> aggregate -> sink -> published view**.
10. Design metrics, fault tests, and a **GO/NO-GO** runbook prior to publication.

## 2. The Problem: Three "Valid" Reports—Which One Is Active?

Suppose a system calculates payment revenue by five-minute window and region.

- Run `R101` from snapshot `S42` produces generation `G1`: revenue **480,000 VND**.
- Run `R102` re-reads the **same S42**, same algorithm, and same customer table, producing `G2`: revenue **480,000 VND**.
- Later the source corrects one transaction in snapshot `S43`; run `R103` recomputes `G3`: revenue **485,000 VND**.

A history table may hold:

| runId | generation | sourceSnapshot | KPI revenue | Status |
|---|---|---|---:|---|
| R101 | G1 | S42 | 480000 | Previously published |
| R102 | G2 | S42 | 480000 | Equivalent recomputation |
| R103 | G3 | S43 | 485000 | Current version |

**Current revenue is 485,000 VND**, not:

\[
480000+480000+485000=1445000\ \text{VND}.
\]

The three rows are **three snapshots produced for the same logical report/scope**, not three independent transaction batches to sum. A metric tracking **compute workload processed** can count all three runs; a **current revenue** metric must pick the active published generation.

### 2.1. Three Questions to Answer Separately

1. **"Which run generated this data?"** -> `runId` and `attemptId`.
2. **"Which version is currently in effect?"** -> `publishedGeneration` and `resultVersion` within its scope.
3. **"Does this match the source and contract?"** -> snapshot/offsets, lineage, counters, checksums, per-group reconciliation, and business contract.

You cannot overload a single scope-less `version` field to answer all three.

## 3. Distinguishing Identifiers and Versions

| Field | Example | What Does It Identify? | Do Not Use In Place Of |
|---|---|---|---|
| `reportId` | `paid-revenue-5m-region` | One logical data product / metric | runId |
| `runId` | `R103` | One job execution with pinned parameters | eventId; report generation |
| `attemptId` | `P1#2` | One retry attempt of a logical partition/task in a run | runId; mutationId |
| `logicalPartitionId` | `P1` | One portion of source scope to process logically once | workerId |
| `sourceSnapshot` | `S43` | Input dataset snapshot version | `processedAt` |
| `sourcePosition` | `topic-2/P0/offset=191` | Read/replay progress per partition | business eventId |
| `eventId` | `orders:E10` | One logical event, which may be redelivered | output result key |
| `businessVersion` | `O110/v3` | State/version of a business entity | attempt number |
| `contractVersion` | `revenue-v2` | Semantics of KPI, parser, filter, join, windows... | output generation |
| `referenceSnapshot` | `customers-R7` | Reference data version used in enrichment/joins | system date |
| `generation` | `G3` | One complete result set publishable as a unit | repeated output event emissions |
| `resultKey` | `(metric,windowStart,region)` | One result group within the metric scope | eventId |
| `resultVersion` | `v2` | Update sequence of **one resultKey inside one generation** per lesson convention | report-wide generation |
| `mutationId` | `G3:09h00:Nam:v2` | Change message applied idempotently at sink | random ID per retry |
| `publishedGeneration` | `G3` | Pointer to the active report version of `reportId` | SUM over history |

**Contracts must define version increment scope.** In this lesson, `resultVersion` increments **within `(reportId,generation,resultKey)`**. Version `v2` in G1 must not be compared directly against `v1` in G3 to decide which generation is "newer". Selecting the active generation must follow the **authoritative publication protocol**.

### 3.1. A New Run Is Not a New Event

If `R102` reruns the same `S42` source set as `R101`, it should produce **identical values across every group**. Revenue must never rise merely because `runId` changed.

### 3.2. Generation Differs from runId

One run can build **one candidate generation**. In other systems, multiple attempts or runs collaborate to produce one generation; conversely, a failed run may **produce no published generation**. Never rely on a rigid assumption of "every run produces one published generation".

### 3.3. Business Version Differs from resultVersion

Order `O101/v2` replacing `O101/v1` may increase a KPI by 20,000 VND. That is an **input** change. After recomputing the group, the sink may receive `resultVersion=3` for that group. The two versions link via lineage yet **live on different numbering axes**.

### 3.4. Epoch/Fencing Is Not resultVersion

When a worker loses partition ownership, the sink must reject the stale writer using an **epoch/fencing token**. A stale worker could send a bogus high `resultVersion`; checking only version numbers without commit authority is unsafe.

## 4. Choosing Keys to Preserve Data Grain

Run IDs give traceability; group keys ensure accurate math:

```text
reportId       = paid-revenue-5m-region
generation     = G3
resultKey      = (windowStart=2026-11-01T09:00Z,
                  windowEnd=2026-11-01T09:05Z,
                  region=Nam)
resultVersion  = 1
orderCount     = 2
revenueVnd     = 175000
```

A multi-region report must maintain **one key per group**. Saving only `(runId,totalRevenue)` cannot prove North/South figures are right even if the grand total matches.

### 4.1. One resultKey Is Insufficient Without Metric/Contract

When writing to a table holding multiple KPIs, include `metricId`. When KPI semantics change, include `contractVersion`/generation. Keying solely by `(windowStart,region)` and overwriting `grossRevenue` with `netRevenue` corrupts results even as version numbers climb cleanly.

### 4.2. Half-Open Time Intervals

With five-minute UTC tumbling windows:

```text
[09:00:00, 09:05:00)
[09:05:00, 09:10:00)
```

An event at exactly `09:05:00` belongs to the **second** window. Using `[start,end)` prevents double-counting boundary events.

For local-day KPIs, pin `ZoneId` in the contract. Never switch `UTC` to `Asia/Ho_Chi_Minh` on only a subset of workers while keeping the same `resultKey`; daily buckets will shift.

### 4.3. Source Position vs. eventId

The same `E02` can appear at two source positions due to producer retries:

```text
source P0:offset=1 → E02
source P1:offset=2 → E02 (duplicate with same payload)
```

**Source coverage** reconciliation must account for **both positions**, while the KPI takes only one contribution from `E02` per the dedup contract.

## 5. Multi-Layer Reconciliation Rather Than Comparing a Single Total

A pipeline can feature multiple checkpoints:

```mermaid
flowchart LR
    S["Source manifest<br/>partition/offset"] --> P["Parse + validate<br/>schema/invalid"]
    P --> D["Global dedup<br/>eventId/conflict"]
    D --> F["Filter business<br/>PAID"]
    F --> J["Join reference<br/>region/as-of"]
    J --> G["Group + aggregate<br/>window/region"]
    G --> T["Stage output<br/>runId/generation"]
    T --> R{"Reconcile<br/>counters + digest"}
    R -->|PASS| U["READY → publish CAS"]
    R -->|FAIL| X["BLOCKED/quarantine"]
    U --> V["Current view<br/>generation + version"]
```

### 5.1. Record Count Reconciliation

Following the example's pipeline order:

\[
\begin{aligned}
raw &= valid+invalid,\\
valid &= duplicate+unique,\\
unique &= filtered+paid,\\
paid &= unmatched+included,\\
\sum_{g}reportCount(g) &= included.
\end{aligned}
\]

Here `duplicate` counts duplicates across **source positions**, while `unique` counts valid events after global dedup. `filtered` and `unmatched` must never be counted as `included` while also added into the equation as subsets. With sliding windows, one event can contribute to multiple windows; `SUM(group counts)=included` must adjust to **valid window memberships** rather than being applied blindly.

### 5.2. Per-Group Amount Reconciliation

Check every `resultKey`:

- Are all expected groups present?
- Are `count` and `sum` accurate?
- Were groups **added**, **removed**, or **changed** between two runs?
- Did two groups shift in opposite directions leaving the global total unchanged?

Example of a misgrouping bug:

```text
Run A: Bắc=200000, Nam=280000, total=480000
Run B: Bắc=180000, Nam=300000, total=480000

Grand totals match yet both groups changed.
```

If the business contract relies on regional breakdowns, `totalRevenue equal` does not prove the two runs are equivalent.

### 5.3. Source and Lineage Reconciliation

An output fingerprint flags differences fast yet **does not replace proof of reading the entire source**. Record:

- `sourceSnapshotId` or checksummed source ranges/manifests.
- `sourcePartitionExpected/Accepted`, offsets, or batch file counts.
- `schema/algorithm/referenceSnapshot` plus timezone/window policy.
- `raw,invalid,duplicate,filtered,unmatched,included`.
- `resultKey,groupCount,groupAmount` and canonical digest.
- `runId,generation,publicationState,publishedAt`.

A source missing a 100,000 record while duplicating another 100,000 record can yield the exact same total. Lineage, checksums, and source coverage catch errors that pure summation misses.

## 6. When Should Two Runs Yield Identical Results?

Two runs should produce semantically equivalent results when they share:

1. **The same immutable input snapshot** (or consistent source log positions).
2. **The same schema/parser/validation/dedup contract**.
3. **The same business filters and KPI formulas**.
4. **The same reference snapshot or temporal join semantics**.
5. **The same time basis, ZoneId, and window boundaries**.
6. **The same update/retraction, ordering, tie-break, and null-handling rules**.
7. **The same grain/groupKey and precision/rounding**.
8. **The same output scope**, without mixing generations.
9. **No side effects or unversioned external mutating data**.
10. **No non-deterministic randomness** influencing output.

Non-deterministic anti-example:

```java
// Do not use to assign business dates in a reproducible run:
LocalDate processingDate = LocalDate.now();

// Use event time + ZoneId per contract:
LocalDate businessDate = occurredAt
    .atZone(ZoneId.of("Asia/Ho_Chi_Minh"))
    .toLocalDate();
```

**Goal:** distinct `runId`s can still yield the **same canonical result** when all invariants hold.

### 6.1. Money and Floating-Point Numbers

Use `BigDecimal` or minor-unit integers for currency. With `double`, addition is not associative **bit-for-bit** across partition reorderings:

```java
double a = 1e16, b = -1e16, c = 1.0;
double left = (a + b) + c;  // typically 1.0
double right = a + (b + c); // typically 0.0
```

Reconciling `double` requires tolerances and compatible arithmetic. `BigDecimal` over integer VND in our example avoids intermediate rounding and stays exact over its domain.

### 6.2. SHA-256 Does Not Replace Semantic Verification

Canonical hashes quickly compare **identical normalized representations**. They do not prove the source was complete, the algorithm is right, or the reference snapshot was valid. A bug repeated identically across two runs produces the **same wrong hash**.

To make hash comparisons trustworthy:

- Sort deterministically by key—never iterate arbitrary `HashMap` order.
- Normalize currency units, decimal scale, timestamps, encoding, and null semantics.
- Specify which fields **belong to report semantics**. `runId` usually stays **out** of the business digest compared across runs.
- Version the canonical/fingerprint format so future upgrades do not miscompare.
- When hashing source content, compute over **actual bytes/manifests/versions**, never hashing a literal string `"S42"` and calling it cryptographic source proof.

## 7. Result Sets Should Have Two Layers: History and Current

An auditable design:

```text
report_runs
  (runId, reportId, inputSnapshot, algorithmVersion,
   referenceSnapshot, status, startedAt, finishedAt, ...)

report_generations
  (reportId, generationId, runId, sourceSnapshot,
   checksum, reconciliationStatus, publicationStatus, ...)

report_rows
  (reportId, generationId, resultKey, resultVersion,
   count, sum, publicationState, rowDigest, ...)

report_current
  (reportId -> activeGeneration)
```

Readers resolve:

```text
reportId → report_current.activeGeneration
         → resultKeys belonging to that generation
         → current rowVersion of each resultKey
```

Never run:

```text
SUM(revenue) FROM all_report_generations
```

unless the business genuinely wants **total job-execution cost** or a metric where every generation is an independent unit.

### 7.1. History Is a Publication Log, Not a Business Ledger

If G1/G2/G3 all describe November 1 revenue, retaining all three generations for auditing makes sense. They are not three separate payments. The source event ledger must store `eventId/businessVersion`, never using `runId` as a transaction ID.

### 7.2. Publication States Must Be Explicit

A generation can transition through:

```text
CREATED
  → BUILDING
  → STAGED
  → RECONCILED
  → READY
  → PUBLISHED
  → SUPERSEDED (when a new generation publishes)
```

If reconciliation fails: `BLOCKED/FAILED`—never automatically promote to `PUBLISHED`. If publish times out with an uncertain outcome, **check the activeGeneration pointer** before retrying with the same token; never mint a new generation just for a lost ACK.

### 7.3. Versions Inside a Generation

A window may carry provisional results before all data arrives:

```text
(reportId, G1, window=09:00, region=Nam)
  v1 PRELIMINARY count=1 revenue=80000
  v2 ON_TIME     count=2 revenue=170000
```

If a `v1` message reaches the sink **after** `v2`, the sink must retain `v2`. Never add `80000+170000`, as these are **replacement snapshots**. For delta outputs, the contract differs: apply each `mutationId` once rather than picking the highest version and discarding earlier deltas.

## 8. Pin the Reconciliation Contract Before Implementing

An illustrative publication manifest:

```yaml
reportId: paid-revenue-5m-region
runId: R103
generation: G3
sourceSnapshot: S43
sourceScope:
  partitions: [P0, P1, P2]
  expectedRows: 11
schemaVersion: sales-v3
algorithmVersion: revenue-v2
referenceSnapshot: customers-R7
timeBasis: EVENT_TIME
zone: UTC
window: PT5M
dedupKey: [sourceSystem, eventId]
outputMode: SNAPSHOT_UPSERT
reconciliation:
  raw: 11
  invalid: 1
  duplicate: 1
  filtered: 1
  unmatched: 1
  included: 7
  groups: 4
  revenueVnd: 485000
publicationStatus: READY
```

This is an **illustrative configuration** for the lesson, not a pre-existing manifest. Production manifests add real object versions/checksums, actual source/partition offsets, author/epoch, and audit proofs. `sourceScope.expectedRows` must come from an independent authoritative source, never counted by the pipeline itself and rubber-stamped as expected.

### 8.1. Compare Snapshot and Algorithm *Before* Comparing Outputs

- **S42/revenue-v2 vs S42/revenue-v2:** same scope and contract -> expect equivalent figures.
- **S42/revenue-v2 vs S43/revenue-v2:** source changed -> differences may be **valid**, yet lineage must be verified.
- **S42/revenue-v2 vs S42/revenue-v3:** algorithm changed -> do not blindly demand identical outputs; run impact analysis.
- **S42/REF7 vs S42/REF8:** regional groups can shift due to reference table changes; enforce as-of or rebuild policies.

If an updated source improperly reuses `sourceSnapshot=S42`, metadata-driven reconciliation misleads operators. Snapshots need **real immutability locks/checksum verification**.

### 8.2. Multi-Partition Source Progress Is a Vector

For streaming logs, store progress **per partition**:

```text
P0 nextOffset=1050
P1 nextOffset=890
P2 nextOffset=1230
```

Never take `maxOffset=1230` and claim all partitions processed up to 1230. Offsets across two partitions do not share one absolute axis. Coverage reconciliation needs the full offset vector and checkpoints aligned with state/sink.

## 9. Java 17: Three Runs, Two Snapshots, One Group Changed

We simulate `PAID` revenue by `(tumbling 5-minute window, region)` on Java 17. The program is **not a streaming engine**; data lives in `List`s. Its goal is to demonstrate using **runId and sourceSnapshot to verify reproducibility**, **generation for publication**, **resultVersion to drop stale updates**, and **counters for reconciliation**.

### 9.1. Inputs Across the Three Runs

First run `R101/G1` reads snapshot `S42` containing 11 rows across three simulated partitions:

| Partition | Event | Status | Customer | Amount (VND) | eventTime UTC | Result |
|---|---|---|---|---:|---|---|
| P0 | E01 | PAID | C01 | 100000 | 09:00:10 | Bắc / 09:00 |
| P0 | E02 | PAID | C02 | 80000 | 09:01:20 | Nam / 09:00 |
| P0 | E03 | CANCELLED | C01 | 30000 | 09:02:10 | FILTERED |
| P0 | E04 | PAID | C02 | `"bad"` | 09:04:00 | INVALID |
| P1 | E05 | PAID | C01 | 50000 | 09:03:00 | Bắc / 09:00 |
| P1 | E06 | PAID | C02 | 70000 | 09:06:00 | Nam / 09:05 |
| P1 | E02 | PAID | C02 | 80000 | 09:01:20 | DUPLICATE P0 |
| P1 | E07 | PAID | C99 | 40000 | 09:02:30 | UNMATCHED |
| P2 | E08 | PAID | C01 | 30000 | 09:07:00 | Bắc / 09:05 |
| P2 | E09 | PAID | C02 | 60000 | 09:08:00 | Nam / 09:05 |
| P2 | E10 | PAID | C02 | 90000 | 09:04:40 | Nam / 09:00 |

Run `R102/G2` re-reads the **same 11 rows of S42**, same `revenue-v2`, and `customers-R7`.

Run `R103/G3` reads `S43`: same 11-row scope, except **E10 is amended from 90,000 to 95,000 VND** in the new source snapshot. Never mix E10/S42 and E10/S43 inside one generation.

Expected results:

| Group | R101/G1 and R102/G2 | R103/G3 | Difference |
|---|---:|---:|---:|
| Bắc / 09:00 | 150000 | 150000 | 0 |
| Nam / 09:00 | 170000 | 175000 | +5000 |
| Bắc / 09:05 | 30000 | 30000 | 0 |
| Nam / 09:05 | 130000 | 130000 | 0 |
| **Full report** | **480000** | **485000** | **+5000** |

**All three runs share** 11 raw -> 10 valid -> 1 duplicate -> 9 unique -> 1 filtered -> 8 paid -> 1 unmatched -> **7 included**. Amending the amount in the source snapshot **leaves included event counts unchanged**, updating only one group's revenue.

### 9.2. Standalone Java 17 Program

```java
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.format.DateTimeParseException;
import java.util.*;
import java.util.stream.Collectors;

public class RunIdVersionedPublicationDemo {
    enum Status { PAID, CANCELLED }

    record RawEvent(
        String eventId, String customerId,
        String statusText, String amountText, String occurredAtText
    ) {}

    record Event(
        String eventId, String customerId, Status status,
        BigDecimal amountVnd, Instant occurredAt
    ) {}

    sealed interface ParseResult permits Good, Bad {}
    record Good(Event event) implements ParseResult {}
    record Bad(String eventId, String reason)
        implements ParseResult {}

    record RunSpec(
        String runId, String generation, int generationOrder,
        String sourceSnapshot, String algorithmVersion,
        String referenceSnapshot, List<RawEvent> source
    ) {
        RunSpec {
            source = List.copyOf(source);
        }
    }

    record GroupKey(Instant windowStart, String region) {}

    record Totals(long count, BigDecimal amount) {
        static Totals merge(Totals a, Totals b) {
            return new Totals(
                Math.addExact(a.count(), b.count()),
                a.amount().add(b.amount()));
        }
    }

    record Counts(
        int raw, int valid, int invalid, int duplicate,
        int unique, int filtered, int paid, int unmatched,
        int included
    ) {}

    record Enriched(Event event, String region) {}

    record Report(
        RunSpec spec, Counts counts,
        Map<GroupKey, Totals> groups, String fingerprint
    ) {
        Report {
            groups = Map.copyOf(groups);
        }

        long count() {
            return groups.values().stream()
                .mapToLong(Totals::count).sum();
        }

        BigDecimal revenue() {
            return groups.values().stream()
                .map(Totals::amount)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
        }
    }

    record Difference(
        int added, int removed, int changed,
        BigDecimal deltaRevenue
    ) {}

    record VersionKey(String generation, GroupKey group) {}
    record VersionedRow(
        VersionKey key, int version, Totals snapshot
    ) {}

    static Comparator<GroupKey> groupOrder() {
        return Comparator.comparing(GroupKey::windowStart)
            .thenComparing(GroupKey::region);
    }

    static String upper(String value) {
        return value == null
            ? "" : value.strip().toUpperCase(Locale.ROOT);
    }

    static ParseResult parse(RawEvent raw) {
        if (raw == null) return new Bad("?", "NULL_ROW");

        String id = upper(raw.eventId());
        String customer = upper(raw.customerId());
        String status = upper(raw.statusText());

        if (id.isBlank())
            return new Bad("?", "MISSING_EVENT_ID");
        if (customer.isBlank())
            return new Bad(id, "MISSING_CUSTOMER");
        if (!status.equals("PAID") &&
                !status.equals("CANCELLED")) {
            return new Bad(id, "INVALID_STATUS");
        }
        if (raw.amountText() == null ||
                !raw.amountText().strip().matches("[0-9]+")) {
            return new Bad(id, "INVALID_AMOUNT");
        }

        BigDecimal amount = new BigDecimal(
            raw.amountText().strip());
        if (amount.signum() <= 0)
            return new Bad(id, "INVALID_AMOUNT");

        if (raw.occurredAtText() == null)
            return new Bad(id, "MISSING_TIMESTAMP");
        try {
            Instant time = OffsetDateTime.parse(
                raw.occurredAtText().strip()).toInstant();

            return new Good(new Event(
                id, customer, Status.valueOf(status),
                amount, time));
        } catch (DateTimeParseException ex) {
            return new Bad(
                id, "INVALID_OR_MISSING_OFFSET");
        }
    }

    static Instant windowStart(Instant time) {
        long sec = Math.floorDiv(
            time.getEpochSecond(), 300L) * 300L;
        return Instant.ofEpochSecond(sec);
    }

    static String sha256(String value) {
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(value.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(digest);
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException(
                "SHA256_NOT_AVAILABLE", ex);
        }
    }

    // Canonical fingerprint EXCLUDES runId/generation:
    // allows semantic comparison across runs on same input/contract.
    static String fingerprint(
        RunSpec spec, Counts counts,
        Map<GroupKey, Totals> groups
    ) {
        StringBuilder text = new StringBuilder();
        text.append("format=report-fingerprint-v1\n")
            .append("source=").append(spec.sourceSnapshot())
            .append("\nalgorithm=")
            .append(spec.algorithmVersion())
            .append("\nreference=")
            .append(spec.referenceSnapshot())
            .append("\ntimeBasis=EVENT_TIME")
            .append("\nzone=UTC\nwindow=PT5M\n")
            .append("counts=").append(counts).append('\n');

        groups.entrySet().stream()
            .sorted(Map.Entry.comparingByKey(groupOrder()))
            .forEach(e -> text
                .append(e.getKey().windowStart()).append('|')
                .append(e.getKey().region()).append('|')
                .append(e.getValue().count()).append('|')
                .append(e.getValue().amount().toPlainString())
                .append('\n'));
        return sha256(text.toString());
    }

    static Report build(RunSpec spec) {
        List<ParseResult> parsed = spec.source().stream()
            .map(RunIdVersionedPublicationDemo::parse)
            .toList();

        List<Bad> invalid = parsed.stream()
            .filter(r -> r instanceof Bad)
            .map(r -> (Bad) r)
            .toList();

        List<Event> valid = parsed.stream()
            .filter(r -> r instanceof Good)
            .map(r -> ((Good) r).event())
            .toList();

        // Dedup across all simulated partitions of the run.
        Map<String, Event> unique = new LinkedHashMap<>();
        int duplicates = 0;
        for (Event event : valid) {
            Event old = unique.putIfAbsent(
                event.eventId(), event);
            if (old == null) continue;
            if (!old.equals(event)) {
                throw new IllegalStateException(
                    "CONFLICTING_EVENT_ID " + event.eventId());
            }
            duplicates++;
        }

        List<Event> paid = unique.values().stream()
            .filter(e -> e.status() == Status.PAID)
            .toList();

        // Pinned reference snapshot customers-R7.
        Map<String, String> regions =
            Map.of("C01", "Bắc", "C02", "Nam");

        List<Event> unmatched = paid.stream()
            .filter(e -> !regions.containsKey(
                e.customerId()))
            .toList();

        List<Enriched> included = paid.stream()
            .flatMap(e -> Optional.ofNullable(
                    regions.get(e.customerId()))
                .map(region -> new Enriched(e, region))
                .stream())
            .toList();

        Map<GroupKey, Totals> groups =
            included.stream().collect(Collectors.toMap(
                e -> new GroupKey(
                    windowStart(e.event().occurredAt()),
                    e.region()),
                e -> new Totals(1L, e.event().amountVnd()),
                Totals::merge
            ));

        Counts counts = new Counts(
            parsed.size(), valid.size(), invalid.size(),
            duplicates, unique.size(),
            unique.size() - paid.size(), paid.size(),
            unmatched.size(), included.size());

        Report report = new Report(
            spec, counts, groups,
            fingerprint(spec, counts, groups));

        if (counts.raw() != counts.valid() + counts.invalid()
                || counts.valid()
                    != counts.duplicate() + counts.unique()
                || counts.unique()
                    != counts.filtered() + counts.paid()
                || counts.paid()
                    != counts.unmatched() + counts.included()
                || report.count() != counts.included()) {
            throw new AssertionError(
                "RUN_RECONCILIATION_FAILED " + spec.runId());
        }
        return report;
    }

    static boolean equivalent(Report a, Report b) {
        return a.spec().sourceSnapshot().equals(
                    b.spec().sourceSnapshot())
            && a.spec().algorithmVersion().equals(
                    b.spec().algorithmVersion())
            && a.spec().referenceSnapshot().equals(
                    b.spec().referenceSnapshot())
            && a.counts().equals(b.counts())
            && a.groups().equals(b.groups())
            && a.fingerprint().equals(b.fingerprint());
    }

    static Difference diff(Report old, Report newer) {
        Set<GroupKey> all = new TreeSet<>(groupOrder());
        all.addAll(old.groups().keySet());
        all.addAll(newer.groups().keySet());

        int added = 0, removed = 0, changed = 0;
        for (GroupKey key : all) {
            Totals before = old.groups().get(key);
            Totals after = newer.groups().get(key);
            if (before == null) added++;
            else if (after == null) removed++;
            else if (!before.equals(after)) changed++;
        }
        return new Difference(
            added, removed, changed,
            newer.revenue().subtract(old.revenue()));
    }

    // Minimal materialized view: each generation/key retains
    // the highest-version snapshot without summing older versions.
    static final class VersionedView {
        private final Map<VersionKey, VersionedRow> rows =
            new HashMap<>();
        int staleIgnored;

        void apply(VersionedRow incoming) {
            VersionedRow old = rows.get(incoming.key());
            if (old != null) {
                if (incoming.version() < old.version()) {
                    staleIgnored++;
                    return;
                }
                if (incoming.version() == old.version()) {
                    if (!incoming.snapshot().equals(
                            old.snapshot())) {
                        throw new IllegalStateException(
                            "SAME_VERSION_DIFFERENT_PAYLOAD");
                    }
                    return; // idempotent retry
                }
            }
            rows.put(incoming.key(), incoming);
        }

        VersionedRow get(VersionKey key) {
            return rows.get(key);
        }
    }

    static final class PublicationStore {
        private final Map<String, Report> history =
            new LinkedHashMap<>();
        private String activeGeneration;

        synchronized void stage(Report report) {
            String generation = report.spec().generation();
            Report old = history.putIfAbsent(
                generation, report);
            if (old != null && !old.equals(report)) {
                throw new IllegalStateException(
                    "GENERATION_CONFLICT " + generation);
            }
            System.out.printf(
                "STAGE %s %s%n",
                generation, report.spec().runId());
        }

        // In production: transaction/CAS, READY check,
        // writer epoch/fencing, and lineage in authoritative storage.
        synchronized boolean publish(
            String expectedActive, String target
        ) {
            Report next = history.get(target);
            if (next == null) {
                throw new IllegalStateException(
                    "UNKNOWN_GENERATION " + target);
            }

            if (Objects.equals(activeGeneration, target)) {
                return true; // already published retry, idempotent
            }

            Report current = history.get(activeGeneration);
            boolean oldOrNotExpected =
                !Objects.equals(activeGeneration, expectedActive)
                || (current != null &&
                    next.spec().generationOrder()
                        <= current.spec().generationOrder());

            if (oldOrNotExpected) {
                System.out.printf(
                    "PUBLISH_REJECT expected=%s target=%s active=%s%n",
                    expectedActive, target, activeGeneration);
                return false;
            }

            activeGeneration = target;
            System.out.printf(
                "PUBLISH %s active=%s%n",
                target, activeGeneration);
            return true;
        }

        Report current() {
            return history.get(activeGeneration);
        }

        int generationCount() {
            return history.size();
        }

        BigDecimal naiveHistorySum() {
            return history.values().stream()
                .map(Report::revenue)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
        }

        String active() {
            return activeGeneration;
        }
    }

    static RawEvent row(
        String id, String customer, String status,
        String amount, String time
    ) {
        return new RawEvent(id, customer, status, amount, time);
    }

    static void printRun(Report r) {
        Counts c = r.counts();
        System.out.printf(
            "RUN %s %s %s raw=%d valid=%d invalid=%d " +
            "duplicate=%d unique=%d filtered=%d paid=%d " +
            "unmatched=%d included=%d groups=%d " +
            "count=%d revenue=%s%n",
            r.spec().runId(), r.spec().generation(),
            r.spec().sourceSnapshot(),
            c.raw(), c.valid(), c.invalid(),
            c.duplicate(), c.unique(), c.filtered(),
            c.paid(), c.unmatched(), c.included(),
            r.groups().size(), r.count(),
            r.revenue().toPlainString());
    }

    public static void main(String[] args) {
        // 11 raw rows belonging to snapshot S42.
        List<RawEvent> s42 = List.of(
            row("E01", "C01", "PAID", "100000",
                "2026-11-01T09:00:10Z"),
            row("E02", "C02", "PAID", "80000",
                "2026-11-01T09:01:20Z"),
            row("E03", "C01", "CANCELLED", "30000",
                "2026-11-01T09:02:10Z"),
            row("E04", "C02", "PAID", "bad",
                "2026-11-01T09:04:00Z"),
            row("E05", "C01", "PAID", "50000",
                "2026-11-01T09:03:00Z"),
            row("E06", "C02", "PAID", "70000",
                "2026-11-01T09:06:00Z"),
            row("E02", "C02", "PAID", "80000",
                "2026-11-01T09:01:20Z"), // duplicate across P0/P1
            row("E07", "C99", "PAID", "40000",
                "2026-11-01T09:02:30Z"),
            row("E08", "C01", "PAID", "30000",
                "2026-11-01T09:07:00Z"),
            row("E09", "C02", "PAID", "60000",
                "2026-11-01T09:08:00Z"),
            row("E10", "C02", "PAID", "90000",
                "2026-11-01T09:04:40Z")
        );

        // S43 amends E10 per the new source snapshot.
        List<RawEvent> s43 = s42.stream()
            .map(r -> r.eventId().equals("E10")
                ? row("E10", "C02", "PAID", "95000",
                      "2026-11-01T09:04:40Z")
                : r)
            .toList();

        Report r1 = build(new RunSpec(
            "R101", "G1", 1, "S42", "revenue-v2",
            "customers-R7", s42));

        Report r2 = build(new RunSpec(
            "R102", "G2", 2, "S42", "revenue-v2",
            "customers-R7", s42));

        Report r3 = build(new RunSpec(
            "R103", "G3", 3, "S43", "revenue-v2",
            "customers-R7", s43));

        printRun(r1);
        printRun(r2);
        printRun(r3);

        boolean identical = equivalent(r1, r2);
        System.out.println(
            "S42_RERUN_EQUIVALENT=" + identical);

        Difference change = diff(r2, r3);
        System.out.printf(
            "S42_TO_S43 added=%d removed=%d changed=%d " +
            "deltaRevenue=%s%n",
            change.added(), change.removed(),
            change.changed(),
            change.deltaRevenue().toPlainString());

        // A group in G1 emits provisional v1, then current v2.
        // Late-arriving v1 after v2 must not overwrite.
        GroupKey nam0900 = new GroupKey(
            Instant.parse("2026-11-01T09:00:00Z"),
            "Nam");
        VersionKey versionKey = new VersionKey(
            "G1", nam0900);
        VersionedView view = new VersionedView();
        VersionedRow v1 = new VersionedRow(
            versionKey, 1,
            new Totals(1L, new BigDecimal("80000")));
        VersionedRow v2 = new VersionedRow(
            versionKey, 2, r1.groups().get(nam0900));
        view.apply(v1);
        view.apply(v2);
        view.apply(v1); // network delivers stale version after newer
        VersionedRow visible = view.get(versionKey);
        System.out.printf(
            "VERSIONED_VIEW G1 Nam09 v%d count=%d " +
            "revenue=%s staleIgnored=%d%n",
            visible.version(), visible.snapshot().count(),
            visible.snapshot().amount().toPlainString(),
            view.staleIgnored);

        PublicationStore publication = new PublicationStore();
        publication.stage(r1);
        publication.publish(null, "G1");
        publication.stage(r2);
        publication.publish("G1", "G2");
        publication.stage(r3);
        publication.publish("G2", "G3");

        // A stale request arrives after G3 is already active.
        boolean staleAccepted =
            publication.publish("G2", "G2");
        System.out.println(
            "STALE_PUBLISH_ACCEPTED=" + staleAccepted);

        Report current = publication.current();
        current.groups().entrySet().stream()
            .sorted(Map.Entry.comparingByKey(groupOrder()))
            .forEach(e -> System.out.printf(
                "CURRENT %s | %s | count=%d | revenue=%s%n",
                e.getKey().windowStart(),
                e.getKey().region(),
                e.getValue().count(),
                e.getValue().amount().toPlainString()));

        System.out.printf(
            "CURRENT_GENERATION=%s groups=%d count=%d " +
            "revenue=%s historyGenerations=%d " +
            "naiveHistorySum=%s%n",
            publication.active(),
            current.groups().size(), current.count(),
            current.revenue().toPlainString(),
            publication.generationCount(),
            publication.naiveHistorySum().toPlainString());

        if (!identical
                || change.added() != 0
                || change.removed() != 0
                || change.changed() != 1
                || change.deltaRevenue().compareTo(
                    new BigDecimal("5000")) != 0
                || staleAccepted
                || visible.version() != 2
                || view.staleIgnored != 1
                || r1.revenue().compareTo(
                    new BigDecimal("480000")) != 0
                || r3.revenue().compareTo(
                    new BigDecimal("485000")) != 0
                || current.count() != 7
                || current.groups().size() != 4
                || !publication.active().equals("G3")
                || publication.naiveHistorySum().compareTo(
                    new BigDecimal("1445000")) != 0) {
            throw new AssertionError(
                "RECONCILIATION_FAILED");
        }
    }
}
```

### 9.3. Expected Output

```text
RUN R101 G1 S42 raw=11 valid=10 invalid=1 duplicate=1 unique=9 filtered=1 paid=8 unmatched=1 included=7 groups=4 count=7 revenue=480000
RUN R102 G2 S42 raw=11 valid=10 invalid=1 duplicate=1 unique=9 filtered=1 paid=8 unmatched=1 included=7 groups=4 count=7 revenue=480000
RUN R103 G3 S43 raw=11 valid=10 invalid=1 duplicate=1 unique=9 filtered=1 paid=8 unmatched=1 included=7 groups=4 count=7 revenue=485000
S42_RERUN_EQUIVALENT=true
S42_TO_S43 added=0 removed=0 changed=1 deltaRevenue=5000
VERSIONED_VIEW G1 Nam09 v2 count=2 revenue=170000 staleIgnored=1
STAGE G1 R101
PUBLISH G1 active=G1
STAGE G2 R102
PUBLISH G2 active=G2
STAGE G3 R103
PUBLISH G3 active=G3
PUBLISH_REJECT expected=G2 target=G2 active=G3
STALE_PUBLISH_ACCEPTED=false
CURRENT 2026-11-01T09:00:00Z | Bắc | count=2 | revenue=150000
CURRENT 2026-11-01T09:00:00Z | Nam | count=2 | revenue=175000
CURRENT 2026-11-01T09:05:00Z | Bắc | count=1 | revenue=30000
CURRENT 2026-11-01T09:05:00Z | Nam | count=2 | revenue=130000
CURRENT_GENERATION=G3 groups=4 count=7 revenue=485000 historyGenerations=3 naiveHistorySum=1445000
```

### 9.4. Meaning of the Key Lines

- **`R101` and `R102` have different runId/generation**, yet identical `S42`, `revenue-v2`, `customers-R7`, and events -> **`equivalent=true`**. Their fingerprints omit runId/generation so they match.
- **`R103` reading S43** with E10 up 5,000 VND -> only group **Nam/09:00** changes; included event count remains 7. This is a **difference explainable by lineage**, not automatically a bug.
- **`VERSIONED_VIEW`** illustrates a single output snapshot inside **G1** having provisional v1 and complete v2. Once v2 is applied, late v1 is rejected; never add `80000+170000`.
- **`PUBLISH_REJECT`** shows an old request trying to revert `activeGeneration` to G2 after G3 published. The model's expected-current and generation-order rules block that request.
- **`CURRENT_GENERATION=G3`** answers what the active report is. `naiveHistorySum=1445000` only sums **three historical report snapshots**, not source revenue.

### 9.5. Full Reconciliation on S42

```text
Raw positions: 11
  P0 = 4
  P1 = 4
  P2 = 3

raw      = valid + invalid
11       = 10 + 1

valid    = duplicate + unique
10       = 1 + 9

unique   = filtered + paid
9        = 1 + 8

paid     = unmatched + included
8        = 1 + 7

Bắc / 09:00:
 E01 100000 + E05 50000 = 150000 (2)

Nam / 09:00:
 E02 80000 + E10 90000 = 170000 (2)

Bắc / 09:05:
 E08 30000 = 30000 (1)

Nam / 09:05:
 E06 70000 + E09 60000 = 130000 (2)

count = 2+2+1+2 = 7
sum = 150000+170000+30000+130000
    = 480000 VND
```

With **S43**, only E10 changes from `90000` to `95000`:

```text
Nam / 09:00: 80000 + 95000 = 175000
newRevenue = 480000 + 5000 = 485000 VND

groupAdded = 0
groupRemoved = 0
groupChanged = 1
included = 7 (unchanged)
```

Serious reconciliation inspects **which exact groups changed and why in the source**, rather than waving away "a 5,000 diff is tiny, accept it".

### 9.6. Limitations to Keep in Mind When Using the Demo

- All `List`, `Map`, and `PublicationStore` instances reside in **one JVM**. They lack durable storage, multi-machine transactions, or real crash recovery.
- Input rows simulate three partitions via ordering, yet code does not run three real workers or process offsets/manifest checksums.
- `S42` and `S43` are **simulated snapshot labels**; code does not verify raw source bytes or CDC synchronization. Production needs authoritative manifests/ETags/checksums.
- SHA-256 compares only canonical aggregates **and selected counters/metadata**; it does not prove business logic is right or the source snapshot had all records.
- `generationOrder=1,2,3` is **pre-assigned in the example**. In production, never trust arbitrary worker-submitted order numbers; use an authoritative coordinator/transaction/epoch and release policy.
- `PublicationStore.stage` assumes `build` verified core invariants. Production needs manifest coverage, checksums, expected partitions, source lineage, and a transactional `READY` state.
- `VersionedView` applies snapshots for a single group inside G1, separated from generation building to illustrate stale updates. Snapshot versions are not deltas; delta outputs require mutation IDs and different apply rules.
- `BigDecimal` handles integer VND; the example excludes currency conversions, refunds, order-level revisions, multi-source duplicate conflicts, or 1:N joins.
- The demo does not implement event-time watermarks, allowed lateness, checkpoints, source offset commits, outboxes, real network retries, or distributed execution. Those require concrete engines/storage.
- Comparing `Report.equals` across two runs **is unsuitable** if records carry `runId/generation`; hence the program uses `equivalent` to compare **business evidence**.
- Sample outputs are presented as **expected output**, without having gone through a formal QA/compilation pass during authoring.

## 10. Illustrative SQL: Storing History and Selecting One Active Version

A relational schema could look like:

```sql
-- PostgreSQL-oriented syntax.
CREATE TABLE report_generation (
    report_id TEXT NOT NULL,
    generation_id TEXT NOT NULL,
    run_id TEXT NOT NULL,
    source_snapshot TEXT NOT NULL,
    algorithm_version TEXT NOT NULL,
    reference_snapshot TEXT NOT NULL,
    reconciliation_status TEXT NOT NULL,
    publication_status TEXT NOT NULL,
    result_digest TEXT,
    PRIMARY KEY (report_id, generation_id),
    UNIQUE (run_id)
);

CREATE TABLE report_result_version (
    report_id TEXT NOT NULL,
    generation_id TEXT NOT NULL,
    window_start TIMESTAMPTZ NOT NULL,
    region TEXT NOT NULL,
    result_version BIGINT NOT NULL,
    order_count BIGINT NOT NULL,
    revenue_vnd NUMERIC(20,0) NOT NULL,
    publication_state TEXT NOT NULL,
    PRIMARY KEY (
        report_id, generation_id,
        window_start, region, result_version
    )
);

CREATE TABLE report_active_generation (
    report_id TEXT PRIMARY KEY,
    active_generation TEXT,
    active_epoch BIGINT NOT NULL
);
```

These tables are a **conceptual model**. Production needs foreign keys, READY-existence checks, transactions, write permissions, indexes, immutability guards on locked generations, and version/epoch constraints.

### 10.1. Query Selecting the Latest Version per Key in the Active Generation

```sql
WITH current_gen AS (
    SELECT active_generation
    FROM report_active_generation
    WHERE report_id = 'paid-revenue-5m-region'
),
latest AS (
    SELECT
        r.*,
        ROW_NUMBER() OVER (
            PARTITION BY r.window_start, r.region
            ORDER BY r.result_version DESC
        ) AS rank_in_group
    FROM report_result_version r
    JOIN current_gen g
      ON r.generation_id = g.active_generation
    WHERE r.report_id = 'paid-revenue-5m-region'
)
SELECT window_start, region, order_count, revenue_vnd
FROM latest
WHERE rank_in_group = 1;
```

The **active generation** filter must apply before picking the version. Omitting it lets a G1 version leak into G3 results.

### 10.2. Conditional Version Upsert

When a sink stores strictly one current version per key:

```sql
-- Illustrates a separate materialized current table.
INSERT INTO result_current AS cur (
    report_id, generation_id, window_start, region,
    result_version, order_count, revenue_vnd
)
VALUES (
    :report_id, :generation_id, :window_start, :region,
    :result_version, :order_count, :revenue_vnd
)
ON CONFLICT (
    report_id, generation_id, window_start, region
)
DO UPDATE SET
    result_version = EXCLUDED.result_version,
    order_count = EXCLUDED.order_count,
    revenue_vnd = EXCLUDED.revenue_vnd
WHERE cur.result_version < EXCLUDED.result_version;
```

If `resultVersion` matches yet payload differs, detect a **conflict** rather than `DO NOTHING` and silently ignoring it. The system must also check writer epoch, generation status, and source lineage. A single upsert statement does not replace the whole publication protocol.

### 10.3. Atomic Cutover and Blocking Stale Writers

```sql
-- Run inside an appropriate transaction, alongside READY check,
-- writer/epoch authority check, and updated row count check.
UPDATE report_active_generation
SET active_generation = 'G3',
    active_epoch = active_epoch + 1
WHERE report_id = 'paid-revenue-5m-region'
  AND active_generation = 'G2'
  AND active_epoch = :expected_epoch;
```

If the update affects 0 rows, the writer must **re-read state** rather than forcing the pointer back. A stale request trying to write G2 after G3 became active must be rejected or recognized as an already-completed retry—never rolling back the generation.

### 10.4. Publish Step Must Check READY

Simply having a G3 row in `report_generation` does not make G3 eligible to publish. Check:

- Source coverage satisfies partition/file/offset manifest.
- No missing/uncommitted partials.
- Valid/invalid/duplicate/unmatched policies respected.
- Group totals and fingerprint match invariants.
- Reference/algorithm/snapshot versions match.
- Output row versions are consistently valid.
- Active pointer transitions inside a transactional/fenced protocol.

A **STAGED** generation must never display as **READY/PUBLISHED** just because some rows finished writing.

## 11. Reconciling When Two Runs Disagree

Differences are not always bugs; classify them:

| Observation | Likely Cause | Action |
|---|---|---|
| Same snapshot/contract, different digest or groups | Missing data, race, nondeterminism, bad join | **BLOCKED**, find root cause |
| Same snapshot/contract, matching digest and coverage | Reproducible against chosen evidence | Can serve as input to GO gate |
| New snapshot, one group up by 5000 | Possibly valid source correction | Verify E10/version, check supporting source evidence |
| New algorithm version, many groups changed | KPI definition changed | Produce diff/migration report, seek approval |
| Reference snapshot changed, regions shifted | Different enrichment snapshot | Verify temporal join and version |
| Source count dropped yet total matches | Offsetting loss and over-count | Verify IDs/coverage/checksums; NO-GO |
| resultVersion decreased within same generation/key | Stale update | Reject and emit metric |
| Same version, different payload | Conflict / non-deterministic write | Quarantine; never pick randomly |
| Run finished later yet used older snapshot | Backfill completed after live | Never use finish time to pick current |
| Sink lacks full groups despite READY run | Publication not durable | Stay STAGED or rollback/repair |

### 11.1. Key-by-Key Diff, Not One Scalar

Given group key `(windowStart,region)`:

```text
old.keys = {A,B,C,D}
new.keys = {A,B,C,D,E}

added   = {E}
removed = {}
changed = shared keys with differing count/sum/business version
```

When a group shifts from Bắc to Nam, you may see **removed** on the old key and **added** on the new key while report total stays constant. Diffs must track **added, removed, and changed groups**.

### 11.2. Tolerances Must Be Written in the Contract

With integer VND, exact equality is expected. For statistical metrics using `double`, you may define absolute/relative error tolerances, explaining why drift occurs and whether it suits the KPI. Never wave off small differences when dealing with real money.

### 11.3. When Reports Contain Multiple Metrics

A report may contain:

```text
orderCount, grossRevenue, netRevenue,
distinctCustomers, avgTicket, refundRate
```

Do not reconcile only `grossRevenue` and pass the entire report. `AVG` requires valid `(sum,count)`; `COUNT DISTINCT` cannot sum local distincts unconditionally; `refundRate` requires the right denominator. Each metric needs suitable partial state and reconciliation.

## 12. Batch: `runId` Helps Manage Partition Retries and Partials

A batch split across partitions can spawn multiple attempts:

```text
runId = R101
manifest = S42
logicalPartition = P1

P1#1: worker A slow
P1#2: worker B finishes first
coordinator: accepts P1#2
P1#1: returns late → do not add again
```

Never use `attemptId` as an extra grouping key in aggregates. Instead:

1. Tag partials with `(runId,manifest,logicalPartition,attemptId)`.
2. Write partials to staging **with version/checksum**.
3. Coordinator accepts **one winner** per `(runId,manifest,logicalPartition)`.
4. Reconcile all partitions before merging and publishing the generation.
5. On retries, never sum both old and new partials merely because `SUM` is associative.

If one `eventId` appears across multiple **logical partitions**, picking one partial per partition still does not guarantee global dedup. Apply dataset-wide eventId dedup via shuffling/repartitioning or a durable store.

### 12.1. Distinguishing Same-Run Retry vs. New Rerun

- **Retry attempt P1**: same runId R101, same manifest S42, incremented attempt ID.
- **Resume R101**: still runId R101, reusing eligible staged partials/checkpoints.
- **Full rerun R102**: new runId, possibly same S42, usually building a new generation.
- **Rebuild R103**: new runId, snapshot S43 or different contract, requiring lineage comparison before cutover.

Do not create a new published generation for every retry attempt by default.

### 12.2. Partials Can Be Valid Yet Unpublished

Suppose a run needs P0/P1/P2 and has accepted only P0 and P1. Having `resultRow` staged for P0/P1 does not mean the report is **COMPLETED**. If the UI displays provisional numbers, label `PRELIMINARY`, completeness, and scope—never disguise it as a complete report.

## 13. Streaming: `runId`, Checkpoints, Offsets, and `resultVersion`

In continuous streaming, a "run" may be a pipeline deployment/configuration generation rather than a finite batch. A checkpoint captures:

```text
executionRunId = stream-run-87
checkpointId = CP-1024
sourcePosition = {P0:1050, P1:890, P2:1230}
stateVersion = state-v3
algorithmVersion = revenue-v2
sinkTransaction = txn-1024
```

On crash, the engine restores state and source positions from the committed checkpoint. `runId` aids auditing, yet **is insufficient alone to verify offset/state/sink coordination**.

### 13.1. Replay After Checkpoint

```text
E01 added to state and written to output.
Worker crashes before source offset commits.
Consumer receives E01 again after restart.
```

You need idempotency/transactional protocols. If every retry generates a fresh `mutationId` from a new `runId`, the sink may double-count E01. Mutation identities must stem from **logical event + business contract** or durably coordinated sequences—never generated arbitrarily per attempt.

### 13.2. Window Versions Under Late Events

```text
(window=09:00, region=Bắc, G3)
v1 PRELIMINARY revenue=100000
v2 ON_TIME     revenue=100000
v3 CORRECTION  revenue=120000
```

With **snapshot/upsert**, current is v3=120000. v1/v2 remain in history for audit without summing into revenue. With **changelog/delta**, each mutation needs an ID/sequence to apply once.

Watermarks help drive event-time publication triggers; they are **not runId, resultVersion, or processing timestamps**. A window can close per policy yet still require later business corrections via a new generation.

### 13.3. State TTL and Replay Horizon

If seen-event IDs are retained for seven days while the source can replay thirty days, historical events return looking brand new. Idempotency contracts must cover **source retention, backfill horizons, and published outputs**.

Never purge dedup state merely because `resultVersion` incremented. Output versioning does not fix double-counted inputs.

### 13.4. Historical Snapshots Combined with CDC

A typical rebuild:

```text
1. Take snapshot S43 and consistent source log position H.
2. Rebuild groups up to H in G3 staging.
3. Catch up CDC changes after H.
4. Dedup/apply updates and retractions by business version.
5. Reconcile G3 against source/live at cutover.
6. CAS activeGeneration to G3.
```

Reading an old snapshot and publishing after live without catching up makes the new report **regress data** despite a higher `generationId`. A newer generation does not automatically mean "freshest source state".

## 14. Distributed Processing: Delays, Node Failures, and Stale Writers

In multi-node systems, outputs arrive late due to:

- Worker A running slower than worker B.
- Network delivering v1 after v2.
- An old worker recovering after the coordinator handed ownership to another worker.
- A sink retrying after an uncertain-commit timeout.
- A historical batch rebuild finishing after live.

Comparing `resultVersion` works only within its proper scope; you also need:

- **Logical task ownership** and fencing epochs.
- **Transactions/CAS** at the authoritative store.
- **One accepted partial per partition**, not per attempt.
- **Idempotency keys** for mutations/deltas.
- **Generation cutovers** so source versions never mix.
- **Checkpoints/source positions** aligned with state.
- **Sink acknowledgments** and unknown-commit reconciliation.

### 14.1. Timeouts Do Not Prove Writes Failed

Example:

```text
Worker sends UPSERT G3:v2 to DB.
DB commits.
Response drops; worker times out.
Worker retries same G3:v2.
```

If the operation is a version-conditional snapshot with matching payload, retrying is idempotent. If the operation is `revenue += 5000` without a unique `mutationId`, retrying double-adds.

**`runId` and `resultVersion` are helpful metadata, but do not replace sink transactions/idempotency.**

### 14.2. Fencing Before Publish

Never trust a worker still holds authority just because it carries `runId=R103`. Another coordinator may have already published `G4` and revoked R103's epoch. The current-pointer store must check **expectedGeneration, epoch, and READY status**.

## 15. Backpressure, Versioning Costs, and Storage Lifecycle

Every run/generation/version adds storage:

- Historical report rows.
- Changelogs and outboxes.
- Fingerprints/manifests/lineage.
- Partial state/checkpoints.
- Audit logs and reconciliation diffs.
- Window corrections.

If the sink writes 3,000 events/s while the source feeds 5,000 events/s for 10 minutes, the idealized backlog grows by:

\[
(5000-3000)\times600=1{,}200{,}000\ \text{events}.
\]

Necessary controls:

1. **Bounded queues, in-flight limits, rate limits** matched to downstream resources.
2. **Backpressure** to sources or durable brokers.
3. **Batching and checkpointing** within latency bounds.
4. **Retry budgets, backoff, jitter** to avoid retry storms.
5. **Quotas per generation/backfill** so backfills do not starve live traffic.
6. **Policy-driven retention**: keep lineage and dedup IDs long enough for replay/audit windows.
7. **Compaction** of old snapshot versions where appropriate, without deleting reconciliation evidence.
8. **Lag alerts** on brokers, outboxes, and un-READY generations.

Do not bump versions continuously just to report "making progress" when neither data nor meaningful state changed. Excessive versions bloat storage, slow current queries, and complicate audits.

## 16. Organizing Multi-Level Reconciliation

### 16.1. Source Level

```text
expectedSourcePartitions
expectedInputRows / source positions
actualInputRows
sourceObjectVersion / checksum
sourceSnapshotId
```

Expected counts must come from an **independent** source outside the computation pipeline. If a parser reads 9/11 rows and writes `expectedRows=9`, internal reconciliation passes falsely.

### 16.2. Processing Level

```text
raw, valid, invalid
duplicate, conflictingId
filtered, paid, unmatched, included
joinOutputRows, fanout
window/groupCount
```

A 1:N join multiplies rows and corrupts `SUM(order.amount)`. Versioning cannot fix logic bugs; verify grain and cardinality before confirming.

### 16.3. Partial/Partition Level

```text
logicalPartitionExpected
logicalPartitionAccepted
partialAttemptCount
partialChecksum
sourceRangePerPartition
algorithm/referenceVersion
```

Under speculative execution, accept **one winner per logical partition** despite multiple attempts. If the same event appears across partitions, global dedup is still required separately.

### 16.4. Report Row Level

```text
resultKey
count, revenue
resultVersion, publicationState
rowFingerprint
sourceLineage
```

Compare groups between A and B using a full outer join on key to catch additions, removals, and modifications—never look solely at a whole-report hash.

### 16.5. Publication Level

```text
reportId, generation, runId
reconciliation=PASS
publicationStatus=PUBLISHED
activeGeneration
publishedAt
writerEpoch
```

End users should be able to inspect at least **data timestamp, scope, provisional/final status, generation/run, and audit lineage** as needed. Never let the UI confuse previews with finalized releases.

## 17. When `resultVersion` Fails to Advance Properly

### 17.1. Version Ordering Must Be Issued Authoritatively

Suppose two workers read v2, compute, and try writing differing v3s. If both just compute `version+1` in RAM, they collide. The sink needs transactions/CAS or authoritative sequences, and must detect **same version with differing payload**.

### 17.2. Higher Versions Can Still Be Wrong

A v999 computed from an **older** source snapshot is not automatically more trustworthy than v5 of a newer generation. Higher versions do not prove data quality. The right rule is:

```text
Pick the generation decided by the publish protocol.
Within that generation, pick the valid resultVersion
of each resultKey per contract.
```

### 17.3. Rejecting Stale Updates Without Losing Diagnostic Trails

A sink can log:

```text
STALE_IGNORED:
  reportId
  generation
  resultKey
  incomingVersion
  currentVersion
  workerEpoch
  reason
```

Do not add stale data and do not silently discard evidence if stale updates spike abnormally.

## 18. Metrics and Dashboards for Tracking Publication

| Metric | Meaning |
|---|---|
| `pipeline_run_started_total` | Runs started, including retries/rebuilds |
| `pipeline_run_completed_total` | Runs finishing processing |
| `pipeline_run_failed_total{reason}` | Failures by category |
| `logical_partitions_expected` | Required partition scope |
| `logical_partitions_accepted` | Finalized partial winners |
| `source_input_rows` | Observed input rows |
| `source_coverage_gap_total` | Uncovered partitions/ranges |
| `rows_invalid/duplicate/conflict_total` | Parser/dedup errors |
| `rows_filtered/unmatched/included_total` | Business classification |
| `join_fanout_rows` | Detects post-join row multiplication |
| `report_group_count` | Output group count |
| `report_revenue_vnd` | Contract total revenue |
| `result_fingerprint_mismatch_total` | Runs on same snapshot/contract with differing digests |
| `result_group_diff_total{type}` | Added/removed/changed groups |
| `result_version_stale_ignored_total` | Stale updates dropped |
| `result_version_conflict_total` | Same version with differing payload |
| `generation_staged_total` | Generations built in staging |
| `generation_ready_total` | Generations passing reconciliation |
| `generation_publish_failed_total` | CAS/fencing/transaction errors |
| `generation_active_age_seconds` | Age of current active version |
| `outbox_pending_total` | Pending outbound mutations |
| `checkpoint_duration_ms` | State checkpointing speed |
| `source_lag/watermark_lag` | Source and event-time lag |
| `backfill_catchup_lag` | Distance from rebuild generation to live |

Never make `runId`, `eventId`, or arbitrary `resultKey` a metric label if cardinality can explode. Put granular IDs in retained logs/traces/audit tables; keep metrics on bounded dimensions.

### 18.1. An Audit Record Sufficient for Traceability

```json
{
  "reportId": "paid-revenue-5m-region",
  "runId": "R103",
  "generation": "G3",
  "sourceSnapshot": "S43",
  "algorithmVersion": "revenue-v2",
  "referenceSnapshot": "customers-R7",
  "groupKey": {
    "windowStart": "2026-11-01T09:00:00Z",
    "region": "Nam"
  },
  "resultVersion": 1,
  "publicationState": "PUBLISHED",
  "orderCount": 2,
  "revenueVnd": "175000",
  "reconciliation": "PASS",
  "sourceChecksum": "actual-computed-value-required"
}
```

`sourceChecksum` here is an **illustrative placeholder**, not a checksum computed in code. Real audits must pull checksums from trustworthy source bytes/manifests—never deploy placeholder strings to production.

## 19. Fault Testing and GO/NO-GO Criteria

### 19.1. Scenario Matrix

| Scenario | Check | Expected Result |
|---|---|---|
| Two runs on same S42 and contract | Compare counts, group keys, digest | Equivalent |
| New run using S43 | Diff and source proof | +5000 in Nam/09:00 |
| Same snapshot missing 1 partition | Reconcile manifest | BLOCKED, do not publish |
| Same snapshot with changed reference | Compare `referenceSnapshot` | Do not label equivalent rerun |
| Unexpected invalid spike | Inspect reason codes and source coverage | Block or alert per policy |
| Cross-partition duplicate | Two positions share E02 | Single contribution |
| EventId conflict | Same E02 differing payload in one snapshot | Quarantine; never pick arbitrarily |
| N:M join fan-out | Order has multiple items/promos | Do not multiply revenue |
| AVG from partials | Shards have different counts | Merge sum/count, never avg(avg) |
| Floating-point ordering | Permute double merge order | Within defined tolerance |
| Same version different payload | Two writers emit differing v2 | Conflict; never auto-overwrite |
| Stale version after newer | v1 arrives after v2 | Retain v2 |
| Stale generation publish | G2 requests publish after G3 | CAS/fencing rejects |
| Uncertain publish timeout | ACK response lost | Read active pointer, idempotent retry |
| Partition retry | Two attempts for same logical task | Only one accepted partial |
| Sink commit before source ACK | Source redelivery | Mutation not applied twice |
| Outbox relay duplicate delivery | Sink ACK lost | Unique mutationId prevents duplication |
| Checkpoint offset mismatches state | Crash/replay | Consistent recovery |
| Late event after ON_TIME | Emit correction | `resultVersion` advances cleanly inside generation |
| Business correction after FINAL | Rebuild/adjustment | Lineage-tracked approved generation |
| Backfill finishes after live | Older snapshot | Do not regress active to older data |
| Source log retention expired | Replay needed but offsets gone | BLOCKED or pick another rebuild source |
| Queue backlog growing | Sink throttled | Backpressure; never ACK away data |
| History holds G1,G2,G3 | Total query | Select active G3 only |
| Matching total yet wrong grouping | Bắc down, Nam up | Key-level diff catches it |

### 19.2. What Evidence Qualifies for GO?

Before publishing, at minimum:

1. **Source coverage** matches manifest/offsets; required partitions finished.
2. **Contract** explicit: schema, algorithm, reference snapshot, time basis, ZoneId, group key, grain.
3. **Input classifications** reconciled: raw, invalid, duplicate, filtered, unmatched, included.
4. **Group-level values** match invariants and arithmetic policy.
5. **Diff against active generation** explained, including expected deltas or business approvals.
6. **Staging output** carries checksum/lineage/version with no missing groups.
7. **Sink commit/idempotency** designed, uncertain failures handled.
8. **Publication protocol** enforces CAS/fencing and READY state.
9. **Audit** stores full runId/generation/source snapshot/versions.
10. **Rollback/correction capability** defined without destroying history.

If criteria fail, mark `BLOCKED` or `FAILED` with the reason; never use `G3 > G2` as an excuse to skip reconciliation.

## 20. Common Mistakes

1. **"New runId means new revenue."** A rerun may read the exact same events.
2. **"Having resultVersion is enough to know which source is right."** Versions do not replace lineage.
3. **"v99 is always better than v2."** Must verify matching scope and valid source.
4. **"Job completion time decides which version is newest."** A backfill over an old snapshot can finish after live.
5. **"SUM all generations for current revenue."** Double-counts snapshots.
6. **"Matching hashes on two reports proves full source coverage."** Both could miss the same records.
7. **"Compare only total revenue."** Regions/windows can shift with an unchanged total.
8. **"Output row count equals transaction count."** One event can populate multiple groups or sliding windows.
9. **"Cross-partition duplicates disappear automatically during SUM merge."** Global dedup is required.
10. **"Any worker can increment versions."** Concurrency/CAS/authority are needed.
11. **"Same resultVersion with different payload can be silently ignored."** That is a conflict needing investigation.
12. **"Retries can mint new mutationIds."** Risks double-applying side effects.
13. **"G1 v3 compares with G3 v1 to pick newer."** Two distinct version axes.
14. **"Staging output exists means published."** Still needs reconciliation and cutover.
15. **"One winning attempt means no duplicate data."** Event dedup operates at another layer.
16. **"Rerunning from source fixes a buggy join."** If the algorithm stays buggy, output stays wrong.
17. **"Changing ZoneId does not change numbers."** Local-day groupings can shift.
18. **"Generating current runId from `Instant.now()` inside output."** Not a stable ID or lineage.
19. **"One highest offset represents all partitions."** Need a source vector.
20. **"Engine checkpoints automatically protect external sinks."** Need compatible protocols.
21. **"Marking FINAL means zero future corrections."** Business corrections may require new generations.
22. **"Only output file version matters, not algorithmVersion."** Changing semantics makes results incomparable.
23. **"No need to keep old resultVersions."** Loses audit proof during corrections.
24. **"Adding workers does not affect correctness."** Retries/races/hot keys can cause duplicate writes and order skew.
25. **"Tiny discrepancies are fine."** 5,000 VND may be a real business discrepancy needing tracing.

## 21. Questions and Practice Exercises

1. Separately explain `runId`, `attemptId`, `generation`, `resultVersion`, `eventId`, and `mutationId`.
2. R101 and R102 use the same S42 and contract. Should total revenue double? Why?
3. If R103/S43 raises E10 by 5,000 VND, which group changes? Which counters remain unchanged?
4. Compute all four groups for S42 and S43 from the data table; verify `480000 -> 485000`.
5. Why is `naiveHistorySum=1445000` not current revenue?
6. If G1 has v2 and G3 has v1, is comparing `2>1` to pick G1 valid? Explain version scopes.
7. A versioned sink receives `v1=80000`, `v2=170000`, and then `v1` again. Which value must display?
8. If two writers both emit v2—one with payload 170000, one with 175000—what should happen?
9. Design a unique key for `report_result_version` holding reportId, generation, window, and region.
10. Write a query selecting the latest version per group within **activeGeneration**.
11. Given Bắc=200000/Nam=280000 vs. Bắc=180000/Nam=300000: does matching total mean equivalent reports?
12. Why must fingerprints sort keys canonically instead of iterating `HashMap` order?
13. Do matching output hashes prove the input snapshot was complete? What extra evidence is needed?
14. When a reference snapshot changes C01's region, how should R101 and R103 be compared?
15. Why can source offset and `eventId` not substitute for each other when producers resend events?
16. If workers A and B both process partition P1, what must be guaranteed before merging partials?
17. If E02 appears in P0 and P1, is picking one partial per partition sufficient?
18. Is an output v3 a **+5000 delta** or a **175000 snapshot**? How must consumers process each differently?
19. An event with `occurredAt=09:02` arrives at `09:30`. How do `resultVersion` and watermarks relate?
20. A batch has 3/4 partitions; can it publish a FULL report? What metadata does a preview require?
21. Job G4 backfills from snapshot S42 while live G3 already used S43. May G4 publish merely because its ID is higher?
22. When publishing G3 times out and the client does not know if CAS committed, what should it inspect?
23. If `REPORT_COUNT=7` yet `included=6`, which joins, sliding windows, and grain must be checked?
24. Design metrics for stale versions, same-version conflicts, generation CAS failures, and source coverage gaps.
25. When `COUNT DISTINCT` runs across multiple partitions, why can summing local distinct counts be wrong?
26. A report computes `AVG(orderAmount)`; design partial state for parallel execution and cross-run comparison.
27. With financial data, when are tolerances acceptable vs. exact equality mandatory?
28. An old worker tries writing after a rescale/rebalance. Where must fencing tokens be checked?
29. Design the workflow to build G2 from snapshot + CDC catch-up and publish replacing G1, specifying source positions.
30. Source snapshot S43 amends an amount while keeping `eventId=E10`. Why must you never mix E10/S42 and E10/S43 in one run and pick by arrival order?
31. List key fields in an audit record answering "who ran it, which data, which algorithm, finalized when".
32. Write a property test partitioning the same deduplicated dataset two ways, verifying group totals and canonical fingerprints.
33. Explain why replacing an output generation differs from appending real ledger transactions.
34. Build a GO/NO-GO checklist for a financial report before letting dashboards read a new generation.
35. Propose a retention policy for run history, row versions, outbox IDs, and source manifests under a 90-day backfill requirement.

**Key Takeaways:** **`runId`** tells you **which execution** produced the data; **`sourceSnapshot/contractVersion`** explains **which inputs and formulas**; **`generation`** determines **which complete report version is in effect**; and **`resultVersion`** selects the **right version of each group inside that generation**. Together they enable reconciliation, yet **do not automatically prove correctness**: verify source scope, parse/dedup/filter/join branches, groups/windows, amounts, fingerprints, and sink protocols. In **DATA_PROCESSING**, keep history for audits, use conditional publish/CAS and idempotent retries, never sum replacement snapshots or generations, and publish only when **source data, state, and outputs are consistently reconciled**.
