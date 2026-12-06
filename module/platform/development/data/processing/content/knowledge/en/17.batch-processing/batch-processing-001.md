# Defining Jobs, Runs, and Input Datasets

## 1. Why Must We Distinguish Between a Job and a Run?

In **DATA_PROCESSING**, a pipeline typically reads data, normalizes, filters, transforms, joins, groups, and aggregates using Java Collections, the Stream API, or a data processing platform. When doing **batch processing**, the pipeline works with a **bounded input dataset** to produce output for a defined reporting period, synchronization pass, or processing batch.

Suppose a store wants to aggregate order count and revenue by region **every day**. The formula and logic do not change daily, but the input data and execution time change. On the night of November 29, the system runs once; if the sink fails, it runs again; a week later, the operations team wants to recompute the figures for November 29 upon receiving a correction to the source data.

Without clearly distinguishing these three concepts, the following errors easily occur:

- Calling it a new **job** just because the same work is retried, causing the system to store multiple duplicate result sets.
- Treating "every row currently present when the job reads" as input, so a rerun sees newly appended rows even though the reporting period name has not changed.
- Using a random `runId` as the business data key; a retry writes an additional result set instead of replacing the old one.
- Assuming that a job running at 00:00 has as its input all events occurring before 00:00, even though data may arrive late.
- Not knowing **which snapshot**, rule version, or reference catalog an output was computed from, making reconciliation impossible.

To design verifiable batch processing, we must explicitly define:

1. **Job definition**: *what processing operation must be performed*.
2. **Job run**: *for which scope that job was requested to execute*.
3. **Input dataset/snapshot**: *exactly which data belongs to the scope being processed*.

These are three objects with **different lifecycles and identities**. They are linked to one another, but they are not interchangeable.

## 2. The Core Objects and Their Relationships

| Object | Question Answered | Example Identifier | Main Content |
| --- | --- | --- | --- |
| **Job definition** | **How** does the job process data? | `daily-order-summary@v3` | Processing steps, rule version, input/output schemas, parameters, target, error conditions |
| **Logical job run** | For **which period and input** is the job applied? | `orders-2026-11-29-cut-01` | Business period, snapshot/cut, rule version, expected output |
| **Run attempt** | How does one **specific execution** of a logical run proceed? | `attempt-1`, `attempt-2` | Start/end time, status, worker, error, checkpoint |
| **Input dataset** | **Which records** are fed in? | `orders-snapshot-2026-11-29-01` | Manifest, source location, files/partitions, schema, checksum, time boundaries |

A **job definition** can be executed many times. A **logical run** may have to be attempted multiple times (*attempts*) due to technical failures. An **input dataset** can be reused when two algorithm versions need to be compared. Not every orchestration system uses the same object names, so when designing, choose consistent terminology and document the meaning of each identifier.

~~~mermaid
flowchart TD
    J["Job definition: logic + rule version"] --> R["Logical run: period + input + parameters"]
    D["Frozen input snapshot / manifest"] --> R
    R --> A1["Attempt 1"]
    R --> A2["Attempt 2 after failure or retry"]
    A1 --> S1["Temporary result / FAILED status"]
    A2 --> S2["Verified result / COMMITTED"]
    S2 --> O["Output published under stable result key"]
~~~

**Key point:** attempt 2 is not necessarily "a new report." If it is still the same logical run, the same input, and the same rule version, it is usually a **retry** to complete the original result.

## 3. Job Definition: A Processing Contract, Not a Running Process

A **job definition** is a reusable description of how to transform an input dataset into an output. In a simple Java program, it can be described by code and configuration; in a system with a scheduler, it is usually tied to a DAG or multi-step pipeline.

Example job **`daily-order-summary`**:

1. Read orders belonging to a business date period and a frozen source/snapshot.
2. Validate schema, order ID, region, currency, and status.
3. Select **one authoritative status per orderId** if the source has multiple revisions.
4. Exclude canceled orders according to the defined metric; route invalid records to quarantine per the contract.
5. Join the region catalog at the exact version or effective time.
6. Group by region and compute **`sumAmount` and `eligibleOrderCount`**.
7. Check invariants; write to versioned output and publish after completion.

### 3.1. Components That Should Be Included

| Component | Example | Why It Matters |
| --- | --- | --- |
| `jobName` | `daily-order-summary` | Functional identity |
| `jobVersion` / `ruleVersion` | `v3` | Allows reproducing the exact old rules |
| `inputContract` | `order-canonical-v2` | Constrains types, units, keys, and nulls |
| `outputContract` | `region-summary-v1` | Constrains output grain and schema |
| `businessTimeZone` | `Asia/Ho_Chi_Minh` | Defines business day boundaries |
| `eligibilityRule` | Valid, not canceled, once per orderId | Consistent numerator and denominator |
| `referenceVersion` | `regions-v5` | Reproducible reference data joins |
| `errorPolicy` | Quarantine with reason; halt on fatal errors | Prevents silently dropping error records |
| `resourcePolicy` | Batch size, worker count, memory limits | Prevents overloading the pipeline |
| `publicationPolicy` | Stage → validate → atomic publish/upsert | Avoids partial or duplicate output on retry |

A job definition should not be rewritten by directly tweaking arbitrary parameters per attempt without keeping history. If you change filter conditions, currency conversion rules, or how canceled orders are handled, **that is a rule change**; you must bump the version and decide explicitly whether to backfill previously published periods.

