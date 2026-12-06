# Managing Schedules, Overlapping Runs, and Late Data

## 1. Running on Time Does Not Guarantee Correct Output

In the **DATA_PROCESSING** module, pipelines typically read data, normalize, filter, transform, join, group, and aggregate using Java Collections, the Stream API, or a batch/distributed engine. When operating batch jobs, beyond compute logic you must design **when jobs trigger**, **what happens if the previous run has not finished**, and **whether data arriving past expected deadlines enters the result**.

Suppose a regional revenue report is scheduled at **00:30 daily** for the previous day in timezone `Asia/Ho_Chi_Minh`. On November 30, 2026, the job begins computing November 29:

- At **00:30**, November 29 order data may not all have arrived yet.
- At **01:15**, an order created at **23:55 on Nov 29** finally reaches the analytics source.
- At **02:00**, the previous run is still incomplete due to a slow target store.
- At **03:15**, another Nov 29 record arrives late.
- If the job reruns after failure or receives a duplicate scheduler trigger, two workers might overwrite the same report table concurrently.

Merely setting cron to `30 0 * * *` solves none of these cases. Your design must explicitly answer:

1. Which timezone governs the **schedule**, and how does it relate to the business date?
2. Each trigger maps to which **logical run** and **input snapshot/source cut**?
3. If an earlier run is still active, does the scheduler **skip, queue, wait, or run in parallel**, and under what conditions?
4. If the scheduler was down during trigger time, does it **catch up**?
5. Data whose `eventTime` belongs to an old period yet `ingestionTime` lands after the cut is handled via **grace periods, revisions, or backfills**?
6. If two attempts execute concurrently, who holds authority to **commit/publish** results and how are old results stopped from overwriting newer ones?

The goal of this lesson is designing an **operational and correctness contract** for batch schedules, not just cron syntax.

## 2. Four Concepts to Separate

| Concept | Question Answered | Example |
| --- | --- | --- |
| **Schedule/trigger** | When to attempt starting work? | 00:30 daily in Vietnam timezone |
| **Business interval** | Which business period is computed? | `[Nov 29 00:00, Nov 30 00:00)` Vietnam time |
| **Logical run and attempt** | Which logical job, and how many tries? | `daily-sales/2026-11-29/cut-A`; attempts 1 and 2 |
| **Input snapshot/source cut** | Which dataset was frozen for execution? | Snapshot of events observed up to `Nov 30 00:30` |

**Schedule time is not event time.** A job starting on Nov 30 can report on Nov 29. **Trigger time is not automatically the input cut either**, unless the contract picks that timestamp and the source genuinely supports an aligned consistent snapshot.

**Logical run differs from attempt:** a technical retry using the same snapshot and rule version can be a new attempt of the same run. Incorporating late-arriving data via a new snapshot usually creates a **new result version or correction run**, never silently swapping inputs under a prior attempt.

Example metadata bundle:

~~~yaml
job: daily-sales-by-region
rule_version: sales-v3
business_date: "2026-11-29"
business_zone: Asia/Ho_Chi_Minh
business_interval:
  start_inclusive: "2026-11-28T17:00:00Z"
  end_exclusive: "2026-11-29T17:00:00Z"
scheduled_trigger: "2026-11-30T00:30:00+07:00"
input_snapshot_id: sales-2026-11-29-cut-0030
source_cut: "2026-11-30T00:30:00+07:00"
logical_run_id: sales/2026-11-29/cut-0030/v3
attempt_id: attempt-1
publication_status: PRELIMINARY
~~~

This is **illustrative** metadata, not standard config for a specific scheduler. These fields support reconciliation only if the source actually creates/retains a snapshot at `source_cut`; typing a timestamp into YAML does not turn a continuously mutating query into an immutable snapshot.

## 3. Scheduling: Pinning Exact Trigger Moments

### 3.1. Cron, Intervals, and Event Triggers

There are at least three scheduling styles:

- **Wall-clock schedule:** daily at 00:30 in a `ZoneId`, fitting business-day reports.
- **Periodic duration:** every 15 minutes from a fixed anchor; may drift from "every hour at :00" when runs run long or clocks shift.
- **Event/condition-driven:** triggers when the prior day's manifest is ready, a source cut is published, or upstream completes.

Some systems distinguish `fixed rate` from `fixed delay`. Under **fixed rate**, triggers follow an expected timeline; under **fixed delay**, the next schedule usually measures from when the prior run finished. They behave differently when a 30-minute periodic job takes 50 minutes to execute.

**Cron cannot prove data completeness.** If upstream lags, cron still fires on time while the source is incomplete. Designs often combine **scheduled triggers** with manifest/snapshot **readiness checks**, or emit provisional results when policy permits.

### 3.2. Timezones, Business Dates, and Half-Open Bounds

For `businessDate = 2026-11-29`, `ZoneId = Asia/Ho_Chi_Minh`:

~~~text
business start: 2026-11-29T00:00:00+07:00
business end:   2026-11-30T00:00:00+07:00

UTC interval:   [2026-11-28T17:00:00Z,
                 2026-11-29T17:00:00Z)
~~~

Use **half-open** intervals `[start, end)`: an event exactly at `end` belongs to the next day, never counted in both days. In Java, use `LocalDate.atStartOfDay(zone).toInstant()` for the zone's day start and the next day's start as `end`.

Never assume a day in every zone is always **24 hours** long. In zones with daylight saving time (DST), days can be 23 or 25 hours; **derive calendar days in `ZoneId`**, rather than adding `Duration.ofHours(24)` to start. While `Asia/Ho_Chi_Minh` does not observe standard DST transitions, general designs must still anchor explicit timezones.

### 3.3. Non-Existent or Ambiguous Local Times

In DST-observing zones, a local wall-clock time can:

- **Not exist** when clocks spring forward.
- **Occur twice** when clocks fall back.

