# Distinguishing Resuming Work from Full Reruns

> **Errors and Recovery · DATA_PROCESSING** — A pipeline that reads data, normalizes, filters, transforms, joins, groups, and aggregates can be interrupted by network failures, JVM crashes, slow tasks, resource exhaustion, or sink failures. Upon recovery, two approaches are commonly considered: **resuming work (resume)** from a reliably recorded checkpoint, or **rerunning everything (full rerun/rebuild)** from a pinned source set. They differ in far more than record counts; each has distinct requirements for **checkpoints, intermediate state, source versioning, idempotency, publication authority, and result reconciliation**. Across **DATA_PROCESSING**—from Java Collections/Stream API to batch, streaming, and distributed processing—proper recovery must preserve exact business outcomes regardless of shifting data, workers, and execution order.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain the differences between **retrying one step**, **resuming a run**, **replaying a source range**, **restarting an operator**, and **rerunning an entire generation**.
2. Separate three scopes: **inputs read**, **durably committed work**, and **published results**, never treating a `done` flag or offset alone as sufficient proof.
3. Determine when **partials/checkpoints can be reused** versus when **recomputing from the source** is mandatory.
4. Design checkpoints capturing the right state, source positions, manifests, algorithms, references, schemas, and recovery metadata.
5. Recognize crash windows that cause **dropped** or **double-counted** records if resume or rerun lacks idempotency.
6. Build a **staging → accept partition → reconcile → publish generation** model so runs never expose incomplete reports.
7. Understand why **a full rerun must never add new outputs onto old outputs**, requiring separate generations and safe publication cutovers.
8. Write Java 17 simulating a failure after staging a partial, resuming remaining partitions, and running an independent full rerun on a new generation.
9. Connect these principles to batch, micro-batch, streaming, CDC, watermarks, state TTLs, backpressure, retries, and distributed processing.
10. Establish verification checks proving both recovery paths produce **identical results over the same snapshot and contract** without recounting events or doubling revenue.

## 2. How Do "Resume" and "Full Rerun" Differ?

Suppose a job is assigned four source data partitions:

```text
Manifest S42:
  P0 → data 1
  P1 → data 2
  P2 → data 3
  P3 → data 4

State at failure:
  P0: completed + partial accepted
  P1: partial durably written, not yet accepted
  P2: unprocessed
  P3: unprocessed
```

**Resume:** restore trusted progress, retain completed P0, **verify and accept P1's partial if intact**, and compute only P2 and P3. No need to re-read or recompute all source data while reuse conditions remain valid.

**Full rerun:** initialize a **new run/generation**, re-read **all of P0..P3** from a chosen snapshot/manifest, recompute every partial, and publish only after full reconciliation. Never mix unfinished outputs from an old run into a new run without an explicit compatibility protocol.

| Criterion | Resume | Full Rerun / Rebuild |
|---|---|---|
| Starting point | Verified checkpoint, cursor, or durable partial | Beginning of target source/snapshot in new generation |
| Re-executed work | Only uncommitted work or replay since checkpoint | Entire target scope |
| Reusable state | Yes, **if** version-matched and consistent | Usually rebuilt fresh to avoid mixing old semantics |
| References/algorithms | Must stay contract-compatible with checkpoint | May change, requiring new generation/contract |
| Compute cost | Usually lower when checkpoints are healthy | Usually higher; essential for historical fixes |
| Main risk | Wrongly skipping uncommitted work; reusing stale/partial state | Overwriting/regressing versions; double-counting across runs |
| Publish condition | All required scope finished and reconciled | Same, under the new generation |
| Example | Node died after finishing 90% of a batch | KPI formula changed; whole month must recompute |

**Never decide solely from button labels like "Resume Job" or "Restart".** A Restart button might resume from checkpoints, while a Rerun button might filter dates/partitions. Always verify **where sources actually read from, which state loads, and which keys the sink writes**.

## 3. Four Operations Often Lumped Together as "Rerunning"

### 3.1. Retrying an Operation (*attempt retry*)

A customer-enrichment request times out; the worker retries **the exact same operation** within budget. If the prior request wrote external side effects, an idempotency key is required. Retries handle small pipeline steps—**never implying all records rerun**.

### 3.2. Replaying a Source Segment

A consumer re-reads from an older offset or checkpoint:

```text
checkpoint sourceNextOffset=120
crash after attempting offset 124
restart → re-read offsets 120,121,122,123,124,...
```

Replays cause some events to be **seen multiple times**. Safe only when state/sink/commit points coordinate per protocol or effects are guarded by dedup/idempotency.

### 3.3. Resuming a Run

A batch with accepted partials may rerun only missing partitions. A streaming operator restores state and continues past a checkpoint. Despite different mechanics, both mean **reusing proven-valid state** rather than starting from scratch.

### 3.4. Full Rerun / Historical Rebuild

A fresh job recomputes **the entire target scope**, e.g., monthly revenue from object snapshots and update logs. It needs its own input snapshot, reference version, algorithm, dedup logic, and output generation. Replacing an old report requires an audited cutover step.

**"At-least-once" source delivery is not another name for "full rerun".** A source redelivering a few events around a checkpoint is still a resume.

## 4. A Trustworthy Recovery Point Is More Than a Single Number

A record:

```text
lastProcessedOffset = 12345
```

is insufficient to safely resume at offset 12346. You must know:

- Which **topic/source/partition and source version** does that offset belong to?
- Have the corresponding events **updated state** and **written durable outputs**?
- Are lower offsets unfinished while higher offsets finished?
- At that point, which **schema, algorithm, references, time zone, and dedup policy** applied?
- Could another worker overwrite results or publish conflicting versions?

### 4.1. Minimum Checkpoint Contract by Context

| Component | Manifest-Driven Batch | Stateful Streaming |
|---|---|---|
| Source scope | Run ID, manifest ID, object versions/checksums, partition ranges | Topic/partition/offset, source schema, source snapshot if applicable |
| Progress cut | Accepted partitions, partial objects/winning attempts | Source positions consistent with checkpoint |
| Processing state | Partial states, groups, dedup/validation counters | Keyed state, timers, watermarks, event versions, dedup state |
| Dependencies | References, model/schema/algorithm versions | Same, plus reference/temporal join state |
| Outputs | Staging objects, generation, publish pointer | Sink transaction/mutation IDs, resultVersions |
| Integrity | Checksums, row counts, ranges, commit status | Checkpoint status, state backend integrity, transaction outcomes |
| Ownership | Task attempt, coordinator epoch | Worker/partition ownership, checkpoint/fencing epochs |

A **valid checkpoint** is a mutually consistent set of metadata and state—not merely an existing `checkpoint.json` file. Half-written files, missing indices, expired retention, or pointing to mutated snapshots cannot support safe resumption.

### 4.2. Differences Between Staged, Accepted, and Published

```text
STAGED
  partial finished computing and persisted to intermediate storage.

ACCEPTED
  coordinator verified and selected this as the valid partial
  for that logical partition.

READY
  all mandatory partitions accepted; aggregation and reconciliation passed.

PUBLISHED
  report generation switched to active for consumers.
```

A **STAGED** partial can be reused if written intact with valid proof; an unflushed temp file or incomplete multipart upload must never be accepted. A **READY** run is not automatically **PUBLISHED**, since publication may be an independent transaction/CAS step.

## 5. When to Resume vs. When to Rerun?

### 5.1. Prefer Resume If…

- The failure is **transient** (lost node, external timeout, connection drop), not wrong computation logic.
- Input snapshot/manifest and reference versions **are unchanged**.
- Checkpoints/partials are durable, complete, and verifiable.
- Schema parsers, business rules, event-time, and group-key semantics remain unchanged.
- Source progress and sink effects are synchronized or idempotent per contract.
- Only a small portion of work remains; full recompute cost is high.
- Sources/streams still retain all data needed to replay past the checkpoint.