### 3.2. Job Parameters Are Not Always Just Metadata

Parameters can change result semantics:

- `businessDate` selects the data period.
- `inputSnapshotId` or an offset range selects the **set of records**.
- `referenceDataVersion` selects the reference catalog version for joins.
- `roundingMode`, `currency`, `ruleVersion` determine the calculation.
- `regionFilter` can change the aggregation denominator.

If these values differ, two runs can **validly** return different results. Do not expect identical results merely because the job name is the same.

Conversely, worker count or batch size are usually **deployment parameters** and must not alter business results when processing is designed to be reproducible. However, using `double` in parallel aggregation can produce different rounding errors depending on merge order; if exact unit-level monetary agreement is needed, use exact arithmetic.

## 4. Logical Run, Attempt, and Retry

### 4.1. Run Identifiers Must Carry Semantics

A system might assign:

~~~text
jobName        = daily-order-summary
ruleVersion    = v3
businessDate   = 2026-11-29
timeZone       = Asia/Ho_Chi_Minh
snapshotId     = orders-snapshot-2026-11-29-cut-01

logicalRunId   = daily-order-summary/2026-11-29/cut-01/v3
attemptId      = attempt-02
~~~

`logicalRunId` states the **processing target**; `attemptId` identifies **one execution attempt**. A new attempt of the same logical run may run on a different worker or at a different time, but it must still use the frozen input and rules of that logical run.

Not every system uses the exact ID structure above. What is mandatory is defining:

- What makes two requests count as the **same logical run**?
- When must a different execution create a **new logical run** (for example, new input, new rule version)?
- Under what logical key is the output **replaced/upserted**?
- If two attempts run concurrently, who is authorized to **publish** the result?

### 4.2. Reference Lifecycle

A run may transition through these states:

~~~mermaid
flowchart LR
    P["PLANNED"] --> Q["INPUT_FROZEN"]
    Q --> R["RUNNING"]
    R --> V["VALIDATING"]
    V --> C["COMMITTED"]
    R --> F["FAILED"]
    V --> F
    F --> T["RETRYING / new attempt"]
    T --> R
    R --> X["CANCELLED"]
~~~

This is an **illustrative state machine**, not a mandatory format. You need to define which states belong to the **logical run** and which belong to the **attempt**. For example, attempt 1 may be FAILED and attempt 2 COMMITTED, while the logical run ultimately becomes SUCCEEDED.

In particular, `RUNNING` or "100% of records processed" does not mean the data has been **durably published**. Output validation, transaction commit, or switching the result pointer may still be incomplete.

### 4.3. Retry Differs from Backfill

| Scenario | Input and Rules | Appropriate Name | Output |
| --- | --- | --- | --- |
| Network error, rerun from same source | **Identical** | Retry of the same logical run | Completes the same expected result |
| Increase worker count and rerun same snapshot | Identical | Technical rerun/retry | Equivalent business result |
| Source receives amendments for an old day | **New input cut** | Recompute/backfill | New result version, reconcile delta |
| Change canceled-order filtering rule | **New rule version** | Reprocessing/backfill | Release result under new rule |
| Run for November 30 | **New period** | New logical run | Result for a different period |

If a test asks "is rerunning the same day a retry?", the answer **depends on the snapshot and rule version**. The same date alone is not enough to establish the same logical run.

## 5. Input Dataset: A Bounded Set, Not "Everything Currently Visible"

In batch processing, input can be files, a database table, an object storage snapshot, a multi-partition manifest, or a range of changes from a change log. The common requirement is knowing **which set is included**.

### 5.1. Four Common Ways to Bound Input

| Input Type | How Scope Is Frozen | Key Condition |
| --- | --- | --- |
| **Immutable snapshot** | `snapshotId` or table version | Does not change while the job reads; retrievable later |
| **File manifest** | File list + version/size/checksum | Does not pick up new files outside the manifest |
| **Change log range** | `(lastCommitted, highWater]` per partition/source | Position follows authoritative commit order; sufficient retention |
| **Time-based query** | `[start, end)` combined with snapshot/cut | Timestamp has clear semantics; handles late arrivals and skewed commit times |

A query like "`WHERE created_at < NOW()`" can yield different sets across two executions, even with the same run ID. To make reruns produce stable results, you must **freeze the point-in-time/cut** or use an accessible snapshot.

### 5.2. Time Boundaries: Business Date vs. Execution Date

For business date `2026-11-29` in timezone `Asia/Ho_Chi_Minh`, the business day interval is:

~~~text
[2026-11-29T00:00:00+07:00,
 2026-11-30T00:00:00+07:00)
~~~

Converting these endpoints to UTC `Instant` gives:

~~~text
[2026-11-28T17:00:00Z,
 2026-11-29T17:00:00Z)
~~~

Using a **half-open interval** `[start, end)` ensures an event occurring exactly at `end` belongs to the next day, not both days. However, you must freeze which timestamp field is being filtered: **`eventTime`, `createdAt`, `updatedAt`, or `ingestionTime`**. An event occurring during the day but received after the cutoff may not appear in the snapshot of the first run.

**The date the job starts** does not by itself determine the input. A job starting at 02:00 on Nov 30 may compute the Nov 29 period using a snapshot frozen at 01:30; if source data arrives late after 01:30, a **late-data correction/backfill** policy is needed.

### 5.3. Snapshot or Change Log?