If a schedule is set at 02:30 local time, check how your scheduler handles gaps/overlaps: skip, shift to a valid instant, or fire once or twice. Never guess cron/DST semantics across schedulers. Keying **logical run IDs by business date and source** instead of trigger timestamps catches duplicate triggers.

### 3.4. Scheduled Time vs. Actual Execution Time

Persist at least three timestamps:

| Field | Meaning |
| --- | --- |
| `scheduledFor` | Time the job was **scheduled** to run |
| `startedAt` | Time the attempt **actually began** |
| `finishedAt` | Time the attempt completed or failed |

If the scheduler is overloaded, a job scheduled for 00:30 might start at 00:47. **Business period and source cut must not silently drift to match start time.** If the cut must be 00:30 sharp, the source must support an aligned snapshot/cursor; if cutting only happens at 00:47, the logical run must record the actual cut and assess report impact.

## 4. Defining a Verifiable Batch Schedule

A schedule contract should specify:

| Component | Example | Purpose |
| --- | --- | --- |
| Job name | `daily-sales-by-region` | Identifies schedule and logic |
| Trigger | 00:30 daily | Requested run cadence |
| Business zone | `Asia/Ho_Chi_Minh` | Defines days and boundaries |
| Business interval | Prior day, `[start,end)` | Defines statistical scope |
| Source readiness | Manifest/inputs ready with checksums | Prevents reading half-written data |
| Input cut | Retrievable snapshot/cursor | Reproduces results on retry |
| Overlap policy | `QUEUE` per period or `SERIALIZE` | Prevents run collisions |
| Timeout/lease | Write-lock lease and heartbeats | Detects dead workers |
| Retry | Max tries, backoff, error taxonomy | Prevents infinite retries |
| Missed triggers | Bounded catch-up limits | Avoids skipped periods or task storms |
| Late-data policy | Preliminary → final → versioned correction | Handles arrivals past cut |
| Publication | Staging and atomic commit/pointer | Never exposes partial reports |
| Observability | Lag, lateness, attempts, missed runs | Tracks quality and progress |

This is a **system-level contract**, irreproducible by a standalone `scheduleAtFixedRate` call inside one JVM. A scheduler may emit triggers, while the application must still guard run uniqueness, input integrity, and sink safety.

## 5. Overlapping Jobs: Defining Contention Scope

**Overlap** occurs when a new trigger or retry arrives while a prior run is still active. Not every overlap carries equal risk:

1. **Same logical run, same input/rule:** e.g., duplicate scheduler trigger or concurrent retry. Risks double-writes and stale overwrites.
2. **Two logical runs for different periods:** e.g., Nov 29 still running when Nov 30 becomes due. Can run concurrently if not contending on resources or target tables.
3. **Two runs for the same period with different snapshots/rules:** e.g., backfill v2 runs while preliminary v1 isn't done. Needs versioned publication rules so old output never reverts to "latest."
4. **Same source across different jobs:** two heavy jobs scanning the same DB don't overwrite each other's output, yet contend on CPU, I/O, snapshot retention, and rate limits.

**Coordination lock scope** can be `jobName`, `(jobName,businessDate)`, `logicalRunId`, a partition, or a shared resource like `targetTable`. Locking **too broadly** stalls independent periods; locking **too narrowly** lets two runs corrupt shared targets.

### 5.1. Overlap Policies

| Policy | When New Trigger Arrives Mid-Run | Pros | Risks / Conditions |
| --- | --- | --- | --- |
| **SKIP** | Drop new trigger | No backlog buildup | Can **lose reporting periods** if triggers cover distinct periods |
| **QUEUE** | Persist run in durable queue | Drops no periods; caps concurrency | Backlog grows; may compute stale data |
| **SERIALIZE/WAIT** | Allow one active run per lock scope | Reduces publish/state contention | Latency rises when jobs run long |
| **COALESCE** | Merge equivalent pending triggers into one | Useful when only latest state matters | Never collapse historical periods needing separate outputs |
| **REPLACE/CANCEL** | Cancel old run to run newer one | Useful for disposable previews | Cancellation needs fencing/rollback; doesn't auto-undo sinks |
| **PARALLEL** | Let runs coexist | Higher throughput when independent | Requires isolated inputs, outputs, resources, and publish rights |

**No single policy fits every job.** For daily revenue reports where **every day needs output**, blindly using `SKIP` when the prior day runs long is wrong: it drops the next day. `QUEUE` or per-`businessDate` parallelism with resource caps usually fits better.

For refreshing a **global cache where only the latest value matters**, coalescing consecutive triggers can be valid if no mandatory events or obligations get dropped.

### 5.2. Durable Queuing and Concurrency Caps

An in-RAM scheduler queue cannot preserve pending runs across restarts. Critical jobs need a **durable run registry** or job queue holding logical run IDs and statuses. You can configure:

- `maxConcurrentRunsPerJob = 1` for batches sharing one staging area.
- `maxConcurrentRunsGlobal = 4` to avoid slamming the DB with 20 heavy jobs at once.
- `maxQueuedRuns` and alerts when backlog breaches thresholds.
- Retry caps and jittered backoff to avoid thundering herds on restart.

Never use `attemptId` as the unique key of queued work: retries spawn new entries that could commit concurrently. Deduplication must key off **logical job, period, snapshot/cut, and rule version**.

## 6. A Boolean "Is Running" Flag Is Insufficient

A naive `job_running = true/false` column gets wedged when a worker dies before resetting it. Worse, if a lock expires or the scheduler restarts, **two workers can both think they own the run**.

### 6.1. Leases and Heartbeats

A common pattern:

1. Worker **claims** the logical run via an atomic update in a durable store.
2. The store grants a timed **lease** and a monotonically increasing **fencing token**.
3. Worker renews the lease while working; if ownership is lost/timed out, it must stop emitting side effects.
4. On commit, the sink validates that the token is still current and checks output version rules, rejecting stale attempts.
5. Scheduler may grant a new lease to another worker after expiry and safely recover unfinished work.