### 5.2. Prefer Full Rerun or Rebuild If…

- **The algorithm was wrong**: e.g., `SUM(order.amount)` after a 1:N join inflated money.
- KPI definitions changed (e.g., gross to net revenue, or average formula changed).
- Schema, normalization, dedup, conflict resolution, or reference snapshots changed.
- **Event-time window alignment / ZoneId** changed, leaving old state unable to relabel safely.
- Checkpoints are corrupt, missing, stale, or state became incompatible post-upgrade.
- Backfilling late historical data past state TTL, requiring recomputation of closed periods.
- Auditing **the entire scope** via an independent generation.
- Partials exist yet **lack integrity or reproducibility proof**.

**Full reruns do not magically fix everything**: if source inputs were lost or references remain wrong, rerunning simply reproduces the broken result. Fix root causes and prepare clean sources before rebuilding.

### 5.3. Middle-Ground Options

It is not strictly binary:

- **Recompute a single corrupted partition** instead of keeping its partial.
- **Replay an offset segment** from a consistent checkpoint.
- **Backfill impacted windows/days** if lineage proves exact unmissed scope.
- **Incremental correction**: retract old contributions and add new ones by business version.
- **Run G2 alongside live G1**, then catch up and switch active publication once consistent.

The prerequisite is proving **exact blast radius**; whenever unprovable, a full rerun is easier to explain and reconcile.

## 6. Crash Windows That Dictate Recovery Behavior

| Crash Point | On Resume | On Full Rerun | Required Safeguards |
|---|---|---|---|
| Before computing partial | Compute missing work | Recompute all parts | Immutable input snapshot |
| After RAM compute, before durable write | Must recompute | Recompute | Never treat RAM as checkpoint |
| After durable partial, before accept | Verify and potentially **reuse** | Recompute in new generation | Partial integrity, content/version |
| After accept, before publish | Keep accepted partials, finish missing | Compute new generation | Single winner per partition |
| After sink commit, before source ACK | May replay events | May re-read events | Sink idempotency/inbox |
| After publish, before setting published flag | Resend conditional publish | Avoid additive double reports | Idempotent CAS/resultVersion |
| When old worker returns post-failover | Block stale writer | G2 holds fresh authority | Epochs/fencing at sink |
| When state/checkpoint TTL expired | Reject incomplete state | Re-read source from reliable cut | Source retention/backfill |
| When both source and references changed | Reject incompatible state | Pin new snapshot/contract | Manifest/reference versions |

**Rule:** "completed" must be defined by **a commit point on the authoritative system**, never by a worker logging `SUCCESS`. If a commit call times out with uncertain status, verify idempotency/status before deciding how to rerun.

## 7. Inputs and Outputs Must Be Pinned Independently of Worker Execution

### 7.1. Manifests Protect Batches from Reading Mutated Data

A run might record:

```yaml
runId: R17
generation: G1
sourceSnapshot: S42
partitions:
  - P0
  - P1
  - P2
schemaVersion: schema-v3
algorithmVersion: revenue-v2
referenceSnapshot: customers-r7
timeBasis: EVENT_TIME
zone: UTC
window: PT5M
```

This is **illustrative lesson structure**, not a required metadata file to create. Real source objects/versions/checksums belong inside manifests.

If P1 ran yesterday and the job resumes today after `/orders/current.csv` changed, **never mix old P1 and new P2** under one snapshot S42 run. Pin source versions, or build a fresh generation with a consistent manifest.

### 7.2. Control *Attempts*, Not Only Partitions

A partition can execute twice due to stragglers or node losses:

```text
P1#1: staged partial X
P1#2: staged partial X, finishes first
Coordinator: accepts exactly ONE winner for P1.
P1#1: arrives later → ignored / checksum-verified, never added twice.
```

If `P1#1` and `P1#2` yield **differing results** under the same manifest and algorithm, raise a conflict for investigation. Never pick "larger revenue", "newer attempt", or "last worker" as business truth.

### 7.3. Generations Protect Outputs from Doubling

If G1 already published:

```text
G1 / revenue = 500000
```

and a full rerun produces G2 also equaling `500000`, current truth **is not**:

```text
500000 + 500000 = 1000000  ← Wrong when G1 and G2 report the same scope.
```

Instead maintain:

```text
report_generations:
  G1 → 500000 (historical)
  G2 → 500000 (historical)

publishedGeneration:
  G2

currentRevenue:
  report_generations[publishedGeneration] = 500000
```

History tables can retain both for audits, while applications query **the active generation**, never summing generations as distinct event sets. With multiple writers, switching from G1 to G2 requires authoritative CAS/transactions/fencing.

## 8. Orchestration Diagram for Both Recovery Paths

```mermaid
flowchart TB
    A["Pipeline fails"] --> B{"Checkpoints and partials<br/>verifiable?"}
    B -->|Yes| C{"Same snapshot, schema,<br/>algorithm, references?"}
    B -->|No| G["Pin available source<br/>for rebuild"]
    C -->|Yes| D["RESUME<br/>skip accepted, reuse staged,<br/>replay uncommitted"]
    C -->|No| G
    D --> E["All partitions done?<br/>Reconciled?"]
    E -->|Not yet| D
    E -->|Yes| P["Conditional publish<br/>generation"]
    G --> H["FULL RERUN<br/>new generation, recompute all"]
    H --> I["Reconcile + catch-up<br/>if CDC/live"]
    I --> P
```

**Both paths require conditional publication.** Resume must never publish an incomplete set of partitions; rerun must never append to an old generation without checking output semantics.

## 9. Java 17: One Failure, One Resume, and One Independent Full Rerun

The Java code below uses **three logical partitions P0, P1, P2** sharing snapshot `S42`. First run:

1. Compute and accept P0.
2. Compute and **stage** P1, then **inject a simulated crash before accept**.
3. P2 has not run.
4. A new coordinator recovers from simulated `DurableRun`: **skips accepted P0, verifies/reuses staged P1, computes only P2**.
5. With all three partitions ready, the pipeline verifies parse/dedup/filter/join/group/aggregate and publishes **G1**.
6. Recompute all partitions from scratch inside a separate `DurableRun` for generation **G2**.
7. Verify **G1 equals G2** over the same snapshot/algorithm, then publish G2. Current revenue stays **500,000 VND**, never summing both generations.

### 9.1. Sample Data Contract

- **12 source rows**, 4 per partition; `eventId` `E02` appears in both P0 and P1 due to producer duplication.
- **1 INVALID** (E04, bad amount), **1 FILTERED** (E03, status CANCELLED), **1 UNMATCHED** (E07, customer absent in snapshot), **1 DUPLICATE** (E02).
- Leaving **8 eligible PAID events**, revenue **500,000 VND**.
- Customer snapshot: `C01 → Bắc`, `C02 → Nam`; never invent a region for `C99`.
- Group by **event time** into UTC tumbling windows `[09:00,09:05)` and `[09:05,09:10)` on 2026-11-01.
- Parse positive whole VND into `BigDecimal`. Each event contributes to at most one group; sample rows are independent payments, **not** revisions of one order.
- Per-partition work only **parses/validates** first; **global dedup** runs after picking one partial per partition since E02 spans partitions.