- **Current-state snapshot:** suited for reports on "order state as of the cutoff." It can contain one row per order after revision resolution.
- **Append-only change log:** suited for update synchronization, history reconstruction, and deletion detection if the log contains tombstones/CDC.
- **Event set within a window:** suited for counting events occurring in a period; requires defining event time, source, and late-data policy.

If the report asks for **current order value**, summing all update events in a change log will multiply the value of the same order. You must materialize current state (keeping the authoritative revision and handling deletes) before aggregating. Conversely, if the report asks for **number of status transitions**, deduplicating by orderId drops valid events.

**The input dataset and the output grain are two related contracts, not identical ones.**

## 6. Manifest: Recording Exactly What the Job Is Allowed to Read

A manifest can contain file/partition lists, source checkpoints, schema version, and checksums. Example model:

~~~yaml
input_dataset:
  snapshot_id: orders-2026-11-29-cut-01
  source_system: order-service
  source_generation: gen-7
  business_date: "2026-11-29"
  business_time_zone: Asia/Ho_Chi_Minh
  event_time_interval:
    start_inclusive: "2026-11-28T17:00:00Z"
    end_exclusive: "2026-11-29T17:00:00Z"
  snapshot_cut: "2026-11-30T01:30:00+07:00"
  schema_version: order-canonical-v2
  currency: VND
  reference_data:
    region_catalog_version: regions-v5
  parts:
    - uri: "s3://example-bucket/orders/2026-11-29/part-0001.parquet"
      object_version: "ver-001"
      records: 10000
      checksum_sha256: "<sha256-of-original-file>"
    - uri: "s3://example-bucket/orders/2026-11-29/part-0002.parquet"
      object_version: "ver-002"
      records: 8000
      checksum_sha256: "<sha256-of-original-file>"
  expected_physical_rows: 18000
~~~

The paths, versions, and checksums above are **illustrative**, not representing a real data source. A manifest must align with how the storage system guarantees **immutability**. Listing paths alone is insufficient if the content at a path can be overwritten. On object storage with versioning, use object versions; with database snapshots, use a snapshot/transaction ID; with change logs, use topic/partition and offset bounds.

### 6.1. Metadata to Record for Reconciliation

**At minimum, you need to know:**

1. `snapshotId` or the frozen source positions.
2. Source identity and `generation/epoch` if the source can be rebuilt.
3. The list of data parts and a way to verify immutability.
4. Schema version, encoding, numeric format, currency unit, and time format.
5. Definition of the time interval and the "as of" point.
6. Dimension/reference versions used for joins.
7. Row counts/sizes/check metrics matching the source.
8. Policies for invalid data, duplicates, tombstones, and late arrivals.

If a source cannot provide a reproducible snapshot, **state the reproducibility limitation** explicitly in the contract. You cannot guarantee two runs see the same data just by saving the start time and writing logs.

### 6.2. Multiple Sources: Freeze a Consistent Cut

A batch may join:

- Orders at one source cut.
- The customer table at another snapshot.
- An exchange rate table by effective date.
- A region catalog by version.

If a retry keeps only the order snapshot while reading the "latest" customer table, results by customer tier or region can change between attempts. The input dataset of the **entire pipeline** must define the **set of sources and versions** or the effective-time join rules, not just the ID of the main fact file.

Not every multi-source system has global transactions; when simultaneous capture is impossible, you need an **as-of join** strategy, versioned references, or explicit publication of each source's snapshot and accepted consistency rules.

## 7. Running Example: Aggregating Orders by Region

Suppose job `daily-order-summary@v1` aggregates from a snapshot verified to have **each orderId as a single current order**. Canceled orders are kept in the snapshot for reconciliation, but do not contribute to eligible revenue.

**Frozen input dataset**:

| orderId | region | amount (VND in example with scale 2) | status |
| --- | --- | ---: | --- |
| DH01 | HCM | 100.00 | CONFIRMED |
| DH02 | HCM | 50.00 | CONFIRMED |
| DH03 | HN | 200.00 | CONFIRMED |
| DH04 | HN | 80.00 | CANCELED |
| DH05 | DN | 0.00 | CONFIRMED |

Out of the same input snapshot of **5 orders**, only **4 orders are eligible** for revenue calculation. Correct result:

| region | Sum S | Eligible Orders N | Average S/N |
| --- | ---: | ---: | ---: |
| HCM | 150.00 | 2 | 75.00 |
| HN | 200.00 | 1 | 200.00 |
| DN | 0.00 | 1 | 0.00 |
| **Total** | **350.00** | **4** | **87.50** |

Note that **DN has one order with amount 0**, so `count = 1`, unlike a group with no orders (`count = 0`, average undefined). Because record DH04 is canceled, it contributes to **neither sum nor count**, rather than subtracting money from the sum while keeping it in the denominator.

### 7.1. Can a Second Run Change the Output?

- **Same job definition + same snapshot + same rule version:** results across business fields must be identical, even if `attemptId` and execution time differ.
- **New snapshot receiving an addition/amendment to DH03:** that is a new input dataset; the new total may differ and must be published as a **new result version**.
- **Changing the rule for excluding canceled orders:** that is a different computation version; do not call the new result a retry of the same contract.
- **Changing worker count arbitrarily:** in principle must not change S and N when using exact arithmetic on the same data; if using floating point, error bounds must be defined.

## 8. Java 17: Modeling Jobs, Attempts, and Input Snapshots