**Lease expiration alone does not stop an old worker from executing.** A process can freeze during a long GC pause and wake up after its lease passed to another worker. Hence **fencing** must be enforced at side-effect boundaries (state stores, commit/publish, shared resources), not merely checked before reading inputs.

~~~text
T0: Worker A acquires lease for logical run, token=41
T1: Worker A freezes long (GC pause / network partition)
T2: Lease A expires; Worker B receives token=42
T3: Worker B finishes and publishes result
T4: Worker A wakes up, tries writing with token=41
T5: Sink rejects token=41 -> protects token=42 from overwrite
~~~

If the sink cannot check fencing tokens directly, build a commit layer with version checks/conditional writes, or write attempts to isolated staging where only one winner updates the **published version pointer**.

### 6.2. State and Concurrency Columns

A run registry schema:

| Field | Meaning |
| --- | --- |
| `logicalRunId` | Unique processing target identity |
| `attemptId` | Specific execution try |
| `state` | PLANNED, QUEUED, RUNNING, VALIDATING, COMMITTED, FAILED... |
| `ownerId` | Worker currently holding lease |
| `leaseUntil` | Lease expiration instant |
| `fencingToken` | Monotonically increasing ownership counter |
| `snapshotId` / `ruleVersion` | Immutable input and logic across retries |
| `outputCommitId` | Finalized output reference |
| `startedAt` / `heartbeatAt` | Monitoring and stuck-run detection |
| `retryCount` / `nextRetryAt` | Controls retry scheduling |

When two workers race to claim, transactions or **compare-and-set** must ensure **at most one claim wins** per ownership period. A local `HashMap` or simple `boolean` fails across multi-JVM setups.

### 6.3. Idempotency Differs from Coordination

**Non-overlapping coordination** lowers the chance of two workers running together, yet does not eliminate crash retries. For example, the sink finishes writing and the worker dies before setting COMMITTED; the scheduler retries.

Hence you still need:

- **Fixed input snapshot and rule version** per logical run.
- **Per-attempt staging** to isolate incomplete writes.
- **Idempotent output keys** like `(jobName, businessDate, resultVersion, region)` or `(logicalRunId, region)` per contract.
- **Conditional commit/publish** so stale runs cannot overwrite newer ones.
- Ability to verify whether a prior commit succeeded.

Never assume end-to-end exactly-once solely because the scheduler allows at most one active attempt at a time.

## 7. Missed Triggers, Misfires, and Catch-Up

A scheduler can miss triggers during downtime, network outages, overload, or leader transitions. Upon recovery, define a **misfire/catch-up policy**.

Suppose the system was down for three days on a 00:30 daily schedule. Three periods should exist with no runs yet:

| Policy | Behavior | When Appropriate |
| --- | --- | --- |
| **Catch up all** | Create every missed logical run | Every period must be published and source retains history |
| **Catch up bounded** | Trigger up to N runs per wave; queue remainder | Avoid overload while still honoring obligations |
| **Catch up latest** | Run only the most recent period | Valid only if older periods need no output |
| **Manual approval** | Queue overdue runs for operator review | Old periods carry rule/source-drift risks |
| **Skip and alert** | Log skipped triggers and alert | Only when skipping periods is business-approved |

Never silently pick "run latest only" for daily financial reports: that drops days of data. Even with catch-up all, if **source retention already purged snapshots/log ranges** for old periods, report non-reproducibility and initiate recovery/backfill rather than pretending completeness.

### 7.1. Decoupling Run Creation Schedule from Execution Queue

A scheduler can **create all due logical runs** while a worker pool drains them within resource limits. After outages, reconciliation compares **expected periods** against the run registry to backfill missing runs. This beats counting raw cron callbacks, which can be dropped or fired twice.

Each run should carry a unique key like `(jobName, businessDate, sourceCutId, ruleVersion, runPurpose)` so reconciliation stays idempotent across reruns.

## 8. Late Data: Three Different Timestamps

**Late data** is data observed or processed after an expected deadline while its **business time** belongs to an earlier interval. Distinguish:

| Time | Meaning | Example |
| --- | --- | --- |
| **Event time** | When the event actually occurred | Order created Nov 29 23:55 |
| **Ingestion time** | When the analytics source received it | Order arrived Nov 30 01:15 |
| **Processing time** | When the batch job processes it | Job aggregates Nov 30 02:20 |

**When a job starts** neither defines event time nor proves data completeness. When reading sources with watermarks or CDC, know which mark measures **source progress** and which estimates **event-time completeness**.

### 8.1. Business Period, Source Cut, and Grace Period

Suppose business day Nov 29 ends at **Nov 30 00:00** Vietnam time. Schedule:

- **00:30 Nov 30:** run **PRELIMINARY** report with input cut `00:30`.
- **02:15 Nov 30:** run **FINAL under a 2-hour grace policy** past midnight; input cut `02:15`.
- **After 02:15:** arrivals remain possible; trigger **CORRECTION/BACKFILL** if business policy permits.

Here "2-hour grace period" is an **acceptance/waiting policy**, not physical proof that all events arrive within 2 hours. Some systems size cutoff lag from empirical metrics and upstream SLAs; financial systems may need far longer correction windows.

~~~mermaid
flowchart TD
    A["Event time in Nov 29"] --> B{"Ingested before 00:30 cut?"}
    B -- "Yes" --> C["PRELIMINARY cut-0030"]
    B -- "No" --> D{"Ingested before 02:15 cut?"}
    D -- "Yes" --> E["FINAL cut-0215"]
    D -- "No" --> F["Late beyond grace -> correction/backfill"]
    C --> G["Versioned publication"]
    E --> G
    F --> G
~~~

This condition illustrates an **ingestion-cut policy**; it does not replace watermarks in a streaming engine. For sources with commit timestamps/offsets, freeze a consistent source cut aligned with the corresponding input version.