| Partition | Event | Customer | Status | Amount (VND) | Event time UTC | Decision |
|---|---|---|---|---:|---|---|
| P0 | E01 | C01 | PAID | 100000 | 09:00:10 | Bắc / 09:00 |
| P0 | E02 | C02 | PAID | 80000 | 09:01:20 | Nam / 09:00 |
| P0 | E03 | C01 | CANCELLED | 20000 | 09:02:00 | FILTERED |
| P0 | E04 | C02 | PAID | `"bad"` | 09:04:00 | INVALID |
| P1 | E05 | C01 | PAID | 50000 | 09:03:00 | Bắc / 09:00 |
| P1 | E06 | C02 | PAID | 70000 | 09:06:00 | Nam / 09:05 |
| P1 | E02 | C02 | PAID | 80000 | 09:01:20 | DUPLICATE P0 |
| P1 | E07 | C99 | PAID | 40000 | 09:02:30 | UNMATCHED |
| P2 | E08 | C01 | PAID | 30000 | 09:07:00 | Bắc / 09:05 |
| P2 | E09 | C02 | PAID | 60000 | 09:08:00 | Nam / 09:05 |
| P2 | E10 | C01 | PAID | 20000 | 09:06:30 | Bắc / 09:05 |
| P2 | E11 | C02 | PAID | 90000 | 09:04:40 | Nam / 09:00 |

### 9.2. Standalone Java 17 Program

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.format.DateTimeParseException;
import java.util.*;
import java.util.stream.Collectors;

public class ResumeVsFullRerunDemo {
    enum Status { PAID, CANCELLED }

    record RawEvent(
        String eventId, String customerId,
        String statusText, String amountText, String occurredAt
    ) {}

    record Event(
        String eventId, String customerId, Status status,
        BigDecimal amountVnd, Instant occurredAt
    ) {}

    sealed interface Parsed permits Good, Bad {}
    record Good(Event event) implements Parsed {}
    record Bad(String eventId, String reason) implements Parsed {}

    record Partition(String id, List<RawEvent> rows) {
        Partition {
            rows = List.copyOf(rows);
        }
    }

    record Manifest(
        String snapshot, String algorithm,
        List<Partition> partitions
    ) {
        Manifest {
            partitions = List.copyOf(partitions);
        }
    }

    record Partial(
        String partitionId, String sourceSnapshot,
        String algorithm, String toyFingerprint,
        List<Parsed> rows
    ) {
        Partial {
            rows = List.copyOf(rows);
        }
    }

    record GroupKey(Instant start, String region) {}
    record Totals(long count, BigDecimal revenue) {
        static Totals merge(Totals a, Totals b) {
            return new Totals(
                Math.addExact(a.count(), b.count()),
                a.revenue().add(b.revenue()));
        }
    }

    record Enriched(Event event, String region) {}
    record Report(
        long raw, long valid, long invalid,
        long duplicate, long unique, long filtered,
        long paid, long unmatched, long included,
        Map<GroupKey, Totals> groups
    ) {
        Report {
            groups = Map.copyOf(groups);
        }

        long reportCount() {
            return groups.values().stream()
                .mapToLong(Totals::count).sum();
        }

        BigDecimal revenue() {
            return groups.values().stream()
                .map(Totals::revenue)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
        }
    }

    static String upper(String value) {
        return value == null
            ? "" : value.strip().toUpperCase(Locale.ROOT);
    }

    static Parsed parse(RawEvent raw) {
        if (raw == null) return new Bad("?", "NULL_ROW");

        String id = upper(raw.eventId());
        String customer = upper(raw.customerId());
        String status = upper(raw.statusText());

        if (id.isBlank()) return new Bad("?", "MISSING_EVENT_ID");
        if (customer.isBlank()) {
            return new Bad(id, "MISSING_CUSTOMER");
        }
        if (!status.equals("PAID")
                && !status.equals("CANCELLED")) {
            return new Bad(id, "INVALID_STATUS");
        }
        if (raw.amountText() == null
                || !raw.amountText().strip().matches("[0-9]+")) {
            return new Bad(id, "INVALID_AMOUNT");
        }
        BigDecimal amount = new BigDecimal(
            raw.amountText().strip());
        if (amount.signum() <= 0) {
            return new Bad(id, "INVALID_AMOUNT");
        }

        if (raw.occurredAt() == null) {
            return new Bad(id, "MISSING_TIME");
        }
        try {
            Instant instant = OffsetDateTime.parse(
                raw.occurredAt().strip()).toInstant();

            return new Good(new Event(
                id, customer, Status.valueOf(status),
                amount, instant));
        } catch (DateTimeParseException ex) {
            return new Bad(id, "INVALID_OR_MISSING_OFFSET");
        }
    }

    static String fingerprint(Partition partition) {
        // SIMPLE fingerprint strictly for DEMO.
        // Production must use strong manifest/object versions/checksums
        // and verify actual source bytes.
        return Integer.toHexString(partition.rows().hashCode());
    }

    static Partial prepare(Manifest m, Partition p) {
        List<Parsed> parsed = p.rows().stream()
            .map(ResumeVsFullRerunDemo::parse)
            .toList();
        return new Partial(
            p.id(), m.snapshot(), m.algorithm(),
            fingerprint(p), parsed);
    }

    static boolean matches(
        Manifest m, Partition p, Partial partial
    ) {
        return partial != null
            && partial.partitionId().equals(p.id())
            && partial.sourceSnapshot().equals(m.snapshot())
            && partial.algorithm().equals(m.algorithm())
            && partial.toyFingerprint().equals(fingerprint(p))
            && partial.rows().size() == p.rows().size();
    }

    // Simulates DURABLE storage via an object retained across
    // Coordinator instances. Real systems need DB/object storage.
    static final class DurableRun {
        final String generation;
        final Map<String, Partial> staged = new HashMap<>();
        final Set<String> accepted = new HashSet<>();
        int computed, reused, skipped;

        DurableRun(String generation) {
            this.generation = generation;
        }
    }

    static final class Coordinator {
        final Manifest manifest;
        final DurableRun run;

        Coordinator(Manifest manifest, DurableRun run) {
            this.manifest = manifest;
            this.run = run;
        }

        void stage(Partition partition) {
            Partial old = run.staged.get(partition.id());
            if (old != null) {
                throw new IllegalStateException(
                    "PARTIAL_ALREADY_STAGED " + partition.id());
            }
            Partial result = prepare(manifest, partition);
            run.staged.put(partition.id(), result);
            run.computed++;
            System.out.println(
                "STAGED " + run.generation + " " + partition.id());
        }

        void accept(Partition partition) {
            Partial result = run.staged.get(partition.id());
            if (!matches(manifest, partition, result)) {
                throw new IllegalStateException(
                    "PARTIAL_NOT_TRUSTED " + partition.id());
            }
            if (run.accepted.add(partition.id())) {
                System.out.println(
                    "ACCEPT " + run.generation + " "
                    + partition.id());
            }
        }

        void stageAndAccept(Partition partition) {
            stage(partition);
            accept(partition);
        }

        void resume() {
            for (Partition partition : manifest.partitions()) {
                if (run.accepted.contains(partition.id())) {
                    if (!matches(
                            manifest, partition,
                            run.staged.get(partition.id()))) {
                        throw new IllegalStateException(
                            "ACCEPTED_PARTIAL_MISMATCH");
                    }
                    run.skipped++;
                    System.out.println(
                        "RESUME_SKIP_ACCEPTED "
                        + partition.id());
                    continue;
                }

                Partial previous = run.staged.get(partition.id());
                if (previous == null) {
                    stage(partition);
                } else if (matches(manifest, partition, previous)) {
                    run.reused++;
                    System.out.println(
                        "RESUME_REUSE_STAGED "
                        + partition.id());
                } else {
                    // Never keep or silently reuse mismatched partial.
                    throw new IllegalStateException(
                        "UNTRUSTED_STAGED_PARTIAL");
                }
                accept(partition);
            }
        }

        boolean ready() {
            return manifest.partitions().stream()
                .allMatch(p -> run.accepted.contains(p.id())
                    && matches(
                        manifest, p, run.staged.get(p.id())))
                && run.accepted.size()
                   == manifest.partitions().size();
        }