The code below focuses on **separation of responsibilities**. It takes an `InputSnapshot` holding finite data, validates snapshot invariants, and filters and aggregates via the Java Stream API. A run produces a `BatchResult` containing business data **without `attemptId`**, so two attempts on the same input/rules produce equal results.

Assumptions:

- Input has already been parsed into Java objects, with `region` normalized and currency ambiguity eliminated.
- In this snapshot, `orderId` is globally unique; if multiple tenants exist in practice, a composite key `(tenantId, orderId)` must be used.
- Valid amounts are non-negative, scale 2, with status `CONFIRMED` or `CANCELED`.
- The example **performs no I/O** to sources, storage, or sinks, and **does not claim to guarantee exactly-once** across power loss.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.*;
import java.util.stream.Collectors;

public final class BatchJobExample {
    private BatchJobExample() {}

    enum Status { CONFIRMED, CANCELED }

    public record Order(
            String orderId, String region,
            BigDecimal amount, Status status) {}

    public record JobDefinition(
            String name, String ruleVersion,
            LocalDate businessDate, ZoneId businessZone) {
        public JobDefinition {
            Objects.requireNonNull(name, "name");
            Objects.requireNonNull(ruleVersion, "ruleVersion");
            Objects.requireNonNull(businessDate, "businessDate");
            Objects.requireNonNull(businessZone, "businessZone");
            if (name.isBlank() || ruleVersion.isBlank()) {
                throw new IllegalArgumentException("Blank job identity");
            }
        }
    }

    public record InputSnapshot(
            String snapshotId, List<Order> rows) {
        public InputSnapshot {
            if (snapshotId == null || snapshotId.isBlank()) {
                throw new IllegalArgumentException("Blank snapshotId");
            }
            rows = List.copyOf(Objects.requireNonNull(rows, "rows"));
        }
    }

    // One logical run can have multiple attemptNumbers.
    public record RunAttempt(
            String logicalRunId,
            int attemptNumber,
            String expectedSnapshotId) {
        public RunAttempt {
            if (logicalRunId == null || logicalRunId.isBlank()
                    || expectedSnapshotId == null
                    || expectedSnapshotId.isBlank()
                    || attemptNumber <= 0) {
                throw new IllegalArgumentException("Invalid run attempt");
            }
        }
    }

    public record Totals(BigDecimal sum, long count) {
        public Totals {
            Objects.requireNonNull(sum, "sum");
            if (count < 0) {
                throw new IllegalArgumentException("Negative count");
            }
        }

        public Totals plus(Totals other) {
            return new Totals(
                    sum.add(other.sum()),
                    Math.addExact(count, other.count()));
        }

        public Optional<BigDecimal> average() {
            if (count == 0L) return Optional.empty();
            return Optional.of(sum.divide(
                    BigDecimal.valueOf(count),
                    2, RoundingMode.HALF_UP));
        }
    }

    public record BatchResult(
            String jobName, String ruleVersion,
            LocalDate businessDate, String snapshotId,
            int inputCount, int eligibleCount,
            SortedMap<String, Totals> byRegion) {}

    private static final Set<String> REGIONS =
            Set.of("HCM", "HN", "DN");

    private static Order validated(Order raw) {
        Objects.requireNonNull(raw, "order");
        if (raw.orderId() == null || raw.orderId().isBlank()
                || raw.region() == null || !REGIONS.contains(raw.region())
                || raw.amount() == null || raw.status() == null) {
            throw new IllegalArgumentException("Invalid order: " + raw);
        }
        BigDecimal value = raw.amount()
                .setScale(2, RoundingMode.UNNECESSARY);
        if (value.signum() < 0) {
            throw new IllegalArgumentException("Negative amount");
        }
        return new Order(raw.orderId(), raw.region(), value, raw.status());
    }

    public static BatchResult execute(
            JobDefinition job,
            InputSnapshot input,
            RunAttempt attempt) {
        Objects.requireNonNull(job, "job");
        Objects.requireNonNull(input, "input");
        Objects.requireNonNull(attempt, "attempt");

        // An attempt must not change the snapshot of the logical run.
        if (!input.snapshotId().equals(attempt.expectedSnapshotId())) {
            throw new IllegalArgumentException("Wrong input snapshot");
        }

        Set<String> seenIds = new HashSet<>();
        List<Order> clean = new ArrayList<>(input.rows().size());

        for (Order raw : input.rows()) {
            Order row = validated(raw);
            if (!seenIds.add(row.orderId())) {
                throw new IllegalArgumentException(
                        "Duplicate orderId: " + row.orderId());
            }
            clean.add(row);
        }

        // A record only contributes to S and N if CONFIRMED.
        List<Order> eligible = clean.stream()
                .filter(o -> o.status() == Status.CONFIRMED)
                .toList();

        Totals zero = new Totals(
                BigDecimal.ZERO.setScale(2), 0L);

        SortedMap<String, Totals> grouped = eligible.stream()
                .collect(Collectors.groupingBy(
                        Order::region,
                        TreeMap::new,
                        Collectors.reducing(
                                zero,
                                (Order o) -> new Totals(o.amount(), 1L),
                                Totals::plus)));

        return new BatchResult(
                job.name(),
                job.ruleVersion(),
                job.businessDate(),
                input.snapshotId(),
                input.rows().size(),
                eligible.size(),
                Collections.unmodifiableSortedMap(
                        new TreeMap<>(grouped)));
    }