### 8.2. Timestamp Examples

| Event | Event Time (VN) | Ingestion Time (VN) | PRELIMINARY 00:30 | FINAL 02:15 |
| --- | --- | --- | --- | --- |
| `E01` | Nov 29 10:00 | Nov 29 10:01 | Yes | Yes |
| `E02` | Nov 29 23:55 | Nov 30 01:15 | No | Yes |
| `E03` | Nov 29 22:20 | Nov 30 03:15 | No | No; needs correction |
| `E04` | Nov 30 00:10 | Nov 30 00:11 | No | No; belongs to Nov 30 |

Events may arrive right at 00:30 or 02:15. The contract **must specify inclusive vs. exclusive bounds** for the source cut. For instance, the simulation chooses `ingestedAt <= sourceCut`; real log-based systems should rely on the **highest frozen commit position** and reader semantics rather than comparing timestamps lacking commit-order guarantees.

### 8.3. Never Mix Ingestion Time with Event Time

Filtering `WHERE ingestion_date = '2026-11-29'` for **orders occurring on Nov 29** drops E02 and E03 because they arrived on Nov 30. Conversely, filtering `eventDate = Nov 29` over a **live mutating** source without a frozen cut allows retries to pull E02/E03 into the original input, altering results under the same logical run.

Combine two distinct conditions:

1. **Belongs to period:** `eventTime ∈ [businessStart, businessEnd)`.
2. **Observed before cut:** snapshot `source position/cut` permits the record in this wave.

An event with an old event time and a newer source position warrants a **published correction**, not sneaking into a technical retry of an earlier report.

## 9. Late Data Differs from State Amendments and Duplicates

Not every late-arriving record is "a brand-new order":

- **New record with old event time:** adds an order that occurred earlier yet was unseen at the prior cut.
- **Amendment event:** new revision of an already-counted order, possibly changing amount, region, or status.
- **Tombstone/cancellation:** requires removing or retracting prior metric contributions.
- **Redelivery:** identical `eventId`, payload, and version from retries; must not add again.
- **Conflict:** identical key/version with differing payload; requires quarantine or resolution.

Suppose a current-state report already counted DH01 at 100.00 VND in HCM. An authoritative amendment arriving after cut updates it to 130.00 VND:

\[
S_{\mathrm{HCM,new}}=S_{\mathrm{HCM,old}}-100.00+130.00
\]

If the order moved from HCM to HN, **retract from HCM** and **apply to HN**; if canceled, decrement both sum and count per metric rules. If the source is an immutable event log asking for "event count," handling differs: retain each valid event and drop only redeliveries. **Arrival lateness describes observation timing, not record grain or update strategy.**

A reliable backfill freezes the **rule version, schema, reference version, and source scope**, then reconciles differences rather than adding v2 output onto v1 output. When two publications both represent Nov 29, consumers must know **which supersedes which**.

## 10. PRELIMINARY, FINAL, and CORRECTION Must Carry Publication Semantics

A policy might define:

| Report Status | When Published | Usage |
| --- | --- | --- |
| **PRELIMINARY** | Processed all inputs up to initial cut | Early visibility; clearly marked unfinalized |
| **FINAL** | Reached SLA cutoff/snapshot and quality gates | Official cut-time version; amendable per policy |
| **CORRECTION/REVISED** | Approved backfill, late data, or rule update | Replaces prior version with lineage and delta |
| **FAILED/BLOCKED** | Missing inputs or failed quality checks | Never published as valid output |

Never use `FINAL` to promise the source will never change again if the business permits adjustments. **FINAL** means **frozen by policy and version at the cutoff**, not eternal truth.

You can store:

~~~yaml
report:
  job: daily-sales-by-region
  business_date: "2026-11-29"
  result_version: 3
  status: REVISED
  rule_version: sales-v3
  snapshot_id: sales-2026-11-29-cut-0400
  supersedes_result_version: 2
  publication_commit_id: commit-2026-11-30-0400
  published_at: "2026-11-30T04:10:00+07:00"
~~~

Values are illustrative. When reporting total revenue, **read only the official active version**, or intentionally display old version plus delta. Never sum `v1 + v2 + v3` for the same day.

### 10.1. Publish Ordering Under Overlapping Runs

Suppose FINAL v2 starts first yet runs slowly; CORRECTION v3 starts later and finishes first. If v2 publishes late and **overwrites the latest pointer**, users see stale results.

A safe contract can:

1. Write all attempts to **staging per `logicalRunId/attemptId`**.
2. Upon PASS, produce an **immutable output per `resultVersion`**.
3. Update `latestPublishedVersion` via conditional write, **never allowing version regression**.
4. Use fencing tokens to block attempts that lost commit authority.
5. Persist `supersedes` links and source/rule metadata.

Versions must be assigned by an authoritative coordinator; never use attempt completion wall-clock time alone to decide which data is "newer."

## 11. Java 17 Example: Freezing Period, Cut, and Deterministic Reruns

This example simulates an **immutable sales event source** where each `eventId` is unique in business semantics. A `SaleEvent` carries:

- `occurredAt`: business occurrence time.
- `ingestedAt`: time recorded by the analytics source in this model.
- `region`, `amountCents`: normalized, valid data.
- `eventId`: guards against redelivery duplicates.

Each report selects events **belonging to the business date** and observed up to `sourceCut`. The example uses a fixed `List` as a **simulation of versioned/snapshot sources**, not a real database snapshot mechanism.

A **logical run** is distinguished by `businessDate`, `snapshotId`, and `ruleVersion`. New attempts of the same run yield identical results; changing snapshot cuts produces a distinct result version correcting late data.

~~~java
import java.time.*;
import java.util.*;
import java.util.stream.Collectors;

public final class ScheduledBatchLateDataExample {
    private ScheduledBatchLateDataExample() {}

    public record SaleEvent(
            String eventId,
            Instant occurredAt,
            Instant ingestedAt,
            String region,
            long amountCents) {}