        List<Parsed> allAcceptedRows() {
            if (!ready()) {
                throw new IllegalStateException(
                    "GENERATION_NOT_READY");
            }
            // Iterate by manifest, not extra staged/attempts;
            // pick exactly 1 partial per logical partition.
            return manifest.partitions().stream()
                .flatMap(p -> run.staged.get(
                    p.id()).rows().stream())
                .toList();
        }
    }

    static Instant windowStart(Instant t) {
        long sec = Math.floorDiv(
            t.getEpochSecond(), 300L) * 300L;
        return Instant.ofEpochSecond(sec);
    }

    static Report buildReport(Coordinator coordinator) {
        List<Parsed> rows = coordinator.allAcceptedRows();

        List<Bad> invalid = rows.stream()
            .filter(r -> r instanceof Bad)
            .map(r -> (Bad) r)
            .toList();

        List<Event> valid = rows.stream()
            .filter(r -> r instanceof Good)
            .map(r -> ((Good) r).event())
            .toList();

        // Dedup MUST run cross-partition after choosing partials.
        Map<String, Event> unique = new LinkedHashMap<>();
        long duplicate = 0L;
        for (Event event : valid) {
            Event old = unique.putIfAbsent(
                event.eventId(), event);
            if (old == null) continue;

            if (!old.equals(event)) {
                throw new IllegalStateException(
                    "EVENT_ID_CONFLICT " + event.eventId());
            }
            duplicate++;
        }

        List<Event> paid = unique.values().stream()
            .filter(e -> e.status() == Status.PAID)
            .toList();

        Map<String, String> regions = Map.of(
            "C01", "Bắc", "C02", "Nam");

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
                e -> new Totals(
                    1L, e.event().amountVnd()),
                Totals::merge
            ));

        Report report = new Report(
            rows.size(), valid.size(), invalid.size(),
            duplicate, unique.size(),
            unique.size() - paid.size(),
            paid.size(), unmatched.size(),
            included.size(), groups);

        if (report.raw() != report.valid() + report.invalid()
                || report.valid() !=
                   report.duplicate() + report.unique()
                || report.unique() !=
                   report.filtered() + report.paid()
                || report.paid() !=
                   report.unmatched() + report.included()
                || report.reportCount() != report.included()
                || report.revenue().compareTo(
                    new BigDecimal("500000")) != 0) {
            throw new AssertionError(
                "RECONCILIATION_FAILED");
        }
        return report;
    }

    static final class PublicationStore {
        final Map<String, Report> history =
            new LinkedHashMap<>();
        String activeGeneration;

        // DEMO: swaps generation pointer in RAM.
        // Production: transaction/CAS + writer epoch/fencing.
        synchronized void publish(
            Coordinator coordinator, Report report
        ) {
            if (!coordinator.ready()) {
                throw new IllegalStateException(
                    "CANNOT_PUBLISH_INCOMPLETE_RUN");
            }
            String gen = coordinator.run.generation;
            Report before = history.putIfAbsent(
                gen, report);
            if (before != null && !before.equals(report)) {
                throw new IllegalStateException(
                    "GENERATION_CONTENT_CONFLICT");
            }
            activeGeneration = gen;
            System.out.printf(
                "PUBLISH %s count=%d revenue=%s%n",
                gen, report.reportCount(),
                report.revenue().toPlainString());
        }

        Report current() {
            return history.get(activeGeneration);
        }

        BigDecimal naiveSumOfAllGenerations() {
            return history.values().stream()
                .map(Report::revenue)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
        }
    }

    static RawEvent row(
        String eventId, String customer,
        String status, String amount, String time
    ) {
        return new RawEvent(
            eventId, customer, status, amount, time);
    }

    public static void main(String[] args) {
        Manifest manifest = new Manifest(
            "S42", "revenue-v2", List.of(
                new Partition("P0", List.of(
                    row("E01", "C01", "PAID", "100000",
                        "2026-11-01T09:00:10Z"),
                    row("E02", "C02", "PAID", "80000",
                        "2026-11-01T09:01:20Z"),
                    row("E03", "C01", "CANCELLED", "20000",
                        "2026-11-01T09:02:00Z"),
                    row("E04", "C02", "PAID", "bad",
                        "2026-11-01T09:04:00Z")
                )),
                new Partition("P1", List.of(
                    row("E05", "C01", "PAID", "50000",
                        "2026-11-01T09:03:00Z"),
                    row("E06", "C02", "PAID", "70000",
                        "2026-11-01T09:06:00Z"),
                    row("E02", "C02", "PAID", "80000",
                        "2026-11-01T09:01:20Z"),
                    row("E07", "C99", "PAID", "40000",
                        "2026-11-01T09:02:30Z")
                )),
                new Partition("P2", List.of(
                    row("E08", "C01", "PAID", "30000",
                        "2026-11-01T09:07:00Z"),
                    row("E09", "C02", "PAID", "60000",
                        "2026-11-01T09:08:00Z"),
                    row("E10", "C01", "PAID", "20000",
                        "2026-11-01T09:06:30Z"),
                    row("E11", "C02", "PAID", "90000",
                        "2026-11-01T09:04:40Z")
                ))
            )
        );

        PublicationStore published = new PublicationStore();

        // 1. Run G1: P0 accepted, P1 staged, simulate crash.
        DurableRun durableG1 = new DurableRun("G1");
        Coordinator initial = new Coordinator(
            manifest, durableG1);
        initial.stageAndAccept(
            manifest.partitions().get(0));
        initial.stage(
            manifest.partitions().get(1));

        System.out.printf(
            "CRASH G1 computed=%d staged=%d accepted=%d%n",
            durableG1.computed,
            durableG1.staged.size(),
            durableG1.accepted.size());

        // 2. NEW Coordinator reuses G1's DURABLE STATE.
        Coordinator recovered = new Coordinator(
            manifest, durableG1);
        recovered.resume();

        System.out.printf(
            "G1_RESUMED computed=%d reused=%d skipped=%d "
            + "staged=%d accepted=%d ready=%s%n",
            durableG1.computed, durableG1.reused,
            durableG1.skipped, durableG1.staged.size(),
            durableG1.accepted.size(), recovered.ready());

        Report g1 = buildReport(recovered);
        published.publish(recovered, g1);

        // 3. Full rerun: generation G2 has isolated state.
        DurableRun durableG2 = new DurableRun("G2");
        Coordinator rebuild = new Coordinator(
            manifest, durableG2);
        for (Partition p : manifest.partitions()) {
            rebuild.stageAndAccept(p);
        }

        System.out.printf(
            "G2_FULL_RERUN computed=%d reused=%d skipped=%d "
            + "accepted=%d ready=%s%n",
            durableG2.computed, durableG2.reused,
            durableG2.skipped,
            durableG2.accepted.size(), rebuild.ready());

        Report g2 = buildReport(rebuild);
        boolean equal = g1.equals(g2);
        System.out.println("G1_EQUALS_G2=" + equal);
        if (!equal) {
            throw new AssertionError(
                "RESUME_AND_RERUN_DIFFER");
        }

        published.publish(rebuild, g2);

        Report current = published.current();
        System.out.printf(
            "report raw=%d valid=%d invalid=%d "
            + "duplicate=%d unique=%d filtered=%d "
            + "paid=%d unmatched=%d included=%d groups=%d%n",
            current.raw(), current.valid(), current.invalid(),
            current.duplicate(), current.unique(),
            current.filtered(), current.paid(),
            current.unmatched(), current.included(),
            current.groups().size());

        current.groups().entrySet().stream()
            .sorted(Comparator
                .comparing(
                    (Map.Entry<GroupKey, Totals> e) ->
                        e.getKey().start())
                .thenComparing(e -> e.getKey().region()))
            .forEach(e -> System.out.printf(
                "%s | %s | count=%d | revenue=%s%n",
                e.getKey().start(), e.getKey().region(),
                e.getValue().count(),
                e.getValue().revenue().toPlainString()));

        System.out.printf(
            "ACTIVE %s count=%d revenue=%s "
            + "storedGenerations=%d naiveHistorySum=%s%n",
            published.activeGeneration,
            current.reportCount(),
            current.revenue().toPlainString(),
            published.history.size(),
            published.naiveSumOfAllGenerations()
                .toPlainString());
    }
}
```

### 9.3. Expected Output

```text
STAGED G1 P0
ACCEPT G1 P0
STAGED G1 P1
CRASH G1 computed=2 staged=2 accepted=1
RESUME_SKIP_ACCEPTED P0
RESUME_REUSE_STAGED P1
ACCEPT G1 P1
STAGED G1 P2
ACCEPT G1 P2
G1_RESUMED computed=3 reused=1 skipped=1 staged=3 accepted=3 ready=true
PUBLISH G1 count=8 revenue=500000
STAGED G2 P0
ACCEPT G2 P0
STAGED G2 P1
ACCEPT G2 P1
STAGED G2 P2
ACCEPT G2 P2
G2_FULL_RERUN computed=3 reused=0 skipped=0 accepted=3 ready=true
G1_EQUALS_G2=true
PUBLISH G2 count=8 revenue=500000
report raw=12 valid=11 invalid=1 duplicate=1 unique=10 filtered=1 paid=9 unmatched=1 included=8 groups=4
2026-11-01T09:00:00Z | Bắc | count=2 | revenue=150000
2026-11-01T09:00:00Z | Nam | count=2 | revenue=170000
2026-11-01T09:05:00Z | Bắc | count=2 | revenue=50000
2026-11-01T09:05:00Z | Nam | count=2 | revenue=130000
ACTIVE G2 count=8 revenue=500000 storedGenerations=2 naiveHistorySum=1000000
```

### 9.4. Explaining the Two Recovery Paths

**G1 RESUME:**

- P0 was **ACCEPTED** and still matches manifest → skip re-parsing P0 (`skipped=1`).
- P1 was **STAGED** yet unaccepted → verify snapshot, algorithm, illustrative fingerprint, and row count; reuse partial (`reused=1`).
- P2 was unstaged → compute P2 once.
- Total partial computations in G1 = `3`, not `5`; resuming needed **only one extra computation** post-failure.
- G1 publishes only once `accepted=3` equals all mandatory logical partitions.

**G2 FULL RERUN:**

- Uses a **fresh** `DurableRun`; computes P0, P1, P2 **from scratch**.
- Same snapshot and contract so `Report.equals` matches G1.
- G2 publishes replacing G1 as the **current report**; G1 stays in history for auditing.
- Summing `SUM(revenue)` across both generations yields `1,000,000 VND`, which is **wrong** because the exact same eight events live in two replacement reports rather than 16 distinct transactions.

### 9.5. Multi-Level Reconciliation

```text
Input scope S42:
  P0 = 4 raw records
  P1 = 4 raw records
  P2 = 4 raw records
  raw = 12