    public static void main(String[] args) {
        JobDefinition job = new JobDefinition(
                "daily-order-summary",
                "v1",
                LocalDate.of(2026, 11, 29),
                ZoneId.of("Asia/Ho_Chi_Minh"));

        InputSnapshot snapshot = new InputSnapshot(
                "orders-2026-11-29-cut-01",
                List.of(
                        new Order("DH01", "HCM",
                                new BigDecimal("100.00"), Status.CONFIRMED),
                        new Order("DH02", "HCM",
                                new BigDecimal("50.00"), Status.CONFIRMED),
                        new Order("DH03", "HN",
                                new BigDecimal("200.00"), Status.CONFIRMED),
                        new Order("DH04", "HN",
                                new BigDecimal("80.00"), Status.CANCELED),
                        new Order("DH05", "DN",
                                new BigDecimal("0.00"), Status.CONFIRMED)));

        String logicalRun = "daily-order-summary/2026-11-29/cut-01/v1";
        BatchResult first = execute(
                job, snapshot,
                new RunAttempt(logicalRun, 1, snapshot.snapshotId()));
        BatchResult retry = execute(
                job, snapshot,
                new RunAttempt(logicalRun, 2, snapshot.snapshotId()));

        System.out.println(first.equals(retry)); // true
        System.out.println(first.inputCount());   // 5
        System.out.println(first.eligibleCount()); // 4
        System.out.println(first.byRegion());      // DN/HCM/HN sorted by key

        Totals all = first.byRegion().values().stream()
                .reduce(new Totals(BigDecimal.ZERO.setScale(2), 0L),
                        Totals::plus);

        System.out.println(all.sum().toPlainString()); // 350.00
        System.out.println(all.count());               // 4
        System.out.println(all.average().orElseThrow()
                .toPlainString());                    // 87.50
    }
}
~~~

### 8.1. Reading the Result and Limitations

The code shows that the **job definition** exists independently of the **attempt number**. Two attempts with the same `logicalRunId`, `snapshotId`, and rule version produce equal `BatchResult` values under fixed data/rules. `attemptNumber` remains useful for logging and tracking retries, but must not be mixed into revenue figures.

`InputSnapshot` uses `List.copyOf` to prevent the caller from mutating the list through the original reference. This is **not** a durable source snapshot; it only simulates a frozen set in RAM. In a real system, you need a manifest, version/checksum, and an immutable source.

Counters can cross multiple workers/partitions: `Totals.plus` combines two sum-and-count states using `BigDecimal` and `Math.addExact`. Merging disjoint groups must yield the same **numerical value** when no intermediate rounding occurs. If a report requires JSON/byte equivalence, standardize output scale/schema and write order.

The example deliberately **rejects invalid or duplicate data** to prevent corrupting the aggregation. A real ingestion system might move invalid records to quarantine, but should only consider them resolved when the error status is recorded with lineage. Which revision to keep must be determined at the source processing step, not left to the accidental order of an input `List`.

The code does not itself verify that the five records in `snapshot` truly belong to `businessDate`; that is the responsibility of creating the snapshot/manifest and confirming that `eventTime` and `sourceCut` were properly applied. You cannot replace this provenance check merely by passing a date into `JobDefinition`.

## 9. Designing Reading, Processing, and Publishing for a Run

A reliable batch run typically has these phases:

~~~mermaid
flowchart TD
    A["Select job definition and period parameters"] --> B["Freeze input snapshot/manifest"]
    B --> C["Create logical run + attempt"]
    C --> D["Read each part/batch and validate"]
    D --> E["Normalize / dedup / join / aggregate"]
    E --> F["Write staging per attempt"]
    F --> G["Reconcile result + quality checks"]
    G --> H{"PASS?"}
    H -- "No" --> I["FAILED / quarantine / controlled source fix"]
    H -- "Yes" --> J["Commit / publish output with stable key"]
    I --> K["Retry same input or create new input version"]
    K --> C
~~~

You must distinguish between **intermediate data already written** and **published results**. A consumer reading a report should not see half of the partitions finished and half still running.

### 9.1. Staging and Atomic Publication

A common strategy:

1. Each attempt writes output into its own **staging** area, not yet considered official results by users.
2. Validate row counts, monetary totals, groupings, schema, and metadata.
3. After PASS, publish using an appropriate atomic mechanism: transaction, atomic pointer/manifest, snapshot commit, or upsert by result key.
4. Mark the logical run as succeeded and link the output to `snapshotId` and `ruleVersion`.
5. Clean up failed staging according to an established retention policy.

**Do not assume** file rename is atomic across every storage system, or that finishing writing one object means an entire multi-file output set is committed. You must understand the actual storage semantics and the "read committed only" mechanism.

### 9.2. Idempotency Keys for Output

For example, a report result table can use the logical key:

~~~text
(jobName, businessDate, ruleVersion, snapshotId, region)
~~~

A new attempt of the **same logical run** writes to the same output key, replacing or confirming the equivalent value, rather than inserting an extra row simply because there is a new `attemptId`. For backfills creating a new snapshot, the output can have a new version; a policy is needed to select the **official displayed version** so users do not sum old and new results together.

`attemptId` still needs to be stored in audit logs to know which worker wrote and when. It **should not** by default be the distinguishing key of a business result entity.

### 9.3. Two Overlapping Attempts

Suppose attempt 1 is slow and the coordinator starts attempt 2. Attempt 2 finishes first and publishes the result; later, attempt 1 resumes.

Without **write authorization (lease/fencing token)** or commit version checks, attempt 1 could overwrite the newer publication. You must enforce that only one valid attempt is allowed to commit at a time, or use version comparison/conditional writes depending on the architecture.