    public record Snapshot(
            String snapshotId,
            Instant sourceCut,
            List<SaleEvent> source) {
        public Snapshot {
            if (snapshotId == null || snapshotId.isBlank()) {
                throw new IllegalArgumentException("Blank snapshot ID");
            }
            Objects.requireNonNull(sourceCut, "sourceCut");
            source = List.copyOf(Objects.requireNonNull(source, "source"));
        }
    }

    public record JobRun(
            LocalDate businessDate,
            ZoneId businessZone,
            String ruleVersion,
            String snapshotId,
            int attemptNumber) {
        public JobRun {
            Objects.requireNonNull(businessDate, "businessDate");
            Objects.requireNonNull(businessZone, "businessZone");
            if (ruleVersion == null || ruleVersion.isBlank()
                    || snapshotId == null || snapshotId.isBlank()
                    || attemptNumber <= 0) {
                throw new IllegalArgumentException("Invalid run");
            }
        }
    }

    public record Totals(long sumCents, long count) {
        public Totals plus(Totals other) {
            return new Totals(
                    Math.addExact(sumCents, other.sumCents()),
                    Math.addExact(count, other.count()));
        }
    }

    // Excludes attemptNumber: retrying same snapshot/rule
    // must produce identical business report values.
    public record Report(
            LocalDate businessDate,
            String ruleVersion,
            String snapshotId,
            SortedMap<String, Totals> byRegion) {}

    public static Report calculate(JobRun run, Snapshot snapshot) {
        Objects.requireNonNull(run, "run");
        Objects.requireNonNull(snapshot, "snapshot");

        if (!run.snapshotId().equals(snapshot.snapshotId())) {
            throw new IllegalArgumentException(
                    "Snapshot does not belong to this run");
        }

        Instant start = run.businessDate()
                .atStartOfDay(run.businessZone()).toInstant();
        Instant end = run.businessDate()
                .plusDays(1)
                .atStartOfDay(run.businessZone()).toInstant();

        // Eligible set: inside business day and within source cut.
        // HashMap deduplicates eventId only within this simulated snapshot.
        Map<String, SaleEvent> accepted = new HashMap<>();
        for (SaleEvent e : snapshot.source()) {
            Objects.requireNonNull(e, "event");
            if (e.eventId() == null || e.eventId().isBlank()
                    || e.occurredAt() == null
                    || e.ingestedAt() == null
                    || e.region() == null || e.region().isBlank()
                    || e.amountCents() < 0) {
                throw new IllegalArgumentException("Invalid event: " + e);
            }

            boolean inBusinessDay =
                    !e.occurredAt().isBefore(start)
                    && e.occurredAt().isBefore(end);
            boolean visibleAtCut =
                    !e.ingestedAt().isAfter(snapshot.sourceCut());

            if (!inBusinessDay || !visibleAtCut) continue;

            SaleEvent earlier = accepted.putIfAbsent(e.eventId(), e);
            if (earlier != null && !earlier.equals(e)) {
                throw new IllegalStateException(
                        "Conflicting eventId: " + e.eventId());
            }
        }

        SortedMap<String, Totals> groups =
                accepted.values().stream()
                .collect(Collectors.groupingBy(
                        SaleEvent::region,
                        TreeMap::new,
                        Collectors.reducing(
                                new Totals(0L, 0L),
                                e -> new Totals(e.amountCents(), 1L),
                                Totals::plus)));

        return new Report(
                run.businessDate(),
                run.ruleVersion(),
                snapshot.snapshotId(),
                Collections.unmodifiableSortedMap(groups));
    }

    // VN timezone in example; production uses source contract's
    // ZonedDateTime/ZoneId, never assuming host machine timezone.
    private static Instant vn(int day, int hour, int minute) {
        return LocalDateTime.of(2026, 11, day, hour, minute)
                .atZone(ZoneId.of("Asia/Ho_Chi_Minh"))
                .toInstant();
    }

    public static void main(String[] args) {
        LocalDate day = LocalDate.of(2026, 11, 29);
        ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
        String rule = "sales-v3";

        List<SaleEvent> source = List.of(
                new SaleEvent(
                        "E01", vn(29, 10, 0),
                        vn(29, 10, 1), "HCM", 10_000),
                new SaleEvent(
                        "E02", vn(29, 23, 55),
                        vn(30, 1, 15), "HCM", 20_000),
                new SaleEvent(
                        "E03", vn(29, 22, 20),
                        vn(30, 3, 15), "HN", 7_000),
                new SaleEvent(
                        "E04", vn(30, 0, 10),
                        vn(30, 0, 11), "HN", 5_000),
                // Redelivery of E01 with identical eventId and payload.
                new SaleEvent(
                        "E01", vn(29, 10, 0),
                        vn(29, 10, 1), "HCM", 10_000));

        Snapshot preliminary = new Snapshot(
                "cut-0030", vn(30, 0, 30), source);
        Snapshot finalCut = new Snapshot(
                "cut-0215", vn(30, 2, 15), source);
        Snapshot correction = new Snapshot(
                "cut-0400", vn(30, 4, 0), source);

        JobRun first = new JobRun(
                day, zone, rule, preliminary.snapshotId(), 1);
        JobRun retry = new JobRun(
                day, zone, rule, preliminary.snapshotId(), 2);
        Report r1 = calculate(first, preliminary);
        Report r1Retry = calculate(retry, preliminary);
        Report r2 = calculate(new JobRun(
                day, zone, rule, finalCut.snapshotId(), 1), finalCut);
        Report r3 = calculate(new JobRun(
                day, zone, rule, correction.snapshotId(), 1), correction);

        System.out.println(r1.equals(r1Retry)); // true
        System.out.println(r1.byRegion());
        // {HCM=Totals[sumCents=10000, count=1]}
        System.out.println(r2.byRegion());
        // {HCM=Totals[sumCents=30000, count=2]}
        System.out.println(r3.byRegion());
        // {HCM=Totals[sumCents=30000, count=2],
        //  HN=Totals[sumCents=7000, count=1]}
    }
}
~~~