Classification:
  raw = valid + invalid
      = 11 + 1

  valid = duplicate + unique
        = 1 + 10

  unique = filtered + paid
         = 1 + 9

  paid = unmatched + included
       = 1 + 8

Window/group:
  [09:00,09:05) Bắc:
    E01 100000 + E05 50000 = 150000
  [09:00,09:05) Nam:
    E02 80000 + E11 90000 = 170000
  [09:05,09:10) Bắc:
    E08 30000 + E10 20000 = 50000
  [09:05,09:10) Nam:
    E06 70000 + E09 60000 = 130000

  reportCount = 2 + 2 + 2 + 2 = 8
  reportRevenue = 150000 + 170000 + 50000 + 130000
                = 500000 VND

Recovery:
  G1 accepted partitions = 3 / 3
  G1 partial computations = 3
  G1 partial reused after crash = 1
  G1 accepted partial skipped after crash = 1
  G2 partial computations = 3 / 3
  G1 report == G2 report

Publication:
  history = {G1, G2}
  publishedGeneration = G2
  CURRENT revenue = 500000
  naive SUM(history.revenue) = 1000000  ← NOT revenue
```

Reconcile **every groupKey and count**, not just global totals. Two reports can share `500000` while assigning wrong regions or windows if event-time rules or join snapshots shifted.

### 9.6. Program Limitations

- `DurableRun` is an **in-RAM Java object retained** between two Coordinators; **not durable across JVM shutdown**. It models "if the system persisted checkpoints" to teach logic.
- `fingerprint` uses `List.hashCode()` purely to illustrate data checks. It **is not a cryptographic checksum**; production needs trustworthy object versions/ETags, strong checksums, and raw-byte checks.
- `staged`/`accepted` are in-process `HashMap`/`HashSet`; real concurrency and failover need transactional metadata, CAS, fencing epochs, and object/DB storage.
- The program intentionally stops **after staging P1** without corrupting partial files. Half-written or unflushed/uncommitted files are unsafe to reuse.
- No real source broker, checkpoint engine, HTTP, network, disk I/O, thread pools, concurrent retries, or performance benchmarks.
- `PAID` events are independent transactions. If the source emits multiple `orderId` updates, apply business versions/CDC/retractions rather than simple `eventId` dedup.
- Global dedup runs centrally after gathering all partials. Large systems may need to **shuffle by eventId** prior to aggregation to avoid holding all events in coordinator memory.
- Reporting uses **UTC event-time tumbling windows** without watermarks, late-event corrections, state TTLs, or open-window handling.
- `PublicationStore` swaps a pointer in RAM; production must use **atomic publish/CAS** so old backfill jobs cannot overwrite newer live generations.
- No live compile/run verification occurred in STEP 4; automated testing and domain QA belong to downstream verification phases.

## 10. Resuming Properly in Partitioned Batch

### 10.1. Initialize Runs and Pin Scope

A batch should persist:

```text
runId = R17
generation = G1
manifest = S42
referenceSnapshot = R7
algorithm = revenue-v2
expectedPartitions = {P0,P1,P2}
```

Create **one durable work record** per logical partition. Never derive expected partition count from thread counts or attempt counts.

### 10.2. Workers Stage Partials

A worker might produce:

```text
staging/G1/P1/attempt-2/partial-object
metadata:
  sourceVersion=S42
  sourceRange=P1
  algorithm=revenue-v2
  inputRowCount=4
  rejectCount=...
  payloadChecksum=...
  workerEpoch=12