You cannot solve this error merely by generating another `runId`, because two attempts could still both produce side effects or write to the output.

## 10. In-Batch Checkpoints and Safe Recovery

A batch **does not have to** reprocess the entire input after failure. For very large datasets, a run can checkpoint per partition or per chunk. However, a checkpoint must record the **part of output/state that has been committed**, not merely "which row was read up to."

Suppose an input manifest has three parts:

| Part | Row Count | Status |
| --- | ---: | --- |
| `part-0001` | 10,000 | Read, processed, and committed successfully |
| `part-0002` | 8,000 | Processed in RAM, sink not yet committed |
| `part-0003` | 12,000 | Not yet processed |

After a crash, if the design allows per-part recovery, `part-0001` can be skipped **only when** its checkpoint/state and result are durable. `part-0002` needs to be reprocessed or recovered via an appropriate transactional mechanism. `part-0003` cannot be considered complete.

For `sum/count` aggregations:

- If **per-part totals** are saved to staging under key `(logicalRunId, partId)` with a commit status, completed parts can be merged exactly once.
- If each retry **adds** a part's result into the same durable accumulator without knowing whether the part was already added, figures will be doubled.
- If the input manifest changes during resume, checkpoints from old parts may no longer be valid. Checkpoints must be bound to the **manifest fingerprint/snapshotId**.

Example logic pattern:

~~~text
if partResult(partId, snapshotId, ruleVersion) was COMMITTED:
    reuse exactly that result
else:
    process part
    stage/validate part output
    commit part result exactly once under its stable key

after all required parts committed:
    combine committed part results
    validate global invariants
    publish logical run
~~~

This is a **processing model**, not an exactly-once guarantee that arises automatically from writing `if`. The state/output store must support conditional updates or corresponding transactions; otherwise, you need idempotent sinks and retry handling.

## 11. Batch Processing with Late Data, Updates, and Deletes

"Input frozen for the run" does **not** mean "the source data will never receive further changes for that period."

### 11.1. Late Data

An order occurs at 23:55 on Nov 29, but enters the system at 02:00 on Nov 30, after the 01:30 source cut:

- It **does not belong to the first snapshot** frozen at 01:30.
- A late-data policy is needed: include in a backfill run, update the report version, or hold preliminary results and finalize after a delay window.
- It must not be secretly added into the input of attempt 2 that shares the same snapshot ID as attempt 1.

One approach is publishing `status = PRELIMINARY` while still within the late-data waiting window, and then `FINAL` according to approved rules. Yet **FINAL is also a business commitment**, not a guarantee that events will never be amended again; the system may still need versioned corrections.

### 11.2. Amendments and Deletions

If the source has one row per current order, snapshot v2 might contain a new amount for DH03. If the source is a CDC change log, all changes up to the source cut must be applied to reconstruct state, including **tombstones**.

For a "current order value" report:

- A new revision replaces the old one rather than adding its entire amount as a new order.
- Tombstones or cancellation statuses are applied per the rules; do not filter out tombstones first and thereby "resurrect" an old version.
- If an order changes region, the contribution in the old region must be retracted and applied to the new region when updating results incrementally.

A full recomputation from a **new snapshot** can be simpler than applying deltas if cost/complexity permits. Choosing between full batch and incremental must be based on correctness, reproducibility, processing time, and resource cost.

### 11.3. Versioned Results

You can publish:

~~~text
businessDate=2026-11-29
resultVersion=1
sourceSnapshot=cut-01
status=PRELIMINARY

businessDate=2026-11-29
resultVersion=2
sourceSnapshot=cut-02
status=REVISED
supersedesVersion=1
~~~

Consumers must know **which version** to read and must not sum two versions of the same day together. Publication metadata should link from the output back to the job definition, input snapshot, and adjustment decision.

## 12. Resource Organization: Batch Size, Memory, and Parallel Processing

### 12.1. Batch Size Does Not Equal Total Job Rows

A job may process 10 million rows while reading only 5,000 rows **at a time**. Batch size is a scheduling/buffering unit, not the boundary of the entire logical input.

- Small batches: less data held in RAM, more frequent checkpoints possible; sink call and orchestration overhead can be high.
- Large batches: more efficient I/O, but increased RAM, commit latency, and rework on failure.
- File/partition chunks: useful for assigning work to workers, while avoiding **overlap or missed boundaries** between chunks.

Suppose 5,000 records have an average payload of 2 KiB; raw data alone is around `5000 × 2 KiB ≈ 9.77 MiB`. Actual RAM also includes object overhead, parsed/normalized copies, indexes, queues, and aggregation structures. You cannot deduce heap size solely from average payload size.

### 12.2. Parallel Partitioning

In distributed processing, each worker can process a **non-overlapping** subset of input from the manifest, produce local aggregate state, and then merge.

~~~text
part A -> (sumHCM=100, countHCM=1)
part B -> (sumHCM=250, countHCM=2)
merge  -> (sumHCM=350, countHCM=3)
~~~

This is valid if parts do not double-count orders, share the same currency/rule version, and the aggregation operation is associative. For money, use `BigDecimal` or integer minor units to avoid unwanted errors when merge order changes. With `double`, changing addition order can alter the result by a few bits.

**Not every operation can be split arbitrarily**. For example, global deduplication by orderId or tenant joins require data with the same key to be partitioned/reconciled properly. If each worker picks the "first" record in arrival order, results can depend on execution scheduling; an authoritative source ordering or version is required.