### 11.1. Interpreting the Results

- **PRELIMINARY cut-0030:** includes E01; E02/E03 are not yet observed, E04 belongs to the next day. HCM = 10,000 cents, count = 1.
- **FINAL cut-0215:** adds E02 (event time still Nov 29); HCM = 30,000 cents, count = 2.
- **CORRECTION cut-0400:** adds E03; HN = 7,000 cents, count = 1.
- Redelivery of E01 leaves sum and count unchanged because `eventId`, `occurredAt`, `ingestedAt`, and payload match in the model.
- With the same `snapshotId` and `ruleVersion`, attempt 1 and attempt 2 return `true` for `Report.equals`; `attemptNumber` is excluded from business values.

**Limitations of the example:** holding "future" events in a `List` and filtering by `ingestedAt` merely **simulates what was present at the cut**. Production systems must never rely on `ingestedAt` clocks stamped by multiple sources if timestamps arrive out of order. You need a **snapshot/version or source position** whose consistency the source guarantees. If old snapshots cannot be retrieved, `calculate` cannot prove retries see identical inputs merely from a `snapshotId` string.

The sample handles **immutable transactions**; it does not implement multi-revision order state, deletes, CDC, sink transactions, real schedulers, locks/leases, or checkpoints. Those require additional contracts as covered before and below.

## 12. Managing Overlap in Java: Scheduler's Job vs. Sink's Job

In Java, `ScheduledExecutorService` suits small services, while production schedules are usually managed by an orchestrator with durable state. Keep in mind:

- `ScheduledExecutorService` in one JVM **does not provide a distributed lock**.
- A scheduler governs only its own process; deploying two instances causes both to fire triggers.
- A `scheduleAtFixedRate` callback does not mean sources are ready or outputs committed.
- Never use actual callback timestamp as the sole key of a logical run.
- Tuning thread pool sizes does not make two periods update a shared output table consistently.

### 12.1. Pure Overlap Decision Example

A small model expressing **policy rules**, not a distributed scheduler implementation:

~~~java
import java.time.LocalDate;
import java.util.Set;

public final class OverlapDecisionExample {
    private OverlapDecisionExample() {}

enum OverlapPolicy {
    SKIP_SAME_LOGICAL_RUN,
    QUEUE_SAME_JOB,
    PARALLEL_DIFFERENT_DATES
}

record RunIdentity(
        String jobName, LocalDate businessDate,
        String snapshotId, String ruleVersion) {}

static boolean mayStart(
        RunIdentity requested,
        Set<RunIdentity> running,
        OverlapPolicy policy) {

    boolean sameRun = running.contains(requested);
    boolean sameJob = running.stream().anyMatch(
            r -> r.jobName().equals(requested.jobName()));
    boolean sameDate = running.stream().anyMatch(
            r -> r.jobName().equals(requested.jobName())
                    && r.businessDate().equals(requested.businessDate()));

    return switch (policy) {
        case SKIP_SAME_LOGICAL_RUN -> !sameRun;
        case QUEUE_SAME_JOB -> !sameJob;
        case PARALLEL_DIFFERENT_DATES -> !sameDate;
    };
}
}
~~~

Here `mayStart` makes only a **local decision against a snapshot of `running`**; `false` means "do not start now," **not** whether to drop or queue the run. Under `QUEUE_SAME_JOB`, the scheduler persists the request in a durable queue and retries once a slot frees. Under `SKIP_SAME_LOGICAL_RUN`, only duplicate triggers of the same logical run should coalesce—never skip new periods.

**Never use an in-RAM `Set<RunIdentity>` as a production lock.** Two processes reading `running` concurrently can both see `true`. You need atomic claims with leases/fencing and resource bounds as covered in Section 6.

### 12.2. Separating Two Control Layers

The **scheduler/run registry** decides which periods are due, whether to queue, which attempt runs, and which worker holds a lease. The **sink/publication layer** guards data against duplicate commits or stale overwrites even when coordination fails. To guarantee results, test **both layers**, not just a single-threaded scheduler.

## 13. How Batch, Streaming, and Distributed Execution Relate

### 13.1. Traditional Batch

Batches may run daily/hourly, each wave carrying an **immutable manifest**, business period, and frozen source cut. Each part runs inside an attempt, writing staging and merging once all parts arrive. Under overlap, isolate staging per run/attempt; when single-version reports are required, publish only after all parts and quality gates PASS.

If today's job hasn't finished before tomorrow's schedule, do not silently drop tomorrow; **queue, scale resources cautiously, or adjust schedules**. If the source already purged old snapshots, log a blocker and backfill from a reliable archive.

### 13.2. Micro-Batch and Streaming

Streaming can execute as **micro-batches**: processing new source offset ranges every few seconds/minutes. Yet `micro-batch execution time` differs from `event time`, and source checkpoints differ from **watermarks**.

- **Offset/commit sequence:** tracks where the source reads next and replay capability.
- **Watermark:** represents estimated event-time progress deciding window closure/late-event admission.
- **Checkpoint state:** binds source positions to aggregate/join/dedup state as supported by the engine.

A watermark does not replace a source offset; a high offset does not prove all old-event-time records arrived. Late events can carry fresh offsets yet old event times. When policy allows, update state and emit corrections; otherwise record auditable exclusions.

### 13.3. Distributed Processing

Across multiple workers/partitions, overlap arises at two levels:

1. **Run overlap:** two attempts computing the same logical result.
2. **Task/partition overlap:** two workers believing they own the same partition or key after a rebalance.

Enforce ownership/fencing on **both published outputs and partition state**, consistent checkpoints across rescaling, and exact input slicing per partition. Partitions finish at varying times; a global run is COMMITTED only once all mandatory parts finish and verify.