```

Staging should use commit markers or proper atomic object writes. If a multipart upload aborts mid-way, file existence alone proves nothing about completeness.

### 10.3. Coordinator Selects the Winner

Before accepting P1:

- Verify source version and P1 range.
- Verify checksum/length/schema/counters.
- Verify attempt authority and matching algorithm.
- Use transactions/unique keys on `(runId,manifest,partition)` to accept **one winner**.
- If a second attempt finishes later, never add its partial a second time.

In a resuming run, **P0 accepted + P1 accepted + P2 accepted = READY**. Never publish a 2/3-partition report unless explicitly designed and labeled as **PARTIAL**.

### 10.4. Never Confuse Resume with "Skipping Errors"

If P1 fails due to **data errors**, marking P1 completed just to avoid rerunning is wrong. Resuming must handle broken rows per policy: durable quarantine/rejection, data repair with a new generation, or halting the run. Never use `try/catch { continue; }` to disguise real failures as "saved progress".

## 11. Resuming in Streaming: Checkpoints and Offsets Must Align

Streaming receives continuous data without a fixed "start of file". Resuming typically entails:

1. Restoring the committed checkpoint **of the exact job/contract**.
2. Restoring keyed state, dedup state, timers, watermarks, and source positions per protocol.
3. Replaying events after the checkpoint as needed.
4. Preventing duplicate replay outputs via transactions/idempotency/changelogs.
5. Tracking lag until caught up with live sources.

### 11.1. Mismatched State/Offset Pairs Lose or Duplicate Data

Suppose E01 was already added to `sum` before a crash:

| Restored State | Restored Offset | Risk |
|---|---|---|
| State includes E01 | Offset sits before E01 | Replay **double-counts** if lacking dedup |
| State lacks E01 | Offset sits past E01 | **Drops contribution** |
| State and offset aligned | From same committed checkpoint | Sound basis for engine-guaranteed recovery |

"Having a checkpoint" still falls short if the sink is outside checkpoint coverage. An external HTTP call may have committed despite checkpoint rollback; require idempotency keys/outboxes/reconciliation.

### 11.2. Contiguous Per-Partition Offset Commits

If offsets process concurrently:

```text
offset 10: COMPLETED
offset 11: IN_PROGRESS
offset 12: COMPLETED
offset 13: COMPLETED
```

never commit `14` as next position while 11 lacks a durable outcome. Hold `completedAhead={12,13}` and advance the cursor strictly across the contiguous prefix starting from the first unfinished offset.

How parallelism within a partition and offset commits work depends on the broker/consumer group. Never apply "highest offset = safest".

### 11.3. Late Events Do Not Become New Events on Resume

A record with `eventTime=09:02` replayed at processing time `11:00` still belongs to event-time window `[09:00,09:05)`. Whether it is accepted depends on watermarks/allowed lateness and state TTL—**not** on current processing time.

When a published window receives late updates, outputs may need **upserts/retractions keyed by `resultVersion`**. Never sum `PRELIMINARY/ON_TIME/CORRECTION` emissions as separate transactions.

## 12. Historical Full Reruns May Need CDC Catch-Up

In systems combining historical batches and live streams, a full rerun can follow:

```text
G1 live currently published
          |
          |--- snapshot S42 at source position H
          |
G2 rebuilds all history up to H
G2 replays/catches up CDC after H
G2 reconciles source and outputs
CAS publishedGeneration G1 → G2
```

If G2 reads only snapshot S42 and publishes while G1 already ingested newer data, the new report **rewinds**. You need a **consistent cut H** bridging the snapshot and change log; arbitrary app-clock timestamps cannot substitute for source log positions.

### 12.1. Pick Non-Overlapping, Gap-Free Replay Ranges

Suppose the snapshot includes every change **up to and including H**. CDC must start **strictly after H** per source semantics, or if overlaps occur, enforce dedup/version policies to prevent double-counting.

A CDC pipeline must handle:

- Inserts, updates, deletes, and tombstones.
- Per-entity business versions/sequences.
- Cross-partition event ordering differences.
- Reference snapshots / temporal joins at effective times.
- Retracting old contributions when entity amount, region, or window changes.
- Ensuring replay log retention lasts throughout the rebuild.

### 12.2. Never Publish an Uncaught-Up Rebuild

Example:

```text
G1 LIVE source position = 4000
G2 rebuilt snapshot up to H=3000
G2 caught up to 3500

→ G2 has not caught up to target publish mark.
→ Do not switch publication pointer to G2.
```

Actual cutover criteria vary by system—possibly needing brief synchronization, dual-write/catch-up, or merge rules; never compare a single offset when sources span **multiple partitions**.

## 13. Recovery Strategy Affects Join and Aggregate Correctness

### 13.1. Versioned Reference Joins

If G1 used customer table version `REF7`, resuming with `REF8` without recomputing old partials creates inconsistent reports:

```text
P0 joined C01 → Bắc under REF7.
P2 newly joins C01 → Nam under REF8.
```

`SUM` still executes, yet the same customer splits across two semantics within one generation.

Historical reports often need event-time temporal/as-of joins over validity intervals `[validFrom,validTo)`. If historical joins hit overlapping validity intervals, one event duplicates into two rows and doubles revenue.

### 13.2. Cross-Partition Deduplication

Selecting one partial per partition **does not automatically eliminate duplicate events** appearing across partitions. The demo has E02 in both P0 and P1. Summing local partials blindly adds E02 twice, inflating revenue by `80000` to `580000`.

Dedup by `(sourceSystem,eventId)` or business contract across the full scope prior to aggregation. In distributed pipelines, shuffle by `eventId` or enforce state stores/unique constraints.

### 13.3. Aggregations Need Sufficient Partial State

`SUM` and `COUNT` merge via exact addition within valid ranges. However, `AVG` must combine `(sum,count)` pairs, and weighted averages must combine `(weightedSum,weightSum)`. Never store rounded partial averages and average the averages after resuming.

Exact `COUNT DISTINCT` cannot sum local distinct counts if an ID spans partitions; merge sets or use compatible approximate sketches with documented error bounds.

### 13.4. Updates/Deletes After Reports Hold State

If the source emits snapshot `O101/v1=100000` and later `O101/v2=120000`, reruns must pick state per version and KPI. Never sum both into `220000`. For current-state KPIs:

\[
\mathrm{sumNew}=
\mathrm{sumOld}
-\mathrm{oldContribution}
+\mathrm{newContribution}.
\]

If region or time window changed, retract from **the old key** and add to **the new key**. In event ledgers, payments and refunds may be separate entries rather than collapsing by `distinct(orderId)`.

### 13.5. Changing Timezones or Window Rules Usually Demands Recomputation

If daily state stored UTC dates and a new report wants `Asia/Ho_Chi_Minh`, you cannot simply rename dates on UTC-aggregated totals because detailed timestamps were lost. Replay raw events or retain finer-grained partials.

Likewise, switching from event-time to processing-time aggregation alters **key semantics**, not just formatting.

## 14. Outputs: Idempotency, Upserts, and Atomic Publication

### 14.1. Preventing Duplicate Contributions

A sink executing:

```text
UPDATE region_revenue
SET sum_vnd = sum_vnd + 100000
WHERE region = 'Bắc';
```

adds twice when retried after a DB commit whose ACK was lost. To protect it, require:

- A `mutationId` stable across attempts.
- A unique constraint on the mutation **at the sink**.
- **Recording `mutationId` and updating aggregates in one transaction**.
- Conflict rules when the same `mutationId` arrives with differing payloads.
- Idempotency retention covering all replays/backfills.

**Never use `attemptId` as `mutationId`** if two attempts execute the same logical event: attempt IDs differ, tricking the sink into treating them as separate mutations.

### 14.2. Snapshot Upserts Differ from Delta Writes

Two distinct output contracts:

| Output | Meaning | Read/Write Semantics |
|---|---|---|
| `(groupKey,revenue=500000,version=2)` | Current metric snapshot | **Replaces** older version |
| `(mutationId,delta=+100000)` | Change applied once | Idempotent delta/ledger |
| `(generation=G2,fullReport=...)` | Scope-wide recomputation | Publishes new generation, never added onto G1 |

Never mix snapshots, deltas, and generations as interchangeable transactions. When receiving window corrections, readers must select the highest valid `resultVersion` per key or apply changelogs/retractions per protocol.

### 14.3. Conditional Publication

Simplified SQL idea:

```sql
-- Build and reconcile each generation in staging first.
-- Flip pointer only while active generation is still G1.
UPDATE published_report
SET active_generation = 'G2'
WHERE report_id = 'paid-revenue'
  AND active_generation = 'G1';