### 12.3. Backpressure and Source Limits

Reading from the source faster than the sink can write causes queues/buffers to grow. Use bounded queues, limit in-flight batches, throttle the reader, or spill in a controlled manner. **Do not mark a chunk as completed when it is only sitting in RAM.**

For batches reading from a database, watch the impact on production systems: oversized queries, index scans, locks, snapshot retention, and I/O load. A "non-realtime" batch still needs resource protection policies and appropriate operational windows.

## 13. Observing a Run: Metrics, Logs, and Audit

A system can track each run/attempt using:

| Field or Metric | Meaning |
| --- | --- |
| `jobName`, `jobVersion` | Which processing logic was executed |
| `logicalRunId`, `attemptId` | Logical work and specific attempt |
| `businessDate` / `timeWindow` | Business period |
| `snapshotId`, `manifestHash` | Frozen input |
| `sourceCut` / `offsetRange` | Source scope processed |
| `recordsRead`, `bytesRead` | Physical volume read |
| `recordsValid`, `recordsRejected` | Input quality |
| `recordsDuplicate`, `recordsEligible` | Deduplication and valid observation count |
| `partsPlanned`, `partsCommitted` | Actual per-part progress |
| `sumAmount` / `count` / `groupCount` | Aggregation invariants |
| `sinkCommitId` / `publicationVersion` | Trace of the published result version |
| `runStatus` / `failureStage` | Success or failure at which step |
| `duration` / `peakMemory` / `retryCount` | Performance and stability |

**Do not just log "run succeeded."** If the total monetary amount in output is wrong, you need to determine which snapshot it came from, how many rows were excluded, what was replayed, whether a join multiplied rows, and which rule/dimension version was used.

You can track the invariants:

\[
N_{\mathrm{raw}} = N_{\mathrm{valid}} + N_{\mathrm{rejected}}
\]

when `valid` and `rejected` are defined as two **disjoint classifications covering all physical rows** after quality checks. Next, from the valid set you can deduplicate and filter canceled records to get `eligible`; **do not** assume `N_raw = N_eligible + N_rejected` holds when duplicates or valid business-filtered rows exist.

With the example table:

~~~text
inputPhysicalRows=5
validRows=5
rejectedRows=0
duplicateRows=0
confirmedEligibleRows=4
canceledRows=1
outputRegions=3
totalAmount=350.00
~~~

If the source file contains a duplicate of DH02, physical rows and duplicate count increase; but if the pipeline deduplicates properly, eligible order count and revenue results **do not increase**.

## 14. Testing Job Definitions, Runs, and Inputs

### 14.1. Scenario Matrix

| Scenario | Expected Behavior |
| --- | --- |
| Same job, snapshot, rule, but new attempt | Same business result |
| Same day but new snapshot with edits | Result may change; must record new input/output version |
| Same snapshot but rule version changed | Recognized as a different computation |
| File added after manifest frozen | Do not automatically pull new file into retry of same snapshot |
| File in manifest has modified content | Detect object version/checksum mismatch |
| Old snapshot no longer retrievable | State replay limit; do not pretend result is reproducible |
| Row with eventTime exactly at end bound | Belongs to next window per `[start,end)` rule |
| Event arrives late after source cut | Handled via backfill/correction policy, no silent edits to old input |
| Retry when sink wrote but did not ack | Does not create duplicate output |
| Attempt 1 and attempt 2 overlap | Old attempt cannot overwrite newer publication |
| Worker fails between two parts | Committed part safely reused, uncommitted part rerun |
| Change batch size or worker count | Equivalent result by key/grain |
| Canceled order | Contributes to neither S nor N if rules exclude canceled orders |
| Valid order with amount=0 | Count increases by one, sum unchanged |
| Dimension join has multiple versions | Picks exact as-of/reference version; no row multiplication |
| Same orderId across two tenants | Does not merge erroneously; use composite key if needed |
| Partially published output | Readers do not treat staging as official |
| Empty group | Average undefined when count=0 |
| Part checkpoint mismatches manifest | Reject resume with wrong scope |

### 14.2. Property-Based Testing

For jobs with associative aggregations and non-overlapping data, verify:

- **Permutation:** shuffling the source list does not change `sum/count` results when the contract is order-independent; where first/last record selection applies, an authoritative source order must exist.
- **Chunking:** processing the whole dataset in one pass or splitting into chunks and merging state per rules yields the same result.
- **Retry:** re-executing the same logical run does not alter publication state or write duplicates.
- **Immutable source dataset:** source manifest/checksum does not change between attempts of the same run.
- **Input–output lineage:** every result row traces back to job version, snapshot, period, and reference rules.
- **Count invariants:** valid, error, deduplicated, filtered, and included rows reconcile at each boundary according to the frozen grain.

### 14.3. Illustrative Java Test

~~~java
// Placed inside a test method with job and snapshot from the Section 8 example.
var first = BatchJobExample.execute(
        job, snapshot,
        new BatchJobExample.RunAttempt("run-2026-11-29", 1,
                snapshot.snapshotId()));
var second = BatchJobExample.execute(
        job, snapshot,
        new BatchJobExample.RunAttempt("run-2026-11-29", 2,
                snapshot.snapshotId()));