If partition A reached offset 120 and partition B reached 75, never collapse both into one scalar to skip data. In multi-source event-time joins, watermarks may be governed by the slowest source/partition per engine settings, yet that is **no** reason to advance checkpoints past unread data on slow sources.

### 13.4. Resources and Backpressure

When runs pile up after downtime, catch-up all creates a burst of pending runs. Never spin up unbounded workers to "catch up" when DBs or sinks have finite throughput. Enforce bounded concurrency, bounded queues, retry backoff, source retention checks, and priority ordering.

Pick catch-up order based on business semantics: some reports require **older days before newer days** for running balances; independent daily reports can run concurrently if resources and versioned publishing allow.

## 14. Failure Scenarios to Design For Upfront

### 14.1. Duplicate Trigger Fired Twice

Two scheduler instances both fire Nov 29. If both create logical runs with random IDs, both can write reports concurrently. Use a **stable idempotency key** over period/snapshot/rule, a uniquely constrained run registry, and atomic claim.

### 14.2. Stale Attempt Resumes After Timeout

Worker A loses its lease; Worker B acquires a new token and commits. Worker A wakes up after a pause. Without sink fencing or version checks, A overwrites B. **Simply deleting a scheduler lock is never enough.**

### 14.3. Job Finished Processing Yet Unpublished

If workers processed 100% of rows yet output verification failed, the logical run must stay uncommitted. Staging must never be served as official output. Retries can reuse committed parts if checkpoints/manifests permit without mixing snapshots.

### 14.4. Late Event Beyond Grace Window

An old-period event arrives after FINAL cut. Never inject it into an attempt retry of FINAL with frozen inputs. Issue a versioned **recompute/correction**, or log an audited exclusion per policy. For critical financial metrics, maintain complete reconciliation channels.

### 14.5. Missed Schedules During Outage

If two days were missed, never run only the latest unless business-approved. Reconciliation must recreate **missing logical runs**, verify source retention, and throttle catch-up resources.

### 14.6. Schedule Shifts Due to DST or Clock Skew

If scheduler, DB, and upstream use different timezones/clocks, cuts and intervals misalign. Store `Instant` for absolute instants, `ZoneId` for business calendars, specify DST rules, and never use worker wall clocks to assume "all data committed up to here."

## 15. Operational Observability: Metrics and Lineage

Tag metrics with `jobName`, `logicalRunId`, `attemptId`, `businessDate`, `snapshotId`, `ruleVersion`, and `resultVersion` where appropriate.

| Metric or Field | Meaning |
| --- | --- |
| `scheduled_for` / `started_at` | Trigger scheduling lag |
| `run_duration` | Start-to-finish duration |
| `active_runs` / `queued_runs` | Overlap and backlog depth |
| `misfire_count` / `catch_up_count` | Missed triggers and backfilled runs |
| `lease_expiration_count` | Lost ownership events |
| `fencing_reject_count` | Stale attempts blocked on commit |
| `retry_count` / `failure_stage` | Where errors and retries occur |
| `source_cut_age` / `source_lag` | Source staleness and real progress |
| `late_event_count` | Events with old event time ingested late |
| `late_beyond_grace_count` | Arrivals past grace cutoff per policy |
| `snapshot_id` / `input_record_count` | Dataset identity and volume processed |
| `eligible_count` / `duplicate_count` | Grain and data quality |
| `output_sum` / `output_count` | Aggregation invariants |
| `publication_version` / `supersedes` | Official published version and lineage |
| `checkpoint_age` / `committed_parts` | Recoverability and completeness |

Never watch only scheduler **SUCCESS**. A run can technically succeed using the **wrong business day**, missing in-SLA late events, mixing tenants, or getting overwritten by an old backfill. Reconcile **exact input, exact output, and exact published version**.

## 16. Testing Schedules, Overlap, and Late Data

### 16.1. Test Matrix

| Scenario | Expected Behavior |
| --- | --- |
| Trigger 00:30, job starts 00:47 | Business interval/cut matches contract, never drifts to start |
| Business day across timezones | Uses `ZoneId` and `[start,end)`; no boundary double-counting |
| Scheduler emits duplicate trigger | Only one logical run per equivalence key |
| Technical retry on same snapshot | Business output unchanged, no duplicate writes |
| Two different periods overlap | Follows controlled QUEUE/SERIALIZE/PARALLEL policy |
| Using SKIP when next period needs output | Treated as policy violation, no silent dropped period |
| Scheduler down three days | Reconciliation spawns missing periods per catch-up policy |
| Old run loses lease and keeps running | Fencing rejects stale token commit |
| Two attempts write staging | Data/manifests isolated between attempts |
| FINAL v2 finishes slower than CORRECTION v3 | Latest pointer not overwritten by v2 |
| Event time Nov 29, ingested Nov 30 01:15 | Excluded from cut-0030, included in cut-0215 |
| Event time Nov 29, ingested 03:15 | Excluded from FINAL cut-0215; handled via correction/policy |
| Event exactly at Nov 30 00:00 | Belongs to Nov 30, not Nov 29 |
| Redelivery with same event ID/payload | Does not inflate `sum`/`count` |
| Same event ID with differing payload | Conflict flagged per policy |
| Amount edit, tombstone, region change | Retract/upsert per grain, no additive overwrite |
| Rule/dimension changes mid-retry | Rejected or spawns new version/run, never mutates input quietly |
| Slow downstream, full queue | Backpressure or safe retry, zero lost data |
| Source snapshot purged by retention | Report recovery blocker, never fake successful replay |
| Multiple partitions change owners | Consistent state/offsets/fencing |
| DST gap/overlap in DST zone | Fires per explicit policy, logical run not duplicated |
| Partially published data | Consumers see only COMMITTED versions |
| Change batch size/worker count | Equivalent aggregates under same snapshot/rules |

### 16.2. Invariants to Reconcile