```

Production additionally requires transactions/locks, READY checks, manifests/versions/hashes, writer epochs, and affected-row checks. Never let an old worker overwrite `active_generation='G1'` after cutover. The SQL above illustrates CAS principles, not a complete publication protocol.

## 15. Throttling and Costs of Both Strategies

### 15.1. Resume Cuts Recomputation at the Cost of Checkpointing

Checkpointing adds:

- I/O writing states/partials and metadata.
- Storage capacity, version retention, and TTL management.
- Checksum verification, state restoration, or post-checkpoint replay latency.
- Coordination across workers and sinks.
- Barrier tail latency waiting on slow tasks for consistency.

Too-frequent checkpoints reduce throughput; too-sparse checkpoints inflate replay duration. Tune intervals using **checkpoint cost, recovery cost, SLAs, and source retention**.

### 15.2. Full Reruns Consume Heavy Resources and Impact Live Traffic

Rebuilding historical periods can:

- Re-read terabytes from object storage.
- Trigger large shuffle/join fan-outs consuming CPU and network.
- Contend for DB connections and transactions with live jobs.
- Emit flood of outbox mutations unless isolated by generation.
- Extend required source log retention for catch-up.
- Spike watermark lag or consumer backlog on shared clusters.

Enforce rate limits, concurrency/bulkheads, workload prioritization, and capacity planning. Never let a backfill starve live traffic out of SLA.

### 15.3. Simple Cost Estimate

Suppose a batch has 100 equal partitions, with 90 accepted and trustworthy checkpoints:

```text
Resume:
  reprocesses 10 partitions
  + verify/restore/merge overhead.

Full rerun:
  recomputes 100 partitions
  + builds/publishes new generation.
```

Do not blindly assume resume is always 10x faster: under skew, those 10 partitions might hold most bytes; restoring state can be slow; or full reruns parallelize better. Measure **bytes, CPU, I/O, wall-clock time, lag, and correctness** rather than counting partitions.

### 15.4. Backpressure When the Sink Slows Down

If a source emits `5000 events/s` while the sink sustains `3000 events/s` for ten minutes, idealized backlog grows by:

\[
(5000-3000)\times600=1{,}200{,}000\ \text{events}.
\]

Resume must track which offsets/positions remain pending and replayable within retention. Full reruns can bog down a slow sink further unless throttled. Never "clear" backlogs by **ACKing before state/outputs persist durably**; that loses events.

## 16. Incident Decision Procedure

A runbook can walk sequentially through:

1. **Blast radius:** one call, one partition, one stage, one worker, one checkpoint, or the entire generation?
2. **Input accessibility:** are manifests, object versions, and source logs still within retention?
3. **State durability:** which partials are accepted, staged, uncommitted, or corrupted?
4. **Output commit status:** could the sink have committed despite caller timeouts?
5. **Version consistency:** schemas, algorithms, references, windows, timeBasis, dedup rules?
6. **Can resume prove zero drops/duplicates?** Are state and source positions aligned, and is the sink idempotent?
7. **If not, what is the smallest provable rebuild scope?** One partition, one window, one period, or full dataset?
8. **Can a new generation build cleanly in isolation?** Staging, CDC catch-up, reconciliation, atomic cutover?
9. **Are resources sufficient?** Backpressure, retry budgets, source/sink quotas, retention?
10. **Completion criteria:** full scope, source counts, rejections, inclusions, group totals, snapshot/version, and publication status?

Choosing "resume" solely because **a checkpoint folder exists** without verifying consistency is reckless. Choosing "full rerun" just because a job hit a transient I/O error is wasteful.

## 17. Metrics and Logs Distinguishing Resume from Rerun

### 17.1. Progress/Work Metrics

| Metric | Question Answered |
|---|---|
| `logical_partitions_expected` | How many total mandatory partitions exist? |
| `logical_partitions_accepted` | How many partitions have committed winners? |
| `partial_staged_unaccepted_count` | How many partials are verifiable for resume? |
| `partial_recomputed_total` | How many partials recomputed after failures? |
| `partial_reused_total` | How many partials were reused post-verification? |
| `checkpoint_last_completed_at` | When did the last checkpoint commit? |
| `checkpoint_restore_duration_ms` | How long did state restoration take? |
| `checkpoint_inconsistent_total` | How often were mismatched states/checkpoints rejected? |
| `source_position_next{partition}` | Which source gaps or lag exist? |
| `source_replay_records_total` | How many events were re-read? |
| `attempts_started_total` | How many retry/speculative attempts ran? |
| `stale_attempt_fenced_total` | Are old writers still trying to write? |
| `output_generation_ready` | Is the generation eligible to publish? |
| `published_generation` | Which report generation is currently live? |
| `output_commit_unknown_total` | How many sink writes have uncertain outcomes? |
| `reconciliation_failed_total` | Did any equations or groups mismatch? |

Never use `eventId` or `attemptId` as unbounded-cardinality metric labels; keep them in access-controlled, retention-governed logs/traces.

### 17.2. Data Metrics

- `raw_rows`, `valid_rows`, `invalid_rows`, `duplicate_rows`.
- `filtered_rows`, `unmatched_rows`, `included_rows`.
- `report_count` and `report_revenue` per group/window.
- `join_fanout_rows` or unmatched reference rates.
- `late_accepted_rows` and `too_late_rows` per event-time policy.
- `state_entries`, `state_bytes`, `checkpoint_bytes`.
- `consumer_lag`, `watermark_lag`, `retry_queue_age`.
- `sink_idempotency_conflicts`, `outbox_pending_count`, and correction/version counts.

Always reconcile **per groupKey**, especially groups with matching amounts that might mask inverted errors: global totals alone miss partition or window errors.

### 17.3. Minimum Metadata per Generation

```json
{
  "runId": "R17",
  "generation": "G2",
  "sourceSnapshot": "S42",
  "sourcePositionHighWatermark": "authoritative source position",
  "schemaVersion": "schema-v3",
  "algorithmVersion": "revenue-v2",
  "referenceSnapshot": "customers-r7",
  "timeBasis": "EVENT_TIME",
  "zone": "UTC",
  "expectedPartitions": 3,
  "acceptedPartitions": 3,
  "reconciliationStatus": "PASS",
  "publicationState": "PUBLISHED"
}
```

`sourcePositionHighWatermark` here is a **placeholder describing what to fill**, not a real checkpoint; multi-partition sources must record per-partition positions rather than collapsing to one global scalar.

## 18. Recovery and Reconciliation Tests

| Test Case | Test Action | Expected Outcome |
|---|---|---|
| Crash before saving partial | Halt after RAM calculation | Resume recomputes part, never treats as staged |
| Crash after durable write, before accept | Halt after partial upload/commit | Verify then reuse or reject corrupt partial |
| Crash after accept, before publish | Halt coordinator | Resume retains accepted, never double-counts |
| Partial mismatch | Change snapshot/algorithm/checksum | Never silently reused |
| Source path bytes mutated | Same filename, modified content | Manifest/object version catches mismatch |
| Speculative duplicate attempt | Run P1 twice | Single winner per partition |
| Cross-partition duplicate event | E02 in both P0 and P1 | Global dedup prior to aggregation |
| Sink commit lost ACK | Inject post-commit network timeout | Retrying mutation does not double-count |
| Full rerun same snapshot | Build G2 from S42 | G1 and G2 match on all keys/counts/sums |
| Publish G2 | CAS/transaction swaps generation | Readers see G2, never `G1+G2` |
| G2 lags behind live | Delay CDC catch-up | Blocks publish until caught up |
| Reference snapshot changes | Mutate customer region in reference | Rejects incompatible old partials |
| Algorithm changes | Redefine KPI semantics | Fresh generation/contract and rebuild |
| Timezone/window changes | Switch UTC to local date | Recomputes from detailed event times |
| Event update/cancel | Mutate prior record | Retracts old contribution, applies new cleanly |
| Checkpoint/offset skew | Restore only one side | Detects mismatch / recovers consistently |
| Kafka/queue reordering | Higher offset finishes before lower | Never commits past gaps |
| Stalled watermark | One source partition idle | Never mistakes worker clock for event-time completeness |
| Source log past retention | Replay missing offset | Reports BLOCKED or rebuilds from alternate source |
| Retry storm / backpressure | Prolonged sink 503 | Bounded retries, stays within quotas |
| Incomplete generation | Only 2/3 partitions accepted | Blocks complete-status publication |
| Coordinator failover | Old writer sends post-fence | Sink rejects stale epoch |
| Audit dashboard | History contains G1, G2 | Selects active generation, never sums history |

### 18.1. Invariants to Verify

```text
sourceRows = valid + invalid
valid = duplicate + unique
unique = filtered + paid
paid = unmatched + included
SUM(report.count) = included
SUM(report.amount) = SUM(included.amount)