if (!first.equals(second)) {
    throw new AssertionError("Retry changed business result");
}
if (first.inputCount() != 5 || first.eligibleCount() != 4) {
    throw new AssertionError("Wrong data eligibility");
}
if (first.byRegion().get("DN").count() != 1L
        || first.byRegion().get("DN").sum()
                 .compareTo(java.math.BigDecimal.ZERO) != 0) {
    throw new AssertionError("Zero amount was treated as missing");
}
~~~

This test only verifies the **pure in-RAM processing function**. It does not prove transactions, permissions, snapshot isolation, object storage commits, or exactly-once behavior in a distributed system. In real deployments, test crashes before/after sink commit, modified source files, lost parts, overlapping retries, invalid input data, and backfill workflows.

## 15. Common Design Mistakes

**1. Using execution date as the sole input identifier.** The same day can have multiple source cuts or backfills; use `snapshotId`/manifest/offsets.

**2. Treating attempt ID as the business result key.** Retries produce duplicate outputs; use a stable publication key by logical result/version.

**3. Persisting read offset upon enqueue.** Buffers are not committed yet while the checkpoint advances; a crash can lose data.

**4. Reading the "latest" catalog during retry.** Output changes even though the fact snapshot stayed the same; freeze the reference version or as-of rule.

**5. Summing every revision of an order in a batch.** Revenue inflates; define the grain and current-state vs. event rules.

**6. Counting only output row count.** Row counts can match while amounts or region mappings are wrong; reconcile keys, S, N, and lineage.

**7. Merging output from failed and new attempts.** Can double-count; staging/commit must separate drafts from published results.

**8. Failing to distinguish batch size from logical input scope.** Changing batch size must never alter the ingested dataset.

**9. Treating scheduler `COMPLETED` as proof that numbers are right.** Quality gates, invariants, and valid transactional or snapshot publication are needed.

**10. Having no strategy for late data and backfill.** Historical reports get silently altered, with no explanation for discrepancies against previously published periods.

## 16. Practical Exercise: Designing a Run for a Daily Report

A business wants to calculate **average order value by region for November 29, 2026**, Vietnam timezone. The order source has revisions, and the customer source has membership tiers that change over time. The job runs at 02:00 on Nov 30, but on Dec 1 a correction event arrives for a Nov 29 order.

**Question 1.** What does the job definition include? — Rules for selecting the authoritative order status, defining the day in `Asia/Ho_Chi_Minh`, conditions excluding canceled orders, how to join customer tier by version/as-of, grouping and `sum/count` logic, error handling, and publication rules.

**Question 2.** What must the initial logical run freeze? — `businessDate`, `sourceSnapshot/cut`, schema/rule version, reference version, output contract, and the set of sources; not merely "ran at 02:00."

**Question 3.** Attempt 1 times out while writing to the sink, and attempt 2 retries: should it include the new correction event arriving on Dec 1? — **No**, if this is a retry of the **same logical run and same input snapshot**. It must reprocess the frozen input. The new event belongs to a recomputation/backfill with a new input version.

**Question 4.** If attempt 1 writes two of four partitions before failing, how do you avoid a report with only two partitions? — Write staging per attempt/partition, reconcile that all parts are present, and publish the whole set only once all required parts have committed. Committed parts can be reused under stable keys if storage supports it.

**Question 5.** An order's amount is amended from 100.00 to 130.00; should both values be summed in a current-state report? — **No**. Pick the authoritative revision as of the source cut; a new snapshot can replace 100.00 with 130.00. If updating incrementally, retract the old contribution before applying the new one.

**Question 6.** Why must both `sum` and `count` be stored per region rather than just the average? — To reconcile and properly merge parts with different counts; never take an unweighted average of partition averages.

**Question 7.** After a backfill produces a new report, can consumers add old and new results together? — **No**. They are two versions of the **same period and business metric**; consumers must pick the official version per policy or view the delta, never treat them as two separate revenue periods.

**Question 8.** If the job has written all files but has not yet committed the publication manifest, what `status` accurately reflects this? — It must not be treated as **COMMITTED/PUBLISHED** under this model. Validation and the contract's publication step must finish before recording success for consumers.

## 17. Pre-Production Checklist for Batch Jobs

- **Job:** Are input/output contracts, rule version, grain, filter/join/aggregation steps, and error policy defined?
- **Run:** Are logical run and attempt separated, with clear specification of which parameters create a new run?
- **Input:** Are snapshot/manifest/offsets, source generation, time boundaries, checksums, and reference data frozen?
- **Replay:** Can old inputs be retrieved? If not, are reproducibility limits documented?
- **Correctness:** Are physical/valid/duplicate/eligible counts, sums, and counts reconciled at the grain?
- **Resources:** Are batch size, concurrency, memory, backpressure, and per-part failure recovery configured?
- **Publication:** Are staging, quality gates, idempotent output keys, commit/versioning, and stale-attempt fencing in place?
- **Late data:** Is there a correction/backfill workflow and consumer rule for selecting the official version?
- **Observability:** Are `jobName`, `logicalRunId`, `attemptId`, `snapshotId`, `ruleVersion`, source cut, error logs, and commit status captured?

**Conclusion:** In **batch processing**, the *job definition* describes **how to process**, the *logical run/attempt* describes **an execution target and its attempts**, and the *input dataset/snapshot* specifies **exactly which data is processed**. Only when these three objects are bound together with clear identities, versions, and commit boundaries can a Java Collections/Stream API pipeline or distributed batch system be rerun, reconciled, recovered, and published without silently dropping or double-counting data.