1. **A logical run can have many attempts, yet only one valid publication per result version** at a time.
2. **Retry inputs preserve snapshot/cut, rule version, and reference version**; changing them counts as intentional recomputation.
3. **Period outputs include all mandatory parts**; unfinished staging is never official for consumers.
4. **Business period covers exact events in `[start,end)`**; cut/manifest defines the observed subset.
5. **Late events never turn into duplicates**, and duplicates never inflate aggregates.
6. **Older published versions never overwrite newer versions** across overlapping attempts.
7. **No mandatory logical run is lost** during scheduler disconnects or downtime; run registry and catch-up reconcile missing periods.
8. **Checkpoints never advance past committed outputs/state**, even if queues and workers read full inputs.
9. With **non-overlapping** aggregates, group sums/counts equal eligible set sum/count under consistent grain and rules.
10. On amendments or cancellations, new data must **replace/retract old contributions** when reporting current state.

### 16.3. Java Test for the Example

~~~java
// Placed inside a test method with Snapshot preliminary/finalCut,
// List<SaleEvent> source, and JobRun from the Section 11 example.

var day = java.time.LocalDate.of(2026, 11, 29);
var zone = java.time.ZoneId.of("Asia/Ho_Chi_Minh");

var first = ScheduledBatchLateDataExample.calculate(
        new ScheduledBatchLateDataExample.JobRun(
                day, zone, "sales-v3", "cut-0030", 1),
        preliminary);
var retried = ScheduledBatchLateDataExample.calculate(
        new ScheduledBatchLateDataExample.JobRun(
                day, zone, "sales-v3", "cut-0030", 2),
        preliminary);
if (!first.equals(retried)) {
    throw new AssertionError("Retry changed business result");
}

var later = ScheduledBatchLateDataExample.calculate(
        new ScheduledBatchLateDataExample.JobRun(
                day, zone, "sales-v3", "cut-0215", 1),
        finalCut);
if (first.byRegion().get("HCM").sumCents() != 10_000
        || later.byRegion().get("HCM").sumCents() != 30_000
        || later.byRegion().containsKey("HN")) {
    throw new AssertionError("Wrong input cut or business interval");
}
~~~

Real projects must also test **concurrent claim races, lease expirations, artificially paused workers, crashes right before/after sink commit, scheduler downtime/misfires, missing source snapshots, overlapping backfills, and late events past SLA**. Unit-testing `calculate` does not prove a distributed coordinator has exactly-once or atomic publication.

## 17. Practical Exercise: Which Schedule Can Publish Safely?

A daily report is scheduled at **01:00**, waits for late data until **03:00**, and every day requires an output. On Dec 2, the Nov 30 job is still running, the Dec 1 job is due, another Nov 30 event just arrived, and the scheduler just restarted.

**Question 1.** Should the Dec 1 job be unconditionally `SKIP`ped because Nov 30 isn't finished? — **No** if both periods require output. Use **QUEUE** or run concurrently per date with output isolation and resource limits.

**Question 2.** Should the late Nov 30 event arriving past the old run's cut be injected into an attempt retry of the old run? — **No** if retries must keep the same snapshot. Create a **new cut** and a separate backfill/correction run/version.

**Question 3.** The scheduler restarted and doesn't know whether the 01:00 trigger fired. Should it generate a random new run? — **No**. Check the **run registry** using the stable logical key, insert if missing, and claim atomically.

**Question 4.** Worker A lost its lease yet still tries to write; Worker B holds the new lease. What must block A? — A **fencing token or conditional commit** enforced at the state/publication store.

**Question 5.** An event occurred at Nov 30 23:59 and arrived Dec 1 02:40. Under the 03:00 grace policy, which day does it belong to and can it enter the final cut? — It belongs to **business date Nov 30** and **can** enter the finalized cut after 02:40 if the source snapshot captures it accurately and validity rules pass.

**Question 6.** If correction v3 finishes before final v2, may v2 update `latest` afterward? — **No**. Enforce monotonic non-decreasing version rules and conditional writes.

**Question 7.** If three days were missed and the source purged day 1's history, can catch-up simply run and mark SUCCESS? — **No**. Confirm source reproducibility, use backup snapshots/history, or explicitly report unrecoverable gaps.

**Question 8.** Why is monitoring `job_duration` alone insufficient? — You also need **scheduler lag, run backlog, cut and late-event lag, leases/fencing, input lineage, checksums, and publication versions**; a fast job reading the wrong input still produces a wrong report.

## 18. Pre-Production Design Checklist

- **Schedule:** Are timezone, cron/interval semantics, DST policy, missed triggers, and catch-up defined?
- **Period:** Are `businessDate`/half-open event-time intervals and authoritative time sources fixed?
- **Input:** Are retrievable snapshots/manifests/source cuts, rule versions, and reference versions recorded?
- **Concurrency:** Are overlap policies properly scoped, concurrent runs capped, and queues durable?
- **Ownership:** Are atomic claims, leases/heartbeats, fencing, and loss-of-lease exits enforced?
- **Retries:** Do new attempts preserve identical logical input without mixing staging or outputs?
- **Late data:** Are grace windows, PRELIMINARY/FINAL/CORRECTION, late-beyond-grace metrics, and backfills specified?
- **Publication:** Are outputs versioned, gated on PASS, and protected against `latest` pointer regression?
- **Resources:** Are queues/workers bounded with backoff, source retention checks, and backpressure?
- **Verification:** Are input–output invariants, crash/restart tests, misfires, DST, duplicates/edits/deletes, and reconciliation covered?

**Conclusion:** **Schedule management** defines the right trigger moment and right data period; **overlap management** protects execution ownership, resources, and publication consistency; **late-data handling** defines when a period needs preliminary, final, or correction versions. Only by separating triggers, business time, source cuts, logical runs, and attempts—backed by idempotency, leases/fencing, and versioned publication—can a batch pipeline in DATA_PROCESSING rerun and reconcile without silently dropping, double-adding, or overwriting newer results.