requiredPartitions = acceptedPartitions + missingPartitions

If generation is READY:
  missingPartitions = 0

One logical partition in one run:
  acceptedWinnerCount = 1

Given identical input/algorithm/reference/schema/window:
  REPORT(resume) == REPORT(full_rerun)

When G2 replaces G1 over the same scope:
  CURRENT = REPORT(G2)
  NOT REPORT(G1) + REPORT(G2)
```

These classification formulas assume mutually exclusive branches in the demo. For sliding windows, 1:N joins, weighted metrics, or negative-entry ledgers, adjust invariants to **the true grain**.

### 18.2. Verify Source Coverage, Not Just Revenue

A report could accidentally drop E01 worth `100000` while double-counting an E11 of equal value and still look "right" globally. Verify:

- List of mandatory partitions/source ranges.
- Source record counts and checksums (or log positions).
- Per-partition valid/invalid/duplicate/conflict counts.
- Set of contributing `eventId`s and lineage, using appropriate fingerprints/checksums.
- Counts/sums per `(window,region)`.
- Consistency of reference versions and business state.
- Sink/DB persisted outputs, not merely RAM states.

**Source → state → output reconciliation** is what supports declaring recovery successful.

## 19. Common Mistakes

1. **"Resume means starting after the last line read."** Read does not guarantee durable state/output.
2. **"If a partial file exists, it is safe to use."** May be half-written, fail checksums, or belong to another snapshot.
3. **"Saving just the offset is enough."** State, sinks, ownership, and contracts must align.
4. **"Computing a partition removes the need for attempt winners."** Two attempts can race on the same partition.
5. **"Resume can adopt a new reference version while reusing old partials."** Mixes semantics.
6. **"Full rerun means adding all recomputed rows into the old result table."** Doubles revenue.
7. **"A generation finishing later is always fresher than live data."** Backfills may process older snapshots.
8. **"After changing algorithms, just resume from old checkpoints."** State can be incompatible.
9. **"Same input filename implies identical content."** Rely on trustworthy versions/checksums.
10. **"Lost ACK means the sink didn't commit."** Side effects may have persisted.
11. **"Retrying with a fresh UUID every time is idempotent."** Sink fails to recognize the prior mutation.
12. **"ACKing the highest offset is enough."** Skips unfinished lower offsets.
13. **"When source retention expires, just resume anyway."** Replay data may already be gone.
14. **"One partial per partition guarantees global deduplication."** `eventId` can duplicate across partitions.
15. **"SUM is associative so any partial merges safely."** Partials may mix grains or duplicate counts.
16. **"Identical global revenue proves identical outputs."** Dates, regions, or versions may be wrong.
17. **"Engine checkpoints make external HTTP calls automatically exactly-once."** External side effects need their own idempotency.
18. **"Watermarks can just use server wall clock."** Event-time progress differs from processing time.
19. **"Drop late records to recover faster."** Loses valid business data; use side outputs/corrections.
20. **"Keep raising retry limits on errors."** Causes retry storms and breaches source retention.
21. **"Published reports cannot be revised."** Require new generations or business adjustments.
22. **"Cancelling an old worker stops its writes."** Cancellation does not replace sink fencing.
23. **"Full reruns are faster to reason about so they're always safe."** Without pinned snapshots and atomic publication, they still break.
24. **"Only inspect the current report after a crash."** Verify sources, intermediates, generations, and pending side effects.

## 20. Practice Exercises

1. Compare **retry**, **replay**, **resume**, **full rerun**, and **incremental correction** across source/state/output scopes.
2. A batch has 100 partitions, 90 accepted. Which conditions allow computing only the remaining 10?
3. P1 wrote a partial yet crashed before accept. Which metadata and constraints must verify before reuse?
4. Why does a checkpoint storing only `lastProcessedOffset` fail to prove sink writes executed exactly once?
5. A client timed out after DB commit yet before source ACK. Why might resume see the record again, and what prevents double-counting?
6. In the Java code, why does G1 report `computed=3` despite failing after P1 and restarting the coordinator?
7. Why does `reused=1` not mean "skip verifying P1"? What happens if fingerprints or contracts mismatch?
8. P0 is accepted, P1 is staged, P2 is unprocessed: how does resume handle each partition?
9. Explain the difference between `accepted=3` and `published=G1`. When is a job READY yet not VISIBLE?
10. Given the 12 source rows, compute `valid,invalid,duplicate,filtered,unmatched,included` for the example.
11. Compute G1's four revenue groups and prove they sum to `500000 VND`.
12. Without global dedup of E02, what wrong revenue total results? Why is picking one winner per partition insufficient?
13. G1 and G2 both hold `500000` revenue, yet a dashboard `SUM`ing history reports `1000000`. Design the proper current-view query.
14. If `customerSnapshot` changes between G1 and G2, why might `Report.equals` return false, and is that necessarily a bug?
15. If G2 runs a bug-fixed algorithm, why mint a new `contractVersion`/generation instead of claiming G2 equals G1?
16. While G2 reads snapshot up to H and live G1 reached H+100, how does G2 catch up prior to cutover?
17. A Kafka consumer finished offsets 10, 12, 13 while 11 remains unfinished. Which offset may commit and why?
18. A stateful operator restores state containing E01 yet replays an offset before E01. What idempotency/checkpoint prevents double-counting?
19. Why can `Instant.now()` in a business filter cause the same snapshot to yield different outputs on a full rerun?
20. If KPI grouping switches from UTC to `Asia/Ho_Chi_Minh`, can you simply relabel dates on UTC-aggregated state?
21. A late event belongs to a closed window whose state was deleted. Propose a backfill/correction generation with output versioning.
22. An old worker attempts to publish G1 after G2 became active. Where must CAS/fencing checks run?
23. Name at least ten metrics separating progress, checkpoints, data states, backlogs, and publication.
24. Design failure-injection tests for four points: before stage, after stage before accept, after accept before publish, and after publish before ACK.
25. Propose a resume vs. full rerun decision policy when source logs expired retention, checkpoints corrupted, or algorithms changed.
26. If a partition has a join hot key exploding row counts, why won't resuming fix the skew? Would redesigning grain or repartitioning help?
27. If the source emits snapshots `O101/v1` and `O101/v2`, why is `eventId` dedup insufficient without business versioning/retractions?
28. Running a rebuild alongside live jobs spikes consumer lag. How should rate limits, bulkheads, and priorities be applied?
29. Build a reconciliation table covering `sourceRows,invalid,duplicate,unique,filtered,unmatched,included,groupCount,revenue,publishedGeneration` for both G1 and G2.
30. Design a transparent recovery runbook with explicit **GO/NO-GO** criteria before publishing outputs: which evidence is required?

**Key takeaway:** **Resuming work** means recovering from **a committed, verified point**, reusing contract-compatible partials/state and processing only unfinished work. **Full reruns** mean building **a separate generation** from a pinned source scope, recomputing, and switching via a safe versioned publication step. Either can be right or wrong depending on **manifests/source positions, schemas, references, state, dedup, idempotency, checkpoints, watermarks, and sink commits**. In **DATA_PROCESSING**, report completion only once **the entire mandatory scope is covered, per-group outputs reconcile, side effects are non-duplicated, and the active generation publishes consistently**.
